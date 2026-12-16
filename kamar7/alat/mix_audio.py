#!/usr/bin/env python3
"""Campur dialog + SFX + ambien + musik jadi kerja/mix.wav (48 kHz stereo, -14 LUFS), semua diatur dari timeline.

Pakai:
  python alat/mix_audio.py --timeline kerja/timeline.json --out kerja/mix.wav
Opsi:
  --musik kerja/musik.wav     musik latar (default: kerja/musik.wav kalau ada). Diredam otomatis saat ada dialog.
  --musik-db 17               musik sekian dB di bawah dialog (aksi/teaser: 10-12, dialog tenang: 18-20)
  --sfx-db 3                  SFX benturan sekian dB di bawah dialog (langkah kaki otomatis 12 dB lebih pelan)
  --ambien auto|none|FILE     dengung ruangan/hujan sesuai set (auto)
  --lufs -14                  target loudness akhir (TikTok/YouTube)
Sumber SFX per jenis, urutan dicari: kerja/sfx_unduh/<jenis>.(wav|mp3) (dari vidIQ/ElevenLabs), lalu kerja/sfx/<jenis>.wav
(buatan kode: python alat/audio_kode.py sfx). Isyarat SFX dari aksi tokoh dibaca dari kerja/isyarat_aksi.json (ditulis
blender/bangun.py) + "sfx" manual per shot di adegan.json: {"t": 0.4, "jenis": "boom", "db": -2} atau {"file": "..."}.
"""
import argparse, json, os, re, subprocess, sys
import numpy as np

SR = 48000
PETA = {  # jenis isyarat -> [(file sfx, tambahan dB)]
    "gebrak": [("gebrak", 0), ("boom", -9)], "tembakan": [("tembakan", 2), ("boom", -6)], "pukulan": [("pukulan", 0), ("boom", -10)],
    "jatuh": [("jatuh", -1)], "kaget": [("kaget", -6)], "kokang": [("kokang", -4)], "ketuk": [("ketuk", -10)],
    "zoom": [("whoosh_kejut", -4)], "whoosh": [("whoosh", -5)], "langkah": [("langkah", -12)], "langkah_lari": [("langkah_lari", -10)],
    "boom": [("boom", 0)], "riser": [("riser", -4)], "glitch": [("glitch", -6)], "kartu": [("kartu", -6)], "gelas": [("gelas", -8)],
    "pukulan_keras": [("pukulan_keras", 2), ("boom", -5)], "tangkis": [("tangkis", -4)], "whoosh_pukul": [("whoosh_kejut", -4)],
    "bel": [("bel", -1)], "sorak": [("sorak", 0)],
}
AMBIEN = {"bar": [("dengung_ruang", -24)], "lorong": [("dengung_neon", -26), ("dengung_ruang", -24)], "jalan_malam": [("angin", -26)],
          "ruang": [("dengung_ruang", -25)], "asrama": [("dengung_neon", -25)], "kosong": [], "ring": [("arena", -17)]}


def baca(path):
    """Dekode file audio apa saja jadi array float32 (n, 2) 48 kHz lewat ffmpeg."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", path, "-ac", "2", "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    if r.returncode:
        raise RuntimeError(f"tidak bisa membaca {path}: {r.stderr.decode()[:200]}")
    return np.frombuffer(r.stdout, np.float32).reshape(-1, 2).copy()


def tulis(path, x, sub="pcm_s16le"):
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(SR), "-ac", "2", "-i", "-", "-c:a", sub, path],
                       input=np.ascontiguousarray(x, np.float32).tobytes())
    if p.returncode:
        sys.exit(f"gagal menulis {path}")


def lufs(path):
    err = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", path, "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = re.findall(r"I:\s+(-?[\d.]+) LUFS", err)
    v = float(m[-1]) if m else -70.0
    return v if v > -69 else None


def rms_db(x):
    v = float(np.sqrt(np.mean(x ** 2))) if len(x) else 0
    return 20 * np.log10(v) if v > 1e-9 else -120.0


def taruh(buf, x, t, g_db):
    i = int(round(t * SR))
    if i >= len(buf) or len(x) == 0:
        return
    if i < 0:
        x = x[-i:]; i = 0
    n = min(len(x), len(buf) - i)
    buf[i:i + n] += x[:n] * (10 ** (g_db / 20))


def cari_sfx(jenis, kerja):
    for d in ("sfx_unduh", "sfx"):
        for ext in (".wav", ".mp3", ".ogg", ".m4a"):
            p = os.path.join(kerja, d, jenis + ext)
            if os.path.exists(p):
                return p
    return None


def main():
    ap = argparse.ArgumentParser(description="Mix dialog + SFX + ambien + musik")
    ap.add_argument("--timeline", default="kerja/timeline.json")
    ap.add_argument("--out", default="kerja/mix.wav")
    ap.add_argument("--musik"); ap.add_argument("--musik-db", type=float, default=17)
    ap.add_argument("--sfx-db", type=float, default=3); ap.add_argument("--ambien", default="auto")
    ap.add_argument("--isyarat"); ap.add_argument("--lufs", type=float, default=-14); ap.add_argument("--ekor", type=float, default=0.3)
    a = ap.parse_args()
    tl = json.load(open(a.timeline, encoding="utf-8"))
    kerja = os.path.dirname(os.path.abspath(a.timeline))
    D = float(tl["durasi"]) + a.ekor
    N = int(D * SR)
    # 1) dialog
    dialog = np.zeros((N, 2), np.float32)
    ada = 0
    for d in tl.get("dialog", []):
        p = d.get("audio")
        if p and not os.path.isabs(p) and not os.path.exists(p):
            p = os.path.join(os.path.dirname(kerja), p)
        if not p or not os.path.exists(p):
            continue
        x = baca(p)
        taruh(dialog, x, float(d["mulai"]), 0.0)
        ada += 1
    kurang = len(tl.get("dialog", [])) - ada
    ref = None
    if ada:
        tmp = os.path.join(kerja, "_dialog.wav"); tulis(tmp, dialog); ref = lufs(tmp); os.remove(tmp)
    ref = ref if ref is not None else -18.0
    # 2) SFX dari aksi + manual
    cues = []
    isy = a.isyarat or os.path.join(kerja, "isyarat_aksi.json")
    if os.path.exists(isy):
        cues += json.load(open(isy, encoding="utf-8"))
    cues += tl.get("sfx", [])
    for sh in tl.get("shot", [])[:-1]:  # bunyi untuk transisi khusus
        jenis = {"glitch": "glitch", "putih": "boom", "hitam": "boom"}.get(sh.get("transisi"))
        if jenis:
            cues.append({"t": sh["akhir"] - 0.03, "jenis": jenis, "db": -4})
    lantai = {"bar": "kayu", "ruang": "kayu", "ring": "kayu"}.get(tl.get("set", {}).get("jenis"), "beton")
    sfx = np.zeros((N, 2), np.float32)
    cache, hilang = {}, set()
    for c in cues:
        daftar = []
        if c.get("file"):
            daftar = [(c["file"], 0)]
        else:
            j = c.get("jenis", "")
            if j == "langkah" and lantai == "beton":
                j = "langkah_beton"
            daftar = PETA.get(j, [(j, 0)])
        for nama, tambah in daftar:
            p = nama if os.path.exists(nama) else cari_sfx(nama, kerja)
            if not p:
                hilang.add(nama); continue
            if p not in cache:
                x = baca(p)
                w_ = int(0.4 * SR)  # patokan: jendela 0,4 dtk paling keras (file ElevenLabs sering diawali hening/fade-in)
                lv_ = max((rms_db(x[i:i + w_]) for i in range(0, max(1, len(x) - w_ + 1), w_ // 2)), default=-120) if len(x) else -120
                cache[p] = (x, lv_)
            x, lv = cache[p]
            # puncak benturan disamakan ke (ref - sfx_db); nilai rms 0,4 dtk pertama sebagai patokan
            g = (ref - a.sfx_db) - (lv + 3) + tambah + float(c.get("db", 0))
            if c.get("kuat") is not None:  # langkah kecil/pelan lebih lirih (kuat 0..1 dari perencana langkah kaki)
                g += 20 * np.log10(max(0.05, float(c["kuat"])))
            taruh(sfx, x, float(c["t"]), g)
    # 3) ambien
    amb = np.zeros((N, 2), np.float32)
    lapis = []
    if a.ambien == "auto":
        lapis = list(AMBIEN.get(tl.get("set", {}).get("jenis", "bar"), []))
        if tl.get("set", {}).get("hujan"):
            lapis.append(("hujan", -20))
        if tl.get("set", {}).get("polisi"):
            lapis.append(("sirene", -30))
    elif a.ambien != "none" and os.path.exists(a.ambien):
        lapis = [(a.ambien, -22)]
    for nama, g in lapis:
        p = nama if os.path.exists(nama) else cari_sfx(nama, kerja)
        if not p:
            hilang.add(nama); continue
        x = baca(p)
        x = np.tile(x, (int(np.ceil(N / max(1, len(x)))), 1))[:N]
        taruh(amb, x, 0, (ref + g) - rms_db(x))
    # 4) musik + redam saat dialog (sidechain sederhana)
    mus = np.zeros((N, 2), np.float32)
    pm = a.musik or os.path.join(kerja, "musik.wav")
    if pm and os.path.exists(pm):
        x = baca(pm)[:N]
        tmp = os.path.join(kerja, "_musik.wav"); tulis(tmp, x); lm = lufs(tmp) or rms_db(x); os.remove(tmp)
        taruh(mus, x, 0, (ref - a.musik_db) - lm)
        if ada:
            env = np.abs(dialog).max(1)
            k = int(0.05 * SR)
            env = np.convolve(env, np.ones(k) / k, "same")
            aktif = (env > 10 ** ((ref - 20) / 20)).astype(np.float32)
            # serang 60 ms, lepas 450 ms
            g = np.ones(N, np.float32); cur = 1.0
            a_s, a_l = 1 / (0.06 * SR), 1 / (0.45 * SR)
            target = 1 - 0.55 * aktif
            for i in range(0, N, 256):
                tg = target[i]
                cur += (tg - cur) * min(1.0, 256 * (a_s if tg < cur else a_l))
                g[i:i + 256] = cur
            mus *= g[:, None]
        # hening: musik dimatikan sesaat (mis. detik KO), turun 60 ms, naik lagi 400 ms
        for t0, t1 in tl.get("musik", {}).get("hening", []):
            i0, i1 = int(float(t0) * SR), min(N, int(float(t1) * SR))
            g = np.ones(N, np.float32)
            a0, a1 = max(0, i0 - int(0.06 * SR)), min(N, i1 + int(0.4 * SR))
            g[a0:i0] = np.linspace(1, 0, i0 - a0)
            g[i0:i1] = 0.0
            g[i1:a1] = np.linspace(0, 1, a1 - i1)
            mus *= g[:, None]
    # 5) campur + loudness
    campur = dialog + sfx + amb + mus
    pre = os.path.splitext(a.out)[0] + "_pre.wav"
    tulis(pre, campur, "pcm_f32le")
    ln = f"loudnorm=I={a.lufs}:TP=-1.5:LRA=9"
    err = subprocess.run(["ffmpeg", "-v", "info", "-nostats", "-i", pre, "-af", ln + ":print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    m = json.loads(err[err.rindex("{"): err.rindex("}") + 1])
    ln2 = (f"{ln}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
           f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    if subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", pre, "-af", ln2 + ",aresample=48000", "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", a.out]).returncode:
        sys.exit("ffmpeg gagal saat normalisasi loudness")
    os.remove(pre)
    print(f"mix -> {a.out} · {D:.2f} dtk · dialog {ada} baris{' (' + str(kurang) + ' belum ada audionya)' if kurang else ''} · "
          f"{len(cues)} isyarat SFX · ambien {len(lapis)} lapis · musik {'ya' if pm and os.path.exists(pm) else 'tidak'} · {lufs(a.out)} LUFS")
    if hilang:
        print("SFX tidak ketemu (jalankan: python alat/audio_kode.py sfx --dir kerja/sfx):", ", ".join(sorted(hilang)))


if __name__ == "__main__":
    main()
