"""Unduh tekstur foto CC0 dari Poly Haven ke aset/tekstur/<jenis>/ untuk mode PC (opsional).

blender/bangun.py otomatis memakai tekstur di aset/tekstur/<jenis>/ (atau folder --tekstur) untuk bata, beton, aspal,
plester, papan, dan kayu. Tanpa folder itu semua bahan tetap prosedural (bawaan, juga di cloud).
Cloud Claude tidak bisa mengakses polyhaven.com, jadi jalankan skrip ini di PC.

  python alat/unduh_tekstur_cc0.py --cari brick                 # daftar id tekstur berkategori 'brick'
  python alat/unduh_tekstur_cc0.py bata <id_aset>               # id dari alamat polyhaven.com/a/<id_aset>
  python alat/unduh_tekstur_cc0.py aspal <id_aset> --res 2k

Jenis: bata beton aspal plester papan kayu. Satu jenis = satu aset (folder lama dikosongkan dulu).
Aset Poly Haven berlisensi CC0 (domain publik). Data diambil lewat API publik Poly Haven: Powered by Poly Haven
(https://polyhaven.com). Unduhan manual dari ambientCG juga bisa: taruh file *_Color, *_Roughness, *_Displacement di folder
jenisnya (nama dikenali otomatis) dan tulis ukuran dunia nyatanya di info.json: {"ukuran_m": 2.0}.
"""
import argparse, json, os, shutil, sys, urllib.request

API = "https://api.polyhaven.com"
UA = {"User-Agent": "animasi-roblox-storytelling/1.0 (skill Claude; pengunduh tekstur CC0)"}
JENIS = ("bata", "beton", "aspal", "plester", "papan", "kayu")
PETA = {"diff": ("diffuse", "diff", "color", "albedo"), "rough": ("rough", "roughness"), "disp": ("displacement", "disp", "height")}
AKAR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def ambil(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return json.load(r)


def unduh(url, tujuan):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r, open(tujuan, "wb") as f:
        shutil.copyfileobj(r, f)


def main():
    ap = argparse.ArgumentParser(description="Unduh tekstur CC0 Poly Haven untuk bangun.py (mode PC)")
    ap.add_argument("jenis", nargs="?", choices=JENIS)
    ap.add_argument("aset", nargs="?", help="id aset Poly Haven (polyhaven.com/a/<id>)")
    ap.add_argument("--res", default="2k", help="1k / 2k / 4k (bawaan 2k)")
    ap.add_argument("--cari", help="kategori tekstur, mis. brick, asphalt, concrete, plaster, wood, floor")
    ap.add_argument("--folder", default=os.path.join(AKAR, "aset", "tekstur"))
    a = ap.parse_args()
    if a.cari:
        daftar = ambil(f"{API}/assets?type=textures&categories={a.cari}")
        for i, (aid, info) in enumerate(sorted(daftar.items(), key=lambda kv: -kv[1].get("download_count", 0))):
            if i >= 25:
                break
            print(f"{aid:32s} {info.get('name', '')}")
        print("Powered by Poly Haven (CC0)")
        return
    if not (a.jenis and a.aset):
        ap.error("butuh <jenis> <id_aset>, atau --cari <kategori>")
    berkas = ambil(f"{API}/files/{a.aset}")
    info = ambil(f"{API}/info/{a.aset}")
    tujuan = os.path.join(a.folder, a.jenis)
    if os.path.isdir(tujuan):
        shutil.rmtree(tujuan)
    os.makedirs(tujuan)
    dapat = []
    for akhiran, nama in PETA.items():
        kunci = next((k for k in berkas if k.lower() in nama), None)
        if not kunci:
            continue
        per_res = berkas[kunci]
        res = a.res if a.res in per_res else sorted(per_res)[0]
        fmt = next((f for f in ("jpg", "png", "exr") if f in per_res[res]), None)
        if not fmt:
            continue
        nama_file = f"{a.aset}_{akhiran}_{res}.{fmt}"
        print("unduh", nama_file)
        unduh(per_res[res][fmt]["url"], os.path.join(tujuan, nama_file))
        dapat.append(akhiran)
    if "diff" not in dapat:
        print("Peta warna tidak ditemukan. Kunci yang ada:", ", ".join(sorted(berkas)))
        sys.exit(1)
    dim = info.get("dimensions") or []
    ukuran = round(max(dim) / 1000.0, 3) if dim else 2.0
    json.dump({"ukuran_m": ukuran, "sumber": f"https://polyhaven.com/a/{a.aset}", "lisensi": "CC0",
               "catatan": "Powered by Poly Haven"}, open(os.path.join(tujuan, "info.json"), "w", encoding="utf-8"), indent=1)
    print(f"selesai: {tujuan} (ukuran dunia nyata {ukuran} m). Powered by Poly Haven (CC0).")


if __name__ == "__main__":
    main()
