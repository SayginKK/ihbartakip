"""Kusur çubuğu: ?, 0, 25, 50, 75, 100. '?' dışında seçilince 'Tramer Girişi' işaretlenir.
Kasko dosyasında 'Sigortalı kusur', Trafik dosyasında 'Mağdur kusur oranı' olarak gösterilir."""
import sys

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from . import evrak

DEGERLER = ["?", "0", "25", "50", "75", "100"]
TRAMER = 3


class Cubuk(QtWidgets.QWidget):
    secildi = QtCore.Signal()

    def __init__(self, renk):
        super().__init__()
        self.renk = renk                      # aktif tema sözlüğü
        self.i, self._x = 0, 0.0
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(180, 26)
        self.setFixedHeight(26)
        self._anim = QtCore.QVariantAnimation(self)
        self._anim.setDuration(160)
        self._anim.valueChanged.connect(self._kaydir)

    def _kaydir(self, v):
        self._x = float(v)
        self.update()

    def _git(self, i):
        self.i = i
        self._anim.stop()
        self._anim.setStartValue(self._x)
        self._anim.setEndValue(float(i))
        self._anim.start()

    def al(self) -> str:
        return DEGERLER[self.i] if self.i else ""

    def koy(self, v):
        self._anim.stop()
        self.i = DEGERLER.index(v) if v in DEGERLER else 0
        self._kaydir(self.i)

    def _fare(self, e):
        i = max(0, min(len(DEGERLER) - 1, int(e.position().x() * len(DEGERLER) / self.width())))
        if i != self.i:
            self._git(i)
            self.secildi.emit()

    def mousePressEvent(self, e):
        self._fare(e)

    def mouseMoveEvent(self, e):
        self._fare(e)

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        g = self.width() / len(DEGERLER)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QColor(self.renk["na"]))
        p.drawRoundedRect(QtCore.QRectF(0, 0, self.width(), 26), 13, 13)
        p.setBrush(QtGui.QColor(self.renk["vurgu"] if self.i else self.renk["soluk"]))
        p.drawRoundedRect(QtCore.QRectF(self._x * g + 2, 2, g - 4, 22), 11, 11)
        f = p.font()
        f.setBold(True)
        p.setFont(f)
        for i, ad in enumerate(DEGERLER):
            p.setPen(QtGui.QColor("#ffffff" if i == self.i else self.renk["yazi"]))
            p.drawText(QtCore.QRectF(i * g, 0, g, 26), Qt.AlignmentFlag.AlignCenter, ad)


def _etiket_metni(urun: str) -> str:
    ad = (evrak.urun_adi(urun) or "").strip()
    if ad == "Kasko":
        return "Sigortalı kusur"
    if ad == "Trafik":
        return "Mağdur kusur"
    return "Mağdur kusur"


def kur(w):
    cubuk = Cubuk(sys.modules[type(w).__module__].AKTIF)
    form = w.e_mail.parentWidget().findChildren(QtWidgets.QFormLayout)[0]
    etiket = QtWidgets.QLabel("Mağdur kusur")
    form.addRow(etiket, cubuk)
    oto = [False]                             # Tramer'i çubuk mu işaretledi
    doldur, degisiklik = w.panel_doldur, w._panel_degisiklik

    def etiket_guncelle(urun: str):
        etiket.setText(_etiket_metni(urun))

    def panel_doldur(ref, sadece_evrak=False):
        doldur(ref, sadece_evrak)
        if not sadece_evrak and ref in w.tum:
            k = w.tum[ref]
            t = k.get("takip") or {}
            sbm = k.get("sbm") or {}
            urun = t.get("urun") or sbm.get("urun") or ""
            etiket_guncelle(urun)
            cubuk.koy(t.get("kusur") or "")
            oto[0] = False

    def panel_degisiklik(k):
        d = degisiklik(k)
        if cubuk.al() != ((k.get("takip") or {}).get("kusur") or ""):
            d["takip.kusur"] = cubuk.al()
        return d

    def secildi():
        tramer = w.alt_butonlar[TRAMER]
        if cubuk.al() and not tramer.isChecked():
            tramer.setChecked(True)
            oto[0] = True
        elif not cubuk.al() and oto[0]:       # yanlışlıkla seçip ? 'e dönülürse geri al
            tramer.setChecked(False)
            oto[0] = False
        w.panel_degisti()

    w.panel_doldur, w._panel_degisiklik = panel_doldur, panel_degisiklik
    cubuk.secildi.connect(secildi)
    w.c_urun.currentTextChanged.connect(etiket_guncelle)
    if w.sec is not None:
        panel_doldur(w.sec)
