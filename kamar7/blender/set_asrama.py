# set_asrama.py: set "kamar_asrama" gaya Low Poly Horror (dimuat bangun.py lewat exec, berbagi global bangun.py)
# Kamar asrama bernomor (ranjang susun kayu, meja kartu, meja belajar + lampu hangat, lemari, poster, jendela kaca ke lorong,
# pintu berengsel yang bisa dibuka beranimasi) + lorong lurus di balik jendela & pintu: lantai ubin, dinding krem dengan
# cat bawah hijau tua, pintu kamar lain, neon plafon yang makin jarang & redup ke ujung, dinding buntu + bohlam darurat.
# Denah & nama tempat: referensi/set-kamar-asrama.md. Pertama dipakai di Kamar Keenam Part 1 (Des 2026).

import random as _rk

TUAS = {"x": 0.9, "y": 0.045, "z": 1.05, "panjang": 0.12}   # tuas pintu (lokal engsel): dipakai hidup.py aksi pegang_pintu
KK = {"lx": 6.4, "ly": 5.6, "tg": 3.25, "lor_y0": 3.0, "lor_y1": 33.0, "lor_x0": -1.3, "lor_x1": 2.1,
      "pintu_x": 1.25, "jendela_x": -0.35, "jendela_w": 1.3, "jendela_z": (1.0, 2.15)}


def _ranjang_kayu(nama, pusat, yaw, kayu, sprei, selimut, bantal, atas=True, seed=1):
    """Ranjang susun kayu asrama: 4 tiang, rel, 2 kasur bersprei, bantal, selimut kusut, tangga."""
    r = _rk.Random(seed)
    ind = kosong(nama, pusat, None, "Set", 0.2)
    ind.rotation_euler = (0, 0, math.radians(yaw))
    L, W = 2.05, 1.0
    for sx in (-1, 1):
        for sy in (-1, 1):
            kotak(f"{nama}_tiang{sx}{sy}", (0.075, 0.075, 2.25), (sx * W / 2, sy * L / 2, 1.125), kayu, 0.01, parent=ind)
    for i, z in enumerate((0.30, 1.58)):
        for sx in (-1, 1):
            kotak(f"{nama}_rel{i}{sx}", (0.05, L, 0.14), (sx * W / 2, 0, z), kayu, 0.008, parent=ind)
        for sy in (-1, 1):
            kotak(f"{nama}_relu{i}{sy}", (W, 0.05, 0.14), (0, sy * L / 2, z), kayu, 0.008, parent=ind)
        kotak(f"{nama}_alas{i}", (W - 0.06, L - 0.06, 0.03), (0, 0, z + 0.02), kayu, 0.004, parent=ind)
        kotak(f"{nama}_kasur{i}", (W - 0.08, L - 0.08, 0.15), (0, 0, z + 0.11), sprei, 0.05, 3, parent=ind)
        kotak(f"{nama}_bantal{i}", (0.62, 0.38, 0.12), (r.uniform(-0.05, 0.05), L / 2 - 0.3, z + 0.24), bantal, 0.05, 3, parent=ind,
              rot=(0, 0, r.uniform(-6, 6)))
        kotak(f"{nama}_selimut{i}", (W - 0.04, 0.9, 0.06), (0, -L / 2 + 0.55 + r.uniform(-0.1, 0.1), z + 0.2), selimut, 0.03, 3,
              parent=ind, rot=(r.uniform(-3, 3), 0, r.uniform(-4, 4)))
    # pagar pengaman kasur atas
    kotak(f"{nama}_pagar", (0.04, L * 0.7, 0.05), (-W / 2, -0.15, 1.95), kayu, 0.006, parent=ind)
    for k in range(3):
        kotak(f"{nama}_pagar_t{k}", (0.04, 0.04, 0.32), (-W / 2, -0.15 + (k - 1) * 0.65, 1.80), kayu, 0.005, parent=ind)
    # tangga di kaki ranjang
    for sx in (-1, 1):
        kotak(f"{nama}_tangga{sx}", (0.04, 0.04, 1.8), (W / 2 + 0.03, -L / 2 + 0.35 + sx * 0.17, 0.9), kayu, 0.005, parent=ind)
    for k in range(5):
        kotak(f"{nama}_anak_tangga{k}", (0.04, 0.38, 0.035), (W / 2 + 0.03, -L / 2 + 0.35, 0.35 + k * 0.30), kayu, 0.004, parent=ind)
    return ind


def _lemari(nama, pusat, yaw, kayu, kayu_gelap):
    ind = kosong(nama, pusat, None, "Set", 0.2)
    ind.rotation_euler = (0, 0, math.radians(yaw))
    kotak(nama + "_badan", (1.1, 0.58, 2.05), (0, 0, 1.03), kayu, 0.01, parent=ind)
    for sx in (-1, 1):
        kotak(f"{nama}_daun{sx}", (0.52, 0.03, 1.8), (sx * 0.27, -0.3, 1.12), kayu_gelap, 0.008, parent=ind)
        kotak(f"{nama}_gagang{sx}", (0.02, 0.03, 0.14), (sx * 0.05, -0.325, 1.15), bahan("logam", "#9A8A5A", kasar=0.3), 0.004, parent=ind)
    kotak(nama + "_laci", (1.06, 0.03, 0.18), (0, -0.3, 0.12), kayu_gelap, 0.006, parent=ind)
    kotak(nama + "_mahkota", (1.18, 0.64, 0.06), (0, 0, 2.08), kayu_gelap, 0.01, parent=ind)
    return ind


def _pintu_engsel(nama, x, y, buka_t, fps, menghadap=-1, warna="#5B4029", nomor=None, sudut=100.0, tuas_t=None):
    """Pintu berengsel di dinding sejajar X, membuka ke arah -Y (ke kamar) saat buka_t (detik) sebesar 'sudut' derajat.
    Gagang = TUAS (lever) di dua sisi pada poros sendiri: ditekan turun 35 derajat di tuas_t (bawaan buka_t - 0,25),
    ditahan sampai pintu terbuka, lalu kembali naik. Poros: {nama}_tuas_d (sisi kamar) & {nama}_tuas_l (sisi lorong)."""
    md = bahan("kayu", warna)
    kusen = bahan("cat", "#3A2E24", kasar=0.4)
    logam = bahan("logam", "#B9A15E", kasar=0.25)
    eng = kosong(nama + "_engsel", (x - 0.52, y, 0), None, "Set", 0.1)
    kotak(nama + "_daun", (1.02, 0.05, 2.18), (0.51, 0, 1.1), md, 0.01, parent=eng)
    for k, (zc, hh) in enumerate(((0.55, 0.78), (1.55, 0.95))):
        for sy in (-1, 1):
            kotak(f"{nama}_panel{k}{sy}", (0.74, 0.015, hh), (0.51, sy * 0.03, zc), md, 0.008, parent=eng)
    poros = {}
    for sy, sisi in ((-1, "d"), (1, "l")):
        silinder(f"{nama}_roset_{sisi}", 0.032, 0.012, (TUAS["x"], sy * 0.031, TUAS["z"]), logam, 20, 0.003, "Set", eng, rot=(90, 0, 0))
        pv = kosong(f"{nama}_tuas_{sisi}", (TUAS["x"], sy * TUAS["y"], TUAS["z"]), eng, "Set", 0.03)
        kotak(f"{nama}_tuas_batang_{sisi}", (TUAS["panjang"], 0.018, 0.022), (-TUAS["panjang"] / 2 + 0.012, 0, 0), logam, 0.006, parent=pv)
        silinder(f"{nama}_tuas_leher_{sisi}", 0.011, 0.03, (0, -sy * 0.01, 0), logam, 12, 0.002, "Set", pv, rot=(90, 0, 0))
        kotak(f"{nama}_lubang_kunci_{sisi}", (0.012, 0.004, 0.024), (TUAS["x"], sy * 0.027, TUAS["z"] - 0.075), bahan("gelap", "#151210"), 0.003, parent=eng)
        poros[sisi] = pv
    for sx in (-1, 1):
        kotak(f"{nama}_kusen{sx}", (0.08, 0.26, 2.28), (x + sx * 0.56, y, 1.14), kusen, 0.008)
    kotak(nama + "_kusen_atas", (1.2, 0.26, 0.09), (x, y, 2.27), kusen, 0.008)
    if nomor is not None:
        plat = bahan("logam", "#B9A15E", kasar=0.3)
        for sy, rz in ((1, 180), (-1, 0)):
            kotak(f"{nama}_plat{sy}", (0.26, 0.01, 0.18), (x, y + sy * 0.135, 2.47), plat, 0.01)
            t = teks(f"{nama}_nomor{sy}", str(nomor), 0.13, (x, y + sy * 0.142, 2.47), bahan("gelap", "#151210", kasar=0.4),
                     (90, 0, rz), "Set", 0.006)
    if buka_t is not None:
        f0 = max(1, round(float(buka_t) * fps))
        eng.rotation_euler = (0, 0, 0)
        eng.keyframe_insert("rotation_euler", index=2, frame=f0)
        eng.rotation_euler = (0, 0, math.radians(float(sudut) * menghadap))
        eng.keyframe_insert("rotation_euler", index=2, frame=f0 + int(0.7 * fps))
        ft = max(1, round(float(tuas_t if tuas_t is not None else float(buka_t) - 0.25) * fps))
        tekan = math.radians(-35.0)
        for pv in poros.values():
            for fr, val in ((ft, 0.0), (ft + max(2, round(0.15 * fps)), tekan), (f0 + round(0.35 * fps), tekan),
                            (f0 + round(0.5 * fps), 0.0)):
                pv.rotation_euler = (0, val, 0)
                pv.keyframe_insert("rotation_euler", index=1, frame=fr)
    return eng


def _kartu(nama, loc, rotz, muka=True, tumpuk=1, warna_pip="#B01E26", seed=1):
    """Kartu remi persegi membulat bertebal nyata (Solidify), tepi putih; muka = pip & indeks, punggung = merah berbingkai."""
    r_ = _rk.Random(seed)
    w, h, rr = 0.063, 0.088, 0.005
    pts = []
    for (cx, cy, a0) in ((w / 2 - rr, h / 2 - rr, 0), (-w / 2 + rr, h / 2 - rr, 90), (-w / 2 + rr, -h / 2 + rr, 180), (w / 2 - rr, -h / 2 + rr, 270)):
        for i in range(5):
            a = math.radians(a0 + 90 * i / 4)
            pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a), 0.0))
    me = bpy.data.meshes.new(nama)
    me.from_pydata(pts, [], [list(range(len(pts)))])
    me.update()
    putih = bahan("kertas", "#F4F1E8")
    merah = bahan("kertas", "#8E2A22")
    me.materials.append(putih if muka else merah)
    me.materials.append(putih)
    ob = objek(nama, me, "Set")
    ob.location = loc
    ob.rotation_euler = (math.radians(r_.uniform(-0.6, 0.6)), math.radians(r_.uniform(-0.6, 0.6)), math.radians(rotz))
    tebal = 0.0011 * tumpuk
    sm = ob.modifiers.new("tebal", "SOLIDIFY")
    sm.thickness = tebal
    sm.offset = 1.0
    sm.material_offset_rim = 1
    z = tebal + 0.0002

    def tempel(nm, vs, mat):
        m2 = bpy.data.meshes.new(nm)
        m2.from_pydata([(x_, y_, z) for x_, y_ in vs], [], [list(range(len(vs)))])
        m2.update()
        m2.materials.append(mat)
        o2 = objek(nm, m2, "Set")
        o2.parent = ob
        return o2

    if muka:
        pip = bahan("cat", warna_pip, kasar=0.5)
        tempel(nama + "_pip", [(0, 0.013), (-0.0095, 0), (0, -0.013), (0.0095, 0)], pip)
        for sx, sy in ((-1, 1), (1, -1)):
            cx, cy = sx * (w / 2 - 0.007), sy * (h / 2 - 0.009)
            tempel(f"{nama}_idx{sx}", [(cx - 0.0025, cy - 0.004), (cx + 0.0025, cy - 0.004), (cx + 0.0025, cy + 0.004), (cx - 0.0025, cy + 0.004)], pip)
    else:
        bw, bh, t_ = w - 0.007, h - 0.007, 0.0022
        luar = [(-bw / 2, -bh / 2), (bw / 2, -bh / 2), (bw / 2, bh / 2), (-bw / 2, bh / 2)]
        dalam = [(-bw / 2 + t_, -bh / 2 + t_), (bw / 2 - t_, -bh / 2 + t_), (bw / 2 - t_, bh / 2 - t_), (-bw / 2 + t_, bh / 2 - t_)]
        m2 = bpy.data.meshes.new(nama + "_bingkai")
        m2.from_pydata([(x_, y_, z) for x_, y_ in luar + dalam], [], [(i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i) for i in range(4)])
        m2.update(); m2.materials.append(putih)
        o2 = objek(nama + "_bingkai", m2, "Set"); o2.parent = ob
        tempel(nama + "_lambang", [(0, 0.011), (-0.008, 0), (0, -0.011), (0.008, 0)], putih)
    return ob


def _genangan(nama, cx, cy, rx, ry, seed=7):
    """Genangan air tipis di lantai ubin: Principled roughness 0,02, IOR 1,333, transmisi + coat (memantulkan neon)."""
    r_ = _rk.Random(seed)
    f1, f2, f3 = r_.uniform(0, 6.28), r_.uniform(0, 6.28), r_.uniform(0, 6.28)
    n = 64
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        k = 1 + 0.16 * math.sin(3 * a + f1) + 0.08 * math.sin(5 * a + f2) + 0.05 * math.sin(9 * a + f3)
        pts.append((cx + rx * k * math.cos(a), cy + ry * k * math.sin(a), 0.0012))
    me = bpy.data.meshes.new(nama)
    me.from_pydata(pts, [], [list(range(n))])
    me.update()
    m = bpy.data.materials.get("air_genangan")
    if m is None:
        m = bpy.data.materials.new("air_genangan")
        m.use_nodes = True
        bs = m.node_tree.nodes.get("Principled BSDF")
        for nm_, val in (("Base Color", hex_lin("#D3DADE")), ("Roughness", 0.02), ("IOR", 1.333), ("Transmission Weight", 0.92),
                         ("Coat Weight", 1.0), ("Coat Roughness", 0.02), ("Coat IOR", 1.333), ("Specular IOR Level", 0.6)):
            try:
                bs.inputs[nm_].default_value = val
            except Exception:
                pass
    me.materials.append(m)
    ob = objek(nama, me, "Set")
    for p in me.polygons:
        p.use_smooth = True
    return ob


KM = {"x": 10.0, "y": -8.0, "lx": 3.4, "ly": 2.8, "tg": 2.7}   # kamar mandi asrama (ruang terpisah, jauh dari kamar)


def _kamar_mandi(o, tempat):
    """Kamar mandi asrama tua (sisipan kilas balik): ubin hijau pucat setengah dinding, dua bilik kloset, wastafel ganda +
    cermin, satu neon berkedip, pojok gelap di belakang bilik. Ruang tertutup di (KM x, y), tidak terlihat dari kamar/lorong.
    Tempat: km_pojok (tempat sosok berdiri), km_pintu (dalam pintu), km_wastafel."""
    cx, cy, lx, ly, tg = KM["x"], KM["y"], KM["lx"], KM["ly"], KM["tg"]
    x0, x1, y0, y1 = cx - lx / 2, cx + lx / 2, cy - ly / 2, cy + ly / 2
    lantai = bahan("beton", "#8E968E", ubin=0.2, basah=0.25)
    ubin_d = bahan("beton", "#BFC9BD", ubin=0.15, basah=0.05)
    plester = bahan("plester", "#A9A894")
    cat_gelap = bahan("cat", "#4F5B52", kasar=0.45)
    porselen = bahan("cat", "#E4E2D8", kasar=0.18)
    cermin = bahan("logam", "#C9CFD2", kasar=0.04)
    kotak("km_lantai", (lx, ly, 0.1), (cx, cy, -0.05), lantai)
    kotak("km_plafon", (lx, ly, 0.1), (cx, cy, tg + 0.05), bahan("plester", "#B3B0A2"))
    hu = 1.5   # tinggi ubin dinding
    for nm, uk, lc in (("b", (lx + 0.4, 0.2, tg), (cx, y0 - 0.1, tg / 2)), ("d", (lx + 0.4, 0.2, tg), (cx, y1 + 0.1, tg / 2)),
                       ("ki", (0.2, ly, tg), (x0 - 0.1, cy, tg / 2)), ("ka", (0.2, ly, tg), (x1 + 0.1, cy, tg / 2))):
        kotak("km_dinding_" + nm, uk, lc, plester)
    for nm, uk, lc in (("b", (lx, 0.02, hu), (cx, y0 + 0.01, hu / 2)), ("d", (lx, 0.02, hu), (cx, y1 - 0.01, hu / 2)),
                       ("ki", (0.02, ly, hu), (x0 + 0.01, cy, hu / 2)), ("ka", (0.02, ly, hu), (x1 - 0.01, cy, hu / 2))):
        kotak("km_ubin_" + nm, uk, lc, ubin_d, 0.0)
        kotak("km_lis_" + nm, (uk[0] + (0.01 if uk[0] > 0.1 else 0.01), uk[1] + 0.01, 0.04), (lc[0], lc[1], hu), cat_gelap, 0.004)
    # pintu masuk (tertutup) di dinding depan (y1), sisi kanan
    buat_benda("pintu", "km_pintu", (x1 - 0.75, y1 - 0.03, 0), 180, o={"warna": "#5A4632"})
    # dua bilik kloset di sisi kiri (x0), pojok paling gelap di belakang bilik kedua
    for i in range(2):
        by = y0 + 0.55 + i * 0.95
        kotak(f"km_sekat{i}", (0.95, 0.04, 1.9), (x0 + 0.48, by + 0.45, 1.05), cat_gelap, 0.01)
        kotak(f"km_bilik_pintu{i}", (0.04, 0.62, 1.75), (x0 + 0.95, by + 0.05, 1.0), cat_gelap, 0.01)
        silinder(f"km_kloset{i}", 0.19, 0.4, (x0 + 0.3, by, 0.2), porselen, 20, 0.04)
    # wastafel ganda + cermin di dinding kanan (x1)
    kotak("km_meja_wastafel", (0.5, 1.5, 0.08), (x1 - 0.26, cy + 0.15, 0.84), porselen, 0.02)
    for j, dy in enumerate((-0.35, 0.55)):
        silinder(f"km_bak{j}", 0.17, 0.05, (x1 - 0.27, cy + dy, 0.885), bahan("gelap", "#2C2F2E", kasar=0.2), 20, 0.01)
        silinder(f"km_keran{j}", 0.015, 0.16, (x1 - 0.06, cy + dy, 0.95), bahan("logam", "#B8BCBC", kasar=0.2), 10, 0.003)
    kotak("km_cermin_bingkai", (0.03, 1.4, 0.8), (x1 - 0.02, cy + 0.15, 1.55), cat_gelap, 0.005)
    kotak("km_cermin", (0.012, 1.32, 0.72), (x1 - 0.04, cy + 0.15, 1.55), cermin, 0.0)
    kotak("km_pipa", (0.05, 0.05, tg), (x0 + 0.06, y0 + 0.06, tg / 2), bahan("logam", "#6E6A60", kasar=0.6), 0.01)
    kotak("km_noda", (1.0, 0.01, 0.8), (x0 + 0.7, y0 + 0.025, 2.2), bahan("plester", "#6F6C5B"), 0.0)
    _genangan("km_genangan", x1 - 0.9, cy - 0.5, 0.35, 0.28, seed=21)
    # satu neon di tengah plafon (dikedipkan hidup.py: nama lampu_km), bohlam kecil di atas pintu
    kotak("km_armatur", (0.22, 1.25, 0.07), (cx + 0.3, cy, tg - 0.035), bahan("cat", "#CFCBC0"), 0.01)
    buat_benda("tabung_neon", "neon_km", (cx + 0.3, cy, tg - 0.08), 90, o={"panjang": 1.2, "warna": "#E6F2EC", "kuat": 9})
    lampu("lampu_km", "AREA", (cx + 0.3, cy, tg - 0.1), float(o.get("lampu_km", 110)), "5000K", (0.25, 1.2), peran="praktis")
    lampu("isi_km", "AREA", (cx, cy, tg - 0.2), 12, "6500K", (lx * 0.8, ly * 0.8), peran="isi")
    tempat.update({"km_pojok": (x1 - 0.5, y0 + 0.5, 0), "km_pojok_bilik": (x0 + 0.32, y0 + 0.32, 0), "km_pintu": (x1 - 0.75, y1 - 0.6, 0), "km_wastafel": (x1 - 0.75, cy + 0.15, 0),
                   "km_tengah": (cx, cy, 0)})


def set_kamar_asrama(o):
    """Kamar asrama bernomor + lorong lurus buntu di balik jendela & pintunya.
    Opsi set: nomor_kamar (6), panjang_lorong (30 m), pintu_buka (detik timeline, daun pintu terbuka ke kamar),
    lampu_lorong (pengali terang neon lorong, 1.0), lampu_ujung (W bohlam darurat di dinding buntu, 22), warna_dinding."""
    L = dict(KK)
    L["lor_y1"] = L["lor_y0"] + float(o.get("panjang_lorong", 30.0))
    lx, ly, tg = L["lx"], L["ly"], L["tg"]
    fps = int(bpy.context.scene.render.fps or 24)
    nomor = int(o.get("nomor_kamar", 6))
    r = _rk.Random(6)
    # bahan (tekstur prosedural mesin: lantai papan, plester kusam, beton ubin)
    m_lantai = bahan("papan", "#5E4630")
    m_dinding = bahan("plester", o.get("warna_dinding", "#8E9580"))
    m_plafon = bahan("plester", "#B8B4A6")
    m_lis = bahan("cat", "#3E463B", kasar=0.5)
    m_dinding_lor = bahan("plester", "#A8A08A")
    m_bawah_lor = bahan("cat", "#4A5546", kasar=0.55)
    m_lantai_lor = bahan("beton", "#7E786C", ubin=0.6, basah=0.08)
    # ── kamar: lantai, plafon, dinding depan & samping (dinding belakang dibuat terpisah: ada pintu + jendela)
    kotak("kamar_lantai", (lx, ly, 0.1), (0, 0, -0.05), m_lantai)
    kotak("kamar_plafon", (lx, ly, 0.1), (0, 0, tg + 0.05), m_plafon)
    kotak("kamar_dinding_d", (lx + 0.4, 0.2, tg), (0, -ly / 2 - 0.1, tg / 2), m_dinding)
    kotak("kamar_dinding_ki", (0.2, ly, tg), (lx / 2 + 0.1, 0, tg / 2), m_dinding)
    kotak("kamar_dinding_ka", (0.2, ly, tg), (-lx / 2 - 0.1, 0, tg / 2), m_dinding)
    # plint kamar
    for nm, uk, lc in (("d", (lx, 0.03, 0.12), (0, -ly / 2 + 0.015, 0.06)), ("ki", (0.03, ly, 0.12), (lx / 2 - 0.015, 0, 0.06)),
                       ("ka", (0.03, ly, 0.12), (-lx / 2 + 0.015, 0, 0.06))):
        kotak("kamar_plint_" + nm, uk, lc, m_lis, 0.005)
    # ── dinding belakang kamar = dinding lorong sisi dekat (y 2.8..3.0), dengan lubang pintu & jendela
    yb, tb = ly / 2 + 0.1, 0.2
    px, jx, jw = L["pintu_x"], L["jendela_x"], L["jendela_w"]
    jz0, jz1 = L["jendela_z"]
    x0, x1 = -lx / 2 - 0.2, lx / 2 + 0.2
    potong = sorted([(jx - jw / 2, jx + jw / 2, "j"), (px - 0.55, px + 0.55, "p")])
    xs = x0
    for a, b, jenis in potong:
        kotak(f"dinding_b_{xs:.1f}", (a - xs, tb, tg), ((xs + a) / 2, yb, tg / 2), m_dinding)
        if jenis == "j":
            kotak(f"dinding_b_bawah_j", (b - a, tb, jz0), ((a + b) / 2, yb, jz0 / 2), m_dinding)
            kotak(f"dinding_b_atas_j", (b - a, tb, tg - jz1), ((a + b) / 2, yb, (jz1 + tg) / 2), m_dinding)
        else:
            kotak(f"dinding_b_atas_p", (b - a, tb, tg - 2.25), ((a + b) / 2, yb, (2.25 + tg) / 2), m_dinding)
        xs = b
    kotak(f"dinding_b_{xs:.1f}", (x1 - xs, tb, tg), ((xs + x1) / 2, yb, tg / 2), m_dinding)
    # kusen + kaca jendela (kaca tipis bening: lorong terlihat dari kamar)
    kusen = bahan("cat", "#3A2E24", kasar=0.4)
    for nm, uk, lc in (("a", (jw + 0.1, 0.26, 0.07), (jx, yb, jz1)), ("b", (jw + 0.14, 0.32, 0.06), (jx, yb, jz0)),
                       ("c", (0.07, 0.26, jz1 - jz0), (jx - jw / 2, yb, (jz0 + jz1) / 2)), ("d", (0.07, 0.26, jz1 - jz0), (jx + jw / 2, yb, (jz0 + jz1) / 2)),
                       ("t", (0.05, 0.08, jz1 - jz0), (jx, yb, (jz0 + jz1) / 2))):
        kotak("jendela_kusen_" + nm, uk, lc, kusen, 0.006)
    bidang("jendela_kaca", jw, jz1 - jz0, (jx, yb, (jz0 + jz1) / 2), bahan("kaca_tipis", "#C9D3D6", pantul=0.12), "Set", None, rot=(90, 0, 0))
    # tirai setengah di sisi kiri jendela
    kotak("tirai", (0.42, 0.06, 1.5), (jx - jw / 2 + 0.1, yb - 0.18, (jz0 + jz1) / 2 + 0.2), bahan("kain", "#6B5B45"), 0.03, 3)
    # pintu kamar 6 (berengsel; dibuka pada set.pintu_buka detik)
    _pintu_engsel("pintu_kamar", px, yb, o.get("pintu_buka"), fps, -1, nomor=nomor, sudut=float(o.get("sudut_pintu", 100)), tuas_t=o.get("tuas"))
    # ── perabot kamar
    kayu = bahan("kayu", "#6E5034")
    kayu_gelap = bahan("kayu", "#4A3424")
    _ranjang_kayu("ranjang_a", (-lx / 2 + 0.62, 0.15, 0), 0, kayu, bahan("kain", "#C9C3B4"), bahan("kain", "#5D6B7A"), bahan("kain", "#E2DED2"), seed=2)
    _ranjang_kayu("ranjang_b", (lx / 2 - 0.62, 0.15, 0), 180, kayu, bahan("kain", "#C4BEB0"), bahan("kain", "#7A4E44"), bahan("kain", "#DEDACE"), seed=3)
    _lemari("lemari", (-lx / 2 + 0.45, -ly / 2 + 0.75, 0), 90, kayu, kayu_gelap)   # pintu lemari menghadap ke kamar (+X)
    buat_benda("meja", "meja", (0.15, -0.9, 0), 0, o={"panjang": 1.15, "lebar": 0.78, "warna": "#5C4330"})
    tempat = {}
    for nm, (x, y, rot) in {"kursi_dimas": (-0.62, -0.9, 90), "kursi_farel": (0.95, -0.9, -90)}.items():
        buat_benda("kursi", nm, (x, y, 0), rot, o={"warna": "#4E3826"})
        tempat[nm] = (x, y, 0)
    # bangku bulat tanpa sandaran di depan jendela (rambut panjang Siska bebas jatuh ke punggung)
    bx_, by_ = -0.7, 2.36   # 0,44 m dari dinding: ujung rambut panjang tidak menembus ambang jendela
    silinder("bangku_siska_dudukan", 0.2, 0.05, (bx_, by_, 0.425), kayu, 24, 0.01)
    for i in range(4):
        a_ = math.radians(45 + 90 * i)
        kotak(f"bangku_siska_kaki{i}", (0.04, 0.04, 0.42), (bx_ + 0.13 * math.cos(a_), by_ + 0.13 * math.sin(a_), 0.2), kayu_gelap, 0.005,
              rot=(8 * math.sin(a_), -8 * math.cos(a_), 0))
    tempat["kursi_siska"] = (bx_, by_, 0)
    rk_ = _rk.Random(9)
    for i in range(9):   # kartu berserakan: muka & punggung campur, bertumpuk tipis
        muka = rk_.random() < 0.6
        _kartu(f"kartu_meja_{i}", (0.15 + rk_.uniform(-0.25, 0.25), -0.9 + rk_.uniform(-0.2, 0.2), 0.7702 + i * 0.0013), rk_.uniform(0, 180),
               muka, 1, rk_.choice(("#B01E26", "#141416")), seed=i)
    _kartu("dek", (0.45, -0.75, 0.7702), 20, False, 22, seed=31)
    _kartu("dek2", (-0.2, -1.05, 0.7702), -35, False, 14, seed=32)
    # meja belajar + lampu meja hangat di dinding depan
    buat_benda("meja", "meja_belajar", (1.6, -ly / 2 + 0.42, 0), 0, o={"panjang": 1.3, "lebar": 0.6, "warna": "#6B4E36"})
    silinder("lampu_meja_kaki", 0.07, 0.02, (2.0, -ly / 2 + 0.35, 0.78), bahan("logam", "#22252A", kasar=0.4), 16)
    silinder("lampu_meja_tiang", 0.012, 0.36, (2.0, -ly / 2 + 0.35, 0.96), bahan("logam", "#22252A", kasar=0.4), 8)
    silinder("lampu_meja_kap", 0.11, 0.13, (2.0, -ly / 2 + 0.42, 1.12), bahan("cat", "#2E4A3A"), 20, r2=0.04, tutup=False, rot=(30, 0, 0))
    bola("lampu_meja_bohlam", 0.035, (2.0, -ly / 2 + 0.45, 1.08), bahan("emisi", "#FFD9A0", kuat=40), 10)
    lampu("lampu_meja", "POINT", (2.0, -ly / 2 + 0.48, 1.05), 45, "2700K", 0.05, peran="praktis")
    for i in range(4):  # buku di meja belajar
        kotak(f"buku{i}", (0.04 + 0.01 * i, 0.22, 0.28 - 0.02 * i), (1.1 + i * 0.06, -ly / 2 + 0.3, 0.92), bahan("kertas", ["#7A2E2A", "#2E4A6A", "#C9B27A", "#3A5A3A"][i]), 0.004)
    # poster & papan di dinding
    for i, (x, z, w, h, c, a) in enumerate(((-1.4, 1.9, 0.6, 0.85, "#2A3A5A", "#D8B46A"), (0.2, 2.0, 0.7, 0.5, "#5A2A2A", "#E0C890"),
                                              (1.3, 1.85, 0.45, 0.62, "#1E1E22", "#C8C8C8"))):
        buat_benda("lukisan", f"poster{i}", (x, -ly / 2 + 0.03, z), 0, o={"lebar": w, "tinggi": h, "warna": c, "aksen": a})
    buat_benda("jam_dinding", "jam", (lx / 2 - 0.03, 1.6, 2.35), -90)
    # tas & sepatu di lantai, handuk di tiang ranjang
    kotak("tas1", (0.36, 0.2, 0.42), (2.0, -1.9, 0.21), bahan("kain", "#2B3A4E"), 0.06, 3, rot=(0, 0, 25))
    kotak("tas2", (0.34, 0.2, 0.4), (-1.7, -2.2, 0.2), bahan("kain", "#5A2E2E"), 0.06, 3, rot=(0, 0, -15))
    for i in range(3):
        kotak(f"sepatu_lantai{i}", (0.12, 0.3, 0.1), (-2.4 + i * 0.28, -1.0 + (i % 2) * 0.1, 0.05), bahan("kain", "#1C1C1E"), 0.03, 3, rot=(0, 0, r.uniform(-30, 30)))
    kotak("handuk", (0.05, 0.4, 0.7), (lx / 2 - 1.15, -0.95, 1.4), bahan("kain", "#B8C4C8"), 0.02, 3)
    kotak("karpet", (2.2, 1.6, 0.015), (0.15, -0.9, 0.008), bahan("kain", "#5A3A32"), 0.004)
    # lampu plafon kamar: tabung neon + cahaya putih kekuningan
    kotak("armatur_kamar", (1.3, 0.22, 0.07), (0.0, -0.2, tg - 0.035), bahan("cat", "#D8D6CE"), 0.01)
    buat_benda("tabung_neon", "neon_kamar", (0.0, -0.2, tg - 0.08), 0, o={"panjang": 1.2, "warna": "#F4F1E4", "kuat": 18})
    lampu("lampu_kamar", "AREA", (0.0, -0.2, tg - 0.1), 210, "4300K", (1.2, 0.25), peran="praktis")
    lampu("isi_kamar", "AREA", (0, -1.5, tg - 0.2), 25, "4000K", (3, 2), peran="isi")
    # ── lorong: lurus ke belakang (+Y) dari pintu & jendela kamar 6, buntu di ujung
    yl0, yl1 = L["lor_y0"], L["lor_y1"]
    cx0, cx1 = L["lor_x0"], L["lor_x1"]
    cxm, lw, ln = (cx0 + cx1) / 2, cx1 - cx0, yl1 - yl0
    ylm = (yl0 + yl1) / 2
    kotak("lorong_lantai", (lw, ln, 0.1), (cxm, ylm, -0.05), m_lantai_lor)
    kotak("lorong_plafon", (lw, ln, 0.1), (cxm, ylm, tg + 0.05), m_plafon)
    for nm, xx in (("ki", cx0 - 0.1), ("ka", cx1 + 0.1)):
        kotak("lorong_dinding_" + nm, (0.2, ln, tg), (xx, ylm, tg / 2), m_dinding_lor)
    kotak("lorong_ujung", (lw + 0.4, 0.2, tg), (cxm, yl1 + 0.1, tg / 2), m_dinding_lor)
    for nm, xx in (("ki", cx0 + 0.01), ("ka", cx1 - 0.01)):
        kotak("lorong_wainscot_" + nm, (0.02, ln, 1.1), (xx, ylm, 0.55), m_bawah_lor, 0.0)
        kotak("lorong_lis_" + nm, (0.03, ln, 0.05), (xx, ylm, 1.12), bahan("cat", "#2E352C", kasar=0.4), 0.004)
    kotak("lorong_wainscot_ujung", (lw, 0.02, 1.1), (cxm, yl1 - 0.01, 0.55), m_bawah_lor, 0.0)
    if o.get("genangan", True):   # genangan air tetap di kanan tengah lorong (terlihat dari jendela & saat berlari)
        gy = float(o.get("genangan_y", ylm))
        _genangan("genangan_lorong", cx1 - 0.55, gy, 0.42, 0.78, seed=11)
        _genangan("genangan_lorong_kecil", cx1 - 0.42, gy - 1.25, 0.16, 0.22, seed=12)
    # bercak lembap di dinding ujung (lorong tua)
    kotak("noda_ujung", (1.4, 0.01, 0.9), (cxm + 0.3, yl1 - 0.025, 2.1), bahan("plester", "#6E6A5A"), 0.0)
    # pintu kamar lain (tertutup) di dua sisi tiap 5,5 m; 9 m terakhir tanpa pintu (lorong buntu terasa kosong)
    pintu_lain, yp_, k_ = [], yl0 + 4.0, 1
    while yp_ <= yl1 - 9.0:
        pintu_lain += [(yp_, "ki", max(1, nomor - k_)), (yp_, "ka", nomor + k_)]
        yp_ += 5.5; k_ += 1
    for yp, sisi, n in pintu_lain:
        xp, rz, dx = (cx0 + 0.03, 90, 0.08) if sisi == "ki" else (cx1 - 0.03, -90, -0.08)
        buat_benda("pintu", f"pintu_lain{n}", (xp, yp, 0), rz, o={"warna": "#4E3826"})
        kotak(f"plat_lain{n}", (0.01, 0.26, 0.18), (xp + dx, yp, 2.47), bahan("logam", "#B9A15E", kasar=0.3), 0.01)
        teks(f"nomor_lain{n}", str(n), 0.13, (xp + dx * 1.12, yp, 2.47), bahan("gelap", "#151210", kasar=0.4), (90, 0, rz), "Set", 0.006)
    # neon plafon: terang di dekat kamar, makin jarang & redup; ujung buntu nyaris gelap
    ys_ = [yl0 + 2.0 + 5.0 * i for i in range(int((yl1 - yl0 - 10.0) // 5.0) + 1)] + [yl1 - 3.5]
    kali = float(o.get("lampu_lorong", 1.0))
    for i, yl in enumerate(ys_):
        f_ = min(1.0, max(0.0, (yl - ys_[0]) / max(1.0, ys_[-1] - ys_[0])))
        kuat = (280 - 235 * f_ ** 1.6) * kali
        kotak(f"armatur_lor{i}", (0.22, 1.3, 0.07), (cxm, yl, tg - 0.035), bahan("cat", "#CFCBC0"), 0.01)
        buat_benda("tabung_neon", f"neon_lor{i}", (cxm, yl, tg - 0.08), 90, o={"panjang": 1.2, "warna": "#EAF2EE", "kuat": max(0.6, 14 * kuat / 120)})
        lampu(f"lampu_lor{i}", "AREA", (cxm, yl, tg - 0.1), kuat, "5200K", (0.25, 1.2), peran="praktis")
    lampu("isi_lorong", "AREA", (cxm, ylm, tg - 0.15), 25, "6500K", (2, ln * 0.8), peran="isi")
    # bohlam darurat redup di dinding ujung (wajah masih terbaca di lorong buntu)
    kotak("lampu_darurat", (0.3, 0.08, 0.12), (cxm, yl1 - 0.06, 2.55), bahan("cat", "#D8D4C8"), 0.01)
    kotak("lampu_darurat_kaca", (0.24, 0.02, 0.06), (cxm, yl1 - 0.11, 2.53), bahan("emisi", "#D9E8F0", kuat=6), 0.005)
    lampu("lampu_ujung", "AREA", (cxm, yl1 - 0.25, 2.5), float(o.get("lampu_ujung", 22)), "7000K", (0.3, 0.1), rot=(-60, 0, 0), peran="praktis")
    tempat.update({
        "tengah": (0.2, 0.3, 0), "meja": (0.15, -0.9, 0.77), "jendela": (jx + 0.5, ly / 2 - 0.45, 0), "pintu": (px, ly / 2 - 0.5, 0),
        "kasur_raka": (lx / 2 - 1.2, 0.1, 0.035), "kasur_atas": (-lx / 2 + 1.0, 0.3, 1.315),
        "luar_pintu": (px, yl0 + 0.9, 0), "ujung_lorong": (cxm, yl1 - 3.0, 0), "buntu": (cxm, yl1 - 1.2, 0),
        "lorong_tengah": (cxm, ylm, 0),
        # nama umum (sama dengan tempat tokoh Kamar Keenam di kiri)
        "kursi_meja_kiri": tempat["kursi_dimas"], "kursi_meja_kanan": tempat["kursi_farel"], "bangku_jendela": tempat["kursi_siska"],
        "kasur_bawah_kanan": (lx / 2 - 1.2, 0.1, 0.035), "kasur_atas_kiri": (-lx / 2 + 1.0, 0.3, 1.315),
        "kasur_bawah_kiri": (-lx / 2 + 1.2, 0.1, 0.035), "kasur_atas_kanan": (lx / 2 - 1.0, 0.3, 1.315),
    })
    if o.get("kamar_mandi"):
        _kamar_mandi(o, tempat)
    _set_properti_p3(o, tempat, px, yb, kayu, kayu_gelap)
    return {"tempat": tempat, "batas": (-lx / 2 + 0.3, lx / 2 - 0.3, -ly / 2 + 0.3, yl1 - 0.3, 0.2, tg - 0.2),
            "batas_kabut": (-lx / 2, lx / 2, -ly / 2, yl1, 0, tg),
            "establishing": {"posisi": (2.6, -2.5, 2.4), "target": (-0.6, 0.6, 0.9), "lensa": 16},
            "lantai": "kayu", "suasana": "NIGHT", "dalam": True, "fokus_debu": (0, 0, 1.6), "ukuran_debu": (5, 5, 2.6),
            "jarak_pandang": 80}


# ════════════════════ properti Part 3 (Des 2026): lemari kedua, grendel, speaker lorong, kertas & foto ════════════════════
def _set_properti_p3(o, tempat, px, yb, kayu, kayu_gelap):
    """Opsi set: "lemari_b": true -> lemari kedua di sudut belakang kanan (dinding +X, sebelah pintu), pintunya menghadap -X;
    digeser oleh set.lemari_geser (hidup.py). "grendel": true -> grendel geser di sisi kamar pintu (baut 'grendel_baut',
    digeser set.grendel). "speaker": true -> speaker corong tua di dinding kiri lorong dekat kamar (LED 'speaker_led',
    lampu 'speaker_cahaya'; menyala lewat set.speaker_nyala)."""
    lx, ly = KK["lx"], KK["ly"]
    if o.get("lemari_b"):
        cx_, cy_ = lx / 2 - 0.30, ly / 2 - 0.72
        _lemari("lemari_b", (cx_, cy_, 0), -90, kayu, kayu_gelap)
        tempat["lemari_b"] = (cx_ - 0.6, cy_, 0)
        tempat["lemari_b_kaki"] = (cx_, cy_ + 0.55, 0)
        # cahaya isi redup di celah lemari-dinding (foto di lantai tetap terbaca di shot dekat lantai)
        lampu("isi_sudut_lemari", "AREA", (cx_ - 0.55, cy_ + 0.5, 0.9), 6.0, "3400K", (0.4, 0.4), rot=(-35, 0, -70), peran="isi", bayangan=False)
    if o.get("grendel"):
        eng = bpy.data.objects.get("pintu_kamar_engsel")
        logam = bahan("logam", "#8C8A84", kasar=0.32)
        kotak("grendel_pelat", (0.16, 0.008, 0.055), (0.88, -0.03, 1.38), logam, 0.003, parent=eng)
        for dx in (-0.055, 0.055):
            kotak(f"grendel_klem{dx:+.2f}", (0.022, 0.02, 0.04), (0.88 + dx, -0.042, 1.38), logam, 0.003, parent=eng)
        baut = kosong("grendel_baut", (0.88, -0.048, 1.38), eng, "Set", 0.03)
        silinder("grendel_batang", 0.009, 0.17, (0, 0, 0), logam, 12, 0.002, "Set", baut, rot=(0, 90, 0))
        silinder("grendel_tuas", 0.006, 0.045, (-0.02, -0.02, 0.0), logam, 8, 0.001, "Set", baut, rot=(90, 0, 0))
        kotak("grendel_kait", (0.035, 0.03, 0.05), (px + 0.53, yb - 0.135, 1.38), logam, 0.004)
        tempat["grendel"] = (px + 0.43, yb - 0.15, 1.38)
    if o.get("speaker"):
        cat = bahan("logam", "#4F5249", kasar=0.55)
        sx_, sy_, sz_ = KK["lor_x0"] + 0.04, ly / 2 + 1.7, 2.85
        kotak("speaker_kotak", (0.08, 0.2, 0.2), (sx_, sy_, sz_), cat, 0.008)
        kotak("speaker_braket", (0.16, 0.03, 0.03), (sx_ + 0.08, sy_, sz_ - 0.02), bahan("logam", "#3A3936", kasar=0.5), 0.004)
        silinder("speaker_corong", 0.05, 0.42, (sx_ + 0.30, sy_, sz_ - 0.09), cat, 28, 0.0, "Set", None, rot=(0, 110, 0), r2=0.22, tutup=False)
        silinder("speaker_mulut", 0.215, 0.01, (sx_ + 0.495, sy_, sz_ - 0.16), bahan("gelap", "#121110"), 28, 0.0, "Set", None, rot=(0, 110, 0))
        silinder("speaker_kabel", 0.008, 1.2, (sx_ + 0.01, sy_ + 0.12, sz_ + 0.55), bahan("gelap", "#1A1A1A"), 8, 0.0, "Set", None)
        m_led = bpy.data.materials.new("speaker_led_bahan")
        B = NB(m_led)
        em = B.N.new("ShaderNodeEmission"); em.inputs["Color"].default_value = (1.0, 0.08, 0.04, 1); em.inputs["Strength"].default_value = 0.0
        B.ln(em.outputs[0], B.out.inputs["Surface"])
        bola("speaker_led", 0.012, (sx_ + 0.04, sy_ - 0.05, sz_ - 0.05), m_led, 8)
        lampu("speaker_cahaya", "POINT", (sx_ + 0.12, sy_, sz_ - 0.1), 0.0, "#FF3A20", 0.05, peran="praktis", bayangan=False)
        tempat["speaker"] = (sx_ + 0.3, sy_, sz_ - 0.1)


def _bahan_kertas_gambar(path, kasar=0.62):
    k = ("kertas_gambar", path)
    if k in BAHAN:
        return BAHAN[k]
    m = bpy.data.materials.new(os.path.basename(path))
    B = NB(m)
    img = bpy.data.images.load(path, check_existing=True)
    tx = B.N.new("ShaderNodeTexImage"); tx.image = img; tx.interpolation = "Linear"; tx.extension = "CLIP"
    uv = B.N.new("ShaderNodeTexCoord"); B.ln(uv.outputs["UV"], tx.inputs["Vector"])
    B.ln(tx.outputs["Color"], B.p.inputs["Base Color"])
    B.dasar(None, kasar, 0.0, 0.3)
    BAHAN[k] = m
    return m


def _benda_kertas(nama, ind, o, kol):
    """Benda "kertas" (+"foto"): lembar tipis bergambar. o: lebar, tinggi (m), gambar (PNG relatif ke aset/), "lipat": true =
    kertas terlipat kecil di tangan, "telungkup": true = foto tertelungkup (gambar = punggung foto)."""
    jenis = o.get("jenis", "kertas")
    w = float(o.get("lebar", 0.42 if jenis == "kertas" else 0.13))
    h = float(o.get("tinggi", 0.30 if jenis == "kertas" else 0.09))
    if o.get("lipat"):
        kotak(nama + "_lipat", (w / 4, h / 2, 0.006), (0, 0, 0.003), bahan("kertas", "#E3DAC0"), 0.0015, kol=kol, parent=ind)
        return
    g = o.get("gambar")
    if g:
        path = g if os.path.isabs(g) else os.path.join(ASET, g)
        m_atas = _bahan_kertas_gambar(path, 0.5 if jenis == "foto" else 0.65)
    else:
        m_atas = bahan("kertas", "#E3DAC0")
    m_bawah = bahan("kertas", "#3A3228" if jenis == "foto" else "#D8CFB4")
    bidang(nama + "_atas", w, h, (0, 0, 0.0012), m_atas, kol, ind)
    bidang(nama + "_bawah", w, h, (0, 0, 0.0006), m_bawah, kol, ind, rot=(180, 0, 0))


BENDA_TAMBAHAN["kertas"] = _benda_kertas
BENDA_TAMBAHAN["foto"] = _benda_kertas


SET["kamar_asrama"] = set_kamar_asrama
SET["kamar6"] = set_kamar_asrama   # nama lama dari proyek Kamar Keenam Part 1


