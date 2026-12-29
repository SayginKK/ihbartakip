"""Evrak kontrolü.

Klasör:  <evrak_kok>\\<yıl>\\<ay klasörü>\\OTO HASAR\\<plaka ...>\\EVRAK
         (plaka klasörünün adında 'ilk hasar' gibi ek olabilir; birden fazla eşleşirse seçilen yol
          kayda 'takip.klasor' olarak yazılır ve bir daha sorulmaz)

Zorunlu evrak (onaylanan):
  Trafik: SEHL, SRUH, MEHL, MRUH  + ZABIT veya KTT
  Kasko : SEHL, SRUH              + ZABIT, KTT veya BEYAN'dan biri
  Diğer evraklar zorunlu değil, yalnız var/yok bilgisi. Adet kontrolü yok.
S = sigortalı, M = mağdur.
"""
from __future__ import annotations

import collections
import re
import unicodedata
from pathlib import Path

from . import uyari
from .config import ay_klasoru

_TR = str.maketrans({"ı": "i", "İ": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g",
                     "ü": "u", "Ü": "u", "ö": "o", "Ö": "o", "ç": "c", "Ç": "c"})


def sade(s: str) -> str:
    """Türkçe karakterleri ve büyük/küçük harfi sadeleştirir (İBAN -> iban, İLETİŞİM -> iletisim)."""
    s = unicodedata.normalize("NFKD", s.translate(_TR))
    return "".join(c for c in s if not unicodedata.combining(c)).lower()


def _w(x: str) -> str:
    return rf"(?<![a-z]){x}(?![a-z])"


# Sıra önemli: ilk eşleşen kazanır. (Senin otomatik yükleme tablonun sadeleştirilmiş hali + arşivden öğrenilen adlar.)
# FOTO evrak sayılmaz (WhatsApp/telefon fotoğrafları); EHL ve RUH 'belirsiz' (S mi M mi bilinmiyor) kalır.
TURLER = [
    ("FOTO", r"whatsapp[_ ]image|^(img|pxl|dsc|photo|foto|resim)[-_ ]?\d|doc[-_ ]?\d+[-_ ]wa|\bwa\d{4}|^\d{4}-\d{2}-\d{2}"),
    ("KTT_SORGU", r"ktt[_ ]sorgu"),
    ("SBM_ANA", r"agir[_ ]hasar|trafik[_ ]police|kasko[_ ]police|ktt[_ ]sbm|trafik[_ ]hasar|kasko[_ ]hasar"),
    ("TRAMER", r"tramer|(?<![a-z])sbm(?![a-z])"),
    ("SEHL", _w("sehl?") + r"|\bsig[a-z]*[_ ]eh"),
    ("MEHL", _w("mehl?") + r"|\bmag[a-z]*[_ ]eh"),
    ("SRUH", _w("sruh") + r"|\bsig[a-z]*[_ ]ruh"),
    ("MRUH", _w("mruh") + r"|\bmag[a-z]*[_ ]ruh"),
    ("EHL", r"ehl|ehliyet|surucu[_ ]belge"),
    ("RUH", r"ruh(sat)?|arac[_ ]ruhsat|trafik[_ ]tescil?"),
    ("ZABIT", r"zabit|zabti|zapt|karakol|jandarma|polis[_ ]ifade|polis[_ ]tutana"),
    ("KTT", r"(?<![a-z])k?ktt?(?![a-z])|kaza[_ ]tespit|anlasmali[_ ]kaza"),
    ("TUTANAK", r"tutana[kg]|" + _w("ifade")),                        # hangi tür olduğu belli değil; 'biri yeter' grubunu karşılar
    ("BEYAN", r"beyan"),
    ("VEKALET", r"vekalet|vekil"),
    ("SAGLIK", r"doktor|saglik|hastane|epikriz|adli[_ ]muay|tibbi|olum[_ ]rapor|olum[_ ]belge"),
    ("TAKOGRAF", r"takograf"),
    ("DEGERK", r"degerk|deger[_ ]kayb|rapor[_ ]yok"),
    ("ONEKSPERTIZ", r"on[_ ]ekspertiz"),
    ("ALKOL", r"alkol"),
    ("IBRA", r"ibra"),
    ("PIYASA", r"piyasa|rayic|" + _w("ilan")),
    ("VERGI", r"(?<![a-z])vergi(?![a-z])"),
    ("FAALIYET", r"faal"),
    ("TCK", r"(?<![a-z])tck(?![a-z])|nufus|kimlik|mernis"),
    ("IBAN", r"(?<![a-z])iban(?![a-z])"),
    ("ILETISIM", r"iletisim|telefon|cepno"),
    ("MUTABAKAT", r"(?<![a-z])mutabakat(?![a-z])"),
    ("IRSALIYE", r"irsaliye"),
    ("MASAK", r"masak"),
    ("MESLEK", r"meslek|personel"),
    ("KANTAR", r"kantar"),
    ("TAAHHUT", r"taahh?ut|muvaff?akat"),
    ("SGK", r"sgk"),
    ("IMZA", r"imza"),
    ("SICIL", r"sicil"),
    ("MUAYENE", r"muayene"),
    ("POLICE", r"police|(?<![a-z])pol(?![a-z])"),
]
_DERLI = [(k, re.compile(r)) for k, r in TURLER]

ZORUNLU = {
    "Trafik": {"hepsi": ["SEHL", "SRUH", "MEHL", "MRUH"], "biri": [["ZABIT", "KTT"]]},
    "Kasko": {"hepsi": ["SEHL", "SRUH"], "biri": [["ZABIT", "KTT", "BEYAN"]]},
}
_ATLA = re.compile(r"^\d+\s+-\s+\d|ekran goruntusu|^talep|thumbs\.db|desktop\.ini|^~\$")


def tur_bul(dosya_adi: str):
    ad = sade(Path(dosya_adi).stem)
    for kod, rx in _DERLI:
        if rx.search(ad):
            return kod
    return None


def urun_adi(yazi):
    s = sade(yazi or "")
    if "trafik" in s:
        return "Trafik"
    if "kasko" in s:
        return "Kasko"
    return None


def degerlendir(urun, dosyalar) -> dict:
    bulunan: collections.Counter = collections.Counter()
    tanimsiz = []
    foto = 0
    for ad in dosyalar:
        if _ATLA.search(sade(ad)):
            continue
        kod = tur_bul(ad)
        if kod == "FOTO":
            foto += 1
        elif kod:
            bulunan[kod] += 1
        else:
            tanimsiz.append(ad)
    kural = ZORUNLU.get(urun_adi(urun) or "")
    eksik = []
    if kural:
        eksik = [k for k in kural["hepsi"] if not bulunan[k]]
        for grup in kural["biri"]:
            if not any(bulunan[k] for k in grup) and not bulunan["TUTANAK"]:
                eksik.append(" / ".join(grup))
    durum = "urun_yok" if not kural else ("eksik" if eksik else "tam")
    belirsiz = [k for k in ("EHL", "RUH") if bulunan[k]]     # S/M belli değil, zorunluyu karşılamaz
    return {"durum": durum, "bulunan": dict(bulunan), "eksik": eksik, "tanimsiz": tanimsiz,
            "foto": foto, "belirsiz": belirsiz}


# ------------------------------------------------------------ klasör bulma
def _pl(s: str) -> str:
    return re.sub(r"\s+", " ", s.upper().replace("İ", "I")).strip()


class KlasorIndeksi:
    """<kök>\\<yıl>\\<ay>\\OTO HASAR listelerini bir kez okuyup bellekte tutar."""

    def __init__(self, evrak_kok, yil: int | None = None):
        self.kok = Path(evrak_kok)
        self.yil = yil or dt.date.today().year
        self._onbellek: dict = {}

    def yillar(self) -> list:
        try:
            return sorted((int(p.name) for p in self.kok.iterdir()
                           if re.fullmatch(r"20\d\d", p.name) and p.is_dir()), reverse=True)
        except OSError:
            return [self.yil]

    def _liste(self, yil: int, ay: int) -> list:
        if (yil, ay) not in self._onbellek:
            try:
                d = self.kok / str(yil) / ay_klasoru(ay) / "OTO HASAR"
                self._onbellek[yil, ay] = [p for p in d.iterdir() if p.is_dir()]
            except OSError:
                self._onbellek[yil, ay] = []
        return self._onbellek[yil, ay]

    def bul(self, plaka: str, ay: int | None = None, yil: int | None = None) -> list:
        if not plaka:
            return []
        rx = re.compile("^" + re.escape(_pl(plaka)) + r"(?![0-9A-Z])")
        return [p for y in ([yil] if yil else self.yillar())
                for a in ([ay] if ay else range(12, 0, -1))
                for p in self._liste(y, a) if rx.match(_pl(p.name))]


def _kayit_yili(kayit: dict):
    d = uyari.gelis_tarihi(kayit)
    if d:
        return d.year
    a = str((kayit.get("arsiv") or {}).get("tarih") or "")[:4]
    return int(a) if a.isdigit() else None


def _kayit_ayi(kayit: dict):
    """Önce geliş/atama tarihinin ayı, yoksa arşiv dosyasının tarihinin ayı (ipucu). Boş/None değerlere dayanıklı."""
    d = uyari.gelis_tarihi(kayit)
    if d:
        return d.month
    a = str((kayit.get("arsiv") or {}).get("tarih") or "")        # 2026-12-19T...
    try:
        ay = int(a[5:7]) if len(a) >= 7 and a[4] == "-" else 0
    except ValueError:
        return None
    return ay if 1 <= ay <= 12 else None


def _alt_klasorler(klasor: Path) -> list:
    try:
        return sorted(p.name for p in klasor.iterdir() if p.is_dir())
    except OSError:
        return []


def _evrak_dizin(klasor: Path):
    """'EVRAK' alt klasörü (büyük/küçük harf farkı ve 'evraklar' gibi ekler tolere edilir)."""
    try:
        for p in sorted(klasor.iterdir()):
            if p.is_dir() and sade(p.name).startswith("evrak"):
                return p
    except OSError:
        pass
    return None


def kayit_icin(indeks: KlasorIndeksi, kayit: dict) -> dict:
    """Bir ihbar kaydının evrak durumunu hesaplar.
    durum: klasor_yok | coklu | evrak_klasoru_yok | urun_yok | eksik | tam"""
    secili = ((kayit.get("takip") or {}).get("klasor")) or ""
    adaylar = [Path(secili)] if secili else []
    if not adaylar:
        plaka = kayit.get("plaka", "")
        ay, yil = _kayit_ayi(kayit), _kayit_yili(kayit)
        adaylar = indeks.bul(plaka, ay, yil) if ay else []
        if not adaylar:                      # önce dosyanın yılı, yıl sınırında komşu yıl
            yillar = [yil] if yil else [None]
            if yil and ay and ay <= 2:
                yillar.append(yil - 1)
            if yil and ay and ay >= 11:
                yillar.append(yil + 1)
            for y in yillar:
                adaylar = indeks.bul(plaka, None, y)
                if adaylar:
                    break
    sonuc = {"klasor": None, "adaylar": adaylar, "durum": "klasor_yok",
             "bulunan": {}, "eksik": [], "tanimsiz": []}
    if not adaylar:
        return sonuc
    if len(adaylar) > 1:
        sonuc["durum"] = "coklu"
        return sonuc
    klasor = adaylar[0]
    sonuc["alt_klasorler"] = _alt_klasorler(klasor)       # EVRAK, OLAY, HASAR, EK HASAR, <PLAKA>, SBM ...
    evrak = _evrak_dizin(klasor)
    if evrak is None:
        # Klasör var, evrak klasörü yok: kullanıcıya ait olmayabilir. Zorunlu kural uygulanmaz, sadece listelenir.
        sonuc.update(klasor=klasor, durum="evrak_klasoru_yok")
        return sonuc
    try:
        dosyalar = [p.name for p in evrak.iterdir() if p.is_file()]
    except OSError:
        sonuc.update(klasor=klasor, durum="evrak_klasoru_yok")
        return sonuc
    # Dosya adlarından gerçek tam yolları (kod -> [yol1, yol2, ...]) eşleştir
    dosya_yollari = {}
    for ad in dosyalar:
        if _ATLA.search(sade(ad)):
            continue
        kod = tur_bul(ad)
        if kod and kod != "FOTO":
            dosya_yollari.setdefault(kod, []).append(str(evrak / ad))

    # SBM alt klasörü taraması (01 FIC 48\SBM)
    sbm_dizin = None
    try:
        for p in sorted(klasor.iterdir()):
            if p.is_dir() and sade(p.name) == "sbm":
                sbm_dizin = p
                break
    except OSError:
        pass
    sbm_dosyalar = []
    if sbm_dizin is not None:
        try:
            for p in sorted(sbm_dizin.iterdir()):
                if not p.is_file():
                    continue
                sbm_dosyalar.append(p.name)
                kod = tur_bul(p.name)
                if kod and kod != "FOTO":
                    dosya_yollari.setdefault(kod, []).append(str(p))
        except OSError:
            pass

    urun = (kayit.get("sbm") or {}).get("urun")
    sonuc.update(degerlendir(urun, dosyalar + sbm_dosyalar))
    sonuc["dosya_yollari"] = dosya_yollari
    sonuc["klasor"] = klasor
    return sonuc
