import json
import os
import shutil
import tempfile
import unittest
from datetime import date
from pathlib import Path

from ihbar_takip import arsiv, kopya
from ihbar_takip.cli import ay_anahtari
from ihbar_takip.depo import Depo, bos_kayit, degistir


class Temel(unittest.TestCase):
    def setUp(self):
        self.t = Path(tempfile.mkdtemp())
        self.veri = self.t / "sunucu"
        self.depo = self.yeni_depo("PC-ANA", "yerel_ana")

    def yeni_depo(self, pc, yerel):
        return Depo(self.veri, self.t / yerel, pc=pc, kullanici="u")

    def tearDown(self):
        shutil.rmtree(self.t, ignore_errors=True)


class ArsivTesti(Temel):
    def test_dosya_adlari(self):
        v, _ = arsiv.dosya_adi_coz("410002 - 46 FY 607 - 1009666.png")
        self.assertEqual(v, {"ref": 410002, "plaka": "46 FY 607", "hasar_no": "1009666"})
        v, _ = arsiv.dosya_adi_coz("429673 - 01 ABM 084 - 2026 T 65698.jpg")
        self.assertEqual(v["hasar_no"], "2026 T 65698")
        v, _ = arsiv.dosya_adi_coz("420235 - 06 PYP 03 - 4101018472 (1).jpeg")
        self.assertEqual(v["ref"], 420235)
        self.assertEqual(arsiv.plaka_duzelt("006 - PYP03"), "06 PYP 03")
        self.assertEqual(arsiv.plaka_duzelt("27pc048"), "27 PC 048")
        self.assertIsNone(arsiv.dosya_adi_coz("rapor.txt")[0])
        self.assertIsNone(arsiv.dosya_adi_coz("abc - 46 FY 607 - 1.png")[0])
        self.assertIsNone(arsiv.dosya_adi_coz("46 FY 607.png")[0])

    def test_tara_aktar_ve_resim_kontrol(self):
        a = self.t / "kabul"
        a.mkdir()
        for ad in ["410002 - 46 FY 607 - 1009666.png", "410031 - 34 ABC 123 - 1010112.jpg",
                   "410031 - 34 ABC 123 - 1010112 (1).jpg", "Thumbs.db",
                   "999 - 34 ABC 123.png", "410099 - 27 AA 111 - 5.png"]:
            (a / ad).write_bytes(b"x")
        kayit, sorun = arsiv.tara(a)
        self.assertEqual(sorted(kayit), [410002, 410031, 410099])
        self.assertEqual(len(kayit[410031]["dosyalar"]), 2)
        self.assertEqual([s[0] for s in sorun], ["999 - 34 ABC 123.png"])
        y, g = arsiv.arsivden_aktar(self.depo, kayit, "kabul")
        self.assertEqual((y, g), (3, 0))
        self.assertEqual(self.depo.getir(410002)["plaka"], "46 FY 607")
        self.assertEqual(self.depo.getir(410002)["durum"], "kabul")
        self.assertEqual(arsiv.arsivden_aktar(self.depo, kayit, "kabul"), (0, 0))   # tekrar: değişiklik yok
        # resmi olmayan kayıt
        self.depo.kaydet(555, {"plaka": "01 A 11", "durum": "kabul"})
        k = arsiv.resim_kontrol(self.depo, kayit)
        self.assertEqual(k["kayit_var_resim_yok"], [555])
        self.assertEqual(k["resim_var_kayit_yok"], [])


class BirlestirmeTesti(Temel):
    def test_alan_bazli_en_guncel_kazanir(self):
        d2 = self.yeni_depo("PC-2", "yerel_2")
        self.depo.kaydet(1, {"takip.not": "ilk"}, ts="2026-12-19T10:00:00.000")
        d2.kaydet(1, {"takip.yer": "Serviste"}, ts="2026-12-19T10:00:05.000")
        self.depo.kaydet(1, {"takip.not": "ikinci"}, ts="2026-12-19T10:00:10.000")
        k = self.depo.getir(1)
        self.assertEqual(k["takip"], {"not": "ikinci", "yer": "Serviste"})   # ikisi de korunur
        # daha eski zaman damgalı yazım üzerine yazmaz
        d2.kaydet(1, {"takip.not": "eski"}, ts="2026-12-19T09:00:00.000")
        self.assertEqual(self.depo.getir(1)["takip"]["not"], "ikinci")

    def test_degisiklik_yoksa_surum_artmaz(self):
        self.depo.kaydet(2, {"plaka": "27 PC 048"})
        v = self.depo.getir(2)["v"]
        self.depo.kaydet(2, {"plaka": "27 PC 048"})
        self.assertEqual(self.depo.getir(2)["v"], v)

    def test_atomik_yazma_artik_birakmaz(self):
        self.depo.kaydet(3, {"plaka": "x"})
        self.assertEqual([p.name for p in self.depo.ihbar_dizin.iterdir()], ["3.json"])

    def test_soft_delete(self):
        self.depo.kaydet(4, {"plaka": "x"})
        self.depo.sil(4)
        self.assertTrue(self.depo.getir(4)["silindi"])
        self.assertTrue((self.depo.ihbar_dizin / "4.json").exists())


class KurtarmaTesti(Temel):
    def hazirla(self):
        self.depo.kaydet(10, {"plaka": "27 PC 048", "takip.not": "a"}, ts="2026-12-19T10:00:00.000")
        self.depo.kaydet(10, {"takip.yer": "Serviste"}, ts="2026-12-19T11:00:00.000")
        self.depo.tum()

    def test_ayna_ile_kurtarma(self):
        self.hazirla()
        (self.depo.ihbar_dizin / "10.json").unlink()
        self.assertEqual(self.depo.eksikleri_bul(), [10])
        sonuc = self.depo.otomatik_kurtar()
        self.assertEqual(sonuc[0][0], 10)
        self.assertIn("ayna", sonuc[0][1])
        k = self.depo.getir(10)
        self.assertEqual(k["takip"], {"not": "a", "yer": "Serviste"})
        self.assertEqual(self.depo.eksikleri_bul(), [])

    def test_baska_pc_aynasi_olmadan_yedek_ve_gunluk(self):
        self.hazirla()
        self.assertIsNotNone(self.depo.gunluk_yedek(date(2026, 12, 19)))
        self.depo.kaydet(10, {"takip.not": "yedekten sonra"}, ts="2026-12-19T12:00:00.000")
        # dosya + yerel ayna silindi
        (self.depo.ihbar_dizin / "10.json").unlink()
        (self.depo.ayna_dizin / "10.json").unlink()
        r = self.depo.kurtar(10)
        self.assertIn("yedek 2026-12-19", r[1])
        self.assertIn("günlük", r[1])
        self.assertEqual(r[0]["takip"]["not"], "yedekten sonra")     # yedekte olmayan değişiklik günlükten geldi

    def test_sadece_gunluk(self):
        self.hazirla()
        (self.depo.ihbar_dizin / "10.json").unlink()
        (self.depo.ayna_dizin / "10.json").unlink()
        r = self.depo.kurtar(10)
        self.assertEqual(r[1], "günlük")
        self.assertEqual(r[0]["takip"], {"not": "a", "yer": "Serviste"})
        self.assertEqual(r[0]["plaka"], "27 PC 048")

    def test_bozuk_dosya(self):
        self.hazirla()
        (self.depo.ihbar_dizin / "10.json").write_text("{bozuk", encoding="utf-8")
        self.assertEqual(self.depo.eksikleri_bul(), [10])
        self.depo.otomatik_kurtar()
        self.assertEqual(self.depo.getir(10)["takip"]["yer"], "Serviste")
        self.assertTrue((self.depo.ihbar_dizin / "10.json.bozuk").exists())

    def test_baska_pc_silineni_kurtarir(self):
        self.hazirla()
        d2 = self.yeni_depo("PC-2", "yerel_2")
        d2.tum()                                             # PC-2 aynasını doldurdu
        (self.depo.ihbar_dizin / "10.json").unlink()
        self.assertEqual(d2.otomatik_kurtar()[0][0], 10)

    def test_sunucu_yoksa_kurtarma_denemez(self):
        self.hazirla()
        self.depo.ihbar_dizin = self.t / "dosya_yok" / "ihbar"
        (self.t / "dosya_yok").write_text("engel")           # klasör yerine dosya: erişilemez
        self.assertEqual(self.depo.eksikleri_bul(), [])


class YedekTesti(Temel):
    def test_gunde_bir_yedek_ve_saklama(self):
        self.depo.kaydet(1, {"plaka": "x"})
        self.assertIsNotNone(self.depo.gunluk_yedek(date(2026, 12, 1)))
        self.assertIsNone(self.depo.gunluk_yedek(date(2026, 12, 1)))
        d2 = self.yeni_depo("PC-2", "yerel_2")
        self.assertIsNone(d2.gunluk_yedek(date(2026, 12, 1)))
        for gun in range(2, 21):
            self.depo.gunluk_yedek(date(2026, 12, gun), sakla=14)
        kalan = sorted(p.name for p in self.depo.yedek_dizin.iterdir())
        self.assertEqual(len(kalan), 14)
        self.assertEqual(kalan[-1], "2026-12-20")
        self.assertFalse(any(n.endswith(".kilit") for n in kalan))

    def test_eski_kilit_temizlenir(self):
        self.depo.kaydet(1, {"plaka": "x"})
        self.depo.yedek_dizin.mkdir(parents=True)
        kilit = self.depo.yedek_dizin / "2026-12-05.kilit"
        kilit.write_text("")
        eski = kilit.stat().st_mtime - 7200
        os.utime(kilit, (eski, eski))
        self.assertIsNotNone(self.depo.gunluk_yedek(date(2026, 12, 5)))


class BekleyenTesti(Temel):
    def test_sunucu_kapaliyken_yerele_yazar_sonra_aktarir(self):
        gercek = self.depo.ihbar_dizin
        self.depo.ihbar_dizin = self.t / "engel" / "ihbar"
        (self.t / "engel").write_text("x")
        self.depo.kaydet(7, {"plaka": "27 PC 048", "takip.not": "cevrimdisi"}, ts="2026-12-19T10:00:00.000")
        self.assertEqual(self.depo.bekleyen_sayisi(), 1)
        self.assertEqual(self.depo._aynadan(7)["takip"]["not"], "cevrimdisi")
        # sunucuda bu arada başkası başka alan yazdı
        self.depo.ihbar_dizin = gercek
        d2 = self.yeni_depo("PC-2", "yerel_2")
        d2.kaydet(7, {"takip.yer": "Sahibinde"}, ts="2026-12-19T10:30:00.000")
        self.assertEqual(self.depo.bekleyenleri_aktar(), 1)
        k = self.depo.getir(7)
        self.assertEqual(k["takip"], {"not": "cevrimdisi", "yer": "Sahibinde"})
        self.assertEqual(self.depo.bekleyen_sayisi(), 0)
        self.assertEqual(self.depo._log_olaylari(7)[0]["degisiklik"]["plaka"], "27 PC 048")


class KopyaTesti(Temel):
    def payload(self, **takip):
        return {"ref": "429673", "plaka": "01 ABM 084", "hasar_no": "2026 T 65698",
                "yeni_durum": "Kabul Edildi", "sbm": {"sirket": "ALLIANZ", "urun": "Trafik", "atama_tarihi": "18.12.2026"},
                "takip": takip}

    def test_pano_coz(self):
        self.assertIsNone(kopya.pano_coz("merhaba"))
        self.assertIsNone(kopya.pano_coz("IHBAR|v1|{bozuk"))
        self.assertIsNone(kopya.pano_coz('IHBAR|v1|{"ref": "abc"}'))
        self.assertEqual(kopya.pano_coz('IHBAR|v1|{"ref": "5"}')["ref"], "5")

    def test_dolu_ve_farkli_kazanir_bos_korunur(self):
        kopya.kopyayi_isle(self.depo, self.payload(htip="Kısmi", yer="Serviste", **{"not": "ilk not"}), ts="2026-12-19T10:00:00.000")
        # programda biri notu değiştirdi
        self.depo.kaydet(429673, {"takip.not": "programdan düzenlendi"}, ts="2026-12-19T11:00:00.000")
        # yeni kopya: sayfada not boş, yer farklı dolu
        kopya.kopyayi_isle(self.depo, self.payload(htip="", yer="Sahibinde", **{"not": ""}), ts="2026-12-19T12:00:00.000")
        k = self.depo.getir(429673)
        self.assertEqual(k["takip"]["not"], "programdan düzenlendi")     # boş geldi, korundu
        self.assertEqual(k["takip"]["yer"], "Sahibinde")                 # dolu ve farklı, kazandı
        self.assertEqual(k["takip"]["htip"], "Kısmi")                    # boş geldi, korundu
        self.assertEqual(k["durum"], "kabul")
        self.assertEqual(k["sbm"]["sirket"], "ALLIANZ")
        self.assertEqual(k["plaka"], "01 ABM 084")

    def test_alt_durum_eklenir_avukat_ve_ret(self):
        kopya.kopyayi_isle(self.depo, self.payload(alt_sbm=1, servis="Av. Mehmet AVUKAT"), ts="2026-12-19T10:00:00.000")
        kopya.kopyayi_isle(self.depo, self.payload(alt_sbm=3), ts="2026-12-19T10:01:00.000")
        kopya.kopyayi_isle(self.depo, self.payload(alt_sbm=3), ts="2026-12-19T10:02:00.000")
        k = self.depo.getir(429673)
        self.assertNotIn("alt", k["takip"])        # SBM alt durumu otomatik eklenmez
        self.assertTrue(k["takip"]["avukatli"])
        p = self.payload(ret_aciklama="Evrak eksik")
        p["yeni_durum"] = "Ret"
        kopya.kopyayi_isle(self.depo, p, ts="2026-12-19T10:03:00.000")
        k = self.depo.getir(429673)
        self.assertEqual(k["durum"], "ret")
        self.assertEqual(k["ret"]["aciklama"], "Evrak eksik")

    def test_ay_anahtari(self):
        kopya.kopyayi_isle(self.depo, self.payload())
        self.assertEqual(ay_anahtari(self.depo.getir(429673)), "2026-12")


if __name__ == "__main__":
    unittest.main()
