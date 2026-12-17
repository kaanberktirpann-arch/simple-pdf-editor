"""Genel test: programın neredeyse bütün işlevleri, örnek PDF'lerle.
Kullanım: python tests/genel_test.py [tr|en]   (varsayılan tr)"""
import sys, os, shutil, glob, traceback, datetime, tempfile
PK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # proje klasörü
S = os.path.join(os.environ.get("PDF_TEST_KLASORU") or tempfile.gettempdir(), "pdf-editor-tests")
os.makedirs(S, exist_ok=True)
# Test penceresi ekranın dışında açılır (fare değince fazladan olay gelmesin). Ekran
# resimlerine bakmak için PDF_TEST_GORUNUR=1: pencere ekranda açılır (resimler siyah çıkmaz).
KONUM = "+20+20" if os.environ.get("PDF_TEST_GORUNUR") else "+-3000+20"
DIL = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1] in ("tr", "en") else "tr"
T = os.path.join(S, "genel_" + DIL)
shutil.rmtree(T, ignore_errors=True)
os.makedirs(T + "/ayar"); os.makedirs(T + "/cikti")
os.environ["LOCALAPPDATA"] = T + "/ayar"
os.makedirs(T + "/ayar/PDF Duzenleyici", exist_ok=True); open(T + "/ayar/PDF Duzenleyici/ayarlar.json", "w", encoding="utf-8").write('{"dil": "%s"}' % DIL)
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

# ================================================================ 1. yazılı PDF
ac(T + "/metin.pdf")
kontrol("Açılış: 3 sayfa", u.doc is not None and len(u.doc) == 3)
kontrol("Açılışta değişiklik yok", not u.degisti)

@adim("Yazıyı Değiştir")
def _():
    u.mod_sec("degistir"); r.update()
    YAZI.append(yazi("2.500,00", saga=True))
    fare(nokta_bul("1.250,00"))
    kontrol("Yazıyı Değiştir: nesne eklendi", any(n.get("metin") == "2.500,00" for n in u.nesneler))
    kontrol("Yazıyı Değiştir: değişiklik var", u.degisti)

@adim("Yazıyı Değiştir Türkçe")
def _():
    YAZI.append(yazi("Firma: İĞDIR Şükrü Öztürk Çağ"))
    fare(nokta_bul("Firma:"))

@adim("Yazı Ekle")
def _():
    u.mod_sec("ekle")
    YAZI.append(yazi("Eklenen satır ğüşİÖç\nİkinci satır", 11, (0.05, 0.15, 0.55)))
    fare(pymupdf.Point(72, 420))
    kontrol("Yazı Ekle: çok satırlı nesne", any("Eklenen satır" in n.get("metin", "") for n in u.nesneler))

@adim("Kaşe")
def _():
    u.mod_sec("kase"); r.update()
    once = len(u.nesneler)
    fare(pymupdf.Point(380, 500), pymupdf.Point(500, 620))
    kontrol("Kaşe: sürükleyip kutuyla basıldı", len(u.nesneler) == once + 1 and u.nesneler[-1]["tur"] == "resim")
    fare(pymupdf.Point(150, 560))
    kontrol("Kaşe: tıklayınca normal boyut", len(u.nesneler) == once + 2)

@adim("Kaşe kırp / çevir / sil")
def _():
    n = u.nesneler[-1]
    u.secili_nesne = n["id"]
    u.kenarlari_kirp(); r.update()
    kontrol("Otomatik kırp", u._nesne(n["id"]).get("kirp") is not None)
    u.nesne_cevir(90); r.update()
    kontrol("Kaşeyi 90° çevir", u._nesne(n["id"]).get("donme", 0) == 90)
    u.secili_nesne = n["id"]
    u.nesne_sil(); r.update()
    kontrol("Delete ile kaşe silindi", u._nesne(n["id"]) is None)

@adim("Nesne taşı + ok tuşu")
def _():
    u.mod_sec("gez")
    n = next(n for n in u.nesneler if "Eklenen satır" in n.get("metin", ""))
    kutu = P.nesne_kutusu(n)
    once = (kutu.x0, kutu.y0)
    a = pymupdf.Point(kutu.x0 + 10, (kutu.y0 + kutu.y1) / 2)
    fare(a, a + (40, 30))
    k2 = P.nesne_kutusu(u._nesne(n["id"]))
    kontrol("Eklenen yazı fareyle taşındı", abs(k2.x0 - once[0] - 40) < 2 and abs(k2.y0 - once[1] - 30) < 2,
            f"{once} → {(round(k2.x0), round(k2.y0))}")
    u.secili_nesne = n["id"]; u._ok_tusu(1, 0, False); r.update()
    kontrol("Ok tuşuyla kaydı", P.nesne_kutusu(u._nesne(n["id"])).x0 > k2.x0)

@adim("Alanı Sil")
def _():
    u.mod_sec("sil"); r.update()
    fare(nokta_bul("Bu satır silinecek"))
    kontrol("Alanı Sil: yazı gitti", "silinecek" not in u.doc[0].get_text())

@adim("Tik / Çarpı / Tarih")
def _():
    once = len(u.nesneler)
    for m, nk in (("tik", (480, 120)), ("carpi", (480, 150)), ("tarih", (400, 80))):
        u.mod_sec(m); fare(pymupdf.Point(*nk))
    bugun = P.bugun_yazisi()
    kontrol("Tik, çarpı, tarih eklendi", len(u.nesneler) == once + 3 and any(n.get("metin") == bugun for n in u.nesneler))

@adim("Kalem / Fosforlu / Şekiller / Silgi")
def _():
    say = lambda: len(list(u.doc[0].annots()))
    once = say()
    u.mod_sec("kalem"); fare(pymupdf.Point(80, 650), pymupdf.Point(250, 700))
    u.mod_sec("fosfor"); fare(nokta_bul("Uzun paragraf") - (40, 0), nokta_bul("Uzun paragraf") + (120, 0))
    u.mod_sec("dikdortgen"); fare(pymupdf.Point(300, 650), pymupdf.Point(380, 700))
    u.mod_sec("daire"); fare(pymupdf.Point(400, 650), pymupdf.Point(480, 700))
    u.mod_sec("ok"); fare(pymupdf.Point(80, 740), pymupdf.Point(250, 760))
    kontrol("5 çizim/şekil eklendi", say() == once + 5, f"{once} → {say()}")
    u.mod_sec("silgi"); fare(pymupdf.Point(300, 675))     # dikdörtgenin sol kenarı
    kontrol("Silgi dikdörtgeni sildi", say() == once + 4, f"→ {say()}")

@adim("Taşı (PDF yazısı ve resmi)")
def _():
    u.mod_sec("tasi"); r.update()
    a = nokta_bul("Taşınacak")
    fare(a, a + (200, 0))
    kontrol("Taşı: yazı yeni yerde nesne", any("Taşınacak" in n.get("metin", "") for n in u.nesneler))
    kontrol("Taşı: eski yerde yazı yok", "Taşınacak" not in u.doc[0].get_text())
    resim_once = len(u.doc[0].get_images())
    fare(pymupdf.Point(410, 322), pymupdf.Point(410, 380))
    kontrol("Taşı: logo resmi nesneye döndü", any(n["tur"] == "resim" for n in u.nesneler)
            and len(P.sayfa_resimleri(u.doc[0])) < max(resim_once, 1), f"sayfa resmi {resim_once}")

@adim("Yapışkan not")
def _():
    NOT.append("Bu bir test notu: ğüşİ")
    u.not_ekle_sor(pymupdf.Point(520, 100)); r.update()
    notlar = [a for a in u.doc[0].annots() if a.type[1] == "Text"]
    kontrol("Not eklendi", len(notlar) == 1 and "test notu" in notlar[0].info["content"])

@adim("Ara / Değiştir")
def _():
    u.ara_ac(); r.update()
    u._ara.aranan.insert(0, "kablo"); u._ara.yeni.insert(0, "KABLOX")
    u.ara_git(1); r.update()
    bulunan = len(u._bulunan["liste"]) if u._bulunan else 0
    kontrol("Ara: 'kablo' büyük/küçük harf fark etmeden bulundu (3 sayfa x 2)", bulunan == 6, f"{bulunan}")
    u.arama_degistir_hepsi(); r.update()
    u._ara.aranan.delete(0, "end"); u._ara.aranan.insert(0, "ışık")
    u.ara_git(1); r.update()
    kontrol("Ara: Türkçe 'ışık' → 'Işık' bulundu", u._bulunan and len(u._bulunan["liste"]) >= 2,
            str(len(u._bulunan["liste"]) if u._bulunan else 0))
    u._ara.kapat(); r.update()

@adim("Geri Al / İleri Al")
def _():
    n_once = len(u.nesneler)
    u.geri_al(); r.update()
    n_geri = len(u.nesneler)
    u.ileri_al(); r.update()
    kontrol("Geri Al tümünü değiştir'i geri aldı, İleri Al yeniden yaptı",
            n_geri < n_once and len(u.nesneler) == n_once, f"{n_once}/{n_geri}/{len(u.nesneler)}")

@adim("Sayfa işleri")
def _():
    u.bos_sayfa_ekle(0); r.update()
    kontrol("Boş sayfa eklendi (4 sayfa)", len(u.doc) == 4 and not u.doc[1].get_text().strip())
    u.secili = {1}; u.aktif = 1; u.sil(); r.update()
    kontrol("Boş sayfa silindi (3 sayfa)", len(u.doc) == 3)
    u.secili = {2}; u.aktif = 2; u.dondur(90); r.update()
    kontrol("3. sayfa döndü", u.doc[2].rotation == 90)
    u.tasi(-1); r.update()
    kontrol("3. sayfa yukarı taşındı", u.doc[1].rotation == 90 and "SAYFA 3" in u.doc[1].get_text().replace("\xa0", " "),
            u.doc[1].get_text()[:30].replace("\n", " "))
    u.tasi(1); r.update()
    u.pdf_ekle([T + "/taranmis.pdf"]); r.update()
    kontrol("Taranmış PDF sona eklendi (5 sayfa)", len(u.doc) == 5)
    u.sayfaya_git(0); r.update()

@adim("PDF kaydet")
def _():
    y = kaydet("metin_son.pdf")
    kontrol("PDF kaydedildi, değişiklik bayrağı silindi", os.path.exists(y) and not u.degisti)
    t = metni(y, 0)
    kontrol("Kayıtta '2.500,00' var, '1.250,00' yok", "2.500,00" in t and "1.250,00" not in t)
    kontrol("Kayıtta Türkçe harfler doğru", "İĞDIR Şükrü Öztürk Çağ" in t, t[:120].replace("\n", " | "))
    kontrol("Kayıtta eklenen yazı", "Eklenen satır ğüşİÖç" in t and "İkinci satır" in t)
    kontrol("Kayıtta tümünü değiştir", metni(y).count("KABLOX") == 6, str(metni(y).count("KABLOX")))
    kontrol("Kayıt 5 sayfa", len(pymupdf.open(y)) == 5)
    goruntu(y, "metin_son")
    kontrol("Orijinal değişmedi", orj(T + "/metin.pdf"))

@adim("Orijinalin üstüne kaydetme engeli")
def _():
    KAYDET.update(ad=T + "/metin.pdf", tur="PDF dosyası")
    sayac = {"n": 0}
    def iki(**k):
        sayac["n"] += 1
        return T + "/metin.pdf" if sayac["n"] == 1 else ""
    P.filedialog.asksaveasfilename = iki
    try:
        u.bos_sayfa_ekle(0); u.kaydet(); r.update()
    finally:
        P.filedialog.asksaveasfilename = sahte_kaydet
        u.geri_al(); r.update()
    kontrol("Orijinalin üstüne kaydettirmedi", orj(T + "/metin.pdf")
            and sayac["n"] == 2 and hatalar and hatalar[-1][1] == P._t("Orijinal korunuyor"))
    hatalar.pop()

@adim("JPG kaydet")
def _():
    CEVAP["ync"] = True
    kaydet("metin_jpg.pdf", "JPG resmi")
    j = sorted(os.path.basename(x) for x in glob.glob(T + "/cikti/metin_jpg*.jpg"))
    kontrol("JPG: 5 sayfa 5 resim", len(j) == 5, ", ".join(j))
    CEVAP["ync"] = False; u.secili = {0}; u.aktif = 0
    kaydet("tek_sayfa.jpg", "PDF dosyası")
    kontrol("JPG: sadece seçili sayfa, ad .jpg yazılınca", os.path.exists(T + "/cikti/tek_sayfa.jpg"))
    CEVAP["ync"] = True

@adim("Ayır")
def _():
    KAYDET.update(ad=T + "/cikti/ayir.pdf")
    u.ayir_secili([0, 2]); r.update()
    kontrol("Seçili sayfaları ayır (2 sayfa)", len(pymupdf.open(T + "/cikti/ayir.pdf")) == 2)
    u.ayir_her_sayfa(); r.update()
    kontrol("Her sayfayı ayrı PDF yap (5 dosya)", len(glob.glob(T + "/cikti/metin - sayfa *.pdf")) == 5)

# ================================================================ 2. kaydedilmiş PDF'e tekrar ekleme (v2.4 □ hatası)
@adim("Kaydedilmiş PDF'e tekrar")
def _():
    ac(T + "/cikti/metin_son.pdf")
    u.mod_sec("tik"); fare(pymupdf.Point(480, 180))
    u.mod_sec("ekle"); YAZI.append(yazi("Tekrar eklenen: Şeker Ağıl")); fare(pymupdf.Point(72, 800))
    u.mod_sec("degistir"); YAZI.append(yazi("2.750,00", saga=True)); fare(nokta_bul("2.500,00"))
    y = kaydet("tekrar.pdf")
    t = metni(y, 0)
    kontrol("Tekrar: yazılar doğru", "Tekrar eklenen: Şeker Ağıl" in t and "2.750,00" in t and "✔" in t, "")
    goruntu(y, "tekrar", [0], dpi=90)

# ================================================================ 3. taranmış PDF
@adim("Taranmış PDF")
def _():
    ac(T + "/taranmis.pdf")
    u.mod_sec("degistir"); r.update()
    YAZI.append(yazi("SCAN DEĞİŞTİ 9.999,00", 12))
    fare(pymupdf.Point(70, 135), pymupdf.Point(260, 158))
    kontrol("Taranmış: kutu çizip değiştir", any("SCAN" in n.get("metin", "") for n in u.nesneler))
    u.mod_sec("sil"); fare(pymupdf.Point(70, 165), pymupdf.Point(260, 188))
    u.mod_sec("tasi"); fare(pymupdf.Point(300, 400), pymupdf.Point(350, 450))
    kontrol("Taranmış: tam sayfa resim taşınmadı", len(u.doc[0].get_images()) == 1)
    y = kaydet("taranmis_son.pdf")
    kontrol("Taranmış: kaydedildi", "SCAN DEĞİŞTİ" in metni(y, 0))
    goruntu(y, "taranmis_son", [0], dpi=90)

# ================================================================ 4. gerçek belgeler (kopya)
for ad, yol in gercek.items():
    @adim("Gerçek: " + ad)
    def _():
        ac(yol)
        kontrol(f"{ad}: açıldı ({len(u.doc)} sayfa)", len(u.doc) > 0)
        u.mod_sec("degistir"); r.update()
        parcalar = [p for p in u._parcalar if len(p["metin"].strip()) > 4 and abs(p.get("aci", 0) or 0) < 1]
        hedef = parcalar[min(3, len(parcalar) - 1)]
        YAZI.append(yazi("DEĞİŞTİRİLDİ ŞĞÜ", hedef["boyut"]))
        c = (hedef["rect"].tl + hedef["rect"].br) / 2 * u.doc[0].rotation_matrix
        fare(c)
        kontrol(f"{ad}: '{hedef['metin'][:25]}' değiştirildi", any(n.get("metin") == "DEĞİŞTİRİLDİ ŞĞÜ" for n in u.nesneler))
        u.ara_ac(); r.update()
        kelime = next((w for p in parcalar if p is not hedef for w in p["metin"].split()
                       if len(w) >= 4 and w.isalpha()), "the")
        u._ara.aranan.insert(0, kelime); u.ara_git(1); r.update()
        bul = len(u._bulunan["liste"]) if u._bulunan else 0
        kontrol(f"{ad}: '{kelime}' arandı", bul > 0, f"{bul} yer")
        u._ara.kapat()
        u.mod_sec("kase"); fare(pymupdf.Point(400, 700))
        y = kaydet("gercek_" + ad)
        kontrol(f"{ad}: kaydedildi", "DEĞİŞTİRİLDİ ŞĞÜ" in metni(y, 0))
        goruntu(y, "gercek_" + os.path.splitext(ad)[0][:8], [0], dpi=90)
        kontrol(f"{ad}: orijinal kopya değişmedi", orj(yol))

# ================================================================ 5. gerçek Windows kaydetme penceresi
@adim("Gerçek pencere çok sayfalı JPG")
def _():
    import threading, time, ctypes
    from ctypes import wintypes
    U = ctypes.windll.user32
    U.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, ctypes.c_size_t, ctypes.c_ssize_t]
    U.SendMessageW.restype = ctypes.c_ssize_t
    U.PostMessageW.argtypes = U.SendMessageW.argtypes
    U.GetParent.restype = wintypes.HWND; U.GetParent.argtypes = [wintypes.HWND]
    EN = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cls(h):
        b = ctypes.create_unicode_buffer(100); U.GetClassNameW(wintypes.HWND(h), b, 100); return b.value
    def metin(h):
        b = ctypes.create_unicode_buffer(500); U.SendMessageW(h, 0xD, 500, ctypes.cast(b, ctypes.c_void_p).value); return b.value
    durum = {}
    def surucu():
        dlg = None
        for _ in range(60):
            time.sleep(.25); bul = []
            def f(h, l):
                pid = wintypes.DWORD(); U.GetWindowThreadProcessId(wintypes.HWND(h), ctypes.byref(pid))
                if pid.value == os.getpid() and cls(h) == "#32770" and U.IsWindowVisible(wintypes.HWND(h)): bul.append(h)
                return True
            U.EnumWindows(EN(f), 0)
            if bul: dlg = bul[0]; break
        if not dlg:
            durum["hata"] = "pencere bulunamadı"; return
        time.sleep(1.5); c = []
        U.EnumChildWindows(wintypes.HWND(dlg), EN(lambda h, l: (c.append(h), True)[1]), 0)
        for h in c:
            if cls(h) == "ComboBox" and U.SendMessageW(h, 0x146, 0, 0) == 2:
                cid = U.GetDlgCtrlID(wintypes.HWND(h)); par = U.GetParent(h)
                U.SendMessageW(h, 0x14E, 1, 0)
                for kod in (9, 1):        # CBN_SELENDOK, CBN_SELCHANGE
                    U.SendMessageW(par, 0x111, (kod << 16) | cid, h)
                durum["tur"] = metin(h)
        time.sleep(.8)
        durum["ad"] = [metin(h) for h in c if cls(h) == "Edit"][:1]
        U.PostMessageW(dlg, 0x111, 1, 0)
    ac(T + "/metin.pdf")
    P.filedialog.asksaveasfilename = lambda **k: (lambda h: (durum.__setitem__("donen", (h, k["typevariable"].get())), h)[1])(gercek_kaydet(**{**k, "initialdir": T + "/cikti"}))
    t = threading.Thread(target=surucu, daemon=True); t.start()
    CEVAP["ync"] = True
    u.kaydet(); r.update(); t.join(10)
    P.filedialog.asksaveasfilename = sahte_kaydet
    j = sorted(os.path.basename(x) for x in glob.glob(T + "/cikti/metin (" + P._t("düzenlendi") + ")*.jpg"))
    kontrol("Gerçek pencere: tür JPG seçilip 3 sayfa 3 JPG", len(j) == 3, f"{durum} → {j}")

# ================================================================ bitiş
kontrol("Kapatırken kaydedilmemiş değişiklik uyarısı çalışır",
        (lambda: (u.mod_sec("tik"), fare(pymupdf.Point(300, 300)), u.degisti)[-1])())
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
