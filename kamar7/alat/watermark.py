#!/usr/bin/env python3
"""Tempel watermark kecil di tengah frame.

Pakai:
  python alat/watermark.py <masuk.png ...> --out <folder> [--teks @Kubo] [--ukuran 0.035] [--opasitas 0.45]
Ukuran = tinggi huruf relatif ke lebar frame. Untuk video, filter ffmpeg yang setara ada di --ffmpeg (cetak saja).
"""
import argparse, os
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("masuk", nargs="+")
ap.add_argument("--out", required=True)
ap.add_argument("--teks", default="@Kubo")
ap.add_argument("--ukuran", type=float, default=0.035)
ap.add_argument("--opasitas", type=float, default=0.15)
ap.add_argument("--turun", type=float, default=0.14, help="geser ke bawah dari tengah, relatif tinggi frame")
ap.add_argument("--font", default=os.path.join(os.path.dirname(__file__), "..", "aset", "fonts", "Inter-ExtraBold.otf"))
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
for p in A.masuk:
    im = Image.open(p).convert("RGBA")
    w, h = im.size
    f = ImageFont.truetype(A.font, max(10, int(w * A.ukuran)))
    lap = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lap)
    x0, y0, x1, y1 = d.textbbox((0, 0), A.teks, font=f)
    x, y = (w - (x1 - x0)) / 2 - x0, (h - (y1 - y0)) / 2 - y0 + h * A.turun
    a = int(255 * A.opasitas)
    d.text((x + 2, y + 2), A.teks, font=f, fill=(0, 0, 0, int(a * 0.4)))  # bayangan tipis supaya terbaca di latar terang
    d.text((x, y), A.teks, font=f, fill=(255, 255, 255, a))
    hasil = Image.alpha_composite(im, lap).convert("RGB")
    tujuan = os.path.join(A.out, os.path.splitext(os.path.basename(p))[0] + ".png")
    hasil.save(tujuan)
    print("watermark ->", tujuan)
