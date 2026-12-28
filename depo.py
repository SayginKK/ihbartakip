"""Depolama çekirdeği.

Sunucu (yalnız dosya deposu):         <veri_kok>/ihbar/<ref>.json   her ihbar ayrı dosya
                                       <veri_kok>/log/YYYY-MM.jsonl  yalnız satır eklenen günlük
                                       <veri_kok>/yedek/YYYY-MM-DD/  günde bir anlık kopya
Her PC'de (yerel):                     <ayna_kok>/ayna/<ref>.json    okunan/yazılan her kaydın kopyası
                                       <ayna_kok>/bekleyen/          sunucuya yazılamayanlar
                                       <ayna_kok>/bilinen.json       bilinen ref no listesi

Birleştirme kuralı: her alanın kendi zaman damgası var, alan bazında EN GÜNCEL kazanır.
Çakışma penceresi yok. Farklı alanı değiştiren iki kişi birbirini ezmez.
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import shutil
import time
from pathlib import Path

from .config import kullanici_adi, pc_adi

_YOK = object()
_TARIH_DIZIN = re.compile(r"^\d{4}-\d{2}-\d{2}$")


# ---------------------------------------------------------------- yardımcılar
def simdi() -> str:
    return dt.datetime.now().isoformat(timespec="milliseconds")


def bos_kayit(ref: int) -> dict:
    return {"sema": 1, "ref": ref, "v": 0, "durum": "bekliyor", "silindi": False,
            "plaka": "", "hasar_no": "", "sbm": {}, "takip": {}, "zaman": {},
            "olusturma": simdi()}


def yolu_oku(kayit, yol: str, varsayilan=None):
    for p in yol.split("."):
        if not isinstance(kayit, dict) or p not in kayit:
            return varsayilan
        kayit = kayit[p]
    return kayit


def yolu_yaz(kayit: dict, yol: str, deger) -> None:
    parcalar = yol.split(".")
    for p in parcalar[:-1]:
        if not isinstance(kayit.get(p), dict):
            kayit[p] = {}
        kayit = kayit[p]
    kayit[parcalar[-1]] = deger


def degistir(kayit: dict, degisiklikler: dict, ts: str) -> list:
    """Alan bazlı: yalnız zaman damgası eskisinden yeni/eşitse ve değer farklıysa yazar."""
    zaman = kayit.setdefault("zaman", {})
    uygulanan = []
    for yol, deger in degisiklikler.items():
        if ts < zaman.get(yol, ""):
            continue
        if yolu_oku(kayit, yol, _YOK) == deger:
            continue
        yolu_yaz(kayit, yol, deger)
        zaman[yol] = ts
        uygulanan.append(yol)
    return uygulanan


def birlestir(hedef: dict, kaynak: dict) -> list:
    """kaynak kaydındaki her alanı kendi zaman damgasıyla hedefe uygular."""
    uygulanan = []
    for yol, ts in (kaynak.get("zaman") or {}).items():
        uygulanan += degistir(hedef, {yol: yolu_oku(kaynak, yol)}, ts)
    return uygulanan


def json_oku(yol: Path):
    try:
        with open(yol, "r", encoding="utf-8") as f:
            veri = json.load(f)
        return veri if isinstance(veri, dict) else None
    except (OSError, ValueError):
        return None


def atomik_yaz(yol: Path, veri: dict) -> None:
    """Geçici dosyaya yaz, sonra yerine taşı: bağlantı kopsa bile dosya yarım kalmaz."""
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_name(f"{yol.name}.{os.getpid()}.tmp")
    try:
        with open(gecici, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=1)
            f.flush()
            os.fsync(f.fileno())
        os.replace(gecici, yol)
    finally:
        if gecici.exists():
            try:
                gecici.unlink()
            except OSError:
                pass


def satir_ekle(yol: Path, olay: dict) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    with open(yol, "a", encoding="utf-8") as f:
        f.write(json.dumps(olay, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------------- depo
class Depo:
    def __init__(self, veri_kok, ayna_kok, pc: str | None = None, kullanici: str | None = None):
        self.kok = Path(veri_kok)
        self.ihbar_dizin = self.kok / "ihbar"
        self.log_dizin = self.kok / "log"
        self.yedek_dizin = self.kok / "yedek"
        ayna = Path(ayna_kok)
        self.ayna_dizin = ayna / "ayna"
        self.bekleyen_dizin = ayna / "bekleyen"
        self.bilinen_yol = ayna / "bilinen.json"
        self.pc = pc or pc_adi()
        self.kullanici = kullanici or kullanici_adi()
        for d in (self.ayna_dizin, self.bekleyen_dizin):
            d.mkdir(parents=True, exist_ok=True)
        try:
            self.ihbar_dizin.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
        self._onbellek: dict = {}     # ref -> (imza, kayit)
        self.bozuk: set = set()
        self.sunucu_hatasi = False
        self._bilinen = self._bilinen_oku()

    # ------------------------------------------------------------ yollar
    def _yol(self, ref: int) -> Path:
        return self.ihbar_dizin / f"{ref}.json"

    def _ayna_yol(self, ref: int) -> Path:
        return self.ayna_dizin / f"{ref}.json"

    def sunucu_var(self) -> bool:
        try:
            return self.ihbar_dizin.is_dir()
        except OSError:
            return False

    # --------------------------------------------------- bilinen ref listesi
    def _bilinen_oku(self) -> set:
        v = json_oku(self.bilinen_yol)
        return set(v.get("refler", [])) if v else set()

    def _bilinen_ekle(self, refler) -> None:
        yeni = set(refler) - self._bilinen
        if yeni:
            self._bilinen |= yeni
            atomik_yaz(self.bilinen_yol, {"refler": sorted(self._bilinen)})

    # ------------------------------------------------------------ okuma
    def _sunucudan(self, ref: int):
        return json_oku(self._yol(ref))

    def _aynadan(self, ref: int):
        return json_oku(self._ayna_yol(ref))

    def getir(self, ref: int):
        """Sunucudaki kayıt (yoksa None)."""
        return self._sunucudan(ref)

    def tum(self, ilerleme=None) -> dict:
        """Sunucudaki tüm geçerli kayıtlar. Yalnız değişen dosyalar yeniden okunur;
        okunan her kayıt yerel aynaya da yazılır."""
        self.sunucu_hatasi = False
        try:
            girdiler = list(os.scandir(self.ihbar_dizin))
        except OSError:
            self.sunucu_hatasi = True
            return {r: k for r, (_, k) in self._onbellek.items()}
        mevcut = set()
        self.bozuk = set()
        toplam = len(girdiler)
        for i, g in enumerate(girdiler):
            if ilerleme and i % 20 == 0:
                ilerleme(i, toplam)
            if not g.name.endswith(".json"):
                continue
            try:
                ref = int(g.name[:-5])
            except ValueError:
                continue
            try:
                st = g.stat()
            except OSError:
                continue
            imza = (st.st_mtime_ns, st.st_size)
            eski = self._onbellek.get(ref)
            if eski and eski[0] == imza:
                mevcut.add(ref)
                continue
            kayit = json_oku(Path(g.path))
            if kayit is None:
                self.bozuk.add(ref)
                self._onbellek.pop(ref, None)
                continue
            mevcut.add(ref)
            self._onbellek[ref] = (imza, kayit)
            try:
                atomik_yaz(self._ayna_yol(ref), kayit)
            except OSError:
                pass
        for ref in list(self._onbellek):
            if ref not in mevcut:
                del self._onbellek[ref]
        self._bilinen_ekle(mevcut)
        return {r: k for r, (_, k) in self._onbellek.items()}

    # ------------------------------------------------------------ yazma
    def kaydet(self, ref: int, degisiklikler: dict, kaynak: str = "elle", ts: str | None = None) -> dict:
        ts = ts or simdi()
        kayit = self._sunucudan(ref) or self._aynadan(ref) or bos_kayit(ref)
        yeni_mi = kayit.get("v", 0) == 0
        uygulanan = degistir(kayit, degisiklikler, ts)
        if not uygulanan and not yeni_mi:
            return kayit
        kayit["v"] = kayit.get("v", 0) + 1
        kayit["guncelleme"] = ts
        kayit["guncelleyen"] = f"{self.pc}/{self.kullanici}"
        olay = {"ts": ts, "pc": self.pc, "kullanici": self.kullanici, "ref": ref,
                "olay": "degisiklik", "kaynak": kaynak, "v": kayit["v"],
                "degisiklik": {y: yolu_oku(kayit, y) for y in uygulanan}}
        self._yaz_hepsi(ref, kayit, olay)
        return kayit

    def _yaz_hepsi(self, ref: int, kayit: dict, olay: dict) -> None:
        atomik_yaz(self._ayna_yol(ref), kayit)          # önce yerel
        self._onbellek.pop(ref, None)
        try:
            atomik_yaz(self._yol(ref), kayit)
            self._bilinen_ekle([ref])
        except OSError:
            atomik_yaz(self.bekleyen_dizin / f"{ref}.json", kayit)
            satir_ekle(self.bekleyen_dizin / "log.jsonl", olay)
            return
        self._log_ekle(olay)

    def _log_ekle(self, olay: dict) -> None:
        try:
            satir_ekle(self.log_dizin / f"{olay['ts'][:7]}.jsonl", olay)
        except OSError:
            satir_ekle(self.bekleyen_dizin / "log.jsonl", olay)

    def sil(self, ref: int, silindi: bool = True) -> dict:
        """Gerçek silme yok, yalnız işaret."""
        return self.kaydet(ref, {"silindi": silindi}, kaynak="elle")

    # ---------------------------------------------------- bekleyen kuyruk
    def bekleyen_sayisi(self) -> int:
        return len(list(self.bekleyen_dizin.glob("*.json")))

    def bekleyenleri_aktar(self) -> int:
        """Sunucu geri geldiğinde yerelde bekleyen kayıtları alan bazlı birleştirerek aktarır."""
        if not self.sunucu_var():
            return 0
        sayi = 0
        for yol in sorted(self.bekleyen_dizin.glob("*.json")):
            yerel = json_oku(yol)
            if not yerel:
                continue
            ref = yerel["ref"]
            sunucu = self._sunucudan(ref) or bos_kayit(ref)
            if birlestir(sunucu, yerel) or sunucu.get("v", 0) == 0:
                sunucu["v"] = max(sunucu.get("v", 0), yerel.get("v", 0)) + 1
                sunucu["guncelleme"] = max(sunucu.get("guncelleme", ""), yerel.get("guncelleme", ""))
            try:
                atomik_yaz(self._yol(ref), sunucu)
                atomik_yaz(self._ayna_yol(ref), sunucu)
            except OSError:
                return sayi
            self._onbellek.pop(ref, None)
            self._bilinen_ekle([ref])
            yol.unlink()
            sayi += 1
        log = self.bekleyen_dizin / "log.jsonl"
        if log.exists():
            try:
                for satir in log.read_text(encoding="utf-8").splitlines():
                    try:
                        self._log_ekle(json.loads(satir))
                    except ValueError:
                        pass
                log.unlink()
            except OSError:
                pass
        return sayi

    # ------------------------------------------------------ eksik / kurtarma
    def eksikleri_bul(self) -> list:
        """Bilinen ama sunucuda geçerli dosyası olmayan ref no'lar (silinmiş/bozuk)."""
        gecerli = set(self.tum())
        if self.sunucu_hatasi:
            return []
        aday = set(self._bilinen)
        aday |= {int(p.stem) for p in self.ayna_dizin.glob("*.json") if p.stem.isdigit()}
        return sorted(aday - gecerli)

    def _yedek_klasorleri(self) -> list:
        try:
            return sorted((d for d in self.yedek_dizin.iterdir()
                           if d.is_dir() and _TARIH_DIZIN.match(d.name)), reverse=True)
        except OSError:
            return []

    def _log_olaylari(self, ref: int) -> list:
        olaylar = []
        dosyalar = []
        try:
            dosyalar += sorted(self.log_dizin.glob("*.jsonl"))
        except OSError:
            pass
        yerel = self.bekleyen_dizin / "log.jsonl"
        if yerel.exists():
            dosyalar.append(yerel)
        for d in dosyalar:
            try:
                for satir in d.read_text(encoding="utf-8").splitlines():
                    try:
                        o = json.loads(satir)
                    except ValueError:
                        continue
                    if o.get("ref") == ref and o.get("olay", "degisiklik") == "degisiklik":
                        olaylar.append(o)
            except OSError:
                continue
        return sorted(olaylar, key=lambda o: o.get("ts", ""))

    def kurtar(self, ref: int):
        """Kaybolan kaydı geri getirir: en yüksek sürümlü (ayna/yedek) + günlükteki sonraki değişiklikler.
        (kayit, kaynak_yazisi) döndürür, hiçbir kaynak yoksa None."""
        adaylar = []
        k = self._aynadan(ref)
        if k:
            adaylar.append((k, "yerel ayna"))
        for d in self._yedek_klasorleri():
            k = json_oku(d / f"{ref}.json")
            if k:
                adaylar.append((k, f"yedek {d.name}"))
        if adaylar:
            kayit, kaynak = max(adaylar, key=lambda a: (a[0].get("v", 0), a[0].get("guncelleme", "")))
            kayit = json.loads(json.dumps(kayit))
        else:
            kayit, kaynak = bos_kayit(ref), "günlük"
        olaylar = self._log_olaylari(ref)
        uygulandi = False
        for o in olaylar:
            if degistir(kayit, o.get("degisiklik") or {}, o.get("ts", "")):
                uygulandi = True
        if not adaylar and not olaylar:
            return None
        if adaylar and uygulandi:
            kaynak += " + günlük"
        ts = simdi()
        kayit["v"] = kayit.get("v", 0) + 1
        kayit["guncelleme"] = ts
        kayit["guncelleyen"] = f"{self.pc}/{self.kullanici}"
        yol = self._yol(ref)
        if yol.exists():                                  # bozuk dosyayı sakla
            try:
                os.replace(yol, yol.with_name(f"{yol.name}.bozuk"))
            except OSError:
                pass
        olay = {"ts": ts, "pc": self.pc, "kullanici": self.kullanici, "ref": ref,
                "olay": "kurtarma", "kaynak": kaynak, "v": kayit["v"]}
        self._yaz_hepsi(ref, kayit, olay)
        return kayit, kaynak

    def otomatik_kurtar(self) -> list:
        """Açılışta çağrılır. [(ref, kaynak)] döndürür -> arayüzde 'X ihbar kurtarıldı'."""
        sonuc = []
        for ref in self.eksikleri_bul():
            r = self.kurtar(ref)
            if r:
                sonuc.append((ref, r[1]))
        return sonuc

    # ------------------------------------------------------- kim açık
    def varlik_yaz(self, acik: bool = True):
        yol = self.kok / "acik" / (re.sub(r"[^A-Za-z0-9_.-]", "_", self.pc) + ".json")
        try:
            if acik:
                atomik_yaz(yol, {"pc": self.pc, "kullanici": self.kullanici, "zaman": simdi()})
            elif yol.exists():
                yol.unlink()
        except OSError:
            pass

    def varlik_oku(self, saniye: int = 60) -> list:
        """Son 'saniye' içinde işaret veren programlar: [(kullanici, pc)]"""
        cikti = []
        try:
            for p in (self.kok / "acik").glob("*.json"):
                v = json_oku(p)
                if v and (dt.datetime.now() - dt.datetime.fromisoformat(v["zaman"])).total_seconds() < saniye:
                    cikti.append((v.get("kullanici", "?"), v.get("pc", "?")))
        except (OSError, ValueError, KeyError):
            pass
        return sorted(cikti)

    # ----------------------------------------------------------- yedek
    def _kilit_al(self, kilit: Path) -> bool:
        for _ in range(2):
            try:
                fd = os.open(kilit, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
                os.close(fd)
                return True
            except FileExistsError:
                try:
                    if time.time() - kilit.stat().st_mtime > 3600:   # çökmüş eski kilit
                        kilit.unlink()
                        continue
                except OSError:
                    pass
                return False
            except OSError:
                return False
        return False

    def gunluk_yedek(self, bugun: dt.date | None = None, sakla: int = 14):
        """Günün ilk çağrısı yedek alır (kilitle tek PC). Yedek yolunu ya da None döndürür."""
        gun = (bugun or dt.date.today()).isoformat()
        hedef = self.yedek_dizin / gun
        kilit = self.yedek_dizin / f"{gun}.kilit"
        try:
            self.yedek_dizin.mkdir(parents=True, exist_ok=True)
            if hedef.exists() or not self._kilit_al(kilit):
                return None
        except OSError:
            return None
        try:
            gecici = self.yedek_dizin / f"{gun}.yarim"
            if gecici.exists():
                shutil.rmtree(gecici, ignore_errors=True)
            shutil.copytree(self.ihbar_dizin, gecici, ignore=shutil.ignore_patterns("*.tmp", "*.bozuk"))
            gecici.rename(hedef)
        except OSError:
            return None
        finally:
            try:
                kilit.unlink()
            except OSError:
                pass
        for eski in self._yedek_klasorleri()[sakla:]:
            shutil.rmtree(eski, ignore_errors=True)
        return hedef
