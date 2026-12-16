#!/usr/bin/env python3
"""Unduh audio hasil ElevenLabs / pustaka SFX vidIQ / musik ke folder proyek.

Pakai:
  python alat/unduh.py daftar.json        # [{"url": "https://...", "ke": "kerja/dialog/d01.mp3"}, ...]
  python alat/unduh.py --url URL --ke kerja/sfx_unduh/whoosh.wav
Link bertanda tangan (ElevenLabs full_res_url, audioUrl vidIQ) kedaluwarsa dalam beberapa jam: unduh segera.
Di sandbox cloud Claude, domain seperti elevenlabsusercontent.com dan s3.us-east-1.amazonaws.com bisa diblokir;
pesan galatnya akan bilang begitu. Jalan keluarnya ada di referensi/audio-otomatis.md (izinkan domain, mode PC, atau
unggah manual).
"""
import argparse, json, os, sys, urllib.error, urllib.request


def unduh(url, ke):
    os.makedirs(os.path.dirname(os.path.abspath(ke)) or ".", exist_ok=True)
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (animasi-roblox-storytelling)"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r, open(ke, "wb") as f:
            f.write(r.read())
    except urllib.error.HTTPError as e:
        return f"HTTP {e.code}" + (" (kemungkinan domain diblokir proxy sandbox, atau link kedaluwarsa)" if e.code in (403, 407) else "")
    except Exception as e:
        return str(e)[:160]
    if os.path.getsize(ke) < 512:
        os.remove(ke)
        return "file terlalu kecil (bukan audio: link kedaluwarsa atau ditolak)"
    return None


def main():
    ap = argparse.ArgumentParser(description="Unduh audio")
    ap.add_argument("daftar", nargs="?"); ap.add_argument("--url"); ap.add_argument("--ke")
    a = ap.parse_args()
    item = json.load(open(a.daftar, encoding="utf-8")) if a.daftar else [{"url": a.url, "ke": a.ke}]
    gagal = 0
    for it in item:
        err = unduh(it["url"], it["ke"])
        print(("GAGAL  " + it["ke"] + "  " + err) if err else ("ok     " + it["ke"]))
        gagal += bool(err)
    sys.exit(1 if gagal else 0)


if __name__ == "__main__":
    main()
