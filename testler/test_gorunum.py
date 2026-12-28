import datetime as dt
import unittest

from ihbar_takip import gorunum

BUGUN = dt.date(2026, 12, 20)


def k(**ek):
    d = {"ref": 1, "plaka": "27 PC 048", "durum": "kabul", "sbm": {"urun": "Trafik", "atama_tarihi": "17.12.2026"}, "takip": {}}
    d.update(ek)
    return d


class GorunumTesti(unittest.TestCase):
    def test_evrak_kutulari(self):
        ev = {"durum": "eksik", "bulunan": {"SEHL": 1, "SRUH": 1, "ZABIT": 1, "IBAN": 1}, "eksik": ["MEHL", "MRUH"]}
        d = {ad: durum for ad, durum, _ in gorunum.evrak_kutulari(ev, "Trafik")}
        self.assertEqual((d["SEHL"], d["MEHL"], d["TUTANAK"], d["TCK"], d["İBAN"]), ("ok", "miss", "ok", "na", "ok"))
        d = {ad: durum for ad, durum, _ in gorunum.evrak_kutulari(ev, "Kasko")}
        self.assertEqual(d["MEHL"], "na")                       # Kasko'da M zorunlu değil
        d = {ad: durum for ad, durum, _ in gorunum.evrak_kutulari(ev, None)}
        self.assertNotIn("miss", d.values())                    # ürün bilinmiyorsa kırmızı yok
        self.assertEqual({x[1] for x in gorunum.evrak_kutulari({"durum": "klasor_yok"}, "Trafik")}, {"na"})

    def test_evrak_metin(self):
        self.assertEqual(gorunum.evrak_metin(None, "Trafik"), "…")
        self.assertEqual(gorunum.evrak_metin({"durum": "klasor_yok"}, None), "klasör yok")
        self.assertEqual(gorunum.evrak_metin({"durum": "eksik", "eksik": ["MEHL", "ZABIT / KTT"]}, "Trafik"), "3/5")
        self.assertEqual(gorunum.evrak_metin({"durum": "tam", "eksik": []}, "Kasko"), "3/3")
        self.assertEqual(gorunum.evrak_metin({"durum": "urun_yok", "bulunan": {"SEHL": 2, "TCK": 1}}, None), "3 dosya")

    def test_hazirla_etiket_ve_renk(self):
        h = gorunum.hazirla(k(takip={"avukatli": True, "htip": "Ağır", "ofis": 1, "alt": [2, 3, 4]}), None, BUGUN)
        adlar = [e[0] for e in h["etiket"]]
        for beklenen in ("AVUKATLI", "Ağır hasar", "Ofise gelecek", "Yazdırılmadı", "+1"):
            self.assertIn(beklenen, adlar)
        self.assertEqual(h["siddet"], 3)                         # 3. gün ön rapor yok + avukatlı
        self.assertEqual(h["satir_rengi"], gorunum.SATIR_RENGI[3])
        self.assertEqual(gorunum.hazirla(k(sbm={}, icerik_aktarildi=True), None, BUGUN)["uy"], [])

    def test_sayaclar(self):
        eski = gorunum.hazirla(k(icerik_aktarildi=True, sbm={}), None, BUGUN)
        yeni = gorunum.hazirla(k(takip={"yazdirildi": {"zaman": "x"}}, sbm={"atama_tarihi": "20.12.2026"}), {"durum": "eksik"}, BUGUN)
        ret = gorunum.hazirla(k(durum="ret"), None, BUGUN)
        self.assertTrue(gorunum.sayac_uyar("tum", eski, BUGUN) and not gorunum.sayac_uyar("tum", ret, BUGUN))
        self.assertTrue(gorunum.sayac_uyar("ret", ret, BUGUN) and not gorunum.sayac_uyar("ret", yeni, BUGUN))
        self.assertTrue(gorunum.sayac_uyar("bugun", yeni, BUGUN) and not gorunum.sayac_uyar("bugun", eski, BUGUN))
        self.assertTrue(gorunum.sayac_uyar("eksik", yeni, BUGUN))
        self.assertFalse(gorunum.sayac_uyar("yazdirilmamis", yeni, BUGUN))     # yazdırıldı
        self.assertFalse(gorunum.sayac_uyar("yazdirilmamis", eski, BUGUN))     # eski içe aktarılan sayılmaz

    def test_arama_turkce_ve_plaka(self):
        a = gorunum.arama_metni(k(hasar_no="2026 T 65698", takip={"servis": "GÜNGÖR İLETİŞİM"}))
        self.assertIn("gungor iletisim", a)
        self.assertIn("27pc048", a.replace(" ", ""))


if __name__ == "__main__":
    unittest.main()
