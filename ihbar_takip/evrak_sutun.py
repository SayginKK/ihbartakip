"""Evrak sütunu (SEHL SRUH TUT / MEHL MRUH SBM) ve sütun genişliklerinin kaydı."""
import sys

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

ROL = Qt.ItemDataRole.UserRole + 1
SIRA = (0, 1, 4, 2, 3, 5)          # kutular: SEHL SRUH MEHL MRUH TUTANAK SBM
VARSAYILAN = {"Evrak": 108, "Şirket / Ürün": 80}


class Delege(QtWidgets.QStyledItemDelegate):
    def __init__(self, parent, tema):
        super().__init__(parent)
        self.tema = tema

    @staticmethod
    def _alanlar(r):
        g = max(16, min(31, (r.width() - 10) // 3))
        x, y = r.left() + 4, r.top() + (r.height() - 37) // 2
        return [QtCore.QRect(x + (i % 3) * (g + 2), y + (i // 3) * 20, g, 17) for i in range(6)]

    def _kutular(self, idx):
        k = idx.data(ROL) or []
        return [k[i] for i in SIRA] if len(k) > 5 else []

    def paint(self, p, opt, idx):
        o = QtWidgets.QStyleOptionViewItem(opt)
        self.initStyleOption(o, idx)
        metin, o.text = o.text, ""
        QtWidgets.QApplication.style().drawControl(QtWidgets.QStyle.ControlElement.CE_ItemViewItem, o, p, o.widget)
        t = self.tema
        if o.state & QtWidgets.QStyle.StateFlag.State_Selected:
            p.fillRect(o.rect, QtGui.QColor(t["secim"]))
        p.save()
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        f = p.font()
        f.setPointSizeF(6.5)
        f.setBold(True)
        p.setFont(f)
        if not ("/" in metin or "dosya" in metin):
            p.setPen(QtGui.QColor(t["soluk"]))
            p.drawText(o.rect, Qt.AlignmentFlag.AlignCenter, metin)
        else:
            for r, (ad, durum, _) in zip(self._alanlar(o.rect), self._kutular(idx)):
                if durum in ("ok", "miss"):
                    p.setPen(Qt.PenStyle.NoPen)
                    p.setBrush(QtGui.QColor("#22a06b" if durum == "ok" else "#e5484d"))
                    yazi = "#ffffff"
                else:
                    p.setPen(QtGui.QPen(QtGui.QColor(t["na"]), 1, Qt.PenStyle.DashLine))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    yazi = t["soluk"]
                p.drawRoundedRect(r, 4, 4)
                p.setPen(QtGui.QColor(yazi))
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, "TUT" if ad == "TUTANAK" else ad)
        p.restore()

    def helpEvent(self, event, view, option, index):
        for r, (_, _, ipucu) in zip(self._alanlar(option.rect), self._kutular(index)):
            if r.contains(event.pos()):
                QtWidgets.QToolTip.showText(event.globalPos(), ipucu, view)
                return True
        return False


def kur(w):
    tema = sys.modules[type(w).__module__].AKTIF
    hh = w.tablo.horizontalHeader()
    hh.setMinimumSectionSize(40)
    adlar = [w.tablo.horizontalHeaderItem(c).text() for c in range(w.tablo.columnCount())]
    kayitli = w._json(w._ayar_yol).get("sutun") or {}
    for c, ad in enumerate(adlar):
        if ad == "Evrak":
            w.tablo.setItemDelegateForColumn(c, Delege(w.tablo, tema))
        genislik = kayitli.get(ad) or VARSAYILAN.get(ad)
        if genislik and ad not in ("Not", "★"):
            w.tablo.setColumnWidth(c, int(genislik))

    zaman = QtCore.QTimer(w)
    zaman.setSingleShot(True)
    zaman.setInterval(700)

    def kaydet():
        g = {ad: w.tablo.columnWidth(c) for c, ad in enumerate(adlar) if ad not in ("Not", "★")}
        w._yaz_json(w._ayar_yol, {**w._json(w._ayar_yol), "sutun": g})

    zaman.timeout.connect(kaydet)
    hh.sectionResized.connect(lambda *_: zaman.start())
    w.tablo.viewport().update()
