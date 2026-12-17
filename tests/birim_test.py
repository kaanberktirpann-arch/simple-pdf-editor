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
