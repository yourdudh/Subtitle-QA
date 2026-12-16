#!/usr/bin/env python3
"""Susun timeline: adegan.json (waktu relatif per shot) -> kerja/timeline.json (waktu mutlak) untuk blender/bangun.py.

Pakai:
  python alat/susun_waktu.py adegan.json                 # tulis kerja/timeline.json + kerja/dialog_daftar.json
  python alat/susun_waktu.py adegan.json --cek           # cuma laporan ritme, tidak menulis apa-apa
Opsi: --kerja kerja  --wps 2.6 (kata per detik kalau audio dialog belum ada)

Durasi tiap baris dialog diambil dari file audio kerja/dialog/<id>.mp3|wav|m4a kalau sudah ada (ffprobe), kalau
belum ditebak dari jumlah kata. Jadi: jalankan sekali untuk draf (tebakan), lalu jalankan LAGI setelah audio dialog
dibuat supaya shot, gerak mulut, dan subtitle pas dengan suara.
Gerak mulut (lip-sync) dihitung dari keras-pelan audio per frame.
"""
import argparse, json, math, os, re, shutil, struct, subprocess, sys

WPS = {"id": 2.6, "en": 2.8}


def bersih(teks):
    """Buang tag ekspresi ElevenLabs [tertawa] [berbisik] dari teks subtitle."""
    return re.sub(r"\s+", " ", re.sub(r"\[[^\]]*\]", " ", teks)).strip()


def cari_audio(kerja, did):
    for ext in (".mp3", ".wav", ".m4a", ".ogg"):
        p = os.path.join(kerja, "dialog", did + ext)
        if os.path.exists(p):
            return p
    return None


def durasi_audio(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        return None


def amplop(p, fps):
    """RMS per frame (mono 16 kHz) -> daftar nilai 0..1, plus waktu mulai suara (detik, buang hening awal)."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"], capture_output=True)
    raw = r.stdout
    n = len(raw) // 2
    if n == 0:
        return [], 0.0
    s = struct.unpack(f"<{n}h", raw[: n * 2])
    per = int(16000 / fps)
    rms = []
    for i in range(0, n, per):
        blok = s[i:i + per]
        rms.append(math.sqrt(sum(x * x for x in blok) / max(1, len(blok))) / 32768.0)
    puncak = max(rms) or 1.0
    return [x / puncak for x in rms], 0.0


def mulut_dari_amplop(env, t0, fps):
    """Amplop -> bentuk mulut: 0 tutup, 1 buka kecil, 2 buka lebar. Ambang mengikuti level baris itu sendiri, dan mulut
    yang terbuka terus > 4 frame diselingi bentuk lebih kecil supaya berirama seperti suku kata (tidak menganga beku)."""
    if not env:
        return [[round(t0, 3), 0]]
    urut = sorted(env)
    med = urut[len(urut) // 2]
    hi, lo = max(0.45, med * 1.1), max(0.1, med * 0.4)
    out, st, lama = [], -1, 0
    for i, v in enumerate(env):
        baru = 2 if v > hi else (1 if v > lo else 0)
        if baru == st and st > 0:
            lama += 1
            if lama >= 4:
                baru, lama = st - 1, 0
        elif baru != st:
            lama = 0
        if baru != st:
            out.append([round(t0 + i / fps, 3), baru])
            st = baru
    out.append([round(t0 + len(env) / fps, 3), 0])
    return out


def muat_pemain(nama, dasar):
    kandidat = [nama, os.path.join(dasar, nama), os.path.join(dasar, "pemain", nama), os.path.join(dasar, "pemain", nama + ".json"),
                os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "pemain", nama + ".json")]
    for p in kandidat:
        if os.path.isfile(p):
            with open(p, encoding="utf-8") as fh:
                return json.load(fh)
    raise SystemExit(f"pemain '{nama}' tidak ketemu (taruh di pemain/{nama}.json)")


def pakai_pemain(ad, dasar):
    """Gabungkan spesifikasi pemain siap pakai (badan, baju, rambut, pose duduk, suara) dengan tokoh di adegan.json.
    Field yang ditulis di adegan.json (posisi, hadap, pose, ekspresi, tampil, gaya, ...) menimpa field pemain."""
    pm = muat_pemain(ad["pemain"], dasar)
    daftar = pm.get("tokoh", {})
    hasil = []
    for t in ad.get("tokoh", []):
        dasar_ = daftar.get(t.get("seperti", t.get("id")))   # "seperti": "MIST" = salinan pemain lain dengan id baru
        if not dasar_:
            hasil.append(t)
            continue
        g = json.loads(json.dumps(dasar_))
        gaya_duduk, gaya_berdiri = g.pop("gaya_duduk", None), g.pop("gaya_berdiri", None)
        for k in ("catatan", "suara_cadangan"):
            g.pop(k, None)
        g.update(t)
        g.pop("seperti", None)
        awal = gaya_duduk if g.get("pose") == "duduk" else gaya_berdiri
        if awal and "gaya" not in t:  # postur khas tokoh sejak frame pertama (tulis "gaya" sendiri di adegan untuk mengganti)
            g["gaya"] = [{"t": 0, "durasi": 0.1, "sendi": awal}]
        hasil.append(g)
    return hasil


def main():
    ap = argparse.ArgumentParser(description="adegan.json -> kerja/timeline.json")
    ap.add_argument("adegan")
    ap.add_argument("--kerja", default="kerja")
    ap.add_argument("--wps", type=float)
    ap.add_argument("--cek", action="store_true")
    a = ap.parse_args()
    with open(a.adegan, encoding="utf-8") as fh:
        ad = json.load(fh)
    if ad.get("pemain"):  # Low Poly Horror: tokoh diambil dari pemain/<nama>.json, field di adegan.json menang
        ad["tokoh"] = pakai_pemain(ad, os.path.dirname(os.path.abspath(a.adegan)))
    fps = int(ad.get("fps", 24))
    bahasa = ad.get("bahasa", "id")
    wps = a.wps or WPS.get(bahasa, 2.6)
    ids_tokoh = {t["id"] for t in ad.get("tokoh", [])}
    tl = {k: v for k, v in ad.items() if k not in ("shot",)}
    tl.update({"fps": fps, "shot": [], "aksi": [], "dialog": [], "efek": [], "sfx": [], "ekspresi": []})
    peringatan = []
    t = 0.0
    nomor = 0
    for si, sh in enumerate(ad.get("shot", [])):
        sid = sh.get("id") or f"s{si + 1}"
        mulai = t
        kursor = float(sh.get("awal", 0.25))
        akhir_dialog = 0.0
        for dl in sh.get("dialog", []):
            nomor += 1
            did = dl.get("id") or f"d{nomor:02d}"
            if dl.get("tokoh") not in ids_tokoh:
                peringatan.append(f"{sid}: dialog {did} memakai tokoh '{dl.get('tokoh')}' yang tidak ada")
            teks = dl.get("teks", "")
            audio = cari_audio(a.kerja, did)
            dur = durasi_audio(audio) if audio else None
            tebakan = dur is None
            if dur is None:
                dur = max(0.8, len(bersih(teks).split()) / wps + 0.25)
            t_rel = float(dl["t"]) if "t" in dl else kursor + float(dl.get("jeda", 0.0))
            baris = {"id": did, "tokoh": dl.get("tokoh"), "teks": bersih(teks), "teks_tts": teks, "mulai": round(mulai + t_rel, 3),
                     "akhir": round(mulai + t_rel + dur, 3), "ekspresi": dl.get("ekspresi"), "tebakan": tebakan}
            if audio:
                baris["audio"] = os.path.relpath(audio)
                env, _ = amplop(audio, fps)
                baris["mulut"] = mulut_dari_amplop(env, baris["mulai"], fps)
                baris["amplop"] = [round(x, 3) for x in env]   # Low Poly Horror v2: lip-sync shape key per frame
            tl["dialog"].append(baris)
            if dl.get("ekspresi"):
                tl["ekspresi"].append({"tokoh": dl["tokoh"], "t": baris["mulai"], "ekspresi": dl["ekspresi"]})
            if dl.get("gestur", True) is not False:
                tl["aksi"].append({"tokoh": dl["tokoh"], "jenis": "bicara", "t": baris["mulai"], "akhir": baris["akhir"],
                                   "id": did, "otomatis": True, "kuat": float(dl.get("gestur_kuat", 1.0)),
                                   "tanpa_tangan": dl.get("gestur", "kepala") == "kepala"})  # Low Poly Horror: bawaan angguk/geleng saja; "gestur": "tangan" untuk tangan ikut
            kursor = t_rel + dur + float(dl.get("jeda_sesudah", 0.15))
            akhir_dialog = max(akhir_dialog, t_rel + dur)
        akhir_aksi = 0.0
        for ak in sh.get("aksi", []):
            x = dict(ak)
            x["t"] = round(mulai + float(ak.get("t", 0)), 3)
            if x.get("tokoh") not in ids_tokoh:
                peringatan.append(f"{sid}: aksi {x.get('jenis')} memakai tokoh '{x.get('tokoh')}' yang tidak ada")
            tl["aksi"].append(x)
            if not ak.get("lewat_shot"):  # aksi panjang yang sengaja melewati akhir shot tidak memanjangkan shot
                akhir_aksi = max(akhir_aksi, float(ak.get("t", 0)) + float(ak.get("durasi", 0.6)) + float(ak.get("tahan", 0)))
        for e in sh.get("ekspresi", []):
            tl["ekspresi"].append({"tokoh": e["tokoh"], "t": round(mulai + float(e.get("t", 0)), 3), "ekspresi": e["ekspresi"]})
        for e in sh.get("efek", []):
            x = dict(e); x["t"] = round(mulai + float(e.get("t", 0)), 3); x["shot"] = sid
            tl["efek"].append(x)
        for s in sh.get("sfx", []):
            x = dict(s); x["t"] = round(mulai + float(s.get("t", 0)), 3)
            tl["sfx"].append(x)
        dur_shot = float(sh.get("durasi", 0)) or 0.0
        perlu = max(akhir_dialog + float(sh.get("ekor", 0.35)), akhir_aksi + 0.2, 0.6)
        if dur_shot and dur_shot + 1e-3 < akhir_dialog:
            peringatan.append(f"{sid}: durasi {dur_shot:.2f} dtk lebih pendek dari dialognya ({akhir_dialog:.2f}); dipanjangkan")
        dur_shot = max(dur_shot, perlu) if dur_shot else max(perlu, 2.0 if not sh.get("dialog") else perlu)
        dur_shot = round(dur_shot * fps) / fps
        k = dict(sh.get("kamera", {}))
        out = {"id": sid, "mulai": round(mulai, 3), "akhir": round(mulai + dur_shot, 3), "kamera": k,
               "transisi": sh.get("transisi", "potong"), "grade": sh.get("grade"), "judul": sh.get("judul")}
        tl["shot"].append(out)
        t = mulai + dur_shot
    tl["durasi"] = round(t, 3)
    tl["total_frame"] = int(math.ceil(t * fps))
    # benda yang muncul/hilang: {"shot": "s8", "t": 0.2, "lihat": true} -> detik mutlak
    awal_shot = {s["id"]: s["mulai"] for s in tl["shot"]}
    benda = []
    for b in ad.get("benda", []):
        b = dict(b)
        if b.get("tampil"):
            b["tampil"] = [{"t": round(awal_shot.get(g.get("shot"), 0.0) + float(g.get("t", 0)), 3), "lihat": g.get("lihat", True)}
                           for g in b["tampil"]]
        if isinstance(b.get("layar_mati"), dict):  # {"shot": "s04", "t": 2.4} -> detik mutlak
            g = b["layar_mati"]
            b["layar_mati"] = round(awal_shot.get(g.get("shot"), 0.0) + float(g.get("t", 0)), 3)
        for kunci in ("gerak", "putar_roda", "goyang", "buka"):  # kendaraan bergerak (Des 2026): {"shot": "s4", "t": 0.5, ...} -> detik mutlak
            if b.get(kunci):
                b[kunci] = [dict(g, t=round((awal_shot.get(g["shot"], 0.0) if g.get("shot") else 0.0) + float(g.get("t", 0)), 3))
                            for g in b[kunci]]
        benda.append(b)
    tl["benda"] = benda
    for tk in tl.get("tokoh", []):  # tokoh muncul/hilang per shot (Des 2026): {"shot": "s05", "t": 0, "lihat": false}
        if tk.get("tampil"):
            tk["tampil"] = [{"t": round(awal_shot.get(g.get("shot"), 0.0) + float(g.get("t", 0)), 3), "lihat": g.get("lihat", True)}
                            for g in tk["tampil"]]
    # musik: ganti mood di shot tertentu
    mus = dict(ad.get("musik", {}))
    if mus.get("ganti_di_shot"):
        for sh in tl["shot"]:
            if sh["id"] == mus["ganti_di_shot"]:
                mus["ganti_t"] = sh["mulai"]
    if mus.get("hening"):  # [{"shot": "s5", "t": 0.4, "durasi": 1.5}] -> [[t0, t1]] detik mutlak (musik dimatikan sesaat)
        mulai_shot = {sh["id"]: sh["mulai"] for sh in tl["shot"]}
        mus["hening"] = [[round(mulai_shot.get(h.get("shot"), 0.0) + float(h.get("t", 0)), 3),
                          round(mulai_shot.get(h.get("shot"), 0.0) + float(h.get("t", 0)) + float(h.get("durasi", 1.0)), 3)]
                         if isinstance(h, dict) else list(h) for h in mus["hening"]]
    tl["musik"] = mus
    # laporan ritme
    durs = [s["akhir"] - s["mulai"] for s in tl["shot"]]
    rata = sum(durs) / len(durs) if durs else 0
    cpm = len(durs) / (t / 60) if t else 0
    tebak = sum(1 for d in tl["dialog"] if d["tebakan"])
    print(f"{len(durs)} shot · {t:.2f} dtk ({tl['total_frame']} frame @ {fps}) · rata-rata shot {rata:.2f} dtk · {cpm:.0f} potongan/menit")
    print(f"{len(tl['dialog'])} baris dialog ({tebak} durasinya masih tebakan, {len(tl['dialog']) - tebak} dari audio)")
    for s, d in zip(tl["shot"], durs):
        tanda = "  <- terlalu lama untuk dialog (pecah?)" if d > 4.5 and any(x for x in tl["dialog"] if s["mulai"] <= x["mulai"] < s["akhir"]) else ""
        print(f"  {s['id']:>4}  {s['mulai']:6.2f}-{s['akhir']:6.2f}  {d:4.2f} dtk  {s['kamera'].get('jenis', '?')}{tanda}")
    if rata > 3.2:
        peringatan.append(f"rata-rata shot {rata:.1f} dtk: gaya referensi 1,8-2,5 dtk untuk dialog/aksi (boleh lebih lama untuk suasana)")
    for p in peringatan:
        print("PERINGATAN:", p)
    if a.cek:
        return
    os.makedirs(a.kerja, exist_ok=True)
    with open(os.path.join(a.kerja, "timeline.json"), "w", encoding="utf-8") as fh:
        json.dump(tl, fh, ensure_ascii=False, indent=1)
    daftar = []
    suara = {tk["id"]: tk.get("suara", {}) for tk in ad.get("tokoh", [])}
    for d in tl["dialog"]:
        daftar.append({"id": d["id"], "tokoh": d["tokoh"], "teks_tts": d["teks_tts"], "teks": d["teks"],
                       "voice_id": suara.get(d["tokoh"], {}).get("voice_id"), "ada_audio": not d["tebakan"]})
    with open(os.path.join(a.kerja, "dialog_daftar.json"), "w", encoding="utf-8") as fh:
        json.dump(daftar, fh, ensure_ascii=False, indent=1)
    karakter = sum(len(d["teks_tts"]) for d in daftar if not d["ada_audio"])
    print(f"-> {a.kerja}/timeline.json · {a.kerja}/dialog_daftar.json · dialog yang belum bersuara: {karakter} karakter")


if __name__ == "__main__":
    main()
