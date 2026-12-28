"""Ortak sabitler ve varsayılan yollar."""
from __future__ import annotations

import getpass
import os
import socket
from dataclasses import dataclass
from pathlib import Path

AYLAR = ["", "Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran",
         "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]


def ay_klasoru(ay: int) -> str:
    """12 -> '12. Aralık'"""
    return f"{ay}. {AYLAR[ay]}"


def pc_adi() -> str:
    return os.environ.get("COMPUTERNAME") or socket.gethostname()


def kullanici_adi() -> str:
    try:
        return getpass.getuser()
    except Exception:
        return "?"


@dataclass
class Ayarlar:
    veri_kok: Path      # sunucudaki Takip\_VERI_DOKUNMA
    ayna_kok: Path      # bu PC'nin yerel klasörü
    kabul_arsiv: Path   # Sbm kabul ihbarları
    red_arsiv: Path     # Sbm red ihbarları (1 Ocak'tan itibaren)
    evrak_kok: Path     # <kök>\<yıl>\<ay>\OTO HASAR\<plaka>\EVRAK buradan başlar


def varsayilan() -> Ayarlar:
    """Yıl değişince (2027) 'ana' yolunu güncelle."""
    yerel = Path(os.environ.get("LOCALAPPDATA") or Path.home())
    ana = Path(r"\\Arkn-File\Arıkan_Arsivler\2026")
    return Ayarlar(
        veri_kok=ana / "Takip" / "_VERI_DOKUNMA",
        ayna_kok=yerel / "ihbar",
        kabul_arsiv=ana / "Takip" / "SBM",
        red_arsiv=ana / "Sbm red ihbarları",
        evrak_kok=Path(r"\\Arkn-File\Arıkan_Arsivler"),
    )


# SBM'deki "Alt Durum" listesi (value numaraları SBM ile aynı)
ALT_DURUM = [
    (1, "Araç Görüldü"), 
    (2, "Dosya Eksperde"), 
    (3, "Tramer Girişi"), 
    (4, "-"),
    (5, "Ön Rapor"), 
    (6, "Araştırmaya Alındı"), 
    (7, "Parça / İşçilik Listesi Bekleniyor"),
    (8, "Parça Kod Talep Edildi"), 
    (9, "Ağır Hasar Rapor Gönderildi"),
    (10, "Tedarik Aşaması"), 
    (11, "Onarım Resimleri Bekleniyor"),
    (12, "Onarım - Parça Temin Sorunu"), 
    (13, "Onarım - Tedarikçi Sorunu"),
    (14, "Onarım - Ek Parça Temini"),
    (15, "Fatura Bekleniyor"),
    (16, "Son Rapor Süreci"),

]
HASAR_TIPLERI = ["Ağır", "Kısmi"]
ARAC_DURUMLARI = ["Serviste", "Sahibinde", "Çalışıyor", "Onarım Bitmiş"]
