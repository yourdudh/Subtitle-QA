#!/usr/bin/env python3
"""Gabung still (frames/uji/*.jpg) jadi satu lembar kontak untuk dicek mata: python alat/lembar_kontak.py frames/uji kerja/kontak.jpg [--kolom 4]"""
import argparse, glob, os, sys
from PIL import Image, ImageDraw


def main():
    ap = argparse.ArgumentParser(description="Lembar kontak still")
    ap.add_argument("folder"); ap.add_argument("out"); ap.add_argument("--kolom", type=int, default=4); ap.add_argument("--lebar", type=int, default=270)
    a = ap.parse_args()
    fs = sorted(glob.glob(os.path.join(a.folder, "*.jpg")) + glob.glob(os.path.join(a.folder, "*.png")))
    if not fs:
        sys.exit(f"tidak ada gambar di {a.folder}")
    im0 = Image.open(fs[0])
    w = a.lebar; h = int(w * im0.height / im0.width)
    bar = (len(fs) + a.kolom - 1) // a.kolom
    lembar = Image.new("RGB", (w * a.kolom, h * bar), (18, 18, 18))
    for i, f in enumerate(fs):
        t = Image.open(f).convert("RGB").resize((w, h), Image.LANCZOS)
        d = ImageDraw.Draw(t); d.text((6, 6), os.path.splitext(os.path.basename(f))[0], fill=(255, 230, 0))
        lembar.paste(t, ((i % a.kolom) * w, (i // a.kolom) * h))
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
    lembar.save(a.out, quality=88)
    print(f"{len(fs)} still -> {a.out}")


if __name__ == "__main__":
    main()
