"""Ana arayüz.  Çalıştırma:  python -m ihbar_takip.arayuz   (ana PC'de: --ana)"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import string
import subprocess
import sys
import threading
from pathlib import Path

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtCore import Qt

from . import arsiv, config, evrak, gorunum, kopya, siteler, uyari, foto, yonetici, indirilen
from .config import ALT_DURUM, ARAC_DURUMLARI, HASAR_TIPLERI
from .depo import Depo, simdi

SAYFA = 50
TARAMA_GUN = 30
ROL_REF = Qt.ItemDataRole.UserRole
ROL_OZEL = Qt.ItemDataRole.UserRole + 1
BASLIKLAR = ["Ref / Hasar no", "Plaka", "Şirket / Ürün", "Servis", "Atama", "Evrak", "Durum", "Not", "★"]

TEMALAR = {
    "acik": dict(bg="#eef1f6", kart="#ffffff", kenar="#dde3ec", yazi="#182033", soluk="#667085", alt="#f7f9fc",
                 secim="#dbe4ff", girdi="#ffffff", vurgu="#4f46e5", ust="#ffffff", hover="#eef2ff",
                 uyari1="#fff0bd", uyari2="#ffd9b3", uyari3="#ffe0e0", na="#c9d0db", yesil="#d8f3e5"),
    "koyu": dict(bg="#0f131a", kart="#171c26", kenar="#2a3342", yazi="#e7ebf3", soluk="#95a2b8", alt="#1c2330",
                 secim="#2b3a6b", girdi="#121721", vurgu="#7c83f5", ust="#171c26", hover="#232d45",
                 uyari1="#4d4117", uyari2="#59381b", uyari3="#4a1f24", na="#3b4556", yesil="#1d3a2d"),
}
AKTIF = dict(TEMALAR["acik"])      # delegeler ve satır renkleri buradan okur

_QSS = string.Template("""
* { font-family: "Segoe UI", Roboto, sans-serif; font-size: 12px; color: $yazi; }
QMainWindow, QWidget#kok { background: $bg; }
QWidget#ust { background: $ust; border-bottom: 1px solid $kenar; }
QPushButton#sayac { background: $kart; border: 1px solid $kenar; border-radius: 10px; padding: 5px 12px; text-align: left; min-width: 78px; }
QPushButton#sayac:checked { border: 2px solid $vurgu; background: $hover; }
QPushButton#sayac:hover { background: $hover; }
QLineEdit#ara { border: 1px solid $kenar; border-radius: 16px; padding: 7px 14px; background: $girdi; min-width: 240px; }
QLineEdit#ara:focus { border: 2px solid $vurgu; }
QTableWidget { background: $kart; border: 1px solid $kenar; border-radius: 10px; gridline-color: $kenar; outline: 0; }
QTableWidget::item:selected { background: $secim; color: $yazi; }
QHeaderView::section { background: $alt; border: none; border-bottom: 1px solid $kenar; padding: 6px; color: $soluk; font-weight: 600; }
QScrollArea#panel, QWidget#panelIc { background: $kart; border: 1px solid $kenar; border-radius: 10px; }
QPushButton { background: $kart; border: 1px solid $kenar; border-radius: 8px; padding: 5px 10px; }
QPushButton:hover { background: $hover; }
QPushButton#al2:checked { background: $vurgu; color: #ffffff; border-color: $vurgu; }
QPushButton#yazdi { background: $yesil; border-color: #22a06b; }
QLineEdit, QPlainTextEdit, QComboBox, QListWidget { border: 1px solid $kenar; border-radius: 7px; padding: 4px 6px; background: $girdi; }
QListWidget { outline: 0; }
QLineEdit:read-only { background: $alt; color: $soluk; }
QComboBox:disabled { background: $alt; color: $soluk; }
QComboBox#urunKutusu::drop-down { width: 0px; border: none; }
QComboBox#urunKutusu::down-arrow { image: none; width: 0px; height: 0px; }
QListWidget::item { padding: 4px 6px; border-radius: 5px; }
QListWidget::item:selected { background: $vurgu; color: #ffffff; }
QListWidget::item:hover:!selected { background: $hover; }
QLabel#baslik { font-size: 19px; font-weight: 700; }
QLabel#bolum { color: $soluk; font-size: 10px; font-weight: 700; margin-top: 8px; }
QLabel#uyari { background: $uyari3; border: 1px solid #e5484d; border-radius: 8px; padding: 6px 8px; }
QLabel#kurtar { background: $uyari1; border-bottom: 1px solid #d9a406; padding: 6px 12px; }
QStatusBar { background: $ust; }
QScrollBar:vertical { background: $alt; width: 12px; margin: 0; border: none; }
QScrollBar:horizontal { background: $alt; height: 12px; margin: 0; border: none; }
QScrollBar::handle:vertical { background: $kenar; border-radius: 5px; min-height: 28px; margin: 2px; }
QScrollBar::handle:horizontal { background: $kenar; border-radius: 5px; min-width: 28px; margin: 2px; }
QScrollBar::handle:hover { background: $soluk; }
QScrollBar::add-line, QScrollBar::sub-line { width: 0; height: 0; }
QScrollBar::add-page, QScrollBar::sub-page { background: none; }
QToolTip { color: #1b2333; background: #fffbe6; border: 1px solid #d9a406; }
QFrame#kutu { background: $alt; border: 1px solid $kenar; border-radius: 10px; }
QLabel#bolum { font-size: 12px; color: $vurgu; margin: 0; }
QHeaderView::section { padding: 9px 8px; }
QPushButton#grup { text-align: left; border: none; border-bottom: 1px solid $kenar; border-radius: 0; padding: 7px 2px; font-weight: 700; }
QPushButton#sayac { padding: 7px 14px; }
""")


_EK = string.Template("""
QDialog, QMessageBox, QInputDialog, QFileDialog { background: $kart; }
QMenu { background: $kart; border: 1px solid $kenar; padding: 4px; }
QMenu::item { color: $yazi; padding: 6px 22px; border-radius: 5px; }
QMenu::item:selected { background: $vurgu; color: #ffffff; }
QComboBox QAbstractItemView { background: $girdi; color: $yazi; selection-background-color: $vurgu; selection-color: #ffffff; }
""")


def qss(t: dict) -> str:
    app = QtWidgets.QApplication.instance()
    if app:
        ipuclari = app.styleHints()
        if hasattr(ipuclari, "setColorScheme"):          # Qt 6.8+: pencere başlığı da uyar
            ipuclari.setColorScheme(Qt.ColorScheme.Dark if t == TEMALAR["koyu"] else Qt.ColorScheme.Light)
        p = QtGui.QPalette()
        R = QtGui.QPalette.ColorRole
        for rol, renk in ((R.Window, t["kart"]), (R.WindowText, t["yazi"]), (R.Base, t["girdi"]),
                          (R.AlternateBase, t["alt"]), (R.Text, t["yazi"]), (R.Button, t["kart"]),
                          (R.ButtonText, t["yazi"]), (R.Highlight, t["vurgu"]), (R.HighlightedText, "#ffffff"),
                          (R.PlaceholderText, t["soluk"]), (R.ToolTipBase, "#fffbe6"), (R.ToolTipText, "#1b2333")):
            p.setColor(rol, QtGui.QColor(renk))
        for rol in (R.Text, R.WindowText, R.ButtonText):
            p.setColor(QtGui.QPalette.ColorGroup.Disabled, rol, QtGui.QColor(t["soluk"]))
        app.setPalette(p)
    return _QSS.substitute(t) + _EK.substitute(t)


QSS = qss(TEMALAR["acik"])


def ac(yol, yazdir: bool = False) -> bool:
    yol = str(yol)
    try:
        if sys.platform.startswith("win"):
            os.startfile(yol, "print") if yazdir else os.startfile(yol)  # type: ignore[attr-defined]
        elif sys.platform == "darwin":
            subprocess.Popen(["open", yol])
        else:
            subprocess.Popen(["xdg-open", yol])
        return True
    except OSError:
        return False


# ------------------------------------------------------------ arka plan: evrak
def _ser(s: dict) -> dict:
    return {"durum": s.get("durum"), "bulunan": s.get("bulunan") or {}, "eksik": s.get("eksik") or [],
            "tanimsiz": s.get("tanimsiz") or [], "foto": s.get("foto", 0), "belirsiz": s.get("belirsiz") or [],
            "klasor": str(s["klasor"]) if s.get("klasor") else "",
            "adaylar": [str(p) for p in s.get("adaylar") or []],
            "alt_klasorler": s.get("alt_klasorler") or [], "zaman": simdi()}


class EvrakIsci(QtCore.QThread):
    """Ağ klasörlerini arayüzü kilitlemeden tarar."""
    sonuc = QtCore.Signal(int, dict)

    def __init__(self, evrak_kok, yil):
        super().__init__()
        self.evrak_kok, self.yil = evrak_kok, yil
        self._kuyruk: list = []
        self._kilit = threading.Lock()
        self._uyan = threading.Event()
        self._dur = False
        self._indeks = None

    def iste(self, isler, oncelik: bool = False):
        with self._kilit:
            var = {r for r, _ in self._kuyruk}
            yeni = [i for i in isler if i[0] not in var]
            self._kuyruk = yeni + self._kuyruk if oncelik else self._kuyruk + yeni
        self._uyan.set()

    def indeksi_yenile(self):
        self._indeks = None

    def bekleyen(self) -> int:
        with self._kilit:
            return len(self._kuyruk)

    def durdur(self):
        self._dur = True
        self._uyan.set()

    def run(self):
        while not self._dur:
            self._uyan.wait(1.0)
            while not self._dur:
                with self._kilit:
                    if not self._kuyruk:
                        self._uyan.clear()
                        break
                    ref, ozet = self._kuyruk.pop(0)
                if self._indeks is None:
                    self._indeks = evrak.KlasorIndeksi(self.evrak_kok, self.yil)
                try:
                    s = _ser(evrak.kayit_icin(self._indeks, ozet))
                except Exception as e:                       # ağ hatası vb.: tabloyu bozma
                    s = _ser({"durum": "hata"})
                    s["hata"] = str(e)
                self.sonuc.emit(ref, s)


class ArkaIs(QtCore.QObject, QtCore.QRunnable):
    bitti = QtCore.Signal(object)

    def __init__(self, fn):
        QtCore.QObject.__init__(self)
        QtCore.QRunnable.__init__(self)
        self.fn = fn

    def run(self):
        try:
            self.bitti.emit(self.fn())
        except Exception as e:
            self.bitti.emit(e)


# ---------------------------------------------------------------- özel çizim
class KutuDelegate(QtWidgets.QStyledItemDelegate):
    def paint(self, p, opt, idx):
        o = QtWidgets.QStyleOptionViewItem(opt)
        self.initStyleOption(o, idx)
        metin = o.text
        o.text = ""
        QtWidgets.QApplication.style().drawControl(QtWidgets.QStyle.ControlElement.CE_ItemViewItem, o, p, o.widget)
        if o.state & QtWidgets.QStyle.StateFlag.State_Selected:
            p.fillRect(o.rect, QtGui.QColor(AKTIF["secim"]))
        r = o.rect
        renkler = {"ok": "#22a06b", "miss": "#e5484d", "warn": "#e8791e", "na": AKTIF["na"]}
        p.save()
        p.setPen(QtGui.QColor(AKTIF["yazi"]))
        f = p.font(); f.setBold(True); p.setFont(f)
        p.drawText(r.adjusted(8, 5, -4, 0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, metin)
        x, y = r.left() + 8, r.bottom() - 19
        p.setPen(Qt.PenStyle.NoPen)
        for _, durum, _ in idx.data(ROL_OZEL) or []:
            p.setBrush(QtGui.QColor(renkler[durum]))
            p.drawRoundedRect(x, y, 13, 13, 3, 3)
            x += 16
        p.restore()

    def helpEvent(self, event, view, option, index):
        kutular = index.data(ROL_OZEL) or []
        i = (event.pos().x() - option.rect.left() - 8) // 16
        if 0 <= i < len(kutular):
            QtWidgets.QToolTip.showText(event.globalPos(), kutular[i][2], view)
            return True
        return False


class EtiketDelegate(QtWidgets.QStyledItemDelegate):
    def paint(self, p, opt, idx):
        o = QtWidgets.QStyleOptionViewItem(opt)
        self.initStyleOption(o, idx)
        o.text = ""
        QtWidgets.QApplication.style().drawControl(QtWidgets.QStyle.ControlElement.CE_ItemViewItem, o, p, o.widget)
        if o.state & QtWidgets.QStyle.StateFlag.State_Selected:
            p.fillRect(o.rect, QtGui.QColor(AKTIF["secim"]))
        p.save()
        f = p.font(); f.setPointSizeF(8.3); f.setBold(True); p.setFont(f)
        fm = QtGui.QFontMetrics(f)
        x0 = o.rect.left() + 6
        x, y = x0, o.rect.top() + 5
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        for metin, renk in idx.data(ROL_OZEL) or []:
            w = fm.horizontalAdvance(metin) + 12
            if x + w > o.rect.right() - 4 and x > x0:
                x, y = x0, y + 19
            if y + 17 > o.rect.bottom():
                break
            p.setBrush(QtGui.QColor(renk)); p.setPen(Qt.PenStyle.NoPen)
            p.drawRoundedRect(x, y, w, 17, 8, 8)
            p.setPen(QtGui.QColor("#ffffff"))
            p.drawText(QtCore.QRect(x, y, w, 17), Qt.AlignmentFlag.AlignCenter, metin)
            x += w + 4
        p.restore()


class _TemelDelegate(QtWidgets.QStyledItemDelegate):
    def zemin(self, p, opt, idx):
        o = QtWidgets.QStyleOptionViewItem(opt)
        self.initStyleOption(o, idx)
        o.text = ""
        QtWidgets.QApplication.style().drawControl(QtWidgets.QStyle.ControlElement.CE_ItemViewItem, o, p, o.widget)
        if o.state & QtWidgets.QStyle.StateFlag.State_Selected:
            p.fillRect(o.rect, QtGui.QColor(AKTIF["secim"]))
        return o


class PlakaDelegate(_TemelDelegate):
    """Plaka kalın, altında marka/model silik."""

    def paint(self, p, opt, idx):
        o = self.zemin(p, opt, idx)
        plaka, model = idx.data(ROL_OZEL) or ("", "")
        p.save()
        f = p.font(); f.setBold(True); f.setPointSize(11); p.setFont(f)
        p.setPen(QtGui.QColor(AKTIF["yazi"]))
        p.drawText(o.rect.adjusted(8, 7, -4, 0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, plaka)
        f2 = p.font(); f2.setBold(False); f2.setPointSizeF(8); p.setFont(f2)
        p.setPen(QtGui.QColor(AKTIF["soluk"]))
        yazi = QtGui.QFontMetrics(f2).elidedText(model, Qt.TextElideMode.ElideRight, max(10, o.rect.width() - 12))
        p.drawText(o.rect.adjusted(8, 0, -4, -7), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom, yazi)
        p.restore()

class RefDelegate(_TemelDelegate):
    """Solda uyarı şeridi, ref kalın, hasar no silik."""

    def paint(self, p, opt, idx):
        o = self.zemin(p, opt, idx)
        ref, hasar, sid = idx.data(ROL_OZEL) or ("", "", 0)
        p.save()
        if sid:
            renk = {1: "#eab308", 2: "#f97316"}.get(sid, "#e5484d")
            p.fillRect(o.rect.left(), o.rect.top() + 4, 4, o.rect.height() - 8, QtGui.QColor(renk))
        f = p.font(); f.setBold(True); p.setFont(f)
        p.setPen(QtGui.QColor(AKTIF["yazi"]))
        p.drawText(o.rect.adjusted(12, 10, -4, 0), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop, str(ref))
        f.setBold(False); p.setFont(f)
        p.setPen(QtGui.QColor(AKTIF["soluk"]))
        p.drawText(o.rect.adjusted(12, 0, -4, -10), Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignBottom, str(hasar))
        p.restore()

class YildizDelegate(_TemelDelegate):
    """Sol tarafta durum/gün geçme yuvarlağı, sağ tarafta yıldız (0 boş, 1 sarı, 2 mavi)."""

    def paint(self, p, opt, idx):
        o = self.zemin(p, opt, idx)
        veri = idx.data(ROL_OZEL)
        if isinstance(veri, tuple):
            durum, nokta_renk = veri
        else:
            durum, nokta_renk = veri or 0, None
        p.save()
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        if isinstance(nokta_renk, str) and nokta_renk:
            p.setBrush(QtGui.QColor(nokta_renk))
            p.setPen(Qt.PenStyle.NoPen)
            r = 10
            cy = o.rect.center().y() - r // 2
            p.drawEllipse(o.rect.left() + 8, cy, r, r)
        f = p.font(); f.setPointSize(17); p.setFont(f)
        p.setPen(QtGui.QColor("#f5a623" if durum == 1 else "#3b82f6" if durum == 2 else AKTIF["na"]))
        yildiz_alani = o.rect.adjusted(18, 0, 0, 0)
        p.drawText(yildiz_alani, Qt.AlignmentFlag.AlignCenter, "★" if durum else "☆")
        if durum == 2:
            f.setPointSize(7); f.setBold(True); p.setFont(f)
            p.drawText(yildiz_alani.adjusted(0, 0, -4, -5), Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignBottom, "G")
        p.restore()


class Yukleme(QtWidgets.QFrame):
    """Açılışta kayıtlar okunurken donmadığını gösteren ekran."""

    def __init__(self, ust, kullanici, pc):
        super().__init__(ust)
        self.setObjectName("yukleme")
        v = QtWidgets.QVBoxLayout(self)
        v.setAlignment(Qt.AlignmentFlag.AlignCenter)
        kart = QtWidgets.QFrame(); kart.setObjectName("yuklemeKart"); kart.setFixedWidth(440)
        k = QtWidgets.QVBoxLayout(kart); k.setContentsMargins(26, 22, 26, 22); k.setSpacing(8)
        baslik = QtWidgets.QLabel("İhbar Takip"); baslik.setObjectName("baslik")
        self.kim = QtWidgets.QLabel(f"Hoş geldin <b>{kullanici}</b> · {pc}")
        self.etiket = QtWidgets.QLabel("Başlatılıyor…")
        self.cubuk = QtWidgets.QProgressBar(); self.cubuk.setRange(0, 0); self.cubuk.setTextVisible(False); self.cubuk.setFixedHeight(10)
        ipucu = QtWidgets.QLabel("Kayıtlar sunucudan okunuyor. İlk açılışta birkaç saniye sürebilir, program donmadı.")
        ipucu.setWordWrap(True)
        for w in (baslik, self.kim, self.etiket, self.cubuk, ipucu):
            k.addWidget(w)
        v.addWidget(kart)

    def tema(self, t: dict):
        self.setStyleSheet(f"#yukleme {{ background: rgba(10,14,20,175); }} "
                           f"#yuklemeKart {{ background: {t['kart']}; border: 1px solid {t['kenar']}; border-radius: 14px; }}")

    def goster(self, yazi: str):
        self.etiket.setText(yazi)
        self.cubuk.setRange(0, 0)
        QtWidgets.QApplication.processEvents()

    def ilerle(self, i: int, n: int, yazi: str):
        self.cubuk.setRange(0, max(n, 1)); self.cubuk.setValue(i)
        self.etiket.setText(f"{yazi}  {i}/{n}")
        QtWidgets.QApplication.processEvents()

    def kapat(self):
        self.hide()

class Anahtar(QtWidgets.QCheckBox):
    def __init__(self, yazi):
        super().__init__(yazi)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._x = 0.0
        self._anim = QtCore.QVariantAnimation(self)
        self._anim.setDuration(160)
        self._anim.valueChanged.connect(self._kaydir)
        self.toggled.connect(self._basla)

    def _basla(self, acik):
        self._anim.stop()
        self._anim.setStartValue(self._x)
        self._anim.setEndValue(1.0 if acik else 0.0)
        self._anim.start()

    def _kaydir(self, v):
        self._x = float(v)
        self.update()

    def sizeHint(self):
        return QtCore.QSize(52 + self.fontMetrics().horizontalAdvance(self.text()), 24)

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def paintEvent(self, e):
        p = QtGui.QPainter(self)
        p.setRenderHint(QtGui.QPainter.RenderHint.Antialiasing)
        y = (self.height() - 20) // 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QtGui.QColor(AKTIF["vurgu" if self.isChecked() else "na"]))
        p.drawRoundedRect(0, y, 40, 20, 10, 10)
        p.setBrush(QtGui.QColor("#ffffff"))
        p.drawEllipse(int(2 + 20 * self._x), y + 2, 16, 16)
        p.setPen(QtGui.QColor(AKTIF["yazi"]))
        p.drawText(self.rect().adjusted(48, 0, 0, 0), Qt.AlignmentFlag.AlignVCenter, self.text())

class Secenek(QtWidgets.QWidget):
    """Birini seçince diğeri kalkan, seçiliye tekrar basınca kalkan düğme grubu."""
    degisti = QtCore.Signal()

    def __init__(self, secenekler, sutun: int = 4):
        super().__init__()
        g = QtWidgets.QGridLayout(self)
        g.setContentsMargins(0, 0, 0, 0)
        g.setSpacing(4)
        self.d = {}
        for i, s in enumerate(secenekler):
            b = QtWidgets.QPushButton(s)
            b.setCheckable(True)
            b.setObjectName("al2")
            b.clicked.connect(lambda _=False, x=s: self._tikla(x))
            g.addWidget(b, i // sutun, i % sutun)
            self.d[s] = b

    def _tikla(self, x):
        if self.d[x].isChecked():
            for k, b in self.d.items():
                if k != x:
                    b.setChecked(False)
        self.degisti.emit()

    def al(self) -> str:
        return next((k for k, b in self.d.items() if b.isChecked()), "")

    def koy(self, v):
        for k, b in self.d.items():
            b.setChecked(k == v)


# ------------------------------------------------------------------ ana pencere
class Ana(QtWidgets.QMainWindow):
    def __init__(self, ayarlar: config.Ayarlar, yil: int = 2026, ana_pc: bool | None = None):
        super().__init__()
        self.ay = ayarlar
        self.yil = yil
        self.depo = Depo(ayarlar.veri_kok, ayarlar.ayna_kok)
        self.fav_anahtar = "fav_" + re.sub(r"[^a-z0-9_]", "_", self.depo.kullanici.lower())
        self._f_doluyor = False
        self.ev_toplam = 0
        self._ayar_yol = Path(ayarlar.ayna_kok) / "ayarlar.json"
        self._ev_yol = Path(ayarlar.ayna_kok) / "evrak_onbellek.json"
        a = self._json(self._ayar_yol)
# Yetki sistemi hazır: ayarlar.json'da "ana_pc": false yapılmadığı sürece herkeste açık
        self.ana_pc = yonetici.yetkili(self.depo, ana_pc)
        self.tema_adi = a.get("tema") or self._sistem_temasi()
        AKTIF.clear(); AKTIF.update(TEMALAR[self.tema_adi])
        QtWidgets.QApplication.instance().setStyleSheet(qss(AKTIF))
        self.tum: dict = {}
        self.ev: dict = {int(k): v for k, v in self._json(self._ev_yol).items()}
        self.ev_kirli = False
        self.taranan: set = set()
        self.hazir: dict = {}
        self.liste: list = []
        self.filtre = "tum"
        self.sayfa = 0
        self.sec = None
        self._dolduruluyor = False
        self._islem = False
        self._tramer_acik = False
        self.kurtarilan: list = []
        try:
            surum = (Path(__file__).resolve().parent.parent / "surum.txt").read_text(encoding="utf-8-sig").strip()
        except OSError:
            surum = "?"
        self.setWindowTitle(f"İhbar Takip v{surum}")
        ekran = QtGui.QGuiApplication.primaryScreen().availableGeometry()      # ekrana göre aç (1080p, 720p ...)
        self.resize(min(1500, int(ekran.width() * 0.96)), min(900, int(ekran.height() * 0.94)))
        self.setMinimumSize(640, 420)
        self.move(ekran.center() - self.rect().center())
        if a.get("pencere"):
            self.restoreGeometry(QtCore.QByteArray.fromBase64(a["pencere"].encode()))
        self._arayuz_kur()
        self.yukleme = Yukleme(self.centralWidget(), self.depo.kullanici, self.depo.pc)
        self.yukleme.tema(AKTIF)
        self.yukleme.setGeometry(self.centralWidget().rect()); self.yukleme.raise_(); self.yukleme.show()
        self.isci = EvrakIsci(ayarlar.evrak_kok, yil)
        self.isci.sonuc.connect(self.evrak_geldi)
        self.isci.start()
        self._zamanlayicilar()
        QtWidgets.QApplication.clipboard().dataChanged.connect(self.pano_degisti)
        QtCore.QTimer.singleShot(50, self.ilk_yukle)

    # ------------------------------------------------------------ yardımcılar
    def resizeEvent(self, e):
        super().resizeEvent(e)
        if getattr(self, "yukleme", None) is not None:
            self.yukleme.setGeometry(self.centralWidget().rect())

    @staticmethod
    def _sistem_temasi() -> str:
        try:
            koyu = QtWidgets.QApplication.styleHints().colorScheme() == Qt.ColorScheme.Dark
        except AttributeError:
            koyu = False
        return "koyu" if koyu else "acik"

    def tema_degisti(self, koyu: bool):
        self.tema_adi = "koyu" if koyu else "acik"
        AKTIF.clear(); AKTIF.update(TEMALAR[self.tema_adi])
        QtWidgets.QApplication.instance().setStyleSheet(qss(AKTIF))
        self._yaz_json(self._ayar_yol, {**self._json(self._ayar_yol), "tema": self.tema_adi})
        self.tablo_doldur()
        if self.sec is not None:
            self.panel_doldur(self.sec)

    @staticmethod
    def _json(yol: Path) -> dict:
        try:
            return json.loads(Path(yol).read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _yaz_json(self, yol: Path, veri) -> None:
        try:
            Path(yol).parent.mkdir(parents=True, exist_ok=True)
            Path(yol).write_text(json.dumps(veri, ensure_ascii=False), encoding="utf-8")
        except OSError:
            pass

    def bilgi(self, yazi: str, ms: int = 6000):
        self.statusBar().showMessage(yazi, ms)

    # ------------------------------------------------------------------- arayüz
    def _arayuz_kur(self):
        kok = QtWidgets.QWidget(); kok.setObjectName("kok")
        self.setCentralWidget(kok)
        dikey = QtWidgets.QVBoxLayout(kok); dikey.setContentsMargins(0, 0, 0, 0); dikey.setSpacing(0)

        self.kurtar_bant = QtWidgets.QLabel(); self.kurtar_bant.setObjectName("kurtar"); self.kurtar_bant.hide()
        dikey.addWidget(self.kurtar_bant)

        ust = QtWidgets.QWidget(); ust.setObjectName("ust")
        u = QtWidgets.QHBoxLayout(ust); u.setContentsMargins(12, 10, 12, 10); u.setSpacing(8)
        self.sayaclar = {}
        grup = QtWidgets.QButtonGroup(self); grup.setExclusive(True)
        for anahtar, ad in gorunum.SAYAC_ADLARI:
            b = QtWidgets.QPushButton(); b.setObjectName("sayac"); b.setCheckable(True)
            b.clicked.connect(lambda _=False, k=anahtar: self.filtre_sec(k))
            grup.addButton(b); u.addWidget(b); self.sayaclar[anahtar] = b
        self.sayaclar["tum"].setChecked(True)
        self.filtre_dugme = QtWidgets.QPushButton("Filtreler"); self.filtre_dugme.setCheckable(True); self.filtre_dugme.setObjectName("al2")
        self.filtre_dugme.toggled.connect(self.filtre_panel_goster)
        u.addWidget(self.filtre_dugme)
        u.addStretch(1)
        self.arama = QtWidgets.QLineEdit(); self.arama.setObjectName("ara")
        self.arama.setPlaceholderText("Ara: plaka, ref no, hasar no, servis, not…")
        self.arama.textChanged.connect(lambda _: self.listeyi_yenile(ilk_sayfa=True))
        self.arama.returnPressed.connect(self.arama_enter)
        u.addWidget(self.arama)
        self.tema_kutu = Anahtar("Koyu tema")
        self.tema_kutu.setChecked(self.tema_adi == "koyu")
        self.tema_kutu.toggled.connect(self.tema_degisti)
        u.addWidget(self.tema_kutu)
        self.kullanici_etiket = QtWidgets.QLabel(f"👤 <b>{self.depo.kullanici}</b> · {self.depo.pc}")
        u.addWidget(self.kullanici_etiket)
        self.acik_etiket = QtWidgets.QLabel("🟢 …")
        ust_alan = QtWidgets.QScrollArea(); ust_alan.setWidget(ust); ust_alan.setWidgetResizable(True)   # dar ekranda yana kayar
        ust_alan.setFrameShape(QtWidgets.QFrame.Shape.NoFrame); ust_alan.setFixedHeight(86)
        ust_alan.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        ust_alan.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        QtWidgets.QScroller.grabGesture(ust_alan.viewport(), QtWidgets.QScroller.ScrollerGestureType.LeftMouseButtonGesture)
        dikey.addWidget(ust_alan)

        bolucu = QtWidgets.QSplitter(Qt.Orientation.Horizontal)
        bolucu.setContentsMargins(10, 10, 10, 10)
        dikey.addWidget(bolucu, 1)

        sol = QtWidgets.QWidget(); s = QtWidgets.QVBoxLayout(sol); s.setContentsMargins(10, 10, 0, 10)
        self.tablo = QtWidgets.QTableWidget(0, len(BASLIKLAR))
        self.tablo.setHorizontalHeaderLabels(BASLIKLAR)
        self.tablo.verticalHeader().hide()
        self.tablo.verticalHeader().setDefaultSectionSize(58)
        self.tablo.setItemDelegateForColumn(0, RefDelegate(self.tablo))
        self.tablo.horizontalHeader().setDefaultAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        self.tablo.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.tablo.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.SingleSelection)
        self.tablo.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.tablo.setShowGrid(False)
        self.tablo.setWordWrap(True)
        self.tablo.setItemDelegateForColumn(5, KutuDelegate(self.tablo))
        self.tablo.setItemDelegateForColumn(6, EtiketDelegate(self.tablo))
        self.tablo.setItemDelegateForColumn(1, PlakaDelegate(self.tablo))
        self.tablo.setItemDelegateForColumn(8, YildizDelegate(self.tablo))
        self.tablo.cellClicked.connect(self.hucre_tiklandi)
        self.tablo.viewport().installEventFilter(self)
        for c, w in enumerate([92, 118, 102, 116, 72, 124, 205, 300, 58]):
            self.tablo.setColumnWidth(c, w)
        hh = self.tablo.horizontalHeader()
        hh.setStretchLastSection(False)
        hh.setSectionResizeMode(7, QtWidgets.QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(8, QtWidgets.QHeaderView.ResizeMode.Fixed)
        self.tablo.itemSelectionChanged.connect(self.secim_degisti)
        s.addWidget(self.tablo, 1)
        alt = QtWidgets.QHBoxLayout()
        self.sayfa_etiket = QtWidgets.QLabel()
        self.onceki = QtWidgets.QPushButton("◀"); self.sonraki = QtWidgets.QPushButton("▶")
        self.onceki.clicked.connect(lambda: self.sayfa_git(-1)); self.sonraki.clicked.connect(lambda: self.sayfa_git(1))
        alt.addWidget(self.sayfa_etiket); alt.addStretch(1); alt.addWidget(self.onceki); alt.addWidget(self.sonraki)
        s.addLayout(alt)
        self.bolucu = bolucu
        self._filtre_paneli_kur()
        bolucu.addWidget(self.filtre_alan)
        bolucu.addWidget(sol)

        self.panel_alan = QtWidgets.QScrollArea(); self.panel_alan.setObjectName("panel")
        self.panel_alan.setWidgetResizable(True)
        self.panel_alan.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.panel_alan.setMinimumWidth(340)
        self.panel_ic = QtWidgets.QWidget(); self.panel_ic.setObjectName("panelIc")
        self.panel_alan.setWidget(self.panel_ic)
        self._panel_kur()
        for w in (self.tablo, self.panel_alan, self.filtre_alan):          # sol tıkla tut-kaydır
            QtWidgets.QScroller.grabGesture(w.viewport(), QtWidgets.QScroller.ScrollerGestureType.LeftMouseButtonGesture)
        self.tablo.setVerticalScrollMode(QtWidgets.QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.tablo.setHorizontalScrollMode(QtWidgets.QAbstractItemView.ScrollMode.ScrollPerPixel)
        bolucu.addWidget(self.panel_alan)
        bolucu.setStretchFactor(1, 1)
        bolucu.setSizes([0, 1050, 430])
        self.filtre_alan.hide()

        self.ev_etiket = QtWidgets.QLabel()
        self.ev_cubuk = QtWidgets.QProgressBar(); self.ev_cubuk.setFixedWidth(150); self.ev_cubuk.setTextVisible(False); self.ev_cubuk.setFixedHeight(10)
        self.ev_etiket.hide(); self.ev_cubuk.hide()
        self.statusBar().addWidget(self.acik_etiket)
        self.statusBar().addPermanentWidget(self.ev_etiket)
        self.statusBar().addPermanentWidget(self.ev_cubuk)
        self.durum_etiketi = QtWidgets.QLabel()
        self.statusBar().addPermanentWidget(self.durum_etiketi)
        yenile = QtWidgets.QPushButton("⟳")
        yenile.setToolTip("Kayıtları, uyarı günlerini ve evrakları yeniden oku")
        yenile.clicked.connect(self.yenile_zorla)
        self.statusBar().addPermanentWidget(yenile)

    def _panel_kur(self):
        v = QtWidgets.QVBoxLayout(self.panel_ic); v.setContentsMargins(14, 12, 14, 14); v.setSpacing(4)
        self.p_baslik = QtWidgets.QLabel("Bir ihbar seç"); self.p_baslik.setObjectName("baslik"); self.p_baslik.setWordWrap(True)
        self.b_fav = QtWidgets.QPushButton("☆")
        self.b_fav.setFixedSize(32, 32)
        self.b_fav.setStyleSheet("border: none; background: transparent; font-size: 20px; padding: 0;")
        self.b_fav.clicked.connect(lambda: self.favori_degistir(self.sec) if self.sec is not None else None)
        self.p_baslik_satir = QtWidgets.QHBoxLayout(); self.p_baslik_satir.setContentsMargins(0, 0, 0, 0); self.p_baslik_satir.setSpacing(4)
        self.p_baslik_satir.addWidget(self.p_baslik); self.p_baslik_satir.addWidget(self.b_fav); self.p_baslik_satir.addStretch(1)
        self.p_alt = QtWidgets.QLabel(); self.p_alt.setWordWrap(True); self.p_alt.setTextFormat(Qt.TextFormat.RichText)
        self.p_alt.setTextInteractionFlags(Qt.TextInteractionFlag.LinksAccessibleByMouse); self.p_alt.linkActivated.connect(self.kopyala_link)
        self.p_uyari = QtWidgets.QLabel(); self.p_uyari.setObjectName("uyari"); self.p_uyari.setWordWrap(True); self.p_uyari.hide()
        self.p_model = QtWidgets.QLabel(); self.p_model.setStyleSheet("font-size: 14px; font-weight: 600;"); self.p_model.setWordWrap(True)
        self.p_servis = QtWidgets.QLabel(); self.p_servis.setStyleSheet("font-size: 14.5px; font-weight: 600;"); self.p_servis.setWordWrap(True)
        self.b_resim = QtWidgets.QPushButton("Resmi aç"); self.b_resim.clicked.connect(lambda: self.resim_ac(False))
        self.b_yazdir = QtWidgets.QPushButton("🖨 Yazdır"); self.b_yazdir.clicked.connect(self.yazdir_tikla)
        ust_satir = QtWidgets.QHBoxLayout()
        sol_v = QtWidgets.QVBoxLayout(); sol_v.setSpacing(2)
        sol_v.addLayout(self.p_baslik_satir)
        for w in (self.p_model, self.p_servis, self.p_alt):
            sol_v.addWidget(w)
        sag_v = QtWidgets.QVBoxLayout(); self.b_giris = QtWidgets.QPushButton("🔑 Giriş yapılmadı"); self.b_giris.clicked.connect(self.giris_degistir)
        sag_v.addWidget(self.b_yazdir); sag_v.addWidget(self.b_giris); self.b_site = QtWidgets.QPushButton("🌐 Sigorta sitesi"); self.b_site.clicked.connect(self.site_ac)
        sag_v.addWidget(self.b_resim); sag_v.addWidget(self.b_site); sag_v.addStretch(1)
        ust_satir.addLayout(sol_v, 1); ust_satir.addLayout(sag_v)
        v.addLayout(ust_satir); v.addWidget(self.p_uyari)

        ana = v

        def bolum(ad):
            nonlocal v
            kart = QtWidgets.QFrame(); kart.setObjectName("kutu")
            v = QtWidgets.QVBoxLayout(kart); v.setContentsMargins(10, 8, 10, 10); v.setSpacing(6)
            l = QtWidgets.QLabel(ad); l.setObjectName("bolum"); v.addWidget(l)
            ana.addSpacing(6); ana.addWidget(kart)

        bolum("Araç, dosya ve servis")
        def kopya_satir(kutu):
                    h = QtWidgets.QHBoxLayout()
                    h.setContentsMargins(0, 0, 0, 0)
                    h.setSpacing(4)
                    h.addWidget(kutu, 1)
                    b = QtWidgets.QPushButton("📋")
                    b.setFixedSize(28, 28)
                    b.setToolTip("Kopyala")
                    b.setStyleSheet("padding: 0; font-size: 13px;")
                    b.clicked.connect(lambda _=False, k=kutu: self.kopyala(k.text()))
                    h.addWidget(b)
                    return h

        fs = QtWidgets.QFormLayout(); fs.setContentsMargins(0, 0, 0, 0)
        self.e_plaka = QtWidgets.QLineEdit(); self.e_model = QtWidgets.QLineEdit(); self.e_model.setPlaceholderText("Marka / model")
        self.e_sirket = QtWidgets.QLineEdit(); self.e_sirket.setPlaceholderText("Sigorta şirketi")
        self.c_urun = QtWidgets.QComboBox(); self.c_urun.setObjectName("urunKutusu"); self.c_urun.addItems(["", "Trafik", "Kasko"])
        self.e_servis = QtWidgets.QLineEdit()
        self.e_tel = QtWidgets.QLineEdit(); self.e_tel.setPlaceholderText("Servis telefonu")
        self.e_gelis = QtWidgets.QLineEdit()
        fs.addRow("Plaka", kopya_satir(self.e_plaka)); fs.addRow("Marka / model", kopya_satir(self.e_model))
        fs.addRow("Şirket", self.e_sirket); fs.addRow("Ürün", self.c_urun)
        self.e_gord = QtWidgets.QLineEdit(); self.e_gord.setPlaceholderText("gg.aa.yyyy")
        fs.addRow("Servis", kopya_satir(self.e_servis)); fs.addRow("Telefon", kopya_satir(self.e_tel)); fs.addRow("Geliş tarihi", self.e_gelis)
        self.e_mail = QtWidgets.QLineEdit(); self.e_mail.setPlaceholderText("gg.aa.yyyy")
        bugun = QtWidgets.QPushButton("Bugün"); bugun.clicked.connect(self.mail_bugun)
        self.l_mail = QtWidgets.QLabel()
        satir = QtWidgets.QHBoxLayout()
        satir.addWidget(self.e_mail, 1); satir.addWidget(bugun); satir.addWidget(self.l_mail)
        fs.addRow("Görüldüğü tarih", self.e_gord); fs.addRow("Mail atıldı", satir)
        fs.setRowVisible(self.e_sirket, False)
        fs.setRowVisible(self.c_urun, False)
        fs.setRowVisible(self.e_gelis, False)
        v.addLayout(fs)

        bolum("Evrak")
        self.p_evrak = QtWidgets.QLabel(); self.p_evrak.setWordWrap(True); self.p_evrak.setTextFormat(Qt.TextFormat.RichText)
        v.addWidget(self.p_evrak)
        self.p_evrak.hide()
        self.p_evrak_kutu_w = QtWidgets.QWidget()
        self.p_evrak_kutu_l = QtWidgets.QGridLayout(self.p_evrak_kutu_w)
        self.p_evrak_kutu_l.setContentsMargins(0, 2, 0, 4)
        self.p_evrak_kutu_l.setSpacing(4)
        for col in range(4):
            self.p_evrak_kutu_l.setColumnStretch(col, 1)
        v.addWidget(self.p_evrak_kutu_w)
        self.b_foto = QtWidgets.QPushButton(); self.b_foto.hide(); self.b_foto.clicked.connect(self.foto_aktar)
        v.addWidget(self.b_foto)
        self.foto_ref, self.foto_liste, self._isler = None, [], set()
        self.foto_kopya: set = set()
        self.p_klasor = QtWidgets.QWidget(); self.p_klasor_l = QtWidgets.QGridLayout(self.p_klasor)
        self.p_klasor_l.setContentsMargins(0, 0, 0, 0); self.p_klasor_l.setSpacing(4)
        v.addWidget(self.p_klasor)
        self.kl_secim = QtWidgets.QWidget(); ks = QtWidgets.QHBoxLayout(self.kl_secim); ks.setContentsMargins(0, 0, 0, 0)
        self.kl_combo = QtWidgets.QComboBox(); self.kl_combo.setSizeAdjustPolicy(QtWidgets.QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
        kb = QtWidgets.QPushButton("Bu klasör"); kb.clicked.connect(self.klasor_sec_combo)
        ks.addWidget(self.kl_combo, 1); ks.addWidget(kb); v.addWidget(self.kl_secim)

        bolum("SBM sayfasından gelen seçimler")
        self.s_htip = Secenek(HASAR_TIPLERI, 2); self.s_yer = Secenek(ARAC_DURUMLARI, 2)
        self.b_ofis = QtWidgets.QPushButton("Ofise gelecek"); self.b_ofis.setCheckable(True); self.b_ofis.setObjectName("al2")
        self.b_avukat = QtWidgets.QPushButton("Avukatlı"); self.b_avukat.setCheckable(True); self.b_avukat.setObjectName("al2")
        v.addWidget(self.s_htip); v.addWidget(self.s_yer)
        h = QtWidgets.QHBoxLayout(); h.setSpacing(4)
        h.addWidget(self.b_ofis, 1); h.addWidget(self.b_avukat, 1)
        v.addLayout(h)

        bolum("Takip durumu (birden fazla seçilebilir)")
        self.alt_widget = QtWidgets.QWidget()
        self.alt_grid = QtWidgets.QGridLayout(self.alt_widget)
        self.alt_grid.setContentsMargins(0, 0, 0, 0)
        self.alt_grid.setSpacing(4)
        self.alt_butonlar = {}
        self.alt_grid.setColumnStretch(0, 1)
        self.alt_grid.setColumnStretch(1, 1)
        for i, (no, ad) in enumerate(ALT_DURUM):
            b = QtWidgets.QPushButton(f"{no}. {ad}")
            b.setToolTip(f"{no}. {ad}")
            b.setCheckable(True)
            b.setObjectName("al2")
            b.setMinimumWidth(0)
            b.setSizePolicy(QtWidgets.QSizePolicy.Policy.Ignored, QtWidgets.QSizePolicy.Policy.Fixed)
            b.setStyleSheet("text-align: left; padding: 5px 6px; font-size: 11px;")
            b.clicked.connect(self.panel_degisti)
            self.alt_grid.addWidget(b, i // 2, i % 2)
            self.alt_butonlar[no] = b
        v.addWidget(self.alt_widget)

        bolum("Not")
        self.t_not = QtWidgets.QPlainTextEdit(); self.t_not.setMinimumHeight(140); self.t_not.setFixedHeight(140); v.addWidget(self.t_not)

        self.p_ayrinti = QtWidgets.QLabel(); self.p_ayrinti.setWordWrap(True); self.p_ayrinti.setTextFormat(Qt.TextFormat.RichText)
        v.addWidget(self.p_ayrinti)
        # SBM bilgileri bölümü gizlendi
        self.p_sbm = QtWidgets.QLabel(); self.p_sbm.hide()
        v.addStretch(1)

        self.kayit_zamani = QtCore.QTimer(self); self.kayit_zamani.setSingleShot(True); self.kayit_zamani.setInterval(600)
        self.kayit_zamani.timeout.connect(self.panel_kaydet)
        for w in (self.s_htip, self.s_yer):
            w.degisti.connect(self.panel_degisti)
        for b in (self.b_ofis, self.b_avukat):
            b.clicked.connect(self.panel_degisti)
        self.c_urun.currentIndexChanged.connect(self.panel_degisti)
        self._tarih_bicim(self.e_gord); self._tarih_bicim(self.e_gelis); self._tarih_bicim(self.e_mail)
        for e in (self.e_gord, self.e_mail, self.e_servis, self.e_tel, self.e_gelis, self.e_plaka, self.e_model, self.e_sirket):
            e.textEdited.connect(self.panel_degisti)
        self.t_not.textChanged.connect(self.panel_degisti)

    def _zamanlayicilar(self):
        self.t_yenile = QtCore.QTimer(self); self.t_yenile.setInterval(8000); self.t_yenile.timeout.connect(self.yenile)
        self.t_sayac = QtCore.QTimer(self); self.t_sayac.setSingleShot(True); self.t_sayac.setInterval(300)
        self.t_sayac.timeout.connect(self.listeyi_yenile)
        self.t_ev_kaydet = QtCore.QTimer(self); self.t_ev_kaydet.setInterval(10000); self.t_ev_kaydet.timeout.connect(self.ev_kaydet)
        self.t_ev_hepsi = QtCore.QTimer(self); self.t_ev_hepsi.setInterval(15 * 60 * 1000); self.t_ev_hepsi.timeout.connect(lambda: self.evrak_hepsi(True))
        for t in (self.t_yenile, self.t_ev_kaydet, self.t_ev_hepsi):
            t.start()
        self.t_durum = QtCore.QTimer(self); self.t_durum.setInterval(1000); self.t_durum.timeout.connect(self.durum_yaz)
        self.t_durum.start()
        self.t_varlik = QtCore.QTimer(self); self.t_varlik.setInterval(15000); self.t_varlik.timeout.connect(self.varlik_guncelle); self.t_varlik.start()
        self.t_secili_evrak = QtCore.QTimer(self); self.t_secili_evrak.setInterval(15000); self.t_secili_evrak.timeout.connect(self.secili_evrak_yenile); self.t_secili_evrak.start()
        self.t_gorunen = QtCore.QTimer(self); self.t_gorunen.setSingleShot(True); self.t_gorunen.setInterval(500)
        self.t_gorunen.timeout.connect(self.gorunen_tara)
        self._indirme_suruyor = False
        self.t_indirilen = QtCore.QTimer(self); self.t_indirilen.setInterval(3000)
        self.t_indirilen.timeout.connect(self.indirilen_tara); self.t_indirilen.start()

    # --------------------------------------------------------------- veri akışı
    def ilk_yukle(self):
        y = self.yukleme
        y.goster("Sunucuya bağlanılıyor…")
        try:
            self.depo.bekleyenleri_aktar()
            self.tum = self.depo.tum(ilerleme=lambda i, n: y.ilerle(i, n, "Kayıtlar okunuyor"))
            y.goster("Silinen kayıtlar kontrol ediliyor…")
            self.kurtarilan = self.depo.otomatik_kurtar()
        except OSError:
            pass
        if self.kurtarilan:
            self.kurtar_bant.setText("🛟 " + f"{len(self.kurtarilan)} ihbar kurtarıldı: " +
                                     ", ".join(f"{r} ({k})" for r, k in self.kurtarilan[:6]))
            self.kurtar_bant.show()
        self.tum = self.depo.tum()
        self.son_yenileme = dt.datetime.now()
        y.goster("Tablo hazırlanıyor…")
        self.hepsini_hazirla()
        self.listeyi_yenile()
        y.kapat()
        self.evrak_hepsi(False)
        is_ = ArkaIs(lambda: self.depo.gunluk_yedek())
        is_.bitti.connect(lambda r: self.bilgi(f"Günlük yedek alındı: {r.name}") if isinstance(r, Path) else None)
        QtCore.QThreadPool.globalInstance().start(is_)
        self.varlik_guncelle()
        from .yerlesim_yama import uygula
        uygula(self)
        from . import kusur
        kusur.kur(self)
        from . import guncel_dugme
        guncel_dugme.kur(self)
        yonetici.kur(self)
        from . import evrak_sutun, yonetici_ek
        evrak_sutun.kur(self)
        yonetici_ek.kur(self)
        from . import mesaj
        mesaj.kur(self)

    def _ozet(self, k: dict) -> dict:
        sbm = k.get("sbm") or {}
        t = k.get("takip") or {}
        e = gorunum.etkin(k)
        return {"plaka": e["plaka"],
                "sbm": {"urun": e["urun"] or "", "atama_tarihi": sbm.get("atama_tarihi") or ""},
                "arsiv": {"tarih": (k.get("arsiv") or {}).get("tarih") or ""},
                "takip": {"klasor": t.get("klasor") or "", "gelis": t.get("gelis") or ""}}

    def hazirla_bir(self, ref: int):
        h = gorunum.hazirla(self.tum[ref], self.ev.get(ref))
        h["arama_k"] = h["arama"].replace(" ", "")
        t = self.tum[ref].get("takip") or {}
        h["fav"] = 2 if t.get("fav_genel") else (1 if t.get(self.fav_anahtar) else 0)
        if not self.ev.get(ref) and not self.yakin_mi(ref) and self.tum[ref].get("durum") != "ret":
            h["evrak_metin"] = "—"
            h["facet"]["evrak"] = "Taranmadı"
        self.hazir[ref] = h

    def hepsini_hazirla(self):
        self.hazir = {}
        for ref in self.tum:
            self.hazirla_bir(ref)

    def yakin_mi(self, ref: int) -> bool:
        return (dt.date.today() - gorunum.sira_anahtari(self.tum[ref])[0]).days <= TARAMA_GUN

    def evrak_hepsi(self, yenile: bool):
        if yenile:
            self.isci.indeksi_yenile()
            self.taranan.clear()
        yakin = [r for r in sorted(self.tum, reverse=True)
                 if self.tum[r].get("durum") not in ("ret", "kapandi") and self.yakin_mi(r)]
        self.isci.iste([(r, self._ozet(self.tum[r])) for r in yakin], False)
        self.ev_toplam = self.isci.bekleyen()
        self.evrak_ilerleme()
        self.t_gorunen.start()

    def gorunen_tara(self):
        """Ekrandaki sayfada olup bu açılışta taranmamış dosyaları öne alır."""
        dilim = self.liste[self.sayfa * SAYFA:(self.sayfa + 1) * SAYFA]
        isler = [(r, self._ozet(self.tum[r])) for r in dilim
                 if r not in self.taranan and self.tum[r].get("durum") != "ret"]
        if isler:
            self.isci.iste(isler, True)
            self.evrak_ilerleme()

    def evrak_ilerleme(self):
        kalan = self.isci.bekleyen()
        self.ev_toplam = max(self.ev_toplam, kalan)
        if kalan <= 0:
            self.ev_etiket.hide(); self.ev_cubuk.hide(); self.ev_toplam = 0
            return
        biten = self.ev_toplam - kalan
        self.ev_cubuk.setRange(0, self.ev_toplam); self.ev_cubuk.setValue(biten)
        self.ev_etiket.setText(f"Evrak klasörleri taranıyor {biten}/{self.ev_toplam}")
        self.ev_etiket.show(); self.ev_cubuk.show()

    def evrak_geldi(self, ref: int, s: dict):
        self.ev[ref] = s
        self.taranan.add(ref)
        self.ev_kirli = True
        if ref in self.tum:
            self.hazirla_bir(ref)
            self.satir_guncelle(ref)
            if ref == self.sec and not self.kayit_zamani.isActive():
                self.panel_doldur(ref, sadece_evrak=True)
        self.t_sayac.start()
        self.evrak_ilerleme()

    def ev_kaydet(self):
        if self.ev_kirli:
            self._yaz_json(self._ev_yol, {str(k): v for k, v in self.ev.items()})
            self.ev_kirli = False

    def yenile(self):
        if self._islem:
            return
        try:
            yeni = self.depo.tum()
        except OSError:
            return
        self.son_yenileme = dt.datetime.now()
        if self.depo.sunucu_hatasi:
            return
        degisen = [r for r, k in yeni.items() if r not in self.tum or self.tum[r].get("v") != k.get("v")]
        silinen = [r for r in self.tum if r not in yeni]
        if not degisen and not silinen:
            return
        self.tum = yeni
        for r in silinen:
            self.hazir.pop(r, None)
        ozet = []
        for r in degisen:
            onceki = (self.hazir.get(r, {}).get("k", {}).get("takip") or {})
            yeni_t = yeni[r].get("takip") or {}
            self.hazirla_bir(r)
            if r not in self.ev or onceki.get("klasor") != yeni_t.get("klasor") or onceki.get("gelis") != yeni_t.get("gelis"):
                ozet.append((r, self._ozet(yeni[r])))
        if ozet:
            self.isci.iste(ozet, True)
        self.listeyi_yenile()
        if self.sec in degisen and not self.kayit_zamani.isActive():
            self.panel_doldur(self.sec)

    def yenile_zorla(self):
        self.kayit_zamani.stop()
        self.panel_kaydet()                      # yazılmakta olan not kaybolmasın
        try:
            self.depo.bekleyenleri_aktar()
            self.tum = self.depo.tum()
        except OSError:
            self.bilgi("Yenilenemedi: sunucuya erişilemiyor")
            return
        if not self.depo.sunucu_hatasi:
            self.son_yenileme = dt.datetime.now()
        self.hepsini_hazirla()
        self.listeyi_yenile()
        if self.sec is not None:
            self.panel_doldur(self.sec)
        self.evrak_hepsi(True)
        self.bilgi("Sunucu yok, eldeki kayıtlar gösteriliyor" if self.depo.sunucu_hatasi else "Yenilendi", 3000)

    def durum_yaz(self):
        ok = not self.depo.sunucu_hatasi and self.depo.sunucu_var()
        bekleyen = self.depo.bekleyen_sayisi()
        t = getattr(self, "son_yenileme", None)
        t = t.strftime("%H:%M:%S") if t else "—"
        renk = "#22a06b" if ok else "#e5484d"
        yazi = f"<span style='color:{renk}'>● Sunucu {'bağlı' if ok else 'YOK'}</span> · son yenileme {t}"
        if bekleyen:
            yazi += f" · <b style='color:#e5484d'>{bekleyen} kayıt sunucuya aktarılmayı bekliyor</b>"
        if self.ana_pc:
            yazi += " · Yönetici"
        self.durum_etiketi.setText(yazi)

    # ---------------------------------------------------------- liste ve tablo
    def filtre_sec(self, anahtar):
        self.filtre = anahtar
        self.listeyi_yenile(ilk_sayfa=True)

    def listeyi_yenile(self, ilk_sayfa: bool = False):
        q = evrak.sade(self.arama.text().strip())
        qs = q.replace(" ", "")
        temel = []
        for ref, h in self.hazir.items():
            if not gorunum.sayac_uyar(self.filtre, h):
                continue
            if q and q not in h["arama"] and qs not in h["arama_k"]:
                continue
            temel.append(ref)
        self.facet_yenile(temel)
        liste = [r for r in temel if all(not sec or sec.intersection(gorunum.cok(self.hazir[r]["facet"][a]))
                                         for a, sec in self.fsec.items())]
        liste.sort(key=lambda r: gorunum.sira_anahtari(self.hazir[r]["k"]), reverse=True)   # atama tarihine göre
        self.liste = liste
        if ilk_sayfa:
            self.sayfa = 0
        son = max(0, (len(liste) - 1) // SAYFA)
        self.sayfa = min(self.sayfa, son)
        for anahtar, ad in gorunum.SAYAC_ADLARI:
            n = sum(1 for h in self.hazir.values() if gorunum.sayac_uyar(anahtar, h))
            self.sayaclar[anahtar].setText(f"{ad}\n{n}")
        self.tablo_doldur()

    def tablo_doldur(self):
        dilim = self.liste[self.sayfa * SAYFA:(self.sayfa + 1) * SAYFA]
        self._dolduruluyor = True
        self.tablo.clearSelection(); self.tablo.setCurrentCell(-1, -1)
        self.tablo.setRowCount(len(dilim))
        for r, ref in enumerate(dilim):
            self.satir_yaz(r, ref)
        self._dolduruluyor = False
        if self.sec in dilim:
            self.tablo.selectRow(dilim.index(self.sec))
        toplam = max(1, (len(self.liste) - 1) // SAYFA + 1)
        self.sayfa_etiket.setText(f"{len(self.liste)} ihbar · sayfa {self.sayfa + 1}/{toplam}")
        self.onceki.setEnabled(self.sayfa > 0)
        self.sonraki.setEnabled(self.sayfa + 1 < toplam)
        self.t_gorunen.start()

    def satir_yaz(self, r: int, ref: int):
        h = self.hazir[ref]; k = h["k"]; e = h["e"]
        t = k.get("takip") or {}
        not_ = (t.get("not") or "") + (f"   [Mail: {t['mail']}]" if t.get("mail") else "")
        servis = e["servis"] + ("\n" + e["telefon"] if e["telefon"] else "")
        metin = [f"{ref}\n{k.get('hasar_no', '')}", e["plaka"], f"{e['sirket'] or '—'}\n{e['urun']}", servis,
                 h["atama"], h["evrak_metin"], "", not_, ""]
        sid = h["siddet"]
        zemin = AKTIF["alt"] if r % 2 else AKTIF["kart"]
        for c, m in enumerate(metin):
            it = QtWidgets.QTableWidgetItem(m)
            it.setData(ROL_REF, ref)
            if c == 0:
                it.setData(ROL_OZEL, (ref, k.get("hasar_no", ""), sid))
                it.setToolTip("Üst satır SBM no, alt satır dosya no: tıklayınca kopyalanır")
            if c == 1:
                it.setData(ROL_OZEL, (e["plaka"], e["marka_model"]))
            if c == 4 and "(arşiv)" in m:
                it.setForeground(QtGui.QColor("#94a3b8"))
            if c == 5:
                it.setData(ROL_OZEL, h["kutular"])
            if c == 6:
                it.setData(ROL_OZEL, h["etiket"])
            if c == 8:
                it.setData(ROL_OZEL, (h.get("fav", 0), gorunum.durum_nokta_rengi(k)))
                ipucu = {0: "Favoriye ekle (sadece sen görürsün)", 1: "Kişisel favori. Tıkla: genel favori yap (herkes görür)",
                         2: "Genel favori (herkes görür). Tıkla: favoriden çıkar"}[h.get("fav", 0)]
                if h["uy"]:
                    ipucu = "\n".join("● " + u["metin"] for u in h["uy"]) + "\n—\n" + ipucu
                it.setToolTip(ipucu)
            it.setBackground(QtGui.QColor(zemin))
            self.tablo.setItem(r, c, it)

    # ------------------------------------------------------------- favori / filtre
    def hucre_tiklandi(self, r: int, c: int):
        if c != 8:
            return
        it = self.tablo.item(r, 0)
        if it is not None:
            self.favori_degistir(it.data(ROL_REF))

    def favori_degistir(self, ref: int):
        """boş -> kişisel (sadece ben) -> genel (herkes) -> boş"""
        durum = self.hazir[ref].get("fav", 0)
        if durum == 0:
            degisim = {f"takip.{self.fav_anahtar}": True}
        elif durum == 1:
            degisim = {"takip.fav_genel": True, f"takip.{self.fav_anahtar}": None}
        else:
            degisim = {"takip.fav_genel": None, f"takip.{self.fav_anahtar}": None}
        self._islem = True
        try:
            self.tum[ref] = self.depo.kaydet(ref, degisim, kaynak="elle")
        finally:
            self._islem = False
        self.hazirla_bir(ref)
        self.satir_guncelle(ref)
        if ref == self.sec:
            self._fav_buton_guncelle(self.hazir[ref].get("fav", 0))
        self.t_sayac.start()

    def _filtre_paneli_kur(self):
        self.filtre_alan = QtWidgets.QScrollArea(); self.filtre_alan.setObjectName("panel")
        self.filtre_alan.setWidgetResizable(True)
        self.filtre_alan.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.filtre_alan.setMinimumWidth(230); self.filtre_alan.setMaximumWidth(340)
        ic = QtWidgets.QWidget(); ic.setObjectName("panelIc")
        v = QtWidgets.QVBoxLayout(ic); v.setContentsMargins(12, 10, 12, 12); v.setSpacing(4)
        ust = QtWidgets.QHBoxLayout()
        ust.addWidget(QtWidgets.QLabel("<b>Filtreler</b>")); ust.addStretch(1)
        b = QtWidgets.QPushButton("Temizle"); b.clicked.connect(self.filtre_temizle); ust.addWidget(b)
        v.addLayout(ust)
        self.f_liste, self.f_imza = {}, {}
        self.fsec = {a: set() for a, _ in gorunum.FACETLER}
        for ad, baslik in gorunum.FACETLER:
            acik = ad in ("takip", "onrapor", "mail", "evrak")
            b = QtWidgets.QPushButton(("▾ " if acik else "▸ ") + baslik); b.setObjectName("grup")
            lw = QtWidgets.QListWidget()
            lw.setSelectionMode(QtWidgets.QAbstractItemView.SelectionMode.MultiSelection)
            lw.itemSelectionChanged.connect(lambda a=ad: self.facet_degisti(a))
            v.addWidget(b); v.addWidget(lw); self.f_liste[ad] = lw
            lw.setVisible(acik)

            def ac_kapa(_=False, l=lw, d=b, ad_=baslik):
                l.setVisible(l.isHidden())
                d.setText(("▸ " if l.isHidden() else "▾ ") + ad_)

            b.clicked.connect(ac_kapa)
        v.addStretch(1)
        self.filtre_alan.setWidget(ic)

    def filtre_panel_goster(self, acik: bool):
        if acik:
            self.filtre_alan.show()
            boyut = self.bolucu.sizes()
            self.bolucu.setSizes([280, max(300, boyut[1] - 280), boyut[2]])
        else:
            self.filtre_alan.hide()

    def facet_degisti(self, ad: str):
        if self._f_doluyor:
            return
        self.fsec[ad] = {it.data(ROL_REF) for it in self.f_liste[ad].selectedItems()}
        self._filtre_dugme_yaz()
        self.listeyi_yenile(ilk_sayfa=True)

    def _filtre_dugme_yaz(self):
        n = sum(len(x) for x in self.fsec.values())
        self.filtre_dugme.setText("Filtreler" + (f" ({n})" if n else ""))

    def filtre_temizle(self):
        self.fsec = {a: set() for a, _ in gorunum.FACETLER}
        self.f_imza = {}
        self._filtre_dugme_yaz()
        self.listeyi_yenile(ilk_sayfa=True)

    def facet_yenile(self, temel: list):
        """Her filtre grubunda 'değer (kaç dosya)' listesini güncelle (sayaç + arama sonucuna göre)."""
        for ad, _ in gorunum.FACETLER:
            sayim: dict = {}
            for r in temel:
                for v in gorunum.cok(self.hazir[r]["facet"][ad]):
                    sayim[v] = sayim.get(v, 0) + 1
            for v in self.fsec[ad]:
                sayim.setdefault(v, 0)
            ogeler = sorted(sayim.items(), key=(lambda x: x[0]) if ad == "ay" else (lambda x: (-x[1], x[0])), reverse=(ad == "ay"))
            imza = tuple(ogeler) + tuple(sorted(self.fsec[ad]))
            if self.f_imza.get(ad) == imza:
                continue
            self.f_imza[ad] = imza
            lw = self.f_liste[ad]
            self._f_doluyor = True
            lw.clear()
            lw.setFixedHeight(min(len(ogeler), 7) * 27 + 8)
            for v, n in ogeler:
                it = QtWidgets.QListWidgetItem(f"{v}   ({n})")
                it.setData(ROL_REF, v)
                lw.addItem(it)
                it.setSelected(v in self.fsec[ad])
            self._f_doluyor = False

    def giris_degistir(self):
        """Sigorta sitesinde giriş yapıldı mı: evet/hayır tek buton."""
        if self.sec is None:
            return
        t = (self.tum.get(self.sec) or {}).get("takip") or {}
        yeni = None if t.get("giris") else {"zaman": simdi(), "pc": self.depo.pc, "kullanici": self.depo.kullanici}
        self.tum[self.sec] = self.depo.kaydet(self.sec, {"takip.giris": yeni}, kaynak="elle")
        self.hazirla_bir(self.sec); self.listeyi_yenile(); self.panel_doldur(self.sec, sadece_evrak=True)

    def secili_evrak_yenile(self):
        """Seçili olan dosyanın evrak/SBM klasörünü 15 sn'de bir yeniden tarar."""
        if self.sec is not None and self.sec in self.tum and not self.kayit_zamani.isActive():
            self.isci.iste([(self.sec, self._ozet(self.tum[self.sec]))], True)

    def varlik_guncelle(self):
        """Programı açık olanlar: her PC sunucuya 15 sn'de bir 'açığım' dosyası yazar, kapanınca siler (çökerse 1 dk sonra düşer)."""
        self.depo.varlik_yaz(True)
        kisiler = self.depo.varlik_oku()
        adlar = sorted({k for k, _ in kisiler})
        self.acik_etiket.setText("🟢 " + (", ".join(adlar[:3]) + (f" +{len(adlar) - 3}" if len(adlar) > 3 else "")))
        self.acik_etiket.setToolTip("\n".join(f"{k} · {pc}" for k, pc in kisiler) or "—")

    def yazdir_tikla(self):
        if self.sec is None:
            return
        t = (self.tum.get(self.sec) or {}).get("takip") or {}
        if not t.get("yazdirildi"):
            self.yazdir()
            return
        m = QtWidgets.QMenu(self)
        a1 = m.addAction("Tekrar yazdır"); a2 = m.addAction("İşareti kaldır")
        secilen = m.exec(self.b_yazdir.mapToGlobal(QtCore.QPoint(0, self.b_yazdir.height())))
        if secilen == a1:
            self.yazdir()
        elif secilen == a2:
            self.yazdi_kaldir()

    def satir_guncelle(self, ref: int):
        dilim = self.liste[self.sayfa * SAYFA:(self.sayfa + 1) * SAYFA]
        if ref in dilim:
            self._dolduruluyor = True
            self.satir_yaz(dilim.index(ref), ref)
            self._dolduruluyor = False

    def sayfa_git(self, d: int):
        self.sayfa += d
        self.tablo_doldur()

    def arama_enter(self):
        if len(self.liste) == 1:
            self.sec_ref(self.liste[0])

    def sec_ref(self, ref: int):
        if ref not in self.liste:
            self.arama.setText(""); self.filtre = "tum"; self.sayaclar["tum"].setChecked(True)
            self.listeyi_yenile(ilk_sayfa=True)
        if ref in self.liste:
            self.sayfa = self.liste.index(ref) // SAYFA
            self.sec = ref
            self.tablo_doldur()
            self.panel_doldur(ref)

    def secim_degisti(self):
        if self._dolduruluyor:
            return
        satirlar = self.tablo.selectionModel().selectedRows()
        if not satirlar:
            return
        ref = self.tablo.item(satirlar[0].row(), 0).data(ROL_REF)
        if ref == self.sec:
            return
        self.kayit_zamani.stop()
        self.panel_kaydet()
        self.sec = ref
        self.panel_doldur(ref)
        if ref in self.tum:
            self.isci.iste([(ref, self._ozet(self.tum[ref]))], True)

    # --------------------------------------------------------------------- panel
    def _fav_buton_guncelle(self, durum: int):
        if durum == 0:
            self.b_fav.setText("☆")
            self.b_fav.setStyleSheet(f"border: none; background: transparent; font-size: 20px; padding: 0; color: {AKTIF['na']};")
            self.b_fav.setToolTip("Favoriye ekle (sadece sen görürsün)")
        elif durum == 1:
            self.b_fav.setText("★")
            self.b_fav.setStyleSheet("border: none; background: transparent; font-size: 20px; padding: 0; color: #f5a623;")
            self.b_fav.setToolTip("Kişisel favori. Tıkla: genel favori yap (herkes görür)")
        else:
            self.b_fav.setText("★G")
            self.b_fav.setStyleSheet("border: none; background: transparent; font-size: 16px; font-weight: 700; padding: 0; color: #3b82f6;")
            self.b_fav.setToolTip("Genel favori (herkes görür). Tıkla: favoriden çıkar")

    def panel_doldur(self, ref: int, sadece_evrak: bool = False):
        h = self.hazir.get(ref)
        if not h:
            return
        k = h["k"]; ev = h["ev"]; t = k.get("takip") or {}; sbm = k.get("sbm") or {}
        self._dolduruluyor = True
        e = h["e"]
        self.p_baslik.setText(e["plaka"] or "—")
        self.p_baslik.setStyleSheet("font-size: 22px; font-weight: 800;")
        self._fav_buton_guncelle(h.get("fav", 0))
        urun = evrak.urun_adi(e["urun"]) or ""
        urun_renk = "#8b6fb0" if urun == "Kasko" else "#3b82f6" if urun == "Trafik" else "#8d96a3"
        urun_yazi = f" - <span style='color:{urun_renk}; font-weight:700;'>{urun}</span>" if urun else ""
        self.p_model.setTextFormat(Qt.TextFormat.RichText)
        self.p_model.setText(f"<span style='font-size:14.5px; font-weight:600;'>{e['sirket'] or '—'}{urun_yazi}</span>")
        self.p_model.show()
        self.p_servis.setText(e["servis"] or "—")
        self.p_servis.show()
        kop = lambda v: f"<a href='kopya:{v}' style='color:#4f5bd5; text-decoration:none;'><b>{v}</b> 📋</a>"
        self.p_alt.setText(f"SBM no {kop(ref)} · Dosya no {kop(k.get('hasar_no', ''))}<br>"
                           f"Geliş tarihi <b>{h['atama'].replace(chr(10), ' · ')}</b>")
        if h["uy"]:
            self.p_uyari.setText("<br>".join("⚠ " + u["metin"] for u in h["uy"])); self.p_uyari.show()
        else:
            self.p_uyari.hide()
        self._evrak_paneli(ev, h)
        if not sadece_evrak:
            self.foto_ara()
            self.s_htip.koy(t.get("htip", "")); self.s_yer.koy(t.get("yer", ""))
            self.b_ofis.setChecked(bool(t.get("ofis"))); self.b_avukat.setChecked(bool(t.get("avukatli")))
            self.e_gord.setText(t.get("gord", "")); self.e_mail.setText(t.get("mail", "")); self.e_mail.setStyleSheet("")
            secili = set(t.get("alt") or [])
            for no, b in self.alt_butonlar.items():
                b.blockSignals(True)
                b.setChecked(no in secili)
                b.blockSignals(False)
            self.e_plaka.setText(e["plaka"]); self.e_model.setText(e["marka_model"]); self.e_sirket.setText(e["sirket"])
            self.c_urun.setCurrentText(evrak.urun_adi(e["urun"]) or "")
            self.e_servis.setText(e["servis"]); self.e_tel.setText(e["telefon"])
            gd = uyari.gelis_tarihi(k)
            self.e_gelis.setText(f"{gd:%d.%m.%Y}" if gd else t.get("gelis", "")); self.e_gelis.setStyleSheet("")
            self.e_gelis.setReadOnly(gd is not None)                                   # tarih varsa sabit
            self.e_sirket.setReadOnly(bool(e["sirket"])); self.c_urun.setEnabled(not e["urun"])   # şirket ve ürün doluysa sabit
            self.e_gelis.setPlaceholderText(h["atama"].split("\n")[0] if h["atama"] != "—" else "gg.aa.yyyy")
            self.t_not.setPlainText(t.get("not", ""))
            self._mail_sayac(k)
        y = t.get("yazdirildi")
        self.b_yazdir.setText("✔ Yazdırıldı" if y else "🖨 Yazdır")
        self.b_yazdir.setToolTip("Tıkla: tekrar yazdır / işareti kaldır" if y else "Resmi yazdır ve yazdırıldı diye işaretle")
        self.b_yazdir.setObjectName("yazdi" if y else "")
        self.b_yazdir.setStyleSheet("")
        self.b_yazdir.style().unpolish(self.b_yazdir); self.b_yazdir.style().polish(self.b_yazdir)
        g = t.get("giris")
        self.b_giris.setText("✔ Giriş yapıldı" if g else "🔑 Giriş yapılmadı")
        self.b_giris.setToolTip(f"{g.get('kullanici', '')} · {g.get('zaman', '')[:16].replace('T', ' ')}" if g else "Sigorta sitesinde girişler yapıldı mı? Tıkla: yapıldı diye işaretle")
        self.b_giris.setObjectName("yazdi" if g else "")
        self.b_giris.style().unpolish(self.b_giris); self.b_giris.style().polish(self.b_giris)
        ayr = []
        if y:
            ayr.append(f"🖨 Yazdırıldı: {y.get('zaman', '')[:16].replace('T', ' ')} · {y.get('pc', '')}")
        ayr.append(f"<span style='color:#94a3b8'>v{k.get('v', 0)} · {k.get('guncelleyen', '')} · {(k.get('guncelleme') or '')[:16].replace('T', ' ')}</span>")
        self.p_ayrinti.setText("<br>".join(ayr))
        self.p_sbm.setText("<br>".join(f"<span style='color:#6b7686'>{a}</span>: {v}" for a, v in sbm.items()) or "—")
        self._dolduruluyor = False

    def _arka(self, fn, sonra):
        i = ArkaIs(fn); i.setAutoDelete(False); self._isler.add(i)
        i.bitti.connect(lambda r, i=i: (self._isler.discard(i), sonra(r)))
        QtCore.QThreadPool.globalInstance().start(i)

    def foto_ara(self):
        ref = self.sec
        if ref == self.foto_ref or ref not in self.hazir:
            return
        self.foto_ref, self.foto_liste = ref, []
        self.b_foto.hide()
        h = self.hazir[ref]
        kok, k, plaka = self.ay.evrak_kok, h["k"], h["e"]["plaka"]
        self._arka(lambda: foto.bul(kok, k, plaka), lambda r: self.foto_bulundu(ref, r))

    def foto_bulundu(self, ref, r):
        if ref == self.sec and isinstance(r, list) and r:
            self.foto_liste = r
            self.foto_kontrol()

    def foto_kontrol(self):
        ref, kaynak = self.sec, list(self.foto_liste)
        if ref != self.foto_ref or not kaynak or ref not in self.ev or ref in self.foto_kopya:
            return
        hedef = self.ev[ref].get("klasor")
        self._arka(lambda: len(foto.eksikler(kaynak, hedef)), lambda n: self.foto_goster(ref, n))

    def foto_goster(self, ref, n):
        if ref != self.sec or ref in self.foto_kopya or not isinstance(n, int):
            return
        self.b_foto.setVisible(n > 0)
        if n:
            self.b_foto.setText(f"📷 Eksper fotoğrafları bulundu ({n} dosya), aktar")
            self.b_foto.setEnabled(True)

    def foto_aktar(self):
        ref, hedef = self.sec, (self.ev.get(self.sec) or {}).get("klasor")
        if not hedef:
            QtWidgets.QMessageBox.information(self, "Eksper fotoğrafları", "Önce dosyanın plaka klasörünü seç ya da aç.")
            return
        kaynak = list(self.foto_liste)
        metin = "\n".join(f"{p.parent.name} / {p.name}" for p in kaynak)
        cevap = QtWidgets.QMessageBox.question(self, "Eksper fotoğrafları", f"Aktarılsın mı?\n\n{metin}\n\nHedef: {hedef}")
        if cevap != QtWidgets.QMessageBox.StandardButton.Yes:
            return
        self.foto_kopya.add(ref)
        self.b_foto.setEnabled(False); self.b_foto.setText("Kopyalanıyor…")
        self._arka(lambda: foto.aktar(kaynak, hedef), lambda r: self.foto_aktarildi(ref, r))

    def foto_aktarildi(self, ref, r):
        self.foto_kopya.discard(ref)
        hata = isinstance(r, Exception)
        if hata:
            QtWidgets.QMessageBox.warning(self, "Eksper fotoğrafları", f"Kopyalanamadı:\n{r}")
        else:
            self.bilgi(f"{r} dosya kopyalandı")
        if ref == self.sec:
            self.b_foto.setEnabled(True)
            self.b_foto.setText("Tekrar dene" if hata else "✔ Fotoğraflar aktarıldı")
            self.b_foto.setVisible(hata)
            self.isci.iste([(ref, self._ozet(self.tum[ref]))], True)

    def _evrak_paneli(self, ev, h):
        while self.p_evrak_kutu_l.count():
            w = self.p_evrak_kutu_l.takeAt(0).widget()
            if w:
                w.deleteLater()
        if not ev:
            self.p_evrak.setText("Taranıyor…"); self._klasor_butonlari(None); self.kl_secim.hide(); return
        renkler = {
            "ok": ("#22a06b", "#ffffff", "#1c8759"),
            "miss": ("#e5484d", "#ffffff", "#c93b40"),
            "warn": ("#e8791e", "#ffffff", "#c46212"),
            "na": (AKTIF["alt"], AKTIF["soluk"], AKTIF["kenar"]),
        }
        dy = ev.get("dosya_yollari") or {}
        for i, ((kod, _), (ad, durum, ipucu)) in enumerate(zip(gorunum.KUTULAR, h["kutular"])):
            bg, fg, br = renkler[durum]
            if kod == "TUT":
                yollar = []
                for x in gorunum.TUTANAK_GRUBU:
                    yollar += dy.get(x, [])
            else:
                yollar = list(dy.get(kod, []))
            btn = QtWidgets.QPushButton(ad)
            btn.setToolTip(ipucu + (f"\nTıkla: {len(yollar)} dosya açılır" if yollar else ""))
            btn.setCursor(Qt.CursorShape.PointingHandCursor if yollar else Qt.CursorShape.ArrowCursor)
            btn.setStyleSheet(
                f"QPushButton {{ background: {bg}; color: {fg}; border: 1px solid {br}; "
                "border-radius: 5px; padding: 4px 2px; font-size: 10.5px; font-weight: 700; }"
                "QPushButton:hover { opacity: 0.9; }"
            )
            if yollar:
                btn.clicked.connect(lambda _=False, ys=yollar: [ac(y) for y in ys])
            else:
                btn.setEnabled(False)
            self.p_evrak_kutu_l.addWidget(btn, i // 4, i % 4)
        satir = f"<b>{h['evrak_metin']}</b>"
        if ev.get("belirsiz"):
            satir += "<br><span style='color:#b7791f'>Genel ehliyet/ruhsat var (sigortalı mı mağdur mu belirsiz)</span>"
        if ev.get("foto"):
            satir += f"<br><span style='color:#6b7686'>{ev['foto']} fotoğraf</span>"
        if ev.get("durum") == "urun_yok":
            satir += "<br><span style='color:#6b7686'>Ürün (Trafik/Kasko) bilinmiyor, zorunlu kontrol yok</span>"
        if ev.get("durum") == "evrak_klasoru_yok":
            satir += "<br><span style='color:#6b7686'>Plaka klasörü var, EVRAK klasörü yok</span>"
        if ev.get("durum") == "klasor_yok":
            satir += "<br><span style='color:#6b7686'>Plaka klasörü bulunamadı</span>"
        if ev.get("durum") == "hata":
            satir += f"<br><span style='color:#e5484d'>Tarama hatası: {ev.get('hata', '')}</span>"
        self.p_evrak.setText(satir)
        self._klasor_butonlari(ev)
        self.kl_combo.clear()
        if ev.get("durum") == "coklu":
            for a in ev.get("adaylar", []):
                self.kl_combo.addItem(Path(a).parent.parent.name + " / " + Path(a).name, a)
            self.kl_secim.show()
        else:
            self.kl_secim.hide()

    def _klasor_butonlari(self, ev):
        while self.p_klasor_l.count():
            w = self.p_klasor_l.takeAt(0).widget()
            if w:
                w.deleteLater()
        butonlar = []
        eksik_acilabilir = False
        if ev and ev.get("klasor"):
            kl = Path(ev["klasor"])
            altlar = ev.get("alt_klasorler", [])
            butonlar.append(("📁 Ana Klasör", lambda: ac(kl)))
            butonlar += [(f"📂 {a}", lambda y=kl / a: ac(y)) for a in altlar]
            eksik_acilabilir = True
        else:
            altlar = []
            eksik_acilabilir = bool(ev) and ev.get("durum") == "klasor_yok"
        if eksik_acilabilir:
            var = [evrak.sade(a) for a in altlar]
            for ad in ("EVRAK", "HASAR", "SBM", "OLAY", "ONARIM"):
                s = evrak.sade(ad)
                if any(v.startswith(s) if s == "evrak" else v == s for v in var):
                    continue
                butonlar.append((f"➕ {ad}", lambda a=ad: self.klasor_olustur(a)))
        butonlar.append(("Klasörü elle seç…", self.klasor_sec_elle))
        for i, (ad, is_) in enumerate(butonlar):
            b = QtWidgets.QPushButton(ad)
            b.clicked.connect(lambda _=False, f=is_: f())
            self.p_klasor_l.addWidget(b, i // 3, i % 3)

    def klasor_olustur(self, alt: str):
        if self.sec is None or self.sec not in self.hazir:
            return
        h = self.hazir[self.sec]
        mevcut = (self.ev.get(self.sec) or {}).get("klasor")
        if mevcut:
            ana = Path(mevcut)
        else:
            plaka = arsiv.plaka_duzelt(h["e"]["plaka"] or "")
            plaka = re.sub(r'[\\/:*?"<>|]+', " ", plaka).strip()
            if not plaka:
                QtWidgets.QMessageBox.warning(self, "Yeni klasör", "Plaka bilgisi boş, klasör oluşturulamadı.")
                return
            gd = uyari.gelis_tarihi(h["k"]) or dt.date.today()
            ana = Path(self.ay.evrak_kok) / str(gd.year) / config.ay_klasoru(gd.month) / "OTO HASAR" / plaka
        hedef = ana / alt
        try:
            hedef.mkdir(parents=True, exist_ok=True)
        except OSError as ex:
            QtWidgets.QMessageBox.warning(self, "Yeni klasör", f"Klasör oluşturulamadı:\n{hedef}\n\n{ex}")
            return
        if mevcut:
            self.isci.iste([(self.sec, self._ozet(self.tum[self.sec]))], True)
        else:
            self._klasor_yaz(str(ana))
        ac(hedef)
        self.bilgi(f"Klasör oluşturuldu: {hedef}", 5000)

    def _klasor_yaz(self, yol: str):
        if self.sec is None:
            return
        self.tum[self.sec] = self.depo.kaydet(self.sec, {"takip.klasor": yol}, kaynak="elle")
        self.ev.pop(self.sec, None)
        self.hazirla_bir(self.sec)
        self.isci.iste([(self.sec, self._ozet(self.tum[self.sec]))], True)
        self.listeyi_yenile()
        self.panel_doldur(self.sec)

    def klasor_sec_combo(self):
        if self.kl_combo.currentData():
            self._klasor_yaz(self.kl_combo.currentData())

    def klasor_sec_elle(self):
        yol = QtWidgets.QFileDialog.getExistingDirectory(self, "Plaka klasörünü seç")
        if yol:
            self._klasor_yaz(yol)

    # ------------------------------------------------------- kaydetme / yazdırma
    def panel_degisti(self, *_):
        if not self._dolduruluyor and self.sec is not None:
            self.kayit_zamani.start()

    def _panel_degisiklik(self, k: dict) -> dict:
        t = k.get("takip") or {}
        e = gorunum.etkin(k)
        alt = sorted(no for no, b in self.alt_butonlar.items() if b.isChecked())
        gelis = self.e_gelis.text().strip()
        if self.e_gelis.isReadOnly():
            gelis = t.get("gelis", "")
        if gelis and uyari._tarih(gelis) is None:                 # geçersiz tarih kaydedilmez, kutu kırmızı olur
            self.e_gelis.setStyleSheet("border: 2px solid #e5484d;")
            gelis = t.get("gelis", "")
        else:
            self.e_gelis.setStyleSheet("")
        plaka = self.e_plaka.text().strip()
        yeni = {"htip": self.s_htip.al(), "yer": self.s_yer.al(), "ofis": 1 if self.b_ofis.isChecked() else 0,
                "avukatli": self.b_avukat.isChecked(), "gord": self._gord_gecerli(t),
                "mail": self._mail_gecerli(t), "not": self.t_not.toPlainText().strip(),
                "gelis": gelis, "alt": alt}
        d = {}
        for anahtar, deger in yeni.items():
            eski = t.get(anahtar)
            if anahtar == "alt":
                eski = sorted(eski or [])
            elif anahtar == "ofis":
                eski = 1 if eski else 0
            elif anahtar == "avukatli":
                eski = bool(eski)
            else:
                eski = eski or ""
            if eski != deger:
                d[f"takip.{anahtar}"] = deger
        # kullanıcı düzenlemeleri: gösterilen (etkin) değerden farklıysa takip.* olarak yazılır, SBM verisi ezilmez
        karsilastir = {
            "plaka": (arsiv.plaka_duzelt(plaka) if plaka else "", arsiv.plaka_duzelt(e["plaka"]) if e["plaka"] else ""),
            "marka_model": (self.e_model.text().strip(), e["marka_model"]),
            "sirket": (self.e_sirket.text().strip(), e["sirket"]),
            "urun": (self.c_urun.currentText(), evrak.urun_adi(e["urun"]) or ""),
            "servis": (self.e_servis.text().strip(), e["servis"]),
            "telefon": (self.e_tel.text().strip(), e["telefon"]),
        }
        kilitli = {"sirket": self.e_sirket.isReadOnly(), "urun": not self.c_urun.isEnabled()}
        for anahtar, (yeni_d, eski_d) in karsilastir.items():
            if yeni_d != eski_d and not kilitli.get(anahtar):
                d[f"takip.{anahtar}"] = yeni_d
        return d

    def _tarih_bicim(self, kutu):
        """Rakam yazınca noktaları kendisi koyar: 20052010 -> 20.05.2010"""
        def duzelt(metin):
            r = re.sub(r"\D", "", metin)[:8]
            yeni = r[:2] + ("." + r[2:4] if len(r) > 2 else "") + ("." + r[4:] if len(r) > 4 else "")
            if yeni != metin:
                kutu.setText(yeni)
        kutu.textEdited.connect(duzelt)

    def mail_bugun(self):
        if self.sec is not None:
            self.e_mail.setText(f"{dt.date.today():%d.%m.%Y}")
            self.panel_degisti()

    def _mail_gecerli(self, t):
        g = self.e_mail.text().strip()
        if g and uyari._tarih(g) is None:
            self.e_mail.setStyleSheet("border: 2px solid #e5484d;")
            return t.get("mail", "")
        self.e_mail.setStyleSheet("")
        return g

    def _mail_sayac(self, k):
        m = uyari.mail_gun(k)
        self.l_mail.setVisible(m is not None)
        if m is not None:
            renk = "#e5484d" if m >= 5 else "#d99a06" if m >= 2 else "#22a06b"
            self.l_mail.setText(f"{m}. gün" if m else "bugün")
            self.l_mail.setStyleSheet(f"background: {renk}; color: white; border-radius: 8px; padding: 2px 8px; font-weight: 700;")

    def _gord_gecerli(self, t):
        g = self.e_gord.text().strip()
        if g and uyari._tarih(g) is None:                 # yarım/geçersiz tarih kaydedilmez, kutu kırmızı olur
            self.e_gord.setStyleSheet("border: 2px solid #e5484d;")
            return t.get("gord", "")
        self.e_gord.setStyleSheet("")
        return g

    def panel_kaydet(self):
        ref = self.sec
        if ref is None or ref not in self.tum:
            return
        d = self._panel_degisiklik(self.tum[ref])
        if not d:
            return
        self._islem = True
        try:
            self.tum[ref] = self.depo.kaydet(ref, d, kaynak="elle")
        finally:
            self._islem = False
        if {"takip.plaka", "takip.urun", "takip.gelis"} & set(d):       # evrak klasörü/kuralı değişebilir
            self.ev.pop(ref, None)
            self.isci.iste([(ref, self._ozet(self.tum[ref]))], True)
        self.hazirla_bir(ref)
        self.satir_guncelle(ref)
        self.t_sayac.start()
        self.panel_doldur(ref, sadece_evrak=True)
        self.foto_kontrol()
        self.bilgi("Kaydedildi", 2000)

    def resim_yolu(self, k: dict):
        ref = k.get("ref")
        klasorler = [self.ay.red_arsiv, self.ay.kabul_arsiv] if k.get("durum") == "ret" else [self.ay.kabul_arsiv, self.ay.red_arsiv]
        for kl in klasorler:
            for ad in (k.get("arsiv") or {}).get("dosyalar", []):
                if (Path(kl) / ad).exists():
                    return Path(kl) / ad
            try:
                for p in sorted(Path(kl).glob(f"{ref} - *")):
                    if p.suffix.lower() in (".png", ".jpg", ".jpeg", ".pdf"):
                        return p
            except OSError:
                pass
        return None

    def resim_ac(self, yazdir: bool) -> bool:
        k = self.tum.get(self.sec)
        yol = self.resim_yolu(k) if k else None
        if not yol:
            QtWidgets.QMessageBox.information(self, "Resim", "Bu ihbarın resmi arşiv klasöründe bulunamadı.")
            return False
        return ac(yol, yazdir)

    def yazdir(self):
        if self.sec is None:
            return
        if self.resim_ac(True):
            y = {"zaman": simdi(), "pc": self.depo.pc, "kullanici": self.depo.kullanici}
            self.tum[self.sec] = self.depo.kaydet(self.sec, {"takip.yazdirildi": y}, kaynak="elle")
            self.hazirla_bir(self.sec); self.listeyi_yenile(); self.panel_doldur(self.sec, sadece_evrak=True)

    def yazdi_kaldir(self):
        if self.sec is not None:
            self.tum[self.sec] = self.depo.kaydet(self.sec, {"takip.yazdirildi": None}, kaynak="elle")
            self.hazirla_bir(self.sec); self.listeyi_yenile(); self.panel_doldur(self.sec, sadece_evrak=True)

    # --------------------------------------------------------------------- pano
    def ana_pc_degisti(self, acik: bool):
        self.ana_pc = acik
        self._yaz_json(self._ayar_yol, {**self._json(self._ayar_yol), "ana_pc": acik})

    def pano_degisti(self):
        if self._islem:
            return
        pano = QtWidgets.QApplication.clipboard()
        metin = pano.text() or ""
        no = metin.strip()
        if re.fullmatch(r"\d{18}", no):
            QtCore.QTimer.singleShot(0, lambda n=no: self.tramer_sor(n))
            return
        liste = kopya.liste_coz(metin)
        if liste is not None:
            self.liste_aktar(liste, pano, metin)
            return
        payload = kopya.pano_coz(metin)
        if payload is None:
            return
        self._islem = True
        try:
            ref = int(payload["ref"])
            mime = pano.mimeData()
            resim = pano.image() if mime is not None and mime.hasImage() else None   # Tampermonkey resmi de koyduysa
            kayit = kopya.kopyayi_isle(self.depo, payload)
        except (OSError, ValueError, KeyError) as e:
            self.bilgi(f"Kopya işlenemedi: {e}")
            return
        finally:
            self._islem = False
        if resim is not None and not resim.isNull():
            kayit = self.resim_kaydet(kayit, resim)
        if pano.text() == metin:
            pano.clear()
        self.tum[ref] = kayit
        self.hazirla_bir(ref)
        self.isci.iste([(ref, self._ozet(kayit))], True)
        QtWidgets.QApplication.beep()
        self.bilgi(f"{ref} kaydedildi ({kayit.get('durum')})")
        self.filtre = "tum" if kayit.get("durum") != "ret" else "ret"
        self.sayaclar[self.filtre].setChecked(True)
        self.arama.blockSignals(True); self.arama.setText(""); self.arama.blockSignals(False)
        self.listeyi_yenile(ilk_sayfa=True)
        self.sec_ref(ref)

    def tramer_sor(self, no: str):
        ref = self.sec
        if self._tramer_acik:
            return
        if ref not in self.hazir:
            self.bilgi("Tramer no kopyalandı ama seçili dosya yok")
            return
        if no in ((self.tum[ref].get("takip") or {}).get("not") or ""):
            self.bilgi("Bu tramer no zaten notta")
            return
        self._tramer_acik = True
        try:
            m = QtWidgets.QMessageBox(self)
            m.setWindowTitle("Tramer no")
            m.setText(f"{no}\n\n{self.hazir[ref]['e']['plaka']} · SBM no {ref}\n\nBu dosyanın tramer numarası mı?")
            evet = m.addButton("Evet", QtWidgets.QMessageBox.ButtonRole.YesRole)
            m.addButton("Hayır", QtWidgets.QMessageBox.ButtonRole.NoRole)
            m.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
            m.exec()
        finally:
            self._tramer_acik = False
        if m.clickedButton() is not evet:
            return
        if ref == self.sec:
            self.kayit_zamani.stop()
            self.panel_kaydet()                       # yazılmakta olan not kaybolmasın
        t = self.tum[ref].get("takip") or {}
        not_ = f"Tramer No: {no}\n{t.get('not') or ''}".strip()
        alt = sorted(set(t.get("alt") or []) | {3})   # 3 = Tramer Girişi
        self.tum[ref] = self.depo.kaydet(ref, {"takip.not": not_, "takip.alt": alt}, kaynak="elle")
        self.hazirla_bir(ref)
        self.satir_guncelle(ref)
        if ref == self.sec:
            self.panel_doldur(ref)
        self.t_sayac.start()
        self.bilgi(f"Tramer no {ref} notuna yazıldı")

    def kopyala(self, metin):
        if str(metin).strip():
            QtWidgets.QApplication.clipboard().setText(str(metin))
            self.bilgi(f"Kopyalandı: {metin}", 2500)

    def kopyala_link(self, link: str):
        self.kopyala(link.split(":", 1)[1])

    def eventFilter(self, obj, ev):
        """Tabloda ilk sütun: üst satır SBM no, alt satır dosya no. Tıklayınca kopyalanır."""
        if (obj is self.tablo.viewport() and ev.type() == QtCore.QEvent.Type.MouseButtonRelease
                and ev.button() == Qt.MouseButton.LeftButton):
            idx = self.tablo.indexAt(ev.position().toPoint())
            if idx.isValid() and idx.column() == 0 and idx.data(ROL_REF) in self.hazir:
                ref = idx.data(ROL_REF)
                ust = ev.position().y() < self.tablo.visualRect(idx).center().y()
                self.kopyala(ref if ust else self.hazir[ref]["k"].get("hasar_no", ""))
        return super().eventFilter(obj, ev)

    def site_ac(self):
        if self.sec is None:
            return
        bulunan = siteler.site_bul(self.hazir[self.sec]["e"]["sirket"])
        if bulunan:
            ac(bulunan[1])
            self.bilgi(f"{bulunan[0]} hasar sistemi açılıyor…", 3000)
            return
        m = QtWidgets.QMenu(self)                      # şirket tanınmadıysa listeden seç
        for ad, url in siteler.hepsi():
            m.addAction(ad).setData(url)
        secilen = m.exec(self.b_site.mapToGlobal(QtCore.QPoint(0, self.b_site.height())))
        if secilen:
            ac(secilen.data())

    def resim_kaydet(self, kayit, img):
        """Panodaki ekran görüntüsünü SBM klasörüne 'ref - plaka - hasar no.png' olarak kaydeder."""
        e = gorunum.etkin(kayit)
        temiz = lambda x: re.sub(r'[\\/:*?"<>|]+', "-", str(x)).strip()
        ad = f"{kayit['ref']} - {temiz(arsiv.plaka_duzelt(e['plaka']))} - {temiz(kayit.get('hasar_no', ''))}.png"
        kl = Path(self.ay.kabul_arsiv)
        try:
            kl.mkdir(parents=True, exist_ok=True)
            if not img.save(str(kl / ad), "PNG"):
                raise OSError("dosya yazılamadı")
        except OSError as ex:
            self.bilgi(f"Resim kaydedilemedi: {ex}", 9000)
            return kayit
        return self.depo.kaydet(kayit["ref"], {"arsiv.dosyalar": [ad], "arsiv.tarih": simdi()[:19]}, kaynak="kopya")
    def indirilen_tara(self):
        if self._indirme_suruyor or not self.tum:
            return
        yol = self._json(self._ayar_yol).get("indirilenler")     # tarayıcı başka klasöre indiriyorsa
        kaynak = Path(yol) if yol else indirilen.klasor()
        self._indirme_suruyor = True
        tum, kabul, red = dict(self.tum), self.ay.kabul_arsiv, self.ay.red_arsiv
        self._arka(lambda: indirilen.tasi(kaynak, tum, kabul, red), self.indirilen_bitti)

    def indirilen_bitti(self, sonuc):
        self._indirme_suruyor = False
        if not isinstance(sonuc, list):
            self.bilgi(f"İndirilen resim taşınamadı: {sonuc}", 9000)
            return
        for ref, ad in sonuc:
            if ref not in self.tum:
                continue
            a = self.tum[ref].get("arsiv") or {}
            d = {"arsiv.dosyalar": sorted(set(a.get("dosyalar") or []) | {ad})}
            if not a.get("tarih"):
                d["arsiv.tarih"] = simdi()[:19]
            self.tum[ref] = self.depo.kaydet(ref, d, kaynak="kopya")
            self.hazirla_bir(ref)
            self.satir_guncelle(ref)
            QtWidgets.QApplication.beep()
            self.bilgi(f"Resim yakalandı ve arşive taşındı: {ad}")

    def liste_aktar(self, liste, pano, metin):
        self._islem = True
        try:
            yeni, guncel = kopya.liste_isle(self.depo, liste)
        except OSError as ex:
            self.bilgi(f"Liste aktarılamadı: {ex}", 9000)
            return
        finally:
            self._islem = False
        if pano.text() == metin:
            pano.clear()
        self.tum = self.depo.tum()
        self.hepsini_hazirla()
        self.listeyi_yenile(ilk_sayfa=True)
        self.evrak_hepsi(False)
        QtWidgets.QApplication.beep()
        self.bilgi(f"Listeden aktarıldı: {yeni} yeni, {guncel} güncellenen ihbar", 12000)

    def closeEvent(self, e):
        self.kayit_zamani.stop()
        self.panel_kaydet()
        self.ev_kaydet()
        self._yaz_json(self._ayar_yol, {**self._json(self._ayar_yol),
                                        "pencere": bytes(self.saveGeometry().toBase64()).decode()})
        self.depo.varlik_yaz(False)
        self.isci.durdur()
        self.isci.wait(2000)
        super().closeEvent(e)


def main(argv=None) -> int:
    a = config.varsayilan()
    ap = argparse.ArgumentParser(prog="ihbar_takip.arayuz")
    ap.add_argument("--veri", default=str(a.veri_kok)); ap.add_argument("--ayna", default=str(a.ayna_kok))
    ap.add_argument("--arsiv", default=str(a.kabul_arsiv)); ap.add_argument("--red", default=str(a.red_arsiv))
    ap.add_argument("--evrak", default=str(a.evrak_kok)); ap.add_argument("--yil", type=int, default=2026)
    ap.add_argument("--ana", action="store_true", help="bu PC panodan kopya alır (ayarı kaydeder)")
    p = ap.parse_args(argv)
    ayar = config.Ayarlar(Path(p.veri), Path(p.ayna), Path(p.arsiv), Path(p.red), Path(p.evrak))
    app = QtWidgets.QApplication(sys.argv[:1])
    app.setStyle("Fusion")

    import datetime
    import traceback

    def _hata_yaz(tur, deger, iz):
        try:
            kl = Path(ayar.ayna_kok)
            kl.mkdir(parents=True, exist_ok=True)
            with open(kl / "hata.log", "a", encoding="utf-8") as f:
                f.write(f"\n=== {datetime.datetime.now():%Y-%m-%d %H:%M:%S} ===\n" + "".join(traceback.format_exception(tur, deger, iz)))
        except OSError:
            pass
        sys.__excepthook__(tur, deger, iz)

    sys.excepthook = _hata_yaz
    Path(ayar.ayna_kok).mkdir(parents=True, exist_ok=True)
    kilit = QtCore.QLockFile(str(Path(ayar.ayna_kok) / "calisiyor.lock"))
    if not kilit.tryLock(200):
        QtWidgets.QMessageBox.information(None, "İhbar Takip", "Program zaten açık (görev çubuğuna bak).")
        return 0
    app._kilit = kilit
    pencere = Ana(ayar, p.yil, p.ana)
    pencere.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
