#!/usr/bin/env python3
"""Gambar ulang stiker wajah (mata & mulut) ke aset/wajah/*.png. Cukup sekali; hasilnya sudah ikut di skill.

Pakai:  python alat/buat_wajah.py [--out aset/wajah] [--ukuran 512]
Butuh Pillow (pip install pillow). Blender sendiri tidak butuh Pillow: ia hanya memuat PNG hasilnya.

Tata letak: satu PNG 512x512 transparan menutup "kulit muka" (busur 100 derajat di depan kepala, tinggi 0,36 m).
Mata di sepertiga atas, mulut di bawah. File mata_*.png hanya berisi mata+alis, mulut_*.png hanya mulut, jadi
keduanya ditumpuk di kepala dan bisa diganti sendiri-sendiri (ekspresi, kedip, lip-sync).
"""
import argparse, math, os
from PIL import Image, ImageDraw

SS = 4  # supersampling


def kanvas(n):
    return Image.new("RGBA", (n * SS, n * SS), (0, 0, 0, 0))


def simpan(img, n, path):
    img.resize((n, n), Image.LANCZOS).save(path)


def P(n, x, y):
    return (x * n * SS, y * n * SS)


def oval(d, n, cx, cy, w, h, fill=(10, 10, 12, 255)):
    x0, y0 = P(n, cx - w / 2, cy - h / 2); x1, y1 = P(n, cx + w / 2, cy + h / 2)
    d.ellipse([x0, y0, x1, y1], fill=fill)


def garis(d, n, pts, tebal, fill=(10, 10, 12, 255)):
    q = [P(n, x, y) for x, y in pts]
    w = int(tebal * n * SS)
    d.line(q, fill=fill, width=w, joint="curve")
    r = w / 2
    for x, y in (q[0], q[-1]):
        d.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def busur(cx, cy, rx, ry, a0, a1, langkah=40):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / langkah)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / langkah))) for i in range(langkah + 1)]


EY, EX, EW, EH = 0.40, 0.155, 0.085, 0.165  # pusat mata (y), jarak dari tengah (x), lebar, tinggi


def mata(nama, n):
    img = kanvas(n); d = ImageDraw.Draw(img)
    kiri, kanan = 0.5 - EX, 0.5 + EX
    if nama in ("normal", "marah", "sedih", "takut", "fokus"):
        s = {"takut": 0.8, "fokus": 0.9}.get(nama, 1.0)
        for cx in (kiri, kanan):
            oval(d, n, cx, EY, EW * s, EH * s)
        if nama == "marah":
            garis(d, n, [(kiri - 0.07, EY - 0.15), (kiri + 0.06, EY - 0.09)], 0.035)
            garis(d, n, [(kanan + 0.07, EY - 0.15), (kanan - 0.06, EY - 0.09)], 0.035)
        if nama == "sedih":
            garis(d, n, [(kiri - 0.07, EY - 0.10), (kiri + 0.06, EY - 0.16)], 0.03)
            garis(d, n, [(kanan + 0.07, EY - 0.10), (kanan - 0.06, EY - 0.16)], 0.03)
        if nama == "takut":
            garis(d, n, busur(kiri, EY - 0.13, 0.06, 0.03, 200, 340), 0.025)
            garis(d, n, busur(kanan, EY - 0.13, 0.06, 0.03, 200, 340), 0.025)
        if nama == "fokus":
            garis(d, n, [(kiri - 0.07, EY - 0.11), (kiri + 0.06, EY - 0.11)], 0.03)
            garis(d, n, [(kanan + 0.07, EY - 0.11), (kanan - 0.06, EY - 0.11)], 0.03)
    elif nama == "kaget":
        for cx in (kiri, kanan):
            oval(d, n, cx, EY, EW * 1.35, EH * 1.25)
            oval(d, n, cx + 0.015, EY - 0.04, EW * 0.35, EH * 0.22, fill=(255, 255, 255, 255))
        garis(d, n, busur(kiri, EY - 0.17, 0.07, 0.03, 200, 340), 0.03)
        garis(d, n, busur(kanan, EY - 0.17, 0.07, 0.03, 200, 340), 0.03)
    elif nama == "kedip":
        for cx in (kiri, kanan):
            garis(d, n, busur(cx, EY - 0.01, EW * 0.65, 0.02, 10, 170), 0.03)
    elif nama == "setengah":  # frame antara saat berkedip: kelopak menutup separuh
        for cx in (kiri, kanan):
            oval(d, n, cx, EY, EW, EH)
        x0, y0 = P(n, 0.0, 0.0); x1, y1 = P(n, 1.0, EY + 0.01)
        d.rectangle([x0, y0, x1, y1], fill=(0, 0, 0, 0))
        for cx in (kiri, kanan):
            garis(d, n, [(cx - EW * 0.75, EY + 0.01), (cx + EW * 0.75, EY + 0.01)], 0.028)
    elif nama == "senang":
        for cx in (kiri, kanan):
            garis(d, n, busur(cx, EY + 0.03, EW * 0.7, 0.06, 190, 350), 0.035)
    elif nama in ("curiga", "sombong"):
        for cx in (kiri, kanan):
            oval(d, n, cx, EY + 0.02, EW, EH * 0.7)
        # kelopak menutup setengah atas mata (dihapus jadi transparan, lalu diberi garis kelopak)
        tutup = 0.0 if nama == "curiga" else 0.02
        x0, y0 = P(n, 0.0, 0.0); x1, y1 = P(n, 1.0, EY - 0.005 + tutup)
        d.rectangle([x0, y0, x1, y1], fill=(0, 0, 0, 0))
        for cx in (kiri, kanan):
            garis(d, n, [(cx - EW * 0.8, EY - 0.005 + tutup), (cx + EW * 0.8, EY - 0.005 + tutup)], 0.03)
        if nama == "curiga":
            garis(d, n, [(kiri - 0.07, EY - 0.08), (kiri + 0.06, EY - 0.06)], 0.03)
            garis(d, n, [(kanan + 0.07, EY - 0.11), (kanan - 0.06, EY - 0.09)], 0.03)
    return img


MY = 0.72  # pusat mulut (y)


def mulut(nama, n):
    img = kanvas(n); d = ImageDraw.Draw(img)
    hitam, merah, putih = (10, 10, 12, 255), (120, 20, 30, 255), (245, 245, 240, 255)
    if nama == "senyum":
        garis(d, n, busur(0.5, MY - 0.06, 0.16, 0.09, 25, 155), 0.035)
    elif nama == "datar":
        garis(d, n, [(0.42, MY), (0.58, MY)], 0.035)
    elif nama == "cemberut":
        garis(d, n, busur(0.5, MY + 0.07, 0.13, 0.06, 205, 335), 0.035)
    elif nama == "seringai":
        garis(d, n, [(0.40, MY + 0.01), (0.53, MY + 0.005)] + busur(0.58, MY - 0.03, 0.06, 0.04, 100, 20)[1:], 0.035)
    elif nama in ("buka_kecil", "o"):
        w, h = (0.09, 0.06) if nama == "buka_kecil" else (0.08, 0.10)
        oval(d, n, 0.5, MY, w + 0.03, h + 0.03, fill=hitam)
        oval(d, n, 0.5, MY + 0.005, w, h, fill=merah)
    elif nama == "buka_lebar":
        oval(d, n, 0.5, MY + 0.01, 0.22, 0.15, fill=hitam)
        oval(d, n, 0.5, MY + 0.03, 0.17, 0.09, fill=merah)
    elif nama in ("gigi", "teriak"):
        if nama == "gigi":
            x0, y0 = P(n, 0.36, MY - 0.035); x1, y1 = P(n, 0.64, MY + 0.04)
            d.rounded_rectangle([x0, y0, x1, y1], radius=int(0.03 * n * SS), fill=hitam)
            x0, y0 = P(n, 0.375, MY - 0.02); x1, y1 = P(n, 0.625, MY + 0.025)
            d.rounded_rectangle([x0, y0, x1, y1], radius=int(0.02 * n * SS), fill=putih)
            garis(d, n, [(0.375, MY + 0.003), (0.625, MY + 0.003)], 0.008)
        else:
            oval(d, n, 0.5, MY + 0.02, 0.26, 0.20, fill=hitam)
            oval(d, n, 0.5, MY + 0.06, 0.20, 0.10, fill=merah)
            x0, y0 = P(n, 0.40, MY - 0.07); x1, y1 = P(n, 0.60, MY - 0.035)
            d.rectangle([x0, y0, x1, y1], fill=putih)
    return img


MATA = ["normal", "kedip", "setengah", "marah", "sedih", "kaget", "takut", "senang", "curiga", "sombong", "fokus"]
MULUT = ["senyum", "datar", "cemberut", "seringai", "buka_kecil", "o", "buka_lebar", "gigi", "teriak"]


def main():
    ap = argparse.ArgumentParser(description="Gambar stiker wajah.")
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--out", default=os.path.join(here, "..", "aset", "wajah"))
    ap.add_argument("--ukuran", type=int, default=512)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    for m in MATA:
        simpan(mata(m, a.ukuran), a.ukuran, os.path.join(a.out, f"mata_{m}.png"))
    for m in MULUT:
        simpan(mulut(m, a.ukuran), a.ukuran, os.path.join(a.out, f"mulut_{m}.png"))
    # lembar contoh untuk dicek mata manusia
    n = 160
    lembar = Image.new("RGBA", (n * max(len(MATA), len(MULUT)), n * 2), (214, 170, 120, 255))
    for i, m in enumerate(MATA):
        lembar.alpha_composite(Image.open(os.path.join(a.out, f"mata_{m}.png")).resize((n, n)), (i * n, 0))
    for i, m in enumerate(MULUT):
        lembar.alpha_composite(Image.open(os.path.join(a.out, f"mulut_{m}.png")).resize((n, n)), (i * n, n))
    lembar.convert("RGB").save(os.path.join(a.out, "_lembar.jpg"), quality=90)
    print(f"{len(MATA)} mata + {len(MULUT)} mulut -> {a.out}")


if __name__ == "__main__":
    main()
