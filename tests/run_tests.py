"""Bütün testleri sırayla çalıştırır ve sonucu özetler.

Kullanım (proje klasöründe):   python tests/run_tests.py
Sadece biri:                    python tests/run_tests.py genel
Windows gerekir (program Windows'a özel). Testler programın kopyası olan örnek PDF'lerle
çalışır; çıktılar (PDF, ekran resmi) %TEMP%\\pdf-editor-tests klasörüne yazılır.
Test penceresi ekranın dışında açılır (ekran resimleri o zaman siyah çıkar; pencereyi ekranda
açıp resimlere bakmak için PDF_TEST_GORUNUR=1). "Gerçek pencere" adımında Windows'un kaydetme
penceresi bir an görünür.
İsteğe bağlı: PDF_TEST_BELGELERI=<klasör> verilirse oradaki PDF'lerin kopyalarıyla da denenir.
"""
import os, re, subprocess, sys, time

KLASOR = os.path.dirname(os.path.abspath(__file__))
TESTLER = [                                  # (ad, dosya, argümanlar)
    ("birim", "birim_test.py", []),
    ("genel", "genel_test.py", ["tr"]),
    ("genel-en", "genel_test.py", ["en"]),
    ("ek", "ek_test.py", []),
    ("imza", "imza_test.py", []),
    ("logo", "logo_test.py", []),
    ("logolu", "logo_test.py", ["logolu"]),
    ("dil", "dil_test.py", []),
]


def main():
    secilen = sys.argv[1:]
    ortam = dict(os.environ, PYTHONIOENCODING="utf-8")
    ozet, hepsi_tamam = [], True
    for ad, dosya, arg in TESTLER:
        if secilen and ad not in secilen:
            continue
        print(f"\n######## {ad}", flush=True)
        bas = time.time()
        try:
            c = subprocess.run([sys.executable, os.path.join(KLASOR, dosya)] + arg, env=ortam,
                               capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=900)
            cikti = c.stdout + c.stderr
        except subprocess.TimeoutExpired:
            cikti = "ZAMAN AŞIMI (15 dk)"
        kalanlar = [s for s in cikti.splitlines() if s.startswith("KALDI")]
        atlananlar = [s for s in cikti.splitlines() if s.startswith("ATLANDI")]
        for s in kalanlar + atlananlar:     # ATLANDI: bu bilgisayarda denenemedi (ör. ekran dar)
            print("  " + s)
        m = re.search(r"=== (\d+) / (\d+) geçti ===", cikti)
        if m and m.group(1) == m.group(2) and not kalanlar:
            durum = f"{m.group(1)}/{m.group(2)}" + (f", {len(atlananlar)} atlandı / skipped" if atlananlar else "")
        else:
            hepsi_tamam = False
            durum = f"{m.group(1)}/{m.group(2)}" if m else "ÇÖKTÜ"
            if not m:
                print("\n".join(cikti.strip().splitlines()[-15:]))
        sure = time.time() - bas
        print(f"  → {durum}  ({sure:.0f} sn)", flush=True)
        ozet.append((ad, durum))
    print("\n======== ÖZET / SUMMARY")
    for ad, durum in ozet:
        print(f"  {ad:10} {durum}")
    print("  HEPSİ GEÇTİ / ALL PASSED" if hepsi_tamam else "  KALAN VAR / SOME FAILED")
    return 0 if hepsi_tamam else 1


if __name__ == "__main__":
    sys.exit(main())
