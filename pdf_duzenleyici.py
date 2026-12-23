# -*- coding: utf-8 -*-
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Kaan Tırpan
"""
PDF Düzenleyici  -  PDF üzerinde küçük düzenlemeler
  * Var olan yazıyı değiştirme (eskisinin üstü kapatılır, yenisi yazılır)
  * Yeni yazı ekleme, kaşe / imza resmi basma
  * Kalem / fosforlu kalem ile işaretleme (PDF notu olarak; silgiyle silinir)
  * Sayfa işleri: birleştir, ayır, sil, döndür, sırasını değiştir

Orijinal PDF hiçbir zaman değişmez: her kayıtta "Farklı Kaydet" penceresi açılır.

Geliştiren: Kaan Tırpan
"""
import os
import sys
import io
import json
import math
import re
import datetime
import traceback
import collections
import tkinter as tk
from tkinter import filedialog, messagebox, colorchooser

import pymupdf

try:
    from dil_en import EN
except Exception:          # sözlük yoksa program Türkçe çalışır
    EN = {}

VERSION = "4.8"
SURUM_TARIHI = "23.12.2026"
GELISTIREN = "Kaan Tırpan"
PROGRAM = "PDF Düzenleyici"

PROGRAM_KLASORU = os.path.dirname(os.path.abspath(__file__))
KULLANICI_KLASORU = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                                 "PDF Duzenleyici")
IMZA_DOSYASI = os.path.join(KULLANICI_KLASORU, "imza.png")          # "Kayıtlı imzam"
IMZA_GECICI = os.path.join(KULLANICI_KLASORU, "imza_bu_sefer.png")  # kaydedilmeyen yeni imza
# ======================================================================
#  Dil (Türkçe / English). Yazılar Türkçe yazılır, _t() seçili dile çevirir.
#  Hata kaydı (hata.log) her zaman Türkçe kalır.
# ======================================================================
DIL = "tr"
DILLER = [("tr", "Türkçe"), ("en", "English")]
_TR = {v: k for k, v in EN.items()}       # İngilizce -> Türkçe (anında dil değişimi için)


def _t(yazi):
    if DIL == "tr" or not isinstance(yazi, str):
        return yazi
    return EN.get(yazi, yazi)


def ceviri_bul(yazi, hedef):
    """Ekranda duran bir yazının hedef dildeki karşılığı (bilinmiyorsa None)."""
    if hedef == "en":
        return EN.get(yazi)
    return _TR.get(yazi)


GERI_AL_SINIR = 30
GERI_AL_BELLEK = 700 * 1024 * 1024     # Geri/İleri Al kayıtlarının toplamı (büyük PDF'te
                                       # adım sayısı azalır, bellek taşmaz)


# ======================================================================
#  Hata kaydı ve ayarlar
# ======================================================================
def hata_dosyasi():
    klasor = PROGRAM_KLASORU
    if getattr(sys, "frozen", False) or not os.access(klasor, os.W_OK):
        klasor = KULLANICI_KLASORU
    os.makedirs(klasor, exist_ok=True)
    return os.path.join(klasor, "hata.log")


HATA_KAYDI_SINIR = 1024 * 1024   # 1 MB'ı geçerse eski kayıtlar silinir


def boyut_yazi(n):
    for birim in ("bayt", "KB", "MB", "GB"):
        if n < 1024 or birim == "GB":
            return f"{n:.0f} {birim}" if birim == "bayt" else f"{n:.1f} {birim}"
        n /= 1024


def _ortam_bilgisi():
    import platform
    try:
        win = f"Windows {platform.release()} {platform.win32_edition() or ''}".strip()
    except Exception:
        win = platform.platform()
    pc = os.environ.get("COMPUTERNAME", "?")
    kullanici = os.environ.get("USERNAME", "?")
    paket = "exe (paket)" if getattr(sys, "frozen", False) else f"Python {platform.python_version()}"
    return (f"Bilgisayar: {pc}  /  {kullanici}  /  {win}\n"
            f"Çalışma   : {paket}, PyMuPDF {getattr(pymupdf, 'VersionBind', '?')}")


def _dosya_ozeti(dosya):
    """Dosyanın adı ve özellikleri. İçeriği (yazısı) KAYDA GİRMEZ."""
    parcalar = []
    try:
        parcalar.append(boyut_yazi(os.path.getsize(dosya)))
    except OSError:
        return f"{os.path.basename(dosya)}  (dosya bulunamadı)"
    try:
        with pymupdf.open(dosya) as d:
            parcalar.append(f"{len(d)} sayfa")
            if d.needs_pass:
                parcalar.append("ŞİFRELİ")
            else:
                parcalar.append("şifresiz")
                ilk = [d[i] for i in range(min(3, len(d)))]
                taranmis = any(not p.get_text().strip() and p.get_images() for p in ilk)
                parcalar.append("taranmış" if taranmis else "yazılı (taranmamış)")
                if any(p.rotation for p in ilk):
                    parcalar.append("döndürülmüş sayfa var")
    except Exception:
        parcalar.append("PDF olarak açılamıyor")
    return f"{os.path.basename(dosya)}  ({', '.join(parcalar)})"


def _sade_mesaj(hata):
    if hata is None:
        return "?"
    ad = type(hata).__name__
    if ad in ("FileDataError", "EmptyFileError"):
        return _t("Dosya açılamadı: bozuk ya da gerçek bir PDF değil.")
    if isinstance(hata, PermissionError):
        return _t("Dosyaya yazılamadı: başka bir programda açık olabilir ya da klasöre izin yok.")
    if isinstance(hata, FileNotFoundError):
        return _t("Dosya bulunamadı (silinmiş ya da taşınmış olabilir).")
    if isinstance(hata, MemoryError):
        return _t("Bellek yetmedi (PDF çok büyük olabilir).")
    m = " ".join(str(hata).split()) or ad
    return m[:400]


def hata_yaz(nerede="", dosyalar=(), islem="", ek="", tur="HATA", hata_bilgisi=None):
    """Hata kaydı: üstte sade özet, altta teknik ayrıntı.
    Sadece HATALAR ve UYARILAR yazılır; başarılı işlemler ve PDF içerikleri yazılmaz.
    Kayıt kullanıcının kendi bilgisayarında kalır, hiçbir yere gönderilmez."""
    try:
        yol = hata_dosyasi()
        try:
            if os.path.getsize(yol) > HATA_KAYDI_SINIR:
                with open(yol, encoding="utf-8", errors="replace") as f:
                    f.seek(os.path.getsize(yol) - HATA_KAYDI_SINIR // 2)
                    kalan = f.read()
                with open(yol, "w", encoding="utf-8") as f:
                    f.write("(eski kayıtlar silindi)\n" + kalan[kalan.find("\n==== ") + 1:])
        except OSError:
            pass
        tip, hata, tb = hata_bilgisi or sys.exc_info()
        satirlar = [f"\n==== {tur}  {datetime.datetime.now():%d.%m.%Y %H:%M:%S} ====",
                    f"Program   : {PROGRAM} v{VERSION}",
                    _ortam_bilgisi()]
        for i, d in enumerate(d for d in dosyalar if d):
            satirlar.append(f"{'Dosya' if i == 0 else 'Eklenen':<10}: {_dosya_ozeti(d)}")
        if islem:
            satirlar.append(f"İşlem     : {islem}")
        satirlar.append(f"Adım      : {nerede or '?'}")
        if ek:
            satirlar.append(f"Bilgi     : {ek}")
        satirlar.append(f"Mesaj     : {_sade_mesaj(hata)}")
        if tb is not None:
            satirlar.append("--- teknik ayrıntı ---")
            satirlar.append("".join(traceback.format_exception(tip, hata, tb)).rstrip())
        with open(yol, "a", encoding="utf-8") as lg:
            lg.write("\n".join(satirlar) + "\n")
    except Exception:
        pass   # hata kaydı yazılamasa bile program çalışmaya devam etsin


def hata_kaydini_ac(parent=None):
    yol = hata_dosyasi()
    if os.path.exists(yol):
        try:
            os.startfile(yol)
            return
        except OSError:
            pass
    messagebox.showinfo(_t("Hata kaydı"), _t("Henüz hata kaydı yok. (Hiç hata olmamış.)"),
                        parent=parent)


def hata_kutusu(parent, baslik, mesaj, kayit_var=True):
    """Hata mesajı; altında "Hata kaydını aç" düğmesi."""
    w = tk.Toplevel(parent)
    w.title(baslik)
    w.configure(bg="#FFFFFF")
    w.resizable(False, False)
    w.transient(parent)
    ic = tk.Frame(w, bg="#FFFFFF", padx=20, pady=16)
    ic.pack()
    tk.Label(ic, text="✘", font=("Segoe UI", 20), bg="#FFFFFF", fg="#B91C1C").grid(
        row=0, column=0, sticky="n", padx=(0, 14))
    yazi = mesaj + (_t("\n\nAyrıntılar hata kaydına yazıldı. Sorun sürerse hata kaydını {0}'a gönderin.").format(GELISTIREN) if kayit_var else "")
    tk.Label(ic, text=yazi, font=("Segoe UI", 10), bg="#FFFFFF", fg="#1F2937", justify="left",
             wraplength=420).grid(row=0, column=1, sticky="w")
    d = tk.Frame(ic, bg="#FFFFFF")
    d.grid(row=1, column=0, columnspan=2, sticky="e", pady=(16, 0))
    tk.Button(d, text=_t("Tamam"), font=("Segoe UI", 9, "bold"), bg="#1F2937", fg="white",
              relief="flat", bd=0, padx=18, pady=4, command=w.destroy).pack(side="right")
    if kayit_var:
        tk.Button(d, text=_t("Hata kaydını aç"), font=("Segoe UI", 9), relief="solid", bd=1,
                  bg="#FFFFFF", padx=10, command=lambda: hata_kaydini_ac(w)).pack(
            side="right", padx=(0, 8))
    w.bind("<Escape>", lambda e: w.destroy())
    w.bind("<Return>", lambda e: w.destroy())
    w.update_idletasks()
    x = parent.winfo_rootx() + (parent.winfo_width() - w.winfo_width()) // 2
    y = parent.winfo_rooty() + (parent.winfo_height() - w.winfo_height()) // 3
    w.geometry(f"+{max(x, 0)}+{max(y, 0)}")
    w.grab_set()
    w.wait_window()


def ayar_oku(ad, varsayilan=None):
    try:
        with open(os.path.join(KULLANICI_KLASORU, "ayarlar.json"), encoding="utf-8") as f:
            return json.load(f).get(ad, varsayilan)
    except Exception:
        return varsayilan


def ayar_yaz(ad, deger):
    try:
        os.makedirs(KULLANICI_KLASORU, exist_ok=True)
        yol = os.path.join(KULLANICI_KLASORU, "ayarlar.json")
        veri = {}
        if os.path.exists(yol):
            with open(yol, encoding="utf-8") as f:
                veri = json.load(f)
        veri[ad] = deger
        with open(yol, "w", encoding="utf-8") as f:
            json.dump(veri, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


# ======================================================================
#  PDF işlemleri (pencereden bağımsız; test edilebilir)
# ======================================================================
FONT_KLASORU = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "Fonts")
# aile -> (normal, kalın, eğik, kalın-eğik)
YAZI_TIPLERI = {
    "arial":   ("arial.ttf", "arialbd.ttf", "ariali.ttf", "arialbi.ttf"),
    "times":   ("times.ttf", "timesbd.ttf", "timesi.ttf", "timesbi.ttf"),
    "calibri": ("calibri.ttf", "calibrib.ttf", "calibrii.ttf", "calibriz.ttf"),
    "verdana": ("verdana.ttf", "verdanab.ttf", "verdanai.ttf", "verdanaz.ttf"),
    "tahoma":  ("tahoma.ttf", "tahomabd.ttf", "tahoma.ttf", "tahomabd.ttf"),
    "segoe":   ("segoeui.ttf", "segoeuib.ttf", "segoeuii.ttf", "segoeuiz.ttf"),
    "courier": ("cour.ttf", "courbd.ttf", "couri.ttf", "courbi.ttf"),
}
_FONT_ONBELLEK = {}


def yazi_tipi_sec(pdf_font_adi="", kalin=False, italik=False):
    """PDF'teki yazı tipine en çok benzeyen Windows yazı tipi dosyasını bulur.
    Türkçe harflerin hepsi bu yazı tiplerinde var."""
    n = (pdf_font_adi or "").lower()
    aile = "arial"
    for anahtar, ad in (("times", "times"), ("roman", "times"), ("calibri", "calibri"),
                        ("verdana", "verdana"), ("tahoma", "tahoma"), ("segoe", "segoe"),
                        ("courier", "courier")):
        if anahtar in n:
            aile = ad
            break
    dosya = YAZI_TIPLERI[aile][(2 if italik else 0) + (1 if kalin else 0)]
    yol = os.path.join(FONT_KLASORU, dosya)
    if not os.path.exists(yol):
        yol = os.path.join(FONT_KLASORU, YAZI_TIPLERI["arial"][1 if kalin else 0])
    return yol


def font_nesnesi(yol):
    if yol not in _FONT_ONBELLEK:
        _FONT_ONBELLEK[yol] = pymupdf.Font(fontfile=yol)
    return _FONT_ONBELLEK[yol]


def renk_tuple(c):
    """PDF'in tamsayı renk kodunu (0xRRGGBB) 0-1 arası (r, g, b)'ye çevirir."""
    if isinstance(c, (tuple, list)):
        return tuple(c[:3])
    c = int(c or 0)
    return ((c >> 16) & 255) / 255, ((c >> 8) & 255) / 255, (c & 255) / 255


def renk_hex(rgb):
    return "#%02X%02X%02X" % tuple(int(round(v * 255)) for v in rgb)


def hex_renk(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def sayfa_yazilari(page):
    """Sayfadaki yazı parçaları. Aynı satırdaki, araları geniş boşlukla ayrılmış yazılar
    (ör. tablodaki birim fiyat ve toplam tutar) ayrı parça sayılır; böylece tıklanan
    rakam tek başına değiştirilir. Koordinatlar döndürülmemiş sayfaya göredir.
    Eğik yazılar (ör. sayfayı çapraz kesen filigran) alınmaz: kutuları neredeyse bütün
    sayfayı kapladığı için değiştirilmeye çalışılınca sayfanın tamamı örtülüyordu."""
    parcalar = []
    for b in page.get_text("rawdict")["blocks"]:
        for satir in b.get("lines", []):
            dx, dy = satir["dir"]
            if min(abs(dx), abs(dy)) > 0.03:        # yatay ya da dik değil: eğik (filigran)
                continue
            for s in satir["spans"]:
                ortak = {
                    "font": s["font"], "boyut": s["size"], "renk": renk_tuple(s["color"]),
                    "kalin": bool(s["flags"] & 16) or "bold" in s["font"].lower(),
                    "italik": bool(s["flags"] & 2) or "italic" in s["font"].lower()
                              or "oblique" in s["font"].lower(),
                    "yon": tuple(satir["dir"]),
                }
                for harfler in _parcala(s["chars"], s["size"]):
                    metin = "".join(c["c"] for c in harfler).strip()
                    if not metin:
                        continue
                    dolu = [c for c in harfler if not c["c"].isspace()]
                    r = pymupdf.Rect(dolu[0]["bbox"])
                    for c in dolu[1:]:
                        r |= pymupdf.Rect(c["bbox"])
                    parcalar.append(dict(ortak, metin=metin, rect=r,
                                         origin=pymupdf.Point(dolu[0]["origin"])))
    return parcalar


def _parcala(harfler, boyut):
    """Harf listesini geniş boşluklardan böler (2+ boşluk ya da büyük aralık)."""
    gruplar, simdiki, bosluk, son_x1 = [], [], 0, None
    for c in harfler:
        if c["c"].isspace():
            bosluk += 1
            simdiki.append(c)
            continue
        x0 = c["bbox"][0]
        genis_aralik = son_x1 is not None and (x0 - son_x1) > boyut * 0.9
        if simdiki and (bosluk >= 2 or genis_aralik):
            gruplar.append(simdiki)
            simdiki = []
        simdiki.append(c)
        bosluk, son_x1 = 0, c["bbox"][2]
    if simdiki:
        gruplar.append(simdiki)
    return gruplar


def noktadaki_yazi(parcalar, nokta, tolerans=1.5):
    """Tıklanan noktadaki yazı parçası (yoksa None). En küçük kutu kazanır."""
    adaylar = [p for p in parcalar if (p["rect"] + (-tolerans, -tolerans, tolerans, tolerans))
               .contains(nokta)]
    if not adaylar:
        return None
    return min(adaylar, key=lambda p: p["rect"].width * p["rect"].height)


def sayi_gibi_mi(metin):
    """Fiyat/tutar gibi sağa yaslı olması beklenen yazı mı?"""
    t = metin.replace("TL", "").replace("₺", "").replace("€", "").replace("$", "") \
             .replace("USD", "").replace("EUR", "").strip()
    return bool(t) and all(ch.isdigit() or ch in ".,-+% " for ch in t) and any(
        ch.isdigit() for ch in t)


def arka_plan_rengi(page, rect):
    """Kutunun çevresindeki en yaygın rengi bulur (beyaz kâğıt -> beyaz,
    renkli tablo hücresi -> hücrenin rengi, taranmış kâğıt -> kâğıdın tonu)."""
    try:
        r = (pymupdf.Rect(rect) + (-2, -2, 2, 2)) * page.rotation_matrix
        r = r & page.rect
        if r.is_empty:
            return (1, 1, 1)
        pix = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), clip=r, alpha=False,
                              colorspace=pymupdf.csRGB)
        w, h, n = pix.width, pix.height, pix.n
        if w < 3 or h < 3:
            return (1, 1, 1)
        veri = pix.samples
        sayac = collections.Counter()

        def ekle(x, y):
            i = (y * w + x) * n
            sayac[(veri[i] // 8 * 8 + 4, veri[i + 1] // 8 * 8 + 4, veri[i + 2] // 8 * 8 + 4)] += 1

        for x in range(w):
            ekle(x, 0)
            ekle(x, h - 1)
        for y in range(h):
            ekle(0, y)
            ekle(w - 1, y)
        (rr, gg, bb), _ = sayac.most_common(1)[0]
        renk = tuple(min(v, 255) / 255 for v in (rr, gg, bb))
        if all(v > 0.94 for v in renk):     # beyaza çok yakınsa tam beyaz
            return (1, 1, 1)
        return renk
    except Exception:
        return (1, 1, 1)


def _yon_acisi(yon):
    """Satır yönünden insert_text'in döndürme açısı (0/90/180/270)."""
    dx, dy = yon
    if abs(dx) >= abs(dy):
        return 0 if dx >= 0 else 180
    return 90 if dy < 0 else 270


def _goruntu_noktasi(page, x, y):
    """Ekranda görünen (döndürülmüş) sayfa koordinatını PDF'in kendi koordinatına çevirir."""
    return pymupdf.Point(x, y) * page.derotation_matrix


def satir_yaz(page, taban, metin, boyut, renk, font_yolu, aci=0, morph=None, opaklik=1):
    """Bir satırı kelime kelime yazar. (Tek parça yazılınca PDF'ten kopyalanan
    yazıda boşluklar tuhaf bir karaktere dönüşüyor; kelime kelime yazınca düzgün.)
    opaklik < 1: yarı saydam (filigran, v4.5)."""
    f = font_nesnesi(font_yolu)
    yon = YON[aci % 360]
    bosluk = f.text_length(" ", fontsize=boyut)
    x, y = taban
    ad = _font_kisa_ad(font_yolu, page)
    for kelime in metin.split(" "):
        if kelime:
            page.insert_text((x, y), kelime, fontsize=boyut, fontfile=font_yolu,
                             fontname=ad, color=renk, rotate=aci, morph=morph,
                             fill_opacity=opaklik)
        adim = f.text_length(kelime, fontsize=boyut) + bosluk
        x, y = x + yon[0] * adim, y + yon[1] * adim


def _font_kisa_ad(yol, page=None):
    """Sayfaya eklenen yazı tipinin PDF'teki adı. Aynı ad sayfada daha önce kaydedilmiş
    (küçültülmüş: sadece kullanılan harfler) bir yazı tipine aitse yeni ad seçilir;
    yoksa o yazı tipi yeniden kullanılıyor, içinde olmayan harfler/✔ ✘ kutu (□)
    görünüyordu (kaydedilmiş PDF tekrar açılıp yazı eklenince)."""
    ad = "PDZ" + re.sub(r"[^A-Za-z0-9]", "", os.path.splitext(os.path.basename(yol))[0])
    if page is None:
        return ad
    var = {f[4]: f[3] for f in page.get_fonts()}          # PDF'teki ad: yazı tipi adı
    aday, k = ad, 1
    while aday in var and "+" in var[aday]:               # "ABCDEF+Arial": küçültülmüş
        k += 1
        aday = f"{ad}{k}"
    return aday


def ustunu_kapat(page, rect, renk, metin_kutusu=None):
    """Kutudaki yazıyı PDF'ten siler (çizgilere ve resimlere dokunmaz),
    sonra kutuyu arka plan rengiyle boyar (taranmış PDF'te yazı resmini de örter)."""
    sil = pymupdf.Rect(metin_kutusu or rect)
    # üst/alt satırdaki harflere değmesin diye silme kutusu biraz daraltılır
    pay = sil.height * 0.22
    sil = pymupdf.Rect(sil.x0 + 0.3, sil.y0 + pay, sil.x1 - 0.3, sil.y1 - pay)
    if not sil.is_empty:
        page.add_redact_annot(sil)
        page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE,
                              graphics=pymupdf.PDF_REDACT_LINE_ART_NONE)
    page.draw_rect(pymupdf.Rect(rect), color=None, fill=renk, overlay=True, width=0)


def karart(page, rect):
    """Kalıcı siyah karartma (v4.6). Ortası kutunun içinde kalan harfler (görünmez OCR
    yazısı dahil) silinir; komşu satırlar ve kutudan taşan harfler kalır. Resimlerin kutuya
    düşen pikselleri silinir, kutunun tamamen örttüğü çizimler kaldırılır, üstü siyah olur."""
    rect = pymupdf.Rect(rect)
    seritler = []                       # her satırdaki ardışık harflerin ortalarından geçen çizgi
    for b in page.get_text("rawdict", flags=YAZI_BAYRAK)["blocks"]:
        for l in b.get("lines", ()):
            for s in l["spans"]:
                dizi = None
                for c in s["chars"]:
                    r = pymupdf.Rect(c["bbox"])
                    m = pymupdf.Point((r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2)
                    if m in rect:
                        dizi = [m, m] if dizi is None else [dizi[0], m]
                    elif dizi is not None:
                        seritler.append(dizi)
                        dizi = None
                if dizi is not None:
                    seritler.append(dizi)
    for a, z in seritler:
        page.add_redact_annot(pymupdf.Rect(min(a.x, z.x) - .05, min(a.y, z.y) - .05,
                                           max(a.x, z.x) + .05, max(a.y, z.y) + .05))
    if seritler:
        page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_NONE,
                              graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
                              text=pymupdf.PDF_REDACT_TEXT_REMOVE)
    page.add_redact_annot(rect, fill=(0, 0, 0))
    page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_PIXELS,
                          graphics=pymupdf.PDF_REDACT_LINE_ART_REMOVE_IF_COVERED,
                          text=pymupdf.PDF_REDACT_TEXT_NONE)


# ----------------------------------------------------------------------
#  PDF'in içindeki resimler (logo, imza resmi vb.): "✥ Taşı" aracı için
# ----------------------------------------------------------------------
def sayfa_resimleri(page):
    """Sayfadaki taşınabilir resimler: {"rect": döndürülmemiş kutu, "xref", "no"}.
    Sayfanın neredeyse tamamını kaplayan resimler (taranmış sayfanın kendisi) ve
    çok küçük olanlar alınmaz. Bazı taranmış PDF'lerde sayfa, sayfa genişliğinde
    ince şeritler hâlinde durur: sayfanın boyu ya da eni boyunca uzanan resimler de
    alınmaz."""
    s = page.cropbox                         # döndürülmemiş sayfa ölçüsü
    alan = s.width * s.height

    def uygun(r):
        return not (r.is_empty or r.width < 3 or r.height < 3
                    or r.width * r.height > 0.8 * alan
                    or r.width > 0.9 * s.width or r.height > 0.9 * s.height)
    try:
        page._image_info = None              # PyMuPDF önbelleği: sayfa değişmiş olabilir
        if not any(uygun(pymupdf.Rect(b["bbox"])) for b in page.get_image_info()):
            return []                        # (xref bulmak yavaş: gerekmedikçe yapılmaz)
        page._image_info = None
        bilgiler = page.get_image_info(xrefs=True)
    except Exception:
        return []
    tum = [pymupdf.Rect(x["bbox"]) for x in bilgiler]
    return [{"rect": tum[i], "xref": b.get("xref", 0), "no": i, "tum": tum}
            for i, b in enumerate(bilgiler) if uygun(tum[i])]


def noktadaki_resim(resimler, nokta):
    """Noktadaki resim (yoksa None). Üst üste binenlerde en küçüğü."""
    adaylar = [r for r in resimler if r["rect"].contains(nokta)]
    return min(adaylar, key=lambda r: r["rect"].width * r["rect"].height) if adaylar else None


def _resim_pil(doc, xref):
    """Resmin kendisi (saydamlığıyla) PIL resmi olarak; olmazsa None."""
    from PIL import Image
    try:
        pix = pymupdf.Pixmap(doc, xref)
        if pix.colorspace and pix.colorspace.n > 3:
            pix = pymupdf.Pixmap(pymupdf.csRGB, pix)
        smask = doc.extract_image(xref).get("smask", 0)
        if smask:
            maske = pymupdf.Pixmap(doc, smask)
            if pix.alpha:
                pix = pymupdf.Pixmap(pix, 0)
            pix = pymupdf.Pixmap(pix, maske)
        if pix.colorspace is None or pix.colorspace.n == 1:
            mod = "LA" if pix.alpha else "L"
        else:
            mod = "RGBA" if pix.alpha else "RGB"
        return Image.frombytes(mod, (pix.width, pix.height), pix.samples).convert("RGBA")
    except Exception:
        return None


def resim_verisi(page, resim):
    """Resmin ekranda göründüğü yönde PNG verisi. Resim PDF'e döndürülmüş ya da
    aynalanmış konmuş olabilir: sayfadaki görüntüsüyle 8 yön karşılaştırılıp doğrusu
    seçilir. Resim okunamazsa sayfadaki görüntüsü (arkasıyla birlikte) alınır."""
    from PIL import Image, ImageChops
    g = resim["rect"] * page.rotation_matrix
    g.normalize()
    olcek = min(4.0, max(1.0, 600 / max(g.width, g.height)))
    goruntu = page.get_pixmap(matrix=pymupdf.Matrix(olcek, olcek), clip=g, alpha=False,
                              colorspace=pymupdf.csRGB)
    ekran = Image.frombytes("RGB", (goruntu.width, goruntu.height), goruntu.samples)
    asil = _resim_pil(page.parent, resim["xref"]) if resim["xref"] else None
    if asil is None:
        secilen = ekran
    else:
        kucuk = ekran.convert("L").resize((48, 48))
        T = Image.Transpose
        yonler = [None, T.ROTATE_90, T.ROTATE_180, T.ROTATE_270, T.FLIP_LEFT_RIGHT,
                  T.FLIP_TOP_BOTTOM, T.TRANSPOSE, T.TRANSVERSE]
        en_iyi, secilen = None, asil
        for y in yonler:
            aday = asil if y is None else asil.transpose(y)
            beyaz = Image.new("RGBA", aday.size, (255, 255, 255, 255))
            duz = Image.alpha_composite(beyaz, aday).convert("L").resize((48, 48))
            fark = sum(ImageChops.difference(duz, kucuk).getdata())
            if en_iyi is None or fark < en_iyi:
                en_iyi, secilen = fark, aday
    tampon = io.BytesIO()
    secilen.save(tampon, format="PNG")
    return tampon.getvalue()


def resmi_kaldir(page, resim):
    """Resmi sayfadan kaldırır (diğer sayfalardaki aynı resme dokunmaz). Başka bir
    resimle üst üste biniyorsa ve ayrı bir yer bulunamazsa kâğıt rengiyle örter.
    Dönüş: True = resim gerçekten kaldırıldı."""
    r = resim["rect"]
    digerleri = [x for i, x in enumerate(resim["tum"]) if i != resim["no"]]
    yer = None
    for fy in (0.5, 0.3, 0.7, 0.15, 0.85):
        for fx in (0.5, 0.3, 0.7, 0.15, 0.85):
            px, py = r.x0 + r.width * fx, r.y0 + r.height * fy
            k = pymupdf.Rect(px - 0.4, py - 0.4, px + 0.4, py + 0.4)
            if not any(k.intersects(d) for d in digerleri):
                yer = k
                break
        if yer is not None:
            break
    def say():
        page._image_info = None
        return len(page.get_image_info())
    if yer is not None:
        once = say()
        page.add_redact_annot(yer, fill=False)
        page.apply_redactions(images=pymupdf.PDF_REDACT_IMAGE_REMOVE,
                              graphics=pymupdf.PDF_REDACT_LINE_ART_NONE,
                              text=pymupdf.PDF_REDACT_TEXT_NONE)
        if say() < once:
            return True
    page.draw_rect(r, color=None, fill=arka_plan_rengi(page, r), overlay=True, width=0)
    return False


# ----------------------------------------------------------------------
#  Eklenen parçalar (yazı / kaşe). Kaydedilene kadar ayrı tutulur; böylece
#  taşınabilir, büyütülebilir, düzeltilebilir, silinebilir.
#  Koordinatlar sayfanın kendi (döndürülmemiş) koordinatlarıdır; sayfa
#  döndürülünce parça da sayfayla birlikte döner.
# ----------------------------------------------------------------------
YON = {0: (1, 0), 90: (0, -1), 180: (-1, 0), 270: (0, 1)}   # yazının ilerlediği yön
SATIR_ARALIGI = 1.2


def yazi_nesnesi(metin, x, y, boyut, renk, font_yolu, aci=0, saga=False, kalin=False,
                 italik=False, kaynak_font=""):
    """(x, y): ilk satırın taban çizgisinin başlangıcı (sağa yaslıda en uzun satırın)."""
    return {"tur": "yazi", "metin": metin, "x": float(x), "y": float(y), "boyut": float(boyut),
            "renk": tuple(renk), "font": font_yolu, "aci": int(aci) % 360, "saga": bool(saga),
            "kalin": bool(kalin), "italik": bool(italik), "kaynak_font": kaynak_font}


def resim_nesnesi(rect, veri, ad, aci=0):
    r = pymupdf.Rect(rect)
    return {"tur": "resim", "rect": tuple(r), "veri": veri, "ad": ad, "aci": int(aci) % 360}


def _yazi_olcu(n):
    f = font_nesnesi(n["font"])
    satirlar = n["metin"].split("\n")
    gen = [f.text_length(s, fontsize=n["boyut"]) for s in satirlar]
    return f, satirlar, gen, max(gen) if gen else 0


def nesne_kutusu(n):
    """Parçanın sayfadaki kutusu (döndürülmemiş koordinat)."""
    if n["tur"] == "resim":
        return pymupdf.Rect(n["rect"])
    f, satirlar, gen, w = _yazi_olcu(n)
    fs = n["boyut"]
    d = YON[n["aci"]]
    a = (-d[1], d[0])                     # satırların alta doğru ilerlediği yön
    ust = -f.ascender * fs
    alt = (len(satirlar) - 1) * SATIR_ARALIGI * fs - f.descender * fs
    noktalar = [pymupdf.Point(n["x"] + d[0] * u + a[0] * v, n["y"] + d[1] * u + a[1] * v)
                for u in (0, max(w, 1)) for v in (ust, alt)]
    r = pymupdf.Rect(noktalar[0], noktalar[0])
    for p in noktalar[1:]:
        r |= p
    return r


def _dondur(nokta, merkez, aci):
    """Noktayı merkez etrafında aci derece döndürür (ekranda saat yönünde +)."""
    r = math.radians(aci)
    dx, dy = nokta.x - merkez.x, nokta.y - merkez.y
    return pymupdf.Point(merkez.x + dx * math.cos(r) - dy * math.sin(r),
                         merkez.y + dx * math.sin(r) + dy * math.cos(r))


def nesne_koseleri(page, n):
    """Parçanın dönme açısı uygulanmış 4 köşesi (ekranda görünen sayfa koordinatı):
    sol üst, sağ üst, sağ alt, sol alt."""
    g = nesne_kutusu(n) * page.rotation_matrix
    m = pymupdf.Point((g.x0 + g.x1) / 2, (g.y0 + g.y1) / 2)
    aci = n.get("donme", 0)
    return [_dondur(q, m, aci) for q in (g.tl, g.tr, g.br, g.bl)]


def nesne_dis_kutusu(page, n):
    """Dönmüş parçayı içine alan kutu (ekranda görünen sayfa koordinatı)."""
    k = nesne_koseleri(page, n)
    return pymupdf.Rect(min(p.x for p in k), min(p.y for p in k),
                        max(p.x for p in k), max(p.y for p in k))


TAM = (0.0, 0.0, 1.0, 1.0)      # kırpılmamış resim (sol, üst, sağ, alt oranları)


def _kirp_coz(k):
    return tuple(float(v) for v in k) if k else TAM


def kirp_gorunene(k, r):
    """Resmin kendi çerçevesindeki kırpma oranlarını ekranda görünen çerçeveye çevirir.
    r: resmin ekranda dönüklüğü (sayfa döndürmesi - resmin konduğu açı), 90'ın katı."""
    l, t, rr, b = k
    esle = {0: lambda u, v: (u, v), 90: lambda u, v: (1 - v, u),
            180: lambda u, v: (1 - u, 1 - v), 270: lambda u, v: (v, 1 - u)}[int(r) % 360]
    noktalar = [esle(u, v) for u in (l, rr) for v in (t, b)]
    xs = [p[0] for p in noktalar]
    ys = [p[1] for p in noktalar]
    return (min(xs), min(ys), max(xs), max(ys))


def kirp_resme(kv, r):
    """kirp_gorunene'nin tersi: ekrandaki oranlar -> resmin kendi oranları."""
    return kirp_gorunene(kv, (360 - int(r)) % 360)


def resim_donuklugu(page, n):
    """Resmin ekranda (sayfaya konduktan sonra sayfa döndürüldüyse) ne kadar döndüğü."""
    return (page.rotation - n["aci"]) % 360


_ISLENMIS_RESIM = {}


def _kenar_rengi(rgb):
    """Resmin dış kenarındaki piksellerin ortalama rengi (çoğunlukla kâğıdın rengi)."""
    w, h = rgb.size
    px = rgb.load()
    adim = max(1, max(w, h) // 200)
    noktalar = ([px[x, 0] for x in range(0, w, adim)] + [px[x, h - 1] for x in range(0, w, adim)] +
                [px[0, y] for y in range(0, h, adim)] + [px[w - 1, y] for y in range(0, h, adim)])
    return tuple(round(sum(p[i] for p in noktalar) / len(noktalar)) for i in range(3))


def zemini_sil(im):
    """Kaşe/imza resminin kâğıt zeminini (beyaz ya da açık renk) saydam yapar, mürekkep kalır.
    Her pikselin en koyu renk kanalına bakılır: kırmızı/mavi mürekkep koyu sayılır."""
    from PIL import ImageChops
    rgb = im.convert("RGB")
    kagit = min(_kenar_rengi(rgb))
    ust = max(170, min(kagit - 12, 240)) if kagit > 150 else 235   # bundan açığı tam saydam
    alt = ust - 55                                                   # bundan koyusu tam dolu
    r, g, b = rgb.split()
    en_koyu = ImageChops.darker(ImageChops.darker(r, g), b)
    tablo = [255 if v <= alt else 0 if v >= ust else round(255 * (ust - v) / (ust - alt))
             for v in range(256)]
    alfa = ImageChops.multiply(en_koyu.point(tablo), im.getchannel("A"))
    im = im.copy()
    im.putalpha(alfa)
    return im


def islenmis_resim(veri, kirp=None, donme=0, saydam=False):
    """Resmi kırpar, istenirse zeminini siler ve saat yönünde döndürür (köşeler saydam);
    PNG baytları döndürür. Hiçbiri yoksa resmin kendisi döner."""
    kirp = _kirp_coz(kirp)
    donme = donme % 360
    if kirp == TAM and not donme and not saydam:
        return veri
    anahtar = (hash(veri), tuple(round(v, 5) for v in kirp), round(donme, 2), bool(saydam))
    if anahtar not in _ISLENMIS_RESIM:
        from PIL import Image
        im = Image.open(io.BytesIO(veri)).convert("RGBA")
        if saydam:
            im = zemini_sil(im)
        if kirp != TAM:
            w, h = im.size
            l, t, r, b = kirp
            kutu = (round(l * w), round(t * h), max(round(r * w), round(l * w) + 1),
                    max(round(b * h), round(t * h) + 1))
            im = im.crop(kutu)
        if donme:
            # Renk ve saydamlık ayrı döndürülür; açılan köşeler resmin kenar rengiyle doldurulur.
            # (Siyahla doldurulunca PDF'te kaşenin kenarında ince gri bir çizgi görünüyordu.)
            rgb, alfa = im.convert("RGB"), im.getchannel("A")
            kenar = _kenar_rengi(rgb)
            rgb = rgb.rotate(-donme, resample=Image.BICUBIC, expand=True, fillcolor=kenar)
            alfa = alfa.rotate(-donme, resample=Image.BICUBIC, expand=True, fillcolor=0)
            rgb.putalpha(alfa)
            im = rgb
        cikti = io.BytesIO()
        im.save(cikti, "PNG")
        if len(_ISLENMIS_RESIM) > 40:
            _ISLENMIS_RESIM.pop(next(iter(_ISLENMIS_RESIM)))
        _ISLENMIS_RESIM[anahtar] = cikti.getvalue()
    return _ISLENMIS_RESIM[anahtar]


def solgun_resim(veri, kirp):
    """Kırparken gösterilecek resim: kırpılacak (dışarıda kalan) kısım soluk."""
    from PIL import Image
    im = Image.open(io.BytesIO(veri)).convert("RGBA")
    w, h = im.size
    l, t, r, b = _kirp_coz(kirp)
    kutu = (round(l * w), round(t * h), round(r * w), round(b * h))
    a = im.getchannel("A")
    soluk = a.point(lambda v: int(v * 0.28))
    soluk.paste(a.crop(kutu), kutu[:2])
    im.putalpha(soluk)
    cikti = io.BytesIO()
    im.save(cikti, "PNG")
    return cikti.getvalue()


def bos_kenarsiz_kirp(veri, kirp):
    """Geçerli kırpmanın içindeki boş (beyaz ya da saydam) kenarları atınca kalan kırpma
    (resmin kendi oranlarıyla). Mürekkep yoksa None."""
    from PIL import Image, ImageChops
    im = Image.open(io.BytesIO(veri)).convert("RGBA")
    w, h = im.size
    l, t, r, b = _kirp_coz(kirp)
    kutu = (round(l * w), round(t * h), max(round(r * w), round(l * w) + 1),
            max(round(b * h), round(t * h) + 1))
    parca = im.crop(kutu)
    koyu = parca.convert("L").point(lambda v: 255 if v < 225 else 0)      # beyaz/açık gri değil
    dolu = parca.getchannel("A").point(lambda v: 255 if v > 20 else 0)   # saydam değil
    bk = ImageChops.multiply(koyu, dolu).getbbox()
    if not bk:
        return None
    pw, ph = parca.size
    pay_x = pay_y = max(1, round(max(w, h) * 0.01))      # boşluk resmin tamamına göre sabit
    bk = (max(0, bk[0] - pay_x), max(0, bk[1] - pay_y), min(pw, bk[2] + pay_x), min(ph, bk[3] + pay_y))
    return ((kutu[0] + bk[0]) / w, (kutu[1] + bk[1]) / h, (kutu[0] + bk[2]) / w, (kutu[1] + bk[3]) / h)


def don_yerlestir(alt, pivot, aci):
    """'alt' kutusu pivot etrafında aci kadar dönmüş gibi dursun diye, kendi merkezi etrafında
    aci kadar döndürülecek kutunun yeri (ekranda görünen koordinat)."""
    m = pymupdf.Point((alt.x0 + alt.x1) / 2, (alt.y0 + alt.y1) / 2)
    m2 = _dondur(m, pivot, aci)
    dx, dy = m2.x - m.x, m2.y - m.y
    return pymupdf.Rect(alt.x0 + dx, alt.y0 + dy, alt.x1 + dx, alt.y1 + dy)


def nesne_ciz(page, n):
    """Parçayı PDF sayfasına işler."""
    donme = n.get("donme", 0) % 360
    if n["tur"] == "resim":
        veri = islenmis_resim(n["veri"], n.get("kirp"), saydam=n.get("saydam", False))
        if donme:
            # Çevrilmiş resim: resmin kendisi döndürülmez (kenarında gri çizgi kalıyordu ve
            # netliği azalıyordu); düz hâliyle küçük bir sayfaya konup o sayfa döndürülerek basılır.
            r = nesne_dis_kutusu(page, n) * page.derotation_matrix
            r.normalize()
            from PIL import Image
            w, h = Image.open(io.BytesIO(veri)).size
            kaynak = pymupdf.open()
            kp = kaynak.new_page(width=w, height=h)
            kp.insert_image(kp.rect, stream=veri)
            page.show_pdf_page(r, kaynak, 0, keep_proportion=True, overlay=True,
                               rotate=(n["aci"] - donme))
            kaynak.close()
        else:
            page.insert_image(pymupdf.Rect(n["rect"]), stream=veri, keep_proportion=True,
                              overlay=True, rotate=n["aci"])
        return
    morph = None
    if donme:
        g = nesne_kutusu(n)
        morph = (pymupdf.Point((g.x0 + g.x1) / 2, (g.y0 + g.y1) / 2), pymupdf.Matrix(-donme))
    f, satirlar, gen, w = _yazi_olcu(n)
    fs = n["boyut"]
    d = YON[n["aci"]]
    a = (-d[1], d[0])
    for i, (s, sw) in enumerate(zip(satirlar, gen)):
        if not s.strip():
            continue
        kay = (w - sw) if n["saga"] else 0
        x = n["x"] + d[0] * kay + a[0] * i * SATIR_ARALIGI * fs
        y = n["y"] + d[1] * kay + a[1] * i * SATIR_ARALIGI * fs
        satir_yaz(page, (x, y), s, fs, n["renk"], n["font"], n["aci"], morph,
                  n.get("opaklik", 1))


# ---- filigran (v4.5): her sayfaya ortalanmış, yarı saydam yazı parçası
FILIGRAN_RENKLERI = [("Gri", (0.45, 0.45, 0.45)), ("Kırmızı", (0.85, 0.1, 0.1)),
                     ("Mavi", (0.1, 0.25, 0.75))]
FILIGRAN_KOYULUK = [("Açık", 0.15), ("Orta", 0.3), ("Koyu", 0.5)]


def filigran_nesnesi(page, metin, renk, opaklik, capraz=True):
    """Sayfanın (ekranda görünen hâlinin) ortasına, sayfayı dolduracak büyüklükte filigran.
    capraz: sol alttan sağ üste doğru; değilse yatay."""
    font = yazi_tipi_sec("", True)
    f = font_nesnesi(font)
    satirlar = metin.split("\n")
    uzun = max(f.text_length(s, fontsize=1) for s in satirlar) or 1
    yuksek = (f.ascender - f.descender) + SATIR_ARALIGI * (len(satirlar) - 1)
    pw, ph = page.rect.width, page.rect.height
    if capraz:
        a = math.atan2(ph, pw)
        c, s = math.cos(a), math.sin(a)
        boyut = min(0.8 * pw / (uzun * c + yuksek * s), 0.8 * ph / (uzun * s + yuksek * c))
        donme = round(-math.degrees(a)) % 360
    else:
        boyut = min(0.8 * pw / uzun, 0.8 * ph / yuksek)
        donme = 0
    boyut = round(max(8, min(boyut, 160)) * 2) / 2
    n = ekle_nesnesi(page, metin, (0, 0), boyut, renk, font, kalin=True)
    n.update(donme=donme, opaklik=float(opaklik), filigran=True)
    g = nesne_kutusu(n) * page.rotation_matrix          # görünen sayfadaki kutusu
    g.normalize()
    m = page.rect
    v = (pymupdf.Point((m.x0 + m.x1 - g.x0 - g.x1) / 2, (m.y0 + m.y1 - g.y0 - g.y1) / 2)
         * page.derotation_matrix - pymupdf.Point(0, 0) * page.derotation_matrix)
    nesne_kaydir(n, v.x, v.y)
    return n


def nesne_kaydir(n, dx, dy):
    """Parçayı (döndürülmemiş koordinatta) dx, dy kadar kaydırır."""
    if n["tur"] == "resim":
        n["rect"] = tuple(pymupdf.Rect(n["rect"]) + (dx, dy, dx, dy))
    else:
        n["x"] += dx
        n["y"] += dy


def sayfada_tut(page, n):
    """Parça sayfanın dışına taşmışsa (ekranda görünen) sayfanın içine geri iter."""
    g = nesne_dis_kutusu(page, n)
    s = page.rect
    dx = (s.x0 - g.x0) if g.x0 < s.x0 else (s.x1 - g.x1 if g.x1 > s.x1 else 0)
    dy = (s.y0 - g.y0) if g.y0 < s.y0 else (s.y1 - g.y1 if g.y1 > s.y1 else 0)
    if g.width > s.width:
        dx = s.x0 - g.x0
    if g.height > s.height:
        dy = s.y0 - g.y0
    if dx or dy:
        v = pymupdf.Point(dx, dy) * page.derotation_matrix -             pymupdf.Point(0, 0) * page.derotation_matrix
        nesne_kaydir(n, v.x, v.y)


def yazi_metnini_degistir(n, metin, boyut, renk, kalin_font):
    """Yazı parçasının yazısını/biçimini değiştirir. Sağa yaslıysa sağ kenar yerinde kalır."""
    eski_w = _yazi_olcu(n)[3]
    n.update(metin=metin, boyut=float(boyut), renk=tuple(renk), font=kalin_font)
    if n["saga"]:
        fark = eski_w - _yazi_olcu(n)[3]
        d = YON[n["aci"]]
        n["x"] += d[0] * fark
        n["y"] += d[1] * fark


def ekle_nesnesi(page, metin, sol_ust_gorunen, boyut, renk, font_yolu, kalin=False):
    """Ekranda görünen sol üst köşeden başlayan, ekranda düz okunan yazı parçası."""
    f = font_nesnesi(font_yolu)
    x, y = sol_ust_gorunen
    taban = _goruntu_noktasi(page, x, y + f.ascender * boyut)
    return yazi_nesnesi(metin, taban.x, taban.y, boyut, renk, font_yolu, page.rotation,
                        kalin=kalin)


def parca_nesnesi(parca, yeni, boyut, renk, kalin, saga_yasla):
    """Tıklanan yazının yerine yazılacak parça."""
    font_yolu = yazi_tipi_sec(parca["font"], kalin, parca["italik"])
    aci = _yon_acisi(parca["yon"])
    o = parca["origin"]
    n = yazi_nesnesi(yeni, o.x, o.y, boyut, renk, font_yolu, aci, saga_yasla and aci == 0,
                     kalin, parca["italik"], parca["font"])
    if n["saga"]:
        n["x"] = parca["rect"].x1 - _yazi_olcu(n)[3]
    return n


def kutu_nesnesi(page, rect_gorunen, yeni, boyut, renk, kalin, saga_yasla, font_adi=""):
    """Çizilen kutunun içine (dikeyde ortalı) yazılacak parça."""
    rg = pymupdf.Rect(rect_gorunen)
    font_yolu = yazi_tipi_sec(font_adi, kalin)
    f = font_nesnesi(font_yolu)
    satirlar = yeni.split("\n")
    w = max(f.text_length(s, fontsize=boyut) for s in satirlar)
    yukseklik = (f.ascender - f.descender) * boyut + SATIR_ARALIGI * boyut * (len(satirlar) - 1)
    ust = rg.y0 + (rg.height - yukseklik) / 2
    x = rg.x1 - 1.5 - w if saga_yasla else rg.x0 + 1.5
    taban = _goruntu_noktasi(page, x, ust + f.ascender * boyut)
    return yazi_nesnesi(yeni, taban.x, taban.y, boyut, renk, font_yolu, page.rotation,
                        saga_yasla, kalin, False, font_adi)


def kase_nesnesi(page, kutu_gorunen, veri, ad):
    """Kaşe/imza parçası. Kutu, resmin oranına göre daraltılıp ortalanır."""
    pix = pymupdf.Pixmap(veri)
    oran = pix.width / max(pix.height, 1)
    k = pymupdf.Rect(kutu_gorunen)
    if k.width / max(k.height, 0.01) > oran:
        w = k.height * oran
        k = pymupdf.Rect(k.x0 + (k.width - w) / 2, k.y0, k.x0 + (k.width + w) / 2, k.y1)
    else:
        h = k.width / oran
        k = pymupdf.Rect(k.x0, k.y0 + (k.height - h) / 2, k.x1, k.y0 + (k.height + h) / 2)
    r = k * page.derotation_matrix
    r.normalize()
    return resim_nesnesi(r, veri, ad, page.rotation)


def kutu_kapat(page, rect_gorunen, arka=None, siyah=False):
    """Görünen sayfa koordinatındaki kutunun üstünü kâğıt rengiyle kapatır (yazı silinir).
    siyah=True: kalıcı siyah karartma (karart)."""
    rect = pymupdf.Rect(rect_gorunen) * page.derotation_matrix
    rect.normalize()
    if siyah:
        karart(page, rect)
        return
    ustunu_kapat(page, rect, arka_plan_rengi(page, rect) if arka is None else arka)


def kutudaki_yazi(page, rect):
    """Kutudaki yazı (varsa) ve ilk yazının büyüklüğü/rengi."""
    metin = page.get_textbox(rect).strip()
    boyut, renk, font, kalin = None, (0, 0, 0), "", False
    for p in sayfa_yazilari(page):
        if rect.intersects(p["rect"]):
            boyut, renk, font, kalin = p["boyut"], p["renk"], p["font"], p["kalin"]
            break
    return metin, boyut, renk, font, kalin


def resim_orani(veri):
    """Resmin genişlik/yükseklik oranı (veri: dosya yolu ya da bayt)."""
    try:
        pix = pymupdf.Pixmap(veri)
        return pix.width / max(pix.height, 1)
    except Exception:
        return 1.5


def sayfalari_dondur(doc, sayfalar, derece):
    for i in sayfalar:
        p = doc[i]
        p.set_rotation((p.rotation + derece) % 360)


def sayfalari_sil(doc, sayfalar):
    doc.delete_pages(sorted(sayfalar))


def sayfalari_tasi(doc, sayfalar, yon):
    """Seçili sayfaları bir yukarı (yon=-1) ya da aşağı (yon=+1) taşır.
    Yeni sıradaki konumlarını ve yeni sırayı (sira[yeni] = eski) döndürür."""
    n = len(doc)
    sira = list(range(n))
    secili = set(sayfalar)
    indeksler = sorted(secili, reverse=(yon > 0))
    for i in indeksler:
        j = sira.index(i)
        k = j + yon
        if 0 <= k < n and sira[k] not in secili:
            sira[j], sira[k] = sira[k], sira[j]
    if sira != list(range(n)):
        doc.select(sira)
    return sorted(sira.index(i) for i in secili), sira


# ----------------------------------------------------------------------
#  Kalem / fosforlu kalem çizgileri: PDF'e "işaretleme" (Ink notu) olarak eklenir.
#  Sayfanın içeriğine basılmaz; Acrobat gibi programlarda da seçilip silinebilir.
# ----------------------------------------------------------------------
KALEM_RENKLERI = [("Kırmızı", (0.85, 0.1, 0.1)), ("Mavi", (0.1, 0.3, 0.85)),
                  ("Siyah", (0.0, 0.0, 0.0)), ("Yeşil", (0.05, 0.55, 0.2))]
KALEM_KALINLIKLARI = [("İnce", 1.0), ("Orta", 2.0), ("Kalın", 4.0)]
FOSFOR_RENK = (1.0, 0.9, 0.0)
FOSFOR_KALINLIK = 12.0
FOSFOR_DONUKLUK = 0.45


def cizgi_ekle(page, noktalar_gorunen, renk, kalinlik, fosfor=False):
    """Ekranda görünen sayfa koordinatındaki noktalardan kalem çizgisi (Ink notu) ekler."""
    nokta = [tuple(q * page.derotation_matrix) for q in noktalar_gorunen]
    if len(nokta) == 1:                          # tek tıklama: nokta
        x, y = nokta[0]
        nokta.append((x + 0.05, y + 0.05))
    a = page.add_ink_annot([nokta])
    a.set_border(width=float(kalinlik))
    a.set_colors(stroke=tuple(renk))
    if fosfor:
        a.set_opacity(FOSFOR_DONUKLUK)
        a.set_blendmode(pymupdf.PDF_BM_Multiply)   # alttaki yazı koyu kalsın
    a.set_info(title=_t(PROGRAM), subject=_t("Fosforlu kalem" if fosfor else "Kalem"))
    a.update()
    return a


_AYLAR_EN = ("Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec")


def bugun_yazisi(gun=None):
    """Sayfaya yazılan tarih. Türkçede 17.12.2026; İngilizcede gün/ay karışmasın diye
    17 Dec 2026 (ay adı Windows'un bölge ayarından bağımsız)."""
    gun = gun or datetime.date.today()
    if DIL == "en":
        return f"{gun.day} {_AYLAR_EN[gun.month - 1]} {gun.year}"
    return f"{gun:%d.%m.%Y}"


def _nokta_dogru_uzakligi(p, a, b):
    """p noktasının a-b doğru parçasına uzaklığı (noktalar (x, y))."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    uz = dx * dx + dy * dy
    t = 0.0 if uz == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / uz))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


SEKILLER = {"dikdortgen": "Dikdörtgen", "daire": "Daire", "ok": "Ok"}


def sekil_ekle(page, tur, a_gorunen, b_gorunen, renk, kalinlik):
    """Ekranda görünen iki nokta arasına dikdörtgen / daire (kutuya sığan elips) / ok
    çizer. Kalem çizgisi gibi PDF notu olarak eklenir (silgiyle silinir)."""
    a = pymupdf.Point(a_gorunen) * page.derotation_matrix
    b = pymupdf.Point(b_gorunen) * page.derotation_matrix
    w = float(kalinlik)
    if tur == "ok":
        n = page.add_line_annot(a, b)
        n.set_line_ends(pymupdf.PDF_ANNOT_LE_NONE, pymupdf.PDF_ANNOT_LE_CLOSED_ARROW)
        n.set_colors(stroke=tuple(renk), fill=tuple(renk))
    else:
        r = pymupdf.Rect(a, b)
        r.normalize()
        r = r + (-w / 2, -w / 2, w / 2, w / 2)        # çizgi, çizilen kutunun üstünden geçsin
        n = (page.add_rect_annot if tur == "dikdortgen" else page.add_circle_annot)(r)
        n.set_colors(stroke=tuple(renk))
    n.set_border(width=w)
    n.set_info(title=_t(PROGRAM), subject=_t(SEKILLER[tur]))
    n.update()
    return n


def _not_cizgileri(a):
    """Notun çizgileri (nokta listeleri): kalem, dikdörtgen, daire, ok."""
    t = a.type[0]
    if t == pymupdf.PDF_ANNOT_INK:
        return a.vertices or []
    if t == pymupdf.PDF_ANNOT_LINE:
        return [a.vertices] if a.vertices else []
    w = float((a.border or {}).get("width") or 1)
    r = a.rect + (w / 2, w / 2, -w / 2, -w / 2)
    if t == pymupdf.PDF_ANNOT_SQUARE:
        return [[r.tl, r.tr, r.br, r.bl, r.tl]]
    mx, my, rx, ry = (r.x0 + r.x1) / 2, (r.y0 + r.y1) / 2, r.width / 2, r.height / 2
    return [[(mx + rx * math.cos(i * math.pi / 24), my + ry * math.sin(i * math.pi / 24))
             for i in range(49)]]


def noktadaki_cizgiler(page, nokta, pay):
    """Noktanın (döndürülmemiş sayfa koordinatı) üstünden geçen kalem çizgilerinin ve
    şekillerin (başka programda çizilmiş olanlar da) xref'leri."""
    bulunan = []
    for a in page.annots(types=[pymupdf.PDF_ANNOT_INK, pymupdf.PDF_ANNOT_SQUARE,
                                pymupdf.PDF_ANNOT_CIRCLE, pymupdf.PDF_ANNOT_LINE]):
        w = float((a.border or {}).get("width") or 1)
        tol = pay + max(w, 1) / 2
        if not (a.rect + (-tol, -tol, tol, tol)).contains(nokta):
            continue
        for cizgi in _not_cizgileri(a):
            if len(cizgi) == 1:
                cizgi = [cizgi[0], cizgi[0]]
            if any(_nokta_dogru_uzakligi(nokta, cizgi[i], cizgi[i + 1]) <= tol
                   for i in range(len(cizgi) - 1)):
                bulunan.append(a.xref)
                break
    return bulunan


def cizgileri_sil(page, xrefler):
    for x in xrefler:
        a = page.load_annot(x)
        if a is not None:
            page.delete_annot(a)


# ----------------------------------------------------------------------
#  Yapışkan not (PDF "Text" notu) ve ✔ ✘ işaretleri
# ----------------------------------------------------------------------
ISARET_FONTU = os.path.join(FONT_KLASORU, "seguisym.ttf")    # ✔ ✘ işaretleri bu yazı tipinde
TIK, CARPI = "✔", "✘"


def isaret_fontu():
    return ISARET_FONTU if os.path.exists(ISARET_FONTU) else yazi_tipi_sec("")


def not_ekle(page, nokta_gorunen, metin):
    """Ekranda görünen noktaya (simgenin ortası) yapışkan not ekler."""
    u = nokta_gorunen * page.derotation_matrix
    a = page.add_text_annot(u, metin, icon="Note")
    # simgenin ortası tıklanan yere gelsin. Döndürülmüş sayfada set_rect verilen kutuyu biraz
    # kaydırarak koyuyor; kayma sabit olduğu için ikinci denemede düzeltilir.
    kutu = a.rect
    for _ in range(2):
        r = a.rect
        d = (u.x - (r.x0 + r.x1) / 2, u.y - (r.y0 + r.y1) / 2)
        if abs(d[0]) < 0.01 and abs(d[1]) < 0.01:
            break
        kutu = kutu + d * 2
        a.set_rect(kutu)
    a.set_colors(stroke=(1.0, 0.85, 0.2))
    a.set_info(title=_t(PROGRAM), content=metin)
    a.update()
    return a


def not_tasi(page, xref, merkez_gorunen):
    """Yapışkan notu, simgesinin ortası ekranda görünen noktaya gelecek şekilde taşır
    (sayfanın içinde kalır)."""
    a = page.load_annot(xref)
    r = a.rect
    yarim_w, yarim_h = r.width / 2, r.height / 2
    s = page.rect * page.derotation_matrix
    s.normalize()
    u = pymupdf.Point(merkez_gorunen) * page.derotation_matrix
    u = pymupdf.Point(min(max(u.x, s.x0 + yarim_w), s.x1 - yarim_w),
                      min(max(u.y, s.y0 + yarim_h), s.y1 - yarim_h))
    kutu = pymupdf.Rect(u.x - yarim_w, u.y - yarim_h, u.x + yarim_w, u.y + yarim_h)
    a.set_rect(kutu)
    for _ in range(2):          # döndürülmüş sayfada set_rect biraz kaydırıyor (not_ekle'ye bkz.)
        r = a.rect
        d = (u.x - (r.x0 + r.x1) / 2, u.y - (r.y0 + r.y1) / 2)
        if abs(d[0]) < 0.01 and abs(d[1]) < 0.01:
            break
        kutu = kutu + d * 2
        a.set_rect(kutu)
    a.update()


def noktadaki_not(page, nokta, pay=2):
    """Noktanın (döndürülmemiş sayfa koordinatı) üstündeki yapışkan notun xref'i."""
    for a in page.annots(types=[pymupdf.PDF_ANNOT_TEXT]):
        if (a.rect + (-pay, -pay, pay, pay)).contains(nokta):
            return a.xref
    return None


# ----------------------------------------------------------------------
#  Ara / Değiştir
# ----------------------------------------------------------------------
_TR_ESLER = {"i": "iİ", "İ": "İi", "ı": "ıI", "I": "Iı"}


def arama_deseni(aranan):
    """Büyük/küçük harf (Türkçe i-İ, ı-I dahil) fark etmeksizin arayan desen."""
    parcalar = []
    for c in aranan:
        if c in _TR_ESLER:
            parcalar.append("[" + _TR_ESLER[c] + "]")
        elif c.isspace():
            parcalar.append(r"\s+")
        else:
            parcalar.append(re.escape(c))
    return re.compile("".join(parcalar), re.I)


# ----------------------------------------------------------------------
#  Taranmış sayfada arama: Windows'un yazı tanıması (OCR, internet gerekmez)
# ----------------------------------------------------------------------
# yazı okurken resimleri açma (büyük taranmış PDF'te aramayı çok yavaşlatıyordu)
YAZI_BAYRAK = pymupdf.TEXTFLAGS_RAWDICT & ~pymupdf.TEXT_PRESERVE_IMAGES


def taranmis_mi(page):
    """Sayfada seçilebilir (düz) yazı yoksa yazı tanıma gerekir: taranmış sayfa ya da
    yazıları çizgi olarak çizilmiş PDF. Eğik filigran yazıları sayılmaz."""
    yazi = ""
    for b in page.get_text("dict", flags=YAZI_BAYRAK)["blocks"]:
        for l in b.get("lines", []):
            if abs(l["dir"][1]) <= 0.05:
                yazi += "".join(s["text"] for s in l["spans"]).strip()
    if len(yazi) >= 30:
        return False
    return bool(page.get_images()) or len(yazi) == 0 or len(page.get_drawings()) > 50


def ocr_var_mi():
    try:
        import winrt.windows.media.ocr  # noqa: F401
        return True
    except Exception:
        return False


_OCR_MOTOR = None


def _ocr_motor():
    global _OCR_MOTOR
    if _OCR_MOTOR is None:
        from winrt.windows.media.ocr import OcrEngine
        from winrt.windows.globalization import Language
        _OCR_MOTOR = OcrEngine.try_create_from_language(Language("tr"))
        if _OCR_MOTOR is None:
            _OCR_MOTOR = OcrEngine.try_create_from_user_profile_languages()
        if _OCR_MOTOR is None:
            raise RuntimeError(_t("Windows yazı tanıma (OCR) motoru bulunamadı."))
    return _OCR_MOTOR


async def _ocr_async(png):
    from winrt.windows.storage.streams import InMemoryRandomAccessStream, DataWriter
    from winrt.windows.graphics.imaging import BitmapDecoder
    stream = InMemoryRandomAccessStream()
    yaz = DataWriter(stream)
    yaz.write_bytes(png)
    await yaz.store_async()
    yaz.detach_stream()
    stream.seek(0)
    dec = await BitmapDecoder.create_async(stream)
    bmp = await dec.get_software_bitmap_async()
    return await _ocr_motor().recognize_async(bmp)


def ocr_anahtari(page):
    """Sayfanın görünüşü değişmediyse aynı kalan anahtar (tanıma sonucu önbelleği için)."""
    import hashlib
    h = hashlib.md5(page.read_contents())
    h.update(str((page.rotation, tuple(page.rect))).encode())
    for im in page.get_images(full=True):
        try:
            h.update(page.parent.xref_stream_raw(im[0]) or b"")
        except Exception:
            h.update(str(im).encode())
    return h.hexdigest()


def _sayfa_ocr_yon(page, rot):
    """Sayfayı (ekranda görünen hâlini) rot derece çevirip tanır."""
    import asyncio
    from winrt.windows.media.ocr import OcrEngine
    sinir = OcrEngine.max_image_dimension or 10000
    zoom = 300 / 72
    if max(page.rect.width, page.rect.height) * zoom > sinir:
        zoom = sinir / max(page.rect.width, page.rect.height) * 0.98
    m = pymupdf.Matrix(zoom, zoom).prerotate(rot)
    pix = page.get_pixmap(matrix=m, colorspace=pymupdf.csGRAY, annots=False)
    sonuc = asyncio.run(_ocr_async(pix.tobytes("png")))
    # resim noktası -> sayfa (döndürülmemiş) noktası
    sol_ust = (page.rect * m).tl
    geri = ~m * page.derotation_matrix
    a = math.radians(sonuc.text_angle or 0)
    sa, ca = math.sin(a), math.cos(a)
    satirlar = []
    for line in sonuc.lines:
        satir = []
        for w in line.words:
            r = w.bounding_rect
            x, y = r.x * ca - r.y * sa, r.x * sa + r.y * ca
            kutu = (pymupdf.Rect(x, y, x + r.width, y + r.height) + (sol_ust.x, sol_ust.y,
                                                                    sol_ust.x, sol_ust.y)) * geri
            kutu.normalize()
            satir.append((kutu, w.text))
        if satir:
            satirlar.append(satir)
    return satirlar


def sayfa_ocr(page):
    """Sayfanın tanınan satırları: [[(kutu (döndürülmemiş sayfa koordinatı), kelime), …], …]
    Az yazı çıkarsa sayfa yan/ters taranmış olabilir: öbür yönler de denenir."""
    def harf(st):
        return sum(len(k) for satir in st for _, k in satir)
    duz = _sayfa_ocr_yon(page, 0)
    if harf(duz) >= 40:
        return duz
    # yanlış yönde de bozuk harfler çıkar: en çok harf çıkan yön doğru yöndür
    digerleri = [_sayfa_ocr_yon(page, rot) for rot in (90, 270, 180)]
    en_iyi = max(digerleri, key=harf)
    return en_iyi if harf(en_iyi) > harf(duz) * 1.5 + 20 else duz


def _ocr_yonu(page, satirlar):
    """Tanınan yazının ilerlediği yön (0/90/180/270, döndürülmemiş sayfada). Çok kelimeli
    satırların oyuyla bulunur; yoksa ekranda düz okunan yön."""
    oy = collections.Counter()
    for satir in satirlar:
        if len(satir) < 2:
            continue
        a, z = satir[0][0], satir[-1][0]
        dx = (z.x0 + z.x1 - a.x0 - a.x1) / 2
        dy = (z.y0 + z.y1 - a.y0 - a.y1) / 2
        if dx or dy:
            aci = (0 if dx > 0 else 180) if abs(dx) >= abs(dy) else (270 if dy > 0 else 90)
            oy[aci] += len(satir)
    return oy.most_common(1)[0][0] if oy else page.rotation % 360


def gorunmez_yazi_ekle(page, satirlar):
    """Tanınan kelimeleri (sayfa_ocr sonucu) sayfaya, resimdeki yerlerine oturan görünmez yazı
    olarak ekler: sayfanın görünüşü değişmez, yazı aranır ve kopyalanır (v4.8).
    Eklenen kelime sayısını döndürür."""
    font = yazi_tipi_sec("", False)
    f = font_nesnesi(font)
    ad = _font_kisa_ad(font, page)
    aci = _ocr_yonu(page, satirlar)
    yon = YON[aci]
    asagi = (-yon[1], yon[0])               # harflerin altına doğru
    yatay = aci in (0, 180)
    sayi = 0
    for satir in satirlar:
        boyut = max(3, max(k.height if yatay else k.width for k, _ in satir))
        for k, kelime in satir:
            uz = f.text_length(kelime, fontsize=boyut)
            en = k.width if yatay else k.height
            if not kelime.strip() or uz <= 0 or en <= 0:
                continue
            # kuyruklu harf varsa kutunun altı taban çizgisinden aşağıdadır
            kuyruk = 0.2 * boyut if any(c in "gjpqyçşğQ,;()[]" for c in kelime) else 0
            bas = {0: k.bl, 90: k.br, 180: k.tr, 270: k.tl}[aci]
            nokta = pymupdf.Point(bas.x - asagi[0] * kuyruk, bas.y - asagi[1] * kuyruk)
            olcek = en / uz                 # yazı resimdeki kelimeyle aynı uzunlukta olsun
            page.insert_text(nokta, kelime, fontsize=boyut, fontfile=font, fontname=ad,
                             rotate=aci, render_mode=3,
                             morph=(nokta, pymupdf.Matrix(olcek, 1) if yatay
                                    else pymupdf.Matrix(1, olcek)))
            sayi += 1
    return sayi


def _ocr_satirinda_ara(satir, desen):
    """Tanınan bir satırda arar: [(kutu, çevresi)]. Kelimenin bir kısmı eşleşirse kutu harf
    oranıyla daraltılır."""
    metin, yerler = "", []
    for kutu, kelime in satir:
        if metin:
            metin += " "
        yerler.append((len(metin), len(metin) + len(kelime), kutu))
        metin += kelime
    sonuc = []
    for m in desen.finditer(metin):
        r = None
        for bas, son, kutu in yerler:
            a, b = max(bas, m.start()), min(son, m.end())
            if a >= b:
                continue
            uz = max(1, son - bas)
            yatay = kutu.width >= kutu.height * 0.6 or son - bas == 1
            if yatay:
                parca = pymupdf.Rect(kutu.x0 + kutu.width * (a - bas) / uz, kutu.y0,
                                     kutu.x0 + kutu.width * (b - bas) / uz, kutu.y1)
            else:
                parca = pymupdf.Rect(kutu)
            r = parca if r is None else r | parca
        if r is not None:
            sonuc.append((r, _cevresi(metin, m)))
    return sonuc


def belge_yazili_mi(doc):
    """Belgede seçilebilir (bilgisayarda yazılmış) yazı var mı? Taranmış PDF'te yok."""
    return any(page.get_text("text").strip() for page in doc)


def belgede_ara(doc, aranan, nesneler=(), ocr=None):
    """[(sayfa no, kutu (döndürülmemiş sayfa koordinatı), kaynak, çevresi)], sayfa sırasıyla.
    kaynak None: PDF'teki yazı; (parça kimliği, eşleşme sırası): eklenen/değiştirilen yazı;
    "ocr": taranmış sayfada yazı tanımayla bulunan (değiştirilemez).
    ocr: {sayfa no: sayfa_ocr sonucu} (taranmış sayfalar için).
    çevresi: listede gösterilecek, bulunan yerin bulunduğu satırdan kısa bir parça.
    (PyMuPDF'nin kendi araması Ş/ş, İ/i gibi Türkçe harflerde büyük-küçük ayırıyordu.)"""
    desen = arama_deseni(aranan)
    sonuc = []
    for i, page in enumerate(doc):
        # hızlı ön eleme (v4.1): düz metinde hiç geçmiyorsa harf harf okumaya gerek yok
        # (satır içindeki her eşleşme düz metinde de vardır)
        bloklar = ()
        if desen.search(page.get_text("text", flags=YAZI_BAYRAK)):
            bloklar = page.get_text("rawdict", flags=YAZI_BAYRAK)["blocks"]
        for b in bloklar:
            for satir in b.get("lines", []):
                harfler = [c for s in satir["spans"] for c in s["chars"]]
                metin = "".join(c["c"] for c in harfler)
                for m in desen.finditer(metin):
                    dolu = [c for c in harfler[m.start():m.end()] if not c["c"].isspace()]
                    if not dolu:
                        continue
                    r = pymupdf.Rect(dolu[0]["bbox"])
                    for c in dolu[1:]:
                        r |= pymupdf.Rect(c["bbox"])
                    sonuc.append((i, r, None, _cevresi(metin, m)))
        for satir in (ocr or {}).get(i, ()):
            sonuc.extend((i, r, "ocr", "≈ " + c) for r, c in _ocr_satirinda_ara(satir, desen))
        for n in nesneler:
            if n["sayfa"] == i and n["tur"] == "yazi":
                sonuc.extend((i, nesne_kutusu(n), (n["id"], k), _cevresi(n["metin"], m))
                             for k, m in enumerate(desen.finditer(n["metin"])))
    return sonuc


def _cevresi(metin, m, pay=28):
    """Eşleşmenin önünden ve arkasından kısa bir parça (tek satır)."""
    bas, son = max(0, m.start() - pay), min(len(metin), m.end() + pay)
    parca = " ".join(metin[bas:son].split())
    return ("…" if bas > 0 else "") + parca + ("…" if son < len(metin) else "")


def _secilenleri_degistir(metin, desen, yeni, secilen):
    """Metindeki eşleşmelerden sırası 'secilen' içinde olanları yenisiyle değiştirir."""
    sonuc, son = [], 0
    for j, m in enumerate(desen.finditer(metin)):
        if j in secilen:
            sonuc.append(metin[son:m.start()])
            sonuc.append(yeni)
            son = m.end()
    sonuc.append(metin[son:])
    return "".join(sonuc)


def _yazidaki_yer(parca, kutu):
    """Bulunan kutunun, parçanın yazısı boyunca nerede olduğu (0 = baş, 1 = son)."""
    dx, dy = parca["yon"]
    r = parca["rect"]
    izd = [x * dx + y * dy for x, y in (r.tl, r.tr, r.bl, r.br)]
    a, b = min(izd), max(izd)
    m = ((kutu.x0 + kutu.x1) / 2) * dx + ((kutu.y0 + kutu.y1) / 2) * dy
    return 0.5 if b - a < 0.01 else (m - a) / (b - a)


def parcada_degistir(parca, desen, yeni, kutular):
    """Parçanın yazısında, bulunan kutulara denk gelen eşleşmeleri değiştirir.
    Eşleşme yoksa None."""
    metin = parca["metin"]
    es = list(desen.finditer(metin))
    if not es:
        return None
    secilen = set()
    for k in kutular:
        yer = _yazidaki_yer(parca, k)
        secilen.add(min(range(len(es)),
                        key=lambda j: abs((es[j].start() + es[j].end()) / 2 / len(metin) - yer)))
    return _secilenleri_degistir(metin, desen, yeni, secilen)


def nesneli_kopya(doc, nesneler, sayfalar=None):
    """Belgenin, eklenen parçalar işlenmiş kopyası (kaydetme/ayırma için).
    sayfalar verilirse sadece o sayfalar (o sırayla) alınır."""
    if sayfalar is None:
        kopya = pymupdf.open("pdf", doc.tobytes())
        sayfalar = list(range(len(doc)))
        yeni_no = {i: i for i in sayfalar}
    else:
        kopya = pymupdf.open()
        yeni_no = {}
        for j, i in enumerate(sayfalar):
            kopya.insert_pdf(doc, from_page=i, to_page=i)
            yeni_no[i] = j
    for n in nesneler:
        if n["sayfa"] in yeni_no:
            nesne_ciz(kopya[yeni_no[n["sayfa"]]], n)
    return kopya


_TIRE_BOSLUK = [(re.compile(r"^(<([0-9a-fA-F]{4})>\s+(?:<\2>\s+)?)<00[aA]0>[ \t]*$", re.M), r"\1<0020>"),
                (re.compile(r"^(<([0-9a-fA-F]{4})>\s+(?:<\2>\s+)?)<(?:00[aA][dD]|201[01])>[ \t]*$", re.M), r"\1<002d>")]


def unicode_duzelt(doc):
    """Programın eklediği yazılarda boşluk ve tire, PDF'ten kopyalanınca/aranınca
    'bölünmez boşluk' ve 'yumuşak tire'ye dönüşüyordu (yazı tipinde aynı şekli
    paylaştıkları için). Eklenen yazı tiplerinin karakter tablosunu düzeltir."""
    bitti = set()
    for page in doc:
        for xref, _, _, _, ad, _ in page.get_fonts():
            if not ad.startswith("PDZ") or xref in bitti:
                continue
            bitti.add(xref)
            tu = doc.xref_get_key(xref, "ToUnicode")
            if tu[0] != "xref":
                continue
            tx = int(tu[1].split()[0])
            eski = doc.xref_stream(tx).decode("latin-1")
            yeni = eski
            for desen, yerine in _TIRE_BOSLUK:
                yeni = desen.sub(yerine, yeni)
            if yeni != eski:
                doc.update_stream(tx, yeni.encode("latin-1"))


# PDF küçültme (v4.7): (bu dpi'ın üstündeki resimler, hedef dpi, JPEG kalitesi).
# MuPDF resmi sadece tam katlarla küçültür: 300 dpi → 149 hedefle yarıya iner.
KUCULTME = {"hafif": (225, 149, 75), "guclu": (160, 110, 60)}


def guvenli_kaydet(doc, hedef, sifre=None, kucult=None):
    """Belgeyi önce geçici dosyaya yazar, sonra hedefin yerine koyar.
    Yazı tipleri sadece kullanılan harflerle küçültülür. sifre verilirse PDF AES-256 ile
    şifrelenir (açmak için bu şifre gerekir; v4.4). kucult: KUCULTME anahtarı; resimler
    yeniden sıkıştırılır (siyah-beyaz resimlere dokunulmaz; v4.7)."""
    kopya = pymupdf.open("pdf", doc.tobytes())
    if kucult:
        esik, hedef_dpi, kalite = KUCULTME[kucult]
        kopya.rewrite_images(dpi_threshold=esik, dpi_target=hedef_dpi, quality=kalite,
                             bitonal=False)
    try:
        kopya.subset_fonts()
    except Exception:
        pass
    try:
        unicode_duzelt(kopya)
    except Exception:
        pass
    gecici = hedef + ".kaydediliyor.tmp"
    try:
        if sifre:
            kopya.save(gecici, garbage=3, deflate=True, encryption=pymupdf.PDF_ENCRYPT_AES_256,
                       user_pw=sifre, owner_pw=sifre)
        elif kucult:
            kopya.save(gecici, garbage=4, deflate=True, deflate_images=True,
                       deflate_fonts=True, use_objstms=1)
        else:
            kopya.save(gecici, garbage=3, deflate=True)
        kopya.close()
        os.replace(gecici, hedef)
    finally:
        if os.path.exists(gecici):
            try:
                os.remove(gecici)
            except OSError:
                pass


# ----------------------------------------------------------------------
#  Belge bilgileri (yazar, başlık, oluşturan program…; v4.3)
# ----------------------------------------------------------------------
BELGE_BILGI_ALANLARI = [("title", "Başlık"), ("author", "Yazar"), ("subject", "Konu"),
                        ("keywords", "Anahtar sözcükler"), ("creator", "Oluşturan program"),
                        ("producer", "PDF'e çeviren"), ("creationDate", "Oluşturulma tarihi"),
                        ("modDate", "Değiştirilme tarihi")]


def pdf_tarihi(deger):
    """PDF tarih yazısı (D:20261217120000+03'00') → 17.12.2026 12:00 (okunamazsa olduğu gibi)."""
    m = re.match(r"D?:?(\d{4})(\d{2})?(\d{2})?(\d{2})?(\d{2})?", deger or "")
    if not m:
        return deger
    y, ay, g, s, dk = m.groups()
    try:
        yazi = bugun_yazisi(datetime.date(int(y), int(ay), int(g)))     # dile göre (v4.1 kararı)
    except (TypeError, ValueError):                 # eksik ya da geçersiz tarih (ör. 31 Şubat)
        yazi = ".".join(p for p in (g, ay) if p) + ("." if g or ay else "") + y
    return yazi + (f" {s}:{dk or '00'}" if s else "")


def belge_bilgileri(doc):
    """Dolu belge bilgileri [(anahtar, değer)] ve XMP (gizli ek bilgi bölümü) var mı."""
    m = doc.metadata or {}
    dolu = [(k, (m.get(k) or "").strip()) for k, _ in BELGE_BILGI_ALANLARI]
    try:
        xmp = bool(doc.get_xml_metadata().strip())
    except Exception:
        xmp = False
    return [(k, d) for k, d in dolu if d], xmp


def belge_bilgilerini_temizle(doc):
    """Yazar, başlık, program adı, tarihler ve XMP bölümü silinir."""
    doc.set_metadata({})
    try:
        doc.del_xml_metadata()
    except Exception:
        pass


# ----------------------------------------------------------------------
#  PDF formu doldurma (PDF'in kendi doldurulabilir kutuları)
# ----------------------------------------------------------------------
FORM_YAZI = (pymupdf.PDF_WIDGET_TYPE_TEXT, pymupdf.PDF_WIDGET_TYPE_COMBOBOX,
             pymupdf.PDF_WIDGET_TYPE_LISTBOX)
FORM_TURLERI = FORM_YAZI + (pymupdf.PDF_WIDGET_TYPE_CHECKBOX,
                            pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON)


def form_alanlari(doc):
    """Doldurulabilir alanlar, sayfa sırasıyla: [{sayfa, xref, ad, etiket, tur, deger,
    secenekler, acik (onay/seçim kutusunun 'işaretli' adı), rect (döndürülmemiş), salt}]"""
    alanlar = []
    for i, p in enumerate(doc):
        for w in p.widgets():
            if w.field_type not in FORM_TURLERI:
                continue
            acik = ""
            if w.field_type in (pymupdf.PDF_WIDGET_TYPE_CHECKBOX,
                                pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON):
                try:
                    acik = w.on_state() or "Yes"
                except Exception:
                    acik = "Yes"
                acik = acik if acik is not True else "Yes"
            alanlar.append({"sayfa": i, "xref": w.xref, "ad": w.field_name or "",
                            "etiket": (w.field_label or w.field_name or "").strip(),
                            "tur": w.field_type, "deger": w.field_value,
                            "secenekler": list(w.choice_values or []), "acik": str(acik),
                            "rect": pymupdf.Rect(w.rect),
                            "salt": bool((w.field_flags or 0) & 1),
                            "cok_satir": bool((w.field_flags or 0) & 4096)})
    return alanlar


def form_isaretli_mi(alan):
    v = alan["deger"]
    return v not in (None, "", "Off", False) and str(v) in (alan["acik"], "True", "Yes", "On")


def _widget(page, xref):
    for w in page.widgets():
        if w.xref == xref:
            return w
    return None


_FORM_FONT = {}


def _form_gorunum(doc, page, w, deger):
    """Yazı/liste kutusunun görünüşünü kendisi çizer (Türkçe harfler için: PyMuPDF'in
    çizdiği görünüşte Ş, ğ gibi harfli yazılar yanlış yerde/görünmez çıkıyordu)."""
    ap = doc.xref_get_key(w.xref, "AP/N")
    if ap[0] != "xref":
        return
    ap = int(ap[1].split()[0])
    yol = os.path.join(FONT_KLASORU, "arial.ttf")
    if not os.path.exists(yol):
        return
    f = _FORM_FONT.get(yol) or _FORM_FONT.setdefault(yol, pymupdf.Font(fontfile=yol))
    fx = getattr(doc, "_pdz_form_font", None)
    if fx is None:
        mevcut = [x for x, *_r, ad, _e in page.get_fonts() if ad == "PDZForm"]
        fx = mevcut[0] if mevcut else page.insert_font(fontname="PDZForm", fontfile=yol)
        doc._pdz_form_font = fx
    gw, gh = w.rect.width, w.rect.height
    renk = " ".join(f"{c:g}" for c in (w.text_color or (0, 0, 0))[:3])
    if len(renk.split()) != 3:
        renk = "0 0 0"
    try:
        hiza = int(doc.xref_get_key(w.xref, "Q")[1] or 0)
    except ValueError:
        hiza = 0

    def kod(metin):
        return "".join(f"{f.has_glyph(ord(c)) or f.has_glyph(63):04x}" for c in metin)

    def satir_yaz(metin, fs, y, ic=2.0):
        uz = f.text_length(metin, fontsize=fs)
        x = ic if hiza == 0 else (gw - uz) / 2 if hiza == 1 else gw - ic - uz
        return f"BT /PDZForm {fs:.2f} Tf {renk} rg {x:.2f} {y:.2f} Td <{kod(metin)}> Tj ET\n"

    yuk = f.ascender - f.descender
    fs = w.text_fontsize or 0
    parcalar = [f"/Tx BMC\nq 1 1 {gw - 2:.2f} {gh - 2:.2f} re W n\n"]
    if w.field_type == pymupdf.PDF_WIDGET_TYPE_LISTBOX:
        fs = fs or min(11.0, max(6.0, gh / max(1, len(w.choice_values or [1])) / 1.25))
        sat = fs * 1.2
        y = gh - 2 - sat
        for sec in (w.choice_values or []):
            sec = sec[1] if isinstance(sec, (list, tuple)) else sec
            if sec == deger:
                parcalar.append(f"0.6 0.75 0.95 rg 1 {y:.2f} {gw - 2:.2f} {sat:.2f} re f\n")
            parcalar.append(satir_yaz(str(sec), fs, y - fs * f.descender + (sat - fs * yuk) / 2))
            y -= sat
    else:
        metin = str(deger or "")
        cok = bool((w.field_flags or 0) & 4096) and w.field_type == pymupdf.PDF_WIDGET_TYPE_TEXT
        if not cok:
            if not fs:
                fs = min(12.0, (gh - 3) / yuk)
                uz = f.text_length(metin, fontsize=1) or 1
                fs = max(4.0, min(fs, (gw - 5) / uz))
            y = (gh - fs * yuk) / 2 - fs * f.descender
            parcalar.append(satir_yaz(metin, fs, y))
        else:
            fs = fs or 10.0
            satirlar = []
            for par in metin.split("\n"):
                kelimeler, sat = par.split(" "), ""
                for k in kelimeler:
                    aday = (sat + " " + k) if sat else k
                    if sat and f.text_length(aday, fontsize=fs) > gw - 5:
                        satirlar.append(sat)
                        sat = k
                    else:
                        sat = aday
                satirlar.append(sat)
            y = gh - 2 - fs * f.ascender
            for sat in satirlar:
                parcalar.append(satir_yaz(sat, fs, y))
                y -= fs * 1.2
    parcalar.append("Q\nEMC\n")
    doc.update_stream(ap, "".join(parcalar).encode("latin-1"))
    doc.xref_set_key(ap, "Resources", f"<</Font<</PDZForm {fx} 0 R>>>>")


def form_yaz(doc, alan, deger):
    """Bir alanın değerini yazar. Seçim düğmesinde (radio) deger True ise grubun diğerleri
    kapatılır."""
    p = doc[alan["sayfa"]]
    w = _widget(p, alan["xref"])
    if w is None:
        raise ValueError(_t('"{0}" alanı bulunamadı.').format(alan['etiket']))
    if alan["tur"] == pymupdf.PDF_WIDGET_TYPE_CHECKBOX:
        w.field_value = alan["acik"] if deger else "Off"
        w.update()
        return
    if alan["tur"] == pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON:
        if not deger:
            return
        for j, pp in enumerate(doc):
            for ww in pp.widgets():
                if (ww.field_type == pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON
                        and ww.field_name == alan["ad"] and ww.xref != alan["xref"]):
                    doc.xref_set_key(ww.xref, "AS", "/Off")
        doc.xref_set_key(alan["xref"], "AS", "/" + alan["acik"])
        ust = doc.xref_get_key(alan["xref"], "Parent")
        hedef = int(ust[1].split()[0]) if ust[0] == "xref" else alan["xref"]
        doc.xref_set_key(hedef, "V", "/" + alan["acik"])
        return
    w.field_value = "" if deger is None else str(deger)
    w.update()
    _form_gorunum(doc, p, w, w.field_value)


class Vazgecildi(Exception):
    """Kullanıcı (ör. şifre penceresinde) vazgeçti: hata kutusu gösterilmez."""


RESIM_UZANTILARI = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp")
RESIM_DESENI = "*.png *.jpg *.jpeg *.bmp *.gif *.tif *.tiff *.webp"


def resim_mi(yol):
    return os.path.splitext(yol)[1].lower() in RESIM_UZANTILARI


def resim_pdf(yol):
    """Resmi (telefon fotoğrafı, tarama vb.) tek sayfalık A4 PDF'e çevirir. Fotoğrafın yönü
    (EXIF) düzeltilir, yatay resim yatay sayfaya konur, çok büyük fotoğraf küçültülür."""
    from PIL import Image, ImageOps
    try:
        im = Image.open(yol)
        im = ImageOps.exif_transpose(im)
        im.load()
    except Exception:
        raise ValueError(_t('"{0}" resim olarak açılamadı.').format(os.path.basename(yol)))
    if im.mode in ("RGBA", "LA", "P"):
        im = im.convert("RGBA")
        zemin = Image.new("RGB", im.size, (255, 255, 255))
        zemin.paste(im, mask=im.getchannel("A"))
        im = zemin
    elif im.mode not in ("RGB", "L"):
        im = im.convert("RGB")
    en_cok = 2500                                   # ~ A4'te 300 dpi
    if max(im.size) > en_cok:
        k = en_cok / max(im.size)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    cikti = io.BytesIO()
    im.save(cikti, "JPEG", quality=88)
    gen, yuk = 595.28, 841.89                       # A4
    if im.width > im.height:
        gen, yuk = yuk, gen
    d = pymupdf.open()
    p = d.new_page(width=gen, height=yuk)
    p.insert_image(p.rect, stream=cikti.getvalue(), keep_proportion=True)
    return d


# ----------------------------------------------------------------------
#  Yazdırma: Windows'un yazıcı penceresi + sayfalar resim olarak doğrudan yazıcıya.
#  Bilgisayarda PDF programı (Acrobat vb.) olması gerekmez.
# ----------------------------------------------------------------------
def _yazici_api():
    import ctypes
    from ctypes import wintypes as wt

    class PRINTDLGW(ctypes.Structure):
        _fields_ = [("lStructSize", wt.DWORD), ("hwndOwner", wt.HWND), ("hDevMode", wt.HGLOBAL),
                    ("hDevNames", wt.HGLOBAL), ("hDC", wt.HDC), ("Flags", wt.DWORD),
                    ("nFromPage", wt.WORD), ("nToPage", wt.WORD), ("nMinPage", wt.WORD),
                    ("nMaxPage", wt.WORD), ("nCopies", wt.WORD), ("hInstance", wt.HINSTANCE),
                    ("lCustData", wt.LPARAM), ("lpfnPrintHook", ctypes.c_void_p),
                    ("lpfnSetupHook", ctypes.c_void_p), ("lpPrintTemplateName", wt.LPCWSTR),
                    ("lpSetupTemplateName", wt.LPCWSTR), ("hPrintTemplate", wt.HGLOBAL),
                    ("hSetupTemplate", wt.HGLOBAL)]

    class DOCINFOW(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_int), ("lpszDocName", wt.LPCWSTR),
                    ("lpszOutput", wt.LPCWSTR), ("lpszDatatype", wt.LPCWSTR), ("fwType", wt.DWORD)]

    class BITMAPINFOHEADER(ctypes.Structure):
        _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                    ("biPlanes", wt.WORD), ("biBitCount", wt.WORD), ("biCompression", wt.DWORD),
                    ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", wt.LONG),
                    ("biYPelsPerMeter", wt.LONG), ("biClrUsed", wt.DWORD),
                    ("biClrImportant", wt.DWORD)]

    g = ctypes.windll.gdi32
    g.StartDocW.argtypes = [wt.HDC, ctypes.POINTER(DOCINFOW)]
    for ad in ("StartPage", "EndPage", "EndDoc", "AbortDoc", "DeleteDC"):
        getattr(g, ad).argtypes = [wt.HDC]
    g.GetDeviceCaps.argtypes = [wt.HDC, ctypes.c_int]
    g.SetStretchBltMode.argtypes = [wt.HDC, ctypes.c_int]
    g.StretchDIBits.argtypes = [wt.HDC] + [ctypes.c_int] * 8 + [ctypes.c_void_p,
                                                                ctypes.POINTER(BITMAPINFOHEADER),
                                                                wt.UINT, wt.DWORD]
    g.CreateDCW.restype = wt.HDC
    g.CreateDCW.argtypes = [wt.LPCWSTR, wt.LPCWSTR, wt.LPCWSTR, ctypes.c_void_p]
    c = ctypes.windll.comdlg32
    c.PrintDlgW.argtypes = [ctypes.POINTER(PRINTDLGW)]
    k = ctypes.windll.kernel32
    k.GlobalFree.argtypes = [wt.HGLOBAL]
    return ctypes, PRINTDLGW, DOCINFOW, BITMAPINFOHEADER, g, c, k


def yazici_sor(hwnd, sayfa_sayisi, secili=None):
    """Windows'un Yazdır penceresi. (hdc, sayfa listesi) ya da vazgeçilirse None.
    Kopya sayısı yazıcı ayarında kalır (yazıcı kendisi çoğaltır)."""
    ctypes, PRINTDLGW, _, _, g, c, k = _yazici_api()
    pd = PRINTDLGW()
    pd.lStructSize = ctypes.sizeof(PRINTDLGW)
    pd.hwndOwner = hwnd
    # RETURNDC | USEDEVMODECOPIESANDCOLLATE | NOSELECTION (+ seçili sayfa varsa "Sayfalar" dolu)
    pd.Flags = 0x100 | 0x40000 | 0x4
    pd.nMinPage, pd.nMaxPage = 1, sayfa_sayisi
    pd.nFromPage, pd.nToPage = 1, sayfa_sayisi
    if secili and len(secili) < sayfa_sayisi and secili == list(range(secili[0], secili[-1] + 1)):
        pd.Flags |= 0x2                                       # PD_PAGENUMS: seçili sayfalar
        pd.nFromPage, pd.nToPage = secili[0] + 1, secili[-1] + 1
    pd.nCopies = 1
    tamam = c.PrintDlgW(ctypes.byref(pd))
    for h in (pd.hDevMode, pd.hDevNames):
        if h:
            k.GlobalFree(h)
    if not tamam or not pd.hDC:
        hata = ctypes.windll.comdlg32.CommDlgExtendedError()
        if hata:
            raise RuntimeError(_t('Yazıcı penceresi açılamadı (kod {0:#x}). Bilgisayarda yazıcı kurulu olmayabilir.').format(hata))
        return None
    if pd.Flags & 0x2:
        a, b = max(1, pd.nFromPage), min(sayfa_sayisi, pd.nToPage)
        sayfalar = list(range(a - 1, b))
    else:
        sayfalar = list(range(sayfa_sayisi))
    return pd.hDC, sayfalar


def yazdir(hdc, doc, sayfalar, belge_adi, cikti=None, ilerleme=None):
    """Sayfaları resim olarak yazıcıya gönderir; sayfa kâğıdın yazılabilir alanına oranı
    korunarak sığdırılır ve ortalanır (yatay sayfa dik kâğıda çevrilerek konur).
    Yapışkan not simgeleri basılmaz. cikti: yazıcıya değil dosyaya (test için)."""
    ctypes, _, DOCINFOW, BITMAPINFOHEADER, g, _, _ = _yazici_api()
    from PIL import Image
    try:
        di = DOCINFOW(ctypes.sizeof(DOCINFOW), belge_adi, cikti, None, 0)
        if g.StartDocW(hdc, ctypes.byref(di)) <= 0:
            raise RuntimeError(_t("Yazıcı belgeyi kabul etmedi (yazıcı kapalı ya da çevrimdışı "
                               "olabilir)."))
        alan_w, alan_h = g.GetDeviceCaps(hdc, 8), g.GetDeviceCaps(hdc, 10)    # HORZRES/VERTRES
        dpi = max(72, min(g.GetDeviceCaps(hdc, 88), g.GetDeviceCaps(hdc, 90)))
        g.SetStretchBltMode(hdc, 4)                                         # HALFTONE
        for no, i in enumerate(sayfalar):
            if ilerleme:
                ilerleme(no, len(sayfalar))
            p = doc[i]
            for a in list(p.annots(types=[pymupdf.PDF_ANNOT_TEXT])):
                p.delete_annot(a)
            cevir = (p.rect.width > p.rect.height) != (alan_w > alan_h)
            sw, sh = (p.rect.height, p.rect.width) if cevir else (p.rect.width, p.rect.height)
            k_ = min(alan_w / sw, alan_h / sh)                   # nokta -> yazıcı pikseli
            hw, hh = round(sw * k_), round(sh * k_)
            olcek = min(k_, min(dpi, 300) / 72)                   # en fazla 300 dpi resim
            # yatay sayfa dik kâğıda: saat yönünün tersine çevrilir (üst kenar kâğıdın soluna)
            mat = pymupdf.Matrix(olcek, olcek).prerotate(-90 if cevir else 0)
            pix = p.get_pixmap(matrix=mat, alpha=False)
            im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
            adim = (im.width * 3 + 3) // 4 * 4
            veri = im.tobytes("raw", "BGR", adim, 1)
            bh = BITMAPINFOHEADER(ctypes.sizeof(BITMAPINFOHEADER), im.width, -im.height, 1, 24, 0,
                                  0, 0, 0, 0, 0)
            if g.StartPage(hdc) <= 0:
                raise RuntimeError(_t("Yazıcıya sayfa gönderilemedi."))
            g.StretchDIBits(hdc, (alan_w - hw) // 2, (alan_h - hh) // 2, hw, hh, 0, 0, im.width,
                            im.height, veri, ctypes.byref(bh), 0, 0x00CC0020)
            g.EndPage(hdc)
        g.EndDoc(hdc)
    except Exception:
        g.AbortDoc(hdc)
        raise
    finally:
        g.DeleteDC(hdc)


def ayni_dosya(a, b):
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


# ======================================================================
#  Pencere
# ======================================================================
BG = "#FFFFFF"
YAZI = "#1F2937"
SOLUK = "#6B7280"
CIZGI = "#D7DCE3"
VURGU = "#2563EB"
VURGU_BG = "#EEF4FF"
GRI_BG = "#EEF1F5"
SAYFA_BG = "#E5E7EB"
YESIL_BG, YESIL = "#ECFDF3", "#166534"
KIRMIZI_BG, KIRMIZI = "#FEF2F2", "#991B1B"
F = "Segoe UI"

MODLAR = {   # mod: (düğme yazısı, ipucu)
    "gez": ("☝  Seç / Gez",
            "Eklediğiniz yazı ve kaşeleri fareyle tutup taşıyabilir, üstlerindeki ↻ yuvarlaktan "
            "çevirebilir, çift tıklayıp düzeltebilirsiniz. Sayfa işleri soldaki listede."),
    "degistir": ("✎  Yazıyı Değiştir",
                 "Yazıya tıklayın: değiştirin  ·  yazıyı tutup sürükleyin: başka yere taşıyın  ·  "
                 "program yazıyı bulamazsa (taranmış PDF) boş bir yerden başlayıp kutu çizin."),
    "ekle": ("T  Yazı Ekle",
             "Yazının başlayacağı yere tıklayın."),
    "kase": ("◉  Kaşe / İmza",
             "Kaşenin konacağı yere fareyle kutu çizin (ya da tıklayın, normal boyutta konur)."),
    "sil": ("⌫  Alanı Sil",
            "Silmek istediğiniz yerin çevresine fareyle kutu çizin ya da bir yazıya tıklayın: "
            "orası kâğıdın rengiyle kapatılır. Yanlış olursa Geri Al."),
    "kalem": ("✏  Kalem",
              "Fareyle basılı tutup çizin."),
    "fosfor": ("🖍  Fosforlu",
               "Fareyle basılı tutup işaretlemek istediğiniz yazının üstünden geçin."),
    "silgi": ("🧽  Silgi",
              "Silmek istediğiniz kalem çizgisinin ya da şeklin üstüne tıklayın veya silgiyle "
              "üstünden geçin: tamamı silinir (önceden kaydedilmiş olanlar da). "
              "Yanlış olursa Geri Al."),
    # ↓ araç çubuğunda değil, "🧰 Özel Araçlar" menüsünde
    "tasi": ("✥  Taşı", "PDF'teki bir yazıyı ya da resmi (logo, imza vb.) fareyle tutup "
                        "sürükleyin: yeni yerine taşınır, eski yeri kâğıt rengiyle kapatılır. "
                        "Yanlış olursa Geri Al."),
    "tik": ("✔  Tik", "Tik koymak istediğiniz yerlere tıklayın. Konan tik fareyle taşınabilir, "
                      "çift tıklayıp büyütülebilir, Delete ile silinir. Bitince Esc."),
    "carpi": ("✘  Çarpı", "Çarpı koymak istediğiniz yerlere tıklayın. Konan çarpı fareyle "
                          "taşınabilir, çift tıklayıp büyütülebilir, Delete ile silinir. "
                          "Bitince Esc."),
    "tarih": ("📅  Tarih", "Tarihin başlayacağı yere tıklayın (bugünün tarihi yazılır). "
                          "Fareyle taşınabilir, çift tıklayıp düzeltilebilir. Bitince Esc."),
    "dikdortgen": ("▭  Dikdörtgen", "Fareyle basılı tutup sürükleyin."),
    "daire": ("◯  Daire", "Fareyle basılı tutup sürükleyin (çizdiğiniz kutuya sığan daire/elips)."),
    "ok": ("➜  Ok", "Okun başladığı yerden basılı tutup ucunun geleceği yere sürükleyin."),
}
OZEL_MODLAR = ("tasi", "tik", "carpi", "tarih", "dikdortgen", "daire", "ok")
PARCA_MODLARI = ("degistir", "sil", "tasi")     # PDF'teki yazıların bulunduğu modlar
DAMGA_MODLARI = {"tik": "✔", "carpi": "✘", "tarih": None}
SEKIL_MODLARI = tuple(SEKILLER)
CIZIM_MODLARI = ("kalem", "fosfor", "silgi") + SEKIL_MODLARI
IMLECLER = {"gez": "", "tasi": "", "degistir": "xterm", "ekle": "xterm", "kase": "crosshair",
            "sil": "crosshair", "kalem": "pencil", "fosfor": "pencil", "silgi": "circle",
            "tik": "crosshair", "carpi": "crosshair", "tarih": "xterm",
            "dikdortgen": "crosshair", "daire": "crosshair", "ok": "crosshair"}
RENKLER = [("Siyah", (0, 0, 0)), ("Lacivert", (0.05, 0.15, 0.55)), ("Kırmızı", (0.8, 0.1, 0.1))]


def birakilan_dosyalar(veri):
    """Sürükle-bırak ile gelen dosya listesini ayırır ({C:/a b.pdf} D:/c.pdf)."""
    sonuc, i = [], 0
    while i < len(veri):
        if veri[i] == "{":
            j = veri.index("}", i)
            sonuc.append(veri[i + 1:j])
            i = j + 1
        elif veri[i] == " ":
            i += 1
        else:
            j = veri.find(" ", i)
            j = len(veri) if j < 0 else j
            sonuc.append(veri[i:j])
            i = j
    return sonuc


class YaziPenceresi:
    """Yeni/değişen yazıyı soran küçük pencere."""

    def __init__(self, ana, baslik, metin="", eski=None, boyut=11, renk=(0, 0, 0), kalin=False,
                 saga=False, cok_satir=False, hizala_goster=True, not_yazisi=""):
        self.sonuc = None
        self.renk = tuple(renk)
        w = self.w = tk.Toplevel(ana)
        w.title(baslik)
        w.configure(bg=BG)
        w.resizable(False, False)
        w.transient(ana)
        ic = tk.Frame(w, bg=BG, padx=18, pady=14)
        ic.pack(fill="both")
        if eski is not None:
            tk.Label(ic, text=_t("Şu an yazan:"), font=(F, 9), bg=BG, fg=SOLUK).pack(anchor="w")
            tk.Label(ic, text=eski if len(eski) < 80 else eski[:77] + "…", font=(F, 10),
                     bg=GRI_BG, fg=YAZI, anchor="w", padx=6, pady=3).pack(fill="x", pady=(0, 8))
        tk.Label(ic, text=_t("Yeni yazı:") if eski is not None else _t("Yazı:"), font=(F, 9, "bold"),
                 bg=BG, fg=YAZI).pack(anchor="w")
        if cok_satir:
            self.giris = tk.Text(ic, width=46, height=4, font=(F, 11), relief="solid", bd=1,
                                 wrap="none", undo=True)
            self.giris.insert("1.0", metin)
            self.giris.tag_add("sel", "1.0", "end-1c")
        else:
            self.giris = tk.Entry(ic, width=46, font=(F, 11), relief="solid", bd=1)
            self.giris.insert(0, metin)
            self.giris.select_range(0, "end")
        self.giris.pack(fill="x", pady=(2, 10), ipady=3)

        satir = tk.Frame(ic, bg=BG)
        satir.pack(fill="x")
        tk.Label(satir, text=_t("Büyüklük:"), font=(F, 9), bg=BG, fg=YAZI).pack(side="left")
        self.boyut = tk.Spinbox(satir, from_=4, to=96, increment=0.5, width=5, font=(F, 10),
                                justify="center")
        self.boyut.delete(0, "end")
        self.boyut.insert(0, f"{boyut:g}")
        self.boyut.pack(side="left", padx=(4, 14))
        self.kalin = tk.BooleanVar(value=kalin)
        tk.Checkbutton(satir, text=_t("Kalın"), variable=self.kalin, font=(F, 9), bg=BG,
                       activebackground=BG).pack(side="left", padx=(0, 10))
        tk.Label(satir, text=_t("Renk:"), font=(F, 9), bg=BG, fg=YAZI).pack(side="left")
        self.renk_kutu = tk.Label(satir, text="   ", bg=renk_hex(self.renk), relief="solid", bd=1,
                                  cursor="hand2")
        self.renk_kutu.pack(side="left", padx=4)
        self.renk_kutu.bind("<Button-1>", lambda e: self._renk_sec())
        for ad, r in RENKLER:
            b = tk.Label(satir, text=_t(ad), font=(F, 8, "underline"), bg=BG, fg=renk_hex(r),
                         cursor="hand2")
            b.pack(side="left", padx=2)
            b.bind("<Button-1>", lambda e, r=r: self._renk_ayarla(r))

        self.saga = tk.BooleanVar(value=saga)
        if hizala_goster:
            h = tk.Frame(ic, bg=BG)
            h.pack(fill="x", pady=(8, 0))
            tk.Label(h, text=_t("Hizalama:"), font=(F, 9), bg=BG, fg=YAZI).pack(side="left")
            tk.Radiobutton(h, text=_t("Sola yaslı"), variable=self.saga, value=False, font=(F, 9),
                           bg=BG, activebackground=BG).pack(side="left", padx=(4, 0))
            tk.Radiobutton(h, text=_t("Sağa yaslı (fiyat, tutar)"), variable=self.saga, value=True,
                           font=(F, 9), bg=BG, activebackground=BG).pack(side="left")
        if not_yazisi:
            tk.Label(ic, text=not_yazisi, font=(F, 8), bg=BG, fg=SOLUK, justify="left",
                     wraplength=420).pack(anchor="w", pady=(10, 0))

        dugmeler = tk.Frame(ic, bg=BG)
        dugmeler.pack(fill="x", pady=(14, 0))
        tk.Button(dugmeler, text=_t("Vazgeç"), font=(F, 9), relief="solid", bd=1, bg=BG, padx=12,
                  cursor="hand2", command=w.destroy).pack(side="right")
        tk.Button(dugmeler, text=_t("Tamam"), font=(F, 9, "bold"), bg=YAZI, fg="white", relief="flat",
                  bd=0, padx=16, pady=4, cursor="hand2", activebackground="#374151",
                  activeforeground="white", command=self._tamam).pack(side="right", padx=(0, 8))
        w.bind("<Escape>", lambda e: w.destroy())
        if not cok_satir:
            w.bind("<Return>", lambda e: self._tamam())
        else:
            w.bind("<Control-Return>", lambda e: self._tamam())
        w.update_idletasks()
        x = ana.winfo_rootx() + (ana.winfo_width() - w.winfo_width()) // 2
        y = ana.winfo_rooty() + (ana.winfo_height() - w.winfo_height()) // 3
        w.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        w.grab_set()
        self.giris.focus_set()

    def _renk_ayarla(self, r):
        self.renk = tuple(r)
        self.renk_kutu.configure(bg=renk_hex(self.renk))

    def _renk_sec(self):
        sec = colorchooser.askcolor(color=renk_hex(self.renk), parent=self.w, title=_t("Yazı rengi"))
        if sec and sec[1]:
            self._renk_ayarla(hex_renk(sec[1]))

    def _tamam(self):
        if isinstance(self.giris, tk.Text):
            metin = self.giris.get("1.0", "end-1c")
        else:
            metin = self.giris.get()
        try:
            boyut = float(self.boyut.get().replace(",", "."))
            if not 2 <= boyut <= 200:
                raise ValueError
        except ValueError:
            messagebox.showwarning(_t("Büyüklük"), _t("Yazı büyüklüğü 2 ile 200 arasında bir sayı "
                                   "olmalı."), parent=self.w)
            return
        self.sonuc = {"metin": metin, "boyut": boyut, "renk": self.renk,
                      "kalin": self.kalin.get(), "saga": self.saga.get()}
        self.w.destroy()

    def bekle(self):
        self.w.wait_window()
        return self.sonuc


class NotPenceresi:
    """Yapışkan notun yazısını soran küçük pencere. bekle(): yazı ya da None (vazgeç)."""

    def __init__(self, ana, baslik, metin="", duzelt=False):
        self.sonuc = None
        w = self.w = tk.Toplevel(ana)
        w.title(baslik)
        w.configure(bg=BG)
        w.resizable(False, False)
        w.transient(ana)
        ic = tk.Frame(w, bg=BG, padx=18, pady=14)
        ic.pack(fill="both")
        tk.Label(ic, text=_t("Not:"), font=(F, 9, "bold"), bg=BG, fg=YAZI).pack(anchor="w")
        self.giris = tk.Text(ic, width=46, height=5, font=(F, 10), relief="solid", bd=1,
                             wrap="word", undo=True)
        self.giris.insert("1.0", metin)
        self.giris.pack(fill="x", pady=(2, 6))
        tk.Label(ic, text=(_t("Yazıyı tamamen silerseniz not kaldırılır. ") if duzelt else "") +
                 _t("Not sayfada küçük bir simge olarak durur; üstüne gelince okunur, "
                 "çıktıda görünmez. Bitirince Tamam (ya da Ctrl+Enter)."),
                 font=(F, 8), bg=BG, fg=SOLUK, wraplength=360, justify="left").pack(anchor="w")
        d = tk.Frame(ic, bg=BG)
        d.pack(fill="x", pady=(12, 0))
        tk.Button(d, text=_t("Vazgeç"), font=(F, 9), relief="solid", bd=1, bg=BG, padx=12,
                  command=w.destroy).pack(side="right")
        tk.Button(d, text=_t("Tamam"), font=(F, 9, "bold"), bg=YAZI, fg="white", relief="flat",
                  bd=0, padx=16, pady=4, command=self._tamam).pack(side="right", padx=(0, 8))
        w.bind("<Escape>", lambda e: w.destroy())
        w.bind("<Control-Return>", lambda e: self._tamam())
        w.update_idletasks()
        x = ana.winfo_rootx() + (ana.winfo_width() - w.winfo_width()) // 2
        y = ana.winfo_rooty() + (ana.winfo_height() - w.winfo_height()) // 3
        w.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        w.grab_set()
        self.giris.focus_set()

    def _tamam(self):
        self.sonuc = self.giris.get("1.0", "end-1c").strip()
        self.w.destroy()

    def bekle(self):
        self.w.wait_window()
        return self.sonuc


IMZA_RENKLERI = [("Siyah", "#000000"), ("Lacivert", "#0D268C")]


def imza_resmi(cizgiler, kalinlik, renk, olcek=2):
    """Çizilen imzayı saydam zeminli PNG (bayt) yapar. cizgiler: [[(x, y), ...], ...] tuval
    noktaları. Kenarlar boş kalmayacak şekilde kırpılır. Çizgi yoksa None."""
    from PIL import Image, ImageDraw
    noktalar = [p for c in cizgiler for p in c]
    if not noktalar:
        return None
    k = 4                                             # önce büyük çiz, sonra küçült: pürüzsüz
    pay = kalinlik * 2 + 2
    x0 = min(p[0] for p in noktalar) - pay
    y0 = min(p[1] for p in noktalar) - pay
    x1 = max(p[0] for p in noktalar) + pay
    y1 = max(p[1] for p in noktalar) + pay
    gen, yuk = int((x1 - x0) * k) + 1, int((y1 - y0) * k) + 1
    rgb = tuple(int(renk[i:i + 2], 16) for i in (1, 3, 5)) if isinstance(renk, str) else renk
    resim = Image.new("RGBA", (gen, yuk), rgb + (0,))
    ciz = ImageDraw.Draw(resim)
    w = max(1, int(kalinlik * k))
    r = w / 2
    for c in cizgiler:
        nk = [((x - x0) * k, (y - y0) * k) for x, y in c]
        if len(nk) > 1:
            ciz.line(nk, fill=rgb + (255,), width=w, joint="curve")
        for x, y in nk:                               # uçlar ve köşeler yuvarlak
            ciz.ellipse((x - r, y - r, x + r, y + r), fill=rgb + (255,))
    hedef = (max(1, gen * olcek // k), max(1, yuk * olcek // k))
    resim = resim.resize(hedef, Image.LANCZOS)
    bayt = io.BytesIO()
    resim.save(bayt, "PNG")
    return bayt.getvalue()


class ImzaPenceresi:
    """İmzayı fareyle (ya da kalemle) çizdiren pencere. bekle(): PNG baytları ya da None."""

    def __init__(self, ana, olcek=1.0):
        self.sonuc = None
        self.cizgiler = []
        self._renk = ayar_oku("imza_renk", "Siyah")
        if self._renk not in dict(IMZA_RENKLERI):
            self._renk = "Siyah"
        self.kalinlik = 2.6 * olcek
        w = self.w = tk.Toplevel(ana)
        w.title(_t("İmza Çiz"))
        w.configure(bg=BG)
        w.resizable(False, False)
        w.transient(ana)
        ic = tk.Frame(w, bg=BG, padx=18, pady=14)
        ic.pack(fill="both")
        tk.Label(ic, text=_t("İmzanızı aşağıdaki beyaz alana fareyle atın:"), font=(F, 9, "bold"),
                 bg=BG, fg=YAZI).pack(anchor="w")
        self.tuval = tk.Canvas(ic, width=int(560 * olcek), height=int(220 * olcek), bg="white",
                               highlightthickness=1, highlightbackground=CIZGI,
                               cursor="pencil")
        self.tuval.pack(pady=(4, 6))
        # imza çizgisi (yol gösterici, resme girmez)
        gy = int(170 * olcek)
        self.tuval.create_line(int(30 * olcek), gy, int(530 * olcek), gy, fill="#D1D5DB",
                               dash=(4, 3))
        self.tuval.bind("<ButtonPress-1>", self._basla)
        self.tuval.bind("<B1-Motion>", self._surukle)
        satir = tk.Frame(ic, bg=BG)
        satir.pack(fill="x")
        tk.Label(satir, text=_t("Renk:"), font=(F, 9), bg=BG, fg=YAZI).pack(side="left")
        self.renk_degisken = tk.StringVar(value=self._renk)
        for ad, _ in IMZA_RENKLERI:
            tk.Radiobutton(satir, text=_t(ad), variable=self.renk_degisken, value=ad, font=(F, 9),
                           bg=BG, activebackground=BG, command=self._renk_degisti).pack(
                side="left", padx=(6, 0))
        tk.Button(satir, text=_t("🧽  Temizle"), font=(F, 9), relief="solid", bd=1, bg=BG, padx=10,
                  command=self.temizle).pack(side="right")
        tk.Label(ic, text=_t("Tamam'a basınca imza sayfaya kaşe gibi gelir: tıklayın ya da kutu "
                 "çizin; sonra taşıyıp büyütebilirsiniz. Zemin saydamdır."),
                 font=(F, 8), bg=BG, fg=SOLUK, wraplength=int(540 * olcek),
                 justify="left").pack(anchor="w", pady=(8, 0))
        d = tk.Frame(ic, bg=BG)
        d.pack(fill="x", pady=(12, 0))
        tk.Button(d, text=_t("Vazgeç"), font=(F, 9), relief="solid", bd=1, bg=BG, padx=12,
                  command=w.destroy).pack(side="right")
        tk.Button(d, text=_t("Tamam"), font=(F, 9, "bold"), bg=YAZI, fg="white", relief="flat",
                  bd=0, padx=16, pady=4, command=self._tamam).pack(side="right", padx=(0, 8))
        self.uyari = tk.Label(d, text="", font=(F, 9), bg=BG, fg="#B91C1C")
        self.uyari.pack(side="left")
        w.bind("<Escape>", lambda e: w.destroy())
        w.bind("<Control-z>", lambda e: self.son_cizgiyi_sil())
        w.update_idletasks()
        x = ana.winfo_rootx() + (ana.winfo_width() - w.winfo_width()) // 2
        y = ana.winfo_rooty() + (ana.winfo_height() - w.winfo_height()) // 3
        w.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        w.grab_set()

    def _renk_hex(self):
        return dict(IMZA_RENKLERI)[self.renk_degisken.get()]

    def _basla(self, e):
        self.uyari.configure(text="")
        self.cizgiler.append([(e.x, e.y)])
        r = self.kalinlik / 2
        self.tuval.create_oval(e.x - r, e.y - r, e.x + r, e.y + r, fill=self._renk_hex(),
                               outline="", tags=("imza", f"c{len(self.cizgiler)}"))

    def _surukle(self, e):
        if not self.cizgiler:
            return
        c = self.cizgiler[-1]
        x, y = c[-1]
        if abs(e.x - x) + abs(e.y - y) < 2:
            return
        c.append((e.x, e.y))
        self.tuval.create_line(x, y, e.x, e.y, fill=self._renk_hex(), width=self.kalinlik,
                               capstyle="round", joinstyle="round",
                               tags=("imza", f"c{len(self.cizgiler)}"))

    def _renk_degisti(self):
        self.tuval.itemconfigure("imza", fill=self._renk_hex())

    def temizle(self):
        self.cizgiler = []
        self.tuval.delete("imza")

    def son_cizgiyi_sil(self):
        if self.cizgiler:
            self.tuval.delete(f"c{len(self.cizgiler)}")
            self.cizgiler.pop()

    def _tamam(self):
        if not self.cizgiler:
            self.uyari.configure(text=_t("Önce imzanızı çizin."))
            return
        ayar_yaz("imza_renk", self.renk_degisken.get())
        self.sonuc = imza_resmi(self.cizgiler, self.kalinlik, self._renk_hex())
        self.w.destroy()

    def bekle(self):
        self.w.wait_window()
        return self.sonuc


SAYFA_NO_BICIMLERI = [("1", "{n}"), ("Sayfa 1 / 12", "Sayfa {n} / {t}"), ("1 / 12", "{n} / {t}"),
                      ("- 1 -", "- {n} -")]
SAYFA_NO_KONUMLARI = [("Alt orta", "alt_orta"), ("Alt sağ", "alt_sag"), ("Üst sağ", "ust_sag")]


class BilgiPenceresi:
    """Belge bilgilerini gösterir; "Hepsini temizle" seçilirse bekle() True döner (v4.3)."""

    def __init__(self, ana, bilgiler, xmp):
        self.sonuc = False
        w = self.w = tk.Toplevel(ana)
        w.title(_t("Belge Bilgileri"))
        w.configure(bg=BG)
        w.resizable(False, False)
        w.transient(ana)
        ic = tk.Frame(w, bg=BG, padx=18, pady=14)
        ic.pack(fill="both")
        tk.Label(ic, text=_t("PDF'in içinde saklanan, sayfada görünmeyen bilgiler:"),
                 font=(F, 9, "bold"), bg=BG, fg=YAZI).pack(anchor="w")
        tablo = tk.Frame(ic, bg=BG)
        tablo.pack(anchor="w", fill="x", pady=(6, 0))
        adlar = dict(BELGE_BILGI_ALANLARI)
        if not bilgiler and not xmp:
            tk.Label(tablo, text=_t("Bu PDF'te saklanan belge bilgisi yok."), font=(F, 9), bg=BG,
                     fg=SOLUK).grid(row=0, column=0, sticky="w")
        for i, (k, d) in enumerate(bilgiler):
            if k in ("creationDate", "modDate"):
                d = pdf_tarihi(d)
            tk.Label(tablo, text=_t(adlar[k]) + ":", font=(F, 9), bg=BG, fg=SOLUK).grid(
                row=i, column=0, sticky="nw", padx=(0, 10), pady=1)
            tk.Label(tablo, text=d[:200], font=(F, 9), bg=BG, fg=YAZI, wraplength=360,
                     justify="left").grid(row=i, column=1, sticky="w", pady=1)
        if xmp:
            tk.Label(ic, text=_t("Ayrıca ek bir bilgi bölümü (XMP) var; içinde yazar ve program "
                                 "adları da olabilir."), font=(F, 8), bg=BG, fg=SOLUK,
                     wraplength=420, justify="left").pack(anchor="w", pady=(6, 0))
        if bilgiler or xmp:
            tk.Label(ic, text=_t("Temizlerseniz bunların hepsi silinir; sayfaların görünüşü "
                                 "değişmez. Kaydedince PDF'e yazılır, Geri Al ile geri alınabilir."),
                     font=(F, 8), bg=BG, fg=SOLUK, wraplength=420, justify="left").pack(
                         anchor="w", pady=(8, 0))
        d = tk.Frame(ic, bg=BG)
        d.pack(fill="x", pady=(12, 0))
        tk.Button(d, text=_t("Kapat"), font=(F, 9), relief="solid", bd=1, bg=BG, padx=12,
                  command=w.destroy).pack(side="right")
        if bilgiler or xmp:
            tk.Button(d, text=_t("🧹  Hepsini temizle"), font=(F, 9, "bold"), bg=YAZI, fg="white",
                      relief="flat", bd=0, padx=16, pady=4, command=self._temizle).pack(
                          side="right", padx=(0, 8))
        w.bind("<Escape>", lambda e: w.destroy())
        w.update_idletasks()
        x = ana.winfo_rootx() + (ana.winfo_width() - w.winfo_width()) // 2
        y = ana.winfo_rooty() + (ana.winfo_height() - w.winfo_height()) // 3
        w.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        w.grab_set()

    def _temizle(self):
        self.sonuc = True
        self.w.destroy()

    def bekle(self):
        self.w.wait_window()
        return self.sonuc


class FiligranPenceresi:
    """Filigran seçenekleri: yazı, renk, koyuluk, yön, sayfalar. bekle(): sözlük ya da None. v4.5"""

    def __init__(self, ana, onceki, secili_sayisi):
        self.sonuc = None
        w = self.w = tk.Toplevel(ana)
        w.title(_t("Filigran Ekle"))
        w.configure(bg=BG)
        w.resizable(False, False)
        w.transient(ana)
        ic = tk.Frame(w, bg=BG, padx=18, pady=14)
        ic.pack(fill="both")

        def baslik(yazi):
            tk.Label(ic, text=yazi, font=(F, 9, "bold"), bg=BG, fg=YAZI).pack(anchor="w",
                                                                                pady=(8, 0))

        def secenekler(degisken, liste, ceviri=True):
            sat = tk.Frame(ic, bg=BG)
            sat.pack(anchor="w")
            for ad, deger in liste:
                tk.Radiobutton(sat, text=_t(ad) if ceviri else ad, variable=degisken, value=deger,
                               font=(F, 9), bg=BG, activebackground=BG).pack(side="left",
                                                                            padx=(0, 6))
        tk.Label(ic, text=_t("Yazı:"), font=(F, 9, "bold"), bg=BG, fg=YAZI).pack(anchor="w")
        self.giris = tk.Entry(ic, width=34, font=(F, 11), relief="solid", bd=1)
        self.giris.insert(0, onceki.get("metin") or _t("GİZLİ"))
        self.giris.select_range(0, "end")
        self.giris.pack(fill="x", pady=(2, 0), ipady=3)
        baslik(_t("Renk:"))
        renkler = [ad for ad, _ in FILIGRAN_RENKLERI]
        self.renk = tk.StringVar(value=onceki.get("renk") if onceki.get("renk") in renkler
                                 else renkler[0])
        secenekler(self.renk, [(ad, ad) for ad in renkler])
        baslik(_t("Koyuluk:"))
        self.koyuluk = tk.DoubleVar(value=onceki.get("opaklik", FILIGRAN_KOYULUK[0][1]))
        secenekler(self.koyuluk, FILIGRAN_KOYULUK)
        baslik(_t("Yön:"))
        self.capraz = tk.BooleanVar(value=onceki.get("capraz", True))
        secenekler(self.capraz, [("Çapraz", True), ("Yatay", False)])
        baslik(_t("Sayfalar:"))
        self.secili = tk.BooleanVar(value=False)
        secenekler(self.secili, [(_t("Tüm sayfalar"), False),
                                 (_t("Seçili sayfalar ({0})").format(secili_sayisi), True)],
                   ceviri=False)
        tk.Label(ic, text=_t("Her sayfaya ayrı bir yazı olarak eklenir: \"☝ Seç / Gez\" açıkken "
                             "tutup taşınır, Delete ile silinir. Hepsi tek Geri Al ile kalkar."),
                 font=(F, 8), bg=BG, fg=SOLUK, wraplength=360, justify="left").pack(
                     anchor="w", pady=(10, 0))
        d = tk.Frame(ic, bg=BG)
        d.pack(fill="x", pady=(12, 0))
        tk.Button(d, text=_t("Vazgeç"), font=(F, 9), relief="solid", bd=1, bg=BG, padx=12,
                  command=w.destroy).pack(side="right")
        tk.Button(d, text=_t("Ekle"), font=(F, 9, "bold"), bg=YAZI, fg="white", relief="flat",
                  bd=0, padx=16, pady=4, command=self._tamam).pack(side="right", padx=(0, 8))
        w.bind("<Escape>", lambda e: w.destroy())
        w.bind("<Return>", lambda e: self._tamam())
        w.update_idletasks()
        x = ana.winfo_rootx() + (ana.winfo_width() - w.winfo_width()) // 2
        y = ana.winfo_rooty() + (ana.winfo_height() - w.winfo_height()) // 3
        w.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        w.grab_set()
        self.giris.focus_set()

    def _tamam(self):
        metin = self.giris.get().strip()
        if not metin:
            messagebox.showwarning(_t("Filigran"), _t("Filigran yazısı boş olamaz."), parent=self.w)
            return
        self.sonuc = {"metin": metin, "renk": self.renk.get(), "opaklik": self.koyuluk.get(),
                      "capraz": self.capraz.get(), "secili": self.secili.get()}
        self.w.destroy()

    def bekle(self):
        self.w.wait_window()
        return self.sonuc


class KucultPenceresi:
    """Küçültme derecesini sorar. bekle(): "hafif" / "guclu" ya da None. v4.7"""

    def __init__(self, ana, onceki):
        self.sonuc = None
        w = self.w = tk.Toplevel(ana)
        w.title(_t("Küçülterek Kaydet"))
        w.configure(bg=BG)
        w.resizable(False, False)
        w.transient(ana)
        ic = tk.Frame(w, bg=BG, padx=18, pady=14)
        ic.pack(fill="both")
        tk.Label(ic, text=_t("Ne kadar küçültülsün?"), font=(F, 9, "bold"), bg=BG,
                 fg=YAZI).pack(anchor="w")
        self.derece = tk.StringVar(value=onceki if onceki in KUCULTME else "hafif")
        for kod, ad, aciklama in (
                ("hafif", "Hafif", "Görünüş neredeyse aynı kalır. E-posta ve arşiv için."),
                ("guclu", "Güçlü", "Daha küçük olur; fotoğraf ve taranmış sayfalar biraz "
                                   "bulanıklaşabilir.")):
            tk.Radiobutton(ic, text=_t(ad), variable=self.derece, value=kod, font=(F, 9, "bold"),
                           bg=BG, activebackground=BG).pack(anchor="w", pady=(8, 0))
            tk.Label(ic, text=_t(aciklama), font=(F, 8), bg=BG, fg=SOLUK, wraplength=340,
                     justify="left").pack(anchor="w", padx=(22, 0))
        tk.Label(ic, text=_t("Küçülen kısım çoğunlukla resimlerdir (taranmış sayfa, fotoğraf, "
                             "logo). Yazılar, siyah-beyaz taramalar ve imza/kaşe resimleri "
                             "bozulmaz. Açık olan belge değişmez; küçültülmüş kopya ayrı "
                             "kaydedilir."),
                 font=(F, 8), bg=BG, fg=SOLUK, wraplength=360, justify="left").pack(
                     anchor="w", pady=(12, 0))
        d = tk.Frame(ic, bg=BG)
        d.pack(fill="x", pady=(12, 0))
        tk.Button(d, text=_t("Vazgeç"), font=(F, 9), relief="solid", bd=1, bg=BG, padx=12,
                  command=w.destroy).pack(side="right")
        tk.Button(d, text=_t("Devam (yer seç)…"), font=(F, 9, "bold"), bg=YAZI, fg="white",
                  relief="flat", bd=0, padx=16, pady=4, command=self._tamam).pack(
                      side="right", padx=(0, 8))
        w.bind("<Escape>", lambda e: w.destroy())
        w.bind("<Return>", lambda e: self._tamam())
        w.update_idletasks()
        x = ana.winfo_rootx() + (ana.winfo_width() - w.winfo_width()) // 2
        y = ana.winfo_rooty() + (ana.winfo_height() - w.winfo_height()) // 3
        w.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        w.grab_set()

    def _tamam(self):
        self.sonuc = self.derece.get()
        self.w.destroy()

    def bekle(self):
        self.w.wait_window()
        return self.sonuc


class SifrePenceresi:
    """Kaydedilecek PDF'in şifresini iki kez sorar. bekle(): şifre ya da None (vazgeç). v4.4"""

    def __init__(self, ana):
        self.sonuc = None
        w = self.w = tk.Toplevel(ana)
        w.title(_t("Şifreyle Kaydet"))
        w.configure(bg=BG)
        w.resizable(False, False)
        w.transient(ana)
        ic = tk.Frame(w, bg=BG, padx=18, pady=14)
        ic.pack(fill="both")
        tk.Label(ic, text=_t("Kaydedilen PDF, bu şifre yazılmadan açılamaz."),
                 font=(F, 9, "bold"), bg=BG, fg=YAZI).pack(anchor="w")
        tablo = tk.Frame(ic, bg=BG)
        tablo.pack(anchor="w", pady=(10, 0))
        self.girisler = []
        for i, yazi in enumerate((_t("Şifre:"), _t("Şifre (tekrar):"))):
            tk.Label(tablo, text=yazi, font=(F, 9), bg=BG, fg=YAZI).grid(
                row=i, column=0, sticky="w", padx=(0, 8), pady=3)
            g = tk.Entry(tablo, width=28, font=(F, 10), show="•", relief="solid", bd=1)
            g.grid(row=i, column=1, pady=3)
            self.girisler.append(g)
        self.goster = tk.BooleanVar(value=False)
        tk.Checkbutton(ic, text=_t("Şifreyi göster"), variable=self.goster, font=(F, 9), bg=BG,
                       activebackground=BG, command=self._goster).pack(anchor="w", pady=(4, 0))
        tk.Label(ic, text=_t("Şifreyi unutmayın: program şifreyi hiçbir yere kaydetmez, "
                             "unutulursa PDF açılamaz. Açık olan belge şifresiz kalır."),
                 font=(F, 8), bg=BG, fg=SOLUK, wraplength=330, justify="left").pack(
                     anchor="w", pady=(8, 0))
        d = tk.Frame(ic, bg=BG)
        d.pack(fill="x", pady=(12, 0))
        tk.Button(d, text=_t("Vazgeç"), font=(F, 9), relief="solid", bd=1, bg=BG, padx=12,
                  command=w.destroy).pack(side="right")
        tk.Button(d, text=_t("Devam (yer seç)…"), font=(F, 9, "bold"), bg=YAZI, fg="white",
                  relief="flat", bd=0, padx=16, pady=4, command=self._tamam).pack(
                      side="right", padx=(0, 8))
        w.bind("<Escape>", lambda e: w.destroy())
        w.bind("<Return>", lambda e: self._tamam())
        w.update_idletasks()
        x = ana.winfo_rootx() + (ana.winfo_width() - w.winfo_width()) // 2
        y = ana.winfo_rooty() + (ana.winfo_height() - w.winfo_height()) // 3
        w.geometry(f"+{max(x, 0)}+{max(y, 0)}")
        w.grab_set()
        self.girisler[0].focus_set()

    def _goster(self):
        for g in self.girisler:
            g.configure(show="" if self.goster.get() else "•")

    def _tamam(self):
        s1, s2 = (g.get() for g in self.girisler)
        if not s1:
            messagebox.showwarning(_t("Şifre"), _t("Şifre boş olamaz."), parent=self.w)
            return
        if s1 != s2:
            messagebox.showwarning(_t("Şifre"), _t("İki şifre aynı değil. Tekrar yazın."),
                                   parent=self.w)
            self.girisler[1].delete(0, "end")
            self.girisler[1].focus_set()
            return
        self.sonuc = s1
        self.w.destroy()

    def bekle(self):
        self.w.wait_window()
        return self.sonuc


class SayfaNoPenceresi:
    """Sayfa numarası seçenekleri: biçim, konum, başlangıç, ilk sayfa, büyüklük."""

    def __init__(self, ana, onceki):
        self.sonuc = None
        w = self.w = tk.Toplevel(ana)
        w.title(_t("Sayfa Numarası Ekle"))
        w.configure(bg=BG)
        w.resizable(False, False)
        w.transient(ana)
        ic = tk.Frame(w, bg=BG, padx=18, pady=14)
        ic.pack(fill="both")

        def baslik(yazi):
            tk.Label(ic, text=yazi, font=(F, 9, "bold"), bg=BG, fg=YAZI).pack(anchor="w",
                                                                                pady=(6, 0))
        baslik(_t("Biçim:"))
        self.bicim = tk.StringVar(value=onceki.get("bicim", SAYFA_NO_BICIMLERI[1][1]))
        sat = tk.Frame(ic, bg=BG)
        sat.pack(anchor="w")
        for ad, desen in SAYFA_NO_BICIMLERI:
            tk.Radiobutton(sat, text=_t(ad), variable=self.bicim, value=desen, font=(F, 9), bg=BG,
                           activebackground=BG).pack(side="left", padx=(0, 6))
        baslik(_t("Yeri:"))
        self.konum = tk.StringVar(value=onceki.get("konum", "alt_orta"))
        sat = tk.Frame(ic, bg=BG)
        sat.pack(anchor="w")
        for ad, kod in SAYFA_NO_KONUMLARI:
            tk.Radiobutton(sat, text=_t(ad), variable=self.konum, value=kod, font=(F, 9), bg=BG,
                           activebackground=BG).pack(side="left", padx=(0, 6))
        sat = tk.Frame(ic, bg=BG)
        sat.pack(anchor="w", pady=(10, 0))
        tk.Label(sat, text=_t("İlk numara:"), font=(F, 9), bg=BG, fg=YAZI).pack(side="left")
        self.baslangic = tk.Spinbox(sat, from_=0, to=9999, width=5, font=(F, 10),
                                    justify="center")
        self.baslangic.delete(0, "end")
        self.baslangic.insert(0, "1")
        self.baslangic.pack(side="left", padx=(4, 14))
        tk.Label(sat, text=_t("Büyüklük:"), font=(F, 9), bg=BG, fg=YAZI).pack(side="left")
        self.boyut = tk.Spinbox(sat, from_=6, to=24, increment=0.5, width=5, font=(F, 10),
                                justify="center")
        self.boyut.delete(0, "end")
        self.boyut.insert(0, f"{onceki.get('boyut', 10):g}")
        self.boyut.pack(side="left", padx=4)
        self.ilk_haric = tk.BooleanVar(value=onceki.get("ilk_haric", False))
        tk.Checkbutton(ic, text=_t("İlk sayfaya (kapak) koyma"), variable=self.ilk_haric, font=(F, 9),
                       bg=BG, activebackground=BG).pack(anchor="w", pady=(8, 0))
        tk.Label(ic, text=_t("Numaralar kaydedene kadar diğer eklenen yazılar gibidir: taşınır, çift "
                          "tıklayıp düzeltilir,\nDelete ile silinir. Hepsi tek Geri Al ile kalkar."),
                 font=(F, 8), bg=BG, fg=SOLUK, justify="left").pack(anchor="w", pady=(8, 0))
        d = tk.Frame(ic, bg=BG)
        d.pack(fill="x", pady=(12, 0))
        tk.Button(d, text=_t("Vazgeç"), font=(F, 9), relief="solid", bd=1, bg=BG, padx=12,
                  command=w.destroy).pack(side="right")
        tk.Button(d, text=_t("Ekle"), font=(F, 9, "bold"), bg=YAZI, fg="white", relief="flat", bd=0,
                  padx=16, pady=4, command=self._tamam).pack(side="right", padx=(0, 8))
        w.bind("<Escape>", lambda e: w.destroy())
        w.bind("<Return>", lambda e: self._tamam())
        w.update_idletasks()
        w.geometry(f"+{ana.winfo_rootx() + 260}+{ana.winfo_rooty() + 160}")
        w.grab_set()

    def _tamam(self):
        try:
            baslangic = int(self.baslangic.get())
            boyut = float(self.boyut.get().replace(",", "."))
            if not 0 <= baslangic <= 99999 or not 4 <= boyut <= 72:
                raise ValueError
        except ValueError:
            messagebox.showwarning(_t("Sayfa numarası"), _t("İlk numara bir tam sayı, büyüklük 4 ile 72 "
                                   "arasında olmalı."), parent=self.w)
            return
        self.sonuc = {"bicim": self.bicim.get(), "konum": self.konum.get(),
                      "baslangic": baslangic, "boyut": boyut, "ilk_haric": self.ilk_haric.get()}
        self.w.destroy()

    def bekle(self):
        self.w.wait_window()
        return self.sonuc


class FormPenceresi:
    """PDF'in doldurulabilir alanlarını listeler; Tamam'da değişenler yazılır."""

    def __init__(self, ana, alanlar, odak_xref=None):
        self.sonuc = None
        self.alanlar = alanlar
        w = self.w = tk.Toplevel(ana)
        w.title(_t("Formu Doldur"))
        w.configure(bg=BG)
        w.transient(ana)
        ust = tk.Frame(w, bg=BG, padx=16, pady=10)
        ust.pack(fill="x")
        sayi = len({(a["ad"],) if a["tur"] == pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON else a["xref"]
                    for a in alanlar if not a["salt"]})
        tk.Label(ust, text=_t("Bu PDF'te {0} doldurulacak alan var. Yazın / seçin, sonra Tamam.").format(sayi), font=(F, 9), bg=BG, fg=SOLUK).pack(anchor="w")
        orta = tk.Frame(w, bg=BG)
        orta.pack(fill="both", expand=True, padx=(16, 4))
        tuval = tk.Canvas(orta, bg=BG, highlightthickness=0, width=560,
                          height=min(460, 40 + 34 * len(alanlar)))
        kay = tk.Scrollbar(orta, orient="vertical", command=tuval.yview)
        tuval.configure(yscrollcommand=kay.set)
        kay.pack(side="right", fill="y")
        tuval.pack(side="left", fill="both", expand=True)
        ic = tk.Frame(tuval, bg=BG)
        tuval.create_window(0, 0, window=ic, anchor="nw")
        ic.bind("<Configure>", lambda e: tuval.configure(scrollregion=tuval.bbox("all")))
        w.bind("<MouseWheel>", lambda e: tuval.yview_scroll(-1 if e.delta > 0 else 1, "units"))

        self.girdiler = []          # (alan, değer okuyucu, ilk değer)
        radyolar = {}
        odak = None
        satir = 0
        son_sayfa = None
        for a in alanlar:
            if a["sayfa"] != son_sayfa:
                son_sayfa = a["sayfa"]
                tk.Label(ic, text=_t('Sayfa {0}').format(a['sayfa'] + 1), font=(F, 9, "bold"), bg=BG,
                         fg=VURGU).grid(row=satir, column=0, columnspan=2, sticky="w",
                                        pady=(8, 2))
                satir += 1
            tur = a["tur"]
            if tur == pymupdf.PDF_WIDGET_TYPE_RADIOBUTTON:
                anahtar = (a["ad"],)
                if anahtar not in radyolar:
                    var = tk.StringVar(value="-")      # "-": hiçbiri seçili değil
                    cer = tk.Frame(ic, bg=BG)
                    tk.Label(ic, text=(a["ad"] or _t("Seçim"))[:40], font=(F, 9), bg=BG, fg=YAZI,
                             anchor="w").grid(row=satir, column=0, sticky="w", padx=(0, 10))
                    cer.grid(row=satir, column=1, sticky="w", pady=2)
                    satir += 1
                    radyolar[anahtar] = (var, cer, [])
                var, cer, uyeler = radyolar[anahtar]
                uyeler.append(a)
                if form_isaretli_mi(a) or str(a["deger"]) == a["acik"]:
                    var.set(str(a["xref"]))
                rb = tk.Radiobutton(cer, text=a["acik"], variable=var, value=str(a["xref"]),
                                    tristatevalue="?belirsiz?", font=(F, 9), bg=BG,
                                    activebackground=BG,
                                    state="disabled" if a["salt"] else "normal")
                rb.pack(side="left", padx=(0, 8))
                ilk = var.get() == str(a["xref"])
                self.girdiler.append((a, lambda v=var, x=a["xref"]: v.get() == str(x), ilk))
                if a["xref"] == odak_xref:
                    odak = rb
                continue
            tk.Label(ic, text=(a["etiket"] or _t("(adsız alan)"))[:40], font=(F, 9), bg=BG,
                     fg=YAZI, anchor="w").grid(row=satir, column=0, sticky="nw", padx=(0, 10),
                                               pady=3)
            durum = "disabled" if a["salt"] else "normal"
            if tur == pymupdf.PDF_WIDGET_TYPE_CHECKBOX:
                var = tk.BooleanVar(value=form_isaretli_mi(a))
                g = tk.Checkbutton(ic, variable=var, bg=BG, activebackground=BG, state=durum)
                g.grid(row=satir, column=1, sticky="w")
                self.girdiler.append((a, var.get, var.get()))
            elif tur in (pymupdf.PDF_WIDGET_TYPE_COMBOBOX, pymupdf.PDF_WIDGET_TYPE_LISTBOX):
                secenekler = [s[1] if isinstance(s, (list, tuple)) else s
                              for s in a["secenekler"]]
                deger = a["deger"] if isinstance(a["deger"], str) else (
                    a["deger"][0] if a["deger"] else "")
                var = tk.StringVar(value=deger or "")
                g = tk.OptionMenu(ic, var, "", *secenekler)
                g.configure(font=(F, 9), bg=BG, relief="solid", bd=1, highlightthickness=0,
                            anchor="w", width=36, state=durum)
                g.grid(row=satir, column=1, sticky="w", pady=2)
                self.girdiler.append((a, var.get, var.get()))
            elif a["cok_satir"]:
                g = tk.Text(ic, width=48, height=3, font=(F, 10), relief="solid", bd=1,
                            wrap="word")
                g.insert("1.0", a["deger"] or "")
                g.grid(row=satir, column=1, sticky="w", pady=2)
                if a["salt"]:
                    g.configure(state="disabled")
                self.girdiler.append((a, lambda g=g: g.get("1.0", "end-1c"), a["deger"] or ""))
            else:
                g = tk.Entry(ic, width=48, font=(F, 10), relief="solid", bd=1)
                g.insert(0, a["deger"] or "")
                g.configure(state=durum)
                g.grid(row=satir, column=1, sticky="w", pady=2, ipady=2)
                self.girdiler.append((a, g.get, a["deger"] or ""))
            if a["xref"] == odak_xref:
                odak = g
            satir += 1

        alt = tk.Frame(w, bg=BG, padx=16, pady=10)
        alt.pack(fill="x")
        tk.Label(alt, text=_t("Kaydedene kadar orijinal değişmez. Geri Al ile geri alınır."),
                 font=(F, 8), bg=BG, fg=SOLUK).pack(side="left")
        tk.Button(alt, text=_t("Vazgeç"), font=(F, 9), relief="solid", bd=1, bg=BG, padx=12,
                  command=w.destroy).pack(side="right")
        tk.Button(alt, text=_t("Tamam"), font=(F, 9, "bold"), bg=YAZI, fg="white", relief="flat",
                  bd=0, padx=16, pady=4, command=self._tamam).pack(side="right", padx=(0, 8))
        w.bind("<Escape>", lambda e: w.destroy())
        w.update_idletasks()
        w.geometry(f"+{ana.winfo_rootx() + 220}+{ana.winfo_rooty() + 110}")
        w.grab_set()
        self.odak = odak
        if odak is not None:
            odak.focus_set()
            w.update_idletasks()
            y = odak.winfo_y()
            yuk = ic.winfo_height() or 1
            tuval.yview_moveto(max(0.0, (y - 60) / yuk))

    def _tamam(self):
        self.sonuc = [(a, oku()) for a, oku, ilk in self.girdiler
                      if not a["salt"] and oku() != ilk]
        self.w.destroy()

    def bekle(self):
        self.w.wait_window()
        return self.sonuc


class AramaPenceresi:
    """Ara / Değiştir penceresi. Açıkken sayfayla çalışmaya devam edilebilir."""

    def __init__(self, ana):
        self.ana = ana
        p = self.p = tk.Toplevel(ana.root)
        p.title(_t("Ara / Değiştir"))
        p.configure(bg=BG)
        p.transient(ana.root)
        p.resizable(False, False)
        g = tk.Frame(p, bg=BG, padx=16, pady=12)
        g.pack(fill="both")
        tk.Label(g, text=_t("Aranan:"), font=(F, 9), bg=BG, fg=YAZI).grid(row=0, column=0,
                                                                      sticky="w", pady=3)
        self.aranan = tk.Entry(g, font=(F, 10), width=34, relief="solid", bd=1)
        self.aranan.grid(row=0, column=1, columnspan=2, sticky="ew", pady=3, padx=(8, 0))
        tk.Label(g, text=_t("Yerine:"), font=(F, 9), bg=BG, fg=YAZI).grid(row=1, column=0,
                                                                      sticky="w", pady=3)
        self.yeni = tk.Entry(g, font=(F, 10), width=34, relief="solid", bd=1)
        self.yeni.grid(row=1, column=1, columnspan=2, sticky="ew", pady=3, padx=(8, 0))

        def dugme(yazi, komut, kalin=False):
            return tk.Button(g, text=yazi, font=(F, 9, "bold" if kalin else ""), relief="solid",
                             bd=1, bg=VURGU if kalin else BG, fg="white" if kalin else YAZI,
                             activebackground=VURGU_BG, cursor="hand2", padx=8, command=komut)
        dugme(_t("◀  Önceki"), lambda: self.ana.ara_git(-1)).grid(
            row=2, column=1, sticky="ew", padx=(8, 3), pady=(8, 3))
        dugme(_t("Sonraki  ▶"), lambda: self.ana.ara_git(1), kalin=True).grid(
            row=2, column=2, sticky="ew", padx=(3, 0), pady=(8, 3))
        dugme(_t("Değiştir"), self.ana.arama_degistir_bir).grid(
            row=3, column=1, sticky="ew", padx=(8, 3), pady=3)
        dugme(_t("Tümünü Değiştir"), self.ana.arama_degistir_hepsi).grid(
            row=3, column=2, sticky="ew", padx=(3, 0), pady=3)
        self.durum = tk.Label(g, text="", font=(F, 9, "bold"), bg=BG, fg=VURGU, anchor="w",
                              justify="left", wraplength=ana.px(330))
        self.durum.grid(row=4, column=0, columnspan=3, sticky="w", pady=(8, 0))
        # bulunanların listesi: tıklanan yere gidilir
        lc = tk.Frame(g, bg=BG)
        lc.grid(row=5, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        self.liste = tk.Listbox(lc, font=(F, 9), height=8, width=46, activestyle="none",
                                relief="solid", bd=1, highlightthickness=0,
                                selectbackground=VURGU, selectforeground="white",
                                fg=YAZI, exportselection=False)
        kd = tk.Scrollbar(lc, orient="vertical", command=self.liste.yview)
        self.liste.configure(yscrollcommand=kd.set)
        kd.pack(side="right", fill="y")
        self.liste.pack(side="left", fill="both", expand=True)
        self.liste.bind("<<ListboxSelect>>", self._listeden_secildi)
        self._liste_anahtar = None
        g.columnconfigure(1, weight=1, uniform="d")
        g.columnconfigure(2, weight=1, uniform="d")
        for w in (self.aranan, self.yeni):
            w.bind("<Return>", lambda e: self.ana.ara_git(1))
            w.bind("<Shift-Return>", lambda e: self.ana.ara_git(-1))
        p.bind("<Escape>", lambda e: self.kapat())
        p.bind("<Control-f>", lambda e: self.one_getir())
        p.bind("<Control-z>", lambda e: self.ana.geri_al())
        p.bind("<Control-y>", lambda e: self.ana.ileri_al())
        self.aranan.bind("<KeyRelease>", self._yazildi)
        p.protocol("WM_DELETE_WINDOW", self.kapat)
        p.update_idletasks()
        r = ana.root
        x = r.winfo_rootx() + r.winfo_width() - p.winfo_reqwidth() - ana.px(40)
        y = r.winfo_rooty() + ana.px(150)
        p.geometry(f"+{max(0, x)}+{max(0, y)}")
        self.one_getir()

    def _yazildi(self, e):
        if e.keysym not in ("Return", "Escape", "Shift_L", "Shift_R"):
            self.ana.arama_temizle()

    def _listeden_secildi(self, e):
        sec = self.liste.curselection()
        if sec:
            self.ana.ara_listeden(sec[0])

    def liste_goster(self, b):
        """Bulunanları listeye yazar (değiştiyse) ve gösterilen sırayı seçer."""
        if self._liste_anahtar != b["anahtar"]:
            self.liste.delete(0, "end")
            for s, _, _, cevre in b["liste"]:
                self.liste.insert("end", _t('Sayfa {0}:   {1}').format(s + 1, cevre))
            self._liste_anahtar = b["anahtar"]
        self.liste.selection_clear(0, "end")
        self.liste.selection_set(b["i"])
        self.liste.see(b["i"])

    def liste_temizle(self):
        self.liste.delete(0, "end")
        self._liste_anahtar = None

    def one_getir(self):
        self.p.deiconify()
        self.p.lift()
        self.aranan.focus_set()
        self.aranan.select_range(0, "end")

    def yaz(self, yazi, tur="bilgi"):
        self.durum.configure(text=yazi, fg={"bilgi": VURGU, "tamam": YESIL,
                                            "uyari": KIRMIZI}[tur])

    def kapat(self):
        self.p.destroy()
        self.ana._ara = None
        self.ana.arama_temizle()


def dil_baslat():
    """İlk kez kuran (ayar dosyası yok) İngilizce başlar; eski kullanıcılar Türkçe kalır.
    Sonra seçilen dil hatırlanır."""
    global DIL
    dil = ayar_oku("dil")
    if dil not in dict(DILLER):
        ilk_kez = not os.path.exists(os.path.join(KULLANICI_KLASORU, "ayarlar.json"))
        dil = "en" if ilk_kez else "tr"
        ayar_yaz("dil", dil)
    DIL = dil


class Uygulama:
    def __init__(self, dosyalar=()):
        dil_baslat()
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)   # yazılar net görünsün
        except Exception:
            pass
        try:
            from tkinterdnd2 import TkinterDnD, DND_FILES
            self.root = TkinterDnD.Tk()
            self.dnd = DND_FILES
        except Exception:
            self.root = tk.Tk()
            self.dnd = None
        r = self.root
        r.configure(bg=BG)
        self.s = r.winfo_fpixels("1i") / 96          # ekran büyütmesi (1.0, 1.25, 1.5 ...)
        self._ikon()

        # belge durumu
        self.doc = None
        self.dosya = None              # ilk açılan PDF (orijinal; asla üstüne yazılmaz)
        self.kaynaklar = []            # birleştirmede kullanılan bütün PDF'ler
        self.gecmis = []               # geri al için önceki hâller
        self.ileri = []                # ileri al için geri alınmış hâller
        self.durum_no = 0              # belgenin şu anki hâlinin numarası
        self.kayitli_no = 0            # en son kaydedilen (ya da açılan) hâlin numarası
        self._sayac = 0
        self.nesneler = []             # eklenen yazı/kaşe parçaları (kaydedene kadar ayrı)
        self.secili_nesne = None       # seçili parçanın kimliği
        self._nesne_no = 0
        self._tasima = None            # parça sürüklenirken bilgileri
        self._yazi_tut = None          # PDF'te var olan yazı sürüklenirken bilgileri
        self._kirpma = None            # kaşe kırpılırken bilgileri
        self._kirp_suruk = None        # kırpma çerçevesi sürüklenirken bilgileri
        self._kirp_gorunum = None      # kırparken gösterilen geçici (soluk) resim
        self._sinir_itme = 0           # sayfa sınırında tekerlek kaç kez itildi
        self._bildirim_zaman = None
        self._ciz_bekliyor = False     # sürükleme bitince sayfa yeniden çizilecek mi
        self._son_itme = None          # ok tuşuyla kaydırma (geri al adımlarını birleştirmek için)
        self.aktif = 0                 # ekranda gösterilen sayfa
        self.secili = set()            # soldaki listede seçili sayfalar
        self.mod = "gez"
        self.zoom = 1.0
        self.sigdir = True
        self.kase_resmi = ayar_oku("kase_resmi")
        if self.kase_resmi and not os.path.exists(self.kase_resmi):
            self.kase_resmi = None
        self._parcalar = []
        self._resimler = []                # "Taşı" modunda sayfadaki resimler
        self._sayfa_resmi = None
        self._kucuk_resimler = []
        self._surukle = None
        self._yeniden_ciz_bekleyen = None
        self._not_tut = None           # yapışkan not sürüklenirken bilgileri
        self._ara = None               # Ara / Değiştir penceresi
        self._bulunan = None           # son aramanın sonuçları
        self._belge_no = 0             # her PDF açılışında artar (arama sonuçları için)
        self._ocr_onbellek = {}        # taranmış sayfa tanıma sonuçları (sayfa görünüşüne göre)
        self._ocr_son = None           # (belge/durum, {sayfa: satırlar}) son tanıma
        self._kalem = None             # kalemle çizilirken bilgileri
        self._silgi = None             # silgi basılı tutulurken bilgileri
        renk = ayar_oku("kalem_renk")
        self.kalem_renk = renk if renk in dict(KALEM_RENKLERI) else KALEM_RENKLERI[0][0]
        kal = ayar_oku("kalem_kalinlik")
        self.kalem_kalinlik = kal if kal in dict(KALEM_KALINLIKLARI) else KALEM_KALINLIKLARI[1][0]
        self.sil_siyah = False          # Alanı Sil: her açılışta beyazdan başlar (v4.6)

        self._arayuz()
        self._baslik_guncelle()
        w, h = r.winfo_screenwidth(), r.winfo_screenheight()
        r.geometry(f"{int(w * 0.78)}x{int(h * 0.84)}+{int(w * 0.11)}+{int(h * 0.04)}")
        r.minsize(int(900 * self.s), int(600 * self.s))
        r.protocol("WM_DELETE_WINDOW", self.kapat)

        def beklenmeyen(tip, deger, tb):
            self.hata(f"Pencere işlemi sırasında (mod: {self.mod})",
                      hata_bilgisi=(tip, deger, tb))
            hata_kutusu(r, _t(PROGRAM), _t("Beklenmeyen bir hata oldu.\n") + _sade_mesaj(deger))
        r.report_callback_exception = beklenmeyen

        pdfler = [d for d in dosyalar if (d.lower().endswith(".pdf") or resim_mi(d))
                  and os.path.isfile(d)]
        if pdfler:
            r.after(50, lambda: self.ac(pdfler[0], ekler=pdfler[1:]))
        r.attributes("-topmost", True)
        r.after(400, lambda: r.attributes("-topmost", False))

    # ------------------------------------------------------------ arayüz
    def px(self, n):
        return int(n * self.s)

    def _arayuz(self):
        r = self.root
        # üst: başlık + logo
        bas = tk.Frame(r, bg=BG, padx=18, pady=8)
        bas.pack(fill="x")
        yazilar = tk.Frame(bas, bg=BG)
        yazilar.pack(side="left", anchor="w")
        tk.Label(yazilar, text=_t(PROGRAM), font=(F, 15, "bold"), bg=BG, fg=YAZI).pack(anchor="w")
        self.dosya_etiket = tk.Label(bas, text="", font=(F, 9), bg=BG, fg=SOLUK)
        self.dosya_etiket.pack(side="left", padx=30, anchor="s")
        # dil seçimi: en sağ üstte (logo varsa onun solunda değil, sağında)
        self.dil_degisken = tk.StringVar(r, DIL)
        self.dil_dugme = tk.Menubutton(bas, text="", font=(F, 9), relief="solid", bd=1,
                                       bg=BG, fg=YAZI, activebackground=GRI_BG,
                                       highlightthickness=0, cursor="hand2", padx=8, pady=2)
        self.dil_dugme.pack(side="right", anchor="ne", padx=(12, 0))
        dm = tk.Menu(self.dil_dugme, tearoff=0, font=(F, 9))
        for kod, ad in DILLER:
            dm.add_radiobutton(label=ad, value=kod, variable=self.dil_degisken,
                               command=lambda k=kod: self.dil_degistir(k))
        self.dil_dugme.configure(menu=dm)
        self._dil_yazisi()
        self.logo = self._logo()
        if self.logo:
            tk.Label(bas, image=self.logo, bg=BG, bd=0).pack(side="right", anchor="ne")

        # araç çubuğu
        tk.Frame(r, bg=CIZGI, height=1).pack(fill="x")
        arac = self.arac = tk.Frame(r, bg=GRI_BG, padx=14, pady=7)
        arac.pack(fill="x")
        # Farklı Kaydet önce yerleşir: pencere daralınca o değil, soldakiler sıkışır
        self.dugme_kaydet = tk.Button(arac, text=_t("💾  Farklı Kaydet…"), font=(F, 9, "bold"),
                                      bg=YAZI, fg="white", activebackground="#374151",
                                      activeforeground="white", disabledforeground="#9CA3AF",
                                      relief="flat", bd=0, padx=14, pady=5, cursor="hand2",
                                      command=self.kaydet)
        self.dugme_kaydet.pack(side="right")
        self.dugme_yazdir = tk.Button(arac, text=_t("🖨  Yazdır"), font=(F, 9), relief="flat", bd=0,
                                      bg=GRI_BG, fg=YAZI, activebackground="#DDE3EA",
                                      disabledforeground="#A0A7B1", cursor="hand2", padx=10,
                                      pady=5, command=self.yazdir_sor)
        self.dugme_yazdir.pack(side="right", padx=(0, 6))
        self.dugme_ac = self._dugme(arac, _t("📂  PDF Aç"), self.ac_sor)
        self.dugme_son = tk.Menubutton(arac, text="▾", font=(F, 9), relief="flat", bd=0,
                                       bg=GRI_BG, fg=YAZI, activebackground="#DDE3EA",
                                       cursor="hand2", padx=3, pady=5)
        self.dugme_son.pack(side="left", padx=(0, 1))
        self._son_menu = tk.Menu(self.dugme_son, tearoff=0, font=(F, 9),
                                 postcommand=self._son_menu_doldur)
        self.dugme_son.configure(menu=self._son_menu)
        self.dugme_ekle = self._dugme(arac, _t("➕  PDF Ekle (birleştir)"), self.pdf_ekle_sor)
        self._ayrac(arac)
        self.mod_dugmeleri = {}
        for mod, (yazi, _) in MODLAR.items():
            if mod not in OZEL_MODLAR:
                komut = self.kase_menu if mod == "kase" else (lambda m=mod: self.mod_sec(m))
                self.mod_dugmeleri[mod] = self._dugme(arac, yazi, komut)
        self.ozel_dugme = tk.Menubutton(arac, text=_t("🧰  Özel Araçlar ▾"), font=(F, 9),
                                        relief="flat", bd=0, bg=GRI_BG, fg=YAZI,
                                        activebackground="#DDE3EA",
                                        disabledforeground="#A0A7B1", cursor="hand2",
                                        padx=10, pady=5)
        self.ozel_dugme.pack(side="left", padx=1)
        om = tk.Menu(self.ozel_dugme, tearoff=0, font=(F, 9))
        for mod in OZEL_MODLAR:
            if mod in ("tik", "dikdortgen"):
                om.add_separator()
            om.add_command(label=_t(MODLAR[mod][0]), command=lambda m=mod: self.mod_sec(m))
        om.add_separator()
        om.add_command(label=_t("🔍  Bul / Değiştir…"), accelerator="Ctrl+F", command=self.ara_ac)
        om.add_command(label=_t("📝  Formu doldur…"), command=self.form_doldur)
        om.add_command(label=_t("🔢  Sayfa numarası ekle…"), command=self.sayfa_no_sor)
        om.add_command(label=_t("💧  Filigran ekle…"), command=self.filigran_sor)
        om.add_command(label=_t("🖼  Resim olarak kaydet (JPG)…"), command=self.secimi_resim_kaydet)
        om.add_separator()
        om.add_command(label=_t("🔎  Aranabilir kaydet (taranmış)…"), command=self.aranabilir_kaydet)
        om.add_command(label=_t("🗜  Küçülterek kaydet…"), command=self.kucultup_kaydet)
        om.add_command(label=_t("🔒  Şifreyle kaydet…"), command=self.sifreyle_kaydet)
        om.add_command(label=_t("ℹ  Belge bilgileri (yazar, program…)…"),
                       command=self.belge_bilgileri_goster)
        self.ozel_dugme.configure(menu=om)
        self.dugme_ara = self._dugme(arac, _t("🔍  Ara"), self.ara_ac)
        self._ayrac(arac)
        self.dugme_geri = self._dugme(arac, _t("↶  Geri Al"), self.geri_al)
        self.dugme_ileri = self._dugme(arac, _t("↷  İleri Al"), self.ileri_al)
        tk.Frame(r, bg=CIZGI, height=1).pack(fill="x")

        # ipucu / bilgi şeridi
        self.serit = tk.Frame(r, bg=VURGU_BG, padx=16, pady=6)
        self.serit.pack(fill="x")
        self.ipucu = tk.Label(self.serit, text="", font=(F, 9), bg=VURGU_BG, fg=VURGU,
                              anchor="w", justify="left")
        self.ipucu.pack(side="left", fill="x", expand=True)
        self.serit_dugmeler = tk.Frame(self.serit, bg=VURGU_BG)
        self.serit_dugmeler.pack(side="right")

        # orta: sol sayfa listesi + sağda sayfa
        orta = tk.Frame(r, bg=BG)
        orta.pack(fill="both", expand=True)
        sol = tk.Frame(orta, bg=BG, width=self.px(236))
        sol.pack(side="left", fill="y")
        sol.pack_propagate(False)
        tk.Label(sol, text=_t("Sayfalar"), font=(F, 10, "bold"), bg=BG, fg=YAZI).pack(
            anchor="w", padx=12, pady=(8, 0))
        tk.Label(sol, text=_t("Ctrl / Shift ile birden çok seçilir"), font=(F, 8), bg=BG,
                 fg=SOLUK).pack(anchor="w", padx=12)
        islemler = tk.Frame(sol, bg=BG, padx=10, pady=6)
        islemler.pack(fill="x")
        for i in range(2):
            islemler.columnconfigure(i, weight=1, uniform="a")
        self.sayfa_dugmeleri = []
        for i, (yazi, komut) in enumerate((
                (_t("↺  Sola döndür"), lambda: self.dondur(-90)),
                (_t("↻  Sağa döndür"), lambda: self.dondur(90)),
                (_t("▲  Yukarı"), lambda: self.tasi(-1)),
                (_t("▼  Aşağı"), lambda: self.tasi(1)),
                (_t("✕  Sil"), self.sil),
                (_t("✂  Ayır…"), self.ayir))):
            b = tk.Button(islemler, text=yazi, font=(F, 8), relief="solid", bd=1, bg=BG,
                          activebackground=VURGU_BG, cursor="hand2", anchor="w", padx=6,
                          command=komut)
            b.grid(row=i // 2, column=i % 2, sticky="ew", padx=2, pady=2)
            self.sayfa_dugmeleri.append(b)
        liste = tk.Frame(sol, bg=SAYFA_BG)
        liste.pack(fill="both", expand=True)
        self.kucuk = tk.Canvas(liste, bg=SAYFA_BG, highlightthickness=0, bd=0)
        kc = tk.Scrollbar(liste, orient="vertical", command=self.kucuk.yview)
        self.kucuk.configure(yscrollcommand=lambda a, b: (kc.set(a, b), self._kucuk_sonra()))
        self.kucuk.bind("<Configure>", lambda e: self._kucuk_sonra())
        kc.pack(side="right", fill="y")
        self.kucuk.pack(side="left", fill="both", expand=True)
        self.kucuk.bind("<Button-1>", self._kucuk_tik)
        self.kucuk.bind("<Button-3>", self._kucuk_sag_tik)
        tk.Frame(orta, bg=CIZGI, width=1).pack(side="left", fill="y")

        sag = tk.Frame(orta, bg=SAYFA_BG)
        sag.pack(side="left", fill="both", expand=True)
        self.tuval = tk.Canvas(sag, bg=SAYFA_BG, highlightthickness=0, bd=0)
        dy = tk.Scrollbar(sag, orient="vertical", command=self.tuval.yview)
        dx = tk.Scrollbar(sag, orient="horizontal", command=self.tuval.xview)
        self.tuval.configure(yscrollcommand=dy.set, xscrollcommand=dx.set)
        dy.pack(side="right", fill="y")
        dx.pack(side="bottom", fill="x")
        self.tuval.pack(side="left", fill="both", expand=True)
        self.tuval.bind("<Configure>", self._tuval_boyut)
        self.tuval.bind("<ButtonPress-1>", self._bas)
        self.tuval.bind("<B1-Motion>", self._surukle_hareket)
        self.tuval.bind("<ButtonRelease-1>", self._birak)
        self.tuval.bind("<Motion>", self._uzerinde)
        self.tuval.bind("<Double-Button-1>", self._cift_tik)
        self.tuval.bind("<Button-3>", self._sayfa_sag_tik)
        self.tuval.bind("<Leave>", lambda e: self.tuval.delete("notipucu"))
        r.bind_all("<MouseWheel>", self._tekerlek)

        # alt çizgi + imza
        tk.Frame(r, bg=CIZGI, height=1).pack(fill="x", side="bottom", before=orta)
        alt = tk.Frame(r, bg=BG, padx=18, pady=5)
        alt.pack(fill="x", side="bottom", before=orta)
        self.surum_etiket = tk.Label(alt, text=_t('v{0}  ·  Geliştiren: {1}').format(
            VERSION, GELISTIREN), font=(F, 8), bg=BG, fg="#9CA3AF")
        self.surum_etiket.pack(side="left")
        self.sayfa_bilgi = tk.Label(alt, text="", font=(F, 8), bg=BG, fg=SOLUK)
        self.sayfa_bilgi.pack(side="left", padx=30)
        hk = tk.Label(alt, text=_t("Hakkında"), font=(F, 8, "underline"), bg=BG, fg=VURGU,
                      cursor="hand2")
        hk.pack(side="right")
        hk.bind("<Button-1>", lambda e: self.hakkinda())
        hl = tk.Label(alt, text=_t("Hata kaydı"), font=(F, 8, "underline"), bg=BG, fg=VURGU,
                      cursor="hand2")
        hl.pack(side="right", padx=(0, 14))
        hl.bind("<Button-1>", lambda e: hata_kaydini_ac(self.root))
        # yakınlaştırma: alt çubukta (pencere daralınca araç çubuğundan taşıyordu)
        yak = tk.Frame(alt, bg=BG)
        yak.pack(side="right", padx=(0, 30))

        def kucuk(yazi, komut):
            tk.Button(yak, text=yazi, font=(F, 8), relief="solid", bd=1, bg=BG, fg=YAZI,
                      activebackground=VURGU_BG, cursor="hand2", padx=7, pady=0,
                      command=komut).pack(side="left", padx=2)
        kucuk("−", lambda: self.yakinlas(1 / 1.2))
        self.zoom_etiket = tk.Label(yak, text="", font=(F, 8), bg=BG, fg=YAZI, width=6)
        self.zoom_etiket.pack(side="left")
        kucuk("+", lambda: self.yakinlas(1.2))
        kucuk(_t("Sığdır"), self.sigdir_ac)

        # klavye
        r.bind("<Control-z>", lambda e: self.geri_al())
        r.bind("<Control-y>", lambda e: self.ileri_al())
        r.bind("<Control-Y>", lambda e: self.ileri_al())
        r.bind("<Control-Z>", lambda e: self.geri_al())
        r.bind("<Control-s>", lambda e: self.kaydet())
        r.bind("<Control-p>", lambda e: self.yazdir_sor())
        r.bind("<Control-P>", lambda e: self.yazdir_sor())
        r.bind("<Control-o>", lambda e: self.ac_sor())
        r.bind("<Control-f>", lambda e: self.ara_ac())
        r.bind("<Control-F>", lambda e: self.ara_ac())
        r.bind("<Escape>", lambda e: self._vazgec())
        r.bind("<Delete>", lambda e: self.nesne_sil())
        r.bind("<Return>", lambda e: self.kirp_uygula() if self._kirpma is not None else None)
        for tus, (dx, dy) in (("Left", (-1, 0)), ("Right", (1, 0)), ("Up", (0, -1)),
                              ("Down", (0, 1))):
            r.bind(f"<{tus}>", lambda e, dx=dx, dy=dy: self._ok_tusu(dx, dy, False))
            r.bind(f"<Shift-{tus}>", lambda e, dx=dx, dy=dy: self._ok_tusu(dx, dy, True))
        r.bind("<Prior>", lambda e: self.sayfaya_git(self.aktif - 1))
        r.bind("<Next>", lambda e: self.sayfaya_git(self.aktif + 1))

        if self.dnd:
            r.drop_target_register(self.dnd)
            r.dnd_bind("<<Drop>>", self._birakildi)

        self.mod_sec("gez")
        self._durum_guncelle()
        self._arac_hazirla()

    # --- dar pencerede araç çubuğu: düğmelerde sadece simge, üstüne gelince adı
    def _arac_hazirla(self):
        """Araç çubuğunun tam yazılı genişliğini ölçer; pencere bundan darsa simgeli olur."""
        self._kisa = False
        self._balon = None
        self._arac_dugmeleri = [
            (self.dugme_ac, "📂  PDF Aç"), (self.dugme_ekle, "➕  PDF Ekle (birleştir)"),
            *((self.mod_dugmeleri[m], MODLAR[m][0]) for m in self.mod_dugmeleri),
            (self.ozel_dugme, "🧰  Özel Araçlar"), (self.dugme_ara, "🔍  Ara"),
            (self.dugme_geri, "↶  Geri Al"), (self.dugme_ileri, "↷  İleri Al"),
            (self.dugme_yazdir, "🖨  Yazdır"), (self.dugme_kaydet, "💾  Farklı Kaydet…")]
        for b, tam in self._arac_dugmeleri:
            b.bind("<Enter>", lambda e, b=b, t=tam: self._balon_ac(b, t), add="+")
            b.bind("<Leave>", lambda e: self._balon_kapat(), add="+")
        self._seviye_olc()
        self.root.bind("<Configure>", self._arac_duzeni, add="+")

    def _seviye_olc(self):
        """Araç çubuğunun 0 (tam) ve 1 (kısaltılmış) seviyedeki genişliği (dil değişince de)."""
        # 0: tam yazı · 1: dar aralık, kısaltılmış adlar · 2: sadece simge (üstüne gelince adı)
        self._seviye = 0
        self._seviye_gen = []
        for s in (0, 1):
            self._arac_seviye(s)
            self.root.update_idletasks()
            self._seviye_gen.append(self.arac.winfo_reqwidth() + self.px(20))
        self._arac_seviye(0)
        if self.root.winfo_ismapped():
            self._arac_duzeni()

    # --- dil
    def _dil_yazisi(self):
        self.dil_dugme.configure(text=f"🌐 {DIL.upper()} ▾")
        self.dil_degisken.set(DIL)

    def dil_degistir(self, yeni):
        """Pencereyi kapatmadan bütün yazıları seçilen dile çevirir."""
        global DIL
        if yeni == DIL or yeni not in dict(DILLER):
            self._dil_yazisi()
            return
        DIL = yeni
        ayar_yaz("dil", yeni)

        def cevir(w):
            try:
                yazi = w.cget("text")
            except tk.TclError:
                yazi = None
            if isinstance(yazi, str) and yazi:
                karsilik = ceviri_bul(yazi, yeni)
                if karsilik is not None:
                    w.configure(text=karsilik)
            if isinstance(w, tk.Menu):
                son = w.index("end")
                for i in range(0 if son is None else son + 1):
                    if w.type(i) in ("command", "radiobutton", "checkbutton", "cascade"):
                        karsilik = ceviri_bul(w.entrycget(i, "label"), yeni)
                        if karsilik is not None:
                            w.entryconfigure(i, label=karsilik)
            if isinstance(w, tk.Toplevel):
                karsilik = ceviri_bul(w.title(), yeni)
                if karsilik is not None:
                    w.title(karsilik)
            for c in w.winfo_children():
                cevir(c)

        cevir(self.root)
        # yazısı sayıyla birlikte üretilenler yeniden yazılır
        self.surum_etiket.configure(text=_t('v{0}  ·  Geliştiren: {1}').format(VERSION, GELISTIREN))
        self._dil_yazisi()
        self._seviye_olc()
        self._durum_guncelle()
        self._mod_ipucu()
        if self.doc is None:
            self.sayfayi_ciz()

    _ORTA_ADLAR = {"➕  PDF Ekle (birleştir)": "➕  PDF Ekle", "💾  Farklı Kaydet…": "💾  Kaydet…"}

    def _arac_seviye(self, s):
        self._seviye = s
        self._kisa = s == 2
        for b, tam in self._arac_dugmeleri:
            if b is not self.ozel_dugme:
                b.configure(text=(_t(tam), _t(self._ORTA_ADLAR.get(tam, tam)),
                                  tam.split("  ")[0])[s])
            if b is not self.dugme_kaydet:
                b.configure(padx=10 if s == 0 else 6)
        self._ozel_yazi_guncelle()

    def _arac_duzeni(self, e=None):
        if e is not None and e.widget is not self.root:
            return
        w = self.root.winfo_width()
        s = 0 if w >= self._seviye_gen[0] else (1 if w >= self._seviye_gen[1] else 2)
        if s != self._seviye:
            self._arac_seviye(s)

    def _ozel_yazi_guncelle(self):
        ozel = self.mod in OZEL_MODLAR
        if getattr(self, "_kisa", False):
            yazi = f"🧰 {MODLAR[self.mod][0].split('  ')[0]} ▾" if ozel else "🧰 ▾"
        else:
            yazi = f"🧰  {_t(MODLAR[self.mod][0])} ▾" if ozel else _t("🧰  Özel Araçlar ▾")
        self.ozel_dugme.configure(text=yazi)

    def _balon_ac(self, b, yazi):
        self._balon_kapat()
        if not self._kisa:
            return
        t = self._balon = tk.Toplevel(self.root)
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        tk.Label(t, text=" ".join(_t(yazi).split()), font=(F, 8), bg="#FFFFE1", fg=YAZI,
                 relief="solid", bd=1, padx=6, pady=2).pack()
        t.geometry(f"+{b.winfo_rootx()}+{b.winfo_rooty() + b.winfo_height() + 2}")

    def _balon_kapat(self):
        if getattr(self, "_balon", None) is not None:
            self._balon.destroy()
            self._balon = None

    def _dugme(self, ust, yazi, komut, padx=10):
        b = tk.Button(ust, text=yazi, font=(F, 9), relief="flat", bd=0, bg=GRI_BG, fg=YAZI,
                      activebackground="#DDE3EA", disabledforeground="#A0A7B1",
                      cursor="hand2", padx=padx, pady=5, command=komut)
        b.pack(side="left", padx=1)
        return b

    def _ayrac(self, ust):
        tk.Frame(ust, bg=CIZGI, width=1, height=self.px(22)).pack(side="left", padx=8)

    def _logo(self):
        """Logo isteğe bağlı (v4.0): program klasöründe (exe ise exe'nin yanında)
        logo.png / logo_2x.png varsa sağ üstte gösterilir, yoksa hiç yer kaplamaz.
        Logo dosyaları GitHub'a gönderilmez (.gitignore)."""
        adlar = ("logo_2x.png", "logo.png") if self.s >= 1.5 else ("logo.png", "logo_2x.png")
        klasorler = [getattr(sys, "_MEIPASS", "")]
        if getattr(sys, "frozen", False):
            klasorler.append(os.path.dirname(sys.executable))
        klasorler.append(PROGRAM_KLASORU)
        for ad in adlar:
            for klasor in klasorler:
                yol = os.path.join(klasor, ad)
                if klasor and os.path.exists(yol):
                    try:
                        return tk.PhotoImage(file=yol)
                    except tk.TclError:
                        pass
        return None

    def _ikon(self):
        for klasor in (getattr(sys, "_MEIPASS", ""), PROGRAM_KLASORU):
            yol = os.path.join(klasor, "ikon.ico")
            if klasor and os.path.exists(yol):
                try:
                    self.root.iconbitmap(default=yol)
                except tk.TclError:
                    pass
                return

    def _baslik_guncelle(self):
        ad = os.path.basename(self.dosya) if self.dosya else ""
        yildiz = " *" if self.degisti else ""
        self.root.title(f"{_t(PROGRAM)} v{VERSION}" +(f"  —  {ad}{yildiz}" if ad else ""))
        if self.dosya:
            ek = _t('  (+{0} PDF eklendi)').format(len(self.kaynaklar) - 1) if len(self.kaynaklar) > 1 else ""
            durum = _t("  ·  kaydedilmemiş değişiklik var") if self.degisti else ""
            self.dosya_etiket.configure(text=f"📄 {ad}{ek}{durum}",
                                        fg="#B45309" if self.degisti else SOLUK)
        else:
            self.dosya_etiket.configure(text="")

    def _durum_guncelle(self):
        var = self.doc is not None
        st = "normal" if var else "disabled"
        for b in [self.dugme_ekle, self.dugme_kaydet, self.dugme_yazdir,
                  *self.mod_dugmeleri.values(),
                  *self.sayfa_dugmeleri, self.ozel_dugme, self.dugme_ara]:
            b.configure(state=st)
        self.dugme_kaydet.configure(bg=YAZI if var else "#C9CED6")
        self.dugme_geri.configure(state="normal" if self.gecmis else "disabled")
        self.dugme_ileri.configure(state="normal" if self.ileri else "disabled")
        if var:
            sec = sorted(self.secili) or [self.aktif]
            ek = _t('  ·  {0} sayfa seçili').format(len(sec)) if len(sec) > 1 else ""
            self.sayfa_bilgi.configure(text=_t('Sayfa {0} / {1}{2}').format(self.aktif + 1, len(self.doc), ek))
        else:
            self.sayfa_bilgi.configure(text="")
        self.zoom_etiket.configure(text=f"%{round(self.zoom * 100 / self.s)}" if var else "")
        self._baslik_guncelle()

    def ipucu_yaz(self, yazi, tur="bilgi", dugmeler=()):
        bg, fg = {"bilgi": (VURGU_BG, VURGU), "tamam": (YESIL_BG, YESIL),
                  "uyari": (KIRMIZI_BG, KIRMIZI)}[tur]
        for w in (self.serit, self.ipucu, self.serit_dugmeler):
            w.configure(bg=bg)
        self.ipucu.configure(text=yazi, fg=fg)
        for c in self.serit_dugmeler.winfo_children():
            c.destroy()
        for d in dugmeler:
            if d is None:                         # ayraç
                tk.Frame(self.serit_dugmeler, bg=bg, width=self.px(10)).pack(side="left")
                continue
            yazi_, komut = d[0], d[1]
            secili = len(d) > 2 and d[2]
            tk.Button(self.serit_dugmeler, text=yazi_, font=(F, 8, "bold" if secili else ""),
                      relief="solid", bd=1, bg=VURGU if secili else BG,
                      fg="white" if secili else YAZI, activebackground=VURGU_BG,
                      cursor="hand2", padx=8, command=komut).pack(side="left", padx=3)

    def _mod_ipucu(self):
        if self.doc is None:
            self.ipucu_yaz(_t("Başlamak için PDF'i bu pencereye sürükleyin ya da \"PDF Aç\"a basın."))
            return
        yazi = _t(MODLAR[self.mod][1])
        dugmeler = ()
        if self.mod == "kase":
            if self.kase_resmi:
                yazi += _t('   Resim: {0}').format(self._kase_adi())
            dugmeler = ((_t("Başka resim seç…"), self.kase_resmi_sec),
                        (_t("✍ İmza çiz…"), self.imza_ciz))
        elif self.mod == "sil":
            if self.sil_siyah:
                yazi = _t("Karartılacak yerin çevresine kutu çizin ya da bir yazıya tıklayın: "
                          "orası siyah olur, altındaki yazı ve resim PDF'ten kalıcı olarak silinir.")
            dugmeler = ((_t("⬜ Beyaz ile kapat"), lambda: self.sil_rengi_sec(False),
                         not self.sil_siyah),
                        (_t("⬛ Siyah ile karart"), lambda: self.sil_rengi_sec(True),
                         self.sil_siyah))
        elif self.mod == "kalem" or self.mod in SEKIL_MODLARI:
            dugmeler =tuple((_t(ad), lambda a=ad: self.kalem_ayarla(renk=a), ad == self.kalem_renk)
                             for ad, _r in KALEM_RENKLERI) + (None,) + tuple(
                (_t(ad), lambda a=ad: self.kalem_ayarla(kalinlik=a), ad == self.kalem_kalinlik)
                for ad, _k in KALEM_KALINLIKLARI)
        self.ipucu_yaz(yazi, dugmeler=dugmeler)

    def kalem_ayarla(self, renk=None, kalinlik=None):
        if renk:
            self.kalem_renk = renk
            ayar_yaz("kalem_renk", renk)
        if kalinlik:
            self.kalem_kalinlik = kalinlik
            ayar_yaz("kalem_kalinlik", kalinlik)
        self._mod_ipucu()

    # ------------------------------------------------------------ dosya
    def degisiklik_kontrol(self, ne="devam etmek"):
        ne = _t(ne)
        if self.doc is not None and self.degisti:
            return messagebox.askyesno(
                _t("Kaydedilmemiş değişiklik"),
                _t('Yaptığınız değişiklikler henüz kaydedilmedi.\n\nKaydetmeden {0} istiyor musunuz? (Değişiklikler kaybolur.)').format(ne), icon="warning", parent=self.root)
        return True

    SON_SINIR = 8

    def son_dosyalar(self):
        """Son açılan dosyalar (en yeni önce), hâlâ yerinde duranlar."""
        liste = ayar_oku("son_dosyalar", []) or []
        return [y for y in liste if isinstance(y, str) and os.path.isfile(y)][:self.SON_SINIR]

    def _son_ekle(self, yol):
        yol = os.path.abspath(yol)
        liste = [y for y in (ayar_oku("son_dosyalar", []) or [])
                 if isinstance(y, str) and not ayni_dosya(y, yol)]
        ayar_yaz("son_dosyalar", ([yol] + liste)[:self.SON_SINIR * 2])

    def _son_menu_doldur(self):
        m = self._son_menu
        m.delete(0, "end")
        liste = self.son_dosyalar()
        if not liste:
            m.add_command(label=_t("(Henüz açılan dosya yok)"), state="disabled")
            return
        m.add_command(label=_t("Son açılanlar"), state="disabled")
        for i, y in enumerate(liste):
            klasor = os.path.basename(os.path.dirname(y)) or os.path.dirname(y)
            m.add_command(label=f"{i + 1}.  {os.path.basename(y)}   —  {klasor}",
                          command=lambda y=y: self.son_ac(y))
        m.add_separator()
        m.add_command(label=_t("Listeyi temizle"), command=lambda: ayar_yaz("son_dosyalar", []))

    def son_ac(self, yol):
        if not os.path.isfile(yol):
            hata_kutusu(self.root, _t("Bulunamadı"), _t('"{0}" bulunamadı (silinmiş ya da taşınmış olabilir).').format(os.path.basename(yol)), kayit_var=False)
            return
        if self.degisiklik_kontrol(_t("başka PDF açmak")):
            self.ac(yol, sormadan=True)

    def ac_sor(self):
        if not self.degisiklik_kontrol(_t("başka PDF açmak")):
            return
        yollar = filedialog.askopenfilenames(
            parent=self.root, title=_t("Düzenlenecek PDF'i (ya da resmi) seçin"),
            filetypes=[(_t("PDF veya resim"), "*.pdf " + RESIM_DESENI), (_t("PDF dosyası"), "*.pdf"),
                       (_t("Resim"), RESIM_DESENI), (_t("Tüm dosyalar"), "*.*")],
            initialdir=ayar_oku("son_klasor") or os.path.expanduser("~\\Desktop"))
        if yollar:
            self.ac(yollar[0], ekler=list(yollar[1:]), sormadan=True)

    def _pdf_oku(self, yol):
        """PDF'i belleğe okur (orijinal dosya açık tutulmaz, değişmez). Resim verilirse
        tek sayfalık PDF'e çevrilir."""
        if resim_mi(yol):
            return resim_pdf(yol)
        with open(yol, "rb") as f:
            veri = f.read()
        try:
            d = pymupdf.open("pdf", veri)
        except Exception:
            raise ValueError(_t('"{0}" açılamadı: bozuk ya da gerçek bir PDF değil.').format(os.path.basename(yol)))
        if d.needs_pass:
            from tkinter import simpledialog
            ad = os.path.basename(yol)
            for deneme in range(3):
                soru = (_t('"{0}" şifreli.\nPDF\'in şifresini yazın:').format(ad) if deneme == 0 else
                        _t('Şifre yanlış. Tekrar deneyin ({0}. deneme / 3):').format(deneme + 1))
                sifre = simpledialog.askstring(_t("Şifreli PDF"), soru, show="•", parent=self.root)
                if sifre is None:
                    raise Vazgecildi()
                if d.authenticate(sifre):
                    break
            else:
                raise ValueError(_t('"{0}" açılamadı: şifre 3 kez yanlış girildi.').format(ad))
            # şifresiz kopya üzerinde çalış (kaydederken şifre konmaz)
            d = pymupdf.open("pdf", d.tobytes(encryption=pymupdf.PDF_ENCRYPT_NONE))
            d.sifreliydi = True
        return d

    def ac(self, yol, ekler=(), sormadan=False):
        if not sormadan and not self.degisiklik_kontrol(_t("başka PDF açmak")):
            return
        try:
            d = self._pdf_oku(yol)
        except Vazgecildi:
            return
        except Exception as e:
            beklenen = isinstance(e, ValueError)
            self.hata("PDF açılırken", dosyalar=[yol], tur="UYARI" if beklenen else "HATA",
                      bos_belge=True)
            hata_kutusu(self.root, _t("Açılamadı"), str(e) if beklenen else
                        _t('"{0}" açılamadı.\n{1}').format(os.path.basename(yol), _sade_mesaj(e)))
            return
        self._kirp_kapat()
        if self.doc is not None:
            self.doc.close()
        self.doc, self.dosya, self.kaynaklar = d, os.path.abspath(yol), [os.path.abspath(yol)]
        self.gecmis, self.ileri = [], []
        self.durum_no = self.kayitli_no = 0
        self._belge_no += 1
        self._bulunan = None
        if len(self._ocr_onbellek) > 300:
            self._ocr_onbellek.clear()
        self.nesneler, self.secili_nesne = [], None
        self.aktif, self.secili = 0, {0}
        ayar_yaz("son_klasor", os.path.dirname(self.dosya))
        self._son_ekle(self.dosya)
        self.sigdir = True
        self.mod_sec("gez")
        self.tumunu_ciz()
        if any(any(True for _ in p.widgets()) for p in d):
            self.ipucu_yaz(_t("📝  Bu PDF'te doldurulacak form var: kutuya çift tıklayın ya da "
                           "Özel Araçlar → Formu doldur."), "uyari")
        if getattr(d, "sifreliydi", False):
            self.ipucu_yaz(_t("🔒  Şifreli PDF açıldı. Kaydet ile kaydettiğiniz kopya şifresiz olur "
                           "(orijinal şifreli kalır). Şifreli kopya için: Özel Araçlar → Şifreyle "
                           "kaydet."), "uyari")
        if ekler:
            self.pdf_ekle(ekler)

    def pdf_ekle_sor(self):
        if self.doc is None:
            return
        yollar = filedialog.askopenfilenames(
            parent=self.root, title=_t("Sona eklenecek PDF'leri ya da resimleri seçin"),
            filetypes=[(_t("PDF veya resim"), "*.pdf " + RESIM_DESENI), (_t("PDF dosyası"), "*.pdf"),
                       (_t("Resim"), RESIM_DESENI)],
            initialdir=os.path.dirname(self.dosya) if self.dosya else None)
        if yollar:
            self.pdf_ekle(list(yollar))

    def araya_ekle_sor(self, i):
        """Soldaki listede sağ tık: i. sayfanın arkasına PDF ya da resim ekler."""
        if self.doc is None:
            return
        yollar = filedialog.askopenfilenames(
            parent=self.root, title=_t("Sayfa {0}'den sonra eklenecek PDF'leri ya da resimleri seçin").format(i + 1),
            filetypes=[(_t("PDF veya resim"), "*.pdf " + RESIM_DESENI), (_t("PDF dosyası"), "*.pdf"),
                       (_t("Resim"), RESIM_DESENI)],
            initialdir=os.path.dirname(self.dosya) if self.dosya else None)
        if yollar:
            self.pdf_ekle(list(yollar), konum=i + 1)

    def pdf_ekle(self, yollar, konum=None):
        """PDF'leri ya da resimleri ekler: konum yoksa sona, varsa o sayfa numarasının önüne."""
        okunan = []
        for y in yollar:
            try:
                okunan.append((y, self._pdf_oku(y)))
            except Vazgecildi:
                continue
            except Exception as e:
                beklenen = isinstance(e, ValueError)
                self.hata("PDF eklenirken (birleştirme)", dosyalar=self.kaynaklar + [y],
                          tur="UYARI" if beklenen else "HATA")
                hata_kutusu(self.root, _t("Eklenemedi"), str(e) if beklenen else
                            _t('"{0}" eklenemedi.\n{1}').format(os.path.basename(y), _sade_mesaj(e)))
        if not okunan:
            return
        self.kayit_noktasi()
        ilk = len(self.doc) if konum is None else max(0, min(konum, len(self.doc)))
        eklenen = 0
        for y, d in okunan:
            self.doc.insert_pdf(d, start_at=ilk + eklenen)
            eklenen += len(d)
            d.close()
            self.kaynaklar.append(os.path.abspath(y))
        for n in self.nesneler:                   # araya eklenince sonraki sayfaların parçaları
            if n["sayfa"] >= ilk:
                n["sayfa"] += eklenen
        self._yeni_durum()
        self.aktif, self.secili = ilk, {ilk}
        self.tumunu_ciz()
        adlar = ", ".join(os.path.basename(y) for y, _ in okunan)
        self.ipucu_yaz(_t("Eklendi: {0}  →  sayfa {1}'den itibaren ({2} sayfa). Sırayı soldaki ▲ ▼ düğmeleriyle değiştirebilirsiniz.").format(adlar, ilk + 1, eklenen), "tamam")

    def _birakildi(self, e):
        yollar = [y for y in birakilan_dosyalar(e.data) if y.lower().endswith(".pdf") or resim_mi(y)]
        if not yollar:
            messagebox.showinfo(_t(PROGRAM), _t("Sadece PDF dosyaları ve resimler (JPG, PNG…) "
                                "açılabilir."), parent=self.root)
            return e.action
        if self.doc is None:
            self.ac(yollar[0], ekler=yollar[1:], sormadan=True)
        else:
            cevap = messagebox.askyesnocancel(
                _t("PDF bırakıldı"),
                _t("Bıraktığınız dosya açık belgenin SONUNA eklensin mi?\n\n"
                "Evet  →  sona ekle (birleştir)\nHayır  →  onun yerine bunu aç"),
                parent=self.root)
            if cevap is True:
                self.pdf_ekle(yollar)
            elif cevap is False:
                self.ac(yollar[0], ekler=yollar[1:])
        return e.action

    def onerilen_ad(self, ek="düzenlendi"):
        ek = _t(ek)
        temel = os.path.splitext(os.path.basename(self.dosya))[0]
        klasor = os.path.dirname(self.dosya)
        ad = f"{temel} ({ek}).pdf"
        i = 2
        while os.path.exists(os.path.join(klasor, ad)):
            ad = f"{temel} ({ek} {i}).pdf"
            i += 1
        return klasor, ad

    def _kaynak_mi(self, yol):
        return any(ayni_dosya(yol, k) for k in self.kaynaklar)

    def farkli_kaydet_sor(self, ek="düzenlendi", baslik="Farklı Kaydet", jpg=False):
        """jpg=True ise kayıt türü listesinde JPG de çıkar; seçilirse dönen ad .jpg ile biter."""
        baslik = _t(baslik)
        klasor, ad = self.onerilen_ad(ek)
        turler =[(_t("PDF dosyası"), "*.pdf")] + ([(_t("JPG resmi"), "*.jpg")] if jpg else [])
        tur = tk.StringVar(self.root, turler[0][0])
        while True:
            hedef = filedialog.asksaveasfilename(
                parent=self.root, title=_t('{0} — nereye ve hangi adla kaydedilsin?').format(baslik),
                initialdir=klasor, initialfile=ad, defaultextension=".pdf",
                filetypes=turler, typevariable=tur)
            if not hedef:
                return None
            if jpg and (tur.get().startswith("JPG")
                        or hedef.lower().endswith((".jpg", ".jpeg"))):
                yeni = self._jpg_adi(hedef)
                # ad burada değiştiyse Windows "üstüne yazılsın mı" diye sormamıştır
                if yeni != hedef and not self._ustune_yazilsin_mi([(0, yeni)]):
                    klasor, ad = os.path.dirname(yeni), os.path.basename(yeni)
                    continue
                return yeni
            if not hedef.lower().endswith(".pdf"):
                hedef += ".pdf"
            if self._kaynak_mi(hedef):
                messagebox.showwarning(
                    _t("Orijinal korunuyor"),
                    _t("Orijinal PDF'in üstüne kaydedilemez (orijinal hiç değişmesin diye).\n\n"
                    "Lütfen başka bir ad seçin."), parent=self.root)
                klasor, ad = os.path.dirname(hedef), os.path.basename(self.onerilen_ad(ek)[1])
                continue
            return hedef

    @staticmethod
    def _jpg_adi(yol):
        """Tür JPG seçilince adın sonunda kalan .pdf'i atar: "a.pdf" / "a.pdf.jpg" → "a.jpg"."""
        govde, uzanti = os.path.splitext(yol)
        if uzanti.lower() not in (".jpg", ".jpeg"):
            govde, uzanti = yol, ".jpg"
        if govde.lower().endswith(".pdf"):
            govde = govde[:-4]
        return govde + uzanti

    def kaydet(self):
        if self.doc is None or self._suruklemede():
            return
        if self._kirpma is not None:      # açık kırpma kaydetmeden önce uygulanır
            self.kirp_uygula()
        hedef = self.farkli_kaydet_sor(jpg=True)
        if not hedef:
            return
        if hedef.lower().endswith((".jpg", ".jpeg")):
            self._belgeyi_jpg_kaydet(hedef)
            return
        kopya = nesneli_kopya(self.doc, self.nesneler)
        tamam = self._dosyaya_yaz(kopya, hedef)
        kopya.close()
        if tamam:
            self.kayitli_no = self.durum_no
            self._durum_guncelle()
            self._kaydedildi_goster(hedef)

    def aranabilir_kaydet(self):
        """Taranmış sayfaların yazısını tanıyıp görünmez yazı olarak ekler ve ayrı bir kopya
        kaydeder: kopya her programda aranır, yazısı kopyalanır. Açık belge değişmez (v4.8)."""
        if self.doc is None or self._suruklemede():
            return
        if self._kirpma is not None:
            self.kirp_uygula()
        baslik = _t("Aranabilir Kaydet")
        taranan = [i for i, p in enumerate(self.doc) if taranmis_mi(p)]
        if not taranan:
            messagebox.showinfo(baslik, _t("Bu PDF'te taranmış sayfa yok; yazısı zaten "
                                           "aranabiliyor. Normal Kaydet yeterli."),
                                parent=self.root)
            return
        if not ocr_var_mi():
            hata_kutusu(self.root, baslik, _t("Bu bilgisayarda Windows yazı tanıma bulunamadı: "
                                              "sayfalar aranabilir yapılamaz."), kayit_var=False)
            return
        hedef = self.farkli_kaydet_sor(ek="aranabilir", baslik="Aranabilir Kaydet")
        if not hedef:
            return
        kopya = None
        try:
            taninan = self._sayfalari_tani(taranan, self.ipucu_yaz)
            kopya = nesneli_kopya(self.doc, self.nesneler)
            sayfa = sum(1 for i, st in taninan.items() if gorunmez_yazi_ekle(kopya[i], st))
            if not sayfa:
                self.ipucu_yaz(_t("Taranmış sayfalarda okunabilen yazı bulunamadı; dosya "
                                  "kaydedilmedi."), "uyari")
                return
            tamam = self._dosyaya_yaz(kopya, hedef)
        except Exception as e:
            self.hata("Aranabilir kaydederken")
            self._mod_ipucu()
            hata_kutusu(self.root, _t("Kaydedilemedi"), _t('Kaydedilemedi.\n{0}').format(_sade_mesaj(e)))
            return
        finally:
            if kopya is not None:
                kopya.close()
        if not tamam:
            self._mod_ipucu()
            return
        self.kayitli_no = self.durum_no
        self._durum_guncelle()
        self._kaydedildi_goster(hedef, _t("✔  Aranabilir kaydedildi: {0} taranmış sayfanın yazısı "
                                          "eklendi. Yazı tanıma bazı harflerde yanılabilir.").format(sayfa))

    def kucultup_kaydet(self):
        """Resimleri yeniden sıkıştırarak küçük bir kopya kaydeder (v4.7)."""
        if self.doc is None or self._suruklemede():
            return
        if self._kirpma is not None:
            self.kirp_uygula()
        derece = KucultPenceresi(self.root, ayar_oku("kucultme")).bekle()
        if not derece:
            return
        ayar_yaz("kucultme", derece)
        hedef = self.farkli_kaydet_sor(ek="küçültülmüş", baslik="Küçülterek Kaydet")
        if not hedef:
            return
        self.ipucu_yaz(_t("🗜  Küçültülüyor…"))
        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        try:
            kopya = nesneli_kopya(self.doc, self.nesneler)
            once = len(kopya.tobytes(garbage=3, deflate=True))    # normal Kaydet'in boyu
            tamam = self._dosyaya_yaz(kopya, hedef, kucult=derece)
            kopya.close()
        finally:
            self.root.configure(cursor="")
        if not tamam:
            self._mod_ipucu()
            return
        self.kayitli_no = self.durum_no
        self._durum_guncelle()
        sonra = os.path.getsize(hedef)
        if sonra >= once * 0.95:
            yazi = _t("✔  Kaydedildi ({0}). Belgede küçültülecek büyük resim yokmuş; boyut "
                      "neredeyse aynı kaldı.").format(boyut_yazi(sonra))
        else:
            yazi = _t("✔  Küçültülerek kaydedildi: {0} → {1} (%{2} daha küçük).").format(
                boyut_yazi(once), boyut_yazi(sonra), round(100 - 100 * sonra / once))
        self._kaydedildi_goster(hedef, yazi)

    def sifreyle_kaydet(self):
        """Şifre sorar, sonra PDF'i şifreli olarak kaydeder (v4.4)."""
        if self.doc is None or self._suruklemede():
            return
        if self._kirpma is not None:
            self.kirp_uygula()
        sifre = SifrePenceresi(self.root).bekle()
        if not sifre:
            return
        hedef = self.farkli_kaydet_sor(ek="şifreli", baslik="Şifreyle Kaydet")
        if not hedef:
            return
        kopya = nesneli_kopya(self.doc, self.nesneler)
        tamam = self._dosyaya_yaz(kopya, hedef, sifre=sifre)
        kopya.close()
        if tamam:
            self.kayitli_no = self.durum_no
            self._durum_guncelle()
            self._kaydedildi_goster(hedef, _t('✔  Şifreli olarak kaydedildi: {0}').format(hedef))

    def yazdir_sor(self):
        if self.doc is None or self._suruklemede():
            return
        if self._kirpma is not None:
            self.kirp_uygula()
        # Windows'un yazıcı penceresi ayrı iş parçacığında açılır: Tk penceresine bağlanınca
        # kilitleniyordu. Pencere açıkken programın penceresi kilitlenir (tıklanamaz), program
        # bu arada ekranı çizmeye devam eder.
        import threading
        import time
        secim = self._secim()
        sonuc = {}

        def sor():
            try:
                sonuc["v"] = yazici_sor(None, len(self.doc), secim)
            except Exception as e:
                sonuc["e"] = e
        is_ = threading.Thread(target=sor, daemon=True)
        self.root.attributes("-disabled", True)
        try:
            is_.start()
            while is_.is_alive():
                self.root.update()
                time.sleep(0.02)
        finally:
            self.root.attributes("-disabled", False)
            self.root.lift()
        if "e" in sonuc:
            self.hata("Yazıcı penceresi açılırken", tur="UYARI",
                      hata_bilgisi=(type(sonuc["e"]), sonuc["e"], sonuc["e"].__traceback__))
            hata_kutusu(self.root, _t("Yazdırılamadı"), _sade_mesaj(sonuc["e"]))
            return
        sonuc = sonuc.get("v")
        if sonuc is None:
            return
        self.yazdir(*sonuc)

    def yazdir(self, hdc, sayfalar, cikti=None):
        kopya = nesneli_kopya(self.doc, self.nesneler)
        ad = os.path.splitext(os.path.basename(self.dosya))[0]

        def ilerleme(no, toplam):
            self.ipucu_yaz(_t('🖨  Yazıcıya gönderiliyor: sayfa {0} / {1}…').format(no + 1, toplam))
            self.root.update_idletasks()
        self.root.configure(cursor="watch")
        try:
            yazdir(hdc, kopya, sayfalar, ad, cikti=cikti, ilerleme=ilerleme)
        except Exception as e:
            self.hata("Yazdırırken", ek=f"{len(sayfalar)} sayfa")
            hata_kutusu(self.root, _t("Yazdırılamadı"), _t('Yazdırılamadı.\n{0}').format(_sade_mesaj(e)))
            return
        finally:
            kopya.close()
            self.root.configure(cursor="")
        self.ipucu_yaz(_t('✔  {0} sayfa yazıcıya gönderildi. (Yapışkan not simgeleri basılmaz.)').format(len(sayfalar)), "tamam")

    def _dosyaya_yaz(self, doc, hedef, sifre=None, kucult=None):
        try:
            guvenli_kaydet(doc, hedef, sifre=sifre, kucult=kucult)
            return True
        except PermissionError:
            self.hata("Kaydederken", ek=f"hedef: {hedef}", tur="UYARI")
            hata_kutusu(self.root, _t("Kaydedilemedi"),
                        _t('"{0}" yazılamadı.\n\nDosya başka bir programda (ör. Acrobat) açık olabilir. Kapatıp tekrar deneyin ya da başka bir ad seçin.').format(os.path.basename(hedef)))
        except Exception as e:
            self.hata("Kaydederken", ek=f"hedef: {hedef}, {len(doc)} sayfa")
            hata_kutusu(self.root, _t("Kaydedilemedi"), _t('Kaydedilemedi.\n{0}').format(_sade_mesaj(e)))
        return False

    def _kaydedildi_goster(self, yol, yazi=None):
        self.ipucu_yaz(yazi or _t('✔  Kaydedildi: {0}').format(yol), "tamam", dugmeler=(
            (_t("Aç"), lambda: os.startfile(yol)),
            (_t("Klasörde göster"), lambda: self._klasorde_goster(yol))))

    def _klasorde_goster(self, yol):
        import subprocess
        subprocess.Popen(["explorer", "/select,", os.path.normpath(yol)])

    def kapat(self):
        if self.degisiklik_kontrol(_t("kapatmak")):
            if self._bildirim_zaman:               # ekrandaki kısa bilgi yazısı varsa kaldır
                self.root.after_cancel(self._bildirim_zaman)
                self._bildirim_zaman = None
            self.root.destroy()

    # ------------------------------------------------------------ hata kaydı
    def hata(self, nerede, dosyalar=None, ek="", tur="HATA", bos_belge=False, hata_bilgisi=None):
        """Hata kaydına açık belgenin özetini de ekler (adı, boyutu, sayfa sayısı...).
        PDF'in içeriği yazılmaz."""
        if dosyalar is None:
            dosyalar = self.kaynaklar if self.doc is not None else []
        bilgiler = [ek] if ek else []
        if self.doc is not None and not bos_belge:
            bilgiler.append(f"açık belge şu an {len(self.doc)} sayfa, sayfa {self.aktif + 1} "
                            f"gösteriliyor (döndürme {self.doc[self.aktif].rotation}°), "
                            f"{len(self.gecmis)} geri al adımı, "
                            f"{len(self.nesneler)} eklenen yazı/kaşe, "
                            f"{'kaydedilmemiş değişiklik var' if self.degisti else 'değişiklik yok'}")
        hata_yaz(nerede, dosyalar=dosyalar, islem=MODLAR[self.mod][0].split("  ")[-1],
                 ek=" | ".join(bilgiler), tur=tur, hata_bilgisi=hata_bilgisi)

    def resim_ozeti(self):
        try:
            pix = pymupdf.Pixmap(self.kase_resmi)
            return (f"{os.path.basename(self.kase_resmi)} ({pix.width}x{pix.height}, "
                    f"{boyut_yazi(os.path.getsize(self.kase_resmi))})")
        except Exception:
            return os.path.basename(self.kase_resmi or "?")

    # ------------------------------------------------------------ geri al
    @property
    def degisti(self):
        """Son kayıttan (ya da açılıştan) beri değişiklik var mı?"""
        return self.doc is not None and self.durum_no != self.kayitli_no

    def _yeni_durum(self):
        self._sayac += 1
        self.durum_no = self._sayac

    def _anlik(self):
        return (self.doc.tobytes(), self.aktif, set(self.secili), list(self.kaynaklar),
                self.durum_no, [dict(n) for n in self.nesneler], self.secili_nesne)

    def kayit_noktasi(self):
        """Bir değişiklikten hemen önce çağrılır. Yeni değişiklik ileri alınacakları siler."""
        self._kirp_kapat()
        self.gecmis.append(self._anlik())
        if len(self.gecmis) > GERI_AL_SINIR:
            self.gecmis.pop(0)
        self.ileri = []
        self._gecmisi_sinirla()

    def _gecmisi_sinirla(self):
        """Kayıtların toplam boyu sınırı aşarsa en eskiler silinir (en az 1 adım kalır)."""
        toplam = sum(len(g[0]) for g in self.gecmis) + sum(len(g[0]) for g in self.ileri)
        while toplam > GERI_AL_BELLEK and len(self.gecmis) > 1:
            toplam -= len(self.gecmis.pop(0)[0])

    def _geri_yukle(self, anlik):
        self._kirp_kapat()
        (veri, self.aktif, self.secili, self.kaynaklar, self.durum_no, nesneler,
         self.secili_nesne) = anlik
        self.nesneler = [dict(n) for n in nesneler]
        self.doc.close()
        self.doc = pymupdf.open("pdf", veri)
        self.aktif = min(self.aktif, len(self.doc) - 1)
        self.secili = {i for i in self.secili if i < len(self.doc)} or {self.aktif}
        self.tumunu_ciz()

    def geri_al(self):
        if not self.gecmis or self.doc is None or self._suruklemede():
            return
        self.ileri.append(self._anlik())
        self._geri_yukle(self.gecmis.pop())
        self._gecmisi_sinirla()
        self._son_itme = None
        self.ipucu_yaz(_t("↶  Son işlem geri alındı. Vazgeçtiyseniz İleri Al'a basın (Ctrl+Y)."))

    def ileri_al(self):
        if not self.ileri or self.doc is None or self._suruklemede():
            return
        self.gecmis.append(self._anlik())
        self._geri_yukle(self.ileri.pop())
        self._gecmisi_sinirla()
        self.ipucu_yaz(_t("↷  Geri alınan işlem yeniden yapıldı."))

    def _degisti(self, sadece_sayfa=False):
        self._yeni_durum()
        if sadece_sayfa:
            self.sayfayi_ciz()
            self._kucuk_guncelle(self.aktif)
            self._durum_guncelle()
        else:
            self.tumunu_ciz()

    # ------------------------------------------------------------ çizim
    def _suruklemede(self):
        """Fare basılı tutulup bir şey sürükleniyor mu? (parça, var olan yazı ya da kutu)"""
        return bool(self._tasima or self._yazi_tut or self._surukle or self._kirp_suruk
                    or self._kalem or self._not_tut)

    def _gorunum_sayfasi(self, i, haric=None):
        """i. sayfanın, eklenen parçalar işlenmiş görünümü. Belgenin kendisi değişmez.
        (geçici belge, sayfa) döndürür; parça yoksa (None, asıl sayfa)."""
        ns = [n for n in self.nesneler if n["sayfa"] == i and n["id"] != haric]
        if not ns:
            return None, self.doc[i]
        if self._kirp_gorunum:                 # kırparken: resmin tamamı, kesilecek yer soluk
            kid, gosterim = self._kirp_gorunum
            ns = [gosterim if n["id"] == kid else n for n in ns]
        gecici = pymupdf.open()
        gecici.insert_pdf(self.doc, from_page=i, to_page=i)
        for n in ns:
            nesne_ciz(gecici[0], n)
        return gecici, gecici[0]

    def _resim_yap(self, i, olcek):
        gecici, p = self._gorunum_sayfasi(i)
        pix = p.get_pixmap(matrix=pymupdf.Matrix(olcek, olcek), alpha=False)
        if gecici:
            gecici.close()
        return pix

    def tumunu_ciz(self):
        self.kucukleri_ciz()
        self.sayfayi_ciz()
        self._durum_guncelle()

    def kucukleri_ciz(self):
        k = self.kucuk
        k.delete("all")
        self._kucuk_resimler = []
        self._kucuk_konum = []
        if self.doc is None:
            return
        # Yer hemen ayrılır, resimler sadece görünen sayfalar için çizilir (kaydırdıkça
        # gerisi): büyük PDF'te açma / Geri Al / sayfa işleri hızlı kalır.
        genis = self.px(150)
        x0 = self.px(22)
        y = self.px(10)
        for i, p in enumerate(self.doc):
            olcek = genis / max(p.rect.width, 1)
            ir = (p.rect * pymupdf.Matrix(olcek, olcek)).irect
            w, h = ir.width, ir.height
            self._kucuk_resimler.append(None)
            k.create_rectangle(x0 - 4, y - 4, x0 + w + 4, y + h + 4, outline="",
                               fill=SAYFA_BG, tags=(f"cerceve{i}",))
            k.create_rectangle(x0, y, x0 + w, y + h, outline="", fill="#FFFFFF",
                               tags=(f"zemin{i}",))
            k.create_image(x0, y, anchor="nw", tags=(f"resim{i}",))
            k.create_text(x0 + w / 2, y + h + self.px(10), text=str(i + 1),
                          font=(F, 8), fill=SOLUK)
            self._kucuk_konum.append((y - 4, y + h + self.px(18)))
            y += h + self.px(26)
        k.configure(scrollregion=(0, 0, genis + 2 * x0, y))
        self._secimi_boya()
        self._kucuk_gorunenler()

    def _kucuk_sonra(self):
        """Liste kaydırıldı / boyutu değişti: görünen küçük resimler biraz sonra çizilir."""
        if not getattr(self, "_kucuk_bekliyor", False):
            self._kucuk_bekliyor = True
            self.root.after_idle(self._kucuk_gorunenler)

    def _kucuk_gorunenler(self):
        """Görünen (ve hemen altındaki/üstündeki) sayfaların küçük resmi yoksa çizilir."""
        self._kucuk_bekliyor = False
        if self.doc is None or not self._kucuk_resimler:
            return
        k = self.kucuk
        yuk = max(k.winfo_height(), self.px(400))
        ust, alt = k.canvasy(0) - yuk / 2, k.canvasy(0) + yuk * 1.5
        for i, (a, b) in enumerate(self._kucuk_konum):
            if b < ust or i >= len(self._kucuk_resimler) or i >= len(self.doc):
                continue
            if a > alt:
                break
            if self._kucuk_resimler[i] is None:
                self._kucuk_ciz(i)

    def _kucuk_ciz(self, i):
        p = self.doc[i]
        olcek = self.px(150) / max(p.rect.width, 1)
        pix = self._resim_yap(i, olcek)
        img = tk.PhotoImage(data=pix.tobytes("ppm"))
        self._kucuk_resimler[i] = img
        self.kucuk.itemconfigure(f"resim{i}", image=img)

    def _kucuk_guncelle(self, i):
        """Tek bir küçük resmi yeniler (yazı ekleme gibi tek sayfalık değişikliklerde)."""
        if i >= len(self._kucuk_resimler):
            return self.kucukleri_ciz()
        self._kucuk_ciz(i)

    def _secimi_boya(self):
        for i in range(len(self._kucuk_konum)):
            renk = VURGU if i in self.secili else ("#9CA3AF" if i == self.aktif else SAYFA_BG)
            self.kucuk.itemconfigure(f"cerceve{i}", fill=renk)

    def _kucuk_tik(self, e):
        if self.doc is None:
            return
        y = self.kucuk.canvasy(e.y)
        for i, (a, b) in enumerate(self._kucuk_konum):
            if a <= y <= b:
                if e.state & 0x4:                       # Ctrl
                    self.secili ^= {i}
                    if not self.secili:
                        self.secili = {i}
                elif e.state & 0x1:                     # Shift
                    bas, son = sorted((self.aktif, i))
                    self.secili = set(range(bas, son + 1))
                else:
                    self.secili = {i}
                self.aktif = i
                self._secimi_boya()
                self.sayfayi_ciz()
                self._durum_guncelle()
                return

    def _kucuk_hangi(self, e):
        """Küçük resim listesinde tıklanan sayfanın numarası (yoksa None)."""
        y = self.kucuk.canvasy(e.y)
        for i, (a, b) in enumerate(self._kucuk_konum):
            if a <= y <= b:
                return i
        return None

    def _kucuk_sag_tik(self, e):
        """Soldaki listede sağ tık: sayfa işleri menüsü."""
        if self.doc is None or self._suruklemede():
            return
        i = self._kucuk_hangi(e)
        if i is None:
            return
        if i not in self.secili:                  # seçimin dışına sağ tık: o sayfayı seç
            self.secili = {i}
            self.aktif = i
            self._secimi_boya()
            self.sayfayi_ciz()
            self._durum_guncelle()
        sec = self._secim()
        ek = _t(' ({0} sayfa)').format(len(sec)) if len(sec) > 1 else ""
        m = tk.Menu(self.root, tearoff=0, font=(F, 9))
        m.add_command(label=_t("📄  Boş sayfa ekle (sayfa {0}'den sonra)").format(i + 1),
                      command=lambda: self.bos_sayfa_ekle(i))
        m.add_command(label=_t("➕  Buraya PDF / resim ekle (sayfa {0}'den sonra)…").format(i + 1),
                      command=lambda: self.araya_ekle_sor(i))
        m.add_command(label=_t('🖼  Resim olarak kaydet (JPG){0}…').format(ek),
                      command=lambda: self.resim_olarak_kaydet(sec))
        m.add_separator()
        m.add_command(label=_t('↺  Sola döndür{0}').format(ek), command=lambda: self.dondur(-90))
        m.add_command(label=_t('↻  Sağa döndür{0}').format(ek), command=lambda: self.dondur(90))
        m.add_command(label=_t('✕  Sil{0}').format(ek), command=self.sil)
        m.add_command(label=_t("✂  Ayır…"), command=self.ayir)
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def bos_sayfa_ekle(self, i):
        """i. sayfanın hemen arkasına, ekranda onunla aynı boyutta boş sayfa ekler."""
        if self.doc is None:
            return
        r = self.doc[i].rect                      # ekranda görünen boyut (döndürme dahil)
        self.kayit_noktasi()
        self.doc.new_page(pno=i + 1, width=r.width, height=r.height)
        for n in self.nesneler:
            if n["sayfa"] > i:
                n["sayfa"] += 1
        self.aktif, self.secili = i + 1, {i + 1}
        self._degisti()
        self.ipucu_yaz(_t("✔  Sayfa {0}'den sonra boş sayfa eklendi (yeni sayfa {1}). Yanlışsa Geri Al.").format(i + 1, i + 2), "tamam")

    def _jpg_yaz(self, i, yol):
        """i. sayfayı (eklenen yazı/kaşe/kalem dahil) JPG olarak yazar. Çözünürlük 200 dpi;
        çok büyük sayfada uzun kenar en fazla 5000 piksel."""
        gecici, p = self._gorunum_sayfasi(i)
        try:
            olcek = min(200 / 72, 5000 / max(p.rect.width, p.rect.height, 1))
            pix = p.get_pixmap(matrix=pymupdf.Matrix(olcek, olcek), alpha=False)
            pix.save(yol, jpg_quality=92)
        finally:
            if gecici:
                gecici.close()

    def secimi_resim_kaydet(self):
        """Özel Araçlar menüsünden: soldaki listede seçili sayfa(lar)."""
        if self.doc is None or self._suruklemede():
            return
        if self._kirpma is not None:
            self.kirp_uygula()
        self.resim_olarak_kaydet(self._secim())

    def _belgeyi_jpg_kaydet(self, hedef):
        """Farklı Kaydet'te tür JPG seçilince. Çok sayfada her sayfa ayrı resim olur."""
        sec = list(range(len(self.doc)))
        if len(sec) > 1:
            secili = self._secim()
            bu = (_t('sadece sayfa {0}').format(secili[0] + 1) if len(secili) == 1
                  else _t('sadece seçili {0} sayfa').format(len(secili)))
            cevap = True if len(secili) == len(sec) else messagebox.askyesnocancel(
                _t("JPG olarak kaydet"),
                _t("Belgede {0} sayfa var. JPG'de her sayfa ayrı bir resim olur.\n\nEvet  →  bütün sayfalar ({1} resim)\nHayır  →  {2}").format(len(sec), len(sec), bu), parent=self.root)
            if cevap is None:
                return
            if cevap is False:
                sec = secili
        if len(sec) == 1:
            yollar = [(sec[0], hedef)]
        else:
            govde, uzanti = os.path.splitext(hedef)
            basamak = len(str(len(self.doc)))
            yollar = [(i, _t('{0} - sayfa {1}{2}').format(govde, str(i + 1).zfill(basamak), uzanti)) for i in sec]
            if not self._ustune_yazilsin_mi(yollar):
                return
        self._jpgleri_yaz(yollar)

    def _ustune_yazilsin_mi(self, yollar):
        var_olan = [y for _, y in yollar if os.path.exists(y)]
        return not var_olan or messagebox.askyesno(
            _t("Dosyalar zaten var"), _t('Bu klasörde {0} resim aynı adla zaten var (ör. {1}).\n\nÜstlerine yazılsın mı?').format(len(var_olan), os.path.basename(var_olan[0])),
            icon="warning", parent=self.root)

    def resim_olarak_kaydet(self, sec):
        if self.doc is None:
            return
        temel = os.path.splitext(os.path.basename(self.dosya))[0]
        klasor = os.path.dirname(self.dosya)
        if len(sec) == 1:
            ad = _t('{0} - sayfa {1}.jpg').format(temel, sec[0] + 1)
            hedef = filedialog.asksaveasfilename(
                parent=self.root, title=_t("Sayfa resmi — nereye ve hangi adla kaydedilsin?"),
                initialdir=klasor, initialfile=ad, defaultextension=".jpg",
                filetypes=[(_t("JPG resmi"), "*.jpg")])
            if not hedef:
                return
            if not hedef.lower().endswith((".jpg", ".jpeg")):
                hedef += ".jpg"
            yollar = [(sec[0], hedef)]
        else:
            klasor = filedialog.askdirectory(parent=self.root, title=_t('{0} sayfanın resmi hangi klasöre kaydedilsin?').format(len(sec)), initialdir=klasor)
            if not klasor:
                return
            basamak = len(str(len(self.doc)))
            yollar = [(i, os.path.join(klasor, f"{temel} - sayfa {str(i + 1).zfill(basamak)}.jpg"))
                      for i in sec]
            if not self._ustune_yazilsin_mi(yollar):
                return
        self._jpgleri_yaz(yollar)

    def _jpgleri_yaz(self, yollar):
        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        try:
            for i, y in yollar:
                self._jpg_yaz(i, y)
        except PermissionError:
            self.hata("Sayfa resmi kaydederken", ek=f"hedef: {y}", tur="UYARI")
            hata_kutusu(self.root, _t("Kaydedilemedi"), _t('"{0}" yazılamadı.\n\nDosya başka bir programda açık olabilir. Kapatıp tekrar deneyin ya da başka bir ad seçin.').format(os.path.basename(y)))
            return
        except Exception as e:
            self.hata("Sayfa resmi kaydederken", ek=f"hedef: {y}, sayfa {i + 1}")
            hata_kutusu(self.root, _t("Kaydedilemedi"), _t('Resim kaydedilemedi.\n{0}').format(_sade_mesaj(e)))
            return
        finally:
            self.root.configure(cursor="")
        if len(yollar) == 1:
            self._kaydedildi_goster(yollar[0][1])
        else:
            self._kaydedildi_goster(yollar[0][1], _t('✔  {0} sayfa resim olarak kaydedildi: {1}').format(len(yollar), os.path.dirname(yollar[0][1])))

    def sayfaya_git(self, i):
        self._kirp_kapat()
        self._sinir_itme = 0
        if self.doc is None or not 0 <= i < len(self.doc) or self._suruklemede():
            return
        self.aktif, self.secili = i, {i}
        self._secimi_boya()
        self.sayfayi_ciz()
        self._durum_guncelle()
        a, b = self._kucuk_konum[i]
        toplam = float(self.kucuk.cget("scrollregion").split()[3] or 1)
        self.kucuk.yview_moveto(max(0, (a - self.px(20)) / toplam))

    def _pay(self):
        return self.px(16)

    def sayfayi_ciz(self):
        if self._suruklemede():
            # sürüklenen şeyin ekrandaki görüntüsü silinmesin diye bırakınca çizilir
            self._ciz_bekliyor = True
            return
        self._ciz_bekliyor = False
        t = self.tuval
        t.delete("all")
        self._sayfa_resmi = None
        if self.doc is None:
            w, h = max(t.winfo_width(), 400), max(t.winfo_height(), 300)
            t.create_text(w / 2, h / 2 - self.px(40), text="⬇", font=(F, 28), fill=SOLUK)
            t.create_text(w / 2, h / 2 + self.px(10),
                          text=_t("PDF'i buraya sürükleyip bırakın"), font=(F, 12), fill=YAZI)
            b = tk.Button(t, text=_t("ya da PDF seçin…"), font=(F, 9), relief="solid", bd=1, bg=BG,
                          cursor="hand2", command=self.ac_sor)
            t.create_window(w / 2, h / 2 + self.px(50), window=b)
            t.configure(scrollregion=(0, 0, w, h))
            return
        p = self.doc[self.aktif]
        pay = self._pay()
        if self.sigdir:
            gen = max(t.winfo_width() - 2 * pay, 200)
            yuk = max(t.winfo_height() - 2 * pay, 200)
            # dik sayfa: genişliğe sığdır; yatay sayfa: tamamı görünsün
            if p.rect.width > p.rect.height:
                self.zoom = min(gen / p.rect.width, yuk / p.rect.height)
            else:
                self.zoom = gen / p.rect.width
            self.zoom = max(0.2, min(self.zoom, 4 * self.s))
        pix = self._resim_yap(self.aktif, self.zoom)
        self._sayfa_resmi = tk.PhotoImage(data=pix.tobytes("ppm"))
        tw = max(t.winfo_width(), pix.width + 2 * pay)
        x0 = (tw - pix.width) / 2
        self._ofset = (x0, pay)
        t.create_rectangle(x0 + 3, pay + 3, x0 + pix.width + 3, pay + pix.height + 3,
                           fill="#C9CED6", outline="")
        t.create_image(x0, pay, image=self._sayfa_resmi, anchor="nw", tags="sayfa")
        t.configure(scrollregion=(0, 0, tw, pix.height + 2 * pay))
        self._parcalar = sayfa_yazilari(p) if self.mod in PARCA_MODLARI else []
        self._resimleri_guncelle()
        self.zoom_etiket.configure(text=f"%{round(self.zoom * 100 / self.s)}")
        self._arama_vurgula()
        self._secim_ciz()

    def _tuval_boyut(self, e):
        if self._yeniden_ciz_bekleyen:
            self.root.after_cancel(self._yeniden_ciz_bekleyen)
        # Sığdır kapalıyken de yeniden çizilir: yoksa pencere daralınca sayfa eski
        # genişliğe göre ortalanmış kalıp sağa kayıyordu (yakınlaştırma oranı değişmez).
        self._yeniden_ciz_bekleyen = self.root.after(150, self.sayfayi_ciz)

    def yakinlas(self, kat):
        if self.doc is None or self._suruklemede():
            return
        self.sigdir = False
        self.zoom = max(0.2 * self.s, min(self.zoom * kat, 5 * self.s))
        self.sayfayi_ciz()

    def sigdir_ac(self):
        if self._suruklemede():
            return
        self.sigdir = True
        self.sayfayi_ciz()

    def _tekerlek(self, e):
        if self._suruklemede():
            return                       # sürüklerken sayfa kaymasın
        w = self.root.winfo_containing(e.x_root, e.y_root)
        if w is self.kucuk:
            self.kucuk.yview_scroll(-1 * (e.delta // 120), "units")
        elif w is self.tuval:
            if e.state & 0x4:
                self.yakinlas(1.1 if e.delta > 0 else 1 / 1.1)
            else:
                ust, alt = self.tuval.yview()
                asagi = e.delta < 0
                if asagi and alt >= 0.999:
                    self._sayfa_sinirinda(+1)          # sayfanın sonunda
                elif not asagi and ust <= 0.001:
                    self._sayfa_sinirinda(-1)          # sayfanın başında
                else:
                    self._sinir_itme = 0
                    self.tuval.yview_scroll(-1 * (e.delta // 120) * 3, "units")

    def _sayfa_sinirinda(self, yon):
        """Sayfanın sonunda/başında tekerlek: bir tur bekler, sonra sonraki/önceki sayfaya
        geçer. Son (ilk) sayfada hiçbir yere zıplamaz."""
        if self.doc is None:
            return
        hedef = self.aktif + yon
        if not 0 <= hedef < len(self.doc):
            self._sinir_itme = 0
            if len(self.doc) > 1:
                self._bildirim(_t("Son sayfa") if yon > 0 else _t("İlk sayfa"))
            return
        if self._sinir_itme < 1:                       # yanlışlıkla geçmesin: bir tur bekle
            self._sinir_itme += 1
            self._bildirim((_t("↓ Sonraki") if yon > 0 else _t("↑ Önceki")) +
                           _t(" sayfa için bir kez daha kaydırın"))
            return
        self._sinir_itme = 0
        self.sayfaya_git(hedef)
        if self.aktif != hedef:
            return
        self.tuval.yview_moveto(0 if yon > 0 else 1)
        self._bildirim(_t('Sayfa {0} / {1}').format(hedef + 1, len(self.doc)))

    def _bildirim(self, yazi, sure=1300):
        """Sayfanın üstünde kısa süre görünen küçük bilgi yazısı."""
        t = self.tuval
        t.delete("bildirim")
        if self._bildirim_zaman:
            self.root.after_cancel(self._bildirim_zaman)
        t.update_idletasks()
        x = t.canvasx(t.winfo_width() / 2)
        y = t.canvasy(0) + self.px(22)
        oge = t.create_text(x, y, text=yazi, font=(F, 10, "bold"), fill="white", tags="bildirim")
        x0, y0, x1, y1 = t.bbox(oge)
        p = self.px(8)
        arka = t.create_rectangle(x0 - p, y0 - p // 2, x1 + p, y1 + p // 2, fill="#1F2937",
                                  outline="", tags="bildirim")
        t.tag_raise(oge, arka)
        self._bildirim_zaman = self.root.after(sure, lambda: t.delete("bildirim"))

    # ------------------------------------------------------------ koordinat
    def ekrandan_sayfaya(self, cx, cy):
        """Tuvaldeki nokta -> ekranda görünen (döndürülmüş) sayfa koordinatı."""
        x0, y0 = self._ofset
        return pymupdf.Point((cx - x0) / self.zoom, (cy - y0) / self.zoom)

    def sayfadan_ekrana(self, rect_gorunen):
        x0, y0 = self._ofset
        r = rect_gorunen
        return (x0 + r.x0 * self.zoom, y0 + r.y0 * self.zoom,
                x0 + r.x1 * self.zoom, y0 + r.y1 * self.zoom)

    def _tuval_noktasi(self, e):
        return self.tuval.canvasx(e.x), self.tuval.canvasy(e.y)

    # ------------------------------------------------------------ modlar
    def mod_sec(self, mod):
        self._kirp_kapat()
        if mod == "kase" and self.doc is not None and not self.kase_resmi:
            if not self.kase_resmi_sec():
                return
        self.mod = mod
        for m, b in self.mod_dugmeleri.items():
            secili = m == mod
            b.configure(bg=VURGU if secili else GRI_BG, fg="white" if secili else YAZI,
                        activebackground="#1D4ED8" if secili else "#DDE3EA",
                        activeforeground="white" if secili else YAZI)
        ozel = mod in OZEL_MODLAR
        self._ozel_yazi_guncelle()
        self.ozel_dugme.configure(
            bg=VURGU if ozel else GRI_BG, fg="white" if ozel else YAZI,
            activebackground="#1D4ED8" if ozel else "#DDE3EA",
            activeforeground="white" if ozel else YAZI)
        self.tuval.configure(cursor=IMLECLER[mod])
        self._mod_ipucu()
        if self.doc is not None:
            p = self.doc[self.aktif]
            self._parcalar = sayfa_yazilari(p) if mod in PARCA_MODLARI else []
            self._resimleri_guncelle()
        self.tuval.delete("vurgu")

    def kase_resmi_sec(self):
        yol = filedialog.askopenfilename(
            parent=self.root, title=_t("Kaşe veya imza resmini seçin"),
            filetypes=[(_t("Resim"), _t("*.png *.jpg *.jpeg *.bmp *.gif *.tif *.tiff")),
                       (_t("Tüm dosyalar"), "*.*")],
            initialdir=os.path.dirname(self.kase_resmi) if self.kase_resmi else None)
        if not yol:
            return False
        try:
            pymupdf.Pixmap(yol)
        except Exception:
            self.hata("Kaşe resmi seçilirken", ek=f"resim: {os.path.basename(yol)}", tur="UYARI",
                      bos_belge=True)
            hata_kutusu(self.root, _t("Resim açılamadı"), _t("Bu dosya resim olarak açılamadı. PNG ya "
                        "da JPG seçin."))
            return False
        self.kase_resmi = yol
        ayar_yaz("kase_resmi", yol)
        if self.mod == "kase":
            self._mod_ipucu()
        return True

    # ------------------------------------------------------------ imza çiz
    def kase_menu(self):
        """Kaşe / İmza düğmesi: imza çiz, dosyadan seç, kayıtlı imza, son kaşe."""
        if self.doc is None:
            self.mod_sec("kase")
            return
        b = self.mod_dugmeleri["kase"]
        m = tk.Menu(self.root, tearoff=0, font=(F, 9))
        m.add_command(label=_t("✍  İmza çiz…"), command=self.imza_ciz)
        m.add_command(label=_t("📂  Kaşe / imza resmi seç…"), command=self._kase_dosyadan)
        kayitli = os.path.exists(IMZA_DOSYASI)
        son = ayar_oku("kase_resmi")
        if kayitli or (son and os.path.exists(son)):
            m.add_separator()
        if kayitli:
            m.add_command(label=_t("⭐  Kayıtlı imzam"), command=lambda: self._kase_kullan(IMZA_DOSYASI))
        if son and os.path.exists(son):
            m.add_command(label=_t('◉  Son kaşe: {0}').format(os.path.basename(son)),
                          command=lambda: self._kase_kullan(son))
        if kayitli:
            m.add_separator()
            m.add_command(label=_t("🗑  Kayıtlı imzayı sil"), command=self.kayitli_imza_sil)
        try:
            m.tk_popup(b.winfo_rootx(), b.winfo_rooty() + b.winfo_height())
        finally:
            m.grab_release()

    def _imza_mi(self):
        return self.kase_resmi in (IMZA_DOSYASI, IMZA_GECICI)

    def _kase_adi(self):
        if self.kase_resmi == IMZA_DOSYASI:
            return _t("kayıtlı imza")
        if self.kase_resmi == IMZA_GECICI:
            return _t("çizilen imza")
        return os.path.basename(self.kase_resmi or "?")

    def _kase_kullan(self, yol):
        """Hazır bir resimle (kayıtlı imza, son kaşe, çizilen imza) Kaşe / İmza aracına geç."""
        self.kase_resmi = yol
        if self.mod == "kase":
            self._mod_ipucu()
        else:
            self.mod_sec("kase")

    def _kase_dosyadan(self):
        eski_mod = self.mod
        if self.kase_resmi_sec() and eski_mod != "kase":
            self.mod_sec("kase")

    def imza_ciz(self):
        veri = ImzaPenceresi(self.root, self.s).bekle()
        if not veri:
            return
        os.makedirs(KULLANICI_KLASORU, exist_ok=True)
        yol = IMZA_DOSYASI
        if os.path.exists(IMZA_DOSYASI) and not messagebox.askyesno(
                _t("Kayıtlı imza"), _t("Kayıtlı imzanız bu yeni imzayla değiştirilsin mi?\n\n"
                "Hayır derseniz yeni imza sadece bu sefer kullanılır."), parent=self.root):
            yol = IMZA_GECICI
        try:
            with open(yol, "wb") as f:
                f.write(veri)
        except Exception as e:
            self.hata("İmza kaydedilirken", tur="UYARI")
            hata_kutusu(self.root, _t("İmza kaydedilemedi"), _sade_mesaj(e))
            return
        self._kase_kullan(yol)

    def kayitli_imza_sil(self):
        if not messagebox.askyesno(_t("Kayıtlı imza"), _t("Kayıtlı imzanız bu bilgisayardan silinsin "
                                   "mi?\n(Sayfalara eklediğiniz imzalar etkilenmez.)"),
                                   parent=self.root):
            return
        try:
            os.remove(IMZA_DOSYASI)
        except OSError:
            pass
        if self.kase_resmi == IMZA_DOSYASI:
            self.kase_resmi = None
            if self.mod == "kase":
                self.mod_sec("gez")

    def _vazgec(self):
        if self._kirpma is not None:
            self.kirp_vazgec()
            return
        self._surukle = None
        self._tasima = None
        self._silgi = None
        self._not_tut = None
        self.tuval.delete("nottasi")
        if self._kalem:
            self._kalem = None
            self.tuval.delete("kalemcizgi")
        if self._yazi_tut:
            self._yazi_tut = None
            self.tuval.delete("yazitasi")
        if self._ciz_bekliyor and self.doc is not None:
            self.tuval.delete("tasinan")
            self.sayfayi_ciz()
        self.tuval.delete("vurgu")
        self.tuval.delete("kutu")
        if self.secili_nesne is not None:
            self.secili_nesne = None
            self.sayfayi_ciz()
            self._mod_ipucu()
        elif self.mod != "gez":
            self.mod_sec("gez")

    # ------------------------------------------------------------ eklenen parçalar
    def _nesne(self, kimlik):
        for n in self.nesneler:
            if n["id"] == kimlik:
                return n
        return None

    # ---- ekrandaki geometri (parçanın dönme açısı dahil)
    def _ekrana(self, nokta):
        """Görünen sayfa noktası -> tuval noktası."""
        x0, y0 = self._ofset
        return x0 + nokta.x * self.zoom, y0 + nokta.y * self.zoom

    def _kose_ekran(self, n):
        """Parçanın (dönmüş) 4 köşesi, tuvalde: sol üst, sağ üst, sağ alt, sol alt."""
        return [self._ekrana(k) for k in nesne_koseleri(self.doc[n["sayfa"]], n)]

    def _nesne_ekran(self, n):
        """Parçanın tuvaldeki dış kutusu (x0, y0, x1, y1)."""
        noktalar = self._kose_ekran(n)
        xs = [p[0] for p in noktalar]
        ys = [p[1] for p in noktalar]
        return min(xs), min(ys), max(xs), max(ys)

    def _icinde(self, n, cx, cy, pay=3):
        """Tuvaldeki nokta parçanın (dönmüş) kutusunun içinde mi?"""
        p = self.doc[n["sayfa"]]
        g = nesne_kutusu(n) * p.rotation_matrix
        m = pymupdf.Point((g.x0 + g.x1) / 2, (g.y0 + g.y1) / 2)
        q = _dondur(self.ekrandan_sayfaya(cx, cy), m, -n.get("donme", 0))
        e = pay / self.zoom
        return g.x0 - e <= q.x <= g.x1 + e and g.y0 - e <= q.y <= g.y1 + e

    def _tutamac(self, n):
        """Büyütme tutamacı: sağ alt köşe."""
        return self._kose_ekran(n)[2]

    def _cevirme_tutamaci(self, n):
        """Çevirme tutamacı: üst kenarın ortasından biraz yukarıda (parçayla birlikte döner).
        (tutamaç noktası, üst kenarın ortası) döndürür."""
        k = nesne_koseleri(self.doc[n["sayfa"]], n)
        orta = pymupdf.Point((k[0].x + k[1].x) / 2, (k[0].y + k[1].y) / 2)
        yukari = _dondur(pymupdf.Point(0, -1), pymupdf.Point(0, 0), n.get("donme", 0))
        uzak = self.px(32) / self.zoom
        return (self._ekrana(orta + yukari * uzak), self._ekrana(orta))

    def _nesne_bul(self, cx, cy):
        """Tuvaldeki noktada duran parça ve tutulan yer: 'tasi', 'boyut' (köşe)
        ya da 'cevir' (üstteki yuvarlak)."""
        if self.doc is None:
            return None, None
        sayfadakiler = [n for n in self.nesneler if n["sayfa"] == self.aktif]
        sec = self._nesne(self.secili_nesne)
        if sec is not None and sec["sayfa"] == self.aktif:
            hx, hy = self._cevirme_tutamaci(sec)[0]
            if abs(cx - hx) <= self.px(12) and abs(cy - hy) <= self.px(12):
                return sec, "cevir"
            hx, hy = self._tutamac(sec)
            if abs(cx - hx) <= self.px(8) and abs(cy - hy) <= self.px(8):
                return sec, "boyut"
        for n in reversed(sayfadakiler):           # en son eklenen en üstte
            # filigran sayfanın ortasını kaplar: sadece "Seç / Gez"de tutulur, diğer
            # araçlarda tıklama altındaki yazıya/yere gider (v4.5)
            if n.get("filigran") and self.mod != "gez":
                continue
            if self._icinde(n, cx, cy):
                return n, "tasi"
        return None, None

    def _cokgen(self, noktalar, **secenek):
        duz = [v for p in noktalar for v in p]
        return self.tuval.create_polygon(*duz, fill="", **secenek)

    def _secim_ciz(self):
        t = self.tuval
        t.delete("secim")
        if self._kirpma is not None:
            self._kirp_ciz()
            return
        n = self._nesne(self.secili_nesne)
        if n is None or n["sayfa"] != self.aktif:
            return
        self._cokgen(self._kose_ekran(n), outline=VURGU, width=2, dash=(5, 3), tags="secim")
        (hx, hy), (ox, oy) = self._cevirme_tutamaci(n)
        t.create_line(ox, oy, hx, hy, fill=VURGU, width=1, tags="secim")
        h = self.px(10)
        t.create_oval(hx - h, hy - h, hx + h, hy + h, fill="white", outline=VURGU, width=2,
                      tags="secim")
        t.create_text(hx, hy, text="↻", font=(F, 11, "bold"), fill=VURGU, tags="secim")
        hx, hy = self._tutamac(n)                 # köşeden büyütme (kaşe, yazı, ✔ ✘, tarih)
        h = self.px(5)
        t.create_rectangle(hx - h, hy - h, hx + h, hy + h, fill=VURGU, outline="white",
                           tags="secim")

    def _nesne_ipucu(self, n):
        if n["tur"] == "yazi":
            ad = n["metin"].replace("\n", " ")
            ad = _t('yazı “{0}”').format(ad if len(ad) <= 30 else ad[:28] + '…')
            ek = _t("mavi kareden çekip büyütün/küçültün · çift tıklayıp düzeltin")
        else:
            ad = _t('kaşe / imza ({0})').format(n.get('ad', 'resim'))
            ek = _t("mavi kareden çekip büyütün")
        self.ipucu_yaz(_t('Seçili: {0}  —  tutup taşıyın · {1} · üstteki ↻ yuvarlaktan tutup çevirin · Delete ile silin').format(ad, ek), dugmeler=(
                           *(((_t("✂ Kırp"), self.kirp_baslat), (_t("Otomatik kırp"), self.kenarlari_kirp),
                              (_t("Zemini geri getir") if n.get("saydam") else _t("Zemini sil"),
                               self.zemin_degistir))
                             if n["tur"] == "resim" else ()),
                           (_t("↺ Sola 90°"), lambda: self.nesne_cevir(-90)),
                           (_t("↻ Sağa 90°"), lambda: self.nesne_cevir(90)),
                           *(((_t("Düzelt"), lambda: self.nesne_duzelt(n["id"])),)
                             if n["tur"] == "yazi" else ()),
                           (_t("Sil"), self.nesne_sil)))

    def zemin_degistir(self):
        """Seçili kaşenin beyaz/kâğıt zeminini saydam yapar ya da geri getirir. Seçim
        hatırlanır: sonra basılan kaşeler de aynı şekilde konur."""
        n = self._nesne(self.secili_nesne)
        if n is None or n["tur"] != "resim" or self._suruklemede():
            return
        self._kirp_kapat()
        self.kayit_noktasi()
        n["saydam"] = not n.get("saydam", False)
        ayar_yaz("kase_saydam", n["saydam"])
        self._degisti(sadece_sayfa=True)
        self._nesne_ipucu(n)

    # ------------------------------------------------------------ kırpma
    def _kirp_durumu(self, n):
        """Kırpma için hesaplar: resmin tamamının ekrandaki (dönmemiş) kutusu D, dönme açısı,
        ekrandaki kırpma oranları kv, resmin ekranda dönüklüğü r."""
        p = self.doc[n["sayfa"]]
        g = nesne_kutusu(n) * p.rotation_matrix
        aci = n.get("donme", 0)
        r = resim_donuklugu(p, n)
        kv = kirp_gorunene(_kirp_coz(n.get("kirp")), r)
        w = g.width / max(kv[2] - kv[0], 1e-6)
        h = g.height / max(kv[3] - kv[1], 1e-6)
        f = pymupdf.Rect(g.x0 - kv[0] * w, g.y0 - kv[1] * h, g.x0 - kv[0] * w + w,
                         g.y0 - kv[1] * h + h)
        mg = pymupdf.Point((g.x0 + g.x1) / 2, (g.y0 + g.y1) / 2)
        d = don_yerlestir(f, mg, aci)
        return {"id": n["id"], "D": d, "aci": aci, "kv": list(kv), "r": r}

    def _kirp_uygula_durum(self, n, st):
        """Hesaplanan kırpmayı parçaya işler (kayıt noktası çağıran tarafından)."""
        p = self.doc[n["sayfa"]]
        d, kv = st["D"], st["kv"]
        w, h = d.width, d.height
        alt = pymupdf.Rect(d.x0 + kv[0] * w, d.y0 + kv[1] * h, d.x0 + kv[2] * w, d.y0 + kv[3] * h)
        md = pymupdf.Point((d.x0 + d.x1) / 2, (d.y0 + d.y1) / 2)
        yeni = don_yerlestir(alt, md, st["aci"]) * p.derotation_matrix
        yeni.normalize()
        n["rect"] = tuple(yeni)
        k = kirp_resme(tuple(kv), st["r"])
        n["kirp"] = None if all(abs(a - b) < 1e-6 for a, b in zip(k, TAM)) else tuple(k)
        sayfada_tut(p, n)

    def _kirp_gorunumu_guncelle(self):
        """Kırparken: resmin tamamı gösterilir, kırpılacak kısımlar soluk."""
        st = self._kirpma
        n = self._nesne(st["id"])
        p = self.doc[n["sayfa"]]
        gecici = dict(n)
        r = st["D"] * p.derotation_matrix
        r.normalize()
        gecici["rect"] = tuple(r)
        gecici["kirp"] = None
        gecici["veri"] = solgun_resim(n["veri"], kirp_resme(tuple(st["kv"]), st["r"]))
        self._kirp_gorunum = (st["id"], gecici)

    def kirp_baslat(self):
        n = self._nesne(self.secili_nesne)
        if n is None or n["tur"] != "resim" or self._suruklemede():
            return
        if n["sayfa"] != self.aktif:
            self.sayfaya_git(n["sayfa"])
        self._kirpma = self._kirp_durumu(n)
        self._kirp_suruk = None
        self._kirp_gorunumu_guncelle()
        self.sayfayi_ciz()
        self.ipucu_yaz(_t("Kırpma: kenarlardan ya da köşelerden tutup içeri çekin · çerçevenin içinden "
                       "tutup kaydırın · Enter: uygula · Esc: vazgeç"), dugmeler=(
                           (_t("Otomatik kırp"), self._kirp_otomatik_cerceve),
                           (_t("Tamam"), self.kirp_uygula), (_t("Vazgeç"), self.kirp_vazgec)))

    def kirp_uygula(self):
        st = self._kirpma
        if st is None:
            return
        n = self._nesne(st["id"])
        self._kirpma, self._kirp_suruk, self._kirp_gorunum = None, None, None
        if n is None:
            self.sayfayi_ciz()
            return
        eski = kirp_gorunene(_kirp_coz(n.get("kirp")), st["r"])
        if all(abs(a - b) < 1e-4 for a, b in zip(eski, st["kv"])):
            self.sayfayi_ciz()
            self._nesne_ipucu(n)
            return
        self.kayit_noktasi()
        self._kirp_uygula_durum(n, st)
        self._degisti(sadece_sayfa=True)
        self.ipucu_yaz(_t("✔  Kırpıldı. Geri almak için Geri Al'a basın ya da yeniden Kırp'a basıp "
                       "kenarları dışarı çekin."), "tamam", dugmeler=(
                           (_t("✂ Kırp"), self.kirp_baslat), (_t("Geri Al"), self.geri_al)))

    def kirp_vazgec(self):
        if self._kirpma is None:
            return
        n = self._nesne(self._kirpma["id"])
        self._kirpma, self._kirp_suruk, self._kirp_gorunum = None, None, None
        self.sayfayi_ciz()
        if n is not None:
            self._nesne_ipucu(n)

    def _kirp_kapat(self):
        """Başka bir işlem başlarken açık kırpma varsa vazgeçer."""
        if self._kirpma is not None:
            self._kirpma, self._kirp_suruk, self._kirp_gorunum = None, None, None

    def _kirp_otomatik_cerceve(self):
        """Kırpma açıkken: çerçeveyi boş kenarları atacak şekilde ayarlar (henüz uygulamaz)."""
        st = self._kirpma
        n = self._nesne(st["id"]) if st else None
        if n is None:
            return
        k = bos_kenarsiz_kirp(n["veri"], kirp_resme(tuple(st["kv"]), st["r"]))
        if k is None:
            self.ipucu_yaz(_t("Resimde mürekkep bulunamadı; kenarlar kırpılmadı."), "uyari",
                           dugmeler=((_t("Tamam"), self.kirp_uygula), (_t("Vazgeç"), self.kirp_vazgec)))
            return
        st["kv"] = list(kirp_gorunene(k, st["r"]))
        self._kirp_gorunumu_guncelle()
        self.sayfayi_ciz()

    def kenarlari_kirp(self):
        """Seçili kaşenin etrafındaki boş beyaz kenarları tek tıkla kırpar."""
        n = self._nesne(self.secili_nesne)
        if n is None or n["tur"] != "resim" or self._suruklemede():
            return
        self._kirp_kapat()
        k = bos_kenarsiz_kirp(n["veri"], n.get("kirp"))
        eski = _kirp_coz(n.get("kirp"))
        if k is None or all(abs(a - b) < 0.003 for a, b in zip(k, eski)):
            self.ipucu_yaz(_t("Kesilecek boş kenar bulunamadı."), "uyari",
                           dugmeler=((_t("✂ Kırp"), self.kirp_baslat),))
            return
        st = self._kirp_durumu(n)
        st["kv"] = list(kirp_gorunene(k, st["r"]))
        self.kayit_noktasi()
        self._kirp_uygula_durum(n, st)
        self._degisti(sadece_sayfa=True)
        self.ipucu_yaz(_t("✔  Boş kenarlar kırpıldı. Beğenmezseniz Geri Al'a basın."), "tamam",
                       dugmeler=((_t("✂ Kırp"), self.kirp_baslat), (_t("Geri Al"), self.geri_al)))

    def _kirp_yerel(self, cx, cy):
        """Tuval noktası -> kırpma kutusunun (D) kendi oranları (fx, fy)."""
        st = self._kirpma
        d = st["D"]
        md = pymupdf.Point((d.x0 + d.x1) / 2, (d.y0 + d.y1) / 2)
        q = _dondur(self.ekrandan_sayfaya(cx, cy), md, -st["aci"])
        return (q.x - d.x0) / d.width, (q.y - d.y0) / d.height

    def _kirp_noktalari(self):
        """Kırpma çerçevesinin tutamaçları: ad -> tuval noktası."""
        st = self._kirpma
        d, (l, t, r, b) = st["D"], st["kv"]
        md = pymupdf.Point((d.x0 + d.x1) / 2, (d.y0 + d.y1) / 2)

        def nk(fx, fy):
            return self._ekrana(_dondur(pymupdf.Point(d.x0 + fx * d.width, d.y0 + fy * d.height),
                                        md, st["aci"]))
        orta_x, orta_y = (l + r) / 2, (t + b) / 2
        return {"sol_ust": nk(l, t), "sag_ust": nk(r, t), "sag_alt": nk(r, b), "sol_alt": nk(l, b),
                "ust": nk(orta_x, t), "alt": nk(orta_x, b), "sol": nk(l, orta_y), "sag": nk(r, orta_y)}

    def _kirp_bul(self, cx, cy):
        """Kırparken farenin altındaki tutamaç ('sol', 'sag_ust'...) ya da 'kaydir'."""
        for ad, (hx, hy) in self._kirp_noktalari().items():
            if abs(cx - hx) <= self.px(9) and abs(cy - hy) <= self.px(9):
                return ad
        fx, fy = self._kirp_yerel(cx, cy)
        l, t, r, b = self._kirpma["kv"]
        if l <= fx <= r and t <= fy <= b:
            return "kaydir"
        return None

    def _kirp_ciz(self):
        """Kırpma çerçevesini ve tutamaçlarını çizer."""
        st = self._kirpma
        n = self._nesne(st["id"])
        if n is None or n["sayfa"] != self.aktif:
            return
        t = self.tuval
        d = st["D"]
        md = pymupdf.Point((d.x0 + d.x1) / 2, (d.y0 + d.y1) / 2)
        dis = [self._ekrana(_dondur(q, md, st["aci"])) for q in (d.tl, d.tr, d.br, d.bl)]
        self._cokgen(dis, outline="#9CA3AF", width=1, dash=(2, 3), tags="secim")
        k = self._kirp_noktalari()
        self._cokgen([k["sol_ust"], k["sag_ust"], k["sag_alt"], k["sol_alt"]], outline="#F59E0B",
                     width=2, tags="secim")
        h = self.px(5)
        for ad, (hx, hy) in k.items():
            t.create_rectangle(hx - h, hy - h, hx + h, hy + h, fill="#F59E0B", outline="white",
                               tags="secim")

    def _kirp_suruk_basla(self, cx, cy):
        tutma = self._kirp_bul(cx, cy)
        if tutma is None:
            return
        self._kirp_suruk = {"tutma": tutma, "bas": self._kirp_yerel(cx, cy),
                            "kv0": list(self._kirpma["kv"])}

    def _kirp_suruk_hareket(self, cx, cy):
        st, s = self._kirpma, self._kirp_suruk
        fx, fy = self._kirp_yerel(cx, cy)
        l, t, r, b = s["kv0"]
        en_az = 0.04
        tut = s["tutma"]
        if tut == "kaydir":
            dx = min(max(fx - s["bas"][0], -l), 1 - r)
            dy = min(max(fy - s["bas"][1], -t), 1 - b)
            st["kv"] = [l + dx, t + dy, r + dx, b + dy]
        else:
            if "sol" in tut:
                l = min(max(fx, 0.0), r - en_az)
            if "sag" in tut:
                r = max(min(fx, 1.0), l + en_az)
            if "ust" in tut:
                t = min(max(fy, 0.0), b - en_az)
            if "alt" in tut:
                b = max(min(fy, 1.0), t + en_az)
            st["kv"] = [l, t, r, b]
        self.tuval.delete("secim")
        self._kirp_ciz()

    def _kirp_suruk_bitir(self):
        self._kirp_suruk = None
        if self._kirpma is not None:
            self._kirp_gorunumu_guncelle()
            self.sayfayi_ciz()

    def _nesne_ekle(self, n, sayfa=None, sec=True):
        """Yeni parçayı (verilmezse açık) sayfaya ekler ve seçer (kayıt noktası çağıran
        tarafından)."""
        self._nesne_no += 1
        n["id"] = self._nesne_no
        n["sayfa"] = self.aktif if sayfa is None else sayfa
        self.nesneler.append(n)
        if sec:
            self.secili_nesne = n["id"]

    def nesne_sil(self):
        n = self._nesne(self.secili_nesne)
        if n is None or self._suruklemede():
            return
        self.kayit_noktasi()
        self.nesneler = [x for x in self.nesneler if x["id"] != n["id"]]
        self.secili_nesne = None
        self._degisti(sadece_sayfa=True)
        self.ipucu_yaz(_t("✔  Silindi. Yanlışlıkla sildiyseniz Geri Al'a basın."), "tamam")

    def nesne_cevir(self, derece):
        """Seçili parçayı derece kadar (saat yönünde +) çevirir."""
        n = self._nesne(self.secili_nesne)
        if n is None or self.doc is None or self._suruklemede():
            return
        self.kayit_noktasi()
        n["donme"] = (n.get("donme", 0) + derece) % 360
        sayfada_tut(self.doc[n["sayfa"]], n)
        self._degisti(sadece_sayfa=True)
        self._nesne_ipucu(n)

    def nesne_duzelt(self, kimlik):
        n = self._nesne(kimlik)
        if n is None or n["tur"] != "yazi":
            return
        self.secili_nesne = n["id"]
        self._secim_ciz()
        sonuc = YaziPenceresi(
            self.root, _t("Yazıyı Düzelt"), metin=n["metin"], boyut=round(n["boyut"] * 2) / 2,
            renk=n["renk"], kalin=n.get("kalin", False), saga=n["saga"],
            cok_satir="\n" in n["metin"] or n.get("cok_satir", False),
            hizala_goster=True,
            not_yazisi=_t("Yazıyı tamamen silerseniz bu parça kaldırılır.")).bekle()
        if sonuc is None:
            return
        self.kayit_noktasi()
        if not sonuc["metin"].strip():
            self.nesneler = [x for x in self.nesneler if x["id"] != n["id"]]
            self.secili_nesne = None
        else:
            if n.get("isaret"):                  # ✔ ✘ sembol yazı tipinde kalır
                font = n["font"]
            else:
                font = yazi_tipi_sec(n.get("kaynak_font", ""), sonuc["kalin"],
                                     n.get("italik", False))
            yazi_metnini_degistir(n, sonuc["metin"], sonuc["boyut"], sonuc["renk"], font)
            n["kalin"] = sonuc["kalin"]
            n["saga"] = sonuc["saga"]
        self._degisti(sadece_sayfa=True)
        sec = self._nesne(self.secili_nesne)
        if sec:
            self._nesne_ipucu(sec)

    def _ok_tusu(self, dx, dy, buyuk):
        """Seçili parçayı ok tuşlarıyla 1 nokta (Shift ile 10) kaydırır."""
        n = self._nesne(self.secili_nesne)
        if n is None or self.doc is None or self._suruklemede():
            return
        import time
        adim = 10 if buyuk else 1
        # art arda basışlar tek "geri al" adımı sayılır
        if not (self._son_itme and self._son_itme[0] == n["id"]
                and time.time() - self._son_itme[1] < 1.5):
            self.kayit_noktasi()
        self._son_itme = (n["id"], time.time())
        p = self.doc[n["sayfa"]]
        v = pymupdf.Point(dx * adim, dy * adim) * p.derotation_matrix - \
            pymupdf.Point(0, 0) * p.derotation_matrix
        nesne_kaydir(n, v.x, v.y)
        sayfada_tut(p, n)
        self._degisti(sadece_sayfa=True)
        return "break"

    def _tasima_hazirla(self, t):
        """Sürükleme başlarken: sayfayı parçasız çizer, parçayı ayrı (saydam) bir resim yapar."""
        n = t["n"]
        i = self.aktif
        self.tuval.delete("secim")
        self.tuval.delete("tasinan")
        t["son"] = (0, 0)
        p = self.doc[n["sayfa"]]
        t["g0"] = nesne_kutusu(n) * p.rotation_matrix
        t["kose0"] = nesne_koseleri(p, n)
        t["kutu0"] = self._nesne_ekran(n)
        if t["tutma"] == "cevir":
            return                                # parça yerinde kalır, çerçeve döner
        gecici, sp = self._gorunum_sayfasi(i, haric=n["id"])
        pix = sp.get_pixmap(matrix=pymupdf.Matrix(self.zoom, self.zoom), alpha=False)
        self._sayfa_resmi = tk.PhotoImage(data=pix.tobytes("ppm"))
        self.tuval.itemconfigure("sayfa", image=self._sayfa_resmi)
        x0, y0, x1, y1 = t["kutu0"]
        if t["tutma"] == "tasi":
            bos = pymupdf.open()
            bos.insert_pdf(self.doc, from_page=i, to_page=i)
            bp = bos[0]
            for xref in bp.get_contents():
                bos.update_stream(xref, b"")
            nesne_ciz(bp, n)
            ox, oy = self._ofset
            klip = pymupdf.Rect((x0 - ox) / self.zoom - 2, (y0 - oy) / self.zoom - 2,
                                (x1 - ox) / self.zoom + 2, (y1 - oy) / self.zoom + 2) & bp.rect
            pix2 = bp.get_pixmap(matrix=pymupdf.Matrix(self.zoom, self.zoom), alpha=True,
                                 clip=klip, annots=False)
            t["resim"] = tk.PhotoImage(data=pix2.tobytes("png"))
            konum = (ox + klip.x0 * self.zoom, oy + klip.y0 * self.zoom)
            self.tuval.create_image(*konum, image=t["resim"], anchor="nw", tags="tasinan")
            self._cokgen(self._kose_ekran(n), outline=VURGU, width=2, dash=(5, 3),
                         tags="tasinan")
            bos.close()
        if gecici:
            gecici.close()

    def _yeni_boyut(self, t, cx, cy):
        """Köşeden çekerken kaşenin yeni (dönmemiş, görünen sayfadaki) kutusu.
        Sol üst köşe yerinde kalır, oran korunur; dönmüş kaşede de çalışır."""
        g0, k0 = t["g0"], t["kose0"]
        aci = t["n"].get("donme", 0)
        a = k0[0]
        m = self.ekrandan_sayfaya(cx, cy)
        yerel = _dondur(m, a, -aci) - a
        w = max(yerel.x, self.px(14) / self.zoom)
        h = w * g0.height / max(g0.width, 0.01)
        merkez = a + (_dondur(pymupdf.Point(w / 2, h / 2), pymupdf.Point(0, 0), aci))
        return pymupdf.Rect(merkez.x - w / 2, merkez.y - h / 2, merkez.x + w / 2, merkez.y + h / 2)

    def _yazi_yeni_boyut(self, t, g):
        """Köşeden çekilen yazının yeni harf büyüklüğü (punto, yarımşar; 4–300 arası)."""
        k = g.width / max(t["g0"].width, 0.01)
        return min(300.0, max(4.0, round(t["n"]["boyut"] * k * 2) / 2))

    def _yeni_aci(self, t, cx, cy, shift):
        """Çevirme tutamacı sürüklenirken yeni açı (0/90/180/270'e yakınsa oraya oturur,
        Shift basılıysa 15'er derece)."""
        g0 = t["g0"]
        m = pymupdf.Point((g0.x0 + g0.x1) / 2, (g0.y0 + g0.y1) / 2)
        bas = self.ekrandan_sayfaya(*t["bas"])
        simdi = self.ekrandan_sayfaya(cx, cy)
        fark = math.degrees(math.atan2(simdi.y - m.y, simdi.x - m.x)
                            - math.atan2(bas.y - m.y, bas.x - m.x))
        aci = (t["n"].get("donme", 0) + fark) % 360
        if shift:
            aci = round(aci / 15) * 15 % 360
        else:
            for k in (0, 90, 180, 270, 360):
                if abs(aci - k) <= 5:
                    aci = k % 360
                    break
        return aci

    def _koseler_ekran(self, g, aci):
        m = pymupdf.Point((g.x0 + g.x1) / 2, (g.y0 + g.y1) / 2)
        return [self._ekrana(_dondur(q, m, aci)) for q in (g.tl, g.tr, g.br, g.bl)]

    def _uzerinde(self, e):
        """Farenin altındaki parçayı/yazıyı belli eder."""
        if self.doc is None or self._surukle or self._tasima or self._yazi_tut or self._not_tut:
            return
        cx, cy = self._tuval_noktasi(e)
        if self._kirpma is not None:
            tut = self._kirp_bul(cx, cy)
            imlec = {"sol": "sb_h_double_arrow", "sag": "sb_h_double_arrow",
                     "ust": "sb_v_double_arrow", "alt": "sb_v_double_arrow",
                     "kaydir": "fleur", None: ""}.get(tut, "sizing")
            if str(self.tuval.cget("cursor")) != imlec:
                self.tuval.configure(cursor=imlec)
            return
        self._not_ipucu(cx, cy)
        if self.mod in CIZIM_MODLARI:
            if str(self.tuval.cget("cursor")) != IMLECLER[self.mod]:
                self.tuval.configure(cursor=IMLECLER[self.mod])
            self.tuval.delete("vurgu")
            if self.mod == "silgi":                   # silinecek çizgi kırmızı çerçeveyle
                p = self.doc[self.aktif]
                for x in self._silgi_altindaki(cx, cy):
                    a = p.load_annot(x)
                    if a is not None:
                        r = (a.rect * p.rotation_matrix) + (-2, -2, 2, 2)
                        self.tuval.create_rectangle(*self.sayfadan_ekrana(r), outline="#DC2626",
                                                    width=2, dash=(4, 3), tags="vurgu")
            return
        n, tutma = self._nesne_bul(cx, cy)
        if n is None and self._imlecteki_not(cx, cy) is not None:
            tutma = "tasi"                         # yapışkan not: tutup taşınabilir
        imlec = {"tasi": "fleur", "boyut": "size_nw_se", "cevir": "exchange"}.get(
            tutma, IMLECLER[self.mod])
        if str(self.tuval.cget("cursor")) != imlec:
            self.tuval.configure(cursor=imlec)
        self.tuval.delete("vurgu")
        if n is not None:
            if n["id"] != self.secili_nesne:
                self._cokgen(self._kose_ekran(n), outline="#93C5FD", width=1, dash=(3, 3),
                             tags="vurgu")
            return
        if self.mod not in PARCA_MODLARI:
            return
        p = self.doc[self.aktif]
        nokta = self.ekrandan_sayfaya(cx, cy) * p.derotation_matrix
        hedef = noktadaki_yazi(self._parcalar, nokta)
        if hedef is None and self.mod == "tasi":
            hedef = noktadaki_resim(self._resimler, nokta)
        if self.mod == "tasi":
            imlec = "fleur" if hedef else ""
            if str(self.tuval.cget("cursor")) != imlec:
                self.tuval.configure(cursor=imlec)
        if hedef:
            r = hedef["rect"] * p.rotation_matrix
            self.tuval.create_rectangle(*self.sayfadan_ekrana(r),
                                        outline="#DC2626" if self.mod == "sil" else VURGU,
                                        width=2, tags="vurgu")

    def _bas(self, e):
        if self.doc is None:
            return
        self.tuval.focus_set()          # Delete ve ok tuşları bu pencereye gelsin
        cx, cy = self._tuval_noktasi(e)
        if self._kirpma is not None:    # kırpma açıkken fare sadece çerçeveyi tutar
            self._kirp_suruk_basla(cx, cy)
            return
        if self.mod in CIZIM_MODLARI:
            self._cizim_basla(cx, cy)
            return
        n, tutma = self._nesne_bul(cx, cy)
        if n is not None:
            self.secili_nesne = n["id"]
            self.tuval.delete("vurgu")
            self._secim_ciz()
            self._nesne_ipucu(n)
            self._tasima = {"n": n, "tutma": tutma, "bas": (cx, cy), "oldu": False}
            return
        if self.secili_nesne is not None:
            self.secili_nesne = None
            self.tuval.delete("secim")
            self._mod_ipucu()
        xref = self._imlecteki_not(cx, cy)
        if xref is not None:
            self._not_tut = {"xref": xref, "bas": (cx, cy), "oldu": False}
            return
        if self.mod == "gez":
            return
        if self.mod in ("degistir", "tasi"):
            p = self.doc[self.aktif]
            nokta = self.ekrandan_sayfaya(cx, cy) * p.derotation_matrix
            parca = noktadaki_yazi(self._parcalar, nokta)
            if parca:
                self._yazi_tut = {"parca": parca, "bas": (cx, cy), "oldu": False}
                return
            if self.mod == "tasi":
                resim = noktadaki_resim(self._resimler, nokta)
                if resim:
                    self._yazi_tut = {"pdfresim": resim, "bas": (cx, cy), "oldu": False}
                return                       # Taşı'da kutu çizilmez
        self._surukle = (cx, cy)

    def _yazi_tasima_hazirla(self, t):
        """Var olan yazı sürüklenmeye başlarken: yerinde kâğıt rengi, yazının
        görüntüsü farenin altında."""
        p = self.doc[self.aktif]
        parca = t.get("parca") or t["pdfresim"]
        g = parca["rect"] * p.rotation_matrix
        x0, y0, x1, y1 = self.sayfadan_ekrana(g)
        t["kutu0"] = (x0, y0, x1, y1)
        klip = (g + (-1, -1, 1, 1)) & p.rect
        gecici, sp = self._gorunum_sayfasi(self.aktif)
        pix = sp.get_pixmap(matrix=pymupdf.Matrix(self.zoom, self.zoom), alpha=False, clip=klip)
        if gecici:
            gecici.close()
        t["resim"] = tk.PhotoImage(data=pix.tobytes("ppm"))
        ox, oy = self._ofset
        t["konum"] = (ox + klip.x0 * self.zoom, oy + klip.y0 * self.zoom)
        zemin = renk_hex(arka_plan_rengi(p, parca["rect"]))
        self.tuval.delete("vurgu")
        self.tuval.delete("yazitasi")
        self.tuval.create_rectangle(x0 - 1, y0 - 1, x1 + 1, y1 + 1, fill=zemin, outline="#F59E0B",
                                    dash=(3, 3), tags="yazitasi")
        t["ogeler"] = (
            self.tuval.create_image(*t["konum"], image=t["resim"], anchor="nw", tags="yazitasi"),
            self.tuval.create_rectangle(x0 - 3, y0 - 3, x1 + 3, y1 + 3, outline=VURGU, width=2,
                                        dash=(5, 3), tags="yazitasi"))
        self.tuval.configure(cursor="fleur")

    def _surukle_hareket(self, e):
        x, y = self._tuval_noktasi(e)
        if self._kirp_suruk is not None:
            self._kirp_suruk_hareket(x, y)
            return
        if self._kalem or self._silgi:
            self._cizim_hareket(x, y)
            return
        if self._not_tut:
            t = self._not_tut
            bx, by = t["bas"]
            if not t["oldu"] and abs(x - bx) < 4 and abs(y - by) < 4:
                return
            t["oldu"] = True
            self.tuval.delete("notipucu")
            self.tuval.delete("nottasi")
            p = self.doc[self.aktif]
            a = p.load_annot(t["xref"])
            if a is not None:
                x0, y0, x1, y1 = self.sayfadan_ekrana(a.rect * p.rotation_matrix)
                dx, dy = x - bx, y - by
                self.tuval.create_rectangle(x0 + dx, y0 + dy, x1 + dx, y1 + dy, fill="#FDE68A",
                                            outline="#CA8A04", width=2, dash=(4, 2),
                                            tags="nottasi")
            return
        if self._yazi_tut:
            t = self._yazi_tut
            dx, dy = x - t["bas"][0], y - t["bas"][1]
            if not t["oldu"]:
                if abs(dx) < 4 and abs(dy) < 4:
                    return
                t["oldu"] = True
                self._yazi_tasima_hazirla(t)
            elif len(self.tuval.find_withtag("yazitasi")) < 3:
                self._yazi_tasima_hazirla(t)          # görüntü silinmişse yeniden
            x0, y0, x1, y1 = t["kutu0"]
            self.tuval.coords(t["ogeler"][0], t["konum"][0] + dx, t["konum"][1] + dy)
            self.tuval.coords(t["ogeler"][1], x0 - 3 + dx, y0 - 3 + dy, x1 + 3 + dx, y1 + 3 + dy)
            return
        if self._tasima:
            t = self._tasima
            dx, dy = x - t["bas"][0], y - t["bas"][1]
            if not t["oldu"]:
                if abs(dx) < 3 and abs(dy) < 3:
                    return
                t["oldu"] = True
                self._tasima_hazirla(t)
            if t["tutma"] == "tasi":
                if len(self.tuval.find_withtag("tasinan")) < 2:   # görüntü silinmişse yeniden
                    self._tasima_hazirla(t)
                sx, sy = t["son"]
                self.tuval.move("tasinan", dx - sx, dy - sy)
                t["son"] = (dx, dy)
            elif t["tutma"] == "boyut":
                self.tuval.delete("kutu")
                g = self._yeni_boyut(t, x, y)
                self._cokgen(self._koseler_ekran(g, t["n"].get("donme", 0)), outline=VURGU,
                             width=2, dash=(5, 3), tags="kutu")
                if t["n"]["tur"] == "yazi":           # yeni büyüklük farenin yanında
                    pt = self._yazi_yeni_boyut(t, g)
                    self.tuval.create_text(x + self.px(14), y + self.px(14), anchor="nw",
                                           text=f"{pt:g} pt", font=(F, 10, "bold"),
                                           fill=VURGU, tags="kutu")
            else:                                     # çevir
                self.tuval.delete("kutu")
                self.tuval.delete("secim")
                aci = self._yeni_aci(t, x, y, bool(e.state & 0x1))
                self._cokgen(self._koseler_ekran(t["g0"], aci), outline=VURGU, width=2,
                             dash=(5, 3), tags="kutu")
                g0 = t["g0"]
                mx, my = self._ekrana(pymupdf.Point((g0.x0 + g0.x1) / 2, (g0.y0 + g0.y1) / 2))
                gosterim = round(aci) if round(aci) <= 180 else round(aci) - 360
                self.tuval.create_text(mx, my, text=f"{gosterim}°", font=(F, 11, "bold"),
                                       fill=VURGU, tags="kutu")
            return
        if not self._surukle or self.mod not in ("degistir", "kase", "sil"):
            return
        self.tuval.delete("kutu")
        self.tuval.delete("vurgu")
        self.tuval.create_rectangle(*self._surukle, x, y, outline=VURGU, width=2, dash=(4, 3),
                                    tags="kutu")

    def _tasimayi_bitir(self, x, y, shift=False):
        t, self._tasima = self._tasima, None
        self.tuval.delete("kutu")
        self.tuval.delete("tasinan")
        if not t["oldu"]:
            return
        n = t["n"]
        p = self.doc[n["sayfa"]]
        self.kayit_noktasi()
        if t["tutma"] == "tasi":
            dx = (x - t["bas"][0]) / self.zoom
            dy = (y - t["bas"][1]) / self.zoom
            v = pymupdf.Point(dx, dy) * p.derotation_matrix - \
                pymupdf.Point(0, 0) * p.derotation_matrix
            nesne_kaydir(n, v.x, v.y)
        elif t["tutma"] == "boyut" and n["tur"] == "yazi":
            # harf büyüklüğü orantılı değişir, sol üst köşe yerinde kalır
            n["boyut"] = self._yazi_yeni_boyut(t, self._yeni_boyut(t, x, y))
            k = nesne_koseleri(p, n)[0]
            k0 = t["kose0"][0]
            v = pymupdf.Point(k0.x - k.x, k0.y - k.y) * p.derotation_matrix - \
                pymupdf.Point(0, 0) * p.derotation_matrix
            nesne_kaydir(n, v.x, v.y)
        elif t["tutma"] == "boyut":
            r = self._yeni_boyut(t, x, y) * p.derotation_matrix
            r.normalize()
            n["rect"] = tuple(r)
        else:
            n["donme"] = self._yeni_aci(t, x, y, shift)
        sayfada_tut(p, n)
        self._degisti(sadece_sayfa=True)
        self._nesne_ipucu(n)

    def _birak(self, e):
        try:
            self._birak_isle(e)
        finally:
            self._surukle = self._tasima = self._yazi_tut = self._kalem = self._silgi = None
            self._not_tut = None
            self.tuval.delete("kalemcizgi")
            self.tuval.delete("nottasi")
            if self._ciz_bekliyor and self.doc is not None:
                self.sayfayi_ciz()

    def _birak_isle(self, e):
        if self._kirp_suruk is not None:
            self._kirp_suruk_bitir()
            return
        if self._kirpma is not None:
            return
        if (self._kalem or self._silgi) and self.doc is not None:
            self._cizim_bitir(*self._tuval_noktasi(e))
            return
        if self._tasima and self.doc is not None:
            self._tasimayi_bitir(*self._tuval_noktasi(e), shift=bool(e.state & 0x1))
            return
        if self._not_tut and self.doc is not None:
            t = self._not_tut
            if t["oldu"]:
                x, y = self._tuval_noktasi(e)
                self.not_tasi_bitir(t["xref"], x - t["bas"][0], y - t["bas"][1])
            return
        if self._yazi_tut and self.doc is not None:
            t, self._yazi_tut = self._yazi_tut, None
            x, y = self._tuval_noktasi(e)
            self.tuval.delete("yazitasi")
            dx, dy = (x - t["bas"][0]) / self.zoom, (y - t["bas"][1]) / self.zoom
            if t["oldu"] and "pdfresim" in t:
                self.resim_tasi(t["pdfresim"], dx, dy)
            elif t["oldu"]:
                self.yazi_tasi(t["parca"], dx, dy)
            elif self.mod == "degistir":
                self.tikla_degistir(self.ekrandan_sayfaya(x, y))
            return
        if not self._surukle or self.doc is None:
            return
        x0, y0 = self._surukle
        x1, y1 = self._tuval_noktasi(e)
        self._surukle = None
        self.tuval.delete("kutu")
        a = self.ekrandan_sayfaya(x0, y0)
        b = self.ekrandan_sayfaya(x1, y1)
        p = self.doc[self.aktif]
        kutu = pymupdf.Rect(min(a.x, b.x), min(a.y, b.y), max(a.x, b.x), max(a.y, b.y))
        kutu = kutu & p.rect
        tiklama = abs(x1 - x0) < 5 and abs(y1 - y0) < 5
        if self.mod == "degistir":
            if tiklama:
                self.tikla_degistir(b)
            elif not kutu.is_empty:
                self.kutu_degistir(kutu)
        elif self.mod == "sil":
            if tiklama:
                parca = noktadaki_yazi(self._parcalar, b * p.derotation_matrix)
                if parca:
                    self.alan_sil(parca=parca)
                else:
                    self.ipucu_yaz(_t("Burada silinecek yazı bulunamadı. Silmek istediğiniz yerin "
                                   "çevresine fareyle kutu çizin."), "uyari")
            elif not kutu.is_empty:
                self.alan_sil(kutu_gorunen=kutu)
        elif self.mod == "ekle" and tiklama:
            self.yazi_ekle_sor(b)
        elif self.mod in DAMGA_MODLARI and tiklama and p.rect.contains(b):
            self.isaret_koy(b, DAMGA_MODLARI[self.mod])
        elif self.mod == "kase":
            if tiklama:
                gen = 42 / 25.4 * 72                  # 42 mm
                oran = resim_orani(self.kase_resmi)
                yuk = gen / oran
                kutu = pymupdf.Rect(b.x - gen / 2, b.y - yuk / 2, b.x + gen / 2, b.y + yuk / 2)
            if not kutu.is_empty:
                self.kase_bas(kutu)

    # ------------------------------------------------------------ kalem / silgi
    def _cizim_basla(self, cx, cy):
        if self.secili_nesne is not None:
            self.secili_nesne = None
            self.tuval.delete("secim")
        self.tuval.delete("vurgu")
        if self.mod == "silgi":
            self._silgi = {"son": (cx, cy), "sayi": 0, "kayit": False}
            self._silgi_dene(cx, cy)
            return
        if self.mod == "fosfor":
            renk, kalinlik = FOSFOR_RENK, FOSFOR_KALINLIK
        else:
            renk = dict(KALEM_RENKLERI)[self.kalem_renk]
            kalinlik = dict(KALEM_KALINLIKLARI)[self.kalem_kalinlik]
        if self.mod in SEKIL_MODLARI:
            w = max(1, kalinlik * self.zoom)
            if self.mod == "ok":
                oge = self.tuval.create_line(cx, cy, cx, cy, fill=renk_hex(renk), width=w,
                                             arrow="last", tags="kalemcizgi",
                                             arrowshape=(4 * w + 6, 4 * w + 6, 1.5 * w + 3))
            else:
                ciz = (self.tuval.create_rectangle if self.mod == "dikdortgen"
                       else self.tuval.create_oval)
                oge = ciz(cx, cy, cx, cy, outline=renk_hex(renk), width=w, tags="kalemcizgi")
            self._kalem = {"sekil": self.mod, "noktalar": [(cx, cy), (cx, cy)], "renk": renk,
                           "kalinlik": kalinlik, "oge": oge}
            return
        secenek =dict(fill=renk_hex(renk),
                       width=max(1, kalinlik * self.zoom), capstyle="round",
                       joinstyle="round", tags="kalemcizgi")
        if self.mod == "fosfor":
            secenek["stipple"] = "gray50"          # çizerken yarı saydam gibi görünsün
        self._kalem = {"noktalar": [(cx, cy)], "renk": renk, "kalinlik": kalinlik,
                       "fosfor": self.mod == "fosfor",
                       "oge": self.tuval.create_line(cx, cy, cx + 0.5, cy + 0.5, **secenek)}

    def _cizim_hareket(self, x, y):
        if self._silgi is not None:
            # hızlı geçişte ince çizgi atlanmasın: aradaki noktalar da denenir
            sx, sy = self._silgi["son"]
            adim = max(1, int(math.hypot(x - sx, y - sy) // self.px(4)))
            for i in range(1, adim + 1):
                self._silgi_dene(sx + (x - sx) * i / adim, sy + (y - sy) * i / adim)
            self._silgi["son"] = (x, y)
            return
        k = self._kalem
        if "sekil" in k:
            k["noktalar"][1] = (x, y)
            self.tuval.coords(k["oge"], *k["noktalar"][0], x, y)
            return
        lx, ly = k["noktalar"][-1]
        if math.hypot(x - lx, y - ly) < 2:
            return
        k["noktalar"].append((x, y))
        self.tuval.coords(k["oge"], *[v for q in k["noktalar"] for v in q])

    def _silgi_altindaki(self, cx, cy):
        p = self.doc[self.aktif]
        nokta = self.ekrandan_sayfaya(cx, cy) * p.derotation_matrix
        return noktadaki_cizgiler(p, nokta, self.px(5) / self.zoom)

    def _silgi_dene(self, cx, cy):
        xrefler = self._silgi_altindaki(cx, cy)
        if not xrefler:
            return
        if not self._silgi["kayit"]:          # bir silgi hareketi tek Geri Al adımı
            self.kayit_noktasi()
            self._silgi["kayit"] = True
        cizgileri_sil(self.doc[self.aktif], xrefler)
        self._silgi["sayi"] += len(xrefler)
        self._degisti(sadece_sayfa=True)

    def _cizim_bitir(self, x, y):
        if self._silgi is not None:
            sayi = self._silgi["sayi"]
            self._silgi = None
            if sayi:
                self.ipucu_yaz(_t('✔  {0} çizgi silindi. Yanlış olursa Geri Al (Ctrl+Z).').format(sayi),
                               "tamam")
            else:
                self.ipucu_yaz(_t("Burada silinecek kalem çizgisi ya da şekil yok. Silgiyle "
                               "çizginin tam üstünden geçin."), "uyari")
            return
        k, self._kalem = self._kalem, None
        self.tuval.delete("kalemcizgi")
        p = self.doc[self.aktif]
        s = p.rect
        noktalar = []
        for cx, cy in k["noktalar"]:
            q = self.ekrandan_sayfaya(cx, cy)
            noktalar.append(pymupdf.Point(min(max(q.x, s.x0), s.x1), min(max(q.y, s.y0), s.y1)))
        if "sekil" in k:
            a, b = noktalar
            if abs(b.x - a.x) * self.zoom < 6 and abs(b.y - a.y) * self.zoom < 6:
                self.ipucu_yaz(_t("Şekil çizmek için fareyle basılı tutup sürükleyin."), "uyari")
                return
            self.kayit_noktasi()
            try:
                sekil_ekle(p, k["sekil"], a, b, k["renk"], k["kalinlik"])
            except Exception as e:
                self.gecmis.pop()
                self.hata("Şekil çizerken", ek=f"şekil: {k['sekil']}")
                hata_kutusu(self.root, _t("Çizilemedi"), _t('Şekil eklenemedi.\n{0}').format(_sade_mesaj(e)))
                return
            self._degisti(sadece_sayfa=True)
            self._mod_ipucu()
            return
        self.kayit_noktasi()
        try:
            cizgi_ekle(p, noktalar, k["renk"], k["kalinlik"], k["fosfor"])
        except Exception as e:
            self.gecmis.pop()
            self.hata("Kalemle çizerken", ek=f"{len(noktalar)} nokta")
            hata_kutusu(self.root, _t("Çizilemedi"), _t('Çizgi eklenemedi.\n{0}').format(_sade_mesaj(e)))
            return
        self._degisti(sadece_sayfa=True)
        self._mod_ipucu()

    # ------------------------------------------------------------ sayfada sağ tık
    def _sayfa_noktasi(self, cx, cy):
        """Tuval noktası sayfanın içindeyse (görünen nokta, döndürülmemiş nokta), değilse None."""
        p = self.doc[self.aktif]
        g = self.ekrandan_sayfaya(cx, cy)
        if not p.rect.contains(g):
            return None
        return g, g * p.derotation_matrix

    def _not_ipucu(self, cx, cy):
        """Fare yapışkan notun üstündeyse notun yazısını küçük bir kutuda gösterir."""
        t = self.tuval
        t.delete("notipucu")
        n = self._sayfa_noktasi(cx, cy)
        if n is None:
            return
        p = self.doc[self.aktif]
        x = noktadaki_not(p, n[1])
        if x is None:
            return
        a = p.load_annot(x)
        metin = (a.info.get("content") or "").strip() or _t("(boş not)")
        if len(metin) > 600:
            metin = metin[:600] + "…"
        oge = t.create_text(cx + self.px(16), cy + self.px(18), text=metin, anchor="nw",
                            font=(F, 9), fill=YAZI, width=self.px(320), tags="notipucu")
        x0, y0, x1, y1 = t.bbox(oge)
        pd = self.px(6)
        arka = t.create_rectangle(x0 - pd, y0 - pd, x1 + pd, y1 + pd, fill="#FEF9C3",
                                  outline="#CA8A04", tags="notipucu")
        t.tag_raise(oge, arka)

    def _sayfa_sag_tik(self, e):
        if self.doc is None or self._suruklemede() or self._kirpma is not None:
            return
        cx, cy = self._tuval_noktasi(e)
        n = self._sayfa_noktasi(cx, cy)
        if n is None:
            return
        g, u = n
        p = self.doc[self.aktif]
        self.tuval.delete("notipucu")
        m = tk.Menu(self.root, tearoff=0, font=(F, 9))
        xref = noktadaki_not(p, u)
        if xref is not None:
            m.add_command(label=_t("📝  Notu düzelt…"), command=lambda: self.not_duzelt(xref))
            m.add_command(label=_t("✕  Notu sil"), command=lambda: self.not_sil(xref))
        else:
            m.add_command(label=_t("📝  Buraya not ekle…"), command=lambda: self.not_ekle_sor(g))
        m.add_separator()
        m.add_command(label=_t('{0}  Tik koy').format(TIK), command=lambda: self.isaret_koy(g, TIK))
        m.add_command(label=_t('{0}  Çarpı koy').format(CARPI), command=lambda: self.isaret_koy(g, CARPI))
        m.add_command(label=_t('📅  Tarih yaz ({0})').format(bugun_yazisi()),
                      command=lambda: self.isaret_koy(g, None))
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()

    def _imlecteki_not(self, cx, cy):
        """Farenin altındaki yapışkan notun xref'i (çizim araçlarında aranmaz)."""
        if self.mod in CIZIM_MODLARI:
            return None
        n = self._sayfa_noktasi(cx, cy)
        return None if n is None else noktadaki_not(self.doc[self.aktif], n[1])

    def not_tasi_bitir(self, xref, dx_ekran, dy_ekran):
        p = self.doc[self.aktif]
        a = p.load_annot(xref)
        if a is None:
            return
        g = a.rect * p.rotation_matrix
        merkez = pymupdf.Point((g.x0 + g.x1) / 2 + dx_ekran / self.zoom,
                               (g.y0 + g.y1) / 2 + dy_ekran / self.zoom)
        self.kayit_noktasi()
        try:
            not_tasi(p, xref, merkez)
        except Exception as e:
            self._geri_yukle(self.gecmis.pop())
            self.hata("Not taşınırken")
            hata_kutusu(self.root, _t("Taşınamadı"), _t('Not taşınamadı.\n{0}').format(_sade_mesaj(e)))
            return
        self._degisti(sadece_sayfa=True)
        self.ipucu_yaz(_t("✔  Not taşındı. Yanlış olduysa Geri Al (Ctrl+Z)."), "tamam")

    def form_doldur(self, odak_xref=None):
        if self.doc is None or self._suruklemede():
            return
        self._kirp_kapat()
        alanlar = form_alanlari(self.doc)
        if not alanlar:
            hata_kutusu(self.root, _t("Form yok"), _t("Bu PDF'te doldurulabilir alan yok.\n\n"
                        "Boş kutulara yazmak için \"T Yazı Ekle\" ya da ✔ Tik kullanın."),
                        kayit_var=False)
            return
        degisen = FormPenceresi(self.root, alanlar, odak_xref).bekle()
        if not degisen:
            return
        self.kayit_noktasi()
        try:
            for a, deger in degisen:
                form_yaz(self.doc, a, deger)
        except Exception as e:
            self._geri_yukle(self.gecmis.pop())
            self.hata("Form doldurulurken")
            hata_kutusu(self.root, _t("Doldurulamadı"), _t('Form doldurulamadı.\n{0}').format(_sade_mesaj(e)))
            return
        self._degisti()
        self.ipucu_yaz(_t("✔  {0} alan dolduruldu. Beğenmezseniz Geri Al (Ctrl+Z); kaydedince PDF'e yazılır.").format(len(degisen)), "tamam")

    def _formdaki_alan(self, nokta_gorunen):
        p = self.doc[self.aktif]
        nokta = nokta_gorunen * p.derotation_matrix
        for w in p.widgets():
            if w.field_type in FORM_TURLERI and nokta in w.rect:
                return w.xref
        return None

    def belge_bilgileri_goster(self):
        """Yazar, başlık, program adı gibi gizli bilgileri gösterir, istenirse temizler (v4.3)."""
        if self.doc is None or self._suruklemede():
            return
        self._kirp_kapat()
        bilgiler, xmp = belge_bilgileri(self.doc)
        if not BilgiPenceresi(self.root, bilgiler, xmp).bekle():
            return
        self.kayit_noktasi()
        try:
            belge_bilgilerini_temizle(self.doc)
        except Exception as e:
            self._geri_yukle(self.gecmis.pop())
            self.hata("Belge bilgileri temizlenirken")
            hata_kutusu(self.root, _t("Temizlenemedi"), _t('Belge bilgileri temizlenemedi.\n{0}').format(_sade_mesaj(e)))
            return
        self._degisti(sadece_sayfa=True)
        self.ipucu_yaz(_t("✔  Belge bilgileri temizlendi. Kaydedince PDF'e yazılır; vazgeçerseniz Geri Al (Ctrl+Z)."), "tamam")

    def filigran_sor(self):
        if self.doc is None or self._suruklemede():
            return
        self._kirp_kapat()
        secili = sorted(self.secili) or [self.aktif]
        ayar = FiligranPenceresi(self.root, ayar_oku("filigran", {}) or {}, len(secili)).bekle()
        if ayar:
            ayar_yaz("filigran", {k: ayar[k] for k in ("metin", "renk", "opaklik", "capraz")})
            self.filigran_ekle(ayar, secili if ayar["secili"] else range(len(self.doc)))

    def filigran_ekle(self, ayar, sayfalar):
        """Verilen sayfalara filigran ekler (taşınabilir parça; tek Geri Al adımı). v4.5"""
        renk = dict(FILIGRAN_RENKLERI).get(ayar["renk"], FILIGRAN_RENKLERI[0][1])
        self.kayit_noktasi()
        try:
            sayi = 0
            for i in sayfalar:
                n = filigran_nesnesi(self.doc[i], ayar["metin"], renk, ayar["opaklik"],
                                     ayar["capraz"])
                self._nesne_ekle(n, sayfa=i, sec=False)
                sayi += 1
        except Exception as e:
            self._geri_yukle(self.gecmis.pop())
            self.hata("Filigran eklenirken")
            hata_kutusu(self.root, _t("Eklenemedi"), _t('Filigran eklenemedi.\n{0}').format(_sade_mesaj(e)))
            return
        self.secili_nesne = None
        if self.mod != "gez":
            self.mod_sec("gez")
        self._degisti()
        self.ipucu_yaz(_t('✔  {0} sayfaya filigran eklendi. Beğenmezseniz Geri Al (Ctrl+Z); tek tek taşıyıp silebilirsiniz.').format(sayi), "tamam")

    def sayfa_no_sor(self):
        if self.doc is None or self._suruklemede():
            return
        self._kirp_kapat()
        ayar = SayfaNoPenceresi(self.root, ayar_oku("sayfa_no", {}) or {}).bekle()
        if ayar:
            ayar_yaz("sayfa_no", {k: ayar[k] for k in ("bicim", "konum", "boyut", "ilk_haric")})
            self.sayfa_no_ekle(ayar)

    def sayfa_no_ekle(self, ayar):
        """Her sayfaya numara yazısı ekler (taşınabilir parça; tek Geri Al adımı).
        Konum sayfanın ekranda görünen hâline göre (döndürülmüş sayfada da altta)."""
        pay = 28                                    # kenardan ~1 cm
        toplam = ayar["baslangic"] + len(self.doc) - 1
        font = yazi_tipi_sec("", False)
        self.kayit_noktasi()
        sayi = 0
        for i, p in enumerate(self.doc):
            if ayar["ilk_haric"] and i == 0:
                continue
            metin = _t(ayar["bicim"]).format(n=ayar["baslangic"] + i, t=toplam)
            n = ekle_nesnesi(p, metin, (0, 0), ayar["boyut"], (0, 0, 0), font)
            g = nesne_kutusu(n) * p.rotation_matrix
            g.normalize()
            gw, gh = p.rect.width, p.rect.height      # görünen sayfa
            hx = {"alt_orta": (gw - g.width) / 2, "alt_sag": gw - pay - g.width,
                  "ust_sag": gw - pay - g.width}[ayar["konum"]]
            hy = pay if ayar["konum"] == "ust_sag" else gh - pay - g.height
            v = pymupdf.Point(hx - g.x0, hy - g.y0) * p.derotation_matrix - \
                pymupdf.Point(0, 0) * p.derotation_matrix
            nesne_kaydir(n, v.x, v.y)
            n["sayfa_no"] = True
            self._nesne_ekle(n, sayfa=i, sec=False)
            sayi += 1
        self.secili_nesne = None
        self._degisti()
        self.ipucu_yaz(_t('✔  {0} sayfaya numara eklendi. Beğenmezseniz Geri Al (Ctrl+Z); tek tek taşıyıp düzeltebilirsiniz.').format(sayi), "tamam")

    def not_ekle_sor(self, nokta_gorunen):
        metin = NotPenceresi(self.root, _t("Not Ekle")).bekle()
        if not metin:
            return
        self.kayit_noktasi()
        not_ekle(self.doc[self.aktif], nokta_gorunen, metin)
        self._degisti(sadece_sayfa=True)
        self.ipucu_yaz(_t("✔  Not eklendi. Üstüne gelince okunur; düzeltmek ya da silmek için "
                       "notun üstüne sağ tıklayın."), "tamam")

    def not_duzelt(self, xref):
        p = self.doc[self.aktif]
        a = p.load_annot(xref)
        if a is None:
            return
        metin = NotPenceresi(self.root, _t("Notu Düzelt"), a.info.get("content") or "",
                             duzelt=True).bekle()
        if metin is None:
            return
        if not metin:
            self.not_sil(xref)
            return
        self.kayit_noktasi()
        p = self.doc[self.aktif]
        a = p.load_annot(xref)
        a.set_info(content=metin)
        a.update()
        self._degisti(sadece_sayfa=True)
        self.ipucu_yaz(_t("✔  Not düzeltildi."), "tamam")

    def not_sil(self, xref):
        self.kayit_noktasi()
        cizgileri_sil(self.doc[self.aktif], [xref])
        self._degisti(sadece_sayfa=True)
        self.ipucu_yaz(_t("✔  Not silindi. Yanlışlıkla sildiyseniz Geri Al'a basın."), "tamam")

    def isaret_koy(self, nokta_gorunen, isaret):
        """✔ / ✘ (isaret) ya da bugünün tarihi (isaret None): tıklanan noktaya, kaşe gibi
        kaydedene kadar taşınabilir parça olarak. Büyüklük ve renk son kullanılan yazınınki."""
        son = ayar_oku("son_yazi", {})
        boyut = float(son.get("boyut", 11))
        renk = tuple(son.get("renk", (0, 0, 0)))
        p = self.doc[self.aktif]
        if isaret is None:
            metin = bugun_yazisi()
            font = yazi_tipi_sec("", son.get("kalin", False))
        else:
            metin, font, boyut = isaret, isaret_fontu(), round(boyut * 1.4 * 2) / 2
        f = font_nesnesi(font)
        gen = f.text_length(metin, fontsize=boyut)
        yuk = (f.ascender - f.descender) * boyut
        x = nokta_gorunen.x - (gen / 2 if isaret else 0)      # tarih: tıklanan yerden başlar
        y = nokta_gorunen.y - yuk / 2
        self.kayit_noktasi()
        n = ekle_nesnesi(p, metin, (x, y), boyut, renk, font, son.get("kalin", False) and not isaret)
        if isaret:
            n["isaret"] = True
        sayfada_tut(p, n)
        self._nesne_ekle(n)
        self._degisti(sadece_sayfa=True)
        self._nesne_ipucu(n)

    def _cift_tik(self, e):
        if self.doc is None or self._kirpma is not None or self.mod in CIZIM_MODLARI:
            return
        n, _ = self._nesne_bul(*self._tuval_noktasi(e))
        if n is not None and n["tur"] == "yazi":
            self._tasima = None
            self.nesne_duzelt(n["id"])
            return
        if n is None and self.mod == "gez":
            xref = self._formdaki_alan(self.ekrandan_sayfaya(*self._tuval_noktasi(e)))
            if xref is not None:
                self._tasima = None
                self.form_doldur(xref)

    # ------------------------------------------------------------ düzenlemeler
    def tikla_degistir(self, nokta_gorunen):
        p = self.doc[self.aktif]
        nokta = nokta_gorunen * p.derotation_matrix
        parca = noktadaki_yazi(self._parcalar, nokta)
        if not parca:
            self.ipucu_yaz(_t("Burada yazı bulunamadı (sayfa taranmış olabilir). Değiştirmek "
                           "istediğiniz yerin çevresine fareyle kutu çizin."), "uyari")
            return
        self.tuval.delete("vurgu")
        self.tuval.create_rectangle(*self.sayfadan_ekrana(parca["rect"] * p.rotation_matrix),
                                    outline="#DC2626", width=2, tags="vurgu")
        sonuc = YaziPenceresi(
            self.root, _t("Yazıyı Değiştir"), metin=parca["metin"], eski=parca["metin"],
            boyut=round(parca["boyut"] * 2) / 2, renk=parca["renk"], kalin=parca["kalin"],
            saga=sayi_gibi_mi(parca["metin"]),
            not_yazisi=_t("Eski yazının üstü kapatılıp yerine yenisi yazılır. Yazı tipi "
                       "orijinale benzer ama birebir aynı olmayabilir.")).bekle()
        self.tuval.delete("vurgu")
        if sonuc is None:
            return
        self.kayit_noktasi()
        ustunu_kapat(p, parca["rect"], arka_plan_rengi(p, parca["rect"]))
        if sonuc["metin"].strip():
            self._nesne_ekle(parca_nesnesi(parca, sonuc["metin"], sonuc["boyut"], sonuc["renk"],
                                           sonuc["kalin"], sonuc["saga"]))
        self._parcalar = sayfa_yazilari(p)
        self._degisti(sadece_sayfa=True)
        self.ipucu_yaz(_t('✔  "{0}" → "{1}" olarak değiştirildi. Yeni yazıyı fareyle tutup kaydırabilirsiniz. Beğenmezseniz Geri Al.').format(parca['metin'], sonuc['metin']),
                       "tamam")

    def yazi_tasi(self, parca, dx_gorunen, dy_gorunen):
        """PDF'te var olan yazıyı taşır: eski yerin üstü kapatılır, aynı yazı yeni yere
        ayrı (taşınabilir, düzeltilebilir) parça olarak yazılır."""
        p = self.doc[self.aktif]
        n = parca_nesnesi(parca, parca["metin"], parca["boyut"], parca["renk"], parca["kalin"],
                          sayi_gibi_mi(parca["metin"]))
        v = pymupdf.Point(dx_gorunen, dy_gorunen) * p.derotation_matrix - \
            pymupdf.Point(0, 0) * p.derotation_matrix
        self.kayit_noktasi()
        ustunu_kapat(p, parca["rect"], arka_plan_rengi(p, parca["rect"]))
        nesne_kaydir(n, v.x, v.y)
        sayfada_tut(p, n)
        self._nesne_ekle(n)
        self._parcalar = sayfa_yazilari(p)
        self._degisti(sadece_sayfa=True)
        ad = parca["metin"] if len(parca["metin"]) <= 30 else parca["metin"][:28] + "…"
        self.ipucu_yaz(_t('✔  “{0}” taşındı. Yazı tipi orijinalden biraz farklı görünebilir. Yerini fareyle ya da ok tuşlarıyla düzeltebilirsiniz; beğenmezseniz Geri Al.').format(ad), "tamam", dugmeler=((_t("Geri Al"), self.geri_al),))

    def _resimleri_guncelle(self):
        """"Taşı" modunda sayfadaki resimleri bulur. Bulmak bazı sayfalarda yarım
        saniye sürdüğü için sayfa değişmedikçe yeniden aranmaz."""
        if self.mod != "tasi" or self.doc is None:
            self._resimler, self._resim_anahtar = [], None
            return
        anahtar = (self._belge_no, self.durum_no, self.aktif)
        if anahtar != getattr(self, "_resim_anahtar", None):
            self._resimler = sayfa_resimleri(self.doc[self.aktif])
            self._resim_anahtar = anahtar

    def resim_tasi(self, resim, dx_gorunen, dy_gorunen):
        """PDF'in içindeki resmi taşır: resim bu sayfadan kaldırılır, aynısı yeni yere
        ayrı (taşınabilir, büyütülebilir, çevrilebilir) parça olarak konur."""
        p = self.doc[self.aktif]
        self.kayit_noktasi()
        try:
            veri = resim_verisi(p, resim)
            tam = resmi_kaldir(p, resim)
            n = resim_nesnesi(resim["rect"], veri, _t("PDF'teki resim"), p.rotation)
            v = pymupdf.Point(dx_gorunen, dy_gorunen) * p.derotation_matrix - \
                pymupdf.Point(0, 0) * p.derotation_matrix
            nesne_kaydir(n, v.x, v.y)
            sayfada_tut(p, n)
        except Exception as e:
            self._geri_yukle(self.gecmis.pop())
            self.hata("Resim taşınırken", ek=f"xref {resim.get('xref')}, sayfa {self.aktif + 1}")
            hata_kutusu(self.root, _t("Taşınamadı"), _t('Resim taşınamadı.\n{0}').format(_sade_mesaj(e)))
            return
        self._nesne_ekle(n)
        self._degisti(sadece_sayfa=True)
        ek = "" if tam else _t(" Resim başka bir resmin üstünde olduğu için eski yeri kâğıt " \
                            "rengiyle kapatıldı.")
        self.ipucu_yaz(_t("✔  Resim taşındı.") + ek + _t(" Yerini fareyle ya da ok tuşlarıyla "
                       "düzeltebilir, köşesinden büyütebilirsiniz; beğenmezseniz Geri Al."),
                       "tamam", dugmeler=((_t("Geri Al"), self.geri_al),))

    def alan_sil(self, kutu_gorunen=None, parca=None):
        """Seçilen alanı (ya da tıklanan yazıyı) kâğıdın rengiyle kapatır. Yazılı PDF'te
        oradaki yazı PDF'ten de silinir (kopyalanamaz, aranamaz)."""
        p = self.doc[self.aktif]
        siyah = self.sil_siyah
        self.kayit_noktasi()
        try:
            if parca is not None:
                if siyah:
                    karart(p, parca["rect"])
                else:
                    ustunu_kapat(p, parca["rect"], arka_plan_rengi(p, parca["rect"]))
                ne = f"“{parca['metin'][:30]}”"
            else:
                kutu_kapat(p, kutu_gorunen, siyah=siyah)
                ne = _t("Seçilen alan")
        except Exception as e:
            self._geri_yukle(self.gecmis.pop())
            self.hata("Alan silinirken", ek="siyah" if siyah else "beyaz")
            hata_kutusu(self.root, _t("Silinemedi"), _t('Alan silinemedi.\n{0}').format(_sade_mesaj(e)))
            return
        self._parcalar = sayfa_yazilari(p)
        self._degisti(sadece_sayfa=True)
        yazi = (_t("✔  {0} kalıcı olarak karartıldı: altındaki yazı ve resim de PDF'ten silindi. "
                   "Yanlış olduysa Geri Al'a basın.") if siyah else
                _t("✔  {0} silindi. Yanlış olduysa Geri Al'a basın."))
        self.ipucu_yaz(yazi.format(ne), "tamam", dugmeler=((_t("Geri Al"), self.geri_al),))

    def sil_rengi_sec(self, siyah):
        """Alanı Sil: beyazla kapat ya da siyahla kalıcı karart (v4.6)."""
        self.sil_siyah = bool(siyah)
        self._mod_ipucu()

    def kutu_degistir(self, kutu_gorunen):
        p = self.doc[self.aktif]
        rect = kutu_gorunen * p.derotation_matrix
        rect.normalize()
        metin, boyut, renk, font, kalin = kutudaki_yazi(p, rect)
        if boyut is None:
            boyut = max(6, min(36, kutu_gorunen.height * 0.62))
        self.tuval.create_rectangle(*self.sayfadan_ekrana(kutu_gorunen), outline="#DC2626",
                                    width=2, tags="vurgu")
        sonuc = YaziPenceresi(
            self.root, _t("Kutunun Yerine Yazı"), metin=metin.replace("\n", " "),
            eski=metin.replace("\n", " ") if metin else _t("(okunabilir yazı yok — taranmış "
                                                          "olabilir)"),
            boyut=round(boyut * 2) / 2, renk=renk, kalin=kalin, saga=sayi_gibi_mi(metin),
            not_yazisi=_t("Kutunun içi kâğıdın rengiyle kapatılır, yeni yazı kutunun içine "
                       "yazılır. Yazıyı boş bırakırsanız kutu sadece kapatılır.")).bekle()
        self.tuval.delete("vurgu")
        if sonuc is None:
            return
        self.kayit_noktasi()
        kutu_kapat(p, kutu_gorunen)
        if sonuc["metin"].strip():
            n = kutu_nesnesi(p, kutu_gorunen, sonuc["metin"], sonuc["boyut"], sonuc["renk"],
                             sonuc["kalin"], sonuc["saga"], font_adi=font)
            self._nesne_ekle(n)
        self._parcalar = sayfa_yazilari(p)
        self._degisti(sadece_sayfa=True)
        self.ipucu_yaz(_t("✔  Kutu kapatıldı") + (_t(" ve yeni yazı yazıldı (fareyle tutup "
                                              "kaydırabilirsiniz).") if sonuc["metin"].strip()
                                              else ".") + _t(" Beğenmezseniz Geri Al."), "tamam")

    def yazi_ekle_sor(self, nokta_gorunen):
        son = ayar_oku("son_yazi", {})
        sonuc = YaziPenceresi(
            self.root, _t("Yazı Ekle"), metin="", boyut=son.get("boyut", 11),
            renk=tuple(son.get("renk", (0, 0, 0))), kalin=son.get("kalin", False),
            cok_satir=True, hizala_goster=False,
            not_yazisi=_t("Birden çok satır yazabilirsiniz. Bitirince Tamam'a basın "
                       "(ya da Ctrl+Enter).")).bekle()
        if sonuc is None or not sonuc["metin"].strip():
            return
        ayar_yaz("son_yazi", {"boyut": sonuc["boyut"], "renk": list(sonuc["renk"]),
                              "kalin": sonuc["kalin"]})
        p = self.doc[self.aktif]
        self.kayit_noktasi()
        n = ekle_nesnesi(p, sonuc["metin"], (nokta_gorunen.x, nokta_gorunen.y), sonuc["boyut"],
                         sonuc["renk"], yazi_tipi_sec("", sonuc["kalin"]), sonuc["kalin"])
        n["cok_satir"] = True
        self._nesne_ekle(n)
        self._degisti(sadece_sayfa=True)
        self._nesne_ipucu(n)

    def kase_bas(self, kutu_gorunen):
        if not self.kase_resmi:
            return
        p = self.doc[self.aktif]
        try:
            with open(self.kase_resmi, "rb") as f:
                veri = f.read()
            n = kase_nesnesi(p, kutu_gorunen, veri, self._kase_adi())
            # çizilen imzanın zemini zaten saydam; "Zemini sil" ayarı sadece kaşe resimleri için
            n["saydam"] = (not self._imza_mi()) and bool(ayar_oku("kase_saydam", False))
        except Exception as e:
            self.hata("Kaşe / imza eklerken", ek=f"resim: {self.resim_ozeti()}")
            hata_kutusu(self.root, _t("Eklenemedi"), _t('Resim sayfaya eklenemedi.\n{0}').format(_sade_mesaj(e)))
            return
        self.kayit_noktasi()
        self._nesne_ekle(n)
        self._degisti(sadece_sayfa=True)
        self._nesne_ipucu(n)

    # ------------------------------------------------------------ ara / değiştir
    def ara_ac(self):
        if self.doc is None or self._suruklemede():
            return
        if self._ara is not None:
            self._ara.one_getir()
        else:
            self._ara = AramaPenceresi(self)

    def arama_temizle(self):
        """Aranan yazı değişti ya da pencere kapandı: işaretleri kaldır."""
        self._bulunan = None
        self.tuval.delete("bulunan")
        if self._ara is not None:
            self._ara.liste_temizle()

    def _arama_listesi(self):
        """Penceredeki yazıya göre bulunanlar (belge değiştiyse yeniden aranır). Aranamazsa
        None (sebebi pencerede yazar)."""
        aranan = self._ara.aranan.get()
        if not aranan.strip():
            self._ara.yaz(_t("Aranacak yazıyı girin."), "uyari")
            return None
        anahtar = (aranan, self._belge_no, self.durum_no)
        b = self._bulunan
        if b is None or b["anahtar"] != anahtar:
            ocr = self._taranmis_tani()
            if ocr is None:
                return None
            eski_i = b["eski_i"] if b is not None else -1
            buyuk = len(self.doc) > 30            # uzun belgede bekleme imleci (v4.1)
            if buyuk:
                self._ara.yaz(_t("Aranıyor…"))
                self.root.configure(cursor="watch")
                self._ara.p.configure(cursor="watch")
                self._ara.p.update_idletasks()
            try:
                liste = belgede_ara(self.doc, aranan, self.nesneler, ocr)
            finally:
                if buyuk:
                    self.root.configure(cursor="")
                    self._ara.p.configure(cursor="")
            b = self._bulunan = {"anahtar": anahtar, "liste": liste,
                                 "i": -1, "eski_i": eski_i}
        if not b["liste"]:
            if b["eski_i"] >= 0:
                self._ara.yaz(_t("✔  Değiştirildi. Başka bulunan kalmadı."), "tamam")
            else:
                self._ara.yaz(_t('“{0}” bulunamadı.').format(aranan), "uyari")
            self.tuval.delete("bulunan")
            self._ara.liste_temizle()
            return None
        return b

    def _taranmis_tani(self):
        """Taranmış sayfaların yazısını tanır (önbellekli; sayfa değişmedikçe bir kez).
        {sayfa no: satırlar} ya da aranamıyorsa None (sebebi pencerede yazar)."""
        anahtar = (self._belge_no, self.durum_no)
        if self._ocr_son is not None and self._ocr_son[0] == anahtar:
            return self._ocr_son[1]
        taranan = [i for i, p in enumerate(self.doc) if taranmis_mi(p)]
        if taranan and not ocr_var_mi():
            if belge_yazili_mi(self.doc):
                taranan = []                      # yazılı sayfalarda aramaya devam
            else:
                self._ara.yaz(_t("Bu PDF'te seçilebilir yazı yok (taranmış) ve bu bilgisayarda "
                              "Windows yazı tanıma bulunamadı: arama yapılamaz."), "uyari")
                return None
        self._ara.p.configure(cursor="watch")
        try:
            sonuc = self._sayfalari_tani(taranan, self._ara.yaz)
        except Exception as e:
            self.hata("Yazı tanırken", tur="UYARI")
            self._ara.yaz(_t('Taranmış sayfalarda yazı tanınamadı: {0}').format(_sade_mesaj(e)), "uyari")
            return None
        finally:
            self._ara.p.configure(cursor="")
        self._ocr_son = (anahtar, sonuc)
        return sonuc

    def _sayfalari_tani(self, sayfalar, yaz):
        """{sayfa no: tanınan satırlar}. Daha önce tanınmış sayfalar önbellekten gelir;
        ilerleme yaz(metin) ile bildirilir. Tanıma hatası çağırana gider."""
        sonuc, kalan = {}, []
        for i in sayfalar:
            k = ocr_anahtari(self.doc[i])
            if k in self._ocr_onbellek:
                sonuc[i] = self._ocr_onbellek[k]
            else:
                kalan.append((i, k))
        if kalan:
            self.root.configure(cursor="watch")
            try:
                for no, (i, k) in enumerate(kalan):
                    yaz(_t('Taranmış sayfalardaki yazı tanınıyor: {0} / {1}  (bir kez yapılır)…').format(no + 1, len(kalan)))
                    self.root.update_idletasks()
                    sonuc[i] = self._ocr_onbellek[k] = sayfa_ocr(self.doc[i])
            finally:
                self.root.configure(cursor="")
        return sonuc

    def ara_git(self, yon):
        if self.doc is None or self._ara is None or self._suruklemede():
            return
        b = self._arama_listesi()
        if b is None:
            return
        liste, n = b["liste"], len(b["liste"])
        if b["i"] < 0 and b["eski_i"] >= 0:
            # değiştirmeden sonra: değişen yer listeden çıktı, sıradaki onun yerine geçti
            e = b["eski_i"]
            i = (e if e < n else 0) if yon > 0 else (e - 1) % n
            b["eski_i"] = -1
        elif b["i"] < 0:                              # ilk arama: açık sayfadan başla
            if yon > 0:
                i = next((j for j, h in enumerate(liste) if h[0] >= self.aktif), 0)
            else:
                i = next((j for j in range(n - 1, -1, -1) if liste[j][0] <= self.aktif), n - 1)
        else:
            i = (b["i"] + yon) % n
        self._arama_sec(b, i)

    def _arama_sec(self, b, i):
        """Bulunanlardan i. sırayı gösterir (sayfasına gider, işaretler, listede seçer)."""
        b["i"] = i
        s, kutu = b["liste"][i][:2]
        if s != self.aktif:
            self.sayfaya_git(s)
        else:
            self._arama_vurgula()
        self._goster(kutu)
        tanima = (_t("  ·  ≈ taranmış sayfada yazı tanımayla bulundu (değiştirilemez)")
                  if b["liste"][i][2] == "ocr" else "")
        self._ara.yaz(_t('{0} / {1} bulundu  ·  sayfa {2}{3}').format(i + 1, len(b['liste']), s + 1, tanima))
        self._ara.liste_goster(b)

    def ara_listeden(self, i):
        """Ara penceresindeki listeden bir satır seçildi."""
        if self.doc is None or self._ara is None or self._suruklemede():
            return
        b = self._arama_listesi()
        if b is not None and 0 <= i < len(b["liste"]):
            self._arama_sec(b, i)

    def _goster(self, kutu):
        """Bulunan yer ekranda görünmüyorsa sayfayı oraya kaydırır."""
        p = self.doc[self.aktif]
        x0, y0, x1, y1 = self.sayfadan_ekrana(kutu * p.rotation_matrix)
        t = self.tuval
        bolge = [float(v) for v in str(t.cget("scrollregion")).split()]
        if len(bolge) < 4:
            return
        tw, th = bolge[2] or 1, bolge[3] or 1
        ust, alt = t.canvasy(0), t.canvasy(t.winfo_height())
        if y0 < ust or y1 > alt:
            t.yview_moveto(max(0, (y0 - t.winfo_height() / 3) / th))
        sol, sag = t.canvasx(0), t.canvasx(t.winfo_width())
        if x0 < sol or x1 > sag:
            t.xview_moveto(max(0, (x0 - t.winfo_width() / 3) / tw))

    def _arama_vurgula(self):
        t = self.tuval
        t.delete("bulunan")
        b = self._bulunan
        if (self._ara is None or b is None or self.doc is None
                or b["anahtar"][1:] != (self._belge_no, self.durum_no)):
            return
        p = self.doc[self.aktif]
        for j, (s, kutu, *_) in enumerate(b["liste"]):
            if s != self.aktif:
                continue
            x0, y0, x1, y1 = self.sayfadan_ekrana(kutu * p.rotation_matrix)
            if j == b["i"]:
                t.create_rectangle(x0 - 3, y0 - 3, x1 + 3, y1 + 3, outline="#EA580C", width=3,
                                   tags="bulunan")
            else:
                t.create_rectangle(x0 - 1, y0 - 1, x1 + 1, y1 + 1, outline="#F59E0B", width=1,
                                   tags="bulunan")

    def _degistir_uygula(self, bulunanlar):
        """Bulunan yerleri penceredeki 'Yerine' yazısıyla değiştirir (tek Geri Al adımı).
        (değiştirilen yer sayısı, değiştirilemeyen yer sayısı) döner."""
        desen = arama_deseni(self._ara.aranan.get())
        yeni = self._ara.yeni.get()
        gruplar, olmayan, yazilar, eklenenler = {}, 0, {}, {}
        for s, kutu, kaynak, *_ in bulunanlar:
            if kaynak == "ocr":                 # taranmış sayfa: yazı değil resim
                olmayan += 1
                continue
            if kaynak is not None:              # eklenen / önceden değiştirilen yazı
                eklenenler.setdefault(kaynak[0], set()).add(kaynak[1])
                continue
            if s not in yazilar:
                yazilar[s] = sayfa_yazilari(self.doc[s])
            parca = noktadaki_yazi(yazilar[s], pymupdf.Point((kutu.x0 + kutu.x1) / 2,
                                                             (kutu.y0 + kutu.y1) / 2))
            if parca is None or not desen.search(parca["metin"]):
                olmayan += 1                    # eğik yazı ya da iki parçaya bölünmüş yazı
                continue
            gruplar.setdefault((s, id(parca)), (s, parca, []))[2].append(kutu)
        if not gruplar and not eklenenler:
            return 0, olmayan
        self.kayit_noktasi()
        sayi = 0
        for kimlik, secilen in eklenenler.items():
            n = self._nesne(kimlik)
            if n is None:
                continue
            metin = _secilenleri_degistir(n["metin"], desen, yeni, secilen)
            if metin.strip():
                yazi_metnini_degistir(n, metin, n["boyut"], n["renk"], n["font"])
            else:
                self.nesneler.remove(n)
            sayi += len(secilen)
        for s, parca, kutular in gruplar.values():
            metin = parcada_degistir(parca, desen, yeni, kutular)
            p = self.doc[s]
            ustunu_kapat(p, parca["rect"], arka_plan_rengi(p, parca["rect"]))
            if metin.strip():
                n = parca_nesnesi(parca, metin, parca["boyut"], parca["renk"], parca["kalin"],
                                  sayi_gibi_mi(parca["metin"]))
                self._nesne_ekle(n, sayfa=s, sec=False)
            sayi += len(kutular)
        self.secili_nesne = None
        self._yeni_durum()
        self.tumunu_ciz()
        return sayi, olmayan

    def arama_degistir_bir(self):
        if self.doc is None or self._ara is None or self._suruklemede():
            return
        b = self._bulunan
        if (b is None or b["i"] < 0
                or b["anahtar"] != (self._ara.aranan.get(), self._belge_no, self.durum_no)):
            self.ara_git(1)               # önce neyin değişeceği görünsün
            return
        i = b["i"]
        if b["liste"][i][2] == "ocr":
            self._ara.yaz(_t("Bu yer taranmış sayfada (resim): değiştirilemez. Sonrakine geçmek "
                          "için Sonraki'ye basın."), "uyari")
            return
        sayi, _ = self._degistir_uygula([b["liste"][i]])
        if not sayi:
            self._ara.yaz(_t("Bu yer değiştirilemedi (eğik ya da bölünmüş yazı). Sonrakine "
                          "geçmek için Sonraki'ye basın."), "uyari")
            return
        self._bulunan = {"anahtar": None, "liste": [], "i": -1, "eski_i": i}
        self.ipucu_yaz(_t("✔  1 yer değiştirildi. Beğenmezseniz Geri Al (Ctrl+Z)."), "tamam")
        self.ara_git(1)

    def arama_degistir_hepsi(self):
        if self.doc is None or self._ara is None or self._suruklemede():
            return
        b = self._arama_listesi()
        if b is None:
            return
        aranan, yeni, n = self._ara.aranan.get(), self._ara.yeni.get(), len(b["liste"])
        ne = _t('“{0}” ile değiştirilecek').format(yeni) if yeni else _t("silinecek (Yerine boş)")
        if not messagebox.askyesno(_t("Tümünü Değiştir"), _t('“{0}” {1} yerde {2}.\n\nDevam edilsin mi? (Geri Al ile geri alınabilir.)').format(aranan, n, ne),
                                   parent=self._ara.p):
            return
        sayi, olmayan = self._degistir_uygula(b["liste"])
        self._bulunan = None
        self._ara.liste_temizle()
        tarali = sum(1 for h in b["liste"] if h[2] == "ocr")
        ek = (_t('  {0} yer değiştirilemedi (').format(olmayan)
              + (_t("taranmış sayfada") if tarali == olmayan else _t("eğik, bölünmüş ya da taranmış "
                 "sayfadaki yazı")) + ")." if olmayan else "")
        if sayi:
            self._ara.yaz(_t('✔  {0} yer değiştirildi.{1}').format(sayi, ek), "tamam" if not olmayan else "uyari")
            self.ipucu_yaz(_t('✔  {0} yer değiştirildi. Beğenmezseniz Geri Al (Ctrl+Z).').format(sayi),
                           "tamam")
        else:
            self._ara.yaz(_t('Hiçbir yer değiştirilemedi.{0}').format(ek), "uyari")

    # ------------------------------------------------------------ sayfa işleri
    def _secim(self):
        return sorted(self.secili) or [self.aktif]

    def dondur(self, derece):
        if self.doc is None:
            return
        self.kayit_noktasi()
        sec = self._secim()
        sayfalari_dondur(self.doc, sec, derece)
        self._degisti()
        self.ipucu_yaz(_t('✔  {0} sayfa döndürüldü.').format(len(sec)), "tamam")

    def sil(self):
        if self.doc is None:
            return
        sec = self._secim()
        if len(sec) >= len(self.doc):
            messagebox.showwarning(_t("Silinemez"), _t("Bütün sayfalar silinemez; PDF'te en az bir "
                                   "sayfa kalmalı."), parent=self.root)
            return
        self.kayit_noktasi()
        sayfalari_sil(self.doc, sec)
        silinen = set(sec)
        self.nesneler = [n for n in self.nesneler if n["sayfa"] not in silinen]
        for n in self.nesneler:
            n["sayfa"] -= sum(1 for s in silinen if s < n["sayfa"])
        if self._nesne(self.secili_nesne) is None:
            self.secili_nesne = None
        self.aktif = min(sec[0], len(self.doc) - 1)
        self.secili = {self.aktif}
        self._degisti()
        no = ", ".join(str(i + 1) for i in sec)
        self.ipucu_yaz(_t("✔  Silindi: sayfa {0}. Yanlışlıkla sildiyseniz Geri Al'a basın.").format(no),
                       "tamam")

    def tasi(self, yon):
        if self.doc is None:
            return
        sec = self._secim()
        if (yon < 0 and sec[0] == 0) or (yon > 0 and sec[-1] == len(self.doc) - 1):
            return
        self.kayit_noktasi()
        yeni, sira = sayfalari_tasi(self.doc, sec, yon)
        eskiden_yeniye = {eski: yeni_ for yeni_, eski in enumerate(sira)}
        for n in self.nesneler:
            n["sayfa"] = eskiden_yeniye[n["sayfa"]]
        self.secili = set(yeni)
        self.aktif = yeni[0] if yon < 0 else yeni[-1]
        self._degisti()

    def ayir(self):
        if self.doc is None:
            return
        sec = self._secim()
        w = tk.Toplevel(self.root)
        w.title(_t("Ayır"))
        w.configure(bg=BG)
        w.resizable(False, False)
        w.transient(self.root)
        ic = tk.Frame(w, bg=BG, padx=20, pady=16)
        ic.pack()
        tk.Label(ic, text=_t("PDF nasıl ayrılsın?"), font=(F, 11, "bold"), bg=BG,
                 fg=YAZI).pack(anchor="w", pady=(0, 10))
        secim = tk.StringVar(value="secili" if len(sec) < len(self.doc) else "her")
        no = ", ".join(str(i + 1) for i in sec) if len(sec) <= 12 else _t('{0} sayfa').format(len(sec))
        tk.Radiobutton(ic, text=_t('Seçili sayfaları ({0}) yeni bir PDF olarak kaydet').format(no),
                       variable=secim, value="secili", font=(F, 9), bg=BG,
                       activebackground=BG).pack(anchor="w")
        tk.Radiobutton(ic, text=_t('Her sayfayı ayrı bir PDF yap ({0} dosya)').format(len(self.doc)),
                       variable=secim, value="her", font=(F, 9), bg=BG,
                       activebackground=BG).pack(anchor="w")
        tk.Label(ic, text=_t("Açık belge değişmez; yeni dosyalar oluşturulur."), font=(F, 8),
                 bg=BG, fg=SOLUK).pack(anchor="w", pady=(8, 0))
        sonuc = {}

        def tamam():
            sonuc["v"] = secim.get()
            w.destroy()
        d = tk.Frame(ic, bg=BG)
        d.pack(fill="x", pady=(14, 0))
        tk.Button(d, text=_t("Vazgeç"), font=(F, 9), relief="solid", bd=1, bg=BG, padx=12,
                  command=w.destroy).pack(side="right")
        tk.Button(d, text=_t("Devam"), font=(F, 9, "bold"), bg=YAZI, fg="white", relief="flat",
                  bd=0, padx=16, pady=4, command=tamam).pack(side="right", padx=(0, 8))
        w.bind("<Escape>", lambda e: w.destroy())
        w.update_idletasks()
        w.geometry(f"+{self.root.winfo_rootx() + 260}+{self.root.winfo_rooty() + 160}")
        w.grab_set()
        w.wait_window()
        if sonuc.get("v") == "secili":
            self.ayir_secili(sec)
        elif sonuc.get("v") == "her":
            self.ayir_her_sayfa()

    def ayir_secili(self, sec):
        yeni = nesneli_kopya(self.doc, self.nesneler, sec)
        ek = _t('sayfa {0}').format(sec[0] + 1) if len(sec) == 1 else (
            _t('sayfa {0}-{1}').format(sec[0] + 1, sec[-1] + 1) if sec == list(range(sec[0], sec[-1] + 1))
            else _t("seçili sayfalar"))
        hedef = self.farkli_kaydet_sor(ek=ek, baslik=_t("Seçili sayfaları kaydet"))
        if hedef and self._dosyaya_yaz(yeni, hedef):
            self._kaydedildi_goster(hedef)
        yeni.close()

    def ayir_her_sayfa(self):
        klasor = filedialog.askdirectory(parent=self.root, title=_t("Sayfalar hangi klasöre "
                                         "kaydedilsin?"), initialdir=os.path.dirname(self.dosya))
        if not klasor:
            return
        temel = os.path.splitext(os.path.basename(self.dosya))[0]
        basamak = len(str(len(self.doc)))
        yollar = [os.path.join(klasor, f"{temel} - sayfa {str(i + 1).zfill(basamak)}.pdf")
                  for i in range(len(self.doc))]
        if any(self._kaynak_mi(y) for y in yollar):
            messagebox.showwarning(_t("Orijinal korunuyor"), _t("Bu adlardan biri orijinal PDF ile "
                                   "aynı. Başka bir klasör seçin."), parent=self.root)
            return
        var_olan = [y for y in yollar if os.path.exists(y)]
        if var_olan and not messagebox.askyesno(
                _t("Dosyalar zaten var"), _t('Bu klasörde {0} dosya aynı adla zaten var (ör. {1}).\n\nÜstlerine yazılsın mı?').format(len(var_olan), os.path.basename(var_olan[0])),
                icon="warning", parent=self.root):
            return
        for i, y in enumerate(yollar):
            yeni = nesneli_kopya(self.doc, self.nesneler, [i])
            ok = self._dosyaya_yaz(yeni, y)
            yeni.close()
            if not ok:
                return
        self._kaydedildi_goster(yollar[0], _t('✔  {0} sayfa ayrı ayrı kaydedildi: {1}').format(len(yollar), klasor))

    # ------------------------------------------------------------ diğer
    def hakkinda(self):
        messagebox.showinfo(
            _t("Hakkında"),
            _t("{0}\nSürüm {1}  ({2})\n\nGeliştiren: {3}\n\nPDF'te yazı değiştirme, yazı ekleme, kaşe-imza basma; sayfaları birleştirme, ayırma, silme, döndürme ve sıralama.\n\nOrijinal PDF hiçbir zaman değişmez.\n\nSürüm geçmişi: DEGISIKLIKLER.md\n\nLisans: AGPL-3.0 (açık kaynak)\nKaynak kodu: github.com/kaanberktirpann-arch/simple-pdf-editor").format(_t(PROGRAM), VERSION, SURUM_TARIHI, GELISTIREN), parent=self.root)

    def calistir(self):
        self.sayfayi_ciz()
        self.root.mainloop()


if __name__ == "__main__":
    try:
        uyg = Uygulama(sys.argv[1:])
    except Exception:
        hata_yaz("Program açılırken", dosyalar=[a for a in sys.argv[1:] if os.path.isfile(a)])
        try:
            messagebox.showerror(_t(PROGRAM), _t("Program açılamadı. Ayrıntılar hata kaydına "
                                 "yazıldı:\n") + hata_dosyasi())
        except Exception:
            pass
        sys.exit(1)
    uyg.calistir()
