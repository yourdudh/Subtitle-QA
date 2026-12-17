#!/usr/bin/env python3
"""pasca_kamar7.py: lapisan Kamar 7 di atas adegan bangun.py.

- Ganti perabot set `ruang` dengan model Poly Haven (CC0) dan Sketchfab (CC-BY / CC0).
- Warm look (render-settings.txt Deva): puresky HDRI, sun hangat, practical 20-30 W, AgX Medium High Contrast +0,35,
  kompositor Bloom + Lift/Gamma/Gain hangat yang berakhir di Group Output.
- Tiap tokoh: key + fill + rim per shot, light-linked hanya ke tokoh, 45 derajat dari sumbu kamera, dikunci ulang di tiap potongan.
- Aturan keyframe: tidak ada key di frame potongan (key terakhir shot jatuh satu frame lebih awal); penumpang memakai tipe
  keyframe yang sama dengan yang ditumpanginya.

Pakai:
  python3 blender/pasca_kamar7.py -- --blend kerja/adegan.blend --timeline kerja/timeline.json --aset ../assets \
      --still 36,108,180 --out frames/uji [--mesin eevee|cycles] [--pratinjau]
"""
import bpy, json, math, os, sys, argparse
from mathutils import Vector, Matrix, Euler

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument("--blend", required=True)
ap.add_argument("--timeline", required=True)
ap.add_argument("--aset", required=True)
ap.add_argument("--still", default="")
ap.add_argument("--out", default="frames/uji")
ap.add_argument("--mesin", default="eevee")
ap.add_argument("--pratinjau", action="store_true")
ap.add_argument("--simpan", default="")
ap.add_argument("--cahaya", default="skill", choices=["skill", "hangat"])
ap.add_argument("--persen", type=int, default=100)
ap.add_argument("--sampel", type=int, default=16)
ap.add_argument("--animasi", default="", help="mulai-akhir, render semua frame yang belum ada")
ap.add_argument("--tanpa-rt", action="store_true")
ap.add_argument("--tanpa-blur", action="store_true")
ap.add_argument("--vol-tile", default="8")
A = ap.parse_args(argv)
ASET = os.path.abspath(A.aset)


def log(*a):
    print("[kamar7]", *a, flush=True)


bpy.ops.wm.open_mainfile(filepath=os.path.abspath(A.blend))
sc = bpy.context.scene
TL = json.load(open(A.timeline))
FPS = sc.render.fps
cuts = sorted(m.frame for m in sc.timeline_markers if m.frame > sc.frame_start)
shots = sorted(((m.frame, m.name, m.camera) for m in sc.timeline_markers), key=lambda x: x[0])
TOKOH = sorted({o.name.split(".")[0] for o in bpy.data.objects if "." in o.name and o.name.split(".")[1] == "akar"})


# ───────────────────────── buang perabot set lama ─────────────────────────
def hapus_pohon(nama):
    ob = bpy.data.objects.get(nama)
    if not ob:
        return
    for c in list(ob.children_recursive):
        bpy.data.objects.remove(c, do_unlink=True)
    bpy.data.objects.remove(ob, do_unlink=True)


SKILL = A.cahaya == "skill"
for n in ("kursi_a", "kursi_b", "lemari_arsip", "papan_gabus", "pintu", "lampu_ruang"):
    hapus_pohon(n)
if SKILL:  # cahaya skill (preset NIGHT + rim biru per shot) dipertahankan; lampu ruang pindah ke bohlam Sketchfab
    sp = bpy.data.objects.get("lampu_ruang_spot")
    if sp: sp.location = (0.1, 0.0, 2.2)
    sr = bpy.data.objects.get("sinar_ruang")
    if sr: sr.location.x = 0.1
else:
    for n in ("lampu_ruang_spot", "sinar_ruang"):
        hapus_pohon(n)
    for ob in [o for o in bpy.data.objects if o.type == "LIGHT"]:
        bpy.data.objects.remove(ob, do_unlink=True)  # warm look mengganti semua cahaya

meja = bpy.data.objects.get("meja")  # meja set jadi meja kecil di bawah jendela
if meja:
    meja.location = (-2.28, 0.35, 0)
    meja.rotation_euler = (0, 0, math.radians(90))
    meja.scale = (0.62, 0.75, 1.0)


for o in [o for o in bpy.data.objects if o.name.startswith("debu")]:
    o.hide_render = True  # bintik debu terbaca sebagai noise putih di plafon gelap

# ───────────────────────── impor model ─────────────────────────
def impor(rel, nama, loc, rot_z=0.0, tinggi=None, panjang=None, induk=None, tengah=False):
    path = os.path.join(ASET, rel)
    sebelum = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    baru = [o for o in bpy.data.objects if o not in sebelum]
    akar = bpy.data.objects.new(nama, None)
    sc.collection.objects.link(akar)
    for o in baru:
        if o.parent is None:
            o.parent = akar
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in baru if o.type == "MESH" for c in o.bound_box]
    mn = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    mx = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    uk = mx - mn
    s = 1.0
    if tinggi:
        s = tinggi / max(uk.z, 1e-6)
    elif panjang:
        s = panjang / max(uk.x, uk.y, uk.z, 1e-6)
    pusat = Vector(((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, (mn.z + mx.z) / 2 if tengah else mn.z))  # benda di tangan: titik tengah di telapak
    for o in baru:
        if o.parent is akar:
            o.location -= pusat
    akar.scale = (s, s, s)
    akar.rotation_euler = (0, 0, math.radians(rot_z))
    akar.location = loc
    if induk:
        akar.parent = bpy.data.objects[induk]
        akar.location = loc
    for o in baru:
        if o.type == "MESH":
            o.data.update()
    log(f"impor {nama}: {len(baru)} objek, ukuran asli {uk.x:.2f}x{uk.y:.2f}x{uk.z:.2f} m, skala {s:.3f}")
    return akar


PH = "models"
# Poly Haven (skala nyata). Ranjang menempel dinding kanan, kursi goyang di pojok menghadap ranjang.
impor(f"{PH}/GothicBed_01/GothicBed_01_1k.gltf", "ranjang", (1.75, -0.9, 0), -90)  # kepala ranjang menempel dinding kanan (x = 2,75)
impor(f"{PH}/Rockingchair_01/Rockingchair_01_1k.gltf", "kursi_goyang", (-2.05, 1.6, 0), -120)
impor(f"{PH}/GothicCabinet_01/GothicCabinet_01_1k.gltf", "lemari", (-0.1, 2.18, 0), 0)  # pintu lemari menghadap ke dalam kamar, punggung rata dinding
lentera = impor(f"{PH}/Lantern_01/Lantern_01_1k.gltf", "lentera", (-2.3, 0.6, 0.745), 20, tinggi=0.32)
lilin = impor("models/candlestick_4/scene.gltf", "tempat_lilin", (-2.3, 0.08, 0.745), 0, tinggi=0.34)

# lilin: cabang empat, lilinnya selalu tinggal tiga (cawan ke-3 kosong)
def lilin_tiga():
    lb = bpy.data.materials.new("lilin_putih"); lb.use_nodes = True
    b = lb.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (0.86, 0.8, 0.66, 1)
    b.inputs["Subsurface Weight"].default_value = 0.4; b.inputs["Roughness"].default_value = 0.5
    ap = bpy.data.materials.new("api_lilin"); ap.use_nodes = True
    a = ap.node_tree.nodes["Principled BSDF"]; a.inputs["Base Color"].default_value = (1.0, 0.6, 0.2, 1)
    a.inputs["Emission Color"].default_value = (1.0, 0.55, 0.18, 1); a.inputs["Emission Strength"].default_value = 25.0
    for i, (x, y, z) in enumerate(((-2.354, -0.012, 1.024), (-2.323, 0.042, 1.032), (-2.246, 0.170, 1.026))):
        bpy.ops.mesh.primitive_cylinder_add(vertices=12, radius=0.0075, depth=0.055, location=(x, y, z + 0.0275))
        c = bpy.context.active_object; c.name = f"lilin_{i}"; c.data.materials.append(lb)
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.004, radius2=0.0, depth=0.016, location=(x, y, z + 0.064))
        f = bpy.context.active_object; f.name = f"api_lilin_{i}"; f.data.materials.append(ap)


lilin_tiga()
# Sketchfab CC-BY
# pintu: dibuat di bawah (setelah bahan kayu ada), tertutup dan rata di dinding belakang
bohlam = impor("sketchfab/bohlam_gantung/scene.gltf", "bohlam", (0.1, 0.0, 2.25), 0, tinggi=0.8)
# benda di tangan: menumpang ke tangan kanan Raka (penumpang)
# kartu mahasiswa 1986 buatan sendiri: muka bergambar (foto Raka, NIM 86-0714), punggung polos menguning, tebal 1 mm
def kartu_raka():
    akar = bpy.data.objects.new("kartu", None); sc.collection.objects.link(akar)
    img = bpy.data.images.load(os.path.join(os.path.dirname(os.path.abspath(A.timeline)), "..", "aset", "properti", "kartu_raka_1986.png"))
    m = bpy.data.materials.new("kartu_muka"); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = img
    nt.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.28   # laminasi mengilap
    b.inputs["Emission Color"].default_value = (1, 1, 1, 1)
    nt.links.new(tx.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 0.8
    mb = bpy.data.materials.new("kartu_punggung"); mb.use_nodes = True
    mb.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.62, 0.55, 0.36, 1)
    import bmesh
    me = bpy.data.meshes.new("kartu_badan"); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    uv = bm.loops.layers.uv.new()
    for f in bm.faces:
        n = f.normal
        f.material_index = 0 if n.z > 0.5 else 1
        for l in f.loops:
            co = l.vert.co
            l[uv].uv = (co.x + 0.5, co.y + 0.5)
    bm.to_mesh(me); bm.free()
    me.materials.append(m); me.materials.append(mb)
    ob = bpy.data.objects.new("kartu_badan", me); sc.collection.objects.link(ob)
    ob.scale = (0.086, 0.054, 0.001); ob.parent = akar
    ob.rotation_euler = (0, 0, math.radians(70))  # tulisan tegak dari mata Raka
    akar.parent = bpy.data.objects["RAKA.r_tangan_ka"]
    akar.location = (0.0, -0.03, -0.045)
    akar.rotation_euler = (math.radians(70), 0, 0)  # dijepit jempol, muka kartu ke wajah
    return akar


kartu = kartu_raka()
kunci = impor("sketchfab/kunci_tua/scene.gltf", "kunci", (0.0, -0.03, -0.05), 0, panjang=0.1, induk="RAKA.r_tangan_ka", tengah=True)
kunci.rotation_euler = (math.radians(75), 0, math.radians(90))


def gantungan_kayu(kunci):
    """Gantungan kunci dari kayu (tulisan kecil "Raka. Kamar 7. 1986 / 2026"), tergantung dari ujung gagang kunci.
    Ujung gagang (bagian lebar) ada di -X lokal kunci; ukuran ditulis dalam meter dunia lalu dibagi skala kunci."""
    import bmesh
    bpy.context.view_layer.update()
    s = kunci.matrix_world.to_scale()[0] or 1.0
    tekstur = TL.get("kamar7", {}).get("gantungan_tekstur", "gantungan_kayu.png")  # Part 1: versi kabur (belum terbaca)
    img = bpy.data.images.load(os.path.join(os.path.dirname(os.path.abspath(A.timeline)), "..", "aset", "properti", tekstur))
    m = bpy.data.materials.new("gantungan_kayu"); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    tx = nt.nodes.new("ShaderNodeTexImage"); tx.image = img
    nt.links.new(tx.outputs["Color"], b.inputs["Base Color"]); b.inputs["Roughness"].default_value = 0.65
    nt.links.new(tx.outputs["Color"], b.inputs["Emission Color"]); b.inputs["Emission Strength"].default_value = 0.25
    ml = bpy.data.materials.new("cincin_kunci"); ml.use_nodes = True
    pl = ml.node_tree.nodes["Principled BSDF"]
    pl.inputs["Base Color"].default_value = (0.55, 0.5, 0.42, 1); pl.inputs["Metallic"].default_value = 1.0; pl.inputs["Roughness"].default_value = 0.4
    me = bpy.data.meshes.new("gantungan_badan"); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    uv = bm.loops.layers.uv.new()
    for f in bm.faces:
        cermin = f.normal.z < -0.5  # sisi belakang dicerminkan supaya tulisan tidak terbalik dari dua sisi
        for l in f.loops:
            l[uv].uv = ((0.5 - l.vert.co.x) if cermin else (l.vert.co.x + 0.5), l.vert.co.y + 0.5)
    bm.to_mesh(me); bm.free(); me.materials.append(m)
    ujung = -0.077  # ujung gagang kunci, lokal
    # poros di cincin; sumbu +X poros selalu menunjuk ke bawah (damped track ke titik jauh di bawah) -> gantungan menjuntai
    poros = bpy.data.objects.new("gantungan_poros", None); sc.collection.objects.link(poros)
    poros.parent = kunci; poros.location = (ujung - 0.006 / s, 0, 0)
    bawah = bpy.data.objects.new("gantungan_arah_bawah", None); sc.collection.objects.link(bawah)
    bawah.location = (0, 0, -1000)
    ct = poros.constraints.new("DAMPED_TRACK"); ct.target = bawah; ct.track_axis = "TRACK_X"
    ob = bpy.data.objects.new("gantungan_kayu", me); sc.collection.objects.link(ob)
    ob.parent = poros
    panjang, lebar, tebal = 0.05, 0.024, 0.005
    ob.scale = (panjang / s, lebar / s, tebal / s)
    ob.location = ((0.006 + panjang / 2) / s, 0, 0)
    ob.rotation_euler = (0, 0, math.radians(180))  # lubang gantungan (kanan gambar) di ujung atas dekat cincin
    if TL.get("kamar7", {}).get("gantungan_mendatar"):  # Part 2: digantung dari tengah sisi panjang -> tulisan mendatar & tegak
        ob.location = ((0.006 + lebar / 2) / s, 0, -0.012 / s)  # bergeser setebal cincin: tidak menembus batang kunci
        ob.rotation_euler = (0, 0, math.radians(90))
    # cincin kecil (torus) di poros: menyambung gagang kunci dengan lubang gantungan
    me2 = bpy.data.meshes.new("cincin_kunci"); bm = bmesh.new()
    R, r, nU, nV = 0.5, 0.12, 16, 6
    grid = [[bm.verts.new(((R + r * math.cos(v * 2 * math.pi / nV)) * math.cos(u * 2 * math.pi / nU),
                           (R + r * math.cos(v * 2 * math.pi / nV)) * math.sin(u * 2 * math.pi / nU),
                           r * math.sin(v * 2 * math.pi / nV))) for v in range(nV)] for u in range(nU)]
    for u in range(nU):
        for v in range(nV):
            bm.faces.new((grid[u][v], grid[(u + 1) % nU][v], grid[(u + 1) % nU][(v + 1) % nV], grid[u][(v + 1) % nV]))
    bm.to_mesh(me2); bm.free(); me2.materials.append(ml)
    c = bpy.data.objects.new("cincin_kunci", me2); sc.collection.objects.link(c)
    c.parent = poros
    c.rotation_euler = (math.radians(90), 0, 0)
    c.scale = (0.012 / s, 0.012 / s, 0.012 / s)
    c.location = (0.002 / s, 0, 0)
    log(f"gantungan kayu {panjang * 100:.0f}x{lebar * 100:.1f} cm di kunci (skala kunci {s:.3f})")


gantungan_kayu(kunci)

# tahi lalat di dagu kiri Raka (sama dengan foto di kartu 1986)
def tahi_lalat():
    kep = bpy.data.objects.get("RAKA.kepala"); mul = bpy.data.objects.get("RAKA.w_mulut")
    if not (kep and mul):
        log("tahi lalat: kepala/mulut tidak ketemu"); return
    sc.frame_set(0)
    inv = kep.matrix_world.inverted()
    pts = [inv @ (mul.matrix_world @ v.co) for v in mul.data.vertices]
    cx = sum(p.x for p in pts) / len(pts); cz = sum(p.z for p in pts) / len(pts); fy = min(p.y for p in pts)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6, radius=1.0)
    t = bpy.context.active_object; t.name = "RAKA.tahi_lalat"
    t.parent = kep; t.matrix_parent_inverse.identity()
    t.location = (cx + 0.026, fy + 0.0005, cz - 0.022)   # +X lokal kepala = kiri Raka
    t.scale = (0.0042, 0.0012, 0.0042)
    mt = bpy.data.materials.new("tahi_lalat"); mt.use_nodes = True
    mt.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.05, 0.03, 0.02, 1)
    t.data.materials.append(mt)
    log("tahi lalat di", tuple(round(v, 3) for v in t.location), "(lokal kepala)")


tahi_lalat()
hp = impor("sketchfab/hp/scene.gltf", "hp_raka", (0.0, -0.03, -0.05), 0, panjang=0.15, induk="RAKA.r_tangan_ka", tengah=True)
hp.rotation_euler = (math.radians(75), 0, math.radians(180))  # layar menghadap Raka (dan kamera di belakangnya), lampu kilat ke kursi
for o in hp.children_recursive:  # layar HP menyala supaya terbaca di gelap (tekstur emissive bawaan model)
    if o.type == "MESH":
        for m in o.data.materials:
            for n in m.node_tree.nodes:
                if n.type == "BSDF_PRINCIPLED" and "Emission Strength" in n.inputs:
                    n.inputs["Emission Strength"].default_value = 6.0
for o in list(bpy.data.objects):
    if o.name.startswith("hp") and o.parent is None and o.name != "hp_raka" and o.type != "LIGHT":
        pass  # benda hp bawaan mesin tidak dipakai di adegan ini

# ───────────────────────── tekstur Poly Haven ke lantai & dinding ─────────────────────────
def bahan_ph(gltf_rel, nama, skala):
    sebelum_m = set(bpy.data.materials)
    sebelum = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(ASET, gltf_rel))
    for o in [o for o in bpy.data.objects if o not in sebelum]:
        bpy.data.objects.remove(o, do_unlink=True)
    m = [x for x in bpy.data.materials if x not in sebelum_m][0]
    m.name = nama
    nt = m.node_tree
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (skala, skala, skala)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    for n in nt.nodes:
        if n.type == "TEX_IMAGE":
            n.projection = "BOX"
            n.projection_blend = 0.25
            nt.links.new(mp.outputs["Vector"], n.inputs["Vector"])
    return m


lantai = bahan_ph("textures/old_wood_floor/old_wood_floor_1k.gltf", "ph_lantai_kayu", 0.5)
dinding = bahan_ph("textures/blue_plaster_weathered/blue_plaster_weathered_1k.gltf", "ph_dinding_plester", 0.45)
for o in bpy.data.objects:
    if o.name == "ruang_lantai":
        o.data.materials.clear(); o.data.materials.append(lantai)
    elif o.name.startswith("ruang_dinding"):
        o.data.materials.clear(); o.data.materials.append(dinding)


# ───────────────────────── pintu kamar 7: kusen + daun + gagang, rata dinding belakang ─────────────────────────
def kotak(nama, pusat, ukuran, bahan):
    me = bpy.data.meshes.new(nama)
    import bmesh
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new(nama, me); sc.collection.objects.link(ob)
    ob.location = pusat; ob.scale = ukuran
    me.materials.append(bahan)
    return ob

kayu_pintu = lantai.copy(); kayu_pintu.name = "ph_kayu_pintu"
nt = kayu_pintu.node_tree
bsdf = [n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"][0]
lk = [l for l in nt.links if l.to_socket == bsdf.inputs["Base Color"]]
if lk:
    gelap = nt.nodes.new("ShaderNodeMix"); gelap.data_type = "RGBA"; gelap.blend_type = "MULTIPLY"
    gelap.inputs[0].default_value = 1.0
    gelap.inputs[7].default_value = (0.78, 0.62, 0.5, 1)
    nt.links.new(lk[0].from_socket, gelap.inputs[6]); nt.links.new(gelap.outputs[2], bsdf.inputs["Base Color"])
logam = bpy.data.materials.new("logam_gagang"); logam.use_nodes = True
lb = logam.node_tree.nodes["Principled BSDF"]
lb.inputs["Base Color"].default_value = (0.32, 0.26, 0.17, 1); lb.inputs["Metallic"].default_value = 1.0; lb.inputs["Roughness"].default_value = 0.38
gelap_m = bpy.data.materials.new("celah_gelap"); gelap_m.use_nodes = True
gelap_m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.01, 0.01, 0.01, 1)

PX, DY = 1.6, 2.75            # tengah pintu, muka dalam dinding belakang
LB, TG = 0.86, 2.02           # lebar & tinggi daun
kotak("pintu_celah", (PX, DY + 0.01, TG / 2 + 0.005), (LB + 0.02, 0.02, TG + 0.01), gelap_m)
daun = kotak("pintu_daun", (PX, DY - 0.012, TG / 2 + 0.008), (LB, 0.045, TG), kayu_pintu)
for nm, x in (("pintu_kusen_ki", PX - LB / 2 - 0.045), ("pintu_kusen_ka", PX + LB / 2 + 0.045)):
    kotak(nm, (x, DY - 0.03, 1.06), (0.09, 0.07, 2.12), kayu_pintu)
kotak("pintu_kusen_atas", (PX, DY - 0.03, TG + 0.06), (LB + 0.18, 0.07, 0.1), kayu_pintu)
for i, z in enumerate((0.42, 1.0, 1.58)):            # panel timbul tipis supaya daun tidak polos
    kotak(f"pintu_panel_{i}", (PX, DY - 0.037, z + 0.12), (LB - 0.22, 0.008, 0.46), kayu_pintu)
GX, GZ = PX + LB / 2 - 0.09, 1.0                      # gagang di sisi kanan (dari dalam kamar)
kotak("pintu_roset", (GX, DY - 0.04, GZ), (0.05, 0.012, 0.16), logam)
bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.012, depth=0.06, location=(GX, DY - 0.07, GZ), rotation=(math.pi / 2, 0, 0))
leher = bpy.context.active_object; leher.name = "pintu_gagang_leher"; leher.data.materials.append(logam)
gagang = kotak("pintu_gagang", (GX - 0.055, DY - 0.1, GZ), (0.13, 0.022, 0.022), logam)
log("pintu: daun tertutup + kusen + gagang di", (round(GX, 2), round(DY - 0.1, 2), GZ))

# ───────────────────────── warm look ─────────────────────────
w = bpy.data.worlds.new("puresky") if not SKILL else None
if w:
    sc.world = w
    w.use_nodes = True
    wn = w.node_tree
    for n in list(wn.nodes):
        wn.nodes.remove(n)
    env = wn.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(os.path.join(ASET, "hdris/kloppenheim_02_puresky_1k.hdr"))
    bg = wn.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.6
    out = wn.nodes.new("ShaderNodeOutputWorld")
    wn.links.new(env.outputs["Color"], bg.inputs["Color"])
    wn.links.new(bg.outputs["Background"], out.inputs["Surface"])


def lampu(nama, jenis, loc, watt, warna, ukuran=0.05, rot=None, sudut=None):
    d = bpy.data.lights.new(nama, jenis)
    d.energy = watt
    d.color = warna
    if jenis in ("POINT", "SPOT"):
        d.shadow_soft_size = ukuran
    elif jenis == "AREA":
        d.size = ukuran
    elif jenis == "SUN":
        d.angle = math.radians(sudut or 0.35)
    ob = bpy.data.objects.new(nama, d)
    sc.collection.objects.link(ob)
    ob.location = loc
    if rot:
        ob.rotation_euler = [math.radians(r) for r in rot]
    return ob


HANGAT = (1.0, 0.64, 0.36)
if not SKILL:  # Sun di arah matahari HDRI, masuk lewat jendela sebagai sorot hangat
    lampu("matahari", "SUN", (-6, 1.2, 4), 4.5, HANGAT, rot=(58, 0, -90), sudut=0.35)
# Practical: kecil & rendah, aksen hangat
lampu("prak_lentera", "POINT", lentera.location + Vector((0, 0, 0.17)), 25, (1.0, 0.58, 0.28), 0.03)
lampu("prak_lilin", "POINT", lilin.location + Vector((0, 0, 0.36)), 20, (1.0, 0.55, 0.25), 0.02)
lampu("prak_bohlam", "POINT", (0.1, 0.0, 1.55), 30, (1.0, 0.70, 0.45), 0.04)
# sapuan cahaya bulan redup ke pintu supaya daun, kusen & gagang terbaca di pojok gelap
_lp = lampu("isi_pintu", "AREA", (0.85, 1.75, 2.7), 22, (0.62, 0.74, 1.0), 0.9)
_lp.rotation_euler = (Vector((1.75, 2.75, 1.0)) - _lp.location).to_track_quat("-Z", "Y").to_euler()
senter = lampu("senter_hp", "SPOT", (0, 0, 0), 110, (1.0, 0.93, 0.82), 0.01)
senter.data.spot_size = math.radians(80)
senter.data.spot_blend = 0.95
senter.parent = hp
senter.location = (0, 0, 0)
cahaya_layar = lampu("cahaya_layar_hp", "POINT", (0, 0, 0), 2.5, (0.85, 0.92, 1.0), 0.04)
cahaya_layar.parent = hp
cahaya_layar.location = (0, 0.04, 0)  # pendar layar ke tangan & dagu
sasaran = bpy.data.objects.new("sasaran_senter", None)
sc.collection.objects.link(sasaran)
sasaran.location = (-2.05, 1.6, 0.55)  # kursi goyang
ct = senter.constraints.new("TRACK_TO")
ct.target = sasaran; ct.track_axis = "TRACK_NEGATIVE_Z"; ct.up_axis = "UP_Y"
cs = sc.view_settings
if not SKILL:
    cs.view_transform = "AgX"
    try:
        cs.look = "AgX - Medium High Contrast"
    except TypeError:
        cs.look = "Medium High Contrast"
    cs.exposure = 0.35


# ───────────────────────── key + fill + rim per tokoh per shot (light-linked) ─────────────────────────
def koleksi_tokoh(tid):
    k = bpy.data.collections.new(f"terima_{tid}")
    sc.collection.children.link(k)
    sc.view_layers[0].layer_collection.children[k.name].exclude = False
    for o in bpy.data.objects:
        if o.name.startswith(tid + ".") and o.type in ("MESH", "CURVE"):
            k.objects.link(o)
    return k


def kunci_tampil(ob, aktif_f0, aktif_f1, f_akhir):
    """Lampu hidup hanya di dalam shot-nya. Kunci di f0 (awal shot) dan f1-1; tidak ada key di frame potongan lain."""
    for f, v in ((0, True), (aktif_f0, False), (aktif_f1, True)):
        ob.hide_render = v; ob.hide_viewport = v
        ob.keyframe_insert("hide_render", frame=f); ob.keyframe_insert("hide_viewport", frame=f)
    for fc in ob.animation_data.action.fcurves if hasattr(ob.animation_data.action, "fcurves") else []:
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT"


def kepala(tid, f):
    sc.frame_set(f)
    return bpy.data.objects[tid + ".kepala"].matrix_world.translation.copy()


batas = [s[0] for s in shots] + [sc.frame_end + 1]
for tid in TOKOH:
    k = koleksi_tokoh(tid)
    for i, (f0, sid, cam) in enumerate(shots):
        f1 = batas[i + 1]
        fm = (f0 + f1) // 2
        sc.frame_set(fm)
        h = kepala(tid, fm)
        c = cam.matrix_world.translation.copy()
        maju = (h - c); maju.z = 0; maju.normalize()
        def arah(deg):
            r = math.radians(deg)
            return Vector((maju.x * math.cos(r) - maju.y * math.sin(r), maju.x * math.sin(r) + maju.y * math.cos(r), 0))
        rig = (("key", -135, 0.9, 0.35, 6, 0.5, (1.0, 0.78, 0.55)),   # 45 derajat dari sumbu kamera, sisi kiri layar
               ("fill", 135, 1.1, 0.1, 2, 0.9, (1.0, 0.85, 0.7)),    # 45 derajat sisi lain, lembut
               ("rim", 25, 0.8, 0.45, 9, 0.35, (1.0, 0.7, 0.42)))   # di belakang tokoh
        if SKILL:  # skill sudah punya rim biru per shot; tambah fill netral tipis saja supaya wajah tidak gelap
            rig = (("fill", -45, 1.1, 0.15, 1.2, 0.9, (1.0, 0.97, 0.94)),)
            urut = [x[1] for x in shots]
            for fz in TL.get("kamar7", {}).get("fill", []):  # Part 2: setelah listrik padam fill dinaikkan supaya wajah tetap terbaca
                if fz["dari"] in urut and i >= urut.index(fz["dari"]):
                    rig = (("fill", -45, 1.1, 0.15, fz["watt"], 0.9, tuple(fz["warna"])),)
        for nama, deg, jarak, naik, watt, ukuran, warna in rig:
            pos = h + arah(deg) * -jarak if nama != "rim" else h + arah(deg) * jarak
            pos.z = h.z + naik
            L = lampu(f"{nama}_{tid}_{sid}", "AREA", pos, watt, warna, ukuran)
            L.rotation_euler = (h - pos).to_track_quat("-Z", "Y").to_euler()
            L.data.use_shadow = nama == "key"
            L.light_linking.receiver_collection = k
            kunci_tampil(L, f0, f1, sc.frame_end)
    log(f"rig key/fill/rim {tid}: {len(shots)} shot, light-linked ke {len(k.objects)} objek")


# ───────────────────────── aturan keyframe ─────────────────────────
def fcurves(act):
    if act is None:
        return []
    if hasattr(act, "fcurves"):
        return list(act.fcurves)
    hasil = []
    for lay in getattr(act, "layers", []):
        for st in lay.strips:
            for cb in st.channelbags:
                hasil.extend(cb.fcurves)
    return hasil


def semua_aksi():
    for ob in bpy.data.objects:
        ad = ob.animation_data
        if ad and ad.action:
            yield ob, ad.action
        if ob.type == "MESH" and ob.data.shape_keys and ob.data.shape_keys.animation_data and ob.data.shape_keys.animation_data.action:
            yield ob, ob.data.shape_keys.animation_data.action


dipindah = dihapus = 0
CUTS = set(cuts)
for ob, act in semua_aksi():
    if ob.type == "CAMERA" or ob.type == "LIGHT":
        continue  # kamera: tiap shot kamera sendiri; lampu rig dikunci sendiri di atas
    for fc in fcurves(act):
        for f in sorted(CUTS, reverse=True):
            ks = [k for k in fc.keyframe_points if abs(k.co.x - f) < 0.01]
            if not ks:
                continue
            ada_sebelum = any(abs(k.co.x - (f - 1)) < 0.01 for k in fc.keyframe_points)
            if ada_sebelum:
                fc.keyframe_points.remove(ks[0]); dihapus += 1
            else:
                ks[0].co.x = f - 1; ks[0].handle_left.x -= 1; ks[0].handle_right.x -= 1; dipindah += 1
        fc.update()
log(f"key di frame potongan {sorted(CUTS)}: {dihapus} dihapus (sudah ada key 1 frame sebelumnya), {dipindah} digeser 1 frame lebih awal")


def jenis_dominan(ob):
    hit = {}
    for fc in fcurves(ob.animation_data.action if ob.animation_data else None):
        for k in fc.keyframe_points:
            hit[k.interpolation] = hit.get(k.interpolation, 0) + 1
    return max(hit, key=hit.get) if hit else None


disamakan = 0
for ob in bpy.data.objects:
    if not (ob.animation_data and ob.animation_data.action) or ob.type in ("CAMERA", "LIGHT"):
        continue
    p = ob.parent
    while p and not (p.animation_data and p.animation_data.action):
        p = p.parent
    if not p:
        continue
    jenis = jenis_dominan(p)
    for fc in fcurves(ob.animation_data.action):
        if fc.data_path.startswith("hide"):
            continue
        for k in fc.keyframe_points:
            if k.interpolation != jenis:
                k.interpolation = jenis; disamakan += 1
log(f"penumpang: {disamakan} key disamakan tipenya dengan yang ditumpangi")

# ───────────────────────── jadwal per shot dari adegan.json ("kamar7") ─────────────────────────
K7 = TL.get("kamar7", {})
sid_f = {s[1]: (s[0], batas[i + 1]) for i, s in enumerate(shots)}


def fr(ref):
    """["s12", 1.5] -> frame; tidak pernah jatuh di frame potongan (mundur 1 frame)."""
    f = sid_f[ref[0]][0] + round(float(ref[1]) * FPS)
    return f - 1 if f in CUTS else f


def jadwal_tampil(ob, jendela):
    for o in [ob] + list(ob.children_recursive):
        if o.type == "LIGHT":
            continue
        o.hide_render = True; o.keyframe_insert("hide_render", frame=0)
        for a, b in jendela:
            for f, v in ((fr(a), False), (fr(b), True)):
                o.hide_render = v; o.keyframe_insert("hide_render", frame=f)
        for fc in fcurves(o.animation_data.action):
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"


benda_tangan = {"kartu": kartu, "hp": hp, "kunci": kunci}
for nama, ob in benda_tangan.items():
    jadwal_tampil(ob, K7.get("tampil", {}).get(nama, []))
log("benda di tangan:", {n: len(K7.get("tampil", {}).get(n, [])) for n in benda_tangan})


def jadwal_energi(data, puncak, jendela):
    data.energy = 0.0; data.keyframe_insert("energy", frame=0)
    for a, b in jendela:
        for f, v in ((fr(a), puncak), (fr(b), 0.0)):
            data.energy = v; data.keyframe_insert("energy", frame=f)
    for fc in fcurves(data.animation_data.action):
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT"  # nyala/mati, bukan memudar


jadwal_energi(senter.data, 110.0, K7.get("senter", []))
jadwal_energi(cahaya_layar.data, 2.5, K7.get("tampil", {}).get("hp", []))

# kursi goyang bergerak sendiri: berguling di atas lengkung kaki (pusat putar R di atas lantai), amplitudo naik-turun halus
kg = bpy.data.objects["kursi_goyang"]
dasar_loc = kg.location.copy(); dasar_rot = kg.rotation_euler.copy()


def arah_goyang(rot):
    v = Matrix.Rotation(rot.z, 3, "Z") @ Vector((0, 1, 0)); v.z = 0
    return v.normalized()


R = 1.1
kg.keyframe_insert("location", frame=0); kg.keyframe_insert("rotation_euler", frame=0)
pk = K7.get("pindah_kursi")  # Part 2: kursi pindah diam-diam (di luar bingkai) ke belakang punggung Raka
f_pindah = fr(pk["pada"]) if pk else None
baru_loc = Vector((pk["ke"][0], pk["ke"][1], dasar_loc.z)) if pk else None
baru_rot = Euler((dasar_rot.x, dasar_rot.y, math.radians(pk.get("rot", 0))), "XYZ") if pk else None
if pk:
    for f, (lc, rt) in ((f_pindah - 1, (dasar_loc, dasar_rot)), (f_pindah, (baru_loc, baru_rot))):
        kg.location = lc; kg.rotation_euler = rt
        kg.keyframe_insert("location", frame=f); kg.keyframe_insert("rotation_euler", frame=f)
for g in K7.get("goyang", []):
    f0, f1 = fr(g["dari"]), fr(g["sampai"])
    b_loc, b_rot = (baru_loc, baru_rot) if pk and f0 >= f_pindah else (dasar_loc, dasar_rot)
    sumbu_y = arah_goyang(b_rot)
    amp, per = math.radians(g.get("amp", 5)), g.get("periode", 1.7) * FPS
    naik = max(1.0, g.get("naik", g.get("periode", 1.7)) * FPS)
    turun = max(1.0, g.get("turun", g.get("periode", 1.7)) * FPS)
    for f in range(f0, f1 + 1):
        if f in CUTS:
            continue  # aturan: tidak ada key di frame potongan
        u = f - f0
        selubung = min(1.0, u / naik, (f1 - f) / turun)
        th = amp * max(0.0, selubung) * math.sin(2 * math.pi * u / per)
        kg.rotation_euler = (b_rot.x + th, b_rot.y, b_rot.z)
        kg.location = b_loc + sumbu_y * (R * math.sin(th)) + Vector((0, 0, R * (1 - math.cos(th))))
        kg.keyframe_insert("location", frame=f); kg.keyframe_insert("rotation_euler", frame=f)
if pk:
    for fc in fcurves(kg.animation_data.action):
        for k in fc.keyframe_points:
            if int(round(k.co.x)) == f_pindah - 1:
                k.interpolation = "CONSTANT"  # lompat, bukan meluncur melintasi kamar
    log("kursi pindah di frame", f_pindah, "ke", tuple(round(v, 2) for v in baru_loc))
log("kursi goyang:", len(K7.get("goyang", [])), "jendela")

for lx_ in K7.get("lampu_ekstra", []):  # lampu tambahan berjadwal (mis. cahaya bulan redup di kursi yang pindah)
    L = lampu(lx_["nama"], "AREA", Vector(lx_["pos"]), 0.0, tuple(lx_.get("warna", (0.7, 0.8, 1.0))), lx_.get("ukuran", 0.6))
    L.rotation_euler = (Vector(lx_["ke"]) - L.location).to_track_quat("-Z", "Y").to_euler()
    jadwal_energi(L.data, lx_["watt"], lx_["jendela"])


# ───────────────────────── Part 2: jam, lilin, lampu ruang, lentera, petir, gagang ─────────────────────────
def aman(f):
    while f in CUTS:
        f -= 1
    return f


def kunci_nilai(obj, attr, daftar, interp="CONSTANT"):
    """daftar [(frame, nilai)] -> key; frame potongan digeser mundur."""
    for f, v in daftar:
        setattr(obj, attr, v); obj.keyframe_insert(attr, frame=aman(f))
    for fc in fcurves(obj.animation_data.action):
        if fc.data_path == attr:
            for k in fc.keyframe_points:
                k.interpolation = interp


if K7.get("jam"):
    hh, mm = [int(x) for x in K7["jam"].split(":")]
    for nama, sudut, pjg in (("jam_dinding_jarum_j", ((hh % 12) + mm / 60) * 30, 0.09), ("jam_dinding_jarum_m", mm * 6, 0.13)):
        o = bpy.data.objects.get(nama)
        if o:
            th = math.radians(sudut); h = pjg / 2 - 0.012
            o.rotation_euler = (0, th, 0)
            o.location = (h * math.sin(th), o.location.y, h * math.cos(th))
    log("jam dinding:", K7["jam"])

if K7.get("lilin_padam"):
    sc.objects["prak_lilin"].data.energy = 0.0
    for o in sc.objects:
        if o.name.startswith("api_lilin"):
            o.hide_render = True

lr = K7.get("lampu_ruang")
if lr:
    ruang = [(sc.objects[n].data, sc.objects[n].data.energy) for n in ("lampu_ruang_spot", "prak_bohlam", "isi_ruang") if n in sc.objects]
    sinar = [o for o in sc.objects if o.name.startswith("sinar_ruang")]
    f_padam = fr(lr["padam"])
    kedip = []
    for ref in lr.get("kedip", []):
        f = fr(ref); kedip += [(f, 0.0), (f + 2, 1.0)]
    for data, e in ruang:
        kunci_nilai(data, "energy", [(0, e)] + [(f, e * v) for f, v in kedip] + [(f_padam, 0.0)])
    for o in sinar:
        kunci_nilai(o, "hide_render", [(0, False)] + [(f, v < 0.5) for f, v in kedip] + [(f_padam, True)])
    log("lampu ruang: kedip", [f for f, v in kedip if v == 0.0], "padam", f_padam)

ln_ = K7.get("lentera")
if ln_:
    ap = bpy.data.materials.new("api_lentera"); ap.use_nodes = True
    b_ = ap.node_tree.nodes["Principled BSDF"]
    b_.inputs["Base Color"].default_value = (1.0, 0.6, 0.2, 1)
    b_.inputs["Emission Color"].default_value = (1.0, 0.5, 0.15, 1); b_.inputs["Emission Strength"].default_value = 30.0
    bpy.ops.mesh.primitive_cone_add(vertices=10, radius1=0.011, radius2=0.0, depth=0.04, location=lentera.location + Vector((0, 0, 0.12)))
    api = bpy.context.active_object; api.name = "api_lentera"; api.data.materials.append(ap)
    pl_ = sc.objects["prak_lentera"].data
    f_on, f_mati = fr(ln_["nyala"]), fr(ln_["mati"])
    k0, k1 = fr(ln_["kecil"][0]), fr(ln_["kecil"][1])
    kunci_nilai(pl_, "energy", [(0, 0.0), (f_on - 1, 0.0), (f_on + 4, 25.0), (k0, 25.0), (k1, 4.0), (f_mati, 0.0)], "LINEAR")
    kunci_nilai(api, "scale", [(0, (0.01, 0.01, 0.01)), (f_on - 1, (0.01, 0.01, 0.01)), (f_on + 4, (1, 1, 1)), (k0, (1, 1, 1)),
                               (k1, (0.45, 0.45, 0.3)), (f_mati, (0.01, 0.01, 0.01))], "LINEAR")
    kunci_nilai(api, "hide_render", [(0, True), (f_on, False), (f_mati, True)])
    log("lentera: nyala", f_on, "mengecil", k0, "-", k1, "mati", f_mati)

bk = sc.objects.get("bulan_kerai")
if bk and K7.get("petir"):
    e0 = bk.data.energy
    titik = [(0, e0)]
    for ref in K7["petir"]:
        f = fr(ref)
        titik += [(f, e0 * 12), (f + 1, e0 * 3), (f + 3, e0 * 10), (f + 5, e0)]  # kilat ganda
    kunci_nilai(bk.data, "energy", titik)
    log("petir di frame", [fr(r) for r in K7["petir"]])

if K7.get("gagang"):
    gg = sc.objects["pintu_gagang"]
    poros = bpy.data.objects.new("gagang_poros", None); sc.collection.objects.link(poros)
    poros.location = (GX, DY - 0.1, GZ)
    bpy.context.view_layer.update()
    mw = gg.matrix_world.copy(); gg.parent = poros; gg.matrix_world = mw
    titik = [(0, 0.0)]
    for a_, b_ in K7["gagang"]:
        f0, f1 = fr(a_), fr(b_)
        titik.append((f0, 0.0))
        for i, f in enumerate(range(f0 + 2, f1 - 2, 3)):
            titik.append((f, math.radians(-14 if i % 2 == 0 else -3)))  # ditekan, mentok, ditekan lagi: tidak pernah memutar
        titik.append((f1, 0.0))
    for f, v in titik:
        poros.rotation_euler = (0, v, 0); poros.keyframe_insert("rotation_euler", index=1, frame=aman(f))
    log("gagang macet:", len(titik), "key")

# ───────────────────────── kompositor (Blender 5: berakhir di Group Output) ─────────────────────────
ng = None if SKILL else bpy.data.node_groups.new("warm_look", "CompositorNodeTree")
if ng:
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers")
    gl = ng.nodes.new("CompositorNodeGlare")
    def set_in(node, nama, nilai):
        for s in node.inputs:
            if s.name == nama and (not isinstance(nilai, tuple) or s.bl_idname == "NodeSocketColor"):
                s.default_value = nilai
                return True
        return False
    if not set_in(gl, "Type", "Bloom"):
        gl.glare_type = "BLOOM"
    if not set_in(gl, "Threshold", 1.0):
        gl.threshold = 1.0
    set_in(gl, "Strength", 0.45)
    cb = ng.nodes.new("CompositorNodeColorBalance")
    try:
        cb.correction_method = "LIFT_GAMMA_GAIN"
    except Exception:
        set_in(cb, "Type", "Lift/Gamma/Gain")
    for nama, nilai in (("Lift", (1.02, 1.0, 0.97, 1)), ("Gamma", (1.03, 1.0, 0.95, 1)), ("Gain", (1.06, 1.0, 0.92, 1))):
        if not set_in(cb, nama, nilai):
            setattr(cb, nama.lower(), nilai[:3])
    go = ng.nodes.new("NodeGroupOutput")
    ng.links.new(rl.outputs["Image"], gl.inputs["Image"])
    ng.links.new(gl.outputs["Image"], cb.inputs["Image"])
    ng.links.new(cb.outputs["Image"], go.inputs["Image"])
    sc.compositing_node_group = ng
sc.render.use_compositing = True

# ───────────────────────── render ─────────────────────────
r = sc.render
r.fps = 24
r.resolution_x, r.resolution_y = 1080, 1920
eevee = A.mesin == "eevee"
if eevee:
    r.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in {e.identifier for e in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items} else "BLENDER_EEVEE_NEXT"
    e = sc.eevee
    if A.pratinjau:
        r.resolution_percentage = 25; e.taa_render_samples = 2; e.use_raytracing = False; r.use_motion_blur = False
        e.volumetric_tile_size = "4"
    else:
        r.resolution_percentage = A.persen; e.taa_render_samples = A.sampel; e.use_raytracing = not A.tanpa_rt
        r.use_motion_blur = not A.tanpa_blur; r.motion_blur_position = "START"
        e.volumetric_tile_size = A.vol_tile; e.volumetric_samples = 64 if A.vol_tile == "8" else 32
else:
    r.engine = "CYCLES"
    sc.cycles.samples = 16 if A.pratinjau else 64
    sc.cycles.use_denoising = True
    r.resolution_percentage = 25 if A.pratinjau else 100
    r.use_motion_blur = not A.pratinjau; r.motion_blur_position = "START"
# bayangan cuma untuk lampu yang membentuk ruang (bulan, isi ruang, praktis, senter); fill/rim tokoh & layar HP tanpa bayangan
for o in sc.objects:
    if o.type == "LIGHT" and o.name.startswith(("cahaya_layar", "rimb_", "fill_", "isi_")):
        o.data.use_shadow = False  # isi_ruang/isi_pintu: lampu area besar, penumbranya jadi bintik di sampel rendah
# bulan lewat kerai: lampu area kecil di dekat kaca -> garis kerai tajam, tanpa bintik
# (area 30x140 cm tepat di belakang kerai = penumbra berbintik pada 2 sampel; itu penyebab bintik di render Part 1 v1)
_b = sc.objects.get("bulan_kerai")
if _b:
    _b.location.x = -2.71
    _b.data.shape = "SQUARE"; _b.data.size = 0.08
r.image_settings.file_format = "PNG"
r.use_overwrite = False
r.use_placeholder = True
r.use_lock_interface = True
log(f"mesin {r.engine} · {r.resolution_x}x{r.resolution_y} @{r.resolution_percentage}% · {FPS} fps")

if A.simpan:
    bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(A.simpan))
os.makedirs(A.out, exist_ok=True)
for f in [int(x) for x in A.still.split(",") if x.strip()]:
    sc.frame_set(f)
    for fr, sid, cam in reversed(shots):
        if f >= fr:
            sc.camera = cam
            break
    r.filepath = os.path.abspath(os.path.join(A.out, f"f_{f:04d}.png"))
    if os.path.exists(r.filepath):
        os.remove(r.filepath)
    bpy.ops.render.render(write_still=True)
    log("still", r.filepath)

if A.animasi:
    a, b = [int(x) for x in A.animasi.split("-")]
    sc.frame_start, sc.frame_end = a, b
    r.filepath = os.path.abspath(os.path.join(A.out, "f_"))
    r.use_overwrite = False; r.use_placeholder = True
    import time
    t0 = time.time()
    bpy.ops.render.render(animation=True)
    log(f"animasi {a}-{b} selesai {time.time()-t0:.0f} dtk")
