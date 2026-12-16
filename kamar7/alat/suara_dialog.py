#!/usr/bin/env python3
"""Mode PC: buat suara tiap baris dialog lewat API ElevenLabs (kunci API di PC user), satu file per baris.

Pakai (dari folder proyek, setelah susun_waktu.py membuat kerja/dialog_daftar.json):
  python alat/suara_dialog.py                    # hitung karakter & perkiraan kredit, belum membuat apa-apa
  python alat/suara_dialog.py --yes              # buat semua baris yang belum punya audio -> kerja/dialog/<id>.mp3
  python alat/suara_dialog.py --yes --hanya d03  # ulang satu baris
Voice ID per tokoh diambil dari adegan.json -> tokoh[].suara.voice_id (Claude mengisinya setelah mencari suara).
Kunci API: variabel ELEVEN_API_KEY atau file .env di folder proyek (ELEVEN_API_KEY=...). Jangan dibagikan.
Model eleven_v3 membaca tag ekspresi seperti [berbisik] [tertawa kecil] [teriak] dan mendukung Bahasa Indonesia.
Diadaptasi dari alat suara_elevenlabs.py di skill In This Town 3D.
"""
import argparse, json, os, sys, urllib.error, urllib.request


def kunci():
    k = os.environ.get("ELEVEN_API_KEY")
    if not k and os.path.exists(".env"):
        for baris in open(".env", encoding="utf-8"):
            if baris.startswith("ELEVEN_API_KEY="):
                k = baris.split("=", 1)[1].strip()
    return k


def main():
    ap = argparse.ArgumentParser(description="Suara dialog per baris (ElevenLabs API)")
    ap.add_argument("--daftar", default="kerja/dialog_daftar.json"); ap.add_argument("--adegan", default="adegan.json")
    ap.add_argument("--model", default="eleven_v3"); ap.add_argument("--yes", action="store_true"); ap.add_argument("--hanya", nargs="*")
    a = ap.parse_args()
    daftar = json.load(open(a.daftar, encoding="utf-8"))
    ad = json.load(open(a.adegan, encoding="utf-8"))
    suara = {t["id"]: (t.get("suara") or {}).get("voice_id") for t in ad.get("tokoh", [])}
    kerja = [d for d in daftar if (a.hanya and d["id"] in a.hanya) or (not a.hanya and not d.get("ada_audio"))]
    total = sum(len(d["teks_tts"]) for d in kerja)
    tanpa = sorted({d["tokoh"] for d in kerja if not suara.get(d["tokoh"])})
    print(f"{len(kerja)} baris · {total} karakter (perkiraan kredit ElevenLabs sekitar itu, tergantung model & paket)")
    if tanpa:
        sys.exit(f"Tokoh tanpa voice_id di adegan.json: {', '.join(tanpa)}")
    if not a.yes:
        sys.exit("Belum dibuat. Jalankan lagi dengan --yes setelah biayanya disetujui.")
    k = kunci()
    if not k:
        sys.exit("Set ELEVEN_API_KEY (variabel lingkungan atau file .env).")
    os.makedirs("kerja/dialog", exist_ok=True)
    for d in kerja:
        body = {"text": d["teks_tts"], "model_id": a.model,
                "voice_settings": {"stability": 0.35, "similarity_boost": 0.8, "style": 0.45, "use_speaker_boost": True}}
        if ad.get("bahasa") and a.model != "eleven_v3":
            body["language_code"] = ad["bahasa"]
        req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{suara[d['tokoh']]}?output_format=mp3_44100_128",
                                     data=json.dumps(body).encode(), method="POST",
                                     headers={"xi-api-key": k, "Content-Type": "application/json", "Accept": "audio/mpeg"})
        try:
            with urllib.request.urlopen(req, timeout=300) as r, open(f"kerja/dialog/{d['id']}.mp3", "wb") as f:
                f.write(r.read())
            print("ok", d["id"], d["tokoh"], d["teks"][:50])
        except urllib.error.HTTPError as e:
            sys.exit(f"ElevenLabs menolak {d['id']} ({e.code}): {e.read().decode('utf-8', 'replace')[:300]}")
    print("Selesai. Jalankan lagi: python alat/susun_waktu.py adegan.json  (supaya shot & gerak mulut ikut panjang suara)")


if __name__ == "__main__":
    main()
