# hidup.py: Low Poly Horror v2 (Des 2026), dimuat bangun.py lewat exec SESUDAH gaya_lowpoly.py & set_asrama.py.
# Perbaikan dari ulasan Kamar Keenam Part 1:
#   1. wajah stiker yang BERGERAK: mata, alis, mulut jadi bentuk datar ber-shape key (Jaw_Open, Mouth_Shout, Mouth_Panic,
#      Mouth_Wide, Mouth_O, Smile, Frown, Smirk, Grin, Brow_Angry, Brow_Fear, Brow_Raise, Brow_Flat, Eye_Wide, Eye_Fear,
#      Eye_Squint, Eye_Happy, Blink), lip-sync dari amplop suara per suku kata (vokal dari teks), kedip, napas panik
#   2. gerak sekunder: rambut helai berayun (pegas follow-through & overlap: geser + puntir), keliman baju, tali hoodie
#   3. aksi baru: "berbalik" (kepala -> dada -> pinggul, 18-24 frame), "pegang_pintu" (tangan ke tuas, ikut busur pintu),
#      "napas_panik"; "jalan"/"lari" dapat "rem" (lama perlambatan) & "redam" (lutut menyerap saat berhenti)
#   4. pasca bangun: rim light biru #4DA6FF per shot (hanya menyinari tokoh), kedip neon (modifier Noise F-Curve +
#      padam sesaat di isyarat lampu_kedip), semua kurva per-frame jadi BEZIER + AUTO_CLAMPED
# Kartu bertebal (Solidify), genangan air mengilap, dan tuas pintu ada di set_asrama.py.

import random as _rh
import re as _re

# ═══════════════════════════════════ util ═══════════════════════════════════
def _ke_kepala(u, v, r):
    """Koordinat stiker (u kiri->kanan = sudut -50..50 derajat, v atas->bawah = z +0,18..-0,18) -> titik di muka silinder."""
    th = math.radians(-50.0 + 100.0 * u)
    return Vector((r * math.sin(th), -r * math.cos(th), 0.18 - 0.36 * v))


def _semua_fcurve(idb):
    ad = getattr(idb, "animation_data", None)
    if not ad or not ad.action:
        return []
    act = ad.action
    if anim_utils is not None and hasattr(act, "layers") and hasattr(anim_utils, "action_get_channelbag_for_slot"):
        try:
            cb = anim_utils.action_get_channelbag_for_slot(act, ad.action_slot)
            return list(cb.fcurves) if cb else []
        except Exception:
            pass
    return list(getattr(act, "fcurves", []))


def _strip_faces(n, off=0):
    """Topologi strip untuk kontur n titik (0 = ujung kanan, n/2 = ujung kiri, bawah 1..n/2-1, atas n/2+1..n-1):
    pasangan bawah-atas di posisi yang sama disambung quad. Aman untuk elips cembung maupun goresan melengkung."""
    fs = []
    h = n // 2
    for i in range(h):
        q = [i, i + 1, (n - i - 1) % n, (n - i) % n]
        u = []
        for x in q:
            if x not in u:
                u.append(x)
        if len(u) >= 3:
            fs.append(tuple(off + x for x in u))
    return fs


def _elips(cx, cy, w, h, n, p=2.0):
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        if p != 2.0:
            c = math.copysign(abs(c) ** (2.0 / p), c)
            s = math.copysign(abs(s) ** (2.0 / p), s)
        out.append((cx + 0.5 * w * c, cy + 0.5 * h * s))
    return out


def _gores(C, t, n):
    """Kontur goresan sepanjang kurva C(s), s 0..1 dari kiri ke kanan, tebal t; urutan sama dengan _elips."""
    out = []
    for i in range(n):
        a = 2 * math.pi * i / n
        s = 0.5 * (1 + math.cos(a))
        x, y = C(s)
        e = 1e-3
        x1, y1 = C(min(1.0, s + e)); x0, y0 = C(max(0.0, s - e))
        tx, ty = x1 - x0, y1 - y0
        L = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / L, tx / L
        k = 0.5 * t * math.sin(a)
        out.append((x + nx * k, y + ny * k))
    return out


def _garis(p0, p1):
    return lambda s: (p0[0] + (p1[0] - p0[0]) * s, p0[1] + (p1[1] - p0[1]) * s)


def _busur(cx, cy, rx, ry, a0, a1):
    return lambda s: (cx + rx * math.cos(math.radians(a0 + (a1 - a0) * s)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * s)))


def _kuncup(cx, cy, n):
    return [(cx, cy)] * n


def _bahan_wajah(nama, warna):
    m = bpy.data.materials.get(nama)
    if m:
        return m
    m = bpy.data.materials.new(nama)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Base Color"].default_value = hex_lin(warna)
    bs.inputs["Roughness"].default_value = 0.55
    return m


def _mesh_wajah(nama, lapisan, parent, ubah_z=0.0):
    """lapisan: [(kontur_basis[(u,v)], {key: kontur}, radius, material)]. Satu objek, satu set shape key."""
    verts, faces, midx, mats = [], [], [], []
    semua_key = []
    for _, kd, _, _ in lapisan:
        for k in kd:
            if k not in semua_key:
                semua_key.append(k)
    bentuk = {k: [] for k in semua_key}
    for basis, kd, r, mat in lapisan:
        if mat not in mats:
            mats.append(mat)
        off = len(verts)
        n = len(basis)
        for (u, v) in basis:
            p = _ke_kepala(u, v, r); p.z += ubah_z
            verts.append(p)
        for k in semua_key:
            src = kd.get(k, basis)
            for (u, v) in src:
                p = _ke_kepala(u, v, r); p.z += ubah_z
                bentuk[k].append(p)
        for fc in _strip_faces(n, off):
            faces.append(fc)
            midx.append(mats.index(mat))
    me = bpy.data.meshes.new(nama)
    me.from_pydata([tuple(v) for v in verts], [], faces)
    me.update()
    for m in mats:
        me.materials.append(m)
    for i, p in enumerate(me.polygons):
        p.material_index = midx[i]
        p.use_smooth = False
    ob = objek(nama, me, "Tokoh")
    ob.parent = parent
    try:
        ob.visible_shadow = False
    except Exception:
        pass
    ob.shape_key_add(name="Basis", from_mix=False)
    for k in semua_key:
        sk = ob.shape_key_add(name=k, from_mix=False)
        sk.slider_max = 2.0
        for i, p in enumerate(bentuk[k]):
            sk.data[i].co = p
    return ob


# ═══════════════════════════════════ 1. wajah stiker bergerak ═══════════════════════════════════
EY, EX, EW, EH, MY = 0.40, 0.155, 0.085, 0.165, 0.72   # sama dengan alat/buat_wajah.py (stiker lama)
N_MATA, N_ALIS, N_MULUT = 28, 20, 40


def _kontur_mata(cx):
    base = _elips(cx, EY, EW, EH, N_MATA)
    lebar = _elips(cx, EY, EW * 1.35, EH * 1.25, N_MATA)
    takut = _elips(cx, EY, EW * 0.78, EH * 0.78, N_MATA)
    kedip = _gores(_busur(cx, EY - 0.01, EW * 0.65, 0.022, 170, 10), 0.028, N_MATA)
    senang = _gores(_busur(cx, EY + 0.03, EW * 0.7, 0.06, 190, 350), 0.034, N_MATA)
    sipit = []
    for i in range(N_MATA):
        a = 2 * math.pi * i / N_MATA
        if math.sin(a) < 0:   # bagian atas jadi garis kelopak lebar
            sipit.append((cx + 0.8 * EW * math.cos(a), EY - 0.005 + 0.014 * math.sin(a)))
        else:
            sipit.append((cx + 0.5 * EW * math.cos(a), EY - 0.005 + EH * 0.55 * math.sin(a)))
    return base, {"Eye_Wide": lebar, "Eye_Fear": takut, "Blink": kedip, "Eye_Happy": senang, "Eye_Squint": sipit}


def _kontur_kilau(cx):
    c = (cx + 0.017, EY - 0.045)
    return _kuncup(c[0], c[1], 12), {"Eye_Wide": _elips(c[0], c[1], EW * 0.34, EH * 0.22, 12)}


def _kontur_alis(cx, d):
    """d = +1 untuk alis di kiri gambar (sisi kanan tokoh), -1 kanan; luar = jauh dari tengah."""
    def ln(pa, pb, t):
        a, b = (pa, pb) if pa[0] <= pb[0] else (pb, pa)
        return _gores(_garis(a, b), t, N_ALIS)
    luar, dalam = cx - 0.07 * d, cx + 0.06 * d
    return _kuncup(cx, EY - 0.12, N_ALIS), {
        "Brow_Angry": ln((luar, EY - 0.155), (dalam, EY - 0.09), 0.036),
        "Brow_Fear": ln((luar, EY - 0.10), (dalam, EY - 0.165), 0.032),
        "Brow_Raise": _gores(_busur(cx, EY - 0.175, 0.07, 0.032, 200, 340), 0.032, N_ALIS),
        "Brow_Flat": ln((luar, EY - 0.115), (dalam, EY - 0.115), 0.032),
    }


def _kontur_mulut():
    n = N_MULUT
    hitam = _gores(_garis((0.42, MY), (0.58, MY)), 0.034, n)
    panik = []
    for i, (u, v) in enumerate(_elips(0.5, MY + 0.025, 0.17, 0.17, n)):
        a = 2 * math.pi * i / n
        c = abs(math.cos(a))
        if c > 0.55:
            v += 0.03 * (c - 0.55) / 0.45          # sudut mulut turun
        if math.sin(a) < 0:
            v += 0.007 * math.sin(5 * a)           # bibir atas bergetar
        panik.append((u, v))
    k_hitam = {
        "Jaw_Open": _elips(0.5, MY + 0.02, 0.17, 0.15, n),
        "Mouth_Wide": _elips(0.5, MY + 0.01, 0.24, 0.09, n),
        "Mouth_O": _elips(0.5, MY + 0.005, 0.10, 0.13, n),
        "Mouth_Shout": _elips(0.5, MY + 0.03, 0.27, 0.22, n),
        "Mouth_Panic": panik,
        "Smile": _gores(_busur(0.5, MY - 0.06, 0.16, 0.09, 155, 25), 0.034, n),
        "Frown": _gores(_busur(0.5, MY + 0.07, 0.13, 0.06, 205, 335), 0.034, n),
        "Smirk": _gores(lambda s: ((0.40 + 0.165 * s / 0.6, MY + 0.01 - 0.002 * s / 0.6) if s < 0.6 else
                                   (0.58 + 0.06 * math.cos(math.radians(100 - 80 * (s - 0.6) / 0.4)),
                                    MY - 0.03 + 0.04 * math.sin(math.radians(100 - 80 * (s - 0.6) / 0.4)))), 0.034, n),
        "Grin": _elips(0.5, MY + 0.0025, 0.29, 0.08, n, p=6.0),
    }
    merah = _kuncup(0.5, MY + 0.01, n)
    k_merah = {
        "Jaw_Open": _elips(0.5, MY + 0.035, 0.125, 0.09, n),
        "Mouth_Wide": _elips(0.5, MY + 0.02, 0.19, 0.045, n),
        "Mouth_O": _elips(0.5, MY + 0.01, 0.075, 0.095, n),
        "Mouth_Shout": _elips(0.5, MY + 0.075, 0.20, 0.11, n),
        "Mouth_Panic": _elips(0.5, MY + 0.05, 0.12, 0.10, n),
    }
    gigi = _kuncup(0.5, MY - 0.02, 16)
    k_gigi = {"Mouth_Shout": _elips(0.5, MY - 0.055, 0.20, 0.035, 16, p=8.0),
              "Grin": _elips(0.5, MY + 0.0025, 0.25, 0.045, 16, p=6.0)}
    return (hitam, k_hitam), (merah, k_merah), (gigi, k_gigi)


def pasang_wajah_hidup(tk):
    """Ganti stiker gambar (ganti-ganti PNG) dengan 3 objek ber-shape key di permukaan kepala (ikut skala kepala)."""
    kp = tk.sendi["kepala"]
    for d in (tk.stiker_mata, tk.stiker_mulut):
        for ob in list(d.values()):
            bpy.data.objects.remove(ob, do_unlink=True)
        d.clear()
    hitam = _bahan_wajah("wajah_hitam", "#0A0A0C")
    merah = _bahan_wajah("wajah_merah", "#781420")
    putih = _bahan_wajah("wajah_putih", "#F5F5F0")
    lap_mata = []
    for cx in (0.5 - EX, 0.5 + EX):
        b, k = _kontur_mata(cx)
        lap_mata.append((b, k, 0.2186, hitam))
        b, k = _kontur_kilau(cx)
        lap_mata.append((b, k, 0.2190, putih))
    tk.w_mata = _mesh_wajah(f"{tk.id}.w_mata", lap_mata, tk.mata_pivot)
    lap_alis = []
    for cx, d in ((0.5 - EX, 1), (0.5 + EX, -1)):
        b, k = _kontur_alis(cx, d)
        lap_alis.append((b, k, 0.2188, hitam))
    tk.w_alis = _mesh_wajah(f"{tk.id}.w_alis", lap_alis, tk.mata_pivot)
    (h, kh), (m, km), (g, kg) = _kontur_mulut()
    tk.w_mulut = _mesh_wajah(f"{tk.id}.w_mulut", [(h, kh, 0.2189, hitam), (m, km, 0.2192, merah), (g, kg, 0.2195, putih)], kp, 0.23)


# ekspresi -> bobot shape key dasar (mata, alis, mulut diam)
EKSP_HIDUP = {
    "datar": {},
    "senyum": {"Smile": 0.85},
    "senang": {"Eye_Happy": 1.0, "Grin": 0.9},
    "marah": {"Brow_Angry": 1.0, "Frown": 0.7, "Eye_Squint": 0.15},
    "teriak": {"Brow_Angry": 1.0, "Eye_Wide": 0.3, "Mouth_Shout": 0.3},
    "kaget": {"Eye_Wide": 1.0, "Brow_Raise": 1.0, "Mouth_O": 0.7},
    "takut": {"Eye_Fear": 0.45, "Eye_Wide": 0.5, "Brow_Fear": 0.7, "Brow_Raise": 0.3, "Mouth_Panic": 0.3},
    "panik": {"Eye_Wide": 1.0, "Brow_Fear": 0.8, "Brow_Raise": 0.2, "Mouth_Panic": 0.55},
    "sedih": {"Brow_Fear": 1.0, "Frown": 0.85, "Eye_Fear": 0.2},
    "curiga": {"Eye_Squint": 1.0, "Brow_Flat": 0.6, "Brow_Angry": 0.3},
    "sombong": {"Eye_Squint": 0.8, "Smirk": 1.0},
    "licik": {"Eye_Squint": 0.9, "Smirk": 1.0, "Brow_Angry": 0.3},
    "fokus": {"Brow_Flat": 1.0, "Eye_Fear": 0.15},
    "pingsan": {"Blink": 0.55, "Mouth_O": 0.5},
}
KEY_MATA = ["Eye_Wide", "Eye_Fear", "Blink", "Eye_Happy", "Eye_Squint"]
KEY_ALIS = ["Brow_Angry", "Brow_Fear", "Brow_Raise", "Brow_Flat"]
KEY_MULUT = ["Jaw_Open", "Mouth_Wide", "Mouth_O", "Mouth_Shout", "Mouth_Panic", "Smile", "Frown", "Smirk", "Grin"]
VOKAL = {"a": (0.15, 0.0), "i": (0.7, 0.0), "e": (0.55, 0.0), "o": (0.0, 0.75), "u": (0.0, 0.9)}


def _kunci_key(ob, nama, frames, vals):
    kb = ob.data.shape_keys.key_blocks.get(nama)
    if kb is None:
        return
    kunci_seri(ob.data.shape_keys, f'key_blocks["{nama}"].value', -1, frames, vals)


def kunci_wajah_hidup(anim, data, fps):
    total = anim.total
    n = total + 1
    maju = int(data.get("mulut_maju", 2))
    frames = list(range(n))
    napas = getattr(anim, "napas", [])
    for tid, tk in anim.T.items():
        if not getattr(tk, "w_mulut", None):
            continue
        r = _rh.Random(tk.seed + 7)
        # ── ekspresi dasar, berpindah halus ±5 frame
        eks = sorted(anim.ekspresi.get(tid, [(0, "datar")]))
        target = []
        j, cur = 0, "datar"
        for f in frames:
            while j < len(eks) and eks[j][0] <= f:
                cur = eks[j][1]; j += 1
            target.append(EKSP_HIDUP.get(cur, {}))
        semua = KEY_MATA + KEY_ALIS + KEY_MULUT
        nilai = {k: [0.0] * n for k in semua}
        st = {k: 0.0 for k in semua}
        for f in frames:
            for k in semua:
                st[k] += (target[f].get(k, 0.0) - st[k]) * 0.34
                nilai[k][f] = st[k]
        nama_eks = []
        j, cur = 0, "datar"
        for f in frames:
            while j < len(eks) and eks[j][0] <= f:
                cur = eks[j][1]; j += 1
            nama_eks.append(cur)
        # ── bicara: buka mulut dari amplop suara, bentuk per suku kata dari vokal teks
        buka = [0.0] * n; wide = [0.0] * n; bulat = [0.0] * n; tekan = [0.0] * n
        for dl in data.get("dialog", []):
            if dl.get("tokoh") != tid:
                continue
            f0 = round(dl["mulai"] * fps) - maju
            env = dl.get("amplop")
            if not env:  # tanpa amplop: dari level mulut lama
                env = []
                lv = sorted((round(float(t_) * fps) - maju, int(s_)) for t_, s_ in dl.get("mulut", []))
                f1 = round(dl["akhir"] * fps) - maju
                for f in range(f0, f1):
                    v_ = 0
                    for ff, s_ in lv:
                        if ff <= f:
                            v_ = s_
                    env.append(v_ / 2.0)
            hal, sm = [], 0.0
            for e_ in env:
                sm += (e_ - sm) * (0.7 if e_ > sm else 0.45)
                hal.append(sm)
            puncak = [i for i in range(1, len(hal) - 1) if hal[i] > 0.3 and hal[i] >= hal[i - 1] and hal[i] >= hal[i + 1]]
            rapi = []
            for p in puncak:
                if not rapi or p - rapi[-1] >= 3:
                    rapi.append(p)
            vk = _re.findall(r"[aiueo]", _re.sub(r"\[[^\]]*\]", "", dl.get("teks", "")).lower()) or ["a"]
            cls = []
            for i_, p in enumerate(rapi):
                vi = vk[min(len(vk) - 1, round(i_ * (len(vk) - 1) / max(1, len(rapi) - 1)))] if len(rapi) > 1 else vk[0]
                cls.append((p, VOKAL.get(vi, (0.15, 0.0))))
            for i_, e_ in enumerate(hal):
                f = f0 + i_
                if not (0 <= f < n):
                    continue
                o = max(0.0, min(1.0, (e_ - 0.10) / 0.55)) ** 0.85
                w_, b_ = 0.15, 0.0
                if cls:
                    if i_ <= cls[0][0]:
                        w_, b_ = cls[0][1]
                    elif i_ >= cls[-1][0]:
                        w_, b_ = cls[-1][1]
                    else:
                        for (pa, ca), (pb, cb) in zip(cls, cls[1:]):
                            if pa <= i_ <= pb:
                                u_ = (i_ - pa) / max(1, pb - pa)
                                w_ = ca[0] + (cb[0] - ca[0]) * u_; b_ = ca[1] + (cb[1] - ca[1]) * u_
                                break
                buka[f] = max(buka[f], o); wide[f] = w_; bulat[f] = b_
                if e_ > 0.82:
                    tekan[f] = max(tekan[f], (e_ - 0.82) / 0.18)
        # ── napas panik
        nap = [0.0] * n
        sik = [0.5] * n   # siklus napas 0 (buang) .. 1 (puncak tarikan), sefase dengan SFX napas
        for (t_, a0, a1, kuat, frek, t0) in napas:
            if t_ != tid:
                continue
            for f in range(max(0, a0), min(n, a1)):
                ramp = min(1.0, (f - a0) / 8.0, (a1 - f) / 8.0)
                v_ = kuat * max(0.0, ramp)
                if v_ >= nap[f]:
                    nap[f] = v_
                    sik[f] = 0.5 + 0.5 * math.cos(2 * math.pi * frek * (f / fps - t0))
        # ── kedip: acak 2,3-5,2 dtk + kedip beralasan (tolehan cepat) dari mesin
        kedip = []
        t = r.uniform(0.6, 2.0)
        while t * fps < total:
            kedip.append(round(t * fps)); t += r.uniform(2.3, 5.2)
        kedip += [b for b, _ in anim.kedip_otomatis.get(tid, [])]
        tutup = [0.0] * n
        for b in sorted(kedip):
            for i_, v_ in enumerate((0.55, 1.0, 1.0, 0.7, 0.4, 0.15)):
                if 0 <= b + i_ < n:
                    tutup[b + i_] = max(tutup[b + i_], v_)
        # ── gabung
        for f in frames:
            e = nama_eks[f]
            o = buka[f]
            t_s = f / fps
            if nap[f] > 0:
                siklus = sik[f]
                o = max(o, nap[f] * (0.25 + 0.42 * siklus))
                nilai["Mouth_Panic"][f] = max(nilai["Mouth_Panic"][f], 0.45 * nap[f])
                nilai["Eye_Wide"][f] = min(1.2, nilai["Eye_Wide"][f] + 0.6 * nap[f])
                nilai["Brow_Fear"][f] = min(1.0, nilai["Brow_Fear"][f] + 0.5 * nap[f])
            if o > 0:
                redam_eks = 1.0 - 0.6 * o
                for k in ("Smile", "Frown", "Smirk", "Grin", "Mouth_O"):
                    nilai[k][f] *= redam_eks
                if e in ("teriak",) or (e == "marah" and o > 0.55):
                    nilai["Mouth_Shout"][f] = max(nilai["Mouth_Shout"][f], o)
                    nilai["Jaw_Open"][f] = 0.15 * o
                elif e in ("takut", "panik") or nap[f] > 0:
                    nilai["Mouth_Panic"][f] = max(nilai["Mouth_Panic"][f], 0.3 + 0.55 * o)
                    nilai["Jaw_Open"][f] = 0.35 * o
                else:
                    nilai["Jaw_Open"][f] = o * (1 - 0.5 * wide[f] - 0.6 * bulat[f])
                    nilai["Mouth_Wide"][f] = max(nilai["Mouth_Wide"][f], o * wide[f])
                    nilai["Mouth_O"][f] = max(nilai["Mouth_O"][f], o * bulat[f])
                if tekan[f] > 0:   # suku kata bertekanan: alis terangkat sedikit
                    nilai["Brow_Raise"][f] = min(1.0, nilai["Brow_Raise"][f] + 0.25 * tekan[f])
            b = tutup[f]
            if b > 0:
                for k in ("Eye_Wide", "Eye_Fear", "Eye_Happy", "Eye_Squint"):
                    nilai[k][f] *= (1 - b)
                nilai["Blink"][f] = max(nilai["Blink"][f], b)
        for k in KEY_MATA:
            _kunci_key(tk.w_mata, k, frames, nilai[k])
        for k in KEY_ALIS:
            _kunci_key(tk.w_alis, k, frames, nilai[k])
        for k in KEY_MULUT:
            _kunci_key(tk.w_mulut, k, frames, nilai[k])
        # ── dada mengembang-mengempis saat napas panik (skala badan, bukan sendi: postur & IK tidak terganggu)
        badan = bpy.data.objects.get(f"{tid}.r_badan")
        if badan is not None and any(nap):
            sx, sz = [], []
            for f in frames:
                s_ = nap[f] * (2 * sik[f] - 1)
                sx.append(1.0 + 0.035 * s_); sz.append(1.0 + 0.02 * s_)
            for i_, vv in ((0, sx), (1, sx), (2, sz)):
                kunci_seri(badan, "scale", i_, frames, vv)


_kunci_wajah_asli = kunci_wajah


def kunci_wajah(anim, data, fps):
    _kunci_wajah_asli(anim, data, fps)
    kunci_wajah_hidup(anim, data, fps)


# ═══════════════════════════════════ 2. gerak sekunder (persiapan saat tokoh dibangun) ═══════════════════════════════════
AYUN_RAMBUT = {  # gaya: (jarak ayun maks lokal kepala, frek pegas Hz, redaman, penguat, hambatan udara, titik massa lokal)
    "emo": (0.06, 3.2, 0.40, 1.0, 1.1, (0.0, 0.05, 0.24)),
    "emo_panjang": (0.10, 2.0, 0.35, 1.0, 0.9, (0.0, 0.12, -0.12)),
    "emo_lurus": (0.09, 2.1, 0.35, 1.0, 0.9, (0.0, 0.12, -0.10)),
    "tirai": (0.08, 1.7, 0.50, 0.8, 0.7, (0.0, 0.10, -0.05)),
}


def _lunak(q, lim=1.0):
    """Batas lunak (tanh): ayunan besar melandai, tidak pernah mentok tiba-tiba."""
    return lim * math.tanh(q / lim)
PUTAR_MAKS = math.radians(20.0)


def _kunci_rambut_bentuk(ob, D):
    """Shape key ayun (geser x/y/z) & puntir (z) pada kurva helai: akar diam, ujung bergerak (bobot (i/n)^1,5)."""
    cu = ob.data
    pts, w = [], []
    for sp in cu.splines:
        m = len(sp.points)
        for i, p in enumerate(sp.points):
            pts.append(Vector(p.co[:3]))
            w.append((i / max(1, m - 1)) ** 1.5)
    ob.shape_key_add(name="Basis", from_mix=False)
    arah = {"ayun_x+": Vector((1, 0, 0)), "ayun_x-": Vector((-1, 0, 0)), "ayun_y+": Vector((0, 1, 0)),
            "ayun_y-": Vector((0, -1, 0)), "ayun_z+": Vector((0, 0, 1))}
    for nm, d in arah.items():
        sk = ob.shape_key_add(name=nm, from_mix=False)
        sk.slider_max = 2.0
        for i, p in enumerate(pts):
            k = w[i]
            if nm == "ayun_y+" and p.y < -0.12 and p.z > 0.05:   # poni: jangan didorong masuk ke wajah
                k *= 0.25
            if nm == "ayun_y-" and p.y > 0.12 and p.z < 0.1:     # rambut belakang: jangan didorong masuk ke punggung
                k *= 0.3
            sk.data[i].co = p + d * D * k
    for nm, sgn in (("putar_z+", 1), ("putar_z-", -1)):
        sk = ob.shape_key_add(name=nm, from_mix=False)
        sk.slider_max = 2.0
        Rz = Matrix.Rotation(sgn * PUTAR_MAKS, 3, "Z")
        for i, p in enumerate(pts):
            sk.data[i].co = p + (Rz @ p - p) * w[i]


def _keliman(tk, R):
    """Ujung baju (kaus/hoodie/kaus panjang cowok) yang menjuntai sedikit di atas celana: cincin tipis mengikuti garis
    bawah badan asli (+4 mm), turun ±5,5 cm dan sedikit melebar, berbahan sama dengan baju; bisa berayun (shape key)."""
    atas = R.get("atasan", {})
    if R.get("cewek") or R.get("bawahan", {}).get("jenis") == "rok" or atas.get("jenis") not in ("kaus", "kaus_panjang", "hoodie", "sweter"):
        return None
    badan = bpy.data.objects.get(f"{tk.id}.r_badan")
    if badan is None:
        return None
    ML = badan.matrix_parent_inverse @ badan.matrix_basis   # ruang dada (matrix_local baru benar setelah depsgraph)
    bawah = [ML @ v.co for v in badan.data.vertices]
    zmin = min(p.z for p in bawah)
    bawah = [p for p in bawah if p.z < zmin + 0.02]   # irisan paling bawah badan (sudut balok sebelum bevel)
    if len(bawah) < 3:
        return None
    W = max(abs(p.x) for p in bawah)
    y0, y1 = min(p.y for p in bawah), max(p.y for p in bawah)
    yc, Dh = (y0 + y1) / 2, (y1 - y0) / 2
    bev = next((m.width for m in badan.modifiers if m.type == "BEVEL"), 0.04)
    rr = min(bev, W * 0.9, Dh * 0.9)
    k = 6

    def garis_badan(tambah):
        """Keliling persegi membulat (seperti badan yang di-bevel) + tambah, urut berlawanan jarum jam."""
        out = []
        for cx, cy, a0 in ((W - rr, yc + Dh - rr, 0), (-(W - rr), yc + Dh - rr, 90), (-(W - rr), yc - (Dh - rr), 180), (W - rr, yc - (Dh - rr), 270)):
            for j in range(k + 1):
                a = math.radians(a0 + 90 * j / k)
                out.append((cx + (rr + tambah) * math.cos(a), cy + (rr + tambah) * math.sin(a)))
        return out
    n = 4 * (k + 1)
    z_atas, z_bawah = zmin + 0.032, zmin - 0.025
    bm = bmesh.new()
    cin = []
    for z, tambah in ((z_atas, 0.004), (z_bawah, 0.011)):
        cin.append([bm.verts.new((x, y, z)) for x, y in garis_badan(tambah)])
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((cin[0][i], cin[0][j], cin[1][j], cin[1][i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    for fc in bm.faces:
        c = fc.calc_center_median()
        if fc.normal.dot(Vector((c.x, c.y, 0))) < 0:
            fc.normal_flip()
        fc.smooth = True
    me = bpy.data.meshes.new(f"{tk.id}.r_keliman")
    bm.to_mesh(me); bm.free()
    me.materials.append(badan.data.materials[0] if badan.data.materials else bahan("kain", atas.get("warna", "#222")))
    ob = objek(f"{tk.id}.r_keliman", me, "Tokoh")
    ob.parent = tk.sendi["dada"]
    sm = ob.modifiers.new("tebal", "SOLIDIFY"); sm.thickness = 0.006; sm.offset = -1.0
    ob.shape_key_add(name="Basis", from_mix=False)
    D = 0.03
    for nm, d in (("ayun_x+", (1, 0, 0)), ("ayun_x-", (-1, 0, 0)), ("ayun_y+", (0, 1, 0)), ("ayun_y-", (0, -1, 0))):
        sk = ob.shape_key_add(name=nm, from_mix=False)
        sk.slider_max = 2.0
        for i, v in enumerate(me.vertices):
            w_ = max(0.0, min(1.0, (z_atas - v.co.z) / (z_atas - z_bawah)))
            sk.data[i].co = v.co + Vector(d) * D * w_ * w_
    return ob


def _poros_bandul(tk, nama_ob, panjang):
    """Sisipkan poros (empty) di ujung atas benda kecil (tali hoodie) supaya bisa berayun seperti bandul."""
    ob = bpy.data.objects.get(nama_ob)
    if ob is None:
        return None
    dd = tk.sendi["dada"]
    atas = ob.location + Vector((0, 0, panjang / 2))
    piv = kosong(nama_ob + "_poros", tuple(atas), dd, "Tokoh", 0.02)
    ob.parent = piv
    ob.location = Vector((0, 0, -panjang / 2))
    return piv


def pasang_pegas(tk):
    sp = tk.spec
    tk.pegas = []
    rb = bpy.data.objects.get(f"{tk.id}.rambut_helai")
    gaya = sp.get("rambut")
    if rb is not None and gaya in AYUN_RAMBUT:
        D = AYUN_RAMBUT[gaya][0]
        _kunci_rambut_bentuk(rb, D)
        tk.pegas.append(("rambut", rb, gaya))
    kel = _keliman(tk, sp.get("remaja") or {})
    if kel is not None:
        tk.pegas.append(("keliman", kel, None))
    for sx in (-1, 1):
        piv = _poros_bandul(tk, f"{tk.id}.r_tali{sx}", 0.15)
        if piv is not None:
            tk.pegas.append(("bandul", piv, 0.15))


_bangun_remaja_v1 = bangun_remaja


def bangun_remaja(tk):
    _bangun_remaja_v1(tk)
    pasang_wajah_hidup(tk)
    pasang_pegas(tk)


# ═══════════════════════════════════ 3. aksi baru ═══════════════════════════════════
def _aksi_berbalik(self, tid, f, a):
    """Berbalik berurutan: kepala dulu, dada menyusul, pinggul/akar terakhir (bawaan 0,75 dtk = 18-24 frame).
    a: ke (tokoh/tempat/[x,y]) atau sudut (derajat relatif), durasi."""
    total_f = self._f(a, "durasi", 0.75)
    yaw_lama = self.akar[tid].nilai(f)[3]
    if "ke" in a:
        yaw_baru = self.yaw_ke(tid, f, a["ke"])
    else:
        yaw_baru = yaw_lama + float(a.get("sudut", 180.0))
    rel = (yaw_baru - yaw_lama + 180) % 360 - 180
    h = max(-75.0, min(75.0, rel * 0.6))
    c = max(-35.0, min(35.0, rel * 0.3))
    fk = max(4, round(total_f * 0.35))
    fd0, fdd = max(1, round(total_f * 0.2)), max(4, round(total_f * 0.4))
    fa0 = max(fk - 1, round(total_f * 0.38))
    fad = max(6, total_f - fa0)
    self.pose_ke(tid, f, fk, {"kepala": {"toleh": h}}, "halus", tahan_f=max(0, fa0 - fk), kembali_f=fad)
    self.pose_ke(tid, f + fd0, fdd, {"dada": {"putar": c}}, "halus", tahan_f=max(0, fa0 + 2 - fd0 - fdd), kembali_f=fad)
    self.akar_ke(tid, f + fa0, f + fa0 + fad, yaw=yaw_baru)
    if abs(rel) > 45:
        self.tambah_lapis(tid, "kepala", f + fa0, fad, semantik("kepala", {"angguk": 4.0}))


def _aksi_napas_panik(self, tid, f, a):
    """Napas panik ±2,3 kali per detik: mulut terengah, mata melotot, alis takut (wajah), badan mengembang (skala) dan
    dada + bahu naik-turun tiap tarikan (lapis gerak di sendi dada & kepala)."""
    if not hasattr(self, "napas"):
        self.napas = []
    kuat = float(a.get("kuat", 1.0))
    dur = self._f(a, "durasi", 4.0)
    frek = float(a.get("frek", 1.7))                      # tarikan per detik (aset/sfx/napas_panik.mp3: ±1,7)
    t0 = f / self.fps + float(a.get("puncak_awal", 0.4))  # puncak tarikan pertama (detik) -> selaras dengan SFX napas
    self.napas.append((tid, f, f + dur, kuat, frek, t0))
    per = max(6, round(self.fps / frek))
    fp = round(t0 * self.fps)
    i = 0
    while fp + i * per - per // 2 < f + dur - per // 2:
        k = kuat * min(1.0, (i + 1) / 2.0)
        f_ = max(f, fp + i * per - per // 2)
        self.tambah_lapis(tid, "dada", f_, per, semantik("dada", {"bungkuk": -2.4 * k, "naik": 0.007 * k}))
        self.tambah_lapis(tid, "kepala", f_ + 1, per, semantik("kepala", {"angguk": -2.2 * k}))
        i += 1


def _nilai_kurva(ob, path, idx, fr, bawaan):
    if ob is None:
        return bawaan
    for fc in _semua_fcurve(ob):
        if fc.data_path == path and fc.array_index == idx:
            return fc.evaluate(fr)
    return bawaan


def _titik_tuas(nama_pintu, fr, sisi=-1):
    """Titik genggam tuas pintu (dunia) di frame fr: ikut putaran engsel dan tuas yang ditekan (dari kurvanya)."""
    eng = bpy.data.objects.get(nama_pintu + "_engsel")
    if eng is None:
        return None
    ang = _nilai_kurva(eng, "rotation_euler", 2, fr, eng.rotation_euler[2])
    pv = bpy.data.objects.get(f"{nama_pintu}_tuas_{'d' if sisi < 0 else 'l'}")
    tu = _nilai_kurva(pv, "rotation_euler", 1, fr, 0.0)
    g = Matrix.Rotation(tu, 3, "Y") @ Vector((-TUAS["panjang"] * 0.45, sisi * 0.085, -0.012))   # telapak di luar daun, menggenggam tuas
    lok = Vector((TUAS["x"], sisi * TUAS["y"], TUAS["z"])) + g
    return Vector(eng.location) + Matrix.Rotation(ang, 3, "Z") @ lok


def _kunci_pintu(nama, fps, f_tuas, f_buka, sudut, menghadap=-1, lama_f=None):
    """Kunci ulang pintu bertuas mengikuti aksi: tuas ditekan (f_tuas), pintu mulai terbuka (f_buka), berayun cepat lalu
    melambat sampai 'sudut' (seperti ditarik lalu dilepas), tuas kembali naik setelah grendel lepas."""
    eng = bpy.data.objects.get(nama + "_engsel")
    if eng is None:
        return
    lama_f = lama_f or round(0.75 * fps)
    eng.animation_data_clear()
    akhir = math.radians(float(sudut) * menghadap)
    for fr, k in ((f_buka, 0.0), (f_buka + round(lama_f * 0.45), 0.72), (f_buka + lama_f, 0.97), (f_buka + round(lama_f * 1.6), 1.0)):
        eng.rotation_euler = (0, 0, akhir * k)
        eng.keyframe_insert("rotation_euler", index=2, frame=fr)
    tekan = math.radians(-35.0)
    for sisi in ("d", "l"):
        pv = bpy.data.objects.get(f"{nama}_tuas_{sisi}")
        if pv is None:
            continue
        pv.animation_data_clear()
        for fr, val in ((f_tuas, 0.0), (f_tuas + max(3, round(0.14 * fps)), tekan), (f_buka + round(0.3 * fps), tekan),
                        (f_buka + round(0.45 * fps), 0.0)):
            pv.rotation_euler = (0, val, 0)
            pv.keyframe_insert("rotation_euler", index=1, frame=fr)


def _lengan_tembus_daun(self, tid, sisi, nama_pintu, fr):
    """Dilihat dari atas: apakah garis bahu -> titik genggam memotong daun pintu (engsel -> tepi bebas + 5 cm)?
    Pintu yang membuka ke arah tokoh memutar tepi bebasnya melewati lengan; saat itu tangan harus sudah lepas."""
    eng = bpy.data.objects.get(nama_pintu + "_engsel")
    g = _titik_tuas(nama_pintu, fr)
    if eng is None or g is None:
        return False
    v = self.akar[tid].nilai(fr)
    yaw = math.radians(v[3])
    sx = -1 if sisi == "ka" else 1
    b0 = (v[0] + 0.16 * sx * math.cos(yaw), v[1] + 0.16 * sx * math.sin(yaw))
    ang = _nilai_kurva(eng, "rotation_euler", 2, fr, eng.rotation_euler[2])
    h0 = (eng.location.x, eng.location.y)
    h1 = (h0[0] + 1.07 * math.cos(ang), h0[1] + 1.07 * math.sin(ang))

    def sisi_(p, q, r):
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    d1, d2 = sisi_(b0, (g.x, g.y), h0), sisi_(b0, (g.x, g.y), h1)
    d3, d4 = sisi_(h0, h1, b0), sisi_(h0, h1, (g.x, g.y))
    return d1 * d2 < 0 and d3 * d4 < 0


def _aksi_pegang_pintu(self, tid, f, a):
    """Tangan meraih tuas pintu, (tuas ditekan oleh set), ikut busur daun pintu saat terbuka, lalu melepas.
    a: tangan, pintu (awalan nama, bawaan pintu_kamar), buka (detik pintu mulai terbuka; bawaan set.pintu_buka),
    lepas (detik sesudah pintu mulai terbuka, 0,3), raih (lama meraih, 0,35), arah: "luar" = pintu didorong menjauh
    (aman, tokoh di luar sapuan daun) atau "dalam" = ditarik ke arah tokoh (tokoh harus berdiri di luar sapuan r 1,07 m + rambut)."""
    s = self._tangan(a)
    nama = a.get("pintu", "pintu_kamar")
    if bpy.data.objects.get(nama + "_engsel") is None:
        log(f"pegang_pintu: {nama}_engsel tidak ada (dilewati)")
        return
    f_raih = self._f(a, "raih", 0.35)
    f_tuas = f + f_raih + 1
    f_buka = f_tuas + self._f(a, "tunda", 0.22)
    _kunci_pintu(nama, self.fps, f_tuas, f_buka, float(a.get("sudut", 88)), -1 if a.get("arah", "dalam") == "dalam" else 1)
    f_lepas = f_buka + self._f(a, "lepas", 0.3)
    self.pintu_waktu = getattr(self, "pintu_waktu", []) + [(nama, f_tuas, f_buka)]
    kutub = (0.9, 0.2, -0.5)
    p = _titik_tuas(nama, f + f_raih)
    self.pose_ke(tid, f, f_raih, self.tangan_ke(tid, f + f_raih, [s], {"dunia": list(p)}, kutub=kutub), "halus", presisi=True)
    fr = f + f_raih
    langkah = 3
    while fr < f_lepas:
        if any(_lengan_tembus_daun(self, tid, s, nama, fr + k) for k in range(1, langkah + 3)):
            log(f"pegang_pintu {tid}: tangan dilepas di frame {fr} (tepi pintu akan melewati lengan)")
            break
        g_ = _titik_tuas(nama, fr + langkah)
        v_ = self.akar[tid].nilai(fr + langkah)
        if math.hypot(g_.x - v_[0], g_.y - v_[1]) > float(a.get("jangkau", 0.62)):   # pintu didorong menjauh: lepas di ujung jangkauan
            break
        p = _titik_tuas(nama, fr + langkah)
        self.pose_ke(tid, fr, langkah, self.tangan_ke(tid, fr + langkah, [s], {"dunia": list(p)}, kutub=kutub), "linear", presisi=True)
        fr += langkah
    nol = {x: [0.0] * 6 for x in (f"lengan_atas_{s}", f"lengan_bawah_{s}")}
    self.pose_ke(tid, fr, self._f(a, "kembali", 0.45), nol, "halus")
    self.isyarat.append({"t": f_tuas / self.fps, "jenis": "gagang", "tokoh": tid})
    self.isyarat.append({"t": f_buka / self.fps, "jenis": "pintu_buka", "tokoh": tid})


_aksi_jalan_v1 = Animator.aksi_jalan


def _aksi_jalan_v2(self, tid, f, a, lari=False):
    """Seperti mesin, plus: 'rem' = lama perlambatan (dtk, bawaan 0,3) dengan langkah memendek; 'redam' = lutut menyerap
    saat berhenti (akar turun ±7 cm lalu naik), badan condong ke belakang lalu memantul ke depan, lengan menyeimbangkan."""
    if "rem" not in a and not a.get("redam"):
        return _aksi_jalan_v1(self, tid, f, a, lari)
    v = self.akar[tid].nilai(f)
    tujuan = self._xy(a.get("ke", (v[0], v[1])))
    dx, dy = tujuan[0] - v[0], tujuan[1] - v[1]
    jarak = math.hypot(dx, dy)
    if jarak < 0.05:
        return
    kec = float(a.get("kecepatan", 3.4 if lari else 1.3))
    yaw = math.degrees(math.atan2(dx, -dy))
    rel = (yaw - v[3] + 180) % 360 - 180
    yaw = v[3] + rel
    if abs(rel) > 50:
        f_putar = max(6, round(self.fps * (0.22 + 0.28 * abs(rel) / 180)))
        lead = max(-50.0, min(50.0, rel * 0.4))
        self.pose_ke(tid, f, max(3, f_putar // 2), {"kepala": {"toleh": lead}}, "halus", tahan_f=0, kembali_f=f_putar)
        self.pose_ke(tid, f + 1, max(3, f_putar // 2), {"dada": {"putar": lead * 0.35}}, "halus", tahan_f=0, kembali_f=f_putar)
        self.akar_ke(tid, f + 2, f + 2 + f_putar, yaw=yaw)
        mulai = f + 2 + f_putar
    else:
        self.akar_ke(tid, f, f + 6, yaw=yaw)
        mulai = f + 2
    f_acc = int(0.3 * self.fps)
    f_dec = int(float(a.get("rem", 0.3)) * self.fps)
    d = max(6, round(jarak / kec * self.fps + 0.5 * (f_acc + f_dec)))
    f_acc = min(f_acc, d // 3)
    f_dec = min(f_dec, d // 2)
    vc = 1.0 / max(1e-6, d - 0.5 * f_acc - 0.5 * f_dec)
    tr = self.akar[tid]
    lama = tr.nilai(mulai + d)
    tr.hapus(mulai, mulai + d)
    prof = []
    for i in range(d + 1):
        if i < f_acc:
            w = 0.5 * vc * i * i / max(1, f_acc)
        elif i > d - f_dec:
            j = d - i
            w = 1.0 - 0.5 * vc * j * j / max(1, f_dec)
        else:
            w = 0.5 * vc * f_acc + vc * (i - f_acc)
        prof.append(min(1.0, w))
    yaw_saat = tr.nilai(mulai)[3]
    for i in range(0, d + 1):
        u = prof[i]
        tr.pasang(mulai + i, [v[0] + dx * u, v[1] + dy * u, v[2], yaw if i > 3 else yaw_saat + (yaw - yaw_saat) * (i / 4), 0, 0], "linear")
    tr.k = [(ff, (vv if ff <= mulai + d else [vv[0] + (v[0] + dx - lama[0]), vv[1] + (v[1] + dy - lama[1])] + vv[2:]), e, m)
            for ff, vv, e, m in tr.k]
    self.jalan.setdefault(tid, []).append((mulai, mulai + d, [p_ * jarak for p_ in prof], lari))
    if lari:   # sprint: badan condong ke depan selama berlari (bukan tegak), tegak lagi saat mengerem
        condong = float(a.get("condong", 13))
        self.pose_ke(tid, mulai, max(4, f_acc), {"dada": {"bungkuk": condong}, "kepala": {"angguk": -condong * 0.5}}, "halus",
                     tahan_f=max(0, d - f_acc - f_dec), kembali_f=max(4, f_dec))
    redam = a.get("redam")
    if redam:
        kuat = float(redam) if not isinstance(redam, bool) else 1.0
        fe = mulai + d
        # SFX decit berhenti: aset/sfx/berhenti.mp3 berisi langkah melambat yang memuncak di detik ±1,95, jadi isyarat
        # dimajukan segitu supaya decit terakhir jatuh tepat saat tokoh berhenti ("isyarat_rem" untuk file lain)
        self.isyarat.append({"t": max(0.0, fe / self.fps - float(a.get("isyarat_rem", 1.95))), "jenis": "berhenti", "tokoh": tid})
        z0 = v[2]
        turun = round(0.14 * self.fps)
        naik = round(0.3 * self.fps)
        self.akar_ke(tid, fe, fe + turun, z=z0 - 0.07 * kuat, ease_="keluar")
        self.akar_ke(tid, fe + turun, fe + turun + naik, z=z0, ease_="halus")
        self.pose_ke(tid, fe - f_dec, max(4, f_dec - 2), {"dada": {"bungkuk": -11 * kuat}, "kepala": {"angguk": -5 * kuat}}, "halus",
                     tahan_f=0, kembali_f=6)
        self.pose_ke(tid, fe, turun, {"dada": {"bungkuk": 12 * kuat}, "kepala": {"angguk": 9 * kuat}}, "keluar", tahan_f=3,
                     kembali_f=naik)
        lengan = {"lengan_atas_ka": {"maju": 28 * kuat, "buka": 14 * kuat}, "lengan_atas_ki": {"maju": 24 * kuat, "buka": 16 * kuat},
                  "lengan_bawah_ka": {"tekuk": 40 * kuat}, "lengan_bawah_ki": {"tekuk": 36 * kuat}}
        self.pose_ke(tid, fe - f_dec // 2, max(4, f_dec // 2), lengan, "halus", tahan_f=turun + 2, kembali_f=naik)


def _lapis_meja(self, tid, f, d):
    """Tangan yang bertumpu di meja diangkat dulu (siku menekuk lebih, lengan atas ditarik) di tengah gerak duduk/berdiri,
    jadi telapak lewat DI ATAS daun meja, bukan menembusnya."""
    for x in ("ka", "ki"):
        # bentuk "kejut": cepat terangkat (puncak di 20% gerak), lalu turun pelan sampai pose akhir
        self.tambah_lapis(tid, f"lengan_bawah_{x}", f, d, semantik(f"lengan_bawah_{x}", {"tekuk": 65}), "kejut")
        self.tambah_lapis(tid, f"lengan_atas_{x}", f, d, semantik(f"lengan_atas_{x}", {"maju": -14}), "kejut")


_aksi_duduk_v1 = Animator.aksi_duduk


def _aksi_duduk_v2(self, tid, f, a):
    _aksi_duduk_v1(self, tid, f, a)
    if a.get("meja"):
        _lapis_meja(self, tid, f, self._f(a, "durasi", 0.8))


def _aksi_berdiri_v2(self, tid, f, a):
    """Berdiri dari duduk. 'antisipasi' (dtk): badan dulu mundur sedikit & kepala mendongak (ambil napas, berat tenggelam
    ke kasur), baru condong dalam ('condong', derajat, bawaan 20) dan terdorong naik."""
    ant = float(a.get("antisipasi", 0.0))
    v0 = self.akar[tid].nilai(f)
    fa = round(ant * self.fps) if ant > 0 else 0
    if fa:
        self.pose_ke(tid, f, fa, {"dada": {"bungkuk": -8}, "kepala": {"angguk": -10}}, "keluar", tahan_f=0, kembali_f=max(4, fa))
        self.akar_ke(tid, f, f + fa, z=v0[2] - 0.018, ease_="keluar")
    f2 = f + fa
    d = self._f(a, "durasi", 0.7)
    condong = float(a.get("condong", 20))
    self.pose_ke(tid, f2, d // 2, {"dada": {"bungkuk": condong}, "kepala": {"angguk": -condong * 0.35}}, "keluar", tahan_f=0, kembali_f=d // 2)
    self.akar_ke(tid, f2 + 2, f2 + d, z=v0[2] + TURUN_DUDUK)
    nol = {x: [0.0] * 6 for x in ("kaki_atas_ka", "kaki_atas_ki", "kaki_bawah_ka", "kaki_bawah_ki", "lengan_atas_ka", "lengan_atas_ki",
                                  "lengan_bawah_ka", "lengan_bawah_ki")}
    self.pose_ke(tid, f2, d, nol, "halus")
    self.duduk[tid].append((f2, False))
    self.fk_kaki[tid] = [(a0, min(a1, f2 + d) if a0 <= f2 else a1) for a0, a1 in self.fk_kaki[tid]]
    if a.get("meja"):   # tangan sedang bertumpu di meja
        _lapis_meja(self, tid, f2, d)


def _aksi_pindah(self, tid, f, a):
    """Pindah seketika (potongan ke ruang lain): akar melompat ke 'ke' dengan arah 'hadap' (derajat atau tempat/tokoh).
    Kaki dilepas dari IK ±4 frame supaya telapak ditanam ulang di tempat baru (bukan melangkah 3 m). Lakukan saat tokoh tidak
    terlihat kamera, dan sembunyikan dulu (tampil false ±0,3 dtk) supaya pegas rambut ikut di-reset."""
    tx, ty = self._xy(a["ke"])[:2]
    v = self.akar[tid].nilai(f)
    if "hadap" in a:
        y_ = self.yaw_ke(tid, f, a["hadap"])
        y_ = v[3] + ((y_ - v[3] + 180) % 360 - 180)
    else:
        y_ = v[3]
    self.akar_ke(tid, max(0, f - 1), f, x=tx, y=ty, yaw=y_, ease_="linear")
    self.fk_kaki.setdefault(tid, []).append((f - 4, f + 4))


def _aksi_lari_v2(self, tid, f, a):
    self.aksi_jalan(tid, f, a, lari=True)


Animator.aksi_berbalik = _aksi_berbalik
Animator.aksi_napas_panik = _aksi_napas_panik
Animator.aksi_pegang_pintu = _aksi_pegang_pintu
Animator.aksi_jalan = _aksi_jalan_v2
Animator.aksi_lari = _aksi_lari_v2
Animator.aksi_berdiri = _aksi_berdiri_v2
Animator.aksi_pindah = _aksi_pindah
Animator.aksi_duduk = _aksi_duduk_v2


# ═══════════════════════════════════ 4. pasca bangun ═══════════════════════════════════
def _rekam_dunia(objs, total):
    """Matriks dunia tiap objek di tiap frame (satu kali frame_set per frame untuk semua objek)."""
    sc = bpy.context.scene
    hasil = {o.name: [] for o in objs}
    for f in range(total + 1):
        sc.frame_set(f)
        for o in objs:
            hasil[o.name].append(o.matrix_world.copy())
    return hasil


def _pegas_titik(P, R, aktif, fps, f0hz, zeta, gain, drag):
    """Pegas teredam 3D di ruang lokal: titik massa digoyang percepatan (inersia) + hambatan udara. Hasil: geser (m)."""
    n = len(P)
    w = 2 * math.pi * f0hz
    k, c = w * w, 2 * zeta * w
    sub = 4
    dt = 1.0 / (fps * sub)
    x, v = Vector((0, 0, 0)), Vector((0, 0, 0))
    out = []
    for f in range(n):
        ok = 0 < f < n - 1 and aktif[f - 1] and aktif[f] and aktif[f + 1]
        if ok:
            a_w = (P[f + 1] - 2 * P[f] + P[f - 1]) * fps * fps
            v_w = (P[f + 1] - P[f - 1]) * (0.5 * fps)
            ok = a_w.length < 300 and v_w.length < 20
        if not ok:
            x, v = Vector((0, 0, 0)), Vector((0, 0, 0))
            out.append(x.copy())
            continue
        A = R[f].transposed() @ (-a_w * gain - v_w * drag)
        for _ in range(sub):
            acc = A - x * k - v * c
            v += acc * dt
            x += v * dt
        out.append(x.copy())
    return out


def _pegas_putar(yaw, aktif, fps, f0hz, zeta, gain):
    """Pegas sudut: rambut tertinggal saat kepala berputar (follow-through) lalu menyusul & sedikit lewat (overlap)."""
    n = len(yaw)
    w = 2 * math.pi * f0hz
    k, c = w * w, 2 * zeta * w
    sub = 4
    dt = 1.0 / (fps * sub)
    th, om = 0.0, 0.0
    out = []
    for f in range(n):
        if not (0 < f < n - 1 and aktif[f - 1] and aktif[f] and aktif[f + 1]):
            th, om = 0.0, 0.0
            out.append(0.0)
            continue
        alpha = (yaw[f + 1] - 2 * yaw[f] + yaw[f - 1]) * fps * fps
        if abs(alpha) > 400:
            th, om = 0.0, 0.0
            out.append(0.0)
            continue
        for _ in range(sub):
            acc = -gain * alpha - k * th - c * om
            om += acc * dt
            th += om * dt
        out.append(th)
    return out


def _bandul(Pp, R, aktif, fps, L, redam=5.0):
    """Bandul (tali hoodie): massa di ujung batang L dari poros, gravitasi + inersia; hasil sudut lokal (rx, ry) per frame."""
    n = len(Pp)
    g = Vector((0, 0, -9.81))
    sub = 6
    dt = 1.0 / (fps * sub)
    q = Pp[0] + Vector((0, 0, -L))
    qv = Vector((0, 0, 0))
    out = []
    for f in range(n):
        if not aktif[f] or f == 0:
            q = Pp[f] + Vector((0, 0, -L)); qv = Vector((0, 0, 0))
            out.append((0.0, 0.0))
            continue
        p0, p1 = Pp[f - 1], Pp[f]
        if (p1 - p0).length * fps > 20:
            q = p1 + Vector((0, 0, -L)); qv = Vector((0, 0, 0))
            out.append((0.0, 0.0))
            continue
        vp = (p1 - p0) * fps
        for i in range(sub):   # dinamika berbasis posisi: gerak bebas lalu dikunci ke panjang tali
            pp = p0.lerp(p1, (i + 1) / sub)
            q_lama = q.copy()
            qv += (g - (qv - vp) * redam) * dt
            q += qv * dt
            d = q - pp
            if d.length > 1e-6:
                q = pp + d.normalized() * L
            qv = (q - q_lama) / dt
        dl = R[f].transposed() @ (q - p1).normalized()
        rx = math.atan2(dl.y, -dl.z)       # Rx(rx) membawa (0,0,-1) ke (0, sin, -cos)
        ry = math.atan2(-dl.x, -dl.z)      # Ry(ry) membawa (0,0,-1) ke (-sin, 0, -cos)
        # rx > 0 = ujung tali ke belakang (masuk dada): ditahan badan; ke depan & samping dibatasi lunak
        rx = max(-0.95, min(0.12, rx)) if rx > -0.95 else -0.95
        rx = -0.9 * math.tanh(-rx / 0.9) if rx < 0 else rx
        ry = 0.6 * math.tanh(ry / 0.6)
        out.append((rx, ry))
    return out


def _pegas_semua(anim, fps, total):
    T = [tk for tk in anim.T.values() if getattr(tk, "pegas", None)]
    if not T:
        return
    objs = []
    for tk in T:
        objs += [tk.sendi["kepala"], tk.sendi["dada"], tk.akar]
        for jenis, ob, _ in tk.pegas:
            if jenis == "bandul":
                objs.append(ob)
    rek = _rekam_dunia(objs, total)
    frames = list(range(total + 1))
    for tk in T:
        akar_m = rek[tk.akar.name]
        aktif = [m.to_scale()[0] > 0.05 for m in akar_m]
        for jenis, ob, opsi in tk.pegas:
            if jenis == "rambut":
                D, f0hz, zeta, gain, drag, titik = AYUN_RAMBUT[opsi]
                Mk = rek[tk.sendi["kepala"].name]
                P = [m @ Vector(titik) for m in Mk]
                R = [m.to_3x3().normalized() for m in Mk]
                X = _pegas_titik(P, R, aktif, fps, f0hz, zeta, gain, drag)
                skala = max(1e-4, KEPALA_S * tk.skala)
                yaw, prev = [], None
                for m in Mk:
                    fw = m.to_3x3().normalized() @ Vector((0, -1, 0))
                    a_ = math.atan2(fw.x, -fw.y)
                    if prev is not None:
                        while a_ - prev > math.pi:
                            a_ -= 2 * math.pi
                        while a_ - prev < -math.pi:
                            a_ += 2 * math.pi
                    yaw.append(a_); prev = a_
                TH = _pegas_putar(yaw, aktif, fps, f0hz * 0.9, zeta, 0.6)
                val = {nm: [] for nm in ("ayun_x+", "ayun_x-", "ayun_y+", "ayun_y-", "ayun_z+", "putar_z+", "putar_z-")}
                for f in frames:
                    q = X[f] / skala / D
                    qx, qy, qz = _lunak(q.x), _lunak(q.y), _lunak(q.z, 0.8)
                    val["ayun_x+"].append(max(0.0, qx)); val["ayun_x-"].append(max(0.0, -qx))
                    val["ayun_y+"].append(max(0.0, qy)); val["ayun_y-"].append(max(0.0, -qy))
                    val["ayun_z+"].append(max(0.0, qz))
                    t_ = _lunak(TH[f] / PUTAR_MAKS)
                    val["putar_z+"].append(max(0.0, t_)); val["putar_z-"].append(max(0.0, -t_))
                for nm, vv in val.items():
                    _kunci_key(ob, nm, frames, vv)
            elif jenis == "keliman":
                Md = rek[tk.sendi["dada"].name]
                P = [m @ Vector((0, 0, -0.07)) for m in Md]
                R = [m.to_3x3().normalized() for m in Md]
                X = _pegas_titik(P, R, aktif, fps, 2.6, 0.40, 0.9, 0.9)
                val = {nm: [] for nm in ("ayun_x+", "ayun_x-", "ayun_y+", "ayun_y-")}
                for f in frames:
                    q = X[f] / max(1e-4, tk.skala) / 0.03
                    qx, qy = _lunak(q.x), _lunak(q.y)
                    val["ayun_x+"].append(max(0.0, qx)); val["ayun_x-"].append(max(0.0, -qx))
                    val["ayun_y+"].append(max(0.0, qy)); val["ayun_y-"].append(max(0.0, -qy))
                for nm, vv in val.items():
                    _kunci_key(ob, nm, frames, vv)
            elif jenis == "bandul":
                Mp = rek[ob.name]
                Md = rek[tk.sendi["dada"].name]
                Pp = [m.translation.copy() for m in Mp]
                R = [m.to_3x3().normalized() for m in Md]
                A = _bandul(Pp, R, aktif, fps, opsi * tk.skala)
                kunci_seri(ob, "rotation_euler", 0, frames, [x for x, _ in A])
                kunci_seri(ob, "rotation_euler", 1, frames, [y for _, y in A])
    log(f"gerak sekunder: {sum(len(tk.pegas) for tk in T)} bagian (rambut, keliman, tali) diayun pegas")


def _rim_biru(anim, data, fps, total):
    """Rim light biru-sian #4DA6FF di belakang/samping tokoh tiap shot, hanya menyinari koleksi Tokoh (light linking)."""
    kol_tokoh = bpy.data.collections.get("Tokoh")
    for ob in [o for o in bpy.data.objects if o.type == "LIGHT" and o.name.startswith("rim_")]:
        bpy.data.objects.remove(ob, do_unlink=True)   # rim lama mesin (warna preset) diganti
    sc = bpy.context.scene
    so = data.get("set", {})
    warna = so.get("rim_warna", "#4DA6FF")
    kali = float(so.get("rim_kuat", 1.0))
    jumlah = 0
    for sh in data.get("shot", []):
        cam = bpy.data.objects.get(f"kam_{sh['id']}")
        if cam is None:
            continue
        f0, f1 = round(sh["mulai"] * fps), min(total, round(sh["akhir"] * fps))
        fm = (f0 + f1) // 2
        sc.frame_set(fm)
        P = cam.matrix_world.translation.copy()
        Ri = cam.matrix_world.inverted()
        lens = cam.data.lens
        cand = []
        for tid, tk in anim.T.items():
            if tk.akar.matrix_world.to_scale()[0] < 0.05:
                continue
            kp = tk.sendi["kepala"]
            h = kp.matrix_world @ Vector((0, 0, 0.23))
            c = Ri @ h
            if c.z >= -0.2:
                continue
            d = -c.z
            tegak = sc.render.resolution_y >= sc.render.resolution_x
            fx = abs(c.x / d) * lens / (18.0 * (9 / 16 if tegak else 1.0))
            fy = abs(c.y / d) * lens / (18.0 * (1.0 if tegak else 9 / 16))
            if fx < 1.15 and fy < 1.15 and d < 16:
                cand.append((d, tid, h))
        cand.sort()
        for i, (d, tid, h) in enumerate(cand[:2]):
            dv = h - P; dv.z = 0
            dv = dv.normalized() if dv.length > 1e-3 else Vector((0, 1, 0))
            samping = Vector((-dv.y, dv.x, 0)) * (0.6 if i % 2 == 0 else -0.6)
            tinggi = 0.35 if P.z < h.z + 0.5 else -0.15   # kamera tinggi (crane): rim setinggi bahu, bukan menyorot ubun-ubun
            lp = h + dv * 1.15 + samping + Vector((0, 0, tinggi))
            lorong = P.y > 3.0 or h.y > 3.0   # set kamar_asrama: lorong di y > 3 (lebih gelap, rim lebih kuat)
            e = 170.0 * kali * (1.3 if lorong else 1.0) * (0.55 if tid == "MIST" else 1.0)
            rl = lampu(f"rimb_{sh['id']}_{i}", "AREA", lp, e, warna, (0.5, 0.35), peran="rim")
            arahkan(rl, h - Vector((0, 0, 0.3)))
            try:
                rl.visible_camera = False
                if kol_tokoh is not None:
                    rl.light_linking.receiver_collection = kol_tokoh
            except Exception:
                pass
            nil = {0: 0.0, f0: e, f1: e, min(total, f1 + 1): 0.0}
            if f0 > 0:
                nil[f0 - 1] = 0.0
            fr = sorted(nil)
            kunci_seri(rl.data, "energy", -1, fr, [nil[x] for x in fr], "CONSTANT")
            jumlah += 1
    log(f"rim biru {warna}: {jumlah} lampu di {len(data.get('shot', []))} shot (hanya menyinari tokoh)")


def _kedip_neon(data, fps, total):
    """Kedip neon horor: modifier Noise F-Curve di energi lampu & kekuatan emisi tabungnya (pola sama), plus padam sesaat
    di lampu paling jauh tiap kali ada isyarat SFX lampu_kedip."""
    acara = [float(s.get("t", 0)) for s in data.get("sfx", []) if "lampu_kedip" in str(s.get("file", ""))]
    lampu_lor = sorted([o for o in bpy.data.objects if o.type == "LIGHT" and _re.fullmatch(r"lampu_lor\d+", o.name)],
                       key=lambda o: int(o.name[9:]))
    n = len(lampu_lor)
    pola = [(0.0, 1.0), (0.06, 0.15), (0.13, 1.0), (0.22, 0.12), (0.36, 0.7), (0.5, 0.2), (0.58, 1.0), (0.9, 0.35), (1.0, 1.0)]

    def pasang(idb, path, dasar, kuat_rel, skala, fase, padam):
        nil = {0: dasar, total: dasar}
        if padam:
            for t0 in acara:
                for dt, lv in pola:
                    f = round((t0 + dt) * fps)
                    if 0 < f < total:
                        nil[f] = dasar * lv
        fr = sorted(nil)
        kunci_seri(idb, path, -1, fr, [nil[x] for x in fr], "CONSTANT")
        for fc in _semua_fcurve(idb):
            if fc.data_path == path:
                m = fc.modifiers.new("NOISE")
                m.scale = skala
                m.strength = dasar * kuat_rel
                m.phase = fase
                m.depth = 1
                m.blend_type = "REPLACE"

    for i, lo in enumerate(lampu_lor):
        jauh = i >= n - 2
        kuat_rel = 0.08 if i < n - 3 else (0.22 if jauh else 0.14)
        skala = 2.2 + 0.35 * i
        fase = 3.7 * i + 1.0
        e = lo.data.energy
        pasang(lo.data, "energy", e, kuat_rel, skala, fase, jauh)
        tab = [o for o in bpy.data.objects if o.name.startswith(lo.name.replace("lampu_lor", "neon_lor") + "_") and o.type == "MESH"]
        for tb in tab:
            if not tb.data.materials:
                continue
            m = tb.data.materials[0].copy()
            tb.data.materials[0] = m
            em = next((nd for nd in m.node_tree.nodes if nd.type == "EMISSION"), None)
            if em is None:
                continue
            pasang(m.node_tree, f'nodes["{em.name}"].inputs[1].default_value', em.inputs["Strength"].default_value, kuat_rel, skala, fase, jauh)
    kam = bpy.data.objects.get("lampu_kamar")
    if kam is not None:
        pasang(kam.data, "energy", kam.data.energy, 0.04, 3.0, 11.0, False)
    km = bpy.data.objects.get("lampu_km")   # neon kamar mandi: kedip lebih berat
    if km is not None:
        pasang(km.data, "energy", km.data.energy, 0.35, 1.4, 5.0, False)
        for tb in [o for o in bpy.data.objects if o.name.startswith("neon_km_") and o.type == "MESH" and o.data.materials]:
            m = tb.data.materials[0].copy()
            tb.data.materials[0] = m
            em = next((nd for nd in m.node_tree.nodes if nd.type == "EMISSION"), None)
            if em is not None:
                pasang(m.node_tree, f'nodes["{em.name}"].inputs[1].default_value', em.inputs["Strength"].default_value, 0.35, 1.4, 5.0, False)
    log(f"kedip neon: {n} lampu lorong (noise), padam sesaat di {len(acara)} isyarat lampu_kedip")


def _padam(data, fps, total):
    """Lampu lorong padam sesaat (set.padam: [{"shot": "s09", "t": 2.2, "durasi": 0.5}]): lampu & tabung neon lorong,
    lampu isi, lampu ujung, dan rim tokoh jadi 0. Modifier Noise kedip dipotong supaya tidak menyala di dalam gelap."""
    daftar = data.get("set", {}).get("padam") or []
    if not daftar:
        return
    mulai = {sh["id"]: sh["mulai"] for sh in data.get("shot", [])}
    selang = []
    for p in daftar:
        t0 = mulai.get(p.get("shot"), 0.0) + float(p.get("t", 0.0))
        f0 = round(t0 * fps)
        selang.append((f0, f0 + max(2, round(float(p.get("durasi", 0.5)) * fps))))
    sasaran = []
    for ob in bpy.data.objects:
        if ob.type == "LIGHT" and (_re.fullmatch(r"lampu_lor\d+", ob.name) or ob.name in ("isi_lorong", "lampu_ujung") or ob.name.startswith("rimb_")):
            sasaran.append((ob.data, "energy", ob.data.energy))
        elif ob.type == "MESH" and ob.name.startswith("neon_lor") and ob.data.materials:
            m = ob.data.materials[0]
            em = next((nd for nd in m.node_tree.nodes if nd.type == "EMISSION"), None) if m.use_nodes else None
            if em is not None:
                sasaran.append((m.node_tree, f'nodes["{em.name}"].inputs[1].default_value', em.inputs["Strength"].default_value))
    n = 0
    for idb, path, dasar in sasaran:
        fc = next((c for c in _semua_fcurve(idb) if c.data_path == path), None)
        if fc is None:
            kunci_seri(idb, path, -1, [0, total], [dasar, dasar], "CONSTANT")
            fc = next((c for c in _semua_fcurve(idb) if c.data_path == path), None)
        for f0, f1 in selang:
            v1 = fc.evaluate(f1)
            for k in [k for k in fc.keyframe_points if f0 <= k.co[0] <= f1]:
                fc.keyframe_points.remove(k)
            for fr, val in ((f0, 0.0), (f1, v1)):
                k = fc.keyframe_points.insert(fr, val)
                k.interpolation = "CONSTANT"
        for m in list(fc.modifiers):   # potong modifier Noise di luar selang padam
            if m.type != "NOISE":
                continue
            seg, a0 = [], 0
            for f0, f1 in sorted(selang):
                seg.append((a0, f0 - 1)); a0 = f1 + 1
            seg.append((a0, total))
            sifat = (m.scale, m.strength, m.phase, m.depth, m.blend_type)
            fc.modifiers.remove(m)
            for s0, s1 in seg:
                if s1 <= s0:
                    continue
                m2 = fc.modifiers.new("NOISE")
                m2.scale, m2.strength, m2.phase, m2.depth, m2.blend_type = sifat
                m2.use_restricted_range = True
                m2.frame_start, m2.frame_end = s0, s1
        fc.update()
        n += 1
    log(f"padam: {len(selang)} kali, {n} lampu/tabung")


def _haluskan_kurva():
    """Kurva per-frame LINEAR -> BEZIER + AUTO_CLAMPED (antar-frame & motion blur halus). Kurva CONSTANT dibiarkan."""
    n_k = 0
    idbs = [o for o in bpy.data.objects if o.animation_data]
    idbs += [k for k in bpy.data.shape_keys if k.animation_data]
    idbs += [c for c in bpy.data.cameras if c.animation_data]
    for idb in idbs:
        for fc in _semua_fcurve(idb):
            kp = fc.keyframe_points
            m = len(kp)
            if m < 2:
                continue
            ip = [0] * m
            kp.foreach_get("interpolation", ip)
            if any(x == 0 for x in ip):   # ada CONSTANT (tampil/lampu nyala-mati): biarkan
                continue
            kp.foreach_set("interpolation", [2] * m)
            kp.foreach_set("handle_left_type", [4] * m)
            kp.foreach_set("handle_right_type", [4] * m)
            fc.update()
            n_k += m
    log(f"easing: {n_k} keyframe jadi BEZIER auto-clamped")


def _properti_p3(data, fps, total):
    """Animasi properti Part 3 (set_asrama._properti_p3 + benda kertas):
    set.grendel {"shot","t","durasi"}: baut grendel bergeser 7 cm masuk ke kait.
    set.lemari_geser {"shot","t","geser":[dx,dy],"putar":derajat,"durasi"}: lemari_b tersenggol: tergeser + berputar sedikit,
      bergoyang lalu diam.
    set.speaker_nyala [{"shot","t","durasi"}]: LED merah speaker & cahayanya menyala (berkedip halus) selama pengumuman.
    benda "buka" [{"t" (mutlak dari susun_waktu), "durasi"}]: kertas dibentangkan (skala dari terlipat ke penuh)."""
    st = data.get("set", {})
    mulai = {sh["id"]: sh["mulai"] for sh in data.get("shot", [])}

    def fr(g):
        return round((mulai.get(g.get("shot"), 0.0) + float(g.get("t", 0.0))) * fps)

    def halus(u):
        u = max(0.0, min(1.0, u))
        return u * u * (3 - 2 * u)

    g = st.get("grendel")
    ob = bpy.data.objects.get("grendel_baut")
    if isinstance(g, dict) and ob is not None:
        f0 = fr(g); n = max(3, round(float(g.get("durasi", 0.25)) * fps))
        x0 = ob.location.x
        fs = [0] + list(range(f0, f0 + n + 1)) + [total]
        vs = [x0] + [x0 + 0.07 * halus((f - f0) / n) for f in range(f0, f0 + n + 1)] + [x0 + 0.07]
        kunci_seri(ob, "location", 0, fs, vs)
    g = st.get("lemari_geser")
    ob = bpy.data.objects.get("lemari_b")
    if isinstance(g, dict) and ob is not None:
        f0 = fr(g); n = max(4, round(float(g.get("durasi", 0.35)) * fps)); goy = round(0.9 * fps)
        dx, dy = (list(g.get("geser", (0.0, -0.12))) + [0, 0])[:2]
        rz0 = ob.rotation_euler.z; dr = math.radians(float(g.get("putar", 3.0)))
        p0 = ob.location.copy()
        fs = [0] + list(range(f0, f0 + n + goy + 1)) + [total]
        xs, ys, rzs, rxs = [p0.x], [p0.y], [rz0], [0.0]
        for f in range(f0, f0 + n + goy + 1):
            u = halus((f - f0) / n)
            xs.append(p0.x + dx * u); ys.append(p0.y + dy * u); rzs.append(rz0 + dr * u)
            w = (f - f0) / fps
            rxs.append(math.radians(1.8) * math.sin(w * 2 * math.pi * 3.2) * math.exp(-w * 4.0))   # goyang miring, teredam
        xs.append(p0.x + dx); ys.append(p0.y + dy); rzs.append(rz0 + dr); rxs.append(0.0)
        kunci_seri(ob, "location", 0, fs, xs); kunci_seri(ob, "location", 1, fs, ys)
        kunci_seri(ob, "rotation_euler", 2, fs, rzs); kunci_seri(ob, "rotation_euler", 1, fs, rxs)
    led = bpy.data.objects.get("speaker_led"); cah = bpy.data.objects.get("speaker_cahaya")
    daftar = st.get("speaker_nyala") or []
    if daftar and led is not None:
        m = led.data.materials[0]
        em = next(nd for nd in m.node_tree.nodes if nd.type == "EMISSION")
        path = f'nodes["{em.name}"].inputs[1].default_value'
        fs, vs, es = [0], [0.0], [0.0]
        rnd = __import__("random").Random(5)
        for d in sorted(daftar, key=fr):
            f0 = fr(d); f1 = f0 + max(4, round(float(d.get("durasi", 4.0)) * fps))
            for f in range(f0, f1 + 1, 2):
                k = 0.75 + 0.25 * rnd.random()
                fs.append(f); vs.append(28.0 * k); es.append(1.6 * k)
            fs.append(f1 + 2); vs.append(0.0); es.append(0.0)
        fs.append(total); vs.append(0.0); es.append(0.0)
        kunci_seri(m.node_tree, path, -1, fs, vs, "CONSTANT")
        if cah is not None:
            kunci_seri(cah.data, "energy", -1, fs, es, "CONSTANT")
    for b in data.get("benda", []):
        ob = bpy.data.objects.get(b.get("id", ""))
        if ob is None or not b.get("buka"):
            continue
        k = b["buka"][0]
        f0 = round(float(k["t"]) * fps); n = max(4, round(float(k.get("durasi", 0.6)) * fps))
        sk = ob.scale.x
        fs = [0] + list(range(f0, f0 + n + 1)) + [total]
        sx = [0.26 * sk] + [sk * (0.26 + 0.74 * halus((f - f0) / n)) for f in range(f0, f0 + n + 1)] + [sk]
        sy = [0.5 * sk] + [sk * (0.5 + 0.5 * halus((f - f0) / n * 1.4)) for f in range(f0, f0 + n + 1)] + [sk]
        kunci_seri(ob, "scale", 0, fs, sx); kunci_seri(ob, "scale", 1, fs, sy)


def pasca_bangun(anim, data, set_info, sut, fps, total):
    t0 = time.time()
    for nama, fn, arg in (("gerak sekunder", _pegas_semua, (anim, fps, total)), ("rim biru", _rim_biru, (anim, data, fps, total)),
                          ("kedip neon", _kedip_neon, (data, fps, total)), ("padam", _padam, (data, fps, total)), ("properti p3", _properti_p3, (data, fps, total)),
                          ("easing", _haluskan_kurva, ())):
        try:
            fn(*arg)
        except Exception as ex:
            import traceback
            log(f"{nama} gagal: {ex}")
            traceback.print_exc()
    log(f"pasca bangun selesai dalam {time.time() - t0:.1f} dtk")
