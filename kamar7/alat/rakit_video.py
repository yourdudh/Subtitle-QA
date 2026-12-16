#!/usr/bin/env python3
"""Rakit frame + mix audio + subtitle jadi MP4, sekaligus "pasca sinematik" gaya referensi:
grading (noir hangat / teal-oranye / dua nada / dingin / merah), bloom, aberasi kromatik tipis, vinyet, grain film,
sisipan hitam-putih, kilat putih di benturan, teks judul, letterbox 2,39:1 (16:9), fade masuk/keluar.

Pakai:
  python alat/rakit_video.py --frames frames --timeline kerja/timeline.json --audio kerja/mix.wav --subtitle kerja/sub.ass --out hasil/video.mp4
Opsi:
  --grade auto|noir_hangat|teal_oranye|dua_nada|dingin|merah|netral|none   (auto = dari suasana set)
  --glow 0.35  --vinyet 0.35  --grain 4  --ca 1.5 (piksel)  --kilat (kilat putih 2 frame di gebrak/tembakan/pukulan)
  --letterbox (16:9 saja, bar hitam 2,39:1)  --langkah 2 (frame animatic tiap 2)  --preview (cepat, kualitas lebih rendah)
Frame kecil (render draf cloud) diperbesar ke 1080x1920 / 1920x1080 dengan lanczos + sedikit unsharp.
File lama tidak ditimpa: hasil/video.mp4 -> video_v2.mp4, dst.
"""
import argparse, glob, json, os, re, shutil, subprocess, sys

GRADE = {
    "noir_hangat": "colorbalance=rs=-0.03:bs=0.05:rm=0.04:bm=-0.04:rh=0.05:gh=0.01:bh=-0.05,eq=contrast=1.08:saturation=1.05,curves=all='0/0 0.1/0.05 0.5/0.49 1/1'",
    "teal_oranye": "colorbalance=rs=-0.08:gs=-0.01:bs=0.08:rm=0.02:bm=-0.02:rh=0.08:gh=0.02:bh=-0.08,eq=contrast=1.1:saturation=1.12,curves=all='0/0 0.1/0.05 1/1'",
    "dua_nada": "colorbalance=rs=-0.05:bs=0.10:rm=0.05:bm=-0.03:rh=0.04:bh=-0.04,eq=contrast=1.1,curves=all='0/0 0.1/0.05 1/1'",
    "dingin": "colorbalance=rs=-0.05:gs=0.01:bs=0.08:rm=-0.03:bm=0.05:rh=-0.02:bh=0.03,eq=contrast=1.06:saturation=0.9",
    "merah": "colorbalance=rs=0.05:rm=0.12:gm=-0.05:bm=-0.05,eq=contrast=1.12:saturation=1.1,curves=all='0/0 0.1/0.04 1/1'",
    "netral": "eq=contrast=1.05:saturation=1.03",
    # hangat sinematik (ring tinju): bayangan cokelat pekat, tengah & sorotan amber, hitam ditekan, sorotan dilunakkan
    "hangat_sinema": "colorbalance=rs=0.03:gs=0.0:bs=-0.03:rm=0.07:gm=0.015:bm=-0.07:rh=0.06:gh=0.02:bh=-0.08,eq=contrast=1.12:saturation=1.08,curves=all='0/0 0.1/0.045 0.5/0.5 0.9/0.89 1/0.97'",
    # waktu & cuaca (Des 2026): pagi segar sejuk, sore keemasan, horor hijau-sian pucat
    "pagi_lembut": "colorbalance=rs=-0.02:bs=0.04:rh=0.03:bh=-0.02,eq=contrast=1.03:saturation=1.02,curves=all='0/0.02 0.5/0.51 1/0.98'",
    "emas": "colorbalance=rs=0.02:bs=-0.02:rm=0.06:gm=0.02:bm=-0.06:rh=0.07:gh=0.03:bh=-0.07,eq=contrast=1.08:saturation=1.1,curves=all='0/0 0.1/0.05 0.9/0.9 1/0.97'",
    "horor": "colorbalance=rs=-0.05:gs=0.03:bs=0.02:rm=-0.04:gm=0.03:rh=-0.02:gh=0.02,eq=contrast=1.12:saturation=0.75,curves=all='0/0 0.15/0.07 1/0.95'",
    # true crime malam (Des 2026): bayangan biru dingin, warna diredam, sorotan hangat (lampu mobil/beranda) tetap hangat
    "true_crime": "colorbalance=rs=-0.06:gs=-0.01:bs=0.07:rm=-0.02:bm=0.03:rh=0.04:gh=0.01:bh=-0.03,eq=contrast=1.1:saturation=0.82,curves=all='0/0.012 0.15/0.08 0.5/0.48 1/0.97'",
}
# grade mengikuti preset cahaya (blender/preset_cahaya.json): nama suasana apa pun -> preset -> grade
with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "blender", "preset_cahaya.json"), encoding="utf-8") as _fh:
    _PC = json.load(_fh)


def grade_suasana(nama):
    n = str(nama or "").strip().lower()
    key = n.upper() if n.upper() in _PC["grade"] else _PC["alias"].get(n, _PC["bawaan"])
    return _PC["grade"][key]


def nama_bebas(out):
    if not os.path.exists(out):
        return out
    base, ext = os.path.splitext(out)
    base = re.sub(r"_v\d+$", "", base)
    n = 2
    while os.path.exists(f"{base}_v{n}{ext}"):
        n += 1
    return f"{base}_v{n}{ext}"


def esc(p):
    r = os.path.relpath(p).replace("\\", "/")
    for c in ["\\", ":", "'", "[", "]", ",", ";"]:
        r = r.replace(c, "\\" + c)
    return r


def main():
    ap = argparse.ArgumentParser(description="Rakit + pasca sinematik")
    ap.add_argument("--frames", default="frames"); ap.add_argument("--timeline", default="kerja/timeline.json")
    ap.add_argument("--audio"); ap.add_argument("--subtitle"); ap.add_argument("--out", default="hasil/video.mp4")
    ap.add_argument("--fonts"); ap.add_argument("--grade", default="auto")
    ap.add_argument("--glow", type=float, default=0.35); ap.add_argument("--vinyet", type=float, default=0.35)
    ap.add_argument("--grain", type=float, default=4); ap.add_argument("--ca", type=float, default=1.5)
    ap.add_argument("--kilat", action="store_true"); ap.add_argument("--letterbox", action="store_true")
    ap.add_argument("--langkah", type=int, default=1); ap.add_argument("--preview", action="store_true"); ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--denoise", type=float, default=0, help="hqdn3d sebelum diperbesar (mis. 4) untuk render bersampel rendah")
    a = ap.parse_args()
    here = os.path.dirname(os.path.abspath(__file__))
    fonts = a.fonts or next((p for p in (os.path.join(here, "..", "aset", "fonts"), "aset/fonts", "fonts") if os.path.isdir(p)), None)
    tl = json.load(open(a.timeline, encoding="utf-8"))
    fps = int(tl.get("fps", 24))
    potret = tl.get("format", "9:16") == "9:16"
    W, H = (1080, 1920) if potret else (1920, 1080)
    fs = sorted(glob.glob(os.path.join(a.frames, "f[0-9][0-9][0-9][0-9].jpg")))
    if not fs:
        sys.exit(f"Tidak ada frame f0000.jpg dst. di {a.frames}")
    idx = [int(os.path.basename(f)[1:5]) for f in fs]
    step = max(1, a.langkah)
    pilih = [(i, f) for i, f in zip(idx, fs) if (i - idx[0]) % step == 0]
    hilang = sorted(set(range(idx[0], idx[-1] + 1, step)) - set(i for i, _ in pilih))
    if hilang:
        sys.exit(f"Ada {len(hilang)} frame hilang (mis. {hilang[:8]}). Render lagi dengan --lanjut.")
    sumber = a.frames
    if step > 1 or idx[0] != 0:
        sumber = a.frames.rstrip("/\\") + "_urut"
        shutil.rmtree(sumber, ignore_errors=True); os.makedirs(sumber)
        for n, (i, f) in enumerate(pilih):
            dst = os.path.join(sumber, f"f{n:04d}.jpg")
            try:
                os.link(f, dst)
            except OSError:
                shutil.copyfile(f, dst)
    from PIL import Image
    w0, h0 = Image.open(fs[0]).size
    D = len(pilih) * step / fps
    t0 = idx[0] / fps
    rantai = []
    if a.denoise > 0:  # redam bintik render EEVEE sampel rendah, sebelum diperbesar
        rantai.append(f"hqdn3d={a.denoise:g}:{a.denoise * 0.75:g}:{a.denoise * 1.5:g}:{a.denoise * 1.5:g}")
    if (w0, h0) != (W, H):
        rantai.append(f"scale={W}:{H}:flags=lanczos")
        if w0 < W:
            rantai.append("unsharp=5:5:0.55:5:5:0.0")
    g = a.grade
    if g == "auto":
        g = grade_suasana(tl.get("set", {}).get("suasana", ""))
    if g in GRADE:
        rantai.append(GRADE[g])
    rantai.append("format=gbrp")
    vf = "[0:v]" + ",".join(rantai)
    if a.glow > 0:
        vf += f",split[a][b];[b]curves=all='0/0 0.55/0 1/1',gblur=sigma={max(6, W // 60)}[g];[a][g]blend=all_mode=screen:all_opacity={a.glow}"
    post = []
    if a.ca > 0:
        c = max(1, int(round(a.ca * W / 1080)))
        post.append(f"rgbashift=rh=-{c}:bh={c}")
    if a.vinyet > 0:
        post.append(f"vignette=angle={0.2 + 0.45 * min(1.0, a.vinyet):.3f}")
    # sisipan hitam-putih per shot ("grade": "bw")
    for sh in tl.get("shot", []):
        if (sh.get("grade") or "") in ("bw", "hitamputih"):
            s0, s1 = sh["mulai"] - t0, sh["akhir"] - t0
            post.append(f"hue=s=0:enable='between(t,{s0:.3f},{s1:.3f})'")
            post.append(f"eq=contrast=1.35:brightness=-0.03:enable='between(t,{s0:.3f},{s1:.3f})'")
    # transisi di akhir shot: putih (kilat 2 frame), hitam (kedip hitam), glitch (geser warna + derau 4 frame)
    for sh in tl.get("shot", [])[:-1]:
        tr, c = sh.get("transisi"), sh["akhir"] - t0
        if tr == "putih":
            post.append(f"drawbox=x=0:y=0:w=iw:h=ih:color=white@0.85:t=fill:enable='between(t,{c - 1 / fps:.3f},{c + 1 / fps:.3f})'")
        elif tr == "hitam":
            post.append(f"drawbox=x=0:y=0:w=iw:h=ih:color=black:t=fill:enable='between(t,{c - 2 / fps:.3f},{c + 2 / fps:.3f})'")
        elif tr == "glitch":
            post.append(f"rgbashift=rh=14:bh=-14:gv=6:enable='between(t,{c - 2 / fps:.3f},{c + 2 / fps:.3f})'")
            post.append(f"noise=alls=40:allf=t:enable='between(t,{c - 2 / fps:.3f},{c + 2 / fps:.3f})'")
    if a.grain > 0:
        post.append(f"noise=alls={a.grain:g}:allf=t+u")
    if a.kilat:
        kerja = os.path.dirname(os.path.abspath(a.timeline))
        p = os.path.join(kerja, "isyarat_aksi.json")
        if os.path.exists(p):
            for c in json.load(open(p, encoding="utf-8")):
                if c.get("jenis") in ("gebrak", "tembakan", "pukulan"):
                    k0 = c["t"] - t0
                    post.append(f"drawbox=x=0:y=0:w=iw:h=ih:color=white@0.45:t=fill:enable='between(t,{k0:.3f},{k0 + 2 / fps:.3f})'")
    # teks judul per shot ("judul": "TIGA JAM KEMUDIAN")
    tmpdir = os.path.join(os.path.dirname(os.path.abspath(a.timeline)), "_judul")
    os.makedirs(tmpdir, exist_ok=True)
    fontjudul = os.path.join(fonts, "Anton-Regular.ttf") if fonts else None
    for i, sh in enumerate(tl.get("shot", [])):
        if sh.get("judul") and fontjudul and os.path.exists(fontjudul):
            tf = os.path.join(tmpdir, f"j{i}.txt")
            open(tf, "w", encoding="utf-8").write(sh["judul"])
            s0, s1 = sh["mulai"] - t0, sh["akhir"] - t0
            post.append(f"drawtext=fontfile={esc(fontjudul)}:textfile={esc(tf)}:fontcolor=white:fontsize={int(H * (0.065 if potret else 0.12))}"
                        f":x=(w-text_w)/2:y=(h-text_h)/2:shadowcolor=black@0.6:shadowx=4:shadowy=4"
                        f":alpha='min(1,max(0,(t-{s0:.3f})/0.35))':enable='between(t,{s0:.3f},{s1:.3f})'")
    if a.letterbox and not potret:
        bar = int((H - W / 2.39) / 2)
        post.append(f"drawbox=x=0:y=0:w=iw:h={bar}:color=black:t=fill,drawbox=x=0:y=ih-{bar}:w=iw:h={bar}:color=black:t=fill")
    post.append("fade=t=in:st=0:d=0.25")
    post.append(f"fade=t=out:st={max(0, D - 0.45):.3f}:d=0.45")
    post.append("format=yuv420p")
    if a.subtitle and os.path.exists(a.subtitle):
        s = f"ass={esc(a.subtitle)}"
        if fonts:
            s += f":fontsdir={esc(fonts)}"
        post.append(s)
    vf += "," + ",".join(post) + "[v]"
    os.makedirs(os.path.dirname(os.path.abspath(a.out)) or ".", exist_ok=True)
    out = nama_bebas(a.out)
    cmd = ["ffmpeg", "-y", "-v", "error", "-stats", "-framerate", f"{fps / step:g}", "-i", os.path.join(sumber, "f%04d.jpg")]
    if a.audio and os.path.exists(a.audio):
        cmd += ["-ss", f"{t0:.3f}", "-i", a.audio]
    cmd += ["-filter_complex", vf, "-map", "[v]", "-r", str(fps)]
    if a.audio and os.path.exists(a.audio):
        cmd += ["-map", "1:a", "-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", str(23 if a.preview else a.crf), "-pix_fmt", "yuv420p", "-movflags", "+faststart", out]
    print("merakit", len(pilih), "frame", f"({w0}x{h0} -> {W}x{H})", "grade", g, "->", out)
    r = subprocess.run(cmd)
    shutil.rmtree(tmpdir, ignore_errors=True)
    if r.returncode:
        sys.exit("ffmpeg gagal (lihat pesan di atas).")
    info = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate:format=duration",
                                      "-of", "json", out], capture_output=True, text=True).stdout or "{}")
    v = next((x for x in info.get("streams", []) if x.get("codec_type") == "video"), {})
    ada_audio = any(x.get("codec_type") == "audio" for x in info.get("streams", []))
    print(f"selesai: {out}  {v.get('width')}x{v.get('height')}  {v.get('r_frame_rate')}  {float(info.get('format', {}).get('duration', 0)):.2f} dtk  audio={'ya' if ada_audio else 'tidak'}")


if __name__ == "__main__":
    main()
