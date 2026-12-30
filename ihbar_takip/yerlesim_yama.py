import socket
from PySide6.QtWidgets import QCheckBox, QLabel, QLineEdit


def _bul(layout, widget):
    for i in range(layout.count()):
        oge = layout.itemAt(i)
        if oge.widget() is widget:
            return layout
        if oge.layout():
            sonuc = _bul(oge.layout(), widget)
            if sonuc:
                return sonuc
    return None


def uygula(pencere):
    pc = socket.gethostname().lower()
    etiketler = [e for e in pencere.findChildren(QLabel) if pc in e.text().lower()]
    kutular = [k for k in pencere.findChildren(QCheckBox)
               if k.text().startswith(("Ana PC", "Koyu tema"))]

    # alt durum çubuğuna, sunucu yazısının soluna
    for sira, w in enumerate(etiketler[:1] + kutular):
        pencere.statusBar().insertPermanentWidget(1 + sira, w)   # 0. sırada "kimler açık" yazısı var
        w.show()

    # arama kutusu en sağa
    for arama in pencere.findChildren(QLineEdit):
        if arama.placeholderText().startswith("Ara:"):
            duzen = _bul(arama.parentWidget().layout(), arama)
            if duzen:
                duzen.removeWidget(arama)
                duzen.addStretch(1)
                arama.setFixedWidth(320)
                duzen.addWidget(arama)
            break
