"""Komut satırı aracı (arayüz gelene kadar mantığı denemek için).

  python -m ihbar_takip.cli aktar     arşiv klasörlerinden geçmişi içe aktarır, sorunları ve eksik resimleri listeler
  python -m ihbar_takip.cli kontrol   silinen/bozuk kayıtları bulur ve kurtarır
  python -m ihbar_takip.cli yedek     günün yedeğini alır (zaten alınmışsa atlar)
  python -m ihbar_takip.cli say       toplam ve aylık ihbar sayısı
  python -m ihbar_takip.cli evrak     plaka klasörlerini bulur, evrakları tanır; tanınmayan dosya adlarını listeler

Yolları değiştirmek için: --veri, --ayna, --arsiv, --red, --evrak, --yil
"""
from __future__ import annotations

import argparse
import collections
from pathlib import Path

import re

import shutil

from . import arsiv, config, evrak, uyari
from .depo import Depo


def ay_anahtari(kayit: dict) -> str:
    """Ay, geliş/atama tarihine göre. Yoksa arşiv dosya tarihine göre."""
    d = uyari.gelis_tarihi(kayit)
    if d:
        return d.strftime("%Y-%m")
    return ((kayit.get("arsiv") or {}).get("tarih") or "????-??")[:7]


def main(argv=None) -> int:
    a = config.varsayilan()
    ap = argparse.ArgumentParser(prog="ihbar_takip")
    ap.add_argument("komut", choices=["aktar", "kontrol", "yedek", "say", "evrak", "tasi"])
    ap.add_argument("--veri", default=str(a.veri_kok))
    ap.add_argument("--ayna", default=str(a.ayna_kok))
    ap.add_argument("--arsiv", default=str(a.kabul_arsiv))
    ap.add_argument("--red", default=str(a.red_arsiv))
    ap.add_argument("--evrak", default=str(a.evrak_kok))
    ap.add_argument("--yil", type=int, default=2026)
    p = ap.parse_args(argv)
    depo = Depo(p.veri, p.ayna)

    if p.komut == "aktar":
        kabul, s1 = arsiv.tara(p.arsiv)
        red, s2 = arsiv.tara(p.red) if Path(p.red).is_dir() else ({}, [])
        y1, g1 = arsiv.arsivden_aktar(depo, kabul, "kabul")
        y2, g2 = arsiv.arsivden_aktar(depo, red, "ret")
        print(f"Kabul arşivi: {len(kabul)} ihbar ({y1} yeni, {g1} güncellendi)")
        print(f"Red arşivi:   {len(red)} ihbar ({y2} yeni, {g2} güncellendi)")
        for dosya, neden in s1 + s2:
            print(f"  SORUN: {dosya}  ->  {neden}")
        k = arsiv.resim_kontrol(depo, kabul, red)
        print(f"Kaydı var, resmi yok: {k['kayit_var_resim_yok']}")
    elif p.komut == "kontrol":
        sonuc = depo.otomatik_kurtar()
        print(f"{len(sonuc)} ihbar kurtarıldı" if sonuc else "Eksik kayıt yok")
        for ref, kaynak in sonuc:
            print(f"  {ref}  <-  {kaynak}")
        print(f"Sunucuya aktarılmayı bekleyen: {depo.bekleyen_sayisi()}")
    elif p.komut == "yedek":
        h = depo.gunluk_yedek()
        print(f"Yedek alındı: {h}" if h else "Bugünün yedeği zaten var (ya da başka PC alıyor)")
    elif p.komut == "say":
        tum = depo.tum()
        durum = collections.Counter(k.get("durum") for k in tum.values() if not k.get("silindi"))
        print(f"Toplam: {sum(durum.values())}  " + "  ".join(f"{d}: {n}" for d, n in sorted(durum.items())))
        aylik = collections.defaultdict(collections.Counter)
        for k in tum.values():
            if not k.get("silindi"):
                aylik[ay_anahtari(k)][k.get("durum")] += 1
        for ay in sorted(aylik):
            print(f"  {ay}: " + "  ".join(f"{d}: {n}" for d, n in sorted(aylik[ay].items())))
    elif p.komut == "tasi":      # eski "Sbm kabul ihbarları" klasörünü Takip\SBM içine taşır
        eski = Path(p.arsiv).parent.parent / "Sbm kabul ihbarları"
        hedef = Path(p.arsiv)
        hedef.mkdir(parents=True, exist_ok=True)
        tasinan = atlanan = 0
        for f in (list(eski.iterdir()) if eski.is_dir() else []):
            if (hedef / f.name).exists():
                atlanan += 1
                continue
            shutil.move(str(f), str(hedef / f.name))
            tasinan += 1
        print(f"{eski}  ->  {hedef}\n{tasinan} dosya taşındı, {atlanan} dosya zaten vardı (atlandı)")
    elif p.komut == "evrak":
        evrak_raporu(depo, p.evrak, p.yil)
    return 0


def evrak_raporu(depo, evrak_kok, yil) -> None:
    ind = evrak.KlasorIndeksi(evrak_kok, yil)
    durumlar = collections.Counter()
    yok, coklu = [], []
    tanimsiz = collections.Counter()
    turler = collections.Counter()
    foto = belirsiz = 0
    for ref, k in sorted(depo.tum().items()):
        if k.get("silindi") or k.get("durum") != "kabul":
            continue
        s = evrak.kayit_icin(ind, k)
        durumlar[s["durum"]] += 1
        if s["durum"] == "klasor_yok":
            yok.append(f"{ref} ({k.get('plaka')})")
        elif s["durum"] == "coklu":
            coklu.append(f"{ref} ({k.get('plaka')}): " + " | ".join(p.name for p in s["adaylar"]))
        for kod in s["bulunan"]:
            turler[kod] += 1
        foto += s.get("foto", 0)
        belirsiz += 1 if s.get("belirsiz") else 0
        for ad in s["tanimsiz"]:
            tanimsiz[re.sub(r"\d+", "#", evrak.sade(ad))] += 1
    print("Durumlar:", dict(durumlar))
    print("Bulunan evrak türleri (kaç ihbarda):", dict(turler.most_common()))
    print(f"Fotoğraf (evrak sayılmayan) dosya: {foto}   Genel ehliyet/ruhsat 'belirsiz' ihbar: {belirsiz}")
    print(f"Klasörü bulunamayan {len(yok)} ihbar (ilk 25): {yok[:25]}")
    if coklu:
        print(f"Birden fazla klasör eşleşen {len(coklu)} ihbar (ilk 10):")
        for c in coklu[:10]:
            print("  ", c)
    print("Tanınmayan dosya adları (en sık 40):")
    for ad, n in tanimsiz.most_common(40):
        print(f"  {n:4d}  {ad}")


if __name__ == "__main__":
    raise SystemExit(main())
