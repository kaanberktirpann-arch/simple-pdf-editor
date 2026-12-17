"""Ek test: büyütme, ↻ çevirme, çift tık, not sürükleme, kırpma, dar pencere…
Kullanım: python tests/ek_test.py"""
import sys, os, shutil, glob, traceback, datetime, tempfile
PK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # proje klasörü
S = os.path.join(os.environ.get("PDF_TEST_KLASORU") or tempfile.gettempdir(), "pdf-editor-tests")
os.makedirs(S, exist_ok=True)
# Test penceresi ekranın dışında açılır (fare değince fazladan olay gelmesin). Ekran
# resimlerine bakmak için PDF_TEST_GORUNUR=1: pencere ekranda açılır (resimler siyah çıkmaz).
KONUM = "+20+20" if os.environ.get("PDF_TEST_GORUNUR") else "+-3000+20"
T = os.path.join(S, "ek")
shutil.rmtree(T, ignore_errors=True)
os.makedirs(T + "/ayar"); os.makedirs(T + "/cikti")
os.environ["LOCALAPPDATA"] = T + "/ayar"
os.makedirs(T + "/ayar/PDF Duzenleyici", exist_ok=True); open(T + "/ayar/PDF Duzenleyici/ayarlar.json", "w", encoding="utf-8").write('{"dil": "tr"}')
sys.path.insert(0, PK); sys.dont_write_bytecode = True
HATA_LOG = os.path.join(PK, "hata.log")
log_once = open(HATA_LOG, "rb").read() if os.path.exists(HATA_LOG) else None

import pymupdf
from PIL import Image, ImageDraw, ImageFont
import pdf_duzenleyici as P
sys.argv = [sys.argv[0]]

SONUC = []
def kontrol(ad, kosul, ayrinti=""):
    SONUC.append((ad, bool(kosul), ayrinti))
    print(("GECTI " if kosul else "KALDI ") + ad + (f"  [{ayrinti}]" if ayrinti else ""), flush=True)

def adim(ad):
    def sar(f):
        try:
            f()
        except Exception:
            kontrol(ad + " (çöktü)", False, traceback.format_exc(limit=4).strip().splitlines()[-1])
            traceback.print_exc()
        return f
    return sar

# ---------------------------------------------------------------- test dosyaları
ARIAL = "C:/Windows/Fonts/arial.ttf"
logo = Image.new("RGB", (240, 90), (30, 80, 160)); ImageDraw.Draw(logo).text((20, 30), "LOGO", fill="white")
logo.save(T + "/logo.png")
kase = Image.new("RGBA", (400, 400), (255, 255, 255, 0))
dk = ImageDraw.Draw(kase); dk.ellipse((40, 40, 360, 360), outline=(200, 0, 0, 255), width=14)
dk.text((150, 185), "KASE", fill=(200, 0, 0, 255), font=ImageFont.truetype(ARIAL, 40))
kase.save(T + "/kase.png")

d = pymupdf.open()
for i in range(3):
    p = d.new_page()
    p.insert_font(fontname="ar", fontfile=ARIAL)
    def y(t, x, yy, s=12): p.insert_text((x, yy), t, fontname="ar", fontsize=s)
    y(f"TEKLİF MEKTUBU - SAYFA {i + 1}", 72, 80, 16)
    y("Firma: Şişli Çağdaş Ürün Öğe Işık", 72, 120)
    y("Birim Fiyat: 1.250,00", 72, 150)
    y("Bu satır silinecek", 72, 180)
    y("Taşınacak yazı", 72, 210)
    y("Kablo kesiti 16 mm2 KABLO", 72, 240)
    y("Uzun paragraf: ığüşöç İĞÜŞÖÇ 0123456789", 72, 270)
    if i == 0:
        p.insert_image(pymupdf.Rect(350, 300, 470, 345), filename=T + "/logo.png")
d[1].set_rotation(90)
d.save(T + "/metin.pdf"); d.close()

src = pymupdf.open(T + "/metin.pdf")
tar = pymupdf.open()
for i in range(2):
    pix = src[0].get_pixmap(dpi=150)
    pg = tar.new_page(width=src[0].rect.width, height=src[0].rect.height)
    pg.insert_image(pg.rect, pixmap=pix)
tar.save(T + "/taranmis.pdf"); tar.close(); src.close()

# İsteğe bağlı: kendi PDF'lerinizle denemek için PDF_TEST_BELGELERI=<klasör> (kopyaları kullanılır)
gercek = {}
_belgeler = os.environ.get("PDF_TEST_BELGELERI")
if _belgeler and os.path.isdir(_belgeler):
    for k in sorted(glob.glob(os.path.join(_belgeler, "*.pdf")))[:5]:
        ad = os.path.basename(k)
        shutil.copy(k, T + "/" + ad); gercek[ad] = T + "/" + ad
orijinaller = {os.path.normpath(f): open(f, "rb").read() for f in glob.glob(T + "/*.pdf")}
def orj(y): return open(y, "rb").read() == orijinaller[os.path.normpath(y)]

# ---------------------------------------------------------------- pencere yamaları
YAZI = []          # sıradaki YaziPenceresi cevapları
NOT = []
hatalar = []
P.hata_kutusu = lambda *a, **k: hatalar.append(a[1:])
P.YaziPenceresi.__init__ = lambda self, *a, **k: setattr(self, "k", k) or None
P.YaziPenceresi.bekle = lambda self: YAZI.pop(0) if YAZI else None
P.NotPenceresi.__init__ = lambda self, *a, **k: None
P.NotPenceresi.bekle = lambda self: NOT.pop(0) if NOT else None
CEVAP = {"evet": True, "ync": True}
P.messagebox.askyesno = lambda *a, **k: CEVAP["evet"]
P.messagebox.askyesnocancel = lambda *a, **k: CEVAP["ync"]
P.messagebox.showwarning = lambda *a, **k: hatalar.append(("uyarı",) + a)
P.messagebox.showinfo = lambda *a, **k: None
KAYDET = {"ad": None, "tur": "PDF dosyası"}
gercek_kaydet = P.filedialog.asksaveasfilename
def sahte_kaydet(**k):
    if "typevariable" in k:
        k["typevariable"].set(P._t(KAYDET["tur"]))
    return KAYDET["ad"] or ""
P.filedialog.asksaveasfilename = sahte_kaydet
P.filedialog.askopenfilename = lambda **k: T + "/kase.png"
P.filedialog.askdirectory = lambda **k: T + "/cikti"

def yazi(m, boyut=12, renk=(0, 0, 0), kalin=False, saga=False):
    return {"metin": m, "boyut": boyut, "renk": renk, "kalin": kalin, "saga": saga}

u = P.Uygulama()
r = u.root
r.geometry("1400x950" + KONUM)
r.update()

class E:
    def __init__(s, x, y, state=0):
        s.x, s.y, s.state, s.x_root, s.y_root = x, y, state, x, y

def ekran(nokta):
    cx, cy = u.sayfadan_ekrana(pymupdf.Rect(nokta.x, nokta.y, nokta.x, nokta.y))[:2]
    return round(cx - u.tuval.canvasx(0)), round(cy - u.tuval.canvasy(0))

def fare(a, b=None, adim_sayi=6):
    """a'dan b'ye sürükle (b yoksa tıkla). a, b: görünen sayfa noktası."""
    x0, y0 = ekran(a)
    u._bas(E(x0, y0)); r.update()
    if b is not None:
        x1, y1 = ekran(b)
        for k in range(1, adim_sayi + 1):
            u._surukle_hareket(E(x0 + (x1 - x0) * k // adim_sayi, y0 + (y1 - y0) * k // adim_sayi))
            r.update()
        u._birak(E(x1, y1))
    else:
        u._birak(E(x0, y0))
    r.update()

def nokta_bul(metin, sayfa=None):
    """Görünen koordinatta, yazının ortası."""
    p = u.doc[u.aktif if sayfa is None else sayfa]
    k = p.search_for(metin)
    assert k, f"'{metin}' sayfada yok"
    c = (k[0].tl + k[0].br) / 2
    return c * p.rotation_matrix

def ac(yol):
    u.ac(yol, sormadan=True); r.update()

def kaydet(ad, tur="PDF dosyası"):
    KAYDET.update(ad=T + "/cikti/" + ad, tur=tur)
    u.kaydet(); r.update()
    return T + "/cikti/" + ad

def metni(yol, i=None):
    d = pymupdf.open(yol)
    t = "".join(p.get_text() for p in d) if i is None else d[i].get_text()
    d.close(); return t

def goruntu(yol, ad, sayfalar=None, dpi=70):
    d = pymupdf.open(yol)
    for i in (sayfalar if sayfalar is not None else range(len(d))):
        d[i].get_pixmap(dpi=dpi).save(f"{T}/cikti/_{ad}_s{i + 1}.png")
    d.close()


# ================================================================ EK TESTLER
def ekran_nokta(cx, cy):
    return round(cx - u.tuval.canvasx(0)), round(cy - u.tuval.canvasy(0))

def fare_tuval(c0, c1, adim_sayi=8, state=0):
    """Tuval koordinatıyla sürükle."""
    x0, y0 = ekran_nokta(*c0); x1, y1 = ekran_nokta(*c1)
    u._bas(E(x0, y0, state)); r.update()
    for k in range(1, adim_sayi + 1):
        u._surukle_hareket(E(x0 + (x1 - x0) * k // adim_sayi, y0 + (y1 - y0) * k // adim_sayi, state)); r.update()
    u._birak(E(x1, y1, state)); r.update()

def notlar():
    p = u.doc[0]
    return [(a.rect, a.info["content"]) for a in p.annots() if a.type[1] == "Text"]

def nesneyi_sec(n):
    k = P.nesne_kutusu(n) * u.doc[n["sayfa"]].rotation_matrix
    fare(pymupdf.Point((k.x0 + k.x1) / 2, (k.y0 + k.y1) / 2))
    return u.secili_nesne == n["id"]

ac(T + "/metin.pdf")
u.mod_sec("kase"); fare(pymupdf.Point(300, 450), pymupdf.Point(400, 550))
kase_n = u.nesneler[-1]
u.mod_sec("ekle"); YAZI.append(yazi("Büyütülecek yazı", 12)); fare(pymupdf.Point(72, 620))
yazi_n = u.nesneler[-1]
u.mod_sec("tik"); fare(pymupdf.Point(480, 650))
tik_n = u.nesneler[-1]
u.mod_sec("gez"); r.update()

@adim("Köşeden büyütme")
def _():
    kontrol("Kaşe tıklayınca seçildi", nesneyi_sec(kase_n))
    g0 = P.nesne_kutusu(kase_n)
    h = u._tutamac(kase_n)
    fare_tuval(h, (h[0] + 60, h[1] + 60))
    g1 = P.nesne_kutusu(u._nesne(kase_n["id"]))
    kontrol("Kaşe köşeden büyüdü, oran korundu, sol üst yerinde",
            g1.width > g0.width * 1.2 and abs(g1.width / g1.height - g0.width / g0.height) < 0.02
            and abs(g1.x0 - g0.x0) < 1 and abs(g1.y0 - g0.y0) < 1,
            f"{g0.width:.0f}x{g0.height:.0f} → {g1.width:.0f}x{g1.height:.0f}")
    h = u._tutamac(u._nesne(kase_n["id"]))
    fare_tuval(h, (h[0] - 120, h[1] - 120))
    g2 = P.nesne_kutusu(u._nesne(kase_n["id"]))
    kontrol("Kaşe köşeden küçüldü", g2.width < g1.width, f"→ {g2.width:.0f}")
    for ad, n in (("Yazı", yazi_n), ("Tik", tik_n)):
        nesneyi_sec(n)
        b0 = u._nesne(n["id"])["boyut"]
        h = u._tutamac(u._nesne(n["id"]))
        fare_tuval(h, (h[0] + 50, h[1] + 20))
        b1 = u._nesne(n["id"])["boyut"]
        kontrol(f"{ad} köşeden büyüdü (punto)", b1 > b0, f"{b0} → {b1} pt")
    u.geri_al(); r.update()
    kontrol("Büyütme tek Geri Al ile geri alındı", u._nesne(tik_n["id"])["boyut"] == b0)

@adim("Çevirme tutamacı")
def _():
    n = u._nesne(kase_n["id"])
    nesneyi_sec(n)
    tut, orta = u._cevirme_tutamaci(n)
    g = P.nesne_kutusu(n) * u.doc[0].rotation_matrix
    mx, my = u._ekrana(pymupdf.Point((g.x0 + g.x1) / 2, (g.y0 + g.y1) / 2))
    fare_tuval(tut, (mx + 150, my))          # merkezin sağına: 90°
    d1 = u._nesne(kase_n["id"]).get("donme", 0)
    kontrol("↻ tutamaçla 90° çevrildi", round(d1) == 90, f"{d1}")
    n = u._nesne(kase_n["id"])
    tut, _ = u._cevirme_tutamaci(n)
    fare_tuval(tut, (mx + 100, my - 100))    # sağ üst: ~45°
    d2 = u._nesne(kase_n["id"]).get("donme", 0)
    kontrol("↻ serbest açı (yaklaşık 45°)", 30 < d2 < 60, f"{d2:.1f}")
    h = u._tutamac(u._nesne(kase_n["id"]))
    g0 = P.nesne_kutusu(u._nesne(kase_n["id"]))
    fare_tuval(h, (h[0] + 40, h[1] + 40))
    kontrol("Dönmüş kaşe de köşeden büyüdü", P.nesne_kutusu(u._nesne(kase_n["id"])).width > g0.width)

@adim("Çift tıkla düzelt")
def _():
    n = u._nesne(yazi_n["id"])
    k = P.nesne_kutusu(n)
    YAZI.append(yazi("Düzeltilmiş yazı ĞÜŞ", 14, (0.8, 0.1, 0.1), kalin=True))
    u._cift_tik(E(*ekran(pymupdf.Point((k.x0 + k.x1) / 2, (k.y0 + k.y1) / 2)))); r.update()
    n = u._nesne(yazi_n["id"])
    kontrol("Çift tık: metin, punto, renk, kalınlık değişti",
            n["metin"] == "Düzeltilmiş yazı ĞÜŞ" and n["boyut"] == 14 and n.get("kalin"), f"{n['metin']}, {n['boyut']}")
    k = P.nesne_kutusu(u._nesne(tik_n["id"]))
    YAZI.append(yazi("", 12))
    u._cift_tik(E(*ekran(pymupdf.Point((k.x0 + k.x1) / 2, (k.y0 + k.y1) / 2)))); r.update()
    kontrol("Çift tık: boş bırakınca parça kaldırıldı", u._nesne(tik_n["id"]) is None)
    once = len(u.nesneler)
    u.mod_sec("kalem")
    u._cift_tik(E(*ekran(pymupdf.Point((k.x0 + k.x1) / 2, (k.y0 + k.y1) / 2)))); r.update()
    kontrol("Kalem modunda çift tık pencere açmıyor", len(u.nesneler) == once and not YAZI)
    u.mod_sec("gez")

@adim("Not sürükle")
def _():
    NOT.append("Sürüklenecek not")
    u.not_ekle_sor(pymupdf.Point(200, 720)); r.update()
    r0 = notlar()[0][0]
    c = (r0.tl + r0.br) / 2
    fare(c, c + (150, -100))
    r1, icerik = notlar()[0]
    kontrol("Not sürükleyerek taşındı", abs(r1.x0 - r0.x0 - 150) < 3 and abs(r1.y0 - r0.y0 + 100) < 3,
            f"{r0.x0:.0f},{r0.y0:.0f} → {r1.x0:.0f},{r1.y0:.0f}")
    kontrol("Taşınan notun yazısı duruyor", icerik == "Sürüklenecek not")
    fare((r1.tl + r1.br) / 2)
    kontrol("Nota sadece tıklamak taşımıyor", notlar()[0][0] == r1)

@adim("Elle kırpma")
def _():
    n = u._nesne(kase_n["id"])
    n["donme"] = 0; u._degisti(sadece_sayfa=True); r.update()
    nesneyi_sec(n)
    u.kirp_baslat(); r.update()
    kontrol("Kırpma açıldı", u._kirpma is not None)
    k = u._kirp_noktalari()
    sol = k["sol"]; ust = k["ust"]
    gen = k["sag"][0] - sol[0]
    fare_tuval(sol, (sol[0] + gen * 0.3, sol[1]))
    k = u._kirp_noktalari()
    fare_tuval(k["ust"], (k["ust"][0], k["ust"][1] + gen * 0.2))
    kv = list(u._kirpma["kv"])
    kontrol("Kenar tutamaçlarıyla çerçeve daraldı", kv[0] > 0.25 and kv[1] > 0.15, str([round(v, 2) for v in kv]))
    u.kirp_vazgec(); r.update()
    kontrol("Kırpmada Vazgeç: değişmedi", u._nesne(kase_n["id"]).get("kirp") in (None, [0, 0, 1, 1], (0, 0, 1, 1)),
            str(u._nesne(kase_n["id"]).get("kirp")))
    u.kirp_baslat(); r.update()
    k = u._kirp_noktalari()
    fare_tuval(k["sag_alt"], (k["sag_alt"][0] - gen * 0.3, k["sag_alt"][1] - gen * 0.3))
    k = u._kirp_noktalari()
    orta = ((k["sol_ust"][0] + k["sag_alt"][0]) / 2, (k["sol_ust"][1] + k["sag_alt"][1]) / 2)
    fare_tuval(orta, (orta[0] + 20, orta[1] + 20))
    kv = list(u._kirpma["kv"])
    u.kirp_uygula(); r.update()
    kp = u._nesne(kase_n["id"]).get("kirp")
    kontrol("Köşeden kırp + kaydır + Tamam uygulandı", u._kirpma is None and kp is not None and kv[0] > 0.05,
            f"{[round(v, 2) for v in kv]} → {kp}")
    u.geri_al(); r.update()
    kontrol("Kırpma Geri Al ile geri alındı", u._nesne(kase_n["id"]).get("kirp") in (None, [0, 0, 1, 1], (0, 0, 1, 1)))
    u.ileri_al(); r.update()

@adim("Sürükle-bırak")
def _():
    class B:
        def __init__(s, d): s.data, s.action = d, "copy"
    n0 = len(u.doc)
    CEVAP["ync"] = True
    u._birakildi(B("{" + T + "/taranmis.pdf}")); r.update()
    kontrol("PDF bırakılınca Evet: sona eklendi", len(u.doc) == n0 + 2)
    bilgi = []
    eski = P.messagebox.showinfo
    P.messagebox.showinfo = lambda *a, **k: bilgi.append(a)
    open(T + "/not.txt", "w").write("x")
    u._birakildi(B("{" + T + "/not.txt}")); r.update()
    P.messagebox.showinfo = eski
    kontrol("PDF/resim olmayan dosya bırakılınca uyarı, belge değişmedi", bilgi and len(u.doc) == n0 + 2, str(bilgi))
    CEVAP["ync"] = None
    u._birakildi(B("{" + T + "/taranmis.pdf}")); r.update()
    kontrol("Bırakmada Vazgeç: bir şey olmadı", len(u.doc) == n0 + 2)
    CEVAP["ync"] = False; CEVAP["evet"] = True
    u._birakildi(B(T.replace("\\", "/") + "/taranmis.pdf")); r.update()
    kontrol("Bırakmada Hayır: yerine açıldı (2 sayfa)", len(u.doc) == 2 and u.dosya.endswith("taranmis.pdf"))
    CEVAP["ync"] = True
    ac(T + "/metin.pdf")
    u._birakildi(B(f"{{{T}/taranmis.pdf}} {{{T}/metin.pdf}}")); r.update()
    kontrol("İki PDF birden bırakıldı: ikisi de eklendi", len(u.doc) == 3 + 2 + 3)

@adim("Fare tekerleği")
def _():
    ac(T + "/metin.pdf")
    r.attributes("-topmost", True); r.lift(); r.update()
    tx, ty = u.tuval.winfo_rootx() + 300, u.tuval.winfo_rooty() + 200
    class W:
        def __init__(s, d, st=0): s.delta, s.state, s.x_root, s.y_root, s.x, s.y = d, st, tx, ty, 300, 200
    kontrol("Tekerlek testi için fare noktası tuvalde", r.winfo_containing(tx, ty) is u.tuval)
    z0 = u.zoom
    u._tekerlek(W(120, 0x4)); r.update()
    kontrol("Ctrl+tekerlek yakınlaştırdı", u.zoom > z0, f"{z0:.2f} → {u.zoom:.2f}")
    u.yakinlas(2); r.update()
    adim_ = 0
    while u.aktif == 0 and adim_ < 80:
        u._tekerlek(W(-120)); r.update(); adim_ += 1
    kontrol("Aşağı kaydırınca sayfa sonunda bir tur bekleyip 2. sayfaya geçti", u.aktif == 1, f"{adim_} tık")
    kontrol("2. sayfaya geçince en üstten başladı", u.tuval.yview()[0] <= 0.001)
    u._tekerlek(W(120)); r.update()
    kontrol("Başta yukarı ilk tık sayfa değiştirmedi (bekleme)", u.aktif == 1)
    u._tekerlek(W(120)); r.update()
    kontrol("İkinci tık önceki sayfaya döndü, en altta", u.aktif == 0 and u.tuval.yview()[1] >= 0.999)
    u.sayfaya_git(2); r.update()
    for _ in range(60):
        u._tekerlek(W(-120)); r.update()
    kontrol("Son sayfada başa zıplamadı", u.aktif == 2)
    u.sigdir_ac(); r.update()
    r.attributes("-topmost", False)

@adim("Yakınlaştırma düğmeleri")
def _():
    u.sigdir_ac(); r.update(); z = u.zoom
    u.yakinlas(1.2); r.update()
    kontrol("+ yakınlaştırdı, yüzde yazısı değişti", u.zoom > z and "%" in u.zoom_etiket.cget("text"), u.zoom_etiket.cget("text"))
    for _ in range(40): u.yakinlas(1 / 1.2)
    r.update()
    kontrol("Çok uzaklaştırınca alt sınırda durdu", u.zoom > 0, f"{u.zoom:.2f}")
    u.sigdir_ac(); r.update()
    kontrol("Sığdır eski boyuta döndü", abs(u.zoom - z) < 0.01)

@adim("Dar pencere")
def _():
    def pencere(gen):
        r.geometry(f"{gen}x900" + KONUM); r.update(); r.after(250); r.update()
        import time; time.sleep(0.3); r.update()
    def kaydet_gorunur():
        b = u.dugme_kaydet
        return b.winfo_ismapped() and b.winfo_rootx() + b.winfo_width() <= r.winfo_rootx() + r.winfo_width() + 2 and b.winfo_width() > 20
    for gen, beklenen in ((1800, 0), (u._seviye_gen[1] + 5, 1), (700, 2), (1800, 0)):
        pencere(gen)
        if r.winfo_width() < gen - 10:        # ekran dar (ör. GitHub'ın 1024 piksellik makinesi)
            print(f"ATLANDI {gen} piksel: ekran bu kadar geniş değil ({r.winfo_screenwidth()} piksel)",
                  flush=True)
            continue
        kontrol(f"{gen} piksel: araç çubuğu seviye {beklenen}, Kaydet görünüyor",
                u._seviye == beklenen and kaydet_gorunur(),
                f"seviye {u._seviye}, Kaydet yazısı '{u.dugme_kaydet.cget('text')}'")
    u.yakinlas(1.5); r.update()
    pencere(900)
    cw = u.tuval.winfo_width(); sg = u.doc[0].rect.width * u.zoom
    x0 = u._ofset[0]
    kontrol("Yakınken pencere daralınca sayfa sağa kaymadı",
            (x0 >= 0 and abs((cw - sg) / 2 - x0) < 25) if sg < cw else x0 <= u._pay() + 2,
            f"tuval {cw}, sayfa {sg:.0f}, sol {x0:.0f}")
    pencere(1400)
    u.sigdir_ac(); r.update()
    pencere(700); r.update()
    u.ara_ac(); r.update()
    kontrol("Dar pencerede Ara açılıyor", u._ara is not None and u._ara.p.winfo_exists())
    u._ara.kapat()
    r.geometry("1400x950" + KONUM); r.update()

@adim("Ek testleri kaydet")
def _():
    ac(T + "/metin.pdf")
    u.mod_sec("kase"); fare(pymupdf.Point(300, 450), pymupdf.Point(400, 550))
    n = u.nesneler[-1]; u.mod_sec("gez"); nesneyi_sec(n)
    h = u._tutamac(n); fare_tuval(h, (h[0] + 60, h[1] + 60))
    tut, _ = u._cevirme_tutamaci(u._nesne(n["id"]))
    g = P.nesne_kutusu(u._nesne(n["id"]))
    mx, my = u._ekrana(pymupdf.Point((g.x0 + g.x1) / 2, (g.y0 + g.y1) / 2))
    fare_tuval(tut, (mx + 100, my - 100))
    u.mod_sec("ekle"); YAZI.append(yazi("Büyük yazı", 12)); fare(pymupdf.Point(72, 650))
    m = u.nesneler[-1]; u.mod_sec("gez"); nesneyi_sec(m)
    h = u._tutamac(m); fare_tuval(h, (h[0] + 120, h[1] + 40))
    NOT.append("not"); u.not_ekle_sor(pymupdf.Point(200, 720))
    rn = notlar()[0][0]
    fare((rn.tl + rn.br) / 2, (rn.tl + rn.br) / 2 + (200, 0))
    y = kaydet("ek_test.pdf")
    goruntu(y, "ek_test", [0], dpi=90)
    kontrol("Ek test PDF'i kaydedildi", os.path.exists(y) and "Büyük yazı" in metni(y, 0))

CEVAP["evet"] = False
r.destroy()
kontrol("Hata kutusu çıkmadı", not hatalar, str(hatalar)[:300])
log_sonra = open(HATA_LOG, "rb").read() if os.path.exists(HATA_LOG) else None
yeni_log = (log_sonra or b"")[len(log_once or b""):]
kontrol("hata.log'a yeni kayıt düşmedi", not yeni_log, yeni_log.decode("utf-8", "replace")[:1500])
if log_once is not None:
    open(HATA_LOG, "wb").write(log_once)
elif log_sonra is not None:
    os.remove(HATA_LOG)
gecen = sum(1 for _, k, _ in SONUC if k)
print(f"\n=== {gecen} / {len(SONUC)} geçti ===")
for ad, k, a in SONUC:
    if not k:
        print("KALAN:", ad, a)
