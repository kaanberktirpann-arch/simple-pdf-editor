"""Birim testi (pencere açmadan): tarih biçimi, işaret bilgisi dili, arama, çeviri sözlüğü,
Hakkında yazısı. Kullanım: python tests/birim_test.py"""
import sys, os, ast, json, shutil, datetime, tempfile

PK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))     # proje klasörü
S = os.path.join(os.environ.get("PDF_TEST_KLASORU") or tempfile.gettempdir(), "pdf-editor-tests")
KONUM = "+20+20" if os.environ.get("PDF_TEST_GORUNUR") else "+-3000+20"
T = os.path.join(S, "birim")
shutil.rmtree(T, ignore_errors=True)
os.makedirs(T + "/ayar/PDF Duzenleyici")
json.dump({"dil": "tr"}, open(T + "/ayar/PDF Duzenleyici/ayarlar.json", "w"))
os.environ["LOCALAPPDATA"] = T + "/ayar"
sys.path.insert(0, PK); sys.dont_write_bytecode = True

import pymupdf
import pdf_duzenleyici as P
from dil_en import EN

SONUC = []


def kontrol(ad, kosul, ayrinti=""):
    SONUC.append((ad, bool(kosul), ayrinti))
    print(("GECTI " if kosul else "KALDI ") + ad + (f"  [{ayrinti}]" if ayrinti else ""), flush=True)


# ---- çeviri sözlüğü
src = open(os.path.join(PK, "dil_en.py"), encoding="utf-8").read()
sozluk = next(n for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Dict))
anahtarlar = [k.value for k in sozluk.keys]
tekrar = sorted({k for k in anahtarlar if anahtarlar.count(k) > 1})
kontrol("Sözlükte aynı anahtar iki kez yok", not tekrar, str(tekrar[:5]))
kod = ast.parse(open(os.path.join(PK, "pdf_duzenleyici.py"), encoding="utf-8").read())
eksik = sorted({n.args[0].value for n in ast.walk(kod)
                if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "_t"
                and n.args and isinstance(n.args[0], ast.Constant) and isinstance(n.args[0].value, str)
                and n.args[0].value not in EN})
kontrol("_t() ile yazılan her yazının İngilizcesi var", not eksik, str(eksik[:5]))
import string
fmt = string.Formatter()
uyumsuz = [k for k, v in EN.items()
           if sorted(a for _, a, _, _ in fmt.parse(k) if a is not None)
           != sorted(a for _, a, _, _ in fmt.parse(v) if a is not None)]
kontrol("Çevirilerde {0} gibi yer tutucular aynı", not uyumsuz, str(uyumsuz[:3]))

# ---- sürüm
kontrol("Sürüm DEGISIKLIKLER.md'nin ilk kaydıyla aynı",
        open(os.path.join(PK, "DEGISIKLIKLER.md"), encoding="utf-8").read().split("## v", 1)[1]
        .startswith(P.VERSION + " "), P.VERSION)

# ---- tarih
gun = datetime.date(2026, 5, 12)
P.DIL = "tr"; kontrol("Tarih Türkçe: 12.05.2026", P.bugun_yazisi(gun) == "12.05.2026", P.bugun_yazisi(gun))
P.DIL = "en"; kontrol("Tarih İngilizce: 12 May 2026", P.bugun_yazisi(gun) == "12 May 2026", P.bugun_yazisi(gun))

# ---- işaretlerin yazan / konu bilgisi seçili dilde
doc = pymupdf.open()
pg = doc.new_page()
Pt = pymupdf.Point
for dil, beklenen in (("en", [("PDF Editor", "Pen"), ("PDF Editor", "Highlighter"), ("PDF Editor", "Rectangle"),
                              ("PDF Editor", None)]),
                      ("tr", [("PDF Düzenleyici", "Kalem"), ("PDF Düzenleyici", "Fosforlu kalem"),
                              ("PDF Düzenleyici", "Dikdörtgen"), ("PDF Düzenleyici", None)])):
    P.DIL = dil
    olan = [P.cizgi_ekle(pg, [Pt(50, 50), Pt(100, 80)], (1, 0, 0), 2, False),
            P.cizgi_ekle(pg, [Pt(50, 90), Pt(100, 90)], (1, 1, 0), 8, True),
            P.sekil_ekle(pg, "dikdortgen", Pt(60, 200), Pt(160, 260), (0, 0, 1), 2),
            P.not_ekle(pg, Pt(300, 300), "x")]
    sonuc = [(a.info["title"], a.info["subject"] if b[1] else None) for a, b in zip(olan, beklenen)]
    kontrol(f"İşaret bilgisi {dil}", sonuc == beklenen, str(sonuc))
P.DIL = "tr"

# ---- arama (Türkçe büyük/küçük harf, birden çok boşluk, ön eleme)
ARIAL = "C:/Windows/Fonts/arial.ttf"
d2 = pymupdf.open()
for i in range(50):
    p = d2.new_page()
    p.insert_text((72, 72), f"satir bir {i}", fontsize=11)
    if i % 10 == 3:
        p.insert_text((72, 100), "İSTANBUL  iletim  hattı", fontsize=11, fontname="ar", fontfile=ARIAL)
L = P.belgede_ara(d2, "istanbul iletim", [], {})
kontrol("Arama: 5 sayfada bulundu", [x[0] for x in L] == [3, 13, 23, 33, 43], str([x[0] for x in L]))
kontrol("Arama: olmayan yazı bulunmadı", P.belgede_ara(d2, "yok böyle", [], {}) == [])
kontrol("Arama: 'HATTI' → 'hattı'", len(P.belgede_ara(d2, "HATTI", [], {})) == 5)

# ---- belge bilgileri (v4.3)
P.DIL = "tr"
kontrol("PDF tarihi okunur (TR)", P.pdf_tarihi("D:20261217093000+03'00'") == "17.12.2026 09:30",
        P.pdf_tarihi("D:20261217093000+03'00'"))
P.DIL = "en"
kontrol("PDF tarihi okunur (EN)", P.pdf_tarihi("D:20261217093000+03'00'") == "17 Dec 2026 09:30",
        P.pdf_tarihi("D:20261217093000+03'00'"))
P.DIL = "tr"
kontrol("Bozuk PDF tarihi olduğu gibi kalır", P.pdf_tarihi("dün") == "dün")
kontrol("Geçersiz PDF tarihi (31 Şubat) hata vermez", P.pdf_tarihi("D:20260231") == "31.02.2026",
        P.pdf_tarihi("D:20260231"))
kontrol("Sadece yıl", P.pdf_tarihi("D:2026") == "2026", P.pdf_tarihi("D:2026"))
d3 = pymupdf.open(); d3.new_page()
d3.set_metadata({"author": "Ali Veli", "title": "Gizli teklif", "creator": "Word",
                 "creationDate": "D:20250101120000+03'00'"})
d3.set_xml_metadata("<x:xmpmeta xmlns:x='adobe:ns:meta/'><rdf:RDF "
                    "xmlns:rdf='http://www.w3.org/1999/02/22-rdf-syntax-ns#'><rdf:Description "
                    "xmlns:dc='http://purl.org/dc/elements/1.1/'><dc:creator>Ali Veli</dc:creator>"
                    "</rdf:Description></rdf:RDF></x:xmpmeta>")
bilgi_pdf = os.path.join(T, "bilgili.pdf")
d3.save(bilgi_pdf); d3.close()
b, x = P.belge_bilgileri(pymupdf.open(bilgi_pdf))
kontrol("Belge bilgileri okundu (yazar, başlık, program, tarih + XMP)",
        dict(b).get("author") == "Ali Veli" and len(b) == 4 and x, str(b))

# ---- program: Hakkında + belge bilgileri penceresi
goren = []
P.messagebox.showinfo = lambda b, m, **k: goren.append((b, m))
P.BilgiPenceresi.bekle = lambda self: (self.w.destroy(), True)[1]       # "Hepsini temizle"
u = P.Uygulama([]); u.root.geometry(KONUM); u.root.update()
u.ac(bilgi_pdf, sormadan=True); u.root.update()
u.belge_bilgileri_goster(); u.root.update()
kontrol("Temizlendi ve değişiklik sayıldı", P.belge_bilgileri(u.doc) == ([], False) and u.degisti)
cikti = os.path.join(T, "temiz.pdf")
u._dosyaya_yaz(P.nesneli_kopya(u.doc, u.nesneler), cikti)
ham = open(cikti, "rb").read()
kontrol("Kaydedilen dosyada yazar adı hiç geçmiyor", b"Ali Veli" not in ham and b"Gizli" not in ham)
u.geri_al(); u.root.update()
kontrol("Geri Al bilgileri geri getirdi", dict(P.belge_bilgileri(u.doc)[0]).get("author") == "Ali Veli")

# ---- şifreyle kaydet (v4.4)
uyarilar = []
P.messagebox.showwarning = lambda b, m, **k: uyarilar.append(m)
sp = P.SifrePenceresi(u.root)
sp._tamam()                                                 # boş
sp.girisler[0].insert(0, "Gizli-İş 9"); sp.girisler[1].insert(0, "Gizli-İş 8"); sp._tamam()
kontrol("Şifre penceresi boş ve farklı şifreyi kabul etmedi",
        len(uyarilar) == 2 and sp.sonuc is None and not sp.girisler[1].get())
sp.girisler[1].insert(0, "Gizli-İş 9"); sp._tamam()
kontrol("Şifre penceresi aynı şifreyi aldı", sp.sonuc == "Gizli-İş 9")
P.SifrePenceresi.bekle = lambda self: (self.w.destroy(), "Gizli-İş 9")[1]
sifreli = os.path.join(T, "sifreli.pdf")
u.farkli_kaydet_sor = lambda **k: sifreli
u.sifreyle_kaydet(); u.root.update()
s = pymupdf.open(sifreli)
kontrol("Şifreli dosya şifresiz açılmıyor, yanlış şifre reddedildi",
        s.needs_pass and not s.authenticate("yanlis"))
kontrol("Doğru şifreyle açıldı, AES-256, içerik yerinde",
        s.authenticate("Gizli-İş 9") and "AES" in (s.metadata["encryption"] or "")
        and len(s) == len(u.doc), str(s.metadata["encryption"]))
s.close()
kontrol("Açık belge şifresiz kaldı ve kaydedildi sayıldı",
        not pymupdf.open("pdf", u.doc.tobytes()).needs_pass and not u.degisti)

# ---- filigran (v4.5)
u.doc[0].set_rotation(90)
u.doc.insert_page(-1, width=842, height=595)
u.filigran_ekle({"metin": "GİZLİ", "renk": "Kırmızı", "opaklik": 0.3, "capraz": True},
                range(len(u.doc)))
fil = [n for n in u.nesneler if n.get("filigran")]
ortada = True
for n in fil:
    p = u.doc[n["sayfa"]]
    g, m = P.nesne_dis_kutusu(p, n), p.rect
    ortada &= (m.contains(g) and abs((g.x0 + g.x1) - (m.x0 + m.x1)) < 2
               and abs((g.y0 + g.y1) - (m.y0 + m.y1)) < 2)
kontrol("Filigran her sayfada, ortada ve sayfanın içinde (döndürülmüş, yatay sayfa)",
        len(fil) == len(u.doc) and ortada and u.mod == "gez")
ek = u.sayfadan_ekrana(u.doc[u.aktif].rect)
mx, my = (ek[0] + ek[2]) / 2, (ek[1] + ek[3]) / 2
secilen = u._nesne_bul(mx, my)[0]
u.mod_sec("ekle"); diger = u._nesne_bul(mx, my)[0]; u.mod_sec("gez")
kontrol("Filigran sadece Seç / Gez'de tutuluyor", secilen is not None and secilen.get("filigran")
        and diger is None)
fcikti = os.path.join(T, "filigranli.pdf")
u._dosyaya_yaz(P.nesneli_kopya(u.doc, u.nesneler), fcikti)
fk = pymupdf.open(fcikti)
saydam = any("/ca 0.3" in fk.xref_object(x, compressed=True).replace("/ca .3", "/ca 0.3")
             for x in range(1, fk.xref_length()))
kontrol("Kaydedilen PDF'te filigran yazısı ve saydamlık var",
        all("GİZLİ" in p.get_text() for p in fk) and saydam)
u.geri_al(); u.root.update()
kontrol("Tek Geri Al bütün filigranları kaldırdı", not any(n.get("filigran") for n in u.nesneler))
u.root.destroy()

# ---- Alanı Sil: siyah ile karart (v4.6)
dk = pymupdf.open()
pk = dk.new_page()
for k in range(3):
    pk.insert_text((72, 100 + k * 14), f"Satir {k} IBAN TR12 0006 1234", fontsize=11)
pk.insert_text((72, 300), "OCR 5555 gizli", fontsize=11, render_mode=3)
pm = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 100, 60), 0); pm.clear_with(200)
pk.insert_image(pymupdf.Rect(300, 400, 500, 520), pixmap=pm)
kar_pdf = os.path.join(T, "karart.pdf"); dk.save(kar_pdf); dk.close()
u = P.Uygulama([]); u.root.geometry(KONUM); u.root.update()
u.ac(kar_pdf, sormadan=True); u.root.update()
kontrol("Alanı Sil beyazdan başlar", u.sil_siyah is False)
u.mod_sec("sil"); u.sil_rengi_sec(True)
u.alan_sil(kutu_gorunen=pymupdf.Rect(70, 104, 400, 117))      # sadece 2. satır (Satir 1)
u.alan_sil(kutu_gorunen=pymupdf.Rect(60, 285, 300, 305))      # görünmez OCR yazısı
u.alan_sil(kutu_gorunen=pymupdf.Rect(350, 430, 420, 480))     # resmin ortası
kcikti = os.path.join(T, "karartildi.pdf")
u._dosyaya_yaz(P.nesneli_kopya(u.doc, u.nesneler), kcikti)
kk = pymupdf.open(kcikti)
yazi = kk[0].get_text()
kontrol("Karartılan satır ve OCR yazısı silindi, komşu satırlar kaldı",
        "Satir 1" not in yazi and "5555" not in yazi and "Satir 0" in yazi and "Satir 2" in yazi,
        repr(yazi))
rs = pymupdf.Pixmap(kk, kk[0].get_images()[0][0])
kontrol("Resmin kutudaki pikselleri silindi, dışı kaldı",
        rs.pixel(37, 25) != (200, 200, 200) and rs.pixel(5, 5) == (200, 200, 200))
siyah_kutu = any(d.get("fill") == (0.0, 0.0, 0.0) for d in kk[0].get_drawings())
kontrol("Karartılan yer siyah", siyah_kutu)
kk.close()
u.root.destroy()

# ---- Küçülterek kaydet (v4.7)
import io as _io
from PIL import Image as _Im
_gri = _Im.effect_noise((1240, 1754), 40).convert("RGB")          # ~150 dpi "tarama" yerine 300 dpi
_gri = _gri.resize((2480, 3508))
_b = _io.BytesIO(); _gri.save(_b, "JPEG", quality=95)
_imza = _Im.new("RGBA", (600, 250), (0, 0, 0, 0))
from PIL import ImageDraw as _Dr
_Dr.Draw(_imza).line([(10, 200), (590, 20)], fill=(10, 30, 140, 255), width=8)
_bi = _io.BytesIO(); _imza.save(_bi, "PNG")
dz = pymupdf.open()
pz = dz.new_page(); pz.insert_image(pz.rect, stream=_b.getvalue())
pz = dz.new_page(); pz.insert_text((72, 72), "Kucultme deneme yazisi", fontsize=14)
pz.insert_image(pymupdf.Rect(300, 600, 540, 700), stream=_bi.getvalue())
buyuk = os.path.join(T, "buyuk.pdf"); dz.save(buyuk, garbage=3, deflate=True); dz.close()
u = P.Uygulama([]); u.root.geometry(KONUM); u.root.update()
u.ac(buyuk, sormadan=True); u.root.update()
P.KucultPenceresi.bekle = lambda self: (self.w.destroy(), "hafif")[1]
kucuk = os.path.join(T, "kucuk.pdf")
u.farkli_kaydet_sor = lambda **k: kucuk
ilk = u.doc.tobytes()
u.kucultup_kaydet(); u.root.update()
kz = pymupdf.open(kucuk)
kontrol("Küçültülmüş dosya en az yarı yarıya küçük",
        os.path.getsize(kucuk) < os.path.getsize(buyuk) / 2,
        f"{os.path.getsize(buyuk)} → {os.path.getsize(kucuk)}")
imz = [x for x in kz[1].get_images(full=True)]
kontrol("Sayfalar, yazı ve imzanın saydamlığı yerinde",
        len(kz) == 2 and "Kucultme deneme" in kz[1].get_text() and imz and imz[0][1] != 0,
        str(imz))
kontrol("Açık belge değişmedi, ipucunda boyutlar yazıyor",
        u.doc[0].get_images(full=True)[0][2] == 2480 and len(u.doc.tobytes()) == len(ilk)
        and "→" in u.ipucu.cget("text"), u.ipucu.cget("text"))
kz.close()
u.root.destroy()

# ---- Aranabilir kaydet (v4.8): düz, ekranda döndürülmüş, yan taranmış ve hafif eğik sayfa
if P.ocr_var_mi():
    ya = pymupdf.open(); sa = ya.new_page()
    sa.insert_font(fontname="ar", fontfile="C:/Windows/Fonts/arial.ttf")
    for k in range(12):
        sa.insert_text((72, 100 + k * 40), f"Satin alma sözleşmesi madde {k + 1} toplam tutar",
                       fontname="ar", fontsize=13)
    asil = [w for w in sa.get_text("words") if w[4] == "toplam"]
    pa = sa.get_pixmap(dpi=200)
    da = pymupdf.open()
    for tur in ("duz", "sayfa90", "yan", "egik"):
        en, boy = (842, 595) if tur == "yan" else (595, 842)
        q = da.new_page(width=en, height=boy)
        if tur == "egik":
            im = _Im.open(_io.BytesIO(pa.tobytes("png"))).rotate(1.5, fillcolor="white")
            bb = _io.BytesIO(); im.save(bb, "PNG")
            q.insert_image(q.rect, stream=bb.getvalue())
        else:
            q.insert_image(q.rect, pixmap=pa, rotate=90 if tur == "yan" else 0)
        if tur == "sayfa90":
            q.set_rotation(90)
    tara = os.path.join(T, "taranmis.pdf"); da.save(tara); da.close()
    u = P.Uygulama([]); u.root.geometry(KONUM); u.root.update()
    u.ac(tara, sormadan=True); u.root.update()
    aran = os.path.join(T, "aranabilir.pdf")
    u.farkli_kaydet_sor = lambda **k: aran
    u.aranabilir_kaydet(); u.root.update()
    ka = pymupdf.open(aran)
    for i, tur in enumerate(("düz", "sayfa 90° döndürülmüş", "yan taranmış", "hafif eğik")):
        say = len(P.belgede_ara(ka, "toplam", [], {}) and
                  [h for h in P.belgede_ara(ka, "toplam", [], {}) if h[0] == i])
        kontrol(f"Aranabilir: {tur} sayfada yazı bulundu", say >= 11, f"{say}/12")
    bul = [h[1] for h in P.belgede_ara(ka, "toplam", [], {}) if h[0] == 0]
    kontrol("Aranabilir: yazı resimdeki yerinde", len(bul) == len(asil) and all(
        abs(b.x0 - a[0]) < 4 and abs(b.x1 - a[2]) < 4 and abs((b.y0 + b.y1 - a[1] - a[3]) / 2) < 4
        for a, b in zip(asil, bul)), str(bul[:1]) + str(asil[:1]))
    kontrol("Aranabilir: kelimeler sırayla ve boşluklu kopyalanıyor",
            "madde 3 toplam tutar" in " ".join(
                ka[0].get_text().replace("\xa0", " ").split()), repr(ka[0].get_text()[:90]))
    # Türkçe harfler ancak Windows'ta Türkçe yazı tanıma kuruluysa doğru okunur
    if P._ocr_motor().recognizer_language.language_tag.lower().startswith("tr"):
        kontrol("Aranabilir: Türkçe harfler doğru",
                len([h for h in P.belgede_ara(ka, "sözleşmesi", [], {}) if h[0] == 0]) >= 11)
    else:
        print("ATLANDI Aranabilir: Türkçe harfler (Windows'ta Türkçe yazı tanıma yok)")
    kontrol("Aranabilir: sayfaların görünüşü aynı", all(
        ka[i].get_pixmap(dpi=60).samples == u.doc[i].get_pixmap(dpi=60).samples
        for i in range(len(ka))))
    kontrol("Aranabilir: açık belge değişmedi", all(P.taranmis_mi(p) for p in u.doc))
    ka.close()
    # zaten yazılı belge: bilgi verilir, dosya yazılmaz
    ya.save(os.path.join(T, "yazili.pdf")); os.remove(aran); goren.clear()
    u.ac(os.path.join(T, "yazili.pdf"), sormadan=True)
    u.aranabilir_kaydet()
    kontrol("Aranabilir: yazılı belgede sadece bilgi verildi",
            len(goren) == 1 and not os.path.exists(aran))
    u.root.destroy()
else:
    print("ATLANDI Aranabilir kaydet (bu bilgisayarda Windows yazı tanıma yok)")

# ---- Hakkında yazısı (iki dilde sürüm ve lisans)
goren = []
P.messagebox.showinfo = lambda b, m, **k: goren.append((b, m))
u = P.Uygulama([]); u.root.geometry(KONUM); u.root.update()
u.hakkinda(); u.dil_degistir("en"); u.hakkinda(); u.root.destroy()
kontrol("Hakkında: iki dilde gösterildi", len(goren) == 2)
kontrol("Hakkında: sürüm ve AGPL yazıyor",
        all(P.VERSION in m and "AGPL" in m for _, m in goren), str([m[:40] for _, m in goren]))

gecen = sum(1 for _, k, _ in SONUC if k)
print(f"\n=== {gecen} / {len(SONUC)} geçti ===")
