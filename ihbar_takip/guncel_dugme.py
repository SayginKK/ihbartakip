"""Dakikada bir kaynak klasörün sürümüne bakar; yeniyse 'Güncelle' düğmesi gösterir."""
import subprocess
from pathlib import Path

from PySide6 import QtCore, QtWidgets

from .guncelle import surum

KOK = Path(__file__).resolve().parent.parent


def yeni_surum():
    """Kaynakta daha yeni sürüm varsa '1.0.1' gibi, yoksa ''."""
    try:
        kaynak = Path((KOK / "kaynak.txt").read_text(encoding="oem").strip())
        yeni = surum(kaynak)
        return ".".join(map(str, yeni)) if yeni > surum(KOK) else ""
    except (OSError, LookupError, ValueError):
        return ""


def _guncelle(w):
    w.close()                                   # yazılan not kaydedilir
    app = QtWidgets.QApplication.instance()
    if getattr(app, "_kilit", None):
        app._kilit.unlock()
    subprocess.Popen(["cmd", "/c", str(KOK / "Baslat.bat")],
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    app.quit()


def kur(w):
    dugme = QtWidgets.QPushButton()
    dugme.setStyleSheet("background: #e8791e; color: #ffffff; border: none; font-weight: 700; padding: 3px 10px;")
    dugme.clicked.connect(lambda _=False: _guncelle(w))
    w.statusBar().addPermanentWidget(dugme)
    dugme.hide()

    def goster(v):
        if isinstance(v, str):
            dugme.setText(f"⬆ Yeni sürüm {v} · Güncelle")
            dugme.setVisible(bool(v))

    def bak():
        w._arka(yeni_surum, goster)             # ağ yavaşsa arayüz donmasın

    zaman = QtCore.QTimer(w)
    zaman.timeout.connect(bak)
    zaman.start(60_000)
    bak()
