#!/usr/bin/env python3
"""Ukur kehalusan gerak dari file .blend hasil bangun.py --simpan (butuh bpy: modul pip atau Blender).

Pakai:
  python alat/ukur_gerak.py kerja/adegan.blend [--json kerja/ukur.json]
  blender -b kerja/adegan.blend --python alat/ukur_gerak.py -- --json kerja/ukur.json

Yang diukur per tokoh:
  - telapak meluncur: geseran datar telapak (cm per frame) selama menapak lantai. Ideal hampir 0.
  - telapak tembus lantai: frame ketika dasar sepatu > 2 cm di bawah lantai.
  - telapak menapak melayang: frame ketika telapak yang menapak (menurut perencana) masih > 2 cm di atas lantai.
  - kaki mengayun menyeret: frame ketika kaki yang sedang melangkah (menurut perencana) < 1 cm dari lantai sambil
    bergerak > 2 cm/frame (khas R6: kaki kaku menggesek lantai), dan jarak lantai p10 kaki yang mengayun.
  - lonjakan sendi: frame dengan percepatan sudut > 6 derajat/frame^2 di dada, kepala, lengan. Benturan yang disengaja
    (gebrak, pukul, kaget) dan ayunan lengan saat lari wajar menyumbang; yang dicari adalah lonjakan di gerak biasa.
  - kehalusan: rata-rata |percepatan sudut| badan atas (derajat/frame^2). Makin kecil makin mulus.
"""
import json, math, os, sys

import bpy
from mathutils import Vector


def argumen():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    o = {"blend": None, "json": None}
    i = 0
    while i < len(argv):
        if argv[i] == "--json":
            o["json"] = argv[i + 1]
            i += 2
            continue
        if argv[i].endswith(".blend"):
            o["blend"] = argv[i]
        i += 1
    return o


def dasar_sepatu(ob):
    """Titik tengah dasar sepatu (dunia) + z terendah dari 8 sudut kotak."""
    M = ob.matrix_world
    sudut = [M @ Vector(c) for c in ob.bound_box]
    zmin = min(c.z for c in sudut)
    tengah = sum(sudut, Vector()) / 8.0
    return Vector((tengah.x, tengah.y, zmin))


def main():
    o = argumen()
    if o["blend"]:
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(o["blend"]))
    sc = bpy.context.scene
    tokoh = sorted({ob.name.split(".")[0] for ob in bpy.data.objects if ob.name.endswith(".akar")})
    hasil = {}
    for tid in tokoh:
        sepatu = [bpy.data.objects.get(f"{tid}.sepatu_ka"), bpy.data.objects.get(f"{tid}.sepatu_ki")]
        sepatu = [x for x in sepatu if x is not None]
        sendi = [bpy.data.objects.get(f"{tid}.{n}") for n in ("dada", "kepala", "lengan_atas_ka", "lengan_atas_ki", "lengan_bawah_ka", "lengan_bawah_ki")]
        sendi = [x for x in sendi if x is not None]
        jejak = {x.name: [] for x in sepatu}
        rot = {x.name: [] for x in sendi}
        akar = bpy.data.objects.get(f"{tid}.akar")
        ada_status = akar is not None and "tumpu_ka" in akar.keys()
        status = {x.name: [] for x in sepatu}
        for f in range(sc.frame_start, sc.frame_end + 1):
            sc.frame_set(f)
            for x in sepatu:
                jejak[x.name].append(dasar_sepatu(x))
                if ada_status:
                    status[x.name].append(float(akar.get("tumpu_" + x.name.rsplit("_", 1)[-1], 0.0)) > 0.5)
            for x in sendi:
                rot[x.name].append([math.degrees(a) for a in x.rotation_euler])
        geser, tembus, n_tapak, ayun_z, seret, melayang = [], 0, 0, [], 0, 0
        for nm, titik in jejak.items():
            for i in range(1, len(titik)):
                a, b = titik[i - 1], titik[i]
                if b.z < -0.02:
                    tembus += 1
                # menapak: status perencana kalau ada (bangun.py baru), kalau tidak: dekat lantai
                menapak = (status[nm][i - 1] and status[nm][i]) if ada_status else (a.z < 0.03 and b.z < 0.03)
                if menapak:
                    n_tapak += 1
                    geser.append(math.hypot(b.x - a.x, b.y - a.y) * 100.0)
                    melayang += ada_status and b.z > 0.02
                elif ada_status and not status[nm][i]:
                    ayun_z.append(b.z * 100.0)
                    seret += b.z < 0.01 and math.hypot(b.x - a.x, b.y - a.y) > 0.02
        acc = []
        lonjak = 0
        for nm, seri in rot.items():
            for i in range(1, len(seri) - 1):
                m = max(abs(seri[i + 1][k] - 2 * seri[i][k] + seri[i - 1][k]) for k in range(3))
                acc.append(m)
                lonjak += m > 6.0
        geser.sort()
        hasil[tid] = {
            "frame_menapak": n_tapak,
            "telapak_meluncur_rata2_cm": round(sum(geser) / len(geser), 2) if geser else 0.0,
            "telapak_meluncur_p95_cm": round(geser[int(0.95 * (len(geser) - 1))], 2) if geser else 0.0,
            "telapak_meluncur_total_cm": round(sum(geser), 1),
            "frame_tembus_lantai": tembus,
            "ayun_menyeret_frame": seret,  # kaki yang sedang mengayun tetapi menggesek/menembus lantai (<1 cm) sambil bergerak
            "menapak_melayang_frame": melayang if ada_status else None,  # telapak menapak tapi sudut terendahnya > 2 cm di atas lantai
            "ayun_jarak_lantai_p10_cm": round(sorted(ayun_z)[int(0.10 * (len(ayun_z) - 1))], 1) if ayun_z else None,
            "lonjakan_sendi": lonjak,
            "percepatan_sudut_rata2": round(sum(acc) / len(acc), 3) if acc else 0.0,
        }
    teks = json.dumps(hasil, ensure_ascii=False, indent=1)
    print(teks)
    if o["json"]:
        with open(o["json"], "w", encoding="utf-8") as fh:
            fh.write(teks)


if __name__ == "__main__":
    main()
