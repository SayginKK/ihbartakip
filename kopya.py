"""Tampermonkey'in panoya yazdığı 'IHBAR|v1|{json}' verisini işler.

Birleştirme kuralı (kararlaştırılan):
  - sbm bölümü her kopyada güncellenir.
  - takip alanlarında sayfadaki değer DOLUYSA ve farklıysa o kazanır; boşsa programdaki korunur.
  - SBM'deki alt durum, programdaki çoklu durum listesine EKLENİR (var olanlar silinmez).
  - servis adında 'AVUKAT' geçiyorsa (servis adı değişmişse) avukatlı işareti konur.
"""
from __future__ import annotations

import datetime as dt
import json

ONEK = "IHBAR|v1|"
TAKIP_ALANLARI = ("htip", "yer", "ofis", "gord", "tramer", "not", "servis", "telefon")

_DURUM = {"kabul edildi": "kabul", "kabul": "kabul",
          "ret": "ret", "red": "ret", "reddedildi": "ret", "reddedilmiş": "ret",
          "kapandı": "kapandi", "kapandi": "kapandi"}


def pano_coz(metin):
    """Geçerli ihbar verisi ise sözlük, değilse None (normal kopyalanan şeylere dokunmaz)."""
    if not metin or not metin.startswith(ONEK):
        return None
    try:
        veri = json.loads(metin[len(ONEK):])
    except ValueError:
        return None
    if not isinstance(veri, dict) or not str(veri.get("ref", "")).isdigit():
        return None
    return veri


def durum_kodu(yazi):
    return _DURUM.get((yazi or "").strip().lower())


def kopya_degisiklikleri(kayit, payload: dict) -> dict:
    mevcut_takip = ((kayit or {}).get("takip")) or {}
    d: dict = {}
    for k, v in (payload.get("sbm") or {}).items():
        d[f"sbm.{k}"] = v
    for alan in ("plaka", "hasar_no"):
        if payload.get(alan):
            d[alan] = payload[alan]
    durum = durum_kodu(payload.get("yeni_durum"))
    if durum:
        d["durum"] = durum
    d["liste_aktarildi"] = False          # butonla gelen kayıt artık gerçek takip altında
    d["icerik_aktarildi"] = False
    takip = payload.get("takip") or {}
    for k in TAKIP_ALANLARI:
        v = takip.get(k)
        if v and v != mevcut_takip.get(k):
            d[f"takip.{k}"] = v
    # SBM'deki alt durum bilerek alınmıyor: takip durumlarını kullanıcı kendisi seçer
    servis = takip.get("servis") or ""
    if servis and "AVUKAT" in servis.upper().replace("İ", "I") and servis != mevcut_takip.get("servis"):
        d["takip.avukatli"] = True
    if durum == "ret":
        if takip.get("ret_aciklama"):
            d["ret.aciklama"] = takip["ret_aciklama"]
        d["ret.tarih"] = dt.date.today().isoformat()
    return d


def kopyayi_isle(depo, payload: dict, ts=None):
    ref = int(payload["ref"])
    kayit = depo.getir(ref)
    return depo.kaydet(ref, kopya_degisiklikleri(kayit, payload), kaynak="kopya", ts=ts)


LISTE_ONEK = "IHBARLISTE|v1|"


def liste_coz(metin):
    """SBM liste sayfasından toplu gelen ihbarlar: [{ref, plaka, hasar_no, durum, sbm{}, takip{}}] ya da None."""
    if not metin or not metin.startswith(LISTE_ONEK):
        return None
    try:
        veri = json.loads(metin[len(LISTE_ONEK):])
    except ValueError:
        return None
    if not isinstance(veri, list):
        return None
    return [r for r in veri if isinstance(r, dict) and str(r.get("ref", "")).isdigit()]


def liste_isle(depo, kayitlar, ts=None):
    """Yeni ihbar açar; var olanda SBM bilgisini günceller, takip alanlarını yalnız boşsa doldurur.
    Listeden gelenler 'liste_aktarildi' olur: süre uyarısı vermez (butonla kopyalanınca takip başlar). (yeni, güncellenen)"""
    yeni = guncel = 0
    for r in kayitlar:
        ref = int(r["ref"])
        var = depo.getir(ref)
        t = (var or {}).get("takip") or {}
        d = {f"sbm.{k}": v for k, v in (r.get("sbm") or {}).items() if v}
        for alan in ("plaka", "hasar_no"):
            if r.get(alan) and not (var or {}).get(alan):
                d[alan] = r[alan]
        if var is None or var.get("durum") == "bekliyor":
            d["durum"] = durum_kodu(r.get("durum")) or "bekliyor"
        for k, v in (r.get("takip") or {}).items():
            if v and not t.get(k):
                d[f"takip.{k}"] = v
        if var is None:
            d["icerik_aktarildi"] = True
            d["liste_aktarildi"] = True
        onceki = (var or {}).get("v", 0)
        if d and depo.kaydet(ref, d, kaynak="liste", ts=ts).get("v", 0) != onceki:
            if var is None:
                yeni += 1
            else:
                guncel += 1
    return yeni, guncel
