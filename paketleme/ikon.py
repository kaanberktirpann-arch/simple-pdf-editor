# PDF Düzenleyici - program simgesini (ikon.ico) çizer.
# Kullanım (proje klasöründe):  python paketleme\ikon.py
# Geliştiren: Kaan Tırpan
import os
from PIL import Image, ImageDraw, ImageFont

PROJE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ciz(n):
    s = n / 256
    im = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # sayfa
    d.rounded_rectangle([40 * s, 16 * s, 200 * s, 240 * s], radius=14 * s, fill="#FFFFFF",
                        outline="#C62828", width=max(1, int(10 * s)))
    d.rectangle([40 * s, 150 * s, 200 * s, 205 * s], fill="#C62828")
    try:
        f = ImageFont.truetype(r"C:\Windows\Fonts\arialbd.ttf", int(44 * s))
    except OSError:
        f = ImageFont.load_default()
    d.text((120 * s, 178 * s), "PDF", font=f, fill="white", anchor="mm")
    for y in (55, 80, 105):
        d.rectangle([62 * s, y * s, 170 * s, (y + 9) * s], fill="#9CA3AF")
    # kalem
    d.polygon([(150 * s, 236 * s), (232 * s, 120 * s), (250 * s, 134 * s), (168 * s, 250 * s),
               (146 * s, 254 * s)], fill="#2563EB")
    d.polygon([(146 * s, 254 * s), (150 * s, 236 * s), (168 * s, 250 * s)], fill="#1F2937")
    return im


if __name__ == "__main__":
    ciz(256).save(os.path.join(PROJE, "ikon.ico"),
                  sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    print("ikon.ico yazıldı")
