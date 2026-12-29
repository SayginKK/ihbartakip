import shutil
import tempfile
import unittest
from pathlib import Path

from ihbar_takip import evrak
from ihbar_takip.depo import Depo


class EvrakTuru(unittest.TestCase):
    def test_turler(self):
        k = {
            "MEHL (1).jpeg": "MEHL", "SEHL (2).jpeg": "SEHL", "MRUH.jpeg": "MRUH", "SRUH.jpeg": "SRUH",
            "TCK (1).jpeg": "TCK", "ZABIT (3).jpeg": "ZABIT", "İBAN.jpeg": "IBAN", "İLETİŞİM.jpeg": "ILETISIM",
            "iban.jpg": "IBAN", "ILETISIM.jpg": "ILETISIM", "KTT.pdf": "KTT", "beyan.png": "BEYAN",
            "ktt sorgu.png": "KTT_SORGU", "ehliyet.jpg": "EHL", "ruhsat.jpg": "RUH", "poliçe.pdf": "POLICE",
            "Mutabakat.pdf": "MUTABAKAT", "sgk.png": "SGK", "bilinmeyen dosya.png": None,
        }
        for ad, beklenen in k.items():
            self.assertEqual(evrak.tur_bul(ad), beklenen, ad)

    def test_trafik_ve_kasko_kurallari(self):
        tam = ["MEHL (1).jpeg", "MEHL (2).jpeg", "SEHL (1).jpeg", "MRUH.jpeg", "SRUH.jpeg", "KTT.pdf", "TCK (1).jpeg"]
        self.assertEqual(evrak.degerlendir("Trafik", tam)["durum"], "tam")
        s = evrak.degerlendir("Trafik", [x for x in tam if "MRUH" not in x and "KTT" not in x])
        self.assertEqual((s["durum"], s["eksik"]), ("eksik", ["MRUH", "ZABIT / KTT"]))
        kasko = ["SEHL (1).jpeg", "SRUH.jpeg", "beyan.png"]
        self.assertEqual(evrak.degerlendir("KASKO", kasko)["durum"], "tam")       # M kodları zorunlu değil
        self.assertEqual(evrak.degerlendir("Kasko", ["SEHL.jpg"])["eksik"], ["SRUH", "ZABIT / KTT / BEYAN"])
        self.assertEqual(evrak.degerlendir(None, tam)["durum"], "urun_yok")

    def test_atlananlar_ve_tanimsiz(self):
        s = evrak.degerlendir("Trafik", ["410002 - 46 FY 607 - 1009666.png", "Ekran görüntüsü 2026-12-18 105019.png",
                                         "TALEP.png", "Thumbs.db", "garip.jpg"])
        self.assertEqual(s["tanimsiz"], ["garip.jpg"])
        self.assertEqual(s["bulunan"], {})


class ArsivdenOgrenilenAdlar(unittest.TestCase):
    def test_ad_varyantlari(self):
        k = {"seh (3).jpeg": "SEHL", "sig eh (1).jpeg": "SEHL", "meh (2).jpeg": "MEHL", "magdur eh (4).jpeg": "MEHL",
             "sig ruh.jpg": "SRUH", "magdur ruhsat.jpg": "MRUH", "polis tutanağı (1).jpg": "ZABIT",
             "tutanak (2).jpg": "TUTANAK", "Kaza Tespit Tutanağı.pdf": "KTT", "vekalet (1).jpeg": "VEKALET",
             "doktor raporu (3).jpg": "SAGLIK", "sağlık rapor (1).jpeg": "SAGLIK", "takograf (2).jpg": "TAKOGRAF",
             "degerk_12_ak_3.pdf": "DEGERK", "ilan_12.jpg": "PIYASA", "ön ekspertiz listesi (1).jpg": "ONEKSPERTIZ",
             "WhatsApp Image 2026-12-01 at 10.20.30 (1).jpeg": "FOTO", "2026-12-04 (1) 1.jpg": "FOTO",
             "IMG-20261201-WA0003.jpg": "FOTO", "a (1).jpeg": None, "asd (2).jpeg": None,
             "ktt_s1.jpg": "KTT", "polis zabti_page-2.jpg": "ZABIT", "kkt.jpeg": "KTT", "ifade (2).jpg": "TUTANAK",
             "adli muayhene rapor (1).jpeg": "SAGLIK", "tck_s2.jpg": "TCK", "iban_s1.jpg": "IBAN"}
        for ad, beklenen in k.items():
            self.assertEqual(evrak.tur_bul(ad), beklenen, ad)

    def test_tutanak_grubu_karsilar_foto_ve_belirsiz(self):
        d = ["MEHL.jpg", "SEHL.jpg", "MRUH.jpg", "SRUH.jpg", "tutanak (1).jpg", "WhatsApp Image 2026-12-01 at 1.2.3.jpeg"]
        s = evrak.degerlendir("Trafik", d)
        self.assertEqual((s["durum"], s["foto"], s["tanimsiz"]), ("tam", 1, []))
        s = evrak.degerlendir("Trafik", ["ehliyet.jpg", "ruhsat.jpg", "ZABIT.jpg", "SEHL.jpg", "SRUH.jpg"])
        self.assertEqual(s["eksik"], ["MEHL", "MRUH"])             # genel ehliyet/ruhsat S/M'yi karşılamaz
        self.assertEqual(s["belirsiz"], ["EHL", "RUH"])


class KlasorTesti(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        oto = self.t / "2026" / "12. Aralık" / "OTO HASAR"
        for ad, dosyalar in {
            "27 PC 048": ["MEHL (1).jpeg", "SEHL (1).jpeg", "SRUH.jpeg", "MRUH.jpeg", "ZABIT (1).jpeg", "İBAN.jpeg"],
            "01 ABM 084 ilk hasar": ["SEHL.jpg"],
            "01 ABM 084 ikinci hasar": ["SRUH.jpg"],
            "34 ABC 1234": ["SEHL.jpg"],
            "34 ABC 123": ["SRUH.jpg"],
        }.items():
            (oto / ad / "EVRAK").mkdir(parents=True)
            for d in dosyalar:
                (oto / ad / "EVRAK" / d).write_bytes(b"x")
        (oto / "50 YY 500").mkdir()                      # EVRAK alt klasörü yok
        (self.t / "2026" / "11. Kasım" / "OTO HASAR" / "27 TT 001" / "EVRAK").mkdir(parents=True)
        self.ind = evrak.KlasorIndeksi(self.t, 2026)

    def tearDown(self):
        shutil.rmtree(self.t, ignore_errors=True)

    def kayit(self, plaka, urun="Trafik", tarih="19.12.2026"):
        return {"plaka": plaka, "sbm": {"urun": urun, "atama_tarihi": tarih}}

    def test_trafik_tam(self):
        s = evrak.kayit_icin(self.ind, self.kayit("27 PC 048"))
        self.assertEqual(s["durum"], "tam")
        self.assertEqual(s["klasor"].name, "27 PC 048")
        self.assertEqual(s["bulunan"]["IBAN"], 1)
        # Kasko'da M kodları fazladan olsa da sorun değil
        self.assertEqual(evrak.kayit_icin(self.ind, self.kayit("27 PC 048", "Kasko"))["durum"], "tam")

    def test_ek_adli_klasorler_coklu(self):
        s = evrak.kayit_icin(self.ind, self.kayit("01 ABM 084"))
        self.assertEqual(s["durum"], "coklu")
        self.assertEqual(len(s["adaylar"]), 2)
        # seçilen klasör kayda yazılınca netleşir
        k = self.kayit("01 ABM 084", "Kasko")
        k["takip"] = {"klasor": str(self.t / "2026/12. Aralık/OTO HASAR/01 ABM 084 ilk hasar")}
        s = evrak.kayit_icin(self.ind, k)
        self.assertEqual(s["durum"], "eksik")
        self.assertEqual(s["eksik"], ["SRUH", "ZABIT / KTT / BEYAN"])

    def test_plaka_on_eki_karismaz(self):
        self.assertEqual(evrak.kayit_icin(self.ind, self.kayit("34 ABC 123"))["klasor"].name, "34 ABC 123")

    def test_yok_ve_evrak_klasoru_yok(self):
        self.assertEqual(evrak.kayit_icin(self.ind, self.kayit("99 ZZ 999"))["durum"], "klasor_yok")
        self.assertEqual(evrak.kayit_icin(self.ind, self.kayit("50 YY 500"))["durum"], "evrak_klasoru_yok")

    def test_arsiv_tarihi_ay_ipucu_ve_alt_klasorler(self):
        # aynı ad iki ayda: dosya tarihinin ayı doğru olanı seçer
        (self.t / "2026" / "11. Kasım" / "OTO HASAR" / "27 PC 048" / "EVRAK").mkdir(parents=True)
        k = {"plaka": "27 PC 048", "arsiv": {"tarih": "2026-12-19T10:00:00"}, "sbm": {"urun": "Trafik"}}
        s = evrak.kayit_icin(self.ind, k)
        self.assertEqual(s["durum"], "tam")
        self.assertEqual(s["klasor"].parent.parent.name, "12. Aralık")
        self.assertIn("EVRAK", s["alt_klasorler"])
        k["arsiv"]["tarih"] = "2026-03-01T10:00:00"                     # ipucu tutmazsa iki ay da eşleşir
        self.assertEqual(evrak.kayit_icin(self.ind, k)["durum"], "coklu")

    def test_evrak_klasoru_adi_esnek_ve_yoksa_zorunlu_aranmaz(self):
        oto = self.t / "2026" / "12. Aralık" / "OTO HASAR"
        (oto / "60 AA 600" / "Evraklar").mkdir(parents=True)
        (oto / "60 AA 600" / "Evraklar" / "SEHL.jpg").write_bytes(b"x")
        self.assertEqual(evrak.kayit_icin(self.ind, self.kayit("60 AA 600"))["bulunan"], {"SEHL": 1})
        s = evrak.kayit_icin(self.ind, self.kayit("50 YY 500"))         # EVRAK yok: kural uygulanmaz
        self.assertEqual((s["durum"], s["eksik"]), ("evrak_klasoru_yok", []))

    def test_bos_none_degerler_ve_gelis_tarihi(self):
        k = {"plaka": "27 PC 048", "sbm": {"urun": None, "atama_tarihi": None}, "arsiv": {"tarih": None}, "takip": {"klasor": None, "gelis": None}}
        self.assertEqual(evrak.kayit_icin(self.ind, k)["durum"], "urun_yok")     # eskiden TypeError ile çöküyordu
        k["takip"]["gelis"] = "05.12.2026"                                        # elle girilen geliş tarihi ay ipucu olur
        self.assertEqual(evrak._kayit_ayi(k), 12)

    def test_ay_bilinmiyorsa_tum_aylara_bakar(self):
        k = {"plaka": "27 TT 001", "sbm": {"urun": "Trafik"}}                 # arşivden gelen, atama tarihi yok
        self.assertEqual(evrak.kayit_icin(self.ind, k)["durum"], "eksik")
        k = self.kayit("27 TT 001")                                            # ay 12 ama klasör 11'de
        self.assertEqual(evrak.kayit_icin(self.ind, k)["klasor"].parent.parent.name, "11. Kasım")


if __name__ == "__main__":
    unittest.main()
