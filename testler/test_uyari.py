import datetime as dt
import unittest

from ihbar_takip import uyari

BUGUN = dt.date(2026, 12, 20)


def kayit(atama, **takip):
    return {"durum": "kabul", "sbm": {"atama_tarihi": atama}, "takip": takip}


class UyariTesti(unittest.TestCase):
    def kodlar(self, k, ev=None):
        return [u["kod"] for u in uyari.uyarilar(k, ev, BUGUN)]

    def test_gunler(self):
        self.assertEqual(self.kodlar(kayit("20.12.2026")), [])
        self.assertEqual(self.kodlar(kayit("19.12.2026")), [])
        self.assertEqual(self.kodlar(kayit("18.12.2026")), ["gorulmedi"])
        self.assertEqual(self.kodlar(kayit("17.12.2026")), ["gorulmedi", "onrapor"])
        self.assertEqual(self.kodlar(kayit("10.12.2026")), ["gorulmedi", "onrapor", "kapama"])

    def test_gorulunce_ve_on_rapor(self):
        self.assertEqual(self.kodlar(kayit("17.12.2026", alt=[1])), ["onrapor"])
        self.assertEqual(self.kodlar(kayit("17.12.2026", gord="18.12.2026", alt=[5])), [])
        self.assertEqual(self.kodlar(kayit("17.12.2026", alt=[1, 11])), [])          # sonraki aşama ön rapor sayılır

    def test_talepsiz_kapama_evraksiz(self):
        k = kayit("08.12.2026", alt=[1, 5])
        self.assertEqual(self.kodlar(k), [])
        self.assertEqual(self.kodlar(k, {"durum": "eksik"}), ["kapama"])
        self.assertEqual(self.kodlar(k, {"durum": "klasor_yok"}), ["kapama"])
        self.assertEqual(self.kodlar(k, {"durum": "tam"}), [])

    def test_elle_gelis_tarihi_sbm_tarihini_gecer(self):
        k = kayit("20.12.2026")                                   # SBM'e göre bugün geldi, uyarı yok
        self.assertEqual(self.kodlar(k), [])
        k["takip"]["gelis"] = "17.12.2026"                        # elle düzeltildi: 3 gün önce
        self.assertEqual(self.kodlar(k), ["gorulmedi", "onrapor"])
        eski = {"durum": "kabul", "sbm": {}, "takip": {"gelis": "17.12.2026"}, "icerik_aktarildi": True}
        self.assertEqual(self.kodlar(eski), ["gorulmedi", "onrapor"])    # eski kayda tarih girilirse takip başlar

    def test_avukatli_vurgulanir(self):
        u = uyari.uyarilar(kayit("17.12.2026", avukatli=True), None, BUGUN)
        self.assertEqual([x["siddet"] for x in u], [2, 3])
        self.assertTrue(u[0]["metin"].startswith("AVUKATLI"))

    def test_eski_ve_kapali_kayitlar_uyarmaz(self):
        self.assertEqual(self.kodlar({"durum": "kabul", "sbm": {}, "takip": {}}), [])
        self.assertEqual(self.kodlar({**kayit("01.12.2026"), "durum": "kapandi"}), [])
        self.assertEqual(self.kodlar({**kayit("01.12.2026"), "durum": "ret"}), [])
        self.assertEqual(self.kodlar({**kayit("01.12.2026"), "silindi": True}), [])


if __name__ == "__main__":
    unittest.main()
