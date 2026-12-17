#!/usr/bin/env python3
"""Ubah frame render f_0000.png jadi f0000.jpg untuk rakit_video.py, sekaligus tempel watermark kecil di tengah
(sama dengan alat/watermark.py: @Kubo, opasitas 0.15, turun 0.14). Frame yang sudah dibuat dilewati.
Pakai:
  python alat/siapkan_frame.py frames_p1/penuh frames_p1/jpg [--sampai 399] [--teks @Kubo]
"""
import argparse, glob, os
from PIL import Image, ImageDraw, ImageFont

ap = argparse.ArgumentParser()
ap.add_argument("masuk"); ap.add_argument("out")
ap.add_argument("--dari", type=int, default=0); ap.add_argument("--sampai", type=int, default=10 ** 6)
ap.add_argument("--teks", default="@Kubo"); ap.add_argument("--ukuran", type=float, default=0.035)
ap.add_argument("--opasitas", type=float, default=0.15); ap.add_argument("--turun", type=float, default=0.14)
ap.add_argument("--label", default="", help='teks kecil di pojok kiri atas di awal video, mis. "Part 2"')
ap.add_argument("--label-detik", type=float, default=2.0); ap.add_argument("--fps", type=int, default=24)
ap.add_argument("--font", default=os.path.join(os.path.dirname(__file__), "..", "aset", "fonts", "Inter-ExtraBold.otf"))
A = ap.parse_args()
os.makedirs(A.out, exist_ok=True)
lap = None
n = 0
for p in sorted(glob.glob(os.path.join(A.masuk, "f_[0-9][0-9][0-9][0-9].png"))):
    i = int(os.path.basename(p)[2:6])
    if not (A.dari <= i <= A.sampai) or os.path.getsize(p) == 0:
        continue
    tujuan = os.path.join(A.out, f"f{i:04d}.jpg")
    if os.path.exists(tujuan):
        continue
    im = Image.open(p).convert("RGBA")
    if lap is None or lap.size != im.size:
        w, h = im.size
        f = ImageFont.truetype(A.font, max(10, int(w * A.ukuran)))
        lap = Image.new("RGBA", im.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(lap)
        x0, y0, x1, y1 = d.textbbox((0, 0), A.teks, font=f)
        x, y = (w - (x1 - x0)) / 2 - x0, (h - (y1 - y0)) / 2 - y0 + h * A.turun
        a = int(255 * A.opasitas)
        d.text((x + 2, y + 2), A.teks, font=f, fill=(0, 0, 0, int(a * 0.4)))
        d.text((x, y), A.teks, font=f, fill=(255, 255, 255, a))
    hasil = Image.alpha_composite(im, lap)
    t = i / A.fps
    if A.label and t < A.label_detik:  # label part: muncul penuh, memudar 0,4 dtk terakhir
        w, h = im.size
        alfa = min(1.0, (A.label_detik - t) / 0.4, t / 0.2 + 0.0001)
        fl = ImageFont.truetype(A.font, max(10, int(w * 0.045)))
        lb = Image.new("RGBA", im.size, (0, 0, 0, 0)); dl = ImageDraw.Draw(lb)
        x, y = int(w * 0.06), int(h * 0.09)
        dl.text((x + 2, y + 2), A.label, font=fl, fill=(0, 0, 0, int(150 * alfa)))
        dl.text((x, y), A.label, font=fl, fill=(255, 255, 255, int(230 * alfa)))
        hasil = Image.alpha_composite(hasil, lb)
    hasil.convert("RGB").save(tujuan, quality=95)
    n += 1
print(f"{n} frame -> {A.out}")
