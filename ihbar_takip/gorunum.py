"""Tabloda ve panelde gösterilecek değerlerin hesaplanması (Qt'ye bağlı değil)."""
from __future__ import annotations

import datetime as dt

from . import evrak, uyari
from .config import ALT_DURUM

ALT_AD = dict(ALT_DURUM)
KUTULAR = [("SEHL", "SEHL"), ("SRUH", "SRUH"), ("MEHL", "MEHL"), ("MRUH", "MRUH"),
           ("TUT", "TUTANAK"), ("SBM_ANA", "SBM"), ("DEGERK", "DEĞER K."), ("KTT_SORGU", "KTT SORGU"),
           ("TCK", "TCK"), ("IBAN", "İBAN"), ("ILETISIM", "İLETİŞİM")]
TUTANAK_GRUBU = ("ZABIT", "KTT", "TUTANAK", "BEYAN")
KISA = {"gorulmedi": "Görülmedi", "onrapor": "Ön rapor yok", "kapama": "Kapama","mail": "Mail bekliyor"}
RENK = {1: "#b89b4b", 2: "#b87a4b", 3: "#b05a5e", 4: "#8f3f43"}
SATIR_RENGI = {1: "#fff6d6", 2: "#ffe8d2", 3: "#ffdede", 4: "#ffdede"}


def etkin(k: dict) -> dict:
    """Gösterilecek değerler: kullanıcının düzenlediği (takip.*) varsa o, yoksa SBM'den gelen."""
    t = k.get("takip") or {}
    sbm = k.get("sbm") or {}
    return {"plaka": t.get("plaka") or k.get("plaka", ""),
            "sirket": t.get("sirket") or sbm.get("sirket", ""),
            "urun": t.get("urun") or sbm.get("urun", ""),
            "marka_model": t.get("marka_model") or sbm.get("marka_model", ""),
            "servis": t.get("servis") or sbm.get("servis", ""),
            "telefon": t.get("telefon", ""),
            "adres": t.get("adres") or sbm.get("adres", "")}


FACETLER = [("takip", "Takip durumu"), ("onrapor", "Ön rapor"), ("mail", "Mail"),
            ("evrak", "Evrak durumu"), ("eksik", "Eksik evrak"), ("uyari", "Uyarı"),
            ("sirket", "Sigorta şirketi"), ("urun", "Ürün"), ("ay", "Ay"), ("htip", "Hasar tipi"),
            ("yer", "Araç durumu"), ("avukat", "Avukat"), ("yazdir", "Yazdırma"), ("giris", "Site girişi"),
            ("ofis", "Ofise gelecek")]

EVRAK_AD = {"tam": "Tam", "eksik": "Eksik", "klasor_yok": "Klasör yok", "evrak_klasoru_yok": "EVRAK yok",
            "coklu": "Klasör seçilecek", "urun_yok": "Ürün bilinmiyor", "hata": "Tarama hatası"}


def facetler(k: dict, ev=None, uy=()) -> dict:
    e = etkin(k)
    t = k.get("takip") or {}
    d = uyari.gelis_tarihi(k)
    ay = d.strftime("%Y-%m") if d else ((k.get("arsiv") or {}).get("tarih") or "")[:7]
    alt = t.get("alt") or []
    ret = k.get("durum") == "ret"
    return {"sirket": e["sirket"] or "(bilinmiyor)", "urun": evrak.urun_adi(e["urun"]) or "(bilinmiyor)",
            "ay": ay or "(tarihsiz)", "htip": t.get("htip") or "(yok)", "yer": t.get("yer") or "(yok)",
            "ofis": "Ofise gelecek" if t.get("ofis") else "(değil)",
            "takip": [ALT_AD[a] for a in alt if a in ALT_AD and ALT_AD[a] != "-"] or ["(seçilmemiş)"],
            "onrapor": "Gitti" if any(a >= 5 for a in alt) else "Gitmedi",
            "mail": "Atıldı" if t.get("mail") else "Atılmadı",
            "evrak": "—" if ret else EVRAK_AD.get((ev or {}).get("durum"), "Taranıyor"),
            "eksik": (not ret and (ev or {}).get("eksik")) or ["(yok)"],
            "uyari": [KISA.get(u["kod"], u["kod"]) for u in uy] or ["(yok)"],
            "avukat": "Avukatlı" if t.get("avukatli") else "Avukatsız",
            "yazdir": "Yazdırıldı" if t.get("yazdirildi") else "Yazdırılmadı",
            "giris": "Yapıldı" if t.get("giris") else "Yapılmadı"}


def cok(v) -> list:
    return v if isinstance(v, list) else [v]


def sira_anahtari(k: dict):
    """Sıralama: atama (geliş) tarihi, yoksa arşiv tarihi; eşitse ref no. Büyük = yeni."""
    d = uyari.gelis_tarihi(k)
    if d is None:
        try:
            d = dt.date.fromisoformat(((k.get("arsiv") or {}).get("tarih") or "")[:10])
        except ValueError:
            d = dt.date.min
    return (d, k.get("ref", 0))


def evrak_kutulari(ev, urun):
    """[(etiket, 'ok'|'miss'|'warn'|'na', ipucu)]  ok=var, miss=kırmızı, warn=turuncu, na=gri"""
    if not ev or ev.get("durum") in ("klasor_yok", "evrak_klasoru_yok", "coklu", "hata"):
        return [(ad, "na", ad) for _, ad in KUTULAR]
    kural = evrak.ZORUNLU.get(evrak.urun_adi(urun) or "")
    zorunlu = (set(kural["hepsi"]) | {"TUT"}) if kural else set()
    bulunan = ev.get("bulunan") or {}
    cikti = []
    for kod, ad in KUTULAR:
        if kod == "TUT":
            var = any(bulunan.get(x, 0) for x in TUTANAK_GRUBU)
        else:
            var = bool(bulunan.get(kod, 0))
        if var:
            durum = "ok"
        elif kod == "KTT_SORGU":
            durum = "warn"          # zorunlu değil: yoksa kırmızı değil turuncu
        elif kod in zorunlu or kod in ("SBM_ANA", "DEGERK"):
            durum = "miss"          # SBM ve Değer Kaybı yoksa kırmızı
        else:
            durum = "na"
        cikti.append((ad, durum, f"{ad}: {'var' if var else 'yok'}"))
    return cikti


def evrak_metin(ev, urun) -> str:
    if not ev:
        return "…"
    d = ev.get("durum")
    if d == "klasor_yok":
        return "klasör yok"
    if d == "evrak_klasoru_yok":
        return "EVRAK yok"
    if d == "coklu":
        return "klasör seç"
    if d == "hata":
        return "hata"
    kural = evrak.ZORUNLU.get(evrak.urun_adi(urun) or "")
    if kural:
        toplam = len(kural["hepsi"]) + len(kural["biri"])
        return f"{toplam - len(ev.get('eksik') or [])}/{toplam}"
    return f"{sum((ev.get('bulunan') or {}).values())} dosya"


def _alt_kisa(a: int) -> str:
    ad = ALT_AD.get(a, str(a))
    ad = ad.split(" - ")[-1]
    return ad if len(ad) <= 22 else ad[:21] + "…"


def etiketler(k: dict, uy: list) -> list:
    t = k.get("takip") or {}
    d = k.get("durum")
    cikti = []
    if d == "ret":
        cikti.append(("RET", "#a85c5f"))
    if d == "kapandi":
        cikti.append(("KAPANDI", "#737d8c"))
    if t.get("avukatli"):
        cikti.append(("AVUKATLI", "#7d4447"))
    if t.get("htip"):
        cikti.append((f"{t['htip']} hasar", "#a85c5f" if t["htip"] == "Ağır" else "#737d8c"))
    for u in uy:
        cikti.append((u.get("kisa") or KISA.get(u["kod"], u["kod"]), RENK.get(u["siddet"], "#b05a5e")))
    if d == "kabul" and not t.get("giris") and not k.get("icerik_aktarildi"):
        cikti.append(("Giriş yok", "#8d96a3"))
    return cikti


def atama_metin(k: dict, bugun=None) -> str:
    d = uyari.gelis_tarihi(k)
    if d is not None:
        if k.get("durum") == "ret":
            return f"{d:%d.%m.%Y}\n-"                          # redde gün sayılmaz
        return f"{d:%d.%m.%Y}\n{((bugun or dt.date.today()) - d).days} gün"
    a = ((k.get("arsiv") or {}).get("tarih") or "")[:10]
    if a:
        return f"{a[8:10]}.{a[5:7]}.{a[0:4]}\n(arşiv)"
    return "—"


def arama_metni(k: dict, ev=None) -> str:
    t = k.get("takip") or {}
    e = etkin(k)
    parcalar = [str(k.get("ref", "")), k.get("hasar_no", ""), e["plaka"], e["plaka"].replace(" ", ""),
                e["sirket"], e["urun"], e["marka_model"], e["servis"], e["telefon"], k.get("durum", ""),
                t.get("not", ""), t.get("tramer", ""), "avukatli" if t.get("avukatli") else ""]
    parcalar += [str(v) for v in (k.get("sbm") or {}).values()]
    parcalar += [ALT_AD.get(a, "") for a in t.get("alt") or []]
    return evrak.sade(" ".join(str(p) for p in parcalar))


def hazirla(k: dict, ev=None, bugun=None) -> dict:
    """Bir kaydın tabloda göstermelik tüm hesaplanmış hali."""
    e = etkin(k)
    ret = k.get("durum") == "ret"
    uy = uyari.uyarilar(k, ev, bugun)
    siddet = max((u["siddet"] for u in uy), default=0)
    return {"k": k, "e": e, "ev": ev, "uy": uy, "siddet": siddet, "fav": 0, "facet": facetler(k),
            "kutular": evrak_kutulari(None if ret else ev, e["urun"]),
            "evrak_metin": "—" if ret else evrak_metin(ev, e["urun"]),
            "etiket": etiketler(k, uy), "atama": atama_metin(k, bugun),
            "arama": arama_metni(k, ev), "satir_rengi": SATIR_RENGI.get(siddet)}


SAYAC_ADLARI = [("tum", "Tümü"), ("fav", "★ Favoriler"), ("bugun", "Bugün gelen"), ("uyarili", "Uyarılı"), ("avukat", "Avukatlı"),
                ("eksik", "Evrağı eksik"), ("yazdirilmamis", "Yazdırılmamış"), ("giris", "Girişi yapılmamış"), ("ret", "Reddedilen")]


def sayac_uyar(anahtar: str, h: dict, bugun=None) -> bool:
    k = h["k"]
    t = k.get("takip") or {}
    if k.get("silindi"):
        return False
    d = k.get("durum")
    if anahtar == "ret":
        return d == "ret"
    if d == "ret":
        return False
    if anahtar == "tum":
        return True
    if anahtar == "fav":
        return bool(h.get("fav"))
    if anahtar == "bugun":
        yeni = (k.get("olusturma") or "")[:10] == (bugun or dt.date.today()).isoformat() and not k.get("icerik_aktarildi")
        return uyari.gelis_tarihi(k) == (bugun or dt.date.today()) or yeni
    if anahtar == "uyarili":
        return bool(h["uy"])
    if anahtar == "avukat":
        return bool(t.get("avukatli"))
    if anahtar == "eksik":
        return bool(h["ev"]) and h["ev"].get("durum") == "eksik"
    if anahtar == "giris":
        return d == "kabul" and not t.get("giris") and not k.get("icerik_aktarildi")
    if anahtar == "yazdirilmamis":
        return d == "kabul" and not t.get("yazdirildi") and not k.get("icerik_aktarildi")
    return False


def durum_nokta_rengi(k: dict, bugun=None):
    """Yıldız yanındaki yuvarlak rengi:
    - Kapandı: gri
    - Araştırmaya Alındı (6): mor
    - Ön Rapor (5): yeşil
    - Diğer: gün farkına göre renksizden kırmızıya kademeli
    """
    d = k.get("durum")
    if d == "ret":
        return None
    if d == "kapandi":
        return "#737d8c"
    t = k.get("takip") or {}
    alt = set(t.get("alt") or [])
    if 6 in alt:
        return "#7c3aed"      # Araştırmaya Alındı -> Mor
    if 5 in alt:
        return "#22a06b"      # Ön Rapor -> Yeşil
    gun = uyari.gun_farki(k, bugun)
    if gun is None or gun <= 1:
        return None           # Renksiz
    if gun <= 3:
        return "#e5c85c"      # Açık sarı
    if gun <= 5:
        return "#e5a04b"      # Sarı-turuncu
    if gun <= 7:
        return "#e0703c"      # Turuncu
    if gun <= 9:
        return "#d44b3e"      # Koyu turuncu-kırmızı
    return "#b91c1c"          # 10+ gün -> Kırmızı
