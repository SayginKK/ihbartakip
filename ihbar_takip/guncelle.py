"""Kaynak klasördeki sürüm yeniyse dosyaları yereline kopyalar. Çıkış 10 = güncellendi."""
import shutil
from pathlib import Path

KOK = Path(__file__).resolve().parent.parent


def surum(kl: Path) -> tuple:
    try:
        return tuple(int(x) for x in (kl / "surum.txt").read_text(encoding="utf-8-sig").strip().split("."))
    except (OSError, ValueError):
        return (0,)


def main() -> int:
    try:
        kaynak = Path((KOK / "kaynak.txt").read_text(encoding="oem").strip())
        if surum(kaynak) <= surum(KOK):
            return 0
        shutil.copytree(kaynak, KOK, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", ".git", "kaynak.txt", "surum.txt"))
        shutil.copy2(kaynak / "surum.txt", KOK / "surum.txt")   # en son: yarım kalırsa tekrar dener
    except (OSError, LookupError):
        return 0                                                  # sunucu yoksa eski sürümle aç
    return 10


if __name__ == "__main__":
    raise SystemExit(main())