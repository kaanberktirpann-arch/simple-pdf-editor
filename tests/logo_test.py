"""Logo testi: logo dosyası yokken ve varken açılış.
Kullanım: python tests/logo_test.py [logolu]"""
import sys, os, shutil, ctypes, json, tempfile
from ctypes import wintypes as wt
PK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # proje klasörü
S = os.path.join(os.environ.get("PDF_TEST_KLASORU") or tempfile.gettempdir(), "pdf-editor-tests")
os.makedirs(S, exist_ok=True)
# Test penceresi ekranın dışında açılır (fare değince fazladan olay gelmesin). Ekran
# resimlerine bakmak için PDF_TEST_GORUNUR=1: pencere ekranda açılır (resimler siyah çıkmaz).
KONUM = "+20+20" if os.environ.get("PDF_TEST_GORUNUR") else "+-3000+20"
T = os.path.join(S, "lt")
shutil.rmtree(T, ignore_errors=True)
os.makedirs(T + "/ayar/PDF Duzenleyici")
json.dump({"dil": "tr"}, open(T + "/ayar/PDF Duzenleyici/ayarlar.json", "w"))
os.environ["LOCALAPPDATA"] = T + "/ayar"
K = os.path.join(T, "prog"); os.makedirs(K)
for f in ("pdf_duzenleyici.py", "dil_en.py", "ikon.ico"):
    shutil.copy(os.path.join(PK, f), K)
LOGOLU = len(sys.argv) > 3
if LOGOLU:
    from PIL import Image as _I        # sadece 1x deneme logosu: 2x yoksa da göstermeli
    _I.new("RGB", (180, 60), (40, 150, 140)).save(os.path.join(K, "logo.png"))
sys.path.insert(0, K); sys.dont_write_bytecode = True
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




hatalar = []
P.hata_kutusu = lambda *a, **k: hatalar.append(a[1:])
kontrol("Program kopyadan yüklendi", os.path.dirname(P.__file__) == K, P.__file__)
kontrol("Sürüm DEGISIKLIKLER.md ile aynı", "## v" + P.VERSION + " " in open(os.path.join(PK, "DEGISIKLIKLER.md"), encoding="utf-8").read())
u = P.Uygulama([])
r = u.root
r.geometry("1300x700" + KONUM)
for _ in range(20):
    r.update()
if LOGOLU:
    kontrol("Logo var: gösterildi", u.logo is not None)
    cek(r, "v40_logolu.png")
else:
    kontrol("Logo yok: hata vermeden açıldı", u.logo is None)
    kontrol("Dil düğmesi yerinde", u.dil_dugme.winfo_ismapped())
    import time; time.sleep(0.5); [r.update() for _ in range(20)]
    print("OGELER", len(u.tuval.find_all()) if hasattr(u, "tuval") else [a for a in vars(u) if "canvas" in a.lower() or "tuval" in a.lower()], flush=True)
    cek(r, "v40_logosuz.png")
kontrol("Hata kutusu çıkmadı", not hatalar, str(hatalar))
r.destroy()
print("=== %d / %d geçti ===" % (sum(1 for x in SONUC if x[1]), len(SONUC)))
