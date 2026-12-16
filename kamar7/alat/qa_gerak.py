#!/usr/bin/env python3
"""QA gerak: cari bagian yang membeku, lompatan patah-patah (pop), dan ritme potongan yang menyimpang dari gaya.

Pakai:  python alat/qa_gerak.py hasil/video.mp4 --timeline kerja/timeline.json
Cara kerja: video diperkecil ke lebar 120 px abu-abu, lalu beda rata-rata antar frame diukur.
- BEKU   : >= 0,5 dtk berturut-turut nyaris tanpa beda (gerak idle/kamera mati). Diam yang hidup tetap ada beda kecil.
- LOMPAT : di tengah shot ada beda jauh di atas tetangganya (pose meloncat, kamera menyentak, benda muncul tiba-tiba).
           Benturan yang disengaja (gebrak, tembakan, zoom kejut) wajar muncul di sini; cek apakah memang di situ.
- RITME  : rata-rata panjang shot dan potongan per menit dibanding patokan referensi (1,8-2,5 dtk untuk dialog/aksi).
Kode keluar 1 kalau ada BEKU atau LOMPAT yang tidak dekat isyarat benturan.
"""
import argparse, json, os, subprocess, sys
import numpy as np


def baca(video, lebar=120):
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                                      "-of", "json", video], capture_output=True, text=True).stdout)["streams"][0]
    w, h = info["width"], info["height"]
    tinggi = int(round(h * lebar / w / 2) * 2)
    num, den = info["r_frame_rate"].split("/")
    fps = float(num) / float(den)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", video, "-vf", f"scale={lebar}:{tinggi}", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, tinggi, lebar).astype(np.float32), fps


def main():
    ap = argparse.ArgumentParser(description="QA gerak video")
    ap.add_argument("video"); ap.add_argument("--timeline", default="kerja/timeline.json")
    a = ap.parse_args()
    fr, fps = baca(a.video)
    if len(fr) < 3:
        sys.exit("video terlalu pendek")
    beda = np.abs(np.diff(fr, axis=0)).mean(axis=(1, 2))  # beda[i] = frame i+1 vs i
    tl = json.load(open(a.timeline, encoding="utf-8")) if os.path.exists(a.timeline) else {}
    potong = sorted({round(s["mulai"] * fps) for s in tl.get("shot", [])} - {0})
    benturan = []
    p = os.path.join(os.path.dirname(os.path.abspath(a.timeline)), "isyarat_aksi.json")
    if os.path.exists(p):
        benturan = [round(c["t"] * fps) for c in json.load(open(p, encoding="utf-8"))
                    if c.get("jenis") in ("gebrak", "tembakan", "pukulan", "jatuh", "zoom", "whoosh", "kaget")]
    dekat_potong = lambda i: any(abs(i + 1 - c) <= 1 for c in potong)
    dekat_benturan = lambda i: any(-3 <= i + 1 - b <= 6 for b in benturan)
    masalah = 0
    # beku
    run = 0
    for i, d in enumerate(beda):
        if d < 0.06 and not dekat_potong(i):
            run += 1
        else:
            if run >= int(0.5 * fps):
                print(f"BEKU   {(i - run + 1) / fps:6.2f}-{(i + 1) / fps:6.2f} dtk ({run} frame tanpa gerak)")
                masalah += 1
            run = 0
    if run >= int(0.5 * fps):
        print(f"BEKU   {(len(beda) - run) / fps:6.2f}-akhir ({run} frame)"); masalah += 1
    # lompat
    awal, akhir = int(0.3 * fps), len(beda) - int(0.5 * fps)  # fade masuk/keluar dari rakit_video.py
    for i in range(len(beda)):
        if dekat_potong(i) or i < awal or i > akhir or beda[i] < 0.01:
            continue
        lo, hi = max(0, i - 6), min(len(beda), i + 7)
        tetangga = np.delete(beda[lo:hi], i - lo)
        tetangga = tetangga[tetangga > 0.01]  # abaikan frame kembar (animatic --langkah 2)
        med = float(np.median(tetangga)) if len(tetangga) else 0
        if beda[i] > max(6.0, 4.5 * med):
            sengaja = dekat_benturan(i)
            print(f"{'benturan' if sengaja else 'LOMPAT '} {(i + 1) / fps:6.2f} dtk (beda {beda[i]:.1f}, sekitar {med:.1f})")
            if not sengaja:
                masalah += 1
    # ritme
    if tl.get("shot"):
        durs = [s["akhir"] - s["mulai"] for s in tl["shot"]]
        rata = sum(durs) / len(durs)
        cpm = len(durs) / (sum(durs) / 60)
        cat = "pas" if 1.6 <= rata <= 3.0 else ("lambat (wajar untuk teaser/suasana)" if rata > 3.0 else "sangat cepat")
        print(f"RITME  {len(durs)} shot · rata-rata {rata:.2f} dtk · {cpm:.0f} potongan/menit -> {cat}")
    # ringkasan mesin gerak (ditulis blender/bangun.py): telapak yang tidak terjangkau & efek pegas
    lp = os.path.join(os.path.dirname(os.path.abspath(a.timeline)), "laporan_gerak.json")
    if os.path.exists(lp):
        for tid, r in json.load(open(lp, encoding="utf-8")).items():
            batas = 8 if r.get("rig") == "r6" else 5
            cek = " -> cek: tokoh bergeser/berputar terlalu cepat tanpa jalan" if r.get("telapak_meleset_maks_cm", 0) > batas else ""
            print(f"TOKOH  {tid} ({r.get('rig')}): {r.get('langkah_menapak')} langkah menapak · telapak meleset maks "
                  f"{r.get('telapak_meleset_maks_cm')} cm{cek} · lonjakan sendi {r.get('lonjakan_sendi_sebelum_pegas')} -> "
                  f"{r.get('lonjakan_sendi_sesudah_pegas')}")
    print(f"gerak rata-rata {beda.mean():.2f} · frame bergerak {100 * (beda > 0.06).mean():.0f}% · masalah: {masalah}")
    sys.exit(1 if masalah else 0)


if __name__ == "__main__":
    main()
