"""Yönetici: yalnız ek yetki verir, diğer kullanıcılardan bir şey almaz."""
import datetime as dt
import shutil
import subprocess
from pathlib import Path

from PySide6 import QtWidgets

from .depo import atomik_yaz, json_oku, satir_ekle, simdi

KOK = Path(__file__).resolve().parent.parent
EVET = QtWidgets.QMessageBox.StandardButton.Yes


def yetkili(depo, istek) -> bool:
    """İlk kez YÖNET.bat ile açan PC yönetici olur: <veri_kok>/yonetici.json"""
    yol = depo.kok / "yonetici.json"
    v = json_oku(yol)
    if v is not None:
        return depo.pc in v.get("pc", [])
    if not istek or yol.exists():
        return False
    try:
        atomik_yaz(yol, {"pc": [depo.pc]})
    except OSError:
        return False
    return True


def _sor(w, baslik, metin) -> bool:
    return QtWidgets.QMessageBox.question(w, baslik, metin) == EVET


def _acik_olanlar(w) -> list:
    satirlar = []
    for p in (w.depo.kok / "acik").glob("*.json"):
        v = json_oku(p)
        try:
            if not v or (dt.datetime.now() - dt.datetime.fromisoformat(v["zaman"])).total_seconds() > 60:
                continue
        except (KeyError, ValueError):
            continue
        ref = v.get("ref")
        plaka = (w.hazir.get(ref, {}).get("e") or {}).get("plaka", "")
        bakilan = f"{plaka} ({ref})" if ref else "dosya seçmedi"
        satirlar.append((v.get("kullanici", "?"), v.get("pc", "?"), bakilan))
    return sorted(satirlar)


def _tazele(w, ref):
    w.tum[ref] = w.depo.getir(ref) or w.tum[ref]
    w.hazirla_bir(ref)
    w.listeyi_yenile()


def ihbar_sil(w):
    ref = w.sec
    if ref not in w.tum:
        return w.bilgi("Önce bir ihbar seç")
    if not _sor(w, "İhbar sil", f"{w.hazir[ref]['e']['plaka']} · {ref} herkesin listesinden kaldırılsın mı?"):
        return
    w.kayit_zamani.stop()
    w.panel_kaydet()
    w.depo.sil(ref)
    w.sec = None
    _tazele(w, ref)


def ihbar_geri_al(w):
    silinen = {f"{r} · {k.get('plaka', '')}": r for r, k in w.tum.items() if k.get("silindi")}
    if not silinen:
        return w.bilgi("Silinmiş ihbar yok")
    secim, tamam = QtWidgets.QInputDialog.getItem(w, "Geri getir", "İhbar:", list(silinen), 0, False)
    if tamam:
        w.depo.sil(silinen[secim], False)
        _tazele(w, silinen[secim])


def evrak_sil(w):
    """Kalıcı silmez: <veri_kok>/silinen_evrak/<ref>/ içine taşır."""
    ref = w.sec
    klasor = (w.ev.get(ref) or {}).get("klasor")
    if not klasor:
        return w.bilgi("Seçili dosyanın klasörü yok")
    dosyalar, _ = QtWidgets.QFileDialog.getOpenFileNames(w, "Silinecek dosyalar", klasor)
    kok = Path(klasor).resolve()
    dosyalar = [Path(d) for d in dosyalar if kok in Path(d).resolve().parents]
    if not dosyalar or not _sor(w, "Evrak sil", "Silinsin mi?\n\n" + "\n".join(d.name for d in dosyalar)):
        return
    hedef = w.depo.kok / "silinen_evrak" / str(ref)
    try:
        hedef.mkdir(parents=True, exist_ok=True)
        for d in dosyalar:
            shutil.move(str(d), str(hedef / f"{dt.datetime.now():%Y%m%d_%H%M%S_%f}_{d.name}"))
            satir_ekle(w.depo.log_dizin / f"{simdi()[:7]}.jsonl",
                       {"ts": simdi(), "pc": w.depo.pc, "kullanici": w.depo.kullanici,
                        "ref": ref, "olay": "evrak_sil", "dosya": str(d)})
    except OSError as ex:
        QtWidgets.QMessageBox.warning(w, "Evrak sil", str(ex))
    w.isci.iste([(ref, w._ozet(w.tum[ref]))], True)


def herkesi_guncelle(w):
    if _sor(w, "Güncelleme", "Açık olan diğer programlar kapanıp güncellenerek yeniden açılsın mı?"):
        try:
            atomik_yaz(w.depo.kok / "komut.json", {"id": simdi()})
        except OSError as ex:
            w.bilgi(f"Gönderilemedi: {ex}")


def kim_nerede(w):
    metin = "\n".join(f"{k} · {pc}  →  {b}" for k, pc, b in _acik_olanlar(w))
    QtWidgets.QMessageBox.information(w, "Kim hangi dosyada", metin or "Açık program yok")


def _yeniden_baslat(w):
    w.close()
    app = QtWidgets.QApplication.instance()
    if getattr(app, "_kilit", None):
        app._kilit.unlock()
    subprocess.Popen(["cmd", "/c", str(KOK / "Baslat.bat")],
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))
    app.quit()


def kur(w):
    komut_yol = w.depo.kok / "komut.json"
    son = [(json_oku(komut_yol) or {}).get("id")]

    def tik():
        try:
            atomik_yaz(w.depo.kok / "acik" / f"{w.depo.pc}.json",
                       {"pc": w.depo.pc, "kullanici": w.depo.kullanici, "zaman": simdi(), "ref": w.sec})
        except OSError:
            pass
        satirlar = _acik_olanlar(w)
        adlar = sorted({k for k, _, _ in satirlar})
        w.acik_etiket.setText("🟢 " + ", ".join(adlar[:3]) + (f" +{len(adlar) - 3}" if len(adlar) > 3 else ""))
        w.acik_etiket.setToolTip("\n".join(f"{k} · {pc}" + (f"  →  {b}" if w.ana_pc else "")
                                           for k, pc, b in satirlar) or "—")
        yeni = (json_oku(komut_yol) or {}).get("id")
        if yeni and yeni != son[0]:
            son[0] = yeni
            if not w.ana_pc:
                _yeniden_baslat(w)

    w.t_varlik.timeout.disconnect()
    w.t_varlik.timeout.connect(tik)
    w.t_varlik.start(5000)
    w.tablo.itemSelectionChanged.connect(tik)
    tik()

    if w.ana_pc:
        dugme = QtWidgets.QPushButton("⚙ Yönetici")
        menu = QtWidgets.QMenu(dugme)
        for ad, fn in (("Kim hangi dosyada", kim_nerede), ("Seçili ihbarı sil", ihbar_sil),
                       ("Silinen ihbarı geri getir", ihbar_geri_al), ("Seçili dosyadan evrak sil", evrak_sil),
                       ("Herkese güncelleme yaptır", herkesi_guncelle)):
            menu.addAction(ad).triggered.connect(lambda _=False, f=fn: f(w))
        dugme.setMenu(menu)
        w.statusBar().addPermanentWidget(dugme)
