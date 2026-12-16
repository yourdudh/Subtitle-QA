#!/usr/bin/env python3
"""SFX + musik latar buatan kode (numpy). Bebas lisensi, tidak butuh internet atau kredit. Dipakai kalau suara dari
ElevenLabs / pustaka vidIQ belum ada, atau sebagai lapisan tambahan (sub-bass di benturan, dengung ruangan).

Pakai:
  python alat/audio_kode.py sfx --dir kerja/sfx
  python alat/audio_kode.py musik --gaya noir --durasi 20 --out kerja/musik.wav [--gaya2 tegang --ganti 8.4] [--seed 3]
  python alat/audio_kode.py musik --timeline kerja/timeline.json --out kerja/musik.wav   # gaya, durasi, pergantian dari timeline

Gaya musik: noir (jazz lirih: bas berjalan, sapu drum, akor piano minor), tegang (dengung rendah + detak + gesek naik),
aksi (drum cepat + ostinato bas), misteri (kotak musik + pad), lucu (pizzicato memantul), horor (dengung disonan),
sinematik (pad orkestra + timpani di ketukan kuat).
SFX: whoosh whoosh_kejut boom gebrak ketuk langkah langkah_beton langkah_lari tembakan kokang kaget pukulan jatuh kartu
gelas glitch riser detak_jantung sirene hujan dengung_ruang dengung_neon angin klik bel sorak arena tangkis
pukulan_keras.
"""
import argparse, json, os, wave
import numpy as np

SR = 48000
NADA = {"C": 0, "C#": 1, "D": 2, "D#": 3, "E": 4, "F": 5, "F#": 6, "G": 7, "G#": 8, "A": 9, "A#": 10, "B": 11}
RNG = np.random.default_rng(7)


def hz(nada, okt):
    return 440.0 * 2 ** ((NADA[nada] + 12 * (okt + 1) - 69) / 12)


def t_(d):
    return np.arange(int(d * SR)) / SR


def tulis(path, x, normal=True):
    x = np.asarray(x, np.float32)
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    if normal:
        x = x / (float(np.max(np.abs(x))) or 1.0) * 0.89
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with wave.open(path, "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def derau(d, warna="putih"):
    n = RNG.standard_normal(int(d * SR))
    if warna == "merah":  # brown noise
        n = np.cumsum(n); n -= np.convolve(n, np.ones(2000) / 2000, "same")
    elif warna == "pink":
        n = np.convolve(n, np.ones(8) / 8, "same")
    return n / (np.max(np.abs(n)) or 1)


def lpf_cepat(x, f):
    """Low-pass satu kutub tanpa loop Python (lewat konvolusi kernel eksponensial)."""
    a = np.exp(-2 * np.pi * f / SR)
    n = int(min(len(x), max(16, 6 / max(1e-6, 1 - a))))
    k = (1 - a) * a ** np.arange(n)
    return np.convolve(x, k)[: len(x)]


def hpf_cepat(x, f):
    return x - lpf_cepat(x, f)


def amplop(n, serang, lepas, sustain=0.0):
    a = int(serang * SR); r = int(lepas * SR)
    e = np.ones(n)
    if a:
        e[:a] = np.linspace(0, 1, a)
    r = min(r, n - a)
    if r > 0:
        e[-r:] *= np.exp(-np.linspace(0, 6, r))
    return e


def konvolusi(a, b):
    """Konvolusi lewat FFT (jauh lebih cepat untuk gema panjang)."""
    n = len(a) + len(b) - 1
    N = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(a, N) * np.fft.rfft(b, N), N)[:n]


def gema(x, detik=1.6, campur=0.2, seed=1):
    r = np.random.default_rng(seed)
    n = int(detik * SR)
    ir = r.standard_normal(n) * np.exp(-np.linspace(0, 7, n))
    ir[0] = 0
    y = konvolusi(x, ir)[: len(x) + n] * campur / (np.sqrt(np.sum(ir ** 2)) or 1) * 6
    out = np.zeros(len(x) + n); out[: len(x)] += x; out[: len(y)] += y
    return out


# ═══════════ SFX ═══════════
def sfx(nama):
    if nama in ("whoosh", "whoosh_kejut"):
        d = 0.55 if nama == "whoosh" else 0.35
        n = derau(d, "pink"); t = t_(d)
        sapu = np.sin(np.pi * t / d) ** 2
        frek = 400 + 3000 * (t / d)
        y = np.concatenate([lpf_cepat(n[i:i + 2400], frek[i]) for i in range(0, len(n), 2400)])[: len(n)]
        return hpf_cepat(y * sapu, 150)
    if nama == "boom":
        d = 2.2; t = t_(d)
        sub = np.sin(2 * np.pi * (55 * t - 15 * t * t)) * np.exp(-t * 2.2)
        ledak = lpf_cepat(derau(d, "merah"), 400) * np.exp(-t * 6)
        return gema(sub + 0.6 * ledak, 2.0, 0.15)
    if nama == "gebrak":  # telapak tangan menghantam meja kayu + barang bergetar
        d = 0.9; t = t_(d)
        dentum = np.sin(2 * np.pi * 85 * t) * np.exp(-t * 18) + 0.5 * np.sin(2 * np.pi * 160 * t) * np.exp(-t * 25)
        tamparan = hpf_cepat(derau(d), 900) * np.exp(-t * 60)
        getar = hpf_cepat(derau(d), 2500) * np.exp(-((t - 0.08) ** 2) / 0.002) * 0.25
        return gema(dentum + 0.8 * tamparan + getar, 0.6, 0.12)
    if nama in ("ketuk", "klik"):
        d = 0.15; t = t_(d)
        f = 1200 if nama == "ketuk" else 3200
        return (np.sin(2 * np.pi * f * t) * 0.5 + hpf_cepat(derau(d), 1500) * 0.5) * np.exp(-t * 70)
    if nama in ("langkah", "langkah_beton", "langkah_lari"):
        d = 0.3; t = t_(d)
        dasar = {"langkah": 140, "langkah_beton": 220, "langkah_lari": 180}[nama]
        tumit = np.sin(2 * np.pi * dasar * t) * np.exp(-t * 45)
        gesek = lpf_cepat(derau(d), 1800 if nama != "langkah_beton" else 3500) * np.exp(-t * 30) * 0.6
        return gema(tumit + gesek, 0.4, 0.1)
    if nama == "tembakan":
        d = 1.6; t = t_(d)
        letus = derau(d) * np.exp(-t * 35)
        dentum = np.sin(2 * np.pi * (120 * t - 40 * t * t)) * np.exp(-t * 9)
        ekor = lpf_cepat(derau(d, "merah"), 600) * np.exp(-t * 3) * 0.4
        return gema(letus + 1.2 * dentum + ekor, 1.4, 0.25)
    if nama == "kokang":
        out = np.zeros(int(0.45 * SR))
        for t0, f in ((0.0, 2600), (0.12, 1900), (0.28, 3100)):
            k = t_(0.05)
            x = (np.sin(2 * np.pi * f * k) + hpf_cepat(derau(0.05), 2000)) * np.exp(-k * 90)
            i = int(t0 * SR); out[i:i + len(x)] += x
        return out
    if nama == "kaget":  # sengatan: denting tinggi + desir naik
        d = 0.8; t = t_(d)
        denting = sum(np.sin(2 * np.pi * f * t) * np.exp(-t * 5) for f in (1567, 2093, 2637)) / 3
        naik = lpf_cepat(derau(d, "pink"), 3000) * (t / d) * np.exp(-((t - 0.25) ** 2) / 0.02)
        return denting + 0.5 * naik
    if nama in ("pukulan", "jatuh"):
        d = 0.7 if nama == "pukulan" else 1.2; t = t_(d)
        f0 = 95 if nama == "pukulan" else 60
        dentum = np.sin(2 * np.pi * f0 * t) * np.exp(-t * (14 if nama == "pukulan" else 8))
        tepuk = lpf_cepat(derau(d), 2500) * np.exp(-t * 40)
        return gema(dentum + 0.7 * tepuk, 0.5, 0.12)
    if nama == "kartu":
        d = 0.2; t = t_(d)
        return hpf_cepat(derau(d), 1200) * np.exp(-t * 45) + 0.3 * np.sin(2 * np.pi * 300 * t) * np.exp(-t * 60)
    if nama == "gelas":
        d = 1.2; t = t_(d)
        return sum(np.sin(2 * np.pi * f * t) * np.exp(-t * k) for f, k in ((2350, 4), (3870, 6), (5200, 9))) / 3
    if nama == "glitch":
        d = 0.5; t = t_(d)
        kotak = np.sign(np.sin(2 * np.pi * 180 * t)) * (RNG.random(len(t)) > 0.6)
        return (kotak * 0.5 + derau(d) * 0.5) * ((t * 23).astype(int) % 2)
    if nama == "riser":
        d = 2.5; t = t_(d)
        f = 200 * 2 ** (3 * t / d)
        nada = np.sin(2 * np.pi * np.cumsum(f) / SR)
        return (nada * 0.6 + lpf_cepat(derau(d, "pink"), 4000) * 0.4) * (t / d) ** 2
    if nama == "detak_jantung":
        out = np.zeros(int(1.0 * SR))
        for t0 in (0.0, 0.22):
            k = t_(0.18)
            x = np.sin(2 * np.pi * 55 * k) * np.exp(-k * 25)
            i = int(t0 * SR); out[i:i + len(x)] += x
        return out
    if nama == "sirene":
        d = 4.0; t = t_(d)
        f = 700 + 350 * np.sin(2 * np.pi * 0.5 * t)
        return gema(np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.6, 1.5, 0.3)
    if nama == "hujan":
        d = 8.0
        return hpf_cepat(lpf_cepat(derau(d), 6000), 400) * 0.6 + lpf_cepat(derau(d, "merah"), 300) * 0.3
    if nama == "dengung_ruang":
        d = 8.0; t = t_(d)
        return lpf_cepat(derau(d, "merah"), 200) * 0.6 + np.sin(2 * np.pi * 50 * t) * 0.03
    if nama == "dengung_neon":
        d = 6.0; t = t_(d)
        return (np.sin(2 * np.pi * 120 * t) * 0.3 + np.sin(2 * np.pi * 240 * t) * 0.15 + hpf_cepat(derau(d), 5000) * 0.05)
    if nama == "angin":
        d = 8.0; t = t_(d)
        return lpf_cepat(derau(d, "pink"), 700) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.15 * t))
    if nama == "bel":  # bel ring tinju: dua dentang logam cepat, dengung panjang (parsial tak harmonis khas lonceng)
        d = 3.0; t = t_(d)
        out = np.zeros(len(t))
        for t0, g in ((0.0, 1.0), (0.28, 0.8)):
            i0 = int(t0 * SR); k = t[: len(t) - i0]
            x = sum(a * np.sin(2 * np.pi * f * k + ph) * np.exp(-k * dk)
                    for f, a, dk, ph in ((1046, 1.0, 1.5, 0), (2093, 0.45, 2.2, 0.3), (2875, 0.35, 3.2, 1.1), (4120, 0.22, 4.5, 0.4),
                                         (5390, 0.12, 6.5, 2.0), (523, 0.25, 2.8, 0.7)))
            klik_ = hpf_cepat(derau(len(k) / SR), 3000) * np.exp(-k * 300) * 0.6
            out[i0:] += (x * (1 - np.exp(-k * 1500)) + klik_) * g
        return gema(out, 1.4, 0.16)
    if nama in ("sorak", "arena"):  # penonton: sorak meledak (sorak) / gumam latar arena (arena, bisa diulang)
        d = 4.0 if nama == "sorak" else 8.0; t = t_(d)
        r = np.random.default_rng(11 if nama == "sorak" else 5)
        dasar = hpf_cepat(lpf_cepat(derau(d, "pink"), 2600 if nama == "sorak" else 1300), 220)
        # ratusan suara: amplitudo bergetar acak 3-9 Hz (bukan desis rata)
        mod = np.zeros(len(t))
        for _ in range(24):
            mod += np.sin(2 * np.pi * r.uniform(3, 9) * t + r.uniform(0, 6.3)) * r.uniform(0.3, 1.0)
        y = dasar * (1.0 + 0.18 * mod / 6)
        if nama == "sorak":
            env = np.minimum(1.0, t / 0.18) * np.exp(-np.maximum(0, t - 1.0) * 0.55)
            y = y * env
            for _ in range(5):  # siulan & teriakan yang menonjol
                t0 = r.uniform(0.1, 1.8); dd = r.uniform(0.4, 0.9)
                k = t_(dd); f0 = r.uniform(1500, 2600)
                sw = np.sin(2 * np.pi * np.cumsum(f0 * (1 + 0.25 * np.sin(np.pi * k / dd))) / SR) * np.sin(np.pi * k / dd) ** 2 * 0.12
                i0 = int(t0 * SR); y[i0:i0 + len(sw)] += sw[: len(y) - i0]
            return gema(y, 2.2, 0.35)
        y = y * (0.8 + 0.2 * np.sin(2 * np.pi * 0.11 * t))
        f = int(0.5 * SR)
        y[:f] *= np.linspace(0, 1, f); y[-f:] *= np.linspace(1, 0, f)
        return y
    if nama == "tangkis":  # sarung menahan sarung: tepuk kulit tumpul
        d = 0.5; t = t_(d)
        tum = np.sin(2 * np.pi * 150 * t) * np.exp(-t * 30) + 0.4 * np.sin(2 * np.pi * 240 * t) * np.exp(-t * 40)
        kulit = lpf_cepat(derau(d), 3200) * np.exp(-t * 55)
        return gema(tum + 0.9 * kulit, 0.4, 0.08)
    if nama == "pukulan_keras":  # pukulan KO: dentum berat + retak + ekor panjang
        d = 1.6; t = t_(d)
        dentum = np.sin(2 * np.pi * (78 * t - 18 * t * t)) * np.exp(-t * 7)
        tepuk = lpf_cepat(derau(d), 3500) * np.exp(-t * 32)
        retak = hpf_cepat(derau(d), 2500) * np.exp(-t * 120) * 0.7
        sub = np.sin(2 * np.pi * 42 * t) * np.exp(-t * 3.5) * 0.6
        return gema(dentum + 0.8 * tepuk + retak + sub, 1.0, 0.18)
    raise KeyError(nama)


SFX = ["whoosh", "whoosh_kejut", "boom", "gebrak", "ketuk", "klik", "langkah", "langkah_beton", "langkah_lari", "tembakan",
       "kokang", "kaget", "pukulan", "jatuh", "kartu", "gelas", "glitch", "riser", "detak_jantung", "sirene", "hujan",
       "dengung_ruang", "dengung_neon", "angin", "bel", "sorak", "arena", "tangkis", "pukulan_keras"]


# ═══════════ MUSIK ═══════════
def piano(f, d=1.8):
    t = t_(d)
    x = sum(np.sin(2 * np.pi * f * k * t) * (0.6 ** (k - 1)) * np.exp(-t * (1.8 + k)) for k in range(1, 6))
    return x * amplop(len(t), 0.004, 0.3)


def bas_jalan(f, d):
    t = t_(d)
    return (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)) * np.exp(-t * 3) * amplop(len(t), 0.01, 0.08)


def pad(fs, d, cerah=1.0):
    t = t_(d)
    x = sum(np.sin(2 * np.pi * f * t + 0.3 * np.sin(2 * np.pi * 0.2 * t)) + 0.4 * np.sin(2 * np.pi * f * 2.003 * t) * cerah for f in fs)
    return x / len(fs) * amplop(len(t), min(1.0, d / 3), min(1.0, d / 3))


def sapu(d=0.25):
    t = t_(d)
    return hpf_cepat(derau(d), 3000) * np.exp(-t * 14) * 0.35


def kick(d=0.4):
    t = t_(d)
    return np.sin(2 * np.pi * (60 * t + 80 * (1 - np.exp(-t * 30)) / 30)) * np.exp(-t * 9)


def snare(d=0.3):
    t = t_(d)
    return (derau(d) * 0.7 + np.sin(2 * np.pi * 190 * t) * 0.4) * np.exp(-t * 18)


def taruh(buf, x, t0, g=1.0):
    i = int(t0 * SR)
    if i >= len(buf):
        return
    n = min(len(x), len(buf) - i)
    buf[i:i + n] += x[:n] * g


AKOR_MINOR = [("A", "C", "E"), ("D", "F", "A"), ("E", "G#", "B"), ("A", "C", "E"), ("F", "A", "C"), ("D", "F", "A"), ("E", "G#", "D"), ("A", "C", "E")]


def musik(gaya, D, seed=3, bpm=None):
    r = np.random.default_rng(seed)
    buf = np.zeros(int((D + 2) * SR))
    if gaya == "noir":
        bpm = bpm or 72; b = 60 / bpm
        n = int(D / b) + 1
        for i in range(n):
            ak = AKOR_MINOR[(i // 4) % len(AKOR_MINOR)]
            if i % 4 == 0:
                for nd in ak:
                    taruh(buf, piano(hz(nd, 4), 3.0), i * b + r.uniform(0, 0.02), 0.22)
            nada_bas = [ak[0], ak[2], ak[1], ak[2]][i % 4]
            taruh(buf, bas_jalan(hz(nada_bas, 2), b * 0.95), i * b, 0.55)
            taruh(buf, sapu(), i * b, 0.5 if i % 2 else 0.3)
            taruh(buf, sapu(0.12), i * b + b * 0.66, 0.2)
        buf = gema(buf, 2.2, 0.25)[: len(buf)]
    elif gaya in ("tegang", "horor"):
        t = np.arange(len(buf)) / SR
        f0 = 55 if gaya == "tegang" else 46.25
        dengung = np.sin(2 * np.pi * f0 * t) * 0.5 + np.sin(2 * np.pi * f0 * 1.5 * t + 0.4 * np.sin(2 * np.pi * 0.1 * t)) * 0.25
        if gaya == "horor":
            dengung += np.sin(2 * np.pi * f0 * 1.06 * t) * 0.3
        naik = np.clip(t / max(1, D), 0, 1)
        gesek = sum(np.sin(2 * np.pi * f * (1 + 0.05 * naik) * t) for f in (220, 233.1, 329.6)) / 3 * 0.25 * naik
        buf += (dengung + gesek) * 0.6
        b = 0.5 if gaya == "tegang" else 0.9
        for i in range(int(D / b)):
            taruh(buf, sfx("klik") * 0.25 if gaya == "tegang" else sfx("detak_jantung") * 0.5, i * b)
        buf = gema(buf, 3.0, 0.2)[: len(buf)]
    elif gaya == "aksi":
        bpm = bpm or 140; b = 60 / bpm
        for i in range(int(D / b) + 1):
            taruh(buf, kick(), i * b, 0.8 if i % 2 == 0 else 0.5)
            if i % 2 == 1:
                taruh(buf, snare(), i * b, 0.6)
            taruh(buf, bas_jalan(hz(["A", "A", "C", "G"][(i // 2) % 4], 2), b * 0.9), i * b, 0.5)
            taruh(buf, sapu(0.08), i * b + b / 2, 0.3)
        buf = gema(buf, 1.0, 0.1)[: len(buf)]
    elif gaya == "misteri":
        b = 0.42
        mel = ["A", "C", "E", "D", "C", "B", "G#", "B"]
        for i in range(int(D / b)):
            taruh(buf, piano(hz(mel[i % len(mel)], 5), 1.5) * 0.5, i * b, 0.4)
        for i in range(int(D / 4) + 1):
            ak = AKOR_MINOR[i % len(AKOR_MINOR)]
            taruh(buf, pad([hz(n, 3) for n in ak], 4.5, 0.6), i * 4, 0.35)
        buf = gema(buf, 3.5, 0.35)[: len(buf)]
    elif gaya == "lucu":
        bpm = bpm or 120; b = 60 / bpm
        mel = [("C", 5), ("E", 5), ("G", 5), ("E", 5), ("F", 5), ("D", 5), ("B", 4), ("G", 4)]
        for i in range(int(D / b) + 1):
            nd, ok = mel[i % len(mel)]
            taruh(buf, piano(hz(nd, ok), 0.4) * amplop(int(0.4 * SR), 0.002, 0.25), i * b, 0.5)
            taruh(buf, bas_jalan(hz(["C", "G", "A", "F"][(i // 4) % 4], 2), b * 0.5), i * b, 0.45)
        buf = gema(buf, 0.8, 0.1)[: len(buf)]
    else:  # sinematik
        for i in range(int(D / 4) + 1):
            ak = AKOR_MINOR[i % len(AKOR_MINOR)]
            taruh(buf, pad([hz(n, 3) for n in ak] + [hz(ak[0], 2)], 4.6, 1.0), i * 4, 0.5)
            taruh(buf, kick(0.8) * 0.9, i * 4, 0.7)
        buf = gema(buf, 3.0, 0.3)[: len(buf)]
    buf = buf[: int(D * SR)]
    f = min(len(buf), int(0.8 * SR))
    buf[-f:] *= np.linspace(1, 0, f)
    return buf


def main():
    ap = argparse.ArgumentParser(description="SFX & musik buatan kode")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a1 = sub.add_parser("sfx"); a1.add_argument("--dir", default="kerja/sfx"); a1.add_argument("--hanya", nargs="*")
    a2 = sub.add_parser("musik")
    a2.add_argument("--gaya", default="noir"); a2.add_argument("--durasi", type=float); a2.add_argument("--out", default="kerja/musik.wav")
    a2.add_argument("--gaya2"); a2.add_argument("--ganti", type=float); a2.add_argument("--seed", type=int, default=3)
    a2.add_argument("--bpm", type=float); a2.add_argument("--timeline")
    a = ap.parse_args()
    if a.cmd == "sfx":
        for nm in (a.hanya or SFX):
            tulis(os.path.join(a.dir, nm + ".wav"), sfx(nm))
        print(f"{len(a.hanya or SFX)} SFX -> {a.dir}")
        return
    if a.timeline:
        tl = json.load(open(a.timeline, encoding="utf-8"))
        m = tl.get("musik", {})
        a.durasi = a.durasi or tl.get("durasi")
        a.gaya = m.get("gaya", a.gaya); a.gaya2 = a.gaya2 or m.get("gaya2"); a.ganti = a.ganti or m.get("ganti_t")
    if not a.durasi:
        raise SystemExit("isi --durasi atau --timeline")
    D = a.durasi + 0.5
    x = musik(a.gaya, D, a.seed, a.bpm)
    if a.gaya2 and a.ganti:
        y = musik(a.gaya2, D, a.seed + 1, a.bpm)
        g = np.clip((np.arange(len(x)) / SR - a.ganti + 0.5) / 1.0, 0, 1)  # crossfade 1 dtk
        y = np.pad(y, (0, max(0, len(x) - len(y))))[: len(x)]
        x = x * (1 - g) + y * g
    tulis(a.out, x)
    print(f"musik {a.gaya}{' -> ' + a.gaya2 + ' @' + str(a.ganti) if a.gaya2 and a.ganti else ''} {D:.1f} dtk -> {a.out}")


if __name__ == "__main__":
    main()
