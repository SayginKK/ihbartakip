"""Arayüz duman testi (PySide6 yoksa atlanır). Ekran açmadan 'offscreen' çalışır."""
import datetime as dt
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
if os.name == "nt":
    os.environ.setdefault("QT_QPA_FONTDIR", os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts"))
try:
    from PySide6 import QtTest, QtWidgets
    from PySide6.QtCore import Qt
    VAR = True
except ImportError:
    VAR = False


@unittest.skipUnless(VAR, "PySide6 kurulu değil")
class ArayuzTesti(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from ihbar_takip import arayuz, config
        from testler import demo_veri
        cls.arayuz = arayuz
        cls.t = Path(tempfile.mkdtemp())
        demo_veri.kur(cls.t)
        cls.app = QtWidgets.QApplication.instance() or QtWidgets.QApplication([])
        cls.app.setStyle("Fusion")
        ay = config.Ayarlar(cls.t / "sunucu", cls.t / "yerel", cls.t / "kabul", cls.t / "red", cls.t / "evrak")
        cls.w = arayuz.Ana(ay, dt.date.today().year, True)
        cls.w.show()
        QtTest.QTest.qWait(2000)

    @classmethod
    def tearDownClass(cls):
        cls.w.close()
        shutil.rmtree(cls.t, ignore_errors=True)

    def test_01_liste_ve_sayaclar(self):
        w = self.w
        self.assertEqual(len(w.liste), 7)
        self.assertEqual(w.sayaclar["ret"].text().split("\n")[1], "1")
        self.assertGreaterEqual(int(w.sayaclar["uyarili"].text().split("\n")[1]), 3)

    def test_02_panelden_otomatik_kayit(self):
        w = self.w
        w.sec_ref(429673)
        w.alt_butonlar[1].click()
        w.s_yer.d["Serviste"].click()
        w.t_not.setPlainText("deneme")
        QtTest.QTest.qWait(1200)
        t = w.depo.getir(429673)["takip"]
        self.assertEqual((t["yer"], t["not"], t["alt"]), ("Serviste", "deneme", [1]))

    def test_03_pano_ile_yeni_ihbar(self):
        from ihbar_takip import kopya
        w = self.w
        p = {"ref": "500001", "plaka": "27 NEW 001", "hasar_no": "77", "yeni_durum": "Ret",
             "sbm": {"sirket": "HDI", "urun": "Kasko", "atama_tarihi": dt.date.today().strftime("%d.%m.%Y")}, "takip": {"ret_aciklama": "x"}}
        self.app.clipboard().setText(kopya.ONEK + json.dumps(p))
        QtTest.QTest.qWait(600)
        self.assertEqual(w.depo.getir(500001)["durum"], "ret")
        self.assertEqual(self.app.clipboard().text(), "")            # kopya temizlendi
        self.assertEqual(w.sec, 500001)
        self.app.clipboard().setText("normal bir kopya")              # normal kopyaya dokunulmaz
        QtTest.QTest.qWait(200)
        self.assertEqual(self.app.clipboard().text(), "normal bir kopya")

    def test_03b_coklu_durum_servis_telefon_gelis(self):
        w = self.w
        w.sec_ref(410002)
        w.e_servis.setText("YENİ SERVİS"); w.e_tel.setText("0532 111 22 33"); w.e_gelis.setText("19.12.2026")
        w.panel_degisti()
        w.alt_butonlar[1].click(); w.alt_butonlar[5].click()
        QtTest.QTest.qWait(1200)
        t = w.depo.getir(410002)["takip"]
        self.assertEqual((t["alt"], t["servis"], t["telefon"]), ([1, 5], "YENİ SERVİS", "0532 111 22 33"))
        self.assertNotIn("gelis", t)                                                  # tarih kilitli, kaydedilmez
        self.assertTrue(w.e_gelis.isReadOnly() and w.e_sirket.isReadOnly() and not w.c_urun.isEnabled())

    def test_03c_arsiv_kaydi_evrak_hatasiz(self):
        w = self.w
        QtTest.QTest.qWait(1500)
        self.assertEqual(w.ev[300001]["durum"], "urun_yok")                          # atama tarihi olmayan eski kayıt çökmemeli
        self.assertTrue(all(e.get("durum") != "hata" for e in w.ev.values()))

    def test_03d_yeni_ozellikler(self):
        """Favori yıldızı, düzenlenebilir araç bilgisi, şirket filtresi, ret kaydında gün sayılmaması, tek yazdır düğmesi."""
        w = self.w
        w.sayaclar["tum"].click(); w.arama.setText(""); QtTest.QTest.qWait(100)
        w.sec_ref(410002)
        w.e_model.setText("RENAULT CLIO 2019"); w.e_sirket.setText("DEGISMEZ"); w.c_urun.setCurrentText("Trafik")
        w.panel_degisti(); QtTest.QTest.qWait(1200)
        t = w.depo.getir(410002)["takip"]
        self.assertEqual(t["marka_model"], "RENAULT CLIO 2019")
        self.assertNotIn("sirket", t); self.assertNotIn("urun", t)                  # şirket ve ürün kilitli
        self.assertNotIn("plaka", t)                                                  # dokunulmayan alan SBM değerini ezmez
        w.sec_ref(409988); w.e_plaka.setText("01yt903"); w.panel_degisti(); QtTest.QTest.qWait(1200)
        self.assertEqual(w.depo.getir(409988)["takip"]["plaka"], "01 YT 903")          # elle düzeltilen plaka normalleşir
        w.sec_ref(410002)
        self.assertEqual(w.hazir[410002]["e"]["marka_model"], "RENAULT CLIO 2019")
        w.favori_degistir(410002); self.assertEqual(w.hazir[410002]["fav"], 1)       # kişisel
        w.favori_degistir(410002); self.assertEqual(w.hazir[410002]["fav"], 2)       # genel
        self.assertTrue(w.depo.getir(410002)["takip"]["fav_genel"])
        w.favori_degistir(410002); self.assertEqual(w.hazir[410002]["fav"], 0)
        w.favori_degistir(410002); w.sayaclar["fav"].click(); QtTest.QTest.qWait(100)
        self.assertEqual(w.liste, [410002])
        w.sayaclar["tum"].click(); QtTest.QTest.qWait(100)
        sirket = w.f_liste["sirket"]
        self.assertIn("MAPFRE", [sirket.item(i).data(self.arayuz.ROL_REF) for i in range(sirket.count())])
        for i in range(sirket.count()):
            if sirket.item(i).data(self.arayuz.ROL_REF) == "MAPFRE":
                sirket.item(i).setSelected(True)
        QtTest.QTest.qWait(100)
        self.assertEqual(sorted(w.liste), [420235])                           # örnek veride iki MAPFRE ihbarı var
        w.filtre_temizle(); QtTest.QTest.qWait(100)
        self.assertGreater(len(w.liste), 1)
        ret = w.hazir[999001]
        self.assertTrue(ret["atama"].endswith("\n-"))                                # redde gün sayılmaz
        self.assertEqual(ret["evrak_metin"], "—")
        self.assertEqual(w.b_yazdir.text(), "🖨 Yazdır")

    def test_04_arama(self):
        w = self.w
        w.sayaclar["tum"].click()
        w.arama.setText("27pc048"); QtTest.QTest.qWait(100)
        self.assertEqual(sorted(w.liste), [300001, 410002])
        w.arama.setText("avukat"); QtTest.QTest.qWait(100)
        self.assertEqual(w.liste, [410031])
        w.arama.setText("")


if __name__ == "__main__":
    unittest.main()
