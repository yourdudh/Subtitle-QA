# gaya_lowpoly.py: gaya model LOW POLY HORROR (dimuat bangun.py lewat exec, berbagi global bangun.py)
# Semua tokoh dibangun ulang jadi avatar R6-menekuk berproporsi remaja SMA:
#   - kepala kecil proporsional (skala 0,62 dari kepala Roblox mesin), leher, bahu & pinggul sempit, kaki ±42% tinggi badan
#   - badan satu potong melancip (perut ramping, dada melebar), sudut dibulatkan; sendi bahu/siku/lutut berbola
#   - pakaian jadi bagian badan, bahan kain/rajut/kulit/karet prosedural: kaus, kaus lengan panjang, hoodie (tudung, saku
#     kanguru, tali), sweter rajut, sweter bahu terbuka (+kerah putih), celana kargo (saku samping, lipatan), rok lipit dua
#     lembar yang ikut paha (polos / kotak-kotak), sabuk, rantai, kalung, sablon (bintang, sigil, tulisan runcing abstrak),
#     penghangat kaki rajut, sepatu + sol
#   - rambut helai prosedural (kurva pipih meruncing): emo, emo_panjang, emo_lurus, tirai (menutupi wajah, untuk hantu);
#     helai di atas telinga menempel ke batok, helai samping jatuh ke depan/belakang bahu (tidak melebar mendatar)
#   - aksesori kepala: kacamata, jepit_bunga, jepit_bintang
#   - pose duduk khusus per tokoh ("pose_duduk") + lapisan postur berwaktu ("gaya")
# Spesifikasi lengkap: referensi/model-remaja.md. Pertama dibuat untuk Kamar Keenam Part 1 (Des 2026).

import random as _rk

def _bahan_kotak_rok(warna, warna2):
    """Kain kotak-kotak (tartan) prosedural: garis lebar warna2 + garis tipis abu di atas warna dasar."""
    m = bpy.data.materials.new("rok_kotak_" + warna)
    nt = m.node_tree
    N, Lk = nt.nodes, nt.links
    bs = N["Principled BSDF"]
    bs.inputs["Roughness"].default_value = 0.85
    tc = N.new("ShaderNodeTexCoord")
    sep = N.new("ShaderNodeSeparateXYZ")
    Lk.new(tc.outputs["UV"], sep.inputs[0])
    garis = []
    for ax in ("X", "Y"):
        mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 4.0
        Lk.new(sep.outputs[ax], mul.inputs[0])
        fr = N.new("ShaderNodeMath"); fr.operation = "FRACT"
        Lk.new(mul.outputs[0], fr.inputs[0])
        st = N.new("ShaderNodeMath"); st.operation = "LESS_THAN"; st.inputs[1].default_value = 0.32
        Lk.new(fr.outputs[0], st.inputs[0])
        tipis = N.new("ShaderNodeMath"); tipis.operation = "COMPARE"; tipis.inputs[1].default_value = 0.66; tipis.inputs[2].default_value = 0.03
        Lk.new(fr.outputs[0], tipis.inputs[0])
        garis.append((st, tipis))
    tambah = N.new("ShaderNodeMath"); tambah.operation = "ADD"
    Lk.new(garis[0][0].outputs[0], tambah.inputs[0]); Lk.new(garis[1][0].outputs[0], tambah.inputs[1])
    mr = N.new("ShaderNodeMapRange"); mr.inputs[2].default_value = 2.0
    Lk.new(tambah.outputs[0], mr.inputs[0])
    mx = N.new("ShaderNodeMix"); mx.data_type = "RGBA"
    Lk.new(mr.outputs[0], mx.inputs[0])
    mx.inputs[6].default_value = hex_lin(warna); mx.inputs[7].default_value = hex_lin(warna2)
    tp = N.new("ShaderNodeMath"); tp.operation = "MAXIMUM"
    Lk.new(garis[0][1].outputs[0], tp.inputs[0]); Lk.new(garis[1][1].outputs[0], tp.inputs[1])
    mx2 = N.new("ShaderNodeMix"); mx2.data_type = "RGBA"
    Lk.new(tp.outputs[0], mx2.inputs[0]); Lk.new(mx.outputs[2], mx2.inputs[6])
    mx2.inputs[7].default_value = hex_lin("#8E8E92")
    Lk.new(mx2.outputs[2], bs.inputs["Base Color"])
    return m


_p3_lapisan_asli = _p3_lapisan


def _p3_lapisan(tk, lp):
    nm = lp if isinstance(lp, str) else lp.get("jenis")
    o = {} if isinstance(lp, str) else lp
    kp = tk.sendi["kepala"]
    if nm == "kacamata":
        g = bahan("plastik", o.get("warna", "#0B0B0D"), kasar=0.25)
        z, y = 0.265, -0.222
        for sx in (-1, 1):
            cx = sx * 0.085
            for nmb, uk, lc in (("a", (0.13, 0.012, 0.012), (cx, y, z + 0.045)), ("b", (0.13, 0.012, 0.012), (cx, y, z - 0.045)),
                                 ("c", (0.012, 0.012, 0.1), (cx - 0.065, y, z)), ("d", (0.012, 0.012, 0.1), (cx + 0.065, y, z))):
                kotak(f"{tk.id}.kacamata_{sx}{nmb}", uk, lc, g, 0.004, kol="Tokoh", parent=kp)
            kotak(f"{tk.id}.gagang_kacamata{sx}", (0.012, 0.2, 0.012), (sx * 0.152, y + 0.1, z + 0.035), g, 0.003, kol="Tokoh", parent=kp)
        kotak(f"{tk.id}.kacamata_jembatan", (0.045, 0.012, 0.01), (0, y, z + 0.02), g, 0.003, kol="Tokoh", parent=kp)
        return
    if nm in ("jepit_bunga", "jepit_bintang"):
        putih = bahan("plastik", o.get("warna", "#F2EFEA"), kasar=0.35)
        bx, bz = o.get("x", 0.17), o.get("z", 0.40)
        if nm == "jepit_bunga":
            for i in range(5):
                a = i * 2 * math.pi / 5
                bola(f"{tk.id}.kelopak{i}", 0.03, (bx + 0.035 * math.cos(a), -0.245, bz + 0.035 * math.sin(a)), putih, 10, "Tokoh", kp, skala=(1.0, 0.4, 0.6))
            bola(f"{tk.id}.putik", 0.014, (bx, -0.258, bz), bahan("plastik", "#D9B56A", kasar=0.4), 8, "Tokoh", kp)
        else:
            for k, (dx, dz, s) in enumerate(((0.0, 0.0, 0.04), (0.06, -0.05, 0.03))):
                star_mesh = bmesh.new()
                pts = []
                for i in range(10):
                    rr = s if i % 2 == 0 else s * 0.45
                    a = math.pi / 2 + i * math.pi / 5
                    pts.append(star_mesh.verts.new((rr * math.cos(a), 0, rr * math.sin(a))))
                star_mesh.faces.new(pts)
                ex = bmesh.ops.extrude_face_region(star_mesh, geom=star_mesh.faces[:])
                for v in [e for e in ex["geom"] if isinstance(e, bmesh.types.BMVert)]:
                    v.co.y += 0.012
                me = bpy.data.meshes.new(f"{tk.id}.bintang{k}")
                star_mesh.to_mesh(me); star_mesh.free()
                ob = objek(f"{tk.id}.bintang{k}", me, "Tokoh")
                ob.parent = kp
                ob.location = (bx + dx, -0.258, bz + dz)
                me.materials.append(putih)
        return
    return _p3_lapisan_asli(tk, lp)


# ═══════════════════════════════════ rambut helai prosedural ═══════════════════════════════════
_rambut3d_asli = rambut3d
RAMBUT3D = tuple(RAMBUT3D) + ("emo", "emo_panjang", "emo_lurus", "tirai")
_PROFIL = {}


def _profil_helai():
    if "ob" in _PROFIL and _PROFIL["ob"].name in bpy.data.objects:
        return _PROFIL["ob"]
    cu = bpy.data.curves.new("ProfilHelai", "CURVE")
    sp = cu.splines.new("POLY")
    sp.points.add(9)
    for i, p in enumerate(sp.points):
        a = 2 * math.pi * i / 10
        p.co = (math.cos(a), 0.5 * math.sin(a), 0, 1)
    sp.use_cyclic_u = True
    ob = objek("ProfilHelai", cu, "Tokoh")
    ob.hide_render = True; ob.hide_viewport = True
    _PROFIL["ob"] = ob
    return ob


class _Helai:
    """Helai rambut pipih meruncing dengan tabrakan kotak (kepala & badan) di koordinat lokal kepala."""
    C = Vector((0, 0.01, 0.255))
    HALF = (0.252, 0.252, 0.235)

    def __init__(self, seed, besar=1.0):
        self.r = _rk.Random(seed)
        self.half = tuple(h * besar for h in self.HALF)
        self.obs = [((-0.218, -0.218, 0.0), (0.218, 0.218, 0.462)), ((-0.74, -0.2, -0.75), (0.74, 0.2, 0.0))]
        self.helai = []

    def permukaan(self, d, p=4.0):
        d = Vector(d).normalized()
        a, b, c = self.half
        s = (abs(d.x / a) ** p + abs(d.y / b) ** p + abs(d.z / c) ** p) ** (-1 / p)
        q = d * s
        n = Vector((math.copysign(abs(q.x / a) ** (p - 1) / a, q.x), math.copysign(abs(q.y / b) ** (p - 1) / b, q.y),
                    math.copysign(abs(q.z / c) ** (p - 1) / c, q.z))).normalized()
        return self.C + q, n

    def tabrak(self, p, pref=None, m=0.012):
        for k, (mn, mx) in enumerate(self.obs):
            if all(mn[i] - m < p[i] < mx[i] + m for i in range(3)):
                pen = []
                for i in range(3):
                    pen.append((p[i] - (mn[i] - m), i, -1)); pen.append(((mx[i] + m) - p[i], i, 1))
                d_, i, s = min(pen)
                if pref is not None and k > 0:
                    i, s = pref
                p = p.copy(); p[i] = (mn[i] - m) if s < 0 else (mx[i] + m)
        return p

    def peluk(self, p, jarak=0.014, z_bawah=-0.02):
        """Titik di atas garis telinga ditempelkan ke permukaan batok (+jarak): helai mengikuti lengkung kepala,
        tidak lepas lurus dari tepi batok lalu mencuat seperti pinggiran topi."""
        d = p - self.C
        if d.z < z_bawah or d.length < 1e-6:
            return p
        q, n_ = self.permukaan(d)
        luar = (p - q).dot(n_)
        if luar > jarak or luar < 0:
            return q + n_ * jarak
        return p

    def helai_baru(self, akar, d0, L, r0, n=10, grav=0.6, gel=0.0, frek=1.5, lenting=None, acak=0.12, dorong=None, pref=None, peluk=False):
        R = self.r
        pts, d = [Vector(akar)], Vector(d0).normalized()
        seg = L / n
        fase = R.uniform(0, 6.28)
        for i in range(1, n + 1):
            t = i / n
            d = d + Vector((0, 0, -grav * seg * 6.0))
            d += Vector((R.gauss(0, acak), R.gauss(0, acak), R.gauss(0, acak * 0.5))) * seg * 6
            if dorong is not None:
                d += Vector(dorong) * seg * 3
            if lenting is not None and t > 0.62:
                d += Vector(lenting) * seg * 8
            d.normalize()
            p = pts[-1] + d * seg
            if gel:
                sisi = d.cross(Vector((0, 0, 1)))
                if sisi.length > 1e-4:
                    p += sisi.normalized() * gel * (math.sin(t * frek * 6.283 + fase) - math.sin((t - 1 / n) * frek * 6.283 + fase))
            p = self.tabrak(p, pref)
            if peluk:
                p = self.peluk(p, 0.012 + 0.004 * i / n)
            if (p - pts[-1]).length > 1e-6:
                d = (p - pts[-1]).normalized()
            pts.append(p)
        rads = [max(0.0025, r0 * (1 - (i / n) ** 1.5) * (0.9 + 0.25 * math.sin(math.pi * i / n))) for i in range(n + 1)]
        self.helai.append((pts, rads))

    def batok(self, nama, titik, normal, mat, parent, susut=0.985):
        bm = bmesh.new()
        bmesh.ops.create_uvsphere(bm, u_segments=40, v_segments=24, radius=1.0)
        for v in bm.verts:
            q, _ = self.permukaan(v.co)
            v.co = self.C + (q - self.C) * susut
        bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=Vector(titik),
                               plane_no=Vector(normal).normalized(), clear_inner=True)
        for f in bm.faces:
            f.smooth = True
        me = bpy.data.meshes.new(nama)
        bm.to_mesh(me); bm.free()
        ob = objek(nama, me, "Tokoh"); ob.parent = parent
        me.materials.append(mat)
        return ob

    def jadi(self, nama, mat, parent):
        cu = bpy.data.curves.new(nama, "CURVE")
        cu.dimensions = "3D"; cu.twist_mode = "MINIMUM"
        cu.bevel_mode = "OBJECT"; cu.bevel_object = _profil_helai(); cu.use_fill_caps = True
        for pts, rads in self.helai:
            sp = cu.splines.new("POLY")
            sp.points.add(len(pts) - 1)
            for pp, co, rr in zip(sp.points, pts, rads):
                pp.co = (co.x, co.y, co.z, 1); pp.radius = rr
        ob = objek(nama, cu, "Tokoh"); ob.parent = parent
        cu.materials.append(mat)
        return ob


def _rambut_emo(tk, kp, mat, poni=1.0, volume=1.0, lenting=1.0):
    H = _Helai(tk.seed + 101, 1.0 + 0.12 * (volume - 1))
    R = H.r
    C = H.C
    H.batok(f"{tk.id}.rambut_batok", (0, -0.03, C.z + 0.06), (0, 0.5, 0.86), mat, kp)
    H.batok(f"{tk.id}.rambut_batok_b", (0, 0.06, C.z), (0, 1, 0.15), mat, kp)
    puncak = C + Vector((0, 0.05, 0.27))
    for i in range(150):  # mahkota: gumpalan rebah dari ubun-ubun, ujung melenting
        th = R.uniform(0, 2 * math.pi); z = R.uniform(0.0, 1.0)
        d = Vector((math.cos(th) * math.sqrt(1 - z * z), math.sin(th) * math.sqrt(1 - z * z), z))
        if d.y < -0.35 and d.z < 0.7:
            continue
        akar, nrm = H.permukaan(d)
        v = akar - puncak
        tan = v - v.dot(nrm) * nrm
        tan = tan.normalized() if tan.length > 1e-5 else Vector((0, 1, 0))
        luar = Vector((nrm.x, nrm.y, 0)); luar = luar.normalized() if luar.length > 1e-3 else tan
        H.helai_baru(akar - nrm * 0.01, tan + nrm * 0.3, R.uniform(0.2, 0.32) * volume, R.uniform(0.05, 0.08), 10, 0.4,
                     lenting=luar * 0.14 * lenting + nrm * 0.08 * lenting, acak=0.1, pref=(1, 1))
    nf = 22
    for i in range(nf):  # poni: dari tepi dahi jatuh ke alis/mata, ada celah
        x = -0.24 + 0.48 * (i + R.uniform(0.1, 0.9)) / nf
        akar, nrm = H.permukaan((x / 0.25, -0.8, 0.55 + R.uniform(-0.03, 0.08)))
        turun = (akar.z - (C.z + 0.04 - 0.05 * (poni - 1) * 2)) * R.uniform(0.85, 1.12) * poni
        H.helai_baru(akar + Vector((0, -0.012, 0)), Vector((x * 0.8 + R.uniform(-0.15, 0.15), -0.45, -1)), turun * 1.05,
                     R.uniform(0.038, 0.055), 10, 0.4, acak=0.06, lenting=Vector((math.copysign(0.18, x) * lenting, -0.1, 0.06)))
    for s in (-1, 1):
        for i in range(20):
            akar, nrm = H.permukaan((s, R.uniform(-0.55, 0.6), R.uniform(0.0, 0.7)))
            H.helai_baru(akar, Vector((s * 0.25, R.uniform(-0.3, 0.2), -1)), R.uniform(0.18, 0.27) * volume, R.uniform(0.045, 0.065), 10, 0.5,
                         lenting=Vector((s * 0.15 * lenting, 0, 0.06)))
    for i in range(44):
        akar, nrm = H.permukaan((R.uniform(-0.9, 0.9), 1, R.uniform(-0.4, 0.8)))
        H.helai_baru(akar, Vector((R.uniform(-0.3, 0.3), 0.45, -0.9)), R.uniform(0.22, 0.32) * volume, R.uniform(0.05, 0.075), 10, 0.5,
                     lenting=Vector((0, 0.35 * lenting, 0.12)), pref=(1, 1))
    H.jadi(f"{tk.id}.rambut_helai", mat, kp)


def _rambut_panjang(tk, kp, mat, ujung_z=-0.6, gel=0.025, poni=1.0, tutup=False, liar=0.0):
    H = _Helai(tk.seed + 202)
    R = H.r
    C = H.C
    H.batok(f"{tk.id}.rambut_batok", (0, -0.03, C.z + 0.08), (0, 0.5, 0.86), mat, kp)
    H.batok(f"{tk.id}.rambut_batok_b", (0, 0.06, C.z), (0, 1, 0.15), mat, kp)
    for i in range(70):  # mahkota mengalir dari belahan
        x = R.uniform(-0.7, 0.7)
        akar, nrm = H.permukaan((x * 0.6, R.uniform(-0.5, 0.5), 1))
        v_ = akar - (C + Vector((0, 0.02, 0.25)))
        tan = v_ - v_.dot(nrm) * nrm
        tan = tan.normalized() if tan.length > 1e-5 else Vector((math.copysign(1, x), 0, 0))
        H.helai_baru(akar - nrm * 0.012, tan + Vector((0, 0, -0.35)), R.uniform(0.26, 0.36),
                     R.uniform(0.045, 0.065), 12, 0.9, acak=0.05 + liar * 0.5, pref=(1, 1), peluk=True)
    nb = 28 if not tutup else 80
    for i in range(nb):  # poni
        x = R.uniform(-0.24, 0.24)
        akar, nrm = H.permukaan((x / 0.25, -0.85, 0.7 + R.uniform(-0.05, 0.1)))
        if tutup:
            L = (akar.z - R.uniform(-0.25, 0.05)) * R.uniform(0.95, 1.1)
            r0 = R.uniform(0.022, 0.04)
        else:
            L = (akar.z - (C.z + 0.085)) * poni * R.uniform(0.8, 1.05)
            if abs(x) < 0.05 and R.random() < 0.5:
                L *= 1.35
            r0 = R.uniform(0.032, 0.05)
        H.helai_baru(akar + Vector((0, -0.012, 0)), Vector((x * 0.6, -0.3, -1)), L, r0, 14 if tutup else 11, 0.6, gel=gel * 0.4,
                     acak=0.06 + liar, pref=(1, -1))
    for s in (-1, 1):  # tirai samping di depan bahu
        for i in range(46):
            akar, nrm = H.permukaan((s, R.uniform(-0.35, 0.3), R.uniform(-0.2, 0.6)))
            L = (akar.z - ujung_z) * R.uniform(0.85, 1.1)
            depan = akar.y < 0.0 and not tutup   # hantu: depan sudah tertutup poni panjang
            H.helai_baru(akar, Vector((s * 0.35, -0.25 if depan else 0.25, -0.9)), L, R.uniform(0.032, 0.05), 18, 0.75, gel=gel,
                         frek=R.uniform(0.9, 1.6), acak=0.05 + liar, dorong=(s * 0.01, -0.035 if depan else 0.05, 0),
                         pref=(1, -1 if depan else 1), peluk=True)
    for i in range(200):  # massa belakang
        akar, nrm = H.permukaan((R.uniform(-1.2, 1.2), 1, R.uniform(-0.7, 1.0)))
        L = (akar.z - ujung_z) * R.uniform(0.9, 1.1)
        H.helai_baru(akar, Vector((R.uniform(-0.5, 0.5), 0.8, -0.8)), L, R.uniform(0.038, 0.062), 18, 0.7, gel=gel, frek=R.uniform(0.9, 1.6),
                     acak=0.05 + liar, dorong=(0, 0.1, 0), pref=(1, 1), peluk=True)
    for i in range(0):  # anak rambut liar (dimatikan: helai tipis terlihat seperti kawat)
        akar, nrm = H.permukaan((R.uniform(-1, 1), R.uniform(-0.6, 0.6), R.uniform(0.0, 0.6)))
        H.helai_baru(akar, nrm * 0.5 + Vector((0, 0, -1)), R.uniform(0.2, 0.5), 0.012, 12, 0.6, acak=0.3, gel=gel)
    H.jadi(f"{tk.id}.rambut_helai", mat, kp)


_HELAI_BADAN = {}


def rambut3d(tk, kp, jenis, warna):
    R_ = tk.spec.get("remaja") or {}
    _HELAI_BADAN["x"] = 0.36 * float(R_.get("ramping", 1.0)) * (0.92 if R_.get("cewek") else 1.0)
    if jenis not in ("emo", "emo_panjang", "emo_lurus", "tirai"):
        return _rambut3d_asli(tk, kp, jenis, warna)
    sp = tk.spec
    mat = bahan("rambut", warna)
    o = sp.get("rambut_opsi", {})
    if jenis == "emo":
        _rambut_emo(tk, kp, mat, float(o.get("poni", 1.0)), float(o.get("volume", 1.0)), float(o.get("lenting", 1.0)))
    elif jenis == "emo_panjang":
        _rambut_panjang(tk, kp, mat, float(o.get("ujung_z", -0.62)), 0.03, float(o.get("poni", 1.0)))
    elif jenis == "emo_lurus":
        _rambut_panjang(tk, kp, mat, float(o.get("ujung_z", -0.55)), 0.008, float(o.get("poni", 1.0)))
    else:
        _rambut_panjang(tk, kp, mat, float(o.get("ujung_z", -0.4)), 0.015, 1.0, tutup=True, liar=0.06)


# ═══════════════════════════════════ tubuh remaja baru (Kamar Keenam, Des 2026) ═══════════════════════════════════
# Model baru dari nol: proporsi remaja SMA (±1,70 m cowok, ±1,62 m cewek), kepala kecil proporsional, bahu & pinggul
# sempit, lengan & kaki ramping. Kerangka tetap R6-menekuk (siku & lutut), sendi dipindah ke posisi remaja.
# Pakaian dibangun langsung jadi bagian badan (bahan kain/rajut/denim prosedural), bukan pakaian3d lama.
KEPALA_S = 0.62


def _turunan_dari(ob, induk):
    p = ob.parent
    while p is not None:
        if p == induk:
            return True
        p = p.parent
    return False


def _gpt(tk, nama, uk, pusat, mat, parent, bevel=0.03, seg=3, rot=(0, 0, 0)):
    return kotak(f"{tk.id}.r_{nama}", uk, pusat, mat, bevel, seg, kol="Tokoh", parent=parent, rot=rot)


def _tabung(tk, nama, r, h, pusat, mat, parent, r2=None, rot=(0, 0, 0), seg=20, bevel=0.0):
    return silinder(f"{tk.id}.r_{nama}", r, h, pusat, mat, seg, bevel, "Tokoh", parent, rot=rot, r2=r2)


def _bintang(tk, nama, s, pusat, mat, parent, rot=(90, 0, 0), tebal=0.006):
    bm = bmesh.new()
    pts = []
    for i in range(10):
        rr = s if i % 2 == 0 else s * 0.42
        a = math.pi / 2 + i * math.pi / 5
        pts.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), 0)))
    bm.faces.new(pts)
    ex = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:])
    for v in [e for e in ex["geom"] if isinstance(e, bmesh.types.BMVert)]:
        v.co.z += tebal
    me = bpy.data.meshes.new(f"{tk.id}.r_{nama}")
    bm.to_mesh(me); bm.free()
    ob = objek(f"{tk.id}.r_{nama}", me, "Tokoh")
    ob.parent = parent; ob.location = pusat; ob.rotation_euler = tuple(math.radians(a) for a in rot)
    me.materials.append(mat)
    return ob


def _badan_lancip(tk, nama, irisan, mat, parent, bevel=0.06):
    """Badan satu potong: irisan (z, lebar, tebal) disambung, sudut dibulatkan (perut ramping, dada melebar)."""
    bm = bmesh.new()
    cin = []
    for z, w, d in irisan:
        cin.append([bm.verts.new((sx * w / 2, sy * d / 2, z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    for a_, b_ in zip(cin, cin[1:]):
        for i in range(4):
            j = (i + 1) % 4
            bm.faces.new((a_[i], a_[j], b_[j], b_[i]))
    bm.faces.new(list(reversed(cin[0]))); bm.faces.new(cin[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(f"{tk.id}.r_{nama}")
    bm.to_mesh(me); bm.free()
    ob = objek(f"{tk.id}.r_{nama}", me, "Tokoh"); ob.parent = parent
    me.materials.append(mat)
    m = ob.modifiers.new("bevel", "BEVEL"); m.width = bevel; m.segments = 4; m.limit_method = "ANGLE"
    for pl in me.polygons:
        pl.use_smooth = True
    uv = me.uv_layers.new()
    for l in me.loops:
        co = me.vertices[l.vertex_index].co
        uv.data[l.index].uv = (co.x * 3 + co.y * 3, co.z * 3)
    return ob


def _rok_cincin(nama, parent, pusat, z0, z1, r0, r1, lipit, seg, mat, sisi_dalam=0):
    """Cincin rok berlipit (zigzag) elips asimetris: r = (samping, depan(-Y), belakang(+Y)) di atas (z0) & bawah (z1)."""
    bm = bmesh.new()
    cin = []
    for z, (rs, rd, rb), amp in ((z0, r0, 0.004), (z1, r1, lipit)):
        ring = []
        for i in range(seg):
            a = 2 * math.pi * i / seg
            cx, cy = math.cos(a), math.sin(a)
            ry = rd if cy < 0 else rb
            rx = rs * (0.82 if sisi_dalam and cx * sisi_dalam > 0 else 1.0)   # sisi dalam (antar paha) lebih ramping
            f = 1.0 + (amp if i % 2 else -amp * 0.35)
            ring.append(bm.verts.new((pusat[0] + cx * rx * f, pusat[1] + cy * ry * f, z)))
        cin.append(ring)
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((cin[0][i], cin[1][i], cin[1][j], cin[0][j]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new(nama)
    bm.to_mesh(me); bm.free()
    uv = me.uv_layers.new()
    for l in me.loops:
        co = me.vertices[l.vertex_index].co
        uv.data[l.index].uv = ((math.atan2(co.y, co.x) / math.pi) * 2.0, co.z * 3.0)
    ob = objek(nama, me, "Tokoh"); ob.parent = parent
    me.materials.append(mat)
    m = ob.modifiers.new("tebal", "SOLIDIFY"); m.thickness = 0.01; m.offset = 1.0
    return ob


def bangun_remaja(tk):
    sp, tid = tk.spec, tk.id
    R = sp["remaja"]
    cewek = R.get("cewek", False)
    k = float(R.get("ramping", 1.0)) * (0.92 if cewek else 1.0)   # pengali lebar
    S = tk.sendi
    kp, dd, pg = S["kepala"], S["dada"], S["pinggul"]
    # 1) buang seluruh balok badan lama (kepala, stiker wajah & rambut di bawah kepala dipertahankan)
    for ob in list(bpy.data.objects):
        if ob.name.startswith(tid + ".") and ob.type in ("MESH", "CURVE", "FONT") and not _turunan_dari(ob, kp):
            bpy.data.objects.remove(ob, do_unlink=True)
    # 2) sendi ke proporsi remaja
    kp.location = (0, 0, 0.55)
    kp.scale = (KEPALA_S,) * 3
    for sisi, sx in (("ka", -1), ("ki", 1)):
        S[f"lengan_atas_{sisi}"].location = ((0.16 if not cewek else 0.15) * sx, 0, 0.43)
        S[f"lengan_bawah_{sisi}"].location = (0.05 * sx, 0, -0.30)
        S[f"kaki_atas_{sisi}"].location = (0.10 * sx, 0, 0)
    tk.tinggi_mata = 1.63
    # bahan
    kulit = bahan("plastik", sp.get("kulit", "#D9B9A3"), kasar=0.5)
    atas = R.get("atasan", {})
    bawah = R.get("bawahan", {})
    sepatu = R.get("sepatu", {})
    jenis_atas = atas.get("jenis", "kaus")
    m_atas = bahan("rajut" if jenis_atas in ("sweter", "sweter_bahu") else "kain", atas.get("warna", "#222"))
    m_bawah = bahan("kain", bawah.get("warna", "#222"))
    m_sepatu = bahan("kulit", sepatu.get("warna", "#151517"))
    m_sol = bahan("karet", sepatu.get("sol", "#E9E6E0"))
    # 3) panggul & pinggang (ikut pinggul)
    lp, dp = 0.33 * k, 0.20
    jenis_bawah = bawah.get("jenis", "kargo")
    _gpt(tk, "panggul", (lp, dp, 0.24), (0, 0, 0.08), m_bawah if jenis_bawah != "rok" else bahan("kain", "#141416"), pg, 0.05)
    # 4) badan: perut menyempit, dada melebar (dua balok membulat)
    lb_, ld_ = 0.29 * k, (0.36 if not cewek else 0.32) * k
    _badan_lancip(tk, "badan", [(-0.02, lb_ * 0.98, 0.18), (0.16, lb_, 0.18), (0.30, ld_ * 0.97, 0.205), (0.44, ld_, 0.19)], m_atas, dd)
    _gpt(tk, "bahu", (ld_ + 0.02, 0.19, 0.06), (0, 0.0, 0.43), m_atas if jenis_atas != "sweter_bahu" else kulit, dd, 0.03)
    _tabung(tk, "leher", 0.05, 0.17, (0, 0.005, 0.51), kulit, dd)
    if jenis_atas == "hoodie":   # tudung terlipat di tengkuk + tali
        _gpt(tk, "tudung", (0.26 * k, 0.12, 0.13), (0, 0.11, 0.45), m_atas, dd, 0.05, rot=(-15, 0, 0))
        _gpt(tk, "saku_kanguru", (0.24 * k, 0.012, 0.12), (0, -0.098, 0.12), m_atas, dd, 0.02)
        m_tali = bahan("kain", atas.get("warna_tali", "#DADAD4"))
        for sx in (-1, 1):
            _gpt(tk, f"tali{sx}", (0.012, 0.012, 0.15), (0.04 * sx, -0.105, 0.36), m_tali, dd, 0.004)
    if jenis_atas in ("kaus", "kaus_panjang"):
        _tabung(tk, "kerah", 0.058, 0.03, (0, 0.005, 0.455), m_atas, dd)
    if jenis_atas == "sweter_bahu":   # sweter bahu terbuka: garis leher lebar, rib vertikal
        _gpt(tk, "garis_leher", (ld_ + 0.03, 0.215, 0.045), (0, 0, 0.405), m_atas, dd, 0.02)
        if atas.get("kerah_putih"):
            m_k = bahan("kain", "#EDEBE6")
            for sx in (-1, 1):
                _gpt(tk, f"kerah_putih{sx}", (0.11, 0.012, 0.07), (0.055 * sx, -0.108, 0.385), m_k, dd, 0.01, rot=(0, 18 * sx, 0))
    # sablon / logo di dada
    lg = atas.get("logo")
    if lg:
        m_lg = bahan("cat", lg.get("warna", "#D8D8D4"), kasar=0.6)
        if lg.get("jenis") == "bintang":
            _bintang(tk, "logo", lg.get("ukuran", 0.06), (lg.get("x", 0.0), -0.102, lg.get("z", 0.33)), m_lg, dd)
        elif lg.get("jenis") == "sigil":   # bintang empat sudut tipis + lingkaran (sigil perak)
            for i, (rz, pj) in enumerate(((0, 0.15), (90, 0.15), (45, 0.08), (-45, 0.08))):
                _gpt(tk, f"sigil{i}", (0.014, 0.004, pj), (0, -0.102, 0.31), m_lg, dd, 0.0, rot=(0, rz, 0))
            o_ = _tabung(tk, "sigil_cincin", 0.045, 0.004, (0, -0.101, 0.31), m_lg, dd, rot=(90, 0, 0), seg=24)
            o_.modifiers.new("lubang", "SOLIDIFY")
        elif lg.get("jenis") == "logo_band":   # tulisan runcing abstrak (bukan merek nyata)
            for i in range(7):
                _gpt(tk, f"logo{i}", (0.022, 0.004, 0.05 + 0.03 * (i % 3)), (-0.09 + i * 0.03, -0.102, 0.34), m_lg, dd, 0.0, rot=(0, (i - 3) * 9, 0))
            _gpt(tk, "logo_garis", (0.22, 0.004, 0.012), (0, -0.102, 0.29), m_lg, dd, 0.0)
    if atas.get("kalung"):
        m_kl = bahan("logam", "#C9C9CC", kasar=0.2)
        for i in range(9):
            a = math.pi * (i / 8)
            bola(f"{tid}.r_kalung{i}", 0.008, (0.07 * math.cos(a), -0.095 + 0.02 * math.sin(a) * 0, 0.43 - 0.06 * math.sin(a)), m_kl, 6, "Tokoh", dd)
        _bintang(tk, "liontin", 0.018, (0, -0.105, 0.36), m_kl, dd)
    # 5) lengan
    pendek = atas.get("lengan") == "pendek"
    la_w = (0.10 if not cewek else 0.088) * float(R.get("ramping", 1.0))
    for sisi, sx in (("ka", -1), ("ki", 1)):
        la, lb = S[f"lengan_atas_{sisi}"], S[f"lengan_bawah_{sisi}"]
        bola(f"{tid}.r_bahu_{sisi}", la_w * 0.68, (0.035 * sx, 0, -0.01), m_atas if jenis_atas != "sweter_bahu" else kulit, 14, "Tokoh", la)
        _gpt(tk, f"lengan_atas_{sisi}", (la_w, la_w * 1.08, 0.32), (0.05 * sx, 0, -0.15), kulit if pendek else m_atas, la, la_w * 0.45)
        if pendek:
            _gpt(tk, f"lengan_kaus_{sisi}", (la_w + 0.025, la_w * 1.08 + 0.025, 0.15), (0.05 * sx, 0, -0.06), m_atas, la, 0.04)
        bola(f"{tid}.r_siku_{sisi}", la_w * 0.5, (0, 0, 0), kulit if pendek else m_atas, 12, "Tokoh", lb)
        _gpt(tk, f"lengan_bawah_{sisi}", (la_w * 0.88, la_w * 0.95, 0.24), (0, 0, -0.115), kulit if pendek else m_atas, lb, la_w * 0.4)
        if not pendek:
            _gpt(tk, f"manset_{sisi}", (la_w * 0.95, la_w, 0.04), (0, 0, -0.225), m_atas, lb, 0.015)
        _gpt(tk, f"tangan_{sisi}", (la_w * 0.78, la_w * 0.42, 0.10), (0, -0.005, -0.30), kulit, lb, 0.025)
        _gpt(tk, f"jempol_{sisi}", (0.022, 0.03, 0.05), (-0.035 * sx, -0.03, -0.275), kulit, lb, 0.01)
    # 6) kaki
    pw = (0.145 if not cewek else 0.13) * float(R.get("ramping", 1.0))
    rok = jenis_bawah == "rok"
    for sisi, sx in (("ka", -1), ("ki", 1)):
        ka, kb, tp = S[f"kaki_atas_{sisi}"], S[f"kaki_bawah_{sisi}"], S[f"telapak_{sisi}"]
        m_paha = kulit if rok else m_bawah
        _gpt(tk, f"paha_{sisi}", (pw, pw * 1.08, 0.40), (0, 0, -0.18), m_paha, ka, pw * 0.42)
        bola(f"{tid}.r_lutut_{sisi}", pw * 0.46, (0, 0, 0), m_paha, 12, "Tokoh", kb)
        _gpt(tk, f"betis_{sisi}", (pw * 0.82, pw * 0.92, 0.24), (0, 0, -0.10), m_paha, kb, pw * 0.38)
        if jenis_bawah == "kargo":   # saku samping + jahitan
            _gpt(tk, f"saku_kargo_{sisi}", (0.02, 0.11, 0.12), (0.075 * sx, 0, -0.24), m_bawah, ka, 0.012)
            _gpt(tk, f"lipat_{sisi}", (pw * 0.9, pw, 0.035), (0, 0, -0.205), m_bawah, kb, 0.015)
        kk = R.get("kaus_kaki")
        if kk:   # penghangat kaki rajut melorot
            m_kk = bahan("rajut", kk)
            _gpt(tk, f"kauskaki_{sisi}", (pw * 0.98, pw * 1.05, 0.15), (0, 0, -0.13), m_kk, kb, 0.045)
            _gpt(tk, f"kauskaki_b_{sisi}", (pw * 1.05, pw * 1.12, 0.06), (0, 0, -0.19), m_kk, kb, 0.03)
        _gpt(tk, f"sepatu_{sisi}", (0.11, 0.26, 0.075), (0, -0.04, -0.055), m_sepatu, tp, 0.03)
        _gpt(tk, f"sol_{sisi}", (0.115, 0.27, 0.03), (0, -0.04, -0.095), m_sol, tp, 0.01)
    if rok:
        w2 = bawah.get("warna2")
        mat = _bahan_kotak_rok(bawah.get("warna", "#141416"), w2) if w2 else bahan("kain", bawah.get("warna", "#141416"))
        pj = float(bawah.get("panjang", -0.20))
        # rok dua bagian supaya ikut paha saat duduk/jalan: sabuk pinggang tetap di pinggul + dua 'kelopak' lipit
        # yang menempel di paha (sisi belakang memeluk paha, depan & samping melebar). Saat berdiri keduanya bertumpuk di
        # tengah jadi terlihat satu rok; saat duduk kelopak rebah di atas pangkuan, tidak menembus paha/kursi.
        _rok_cincin(f"{tid}.r_rok_pinggang", pg, (0, 0), 0.15, -0.005, (0.185 * k, 0.11 * k, 0.11 * k), (0.195 * k, 0.12 * k, 0.12 * k), 0.035, 40, mat)
        for sisi, sx in (("ka", -1), ("ki", 1)):
            _rok_cincin(f"{tid}.r_rok_{sisi}", S[f"kaki_atas_{sisi}"], (-0.035 * sx, 0.0), 0.035, pj,
                        (0.125 * k, 0.12 * k, 0.09 * k), (0.165 * k, 0.17 * k, 0.095 * k), 0.06, 28, mat, sisi_dalam=-sx)
    if bawah.get("sabuk"):
        _gpt(tk, "sabuk", (lp + 0.012, dp + 0.012, 0.035), (0, 0, 0.17), bahan("kulit", "#0F0F11"), pg, 0.012)
        _gpt(tk, "gesper", (0.04, 0.008, 0.03), (0, -dp / 2 - 0.008, 0.17), bahan("logam", "#C9C9CC", kasar=0.25), pg, 0.004)
    if bawah.get("rantai"):
        m_r = bahan("logam", "#C9C9CC", kasar=0.2)
        for i in range(10):
            a = i / 9
            bola(f"{tid}.r_rantai{i}", 0.008, (0.08 + 0.09 * a, -0.10 + 0.05 * a, 0.14 - 0.08 * math.sin(math.pi * a)), m_r, 6, "Tokoh", pg)
    # 7) aksesori kepala (koordinat lokal kepala, ikut skala kepala)
    for lp_ in R.get("lapisan", []):
        _p3_lapisan(tk, lp_)


_tokoh_bangun_asli = Tokoh._bangun


def _remaja_bawaan(sp):
    """Tokoh tanpa spec 'remaja' tetap dibangun gaya Low Poly Horror: warna & gaya baju lama dipetakan ke badan remaja."""
    p3 = sp.get("pakaian3d") or {}
    at, bw = p3.get("atasan") or {}, p3.get("bawahan") or {}
    gb = at.get("jenis") or sp.get("gaya_baju", "kaus")
    jenis_atas = {"hoodie": "hoodie", "hoodie_terbuka": "hoodie", "sweter": "sweter", "kardigan": "sweter", "kaus": "kaus"}.get(gb, "kaus_panjang")
    lengan = at.get("lengan") or sp.get("lengan") or ("pendek" if jenis_atas == "kaus" else "panjang")
    gc = bw.get("jenis") or sp.get("gaya_celana")
    r = {"atasan": {"jenis": jenis_atas, "warna": at.get("warna") or sp.get("baju", "#3B4A6B"), "lengan": lengan},
         "bawahan": {"jenis": "panjang" if gc == "kain" else "kargo", "warna": bw.get("warna") or sp.get("celana", "#2C2C34")},
         "sepatu": {"warna": sp.get("sepatu", "#151515"), "sol": sp.get("warna_sol", "#E9E6E0")}}
    if sp.get("cewek"):
        r["cewek"] = True
    return r


def _tokoh_bangun_baru(self):
    # gaya Low Poly Horror berlaku untuk SEMUA tokoh (kerangka mesin sudah berproporsi remaja)
    if not self.spec.get("remaja"):
        self.spec["remaja"] = _remaja_bawaan(self.spec)
    _tokoh_bangun_asli(self)
    s = self.akar.scale[0]
    self.akar.scale = (1, 1, 1)
    bangun_remaja(self)
    self.akar.scale = (s, s, s)


Tokoh._bangun = _tokoh_bangun_baru
# helai rambut: badan remaja (bahu sempit) di koordinat lokal kepala yang diskala
_Helai.__init__orig = _Helai.__init__


def _helai_init(self, seed, besar=1.0):
    _Helai.__init__orig(self, seed, besar)
    bx = _HELAI_BADAN.get("x", 0.38)
    self.obs = [((-0.218, -0.218, 0.0), (0.218, 0.218, 0.462)), ((-bx, -0.19, -1.4), (bx, 0.19, -0.12))]


_Helai.__init__ = _helai_init


# ═══════════════════════════════════ gaya tubuh per tokoh (pose natural, beda tiap orang) ═══════════════════════════════════
# spec "gaya": [{"t": detik timeline, "durasi": blend, "sendi": {"dada": [rx, ry, rz], ...}}, ...]
# ditambahkan lewat delta_rotation_euler di atas animasi mesin, jadi idle, bicara & langkah tetap jalan.
def pasang_gaya_tubuh(tk, fps):
    g = tk.spec.get("gaya")
    if not g:
        return
    semua = set()
    for k_ in g:
        semua |= set(k_.get("sendi", {}).keys())
    for nm in semua:
        ob = tk.sendi.get(nm)
        if ob is None:
            continue
        sebelum = (0.0, 0.0, 0.0)
        for i, k_ in enumerate(sorted(g, key=lambda x: x["t"])):
            raw = k_.get("sendi", {}).get(nm, (0, 0, 0))
            if isinstance(raw, dict):
                raw = semantik(nm, raw)[:3]
            v = tuple(math.radians(a) for a in raw)
            f0 = max(1, round(float(k_["t"]) * fps))
            f1 = f0 + max(1, round(float(k_.get("durasi", 0.5)) * fps))
            if float(k_["t"]) <= 0.001:   # pose awal: sudah terpasang sejak frame pertama
                f0, f1 = 0, 1
                sebelum = v
            ob.delta_rotation_euler = sebelum
            ob.keyframe_insert("delta_rotation_euler", frame=f0)
            ob.delta_rotation_euler = v
            ob.keyframe_insert("delta_rotation_euler", frame=f1)
            sebelum = v


# pose duduk khusus per tokoh ("pose_duduk": {sendi: niat}) menggantikan sendi itu di pose duduk dasar mesin,
# jadi tiap orang duduk dengan gaya sendiri tapi tetap lewat jalur pose mesin (gestur & toleh tetap menumpuk benar)
_pose_dasar_asli = Animator._pose_dasar


def _pose_dasar_baru(self, tk, nama):
    d = _pose_dasar_asli(self, tk, nama)
    if nama == "duduk" and tk.spec.get("pose_duduk"):
        d = dict(d)
        for s_, niat in tk.spec["pose_duduk"].items():
            d[s_] = semantik(s_, niat)
    return d


Animator._pose_dasar = _pose_dasar_baru
