# inspeksi_gerak.py: inspeksi status gerak sebelum render penuh (pola skill blender-motion-state-inspection).
# Mengumpulkan FAKTA per frame dari adegan yang sudah dibangun, bukan dari screenshot:
#   akar & arah hadap tiap tokoh, telapak vs lantai (tembus / melayang), telapak meluncur saat menapak, kaki menyilang,
#   lompatan arah hadap, bergerak tidak searah hadap, kepala/rambut menembus perabot/dinding/plafon (dikonfirmasi per
#   VERTEKS di ruang lokal benda, jadi kotak pembatas yang menggembung tidak jadi alarm palsu), tangan menembus daun meja,
#   badan tokoh saling tembus, tokoh melewati pintu yang masih tertutup.
#
# Pakai (cloud, modul bpy):
#   python3 blender/bangun.py -- --timeline kerja/timeline.json --out frames --kualitas draf --tanpa-render --simpan kerja/adegan.blend
#   python3 alat/inspeksi_gerak.py kerja/adegan.blend kerja/timeline.json kerja/inspeksi.json [langkah=2]
# Pakai (PC, Blender):
#   blender -b --python-exit-code 1 -P alat/inspeksi_gerak.py -- kerja/adegan.blend kerja/timeline.json kerja/inspeksi.json 2
# Keluaran: kerja/inspeksi.json (inventaris, baseline, angka maksimum, daftar temuan per shot) + ringkasan di layar.
# Aturan: temuan nyata diperbaiki di adegan.json (posisi tempat, gaya/pose_duduk, durasi aksi, target jalan) lalu
# inspeksi diulang sampai bersih SEBELUM render penuh. Lihat referensi/inspeksi-gerak.md.
import sys, json, math
import numpy as np
import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
blend, tl_path, out = argv[:3]
langkah = int(argv[3]) if len(argv) > 3 else 2
bpy.ops.wm.open_mainfile(filepath=blend)
sc = bpy.context.scene
tl = json.load(open(tl_path, encoding="utf-8"))
fps = tl["fps"]
total = int(tl.get("total_frame") or round(tl["durasi"] * fps))
shot_dari = lambda f: next((s["id"] for s in tl["shot"] if s["mulai"] * fps <= f < s["akhir"] * fps), tl["shot"][-1]["id"])
ids = [t["id"] for t in tl["tokoh"] if not t.get("narator") and f'{t["id"]}.akar' in bpy.data.objects]
BUKAN_HALANGAN = ("lantai", "karpet", "kabut", "langit", "tanah", "debu", "kaca", "jendela_kaca", "sinar", "noda", "genangan",
                  "plint", "lis_", "wainscot", "tirai", "selimut", "lukisan", "poster", "plat", "nomor", "lampu_darurat_kaca")
MIN_VERTEKS = 25          # tembus kepala/rambut baru dilaporkan kalau >= 25 verteks di dalam benda (ujung helai 1-2 cm diabaikan)


def aabb(ob, dg):
    e = ob.evaluated_get(dg)
    M = e.matrix_world
    pts = [M @ Vector(c) for c in e.bound_box]
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


def volume(a, b):
    v = 1.0
    for i in range(3):
        d = min(a[1][i], b[1][i]) - max(a[0][i], b[0][i])
        if d <= 0:
            return 0.0
        v *= d
    return v


def verteks_dunia(obs, dg):
    """Semua verteks objek (mesh/kurva yang sudah dievaluasi) di koordinat dunia, sebagai array numpy N x 3."""
    bag_ = []
    for o in obs:
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        n = len(me.vertices)
        if n:
            co = np.empty(n * 3, dtype=np.float64)
            me.vertices.foreach_get("co", co)
            M = np.array(e.matrix_world)
            co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
            bag_.append(co)
        e.to_mesh_clear()
    return np.concatenate(bag_) if bag_ else np.zeros((0, 3))


def verteks_di_dalam(vs, benda, m=0.004):
    """Hitung verteks yang benar-benar di dalam kotak lokal benda (bukan kotak dunia yang menggembung saat benda diputar)."""
    if not len(vs):
        return 0
    Mi = np.array(benda.matrix_world.inverted())
    q = vs @ Mi[:3, :3].T + Mi[:3, 3]
    bb = np.array([tuple(c) for c in benda.bound_box])
    mn, mx = bb.min(0) + m, bb.max(0) - m
    return int(np.all((q > mn) & (q < mx), axis=1).sum())


# ── 1. inventaris adegan
inv = {"mesh": 0, "kurva": 0, "kosong": 0, "kamera": 0, "lampu": 0}
for ob in bpy.data.objects:
    k = {"MESH": "mesh", "CURVE": "kurva", "EMPTY": "kosong", "CAMERA": "kamera", "LIGHT": "lampu"}.get(ob.type)
    if k:
        inv[k] += 1
bag = {}
for tid in ids:
    obs = [o for o in bpy.data.objects if o.name.startswith(tid + ".") and o.type in ("MESH", "CURVE")]
    bag[tid] = {
        "semua": obs,
        "kepala": [o for o in obs if ".kepala_m" in o.name or ".rambut" in o.name],
        "telapak": {s: [o for o in obs if o.name in (f"{tid}.r_sepatu_{s}", f"{tid}.r_sol_{s}")] for s in ("ka", "ki")},
        "tangan": {s: [o for o in obs if o.name == f"{tid}.r_tangan_{s}"] for s in ("ka", "ki")},
        "badan": [o for o in obs if o.name.endswith((".r_badan", ".r_panggul"))],
    }
kol_set = bpy.data.collections.get("Set")
statis = [o for o in (kol_set.all_objects if kol_set else bpy.data.objects) if o.type == "MESH"
          and not any(k in o.name for k in BUKAN_HALANGAN) and not o.name.startswith(tuple(t + "." for t in ids))]
daun_meja = [o for o in statis if o.name.startswith("meja") and o.name.endswith("_atas")]
dg = bpy.context.evaluated_depsgraph_get()
sc.frame_set(1)
kotak_statis = {o.name: (o, aabb(o, dg)) for o in statis}
akar = {tid: bpy.data.objects[f"{tid}.akar"] for tid in ids}
pintu = [o for o in bpy.data.objects if o.name.startswith("pintu") and o.name.endswith("_engsel")]
pintu_awal = {o.name: o.matrix_world.translation.copy() for o in pintu}

# ── 2. baseline (frame 1)
baseline = {}
for tid in ids:
    bx = [aabb(o, dg) for o in bag[tid]["semua"]]
    mn = [min(b[0][i] for b in bx) for i in range(3)]
    mx = [max(b[1][i] for b in bx) for i in range(3)]
    baseline[tid] = {"tinggi_m": round(mx[2] - mn[2], 3), "skala_akar": round(akar[tid].scale[0], 3),
                     "yaw_awal": round(math.degrees(akar[tid].matrix_world.to_euler().z), 1)}

# ── 3. sampel frame
temuan = []


def catat(f, tid, jenis, bukti):
    temuan.append({"frame": f, "shot": shot_dari(f), "tokoh": tid, "jenis": jenis, "bukti": bukti})


prev = {}
tapak = {tid: {"ka": None, "ki": None} for tid in ids}
meluncur_maks = {tid: 0.0 for tid in ids}
tembus_lantai_maks = {tid: 0.0 for tid in ids}
lompat_yaw_maks = {tid: 0.0 for tid in ids}
frames = list(range(1, total + 1, langkah))
for f in frames:
    sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    kotak_tokoh = {}
    for tid in ids:
        a = akar[tid]
        if a.scale[0] < 0.05:   # tokoh disembunyikan lewat 'tampil'
            prev.pop(tid, None)
            continue
        M = a.matrix_world
        yaw = math.degrees(M.to_euler().z)
        pos = M.translation.copy()
        if tid in prev:
            dy = (yaw - prev[tid]["yaw"] + 180) % 360 - 180
            per_f = abs(dy) / langkah
            lompat_yaw_maks[tid] = max(lompat_yaw_maks[tid], per_f)
            if per_f > 30:
                catat(f, tid, "arah hadap melompat", f"{per_f:.0f} derajat/frame")
            d = pos - prev[tid]["pos"]
            v = d.length * fps / langkah
            if v > 0.9:
                maju = Vector((math.sin(math.radians(yaw)), -math.cos(math.radians(yaw)), 0))
                cos_ = maju.dot(Vector((d.x, d.y, 0)).normalized())
                if cos_ < 0.5:
                    catat(f, tid, "bergerak tidak searah hadap", f"laju {v:.1f} m/s, cos sudut {cos_:.2f}")
        prev[tid] = {"yaw": yaw, "pos": pos}
        # telapak: tembus lantai, meluncur saat menapak, menyilang
        rendah = {}
        for sisi in ("ka", "ki"):
            bb = [aabb(o, dg) for o in bag[tid]["telapak"][sisi]]
            if not bb:
                continue
            mn = [min(b[0][i] for b in bb) for i in range(3)]
            rendah[sisi] = mn
            cx = sum((b[0][0] + b[1][0]) / 2 for b in bb) / len(bb)
            cy = sum((b[0][1] + b[1][1]) / 2 for b in bb) / len(bb)
            if mn[2] < -0.02:
                tembus_lantai_maks[tid] = max(tembus_lantai_maks[tid], -mn[2])
                catat(f, tid, "telapak menembus lantai", f"{sisi} min_z={mn[2]:.3f}")
            if mn[2] < 0.012:
                t = tapak[tid][sisi]
                if t is None:
                    tapak[tid][sisi] = (cx, cy, f)
                else:
                    geser = math.hypot(cx - t[0], cy - t[1])
                    meluncur_maks[tid] = max(meluncur_maks[tid], geser)
                    if geser > 0.04:
                        catat(f, tid, "telapak meluncur saat menapak", f"{sisi} bergeser {geser * 100:.1f} cm sejak frame {t[2]}")
                        tapak[tid][sisi] = (cx, cy, f)
            else:
                tapak[tid][sisi] = None
        if "ka" in rendah and "ki" in rendah:
            Mi = M.inverted()
            ka_ = Mi @ Vector((rendah["ka"][0], rendah["ka"][1], 0))
            ki_ = Mi @ Vector((rendah["ki"][0], rendah["ki"][1], 0))
            if ka_.x > ki_.x + 0.05:
                catat(f, tid, "kaki menyilang", f"ka.x={ka_.x:.2f} > ki.x={ki_.x:.2f} (lokal)")
        # kepala/rambut menembus benda: saring dengan kotak dunia, konfirmasi per verteks
        kp = [aabb(o, dg) for o in bag[tid]["kepala"]]
        if kp:
            kb = ([min(b[0][i] for b in kp) for i in range(3)], [max(b[1][i] for b in kp) for i in range(3)])
            vs = None
            for nm, (ob, bx) in kotak_statis.items():
                if volume(kb, bx) > 1e-5:
                    if vs is None:  # verteks kepala+rambut hanya diambil kalau ada calon tembus
                        vs = verteks_dunia(bag[tid]["kepala"], dg)
                    n = verteks_di_dalam(vs, ob)
                    if n >= MIN_VERTEKS:
                        catat(f, tid, "kepala/rambut menembus", f"{nm} ({n} verteks di dalam)")
        # tangan menembus daun meja (> 3 cm di bawah permukaan, di dalam bidang meja)
        for sisi in ("ka", "ki"):
            for o in bag[tid]["tangan"][sisi]:
                vs = verteks_dunia([o], dg)
                for dm in daun_meja:
                    n = verteks_di_dalam(vs, dm, 0.0)
                    if n > 2:
                        catat(f, tid, "tangan menembus meja", f"{sisi} di {dm.name} ({n} verteks)")
        kotak_tokoh[tid] = [aabb(o, dg) for o in bag[tid]["badan"]]
        # melewati ambang pintu yang masih tertutup
        for p in pintu:
            c = pintu_awal[p.name] + Vector((0.52, 0, 0))
            if abs(pos.x - c.x) < 0.5 and abs(pos.y - c.y) < 0.15:
                sud = abs(math.degrees(p.matrix_world.to_euler().z))
                if sud < 60:
                    catat(f, tid, "menembus pintu tertutup", f"{p.name} terbuka {sud:.0f} derajat")
    tt = list(kotak_tokoh)
    for i in range(len(tt)):
        for j in range(i + 1, len(tt)):
            for a_ in kotak_tokoh[tt[i]]:
                for b_ in kotak_tokoh[tt[j]]:
                    if volume(a_, b_) > 5e-4:
                        catat(f, f"{tt[i]}+{tt[j]}", "badan saling tembus", f"irisan {volume(a_, b_) * 1e6:.0f} cm3")

# ── 4. ringkas (gabung frame berurutan per tokoh, jenis, shot)
ringkas = {}
for t in temuan:
    k = (t["tokoh"], t["jenis"], t["shot"])
    r = ringkas.setdefault(k, {"tokoh": t["tokoh"], "jenis": t["jenis"], "shot": t["shot"], "frame_awal": t["frame"],
                                "frame_akhir": t["frame"], "jumlah": 0, "contoh": t["bukti"]})
    r["frame_akhir"] = t["frame"]
    r["jumlah"] += 1
hasil = {"inventaris": inv, "baseline": baseline, "frame_disampel": len(frames), "langkah": langkah,
         "telapak_meluncur_maks_cm": {k: round(v * 100, 1) for k, v in meluncur_maks.items()},
         "telapak_tembus_lantai_maks_cm": {k: round(v * 100, 1) for k, v in tembus_lantai_maks.items()},
         "lompat_hadap_maks_derajat_per_frame": {k: round(v, 1) for k, v in lompat_yaw_maks.items()},
         "temuan": sorted(ringkas.values(), key=lambda r: r["frame_awal"])}
json.dump(hasil, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in hasil.items() if k not in ("temuan", "baseline")}, ensure_ascii=False))
for r in hasil["temuan"]:
    print(f'{r["shot"]:>4} f{r["frame_awal"]}-{r["frame_akhir"]} {r["tokoh"]:<12} {r["jenis"]:<30} x{r["jumlah"]:<3} {r["contoh"]}')
print(f'TEMUAN: {len(hasil["temuan"])} kelompok' + ("  -> bersih" if not hasil["temuan"] else "  -> perbaiki adegan.json lalu ulangi"))
