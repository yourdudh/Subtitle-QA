# desa.py: tambahan mesin (Des 2026), dimuat ke namespace bangun.py lewat exec, jadi semua pembantu
# (kotak, silinder, bahan, NB, Rakit, lampu, kosong, objek, hex_lin, _gelap, ...) langsung terpakai.
#
# Isi:
#   - bahan baru: rumput, tanah (ladang dibajak), kerikil, flanel (kotak-kotak), rib, rajut, rambut, daun, siding,
#     kaca_tipis (kaca tembus murah untuk kabin mobil)
#   - pakaian & rambut 3D berlapis untuk tokoh (`pakaian3d`): hoodie (tertutup/terbuka) + tudung terlipat + tali,
#     kaus, kemeja flanel (kerah, plaket berkancing, saku bertutup), sweter/kardigan, jeans (sabuk, gesper, tali ikat,
#     saku belakang, keliman), sneaker (sol, ujung karet, tali), sepatu bot; rambut `berantakan`, `panjang_lurus`,
#     `pendek_rapi`, `cepak`
#   - kendaraan `sedan` / `suv` (roda berputar mengikuti jarak, lampu depan sungguhan + berkas, lampu rem), kabin dalam
#     `kabin` untuk shot menyetir, `hp` (layar menyala menerangi wajah), `rambu` hijau, `tiang_lampu_halaman`
#   - set `jalan_desa` dan `rumah_desa` (suasana bawaan `desa_malam` = preset NIGHT di cahaya_horor.py)
#   - aksi `telepon`, `setir`, `lihat_hp`; efek `lumpur`

import random as _rnd

# ═══════════════════════════════════ bahan baru ═══════════════════════════════════


def _r_rumput(B, c, o, jenis):
    """Tanah berumput musim semi dilihat dari jauh: hijau kusam bercampur jerami & tanah (koordinat dunia)."""
    P = B.dunia()
    d1 = B.derau(0.06, 3, 0.6, vec=P)
    d2 = B.derau(1.3, 4, 0.6, vec=P)
    d3 = B.derau(13, 3, 0.7, vec=P)
    kering = hex_lin(o.get("kering", "#6B6141"))
    tanah = hex_lin(o.get("tanah", "#3A2E22"))
    w = B.campur(B.peta(d1.outputs["Fac"], 0.35, 0.65), c, kering)
    w = B.campur(B.m("MULTIPLY", B.peta(d2.outputs["Fac"], 0.55, 0.78), 0.65), w, tanah)
    w = B.campur(B.m("MULTIPLY", d3.outputs["Fac"], 0.35), w, _gelap(c, 0.5))
    B.dasar(w, 0.93, 0.0, 0.3)
    _set(B.p, "Sheen Weight", 0.25)
    tinggi = B.m("ADD", d3.outputs["Fac"], B.m("MULTIPLY", B.derau(55, 2, 0.6, vec=P).outputs["Fac"], 0.6))
    B.pasang_normal(B.bump2(tinggi, 0.45, 0.02))


def _r_tanah(B, c, o, jenis):
    """Ladang dibajak / baru ditanami (pertengahan Mei di Minnesota): alur sejajar, gumpalan, sisa batang jagung."""
    P = B.dunia()
    x, y, z = B.xyz(P)
    ar = math.radians(float(o.get("arah", 0.0)))
    v = B.m("ADD", B.m("MULTIPLY", x, -math.sin(ar)), B.m("MULTIPLY", y, math.cos(ar)))
    alur = B.m("SINE", B.m("MULTIPLY", v, 2 * math.pi / float(o.get("alur", 0.76))))
    alur01 = B.peta(alur, -1.0, 1.0)
    d1 = B.derau(0.05, 3, 0.6, vec=P)
    d3 = B.derau(18, 3, 0.7, vec=P)
    w = B.campur(B.peta(d1.outputs["Fac"], 0.3, 0.7), c, _gelap(c, 0.7))
    w = B.hsv(w, 0.5, 1.0, B.m("ADD", 0.72, B.m("MULTIPLY", alur01, 0.42)))
    jer = B.peta(B.voronoi(7.0, "F1", vec=P).outputs["Distance"], 0.03, 0.07, 1.0, 0.0)
    jer = B.m("MULTIPLY", jer, B.peta(B.derau(0.5, 2, 0.5, vec=P).outputs["Fac"], 0.42, 0.6))
    w = B.campur(B.m("MULTIPLY", jer, float(o.get("jerami", 0.55))), w, hex_lin("#857553"))
    tinggi = B.m("ADD", alur01, B.m("MULTIPLY", d3.outputs["Fac"], 0.7))
    B.dasar(w, 0.96, 0.0, 0.25)
    B.pasang_normal(B.bump2(tinggi, 0.65, 0.05))


def _r_kerikil(B, c, o, jenis):
    """Jalan kerikil pedesaan: batu kecil berbagai ukuran, dua jejak roda lebih padat & gelap, punggung kerikil lepas."""
    P = B.dunia()
    x, y, z = B.xyz(P)
    P2 = B.vek(x, y, 0.0)
    b1 = B.voronoi(34, "F1", vec=P2, dim="2D")
    b2 = B.voronoi(105, "F1", vec=P2, dim="2D")
    w1 = B.ramp(b1.outputs["Color"], [(0.0, _gelap(c, 0.55)), (0.5, _gelap(c, 1.0)), (1.0, _gelap(c, 1.45))]).outputs["Color"]
    w2 = B.ramp(b2.outputs["Color"], [(0.0, _gelap(c, 0.7)), (1.0, _gelap(c, 1.3))]).outputs["Color"]
    w = B.campur(0.5, w1, w2)
    d = B.derau(0.35, 3, 0.55, vec=P)
    w = B.campur(B.m("MULTIPLY", d.outputs["Fac"], 0.5), w, _gelap(c, 0.72))
    kas = 0.9
    melintang = x if o.get("sumbu", "y") == "y" else y
    pusat = float(o.get("pusat", 0.0))
    jejak = None
    for dx in (-0.85, 0.85):
        jj = B.pita(B.m("SUBTRACT", melintang, pusat), dx, 0.28, 0.18)
        jejak = jj if jejak is None else B.m("MAXIMUM", jejak, jj)
    if jejak is not None:
        w = B.campur(B.m("MULTIPLY", jejak, 0.45), w, _gelap(c, 0.62))
        kas = B.m("SUBTRACT", 0.9, B.m("MULTIPLY", jejak, 0.12))
    tinggi = B.m("ADD", B.m("SUBTRACT", 1.0, b1.outputs["Distance"]), B.m("MULTIPLY", B.m("SUBTRACT", 1.0, b2.outputs["Distance"]), 0.5))
    if jejak is not None:
        tinggi = B.m("MULTIPLY", tinggi, B.m("SUBTRACT", 1.0, B.m("MULTIPLY", jejak, 0.6)))
    B.dasar(w, kas, 0.0, 0.4)
    B.pasang_normal(B.bump2(tinggi, 0.55, 0.012))


def _r_flanel(B, c, o, jenis):
    """Kemeja flanel kotak-kotak: pita gelap mendatar & tegak bersilang (0/1/2 lapis), garis tipis terang, serat berbulu."""
    P = B.koord()
    x, y, z = B.xyz(P)
    per = float(o.get("kotak", 0.105))
    c2 = hex_lin(o.get("warna2", "#141414"))
    c3 = hex_lin(o.get("warna3", "#CDBD92"))
    h = B.m("ADD", x, y)
    fx = B.m("FRACT", B.m("DIVIDE", h, per))
    fz = B.m("FRACT", B.m("DIVIDE", z, per))
    k = B.m("ADD", B.m("LESS_THAN", fx, 0.5), B.m("LESS_THAN", fz, 0.5))
    w = B.ramp(B.m("MULTIPLY", k, 0.5), [(0.0, c), (0.5, _campur_warna(c, c2, 0.55)), (1.0, c2)]).outputs["Color"]
    garis = B.m("MAXIMUM", B.pita(fx, 0.75, 0.022, 0.006), B.pita(fz, 0.75, 0.022, 0.006))
    w = B.campur(B.m("MULTIPLY", garis, 0.65), w, c3)
    serat = B.derau(240, 2, 0.6)
    w = B.hsv(w, 0.5, 1.0, B.m("ADD", 0.86, B.m("MULTIPLY", serat.outputs["Fac"], 0.28)))
    B.dasar(w, 0.86, 0.0, 0.3)
    _set(B.p, "Sheen Weight", 0.6); _set(B.p, "Sheen Roughness", 0.5)
    anyam = B.m("MULTIPLY", B.gelombang(210, "X").outputs["Fac"], B.gelombang(210, "Z").outputs["Fac"])
    B.pasang_normal(B.bump2(B.m("ADD", anyam, serat.outputs["Fac"]), 0.12, 0.0008))


def _r_rib(B, c, o, jenis):
    """Rajut rib (manset, keliman, kerah): alur tegak rapat."""
    P = B.koord()
    x, y, z = B.xyz(P)
    rib = B.m("SINE", B.m("MULTIPLY", B.m("ADD", x, y), 2 * math.pi / 0.013))
    w = B.hsv(c, 0.5, 1.0, B.m("ADD", 0.9, B.m("MULTIPLY", rib, 0.08)))
    B.dasar(w, 0.9, 0.0, 0.3)
    _set(B.p, "Sheen Weight", 0.45)
    B.pasang_normal(B.bump2(rib, 0.35, 0.0025))


def _r_rajut(B, c, o, jenis):
    """Sweter/kardigan rajut: jalinan 'V' (chevron) kecil + bulu halus."""
    P = B.koord()
    x, y, z = B.xyz(P)
    h = B.m("ADD", x, y)
    kol = B.m("FRACT", B.m("DIVIDE", h, 0.018))
    v = B.m("ABSOLUTE", B.m("SUBTRACT", kol, 0.5))
    jal = B.m("SINE", B.m("MULTIPLY", B.m("ADD", z, B.m("MULTIPLY", v, 0.016)), 2 * math.pi / 0.014))
    bulu = B.derau(300, 2, 0.6)
    w = B.hsv(c, 0.5, 1.0, B.m("ADD", 0.86, B.m("ADD", B.m("MULTIPLY", jal, 0.06), B.m("MULTIPLY", bulu.outputs["Fac"], 0.12))))
    B.dasar(w, 0.95, 0.0, 0.25)
    _set(B.p, "Sheen Weight", 0.7); _set(B.p, "Sheen Roughness", 0.45)
    B.pasang_normal(B.bump2(B.m("ADD", jal, bulu.outputs["Fac"]), 0.3, 0.003))


def _r_rambut(B, c, o, jenis):
    """Rambut plastik avatar dengan helai halus bergelombang + kilau."""
    hx = B.gelombang(120, "X", 5.0, 2.0)
    hy = B.gelombang(120, "Y", 5.0, 2.0)
    hel = B.m("MAXIMUM", hx.outputs["Fac"], hy.outputs["Fac"])
    d = B.derau(5, 3, 0.6)
    w = B.campur(B.m("MULTIPLY", hel, 0.38), c, _gelap(c, 0.55))
    w = B.campur(B.m("MULTIPLY", d.outputs["Fac"], 0.3), w, _gelap(c, 1.35))
    B.dasar(w, 0.4, 0.0, 0.5)
    _set(B.p, "Coat Weight", 0.18); _set(B.p, "Coat Roughness", 0.28)
    _set(B.p, "Sheen Weight", 0.25)
    B.pasang_normal(B.bump2(hel, 0.28, 0.002))


def _r_daun(B, c, o, jenis):
    """Tajuk daun / semak: rumpun gelap-terang (derau + Voronoi), bump kasar."""
    d = B.derau(7, 4, 0.7)
    vv = B.voronoi(22, "F1")
    w = B.campur(B.peta(d.outputs["Fac"], 0.35, 0.7), c, _gelap(c, 0.42))
    w = B.campur(B.m("MULTIPLY", B.m("SUBTRACT", 1.0, vv.outputs["Distance"]), 0.35), w, _gelap(c, 1.45))
    w = B.variasi(w, 0.1, 0.5, obj=0.25)
    B.dasar(w, 0.85, 0.0, 0.3)
    B.pasang_normal(B.bump2(B.m("ADD", d.outputs["Fac"], vv.outputs["Distance"]), 0.9, 0.05))


def _r_siding(B, c, o, jenis):
    """Dinding papan lap mendatar rumah pertanian (dicat): bayangan di tiap sambungan papan, kusam & kotor di bawah."""
    P = B.dunia()
    x, y, z = B.xyz(P)
    lap = float(o.get("lap", 0.2))
    fr = B.m("FRACT", B.m("DIVIDE", z, lap))
    w = B.hsv(c, 0.5, 1.0, B.peta(fr, 0.0, 0.14, 0.62, 1.0))
    d = B.derau(1.2, 3, 0.6, vec=P)
    kotor = B.m("MULTIPLY", B.peta(z, 0.0, 0.9, 1.0, 0.0), B.peta(d.outputs["Fac"], 0.3, 0.7, 0.4, 1.0))
    w = B.campur(B.m("MULTIPLY", kotor, 0.55), w, hex_lin("#5A5048"))
    w = B.variasi(w, 0.06, 0.4)
    B.dasar(w, 0.6, 0.0, 0.45)
    B.pasang_normal(B.bump2(fr, 0.4, 0.008))


def _r_kaca_tipis(B, c, o, jenis):
    """Kaca tembus murah (Transparent + Glossy menurut sudut): isi kabin terlihat tanpa biaya refraksi."""
    nt = B.nt
    for nd in list(nt.nodes):
        if nd.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(nd)
    out = [nd for nd in nt.nodes if nd.type == "OUTPUT_MATERIAL"][0]
    tr = nt.nodes.new("ShaderNodeBsdfTransparent"); tr.inputs["Color"].default_value = c
    gl = nt.nodes.new("ShaderNodeBsdfGlossy"); _set(gl, "Roughness", 0.03)
    lw = nt.nodes.new("ShaderNodeLayerWeight"); _set(lw, "Blend", float(o.get("pantul", 0.18)))
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lw.outputs["Fresnel"], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1]); nt.links.new(gl.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs["Surface"])


RESEP_BARU.update({"rumput": _r_rumput, "tanah": _r_tanah, "kerikil": _r_kerikil, "flanel": _r_flanel, "rib": _r_rib,
                   "rajut": _r_rajut, "rambut": _r_rambut, "daun": _r_daun, "siding": _r_siding, "kaca_tipis": _r_kaca_tipis})


# ═══════════════════════════════════ pakaian & rambut 3D ═══════════════════════════════════
# Kerangka (R15 / R6 menekuk), tokoh menghadap -Y, sisi kanan tokoh = x negatif:
#   pinggul (z 0.70) -> badan bawah 0..0.22 · dada (pinggul +0.20) -> badan 0..0.50 · kepala (dada +0.50)
#   lengan_atas (dada + (0.35sx, 0, 0.43)) -> lengan_bawah (+(0.175sx, 0, -0.30)) -> tangan sampai -0.33
#   kaki_atas (pinggul + (0.175sx, 0, 0)) -> kaki_bawah (-0.37) -> telapak (-0.22), sol di z dunia 0
TEBAL = 0.018  # tebal lapisan kain luar (meter)


def _b(tk, nama, uk, pusat, mat, parent, bevel=0.012, seg=2, rot=None):
    return kotak(f"{tk.id}.{nama}", uk, pusat, mat, bevel, seg, kol="Tokoh", parent=parent, rot=rot)


def _busur(nama, r_dalam, r_luar, tinggi, pusat, mat, parent, a0, a1, seg=24, kol="Tokoh"):
    """Cincin/busur tebal di bidang XY (sudut derajat, 0 = +X berlawanan jarum jam): kerah, tudung terlipat, setir."""
    bm = bmesh.new()
    ring = []
    for i in range(seg + 1):
        a = math.radians(a0 + (a1 - a0) * i / seg)
        ca, sa = math.cos(a), math.sin(a)
        ring.append([bm.verts.new((r * ca, r * sa, zz)) for r, zz in ((r_dalam, -tinggi / 2), (r_luar, -tinggi / 2),
                                                                       (r_luar, tinggi / 2), (r_dalam, tinggi / 2))])
    for i in range(seg):
        a, b = ring[i], ring[i + 1]
        for k in range(4):
            f = bm.faces.new((a[k], b[k], b[(k + 1) % 4], a[(k + 1) % 4]))
            f.smooth = k in (1, 3)
    if abs(a1 - a0) < 359.9:
        bm.faces.new(ring[0][::-1]); bm.faces.new(ring[-1])
    else:
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return _jadi_objek(nama, bm, mat, pusat, kol, parent)


def _sembunyi(nama):
    ob = bpy.data.objects.get(nama)
    if ob is not None:
        ob.hide_render = True
        ob.hide_viewport = True


def pasang_pakaian3d(tk):
    pk = tk.spec.get("pakaian3d") or {}
    if pk.get("bawahan"):
        _p3_bawahan(tk, pk["bawahan"])
    if pk.get("atasan"):
        _p3_atasan(tk, pk["atasan"])
    if pk.get("sepatu"):
        _p3_sepatu(tk, pk["sepatu"])
    for lp in pk.get("lapisan", []):
        _p3_lapisan(tk, lp)


def _kain_atasan(a):
    j = a.get("jenis", "kaus")
    w = a.get("warna", "#3B4A6B")
    if j == "kemeja_flanel":
        return bahan("flanel", w, warna2=a.get("warna2", "#141414"), warna3=a.get("warna3", "#CDBD92"), kotak=a.get("kotak", 0.105))
    if j in ("sweter", "kardigan"):
        return bahan("rajut", w)
    if j in ("jaket", "jaket_sar", "seragam"):
        return bahan("baju", w, bagian="polos3d", uk=(0.74, 0.39, 0.5), gaya="jaket")
    return bahan("kain", w)


def _p3_atasan(tk, a):
    S = tk.sendi
    dd, pg = S["dada"], S["pinggul"]
    j = a.get("jenis", "kaus")
    w = a.get("warna", "#3B4A6B")
    kain = _kain_atasan(a)
    rib = bahan("rib", a.get("warna_rib", w))
    m = TEBAL
    terbuka = j in ("hoodie_terbuka", "kardigan", "jaket_terbuka")
    bertudung = j in ("hoodie", "hoodie_terbuka")
    kemeja = j == "kemeja_flanel"
    H = 0.515                                   # sampai garis bahu (koordinat dada)
    zb = float(a.get("keliman", 0.115 if kemeja else 0.10))   # keliman bawah (koordinat pinggul)
    lebar, dalam_ = 0.70 + 2 * m, 0.35 + 2 * m
    yf = -(0.175 + m)                           # muka depan lapisan
    if not terbuka:
        _b(tk, "atasan", (lebar, dalam_, H), (0, 0, H / 2), kain, dd, 0.016)
        _b(tk, "atasan_bawah", (lebar, dalam_, 0.215 - zb), (0, 0, (0.215 + zb) / 2), kain, pg, 0.014)
    else:
        celah = float(a.get("celah", 0.085))   # setengah lebar celah depan (kaus dalam terlihat)
        for sx in (-1, 1):
            lb_ = 0.35 + m - celah
            _b(tk, f"atasan_{sx}", (lb_, dalam_, H), (sx * (celah + lb_ / 2), 0, H / 2), kain, dd, 0.014)
            _b(tk, f"atasan_bawah_{sx}", (lb_, dalam_, 0.215 - zb), (sx * (celah + lb_ / 2), 0, (0.215 + zb) / 2), kain, pg, 0.012)
            # pita ritsleting / tepi bukaan
            tepi = bahan("logam", "#5E5F63", kasar=0.35) if j != "kardigan" else rib
            _b(tk, f"ritsleting_{sx}", (0.014, 0.008, H - 0.01), (sx * (celah + 0.007), yf - 0.002, H / 2), tepi, dd, 0.003)
            _b(tk, f"ritsleting_b_{sx}", (0.014, 0.008, 0.21 - zb), (sx * (celah + 0.007), yf - 0.002, (0.21 + zb) / 2), tepi, pg, 0.003)
        _b(tk, "atasan_punggung", (2 * celah + 0.02, 0.175 + m, H), (0, (0.175 + m) / 2, H / 2), kain, dd, 0.01)
        _b(tk, "atasan_punggung_b", (2 * celah + 0.02, 0.175 + m, 0.215 - zb), (0, (0.175 + m) / 2, (0.215 + zb) / 2), kain, pg, 0.01)
        if a.get("dalam"):  # leher kaus dalam (rib) di celah
            _b(tk, "kaus_leher", (0.17, 0.012, 0.03), (0, -0.181, 0.486), bahan("rib", a["dalam"]), dd, 0.006)
    # keliman bawah (rib untuk hoodie/sweter, kain sendiri untuk kemeja)
    if not kemeja:
        if terbuka:
            for sx in (-1, 1):
                lb_ = 0.35 + m - float(a.get("celah", 0.085)) + 0.006
                _b(tk, f"keliman_atas_{sx}", (lb_, dalam_ + 0.012, 0.05), (sx * (float(a.get("celah", 0.085)) + lb_ / 2 - 0.003), 0, zb + 0.025), rib, pg, 0.012)
        else:
            _b(tk, "keliman_atas", (lebar + 0.012, dalam_ + 0.012, 0.05), (0, 0, zb + 0.025), rib, pg, 0.014)
    if bertudung:
        # tudung terlipat di tengkuk: busur tebal mengelilingi belakang leher + lipatan menempel di punggung atas
        _busur(f"{tk.id}.tudung_lipat", 0.234, 0.305, 0.12, (0, 0.0, H + 0.05), kain, dd, -22, 202, 28)
        _b(tk, "tudung_punggung", (0.50, 0.075, 0.27), (0, 0.175 + m + 0.03, 0.37), kain, dd, 0.035, 3)
        tali = bahan("kain", a.get("warna_tali", a.get("warna_rib", "#E6E4DE")))
        ujung = bahan("logam", "#9A9890", kasar=0.3)
        tx = float(a.get("celah", 0.085)) + 0.03 if terbuka else 0.075
        for sx in (-1, 1):
            silinder(f"{tk.id}.tali_hoodie_{sx}", 0.0085, 0.24, (sx * tx, yf - 0.012, H - 0.10), tali, 8, 0.0, "Tokoh", dd)
            silinder(f"{tk.id}.tali_ujung_{sx}", 0.011, 0.04, (sx * tx, yf - 0.012, H - 0.235), ujung, 8, 0.003, "Tokoh", dd)
        if terbuka:  # saku kanguru terbelah dua
            for sx in (-1, 1):
                _b(tk, f"saku_{sx}", (0.20, 0.014, 0.15), (sx * 0.222, yf - 0.006, 0.085), kain, dd, 0.012)
                _b(tk, f"saku_mulut_{sx}", (0.012, 0.016, 0.15), (sx * 0.125, yf - 0.008, 0.085), bahan("kain", _gelapkan_hex(w, 0.6)), dd, 0.003, rot=(0, -sx * 18, 0))
        else:
            _b(tk, "saku_kanguru", (0.44, 0.014, 0.16), (0, yf - 0.006, 0.09), kain, dd, 0.014)
    if kemeja:
        kerah = kain
        _busur(f"{tk.id}.kerah_belakang", 0.222, 0.248, 0.06, (0, 0, H + 0.02), kerah, dd, -40, 220, 24)
        for sx in (-1, 1):
            _b(tk, f"kerah_{sx}", (0.115, 0.012, 0.085), (sx * 0.072, yf - 0.012, H - 0.035), kerah, dd, 0.006, rot=(0, sx * 24, 0))
            _b(tk, f"saku_dada_{sx}", (0.13, 0.010, 0.13), (sx * 0.17, yf - 0.004, 0.31), kerah, dd, 0.006)
            _b(tk, f"tutup_saku_{sx}", (0.14, 0.016, 0.04), (sx * 0.17, yf - 0.009, 0.385), kerah, dd, 0.006)
        _b(tk, "plaket", (0.05, 0.011, H - 0.02), (0, yf - 0.004, (H - 0.02) / 2), kerah, dd, 0.004)
        kancing = bahan("plastik", a.get("warna_kancing", "#E8E2D0"), kasar=0.3)
        for i in range(6):
            silinder(f"{tk.id}.kancing{i}", 0.011, 0.007, (0, yf - 0.011, 0.05 + i * 0.082), kancing, 10, 0.002, "Tokoh", dd, rot=(90, 0, 0))
        for sx in (-1, 1):
            silinder(f"{tk.id}.kancing_saku{sx}", 0.009, 0.006, (sx * 0.17, yf - 0.018, 0.383), kancing, 10, 0.002, "Tokoh", dd, rot=(90, 0, 0))
    if j == "kardigan":
        kancing = bahan("plastik", a.get("warna_kancing", "#3A2A1E"), kasar=0.3)
        for i in range(4):
            silinder(f"{tk.id}.kancing_k{i}", 0.012, 0.007, (-(float(a.get("celah", 0.085)) + 0.03), yf - 0.004, 0.10 + i * 0.11), kancing, 10, 0.002, "Tokoh", dd, rot=(90, 0, 0))
    # lengan
    lengan = a.get("lengan", "panjang")
    if lengan in ("panjang", "gulung"):
        for sisi, sx in (("ka", -1), ("ki", 1)):
            la, lb = S[f"lengan_atas_{sisi}"], S[f"lengan_bawah_{sisi}"]
            _b(tk, f"lengan_baju_atas_{sisi}", (0.35 + 2 * 0.016, 0.35 + 2 * 0.016, 0.40), (0.175 * sx, 0, -0.105), kain, la, 0.016)
            if lengan == "panjang":
                _b(tk, f"lengan_baju_bawah_{sisi}", (0.38, 0.38, 0.205), (0, 0, -0.0825), kain, lb, 0.014)
                silinder(f"{tk.id}.siku_{sisi}", 0.186, 0.38, (0, 0, 0), kain, 24, 0.0, "Tokoh", lb, rot=(0, 90, 0))
                if kemeja:
                    _b(tk, f"manset_{sisi}", (0.375, 0.375, 0.055), (0, 0, -0.205), kain, lb, 0.01)
                else:
                    _b(tk, f"manset_{sisi}", (0.37, 0.37, 0.05), (0, 0, -0.203), rib, lb, 0.012)
            else:  # digulung sampai siku: lengan bawah kulit, gulungan tebal di siku
                silinder(f"{tk.id}.gulung_{sisi}", 0.195, 0.10, (0, 0, -0.01), kain, 24, 0.02, "Tokoh", lb)
                silinder(f"{tk.id}.siku_{sisi}", 0.183, 0.37, (0, 0, 0), bahan("plastik", tk.w("kulit", "#E8B98A")), 24, 0.0, "Tokoh", lb, rot=(0, 90, 0))
    elif lengan == "pendek":
        for sisi, sx in (("ka", -1), ("ki", 1)):
            la = S[f"lengan_atas_{sisi}"]
            _b(tk, f"lengan_baju_atas_{sisi}", (0.385, 0.385, 0.22), (0.175 * sx, 0, -0.01), kain, la, 0.016)


def _gelapkan_hex(h, f):
    c = hex_lin(h)
    return tuple(min(1.0, v * f) for v in c[:3]) + (1.0,)


def _p3_bawahan(tk, b):
    S = tk.sendi
    pg = S["pinggul"]
    j = b.get("jenis", "jeans")
    w = b.get("warna", "#2E4868")
    gaya = {"jeans": "jeans", "training": "training"}.get(j, "kain")
    m = 0.016
    L, D = 0.70 + 2 * m, 0.35 + 2 * m
    aks = b.get("aksen")
    pinggang = bahan("baju", w, bagian="pinggang", uk=(L, D, 0.125), gaya=gaya, aksen=aks)
    _b(tk, "celana_pinggul", (L, D, 0.125), (0, 0, 0.0625), pinggang, pg, 0.014)
    if b.get("sabuk", j in ("jeans", "kain")):
        _b(tk, "sabuk3d", (L + 0.01, D + 0.01, 0.042), (0, 0, 0.088), bahan("kulit", b.get("warna_sabuk", "#3A2617")), pg, 0.006)
        _b(tk, "gesper3d", (0.078, 0.014, 0.054), (0, -(0.175 + m) - 0.012, 0.088), bahan("logam", b.get("warna_gesper", "#B9B4A2"), kasar=0.25), pg, 0.006)
        for i, lx in enumerate((-0.29, -0.13, 0.13, 0.29)):
            _b(tk, f"tali_ikat{i}", (0.022, D + 0.018, 0.062), (lx, 0, 0.088), pinggang, pg, 0.004)
    polos = bahan("baju", w, bagian="lutut", uk=(0.38, 0.38, 0.38), gaya=gaya, aksen=aks)
    for sisi, sx in (("ka", -1), ("ki", 1)):
        ka, kb = S[f"kaki_atas_{sisi}"], S[f"kaki_bawah_{sisi}"]
        paha = bahan("baju", w, bagian="paha", uk=(0.35 + 2 * m, 0.35 + 2 * m, 0.405), gaya=gaya, aksen=aks, sisi=float(sx))
        betis = bahan("baju", w, bagian="betis", uk=(0.35 + 2 * m, 0.35 + 2 * m, 0.245), gaya=gaya, aksen=aks, sisi=float(sx))
        _b(tk, f"celana_paha_{sisi}", (0.35 + 2 * m, 0.35 + 2 * m, 0.405), (0, 0, -0.1825), paha, ka, 0.014)
        _b(tk, f"celana_betis_{sisi}", (0.35 + 2 * m - 0.004, 0.35 + 2 * m - 0.004, 0.245), (0, 0, -0.1025), betis, kb, 0.014)
        silinder(f"{tk.id}.lutut_{sisi}", 0.184, 0.378, (0, 0, 0), polos, 24, 0.0, "Tokoh", kb, rot=(0, 90, 0))
        _b(tk, f"keliman_celana_{sisi}", (0.35 + 2 * m + 0.012, 0.35 + 2 * m + 0.012, 0.046), (0, 0, -0.203), polos, kb, 0.012)
        if j == "jeans":
            _b(tk, f"saku_belakang_{sisi}", (0.135, 0.008, 0.13), (0, 0.175 + m + 0.004, -0.055), paha, ka, 0.004)


def _p3_sepatu(tk, s):
    S = tk.sendi
    j = s.get("jenis", "sneaker")
    for sisi, sx in (("ka", -1), ("ki", 1)):
        tp = S.get(f"telapak_{sisi}")
        if tp is None:
            continue
        _sembunyi(f"{tk.id}.sepatu_{sisi}")
        if j == "sneaker":
            sol = bahan("karet", s.get("sol", "#E9E7E0"))
            atas = bahan("kain", s.get("warna", "#1C1C1E"))
            tali = bahan("kain", s.get("tali", s.get("sol", "#E9E7E0")))
            _b(tk, f"sol_{sisi}", (0.37, 0.47, 0.046), (0, -0.035, -0.087), sol, tp, 0.016)
            _b(tk, f"sepatu_atas_{sisi}", (0.35, 0.44, 0.082), (0, -0.03, -0.03), atas, tp, 0.032, 3)
            _b(tk, f"ujung_sepatu_{sisi}", (0.33, 0.095, 0.05), (0, -0.205, -0.05), sol, tp, 0.022, 3)
            for i, yy in enumerate((-0.238, -0.212)):
                _b(tk, f"tali_sepatu_{sisi}{i}", (0.15, 0.013, 0.012), (0, yy, 0.009 - i * 0.004), tali, tp, 0.004)
            _b(tk, f"tumit_{sisi}", (0.31, 0.03, 0.065), (0, 0.19, -0.045), sol, tp, 0.012)
        else:  # bot kerja kulit
            kulit = bahan("kulit", s.get("warna", "#5A3A22"))
            sol = bahan("karet", s.get("sol", "#1C1612"))
            _b(tk, f"sol_{sisi}", (0.37, 0.46, 0.05), (0, -0.03, -0.085), sol, tp, 0.012)
            _b(tk, f"sepatu_atas_{sisi}", (0.355, 0.43, 0.13), (0, -0.025, -0.005), kulit, tp, 0.03, 3)
            tali = bahan("kain", "#2A1E14")
            for i, yy in enumerate((-0.225, -0.19)):
                _b(tk, f"tali_sepatu_{sisi}{i}", (0.16, 0.014, 0.012), (0, yy, 0.058 - i * 0.012), tali, tp, 0.004)


def _p3_lapisan(tk, lp):
    """Lapisan tambahan di atas atasan: rompi taktis polisi (kantong, lencana, radio), sabuk tugas (holster), rompi SAR."""
    S = tk.sendi
    dd, pg = S["dada"], S["pinggul"]
    j = lp.get("jenis") if isinstance(lp, dict) else lp
    lp = lp if isinstance(lp, dict) else {}
    m = TEBAL + 0.022
    yf = -(0.175 + m)
    if j in ("rompi_taktis", "rompi_sar"):
        w = lp.get("warna", "#1E2228" if j == "rompi_taktis" else "#E8661C")
        kain = bahan("baju", w, bagian="polos3d", uk=(0.75, 0.43, 0.42), gaya="jaket")
        _b(tk, "rompi3d", (0.70 + 2 * m, 0.35 + 2 * m, 0.42), (0, 0, 0.27), kain, dd, 0.03, 3)
        for sx in (-1, 1):
            _b(tk, f"rompi_bahu_{sx}", (0.13, 0.35 + 2 * m, 0.05), (sx * 0.2, 0, 0.49), kain, dd, 0.015)
        if j == "rompi_taktis":
            kantong = bahan("baju", _gelapkan_hex(w, 1.25), bagian="polos3d", uk=(0.1, 0.06, 0.14), gaya="jaket")
            for i, x in enumerate((-0.24, -0.08, 0.08, 0.24)):
                _b(tk, f"kantong{i}", (0.12, 0.05, 0.14), (x, yf - 0.024, 0.14), kantong, dd, 0.012)
                _b(tk, f"kantong_tutup{i}", (0.125, 0.055, 0.03), (x, yf - 0.026, 0.215), kantong, dd, 0.008)
            _b(tk, "lencana3d", (0.07, 0.012, 0.08), (-0.17, yf - 0.008, 0.40), bahan("logam", "#D2B04C", kasar=0.2), dd, 0.01)
            _b(tk, "radio", (0.06, 0.05, 0.12), (0.19, yf - 0.03, 0.40), bahan("plastik", "#121212", kasar=0.5), dd, 0.01)
            silinder(f"{tk.id}.antena", 0.008, 0.10, (0.21, yf - 0.03, 0.50), bahan("plastik", "#121212"), 8, 0.0, "Tokoh", dd)
            if lp.get("tulisan", "POLICE"):
                teks(f"{tk.id}.tulisan_rompi", lp.get("tulisan", "POLICE"), 0.085, (0, 0.175 + m + 0.004, 0.36),
                     bahan("emisi", "#E8E8E0", kuat=0.3), rot=(90, 0, 180), kol="Tokoh", tebal=0.004).parent = dd
        else:
            garis = bahan("emisi", "#DADAD0", kuat=0.6)
            for zz in (0.12, 0.30):
                _b(tk, f"pita_reflektif{zz}", (0.70 + 2 * m + 0.006, 0.35 + 2 * m + 0.006, 0.035), (0, 0, zz), garis, dd, 0.004)
    elif j == "sabuk_tugas":
        hitam = bahan("kulit", "#141414")
        _b(tk, "sabuk_tugas", (0.70 + 2 * m, 0.35 + 2 * m, 0.07), (0, 0, 0.10), hitam, pg, 0.01)
        _b(tk, "holster", (0.08, 0.12, 0.20), (-0.40, -0.02, 0.0), hitam, pg, 0.015)
        _b(tk, "senter_sabuk", (0.045, 0.045, 0.14), (0.39, -0.08, 0.04), bahan("logam", "#2A2A2E"), pg, 0.01)
        _b(tk, "borgol", (0.09, 0.04, 0.06), (0.22, 0.2, 0.08), bahan("logam", "#9A9EA4", kasar=0.2), pg, 0.01)
    elif j == "topi_sar":
        kp = S["kepala"]
        mt = bahan("kain", lp.get("warna", "#E8661C"))
        silinder(f"{tk.id}.topi_sar", 0.236, 0.15, (0, 0.01, 0.23 + 0.25), mt, 28, 0.06, "Tokoh", kp)
        _b(tk, "topi_sar_lidah", (0.30, 0.20, 0.025), (0, -0.27, 0.23 + 0.18), mt, kp, 0.01, rot=(-8, 0, 0))


def rambut3d(tk, kp, jenis, warna):
    """Rambut 3D berlapis (cangkang + jumputan acak). Dipanggil dari Tokoh._aksesori untuk gaya rambut baru."""
    tid, z = tk.id, 0.23
    wr = bahan("rambut", warna)
    r = _rnd.Random(tk.seed + 17)
    silinder(f"{tid}.rambut", 0.229, 0.13, (0, 0, z + 0.165), wr, 32, 0.06, kol="Tokoh", parent=kp)
    if jenis == "berantakan":
        tk._cangkang(f"{tid}.rambut_belakang", 0.223, 0.27, z + 0.085, wr, kp, sudut=175)
        for i in range(15):  # jumputan miring keluar di ubun-ubun
            ang = r.uniform(0, 2 * math.pi)
            rad = r.uniform(0.04, 0.19)
            x, y = rad * math.cos(ang), rad * math.sin(ang)
            if y < -0.12:  # depan diurus poni
                y = -0.12
            zz = z + 0.225 + (0.2 - rad) * 0.2 + r.uniform(-0.012, 0.02)
            uk = (r.uniform(0.075, 0.115), r.uniform(0.045, 0.075), r.uniform(0.10, 0.15))
            k = r.uniform(28, 48)
            rot = (-k * y / max(rad, 0.05) * 0.9, k * x / max(rad, 0.05) * 0.9, math.degrees(ang) + r.uniform(-25, 25))
            kotak(f"{tid}.jumput{i}", uk, (x, y, zz), wr, 0.02, 2, kol="Tokoh", parent=kp, rot=rot)
        for i, (x, rz) in enumerate(((-0.12, 12), (-0.035, -6), (0.05, 9), (0.13, -14))):  # poni jatuh ke dahi
            kotak(f"{tid}.poni3d{i}", (0.105, 0.06, 0.11), (x, -0.185, z + 0.165 + r.uniform(-0.01, 0.012)), wr, 0.022, 2,
                  kol="Tokoh", parent=kp, rot=(r.uniform(38, 55), rz * 0.4, rz))
    elif jenis in ("panjang_lurus", "panjang_ikal"):
        tk._cangkang(f"{tid}.rambut_belakang", 0.226, 0.50, z - 0.03, wr, kp, sudut=205)
        dd = tk.sendi["dada"]
        # helai panjang menjuntai di punggung (ikut badan, bukan kepala: tidak menembus bahu saat menoleh): prisma meruncing
        bm = bmesh.new()
        tg_, d_ = 0.44, 0.075
        vs = []
        for zz_, lb_ in ((0.0, 0.50), (tg_, 0.38)):
            for yy_ in (-d_ / 2, d_ / 2):
                for xx_ in (-lb_ / 2, lb_ / 2):
                    vs.append(bm.verts.new((xx_, yy_, zz_)))
        for f_ in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            bm.faces.new([vs[i] for i in f_])
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
        _bevel(bm, bm.edges[:], 0.03, 3)
        _jadi_objek(f"{tid}.rambut_punggung", bm, wr, (0, 0.235, 0.12), "Tokoh", dd)
        if jenis == "panjang_ikal":
            for i in range(5):
                kotak(f"{tid}.ikal{i}", (0.10, 0.08, 0.10), (-0.17 + i * 0.085, 0.25, 0.17 + (i % 2) * 0.03), wr, 0.04, 3, kol="Tokoh", parent=dd)
        for i, (x, rz) in enumerate(((-0.10, 20), (0.0, 6), (0.09, -8))):  # poni menyamping
            kotak(f"{tid}.poni3d{i}", (0.12, 0.055, 0.09), (x, -0.19, z + 0.17), wr, 0.022, 2, kol="Tokoh", parent=kp, rot=(48, 0, rz))
        for sx in (-1, 1):  # rambut samping membingkai wajah
            kotak(f"{tid}.rambut_samping{sx}", (0.06, 0.12, 0.30), (sx * 0.205, -0.04, z - 0.02), wr, 0.025, 2, kol="Tokoh", parent=kp)
    elif jenis == "pendek_rapi":
        tk._cangkang(f"{tid}.rambut_belakang", 0.223, 0.24, z + 0.10, wr, kp, sudut=170)
        kotak(f"{tid}.belahan", (0.035, 0.32, 0.03), (0.07, 0.0, z + 0.232), wr, 0.012, 2, kol="Tokoh", parent=kp)
        kotak(f"{tid}.jambul", (0.30, 0.06, 0.05), (-0.02, -0.15, z + 0.238), wr, 0.024, 2, kol="Tokoh", parent=kp, rot=(-25, 0, 4))
    elif jenis == "cepak":
        tk._cangkang(f"{tid}.rambut_belakang", 0.222, 0.20, z + 0.11, wr, kp, sudut=175)


RAMBUT3D = ("berantakan", "panjang_lurus", "panjang_ikal", "pendek_rapi", "cepak")


# ═══════════════════════════════════ kendaraan & properti ═══════════════════════════════════
DIM_KENDARAAN = {
    #        panjang lebar  tinggi_bodi z_bodi kabin_p kabin_t kabin_y atap_x atap_y roda_r roda_y lampu_z
    "sedan": (4.60, 1.84, 0.56, 0.64, 2.30, 0.50, 0.15, 0.86, 0.62, 0.33, 1.42, 0.78),
    "suv": (4.80, 1.94, 0.80, 0.84, 2.95, 0.66, 0.42, 0.90, 0.90, 0.40, 1.48, 1.02),
}


def kendaraan(nama, ind, o, kol):
    """Sedan/SUV generik (tanpa merek): bodi berbevel, kabin berkaca miring, roda berpelek & berjeruji yang bisa berputar
    (poros `<nama>_poros{sx}{sy}`), lampu depan sungguhan (SPOT + berkas palsu), lampu rem, plat polos.
    o: tipe, warna, kaca (gelap|tembus), lampu (true), berkas (true), kuat_lampu."""
    tipe = o.get("tipe", "sedan") if o.get("jenis") not in ("sedan", "suv") else o["jenis"]
    P, L, Hb, Zb, Kp, Kt, Ky, Ax, Ay, Rr, Ry, Lz = DIM_KENDARAAN.get(tipe, DIM_KENDARAAN["sedan"])
    cat = bahan("cat", o.get("warna", "#20242C"), kasar=0.18, mobil=True)
    kaca = bahan("kaca_tipis", "#1A2028") if o.get("kaca") == "tembus" else bahan("kaca_murah", "#0C1014", pendar=0.0)
    hitam = bahan("plastik", "#121314", kasar=0.6)
    krom = bahan("logam", "#9A9EA4", kasar=0.2)
    karet = bahan("karet", "#0E0E0E")
    kotak(nama + "_bawah", (L, P, Hb), (0, 0, Zb), cat, 0.13, 3, kol=kol, parent=ind)
    if tipe == "suv":  # kap mesin datar sedikit lebih tinggi + atap rak
        kotak(nama + "_kap", (L * 0.96, 1.25, 0.08), (0, -P / 2 + 0.72, Zb + Hb / 2 + 0.02), cat, 0.04, kol=kol, parent=ind)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector((L * 0.9, Kp, Kt)), verts=bm.verts)
    for v in bm.verts:
        if v.co.z > 0:
            v.co.x *= Ax
            v.co.y = v.co.y * Ay + (0.1 if tipe == "sedan" else 0.08)
    _bevel(bm, bm.edges[:], 0.05, 2)
    bm.normal_update()
    for f in bm.faces:
        f.material_index = 1 if f.normal.z > 0.8 else 0
    _jadi_objek(nama + "_kabin", bm, [kaca, cat], (0, Ky, Zb + Hb / 2 + Kt / 2 - 0.01), kol, ind)
    if tipe == "suv":
        for sx in (-1, 1):
            kotak(f"{nama}_rak{sx}", (0.04, Kp * 0.8, 0.04), (sx * L * 0.36, Ky, Zb + Hb / 2 + Kt + 0.03), hitam, 0.01, kol=kol, parent=ind)
    # roda: poros kosong berputar di sumbu X lokal
    jari = bahan("logam", o.get("warna_pelek", "#8E9296"), kasar=0.28)
    for sx in (-1, 1):
        for sy in (-1, 1):
            po = kosong(f"{nama}_poros{sx}{sy}", (sx * (L / 2 - 0.12), sy * Ry, Rr), ind, kol, 0.1)
            silinder(f"{nama}_roda{sx}{sy}", Rr, 0.27, (0, 0, 0), karet, 28, 0.05, kol, po, rot=(0, 90, 0))
            silinder(f"{nama}_pelek{sx}{sy}", Rr * 0.64, 0.05, (sx * 0.12, 0, 0), jari, 24, 0.01, kol, po, rot=(0, 90, 0))
            for k in range(5):  # jeruji: putaran roda terbaca
                a = k * 72
                kotak(f"{nama}_jeruji{sx}{sy}{k}", (0.03, 0.05, Rr * 0.58), (sx * 0.145, 0, 0), hitam, 0.008, kol=kol, parent=po,
                      rot=(a, 0, 0)).location = (sx * 0.145, -math.sin(math.radians(a)) * Rr * 0.27, math.cos(math.radians(a)) * Rr * 0.27)
            silinder(f"{nama}_dop{sx}{sy}", 0.07, 0.05, (sx * 0.15, 0, 0), krom, 12, 0.01, kol, po, rot=(0, 90, 0))
        for yb in (-P / 2 + 0.03, P / 2 - 0.03):
            kotak(f"{nama}_bumper{sx}{int(yb * 10)}", (L / 2 + 0.02, 0.16, 0.2), (sx * L / 4, yb, Zb - Hb / 2 + 0.06), hitam, 0.05, 2, kol=kol, parent=ind)
        kotak(f"{nama}_spion{sx}", (0.12, 0.08, 0.1), (sx * (L / 2 + 0.04), Ky - Kp / 2 + 0.2, Zb + Hb / 2 + 0.12), cat, 0.02, kol=kol, parent=ind)
        for yd in (-0.32, 0.72) if tipe == "sedan" else (-0.45, 0.75):
            kotak(f"{nama}_garis{sx}{yd}", (0.006, 0.008, Hb * 0.86), (sx * (L / 2 + 0.002), yd, Zb), hitam, 0.0, kol=kol, parent=ind)
        for yd in (-0.15, 0.9) if tipe == "sedan" else (-0.25, 1.0):
            kotak(f"{nama}_handel{sx}{yd}", (0.02, 0.14, 0.03), (sx * (L / 2 + 0.005), yd, Zb + Hb * 0.36), krom, 0.008, kol=kol, parent=ind)
        nyala = o.get("lampu", True)
        kotak(f"{nama}_lampu_d{sx}", (0.36, 0.05, 0.13), (sx * L * 0.33, -P / 2 - 0.005, Lz),
              bahan("emisi", "#FFF1D0", kuat=14 if nyala else 0.2), 0.02, kol=kol, parent=ind)
        kotak(f"{nama}_lampu_b{sx}", (0.36, 0.05, 0.11), (sx * L * 0.34, P / 2 + 0.005, Lz + 0.02),
              bahan("emisi", "#FF1E1E", kuat=7 if nyala else 0.4), 0.02, kol=kol, parent=ind)
    kotak(nama + "_gril", (L * 0.42, 0.04, 0.16), (0, -P / 2 - 0.01, Lz - 0.08), hitam, 0.02, kol=kol, parent=ind)
    for yb in (-P / 2 - 0.06, P / 2 + 0.06):
        kotak(f"{nama}_plat{int(yb * 10)}", (0.52, 0.015, 0.12), (0, yb, Zb - Hb / 2 + 0.17), bahan("cat", "#E6E4DC", kasar=0.5), 0.005, kol=kol, parent=ind)
    if o.get("lampu", True):  # lampu depan sungguhan: 2 SPOT ke depan (-Y lokal) + berkas palsu; lampu rem merah kecil
        kuat = float(o.get("kuat_lampu", 1.0))
        for sx in (-1, 1):
            sp = lampu(f"{nama}_sorot{sx}", "SPOT", (sx * L * 0.33, -P / 2 - 0.08, Lz), 900 * kuat, "4300K", 0.06, None, 62,
                       kol=kol, peran="kendaraan", blend=0.35)
            sp.parent = ind
            sp.location = (sx * L * 0.33, -P / 2 - 0.08, Lz)
            sp.rotation_euler = (math.radians(86), 0, 0)   # -Z lampu menghadap -Y lokal, sedikit menunduk ke jalan
            if o.get("berkas", True):  # berkas palsu: pangkal di lampu, melebar ke depan (sumbu -Y lokal)
                arah_b = Vector((0, -1, -0.07)).normalized()
                b = sinar_kerucut(f"{nama}_berkas{sx}", (0, 0, 0), tuple(arah_b), 9.0, 1.7, "#FFE9C4", 0.55 * kuat, 0.22, 0.09)
                if b is not None:
                    b.parent = ind
                    b.location = Vector((sx * L * 0.33, -P / 2 - 0.08, Lz)) + arah_b * 4.5
            rm = lampu(f"{nama}_rem{sx}", "POINT", (sx * L * 0.34, P / 2 + 0.2, Lz), 6 * kuat, "#FF2A1A", 0.05, kol=kol, peran="kendaraan")
            rm.parent = ind
            rm.location = (sx * L * 0.34, P / 2 + 0.2, Lz)


def kabin(nama, ind, o, kol):
    """Kabin dalam untuk shot menyetir (kamera di dalam mobil), berukuran untuk tokoh R6 (tinggi duduk ±1,8 m): lantai,
    dasbor berpanel menyala, setir, kursi, pilar A/B, plafon, panel pintu, kaca depan tembus, berkas lampu ke jalan.
    Depan = -Y lokal, pengemudi di kiri (+X). Titik duduk pengemudi: KABIN_DUDUK; setir: KABIN_SETIR (lokal)."""
    suv = o.get("tipe", "sedan") == "suv"
    z0 = 0.10 if suv else 0.0
    W = 2.7
    w = o.get("warna_dalam", "#1C1D20")
    jok = bahan("kain", o.get("warna_jok", "#2A2B2F"))
    dasar = bahan("plastik", w, kasar=0.55)
    cat = bahan("cat", o.get("warna", "#20242C"), kasar=0.2, mobil=True)
    kaca = bahan("kaca_tipis", "#202830", pantul=0.12)
    xk = KABIN_DUDUK[0]
    kotak(nama + "_lantai", (W, 3.2, 0.06), (0, 0.45, z0 - 0.03), bahan("kain", "#141416"), 0.0, kol=kol, parent=ind)
    kotak(nama + "_dasbor", (W, 0.62, 0.30), (0, -0.62, z0 + 0.90), dasar, 0.07, 3, kol=kol, parent=ind)
    kotak(nama + "_dasbor_bawah", (W - 0.1, 0.40, 0.50), (0, -0.70, z0 + 0.45), dasar, 0.04, kol=kol, parent=ind)
    kotak(nama + "_konsol", (0.30, 1.0, 0.36), (0, -0.05, z0 + 0.30), dasar, 0.04, kol=kol, parent=ind)
    warna_panel = o.get("warna_panel", "#56C8FF")
    kotak(nama + "_panel", (0.50, 0.02, 0.15), (xk, -0.30, z0 + 1.00), bahan("emisi", warna_panel, kuat=3.5), 0.01, kol=kol, parent=ind)
    kotak(nama + "_radio", (0.26, 0.02, 0.09), (0.0, -0.30, z0 + 0.92), bahan("emisi", "#4FD07A", kuat=2.2), 0.01, kol=kol, parent=ind)
    pc = lampu(nama + "_cahaya_panel", "AREA", (xk, -0.27, z0 + 1.02), float(o.get("kuat_panel", 4.0)), warna_panel, (0.5, 0.16), (80, 0, 0), kol=kol, peran="kendaraan")
    pc.parent = ind
    pc.location = (xk, -0.27, z0 + 1.02)
    pc.rotation_euler = (math.radians(80), 0, 0)  # menghadap pengemudi (+Y lokal)
    sx_, sy_, sz_ = KABIN_SETIR
    setir = _busur(nama + "_setir", 0.235, 0.285, 0.05, (sx_, sy_, z0 + sz_), dasar, ind, 0, 360, 40, kol=kol)
    setir.rotation_euler = (math.radians(58), 0, 0)
    kotak(nama + "_setir_tengah", (0.16, 0.06, 0.13), (sx_, sy_ - 0.02, z0 + sz_ - 0.01), dasar, 0.03, kol=kol, parent=ind, rot=(58, 0, 0))
    silinder(nama + "_kolom", 0.05, 0.40, (sx_, sy_ - 0.17, z0 + sz_ - 0.10), dasar, 12, 0.0, kol, ind, rot=(58, 0, 0))
    for sx, nm in ((1, "kursi_kemudi"), (-1, "kursi_samping")):
        x = sx * xk
        kotak(f"{nama}_{nm}_dudukan", (0.82, 0.66, 0.16), (x, 0.40, z0 + 0.39), jok, 0.05, 3, kol=kol, parent=ind)
        kotak(f"{nama}_{nm}_sandaran", (0.82, 0.16, 1.0), (x, 0.74, z0 + 0.98), jok, 0.05, 3, kol=kol, parent=ind, rot=(-8, 0, 0))
        kotak(f"{nama}_{nm}_bantal", (0.42, 0.14, 0.24), (x, 0.84, z0 + 1.66), jok, 0.04, 3, kol=kol, parent=ind, rot=(-8, 0, 0))
    kotak(nama + "_jok_belakang", (W - 0.3, 0.62, 0.16), (0, 1.55, z0 + 0.38), jok, 0.05, kol=kol, parent=ind)
    kotak(nama + "_sandaran_belakang", (W - 0.3, 0.16, 0.90), (0, 1.92, z0 + 0.86), jok, 0.05, kol=kol, parent=ind, rot=(-8, 0, 0))
    for sx in (-1, 1):  # panel pintu (sampai garis jendela), pilar A & B
        kotak(f"{nama}_pintu{sx}", (0.10, 2.9, 0.78), (sx * (W / 2 + 0.03), 0.45, z0 + 0.56), dasar, 0.02, kol=kol, parent=ind)
        kotak(f"{nama}_pilar_a{sx}", (0.09, 0.09, 1.08), (sx * (W / 2 - 0.05), -0.75, z0 + 1.52), cat, 0.02, kol=kol, parent=ind, rot=(-22, 0, 0))
        kotak(f"{nama}_pilar_b{sx}", (0.09, 0.14, 1.05), (sx * (W / 2 - 0.02), 1.05, z0 + 1.45), cat, 0.02, kol=kol, parent=ind)
    kotak(nama + "_plafon", (W - 0.1, 2.7, 0.06), (0, 0.45, z0 + 2.04), bahan("kain", "#56565A"), 0.02, kol=kol, parent=ind)
    kotak(nama + "_spion_dalam", (0.32, 0.04, 0.10), (0, -0.52, z0 + 1.84), dasar, 0.01, kol=kol, parent=ind)
    kotak(nama + "_kap_luar", (W + 0.1, 1.7, 0.06), (0, -1.75, z0 + 0.97), cat, 0.03, kol=kol, parent=ind, rot=(-3, 0, 0))
    kd = kotak(nama + "_kaca_depan", (W - 0.2, 0.01, 1.08), (0, -0.75, z0 + 1.52), kaca, 0.0, kol=kol, parent=ind, rot=(-22, 0, 0))
    kd.visible_shadow = False
    if o.get("lampu", True):  # berkas lampu ke jalan di depan (terlihat menembus kaca depan)
        for sx in (-1, 1):
            sp = lampu(f"{nama}_sorot{sx}", "SPOT", (sx * 0.8, -2.7, z0 + 0.75), 1100, "4300K", 0.06, None, 60, kol=kol, peran="kendaraan", blend=0.35)
            sp.parent = ind
            sp.location = (sx * 0.8, -2.7, z0 + 0.75)
            sp.rotation_euler = (math.radians(86), 0, 0)


KABIN_DUDUK = (0.62, 0.44)        # titik akar tokoh pengemudi (lokal kabin)
KABIN_SETIR = (0.62, 0.02, 1.10)  # pusat setir (lokal kabin, z dari lantai kabin)


def titik_kabin(posisi, rot, lokal, z=0.0):
    """Titik lokal kabin -> dunia (kabin di `posisi` dengan putaran Z `rot` derajat)."""
    a = math.radians(rot)
    x, y = lokal[0], lokal[1]
    return [posisi[0] + x * math.cos(a) - y * math.sin(a), posisi[1] + x * math.sin(a) + y * math.cos(a), z]


def hp(nama, ind, o, kol):
    """Ponsel gaya avatar (properti 'gemuk' supaya terbaca di layar HP): badan gelap, layar menyala, cahaya layar menerangi
    wajah. Layar menghadap -Y lokal. o: layar (warna), kuat_layar, cahaya (W), gambar (png untuk isi layar)."""
    badan = bahan("plastik", o.get("warna", "#1A1B1E"), kasar=0.35)
    kotak(nama + "_badan", (0.12, 0.024, 0.23), (0, 0, 0), badan, 0.012, 3, kol=kol, parent=ind)
    if o.get("gambar") and os.path.exists(o["gambar"]):
        layar = bahan_gambar(o["gambar"], 0.2)
        for nd in layar.node_tree.nodes:  # gambar layar memancar
            if nd.type == "BSDF_PRINCIPLED":
                img = [l.from_node for l in layar.node_tree.links if l.to_socket == nd.inputs["Base Color"]]
                if img:
                    layar.node_tree.links.new(img[0].outputs[0], _in(nd, "Emission Color", "Emission"))
                    _set(nd, "Emission Strength", float(o.get("kuat_layar", 2.0)))
        b = bidang(nama + "_layar", 0.104, 0.20, (0, -0.0125, 0), layar, kol, ind, rot=(90, 0, 0))
    else:
        b = kotak(nama + "_layar", (0.104, 0.004, 0.20), (0, -0.012, 0), bahan("emisi", o.get("layar", "#BFE4FF"), kuat=float(o.get("kuat_layar", 2.2))), 0.004, kol=kol, parent=ind)
    b.visible_shadow = False
    if o.get("cahaya", 3.5) > 0:
        lp_ = lampu(nama + "_cahaya", "POINT", (0, -0.07, 0), float(o.get("cahaya", 3.5)), o.get("layar", "#BFE4FF"), 0.05, kol=kol, peran="hp", bayangan=True)
        lp_.parent = ind
        lp_.location = (0, -0.07, 0)


def rambu(nama, ind, o, kol):
    """Rambu arah hijau ala jalan pedesaan AS: papan hijau bertepi putih, teks + panah memantul (sedikit menyala)."""
    teks_ = o.get("teks", "Lynd")
    panah = o.get("panah", "kanan")
    lebar = float(o.get("lebar", 1.6))
    hijau = bahan("cat", o.get("warna", "#1E6B3A"), kasar=0.35)
    putih = bahan("emisi", "#F2F4EE", kuat=float(o.get("pantul", 0.35)))
    tiang = bahan("logam", "#8A8E92", kasar=0.4)
    tg = 2.2
    for sx in ((-1, 1) if lebar > 1.2 else (0,)):
        kotak(f"{nama}_tiang{sx}", (0.06, 0.06, tg + 0.55), (sx * lebar * 0.3, 0.03, (tg + 0.55) / 2), tiang, 0.01, kol=kol, parent=ind)
    kotak(nama + "_papan", (lebar, 0.03, 0.55), (0, 0, tg + 0.25), hijau, 0.03, kol=kol, parent=ind)
    kotak(nama + "_tepi", (lebar - 0.06, 0.006, 0.49), (0, -0.017, tg + 0.25), putih, 0.0, kol=kol, parent=ind)
    kotak(nama + "_dalam", (lebar - 0.1, 0.008, 0.45), (0, -0.02, tg + 0.25), hijau, 0.0, kol=kol, parent=ind)
    t = teks(nama + "_teks", teks_, 0.26, (-0.12 if panah == "kanan" else 0.12, -0.026, tg + 0.25), putih, rot=(90, 0, 0), kol=kol, tebal=0.004)
    t.parent = ind
    t.location = (-0.12 if panah == "kanan" else 0.12, -0.026, tg + 0.25)
    try:
        f = bpy.data.fonts.load(os.path.join(ASET, "fonts", "Inter-ExtraBold.otf"), check_existing=True)
        t.data.font = f
    except Exception:
        pass
    ax = lebar * 0.36 if panah == "kanan" else -lebar * 0.36
    sx = 1 if panah == "kanan" else -1
    kotak(nama + "_panah_batang", (0.20, 0.008, 0.055), (ax - sx * 0.06, -0.026, tg + 0.25), putih, 0.0, kol=kol, parent=ind)
    bm = bmesh.new()
    vs = [bm.verts.new(v) for v in ((0, 0, 0.09), (sx * 0.13, 0, 0.0), (0, 0, -0.09))]
    bm.faces.new(vs)
    _jadi_objek(nama + "_panah_kepala", bm, putih, (ax + sx * 0.03, -0.026, tg + 0.25), kol, ind)


def tiang_lampu_halaman(nama, ind, o, kol):
    """Lampu halaman pertanian (merkuri/sodium) di tiang kayu: titik cahaya khas pedesaan Amerika di malam hari."""
    kayu = bahan("kayu", "#4A3B2C")
    tg = float(o.get("tinggi", 7.5))
    silinder(nama + "_tiang", 0.13, tg, (0, 0, tg / 2), kayu, 10, 0.0, kol, ind, r2=0.10)
    kotak(nama + "_lengan", (0.06, 1.0, 0.06), (0, -0.5, tg - 0.4), bahan("logam", "#5A5A5E"), 0.01, kol=kol, parent=ind)
    warna = o.get("warna_cahaya", "#FFB46A")
    kotak(nama + "_kap", (0.32, 0.45, 0.18), (0, -1.0, tg - 0.45), bahan("logam", "#6A6A6E"), 0.04, kol=kol, parent=ind)
    kotak(nama + "_bohlam", (0.24, 0.36, 0.05), (0, -1.0, tg - 0.56), bahan("emisi", tuple(warna_cahaya(warna)) + (1.0,), kuat=float(o.get("kuat_kaca", 40))), 0.02, kol=kol, parent=ind)
    lp_ = lampu(nama + "_cahaya", "SPOT", (0, -1.0, tg - 0.6), float(o.get("kuat", 300)), warna, 0.08, None, 150, kol=kol, peran="praktis", blend=0.8)
    lp_.parent = ind
    lp_.location = (0, -1.0, tg - 0.6)
    lp_.rotation_euler = (0, 0, 0)


def tempel_hp(ob, b, tk):
    """HP ditempel ke sendi tokoh, bukan ke tangan balok (tangan R6 sebesar 0,35 m menelan HP):
    mode `telinga_ki`/`telinga_ka`: di sisi kepala, layar menghadap pipi, ujung atas miring ke belakang;
    mode `lihat`: di depan dada, layar menghadap mata (wajah tersinari dari bawah)."""
    mode = b.get("mode", "telinga_ki")
    if mode.startswith("telinga"):
        sx = 1 if mode.endswith("ki") else -1
        ob.parent = tk.sendi["kepala"]
        ob.location = (sx * 0.232, -0.035, 0.215)
        Y = Vector((sx, 0, 0)); Z = Vector((0, 0.342, 0.94))
    else:
        ob.parent = tk.sendi["dada"]
        p = Vector(b.get("geser", (0.0, -0.50, 0.34)))
        mata = Vector((0, -0.215, 0.77))
        n = (mata - p).normalized()           # layar (-Y HP) menghadap mata
        Y = -n
        Z = Vector((0, -n.z, n.y)).normalized()  # tegak lurus layar, ujung atas menjauhi badan
        ob.location = p
    X = Y.cross(Z)
    M = Matrix((X, Y, Z)).transposed()
    ob.rotation_mode = "XYZ"
    ob.rotation_euler = M.to_euler("XYZ")


def lampu_sorot(nama, ind, o, kol):
    """Lampu bebas (curang sinematik): SPOT/POINT/AREA di posisi benda, diarahkan ke titik `ke` [x,y,z] dunia."""
    tipe = o.get("tipe", "SPOT")
    asal = Vector(ind.location)
    lp_ = lampu(nama + "_l", tipe, tuple(asal), float(o.get("kuat", 300)), o.get("warna", "4300K"), float(o.get("ukuran", 0.08)),
                None, float(o.get("sudut", 45)), kol=kol, peran=o.get("peran", "kendaraan"), blend=float(o.get("blend", 0.5)))
    if o.get("ke"):
        lp_.rotation_euler = (Vector(o["ke"]) - asal).to_track_quat("-Z", "Y").to_euler()


def matikan_layar(ob, t, fps):
    """Layar HP padam di detik t (panggilan berakhir): layar disembunyikan + cahaya layar 0."""
    f = round(float(t) * fps)
    for c in ob.children_recursive:
        if c.name.endswith("_layar"):
            kunci_bool(c, "hide_render", [(0, False), (f, True)])
        if c.type == "LIGHT":
            e = c.data.energy
            kunci_seri(c.data, "energy", -1, [0, max(0, f - 1), f], [e, e, 0.0], "CONSTANT")


BENDA_TAMBAHAN = {"lampu_sorot": lampu_sorot, "sedan": kendaraan, "suv": kendaraan, "kabin": kabin, "hp": hp, "rambu": rambu, "lampu_halaman": tiang_lampu_halaman}


# ═══════════════════════════════════ alam: rumput, pohon, pagar, tiang listrik ═══════════════════════════════════
def _rumpun_rumput(nama, tinggi, n_helai, seed, mat, kol="Tersembunyi"):
    """Satu rumpun rumput tinggi: helai pipih meruncing yang melengkung keluar (mesh kecil untuk diinstans)."""
    r = _rnd.Random(seed)
    bm = bmesh.new()
    for i in range(n_helai):
        ang = r.uniform(0, 2 * math.pi)
        lean = r.uniform(0.15, 0.55)
        h = tinggi * r.uniform(0.55, 1.0)
        w0 = r.uniform(0.02, 0.035)
        ox, oy = r.uniform(-0.06, 0.06), r.uniform(-0.06, 0.06)
        d = Vector((math.cos(ang), math.sin(ang), 0))
        sisi = Vector((-d.y, d.x, 0))
        prev = None
        seg = 3
        for k in range(seg + 1):
            u = k / seg
            pusat = Vector((ox, oy, 0)) + d * (lean * h * u * u) + Vector((0, 0, h * u * (1 - 0.25 * lean * u)))
            wk = w0 * (1 - u) + 0.002
            a = bm.verts.new(pusat - sisi * wk)
            b = bm.verts.new(pusat + sisi * wk)
            if prev:
                bm.faces.new((prev[0], prev[1], b, a))
            prev = (a, b)
    for f in bm.faces:
        f.smooth = True
    me = bpy.data.meshes.new(nama)
    bm.to_mesh(me); bm.free()
    me.materials.append(mat)
    ob = objek(nama, me, kol)
    return ob


def koleksi_tersembunyi(nama):
    c = koleksi(nama)
    try:
        bpy.context.view_layer.layer_collection.children[c.name].exclude = True
    except Exception:
        c.hide_render = True
    return c


def sebar_rumput(nama, permukaan, kepadatan, tinggi=0.9, seed=1, warna="#6F6A3E", kol="Set"):
    """Rumput tinggi diinstans Geometry Nodes di atas mesh `permukaan` (kepadatan rumpun per m2)."""
    kolr = f"rumput_{nama}"
    koleksi_tersembunyi(kolr)
    mat = bahan("daun", warna)
    for i in range(4):
        _rumpun_rumput(f"{kolr}_{i}", tinggi * (0.7 + 0.15 * i), 9 + i * 2, seed * 13 + i, mat, kol=kolr)
    ng = bpy.data.node_groups.new(f"sebar_{nama}", "GeometryNodeTree")
    ng.interface.new_socket(name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket(name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    N, Lk = ng.nodes, ng.links
    gi, go = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
    dist = N.new("GeometryNodeDistributePointsOnFaces")
    dist.distribute_method = "RANDOM"
    dist.inputs["Density"].default_value = kepadatan
    dist.inputs["Seed"].default_value = seed
    ci = N.new("GeometryNodeCollectionInfo")
    ci.inputs["Collection"].default_value = bpy.data.collections[kolr]
    ci.inputs["Separate Children"].default_value = True
    ci.inputs["Reset Children"].default_value = True
    inst = N.new("GeometryNodeInstanceOnPoints")
    inst.inputs["Pick Instance"].default_value = True
    rr = N.new("FunctionNodeRandomValue"); rr.data_type = "FLOAT_VECTOR"
    ins = [s for s in rr.inputs if s.enabled]
    ins[0].default_value = (-0.12, -0.12, 0.0); ins[1].default_value = (0.12, 0.12, 2 * math.pi)
    rs = N.new("FunctionNodeRandomValue"); rs.data_type = "FLOAT"
    ins = [s for s in rs.inputs if s.enabled]
    ins[0].default_value = 0.6; ins[1].default_value = 1.35
    ri = N.new("FunctionNodeRandomValue"); ri.data_type = "INT"
    ins = [s for s in ri.inputs if s.enabled]
    ins[0].default_value = 0; ins[1].default_value = 3
    gab = N.new("GeometryNodeJoinGeometry")
    Lk.new(gi.outputs[0], dist.inputs["Mesh"])
    Lk.new(dist.outputs["Points"], inst.inputs["Points"])
    Lk.new(ci.outputs[0], inst.inputs["Instance"])
    Lk.new([s for s in rr.outputs if s.enabled][0], inst.inputs["Rotation"])
    Lk.new([s for s in rs.outputs if s.enabled][0], inst.inputs["Scale"])
    Lk.new([s for s in ri.outputs if s.enabled][0], inst.inputs["Instance Index"])
    Lk.new(gi.outputs[0], gab.inputs[0])
    Lk.new(inst.outputs[0], gab.inputs[0])
    Lk.new(gab.outputs[0], go.inputs[0])
    md = permukaan.modifiers.new("rumput", "NODES")
    md.node_group = ng
    return permukaan


def petak(nama, x0, x1, y0, y1, mat, z=0.0, kol="Set", tinggi_fn=None, bagi=1.0):
    """Petak tanah (grid) dengan tinggi opsional tinggi_fn(x, y) -> z, dibagi tiap `bagi` meter."""
    nx = max(1, int(round((x1 - x0) / bagi)))
    ny = max(1, int(round((y1 - y0) / bagi)))
    bm = bmesh.new()
    vs = []
    for j in range(ny + 1):
        baris = []
        for i in range(nx + 1):
            x = x0 + (x1 - x0) * i / nx
            y = y0 + (y1 - y0) * j / ny
            baris.append(bm.verts.new((x, y, z + (tinggi_fn(x, y) if tinggi_fn else 0.0))))
        vs.append(baris)
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
            f.smooth = True
    return _jadi_objek(nama, bm, mat, (0, 0, 0), kol, None)


def pohon_gundul(R, kayu, pusat, tinggi, seed, cabang=4):
    """Pohon tanpa daun (siluet seram awal musim semi): batang meruncing bercabang rekursif, digabung ke Rakit."""
    r = _rnd.Random(seed)

    def tumbuh(p, arah, panjang, rad, tingkat):
        ujung = p + arah * panjang
        tengah = (p + ujung) / 2
        rot = arah.to_track_quat("Z", "Y").to_euler()
        R.silinder(kayu, tengah, rad, panjang, seg=6, r2=rad * 0.62, rot=(math.degrees(rot.x), math.degrees(rot.y), math.degrees(rot.z)))
        if tingkat <= 0 or rad < 0.012:
            return
        n = r.choice((2, 2, 3))
        for _ in range(n):
            sb = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(0.2, 1.1)))
            baru = (arah * 1.1 + sb.normalized() * r.uniform(0.5, 0.95)).normalized()
            tumbuh(ujung - arah * r.uniform(0.0, panjang * 0.3), baru, panjang * r.uniform(0.55, 0.78), rad * 0.62, tingkat - 1)

    tinggi_batang = tinggi * r.uniform(0.32, 0.45)
    tumbuh(Vector(pusat), Vector((r.uniform(-0.08, 0.08), r.uniform(-0.08, 0.08), 1)).normalized(), tinggi_batang, tinggi * 0.022, cabang)


def pohon_rimbun(R, kayu, daun, pusat, tinggi, seed):
    """Pohon berdaun sederhana (tajuk gumpal ikosfer bergerigi): untuk sabuk angin (windbreak) pertanian."""
    r = _rnd.Random(seed)
    p = Vector(pusat)
    R.silinder(kayu, p + Vector((0, 0, tinggi * 0.22)), tinggi * 0.025, tinggi * 0.44, seg=7, r2=tinggi * 0.018)
    for i in range(r.randint(3, 5)):
        c = p + Vector((r.uniform(-0.25, 0.25) * tinggi * 0.3, r.uniform(-0.25, 0.25) * tinggi * 0.3, tinggi * r.uniform(0.5, 0.82)))
        rad = tinggi * r.uniform(0.17, 0.27)
        bm = R._bm(daun)[0]
        res = bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rad)
        for v in res["verts"]:
            v.co = v.co * (1 + r.uniform(-0.16, 0.16))
            v.co.z *= 0.85
            v.co += c


def pagar_kawat(R, kayu, kawat, a, b, jarak=3.2, tinggi=1.25, seed=0):
    """Pagar kawat berduri pertanian: tiang kayu tiap ±3 m, 4 utas kawat (silinder tipis)."""
    r = _rnd.Random(seed)
    A, Bv = Vector(a), Vector(b)
    d = Bv - A
    L = d.length
    n = max(1, int(L / jarak))
    arah = d / L
    for i in range(n + 1):
        p = A + arah * (L * i / n)
        miring = (r.uniform(-4, 4), r.uniform(-4, 4), r.uniform(0, 90))
        R.silinder(kayu, p + Vector((0, 0, tinggi / 2 - 0.05)), 0.055, tinggi + 0.1, seg=6, rot=miring)
    rot = arah.to_track_quat("Z", "Y").to_euler()
    rd = (math.degrees(rot.x), math.degrees(rot.y), math.degrees(rot.z))
    for zz in (0.35, 0.62, 0.88, 1.12):
        R.silinder(kawat, (A + Bv) / 2 + Vector((0, 0, zz * tinggi / 1.25)), 0.0045, L, seg=4, rot=rd)


def tiang_listrik(R, kayu, besi, keramik, p, yaw_deg, tinggi=10.5):
    p = Vector(p)
    R.silinder(kayu, p + Vector((0, 0, tinggi / 2)), 0.15, tinggi, seg=10, r2=0.12)
    R.balok(kayu, p + Vector((0, 0, tinggi - 0.6)), (2.4, 0.12, 0.12), rot=(0, 0, yaw_deg))
    ar = math.radians(yaw_deg)
    sumbu = Vector((math.cos(ar), math.sin(ar), 0))
    titik = []
    for k in (-1.05, 0.0, 1.05):
        q = p + sumbu * k + Vector((0, 0, tinggi - 0.6 + 0.14))
        R.silinder(keramik, q, 0.05, 0.16, seg=8)
        titik.append(q + Vector((0, 0, 0.08)))
    R.balok(besi, p + Vector((0, 0, tinggi - 1.6)), (0.3, 0.3, 0.45))  # trafo kecil
    return titik


def kabel(nama, a, b, kendur, mat, kol="Set"):
    """Kabel listrik melengkung (kurva tebal) dari a ke b."""
    cu = bpy.data.curves.new(nama, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.012
    cu.bevel_resolution = 1
    sp = cu.splines.new("POLY")
    n = 12
    sp.points.add(n)
    for i in range(n + 1):
        u = i / n
        q = Vector(a).lerp(Vector(b), u)
        q.z -= kendur * 4 * u * (1 - u)
        sp.points[i].co = (q.x, q.y, q.z, 1.0)
    ob = objek(nama, cu, kol)
    cu.materials.append(mat)
    return ob


def lumbung(R, cat_merah, atap, kayu, pusat, yaw, panjang=18.0, lebar=11.0):
    """Lumbung beratap gambrel (siluet ikon pertanian Midwest) + pintu besar."""
    p = Vector(pusat)
    ar = math.radians(yaw)
    def rot(v):
        return p + Vector((v[0] * math.cos(ar) - v[1] * math.sin(ar), v[0] * math.sin(ar) + v[1] * math.cos(ar), v[2]))
    h_dinding = 5.0
    prof = [(-lebar / 2, 0), (-lebar / 2, h_dinding), (-lebar * 0.32, h_dinding + 3.0), (0, h_dinding + 4.6), (lebar * 0.32, h_dinding + 3.0), (lebar / 2, h_dinding), (lebar / 2, 0)]
    bm = R._bm(cat_merah)[0]
    depan = [bm.verts.new(rot((x, -panjang / 2, z))) for x, z in prof]
    blk = [bm.verts.new(rot((x, panjang / 2, z))) for x, z in prof]
    bm.faces.new(depan[::-1]); bm.faces.new(blk)
    for i in range(len(prof) - 1):
        bm.faces.new((depan[i], depan[i + 1], blk[i + 1], blk[i]))
    bm2 = R._bm(atap)[0]
    for i in range(1, 5):  # lembar atap sedikit menonjol di atas dinding
        x0, z0 = prof[i]; x1, z1 = prof[i + 1]
        n = Vector((-(z1 - z0), 0, x1 - x0)).normalized() * 0.12
        vs = [bm2.verts.new(rot((x0 + n.x, -panjang / 2 - 0.3, z0 + n.z))),
              bm2.verts.new(rot((x1 + n.x, -panjang / 2 - 0.3, z1 + n.z))),
              bm2.verts.new(rot((x1 + n.x, panjang / 2 + 0.3, z1 + n.z))),
              bm2.verts.new(rot((x0 + n.x, panjang / 2 + 0.3, z0 + n.z)))]
        bm2.faces.new(vs)
    R.balok(kayu, rot((0, -panjang / 2 - 0.05, 2.0)), (3.6, 0.12, 4.0), rot=(0, 0, yaw))


def silo(R, beton, logam, pusat, r=2.8, tinggi=15.0):
    p = Vector(pusat)
    R.silinder(beton, p + Vector((0, 0, tinggi / 2)), r, tinggi, seg=24)
    bm = R._bm(logam)[0]
    res = bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=8, radius=r * 1.02)
    bawah = [v for v in res["verts"] if v.co.z < -0.01]
    sisa = [v for v in res["verts"] if v.co.z >= -0.01]
    bmesh.ops.delete(bm, geom=bawah, context="VERTS")
    for v in sisa:
        v.co += p + Vector((0, 0, tinggi))


# ═══════════════════════════════════ set: jalan_desa ═══════════════════════════════════
def _profil_parit(d, lebar_bahu=4.8, dalam=1.0):
    """Tinggi tanah menurut jarak d dari sumbu jalan: bahu -> lereng -> dasar parit -> lereng naik -> ladang (0)."""
    a, b, c_, e = lebar_bahu, lebar_bahu + 2.7, lebar_bahu + 3.9, lebar_bahu + 6.4
    if d <= a:
        return -0.06
    if d <= b:
        u = (d - a) / (b - a)
        return -0.06 - (dalam - 0.06) * (u * u * (3 - 2 * u))
    if d <= c_:
        return -dalam
    if d <= e:
        u = (d - c_) / (e - c_)
        return -dalam * (1 - u * u * (3 - 2 * u))
    return 0.0


def set_jalan_desa(o):
    """Jalan raya pedesaan Minnesota (dua lajur, garis tengah kuning putus, garis tepi putih) di sumbu X, jalan kerikil di
    sumbu Y (bercabang di x = X_KER), parit berumput tinggi, pagar kawat, tiang listrik, ladang, pohon, pertanian jauh."""
    X_KER = float(o.get("x_kerikil", 60.0))
    seed = int(o.get("seed_desa", 4))
    r = _rnd.Random(seed)
    w_raya = 7.2
    aspal = bahan("aspal", o.get("warna_aspal", "#2B2B2D"), tambal=True, retak=True, basah=float(o.get("basah", 0.0)),
                  marka={"gaya": "desa", "lebar": w_raya})
    ker = bahan("kerikil", o.get("warna_kerikil", "#5A5348"), sumbu="y", pusat=X_KER)
    ker_bahu = bahan("kerikil", "#504A42", sumbu="x", pusat=0.0)
    rumput = bahan("rumput", o.get("warna_rumput", "#36401F"), kering="#4E4A33", tanah="#2A211A")
    tanah_a = bahan("tanah", o.get("warna_tanah", "#3B2E24"), arah=90.0)
    tanah_b = bahan("tanah", "#43352A", arah=0.0, jerami=0.8)
    kayu = bahan("kayu", "#4B3C2D")
    kawat = bahan("logam", "#6A6A66", kasar=0.5)
    besi = bahan("logam", "#55585C", kasar=0.4)
    keramik = bahan("plastik", "#6A7A6A", kasar=0.3)
    # ── jalan raya (aspal) & bahu kerikil
    kotak("jalan_raya", (700, w_raya, 0.1), (0, 0, -0.05), aspal)
    for sy in (-1, 1):
        kotak(f"bahu{sy}", (700, 1.3, 0.1), (0, sy * (w_raya / 2 + 0.6), -0.08), ker_bahu)
    # ── tanah sekitar jalan raya: parit di kedua sisi (mesh berprofil), kecuali tempat jalan kerikil menyeberang
    def tinggi_raya(x, y):
        d = abs(y)
        z = _profil_parit(d, 4.8, 1.0)
        dk = abs(x - X_KER)
        if y > 0 and dk < 5.0:  # jalan kerikil masuk: parit diurug (gorong-gorong)
            z = z * (dk / 5.0) ** 2 - 0.06 * (1 - (dk / 5.0) ** 2)
        return z
    for sy in (-1, 1):
        y0, y1 = (4.2, 13.0) if sy > 0 else (-13.0, -4.2)
        g = petak(f"parit_raya{sy}", -350, 350, y0, y1, rumput, 0.0, "Set", tinggi_raya, bagi=1.0 if abs(y1 - y0) < 20 else 2.0)
    # ── jalan kerikil (sumbu Y, x = X_KER), berpunggung, dengan parit kiri-kanan
    def tinggi_ker(x, y):
        d = abs(x - X_KER)
        if d <= 3.0:
            return 0.08 * (1 - (d / 3.0) ** 2) - 0.02
        return _profil_parit(d, 3.2, 1.1)
    petak("jalan_kerikil", X_KER - 3.2, X_KER + 3.2, 4.2, 420, ker, 0.0, "Set", tinggi_ker, bagi=0.8)
    for sx in (-1, 1):
        x0, x1 = (X_KER + 3.2, X_KER + 11.0) if sx > 0 else (X_KER - 11.0, X_KER - 3.2)
        petak(f"parit_ker{sx}", x0, x1, 13.0, 420, rumput, 0.0, "Set", tinggi_ker, bagi=1.0)
    # ── ladang luas (tanah dibajak / padang rumput), sedikit bergelombang
    def gel(x, y):  # gelombang ladang, meruncing ke nol di tepi parit (tidak ada tangga/celah di sambungan)
        d = min(abs(y) - 13.0, abs(x - X_KER) - 11.0 if y > 0 else 1e9)
        k = max(0.0, min(1.0, d / 45.0))
        return k * (0.6 * math.sin(x * 0.011 + seed) * math.sin(y * 0.013) + 0.3 * math.sin(x * 0.031 + y * 0.017))
    petak("ladang_utara_barat", -900, X_KER - 11.0, 13.0, 900, tanah_a, 0.0, "Set", gel, bagi=25)
    petak("ladang_utara_timur", X_KER + 11.0, 900, 13.0, 900, rumput, 0.0, "Set", gel, bagi=25)
    petak("ladang_selatan", -900, 900, -900, -13.0, tanah_b, 0.0, "Set", gel, bagi=25)
    # ── marka & detail: patok tepi (delineator) di parit jalan raya
    R = Rakit("desa_rakit")
    pemantul = bahan("emisi", "#FFFFFF", kuat=0.15)
    for i in range(-14, 15):
        x = i * 25.0
        for sy in (-1, 1):
            R.balok(besi, (x, sy * 5.2, 0.55), (0.05, 0.05, 1.1))
            R.balok(pemantul, (x, sy * 5.2 - sy * 0.03, 0.95), (0.07, 0.01, 0.12))
    # ── pagar kawat di batas ladang (sepanjang jalan raya & kedua sisi jalan kerikil)
    pagar_kawat(R, kayu, kawat, (-250, 13.4, 0), (X_KER - 12, 13.4, 0), seed=seed + 1)
    pagar_kawat(R, kayu, kawat, (-250, -13.4, 0), (250, -13.4, 0), seed=seed + 2)
    pagar_kawat(R, kayu, kawat, (X_KER + 12, 13.4, 0), (250, 13.4, 0), seed=seed + 5)
    for sx in (-1, 1):
        pagar_kawat(R, kayu, kawat, (X_KER + sx * 11.6, 15, 0), (X_KER + sx * 11.6, 360, 0), seed=seed + 7 + sx)
    # pagar melintang di ladang timur (tempat tokoh berjalan menjauh: "pagar lagi")
    pagar_kawat(R, kayu, kawat, (X_KER + 11.6, 150, 0), (X_KER + 160, 150, 0), seed=seed + 11)
    # ── tiang listrik di sisi utara jalan raya & sisi timur jalan kerikil
    kabel_m = bahan("logam", "#1A1A1A", kasar=0.6)
    titik_lama = None
    for i in range(-7, 8):
        x = i * 48.0 + 8
        if abs(x - X_KER) < 16:  # mulut jalan kerikil dibiarkan bersih (rambu terlihat)
            x = X_KER + (18 if x >= X_KER else -18)
        t = tiang_listrik(R, kayu, besi, keramik, (x, 12.2, 0), 0.0)
        if titik_lama:
            for k in range(3):
                kabel(f"kabel_raya{i}_{k}", titik_lama[k], t[k], 0.9, kabel_m)
        titik_lama = t
    titik_lama = None
    for j in range(0, 9):
        y = 30 + j * 46.0
        t = tiang_listrik(R, kayu, besi, keramik, (X_KER + 10.2, y, 0), 90.0)
        if titik_lama:
            for k in range(3):
                kabel(f"kabel_ker{j}_{k}", titik_lama[k], t[k], 0.9, kabel_m)
        titik_lama = t
    # ── pohon: gundul di tepi parit jalan kerikil & ladang, sabuk angin rimbun di pertanian
    kulit_pohon = bahan("kayu", "#2E2620")
    daun = bahan("daun", "#2C3A22")
    for k in range(int(o.get("pohon", 26))):
        sx = r.choice((-1, 1))
        y = r.uniform(25, 400)
        x = X_KER + sx * r.uniform(13.5, 40)
        if abs(y - 130) < 18 and sx > 0:  # area utama tokoh dibiarkan terbuka
            continue
        pohon_gundul(R, kulit_pohon, (x, y, 0), r.uniform(6, 13), seed * 100 + k)
    for k in range(18):
        x = r.uniform(-300, 300)
        if abs(x - X_KER) < 30:
            continue
        pohon_gundul(R, kulit_pohon, (x, r.choice((-1, 1)) * r.uniform(16, 60), 0), r.uniform(7, 14), seed * 200 + k)
    # pertanian jauh: lumbung, silo, rumah, lampu halaman, sabuk angin
    farm = o.get("pertanian", [(-130, 190), (330, -260), (X_KER + 260, 420)])
    for fi, (fx, fy) in enumerate(farm):
        merah = bahan("cat", "#6A1E18", kasar=0.6)
        atap = bahan("seng", "#5A5C60")
        lumbung(R, merah, atap, kayu, (fx, fy, 0), r.uniform(-20, 20))
        silo(R, bahan("beton", "#8A8378"), bahan("logam", "#7A7C80", kasar=0.4), (fx + 14, fy + 4, 0))
        R.balok(bahan("siding", "#C9C4B8"), (fx - 22, fy - 6, 3.5), (9, 8, 7))
        for k in range(16):
            pohon_rimbun(R, kulit_pohon, daun, (fx - 40 + k * 6.5 + r.uniform(-2, 2), fy + 22 + r.uniform(-3, 3), 0), r.uniform(9, 14), fi * 50 + k)
        ob = buat_benda("lampu_halaman", f"lampu_halaman{fi}", (fx - 8, fy - 14, 0), 0.0, "Set", None,
                        {"kuat": 300, "warna_cahaya": "2600K" if fi != 1 else "3000K"})
        kotak(f"jendela_farm{fi}", (1.0, 0.05, 1.2), (fx - 22, fy - 10.05, 3.8), bahan("emisi", "#FFC27A", kuat=4.0))
    R.jadi()
    # ── rumput tinggi diinstans (hanya dekat area main supaya ringan)
    rumput_m = []
    for nama, x0, x1, y0, y1 in o.get("area_rumput", [
            ("parit_ker_timur", X_KER + 3.3, X_KER + 11.4, 60, 220), ("parit_ker_barat", X_KER - 11.4, X_KER - 3.3, 60, 220),
            ("ladang_timur", X_KER + 11.8, X_KER + 60, 95, 200), ("parit_raya_utara", X_KER - 120, X_KER + 80, 4.9, 13.2),
            ("parit_raya_selatan", X_KER - 120, X_KER + 80, -13.2, -4.9)]):
        fn = tinggi_ker if nama.startswith("parit_ker") else (tinggi_raya if nama.startswith("parit_raya") else gel)
        pm = petak(f"tanah_{nama}", x0, x1, y0, y1, rumput, 0.004, "Set", fn, bagi=2.0)
        pm.hide_render = False
        sebar_rumput(nama, pm, float(o.get("kepadatan_rumput", 3.2)), float(o.get("tinggi_rumput", 0.95)), seed + len(rumput_m),
                     o.get("warna_rumput_tinggi", "#6B6A3C"))
        rumput_m.append(pm)
    # ── rambu arah di mulut jalan kerikil
    for rb in o.get("rambu", [{"teks": "Lynd", "panah": "kanan", "posisi": (X_KER - 4.4, 9.0), "rot": 180}]):
        buat_benda("rambu", f"rambu_{rb['teks']}", (rb["posisi"][0], rb["posisi"][1], 0), float(rb.get("rot", 0)), "Set", None,
                   {"teks": rb["teks"], "panah": rb.get("panah", "kanan"), "lebar": rb.get("lebar", 1.7)})
    # ── isi cahaya langit (sangat lemah) supaya siluet terbaca
    lampu("isi_langit", "SUN", (0, 0, 30), float(o.get("isi_langit", 0.12)), "9500K", 40, (0, 0, 0), peran="isi")
    Yp = float(o.get("y_parit", 130.0))
    tempat = {
        "jalan_raya": (0, -1.8, 0), "jalan_raya_utara": (0, 1.8, 0), "simpang": (X_KER, 2.0, 0),
        "jalan_kerikil": (X_KER - 0.9, Yp, 0.06), "parit": (X_KER + 5.6, Yp, -0.9), "tepi_parit": (X_KER + 3.2, Yp - 2.0, 0.0),
        "ladang": (X_KER + 20.0, Yp + 8.0, 0.0), "ladang_jauh": (X_KER + 34.0, Yp + 18.0, 0.0), "pagar_ladang": (X_KER + 30.0, 150.0, 0.0),
        "rambu": (X_KER - 4.4, 9.0, 0.0), "kabin": (-160.0, -1.8, 0.0),
    }
    return {"tempat": tempat, "batas": (-450, 450, -450, 450, 0.12, 80), "batas_kabut": (X_KER - 260, X_KER + 200, -120, 330, 0, 16),
            "establishing": {"posisi": (X_KER - 18, Yp - 30, 6.0), "target": (X_KER + 10, Yp + 20, 1.0), "lensa": 24},
            "lantai": "kerikil", "suasana": "desa_malam", "dalam": False, "fokus_debu": (X_KER, Yp, 1.5), "ukuran_debu": (20, 20, 4),
            "acuan_matahari": 90.0, "jarak_pandang": 2500}


# ═══════════════════════════════════ set: rumah_desa ═══════════════════════════════════
def _rumah_pertanian(R, pusat, o):
    """Rumah pertanian dua lantai berdinding papan lap, atap pelana seng, beranda depan bertiang, pintu, jendela berbingkai.
    Muka depan menghadap -Y. Kembalikan dict titik penting."""
    px, py = pusat
    L, D, H1 = 10.0, 8.0, 6.0
    dinding = bahan("siding", o.get("warna_rumah", "#D8D3C6"))
    lis = bahan("cat", "#E8E6DE", kasar=0.5)
    atap = bahan("seng", o.get("warna_atap", "#3E4248"))
    kayu_b = bahan("kayu", "#6B5A48", papan=True)
    R.balok(dinding, (px, py, H1 / 2 + 0.4), (L, D, H1))
    R.balok(bahan("beton", "#6E6A62"), (px, py, 0.2), (L + 0.2, D + 0.2, 0.4))
    bm = R._bm(atap)[0]  # atap pelana: puncak sejajar X
    h_puncak = H1 + 0.4 + 2.8
    v = [bm.verts.new(q) for q in ((px - L / 2 - 0.4, py - D / 2 - 0.5, H1 + 0.3), (px + L / 2 + 0.4, py - D / 2 - 0.5, H1 + 0.3),
                                   (px + L / 2 + 0.4, py, h_puncak), (px - L / 2 - 0.4, py, h_puncak),
                                   (px - L / 2 - 0.4, py + D / 2 + 0.5, H1 + 0.3), (px + L / 2 + 0.4, py + D / 2 + 0.5, H1 + 0.3))]
    bm.faces.new((v[0], v[1], v[2], v[3])); bm.faces.new((v[3], v[2], v[5], v[4]))
    bm2 = R._bm(dinding)[0]
    for sx in (-1, 1):  # segitiga ujung atap
        t = [bm2.verts.new(q) for q in ((px + sx * L / 2, py - D / 2, H1 + 0.4), (px + sx * L / 2, py + D / 2, H1 + 0.4), (px + sx * L / 2, py, h_puncak - 0.05))]
        bm2.faces.new(t)
    R.balok(bahan("bata", "#6A3A2C"), (px + 2.5, py + 1.0, h_puncak + 0.4), (0.7, 0.7, 2.2))  # cerobong
    # beranda
    yb = py - D / 2 - 1.4
    R.balok(kayu_b, (px - 1.0, yb, 0.42), (6.0, 2.8, 0.12))
    R.balok(atap, (px - 1.0, yb - 0.1, 3.3), (6.4, 3.2, 0.1), rot=(-8, 0, 0))
    for k in range(4):
        R.balok(lis, (px - 3.7 + k * 1.8, yb - 1.25, 1.85), (0.16, 0.16, 2.8))
    R.balok(lis, (px - 1.0, yb - 1.25, 1.0), (5.6, 0.06, 0.08))
    for k in range(3):  # anak tangga
        R.balok(kayu_b, (px - 1.0, yb - 1.6 - k * 0.3, 0.32 - k * 0.12), (1.6, 0.3, 0.12))
    # jendela (bingkai + kaca emisi diatur per suasana)
    jendela = []
    for (x, z, nyala) in o.get("jendela", [(px - 3.0, 1.9, True), (px + 1.6, 1.9, False), (px + 3.4, 1.9, False),
                                           (px - 3.0, 4.6, False), (px + 0.4, 4.6, False), (px + 3.4, 4.6, True)]):
        R.balok(lis, (x, py - D / 2 - 0.04, z), (1.15, 0.08, 1.55))
        kaca = bahan("emisi", "#FFC786", kuat=3.2) if nyala else bahan("kaca_murah", "#0A0D12", pendar=0.0)
        R.balok(kaca, (x, py - D / 2 - 0.09, z), (0.95, 0.04, 1.35))
        jendela.append((x, z, nyala))
    R.balok(bahan("cat", "#5A2A22", kasar=0.5), (px - 1.0, py - D / 2 - 0.05, 1.45), (1.0, 0.1, 2.1))  # pintu depan
    return {"pintu": (px - 1.0, py - D / 2 - 0.6, 0.5), "beranda": (px - 1.0, yb, 0.48), "tangga": (px - 1.0, yb - 2.2, 0.0),
            "jendela": jendela, "D": D}


def set_rumah_desa(o):
    """Halaman rumah pertanian di malam hari: rumah berberanda (lampu beranda hangat), jalan masuk kerikil, lampu halaman di
    tiang, kotak surat, pohon sabuk angin, ladang gelap di sekeliling. o: pesta (lampu hias & mobil teman), lampu_beranda."""
    seed = int(o.get("seed_desa", 7))
    r = _rnd.Random(seed)
    rumput = bahan("rumput", "#36421F", kering="#4E4A33", tanah="#2A211A")
    ker = bahan("kerikil", "#7A7265", sumbu="y", pusat=4.0)
    tanah = bahan("tanah", "#3B2E24", arah=0.0)
    petak("halaman", -60, 60, -45, 40, rumput, 0.0, "Set", lambda x, y: 0.15 * math.sin(x * 0.07) * math.sin(y * 0.09), bagi=3.0)
    petak("ladang_sekitar", -900, 900, -900, -45, tanah, -0.02, "Set", None, bagi=60)
    petak("ladang_sekitar2", -900, 900, 40, 900, tanah, -0.02, "Set", None, bagi=60)
    for sx in (-1, 1):
        petak(f"ladang_sisi{sx}", (60 if sx > 0 else -900), (900 if sx > 0 else -60), -45, 40, tanah, -0.02, "Set", None, bagi=60)
    petak("jalan_masuk", 1.2, 6.8, -45, -2.0, ker, 0.012, "Set", None, bagi=1.0)
    R = Rakit("rumah_rakit")
    info = _rumah_pertanian(R, (0.0, 6.0), o)
    kulit_pohon = bahan("kayu", "#2E2620")
    daun = bahan("daun", "#26331E")
    for k in range(20):
        pohon_rimbun(R, kulit_pohon, daun, (-34 + k * 3.6 + r.uniform(-1, 1), 22 + r.uniform(-2, 2), 0), r.uniform(9, 13), seed * 10 + k)
    for k in range(6):
        pohon_gundul(R, kulit_pohon, (r.uniform(-45, 45), r.uniform(-40, -25), 0), r.uniform(6, 10), seed * 30 + k)
    kayu = bahan("kayu", "#4B3C2D")
    pagar_kawat(R, kayu, bahan("logam", "#6A6A66", kasar=0.5), (-60, -44, 0), (60, -44, 0), seed=seed)
    R.jadi()
    sebar_rumput("halaman_tepi", petak("tanah_rumput_tepi", -30, 30, -44, -30, rumput, 0.004, "Set", None, bagi=2.0), 1.6, 0.7, seed, "#5E6236")
    buat_benda("kotak_surat", "kotak_surat_rumah", (7.6, -40.0, 0), 180.0, "Set", None, {})
    buat_benda("lampu_halaman", "lampu_halaman_rumah", (9.5, -6.0, 0), 0.0, "Set", None,
               {"kuat": float(o.get("kuat_lampu_halaman", 300)), "warna_cahaya": o.get("warna_lampu_halaman", "3000K")})
    # lampu beranda hangat + cahaya jendela yang menyala
    lb = lampu("lampu_beranda", "POINT", (info["beranda"][0], info["beranda"][1] + 0.6, 2.9), float(o.get("lampu_beranda", 200)), "2700K", 0.08, peran="praktis")
    kotak("bohlam_beranda", (0.14, 0.14, 0.18), (info["beranda"][0], info["beranda"][1] + 0.9, 3.05), bahan("emisi", "#FFD9A0", kuat=float(o.get("kuat_bohlam", 30))))
    for k, (x, z, nyala) in enumerate(info["jendela"]):
        if nyala:
            lampu(f"cahaya_jendela{k}", "AREA", (x, 6.0 - info["D"] / 2 - 0.25, z), 120.0, "2600K", (0.9, 1.3), (90, 0, 0), peran="jendela")
    fps_ = int(o.get("_fps", 24))

    def nyalakan(objek_lampu, energi, t):  # energi 0 sampai detik t, lalu menyala (lampu dinyalakan orang di dalam rumah)
        f = max(1, round(float(t) * fps_))
        kunci_seri(objek_lampu.data, "energy", -1, [0, f - 1, f], [0.0, 0.0, energi], "CONSTANT")

    def nyalakan_emisi(ob, kuat, t):
        f = max(1, round(float(t) * fps_))
        m = ob.material_slots[0].material
        nd = [n for n in m.node_tree.nodes if n.type == "EMISSION"][0]
        kunci_seri(m.node_tree, f'nodes["{nd.name}"].inputs[1].default_value', -1, [0, f - 1, f], [0.0, 0.0, kuat], "CONSTANT")

    for jm in o.get("jendela_menyala", []):  # jendela gelap yang menyala belakangan (telepon berdering tengah malam)
        k = int(jm["indeks"])
        x, z, _ = info["jendela"][k]
        yk = 6.0 - info["D"] / 2
        kaca = kotak(f"kaca_menyala{k}", (0.95, 0.03, 1.35), (x, yk - 0.13, z), bahan("emisi", "#FFC786", kuat=3.2, unik=f"jendela{k}"))
        nyalakan_emisi(kaca, 3.2, jm["t"])
        lj = lampu(f"cahaya_menyala{k}", "AREA", (x, yk - 0.3, z), 120.0, "2600K", (0.9, 1.3), (90, 0, 0), peran="jendela")
        nyalakan(lj, 120.0, jm["t"])
    if o.get("beranda_menyala") is not None:  # lampu beranda dinyalakan saat orang tua keluar rumah
        lb2 = lampu("lampu_beranda_nyala", "POINT", (info["beranda"][0], info["beranda"][1] + 0.6, 2.9), 200.0, "2700K", 0.08, peran="praktis")
        nyalakan(lb2, 200.0, o["beranda_menyala"])
        bh = kotak("bohlam_beranda_nyala", (0.15, 0.15, 0.19), (info["beranda"][0], info["beranda"][1] + 0.9, 3.05),
                   bahan("emisi", "#FFD9A0", kuat=30.0, unik="beranda"))
        nyalakan_emisi(bh, 30.0, o["beranda_menyala"])
    if o.get("pesta"):
        warna_hias = ["#FFD27A", "#FF9A5A", "#FFE9B0"]
        for k in range(14):  # lampu hias di tepi atap beranda
            x = info["beranda"][0] - 3.0 + k * 0.45
            kotak(f"lampu_hias{k}", (0.06, 0.06, 0.08), (x, info["beranda"][1] - 1.35, 3.05 - 0.08 * math.sin(k * 0.45)),
                  bahan("emisi", warna_hias[k % 3], kuat=18))
        lampu("cahaya_hias", "AREA", (info["beranda"][0], info["beranda"][1] - 1.6, 2.8), 250, "2500K", (5.0, 0.4), (60, 0, 0), peran="praktis")
    lampu("isi_langit", "SUN", (0, 0, 30), float(o.get("isi_langit", 0.12)), "9500K", 40, (0, 0, 0), peran="isi")
    tempat = {"pintu": info["pintu"], "beranda": info["beranda"], "tangga": info["tangga"], "halaman": (0.0, -8.0, 0.0),
              "jalan_masuk": (4.0, -12.0, 0.0), "mobil_parkir": (4.0, -5.5, 0.0), "mobil_teman": (-6.5, -9.5, 0.0),
              "jalan_desa": (4.0, -40.0, 0.0)}
    return {"tempat": tempat, "batas": (-300, 300, -300, 300, 0.12, 60), "batas_kabut": (-140, 140, -140, 120, 0, 16),
            "establishing": {"posisi": (-10.0, -26.0, 3.2), "target": (0.0, 2.0, 3.0), "lensa": 28},
            "lantai": "rumput", "suasana": "desa_malam", "dalam": False, "fokus_debu": (0, -4, 2), "ukuran_debu": (10, 8, 4),
            "acuan_matahari": 90.0, "jarak_pandang": 2000}


SET.update({"jalan_desa": set_jalan_desa, "rumah_desa": set_rumah_desa})


# ═══════════════════════════════════ aksi baru ═══════════════════════════════════
def _aksi_telepon(self, tid, f, a):
    """Tangan membawa HP ke telinga (IK ke sisi kepala), kepala sedikit miring ke HP, siku turun. `tahan` detik (bawaan
    sampai `akhir` atau 3 dtk), `tangan` ka/ki, `lihat` true = HP di depan dada (melihat layar/menekan nomor)."""
    s = self._tangan(a)
    sx = -1 if s == "ka" else 1
    lama = self._f(a, "tahan", float(a.get("akhir", 0) - a.get("t", 0)) if a.get("akhir") else 3.0)
    if a.get("lihat"):  # HP di depan dada (benda mode 'lihat'): tangan menopang dari bawah
        p = self.tangan_ke(tid, f, [s], a.get("tangan_di", [0.10, -0.44, 1.05]), kutub=(0.9, 0.1, -1.0))
        p["kepala"] = {"angguk": 20}
        p["dada"] = {"bungkuk": 5}
    else:  # HP di telinga (benda mode 'telinga_ki/ka'): tangan menempel di luar HP, siku turun
        p = self.tangan_ke(tid, f, [s], a.get("tangan_di", [0.40, -0.03, 1.60]), kutub=(0.6, 0.15, -1.0))
        p["kepala"] = {"miring": 7 * sx, "angguk": 4}
    self.pose_ke(tid, f, self._f(a, "durasi", 0.45), p, "halus", tahan_f=lama, kembali_f=self._f(a, "kembali", 0.5) if not a.get("tetap") else 10 ** 6,
                 presisi=True)


def _aksi_setir(self, tid, f, a):
    """Duduk menyetir: kedua tangan di lingkar setir (titik dunia `setir` [x,y,z] atau benda), badan sedikit condong."""
    st = a.get("setir")
    if isinstance(st, str):
        ob = bpy.data.objects.get(st)
        q = ob.matrix_world.translation if ob is not None else Vector((0, 0, 1))
        st = [q.x, q.y, q.z]
    pose = {}
    tangan = [a["satu_tangan"]] if a.get("satu_tangan") else ["ka", "ki"]
    ar = math.radians(float(a.get("yaw_setir", self.akar[tid].nilai(f)[3])))
    kanan = Vector((-math.cos(ar), -math.sin(ar), 0))  # sisi kanan pengemudi (x negatif lokal) di dunia
    for s_ in tangan:
        dx = 0.20 if s_ == "ka" else -0.20
        T = self.ke_badan(tid, f, Vector(st) + kanan * dx + Vector((0, 0, 0.03)))
        pose.update(self.ik_lengan(tid, s_, T, (0.8 * (-1 if s_ == "ka" else 1), 0.2, -1.0)))
    pose["dada"] = {"bungkuk": 6}
    self.pose_ke(tid, f, self._f(a, "durasi", 0.3), pose, "halus", tahan_f=self._f(a, "tahan", 30.0), kembali_f=10 ** 6, presisi=True)


Animator.aksi_telepon = _aksi_telepon
Animator.aksi_setir = _aksi_setir


# ═══════════════════════════════════ benda bergerak (kendaraan) ═══════════════════════════════════
def gerakkan_benda(ob, b, fps, total):
    """b['gerak']: [{"t": detik mutlak, "posisi": [x,y,z], "yaw": derajat | null, "miring": [rx, ry] derajat, "ease": ...}]
    Posisi diinterpolasi per frame dengan ease; yaw otomatis mengikuti arah gerak kalau tidak diisi; roda berputar
    sesuai jarak. b['putar_roda']: [{"t", "durasi", "kecepatan" (putaran/detik), "roda": "belakang"|"semua"}] = roda
    berputar di tempat (selip di lumpur). b['goyang']: [{"t", "durasi", "kuat"}] = bodi bergetar (mesin digas)."""
    kunci = sorted(b.get("gerak", []), key=lambda k: k["t"])
    if not kunci:
        return
    frames = list(range(0, total + 1))
    xs, ys, zs, yaws, rxs, rys = [], [], [], [], [], []
    yaw_lama = math.radians(float(b.get("rot", 0)))
    for f in frames:
        t = f / fps
        if t <= kunci[0]["t"]:
            k0 = k1 = kunci[0]; u = 0.0
        elif t >= kunci[-1]["t"]:
            k0 = k1 = kunci[-1]; u = 0.0
        else:
            for i in range(len(kunci) - 1):
                if kunci[i]["t"] <= t <= kunci[i + 1]["t"]:
                    k0, k1 = kunci[i], kunci[i + 1]
                    u = (t - k0["t"]) / max(1e-6, k1["t"] - k0["t"])
                    u = ease(k1.get("ease", "halus"), u)
                    break
        p0, p1 = Vector(k0["posisi"]), Vector(k1["posisi"])
        p = p0.lerp(p1, u)
        xs.append(p.x); ys.append(p.y); zs.append(p.z)
        m0, m1 = k0.get("miring", (0, 0)), k1.get("miring", (0, 0))
        rxs.append(math.radians(m0[0] + (m1[0] - m0[0]) * u)); rys.append(math.radians(m0[1] + (m1[1] - m0[1]) * u))
        if k1.get("yaw") is not None and k0.get("yaw") is not None:
            yaws.append(math.radians(k0["yaw"] + (k1["yaw"] - k0["yaw"]) * u))
        else:
            yaws.append(None)
    # yaw otomatis dari arah gerak (depan kendaraan = -Y lokal)
    for i in range(len(frames)):
        if yaws[i] is None:
            j = min(len(frames) - 1, i + 2)
            h = max(0, i - 2)
            dx, dy = xs[j] - xs[h], ys[j] - ys[h]
            if math.hypot(dx, dy) > 0.02:
                yaw_lama = math.atan2(dx, -dy)
            yaws[i] = yaw_lama
    for i in range(1, len(yaws)):
        while yaws[i] - yaws[i - 1] > math.pi:
            yaws[i] -= 2 * math.pi
        while yaws[i] - yaws[i - 1] < -math.pi:
            yaws[i] += 2 * math.pi
    # goyang bodi (mesin digas / benturan)
    for g in b.get("goyang", []):
        f0 = round(float(g["t"]) * fps); f1 = f0 + max(1, round(float(g.get("durasi", 1.0)) * fps))
        kuat = float(g.get("kuat", 1.0))
        dn = Derau(f0 + 7, 6.0)
        for f in range(max(0, f0), min(total, f1) + 1):
            amp = kuat * math.sin(math.pi * (f - f0) / max(1, f1 - f0))
            rxs[f] += math.radians(0.8 * amp * dn(f / fps))
            rys[f] += math.radians(1.1 * amp * dn(f / fps + 3.3))
            zs[f] += 0.01 * amp * dn(f / fps + 7.1)
    for i, vals in enumerate((xs, ys, zs)):
        kunci_seri(ob, "location", i, frames, vals)
    kunci_seri(ob, "rotation_euler", 0, frames, rxs)
    kunci_seri(ob, "rotation_euler", 1, frames, rys)
    kunci_seri(ob, "rotation_euler", 2, frames, yaws)
    # roda
    poros = [c for c in ob.children_recursive if "_poros" in c.name]
    if not poros:
        return
    Rr = DIM_KENDARAAN.get(b.get("jenis"), DIM_KENDARAAN["sedan"])[9]
    sudut = [0.0]
    for i in range(1, len(frames)):  # roda menggelinding: maju (ke -Y lokal = (sin yaw, -cos yaw)) memutar +X
        dx, dy = xs[i] - xs[i - 1], ys[i] - ys[i - 1]
        maju = dx * math.sin(yaws[i]) - dy * math.cos(yaws[i])
        sudut.append(sudut[-1] + maju / Rr)
    ekstra = {}
    for pr in b.get("putar_roda", []):
        f0 = round(float(pr["t"]) * fps); f1 = f0 + max(1, round(float(pr.get("durasi", 1.0)) * fps))
        w_ = float(pr.get("kecepatan", 3.0)) * 2 * math.pi / fps
        for f in range(max(0, f0), min(total, f1) + 1):
            naik = min(1.0, (f - f0) / 6.0, (f1 - f) / 6.0 + 0.0001)
            ekstra.setdefault(pr.get("roda", "belakang"), {})[f] = w_ * max(0.0, naik)
    for po in poros:
        belakang = not po.name.endswith("-1")  # poros{sx}{sy}: sy = -1 roda depan (depan = -Y)
        vals = list(sudut)
        acc = 0.0
        for i in range(len(vals)):
            for kunci_r, peta in ekstra.items():
                if kunci_r == "semua" or (kunci_r == "belakang" and belakang) or (kunci_r == "depan" and not belakang):
                    acc += peta.get(i, 0.0)
            vals[i] += acc
        kunci_seri(po, "rotation_euler", 0, frames, vals)


# ═══════════════════════════════════ efek: lumpur ═══════════════════════════════════
def lumpur(lokasi, arah, frame, fps, n=26, durasi=1.6, nama="lumpur"):
    """Cipratan lumpur dari roda yang selip: gumpal kecil terlontar ke belakang lalu jatuh (balistik), diulang beberapa kali."""
    r = _rnd.Random(frame)
    mat = bahan("cairan", "#2A1E14")
    L0 = Vector(lokasi)
    A = Vector(arah).normalized()
    g = 9.8
    for i in range(n):
        f0 = frame + int(r.uniform(0, durasi * fps * 0.85))
        v = A * r.uniform(2.0, 4.5) + Vector((r.uniform(-0.8, 0.8), r.uniform(-0.8, 0.8), r.uniform(1.0, 3.2)))
        ob = bola(f"{nama}{frame}_{i}", r.uniform(0.02, 0.045), L0, mat, 8, "Efek")
        frames, xs, ys, zs = [], [], [], []
        for k in range(0, int(0.7 * fps)):
            t = k / fps
            q = L0 + v * t + Vector((0, 0, -0.5 * g * t * t))
            frames.append(f0 + k); xs.append(q.x); ys.append(q.y); zs.append(max(L0.z - 0.4, q.z))
        for j, vals in enumerate((xs, ys, zs)):
            kunci_seri(ob, "location", j, frames, vals)
        kunci_bool(ob, "hide_render", [(0, True), (f0, False), (f0 + int(0.7 * fps), True)])


# ═══════════════════════════════════ kompositor: glare fog glow ═══════════════════════════════════
def pasang_glare(ambang=2.0, kuat=0.6, ukuran=0.55):
    """Glare tipe Fog Glow di ujung kompositor (preset malam: ambang 1.5-2.5): pendaran alami di lampu mobil, HP,
    lampu beranda. Blender 5: grup node kompositor scene (socket menu); Blender 4: pohon node scene (properti)."""
    sc = bpy.context.scene
    if hasattr(sc, "compositing_node_group"):
        ng = sc.compositing_node_group
        if ng is None:
            ng = bpy.data.node_groups.new("Kompositor", "CompositorNodeTree")
            ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
            rl = ng.nodes.new("CompositorNodeRLayers")
            out = ng.nodes.new("NodeGroupOutput")
            ng.links.new(rl.outputs["Image"], out.inputs[0])
            sc.compositing_node_group = ng
        out = [n for n in ng.nodes if n.type == "GROUP_OUTPUT"][0]
        sumber = out.inputs[0].links[0].from_socket
        gl = ng.nodes.new("CompositorNodeGlare")
        for nama_, nilai in (("Type", "Fog Glow"), ("Quality", "Medium"), ("Threshold", ambang), ("Strength", kuat), ("Size", ukuran)):
            s_ = gl.inputs.get(nama_)
            if s_ is not None:
                s_.default_value = nilai
        ng.links.new(sumber, gl.inputs["Image"])
        ng.links.new(gl.outputs["Image"], out.inputs[0])
    else:
        sc.use_nodes = True
        tr = sc.node_tree
        comp = [n for n in tr.nodes if n.type == "COMPOSITE"]
        if not comp:
            rl = tr.nodes.new("CompositorNodeRLayers")
            comp = [tr.nodes.new("CompositorNodeComposite")]
            tr.links.new(rl.outputs["Image"], comp[0].inputs[0])
        comp = comp[0]
        sumber = comp.inputs[0].links[0].from_socket
        gl = tr.nodes.new("CompositorNodeGlare")
        gl.glare_type = "FOG_GLOW"; gl.quality = "MEDIUM"; gl.threshold = ambang
        tr.links.new(sumber, gl.inputs["Image"])
        tr.links.new(gl.outputs["Image"], comp.inputs[0])
    sc.render.use_compositing = True
