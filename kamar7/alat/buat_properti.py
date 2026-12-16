"""Gambar properti kertas untuk seri Kamar Keenam (cairo): denah asrama (Part 3) & punggung foto tua (Part 3-4).
Pakai: python alat/buat_properti.py <folder_keluar>
Menulis denah_asrama.png (1600x1140, kertas 0,42 x 0,30 m) dan foto_punggung.png (700x480, foto 0,13 x 0,09 m).
Huruf dibuat besar & tebal: di layar HP denah hanya ±400 px lebar."""
import math
import os
import random
import sys

import cairocffi as cairo


def _kertas(cr, w, h, dasar, seed, noda=6):
    rnd = random.Random(seed)
    cr.set_source_rgb(*dasar)
    cr.paint()
    # serat & bintik
    for _ in range(int(w * h / 900)):
        x, y = rnd.uniform(0, w), rnd.uniform(0, h)
        g = rnd.uniform(-0.06, 0.05)
        cr.set_source_rgba(dasar[0] + g, dasar[1] + g, dasar[2] + g * 1.2, 0.5)
        cr.rectangle(x, y, rnd.uniform(1, 3), rnd.uniform(1, 2))
        cr.fill()
    # noda air kecokelatan
    for _ in range(noda):
        x, y, r = rnd.uniform(0, w), rnd.uniform(0, h), rnd.uniform(w * 0.04, w * 0.14)
        pat = cairo.RadialGradient(x, y, r * 0.2, x, y, r)
        pat.add_color_stop_rgba(0, 0.45, 0.33, 0.15, 0.0)
        pat.add_color_stop_rgba(0.85, 0.45, 0.33, 0.15, 0.10)
        pat.add_color_stop_rgba(1, 0.40, 0.28, 0.12, 0.0)
        cr.set_source(pat)
        cr.arc(x, y, r, 0, 2 * math.pi)
        cr.fill()
    # tepi menguning
    for (x0, y0, x1, y1) in ((0, 0, w * 0.08, 0), (w, 0, w * 0.92, 0), (0, 0, 0, h * 0.1), (0, h, 0, h * 0.9)):
        pat = cairo.LinearGradient(x0, y0, x1, y1)
        pat.add_color_stop_rgba(0, 0.42, 0.30, 0.12, 0.35)
        pat.add_color_stop_rgba(1, 0.42, 0.30, 0.12, 0.0)
        cr.set_source(pat)
        cr.paint()


def _teks(cr, s, x, y, uk, warna, tebal=True, tengah=True, font="DejaVu Sans Mono", miring=0.0):
    cr.save()
    cr.select_font_face(font, cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD if tebal else cairo.FONT_WEIGHT_NORMAL)
    cr.set_font_size(uk)
    xb, yb, tw, th, _, _ = cr.text_extents(s)
    cr.translate(x, y)
    cr.rotate(math.radians(miring))
    cr.move_to(-tw / 2 - xb if tengah else 0, th / 2 if tengah else 0)
    cr.set_source_rgba(*warna)
    cr.show_text(s)
    cr.restore()


def denah(path):
    W, H = 1600, 1140
    sf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    cr = cairo.Context(sf)
    _kertas(cr, W, H, (0.90, 0.86, 0.74), 7)
    tinta = (0.13, 0.20, 0.42, 0.92)
    cr.set_line_join(cairo.LINE_JOIN_MITER)
    _teks(cr, "DENAH RESMI ASRAMA", W / 2, 80, 70, tinta)
    _teks(cr, "GEDUNG B  -  LANTAI 1", W / 2, 150, 40, tinta, tebal=False)
    # lorong
    x0, x1, ly0, ly1 = 130, 1470, 560, 680
    cr.set_source_rgba(*tinta)
    cr.set_line_width(7)
    cr.rectangle(x0, 240, x1 - x0, 820)
    cr.stroke()
    cr.set_line_width(4)
    cr.move_to(x0, ly0); cr.line_to(x1, ly0)
    cr.move_to(x0, ly1); cr.line_to(x1, ly1)
    cr.stroke()
    _teks(cr, "LORONG", (x0 + x1) / 2 - 330, (ly0 + ly1) / 2, 44, tinta)
    lebar = (x1 - x0) / 5
    atas = [1, 3, 5, 7, 9]
    bawah = [2, 4, None, 8, 10]   # kamar 6 tidak ada: area gedung lama
    for i in range(5):
        xa = x0 + i * lebar
        for (ya, yb_, nomor) in ((240, ly0, atas[i]), (ly1, 1060, bawah[i])):
            if nomor is None:
                # arsir: gedung lama bekas kebakaran
                cr.save()
                cr.rectangle(xa, ya, lebar, yb_ - ya)
                cr.clip()
                cr.set_source_rgba(0.13, 0.20, 0.42, 0.55)
                cr.set_line_width(5)
                for k in range(-20, 40):
                    cr.move_to(xa + k * 22, ya)
                    cr.line_to(xa + k * 22 - (yb_ - ya), yb_)
                cr.stroke()
                cr.restore()
                cr.set_source_rgba(0.90, 0.86, 0.74, 0.92)
                cr.rectangle(xa + 20, ya + 95, lebar - 40, 200)
                cr.fill()
                _teks(cr, "GEDUNG LAMA", xa + lebar / 2, ya + 135, 36, tinta)
                _teks(cr, "TERBAKAR", xa + lebar / 2, ya + 190, 36, tinta)
                _teks(cr, "DITUTUP", xa + lebar / 2, ya + 245, 36, tinta)
                continue
            cr.set_source_rgba(*tinta)
            cr.set_line_width(5)
            cr.rectangle(xa, ya, lebar, yb_ - ya)
            cr.stroke()
            _teks(cr, str(nomor), xa + lebar / 2, (ya + yb_) / 2, 120, tinta)
            # bukaan pintu
            cr.set_source_rgb(0.90, 0.86, 0.74)
            yp = yb_ if ya < ly0 else ya
            cr.rectangle(xa + lebar * 0.62, yp - 5, 60, 10)
            cr.fill()
    # lingkaran pulpen merah Siska + tanda tanya
    merah = (0.72, 0.08, 0.08, 0.9)
    cr.set_source_rgba(*merah)
    cr.set_line_width(9)
    cx, cy = x0 + 2.5 * lebar, (ly1 + 1060) / 2
    for k in range(2):
        cr.new_path()
        cr.save()
        cr.translate(cx + k * 6, cy - k * 4)
        cr.scale(lebar * 0.62, 230)
        cr.arc(0, 0, 1, math.radians(-80 + k * 12), math.radians(275 + k * 10))
        cr.restore()
        cr.stroke()
    _teks(cr, "6 ?", cx + lebar * 0.80, cy - 190, 110, merah, font="DejaVu Serif", miring=-8)
    # cap arsip pudar
    cr.new_path()
    cr.set_source_rgba(0.55, 0.12, 0.14, 0.35)
    cr.set_line_width(6)
    cr.arc(1350, 150, 85, 0, 2 * math.pi)
    cr.stroke()
    _teks(cr, "ARSIP", 1350, 130, 34, (0.55, 0.12, 0.14, 0.40))
    _teks(cr, "1998", 1350, 175, 34, (0.55, 0.12, 0.14, 0.40))
    # lipatan kertas (kertas dilipat empat)
    for (a, b, c, d) in ((W / 2, 0, W / 2, H), (0, H / 2, W, H / 2)):
        cr.set_source_rgba(0.35, 0.28, 0.16, 0.25)
        cr.set_line_width(5)
        cr.move_to(a, b); cr.line_to(c, d); cr.stroke()
        cr.set_source_rgba(1, 1, 0.95, 0.25)
        cr.set_line_width(3)
        cr.move_to(a + 4, b + 4); cr.line_to(c + 4, d + 4); cr.stroke()
    sf.write_to_png(path)


def foto_punggung(path):
    W, H = 700, 480
    sf = cairo.ImageSurface(cairo.FORMAT_RGB24, W, H)
    cr = cairo.Context(sf)
    _kertas(cr, W, H, (0.80, 0.75, 0.62), 21, noda=4)
    # pensil pudar: tanggal di pojok (teks merah peringatan baru dibaca di Part 4)
    _teks(cr, "2006", 120, 70, 46, (0.30, 0.28, 0.26, 0.45), tebal=False, font="DejaVu Serif", miring=-4)
    cr.set_source_rgba(0.25, 0.2, 0.15, 0.5)
    cr.set_line_width(6)
    cr.rectangle(3, 3, W - 6, H - 6)
    cr.stroke()
    sf.write_to_png(path)


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "aset/properti"
    os.makedirs(out, exist_ok=True)
    denah(os.path.join(out, "denah_asrama.png"))
    foto_punggung(os.path.join(out, "foto_punggung.png"))
    print("properti ->", out)
