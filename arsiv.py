"""'Sbm kabul ihbarları' arşivi: dosya adından kayıt çıkarma ve içe aktarma.

Dosya adı biçimi:  <ref no> - <plaka> - <hasar dosya no>.<uzantı>
Örnek:             410002 - 46 FY 607 - 1009666.png
                   429673 - 01 ABM 084 - 2026 T 65698.jpg   (hasar no boşluklu olabilir)
"""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

UZANTILAR = {".png", ".jpg", ".jpeg", ".pdf"}
_PLAKA = re.compile(r"^(\d{1,3})([A-Z]{1,3})(\d{2,4})$")


def plaka_duzelt(ham: str) -> str:
    """'006 - PYP03' -> '06 PYP 03', '27pc048' -> '27 PC 048'"""
    s = ham.upper().replace("İ", "I")
    kompakt = re.sub(r"[^A-Z0-9]", "", s)
    m = _PLAKA.match(kompakt)
    if m:
        return f"{int(m.group(1)):02d} {m.group(2)} {m.group(3)}"
    return re.sub(r"\s+", " ", ham.strip().upper())


def dosya_adi_coz(ad: str):
    """(sözlük, '') ya da (None, neden) döndürür."""
    p = Path(ad)
    if p.suffix.lower() not in UZANTILAR:
        return None, "uzantı"
    govde = re.sub(r"\s*\(\d+\)$", "", p.stem).strip()   # Windows'un ' (1)' eki
    parcalar = [x.strip() for x in re.split(r"\s+-\s+", govde)]
    if len(parcalar) < 3:
        return None, "biçim: 'ref - plaka - hasar no' değil"
    if not parcalar[0].isdigit():
        return None, "ref no sayı değil"
    hasar = " - ".join(parcalar[2:]).strip()
    if not hasar:
        return None, "hasar no boş"
    return {"ref": int(parcalar[0]), "plaka": plaka_duzelt(parcalar[1]), "hasar_no": hasar}, ""


def tara(klasor, alt_klasorler: bool = False):
    """Klasörü tarar. (kayıtlar {ref: {...}}, sorunlar [(dosya, neden)]) döndürür."""
    klasor = Path(klasor)
    kayit: dict = {}
    sorunlar: list = []
    if not klasor.is_dir():
        return kayit, [("(klasör)", "klasör bulunamadı")]
    adaylar = klasor.rglob("*") if alt_klasorler else klasor.iterdir()
    for yol in sorted(adaylar):
        if not yol.is_file():
            continue
        veri, neden = dosya_adi_coz(yol.name)
        if veri is None:
            # Thumbs.db gibi alakasız dosyaları sessizce atla, ihbar gibi görünenleri bildir
            if re.match(r"\d+\s+-", yol.name):
                sorunlar.append((yol.name, neden))
            continue
        tarih = dt.datetime.fromtimestamp(yol.stat().st_mtime).isoformat(timespec="seconds")
        k = kayit.get(veri["ref"])
        if k is None:
            kayit[veri["ref"]] = {**veri, "dosyalar": [yol.name], "tarih": tarih}
        else:
            k["dosyalar"].append(yol.name)
            k["tarih"] = min(k["tarih"], tarih)
            if k["plaka"] != veri["plaka"] or k["hasar_no"] != veri["hasar_no"]:
                sorunlar.append((yol.name, f"aynı ref no farklı plaka/hasar no ({k['plaka']} / {k['hasar_no']})"))
    return kayit, sorunlar


def arsivden_aktar(depo, kayit: dict, durum: str):
    """Arşiv kayıtlarından eksik olanları 'iskelet kayıt' olarak ekler.
    Var olan kaydın durumunu/içeriğini bozmaz, yalnız arşiv bilgisini ekler.
    (yeni_sayisi, guncellenen_sayisi) döndürür."""
    yeni = guncel = 0
    for ref, k in kayit.items():
        var = depo.getir(ref)
        degisim = {"arsiv.dosyalar": k["dosyalar"], "arsiv.tarih": k["tarih"]}
        if var is None:
            degisim.update({"plaka": k["plaka"], "hasar_no": k["hasar_no"],
                            "durum": durum, "icerik_aktarildi": True})
            depo.kaydet(ref, degisim, kaynak="arsiv")
            yeni += 1
        else:
            if not var.get("plaka"):
                degisim["plaka"] = k["plaka"]
            if not var.get("hasar_no"):
                degisim["hasar_no"] = k["hasar_no"]
            onceki_v = var.get("v", 0)
            if depo.kaydet(ref, degisim, kaynak="arsiv").get("v", 0) != onceki_v:
                guncel += 1
    return yeni, guncel


def resim_kontrol(depo, *arsiv_kayitlari):
    """Kayıt var resim yok / resim var kayıt yok karşılaştırması."""
    resimli = set()
    for a in arsiv_kayitlari:
        resimli |= set(a)
    kayitli = {r for r, k in depo.tum().items()
               if not k.get("silindi") and k.get("durum") in ("kabul", "ret", "kapandi")}
    return {"kayit_var_resim_yok": sorted(kayitli - resimli),
            "resim_var_kayit_yok": sorted(resimli - set(depo.tum()))}
