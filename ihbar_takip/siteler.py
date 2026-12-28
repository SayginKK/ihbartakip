"""Sigorta şirketlerinin hasar sistemi giriş adresleri. Eksik olanı buraya ekle: (ad, [anahtar kelimeler], adres)."""
import re

from . import evrak

SITELER = [  # sıra önemli: özel olan önce (katılım, türkiye'den önce)
    ("AK Sigorta", ["ak", "aksigorta"], "http://akcozum2.aksigorta.com.tr/index"),
    ("Allianz", ["allianz"], "https://otohasar.allianz.com.tr/loginfrm.php?ml="),
    ("Anadolu", ["anadolu"], "https://asenta.anadolusigorta.com.tr/giris"),
    ("Ana", ["ana"], "https://otohasar.anasigorta.com.tr/"),
    ("Ankara", ["ankara"], "https://otohasar.ankarasigorta.com.tr"),
    ("Atlas", ["atlas"], "https://otohasar.atlasmutuel.com.tr/"),
    ("Axa", ["axa"], "https://webs.axasigorta.com.tr/WebInsuranceV2/Account/Login"),
    ("Bereket", ["bereket"], "https://otohasar.bereketsigorta.com.tr/loginfrm.php?ml="),
    ("Corpus", ["corpus"], "https://hasar.corpussigorta.com.tr/login"),
    ("Doğa", ["doga"], "https://hasaryonetimi.dogasigorta.com"),
    ("Emaa", ["emaa"], "https://otohasar.emaasigorta.com.tr"),
    ("Ethica", ["ethica"], "https://pathica.ethicasigorta.com.tr"),
    ("Eureko", ["eureko"], "https://otohasar.eurekosigorta.com.tr"),
    ("GIG", ["gig"], "https://otohasar.gig.com.tr/"),
    ("HDI", ["hdi"], "https://hdidea.hdisigorta.com.tr"),
    ("Hepiyi", ["hepiyi"], "https://otohasar.hepiyi.com.tr"),
    ("Koru", ["koru"], "http://otohasar.korusigorta.com.tr"),
    ("Magdeburger", ["magdeburger"], "https://otohasar.magdeburger.com.tr/"),
    ("Mapfre", ["mapfre"], "https://map.mapfre.com.tr/"),
    ("Neova", ["neova"], "http://eksper.neova.com.tr"),
    ("Orient", ["orient"], "https://otohasar.orientsigorta.com.tr/loginfrm.php?"),
    ("Veha", ["veha"], "https://otohasar.vehasigorta.com/loginfrm.php?ml"),
    ("Quick", ["quick"], "https://hasar.quicksigorta.com/login"),
    ("Ray", ["ray"], "https://otohasar.raysigorta.com.tr/loginfrm.php?"),
    ("Referans", ["referans"], "http://otohasar.referanssigorta.net"),
    ("Sompo", ["sompo"], "https://otohasar.somposigorta.com.tr/loginfrm.php"),
    ("Şeker", ["seker"], "https://otohasar.sekersigorta.com.tr"),
    ("Türkiye Katılım", ["katilim"], "https://otohasar.turkiyekatilimsigorta.com.tr"),
    ("Türkiye Sigorta", ["turkiye"], "https://hasaroto.turkiyesigorta.com.tr/"),
    ("Unico", ["unico"], "https://otohasar.unicosigorta.com.tr"),
    ("Zurich", ["zurich"], "https://go.zurichsigorta.com.tr/login"),
]


def site_bul(sirket):
    """Şirket adından (ad, adres) ya da None."""
    s = evrak.sade(sirket or "")
    for ad, anahtarlar, url in SITELER:
        for a in anahtarlar:
            if re.search(r"(?<![a-z])" + re.escape(a) + r"(?![a-z])", s):
                return ad, url
    return None


def hepsi():
    return [(ad, url) for ad, _, url in SITELER]
