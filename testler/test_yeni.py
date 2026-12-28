import json
import shutil
import tempfile
import unittest
from pathlib import Path

from ihbar_takip import kopya, siteler, uyari
from ihbar_takip.depo import Depo


class YeniOzellikler(unittest.TestCase):
    def test_siteler(self):
        for sirket, ad in [("ANA", "Ana"), ("ANADOLU", "Anadolu"), ("TÜRKİYE KATILIM SİGORTA", "Türkiye Katılım"), ("TÜRKİYE", "Türkiye Sigorta"),
                           ("HDI SİGORTA ANONİM ŞİRKETİ", "HDI"), ("Zurich", "Zurich"), ("ANKARA ANONİM TÜRK SİGORTA ŞİRKETİ", "Ankara")]:
            self.assertEqual(siteler.site_bul(sirket)[0], ad, sirket)
        self.assertIsNone(siteler.site_bul("BİLİNMEYEN"))

    def test_liste_aktarma(self):
        t = Path(tempfile.mkdtemp())
        d = Depo(t / "s", t / "y", pc="P", kullanici="u")
        d.kaydet(2, {"plaka": "27 PC 048", "durum": "kabul", "takip.not": "benim notum"})
        kayitlar = [{"ref": "1", "plaka": "34 ABC 123", "hasar_no": "9", "durum": "Kabul Edildi",
                     "sbm": {"sirket": "HDI", "urun": "Trafik", "atama_tarihi": "01.12.2026"}, "takip": {"not": "listeden"}},
                    {"ref": "2", "durum": "Bekliyor", "sbm": {"sirket": "MAPFRE"}, "takip": {"not": "listeden", "telefon": "555"}}]
        liste = kopya.liste_coz(kopya.LISTE_ONEK + json.dumps(kayitlar))
        self.assertEqual(len(liste), 2)
        self.assertEqual(kopya.liste_isle(d, liste), (1, 1))
        a, b = d.getir(1), d.getir(2)
        self.assertEqual((a["durum"], a["liste_aktarildi"], a["sbm"]["sirket"]), ("kabul", True, "HDI"))
        self.assertEqual((b["durum"], b["takip"]["not"], b["takip"]["telefon"], b["sbm"]["sirket"]), ("kabul", "benim notum", "555", "MAPFRE"))
        self.assertEqual(uyari.uyarilar(a, None), [])                       # listeden gelene süre uyarısı yok
        kopya.kopyayi_isle(d, {"ref": "1", "plaka": "34 ABC 123", "yeni_durum": "Kabul Edildi", "sbm": {"atama_tarihi": "01.12.2026"}})
        self.assertFalse(d.getir(1)["liste_aktarildi"])                     # butonla gelince takip başlar
        shutil.rmtree(t, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
