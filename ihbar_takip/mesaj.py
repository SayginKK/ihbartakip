"""Kullanıcılar arası mesaj (herkes) ve sürüm listesi (yönetici)."""
import datetime as dt
import html
import re
from pathlib import Path

from PySide6 import QtCore, QtWidgets
from PySide6.QtCore import Qt

from . import yonetici
from .depo import atomik_yaz, json_oku, simdi

KOK = Path(__file__).resolve().parent.parent
ROL = Qt.ItemDataRole.UserRole
HAZIR = ["", "Bu dosyaya bakar mısın?", "Eksik evrak var, takip eder misin?", "Ön rapor bekliyor.",
         "Servis aradı, dönüş yapılacak.", "Bu dosya acil."]
GUN = 30


def _surum():
    try:
        return (KOK / "surum.txt").read_text(encoding="utf-8-sig").strip()
    except OSError:
        return "?"


def _temiz(s):
    return re.sub(r"[^A-Za-z0-9_-]", "_", s)


class Kutu:
    def __init__(self, w):
        self.w = w
        self.dizin = w.depo.kok / "mesaj"
        self.okundu = w.depo.kok / "mesaj_okundu"
        self.ben = w.depo.pc
        self.onbellek, self.okunan, self.gosterilen = {}, set(), set()
        self.kutucuk, self.acik = None, False
        self.surum = _surum()                       # çalışan sürüm, açılışta sabitlenir
        self.dugme = QtWidgets.QPushButton("✉ Mesajlar")
        self.dugme.clicked.connect(lambda _=False: (self.pencere(), self.yokla()))
        w.statusBar().addPermanentWidget(self.dugme)
        self.yanson = QtCore.QTimer(w)
        self.yanson.timeout.connect(self.yanip)

    # ---------------------------------------------------------------- veri
    def tumu(self):
        sinir = f"{dt.datetime.now() - dt.timedelta(days=GUN):%Y%m%d}"
        adlar = sorted((p.name for p in self.dizin.glob("*.json") if p.name >= sinir), reverse=True)
        for ad in adlar:
            if ad not in self.onbellek:
                v = json_oku(self.dizin / ad)
                if v:
                    self.onbellek[ad] = v
        return [self.onbellek[a] for a in adlar if a in self.onbellek]

    def bana(self, m):
        return m["kimden"]["pc"] != self.ben and (not m["kime"] or self.ben in m["kime"])

    def okudum_mu(self, m):
        if m["id"] in self.okunan:
            return True
        if (self.okundu / m["id"] / f"{_temiz(self.ben)}.json").exists():
            self.okunan.add(m["id"])
            return True
        return False

    def isaretle(self, m):
        if not self.bana(m) or self.okudum_mu(m):
            return
        try:
            atomik_yaz(self.okundu / m["id"] / f"{_temiz(self.ben)}.json",
                       {"pc": self.ben, "kullanici": self.w.depo.kullanici, "zaman": simdi()})
            self.okunan.add(m["id"])
        except OSError:
            pass

    def kisiler(self):
        k = {}
        for klasor in ("surumler", "acik"):
            for p in (self.w.depo.kok / klasor).glob("*.json"):
                v = json_oku(p)
                if v and v.get("pc") and v["pc"] != self.ben:
                    k.setdefault(v["pc"], v.get("kullanici", "?"))
        return sorted(k.items(), key=lambda a: a[1].lower())

    # ------------------------------------------------------------- dosyaya işlem
    def _kaydet_bekleyen(self):
        self.w.kayit_zamani.stop()
        self.w.panel_kaydet()

    def dosyaya_git(self, ref):
        w = self.w
        k = w.tum.get(ref)
        if not k or k.get("silindi"):
            return w.bilgi("Dosya listede yok")
        self._kaydet_bekleyen()
        w.arama.setText("")
        w.filtre_temizle()
        w.filtre = "ret" if k.get("durum") == "ret" else "tum"
        w.sayaclar[w.filtre].setChecked(True)
        w.listeyi_yenile(ilk_sayfa=True)
        w.sec_ref(ref)
        w.showNormal()
        w.activateWindow()

    def favori(self, ref):
        w = self.w
        if ref not in w.tum:
            return w.bilgi("Dosya listede yok")
        self._kaydet_bekleyen()
        w.depo.kaydet(ref, {f"takip.{w.fav_anahtar}": True})
        yonetici._tazele(w, ref)
        w.bilgi(f"{ref} favorilerine eklendi")

    # ------------------------------------------------------------- yazma ekranı
    def yaz(self, kime=(), ust=None):
        w = self.w
        d = QtWidgets.QDialog(w)
        d.setWindowTitle("Yeni mesaj")
        d.resize(720, 480)
        h = QtWidgets.QHBoxLayout(d)
        liste = QtWidgets.QListWidget()
        liste.setFixedWidth(220)
        for pc, ad in [("", "Herkes")] + self.kisiler():
            it = QtWidgets.QListWidgetItem(f"{ad} · {pc}" if pc else ad)
            it.setData(ROL, pc)
            it.setFlags(it.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            it.setCheckState(Qt.CheckState.Checked if pc in kime else Qt.CheckState.Unchecked)
            liste.addItem(it)
        h.addWidget(liste)
        v = QtWidgets.QVBoxLayout()
        h.addLayout(v, 1)
        hazir = QtWidgets.QComboBox()
        hazir.addItems(HAZIR)
        metin = QtWidgets.QPlainTextEdit()
        metin.setPlaceholderText("Mesajını yaz…")
        hazir.textActivated.connect(lambda s: metin.insertPlainText(s))
        v.addWidget(QtWidgets.QLabel("Hazır metin"))
        v.addWidget(hazir)
        v.addWidget(metin, 1)
        ref = ust if ust in w.tum else w.sec
        ek = QtWidgets.QCheckBox("Dosya ekle")
        if ref in w.hazir:
            ek.setText(f"Dosya ekle: {w.hazir[ref]['e']['plaka']} · {ref}")
            ek.setChecked(True)
        else:
            ek.setEnabled(False)
        acil = QtWidgets.QCheckBox("Acil")
        gonder = QtWidgets.QPushButton("Gönder")
        for x in (ek, acil, gonder):
            v.addWidget(x)

        def yolla():
            secili = [liste.item(i) for i in range(liste.count())
                      if liste.item(i).checkState() == Qt.CheckState.Checked]
            if not secili or not metin.toPlainText().strip():
                return QtWidgets.QMessageBox.information(d, "Mesaj", "Alıcı seç ve mesaj yaz.")
            pcler = [it.data(ROL) for it in secili]
            kid = f"{dt.datetime.now():%Y%m%d_%H%M%S_%f}_{_temiz(self.ben)}"
            m = {"id": kid, "zaman": simdi(), "kimden": {"pc": self.ben, "kullanici": w.depo.kullanici},
                 "kime": [] if "" in pcler else pcler,
                 "kime_ad": "Herkes" if "" in pcler else ", ".join(it.text() for it in secili),
                 "ref": ref if ek.isChecked() else None, "acil": acil.isChecked(), "metin": metin.toPlainText().strip()}
            try:
                atomik_yaz(self.dizin / f"{kid}.json", m)
            except OSError as ex:
                return QtWidgets.QMessageBox.warning(d, "Mesaj", f"Gönderilemedi: {ex}")
            w.bilgi("Mesaj gönderildi")
            d.accept()

        gonder.clicked.connect(yolla)
        d.exec()

    # ------------------------------------------------------------- mesaj kutusu
    def _metin(self, m):
        plaka = (self.w.hazir.get(m.get("ref"), {}).get("e") or {}).get("plaka", "")
        s = (f"<b>{html.escape(m['kimden']['kullanici'])}</b> → {html.escape(m.get('kime_ad', ''))}<br>"
             f"{m['zaman'][:16].replace('T', ' ')}")
        if m.get("acil"):
            s += " · <b style='color:#e5484d'>ACİL</b>"
        if m.get("ref"):
            s += f"<br>Dosya: <b>{html.escape(plaka)} · {m['ref']}</b>"
        s += "<hr>" + html.escape(m["metin"]).replace("\n", "<br>")
        if m["kimden"]["pc"] == self.ben:
            okuyan = [v.get("kullanici", "?") for p in (self.okundu / m["id"]).glob("*.json") if (v := json_oku(p))]
            s += f"<hr>Okuyanlar: {html.escape(', '.join(okuyan)) or 'henüz yok'}"
        return s

    def pencere(self, secilecek=None):
        w = self.w
        d = QtWidgets.QDialog(w)
        d.setWindowTitle("Mesajlar")
        d.resize(860, 540)
        v = QtWidgets.QVBoxLayout(d)
        h = QtWidgets.QHBoxLayout()
        v.addLayout(h, 1)
        sol = QtWidgets.QVBoxLayout()
        yon = QtWidgets.QComboBox()
        yon.addItems(["Gelen", "Gönderilen"])
        liste = QtWidgets.QListWidget()
        liste.setFixedWidth(300)
        sol.addWidget(yon)
        sol.addWidget(liste)
        h.addLayout(sol)
        detay = QtWidgets.QTextBrowser()
        h.addWidget(detay, 1)
        alt = QtWidgets.QHBoxLayout()
        v.addLayout(alt)
        sec = [None]

        def doldur():
            liste.clear()
            detay.clear()
            sec[0] = None
            for m in self.tumu():
                benim = m["kimden"]["pc"] == self.ben
                if (yon.currentIndex() == 1) != benim or (not benim and not self.bana(m)):
                    continue
                yeni = "● " if not benim and not self.okudum_mu(m) else ""
                kim = m.get("kime_ad", "") if benim else m["kimden"]["kullanici"]
                it = QtWidgets.QListWidgetItem(f"{yeni}{'❗ ' if m.get('acil') else ''}{kim} · "
                                               f"{m['zaman'][5:16].replace('T', ' ')}\n{m['metin'][:45]}")
                it.setData(ROL, m["id"])
                liste.addItem(it)

        def goster(it, _=None):
            if not it:
                return
            m = next((x for x in self.tumu() if x["id"] == it.data(ROL)), None)
            if not m:
                return
            sec[0] = m
            detay.setHtml(self._metin(m))
            self.isaretle(m)
            it.setText(it.text().removeprefix("● "))
            git.setEnabled(bool(m.get("ref")))
            fav.setEnabled(bool(m.get("ref")))
            sil.setEnabled(w.ana_pc or m["kimden"]["pc"] == self.ben)

        def yanitla():
            m = sec[0]
            if m and m["kimden"]["pc"] != self.ben:
                self.yaz([m["kimden"]["pc"]], m.get("ref"))
                doldur()

        def dosya():
            if sec[0] and sec[0].get("ref"):
                d.accept()
                self.dosyaya_git(sec[0]["ref"])

        def yildiz():
            if sec[0] and sec[0].get("ref"):
                self.favori(sec[0]["ref"])

        def kaldir():
            m = sec[0]
            if m and yonetici._sor(d, "Mesaj", "Mesaj herkesten silinsin mi?"):
                try:
                    (self.dizin / f"{m['id']}.json").unlink()
                except OSError as ex:
                    w.bilgi(f"Silinemedi: {ex}")
                doldur()

        def dugme(ad, fn):
            b = QtWidgets.QPushButton(ad)
            b.clicked.connect(lambda _=False: fn())
            alt.addWidget(b)
            return b

        dugme("✏ Yeni mesaj", lambda: (self.yaz(), doldur()))
        alt.addStretch(1)
        dugme("↩ Yanıtla", yanitla)
        git = dugme("📂 Dosyaya git", dosya)
        fav = dugme("★ Favoriye al", yildiz)
        sil = dugme("🗑 Sil", kaldir)
        liste.currentItemChanged.connect(goster)
        yon.currentIndexChanged.connect(lambda _: doldur())
        doldur()
        for i in range(liste.count()):
            if liste.item(i).data(ROL) == secilecek:
                liste.setCurrentRow(i)
        d.exec()

    # ---------------------------------------------------------------- yoklama
    def yokla(self):
        try:
            atomik_yaz(self.w.depo.kok / "surumler" / f"{_temiz(self.ben)}.json",
                       {"pc": self.ben, "kullanici": self.w.depo.kullanici, "surum": self.surum, "zaman": simdi()})
        except OSError:
            pass
        yeni = [m for m in self.tumu() if self.bana(m) and not self.okudum_mu(m)]
        self.dugme.setText(f"✉ Mesajlar ({len(yeni)})" if yeni else "✉ Mesajlar")
        if yeni and not self.yanson.isActive():
            self.yanson.start(600)
            self.yanip()
        elif not yeni:
            self.yanson.stop()
            self.dugme.setStyleSheet("")
            if self.kutucuk:
                self.kutucuk.close()
        taze = [m for m in yeni if m["id"] not in self.gosterilen]
        if taze:
            self.gosterilen |= {m["id"] for m in taze}
            self.bildir(taze[0], len(yeni))

    def yanip(self):
        self.acik = not self.acik
        renk = ("#e5484d", "white") if self.acik else ("#ffd43b", "#1b2333")
        self.dugme.setStyleSheet(f"background:{renk[0]}; color:{renk[1]}; font-weight:700;")

    def bildir(self, m, sayi):
        QtWidgets.QApplication.beep()
        QtWidgets.QApplication.alert(self.w)          # görev çubuğunda da yanıp söner
        if self.kutucuk:
            self.kutucuk.close()
        k = QtWidgets.QMessageBox(self.w)
        k.setWindowTitle("Yeni mesaj")
        acil = "ACİL · " if m.get("acil") else ""
        k.setText(f"{acil}{m['kimden']['kullanici']} mesaj gönderdi ({sayi} okunmamış)")
        k.setTextFormat(Qt.TextFormat.PlainText)
        ac = k.addButton("Mesajı aç", QtWidgets.QMessageBox.ButtonRole.AcceptRole)
        k.addButton("Sonra", QtWidgets.QMessageBox.ButtonRole.RejectRole)
        ac.clicked.connect(lambda _=False, i=m["id"]: QtCore.QTimer.singleShot(
            0, lambda: (self.pencere(i), self.yokla())))
        k.setWindowModality(Qt.WindowModality.NonModal)
        k.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        self.kutucuk = k
        k.show()


def surum_listesi(w):
    kayit = {}
    for klasor in ("acik", "surumler"):
        for p in (w.depo.kok / klasor).glob("*.json"):
            v = json_oku(p)
            if v and v.get("pc"):
                kayit.setdefault(v["pc"], {}).update(v)
    satir = [f"{v.get('kullanici', '?'):<18} {pc:<20} {v.get('surum', 'eski (107 öncesi)'):<16} "
             f"{v.get('zaman', '')[:16].replace('T', ' ')}" for pc, v in sorted(kayit.items())]
    d = QtWidgets.QDialog(w)
    d.setWindowTitle(f"Sürümler · bu bilgisayar {_surum()}")
    d.resize(720, 420)
    v = QtWidgets.QVBoxLayout(d)
    t = QtWidgets.QPlainTextEdit("\n".join([f"{'Kullanıcı':<18} {'Bilgisayar':<20} {'Sürüm':<16} Son görülme"] + satir))
    t.setReadOnly(True)
    t.setStyleSheet("font-family: Consolas, monospace;")
    v.addWidget(t)
    d.exec()


def kur(w):
    kutu = Kutu(w)
    w.mesaj_kutusu = kutu
    for b in w.findChildren(QtWidgets.QPushButton):
        menu = b.menu() if "Yönetici" in b.text() else None
        if menu:
            for a in menu.actions():
                if a.text() == "Duyuru gönder":
                    menu.removeAction(a)
            menu.addAction("Herkesin sürümü").triggered.connect(lambda _=False: surum_listesi(w))
    zaman = QtCore.QTimer(w)
    zaman.timeout.connect(kutu.yokla)
    zaman.start(5_000)
    QtCore.QTimer.singleShot(1500, kutu.yokla)
