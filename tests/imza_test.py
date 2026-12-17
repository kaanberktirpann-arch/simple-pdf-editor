"""İmza çizme testi. Kullanım: python tests/imza_test.py"""
import sys, os, shutil, io, traceback, ctypes, tempfile
from ctypes import wintypes as wt
PK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # proje klasörü
S = os.path.join(os.environ.get("PDF_TEST_KLASORU") or tempfile.gettempdir(), "pdf-editor-tests")
os.makedirs(S, exist_ok=True)
# Test penceresi ekranın dışında açılır (fare değince fazladan olay gelmesin). Ekran
# resimlerine bakmak için PDF_TEST_GORUNUR=1: pencere ekranda açılır (resimler siyah çıkmaz).
KONUM = "+20+20" if os.environ.get("PDF_TEST_GORUNUR") else "+-3000+20"
T = os.path.join(S, "it")
shutil.rmtree(T, ignore_errors=True)
os.makedirs(T + "/ayar"); os.makedirs(T + "/cikti")
os.environ["LOCALAPPDATA"] = T + "/ayar"
os.makedirs(T + "/ayar/PDF Duzenleyici", exist_ok=True); open(T + "/ayar/PDF Duzenleyici/ayarlar.json", "w", encoding="utf-8").write('{"dil": "tr"}')
sys.path.insert(0, PK); sys.dont_write_bytecode = True
HATA_LOG = os.path.join(PK, "hata.log")
log_once = open(HATA_LOG, "rb").read() if os.path.exists(HATA_LOG) else None

import pymupdf
from PIL import Image
import pdf_duzenleyici as P
sys.argv = [sys.argv[0]]
SONUC = []


def kontrol(ad, kosul, ayrinti=""):
    SONUC.append((ad, bool(kosul), ayrinti))
    print(("GECTI " if kosul else "KALDI ") + ad + (f"  [{ayrinti}]" if ayrinti else ""), flush=True)


def cek(w, ad):
    """Sadece bu pencerenin görüntüsü (PrintWindow)."""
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


hatalar = []
P.hata_kutusu = lambda *a, **k: hatalar.append(a[1:])
CEVAP = {"evet": True}
P.messagebox.askyesno = lambda *a, **k: CEVAP["evet"]
P.messagebox.askyesnocancel = lambda *a, **k: True
P.messagebox.showinfo = lambda *a, **k: None
KAYIT = {"ad": ""}
P.filedialog.asksaveasfilename = lambda **k: KAYIT["ad"]

# örnek PDF (Arial, Türkçe)
d = pymupdf.open()
for i in range(2):
    p = d.new_page()
    p.insert_font(fontname="ar", fontfile="C:/Windows/Fonts/arial.ttf")
    p.insert_text((72, 90), f"SÖZLEŞME – Sayfa {i + 1}", fontname="ar", fontsize=18)
    for k in range(12):
        p.insert_text((72, 140 + k * 22), "Taraflar işbu sözleşmeyi okuyup imza altına almışlardır.",
                      fontname="ar", fontsize=11)
    p.insert_text((380, 720), "İmza:", fontname="ar", fontsize=11)
d.save(T + "/ornek.pdf"); d.close()

u = P.Uygulama([T + "/ornek.pdf"])
r = u.root
r.geometry("1300x860" + KONUM)
r.update(); r.after(300); r.update()
for _ in range(10):
    r.update()


class E:
    def __init__(s, x, y):
        s.x, s.y, s.state, s.x_root, s.y_root = x, y, 0, x, y


try:
    # 1) başlık alt yazısı yok
    yazilar = []
    def tara(w):
        for c in w.winfo_children():
            try:
                yazilar.append(c.cget("text"))
            except Exception:
                pass
            tara(c)
    tara(r)
    kontrol("Başlık alt yazısı kaldırıldı", not any("kaşe-imza bas" in str(y) for y in yazilar))
    kontrol("Sürüm DEGISIKLIKLER.md ile aynı", "## v" + P.VERSION + " " in open(os.path.join(PK, "DEGISIKLIKLER.md"), encoding="utf-8").read())
    cek(r, "v38_ana.png")

    # 2) menü: kayıtlı imza yokken
    menuler = []
    gercek_popup = P.tk.Menu.tk_popup
    def sahte_popup(self, x, y, entry=""):
        ogeler = []
        for i in range(self.index("end") + 1):
            if self.type(i) == "command":
                ogeler.append(self.entrycget(i, "label"))
        menuler.append(ogeler)
    P.tk.Menu.tk_popup = sahte_popup
    u.kase_menu(); r.update()
    kontrol("Menü (imza yok): İmza çiz + Resim seç", menuler[-1][:2] == ["✍  İmza çiz…", "📂  Kaşe / imza resmi seç…"]
            and not any("Kayıtlı" in m for m in menuler[-1]), str(menuler[-1]))

    # 3) imza penceresi: gerçek pencere, sahte fare
    gercek_bekle = P.ImzaPenceresi.bekle
    PEN = {}
    def bekle_yakala(self):
        PEN["p"] = self
        w = self.w
        # bir imza çiz: iki çizgi + nokta
        import math
        self._basla(E(60, 150))
        for k in range(1, 80):
            self._surukle(E(60 + k * 5, int(150 - 50 * math.sin(k / 8.0))))
        self._basla(E(120, 175))
        for k in range(1, 50):
            self._surukle(E(120 + k * 6, 175 - k // 3))
        self._basla(E(470, 110)); self._surukle(E(470, 110))
        w.update()
        cek(w, "v38_imza_pencere.png")
        # boşken Tamam uyarısı
        kayit = self.cizgiler
        self.cizgiler = []
        self._tamam()
        PEN["uyari"] = self.uyari.cget("text")
        self.cizgiler = kayit
        self.renk_degisken.set("Lacivert"); self._renk_degisti()
        self._tamam()
        return self.sonuc
    P.ImzaPenceresi.bekle = bekle_yakala
    u.imza_ciz(); r.update()
    kontrol("Boş imzada uyarı", PEN.get("uyari") == "Önce imzanızı çizin.", PEN.get("uyari"))
    kontrol("İmza kaydedildi (imza.png)", os.path.exists(P.IMZA_DOSYASI), P.IMZA_DOSYASI)
    im = Image.open(P.IMZA_DOSYASI)
    kontrol("İmza RGBA ve köşe saydam", im.mode == "RGBA" and im.getpixel((0, 0))[3] == 0, f"{im.mode} {im.size}")
    renkli = [px for px in im.get_flattened_data() if px[3] > 200]
    kontrol("İmza lacivert", renkli and all(px[2] > px[0] for px in renkli[:200]), str(renkli[:1]))
    kontrol("Araç Kaşe/İmza'ya geçti, resim = kayıtlı imza", u.mod == "kase" and u.kase_resmi == P.IMZA_DOSYASI)
    kontrol("İpucunda 'kayıtlı imza'", "kayıtlı imza" in u.ipucu.cget("text"), u.ipucu.cget("text")[-60:])
    kontrol("Renk ayarı hatırlandı", P.ayar_oku("imza_renk") == "Lacivert")

    # 4) sayfaya bas
    once = len(u.nesneler.get(u.aktif, [])) if isinstance(u.nesneler, dict) else len(u.nesneler)
    u.kase_bas(pymupdf.Rect(360, 690, 540, 760)); r.update()
    nes = u.nesneler.get(u.aktif, []) if isinstance(u.nesneler, dict) else u.nesneler
    n = nes[-1]
    kontrol("İmza nesne olarak eklendi", len(nes) == once + 1 and n["tur"] == "resim" and n["ad"] == "kayıtlı imza",
            str(n.get("ad")))
    kontrol("İmzada 'Zemini sil' kapalı", n.get("saydam") is False)
    for _ in range(5):
        r.update()
    cek(r, "v38_sayfada.png")

    # 5) kaydet ve PDF'te resmi kontrol et
    KAYIT["ad"] = T + "/cikti/imzali.pdf"
    u.kaydet(); r.update()
    kontrol("Kaydedildi", os.path.exists(KAYIT["ad"]))
    if os.path.exists(KAYIT["ad"]):
        dd = pymupdf.open(KAYIT["ad"])
        resimler = dd[0].get_images(full=True)
        smask = [x for x in resimler if x[1]]
        kontrol("PDF'te imza resmi saydam maskeli", len(resimler) >= 1 and smask, str(resimler))
        dd[0].get_pixmap(dpi=80, clip=pymupdf.Rect(300, 640, 595, 800)).save(os.path.join(S, "v38_kayitli_pdf.png"))
        dd.close()

    # 6) kayıtlı imza varken yeni imza, Hayır → bu sefer
    boyut_once = os.path.getsize(P.IMZA_DOSYASI)
    P.ImzaPenceresi.bekle = lambda self: (self._basla(E(50, 50)), self._surukle(E(200, 120)), self._tamam(), self.sonuc)[-1]
    CEVAP["evet"] = False
    u.imza_ciz(); r.update()
    kontrol("Hayır: yeni imza 'bu sefer' dosyasına", u.kase_resmi == P.IMZA_GECICI and os.path.exists(P.IMZA_GECICI))
    kontrol("Hayır: kayıtlı imza değişmedi", os.path.getsize(P.IMZA_DOSYASI) == boyut_once)
    kontrol("İpucunda 'çizilen imza'", "çizilen imza" in u.ipucu.cget("text"))

    # 7) menü: kayıtlı imza + son kaşe yok (dosyadan seçilmedi)
    u.kase_menu(); r.update()
    kontrol("Menü: Kayıtlı imzam ve Sil var", "⭐  Kayıtlı imzam" in menuler[-1] and "🗑  Kayıtlı imzayı sil" in menuler[-1],
            str(menuler[-1]))
    u.mod_sec("gez"); u._kase_kullan(P.IMZA_DOSYASI); r.update()
    kontrol("Kayıtlı imzam seçilince araç Kaşe/İmza", u.mod == "kase" and u.kase_resmi == P.IMZA_DOSYASI)

    # 8) dosyadan kaşe seçimi: son kaşe hatırlanır, menüde görünür
    kase = Image.new("RGBA", (200, 200), (255, 255, 255, 255)); kase.save(T + "/kase.png")
    P.filedialog.askopenfilename = lambda **k: T + "/kase.png"
    u.mod_sec("gez"); u._kase_dosyadan(); r.update()
    kontrol("Dosyadan kaşe seçilince araç Kaşe/İmza", u.mod == "kase" and u.kase_resmi.endswith("kase.png"))
    u.kase_menu(); r.update()
    kontrol("Menü: Son kaşe görünür", any(m.startswith("◉  Son kaşe: kase.png") for m in menuler[-1]), str(menuler[-1]))
    P.ayar_yaz("kase_saydam", True)
    u.kase_bas(pymupdf.Rect(100, 600, 200, 700))
    nes = u.nesneler.get(u.aktif, []) if isinstance(u.nesneler, dict) else u.nesneler
    kontrol("Kaşe resminde 'Zemini sil' ayarı hâlâ geçerli", nes[-1].get("saydam") is True)

    # 9) kayıtlı imzayı sil
    CEVAP["evet"] = True
    u._kase_kullan(P.IMZA_DOSYASI)
    u.kayitli_imza_sil(); r.update()
    kontrol("Kayıtlı imza silindi, araç bırakıldı", not os.path.exists(P.IMZA_DOSYASI) and u.mod == "gez"
            and u.kase_resmi is None)
    u.kase_menu(); r.update()
    kontrol("Menü: silince Kayıtlı imzam yok", not any("Kayıtlı" in m for m in menuler[-1]), str(menuler[-1]))

    # 10) PDF yokken düğme eski gibi
    P.tk.Menu.tk_popup = gercek_popup
except Exception:
    kontrol("Test çöktü", False, traceback.format_exc().strip().splitlines()[-1])
    traceback.print_exc()

try:
    r.destroy()
except Exception:
    pass
kontrol("Hata kutusu çıkmadı", not hatalar, str(hatalar)[:300])
log_sonra = open(HATA_LOG, "rb").read() if os.path.exists(HATA_LOG) else None
yeni = (log_sonra or b"")[len(log_once or b""):]
kontrol("hata.log'a yeni kayıt düşmedi", not yeni, yeni.decode("utf-8", "replace")[:800])
if log_once is not None:
    open(HATA_LOG, "wb").write(log_once)
elif log_sonra is not None:
    os.remove(HATA_LOG)
gecen = sum(1 for _, k, _ in SONUC if k)
print(f"\n=== {gecen} / {len(SONUC)} geçti ===")
