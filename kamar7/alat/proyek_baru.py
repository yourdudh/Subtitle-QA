#!/usr/bin/env python3
"""Buat folder proyek Low Poly Horror mandiri (mesin Blender, alat, aset + SFX realistis, pemain, bat Windows, adegan.json awal).

Pakai:
  python alat/proyek_baru.py <nama> --folder <induk> [--format 9:16|16:9] [--bahasa id|en] [--pemain kamar-keenam] [--contoh]
--pemain   : mulai dengan pemain siap pakai (pemain/<nama>.json), tokoh di adegan.json cukup id + posisi/hadap/pose
--contoh   : salin contoh Kamar Keenam Part 1 (26 shot, 106 dtk) + 19 suara dialognya sebagai titik awal
Hasil: <induk>/<nama>/{adegan.json, blender/, alat/, aset/ (wajah, font, sfx), pemain/, kerja/dialog/, kerja/sfx_unduh/, hasil/,
RENDER.bat, SETUP.bat}
"""
import argparse, json, os, shutil

KULIT = "#D9B9A3"
KERANGKA = {
    "judul": "", "format": "9:16", "bahasa": "id", "fps": 30, "mulut_maju": 2,
    "set": {"jenis": "kamar_asrama", "suasana": "NIGHT", "kabut": "cepat", "eksposur": 0.35, "nomor_kamar": 6},
    "tokoh": [
        {"id": "A", "nama": "", "rig": "r6", "kulit": KULIT, "rambut": "emo", "warna_rambut": "#100C0D",
         "remaja": {"atasan": {"jenis": "hoodie", "warna": "#18171A"}, "bawahan": {"jenis": "kargo", "warna": "#1B1A1D"},
                    "sepatu": {"warna": "#141416", "sol": "#ECEAE4"}},
         "pose_duduk": {"lengan_atas_ka": {"maju": 40, "buka": -6}, "lengan_bawah_ka": {"tekuk": 70, "putar": 25},
                        "lengan_atas_ki": {"maju": 36, "buka": -4}, "lengan_bawah_ki": {"tekuk": 76, "putar": 25}},
         "posisi": "kursi_meja_kiri", "hadap": 90, "pose": "duduk", "ekspresi": "datar", "warna_sub": "#FFFFFF"},
        {"id": "B", "nama": "", "rig": "r6", "kulit": KULIT, "rambut": "emo_panjang", "warna_rambut": "#110D0E", "tinggi": 0.95,
         "remaja": {"cewek": True, "atasan": {"jenis": "sweter_bahu", "warna": "#CDC3B2"}, "bawahan": {"jenis": "rok", "warna": "#141416", "panjang": -0.19},
                    "kaus_kaki": "#E6E2DA", "sepatu": {"warna": "#E2DFD9", "sol": "#F2F0EC"}},
         "pose_duduk": {"lengan_atas_ka": {"maju": 16, "buka": -6}, "lengan_bawah_ka": {"tekuk": 62, "putar": 20},
                        "lengan_atas_ki": {"maju": 16, "buka": -6}, "lengan_bawah_ki": {"tekuk": 62, "putar": 20}},
         "posisi": "kursi_meja_kanan", "hadap": -90, "pose": "duduk", "ekspresi": "datar", "warna_sub": "#FFB8D8"},
        {"id": "NARATOR", "nama": "Narator", "narator": True, "warna_sub": "#FFFFFF"}
    ],
    "benda": [],
    "shot": [{"id": "s01", "durasi": 3.0, "kamera": {"jenis": "manual", "posisi": [2.0, -2.45, 2.55], "target": [-0.6, 0.6, 1.0],
                                                      "posisi_akhir": [1.6, -2.1, 2.2], "lensa": 15}}]
}


def main():
    ap = argparse.ArgumentParser(description="Proyek Low Poly Horror baru")
    ap.add_argument("nama"); ap.add_argument("--folder", default=".")
    ap.add_argument("--format", default="9:16"); ap.add_argument("--bahasa", default="id")
    ap.add_argument("--pemain", help="nama file pemain/<nama>.json")
    ap.add_argument("--contoh", action="store_true")
    a = ap.parse_args()
    skill = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    tuj = os.path.join(a.folder, a.nama)
    os.makedirs(tuj, exist_ok=True)
    for d in ("blender", "alat", "aset", "pemain"):
        shutil.copytree(os.path.join(skill, d), os.path.join(tuj, d), dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "_lembar.jpg"))
    for b in ("SETUP.bat", "RENDER.bat"):
        p = os.path.join(skill, "windows", b)
        if os.path.exists(p):
            shutil.copy(p, tuj)
    for d in ("kerja/dialog", "kerja/sfx_unduh", "hasil"):
        os.makedirs(os.path.join(tuj, d), exist_ok=True)
    adegan = os.path.join(tuj, "adegan.json")
    if not os.path.exists(adegan):
        if a.contoh:
            c = os.path.join(skill, "contoh", "kamar-keenam-part1")
            shutil.copy(os.path.join(c, "adegan.json"), adegan)
            for f in os.listdir(os.path.join(c, "dialog")):
                shutil.copy(os.path.join(c, "dialog", f), os.path.join(tuj, "kerja", "dialog", f))
        else:
            k = json.loads(json.dumps(KERANGKA))
            k["format"], k["bahasa"], k["judul"] = a.format, a.bahasa, a.nama
            if a.pemain:
                pm = json.load(open(os.path.join(skill, "pemain", a.pemain + ".json"), encoding="utf-8"))
                k["pemain"] = a.pemain
                k["tokoh"] = [{"id": tid, "posisi": "tengah", "hadap": 0} for tid, t in pm["tokoh"].items() if not t.get("narator")]
                k["tokoh"] += [{"id": tid} for tid, t in pm["tokoh"].items() if t.get("narator")]
            json.dump(k, open(adegan, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"proyek siap: {tuj}")


if __name__ == "__main__":
    main()
