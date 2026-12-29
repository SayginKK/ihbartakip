"""<kök>\\<yıl>\\<ay>\\GÜNLÜK FOTOĞRAFLAR\\<gün>\\<plaka> klasörlerini bulur ve kopyalar."""
import datetime as dt
import re
import shutil
from pathlib import Path

from . import evrak, uyari
from .config import ay_klasoru


def bul(kok, kayit: dict, plaka: str) -> list:
    pl = evrak._pl(plaka or "").replace(" ", "")
    if not pl:
        return []
    rx = re.compile("^" + r"\s*".join(map(re.escape, pl)) + r"(?![0-9A-Z])")
    d = uyari.gelis_tarihi(kayit) or dt.date.today()
    sonuc = []
    for fark in (-1, 0, 1):
        n = d.year * 12 + d.month - 1 + fark
        try:
            for ana in (Path(kok) / str(n // 12) / ay_klasoru(n % 12 + 1)).iterdir():
                if ana.is_dir() and evrak.sade(ana.name).startswith("gunluk fotograf"):
                    for gun in ana.iterdir():
                        if gun.is_dir():
                            sonuc += [p for p in gun.iterdir() if p.is_dir() and rx.match(evrak._pl(p.name))]
        except OSError:
            continue
    return sonuc


def eksikler(kaynaklar: list, hedef) -> list:
    """Dosya klasöründe adı da boyutu da olmayan fotoğraflar: [(klasör, dosya)]"""
    adlar, boyutlar = set(), set()
    if hedef:
        for f in Path(hedef).rglob("*"):
            if f.is_file():
                adlar.add(f.name.lower()); boyutlar.add(f.stat().st_size)
    return [(k, f) for k in kaynaklar for f in k.rglob("*")
            if f.is_file() and f.name.lower() not in ("thumbs.db", "desktop.ini")
            and f.name.lower() not in adlar and f.stat().st_size not in boyutlar]


def aktar(kaynaklar: list, hedef) -> int:
    sayi = 0
    for k, f in eksikler(kaynaklar, hedef):
        ad = k.name if len(kaynaklar) == 1 else f"{k.name} - {k.parent.name}"
        h = Path(hedef) / ad / f.relative_to(k)
        if not h.exists():
            h.parent.mkdir(parents=True, exist_ok=True)
            gecici = h.with_name(h.name + ".tmp")
            shutil.copy2(f, gecici)
            gecici.replace(h)
            sayi += 1
    return sayi