"""İndirilenler'e düşen ihbar resimlerini SBM arşivine taşır."""
import os
import re
import shutil
import sys
import time
from pathlib import Path

from . import arsiv, gorunum


def klasor() -> Path:
    if sys.platform.startswith("win"):
        try:
            import winreg
            anahtar = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, anahtar) as k:
                yol = winreg.QueryValueEx(k, "{374DE290-123F-4565-9164-39C4925E467B}")[0]
            return Path(os.path.expandvars(yol))
        except OSError:
            pass
    return Path.home() / "Downloads"


def _sade_plaka(p) -> str:
    return arsiv.plaka_duzelt(p or "").replace(" ", "")


def tasi(kaynak: Path, tum: dict, kabul, red) -> list:
    """Kayıtlı ihbarla (ref + plaka) eşleşen resimleri taşır: [(ref, dosya adı)]"""
    sonuc = []
    try:
        dosyalar = list(Path(kaynak).iterdir())
    except OSError:
        return sonuc
    for p in dosyalar:
        veri, _ = arsiv.dosya_adi_coz(p.name)
        k = tum.get(veri["ref"]) if veri else None
        if not k or _sade_plaka(veri["plaka"]) not in (
                _sade_plaka(k.get("plaka")), _sade_plaka(gorunum.etkin(k)["plaka"])):
            continue
        try:
            st = p.stat()
            if not st.st_size or time.time() - st.st_mtime < 2:     # hâlâ yazılıyor olabilir
                continue
            hedef_kl = Path(red if k.get("durum") == "ret" else kabul)
            hedef_kl.mkdir(parents=True, exist_ok=True)
            ad = re.sub(r"\s*\(\d+\)$", "", p.stem) + p.suffix.lower()
            hedef = hedef_kl / ad
            if hedef.exists() and hedef.stat().st_mtime > st.st_mtime:
                continue                                            # arşivdeki daha yeni
            gecici = hedef_kl / (ad + ".tmp")
            shutil.copy2(p, gecici)
            os.replace(gecici, hedef)
            p.unlink()
        except OSError:
            continue                                                # sonraki turda tekrar dener
        sonuc.append((veri["ref"], ad))
    return sonuc