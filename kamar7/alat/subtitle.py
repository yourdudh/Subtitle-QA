#!/usr/bin/env python3
"""Subtitle dialog dari timeline -> kerja/sub.ass (dibakar ke video oleh rakit_video.py).

Pakai:
  python alat/subtitle.py --timeline kerja/timeline.json --out kerja/sub.ass [--gaya tiktok|film|tanpa] [--nama] [--kapital]
Gaya:
  tiktok  (bawaan 9:16) potongan 2-4 kata, Anton besar putih bergaris hitam, warna per tokoh, efek pop kecil.
          Posisinya di atas area tombol TikTok/Reels (y sekitar 1380 dari 1920).
  film    (bawaan 16:9) satu-dua baris Inter tebal di bawah, seperti film. Cocok untuk YouTube panjang.
  tanpa   tidak ada subtitle (file kosong) - YouTube bisa memakai CC terpisah.
--nama: tampilkan nama tokoh sebelum kalimat (film). --kapital: huruf besar semua (tiktok).
Warna tokoh: isi "warna_sub": "#FFE14D" di tokoh pada adegan.json; kalau kosong dipilih otomatis.
Waktu potongan dibagi sebanding jumlah huruf di dalam durasi baris dialognya (cukup rapat untuk dialog).
"""
import argparse, json, os, re

PALET = ["#FFFFFF", "#FFE14D", "#7FE3FF", "#FF9F7F", "#B9FF8A"]


def ts(t):
    t = max(0.0, t)
    h = int(t // 3600); m = int(t % 3600 // 60); s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def ass_warna(hx):
    hx = hx.lstrip("#")
    return f"&H00{hx[4:6]}{hx[2:4]}{hx[0:2]}".upper()


def potong(teks, maks=4, maks_huruf=22):
    kata = teks.split()
    out, cur = [], []
    for k in kata:
        if cur and (len(cur) >= maks or len(" ".join(cur + [k])) > maks_huruf):
            out.append(" ".join(cur)); cur = []
        cur.append(k)
        if re.search(r"[.!?,…]$", k):
            if len(cur) == 1 and out and not re.search(r"[.!?,…]$", out[-1]) and len(out[-1] + " " + k) <= maks_huruf + 4:
                out[-1] += " " + k  # kata penutup kalimat ikut potongan sebelumnya, jangan dibawa ke kalimat baru
            else:
                out.append(" ".join(cur))
            cur = []
    if cur:
        out.append(" ".join(cur))
    return out


def bungkus(teks, lebar=42):
    kata, baris, cur = teks.split(), [], ""
    for k in kata:
        if cur and len(cur) + 1 + len(k) > lebar:
            baris.append(cur); cur = k
        else:
            cur = (cur + " " + k).strip()
    if cur:
        baris.append(cur)
    return baris


def main():
    ap = argparse.ArgumentParser(description="Subtitle dialog")
    ap.add_argument("--timeline", default="kerja/timeline.json")
    ap.add_argument("--out", default="kerja/sub.ass")
    ap.add_argument("--gaya"); ap.add_argument("--nama", action="store_true"); ap.add_argument("--kapital", action="store_true")
    a = ap.parse_args()
    tl = json.load(open(a.timeline, encoding="utf-8"))
    potret = tl.get("format", "9:16") == "9:16"
    W, H = (1080, 1920) if potret else (1920, 1080)
    gaya = a.gaya or ("tiktok" if potret else "film")
    warna = {}
    nama = {}
    for i, t in enumerate(tl.get("tokoh", [])):
        warna[t["id"]] = t.get("warna_sub") or PALET[i % len(PALET)]
        nama[t["id"]] = t.get("nama", t["id"])
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TikTok,Anton,{104 if potret else 72},&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,0,0,0,0,100,100,1,0,1,7,2,2,60,60,{540 if potret else 90},1
Style: Film,Inter ExtraBold,{50 if potret else 52},&H00FFFFFF,&H00FFFFFF,&H00101010,&H8C000000,0,0,0,0,100,100,0,0,1,3,2,2,90,90,{420 if potret else 64},1
Style: Nama,Inter ExtraBold,{40 if potret else 40},&H00FFFFFF,&H00FFFFFF,&H00101010,&H8C000000,0,0,0,0,100,100,0,0,1,3,2,2,90,90,{420 if potret else 64},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    if gaya != "tanpa":
        for d in tl.get("dialog", []):
            teks = re.sub(r"\s+", " ", d.get("teks", "")).strip()
            if not teks:
                continue
            t0, t1 = float(d["mulai"]), float(d["akhir"])
            col = ass_warna(warna.get(d.get("tokoh"), "#FFFFFF"))
            if gaya == "tiktok":
                bagian = potong(teks.upper() if a.kapital else teks)
                total = sum(len(b) for b in bagian) or 1
                t = t0
                for b in bagian:
                    dur = (t1 - t0) * len(b) / total
                    pop = r"{\fscx86\fscy86\t(0,90,\fscx100\fscy100)}"
                    ev.append(f"Dialogue: 0,{ts(t)},{ts(t + dur)},TikTok,,0,0,0,,{pop}{{\\c{col}}}{b}")
                    t += dur
            else:
                baris = bungkus(teks, 42 if not potret else 30)
                grup = [baris[i:i + 2] for i in range(0, len(baris), 2)]
                total = sum(len(" ".join(g)) for g in grup) or 1
                t = t0
                for g in grup:
                    dur = (t1 - t0) * len(" ".join(g)) / total
                    awal = f"{{\\c{col}}}{nama.get(d.get('tokoh'), '')}: {{\\c&H00FFFFFF&}}" if a.nama else ""
                    ev.append(f"Dialogue: 0,{ts(t)},{ts(t + dur)},Film,,0,0,0,,{awal}" + r"\N".join(g))
                    t += dur
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        fh.write(head + "\n".join(ev) + "\n")
    print(f"subtitle {gaya}: {len(ev)} potongan -> {a.out}")


if __name__ == "__main__":
    main()
