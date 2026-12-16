#!/usr/bin/env python3
"""Audio realistis gaya Low Poly Horror (sebelum mix_audio.py).

1) isyarat: ubah isyarat otomatis mesin (kerja/isyarat_aksi.json: langkah per tumit, lari, gebrak, zoom) jadi suara asli:
   - langkah  -> potongan SATU langkah rekaman (bawaan aset/sfx/langkah_kayu_1.wav), tepat di tiap tumit menapak
   - lari     -> potongan satu langkah lari (aset/sfx/lari_1.wav)
   - gebrak   -> tepukan telapak ke meja (aset/sfx/gebrak_1.wav), tanpa dentum tambahan
   - gagang   -> klik tuas pintu ditekan (aset/sfx/gagang_pintu.mp3), dari aksi pegang_pintu
   - pintu_buka -> derit pintu mulai terbuka (aset/sfx/pintu.mp3), dari aksi pegang_pintu
   - berhenti -> decit sepatu saat lari direm (aset/sfx/berhenti.mp3), dari aksi lari dengan "redam"
   - zoom     -> dibuang (whoosh buatan kode terdengar kartun)
   - tokoh "jauh" (mis. hantu di ujung lorong) dikecilkan, bawaan -13 dB
2) ambien: bed suasana bersambung dari beberapa rekaman (kamar -> lorong ...), tiap rekaman diulang dengan silang 1 dtk,
   pindah ruang dengan silang 2 dtk, kerasnya disamakan.
3) potong: ambil satu ketukan bersih (langkah, tepukan, ketukan pintu) dari rekaman panjang ElevenLabs.

Pakai:
  python alat/siapkan_audio.py isyarat --timeline kerja/timeline.json --jauh MIST --out kerja/isyarat_audio.json
  python alat/siapkan_audio.py ambien --timeline kerja/timeline.json --bagian aset/sfx/ambien_kamar.mp3@0 aset/sfx/ambien_lorong.mp3@72 --out kerja/ambien_bed.wav
  python alat/siapkan_audio.py potong aset/sfx/langkah_kayu.mp3 kerja/sfx_unduh/langkah_1.wav --ke 1
lalu:
  python alat/mix_audio.py --timeline kerja/timeline.json --out kerja/mix.wav --isyarat kerja/isyarat_audio.json --ambien kerja/ambien_bed.wav --sfx-db 2
"""
import argparse, json, os, subprocess, sys
import numpy as np

SR = 48000
SKILL = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def baca(p):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    if r.returncode:
        sys.exit(f"gagal membaca {p}: {r.stderr.decode()[:200]}")
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()


def tulis(p, x):
    os.makedirs(os.path.dirname(os.path.abspath(p)), exist_ok=True)
    x = np.clip(x, -1, 1).astype(np.float32)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", p], input=x.tobytes(), check=True)


def cari_aset(nama):
    for p in (nama, os.path.join("aset", "sfx", nama), os.path.join(SKILL, "aset", "sfx", nama)):
        if os.path.isfile(p):
            return p
    return nama


def ketukan(x, ambang=0.35):
    """Waktu (detik) puncak ketukan: amplop RMS 10 ms, puncak > ambang x maks, puncak berdekatan (<0,15 dtk) digabung."""
    m = x.mean(1)
    hop = SR // 100
    env = np.sqrt(np.convolve(m ** 2, np.ones(hop) / hop, mode="same"))[::hop]
    th = env.max() * ambang
    pk = [i for i in range(1, len(env) - 1) if env[i] > th and env[i] >= env[i - 1] and env[i] >= env[i + 1]]
    hasil = []
    for p in pk:
        if not hasil or p - hasil[-1] > 15:
            hasil.append(p)
    return [p / 100 for p in hasil]


def cmd_potong(a):
    x = baca(a.masuk)
    kt = ketukan(x)
    if not kt:
        sys.exit("tidak ada ketukan yang jelas")
    i = min(max(0, a.ke), len(kt) - 1)
    t0, t1 = max(0.0, kt[i] - a.sebelum), kt[i] + a.panjang
    y = x[int(t0 * SR):int(t1 * SR)].copy()
    n = len(y)
    f = np.ones(n, np.float32)
    na, nb = int(0.004 * SR), min(n // 2, int(0.08 * SR))
    f[:na] = np.linspace(0, 1, na)
    f[-nb:] = np.linspace(1, 0, nb)
    y *= f[:, None]
    y /= max(1e-4, np.abs(y).max()) / 0.8
    tulis(a.keluar, y)
    print(f"ketukan ditemukan: {[round(k, 2) for k in kt]} -> ambil ke-{i} ({kt[i]:.2f} dtk) -> {a.keluar}")


def cmd_isyarat(a):
    src = a.masuk or os.path.join(os.path.dirname(a.timeline), "isyarat_aksi.json")
    if not os.path.isfile(src):
        sys.exit(f"{src} belum ada: bangun adegan dulu (still/--tanpa-render) supaya mesin menulis isyarat aksi")
    d = json.load(open(src, encoding="utf-8"))
    jauh = {}
    for j in a.jauh or []:
        tid, _, db = j.partition(":")
        jauh[tid] = float(db or -13)
    langkah, lari, gebrak = cari_aset(a.langkah), cari_aset(a.lari), cari_aset(a.gebrak)
    gagang, pintu = cari_aset(a.gagang), cari_aset(a.pintu)
    out, buang = [], 0
    for c in d:
        j = c.get("jenis")
        if j == "zoom" and not a.pakai_zoom:
            buang += 1
            continue
        c = dict(c)
        if j == "langkah":
            c["file"], c["db"] = langkah, a.db_langkah
        elif j == "langkah_lari":
            c["file"], c["db"] = lari, a.db_lari
        elif j == "gebrak":
            c["file"], c["db"] = gebrak, 1.0
        elif j == "gagang":
            c["file"], c["db"] = gagang, a.db_gagang
        elif j == "pintu_buka":
            c["file"], c["db"] = pintu, a.db_pintu
        elif j == "berhenti":
            c["file"], c["db"] = cari_aset(a.berhenti), a.db_berhenti
        if c.get("file") and not os.path.isfile(c["file"]):
            print(f"  peringatan: {c['file']} tidak ada, isyarat {j} @ {c.get('t')} dilewati")
            continue
        if c.get("tokoh") in jauh and j in ("langkah", "langkah_lari"):
            c["db"] = c.get("db", 0) + jauh[c["tokoh"]]
        out.append(c)
    json.dump(out, open(a.out, "w", encoding="utf-8"), indent=1)
    hit = {}
    for c in out:
        hit[c.get("jenis")] = hit.get(c.get("jenis"), 0) + 1
    print(f"{len(out)} isyarat -> {a.out}  {hit}  (zoom dibuang: {buang})")


def loop(x, n, xf=SR):
    y = x.copy()
    while len(y) < n:
        k = min(xf, len(x) // 2, len(y))
        sil = y[-k:] * np.linspace(1, 0, k)[:, None] + x[:k] * np.linspace(0, 1, k)[:, None]
        y = np.concatenate([y[:-k], sil, x[k:]])
    return y[:n]


def cmd_ambien(a):
    tl = json.load(open(a.timeline, encoding="utf-8"))
    N = int(tl["durasi"] * SR) + SR
    bagian = []
    for b in a.bagian:
        f, _, t = b.rpartition("@")
        bagian.append((cari_aset(f or b), float(t or 0) if f else 0.0))
    bagian.sort(key=lambda z: z[1])
    rms = lambda x: float(np.sqrt(np.mean(x ** 2)) + 1e-9)
    lapis = [loop(baca(f), N) for f, _ in bagian]
    acuan = rms(lapis[0])
    lapis = [l * (acuan / rms(l)) for l in lapis]
    t = np.arange(N) / SR
    hasil = lapis[0].copy()
    for (f, t0), l in zip(bagian[1:], lapis[1:]):
        w = np.clip((t - t0) / a.silang, 0, 1)[:, None]
        hasil = hasil * (1 - w) + l * w
    tulis(a.out, hasil)
    print(f"bed ambien {N / SR:.1f} dtk: " + " -> ".join(f"{os.path.basename(f)}@{t0:g}" for f, t0 in bagian) + f" -> {a.out}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("isyarat")
    p.add_argument("--timeline", default="kerja/timeline.json")
    p.add_argument("--masuk", help="isyarat_aksi.json dari mesin (bawaan: di samping timeline)")
    p.add_argument("--out", default="kerja/isyarat_audio.json")
    p.add_argument("--langkah", default="langkah_kayu_1.wav")
    p.add_argument("--lari", default="lari_1.wav")
    p.add_argument("--gebrak", default="gebrak_1.wav")
    p.add_argument("--db-langkah", type=float, default=-12.0)
    p.add_argument("--db-lari", type=float, default=-7.0)
    p.add_argument("--gagang", default="gagang_pintu.mp3")
    p.add_argument("--pintu", default="pintu.mp3")
    p.add_argument("--db-gagang", type=float, default=-6.0)
    p.add_argument("--db-pintu", type=float, default=-4.0)
    p.add_argument("--berhenti", default="berhenti.mp3", help="decit sepatu saat lari direm (aksi lari dengan redam)")
    p.add_argument("--db-berhenti", type=float, default=-3.0)
    p.add_argument("--jauh", nargs="*", help="TOKOH[:dB] yang langkahnya terdengar jauh (bawaan -13 dB)")
    p.add_argument("--pakai-zoom", action="store_true")
    p = sub.add_parser("ambien")
    p.add_argument("--timeline", default="kerja/timeline.json")
    p.add_argument("--bagian", nargs="+", required=True, help="file@detik_mulai ... (urut waktu)")
    p.add_argument("--silang", type=float, default=2.0)
    p.add_argument("--out", default="kerja/ambien_bed.wav")
    p = sub.add_parser("potong")
    p.add_argument("masuk"); p.add_argument("keluar")
    p.add_argument("--ke", type=int, default=0, help="ketukan ke berapa (mulai 0)")
    p.add_argument("--sebelum", type=float, default=0.06)
    p.add_argument("--panjang", type=float, default=0.38)
    a = ap.parse_args()
    {"isyarat": cmd_isyarat, "ambien": cmd_ambien, "potong": cmd_potong}[a.cmd](a)


if __name__ == "__main__":
    main()
