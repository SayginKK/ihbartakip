"""Süre uyarıları (takvim günü, eksper atama tarihinden itibaren).

  2. gün : araç görülmediyse uyarı
  3. gün : ön rapor gitmediyse uyarı
  10. gün: görülmemiş ya da evraksızsa 'talepsiz kapama' uyarısı
Avukatlı dosyalarda uyarılar ayrıca vurgulanır (şiddet +1).
Arşivden içe aktarılan eski kayıtlarda (atama tarihi yok) uyarı verilmez.
"""
from __future__ import annotations

import datetime as dt


def _tarih(t):
    try:
        return dt.datetime.strptime(t, "%d.%m.%Y").date()
    except (ValueError, TypeError):
        return None


def gelis_tarihi(kayit: dict):
    """Dosyanın geliş (atama) tarihi: önce kullanıcının girdiği (takip.gelis), yoksa SBM atama tarihi."""
    return _tarih((kayit.get("takip") or {}).get("gelis")) or _tarih((kayit.get("sbm") or {}).get("atama_tarihi"))


atama_tarihi = gelis_tarihi


def gun_farki(kayit: dict, bugun=None):
    a = atama_tarihi(kayit)
    return None if a is None else ((bugun or dt.date.today()) - a).days


def mail_gun(kayit: dict, bugun=None):
    d = _tarih((kayit.get("takip") or {}).get("mail"))
    return None if d is None else max(0, ((bugun or dt.date.today()) - d).days)


def uyarilar(kayit: dict, evrak_sonuc=None, bugun=None) -> list:
    """[{'kod','metin','siddet'}]  siddet: 1 sarı, 2 turuncu, 3 kırmızı (avukatlıda +1)"""
    if kayit.get("durum") != "kabul" or kayit.get("silindi"):
        return []
    t = kayit.get("takip") or {}
    cikti = []
    n = gun_farki(kayit, bugun)
    if n is not None and not kayit.get("liste_aktarildi"):
        alt = set(t.get("alt") or [])
        goruldu = 1 in alt or bool(t.get("gord"))
        evraksiz = bool(evrak_sonuc) and evrak_sonuc.get("durum") in ("eksik", "klasor_yok")
        if n >= 2 and not goruldu:
            cikti.append({"kod": "gorulmedi", "metin": f"Araç görülmedi ({n}. gün)", "siddet": 1})
        if n >= 3 and not any(a >= 5 for a in alt):
            cikti.append({"kod": "onrapor", "metin": f"Ön rapor gitmedi ({n}. gün)", "siddet": 2})
        if n >= 10 and (not goruldu or evraksiz):
            cikti.append({"kod": "kapama", "metin": f"Talepsiz kapama zamanı ({n}. gün)", "siddet": 3})
    m = mail_gun(kayit, bugun)
    if m is not None and m >= 2:
        cikti.append({"kod": "mail", "kisa": f"Mail {m}. gün", "metin": f"Mail atılalı {m}. gün", "siddet": 3 if m >= 5 else 1})
    if t.get("avukatli"):
        for u in cikti:
            u["siddet"] += 1
            u["metin"] = "AVUKATLI: " + u["metin"]
    return cikti