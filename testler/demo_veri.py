"""Gerçek verine dokunmadan arayüzü denemek için örnek ortam kurar.
   python -m testler.demo_veri D:\\demo      sonra:   python -m ihbar_takip.arayuz --veri D:\\demo\\sunucu --ayna D:\\demo\\yerel --arsiv D:\\demo\\kabul --red D:\\demo\\red --evrak D:\\demo\\evrak
"""
import datetime as dt
import sys
from pathlib import Path

from ihbar_takip import kopya
from ihbar_takip.depo import Depo

ORNEK = [  # ref, plaka, hasar, sirket, urun, gün önce, servis, evrak dosyaları
    (429673, "01 ABM 084", "2026 T 65698", "ALLIANZ", "Trafik", 0, "AYDIN BEKLEN OTO KAPORTA", ["SEHL (1).jpeg", "SRUH.jpeg", "MEHL.jpeg", "MRUH.jpeg", "ZABIT (1).jpeg", "İBAN.jpeg", "TCK (1).jpeg"]),
    (423656, "34 MAH 047", "1007944", "EMAA", "Trafik", 2, "GÜNGÖR OTOMOTİV", ["SEHL.jpeg", "SRUH.jpeg", "tutanak (1).jpg", "WhatsApp Image 2026-12-01 at 10.20.30.jpeg"]),
    (420235, "06 PYP 03", "4101018472", "MAPFRE", "Trafik", 4, "?", ["SEHL.jpeg", "ehliyet.jpg"]),
    (410002, "27 PC 048", "1009666", "TÜRKİYE KATILIM", "Kasko", 6, "ÖKKEŞ ÖZGÜVEN", ["SEHL (1).jpeg", "SRUH.jpeg", "beyan.png"]),
    (410031, "34 ABC 123", "1010112", "ANADOLU", "Kasko", 11, "Av. YILDIZ AVUKATLIK", ["SEHL.jpeg"]),
    (409988, "01 YT 902", "1009850", "BEREKET", "Trafik", 1, "KARDEŞLER OTO", None),
]


def kur(kok: Path):
    kok = Path(kok)
    depo = Depo(kok / "sunucu", kok / "yerel", pc="DEMO-PC", kullanici="demo")
    bugun = dt.date.today()
    for ref, plaka, hasar, sirket, urun, gun, servis, dosyalar in ORNEK:
        tarih = (bugun - dt.timedelta(days=gun)).strftime("%d.%m.%Y")
        kopya.kopyayi_isle(depo, {"ref": str(ref), "plaka": plaka, "hasar_no": hasar, "yeni_durum": "Kabul Edildi",
                                  "sbm": {"sirket": sirket, "urun": urun, "atama_tarihi": tarih},
                                  "takip": {"servis": servis, "htip": "Kısmi" if ref % 2 else "Ağır"}})
        (kok / "kabul").mkdir(parents=True, exist_ok=True)
        (kok / "kabul" / f"{ref} - {plaka} - {hasar}.png").write_bytes(b"x")
        if dosyalar is not None:
            ev = kok / "evrak" / str(bugun.year) / f"{bugun.month}. {['', 'Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık'][bugun.month]}" / "OTO HASAR" / plaka / "EVRAK"
            ev.mkdir(parents=True, exist_ok=True)
            for d in dosyalar:
                (ev / d).write_bytes(b"x")
    # arşivden içe aktarılmış eski kayıt gibi: atama tarihi ve sbm bilgisi yok (evrak taraması buna dayanıklı olmalı)
    depo.kaydet(300001, {"plaka": "27 PC 048", "hasar_no": "555", "durum": "kabul", "icerik_aktarildi": True,
                         "arsiv.tarih": bugun.isoformat() + "T10:00:00", "arsiv.dosyalar": ["300001 - 27 PC 048 - 555.png"]},
                kaynak="arsiv")
    depo.kaydet(410031, {"takip.avukatli": True})
    depo.kaydet(409988, {"takip.alt": [1, 5], "takip.yer": "Serviste"})
    kopya.kopyayi_isle(depo, {"ref": "999001", "plaka": "35 RED 001", "hasar_no": "1", "yeni_durum": "Ret",
                              "sbm": {"sirket": "SOMPO", "urun": "Trafik", "atama_tarihi": bugun.strftime("%d.%m.%Y")},
                              "takip": {"ret_aciklama": "Evrak eksik"}})
    return kok


if __name__ == "__main__":
    print(kur(Path(sys.argv[1] if len(sys.argv) > 1 else "demo")))
