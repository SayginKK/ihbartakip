"""Ek yönetici özellikleri + duyuru alma (duyuru herkeste çalışır)."""
import collections
import csv
import datetime as dt
import json
import re
import shutil
from pathlib import Path

from PySide6 import QtCore, QtWidgets

from . import yonetici
from .depo import atomik_yaz, json_oku, simdi


def _goster(w, baslik, metin):
    d = QtWidgets.QDialog(w)
    d.setWindowTitle(baslik)
    d.resize(760, 520)
    v = QtWidgets.QVBoxLayout(d)
    t = QtWidgets.QPlainTextEdit(metin or "Kayıt yok")
    t.setReadOnly(True)
    v.addWidget(t)
    d.exec()


def _sec(w, baslik, liste):
    s, tamam = QtWidgets.QInputDialog.getItem(w, baslik, "Seç:", liste, 0, False)
    return s if tamam else None


def _secili(w):
    if w.sec not in w.tum:
        w.bilgi("Önce bir ihbar seç")
        return None
    w.kayit_zamani.stop()
    w.panel_kaydet()
    return w.sec


def _olaylar(w):
    for yol in sorted(w.depo.log_dizin.glob("*.jsonl")):
        try:
            satirlar = yol.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for s in satirlar:
            try:
                yield json.loads(s)
            except ValueError:
                pass


def _satir(o):
    ne = o.get("dosya") or ", ".join(f"{a.replace('takip.', '')}={v}" for a, v in (o.get("degisiklik") or {}).items())
    return (f"{o.get('ts', '')[:16].replace('T', ' ')}  {o.get('kullanici', '?')} ({o.get('pc', '?')})  "
            f"{o.get('ref', '')}  {o.get('olay', '')}: {ne[:200]}")


def gecmis(w):
    ref = _secili(w)
    if ref:
        _goster(w, f"Geçmiş · {ref}", "\n".join(_satir(o) for o in _olaylar(w) if o.get("ref") == ref))


def rapor(w):
    gun, tamam = QtWidgets.QInputDialog.getInt(w, "İşlem raporu", "Son kaç gün?", 1, 1, 365)
    if not tamam:
        return
    bas = (dt.date.today() - dt.timedelta(days=gun - 1)).isoformat()
    ol = [o for o in _olaylar(w) if o.get("ts", "") >= bas]
    say = collections.Counter(o.get("kullanici", "?") for o in ol)
    ozet = "\n".join(f"{k}: {n} işlem, {len({o['ref'] for o in ol if o.get('kullanici') == k})} dosya"
                     for k, n in say.most_common())
    _goster(w, "İşlem raporu", ozet + "\n\n" + "\n".join(_satir(o) for o in reversed(ol[-1000:])))


def disa_aktar(w):
    yol, _ = QtWidgets.QFileDialog.getSaveFileName(w, "Excel için kaydet", f"ihbarlar_{dt.date.today()}.csv", "CSV (*.csv)")
    if not yol:
        return
    try:
        with open(yol, "w", encoding="utf-8-sig", newline="") as f:
            c = csv.writer(f, delimiter=";")
            c.writerow(["SBM no", "Dosya no", "Plaka", "Durum", "Şirket", "Ürün", "Servis", "Atama", "Not"])
            for ref, h in sorted(w.hazir.items()):
                k, e = h["k"], h["e"]
                if k.get("silindi"):
                    continue
                satir = [ref, k.get("hasar_no", ""), e["plaka"], k.get("durum", ""), e["sirket"], e["urun"], e["servis"],
                         h["atama"].replace("\n", " "), (k.get("takip") or {}).get("not", "")]
                c.writerow([("'" + x) if isinstance(x, str) and x.startswith(("=", "+", "-", "@")) else x for x in satir])
        w.bilgi(f"Kaydedildi: {yol}")
    except OSError as ex:
        w.bilgi(f"Kaydedilemedi: {ex}")


def durum_degistir(w):
    ref = _secili(w)
    if not ref:
        return
    adlar = {"Kabul": "kabul", "Ret": "ret", "Kapandı": "kapandi", "Bekliyor": "bekliyor"}
    s = _sec(w, "Durum değiştir", list(adlar))
    if s:
        w.depo.kaydet(ref, {"durum": adlar[s]})
        yonetici._tazele(w, ref)


def yedek_al(w):
    hedef = w.depo.yedek_dizin / f"elle_{dt.datetime.now():%Y-%m-%d_%H%M%S}"
    try:
        shutil.copytree(w.depo.ihbar_dizin, hedef, ignore=shutil.ignore_patterns("*.tmp", "*.bozuk"))
        w.bilgi(f"Yedek alındı: {hedef.name}")
    except OSError as ex:
        w.bilgi(f"Yedek alınamadı: {ex}")


def yedekten_don(w):
    ref = _secili(w)
    if not ref:
        return
    yedekler = sorted((p.parent.name for p in w.depo.yedek_dizin.glob(f"*/{ref}.json")),
                      key=lambda a: a.replace("elle_", ""), reverse=True)
    if not yedekler:
        return w.bilgi("Bu dosyanın yedeği yok")
    s = _sec(w, "Yedekten geri yükle", yedekler)
    if not s or not yonetici._sor(w, "Geri yükle", f"{ref} dosyası {s} haline dönsün mü?"):
        return
    eski = json_oku(w.depo.yedek_dizin / s / f"{ref}.json")
    if not eski:
        return w.bilgi("Yedek okunamadı")
    d = {a: eski[a] for a in ("plaka", "hasar_no", "durum", "silindi") if a in eski}
    yeni_t, eski_t = (w.tum[ref].get("takip") or {}), (eski.get("takip") or {})
    for a, v in yeni_t.items():
        d[f"takip.{a}"] = "" if isinstance(v, str) else [] if isinstance(v, list) else None
    d.update({f"takip.{a}": v for a, v in eski_t.items()})
    w.depo.kaydet(ref, d)
    yonetici._tazele(w, ref)
    w.panel_doldur(ref)


def evrak_geri(w):
    ref = _secili(w)
    if not ref:
        return
    dosyalar = sorted((w.depo.kok / "silinen_evrak" / str(ref)).glob("*"), reverse=True)
    if not dosyalar:
        return w.bilgi("Bu dosyada silinmiş evrak yok")
    s = _sec(w, "Silinen evrakı geri getir", [p.name for p in dosyalar])
    if not s:
        return
    kaynak = w.depo.kok / "silinen_evrak" / str(ref) / s
    ad = re.sub(r"^\d{8}_\d{6}_\d+_", "", s)
    yollar = [Path(o["dosya"]) for o in _olaylar(w)
              if o.get("olay") == "evrak_sil" and o.get("ref") == ref and Path(o.get("dosya", "")).name == ad]
    if not yollar:
        return w.bilgi("Eski yeri bulunamadı")
    hedef = yollar[-1]
    if hedef.exists():
        return w.bilgi(f"Aynı adda dosya var: {ad}")
    try:
        hedef.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(kaynak), str(hedef))
        w.bilgi(f"Geri getirildi: {hedef}")
        w.isci.iste([(ref, w._ozet(w.tum[ref]))], True)
    except OSError as ex:
        w.bilgi(f"Getirilemedi: {ex}")


def yoneticiler(w):
    yol = w.depo.kok / "yonetici.json"
    pc = (json_oku(yol) or {}).get("pc", [])
    acik = {v["pc"] for p in (w.depo.kok / "acik").glob("*.json") if (v := json_oku(p)) and v.get("pc")}
    liste = [f"Çıkar: {p}" for p in pc if p != w.depo.pc] + [f"Ekle: {p}" for p in sorted(acik - set(pc))]
    if not liste:
        return w.bilgi("Eklenecek açık PC ya da çıkarılacak yönetici yok")
    s = _sec(w, "Yönetici bilgisayarlar", liste)
    if not s:
        return
    islem, ad = s.split(": ", 1)
    pc = pc + [ad] if islem == "Ekle" else [p for p in pc if p != ad]
    try:
        atomik_yaz(yol, {"pc": pc})
        w.bilgi(f"{s} (o bilgisayarda program yeniden açılınca geçerli)")
    except OSError as ex:
        w.bilgi(f"Yazılamadı: {ex}")


def duyuru(w):
    metin, tamam = QtWidgets.QInputDialog.getText(w, "Duyuru", "Açık programlara mesaj:")
    if tamam and metin.strip():
        try:
            atomik_yaz(w.depo.kok / "duyuru.json", {"id": simdi(), "metin": metin.strip(), "kim": w.depo.kullanici})
        except OSError as ex:
            w.bilgi(f"Gönderilemedi: {ex}")


def kur(w):
    yol = w.depo.kok / "duyuru.json"
    son = [(json_oku(yol) or {}).get("id")]

    def bak():
        v = json_oku(yol)
        if v and v.get("id") != son[0]:
            son[0] = v.get("id")
            QtWidgets.QMessageBox.information(w, f"Duyuru · {v.get('kim', '')}", v.get("metin", ""))

    zaman = QtCore.QTimer(w)
    zaman.timeout.connect(bak)
    zaman.start(10_000)

    if not w.ana_pc:
        return
    for dugme in w.findChildren(QtWidgets.QPushButton):
        menu = dugme.menu() if "Yönetici" in dugme.text() else None
        if menu:
            menu.addSeparator()
            for ad, fn in (("Seçili dosyanın geçmişi", gecmis), ("İşlem raporu", rapor),
                           ("Seçili dosyanın durumunu değiştir", durum_degistir),
                           ("Seçili dosyayı yedekten geri yükle", yedekten_don),
                           ("Silinen evrakı geri getir", evrak_geri), ("Şimdi yedek al", yedek_al),
                           ("Excel'e aktar (CSV)", disa_aktar), ("Duyuru gönder", duyuru),
                           ("Yönetici bilgisayarlar", yoneticiler)):
                menu.addAction(ad).triggered.connect(lambda _=False, f=fn: f(w))
            break
