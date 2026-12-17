"""Dil testi (Türkçe / English): ilk açılış, anında geçiş, pencereler, menüler.
Kullanım: python tests/dil_test.py"""
import sys, os, shutil, re, traceback, ctypes, json, tempfile
from ctypes import wintypes as wt
PK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # proje klasörü
S = os.path.join(os.environ.get("PDF_TEST_KLASORU") or tempfile.gettempdir(), "pdf-editor-tests")
os.makedirs(S, exist_ok=True)
# Test penceresi ekranın dışında açılır (fare değince fazladan olay gelmesin). Ekran
# resimlerine bakmak için PDF_TEST_GORUNUR=1: pencere ekranda açılır (resimler siyah çıkmaz).
KONUM = "+20+20" if os.environ.get("PDF_TEST_GORUNUR") else "+-3000+20"
T = os.path.join(S, "dt")
shutil.rmtree(T, ignore_errors=True)
os.makedirs(T + "/ayar")
os.environ["LOCALAPPDATA"] = T + "/ayar"      # ayar dosyası YOK: ilk kez kuran gibi
sys.path.insert(0, PK); sys.dont_write_bytecode = True
HATA_LOG = os.path.join(PK, "hata.log")
log_once = open(HATA_LOG, "rb").read() if os.path.exists(HATA_LOG) else None

import pymupdf
from PIL import Image
import pdf_duzenleyici as P
SONUC = []


def kontrol(ad, kosul, ayrinti=""):
    SONUC.append((ad, bool(kosul), ayrinti))
    print(("GECTI " if kosul else "KALDI ") + ad + (f"  [{ayrinti}]" if ayrinti else ""), flush=True)


def cek(w, ad):
    w.update()
    u32, g = ctypes.windll.user32, ctypes.windll.gdi32
    h = u32.GetParent(w.winfo_id()) or w.winfo_id()
    r = wt.RECT(); u32.GetWindowRect(h, ctypes.byref(r))
    W, H = r.right - r.left, r.bottom - r.top
    dc = u32.GetWindowDC(h); m = g.CreateCompatibleDC(dc); b = g.CreateCompatibleBitmap(dc, W, H)
    g.SelectObject(m, b); u32.PrintWindow(h, m, 2)

    class BIH(ctypes.Structure):
        _fields_ = [("a", wt.DWORD), ("w", wt.LONG), ("h", wt.LONG), ("p", wt.WORD), ("bc", wt.WORD),
                    ("c", wt.DWORD), ("s", wt.DWORD), ("x", wt.LONG), ("y", wt.LONG), ("u", wt.DWORD),
                    ("i", wt.DWORD)]
    bi = BIH(ctypes.sizeof(BIH), W, -H, 1, 32, 0, 0, 0, 0, 0, 0)
    buf = ctypes.create_string_buffer(W * H * 4)
    g.GetDIBits(m, b, 0, H, buf, ctypes.byref(bi), 0)
    Image.frombuffer("RGBA", (W, H), buf, "raw", "BGRA", 0, 1).convert("RGB").save(os.path.join(S, ad))
    g.DeleteObject(b); g.DeleteDC(m); u32.ReleaseDC(h, dc)


TR_HARF = re.compile(r"[ğışçöüĞİŞÇÖÜ]")


def yazilar(w, liste=None):
    liste = [] if liste is None else liste
    try:
        t = w.cget("text")
        if isinstance(t, str) and t:
            liste.append(t)
    except Exception:
        pass
    if isinstance(w, P.tk.Menu):
        son = w.index("end")
        for i in range(0 if son is None else son + 1):
            if w.type(i) in ("command", "radiobutton", "checkbutton", "cascade"):
                liste.append(w.entrycget(i, "label"))
    for c in w.winfo_children():
        yazilar(c, liste)
    return liste


def turkce_kalanlar(w):
    adlar = {ad for _, ad in P.DILLER}
    return [y for y in yazilar(w) if y not in adlar and TR_HARF.search(y.replace(P.GELISTIREN, ""))]


hatalar = []
P.hata_kutusu = lambda *a, **k: hatalar.append(a[1:])

# örnek PDF
d = pymupdf.open()
for i in range(2):
    p = d.new_page()
    p.insert_font(fontname="ar", fontfile="C:/Windows/Fonts/arial.ttf")
    p.insert_text((72, 90), f"CONTRACT – Page {i + 1}", fontname="ar", fontsize=18)
    for k in range(12):
        p.insert_text((72, 140 + k * 22), "The parties have read and signed this agreement.",
                      fontname="ar", fontsize=11)
d.save(T + "/sample.pdf"); d.close()

try:
    u = P.Uygulama([T + "/sample.pdf"])
    r = u.root
    r.geometry("1500x900" + KONUM)
    for _ in range(20):
        r.update()
    ay = json.load(open(T + "/ayar/PDF Duzenleyici/ayarlar.json", encoding="utf-8"))
    kontrol("İlk kurulum: İngilizce başladı ve kaydedildi", P.DIL == "en" and ay.get("dil") == "en", str(ay))
    kontrol("Pencere başlığı İngilizce", r.title().startswith("PDF Editor v" + P.VERSION), r.title())
    kontrol("Dil düğmesi '🌐 EN ▾'", u.dil_dugme.cget("text") == "🌐 EN ▾")
    if u._seviye == 2:      # ekran dar: araç çubuğunda sadece simgeler (ör. GitHub makinesi)
        print("ATLANDI Kaşe düğmesi İngilizce: ekran dar, düğmede sadece simge var", flush=True)
    else:
      kontrol("Kaşe düğmesi İngilizce", u.mod_dugmeleri["kase"].cget("text") == "◉  Stamp / Signature",
            u.mod_dugmeleri["kase"].cget("text"))
    kalan = turkce_kalanlar(r)
    kontrol("Ana pencerede Türkçe yazı kalmadı (EN)", not kalan, str(kalan[:10]))
    cek(r, "v39_en_ana.png")

    # dar pencere: kısaltılmış / simgeli araç çubuğu
    r.geometry("1000x800"); [r.update() for _ in range(5)]
    cek(r, "v39_en_dar.png")
    r.geometry("1500x900"); [r.update() for _ in range(5)]

    # İngilizce pencereler: imza, sayfa no, ara, form yok uyarısı yok
    print("IMZA ONCESI", r.state(), flush=True)
    pen = P.ImzaPenceresi(r, u.s); r.update()
    kalan = turkce_kalanlar(pen.w)
    kontrol("İmza penceresi İngilizce", not kalan and pen.w.title() == "Draw Signature", str(kalan))
    cek(pen.w, "v39_en_imza.png"); pen.w.destroy()
    sp = P.SayfaNoPenceresi(r, {})
    r.update()
    kalan = turkce_kalanlar(sp.w)
    kontrol("Sayfa numarası penceresi İngilizce", not kalan, str(kalan))
    cek(sp.w, "v39_en_sayfano.png"); sp.w.destroy()
    print("ARA ONCESI", r.state(), flush=True)
    u.ara_ac(); r.update()
    print("ARA SONRASI", r.state(), flush=True)
    kalan = turkce_kalanlar(u._ara.p)
    kontrol("Ara penceresi İngilizce", not kalan, str(kalan))

    # ipuçları: her araç
    eksik = []
    for mod in P.MODLAR:
        if mod == "kase":
            u.kase_resmi = None
            continue
        u.mod_sec(mod); r.update(); print("MOD", mod, r.state(), flush=True)
        if TR_HARF.search(u.ipucu.cget("text")):
            eksik.append((mod, u.ipucu.cget("text")[:60]))
    kontrol("Bütün araç ipuçları İngilizce", not eksik, str(eksik))
    u.mod_sec("gez")

    # menüler (kaşe menüsü ve sağ tık listesi) — tk_popup yakala
    menuler = []
    def sahte_popup(self, x, y, entry=""):
        menuler.append([self.entrycget(i, "label") for i in range(self.index("end") + 1)
                        if self.type(i) == "command"])
    P.tk.Menu.tk_popup = sahte_popup
    u.kase_menu(); r.update(); print("KASEMENU", r.state(), flush=True)
    kontrol("Kaşe menüsü İngilizce", menuler and not any(TR_HARF.search(m) for m in menuler[-1]), str(menuler[-1:]))

    # TR'ye anında geçiş
    print("ONCE", r.state(), flush=True)
    u.dil_degistir("tr"); [r.update() for _ in range(5)]
    print("SONRA", r.state(), flush=True)
    ay = json.load(open(T + "/ayar/PDF Duzenleyici/ayarlar.json", encoding="utf-8"))
    kontrol("TR'ye geçti, kaydedildi", P.DIL == "tr" and ay.get("dil") == "tr")
    kontrol("Başlık Türkçe", r.title().startswith("PDF Düzenleyici v" + P.VERSION), r.title())
    if u._seviye == 2:      # ekran dar: araç çubuğunda sadece simgeler (ör. GitHub makinesi)
        print("ATLANDI Kaşe düğmesi Türkçe: ekran dar, düğmede sadece simge var", flush=True)
    else:
      kontrol("Kaşe düğmesi Türkçe", u.mod_dugmeleri["kase"].cget("text") == "◉  Kaşe / İmza",
            u.mod_dugmeleri["kase"].cget("text"))
    kontrol("Sürüm yazısı Türkçe", "Geliştiren" in u.surum_etiket.cget("text"))
    ing = [y for y in yazilar(r) if y in P._TR and y not in {ad for _, ad in P.DILLER}]
    kontrol("Ana pencerede İngilizce yazı kalmadı (TR)", not ing, str(ing[:10]))
    kontrol("Ara penceresi de Türkçeye döndü", u._ara.p.title() == "Ara / Değiştir", u._ara.p.title())
    print("DURUM", r.state(), r.winfo_width(), r.winfo_height(), r.wm_geometry(), flush=True)
    u._ara.p.withdraw(); [r.update() for _ in range(5)]
    cek(r, "v39_tr_ana.png")

    # tekrar EN
    u.dil_degistir("en"); [r.update() for _ in range(5)]
    kalan = turkce_kalanlar(r)
    kontrol("Tekrar EN: Türkçe yazı kalmadı", not kalan, str(kalan[:10]))
    u._ara.p.destroy(); u._ara = None
    u.degistirilmedi = True
except Exception:
    kontrol("Test çöktü", False, traceback.format_exc().strip().splitlines()[-1])
    traceback.print_exc()

try:
    r.destroy()
except Exception:
    pass

# eski kullanıcı: ayar dosyası var, dil yok -> Türkçe
shutil.rmtree(T + "/ayar")
os.makedirs(T + "/ayar/PDF Duzenleyici")
json.dump({"son_klasor": "C:/"}, open(T + "/ayar/PDF Duzenleyici/ayarlar.json", "w", encoding="utf-8"))
P.dil_baslat()
kontrol("Eski kullanıcı (dil ayarı yok): Türkçe", P.DIL == "tr" and P.ayar_oku("dil") == "tr")

kontrol("Hata kutusu çıkmadı", not hatalar, str(hatalar)[:300])
log_sonra = open(HATA_LOG, "rb").read() if os.path.exists(HATA_LOG) else None
yeni = (log_sonra or b"")[len(log_once or b""):]
kontrol("hata.log'a yeni kayıt düşmedi", not yeni, yeni.decode("utf-8", "replace")[:800])
if log_once is not None:
    open(HATA_LOG, "wb").write(log_once)
elif log_sonra is not None:
    os.remove(HATA_LOG)
print(f"\n=== {sum(1 for _, k, _ in SONUC if k)} / {len(SONUC)} geçti ===")
