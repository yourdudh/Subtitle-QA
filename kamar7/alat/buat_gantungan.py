#!/usr/bin/env python3
"""Tekstur gantungan kunci kayu Part 2 (dibaca dekat di d20):
ukiran lama "Raka. Kamar 7. 1986" (dalam, gelap, bertepi terang) + goresan baru "Raka. Kamar 7. 2026" (tipis, kayu segar
lebih terang) dengan huruf R miring ke kiri. Font OFL: NationalPark (ukiran), NothingYouCouldDo (goresan tangan).
Pakai: python3 alat/buat_gantungan.py aset/properti/gantungan_kayu_p2.png
"""
import random, sys, os
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

W, H = 1024, 492
FD = os.path.join(os.path.dirname(__file__), "..", "aset", "fonts")
rnd = random.Random(7)

# kayu: dasar coklat, serat horizontal bergelombang, sedikit kotor di tepi
img = Image.new("RGB", (W, H), (112, 74, 44))
d = ImageDraw.Draw(img)
for i in range(260):
    y = rnd.uniform(0, H); a = rnd.uniform(-6, 6); g = rnd.randint(-22, 14)
    c = (112 + g, 74 + int(g * 0.8), 44 + int(g * 0.6))
    pts = [(x, y + a * __import__("math").sin(x / rnd.uniform(60, 180) + i)) for x in range(0, W + 16, 16)]
    d.line(pts, fill=c, width=rnd.choice((1, 1, 2, 3)))
img = img.filter(ImageFilter.GaussianBlur(1.2))
tepi = Image.new("L", (W, H), 0); dt = ImageDraw.Draw(tepi)
dt.rounded_rectangle((18, 18, W - 18, H - 18), 40, fill=255)
tepi = tepi.filter(ImageFilter.GaussianBlur(28))
img = Image.composite(img, Image.new("RGB", (W, H), (58, 36, 20)), tepi)

# ukiran lama: alur gelap + tepi bawah terang (cahaya jatuh dari atas)
fu = ImageFont.truetype(os.path.join(FD, "NationalPark-Bold.ttf"), 92)
teks = "Raka. Kamar 7. 1986"
tw = d.textlength(teks, font=fu)
x0, y0 = (W - tw) / 2, 70
for dx, dy, c in ((0, 3, (150, 108, 70)), (0, 0, (44, 26, 14))):
    lap = Image.new("L", (W, H), 0)
    ImageDraw.Draw(lap).text((x0 + dx, y0 + dy), teks, font=fu, fill=255)
    lap = lap.filter(ImageFilter.GaussianBlur(0.8))
    img = Image.composite(Image.new("RGB", (W, H), c), img, lap)

# goresan baru: kayu segar terang, garis tipis, sedikit goyang; R dimiringkan ke kiri
fg = ImageFont.truetype(os.path.join(FD, "NothingYouCouldDo-Regular.ttf"), 80)
gores = Image.new("L", (W, H), 0)
lapR = Image.new("L", (220, 220), 0)
ImageDraw.Draw(lapR).text((60, 20), "R", font=fg, fill=255, stroke_width=1, stroke_fill=255)
lapR = lapR.transform(lapR.size, Image.AFFINE, (1, -0.5, 70, 0, 1, 0), Image.BICUBIC)  # miring ke kiri
sisa = "aka. Kamar 7. 2026"
tw2 = 60 + d.textlength(sisa, font=fg)
gx, gy = (W - tw2) / 2 + 20, 255
gores.paste(lapR, (int(gx - 60), int(gy - 20)), lapR)
ImageDraw.Draw(gores).text((gx + 22, gy), sisa, font=fg, fill=255, stroke_width=1, stroke_fill=255)
for _ in range(14):  # bekas ujung benda tajam meleset
    x = rnd.uniform(gx, gx + tw2); y = rnd.uniform(gy + 30, gy + 120)
    ImageDraw.Draw(gores).line((x, y, x + rnd.uniform(-30, 30), y + rnd.uniform(-6, 6)), fill=150, width=1)
bayang = ImageChops.offset(gores, 1, 2).filter(ImageFilter.GaussianBlur(1))
img = Image.composite(Image.new("RGB", (W, H), (62, 38, 20)), img, bayang.point(lambda v: v * 0.7))
img = Image.composite(Image.new("RGB", (W, H), (214, 178, 128)), img, gores.filter(ImageFilter.GaussianBlur(0.5)))
img.save(sys.argv[1] if len(sys.argv) > 1 else "gantungan_kayu_p2.png")
print("->", sys.argv[1:] or "gantungan_kayu_p2.png")
