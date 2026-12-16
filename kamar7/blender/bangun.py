#!/usr/bin/env python3
"""bangun.py: bangun adegan animasi Roblox-storytelling di Blender (4.2 sampai 5.x) dari kerja/timeline.json, lalu render.

Dua cara jalan (hasilnya sama):
  Cloud (modul bpy dari pip):  python3 blender/bangun.py -- --timeline kerja/timeline.json --out frames --still auto
  PC (aplikasi Blender, GPU):  blender -b --python-exit-code 1 -P blender/bangun.py -- --timeline kerja/timeline.json --out frames --gpu

Opsi:
  --kualitas animatic|draf|sedang|final   resolusi + sampel (lihat KUALITAS). Default: draf (cloud), final kalau --gpu
  --still auto|12,48,96     render beberapa frame saja ke <out>/uji (auto = tengah tiap shot)
  --frames 0-239            render rentang frame (default semua)
  --langkah 2               render tiap N frame (animatic 12 fps)
  --lanjut                  lewati frame yang sudah ada (render bisa dihentikan lalu dilanjutkan)
  --simpan adegan.blend     simpan file .blend (buka di Blender untuk dicek/diedit manual)
  --mesin cycles|eevee      eevee hanya disarankan di PC ber-GPU
  --gpu                     nyalakan GPU Cycles (OptiX/CUDA/HIP/Metal/oneAPI)
  --kabut-volume            kabut volumetrik sungguhan untuk seluruh adegan (bawaan: kabut cepat lewat mist; volume otomatis
                            di kualitas final). Per adegan: "set": {"kabut": "cepat" | "volume" | "mati"}
  --blur                    motion blur juga di draf/animatic (adegan laga: pukulan cepat tidak terlihat patah)
  --persen 50               render pada sekian persen resolusi (pratinjau cepat)
  --sampel 64               jumlah sampel Cycles (kabut volumetrik butuh 32-64 supaya tidak berbintik)
  --bahan-cepat             bahan prosedural ringan versi lama untuk bata/beton/aspal/kayu/logam/plastik (render cloud
                            lebih cepat; pakaian, jendela, dan model rinci tetap)
  --tekstur D:/tekstur_cc0  pakai tekstur foto CC0 (Poly Haven/ambientCG) dari <folder>/<jenis>/ untuk bata, beton,
                            aspal, plester, papan, kayu (bawaan: aset/tekstur/ kalau ada; selain itu prosedural)
  --tanpa-render            cuma bangun (+ simpan), tanpa render
  --daftar frame.txt        render hanya nomor frame di berkas ini (dipisah spasi/baris), mis. shot tertentu saja

Semua ukuran dalam meter. 1 stud Roblox = 0,35 m, tokoh setinggi ±1,85 m. Tokoh menghadap -Y saat hadap 0.
Sisi tokoh: _ka = kanan tokoh (sumbu -X), _ki = kiri tokoh (+X).
"""
import bpy, bmesh, json, math, os, random, sys, time, zlib
from mathutils import Vector, Euler, Matrix

try:
    from bpy_extras import anim_utils
except Exception:  # Blender lama
    anim_utils = None

DIR = os.path.dirname(os.path.abspath(__file__))
ASET = os.path.normpath(os.path.join(DIR, "..", "aset"))
S = 0.35  # meter per stud
TURUN_DUDUK = 0.06  # akar turun segini saat duduk: paha menempel di dudukan kursi setinggi 0,45 m

KUALITAS = {  # (sisi pendek, sisi panjang, sampel, motion blur). Denoise OIDN membuat sampel kecil tetap bersih.
    "animatic": (360, 640, 3, False),   # cek timing; cloud ±3-4 dtk/frame
    "draf": (432, 768, 4, False),       # cloud ±6-8 dtk/frame
    "sedang": (540, 960, 6, True),      # cloud ±13-16 dtk/frame
    "final": (1080, 1920, 64, True),    # untuk PC ber-GPU
}


# ════════════════════════════ util ════════════════════════════
def log(*a):
    print("[bangun]", *a, flush=True)


def hex_lin(h, a=1.0):
    h = (h or "#808080").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    rgb = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return (lin[0], lin[1], lin[2], a)


def kelvin(k):
    """Suhu warna (K) -> RGB linear (perkiraan Tanner Helland), dinormalisasi supaya kanal terbesar = 1."""
    t = k / 100.0
    r = 255 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    c = [max(0, min(255, v)) / 255 for v in (r, g, b)]
    lin = [v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    m = max(lin) or 1
    return tuple(v / m for v in lin)


def warna_cahaya(w):
    """'2700K', 2700, '#ff3355' atau [r,g,b] -> rgb linear."""
    if isinstance(w, (int, float)):
        return kelvin(w)
    if isinstance(w, str) and w.upper().endswith("K"):
        return kelvin(float(w[:-1]))
    if isinstance(w, str):
        return hex_lin(w)[:3]
    return tuple(w[:3])


def ease(nama, u):
    u = 0.0 if u < 0 else (1.0 if u > 1 else u)
    if nama == "linear":
        return u
    if nama == "masuk":  # mulai pelan, makin cepat (jatuh, ancang-ancang ke pukulan)
        return u * u * u
    if nama == "keluar":  # cepat lalu melambat
        return 1 - (1 - u) ** 3
    if nama == "cepat":  # sangat cepat lalu mengendap (pukulan, toleh kaget)
        return 1 - (1 - u) ** 5
    if nama == "pantul":  # lewat sedikit lalu kembali (overshoot)
        c1 = 1.9; c3 = c1 + 1
        return 1 + c3 * (u - 1) ** 3 + c1 * (u - 1) ** 2
    if nama == "konstan":
        return 1.0 if u >= 1 else 0.0
    if nama == "elastis":
        if u in (0.0, 1.0):
            return u
        return 2 ** (-10 * u) * math.sin((u * 10 - 0.75) * (2 * math.pi) / 3) + 1
    return -(math.cos(math.pi * u) - 1) / 2  # "halus" (default): sinus masuk-keluar


class Derau:
    """Derau halus deterministik (jumlah sinus) dalam [-1, 1]."""

    def __init__(self, seed, frek=0.35, oktaf=3):
        r = random.Random(seed)
        self.p = [(frek * (1.9 ** i) * r.uniform(0.8, 1.25), r.uniform(0, 6.283), 0.55 ** i) for i in range(oktaf)]
        self.tot = sum(a for _, _, a in self.p)

    def __call__(self, t):
        return sum(a * math.sin(6.283185 * f * t + ph) for f, ph, a in self.p) / self.tot


def lerp(a, b, w):
    return [x + (y - x) * w for x, y in zip(a, b)]


# ════════════════════════════ fcurve (kunci massal) ════════════════════════════
def _fcurve(idb, path, idx):
    ad = idb.animation_data
    act = ad.action
    if anim_utils is not None and hasattr(act, "layers") and hasattr(anim_utils, "action_get_channelbag_for_slot"):
        cb = anim_utils.action_get_channelbag_for_slot(act, ad.action_slot)
        fc = cb.fcurves.find(path, index=idx)
        if fc is None:
            fc = cb.fcurves.new(path, index=idx)
        return fc
    fc = act.fcurves.find(path, index=idx)
    return fc or act.fcurves.new(path, index=idx)


def kunci_seri(idb, path, idx, frames, vals, interp="LINEAR"):
    """Pasang banyak keyframe sekaligus (cepat). vals angka; untuk bool pakai 0/1 dan interp CONSTANT."""
    if not frames:
        return
    if idx < 0:
        idb.keyframe_insert(data_path=path, frame=frames[0])
        idx = 0
    else:
        idb.keyframe_insert(data_path=path, index=idx, frame=frames[0])
    fc = _fcurve(idb, path, idx)
    kp = fc.keyframe_points
    try:
        kp.clear()
    except Exception:
        while len(kp):
            kp.remove(kp[0], fast=True)
    kp.add(len(frames))
    co = []
    for f, v in zip(frames, vals):
        co += [float(f), float(v)]
    kp.foreach_set("co", co)
    for k in kp:
        k.interpolation = interp
    fc.extrapolation = "CONSTANT"
    fc.update()


def kunci_bool(idb, path, perubahan):
    """perubahan: [(frame, True/False)] -> keyframe konstan (contoh hide_render)."""
    if not perubahan:
        return
    perubahan = sorted(perubahan)
    bersih = []
    for f, v in perubahan:
        if bersih and bersih[-1][0] == f:
            bersih[-1] = (f, v)
        elif not bersih or bersih[-1][1] != v:
            bersih.append((f, v))
    kunci_seri(idb, path, -1, [f for f, _ in bersih], [1.0 if v else 0.0 for _, v in bersih], "CONSTANT")


# ════════════════════════════ koleksi & objek ════════════════════════════
KOL = {}


def koleksi(nama):
    if nama not in KOL:
        c = bpy.data.collections.new(nama)
        bpy.context.scene.collection.children.link(c)
        KOL[nama] = c
    return KOL[nama]


def objek(nama, data=None, kol="Set"):
    ob = bpy.data.objects.new(nama, data)
    koleksi(kol).objects.link(ob)
    return ob


def kosong(nama, loc=(0, 0, 0), parent=None, kol="Tokoh", ukuran=0.1):
    e = objek(nama, None, kol)
    e.empty_display_size = ukuran
    e.empty_display_type = "PLAIN_AXES"
    e.rotation_mode = "XYZ"
    if parent:
        e.parent = parent
    e.location = loc
    return e


# ════════════════════════════ bahan (material) ════════════════════════════
BAHAN = {}


def _nt(mat):
    try:
        if not mat.use_nodes:
            mat.use_nodes = True
    except Exception:
        pass
    return mat.node_tree


def _in(node, *nama):
    for n in nama:
        s = node.inputs.get(n)
        if s is not None:
            return s
    return None


def _set(node, nama, nilai):
    s = _in(node, *([nama] if isinstance(nama, str) else nama))
    if s is not None:
        try:
            s.default_value = nilai
        except Exception:
            pass
    return s


class NB:
    """Pembantu membuat node shader."""

    def __init__(self, mat):
        self.nt = _nt(mat)
        self.N = self.nt.nodes
        self.L = self.nt.links
        self.p = self.N.get("Principled BSDF")
        self.out = self.N.get("Material Output")
        self._koord = None
        self._tc = self._geo = self._acak = None

    def ln(self, a, b):
        self.L.new(a, b)

    def koord(self, skala=1.0):
        if self._koord is None:
            self._koord = self.tc().outputs["Object"]
        if skala == 1.0:
            return self._koord
        mp = self.N.new("ShaderNodeVectorMath"); mp.operation = "SCALE"
        self.ln(self._koord, mp.inputs[0]); _set(mp, "Scale", skala)
        return mp.outputs[0]

    def derau(self, skala, detail=4.0, kasar=0.55, vec=None, distorsi=0.0):
        nd = self.N.new("ShaderNodeTexNoise")
        _set(nd, "Scale", skala); _set(nd, "Detail", detail); _set(nd, "Roughness", kasar); _set(nd, "Distortion", distorsi)
        self.ln(vec or self.koord(), nd.inputs["Vector"])
        return nd

    def ramp(self, fac, stops):
        cr = self.N.new("ShaderNodeValToRGB")
        el = cr.color_ramp.elements
        el[0].position, el[0].color = stops[0][0], stops[0][1]
        el[1].position, el[1].color = stops[-1][0], stops[-1][1]
        for pos, col in stops[1:-1]:
            e = el.new(pos); e.color = col
        self.ln(fac, cr.inputs["Fac"])
        return cr

    def campur(self, fac, a, b):
        mx = self.N.new("ShaderNodeMix"); mx.data_type = "RGBA"
        ins = [s for s in mx.inputs if s.enabled]
        outs = [s for s in mx.outputs if s.enabled]
        for sok, v in ((ins[0], fac), (ins[1], a), (ins[2], b)):
            if hasattr(v, "is_output"):
                self.ln(v, sok)
            else:
                sok.default_value = v
        return outs[0]

    def mat_op(self, op, a, b=0.0):
        m = self.N.new("ShaderNodeMath"); m.operation = op
        for sok, v in ((m.inputs[0], a), (m.inputs[1], b)):
            if hasattr(v, "is_output"):
                self.ln(v, sok)
            else:
                sok.default_value = v
        return m.outputs[0]

    def bump(self, tinggi, kuat=0.3, jarak=0.02):
        b = self.N.new("ShaderNodeBump")
        _set(b, "Strength", kuat); _set(b, "Distance", jarak)
        self.ln(tinggi, b.inputs["Height"])
        self.ln(b.outputs["Normal"], self.p.inputs["Normal"])
        return b

    def dasar(self, warna=None, kasar=None, logam=None, spek=None):
        if warna is not None:
            if hasattr(warna, "is_output"):
                self.ln(warna, self.p.inputs["Base Color"])
            else:
                self.p.inputs["Base Color"].default_value = warna
        if kasar is not None:
            if hasattr(kasar, "is_output"):
                self.ln(kasar, self.p.inputs["Roughness"])
            else:
                self.p.inputs["Roughness"].default_value = kasar
        if logam is not None:
            self.p.inputs["Metallic"].default_value = logam
        if spek is not None:
            _set(self.p, ("Specular IOR Level", "Specular"), spek)

    # ── pembantu tambahan (Des 2026: bahan realistis) ──
    def tc(self):
        if self._tc is None:
            self._tc = self.N.new("ShaderNodeTexCoord")
        return self._tc

    def normal_obj(self):
        return self.tc().outputs["Normal"]

    def dunia(self):
        """Posisi dunia (meter): kotor dekat tanah, debu bodi mobil."""
        if self._geo is None:
            self._geo = self.N.new("ShaderNodeNewGeometry")
        return self._geo.outputs["Position"]

    def acak(self):
        """Nilai acak per objek (Object Info > Random): benda kembar tidak identik."""
        if self._acak is None:
            self._acak = self.N.new("ShaderNodeObjectInfo").outputs["Random"]
        return self._acak

    def atribut(self, nama):
        at = self.N.new("ShaderNodeAttribute"); at.attribute_type = "GEOMETRY"; at.attribute_name = nama
        return at.outputs["Fac"]

    def isi(self, sok, v):
        if hasattr(v, "is_output"):
            self.ln(v, sok)
        elif isinstance(v, (tuple, list)) and getattr(sok, "type", "") in ("RGBA", "VECTOR") and len(v) != len(sok.default_value):
            sok.default_value = tuple(v[:len(sok.default_value)]) + (1.0,) * (len(sok.default_value) - len(v))
        else:
            sok.default_value = v

    def m(self, op, a, b=0.0, klem=False):
        n = self.N.new("ShaderNodeMath"); n.operation = op; n.use_clamp = klem
        self.isi(n.inputs[0], a); self.isi(n.inputs[1], b)
        return n.outputs[0]

    def vm(self, op, a, b=None, skala=None):
        n = self.N.new("ShaderNodeVectorMath"); n.operation = op
        self.isi(n.inputs[0], a)
        if b is not None:
            self.isi(n.inputs[1], b)
        if skala is not None:
            for s_ in n.inputs:
                if s_.name == "Scale":
                    s_.default_value = skala
        return n.outputs["Vector"] if "Vector" in n.outputs else n.outputs[0]

    def xyz(self, vec):
        s = self.N.new("ShaderNodeSeparateXYZ"); self.ln(vec, s.inputs[0])
        return s.outputs

    def vek(self, x, y, z):
        c = self.N.new("ShaderNodeCombineXYZ")
        for sok, v in zip(c.inputs, (x, y, z)):
            self.isi(sok, v)
        return c.outputs[0]

    def peta(self, nilai, a, b, c=0.0, d=1.0, halus=True):
        """Map Range terklem (smoothstep): nilai a..b -> c..d."""
        mr = self.N.new("ShaderNodeMapRange"); mr.clamp = True
        mr.interpolation_type = "SMOOTHSTEP" if halus else "LINEAR"
        ins = {s_.identifier: s_ for s_ in mr.inputs}
        for k, v in (("Value", nilai), ("From Min", a), ("From Max", b), ("To Min", c), ("To Max", d)):
            self.isi(ins[k], v)
        return mr.outputs["Result"]

    def pita(self, nilai, pusat, setengah, lembut):
        """1 di |nilai - pusat| < setengah (tepi lembut)."""
        dd = self.m("ABSOLUTE", self.m("SUBTRACT", nilai, pusat))
        return self.peta(dd, setengah - lembut, setengah, 1.0, 0.0)

    def muka(self, sumbu, tanda):
        """1 di muka balok yang normal objeknya menghadap +/- sumbu."""
        k = {"x": 0, "y": 1, "z": 2}[sumbu]
        n = self.xyz(self.normal_obj())[k]
        return self.peta(n, 0.35, 0.65, 0.0, 1.0) if tanda > 0 else self.peta(n, -0.65, -0.35, 1.0, 0.0)

    def hsv(self, warna, h=0.5, s=1.0, v=1.0):
        n = self.N.new("ShaderNodeHueSaturation")
        ins = {s_.identifier: s_ for s_ in n.inputs}
        self.isi(ins["Hue"], h); self.isi(ins["Saturation"], s); self.isi(ins["Value"], v)
        ins["Fac"].default_value = 1.0
        self.isi(ins["Color"], warna)
        return n.outputs["Color"]

    def voronoi(self, skala, fitur="F1", vec=None, acak=1.0, dim="3D"):
        n = self.N.new("ShaderNodeTexVoronoi"); n.feature = fitur; n.voronoi_dimensions = dim
        _set(n, "Scale", skala); _set(n, "Randomness", acak)
        self.ln(vec if vec is not None else self.koord(), n.inputs["Vector"])
        return n

    def gelombang(self, skala, arah="X", distorsi=0.0, detail=0.0, vec=None, profil="SIN"):
        n = self.N.new("ShaderNodeTexWave"); n.wave_type = "BANDS"; n.bands_direction = arah; n.wave_profile = profil
        _set(n, "Scale", skala); _set(n, "Distortion", distorsi); _set(n, "Detail", detail)
        self.ln(vec if vec is not None else self.koord(), n.inputs["Vector"])
        return n

    def bata_node(self, vec, lebar, tinggi, mortar=0.0, halus=0.0, c1=(0, 0, 0, 1), c2=(1, 1, 1, 1), cm=(0, 0, 0, 1), offset=0.5, frek=2):
        """Brick Texture dalam meter. Dengan c1 hitam, c2 putih, mortar 0: Color = nilai acak per bata (0..1)."""
        n = self.N.new("ShaderNodeTexBrick")
        n.offset = offset; n.offset_frequency = frek
        _set(n, "Scale", 1.0); _set(n, "Mortar Size", mortar); _set(n, "Mortar Smooth", halus); _set(n, "Bias", 0.0)
        _set(n, "Brick Width", lebar); _set(n, "Row Height", tinggi)
        self.isi(n.inputs["Color1"], c1); self.isi(n.inputs["Color2"], c2); self.isi(n.inputs["Mortar"], cm)
        self.ln(vec, n.inputs["Vector"])
        return n

    def bump2(self, tinggi, kuat, jarak, normal=None):
        """Bump yang bisa dirantai (bentuk besar -> serpih -> pori)."""
        b = self.N.new("ShaderNodeBump"); _set(b, "Strength", kuat); _set(b, "Distance", jarak)
        self.ln(tinggi, b.inputs["Height"])
        if normal is not None:
            self.ln(normal, b.inputs["Normal"])
        return b.outputs["Normal"]

    def pasang_normal(self, n):
        self.ln(n, self.p.inputs["Normal"])

    def variasi(self, warna, kuat=0.08, skala=0.6, obj=0.0, vec=None):
        """Variasi warna halus (derau besar) + per objek (rona & terang)."""
        d = self.derau(skala, 3, 0.55, vec=vec)
        v = self.m("ADD", 1.0 - kuat, self.m("MULTIPLY", d.outputs["Fac"], 2 * kuat))
        h = 0.5
        if obj > 0:
            r = self.acak()
            v = self.m("MULTIPLY", v, self.m("ADD", 1.0 - obj, self.m("MULTIPLY", r, 2 * obj)))
            h = self.m("ADD", 0.5 - obj * 0.12, self.m("MULTIPLY", r, obj * 0.24))
        return self.hsv(warna, h, 1.0, v)


def _gelap(c, f):
    return (c[0] * f, c[1] * f, c[2] * f, 1.0)


def bahan(jenis, warna="#808080", **o):
    """Bahan prosedural (tanpa file gambar). jenis: plastik kayu papan bata beton aspal logam karat kain kulit kaca
    kaca_murah cairan emisi plester kertas uang karet gelap sinar lilin."""
    kunci = (jenis, warna, repr(sorted(o.items())))
    if kunci in BAHAN:
        return BAHAN[kunci]
    m = bpy.data.materials.new(f"{jenis}_{warna}")
    B = NB(m)
    c = hex_lin(warna) if isinstance(warna, str) else tuple(warna)
    try:
        _resep(jenis, B, c, o, m)
    except Exception as ex:  # resep gagal di versi Blender tertentu -> bahan polos
        log(f"[bahan] {jenis} dilewati ({ex}); dipakai warna polos")
        B.dasar(c, 0.6)
    BAHAN[kunci] = m
    if jenis == "jendela" and not o.get("siang"):
        JENDELA_ASAL[m.name] = (warna, dict(o))
    return m


JENDELA_ASAL = {}


def _resep(jenis, B, c, o, m):
    f = RESEP_BARU.get(jenis)
    if f is None or jenis in os.environ.get("BAHAN_LAMA", "").split(","):  # BAHAN_LAMA=bata,aspal: resep lama (uji/profil)
        return _resep_lama(jenis, B, c, o, m)
    return f(B, c, o, jenis)


def _resep_lama(jenis, B, c, o, m):
    p = B.p
    if jenis == "plastik":  # plastik licin khas avatar Roblox
        B.dasar(c, o.get("kasar", 0.36), 0.0, 0.5)
        _set(p, "Coat Weight", 0.12); _set(p, "Coat Roughness", 0.25)
        d = B.derau(40, 2, 0.5)
        B.bump(d.outputs["Fac"], 0.02, 0.002)
    elif jenis in ("kayu", "papan"):
        v = B.koord()
        if jenis == "papan":  # lantai papan: bata panjang + serat
            br = B.N.new("ShaderNodeTexBrick")
            _set(br, "Scale", 1.0); _set(br, "Mortar Size", 0.004); _set(br, "Brick Width", 1.6); _set(br, "Row Height", 0.18)
            _set(br, "Color1", _gelap(c, 1.15)); _set(br, "Color2", _gelap(c, 0.78)); _set(br, "Mortar", _gelap(c, 0.25))
            _set(br, "Bias", 0.0)
            B.ln(v, br.inputs["Vector"])
            dasar_w, nat = br.outputs["Color"], br.outputs["Fac"]
        else:
            dasar_w, nat = c, None
        sk = o.get("skala", 1.0)
        w = B.N.new("ShaderNodeTexWave"); w.wave_type = "BANDS"
        _set(w, "Scale", 3.0 * sk); _set(w, "Distortion", 6.0); _set(w, "Detail", 3.0); _set(w, "Detail Scale", 1.5)
        mp = B.N.new("ShaderNodeMapping"); _set(mp, "Scale", (1.0, 7.0, 1.0))
        B.ln(v, mp.inputs["Vector"]); B.ln(mp.outputs[0], w.inputs["Vector"])
        serat = B.ramp(w.outputs["Fac"], [(0.0, _gelap(c, 0.62)), (0.55, _gelap(c, 1.0)), (1.0, _gelap(c, 1.25))])
        warna = B.campur(0.45, dasar_w, serat.outputs["Color"]) if nat is not None else serat.outputs["Color"]
        d = B.derau(1.2, 3, 0.6)
        warna = B.campur(B.mat_op("MULTIPLY", d.outputs["Fac"], 0.35), warna, _gelap(c, 0.55))
        kas = B.ramp(d.outputs["Fac"], [(0.3, (0.45,) * 3 + (1,)), (0.7, (0.72,) * 3 + (1,))])
        B.dasar(warna, kas.outputs["Color"], 0.0, 0.4)
        h = B.mat_op("ADD", w.outputs["Fac"], B.mat_op("MULTIPLY", nat, 3.0) if nat is not None else 0.0)
        B.bump(h, 0.12, 0.01)
    elif jenis == "bata":
        v = B.koord()
        br = B.N.new("ShaderNodeTexBrick")
        _set(br, "Scale", 1.0); _set(br, "Mortar Size", 0.012); _set(br, "Brick Width", 0.24); _set(br, "Row Height", 0.075)
        _set(br, "Mortar Smooth", 0.2)
        _set(br, "Color1", _gelap(c, 1.1)); _set(br, "Color2", _gelap(c, 0.7)); _set(br, "Mortar", (0.18, 0.17, 0.16, 1))
        # bata pada dinding vertikal: pakai x+y sebagai sumbu horizontal, z vertikal
        sep = B.N.new("ShaderNodeSeparateXYZ"); B.ln(v, sep.inputs[0])
        gab = B.N.new("ShaderNodeCombineXYZ")
        hz = B.mat_op("ADD", sep.outputs[0], sep.outputs[1])
        B.ln(hz, gab.inputs[0]); B.ln(sep.outputs[2], gab.inputs[1])
        B.ln(gab.outputs[0], br.inputs["Vector"])
        d = B.derau(3.0, 4, 0.6)
        kotor = B.mat_op("MULTIPLY", d.outputs["Fac"], 0.45)
        warna = B.campur(kotor, br.outputs["Color"], _gelap(c, 0.35))
        B.dasar(warna, 0.88, 0.0, 0.3)
        B.bump(B.mat_op("ADD", B.mat_op("SUBTRACT", 1.0, br.outputs["Fac"]), B.mat_op("MULTIPLY", d.outputs["Fac"], 0.3)), 0.35, 0.02)
    elif jenis in ("beton", "aspal", "plester"):
        sk = {"beton": 1.6, "aspal": 6.0, "plester": 0.9}[jenis]
        d1 = B.derau(sk, 6, 0.62)
        d2 = B.derau(0.35, 3, 0.5)
        warna = B.campur(B.mat_op("MULTIPLY", d1.outputs["Fac"], 0.5), _gelap(c, 1.12), _gelap(c, 0.7))
        warna = B.campur(B.mat_op("MULTIPLY", d2.outputs["Fac"], 0.5), warna, _gelap(c, 0.5))
        basah = o.get("basah", 0.0)
        kas_dasar = 0.85 if jenis != "aspal" else 0.72
        if basah > 0:  # genangan: kasar turun drastis di bercak besar
            gen = B.derau(0.22, 2, 0.4)
            mask = B.ramp(gen.outputs["Fac"], [(0.63 - 0.1 * basah, (0, 0, 0, 1)), (0.67 - 0.1 * basah, (1, 1, 1, 1))])
            kas = B.campur(mask.outputs["Color"], (kas_dasar,) * 3 + (1,), (0.03,) * 3 + (1,))
            warna = B.campur(B.mat_op("MULTIPLY", mask.outputs["Color"], 0.55), warna, _gelap(c, 0.25))
            B.dasar(warna, kas, 0.0, 0.5)
            tinggi = B.mat_op("MULTIPLY", d1.outputs["Fac"], B.mat_op("SUBTRACT", 1.0, mask.outputs["Color"]))
        else:
            B.dasar(warna, kas_dasar, 0.0, 0.35)
            tinggi = d1.outputs["Fac"]
        B.bump(tinggi, 0.25 if jenis != "plester" else 0.1, 0.01)
    elif jenis in ("logam", "karat"):
        d = B.derau(8, 4, 0.6)
        gores = B.N.new("ShaderNodeTexNoise"); _set(gores, "Scale", 60); _set(gores, "Detail", 2)
        mp = B.N.new("ShaderNodeMapping"); _set(mp, "Scale", (1, 25, 1)); B.ln(B.koord(), mp.inputs[0]); B.ln(mp.outputs[0], gores.inputs[0])
        kas = B.ramp(gores.outputs["Fac"], [(0.35, (o.get("kasar", 0.3),) * 3 + (1,)), (0.75, (o.get("kasar", 0.3) + 0.25,) * 3 + (1,))])
        B.dasar(c, kas.outputs["Color"], 1.0, 0.5)
        if jenis == "karat":
            kr = B.derau(2.5, 5, 0.65)
            mask = B.ramp(kr.outputs["Fac"], [(0.45, (0, 0, 0, 1)), (0.6, (1, 1, 1, 1))])
            warna = B.campur(mask.outputs["Color"], c, hex_lin("#5a2a12"))
            B.dasar(warna, B.campur(mask.outputs["Color"], kas.outputs["Color"], (0.9, 0.9, 0.9, 1)))
            mlog = B.mat_op("SUBTRACT", 1.0, mask.outputs["Color"]); B.ln(mlog, p.inputs["Metallic"])
            B.bump(kr.outputs["Fac"], 0.3, 0.01)
        else:
            B.bump(d.outputs["Fac"], 0.05, 0.005)
    elif jenis == "cat":  # cat/enamel (kap lampu, loker, mobil)
        B.dasar(c, o.get("kasar", 0.35), 0.0, 0.5)
        _set(p, "Coat Weight", 0.3)
        d = B.derau(5, 4, 0.6)
        B.bump(d.outputs["Fac"], 0.04, 0.004)
    elif jenis in ("kain", "kulit"):
        d = B.derau(80 if jenis == "kain" else 25, 3, 0.6)
        warna = B.campur(B.mat_op("MULTIPLY", d.outputs["Fac"], 0.3), c, _gelap(c, 0.6))
        B.dasar(warna, 0.92 if jenis == "kain" else 0.45, 0.0, 0.3)
        if jenis == "kain":
            _set(p, "Sheen Weight", 0.4)
        B.bump(d.outputs["Fac"], 0.15, 0.003)
    elif jenis == "kaca":
        B.dasar(c, 0.04, 0.0, 0.5)
        _set(p, "Transmission Weight", 1.0); _set(p, "IOR", 1.45)
    elif jenis == "kaca_murah":  # mirip kaca tanpa transmisi (jauh lebih cepat di CPU)
        B.dasar(_gelap(c, 0.6), 0.06, 0.0, 0.8)
        _set(p, "Coat Weight", 1.0); _set(p, "Coat Roughness", 0.02)
        _set(p, "Emission Color", c); _set(p, "Emission Strength", o.get("pendar", 0.15))
    elif jenis == "cairan":  # darah / tinta: gelap, sangat mengilap
        B.dasar(c, 0.04, 0.0, 0.9)
        _set(p, "Coat Weight", 1.0); _set(p, "Coat Roughness", 0.01)
    elif jenis == "emisi":
        e = B.N.new("ShaderNodeEmission")
        e.inputs["Color"].default_value = c
        e.inputs["Strength"].default_value = o.get("kuat", 5.0)
        B.ln(e.outputs[0], B.out.inputs["Surface"])
    elif jenis == "lilin":
        B.dasar(c, 0.5, 0.0, 0.4)
        _set(p, "Subsurface Weight", 0.6); _set(p, "Subsurface Radius", (0.05, 0.03, 0.02))
    elif jenis == "kertas":
        d = B.derau(30, 2, 0.5)
        B.dasar(c, 0.75, 0.0, 0.3)
        B.bump(d.outputs["Fac"], 0.05, 0.002)
    elif jenis == "karet":
        B.dasar(c, 0.8, 0.0, 0.3)
    elif jenis == "gelap":
        B.dasar(c, o.get("kasar", 0.25), 0.0, 0.5)
    elif jenis == "sinar":  # berkas cahaya palsu (pengganti kabut volumetrik yang mahal)
        e = B.N.new("ShaderNodeEmission"); e.inputs["Color"].default_value = c; e.inputs["Strength"].default_value = o.get("kuat", 1.0)
        tr = B.N.new("ShaderNodeBsdfTransparent")
        gen = B.N.new("ShaderNodeTexCoord")
        sep = B.N.new("ShaderNodeSeparateXYZ"); B.ln(gen.outputs["Generated"], sep.inputs[0])
        # memudar ke arah ujung (z generated 1 = pangkal di lampu, 0 = ujung)
        jatuh = B.mat_op("POWER", sep.outputs[2], 1.6)
        lw = B.N.new("ShaderNodeLayerWeight"); _set(lw, "Blend", 0.35)
        tepi = B.mat_op("SUBTRACT", 1.0, lw.outputs["Facing"])
        tepi = B.mat_op("POWER", tepi, 2.2)
        dr = B.derau(1.5, 2, 0.5)
        fac = B.mat_op("MULTIPLY", B.mat_op("MULTIPLY", jatuh, tepi), B.mat_op("ADD", 0.55, B.mat_op("MULTIPLY", dr.outputs["Fac"], 0.7)))
        fac = B.mat_op("MULTIPLY", fac, o.get("pekat", 0.35))
        lp = B.N.new("ShaderNodeLightPath")
        fac = B.mat_op("MULTIPLY", fac, lp.outputs["Is Camera Ray"])
        fac = B.mat_op("MINIMUM", fac, 1.0)
        ms = B.N.new("ShaderNodeMixShader")
        B.ln(fac, ms.inputs[0]); B.ln(tr.outputs[0], ms.inputs[1]); B.ln(e.outputs[0], ms.inputs[2])
        B.ln(ms.outputs[0], B.out.inputs["Surface"])
        try:
            m.surface_render_method = "BLENDED"
        except Exception:
            pass
    else:  # umum
        B.dasar(c, o.get("kasar", 0.6), 0.0, 0.4)


def bahan_gambar(path, kasar=0.45):
    """Bahan stiker transparan dari PNG (wajah)."""
    k = ("gambar", path)
    if k in BAHAN:
        return BAHAN[k]
    m = bpy.data.materials.new(os.path.basename(path))
    B = NB(m)
    img = bpy.data.images.load(path, check_existing=True)
    tx = B.N.new("ShaderNodeTexImage"); tx.image = img; tx.interpolation = "Linear"; tx.extension = "CLIP"
    uv = B.N.new("ShaderNodeTexCoord"); B.ln(uv.outputs["UV"], tx.inputs["Vector"])
    B.ln(tx.outputs["Color"], B.p.inputs["Base Color"])
    B.ln(tx.outputs["Alpha"], B.p.inputs["Alpha"])
    B.dasar(None, kasar, 0.0, 0.3)
    try:
        m.surface_render_method = "DITHERED"
    except Exception:
        pass
    BAHAN[k] = m
    return m


# ════════════════════════════ bahan realistis (Des 2026) ════════════════════════════
# Riset: referensi/tekstur-model.md. Prinsip: variasi warna & kilap multi-skala, kotor di tempat yang masuk akal
# (bawah dinding, noda air, debu bodi mobil), bump berlapis (bentuk besar -> serpih -> pori), ukuran dunia nyata (meter).
# Tanpa node Bevel/AO (mahal di CPU). Tekstur CC0 opsional (mode PC): aset/tekstur/<jenis>/ atau --tekstur <folder>.

TEKSTUR_CC0 = {"dir": None}
CC0_JENIS = ("bata", "beton", "aspal", "plester", "papan", "kayu")
CC0_UKURAN = {"bata": 2.0, "beton": 2.0, "aspal": 3.0, "plester": 2.0, "papan": 2.0, "kayu": 1.0}


def _campur_warna(a, b, t):
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(3)) + (1.0,)


def _cari_cc0(jenis):
    """Peta tekstur CC0 (Poly Haven / ambientCG) di <dir>/<jenis>/: warna, kasar, tinggi. None kalau tidak ada."""
    akar = TEKSTUR_CC0.get("dir")
    if not akar or jenis not in CC0_JENIS:
        return None
    d = os.path.join(akar, jenis)
    if not os.path.isdir(d):
        return None
    peta = {}
    for f in sorted(os.listdir(d)):
        fl = f.lower()
        if not fl.endswith((".jpg", ".jpeg", ".png", ".exr", ".tif", ".tiff")):
            continue
        p = os.path.join(d, f)
        if any(k in fl for k in ("_diff", "diffuse", "_color", "albedo", "basecolor", "base_color", "_col_")):
            peta.setdefault("warna", p)
        elif "rough" in fl:
            peta.setdefault("kasar", p)
        elif any(k in fl for k in ("_disp", "displacement", "height")):
            peta.setdefault("tinggi", p)
    if "warna" not in peta:
        return None
    ukuran = CC0_UKURAN.get(jenis, 2.0)
    info = os.path.join(d, "info.json")
    if os.path.exists(info):
        try:
            ukuran = float(json.load(open(info, encoding="utf-8")).get("ukuran_m", ukuran))
        except Exception:
            pass
    peta["ukuran"] = ukuran
    return peta


def _dasar_cc0(B, peta):
    """Warna/kasar/tinggi dari gambar CC0, proyeksi kotak di koordinat objek (tanpa UV), skala dunia nyata."""
    vec = B.vm("SCALE", B.koord(), None, skala=1.0 / peta["ukuran"])

    def gambar(path, warna):
        tx = B.N.new("ShaderNodeTexImage")
        tx.image = bpy.data.images.load(path, check_existing=True)
        if not warna:
            try:
                tx.image.colorspace_settings.name = "Non-Color"
            except Exception:
                pass
        tx.projection = "BOX"
        tx.projection_blend = 0.2
        B.ln(vec, tx.inputs["Vector"])
        return tx

    warna = gambar(peta["warna"], True).outputs["Color"]
    kasar = gambar(peta["kasar"], False).outputs["Color"] if peta.get("kasar") else None
    tinggi = gambar(peta["tinggi"], False).outputs["Color"] if peta.get("tinggi") else None
    return warna, kasar, tinggi


def _kotor_dinding(B, warna, kuat=1.0, tanah=0.9):
    """Belang cuaca besar, noda air yang turun, cipratan tanah di kaki dinding (koordinat dunia)."""
    if kuat <= 0:
        return warna
    pos = B.dunia()
    W = B.xyz(pos)
    bes = B.derau(0.35, 3, 0.55, vec=pos)
    warna = B.hsv(warna, 0.5, 1.0, B.m("ADD", 1.0 - 0.12 * kuat, B.m("MULTIPLY", bes.outputs["Fac"], 0.24 * kuat)))
    gar = B.derau(1.0, 2, 0.6, vec=B.vm("MULTIPLY", pos, (2.5, 2.5, 0.18)))
    noda = B.ramp(gar.outputs["Fac"], [(0.52, (0, 0, 0, 1)), (0.76, (1, 1, 1, 1))])
    warna = B.campur(B.m("MULTIPLY", noda.outputs["Color"], 0.2 * kuat), warna, hex_lin("#2A241E"))
    if tanah > 0:
        dz = B.derau(3, 1, 0.6, vec=pos)
        zz = B.m("SUBTRACT", W[2], B.m("MULTIPLY", dz.outputs["Fac"], 0.35 * tanah))
        bawah = B.peta(zz, 0.0, tanah, 1.0, 0.0)
        warna = B.campur(B.m("MULTIPLY", bawah, 0.42 * kuat), warna, hex_lin("#3A3027"))
    return warna


def _basah(B, warna, kasar, tinggi, c, basah):
    """Genangan: bercak besar yang kasarnya turun drastis dan warnanya menggelap (aspal/beton basah)."""
    if basah <= 0:
        return warna, kasar, tinggi
    gen = B.derau(0.22, 2, 0.4)
    mask = B.ramp(gen.outputs["Fac"], [(0.63 - 0.1 * basah, (0, 0, 0, 1)), (0.67 - 0.1 * basah, (1, 1, 1, 1))]).outputs["Color"]
    lembap = B.m("MULTIPLY", basah, 0.35)  # seluruh permukaan sedikit lebih gelap & licin saat basah
    kasar = B.m("SUBTRACT", kasar, lembap, klem=True)
    kasar = B.campur(mask, kasar, (0.03,) * 3 + (1,))
    warna = B.campur(B.m("ADD", B.m("MULTIPLY", mask, 0.55), B.m("MULTIPLY", basah, 0.15)), warna, _gelap(c, 0.25))
    tinggi = B.m("MULTIPLY", tinggi, B.m("SUBTRACT", 1.0, mask))
    return warna, kasar, tinggi


def _r_plastik(B, c, o, jenis):
    """Plastik avatar: kilap tak rata (sidik jari/noda), lapisan bening tipis, benjolan cetakan sangat halus."""
    p = B.p
    r0 = float(o.get("kasar", 0.36))
    noda = B.derau(9, 3, 0.6)
    kas = B.m("ADD", r0 - 0.07, B.m("MULTIPLY", noda.outputs["Fac"], 0.14), klem=True)
    B.dasar(c, kas, 0.0, 0.5)
    _set(p, "Coat Weight", float(o.get("coat", 0.2))); _set(p, "Coat Roughness", 0.12)
    mikro = B.derau(260, 2, 0.5)
    B.pasang_normal(B.bump2(mikro.outputs["Fac"], 0.03, 0.0008))


def _r_kayu(B, c, o, jenis):
    """Kayu berserat; papan = lantai bilah dengan rona acak per bilah dan celah gelap; pernis opsional."""
    p = B.p
    v = B.koord()
    peta = _cari_cc0(jenis)
    sk = o.get("skala", 1.0)
    nat, acak = None, None
    if peta:
        warna, kas, tinggi = _dasar_cc0(B, peta)
        kas = kas or 0.55
        tinggi = tinggi or B.derau(8, 3, 0.5).outputs["Fac"]
    else:
        if jenis == "papan":
            P = B.xyz(v)
            vb = B.vek(P[0], P[1], 0.0)
            br = B.bata_node(vb, 1.6, 0.18, 0.004, 0.0, (0, 0, 0, 1), (1, 1, 1, 1), (0, 0, 0, 1))
            nat, acak = br.outputs["Fac"], br.outputs["Color"]
        w = B.N.new("ShaderNodeTexWave"); w.wave_type = "BANDS"
        _set(w, "Scale", 3.0 * sk); _set(w, "Distortion", 6.0); _set(w, "Detail", 2.0); _set(w, "Detail Scale", 1.5)
        mp = B.N.new("ShaderNodeMapping"); _set(mp, "Scale", (1.0, 7.0, 1.0))
        B.ln(v, mp.inputs["Vector"]); B.ln(mp.outputs[0], w.inputs["Vector"])
        serat = B.ramp(w.outputs["Fac"], [(0.0, _gelap(c, 0.62)), (0.55, _gelap(c, 1.0)), (1.0, _gelap(c, 1.25))])
        warna = serat.outputs["Color"]
        if acak is not None:  # rona per bilah: tiap papan dari pohon/potongan berbeda
            warna = B.hsv(warna, B.m("ADD", 0.49, B.m("MULTIPLY", acak, 0.02)), 1.0, B.m("ADD", 0.8, B.m("MULTIPLY", acak, 0.4)))
        d = B.derau(1.2, 3, 0.6)
        warna = B.campur(B.m("MULTIPLY", d.outputs["Fac"], 0.35), warna, _gelap(c, 0.55))
        warna = B.variasi(warna, 0.04, 0.8, obj=0.06)
        if nat is not None:
            warna = B.campur(B.m("MULTIPLY", nat, 0.85), warna, _gelap(c, 0.18))
        kas = B.ramp(d.outputs["Fac"], [(0.3, (0.42,) * 3 + (1,)), (0.7, (0.7,) * 3 + (1,))]).outputs["Color"]
        tinggi = B.m("ADD", w.outputs["Fac"], B.m("MULTIPLY", B.m("SUBTRACT", 1.0, nat), 3.0) if nat is not None else 0.0)
    B.dasar(warna, kas, 0.0, 0.4)
    if o.get("pernis", jenis == "kayu"):
        _set(p, "Coat Weight", 0.25); _set(p, "Coat Roughness", 0.18)
    B.pasang_normal(B.bump2(tinggi, 0.12, 0.01))


def _r_bata(B, c, o, jenis):
    """Bata: palet per bata (CGMatter), tepi bergelombang & bata kecil acak (Ryan King Art), mortar cekung berpori,
    bercak, noda air, cipratan tanah di kaki dinding."""
    p = B.p
    v = B.koord()
    peta = _cari_cc0(jenis)
    if peta:
        warna, kas, tinggi = _dasar_cc0(B, peta)
        warna = _kotor_dinding(B, warna, float(o.get("kotor", 1.0)), float(o.get("tanah", 0.9)))
        B.dasar(warna, kas or 0.85, 0.0, 0.32)
        if tinggi is not None:
            B.pasang_normal(B.bump2(tinggi, 0.6, 0.012))
        return
    P = B.xyz(v)
    vb = B.vek(B.m("ADD", P[0], P[1]), P[2], 0.0)  # dinding tegak lurus sumbu: horizontal = x+y, vertikal = z
    dn = B.derau(28, 2, 0.5, vec=vb)
    vb2 = B.vm("ADD", vb, B.vm("SCALE", B.vm("SUBTRACT", dn.outputs["Color"], (0.5, 0.5, 0.5)), None, skala=0.008))
    lebar, tinggi_b, mortar = 0.24, 0.075, float(o.get("mortar", 0.011))
    b1 = B.bata_node(vb2, lebar, tinggi_b, 0.0, 0.0, (0, 0, 0, 1), (1, 1, 1, 1), (0, 0, 0, 1))
    b2 = B.bata_node(vb2, lebar, tinggi_b, mortar, 0.15, (1, 1, 1, 1), (1, 1, 1, 1), (0, 0, 0, 1))
    acak = b1.outputs["Color"]
    oranye = _campur_warna(c, (0.55, 0.22, 0.08), 0.22)
    pal = B.ramp(acak, [(0.0, _gelap(c, 0.7)), (0.3, _gelap(c, 0.92)), (0.55, _gelap(c, 1.05)),
                        (0.8, _gelap(oranye, 1.12)), (0.93, _gelap(c, 0.98)), (1.0, _gelap(c, 0.42))])
    dalam = B.derau(45, 3, 0.6, vec=vb)
    warna = B.hsv(pal.outputs["Color"], 0.5, 1.0, B.m("ADD", 0.86, B.m("MULTIPLY", dalam.outputs["Fac"], 0.28)))
    bercak = B.ramp(dalam.outputs["Fac"], [(0.6, (0, 0, 0, 1)), (0.76, (1, 1, 1, 1))])
    warna = B.campur(B.m("MULTIPLY", bercak.outputs["Color"], 0.3), warna, hex_lin("#1E1510"))
    mort = hex_lin(o["warna_mortar"]) if o.get("warna_mortar") else (0.20, 0.19, 0.17, 1.0)
    dm = B.derau(9, 4, 0.6, vec=vb)
    warna = B.campur(b2.outputs["Fac"], warna, B.hsv(mort, 0.5, 1.0, B.m("ADD", 0.78, B.m("MULTIPLY", dm.outputs["Fac"], 0.44))))
    warna = _kotor_dinding(B, warna, float(o.get("kotor", 1.0)), float(o.get("tanah", 0.9)))
    kas = B.m("ADD", 0.78, B.m("MULTIPLY", b2.outputs["Fac"], 0.15))
    kas = B.m("ADD", kas, B.m("MULTIPLY", B.m("SUBTRACT", dalam.outputs["Fac"], 0.5), 0.12), klem=True)
    B.dasar(warna, kas, 0.0, 0.32)
    # satu bump gabungan (tiap Bump menghitung ulang cabang tingginya 3x di Cycles: lebih sedikit = lebih cepat)
    serpih = B.ramp(dalam.outputs["Fac"], [(0.3, (0, 0, 0, 1)), (0.7, (1, 1, 1, 1))])
    tinggi = B.m("ADD", B.m("SUBTRACT", 1.0, b2.outputs["Fac"]), B.m("MULTIPLY", acak, 0.25))
    tinggi = B.m("ADD", tinggi, B.m("MULTIPLY", serpih.outputs["Color"], 0.12))
    B.pasang_normal(B.bump2(tinggi, 0.55, 0.012))


def _r_beton(B, c, o, jenis):
    """Beton/plester: belang 3 skala, pori kecil, lempeng trotoar dengan nat (opsi 'ubin'), noda dinding, genangan."""
    v = B.koord()
    plester = jenis == "plester"
    peta = _cari_cc0(jenis)
    if peta:
        warna, kas, tinggi = _dasar_cc0(B, peta)
        kas = kas or 0.85
        tinggi = tinggi or B.derau(3, 4, 0.6).outputs["Fac"]
    else:
        d1 = B.derau(1.6 if not plester else 0.9, 4, 0.62)
        d2 = B.derau(0.3, 2, 0.5)
        warna = B.campur(B.m("MULTIPLY", d1.outputs["Fac"], 0.5), _gelap(c, 1.1), _gelap(c, 0.74))
        warna = B.campur(B.m("MULTIPLY", d2.outputs["Fac"], 0.5), warna, _gelap(c, 0.58))
        pori = B.derau(60 if not plester else 110, 1, 0.5)
        lubang = B.peta(pori.outputs["Fac"], 0.66, 0.74, 0.0, 1.0)
        warna = B.campur(B.m("MULTIPLY", lubang, 0.3 if not plester else 0.12), warna, _gelap(c, 0.45))
        kas = B.m("ADD", 0.8 if not plester else 0.86, B.m("MULTIPLY", B.m("SUBTRACT", d1.outputs["Fac"], 0.5), 0.16), klem=True)
        tinggi = B.m("SUBTRACT", d1.outputs["Fac"], B.m("MULTIPLY", lubang, 0.4))
    ubin = o.get("ubin")
    if ubin:  # trotoar: lempeng persegi (susun lurus) dengan nat gelap yang sedikit cekung + rona per lempeng
        P = B.xyz(v)
        vb = B.vek(P[0], P[1], 0.0)
        s1 = B.bata_node(vb, ubin, ubin, 0.0, 0.0, (0, 0, 0, 1), (1, 1, 1, 1), (0, 0, 0, 1), offset=0.0)
        s2 = B.bata_node(vb, ubin, ubin, 0.012, 0.3, (1, 1, 1, 1), (1, 1, 1, 1), (0, 0, 0, 1), offset=0.0)
        warna = B.hsv(warna, 0.5, 1.0, B.m("ADD", 0.9, B.m("MULTIPLY", s1.outputs["Color"], 0.2)))
        warna = B.campur(B.m("MULTIPLY", s2.outputs["Fac"], 0.75), warna, _gelap(c, 0.32))
        tinggi = B.m("SUBTRACT", tinggi, B.m("MULTIPLY", s2.outputs["Fac"], 2.0))
    if o.get("dinding"):  # dinding/fasad: noda air & kotor kaki dinding
        warna = _kotor_dinding(B, warna, float(o.get("kotor", 0.8)), float(o.get("tanah", 0.6)))
    warna, kas, tinggi = _basah(B, warna, kas, tinggi, c, float(o.get("basah", 0.0)))
    B.dasar(warna, kas, 0.0, 0.35)
    B.pasang_normal(B.bump2(tinggi, 0.1 if plester else 0.25, 0.01))


def _r_aspal(B, c, o, jenis):
    """Aspal: agregat batu, tambalan persegi, retak, jejak roda, marka jalan (garis putus 3 m/9 m, zebra) yang aus,
    genangan. Ukuran marka mengikuti MUTCD: garis 10–15 cm, garis 10 ft (3 m) dan celah 30 ft (9 m)."""
    v = B.koord()
    P = B.xyz(v)
    peta = _cari_cc0(jenis)
    if peta:
        warna, kas, tinggi = _dasar_cc0(B, peta)
        kas = kas or 0.75
        tinggi = tinggi or B.derau(6, 6, 0.62).outputs["Fac"]
    else:
        P2 = B.vek(P[0], P[1], 0.0)
        ag = B.voronoi(85, "F1", vec=P2, dim="2D")
        batu = B.ramp(ag.outputs["Color"], [(0.0, _gelap(c, 0.6)), (0.55, _gelap(c, 1.0)), (0.7, _gelap(c, 1.7)), (1.0, _gelap(c, 2.3))])
        d1 = B.derau(6.0, 3, 0.62)
        d2 = B.derau(0.35, 2, 0.5)
        warna = B.campur(B.m("MULTIPLY", d1.outputs["Fac"], 0.5), _gelap(c, 1.1), _gelap(c, 0.75))
        warna = B.campur(B.m("MULTIPLY", d2.outputs["Fac"], 0.5), warna, _gelap(c, 0.6))
        warna = B.campur(0.5, warna, batu.outputs["Color"])
        kas = B.m("ADD", 0.68, B.m("MULTIPLY", ag.outputs["Distance"], 0.25), klem=True)
        tinggi = d1.outputs["Fac"]
    if o.get("tambal", True):  # tambalan perbaikan: persegi besar lebih gelap & licin
        tb = B.bata_node(B.vek(P[0], P[1], 0.0), 4.2, 2.6, 0.0, 0.0, (0, 0, 0, 1), (1, 1, 1, 1), (0, 0, 0, 1), offset=0.37)
        tambal = B.peta(tb.outputs["Color"], 0.86, 0.87, 0.0, 1.0, halus=False)
        warna = B.campur(B.m("MULTIPLY", tambal, 0.6), warna, _gelap(c, 0.62))
        kas = B.m("SUBTRACT", kas, B.m("MULTIPLY", tambal, 0.1))
    if o.get("retak", True):  # retak: tepi Voronoi tipis yang dibengkokkan derau, hanya di sebagian area
        geser = B.vm("SCALE", B.vm("SUBTRACT", B.derau(2.0, 2, 0.5).outputs["Color"], (0.5, 0.5, 0.5)), None, skala=0.25)
        tepi = B.voronoi(0.9, "DISTANCE_TO_EDGE", vec=B.vm("ADD", B.vek(P[0], P[1], 0.0), geser), dim="2D")
        garis = B.peta(tepi.outputs["Distance"], 0.004, 0.012, 1.0, 0.0)
        area = B.peta(B.derau(0.25, 1, 0.5).outputs["Fac"], 0.5, 0.6, 0.0, 1.0)
        retak = B.m("MULTIPLY", garis, area)
        warna = B.campur(B.m("MULTIPLY", retak, 0.85), warna, _gelap(c, 0.3))
        tinggi = B.m("SUBTRACT", tinggi, B.m("MULTIPLY", retak, 1.5))
    for yc in (o.get("jejak") or ()):  # jejak roda: pita gelap & licin searah jalan
        jj = B.m("MULTIPLY", B.pita(P[1], yc, 0.2, 0.15), B.peta(B.derau(1.5, 1, 0.5).outputs["Fac"], 0.3, 0.6, 0.4, 1.0))
        warna = B.campur(B.m("MULTIPLY", jj, 0.3), warna, _gelap(c, 0.7))
        kas = B.m("SUBTRACT", kas, B.m("MULTIPLY", jj, 0.12))
    mk = o.get("marka")
    if mk and mk.get("gaya") == "desa":  # jalan pedesaan AS: garis tengah kuning putus 3 m/9 m (atau ganda) + garis tepi putih utuh
        lebar_jalan = float(mk.get("lebar", 7.2))
        putus = B.m("LESS_THAN", B.m("FRACT", B.m("DIVIDE", B.m("ADD", P[0], 1.5), 12.0)), 0.25)
        if mk.get("ganda"):
            kuning = B.m("MAXIMUM", B.pita(P[1], 0.09, 0.05, 0.006), B.pita(P[1], -0.09, 0.05, 0.006))
        else:
            kuning = B.m("MULTIPLY", B.pita(P[1], 0.0, 0.055, 0.006), putus)
        tepi = B.m("MAXIMUM", B.pita(P[1], lebar_jalan / 2 - 0.25, 0.06, 0.006), B.pita(P[1], -(lebar_jalan / 2 - 0.25), 0.06, 0.006))
        aus = B.peta(B.derau(9, 2, 0.6).outputs["Fac"], 0.3, 0.46, 0.0, 1.0)
        kuning = B.m("MULTIPLY", kuning, aus)
        tepi = B.m("MULTIPLY", tepi, aus)
        warna = B.campur(kuning, warna, hex_lin(mk.get("warna_tengah", "#D9A72A")))
        warna = B.campur(tepi, warna, hex_lin(mk.get("warna_tepi", "#E6E4DC")))
        cat = B.m("MAXIMUM", kuning, tepi)
        kas = B.campur(cat, kas, (0.45,) * 3 + (1,))
        tinggi = B.m("ADD", tinggi, B.m("MULTIPLY", cat, 0.8))
    elif mk:
        lebar_jalan = float(mk.get("lebar", 8.0))
        putus = B.m("LESS_THAN", B.m("FRACT", B.m("DIVIDE", B.m("ADD", P[0], 1.5), 12.0)), 0.25)
        cat = B.m("MULTIPLY", B.pita(P[1], 0.0, 0.06, 0.006), putus)
        if mk.get("zebra") is not None:
            zebra = B.m("MULTIPLY", B.pita(P[0], float(mk["zebra"]), 1.6, 0.01), B.pita(P[1], 0.0, lebar_jalan / 2 - 0.45, 0.01))
            zebra = B.m("MULTIPLY", zebra, B.m("LESS_THAN", B.m("FRACT", B.m("ADD", P[1], 10.25)), 0.5))
            cat = B.m("MAXIMUM", cat, zebra)
        aus = B.peta(B.derau(9, 2, 0.6).outputs["Fac"], 0.36, 0.5, 0.0, 1.0)
        cat = B.m("MULTIPLY", cat, aus)
        warna = B.campur(cat, warna, hex_lin(mk.get("warna", "#E4E2DA")))
        kas = B.campur(cat, kas, (0.5,) * 3 + (1,))
        tinggi = B.m("ADD", tinggi, B.m("MULTIPLY", cat, 0.8))
    warna, kas, tinggi = _basah(B, warna, kas, tinggi, c, float(o.get("basah", 0.0)))
    B.dasar(warna, kas, 0.0, 0.5)
    B.pasang_normal(B.bump2(tinggi, 0.3, 0.008))


def _r_logam(B, c, o, jenis):
    """Logam: goresan searah + noda sidik jari di kilap; karat bercak."""
    p = B.p
    d = B.derau(8, 4, 0.6)
    gores = B.N.new("ShaderNodeTexNoise"); _set(gores, "Scale", 60); _set(gores, "Detail", 2)
    mp = B.N.new("ShaderNodeMapping"); _set(mp, "Scale", (1, 25, 1)); B.ln(B.koord(), mp.inputs[0]); B.ln(mp.outputs[0], gores.inputs[0])
    r0 = float(o.get("kasar", 0.3))
    kas = B.ramp(gores.outputs["Fac"], [(0.35, (r0,) * 3 + (1,)), (0.75, (r0 + 0.25,) * 3 + (1,))]).outputs["Color"]
    noda = B.derau(5, 3, 0.6)
    kas = B.m("ADD", kas, B.m("MULTIPLY", B.m("SUBTRACT", noda.outputs["Fac"], 0.5), 0.2), klem=True)
    warna = B.variasi(c, 0.04, 2.0, obj=0.04)
    B.dasar(warna, kas, 1.0, 0.5)
    if jenis == "karat":
        kr = B.derau(2.5, 5, 0.65)
        mask = B.ramp(kr.outputs["Fac"], [(0.45, (0, 0, 0, 1)), (0.6, (1, 1, 1, 1))])
        warna = B.campur(mask.outputs["Color"], warna, hex_lin("#5a2a12"))
        B.dasar(warna, B.campur(mask.outputs["Color"], kas, (0.9, 0.9, 0.9, 1)))
        B.ln(B.m("SUBTRACT", 1.0, mask.outputs["Color"]), p.inputs["Metallic"])
        B.pasang_normal(B.bump2(kr.outputs["Fac"], 0.3, 0.01))
    else:
        B.pasang_normal(B.bump2(d.outputs["Fac"], 0.05, 0.005))


def _r_cat(B, c, o, jenis):
    """Cat/enamel; mobil = cat logam 3 lapis (dasar, serpih, lapisan bening) + kulit jeruk + debu jalan di bodi bawah."""
    p = B.p
    if o.get("mobil"):
        z = B.xyz(B.dunia())[2]
        debu = B.m("MULTIPLY", B.peta(z, 0.15, 0.6, 1.0, 0.0), B.peta(B.derau(6, 4, 0.6).outputs["Fac"], 0.35, 0.65, 0.2, 1.0))
        warna = B.campur(B.m("MULTIPLY", debu, 0.55), c, hex_lin("#5B5249"))
        B.dasar(warna, B.m("ADD", 0.32, B.m("MULTIPLY", debu, 0.5)), float(o.get("logam", 0.45)), 0.5)
        _set(p, "Coat Roughness", 0.03)
        B.ln(B.m("SUBTRACT", 1.0, B.m("MULTIPLY", debu, 0.8)), p.inputs["Coat Weight"])
        serpih = B.derau(1800, 0, 0.5)
        B.pasang_normal(B.bump2(serpih.outputs["Fac"], 0.06, 0.0002))
        kj = B.derau(120, 2, 0.5)
        B.ln(B.bump2(kj.outputs["Fac"], 0.03, 0.0005), p.inputs["Coat Normal"])
        return
    noda = B.derau(4, 3, 0.6)
    r0 = float(o.get("kasar", 0.35))
    B.dasar(B.variasi(c, 0.04, 1.5), B.m("ADD", r0 - 0.06, B.m("MULTIPLY", noda.outputs["Fac"], 0.12), klem=True), 0.0, 0.5)
    _set(p, "Coat Weight", 0.3)
    d = B.derau(5, 4, 0.6)
    B.pasang_normal(B.bump2(d.outputs["Fac"], 0.04, 0.004))


def _r_kain(B, c, o, jenis):
    """Kain (anyaman benang halus + sheen) atau kulit (pori + kilap sedang)."""
    p = B.p
    if jenis == "kulit":
        d = B.derau(25, 3, 0.6)
        pori = B.voronoi(180, "F1")
        warna = B.campur(B.m("MULTIPLY", d.outputs["Fac"], 0.3), c, _gelap(c, 0.6))
        B.dasar(warna, B.m("ADD", 0.38, B.m("MULTIPLY", d.outputs["Fac"], 0.15)), 0.0, 0.4)
        _set(p, "Coat Weight", 0.2); _set(p, "Coat Roughness", 0.3)
        B.pasang_normal(B.bump2(pori.outputs["Distance"], 0.2, 0.001))
        return
    d = B.derau(80, 3, 0.6)
    warna = B.variasi(B.campur(B.m("MULTIPLY", d.outputs["Fac"], 0.3), c, _gelap(c, 0.65)), 0.06, 1.2)
    B.dasar(warna, 0.9, 0.0, 0.3)
    _set(p, "Sheen Weight", 0.4)
    anyam = B.m("MULTIPLY", B.m("MULTIPLY", B.gelombang(150, "X").outputs["Fac"], B.gelombang(150, "Y").outputs["Fac"]),
                B.gelombang(150, "Z").outputs["Fac"])
    B.pasang_normal(B.bump2(B.m("ADD", anyam, B.m("MULTIPLY", d.outputs["Fac"], 1.5)), 0.12, 0.001))


def _r_lukisan(B, c, o, jenis):
    """Lukisan/poster abstrak untuk dinding: blok warna lembut + serat kanvas."""
    d = B.derau(1.4, 3, 0.55, distorsi=1.5)
    aks = hex_lin(o.get("aksen", "#D8B46A"))
    pal = B.ramp(d.outputs["Fac"], [(0.3, _gelap(c, 0.35)), (0.45, c), (0.56, aks), (0.7, _gelap(c, 1.5))])
    B.dasar(pal.outputs["Color"], 0.55, 0.0, 0.4)
    anyam = B.m("MULTIPLY", B.gelombang(260, "X").outputs["Fac"], B.gelombang(260, "Z").outputs["Fac"])
    B.pasang_normal(B.bump2(anyam, 0.08, 0.0005))


def _r_gabus(B, c, o, jenis):
    """Papan gabus: butir gelap-terang + pori."""
    vr = B.voronoi(260, "F1")
    d = B.derau(30, 4, 0.6)
    warna = B.campur(B.peta(vr.outputs["Distance"], 0.1, 0.4, 0.7, 0.0), B.variasi(c, 0.1, 40), _gelap(c, 0.45))
    B.dasar(warna, B.m("ADD", 0.82, B.m("MULTIPLY", d.outputs["Fac"], 0.12)), 0.0, 0.25)
    B.pasang_normal(B.bump2(vr.outputs["Distance"], 0.3, 0.0015))


def _r_kain_garis(B, c, o, jenis):
    """Kanopi kain bergaris (searah x objek), sedikit kotor & kusam."""
    P = B.xyz(B.koord())
    gar = B.m("LESS_THAN", B.m("FRACT", B.m("DIVIDE", B.m("ADD", P[0], 50.0), float(o.get("lebar_garis", 0.25)))), 0.5)
    warna = B.campur(gar, c, hex_lin(o.get("aksen", "#E9E2D0")))
    warna = _kotor_dinding(B, B.variasi(warna, 0.06, 1.5), 0.5, 0.0)
    B.dasar(warna, 0.82, 0.0, 0.3)
    _set(B.p, "Sheen Weight", 0.3)
    anyam = B.m("MULTIPLY", B.gelombang(140, "X").outputs["Fac"], B.gelombang(140, "Y").outputs["Fac"])
    B.pasang_normal(B.bump2(anyam, 0.1, 0.0008))


def _r_seng(B, c, o, jenis):
    """Rolling door / seng gelombang: lekuk horizontal, cat kusam, karat tipis di bawah."""
    P = B.xyz(B.koord())
    gel = B.gelombang(6.0, "Z", profil="SIN")
    z = B.xyz(B.dunia())[2]
    karat = B.m("MULTIPLY", B.peta(z, 0.0, 0.8, 1.0, 0.0), B.peta(B.derau(5, 4, 0.6).outputs["Fac"], 0.45, 0.6, 0.0, 1.0))
    warna = B.campur(B.m("MULTIPLY", karat, 0.7), B.variasi(c, 0.08, 1.0), hex_lin("#5A3418"))
    warna = _kotor_dinding(B, warna, 0.7, 0.4)
    B.dasar(warna, B.m("ADD", 0.45, B.m("MULTIPLY", karat, 0.4)), 0.3, 0.5)
    B.pasang_normal(B.bump2(gel.outputs["Fac"], 0.7, 0.012))


def _r_jendela(B, c, o, jenis):
    """Kaca jendela gedung (satu bahan untuk siang & malam). Isi ruangan palsu dari UV + atribut 'acak' per jendela:
    tirai kiri-kanan, kerai di sebagian jendela, gradasi lampu plafon. Malam: emisi hangat di sebagian jendela,
    beberapa lampu neon putih kebiruan. Siang: emisi diredam ke ~0 oleh suasana (skala_emisi), sisa kaca gelap
    yang memantulkan langit."""
    p = B.p
    uv = B.xyz(B.tc().outputs["UV"])
    U, V = uv[0], uv[1]
    r = B.atribut("acak")
    toko = bool(o.get("toko"))
    lt = B.m("ADD", 0.1, B.m("MULTIPLY", B.m("FRACT", B.m("MULTIPLY", r, 7.31)), 0.22))     # lebar tirai acak
    tirai = B.m("MAXIMUM", B.peta(U, lt, B.m("ADD", lt, 0.02), 1.0, 0.0), B.peta(U, B.m("SUBTRACT", 1.0, B.m("ADD", lt, 0.02)), B.m("SUBTRACT", 1.0, lt), 0.0, 1.0))
    tirai = B.m("MULTIPLY", tirai, B.m("GREATER_THAN", B.m("FRACT", B.m("MULTIPLY", r, 3.7)), 0.25))
    kerai = B.m("MULTIPLY", B.m("GREATER_THAN", B.m("FRACT", B.m("MULTIPLY", r, 5.3)), 0.72),
                B.m("LESS_THAN", B.m("FRACT", B.m("MULTIPLY", V, 16.0)), 0.55))
    if toko:  # etalase: rak barang (pita horizontal) dan tanpa tirai
        tirai = 0.0
        kerai = B.m("MULTIPLY", B.m("LESS_THAN", B.m("FRACT", B.m("MULTIPLY", V, 4.0)), 0.12), 0.8)
    ruang = B.hsv((0.012, 0.011, 0.01, 1.0), 0.5, 1.0, B.m("ADD", 0.6, B.m("MULTIPLY", r, 1.6)))
    kain = B.hsv(hex_lin("#6E5A48"), B.m("ADD", 0.45, B.m("MULTIPLY", B.m("FRACT", B.m("MULTIPLY", r, 11.0)), 0.1)), 0.8, 1.0)
    dasar = B.campur(B.m("MULTIPLY", tirai, 0.85), ruang, B.hsv(kain, 0.5, 1.0, 0.35))
    dasar = B.campur(B.m("MULTIPLY", kerai, 0.6), dasar, (0.06, 0.055, 0.05, 1.0))
    B.dasar(dasar, 0.04, 0.0, 0.9)
    _set(p, "Coat Weight", 0.6); _set(p, "Coat Roughness", 0.02)
    if o.get("siang"):  # versi siang tanpa emisi: Cycles tidak menghitung ratusan jendela sebagai sumber cahaya
        return
    # malam: sebagian jendela menyala
    nyala = B.m("LESS_THAN", r, float(o.get("nyala", 0.45 if not toko else 0.85)))
    neon = B.m("MULTIPLY", B.m("GREATER_THAN", r, 0.38), nyala)                  # ±15% lampu putih kebiruan
    hangat = hex_lin(o.get("warna", "#FFB866"))
    warna_e = B.campur(neon, hangat, hex_lin("#CFE3FF"))
    gradasi = B.m("ADD", 0.55, B.m("MULTIPLY", V, 0.55))                            # plafon lebih terang
    kuat = B.m("MULTIPLY", gradasi, B.m("ADD", 0.7, B.m("MULTIPLY", B.m("FRACT", B.m("MULTIPLY", r, 13.0)), 0.6)))
    kuat = B.m("MULTIPLY", kuat, B.m("SUBTRACT", 1.0, B.m("MULTIPLY", tirai, 0.45)))
    kuat = B.m("MULTIPLY", kuat, B.m("SUBTRACT", 1.0, B.m("MULTIPLY", kerai, 0.5)))
    kuat = B.m("MULTIPLY", kuat, B.m("ADD", B.m("MULTIPLY", nyala, float(o.get("kuat", 3.0))), 0.03))
    sk = B.N.new("ShaderNodeValue"); sk.name = "skala_emisi"; sk.outputs[0].default_value = 1.0
    kuat = B.m("MULTIPLY", kuat, sk.outputs[0])
    B.ln(B.campur(B.m("MULTIPLY", tirai, 0.5), warna_e, B.campur(0.5, warna_e, B.hsv(kain, 0.5, 1.0, 1.4))), p.inputs["Emission Color"])
    B.ln(kuat, p.inputs["Emission Strength"])


def _r_baju(B, c, o, jenis):
    """Pakaian avatar Roblox yang 'dicetak' di bagian tubuh plastik, meniru template shading pakaian Roblox:
    lipatan di siku/lutut/pinggang, keliman + jahitan, kerah, saku, kancing, ritsleting, sol sepatu.
    Koordinat objek tiap bagian (meter, pusat di tengah balok, depan = -Y). o: bagian, uk=(w,d,h), gaya, aksen, sisi."""
    p = B.p
    bag = o.get("bagian", "badan")
    gaya = o.get("gaya", "polos")
    w, d, h = o.get("uk", (0.7, 0.35, 0.5))
    sisi_kaki = float(o.get("sisi", 1.0))  # +1 kaki kiri tokoh (+X), -1 kaki kanan
    aks = hex_lin(o["aksen"]) if o.get("aksen") else None
    P = B.xyz(B.koord())
    x, y, z = P[0], P[1], P[2]
    tz = B.m("ADD", z, h / 2)                       # tinggi dari bawah bagian (m)
    t = B.m("DIVIDE", tz, h)                         # 0 bawah .. 1 atas
    ax = B.m("ABSOLUTE", x)
    sepanjang = B.m("ADD", x, y)                     # koordinat menyusuri keliling (untuk jahitan putus-putus)
    depan, belakang = B.muka("y", -1), B.muka("y", 1)
    samping = B.m("MAXIMUM", B.muka("x", -1), B.muka("x", 1))
    luar = B.muka("x", sisi_kaki)                    # sisi luar kaki
    atas = B.muka("z", 1)
    gl = lambda f, base=c: _gelap(base, f)
    jeans = gaya == "jeans"
    benang = aks if (aks and jeans) else (hex_lin("#C58A3E") if jeans else gl(0.55))

    def jahit(nilai, pusat, lebar=0.0018, rapat=60.0):
        g = B.pita(nilai, pusat, lebar, 0.0008)
        return B.m("MULTIPLY", g, B.m("GREATER_THAN", B.m("FRACT", B.m("MULTIPLY", sepanjang, rapat)), 0.35))

    def kotak_m(px, pz, hx, hz, lembut=0.003):
        return B.m("MULTIPLY", B.pita(x, px, hx, lembut), B.pita(z, pz, hz, lembut))

    def garis_kotak(px, pz, hx, hz, tebal=0.004):
        luarnya = kotak_m(px, pz, hx, hz, 0.0008)
        dalamnya = kotak_m(px, pz, hx - tebal, hz - tebal, 0.0008)
        return B.m("SUBTRACT", luarnya, dalamnya, klem=True)

    def lipatan(region, skala=5.0, kuat=0.28, arah="Z"):
        wv = B.gelombang(skala, arah, distorsi=5.0, detail=2.0)
        return B.m("ADD", 1.0, B.m("MULTIPLY", B.m("MULTIPLY", B.m("SUBTRACT", wv.outputs["Fac"], 0.5), 2 * kuat), region))

    # --- dasar kain ---
    if jeans:  # denim: twill diagonal + belang pudar vertikal
        tw = B.gelombang(170, "DIAGONAL")
        pudar = B.derau(1.0, 4, 0.6, vec=B.vm("MULTIPLY", B.koord(), (6.0, 6.0, 0.6)))
        warna = B.hsv(c, 0.5, B.m("SUBTRACT", 1.05, B.m("MULTIPLY", pudar.outputs["Fac"], 0.2)),
                      B.m("ADD", 0.88, B.m("ADD", B.m("MULTIPLY", tw.outputs["Fac"], 0.08), B.m("MULTIPLY", pudar.outputs["Fac"], 0.2))))
    else:
        warna = B.variasi(c, 0.045, 18)
    mult = B.m("SUBTRACT", 1.0, B.m("MULTIPLY", B.m("ADD", B.peta(t, 0.0, 0.12, 1.0, 0.0), B.peta(t, 0.88, 1.0, 0.0, 1.0)), 0.16))
    tepi_muka = B.m("ADD", B.m("MULTIPLY", B.m("MAXIMUM", depan, belakang), B.m("DIVIDE", ax, w / 2)),
                    B.m("MULTIPLY", samping, B.m("DIVIDE", B.m("ABSOLUTE", y), d / 2)))
    mult = B.m("MULTIPLY", mult, B.m("SUBTRACT", 1.0, B.m("MULTIPLY", B.peta(tepi_muka, 0.55, 1.0, 0.0, 1.0), 0.13)))
    detail = []     # (mask, warna)
    kilap = []      # (mask, roughness)
    sepatu = bag == "sepatu"

    if bag == "badan":
        mult = B.m("MULTIPLY", mult, lipatan(B.peta(t, 0.0, 0.45, 1.0, 0.0)))
        sorot = B.m("MULTIPLY", B.pita(t, 0.74, 0.14, 0.12), depan)
        mult = B.m("MULTIPLY", mult, B.m("ADD", 1.0, B.m("MULTIPLY", sorot, 0.1)))
        if gaya != "jaket" and o.get("keliman", True):
            detail.append((B.peta(tz, 0.04, 0.046, 1.0, 0.0), gl(0.72)))
            detail.append((jahit(tz, 0.046), gl(0.5)))
        top = h / 2
        if gaya in ("kaus", "polos", "hoodie"):
            rx, rz = (0.10, 0.07) if gaya != "hoodie" else (0.13, 0.10)
            e = B.m("ADD", B.m("POWER", B.m("DIVIDE", x, rx), 2.0), B.m("POWER", B.m("DIVIDE", B.m("SUBTRACT", z, top), rz), 2.0))
            if gaya != "polos":  # kerah rib (tanpa 'lubang' gelap: leher tidak dimodelkan)
                cincin = B.m("MULTIPLY", B.peta(e, 0.95, 1.0, 0.0, 1.0), B.peta(e, 1.4, 1.5, 1.0, 0.0))
                detail.append((B.m("MULTIPLY", cincin, depan), gl(0.84)))
                detail.append((B.m("MULTIPLY", B.pita(e, 1.0, 0.025, 0.02), depan), gl(0.62)))
                if gaya == "hoodie":
                    detail.append((B.m("MULTIPLY", B.peta(e, 0.9, 1.0, 1.0, 0.0), depan), gl(0.62)))
        if gaya == "kemeja":
            placket = B.m("MULTIPLY", B.pita(x, 0.0, 0.018, 0.0015), depan)
            detail.append((B.m("MULTIPLY", placket, 0.5), gl(0.9)))
            detail.append((B.m("MULTIPLY", B.m("ADD", jahit(x, 0.02), jahit(x, -0.02)), depan), gl(0.6)))
            zz = B.m("DIVIDE", B.m("SUBTRACT", top - 0.06, z), 0.1)
            dz = B.m("MULTIPLY", B.m("SUBTRACT", B.m("FRACT", B.m("ADD", zz, 0.5)), 0.5), 0.1)
            r_kancing = B.m("SQRT", B.m("ADD", B.m("POWER", x, 2.0), B.m("POWER", dz, 2.0)))
            kancing = B.m("MULTIPLY", B.m("MULTIPLY", B.peta(r_kancing, 0.007, 0.009, 1.0, 0.0), B.peta(zz, -0.6, -0.4, 0.0, 1.0)), depan)
            detail.append((kancing, aks or (0.75, 0.72, 0.66, 1.0)))
            # kerah: dua daun segitiga (bawahnya miring ke tengah) + leher terbuka (V) yang gelap
            bawah_kerah = B.m("SUBTRACT", top - 0.075, B.m("MULTIPLY", ax, -0.25))
            kerah = B.m("MULTIPLY", B.m("MULTIPLY", B.peta(z, B.m("SUBTRACT", bawah_kerah, 0.004), bawah_kerah, 0.0, 1.0), B.peta(ax, 0.012, 0.022, 0.0, 1.0)),
                        B.peta(ax, 0.15, 0.17, 1.0, 0.0))
            detail.append((B.m("MULTIPLY", kerah, depan), gl(1.28)))
            garis_k = B.m("MULTIPLY", B.pita(z, bawah_kerah, 0.0025, 0.001), B.peta(ax, 0.15, 0.17, 1.0, 0.0))
            detail.append((B.m("MULTIPLY", garis_k, depan), gl(0.5)))
            leher_v = B.m("MULTIPLY", B.peta(B.m("SUBTRACT", ax, B.m("MULTIPLY", B.m("SUBTRACT", z, top - 0.09), 0.5)), 0.0, 0.004, 1.0, 0.0), B.peta(z, top - 0.09, top - 0.085, 0.0, 1.0))
            detail.append((B.m("MULTIPLY", leher_v, depan), gl(0.4)))
            detail.append((B.m("MULTIPLY", garis_kotak(0.17, top - 0.17, 0.055, 0.06), depan), gl(0.62)))
        if gaya == "hoodie":
            atas_s = 0.06 + 0.16
            lebar_s = B.m("SUBTRACT", 0.2, B.m("MULTIPLY", B.m("SUBTRACT", tz, 0.06), 0.45))
            saku = B.m("MULTIPLY", B.peta(B.m("SUBTRACT", ax, lebar_s), -0.004, 0.0, 1.0, 0.0), B.pita(tz, (0.06 + atas_s) / 2, (atas_s - 0.06) / 2, 0.003))
            tepi_s = B.m("SUBTRACT", saku, B.m("MULTIPLY", B.peta(B.m("SUBTRACT", ax, lebar_s), -0.008, -0.004, 1.0, 0.0),
                                               B.pita(tz, (0.06 + atas_s) / 2, (atas_s - 0.06) / 2 - 0.004, 0.002)), klem=True)
            detail.append((B.m("MULTIPLY", tepi_s, depan), gl(0.6)))
            detail.append((B.m("MULTIPLY", B.m("MULTIPLY", saku, B.peta(tz, atas_s - 0.03, atas_s, 0.0, 0.5)), depan), gl(0.7)))
            tali = B.m("MULTIPLY", B.m("MAXIMUM", B.pita(x, 0.05, 0.003, 0.001), B.pita(x, -0.05, 0.003, 0.001)), B.pita(z, top - 0.09, 0.07, 0.002))
            detail.append((B.m("MULTIPLY", tali, depan), aks or (0.8, 0.79, 0.76, 1.0)))
            rib = B.m("MULTIPLY", B.gelombang(70, "X").outputs["Fac"], B.peta(tz, 0.06, 0.07, 1.0, 0.0))
            mult = B.m("MULTIPLY", mult, B.m("SUBTRACT", 1.0, B.m("MULTIPLY", rib, 0.12)))
            tudung = B.m("MULTIPLY", B.pita(B.m("ADD", B.m("POWER", B.m("DIVIDE", x, 0.17), 2.0), B.m("POWER", B.m("DIVIDE", B.m("SUBTRACT", z, top), 0.16), 2.0)), 1.0, 0.06, 0.02), belakang)
            detail.append((tudung, gl(0.65)))
        if gaya == "jaket":
            zip_ = B.m("MULTIPLY", B.pita(x, 0.0, 0.009, 0.001), depan)
            gigi = B.m("ADD", 0.5, B.m("MULTIPLY", B.m("GREATER_THAN", B.m("FRACT", B.m("MULTIPLY", z, 220.0)), 0.5), 0.5))
            detail.append((zip_, B.hsv((0.06, 0.06, 0.065, 1.0), 0.5, 1.0, B.m("ADD", 0.7, gigi))))
            kilap.append((zip_, 0.3))
            tarik = B.m("MULTIPLY", kotak_m(0.0, top - 0.05, 0.011, 0.02), depan)
            detail.append((tarik, (0.45, 0.45, 0.47, 1.0)))
            detail.append((B.m("MULTIPLY", B.peta(tz, h - 0.05, h - 0.045, 0.0, 1.0), B.m("MAXIMUM", depan, B.m("MAXIMUM", belakang, samping))), gl(0.8)))
            detail.append((jahit(z, top - 0.12), gl(0.55)))
            for sx in (-1, 1):
                detail.append((B.m("MULTIPLY", B.m("MULTIPLY", B.pita(x, sx * 0.19, 0.005, 0.001), B.pita(tz, 0.16, 0.06, 0.002)), depan), gl(0.45)))
            detail.append((B.m("MULTIPLY", B.peta(tz, 0.05, 0.06, 1.0, 0.0), 0.6), gl(0.78)))
    elif bag in ("lengan_atas", "lengan", "lengan_bawah", "lengan_pendek"):
        if bag == "lengan_atas":
            mult = B.m("MULTIPLY", mult, lipatan(B.peta(t, 0.0, 0.4, 1.0, 0.0), 6.0, 0.3))
        elif bag == "lengan_bawah":
            mult = B.m("MULTIPLY", mult, lipatan(B.peta(t, 0.6, 1.0, 0.0, 1.0), 6.0, 0.3))
        elif bag == "lengan":
            mult = B.m("MULTIPLY", mult, lipatan(B.pita(t, 0.5, 0.14, 0.1), 6.0, 0.3))
        manset = {"lengan_bawah": 0.0, "lengan": 0.115, "lengan_pendek": 0.0}.get(bag)
        if manset is not None:
            lebar_m = 0.05 if bag != "lengan_pendek" else 0.035
            band = B.m("MULTIPLY", B.peta(tz, manset + lebar_m - 0.005, manset + lebar_m, 1.0, 0.0), B.peta(tz, manset - 0.002, manset, 0.0, 1.0))
            detail.append((band, gl(0.74)))
            detail.append((jahit(tz, manset + lebar_m), gl(0.5)))
            if gaya == "hoodie":
                mult = B.m("MULTIPLY", mult, B.m("SUBTRACT", 1.0, B.m("MULTIPLY", B.m("MULTIPLY", B.gelombang(70, "X").outputs["Fac"], band), 0.15)))
    elif bag in ("pinggang", "paha", "betis", "kaki", "celana_pendek"):
        punya_pinggang = bag in ("pinggang", "kaki")
        ztop = h / 2
        if bag in ("paha",):
            mult = B.m("MULTIPLY", mult, lipatan(B.peta(t, 0.0, 0.35, 1.0, 0.0), 6.0, 0.3))
        elif bag == "betis":
            mult = B.m("MULTIPLY", mult, lipatan(B.peta(t, 0.65, 1.0, 0.0, 1.0), 6.0, 0.3))
        elif bag == "kaki":
            mult = B.m("MULTIPLY", mult, lipatan(B.pita(t, 0.42, 0.12, 0.08), 6.0, 0.3))
        elif bag == "pinggang":
            mult = B.m("MULTIPLY", mult, lipatan(B.m("MULTIPLY", B.peta(t, 0.0, 0.5, 1.0, 0.0), B.pita(x, 0.0, 0.12, 0.08)), 9.0, 0.12, "X"))
        if jeans and bag in ("paha", "kaki"):  # pudar di paha depan & lutut
            pdr = B.m("MULTIPLY", depan, B.peta(B.derau(4, 3, 0.6).outputs["Fac"], 0.4, 0.65, 0.0, 1.0))
            pdr = B.m("MULTIPLY", pdr, B.pita(t, 0.55 if bag == "paha" else 0.6, 0.35, 0.2))
            mult = B.m("MULTIPLY", mult, B.m("ADD", 1.0, B.m("MULTIPLY", pdr, 0.35)))
        if punya_pinggang:
            band_h = 0.055 if bag == "kaki" else 0.06
            band = B.peta(tz, h - band_h - 0.002, h - band_h, 0.0, 1.0)
            if gaya == "kain":  # ikat pinggang kulit + gesper
                detail.append((band, (0.035, 0.026, 0.02, 1.0)))
                kilap.append((band, 0.32))
                if bag == "pinggang":
                    gesper = B.m("MULTIPLY", kotak_m(0.0, ztop - band_h / 2, 0.03, band_h / 2 - 0.006), depan)
                    detail.append((gesper, (0.55, 0.46, 0.3, 1.0)))
                    kilap.append((gesper, 0.2))
            else:
                detail.append((B.m("MULTIPLY", band, 0.7), gl(0.8)))
                detail.append((jahit(tz, h - band_h), benang))
                detail.append((jahit(tz, h - 0.006), benang))
                if gaya == "training":
                    mult = B.m("MULTIPLY", mult, B.m("SUBTRACT", 1.0, B.m("MULTIPLY", B.m("MULTIPLY", B.gelombang(70, "X").outputs["Fac"], band), 0.15)))
                    if bag == "pinggang":
                        tali = B.m("MULTIPLY", B.m("MAXIMUM", B.pita(x, 0.02, 0.0025, 0.001), B.pita(x, -0.02, 0.0025, 0.001)), B.pita(z, ztop - 0.07, 0.05, 0.002))
                        detail.append((B.m("MULTIPLY", tali, depan), aks or (0.85, 0.84, 0.8, 1.0)))
                else:  # gesper celana: tali ikat (belt loop)
                    for lx in ((-0.12, 0.12, -0.28, 0.28) if bag == "pinggang" else (-0.1, 0.1)):
                        loop = B.m("MULTIPLY", kotak_m(lx, ztop - band_h / 2 - 0.006, 0.007, band_h / 2 + 0.006), B.m("MAXIMUM", depan, belakang))
                        detail.append((loop, gl(0.7)))
            if gaya in ("jeans", "kain") and bag == "pinggang":  # resleting depan (jahitan J) + saku depan melengkung
                detail.append((B.m("MULTIPLY", B.m("MULTIPLY", jahit(x, 0.035), B.pita(tz, (h - band_h) / 2, (h - band_h) / 2 - 0.02, 0.002)), depan), benang))
                for sx in (-1, 1):
                    rr = B.m("SQRT", B.m("ADD", B.m("POWER", B.m("SUBTRACT", x, sx * w / 2), 2.0), B.m("POWER", B.m("SUBTRACT", z, ztop - band_h), 2.0)))
                    detail.append((B.m("MULTIPLY", B.m("MULTIPLY", B.pita(rr, 0.12, 0.0018, 0.0008), depan), B.peta(tz, h - band_h - 0.004, h - band_h, 1.0, 0.0)), gl(0.5)))
            if gaya in ("jeans", "kain") and bag == "kaki":  # R6: saku depan di sudut luar atas + saku belakang
                rr = B.m("SQRT", B.m("ADD", B.m("POWER", B.m("SUBTRACT", x, sisi_kaki * w / 2), 2.0), B.m("POWER", B.m("SUBTRACT", z, ztop - band_h), 2.0)))
                detail.append((B.m("MULTIPLY", B.m("MULTIPLY", B.pita(rr, 0.11, 0.0018, 0.0008), depan), B.peta(tz, h - band_h - 0.004, h - band_h, 1.0, 0.0)), gl(0.5)))
                detail.append((B.m("MULTIPLY", garis_kotak(0.0, ztop - 0.15, 0.07, 0.075, 0.002), belakang), benang))
        if bag == "paha" and gaya in ("jeans", "kain"):  # saku belakang R15 di pangkal paha belakang
            detail.append((B.m("MULTIPLY", garis_kotak(0.0, h / 2 - 0.09, 0.07, 0.075, 0.002), belakang), benang))
        if gaya == "kain" and bag in ("paha", "betis", "kaki"):  # garis setrika di tengah depan
            detail.append((B.m("MULTIPLY", B.pita(x, 0.0, 0.0018, 0.0012), depan), gl(1.12)))
            detail.append((B.m("MULTIPLY", B.pita(x, 0.004, 0.002, 0.0015), depan), gl(0.88)))
        if jeans and bag in ("paha", "betis", "kaki"):  # jahitan sisi luar (ganda) & dalam
            detail.append((B.m("MULTIPLY", B.m("ADD", jahit(y, 0.006), jahit(y, -0.006)), luar), benang))
        if gaya == "training" and bag in ("paha", "betis", "kaki", "celana_pendek"):  # satu strip samping
            detail.append((B.m("MULTIPLY", B.pita(y, 0.0, 0.018, 0.0015), luar), aks or (0.86, 0.85, 0.82, 1.0)))
        if bag in ("betis", "kaki", "celana_pendek"):  # keliman / manset bawah
            if gaya == "training" and bag != "celana_pendek":
                manset = B.peta(tz, 0.07, 0.075, 1.0, 0.0)
                mult = B.m("MULTIPLY", mult, B.m("SUBTRACT", 1.0, B.m("MULTIPLY", B.m("MULTIPLY", B.gelombang(70, "X").outputs["Fac"], manset), 0.18)))
                detail.append((B.m("MULTIPLY", manset, 0.4), gl(0.8)))
            else:
                detail.append((B.m("MULTIPLY", B.peta(tz, 0.03, 0.035, 1.0, 0.0), 0.8), gl(0.75)))
                detail.append((jahit(tz, 0.035), benang))
    elif sepatu:
        top = h / 2
        if gaya == "kulit":
            sol = B.peta(tz, 0.018, 0.02, 1.0, 0.0)
            detail.append((sol, (0.018, 0.014, 0.012, 1.0)))
            detail.append((jahit(tz, 0.024, 0.001, 90.0), gl(0.55)))
            detail.append((B.m("MULTIPLY", B.pita(y, -d / 2 + 0.085, 0.0015, 0.001), atas), gl(0.6)))
            for yl in (-0.06, -0.035, -0.01):
                detail.append((B.m("MULTIPLY", B.m("MULTIPLY", B.pita(y, yl, 0.003, 0.001), B.pita(x, 0.0, 0.045, 0.002)), atas), gl(0.4)))
            kilap.append((B.m("SUBTRACT", 1.0, sol), 0.24))
            _set(p, "Coat Weight", 0.5); _set(p, "Coat Roughness", 0.1)
        elif gaya == "sneaker":
            sol_w = aks or (0.82, 0.81, 0.78, 1.0)
            sol = B.peta(tz, 0.03, 0.033, 1.0, 0.0)
            detail.append((sol, sol_w))
            detail.append((B.m("MULTIPLY", B.pita(tz, 0.008, 0.002, 0.001), samping), _gelap(sol_w, 0.75)))
            ujung = B.m("MULTIPLY", B.peta(y, -d / 2 + 0.06, -d / 2 + 0.065, 1.0, 0.0), B.m("SUBTRACT", 1.0, sol))
            mult = B.m("MULTIPLY", mult, B.m("ADD", 1.0, B.m("MULTIPLY", ujung, 0.1)))
            lidah = B.m("MULTIPLY", B.m("MULTIPLY", B.pita(x, 0.0, 0.065, 0.004), B.pita(y, -0.03, 0.065, 0.004)), atas)
            detail.append((B.m("MULTIPLY", lidah, 0.6), gl(0.75)))
            for yl in (-0.075, -0.05, -0.025, 0.0):
                detail.append((B.m("MULTIPLY", B.m("MULTIPLY", B.pita(y, yl, 0.004, 0.001), B.pita(x, 0.0, 0.055, 0.002)), atas), aks or (0.88, 0.87, 0.84, 1.0)))
            detail.append((B.m("MULTIPLY", jahit(tz, 0.075, 0.001, 90.0), samping), gl(0.6)))
            kilap.append((sol, 0.7))
        else:
            detail.append((B.m("MULTIPLY", B.peta(tz, 0.024, 0.027, 1.0, 0.0), 0.7), gl(0.6)))

    warna = B.hsv(warna, 0.5, 1.0, mult)
    for mask, wv in detail:
        warna = B.campur(mask, warna, wv)
    if sepatu and gaya == "kulit":
        kas = 0.3
    elif jeans:
        kas = 0.72
    elif gaya == "training":
        kas = 0.76
    elif gaya == "jaket":
        kas = 0.46
    else:
        kas = 0.6 if not sepatu else 0.5
    kas = B.m("ADD", kas - 0.04, B.m("MULTIPLY", B.derau(10, 2, 0.5).outputs["Fac"], 0.08), klem=True)
    for mask, nilai in kilap:
        kas = B.campur(mask, kas, (nilai,) * 3 + (1,))
    B.dasar(warna, kas, 0.0, 0.45)
    if not sepatu:
        _set(p, "Sheen Weight", 0.35 if gaya == "training" else 0.2)
        _set(p, "Coat Weight", 0.12 if gaya == "jaket" else 0.05); _set(p, "Coat Roughness", 0.2)
    anyam = B.m("MULTIPLY", B.gelombang(95, "X").outputs["Fac"], B.gelombang(95, "Z").outputs["Fac"])
    B.pasang_normal(B.bump2(B.m("ADD", anyam, B.m("MULTIPLY", B.derau(220, 1, 0.5).outputs["Fac"], 0.6)), 0.06 if not sepatu else 0.02, 0.0006))


RESEP_BARU = {"plastik": _r_plastik, "kayu": _r_kayu, "papan": _r_kayu, "bata": _r_bata, "beton": _r_beton,
              "plester": _r_beton, "aspal": _r_aspal, "logam": _r_logam, "karat": _r_logam, "cat": _r_cat,
              "kain": _r_kain, "kulit": _r_kain, "lukisan": _r_lukisan, "gabus": _r_gabus, "kain_garis": _r_kain_garis,
              "seng": _r_seng, "jendela": _r_jendela, "baju": _r_baju}


# ════════════════════════════ mesh primitif ════════════════════════════
def _jadi_objek(nama, bm, mat, loc, kol, parent, halus_semua=False):
    me = bpy.data.meshes.new(nama)
    bm.to_mesh(me); bm.free()
    if halus_semua:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    if mat is not None:
        for mm in (mat if isinstance(mat, (list, tuple)) else [mat]):
            me.materials.append(mm)
    ob = objek(nama, me, kol)
    if parent is not None:
        ob.parent = parent
    ob.location = loc
    return ob


def _bevel(bm, edges, w, seg):
    if w <= 0 or not edges:
        return
    try:
        res = bmesh.ops.bevel(bm, geom=list(edges), offset=w, segments=seg, profile=0.5, affect="EDGES", clamp_overlap=True)
    except TypeError:
        res = bmesh.ops.bevel(bm, geom=list(edges), offset=w, segments=seg, profile=0.5, vertex_only=False, clamp_overlap=True)
    for f in res.get("faces", []):
        f.smooth = True


def kotak(nama, ukuran, loc=(0, 0, 0), mat=None, bevel=0.0, seg=2, kol="Set", parent=None, rot=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=Vector(ukuran), verts=bm.verts)
    _bevel(bm, bm.edges[:], min(bevel, min(ukuran) * 0.45), seg)
    ob = _jadi_objek(nama, bm, mat, loc, kol, parent)
    if rot:
        ob.rotation_euler = [math.radians(a) for a in rot]
    return ob


def silinder(nama, r, h, loc=(0, 0, 0), mat=None, seg=24, bevel=0.0, kol="Set", parent=None, rot=None, r2=None, tutup=True):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=tutup, cap_tris=False, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h)
    for f in bm.faces:
        if abs(f.normal.z) < 0.7:
            f.smooth = True
    if bevel > 0 and tutup:
        tepi = [e for e in bm.edges if any(abs(f.normal.z) > 0.9 for f in e.link_faces) and any(abs(f.normal.z) < 0.7 for f in e.link_faces)]
        _bevel(bm, tepi, min(bevel, r * 0.9, h * 0.45), 4)
    ob = _jadi_objek(nama, bm, mat, loc, kol, parent)
    if rot:
        ob.rotation_euler = [math.radians(a) for a in rot]
    return ob


def bola(nama, r, loc=(0, 0, 0), mat=None, seg=16, kol="Set", parent=None, skala=None):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=max(6, seg // 2), radius=r)
    ob = _jadi_objek(nama, bm, mat, loc, kol, parent, halus_semua=True)
    if skala:
        ob.scale = skala
    return ob


def bidang(nama, w, h, loc=(0, 0, 0), mat=None, kol="Set", parent=None, rot=None):
    bm = bmesh.new()
    vs = [bm.verts.new((x * w / 2, y * h / 2, 0)) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    bm.faces.new(vs)
    uv = bm.loops.layers.uv.new()
    for f in bm.faces:
        for lp, (u, v) in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uv].uv = (u, v)
    ob = _jadi_objek(nama, bm, mat, loc, kol, parent)
    if rot:
        ob.rotation_euler = [math.radians(a) for a in rot]
    return ob


def teks(nama, isi, ukuran, loc, mat, rot=(90, 0, 0), kol="Set", tebal=0.02):
    cu = bpy.data.curves.new(nama, type="FONT")
    cu.body = isi; cu.size = ukuran; cu.extrude = tebal; cu.bevel_depth = tebal * 0.3
    cu.align_x = "CENTER"; cu.align_y = "CENTER"
    ob = objek(nama, cu, kol)
    ob.location = loc; ob.rotation_euler = [math.radians(a) for a in rot]
    cu.materials.append(mat)
    return ob


def lampu(nama, tipe, loc, energi, warna="3000K", ukuran=0.3, rot=None, sudut=60, kol="Cahaya", peran=None, bayangan=True, blend=0.3):
    ld = bpy.data.lights.new(nama, type=tipe)
    ld.energy = energi
    ld.color = warna_cahaya(warna)
    if tipe == "AREA":
        ld.shape = "RECTANGLE" if isinstance(ukuran, (list, tuple)) else "DISK"
        if isinstance(ukuran, (list, tuple)):
            ld.size, ld.size_y = ukuran
        else:
            ld.size = ukuran
    elif tipe in ("POINT", "SPOT"):
        ld.shadow_soft_size = ukuran
    if tipe == "SPOT":
        ld.spot_size = math.radians(sudut); ld.spot_blend = blend
    if tipe == "SUN":
        ld.angle = math.radians(ukuran if ukuran > 1 else 2.0)
    try:
        ld.use_shadow = bayangan
    except Exception:
        pass
    ob = objek(nama, ld, kol)
    ob.location = loc
    if rot:
        ob.rotation_euler = [math.radians(a) for a in rot]
    ob["peran"] = peran or "lain"
    ob["energi_dasar"] = energi
    return ob


def arahkan(ob, target, roll=0.0):
    d = Vector(target) - ob.location
    q = d.to_track_quat("-Z", "Y")
    e = q.to_euler()
    if roll:
        e.rotate_axis("Z", math.radians(roll))
    ob.rotation_euler = e
    return ob


# ════════════════════════════ wajah ════════════════════════════
MATA = ["normal", "kedip", "setengah", "marah", "sedih", "kaget", "takut", "senang", "curiga", "sombong", "fokus"]
MULUT = ["senyum", "datar", "cemberut", "seringai", "buka_kecil", "o", "buka_lebar", "gigi", "teriak"]
EKSPRESI = {  # ekspresi -> (mata, mulut diam, mulut bicara kecil, mulut bicara lebar)
    "datar": ("normal", "datar", "buka_kecil", "buka_lebar"),
    "senyum": ("normal", "senyum", "buka_kecil", "gigi"),
    "senang": ("senang", "gigi", "buka_kecil", "buka_lebar"),
    "marah": ("marah", "cemberut", "buka_kecil", "teriak"),
    "teriak": ("marah", "teriak", "buka_lebar", "teriak"),
    "kaget": ("kaget", "o", "o", "buka_lebar"),
    "takut": ("takut", "buka_kecil", "buka_kecil", "buka_lebar"),
    "sedih": ("sedih", "cemberut", "buka_kecil", "buka_lebar"),
    "curiga": ("curiga", "datar", "buka_kecil", "buka_lebar"),
    "sombong": ("sombong", "seringai", "buka_kecil", "gigi"),
    "licik": ("curiga", "seringai", "buka_kecil", "gigi"),
    "fokus": ("fokus", "datar", "buka_kecil", "buka_lebar"),
    "pingsan": ("setengah", "o", "o", "buka_lebar"),  # KO / linglung: mata setengah terpejam
}


def kulit_muka(nama, r, z0, z1, parent, mat, kol="Tokoh"):
    """Potongan silinder (busur 100 derajat di depan kepala) ber-UV untuk stiker wajah."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new()
    nu, nv = 14, 6
    vs = []
    for j in range(nv + 1):
        z = z0 + (z1 - z0) * j / nv
        baris = []
        for i in range(nu + 1):
            th = math.radians(-50 + 100 * i / nu)
            baris.append(bm.verts.new((r * math.sin(th), -r * math.cos(th), z)))
        vs.append(baris)
    for j in range(nv):
        for i in range(nu):
            f = bm.faces.new((vs[j][i], vs[j][i + 1], vs[j + 1][i + 1], vs[j + 1][i]))
            f.smooth = True
            for lp in f.loops:
                x, y, z = lp.vert.co
                th = math.degrees(math.atan2(x, -y))
                lp[uv].uv = ((th + 50) / 100, (z + 0.18) / 0.36)
    ob = _jadi_objek(nama, bm, mat, (0, 0, 0), kol, parent)
    try:
        ob.visible_shadow = False
    except Exception:
        pass
    return ob


# ════════════════════════════ tokoh ════════════════════════════
SENDI_R15 = ["pinggul", "dada", "kepala", "lengan_atas_ka", "lengan_atas_ki", "lengan_bawah_ka", "lengan_bawah_ki",
             "kaki_atas_ka", "kaki_atas_ki", "kaki_bawah_ka", "kaki_bawah_ki", "telapak_ka", "telapak_ki"]
SENDI_R6 = ["pinggul", "dada", "kepala", "lengan_atas_ka", "lengan_atas_ki", "kaki_atas_ka", "kaki_atas_ki"]


class Tokoh:
    def __init__(self, spec, i):
        self.spec = spec
        self.id = spec["id"]
        self.rig = spec.get("rig", "r15").lower()
        self.bentuk = self.rig
        if self.rig == "r6":  # Low Poly Horror: R6 selalu menekuk siku & lutut (kerangka R15 berproporsi remaja)
            self.rig, self.bentuk = "r15", "r6"
        self.sendi = {}
        self.stiker_mata, self.stiker_mulut = {}, {}
        self.tinggi_mata = 1.66
        self.seed = zlib.crc32(self.id.encode()) % 10000 + i * 101
        self._bangun()

    # warna
    def w(self, k, d):
        return self.spec.get(k) or d

    def _bangun(self):
        sp, tid = self.spec, self.id
        kulit = bahan("plastik", self.w("kulit", "#E8B98A"))
        baju = bahan("plastik", self.w("baju", "#3B4A6B"), kasar=0.42)
        celana = bahan("plastik", self.w("celana", "#2C2C34"), kasar=0.45)
        sepatu = bahan("plastik", self.w("sepatu", "#151515"), kasar=0.5)
        # pakaian bertekstur (Des 2026): tiap bagian punya bahan 'baju' sendiri (kerah, keliman, saku, lipatan, sol)
        aks = sp.get("warna_aksen")
        g_baju = sp.get("gaya_baju", "kaus")
        g_celana = sp.get("gaya_celana", "training" if sp.get("celana_pendek") else "kain")
        g_sepatu = sp.get("gaya_sepatu", "polos")
        polos = sp.get("pakaian") == "polos"
        # bertelanjang dada (baju = warna kulit, lengan 'tanpa'): badan tetap kulit plastik, tanpa kerah/keliman
        telanjang = str(self.w("baju", "")).lower() == str(self.w("kulit", "#E8B98A")).lower()

        def pb(bag, uk):
            if telanjang:
                return kulit
            return baju if polos else bahan("baju", self.w("baju", "#3B4A6B"), bagian=bag, uk=uk, gaya=g_baju, aksen=aks)

        def pc(bag, uk, sx=1):
            return celana if polos else bahan("baju", self.w("celana", "#2C2C34"), bagian=bag, uk=uk, gaya=g_celana, aksen=aks, sisi=float(sx))

        def ps(uk):
            return sepatu if polos else bahan("baju", self.w("sepatu", "#151515"), bagian="sepatu", uk=uk, gaya=g_sepatu, aksen=sp.get("warna_sol"))
        lengan_pendek = sp.get("lengan", "panjang") in ("pendek", "tanpa")
        tanpa_lengan = sp.get("lengan") == "tanpa"  # kaus kutung / bertelanjang dada: lengan kulit penuh
        celana_pendek = bool(sp.get("celana_pendek"))  # celana pendek (petinju, olahraga): betis kulit
        akar = kosong(f"{tid}.akar", (0, 0, 0), ukuran=0.4)
        self.akar = akar
        pg = kosong(f"{tid}.pinggul", (0, 0, 0.70), akar); self.sendi["pinggul"] = pg
        bv = 0.035
        if self.rig == "r6":
            dd = kosong(f"{tid}.dada", (0, 0, 0), pg); self.sendi["dada"] = dd
            kotak(f"{tid}.badan", (0.70, 0.35, 0.70), (0, 0, 0.35), pb("badan", (0.70, 0.35, 0.70)), bv, kol="Tokoh", parent=dd)
            kp = kosong(f"{tid}.kepala", (0, 0, 0.70), dd); self.sendi["kepala"] = kp
            for sisi, sx in (("ka", -1), ("ki", 1)):
                la = kosong(f"{tid}.lengan_atas_{sisi}", (0.35 * sx, 0, 0.525), dd); self.sendi[f"lengan_atas_{sisi}"] = la
                if lengan_pendek:
                    kotak(f"{tid}.lengan_{sisi}", (0.35, 0.35, 0.70), (0.175 * sx, 0, -0.175), kulit, bv, kol="Tokoh", parent=la)
                    if not tanpa_lengan:
                        kotak(f"{tid}.lengan_baju_{sisi}", (0.37, 0.37, 0.24), (0.175 * sx, 0, 0.07), pb("lengan_pendek", (0.37, 0.37, 0.24)), bv, kol="Tokoh", parent=la)
                else:
                    kotak(f"{tid}.lengan_{sisi}", (0.35, 0.35, 0.70), (0.175 * sx, 0, -0.175), pb("lengan", (0.35, 0.35, 0.70)), bv, kol="Tokoh", parent=la)
                    kotak(f"{tid}.tangan_{sisi}", (0.355, 0.355, 0.12), (0.175 * sx, 0, -0.47), kulit, bv, kol="Tokoh", parent=la)
                self.sendi[f"tangan_{sisi}"] = kosong(f"{tid}.pegang_{sisi}", (0.175 * sx, -0.05, -0.50), la)
                kk = kosong(f"{tid}.kaki_atas_{sisi}", (0.35 * sx, 0, 0), pg); self.sendi[f"kaki_atas_{sisi}"] = kk
                kotak(f"{tid}.kaki_{sisi}", (0.35, 0.35, 0.70), (-0.175 * sx, 0, -0.35), kulit if celana_pendek else pc("kaki", (0.35, 0.35, 0.70), sx), bv, kol="Tokoh", parent=kk)
                if celana_pendek:
                    kotak(f"{tid}.celana_{sisi}", (0.37, 0.37, 0.34), (-0.175 * sx, 0, -0.16), pc("celana_pendek", (0.37, 0.37, 0.34), sx), bv, kol="Tokoh", parent=kk)
                kotak(f"{tid}.sepatu_{sisi}", (0.36, 0.37, 0.10), (-0.175 * sx, -0.005, -0.65), ps((0.36, 0.37, 0.10)), 0.02, kol="Tokoh", parent=kk)
        else:
            r6t = self.bentuk == "r6"  # R6 menekuk: semua balok selebar R6 (0.35), badan bawah = lebar badan
            lw = 0.35 if r6t else 0.34
            uk_perut = (0.70, 0.35, 0.22) if r6t else (0.66, 0.33, 0.22)
            kotak(f"{tid}.perut", uk_perut, (0, 0, 0.11), pc("pinggang", uk_perut) if sp.get("sabuk_celana", True) else pb("badan_bawah", uk_perut), bv, kol="Tokoh", parent=pg)
            dd = kosong(f"{tid}.dada", (0, 0, 0.20), pg); self.sendi["dada"] = dd
            kotak(f"{tid}.badan", (0.70, 0.35, 0.50), (0, 0, 0.25), pb("badan", (0.70, 0.35, 0.50)), bv, kol="Tokoh", parent=dd)
            kp = kosong(f"{tid}.kepala", (0, 0, 0.50), dd); self.sendi["kepala"] = kp
            for sisi, sx in (("ka", -1), ("ki", 1)):
                la = kosong(f"{tid}.lengan_atas_{sisi}", (0.16 * sx, 0, 0.43), dd); self.sendi[f"lengan_atas_{sisi}"] = la
                kotak(f"{tid}.lengan_atas_m_{sisi}", (lw, lw, 0.38), (0.175 * sx, 0, -0.115), kulit if lengan_pendek else pb("lengan_atas", (lw, lw, 0.38)), bv, kol="Tokoh", parent=la)
                if lengan_pendek and not tanpa_lengan:
                    kotak(f"{tid}.lengan_baju_{sisi}", (0.36, 0.36, 0.22), (0.175 * sx, 0, -0.03), pb("lengan_pendek", (0.36, 0.36, 0.22)), bv, kol="Tokoh", parent=la)
                lb = kosong(f"{tid}.lengan_bawah_{sisi}", (0.05 * sx, 0, -0.30), la); self.sendi[f"lengan_bawah_{sisi}"] = lb
                if r6t:  # lengan bawah R6 sampai ujung tangan (z -0.33), tangan selebar lengan + pengisi siku
                    kotak(f"{tid}.lengan_bawah_m_{sisi}", (0.35, 0.35, 0.215), (0, 0, -0.0925), kulit if lengan_pendek else pb("lengan_bawah", (0.35, 0.35, 0.215)), bv, kol="Tokoh", parent=lb)
                    kotak(f"{tid}.tangan_{sisi}", (0.35, 0.35, 0.13), (0, 0, -0.265), kulit, bv, kol="Tokoh", parent=lb)
                    if not sp.get("pakaian3d"):
                        silinder(f"{tid}.siku_dasar_{sisi}", 0.172, 0.345, (0, 0, 0), kulit if lengan_pendek else pb("lengan_bawah", (0.35, 0.35, 0.215)), 20, 0.0, "Tokoh", lb, rot=(0, 90, 0))
                else:
                    kotak(f"{tid}.lengan_bawah_m_{sisi}", (0.33, 0.33, 0.24), (0, 0, -0.10), kulit if lengan_pendek else pb("lengan_bawah", (0.33, 0.33, 0.24)), bv, kol="Tokoh", parent=lb)
                    kotak(f"{tid}.tangan_{sisi}", (0.32, 0.32, 0.14), (0, 0, -0.27), kulit, bv, kol="Tokoh", parent=lb)
                self.sendi[f"tangan_{sisi}"] = kosong(f"{tid}.pegang_{sisi}", (0, -0.06, -0.28 if r6t else -0.30), lb)
                ka = kosong(f"{tid}.kaki_atas_{sisi}", (0.10 * sx, 0, 0), pg); self.sendi[f"kaki_atas_{sisi}"] = ka
                if r6t:
                    kotak(f"{tid}.paha_{sisi}", (0.35, 0.35, 0.39), (0, 0, -0.18), pc("paha", (0.35, 0.35, 0.39), sx), bv, kol="Tokoh", parent=ka)
                else:
                    kotak(f"{tid}.paha_{sisi}", (0.34, 0.34, 0.38), (0, 0, -0.17), pc("paha", (0.34, 0.34, 0.38), sx), bv, kol="Tokoh", parent=ka)
                kb = kosong(f"{tid}.kaki_bawah_{sisi}", (0, 0, -0.37), ka); self.sendi[f"kaki_bawah_{sisi}"] = kb
                if r6t:
                    kotak(f"{tid}.betis_{sisi}", (0.35, 0.35, 0.235), (0, 0, -0.105), kulit if celana_pendek else pc("betis", (0.35, 0.35, 0.235), sx), bv, kol="Tokoh", parent=kb)
                    if not sp.get("pakaian3d"):
                        silinder(f"{tid}.lutut_dasar_{sisi}", 0.172, 0.345, (0, 0, 0), kulit if celana_pendek else pc("betis", (0.35, 0.35, 0.235), sx), 20, 0.0, "Tokoh", kb, rot=(0, 90, 0))
                else:
                    kotak(f"{tid}.betis_{sisi}", (0.33, 0.33, 0.24), (0, 0, -0.12), kulit if celana_pendek else pc("betis", (0.33, 0.33, 0.24), sx), bv, kol="Tokoh", parent=kb)
                # pergelangan kaki: telapak tetap rata di lantai saat lutut menekuk (tumit menapak, jinjit saat lepas landas)
                tp = kosong(f"{tid}.telapak_{sisi}", (0, 0, -0.22), kb); self.sendi[f"telapak_{sisi}"] = tp
                kotak(f"{tid}.sepatu_{sisi}", (0.35, 0.38, 0.11), (0, -0.01, -0.055), ps((0.35, 0.38, 0.11)), 0.025, kol="Tokoh", parent=tp)
        # kepala silinder bulat khas + stiker wajah
        silinder(f"{tid}.kepala_m", 0.215, 0.44, (0, 0, 0.23), kulit, 32, 0.08, kol="Tokoh", parent=kp)
        # poros lirik: semua stiker mata bisa digeser menyusuri muka (mata mendahului kepala, lirikan kecil)
        self.mata_pivot = kosong(f"{tid}.mata_pivot", (0, 0, 0.23), kp, ukuran=0.05)
        for nm in MATA:
            self.stiker_mata[nm] = kulit_muka(f"{tid}.mata_{nm}", 0.2185, -0.06, 0.14, self.mata_pivot,
                                              bahan_gambar(os.path.join(ASET, "wajah", f"mata_{nm}.png")))
            self.stiker_mata[nm].location = (0, 0, 0)
        for nm in MULUT:
            self.stiker_mulut[nm] = kulit_muka(f"{tid}.mulut_{nm}", 0.2195, -0.14, 0.0, kp, bahan_gambar(os.path.join(ASET, "wajah", f"mulut_{nm}.png")))
            self.stiker_mulut[nm].location = (0, 0, 0.23)
        for nm, ob in self.sendi.items():
            if nm.startswith(("lengan_atas", "kaki_atas")):
                ob.rotation_mode = "YXZ"
        self.kepala_tengah_lokal = Vector((0, 0, 0.23))
        if sp.get("pakaian3d"):  # Des 2026: pakaian berlapis 3D (desa.py)
            pasang_pakaian3d(self)
        self._aksesori(kp)
        skala = float(sp.get("tinggi", 1.0))
        akar.scale = (skala, skala, skala)
        self.skala = skala

    def _cangkang(self, nama, r, h, zc, mat, parent, depan=False, sudut=200):
        """Cangkang rambut melengkung mengikuti kepala silinder (belakang atau poni depan)."""
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=False, segments=40, radius1=r, radius2=r, depth=h)
        # simpan sisi yang arahnya (dari sumbu kepala) masih di dalam busur 'sudut' derajat di belakang (atau di depan)
        tanda = -1 if depan else 1
        batas = math.cos(math.radians(sudut / 2))
        hapus = [f for f in bm.faces if tanda * f.calc_center_median().y / r < batas]
        bmesh.ops.delete(bm, geom=hapus, context="FACES")
        for f in bm.faces:
            f.smooth = True
        ob = _jadi_objek(nama, bm, mat, (0, 0, zc), "Tokoh", parent)
        m = ob.modifiers.new("tebal", "SOLIDIFY"); m.thickness = 0.025; m.offset = 1.0
        return ob

    def _aksesori(self, kp):
        sp, tid = self.spec, self.id
        rambut = sp.get("rambut", "pendek")
        wr = bahan("plastik", sp.get("warna_rambut", "#2A1A12"), kasar=0.55)
        z = 0.23
        aks = [a if isinstance(a, str) else a.get("jenis") for a in sp.get("aksesori", [])]
        tutup_penuh = any(a in ("kupluk", "tudung", "topeng", "helm") for a in aks)
        bertopi = any(str(a).startswith("topi") for a in aks)
        if rambut in RAMBUT3D and not tutup_penuh and not bertopi:  # rambut 3D berlapis (desa.py)
            rambut3d(self, kp, rambut, sp.get("warna_rambut", "#2A1A12"))
        elif rambut not in ("botak", "tanpa") and not tutup_penuh:
            if not bertopi:
                silinder(f"{tid}.rambut", 0.229, 0.13, (0, 0, z + 0.165), wr, 32, 0.06, kol="Tokoh", parent=kp)
            panjang = rambut == "panjang"
            if not bertopi or panjang:
                self._cangkang(f"{tid}.rambut_belakang", 0.222, 0.50 if panjang else 0.26, z + (-0.04 if panjang else 0.09), wr, kp, sudut=150)
            if rambut == "poni" and not bertopi:
                self._cangkang(f"{tid}.poni", 0.224, 0.07, z + 0.125, wr, kp, depan=True, sudut=110)
            if rambut == "jabrik" and not bertopi:
                for i, dx in enumerate((-0.14, 0, 0.14)):
                    kotak(f"{tid}.jabrik{i}", (0.12, 0.12, 0.16), (dx, 0.0, z + 0.27), wr, 0.02, kol="Tokoh", parent=kp, rot=(0, 15 * (i - 1), 0))
        for ak in sp.get("aksesori", []):
            nm = ak if isinstance(ak, str) else ak.get("jenis")
            col = (ak.get("warna") if isinstance(ak, dict) else None)
            if nm == "topi_fedora":
                m = bahan("kain", col or "#22201E")
                silinder(f"{tid}.fedora", 0.235, 0.20, (0, 0, z + 0.27), m, 28, 0.03, kol="Tokoh", parent=kp)
                silinder(f"{tid}.fedora_lidah", 0.38, 0.025, (0, 0, z + 0.18), m, 32, 0.01, kol="Tokoh", parent=kp)
                silinder(f"{tid}.fedora_pita", 0.238, 0.05, (0, 0, z + 0.215), bahan("kain", "#7A1C1C"), 28, kol="Tokoh", parent=kp)
            elif nm == "topi_pet":
                m = bahan("kain", col or "#1E2A44")
                silinder(f"{tid}.pet", 0.235, 0.16, (0, 0.01, z + 0.25), m, 28, 0.06, kol="Tokoh", parent=kp)
                kotak(f"{tid}.pet_lidah", (0.30, 0.20, 0.025), (0, -0.27, z + 0.18), m, 0.01, kol="Tokoh", parent=kp, rot=(-8, 0, 0))
            elif nm == "topi_polisi":
                m = bahan("kain", col or "#16213A")
                silinder(f"{tid}.topi_polisi", 0.25, 0.15, (0, 0, z + 0.27), m, 28, 0.03, kol="Tokoh", parent=kp)
                kotak(f"{tid}.topi_polisi_lidah", (0.30, 0.17, 0.02), (0, -0.25, z + 0.20), bahan("gelap", "#0A0A0A", kasar=0.1), 0.01, kol="Tokoh", parent=kp)
                silinder(f"{tid}.lencana", 0.035, 0.01, (0, -0.25, z + 0.29), bahan("logam", "#D8B24A"), 12, kol="Tokoh", parent=kp, rot=(90, 0, 0))
            elif nm == "kupluk":
                silinder(f"{tid}.kupluk", 0.23, 0.22, (0, 0, z + 0.20), bahan("kain", col or "#5B1E1E"), 28, 0.09, kol="Tokoh", parent=kp)
            elif nm == "kacamata_hitam":
                g = bahan("gelap", "#050505", kasar=0.05)
                kotak(f"{tid}.kacamata", (0.40, 0.03, 0.07), (0, -0.225, z + 0.035), g, 0.01, kol="Tokoh", parent=kp)
            elif nm == "topeng":
                silinder(f"{tid}.topeng", 0.222, 0.30, (0, 0, z + 0.02), bahan("plastik", col or "#111111", kasar=0.3), 32, 0.05, kol="Tokoh", parent=kp)
            elif nm == "tudung":
                silinder(f"{tid}.tudung", 0.25, 0.50, (0, 0.03, z + 0.03), bahan("kain", col or "#2E2E36"), 28, 0.1, kol="Tokoh", parent=kp)
            elif nm in ("dasi", "dasi_merah"):
                dd = self.sendi["dada"]
                zt = 0.68 if self.rig == "r6" else 0.48
                kotak(f"{tid}.dasi", (0.08, 0.02, 0.30), (0, -0.18, zt - 0.17), bahan("kain", col or ("#8E1B1B" if nm == "dasi_merah" else "#111111")), 0.005, kol="Tokoh", parent=dd)
            elif nm == "jas":
                dd = self.sendi["dada"]
                h = 0.70 if self.rig == "r6" else 0.50
                m = bahan("kain", col or "#1B1B22")
                for sx in (-1, 1):
                    kotak(f"{tid}.jas_{sx}", (0.26, 0.37, h * 0.98), (0.235 * sx, 0.0, h / 2), m, 0.02, kol="Tokoh", parent=dd)
            elif nm == "sabuk":
                kotak(f"{tid}.sabuk", (0.72, 0.37, 0.06), (0, 0, 0.02), bahan("kulit", col or "#1A120C"), 0.01, kol="Tokoh", parent=self.sendi["pinggul"])
            elif nm == "rompi":
                dd = self.sendi["dada"]
                h = 0.70 if self.rig == "r6" else 0.50
                kotak(f"{tid}.rompi", (0.72, 0.37, h * 0.9), (0, 0, h * 0.5), bahan("kain", col or "#3A2A1C"), 0.02, kol="Tokoh", parent=dd)
            elif nm == "sarung_tinju":  # sarung tinju gemuk khas game Roblox: menggantikan tangan
                m = bahan("plastik", col or "#C0141E", kasar=0.26)
                mc = bahan("plastik", (ak.get("manset") if isinstance(ak, dict) else None) or "#EFE9DF", kasar=0.4)
                for sisi, sx in (("ka", -1), ("ki", 1)):
                    tg = bpy.data.objects.get(f"{tid}.tangan_{sisi}")
                    if tg is not None:
                        tg.hide_render = True
                        tg.hide_viewport = True
                    if self.rig == "r6":
                        par, b = self.sendi[f"lengan_atas_{sisi}"], Vector((0.175 * sx, 0, -0.50))
                    else:
                        par, b = self.sendi[f"lengan_bawah_{sisi}"], Vector((0, 0, -0.29))
                    kotak(f"{tid}.sarung_{sisi}", (0.40, 0.44, 0.36), b + Vector((0, -0.03, -0.03)), m, 0.13, 3, kol="Tokoh", parent=par)
                    kotak(f"{tid}.sarung_jempol_{sisi}", (0.12, 0.17, 0.19), b + Vector((-0.17 * sx, -0.13, 0.03)), m, 0.05, 2, kol="Tokoh", parent=par)
                    kotak(f"{tid}.sarung_manset_{sisi}", (0.36, 0.38, 0.12), b + Vector((0, -0.01, 0.19)), mc, 0.04, 2, kol="Tokoh", parent=par)
            elif nm == "ikat_kepala":
                m = bahan("kain", col or "#F2F0EA")
                silinder(f"{tid}.ikat", 0.235, 0.065, (0, 0, z + 0.15), m, 32, 0.01, kol="Tokoh", parent=kp)
                for i, s2 in enumerate((-1, 1)):
                    kotak(f"{tid}.ikat_ekor{i}", (0.055, 0.02, 0.17), (0.05 * s2, 0.245, z + 0.08), m, 0.006, kol="Tokoh", parent=kp, rot=(8, 0, 16 * s2))

    # titik penting untuk kamera (koordinat dunia perkiraan, dihitung dari posisi akar)
    def titik(self, pos, yaw, bagian="mata", duduk=False):
        s = self.skala
        z = pos[2] + {"mata": 1.66, "kepala": 1.63, "dada": 1.20, "badan": 0.95, "kaki": 0.2, "bahu": 1.38}[bagian] * s
        return Vector((pos[0], pos[1], z))


# ════════════════════════════ benda (properti) ════════════════════════════
def buat_benda(jenis, nama, loc=(0, 0, 0), rot=0.0, kol="Set", parent=None, o=None):
    """Kembalikan objek induk (kosong) berisi benda. rot = putaran Z (derajat)."""
    o = o or {}
    ind = kosong(nama, loc, parent, kol, 0.15)
    ind.rotation_euler = (0, 0, math.radians(rot))
    if jenis in BENDA_TAMBAHAN:  # Des 2026 (desa.py): sedan, suv, kabin, hp, rambu, lampu_halaman
        BENDA_TAMBAHAN[jenis](nama, ind, dict(o, jenis=jenis), kol)
        return ind
    kayu = bahan("kayu", o.get("warna", "#5A3A22"))
    besi = bahan("logam", "#2A2A2E", kasar=0.35)
    if jenis == "meja_bundar":
        silinder(nama + "_atas", 0.78, 0.06, (0, 0, 0.74), kayu, 48, 0.02, kol, ind)
        silinder(nama + "_tiang", 0.08, 0.68, (0, 0, 0.37), kayu, 16, 0, kol, ind)
        silinder(nama + "_kaki", 0.35, 0.05, (0, 0, 0.025), kayu, 32, 0.01, kol, ind)
    elif jenis == "meja":
        p, l = o.get("panjang", 1.6), o.get("lebar", 0.9)
        kotak(nama + "_atas", (p, l, 0.06), (0, 0, 0.74), kayu, 0.012, 2, kol=kol, parent=ind)
        for sx in (-1, 1):
            for sy in (-1, 1):
                kotak(f"{nama}_kaki{sx}{sy}", (0.07, 0.07, 0.71), (sx * (p / 2 - 0.08), sy * (l / 2 - 0.08), 0.355), kayu, 0.008, 2, kol=kol, parent=ind)
        for sy in (-1, 1):  # apron: rangka di bawah daun meja
            kotak(f"{nama}_apron_p{sy}", (p - 0.2, 0.025, 0.09), (0, sy * (l / 2 - 0.085), 0.665), kayu, 0.004, kol=kol, parent=ind)
        for sx in (-1, 1):
            kotak(f"{nama}_apron_l{sx}", (0.025, l - 0.2, 0.09), (sx * (p / 2 - 0.085), 0, 0.665), kayu, 0.004, kol=kol, parent=ind)
    elif jenis == "kursi":
        kotak(nama + "_duduk", (0.48, 0.48, 0.05), (0, 0, 0.45), kayu, 0.01, kol=kol, parent=ind)
        for sx in (-1, 1):
            for sy in (-1, 1):
                kotak(f"{nama}_kaki{sx}{sy}", (0.045, 0.045, 0.45), (sx * 0.2, sy * 0.2, 0.225), kayu, 0.004, kol=kol, parent=ind)
        for sx in (-1, 1):  # tiang sandaran + bilah
            kotak(f"{nama}_tiang_s{sx}", (0.045, 0.045, 0.52), (sx * 0.2, 0.22, 0.71), kayu, 0.006, kol=kol, parent=ind)
        kotak(nama + "_sandaran", (0.46, 0.04, 0.1), (0, 0.22, 0.92), kayu, 0.008, kol=kol, parent=ind)
        for k in range(3):
            kotak(f"{nama}_bilah{k}", (0.04, 0.025, 0.3), ((k - 1) * 0.11, 0.22, 0.68), kayu, 0.005, kol=kol, parent=ind)
    elif jenis == "revolver":
        logam = bahan("logam", "#1C1C20", kasar=0.28)
        kotak(nama + "_rangka", (0.035, 0.11, 0.06), (0, 0.0, 0.0), logam, 0.006, kol=kol, parent=ind)
        silinder(nama + "_laras", 0.012, 0.16, (0, -0.12, 0.012), logam, 12, 0, kol, ind, rot=(90, 0, 0))
        silinder(nama + "_tabung", 0.028, 0.05, (0, -0.02, 0.0), logam, 12, 0.004, kol, ind, rot=(90, 0, 0))
        kotak(nama + "_gagang", (0.03, 0.045, 0.10), (0, 0.06, -0.06), bahan("kayu", "#4A2A16"), 0.008, kol=kol, parent=ind, rot=(-20, 0, 0))
        kosong(nama + "_moncong", (0, -0.21, 0.012), ind, kol, 0.03)
    elif jenis in ("kartu", "kartu_tumpuk"):
        tb = 0.002 if jenis == "kartu" else 0.025
        kotak(nama + "_k", (0.063, 0.088, tb), (0, 0, tb / 2), bahan("kertas", "#F2EFE6"), 0.0, kol=kol, parent=ind)
        kotak(nama + "_pola", (0.055, 0.080, 0.0008), (0, 0, tb + 0.0004), bahan("kertas", o.get("warna", "#8E1B1B")), 0.0, kol=kol, parent=ind)
    elif jenis == "kartu_sebar":
        r = random.Random(nama)
        for i in range(o.get("jumlah", 7)):
            kotak(f"{nama}_{i}", (0.063, 0.088, 0.002), (r.uniform(-0.25, 0.25), r.uniform(-0.2, 0.2), 0.001 + i * 0.0021),
                  bahan("kertas", "#F2EFE6"), 0.0, kol=kol, parent=ind, rot=(0, 0, r.uniform(0, 180)))
    elif jenis == "uang":
        hijau = bahan("kertas", "#5E7A4E")
        for i in range(o.get("tumpuk", 3)):
            kotak(f"{nama}_{i}", (0.16, 0.07, 0.03), (i * 0.05 - 0.05, 0, 0.015 + (i % 2) * 0.03), hijau, 0.002, kol=kol, parent=ind, rot=(0, 0, i * 12))
    elif jenis == "botol":
        kc = bahan("kaca_murah", o.get("warna", "#2E5A2A"))
        silinder(nama + "_badan", 0.04, 0.18, (0, 0, 0.09), kc, 16, 0.01, kol, ind)
        silinder(nama + "_bahu", 0.04, 0.05, (0, 0, 0.205), kc, 16, 0, kol, ind, r2=0.016)
        silinder(nama + "_leher", 0.015, 0.08, (0, 0, 0.27), kc, 12, 0, kol, ind)
        silinder(nama + "_label", 0.0405, 0.07, (0, 0, 0.09), bahan("kertas", random.Random(nama).choice(("#E8E0C8", "#C9B27A", "#F0EEE6", "#8E2A22"))), 16, 0, kol, ind, tutup=False)
    elif jenis == "gelas":
        silinder(nama + "_g", 0.035, 0.09, (0, 0, 0.045), bahan("kaca_murah", "#C8D6D8", pendar=0.02), 16, 0.003, kol, ind)
        silinder(nama + "_isi", 0.031, 0.05, (0, 0, 0.03), bahan("kaca_murah", "#A8641E", pendar=0.2), 16, 0, kol, ind)
    elif jenis == "lampu_gantung":
        tinggi = o.get("tinggi_plafon", 3.2) - loc[2]
        silinder(nama + "_kabel", 0.008, max(0.1, tinggi), (0, 0, tinggi / 2), besi, 6, 0, kol, ind)
        silinder(nama + "_kap", 0.30, 0.22, (0, 0, -0.08), bahan("cat", o.get("warna_kap", "#1F2A22")), 32, 0, kol, ind, r2=0.06, tutup=False)
        bola(nama + "_bohlam", 0.06, (0, 0, -0.14), bahan("emisi", "#FFD9A0", kuat=40), 12, kol, ind)
    elif jenis == "neon":
        kotak(nama + "_papan", (o.get("lebar", 1.4), 0.05, o.get("tinggi", 0.5)), (0, 0.03, 0), bahan("gelap", "#0C0C0E"), 0.01, kol=kol, parent=ind)
        t = teks(nama + "_teks", o.get("teks", "BAR"), o.get("ukuran", 0.32), (0, -0.01, 0), bahan("emisi", o.get("warna", "#FF2A4A"), kuat=18), (90, 0, 0), kol)
        t.parent = ind
    elif jenis == "jendela":
        lb, tg = o.get("lebar", 1.2), o.get("tinggi", 1.0)
        bingkai = bahan("cat", "#2A2622")
        for nmb, uk, lc in (("a", (lb, 0.1, 0.08), (0, 0, tg / 2)), ("b", (lb, 0.1, 0.08), (0, 0, -tg / 2)),
                             ("c", (0.08, 0.1, tg), (-lb / 2, 0, 0)), ("d", (0.08, 0.1, tg), (lb / 2, 0, 0))):
            kotak(f"{nama}_bingkai{nmb}", uk, lc, bingkai, 0.005, kol=kol, parent=ind)
        bidang(nama + "_kaca", lb, tg, (0, 0.04, 0), bahan("emisi", o.get("warna_luar", "#3A5A8A"), kuat=o.get("pendar", 1.5)), kol, ind, rot=(90, 0, 0))
        if o.get("jeruji", True):
            for i in range(int(lb / 0.15)):
                silinder(f"{nama}_jeruji{i}", 0.012, tg, (-lb / 2 + 0.15 * (i + 0.5), -0.03, 0), besi, 8, 0, kol, ind)
        if o.get("cahaya", 0):
            lp = lampu(nama + "_cahaya", "AREA", (0, 0, 0), o["cahaya"], o.get("suhu", "8000K"), (lb * 0.9, tg * 0.9), None, peran="jendela")
            lp.parent = ind; lp.location = (0, 0.015, 0); lp.rotation_euler = (math.radians(o.get("miring", -70)), 0, 0)
    elif jenis == "pintu":
        md = bahan(o.get("bahan", "kayu"), o.get("warna", "#3A2416"))
        kotak(nama + "_daun", (1.0, 0.06, 2.2), (0, 0, 1.1), md, 0.01, kol=kol, parent=ind)
        for k, (zc, hh) in enumerate(((0.55, 0.75), (1.55, 0.95))):  # dua panel timbul di kedua muka
            for sy in (-1, 1):
                kotak(f"{nama}_panel{k}{sy}", (0.72, 0.02, hh), (0, sy * 0.035, zc), md, 0.008, kol=kol, parent=ind)
        kusen = bahan("cat", o.get("warna_kusen", "#2A2420"), kasar=0.4)
        for sx in (-1, 1):
            kotak(f"{nama}_kusen{sx}", (0.09, 0.14, 2.3), (sx * 0.545, 0, 1.15), kusen, 0.008, kol=kol, parent=ind)
        kotak(nama + "_kusen_atas", (1.18, 0.14, 0.09), (0, 0, 2.255), kusen, 0.008, kol=kol, parent=ind)
        bola(nama + "_gagang", 0.04, (0.38, -0.06, 1.05), bahan("logam", "#B08A3A", kasar=0.25), 10, kol, ind)
        kotak(nama + "_plat", (0.05, 0.012, 0.2), (0.38, -0.034, 1.08), bahan("logam", "#B08A3A", kasar=0.3), 0.004, kol=kol, parent=ind)
    elif jenis == "rak_botol":
        p = o.get("panjang", 3.0)
        for i, z in enumerate((1.1, 1.55, 2.0)):
            kotak(f"{nama}_rak{i}", (p, 0.3, 0.04), (0, 0, z), kayu, 0.005, kol=kol, parent=ind)
            r = random.Random(nama + str(i))
            x = -p / 2 + 0.12
            while x < p / 2 - 0.1:
                wb = r.choice(["#2E5A2A", "#6A3A12", "#3A2A1A", "#8A6A2A", "#1E3A4A"])
                buat_benda("botol", f"{nama}_b{i}_{int(x * 100)}", (x, 0, z + 0.02), 0, kol, ind, {"warna": wb})
                x += r.uniform(0.13, 0.22)
    elif jenis == "lampu_jalan":
        cat_t = bahan("cat", "#26292C", kasar=0.45)
        silinder(nama + "_dasar", 0.14, 0.5, (0, 0, 0.25), cat_t, 16, 0.02, kol, ind)
        silinder(nama + "_kerah", 0.1, 0.12, (0, 0, 0.56), cat_t, 16, 0.01, kol, ind)
        silinder(nama + "_tiang", 0.075, 3.7, (0, 0, 2.45), cat_t, 14, 0, kol, ind, r2=0.05)
        kotak(nama + "_lengan", (0.07, 1.0, 0.07), (0, -0.45, 4.15), cat_t, 0.015, kol=kol, parent=ind)
        silinder(nama + "_penyangga", 0.02, 0.57, (0, -0.2, 3.95), cat_t, 8, 0, kol, ind, rot=(45, 0, 0))
        kotak(nama + "_kepala", (0.3, 0.5, 0.12), (0, -0.92, 4.1), cat_t, 0.04, 3, kol=kol, parent=ind)
        bidang(nama + "_kaca", 0.22, 0.38, (0, -0.92, 4.035), bahan("emisi", "#FFB25A", kuat=30), kol, ind, rot=(180, 0, 0))
    elif jenis == "mobil":  # sedan: bodi bawah berbevel besar, kabin berkaca miring, roda + pelek, bumper, gril, spion, garis pintu
        cat = bahan("cat", o.get("warna", "#20242C"), kasar=0.18, mobil=True)
        kaca = bahan("kaca_murah", "#0C1014", pendar=0.0)
        hitam = bahan("plastik", "#121314", kasar=0.6)
        krom = bahan("logam", "#9A9EA4", kasar=0.18)
        karet = bahan("karet", "#0E0E0E")
        kotak(nama + "_bawah", (1.86, 4.5, 0.56), (0, 0, 0.64), cat, 0.12, 3, kol=kol, parent=ind)
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=Vector((1.66, 2.3, 0.5)), verts=bm.verts)
        for v in bm.verts:  # atap menyempit: kaca depan & belakang miring
            if v.co.z > 0:
                v.co.x *= 0.86
                v.co.y = v.co.y * 0.62 + 0.1
        _bevel(bm, bm.edges[:], 0.05, 2)
        bm.normal_update()
        for f in bm.faces:
            f.material_index = 1 if f.normal.z > 0.8 else 0
        _jadi_objek(nama + "_kabin", bm, [kaca, cat], (0, 0.15, 1.16), kol, ind)
        for sx in (-1, 1):
            for sy in (-1, 1):
                silinder(f"{nama}_roda{sx}{sy}", 0.34, 0.26, (sx * 0.82, sy * 1.42, 0.34), karet, 24, 0.05, kol, ind, rot=(0, 90, 0))
                silinder(f"{nama}_pelek{sx}{sy}", 0.22, 0.04, (sx * 0.94, sy * 1.42, 0.34), krom, 20, 0.01, kol, ind, rot=(0, 90, 0))
                silinder(f"{nama}_dop{sx}{sy}", 0.07, 0.05, (sx * 0.965, sy * 1.42, 0.34), hitam, 12, 0.01, kol, ind, rot=(0, 90, 0))
            for yb in (-2.27, 2.27):  # bumper
                kotak(f"{nama}_bumper{sx}{int(yb)}", (0.95, 0.16, 0.2), (sx * 0.47, yb, 0.42), hitam, 0.05, 2, kol=kol, parent=ind)
            kotak(f"{nama}_spion{sx}", (0.12, 0.08, 0.1), (sx * 0.95, -0.55, 1.05), cat, 0.02, kol=kol, parent=ind)
            for yd in (-0.32, 0.72):  # garis pintu
                kotak(f"{nama}_garis{sx}{yd}", (0.006, 0.008, 0.48), (sx * 0.932, yd, 0.66), hitam, 0.0, kol=kol, parent=ind)
            for yd in (-0.15, 0.9):
                kotak(f"{nama}_handel{sx}{yd}", (0.02, 0.14, 0.03), (sx * 0.935, yd, 0.84), krom, 0.008, kol=kol, parent=ind)
            kotak(f"{nama}_lampu_d{sx}", (0.36, 0.05, 0.13), (sx * 0.6, -2.235, 0.78), bahan("emisi", "#FFF1D0", kuat=12), 0.02, kol=kol, parent=ind)
            kotak(f"{nama}_lampu_b{sx}", (0.36, 0.05, 0.11), (sx * 0.62, 2.235, 0.8), bahan("emisi", "#FF1E1E", kuat=8), 0.02, kol=kol, parent=ind)
        kotak(nama + "_gril", (0.75, 0.04, 0.16), (0, -2.245, 0.7), hitam, 0.02, kol=kol, parent=ind)
        for yb in (-2.36, 2.36):
            kotak(f"{nama}_plat{int(yb)}", (0.52, 0.015, 0.12), (0, yb, 0.47), bahan("cat", "#E6E4DC", kasar=0.5), 0.005, kol=kol, parent=ind)
        if o.get("polisi"):
            kotak(nama + "_sirene_m", (0.35, 0.22, 0.12), (-0.25, 0.25, 1.48), bahan("emisi", "#FF1E2E", kuat=20), 0.03, kol=kol, parent=ind)
            kotak(nama + "_sirene_b", (0.35, 0.22, 0.12), (0.25, 0.25, 1.48), bahan("emisi", "#2A4BFF", kuat=20), 0.03, kol=kol, parent=ind)
    elif jenis == "tong_sampah":
        hj = bahan("cat", o.get("warna", "#2E4A36"), kasar=0.5)
        silinder(nama + "_badan", 0.28, 0.85, (0, 0, 0.425), hj, 24, 0.02, kol, ind, r2=0.3)
        silinder(nama + "_tutup", 0.315, 0.06, (0, 0, 0.88), hj, 24, 0.02, kol, ind)
        for k in range(3):
            silinder(f"{nama}_rusuk{k}", 0.29 + k * 0.004, 0.025, (0, 0, 0.2 + k * 0.25), hj, 24, 0.0, kol, ind)
    elif jenis == "hidran":
        mr = bahan("cat", "#A8241E", kasar=0.4)
        silinder(nama + "_kaki", 0.16, 0.06, (0, 0, 0.03), mr, 16, 0.01, kol, ind)
        silinder(nama + "_badan", 0.11, 0.55, (0, 0, 0.32), mr, 16, 0.01, kol, ind)
        bola(nama + "_kepala", 0.12, (0, 0, 0.6), mr, 16, kol, ind, skala=(1, 1, 0.8))
        for sx in (-1, 1):
            silinder(f"{nama}_mulut{sx}", 0.05, 0.12, (sx * 0.13, 0, 0.42), mr, 12, 0.005, kol, ind, rot=(0, 90, 0))
    elif jenis == "bangku":
        kb = bahan("kayu", "#6A4A2C")
        bb = bahan("cat", "#2A2C2E", kasar=0.45)
        for k in range(4):
            kotak(f"{nama}_bilah{k}", (1.6, 0.09, 0.035), (0, -0.18 + k * 0.1, 0.45), kb, 0.006, kol=kol, parent=ind)
        for k in range(2):
            kotak(f"{nama}_sandar{k}", (1.6, 0.03, 0.09), (0, 0.2, 0.62 + k * 0.12), kb, 0.006, kol=kol, parent=ind)
        for sx in (-1, 1):
            kotak(f"{nama}_kaki{sx}", (0.05, 0.42, 0.45), (sx * 0.7, 0.0, 0.225), bb, 0.01, kol=kol, parent=ind)
            kotak(f"{nama}_tegak{sx}", (0.05, 0.05, 0.42), (sx * 0.7, 0.21, 0.64), bb, 0.01, kol=kol, parent=ind)
    elif jenis == "kotak_surat":
        bs = bahan("cat", "#24407A", kasar=0.4)
        kotak(nama + "_badan", (0.5, 0.45, 0.75), (0, 0, 0.62), bs, 0.04, 3, kol=kol, parent=ind)
        silinder(nama + "_atap", 0.25, 0.45, (0, 0, 0.995), bs, 20, 0, kol, ind, rot=(90, 0, 0))
        for sx in (-1, 1):
            kotak(f"{nama}_kaki{sx}", (0.06, 0.4, 0.25), (sx * 0.2, 0, 0.125), bs, 0.01, kol=kol, parent=ind)
        kotak(nama + "_celah", (0.3, 0.02, 0.03), (0, -0.23, 0.86), bahan("gelap", "#0A0A0A"), 0.005, kol=kol, parent=ind)
    elif jenis == "bolar":
        silinder(nama + "_b", 0.07, 0.85, (0, 0, 0.425), bahan("cat", "#3A3C3E", kasar=0.5), 14, 0.03, kol, ind)
        silinder(nama + "_cincin", 0.0755, 0.06, (0, 0, 0.72), bahan("cat", "#C9A227", kasar=0.4), 14, 0, kol, ind)
    elif jenis == "lukisan":
        lb, tg = o.get("lebar", 0.7), o.get("tinggi", 0.9)
        bk = bahan("kayu", o.get("warna_bingkai", "#2A1A10"))
        kotak(nama + "_kanvas", (lb, 0.02, tg), (0, 0, 0), bahan("lukisan", o.get("warna", "#3A5A6A"), aksen=o.get("aksen", "#D8B46A")), 0.0, kol=kol, parent=ind)
        for nmb, uk, lc in (("a", (lb + 0.12, 0.05, 0.06), (0, -0.01, tg / 2 + 0.03)), ("b", (lb + 0.12, 0.05, 0.06), (0, -0.01, -tg / 2 - 0.03)),
                             ("c", (0.06, 0.05, tg), (-lb / 2 - 0.03, -0.01, 0)), ("d", (0.06, 0.05, tg), (lb / 2 + 0.03, -0.01, 0))):
            kotak(f"{nama}_bingkai{nmb}", uk, lc, bk, 0.008, kol=kol, parent=ind)
    elif jenis == "lemari_arsip":
        la = bahan("cat", o.get("warna", "#6E7468"), kasar=0.4)
        kotak(nama + "_badan", (0.46, 0.6, 1.32), (0, 0, 0.66), la, 0.015, kol=kol, parent=ind)
        for k in range(4):
            kotak(f"{nama}_laci{k}", (0.42, 0.02, 0.29), (0, -0.305, 0.18 + k * 0.32), la, 0.008, kol=kol, parent=ind)
            kotak(f"{nama}_handel{k}", (0.12, 0.025, 0.025), (0, -0.325, 0.26 + k * 0.32), bahan("logam", "#9A9A9A", kasar=0.25), 0.006, kol=kol, parent=ind)
            kotak(f"{nama}_label{k}", (0.08, 0.012, 0.045), (0, -0.318, 0.2 + k * 0.32), bahan("kertas", "#E8E2D0"), 0.002, kol=kol, parent=ind)
    elif jenis == "papan_gabus":
        lb, tg = o.get("lebar", 1.1), o.get("tinggi", 0.75)
        kotak(nama + "_gabus", (lb, 0.02, tg), (0, 0, 0), bahan("gabus", "#8A6440"), 0.0, kol=kol, parent=ind)
        bk = bahan("kayu", "#4A3220")
        for nmb, uk, lc in (("a", (lb + 0.08, 0.035, 0.04), (0, -0.005, tg / 2 + 0.02)), ("b", (lb + 0.08, 0.035, 0.04), (0, -0.005, -tg / 2 - 0.02)),
                             ("c", (0.04, 0.035, tg), (-lb / 2 - 0.02, -0.005, 0)), ("d", (0.04, 0.035, tg), (lb / 2 + 0.02, -0.005, 0))):
            kotak(f"{nama}_bingkai{nmb}", uk, lc, bk, 0.005, kol=kol, parent=ind)
        r = random.Random(nama)
        for k in range(6):
            kotak(f"{nama}_kertas{k}", (r.uniform(0.15, 0.24), 0.004, r.uniform(0.18, 0.28)), (r.uniform(-lb / 2 + 0.15, lb / 2 - 0.15), -0.012, r.uniform(-tg / 2 + 0.16, tg / 2 - 0.16)),
                  bahan("kertas", r.choice(("#F2EFE6", "#EDE3B8", "#E6EEF2"))), 0.0, kol=kol, parent=ind, rot=(0, r.uniform(-8, 8), 0))
    elif jenis == "jam_dinding":
        silinder(nama + "_bingkai", 0.17, 0.05, (0, 0, 0), bahan("cat", "#1E1E1E", kasar=0.4), 32, 0.01, kol, ind, rot=(90, 0, 0))
        silinder(nama + "_muka", 0.15, 0.052, (0, 0, 0), bahan("cat", "#ECE8DC", kasar=0.5), 32, 0, kol, ind, rot=(90, 0, 0))
        hitam = bahan("gelap", "#111111")
        kotak(nama + "_jarum_j", (0.012, 0.006, 0.09), (0.02, -0.03, 0.03), hitam, 0.0, kol=kol, parent=ind, rot=(0, 40, 0))
        kotak(nama + "_jarum_m", (0.008, 0.006, 0.13), (-0.04, -0.033, 0.035), hitam, 0.0, kol=kol, parent=ind, rot=(0, -50, 0))
    elif jenis == "ranjang_susun":
        rangka = bahan("cat", o.get("warna", "#2D6A6A"), kasar=0.4)
        kasur = bahan("kain", "#D8D4C8")
        for i in range(o.get("tingkat", 3)):
            z = 0.35 + i * 0.95
            kotak(f"{nama}_kasur{i}", (0.95, 2.0, 0.16), (0, 0, z), kasur, 0.04, kol=kol, parent=ind)
            kotak(f"{nama}_alas{i}", (1.0, 2.05, 0.05), (0, 0, z - 0.1), rangka, 0.01, kol=kol, parent=ind)
        for sx in (-1, 1):
            for sy in (-1, 1):
                kotak(f"{nama}_tiang{sx}{sy}", (0.05, 0.05, 0.35 + o.get("tingkat", 3) * 0.95), (sx * 0.5, sy * 1.0, (0.35 + o.get("tingkat", 3) * 0.95) / 2), rangka, 0.005, kol=kol, parent=ind)
    elif jenis == "lilin":
        silinder(nama + "_lilin", 0.025, 0.14, (0, 0, 0.07), bahan("lilin", "#EFE6D0"), 12, 0.004, kol, ind)
        bola(nama + "_api", 0.012, (0, 0, 0.165), bahan("emisi", "#FFB347", kuat=60), 8, kol, ind, skala=(1, 1, 2.2))
    elif jenis == "koper":
        kotak(nama + "_badan", (0.46, 0.12, 0.34), (0, 0, 0.17), bahan("logam", "#9A9AA2", kasar=0.3), 0.02, kol=kol, parent=ind)
        kotak(nama + "_gagang", (0.14, 0.03, 0.04), (0, 0, 0.36), bahan("gelap", "#111111"), 0.01, kol=kol, parent=ind)
    elif jenis in ("peti", "tong"):
        if jenis == "peti":
            kotak(nama + "_p", (0.8, 0.8, 0.8), (0, 0, 0.4), bahan("kayu", "#6B4A2A"), 0.02, kol=kol, parent=ind)
        else:
            silinder(nama + "_t", 0.32, 0.9, (0, 0, 0.45), bahan("karat", "#3A4A5A"), 20, 0.02, kol, ind)
    elif jenis == "tabung_neon":
        p = o.get("panjang", 1.2)
        kotak(nama + "_tabung", (p, 0.06, 0.04), (0, 0, 0), bahan("emisi", o.get("warna", "#DDF4FF"), kuat=o.get("kuat", 25)), 0.01, kol=kol, parent=ind)
    else:
        kotak(nama + "_kotak", (0.3, 0.3, 0.3), (0, 0, 0.15), bahan("plastik", "#888888"), 0.02, kol=kol, parent=ind)
    return ind


# ════════════════════════════ set (lingkungan) ════════════════════════════
def _ruangan(nama, lx, ly, tinggi, lantai, dinding, plafon, tanpa=()):
    kotak(nama + "_lantai", (lx, ly, 0.1), (0, 0, -0.05), lantai)
    kotak(nama + "_plafon", (lx, ly, 0.1), (0, 0, tinggi + 0.05), plafon)
    if "belakang" not in tanpa:
        kotak(nama + "_dinding_b", (lx, 0.2, tinggi), (0, ly / 2 + 0.1, tinggi / 2), dinding)
    if "depan" not in tanpa:
        kotak(nama + "_dinding_d", (lx, 0.2, tinggi), (0, -ly / 2 - 0.1, tinggi / 2), dinding)
    if "kiri" not in tanpa:
        kotak(nama + "_dinding_ki", (0.2, ly, tinggi), (lx / 2 + 0.1, 0, tinggi / 2), dinding)
    if "kanan" not in tanpa:
        kotak(nama + "_dinding_ka", (0.2, ly, tinggi), (-lx / 2 - 0.1, 0, tinggi / 2), dinding)
    # plint & lis plafon: sambungan dinding-lantai/plafon tidak lagi berupa sudut tajam polos
    R = Rakit(nama + "_lis")
    m_lis = bahan("cat", "#2A2420", kasar=0.4)
    for sisi, ada in (("belakang", (0, ly / 2, lx, True)), ("depan", (0, -ly / 2, lx, True)),
                      ("kiri", (lx / 2, 0, ly, False)), ("kanan", (-lx / 2, 0, ly, False))):
        if sisi in tanpa:
            continue
        cx, cy, panjang, sepanjang_x = ada
        arah = -1 if (cy > 0 or cx > 0) else 1
        for z, tg, tb in ((0.06, 0.12, 0.025), (tinggi - 0.04, 0.08, 0.05)):
            if sepanjang_x:
                R.balok(m_lis, (cx, cy + arah * tb / 2, z), (panjang, tb, tg), 0.006)
            else:
                R.balok(m_lis, (cx + arah * tb / 2, cy, z), (tb, panjang, tg), 0.006)
    R.jadi()


def sinar_kerucut(nama, puncak, arah, panjang, r_ujung, warna, kuat=1.0, pekat=0.35, r_pangkal=0.05):
    """Berkas cahaya palsu: kerucut transparan bercahaya yang hanya terlihat kamera."""
    m = bahan("sinar", warna if isinstance(warna, str) else "#FFD8A0", kuat=kuat, pekat=pekat)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=24, radius1=r_ujung, radius2=r_pangkal, depth=panjang)
    ob = _jadi_objek(nama, bm, m, (0, 0, 0), "Efek", None, halus_semua=True)
    a = Vector(arah).normalized()
    ob.rotation_euler = a.to_track_quat("-Z", "Y").to_euler()
    ob.location = Vector(puncak) + a * (panjang / 2)
    try:
        ob.visible_shadow = False
        ob.visible_diffuse = False
        ob.visible_glossy = False
    except Exception:
        pass
    return ob


def set_bar(o):
    lx, ly, tg = 11.0, 9.0, 3.4
    _ruangan("bar", lx, ly, tg, bahan("papan", "#4A2E1A"), bahan("bata", "#6A3424"), bahan("kayu", "#2A1C12"))
    for i, x in enumerate((-3.6, -1.2, 1.2, 3.6)):
        kotak(f"bar_balok{i}", (0.25, ly, 0.3), (x, 0, tg - 0.15), bahan("kayu", "#24170E"))
    kotak("bar_lis", (lx, 0.06, 1.0), (0, ly / 2 - 0.03, 0.5), bahan("kayu", "#2E1C10"))
    kotak("bar_lis_ki", (0.06, ly, 1.0), (lx / 2 - 0.03, 0, 0.5), bahan("kayu", "#2E1C10"))
    kotak("bar_lis_ka", (0.06, ly, 1.0), (-lx / 2 + 0.03, 0, 0.5), bahan("kayu", "#2E1C10"))
    kayu_tutup = bahan("kayu", "#1E120A")
    kotak("bar_lis_tutup", (lx, 0.1, 0.05), (0, ly / 2 - 0.05, 1.02), kayu_tutup, 0.01)
    kotak("bar_lis_tutup_ki", (0.1, ly, 0.05), (lx / 2 - 0.05, 0, 1.02), kayu_tutup, 0.01)
    kotak("bar_lis_tutup_ka", (0.1, ly, 0.05), (-lx / 2 + 0.05, 0, 1.02), kayu_tutup, 0.01)
    buat_benda("lukisan", "lukisan_1", (-lx / 2 + 0.04, -1.6, 1.95), 90, o={"lebar": 0.7, "tinggi": 0.9, "warna": "#3A5A6A", "aksen": "#D8B46A"})
    buat_benda("lukisan", "lukisan_2", (-lx / 2 + 0.04, 0.6, 1.85), 90, o={"lebar": 0.9, "tinggi": 0.6, "warna": "#6A3A2A", "aksen": "#E0C890"})
    buat_benda("meja_bundar", "meja", (0, 0, 0))
    tempat = {"meja": (0, 0, 0.77)}
    for i, ang in enumerate((0, 90, 180, 270)):
        a = math.radians(ang)
        pos = (math.sin(a) * 1.25, -math.cos(a) * 1.25, 0)
        if f"kursi_{i + 1}" in o.get("_dipakai", ()) or o.get("kursi_kosong"):
            buat_benda("kursi", f"kursi_{i + 1}", pos, ang + 180)
        tempat[f"kursi_{i + 1}"] = (pos[0], pos[1], 0)
    buat_benda("kartu_tumpuk", "dek", (0.18, 0.05, 0.77), 20)
    buat_benda("kartu_sebar", "kartu_meja", (-0.1, -0.1, 0.77), 0, o={"jumlah": 6})
    buat_benda("gelas", "gelas_1", (0.45, -0.35, 0.77))
    buat_benda("gelas", "gelas_2", (-0.5, 0.3, 0.77))
    lg = buat_benda("lampu_gantung", "lampu_meja", (0, 0, 2.35), o={"tinggi_plafon": tg})
    lampu("lampu_meja_spot", "SPOT", (0, 0, 2.2), 900, "2700K", 0.08, (0, 0, 0), 75, peran="praktis", blend=0.45)
    lampu("lampu_meja_pendar", "POINT", (0, 0, 2.05), 25, "2600K", 0.1, peran="praktis")
    sinar_kerucut("sinar_meja", (0, 0, 2.2), (0, 0, -1), 2.2, 1.25, "#FFC98A", 0.9, 0.22)
    # meja bar + rak botol di dinding belakang
    kotak("bar_konter", (5.0, 0.7, 1.05), (1.5, ly / 2 - 1.3, 0.525), bahan("kayu", "#3A2414"))
    kotak("bar_konter_atas", (5.2, 0.8, 0.06), (1.5, ly / 2 - 1.3, 1.08), bahan("kayu", "#1E120A"))
    buat_benda("rak_botol", "rak", (1.5, ly / 2 - 0.2, 0), o={"panjang": 4.6})
    for i, x in enumerate((-0.6, 0.6, 1.8, 3.0)):
        buat_benda("botol", f"botol_konter{i}", (x, ly / 2 - 1.3, 1.11), o={"warna": ["#2E5A2A", "#6A3A12", "#8A6A2A", "#1E3A4A"][i]})
    buat_benda("neon", "neon", (-2.8, ly / 2 - 0.02, 2.3), o={"teks": o.get("teks_neon", "BAR"), "warna": o.get("warna_neon", "#FF2A4A"), "lebar": 1.6, "ukuran": 0.42})
    lampu("neon_pendar", "AREA", (-2.8, ly / 2 - 0.6, 2.3), 120, o.get("warna_neon", "#FF2A4A"), (1.6, 0.4), (90, 0, 0), peran="neon")
    # jendela dengan cahaya bulan dari dinding kiri
    buat_benda("jendela", "jendela", (lx / 2 - 0.06, 1.5, 1.9), -90, o={"lebar": 1.4, "tinggi": 1.1, "pendar": 1.2, "cahaya": 450})
    sinar_kerucut("sinar_jendela", (lx / 2, 1.5, 2.1), (-1, -0.2, -0.75), 4.5, 1.3, "#9DB8FF", 0.6, 0.16, 0.6)
    buat_benda("pintu", "pintu", (-3.5, -ly / 2 + 0.03, 0), 0)
    lampu("isi_ruang", "AREA", (0, -3.0, 3.1), 110, "3200K", (5, 3), (0, 0, 0), peran="isi")
    for i, (x, y) in enumerate(((-4.2, 2.8), (4.3, -3.0), (-4.3, -1.5))):
        buat_benda("tong" if i % 2 else "peti", f"pojok{i}", (x, y, 0), i * 25)
    tempat.update({"konter": (1.5, ly / 2 - 2.1, 0), "pintu": (-3.5, -ly / 2 + 1.0, 0), "jendela": (lx / 2 - 1.0, 1.5, 0),
                   "tengah": (0, -1.8, 0)})
    return {"tempat": tempat, "batas": (-lx / 2 + 0.3, lx / 2 - 0.3, -ly / 2 + 0.3, ly / 2 - 0.3, 0.2, tg - 0.2),
            "establishing": {"posisi": (2.7, -3.5, 1.85), "target": (-0.4, 0.6, 1.0), "lensa": 21},
            "lantai": "kayu", "suasana": "noir_hangat", "dalam": True, "fokus_debu": (0, 0, 1.5), "ukuran_debu": (6, 6, 2.6)}


def set_lorong(o):
    lx, ly, tg = 3.4, 26.0, 3.3
    _ruangan("lorong", lx, ly, tg, bahan("beton", "#5A5650", basah=o.get("basah", 0.6)), bahan("bata", "#5A4A40"), bahan("beton", "#3A3836"))
    for i in range(6):
        y = -10 + i * 4.2
        buat_benda("lampu_gantung", f"lampu{i}", (0, y, 2.55), o={"tinggi_plafon": tg, "warna_kap": "#2A2A26"})
        lampu(f"lampu{i}_spot", "SPOT", (0, y, 2.4), 420, "2900K", 0.06, None, 70, peran="praktis", blend=0.5)
        sinar_kerucut(f"sinar{i}", (0, y, 2.4), (0, 0, -1), 2.4, 1.0, "#FFC07A", 0.8, 0.18)
    for i in range(4):
        y = -8 + i * 6.0
        buat_benda("jendela", f"jendela{i}", (lx / 2 - 0.06, y, 2.55), -90, o={"lebar": 1.0, "tinggi": 0.6, "pendar": 1.6, "cahaya": 260, "suhu": "8500K", "miring": -55})
        sinar_kerucut(f"sinar_bulan{i}", (lx / 2, y, 2.55), (-1, 0.15, -0.9), 3.6, 0.8, "#8FB0FF", 0.6, 0.18, 0.45)
    for x in (-lx / 2 + 0.25, lx / 2 - 0.25):
        silinder(f"pipa{x}", 0.07, ly, (x, 0, tg - 0.3), bahan("karat", "#4A5048"), 12, 0, rot=(90, 0, 0))
    buat_benda("pintu", "pintu_ujung", (0, ly / 2 - 0.05, 0), 180, o={"bahan": "karat", "warna": "#3A4248"})
    lampu("isi_lorong", "AREA", (0, 0, 3.1), 40, "6000K", (2.5, 20), peran="isi")
    tempat = {"awal": (0, -10, 0), "tengah": (0, 0, 0), "ujung": (0, 10, 0), "pintu": (0, ly / 2 - 1.2, 0)}
    return {"tempat": tempat, "batas": (-lx / 2 + 0.25, lx / 2 - 0.25, -ly / 2 + 0.3, ly / 2 - 0.3, 0.2, tg - 0.2),
            "establishing": {"posisi": (0, -12.4, 1.5), "target": (0, 0, 1.2), "lensa": 28},
            "lantai": "beton", "suasana": "bulan_biru", "dalam": True, "fokus_debu": (0, 0, 1.6), "ukuran_debu": (3.0, 18, 2.6)}


class Rakit:
    """Kumpulkan banyak balok/silinder/bidang per bahan ke satu mesh per bahan: set penuh detail tetap cepat dibangun
    dan dirender. Bidang bisa membawa UV 0..1 dan atribut 'acak' per muka (variasi jendela dalam satu objek)."""

    def __init__(self, nama, kol="Set"):
        self.nama, self.kol = nama, kol
        self.bm, self.urut = {}, []

    def _bm(self, mat):
        k = id(mat)
        if k not in self.bm:
            b = bmesh.new()
            self.bm[k] = (b, mat, b.faces.layers.float.new("acak"), b.loops.layers.uv.new("UVMap"))
            self.urut.append(k)
        return self.bm[k]

    @staticmethod
    def _matriks(pusat, skala, rot):
        R = Euler([math.radians(a) for a in (rot or (0, 0, 0))], "XYZ").to_matrix().to_4x4()
        return Matrix.Translation(Vector(pusat)) @ R @ Matrix.Diagonal(Vector((skala[0], skala[1], skala[2], 1.0)))

    def balok(self, mat, pusat, ukuran, bevel=0.0, seg=1, rot=None, acak=0.0):
        b, _, lay, _ = self._bm(mat)
        res = bmesh.ops.create_cube(b, size=1.0, matrix=self._matriks(pusat, ukuran, rot))
        vs = set(res["verts"])
        for f in {f for v in vs for f in v.link_faces}:
            f[lay] = acak
        if bevel > 0:
            tepi = {e for v in vs for e in v.link_edges}
            _bevel(b, tepi, min(bevel, min(ukuran) * 0.45), seg)

    def silinder(self, mat, pusat, r, h, seg=16, r2=None, rot=None, tutup=True):
        b, _, _, _ = self._bm(mat)
        M = Matrix.Translation(Vector(pusat)) @ Euler([math.radians(a) for a in (rot or (0, 0, 0))], "XYZ").to_matrix().to_4x4()
        res = bmesh.ops.create_cone(b, cap_ends=tutup, cap_tris=False, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=h, matrix=M)
        for f in {f for v in res["verts"] for f in v.link_faces}:
            if len(f.verts) == 4:
                f.smooth = True
        return res

    def bidang(self, mat, sudut, acak=0.0):
        """Bidang 4 titik (urutan menentukan arah normal) dengan UV (0,0)(1,0)(1,1)(0,1)."""
        b, _, lay, uvl = self._bm(mat)
        f = b.faces.new([b.verts.new(Vector(v)) for v in sudut])
        for lp, uv in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
            lp[uvl].uv = uv
        f[lay] = acak
        return f

    def jadi(self):
        obs = []
        for i, k in enumerate(self.urut):
            b, mat, _, _ = self.bm[k]
            me = bpy.data.meshes.new(f"{self.nama}_{i}")
            b.to_mesh(me); b.free()
            me.materials.append(mat)
            obs.append(objek(f"{self.nama}_{i}", me, self.kol))
        self.bm, self.urut = {}, []
        return obs


PALET_FASAD = (("bata", "#6E3426"), ("bata", "#5A3A2C"), ("bata", "#45403B"), ("bata", "#7A4A34"),
               ("plester", "#9A9384"), ("plester", "#6F7780"), ("plester", "#8A6A52"), ("plester", "#B5AE9E"))
PAPAN_TOKO = ("KOPI", "TOKO", "LAUNDRY", "BARBER", "BAKERY", "DINER", "MART", "BOOKS", "OPTIK", "BENGKEL")
WARNA_PAPAN = ("#23402F", "#5A1E1E", "#1E2A44", "#141414", "#D8CFB8", "#6A4A1E")


def _jendela_bidang(R, sy, x0, x1, z0, z1, yf, acak):
    """Bidang kaca menghadap jalan (normal ke -sy), U mengikuti kanan penonton dari jalan."""
    if sy > 0:
        sudut = ((x0, yf, z0), (x1, yf, z0), (x1, yf, z1), (x0, yf, z1))
    else:
        sudut = ((x1, yf, z0), (x0, yf, z0), (x0, yf, z1), (x1, yf, z1))
    R.bidang(R.mat_kaca, sudut, acak)


def _gedung(R, RK, RKT, sy, x0, x1, F0, r, o, papan_teks=None):
    """Satu gedung di sisi jalan: dinding, plinth, etalase/pintu/papan nama/kanopi atau rolling door, jendela atas
    berbingkai + ambang + lintel, unit AC, lis lantai, cornice, pilaster, talang air. Kembalikan info gedung."""
    bw = x1 - x0
    xc = (x0 + x1) / 2
    jenis, warna = r.choice(PALET_FASAD)
    F = F0 + r.choice((0.0, 0.0, 0.08, 0.16))
    H = r.choice((8.2, 10.0, 10.0, 11.5, 13.0))
    m_dinding = bahan(jenis, warna) if jenis == "bata" else bahan("plester", warna, dinding=True, kotor=0.9, tanah=0.8)
    m_trim = bahan("beton", r.choice(("#9A968E", "#B0A890", "#7E7A74")), dinding=True, kotor=0.6, tanah=0.0)
    m_bingkai = bahan("cat", r.choice(("#1E1F22", "#2A2622", "#E2DED4", "#3A3E36")), kasar=0.4)
    m_logam = bahan("logam", "#6A6C70", kasar=0.4)
    Y = lambda k: sy * (F - k)          # k > 0 = maju ke arah jalan
    R.balok(m_dinding, (xc, sy * (F + 0.5), H / 2), (bw, 1.0, H))
    R.balok(m_trim, (xc, Y(0.03), 0.25), (bw, 0.12, 0.5), 0.01)
    # pilaster di ujung gedung (pemisah antar gedung, memberi kedalaman)
    for xp in (x0 + 0.2, x1 - 0.2):
        R.balok(m_trim, (xp, Y(0.03), (H - 0.5) / 2 + 0.5), (0.4, 0.12, H - 0.5), 0.01)
    # ── lantai dasar: etalase + pintu + papan nama ──
    lebar_et = max(1.6, min(bw - 3.0, r.uniform(3.0, 5.0)))
    xe0 = x0 + 0.7
    xe1 = xe0 + lebar_et
    xd0 = xe1 + 0.45
    tutup = r.random() < 0.2
    if tutup:  # toko tutup: rolling door seng
        R.balok(bahan("seng", r.choice(("#8E9196", "#6E7A6E", "#9A8A70"))), ((xe0 + xe1) / 2, Y(0.02), 1.7), (lebar_et, 0.04, 2.4))
        R.balok(m_logam, ((xe0 + xe1) / 2, Y(0.1), 2.95), (lebar_et + 0.2, 0.22, 0.25), 0.02)
    else:
        _jendela_bidang(RKT, sy, xe0, xe1, 0.55, 2.9, Y(0.005), r.random())
        for xm in [xe0, xe1] + [xe0 + k * (lebar_et / round(lebar_et / 1.6)) for k in range(1, int(round(lebar_et / 1.6)))]:
            R.balok(m_bingkai, (xm, Y(0.05), 1.72), (0.08, 0.14, 2.4), 0.008)
        for zm in (0.55, 2.9):
            R.balok(m_bingkai, ((xe0 + xe1) / 2, Y(0.05), zm), (lebar_et + 0.08, 0.14, 0.08), 0.008)
    # pintu + kusen + kaca atas
    m_pintu = bahan("kayu", r.choice(("#3A2416", "#24180F", "#4A3A2A"))) if r.random() < 0.6 else m_bingkai
    R.balok(m_pintu, (xd0 + 0.5, Y(0.03), 1.15), (1.0, 0.06, 2.3), 0.01)
    if r.random() < 0.6:
        _jendela_bidang(RKT, sy, xd0 + 0.15, xd0 + 0.85, 1.3, 2.1, Y(0.065), r.random())
    for xk in (xd0 - 0.04, xd0 + 1.04):
        R.balok(m_bingkai, (xk, Y(0.06), 1.17), (0.08, 0.14, 2.42), 0.008)
    R.balok(m_bingkai, (xd0 + 0.5, Y(0.06), 2.36), (1.16, 0.14, 0.1), 0.008)
    R.silinder(m_logam, (xd0 + 0.85, Y(0.09), 1.05), 0.018, 0.12, 8, rot=(90, 0, 0))
    # papan nama toko
    lebar_p = min(bw - 0.6, lebar_et + 1.8)
    xp = xe0 - 0.2 + lebar_p / 2
    m_papan = bahan("cat", r.choice(WARNA_PAPAN), kasar=0.45)
    R.balok(m_papan, (xp, Y(0.07), 3.35), (lebar_p, 0.14, 0.65), 0.015)
    if papan_teks:
        t = teks(f"papan{sy}_{int(x0)}", papan_teks, 0.34, (xp, Y(0.16), 3.35),
                 bahan("cat", "#EDE6D2", kasar=0.4), (90, 0, 0 if sy > 0 else 180), "Set", 0.02)
    if not tutup and r.random() < 0.55:  # kanopi kain bergaris, ujung luar lebih rendah
        R.balok(bahan("kain_garis", r.choice(("#7A1E22", "#1E4A2E", "#22305A", "#6A5A1A")), aksen="#E9E2D0"),
                ((xe0 + xe1) / 2, Y(0.62), 2.98), (lebar_et + 0.5, 1.15, 0.04), rot=(20 * sy, 0, 0))
    # ── lantai atas: jendela berbingkai ──
    lis = r.random() < 0.7
    if lis:
        R.balok(m_trim, (xc, Y(0.04), 4.0), (bw, 0.12, 0.14), 0.01)
    n_lantai = int((H - 4.4) // 3.0)
    n_bay = max(1, int(round((bw - 0.8) / r.uniform(2.9, 3.6))))
    wj = r.choice((1.0, 1.2, 1.2, 1.4))
    hj = r.choice((1.5, 1.6, 1.8))
    transom = r.random() < 0.4
    for L in range(n_lantai):
        zf = 4.0 + L * 3.0
        z0, z1 = zf + 0.85, zf + 0.85 + hj
        for k in range(n_bay):
            xb = x0 + 0.4 + (bw - 0.8) * (k + 0.5) / n_bay
            a = r.random()
            _jendela_bidang(RK, sy, xb - wj / 2, xb + wj / 2, z0, z1, Y(0.004), a)
            R.balok(m_bingkai, (xb, Y(0.03), z1 + 0.035), (wj + 0.14, 0.1, 0.07), 0.006)
            R.balok(m_bingkai, (xb, Y(0.03), z0 - 0.035), (wj + 0.14, 0.1, 0.07), 0.006)
            for sx in (-1, 1):
                R.balok(m_bingkai, (xb + sx * (wj / 2 + 0.035), Y(0.03), (z0 + z1) / 2), (0.07, 0.1, hj), 0.006)
            if wj >= 1.2:
                R.balok(m_bingkai, (xb, Y(0.02), (z0 + z1) / 2), (0.05, 0.06, hj), 0.005)
            if transom:
                R.balok(m_bingkai, (xb, Y(0.02), z0 + hj * 0.7), (wj, 0.06, 0.05), 0.005)
            R.balok(m_trim, (xb, Y(0.09), z0 - 0.105), (wj + 0.32, 0.2, 0.07), 0.01)       # ambang
            R.balok(m_trim, (xb, Y(0.02), z1 + 0.16), (wj + 0.32, 0.06, 0.18), 0.008)      # lintel
            if r.random() < 0.13:  # unit AC di bawah jendela
                R.balok(bahan("cat", "#BDBDB8", kasar=0.5), (xb + r.uniform(-0.2, 0.2), Y(0.2), z0 - 0.5), (0.75, 0.34, 0.46), 0.02)
                R.balok(m_logam, (xb, Y(0.37), z0 - 0.5), (0.6, 0.01, 0.34))
    # cornice + coping atap
    R.balok(m_trim, (xc, Y(0.15), H - 0.2), (bw + 0.02, 0.36, 0.3), 0.02)
    R.balok(m_trim, (xc, Y(0.2), H + 0.02), (bw + 0.04, 0.46, 0.08), 0.01)
    if r.random() < 0.4:  # talang air
        R.silinder(m_logam, (x1 - 0.55, Y(0.12), H / 2), 0.05, H - 0.4, 10)
    return {"x0": x0, "x1": x1, "F": F, "H": H}


def set_jalan(o):
    """Jalan kota (Des 2026, model lebih rinci): aspal bermarka (garis putus 3 m/9 m, zebra), talang, kerb berbevel,
    trotoar berlempeng, deretan gedung berbeda tinggi/bahan/kemunduran dengan etalase, papan nama, kanopi, jendela
    berbingkai + ambang + lintel, AC, cornice; lampu jalan, tong sampah, hidran, bangku, tutup got, mobil."""
    w_jalan, p = 8.0, 84.0
    basah = float(o.get("basah", 0.9))
    r = random.Random(int(o.get("seed_kota", 7)))
    kotak("jalan_aspal", (p, w_jalan, 0.1), (0, 0, -0.05),
          bahan("aspal", "#2A2A2C", basah=basah, marka={"lebar": w_jalan, "zebra": 14.0}, jejak=(-2.75, -1.25, 1.25, 2.75)))
    kotak("tanah_jauh", (420, 420, 0.1), (0, 0, -0.16), bahan("beton", "#262624"))
    F0 = w_jalan / 2 + 2.6
    R = Rakit("kota")
    RK = Rakit("jendela_g")
    RK.mat_kaca = bahan("jendela", "#FFB866")
    RK_toko = Rakit("jendela_g_toko")
    RK_toko.mat_kaca = bahan("jendela", "#FFC27A", toko=True, kuat=4.0)
    m_kerb = bahan("beton", "#8A8780", basah=basah * 0.4)
    m_trot = bahan("beton", "#6E6B66", basah=min(0.5, basah * 0.6), ubin=1.5)
    m_talang = bahan("beton", "#46443F", basah=basah)
    gedung = {}
    kata = list(PAPAN_TOKO)
    r.shuffle(kata)
    for sy in (-1, 1):
        R.balok(m_talang, (0, sy * (w_jalan / 2 - 0.15), 0.003), (p, 0.3, 0.006))
        R.balok(m_kerb, (0, sy * (w_jalan / 2 + 0.09), 0.0), (p, 0.18, 0.2), 0.02, 2)
        kotak(f"trotoar{sy}", (p, 2.42, 0.2), (0, sy * (w_jalan / 2 + 0.18 + 1.21), 0.0), m_trot)
        x = -p / 2
        gedung[sy] = []
        while x < p / 2 - 0.5:
            bw = r.uniform(9.0, 15.5)
            if p / 2 - (x + bw) < 7.0:
                bw = p / 2 - x
            # papan nama berteks di gedung dekat area main; gedung tempat neon OPEN (x = 3, sisi +y) tanpa teks
            tuan_neon = sy > 0 and x <= 3.0 <= x + bw
            teks_p = kata.pop() if (kata and -24 < x < 20 and not tuan_neon) else None
            g = _gedung(R, RK, RK_toko, sy, x, x + bw, F0, r, o, teks_p)
            gedung[sy].append(g)
            x += bw
    R.jadi(); RK.jadi(); RK_toko.jadi()
    # lampu jalan + sorot + berkas palsu
    for sy in (-1, 1):
        for i in range(8):
            x = -35 + i * 10
            buat_benda("lampu_jalan", f"tiang{sy}_{i}", (x, sy * (w_jalan / 2 + 0.4), 0.1), 0 if sy > 0 else 180)
            lampu(f"lampu_jalan{sy}_{i}", "SPOT", (x, sy * (w_jalan / 2 - 0.5), 4.0), 1500, "2100K", 0.1, None, 95, peran="praktis", blend=0.6)
            sinar_kerucut(f"sinar_jalan{sy}_{i}", (x, sy * (w_jalan / 2 - 0.5), 4.0), (0, 0, -1), 4.0, 1.9, "#FFB060", 0.6, 0.14)
    # perabot jalan (dekat dinding/kerb, jauh dari area main di sekitar x -10..2)
    for jenis_b, (x, sy, dd, rot) in (("tong_sampah", (-17.5, -1, 2.3, 0)), ("tong_sampah", (9.5, 1, 2.3, 0)),
                                      ("hidran", (16.5, -1, 0.5, 0)), ("bangku", (21.0, 1, 2.2, 0)),
                                      ("kotak_surat", (-22.0, 1, 2.1, 0)), ("bolar", (12.2, -1, 0.45, 0)),
                                      ("bolar", (15.8, -1, 0.45, 0)), ("bolar", (12.2, 1, 0.45, 0)), ("bolar", (15.8, 1, 0.45, 0))):
        buat_benda(jenis_b, f"{jenis_b}_{int(x)}_{sy}", (x, sy * (w_jalan / 2 + dd), 0.1), 180 if sy > 0 else 0)
    for i, (x, y) in enumerate(((-1.5, 1.6), (19.0, -1.7), (-26.0, 0.4))):
        silinder(f"tutup_got{i}", 0.34, 0.02, (x, y, 0.0), bahan("karat", "#3C3C3E", kasar=0.45), 32, 0.004)
    # neon toko menempel di gedung pada x = 3 (sisi +y)
    gf = next((g["F"] for g in gedung[1] if g["x0"] <= 3.0 <= g["x1"]), F0)
    buat_benda("neon", "neon_toko", (3.0, gf - 0.17, 3.35), 0, o={"teks": o.get("teks_neon", "OPEN"), "warna": o.get("warna_neon", "#2AF0FF"), "lebar": 2.0, "ukuran": 0.5})
    lampu("neon_toko_pendar", "AREA", (3.0, gf - 0.85, 3.35), 200, o.get("warna_neon", "#2AF0FF"), (2.0, 0.6), (-90, 0, 0), peran="neon")
    buat_benda("mobil", "mobil", (-6.0, 1.9, 0), 90, o={"warna": "#1A1E26"})
    if o.get("polisi"):
        buat_benda("mobil", "mobil_polisi", (7.0, -1.8, 0), 95, o={"warna": "#E8E8EC", "polisi": True})
    lampu("langit", "SUN", (0, 0, 20), 0.35, "9000K", 3, (40, 0, 30), peran="isi")
    tempat = {"trotoar_1": (0, -(w_jalan / 2 + 1.0), 0.1), "trotoar_2": (0, w_jalan / 2 + 1.0, 0.1), "jalan_tengah": (0, 0, 0),
              "dekat_mobil": (-6.0, 0.2, 0)}
    return {"tempat": tempat, "batas": (-19, 19, -w_jalan / 2 - 2.2, w_jalan / 2 + 2.2, 0.15, 12),
            "establishing": {"posisi": (-9, -5.1, 3.45), "target": (0, 1.0, 1.0), "lensa": 20},
            "lantai": "aspal", "suasana": "jalan_hujan", "dalam": False, "fokus_debu": (0, 0, 1.5), "ukuran_debu": (10, 8, 3),
            "acuan_matahari": 0.0, "ngarai": True}


def set_ruang(o):
    lx, ly, tg = 5.5, 5.5, 3.0
    _ruangan("ruang", lx, ly, tg, bahan("papan", "#5A4030"), bahan("plester", o.get("warna_dinding", "#5E6458")), bahan("plester", "#3A3C36"))
    buat_benda("meja", "meja", (0, 0, 0), 0, o={"panjang": 1.5, "lebar": 0.85})
    buat_benda("kursi", "kursi_a", (0, -0.9, 0), 180)
    buat_benda("kursi", "kursi_b", (0, 0.9, 0), 0)
    buat_benda("lampu_gantung", "lampu_ruang", (0, 0, 2.0), o={"tinggi_plafon": tg})
    lampu("lampu_ruang_spot", "SPOT", (0, 0, 1.88), 650, "2800K", 0.06, None, 80, peran="praktis", blend=0.5)
    sinar_kerucut("sinar_ruang", (0, 0, 1.88), (0, 0, -1), 1.9, 1.1, "#FFC98A", 0.9, 0.2)
    # jendela kerai: cahaya dingin bergaris di dinding
    buat_benda("jendela", "jendela", (-lx / 2 + 0.06, 1.2, 1.6), 90, o={"lebar": 1.4, "tinggi": 1.3, "jeruji": False, "pendar": 1.0})
    for i in range(9):  # kerai: lampu di belakangnya membuat garis cahaya khas noir
        kotak(f"kerai{i}", (0.03, 1.4, 0.05), (-lx / 2 + 0.22, 1.2, 1.0 + i * 0.14), bahan("cat", "#B8B0A0"), 0.0, rot=(0, 25, 0))
    lp = lampu("bulan_kerai", "AREA", (-lx / 2 + 0.12, 1.2, 1.65), 700, "7500K", (0.3, 1.4), None, peran="jendela")
    lp.rotation_euler = (0, math.radians(-75), 0)
    lampu("isi_ruang", "AREA", (1.5, -2.0, 2.8), 30, "4500K", (2, 2), peran="isi")
    buat_benda("pintu", "pintu", (1.6, ly / 2 - 0.03, 0), 180)
    buat_benda("lemari_arsip", "lemari_arsip", (lx / 2 - 0.36, ly / 2 - 0.9, 0), -90)
    buat_benda("papan_gabus", "papan_gabus", (-0.9, ly / 2 - 0.03, 1.6), 0)
    buat_benda("jam_dinding", "jam_dinding", (lx / 2 - 0.03, -0.6, 2.25), -90)
    tempat = {"kursi_a": (0, -0.9, 0), "kursi_b": (0, 0.9, 0), "meja": (0, 0, 0.77), "jendela": (-lx / 2 + 0.8, 1.2, 0),
              "pintu": (1.6, ly / 2 - 0.9, 0), "tengah": (1.2, -1.2, 0)}
    return {"tempat": tempat, "batas": (-lx / 2 + 0.25, lx / 2 - 0.25, -ly / 2 + 0.25, ly / 2 - 0.25, 0.2, tg - 0.15),
            "establishing": {"posisi": (2.3, -2.4, 2.4), "target": (-0.2, 0.3, 0.9), "lensa": 18},
            "lantai": "kayu", "suasana": "noir_hangat", "dalam": True, "fokus_debu": (0, 0, 1.4), "ukuran_debu": (4, 4, 2.2)}


def set_asrama(o):
    lx, ly, tg = 18.0, 14.0, 6.0
    _ruangan("asrama", lx, ly, tg, bahan("beton", "#6A6E6A", basah=0.15), bahan("plester", o.get("warna_dinding", "#2E6A6A")), bahan("beton", "#3A3E3E"))
    n = 0
    for sy in (-1, 1):
        for i in range(7):
            x = -7.5 + i * 2.5
            buat_benda("ranjang_susun", f"ranjang{n}", (x, sy * (ly / 2 - 1.3), 0), 0, o={"tingkat": 3})
            n += 1
    for i in range(4):
        for j in range(2):
            x, y = -6 + i * 4, -2.5 + j * 5
            buat_benda("tabung_neon", f"neon{i}{j}", (x, y, tg - 0.3), 0, o={"panjang": 2.2, "warna": "#DFF6FF", "kuat": 30})
            lampu(f"neon{i}{j}_l", "AREA", (x, y, tg - 0.4), 220, "6800K", (2.2, 0.2), peran="praktis")
    lampu("aksen", "AREA", (0, 0, tg - 0.2), 80, o.get("warna_aksen", "#FF3E9A"), (6, 2), peran="neon")
    tempat = {"tengah": (0, 0, 0), "depan": (0, -3.5, 0), "belakang": (0, 3.5, 0), "ranjang_1": (-7.5, -ly / 2 + 2.6, 0)}
    return {"tempat": tempat, "batas": (-lx / 2 + 0.3, lx / 2 - 0.3, -ly / 2 + 0.3, ly / 2 - 0.3, 0.2, tg - 0.3),
            "establishing": {"posisi": (-8.0, -6.2, 4.6), "target": (0, 0.8, 0.8), "lensa": 16},
            "lantai": "beton", "suasana": "dingin_teal", "dalam": True, "fokus_debu": (0, 0, 2.0), "ukuran_debu": (12, 10, 4)}


def set_kosong(o):
    kotak("panggung", (30, 30, 0.1), (0, 0, -0.05), bahan("gelap", "#0A0A0C", kasar=0.15))
    lampu("sorot", "SPOT", (0, -0.5, 5.0), 1800, o.get("warna", "5200K"), 0.05, None, 35, peran="praktis", blend=0.3)
    sinar_kerucut("sinar_sorot", (0, -0.5, 5.0), (0, 0.1, -1), 5.0, 1.6, "#FFF2DD", 1.0, 0.25)
    return {"tempat": {"tengah": (0, 0, 0)}, "batas": (-14, 14, -14, 14, 0.15, 12),
            "establishing": {"posisi": (0, -7.0, 2.2), "target": (0, 0, 1.0), "lensa": 35},
            "lantai": "beton", "suasana": "kosong", "dalam": True, "fokus_debu": (0, 0, 2.0), "ukuran_debu": (3, 3, 4)}


def _kotak_bm(bm, pusat, ukuran, yaw=0.0):
    """Tambah balok ke bmesh bersama (banyak benda kecil -> satu objek, render & bangun jauh lebih cepat)."""
    M = Matrix.Translation(Vector(pusat)) @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Diagonal(Vector((ukuran[0], ukuran[1], ukuran[2], 1.0)))
    bmesh.ops.create_cube(bm, size=1.0, matrix=M)


def set_ring(o):
    """Ring tinju di arena gelap. Kanvas di z=0 (tokoh berdiri di atasnya), lantai arena 1,25 m di bawah, tali 3 tingkat,
    tiang + bantalan sudut merah/biru, penonton bertingkat (siluet), rangka lampu di atas ring, berkas cahaya kabut."""
    r_ = 3.25          # pusat ring -> tiang
    lebar = 7.6        # platform termasuk apron
    zl = -1.25         # lantai arena
    sisi4 = ((0, 1), (0, -1), (1, 0), (-1, 0))
    kotak("arena_lantai", (44, 44, 0.1), (0, 0, zl - 0.05), bahan("beton", "#2B2622", basah=0.3))
    kotak("ring_dasar", (lebar, lebar, -zl - 0.08), (0, 0, (zl - 0.08) / 2), bahan("kain", o.get("warna_rok", "#17151B")))
    kotak("ring_kanvas", (lebar, lebar, 0.08), (0, 0, -0.04), bahan("kain", o.get("warna_kanvas", "#B2A795")))
    bp = bahan("plastik", o.get("warna_bibir", "#741118"), kasar=0.35)
    for i, (sx_, sy_) in enumerate(sisi4):
        uk = (lebar + 0.12, 0.12, 0.12) if sx_ == 0 else (0.12, lebar + 0.12, 0.12)
        kotak(f"ring_bibir{i}", uk, (sx_ * lebar / 2, sy_ * lebar / 2, -0.02), bp, 0.03)
    # tiang + bantalan sudut (merah & biru berseberangan, dua sudut netral putih)
    besi = bahan("logam", "#2B2B30", kasar=0.3)
    warna_sudut = {(-1, 1): o.get("sudut_merah", "#B3141E"), (1, -1): o.get("sudut_biru", "#1C3FA6")}
    for sx_ in (-1, 1):
        for sy_ in (-1, 1):
            silinder(f"tiang_{sx_}_{sy_}", 0.07, 1.6, (sx_ * r_, sy_ * r_, 0.8), besi, 16, 0.01)
            wsud = warna_sudut.get((sx_, sy_), "#E8E3DA")
            kotak(f"bantal_{sx_}_{sy_}", (0.26, 0.26, 1.0), (sx_ * (r_ - 0.13), sy_ * (r_ - 0.13), 0.87),
                  bahan("plastik", wsud, kasar=0.3), 0.06, rot=(0, 0, 45))
    # tali 3 tingkat + pengikat tegak
    warna_tali = o.get("warna_tali", ["#B8141F", "#ECE8E0", "#B8141F"])
    for k, h in enumerate((0.46, 0.86, 1.26)):
        m = bahan("plastik", warna_tali[k % len(warna_tali)], kasar=0.3)
        for i, (sx_, sy_) in enumerate(sisi4):
            if sx_ == 0:
                silinder(f"tali{k}_{i}", 0.024, 2 * r_ - 0.2, (0, sy_ * r_, h), m, 12, rot=(0, 90, 0))
            else:
                silinder(f"tali{k}_{i}", 0.024, 2 * r_ - 0.2, (sx_ * r_, 0, h), m, 12, rot=(90, 0, 0))
    for i, (sx_, sy_) in enumerate(sisi4):
        for d_ in (-1.1, 1.1):
            x_, y_ = (d_, sy_ * r_) if sx_ == 0 else (sx_ * r_, d_)
            kotak(f"pengikat{i}_{d_}", (0.05, 0.05, 0.86), (x_, y_, 0.86), bahan("plastik", "#ECE8E0", kasar=0.5))
    # penonton bertingkat: siluet avatar duduk/berdiri, sebagian mengangkat tangan
    r = random.Random(int(o.get("seed_penonton", 11)))
    mat_b = [bahan("plastik", w, kasar=0.6) for w in ("#24201F", "#2F2A33", "#3A2C26", "#1E2430", "#40302A")]
    mat_k = [bahan("plastik", w, kasar=0.5) for w in ("#C99A72", "#8A5E40", "#E3B58A", "#5C3E2C")]
    bm_b = [bmesh.new() for _ in mat_b]
    bm_k = [bmesh.new() for _ in mat_k]
    bm_t = bmesh.new()
    for baris in range(int(o.get("baris_penonton", 6))):
        jarak = 5.7 + baris * 0.95
        zt = zl + baris * 0.42
        for sx_, sy_ in sisi4:
            if baris:
                p_ = 2 * jarak + 0.95
                _kotak_bm(bm_t, (sx_ * jarak, sy_ * jarak, (zt + zl) / 2), (p_, 0.95, zt - zl) if sx_ == 0 else (0.95, p_, zt - zl))
            tx, ty = -sy_, sx_
            yaw = math.atan2(-sx_, sy_)
            fx, fy = -sx_, -sy_
            n_ = int(2 * jarak / 0.62)
            for q in range(n_):
                if r.random() < 0.12:
                    continue
                u = -jarak + (q + 0.5) * (2 * jarak / n_) + r.uniform(-0.08, 0.08)
                bx, by = sx_ * jarak + tx * u + r.uniform(-0.06, 0.06), sy_ * jarak + ty * u + r.uniform(-0.06, 0.06)
                yw = yaw + math.radians(r.uniform(-18, 18))
                berdiri = r.random() < 0.12
                s_ = r.uniform(0.92, 1.08)
                zb = zt + (0.95 if berdiri else 0.73) * s_
                bb = bm_b[r.randrange(len(bm_b))]
                _kotak_bm(bb, (bx, by, zb), (0.52 * s_, 0.28 * s_, 0.56 * s_), yw)
                if not berdiri:
                    _kotak_bm(bb, (bx + fx * 0.2, by + fy * 0.2, zt + 0.47), (0.46 * s_, 0.42, 0.17), yw)
                bmesh.ops.create_cone(bm_k[r.randrange(len(bm_k))], cap_ends=True, cap_tris=False, segments=10, radius1=0.155 * s_,
                                      radius2=0.155 * s_, depth=0.30 * s_, matrix=Matrix.Translation((bx, by, zb + 0.46 * s_)))
                if r.random() < 0.14:  # tangan terangkat
                    sd = r.choice((-1, 1)) * 0.33 * s_
                    _kotak_bm(bb, (bx + tx * sd, by + ty * sd, zb + 0.55 * s_), (0.15, 0.15, 0.58 * s_), yw)
    for i, (bm_, m_) in enumerate(zip(bm_b, mat_b)):
        _jadi_objek(f"penonton_badan{i}", bm_, m_, (0, 0, 0), "Set", None)
    for i, (bm_, m_) in enumerate(zip(bm_k, mat_k)):
        _jadi_objek(f"penonton_kepala{i}", bm_, m_, (0, 0, 0), "Set", None)
    _jadi_objek("tribun", bm_t, bahan("beton", "#1C1A18"), (0, 0, 0), "Set", None)
    # dinding arena jauh + deretan lampu balkon hangat (bokeh di latar)
    dg = bahan("beton", "#15120F")
    for i, (sx_, sy_) in enumerate(sisi4):
        kotak(f"arena_dinding{i}", (30, 0.3, 10) if sx_ == 0 else (0.3, 30, 10), (sx_ * 14.5, sy_ * 14.5, zl + 5), dg)
    bm_l = bmesh.new()
    for sx_, sy_ in sisi4:
        for k in range(18):
            u = -12.8 + k * 1.5 + (0.75 if (sx_ + sy_) > 0 else 0)
            x_, y_ = (u, sy_ * 14.2) if sx_ == 0 else (sx_ * 14.2, u)
            bmesh.ops.create_uvsphere(bm_l, u_segments=10, v_segments=6, radius=0.08, matrix=Matrix.Translation((x_, y_, zl + 4.4)))
    _jadi_objek("lampu_balkon", bm_l, bahan("emisi", "#FFB066", kuat=22), (0, 0, 0), "Set", None, halus_semua=True)
    # rangka lampu di atas ring + kepala lampu yang tampak menyala
    zr = 5.2
    rg = bahan("logam", "#1E1E22", kasar=0.45)
    for i, (sx_, sy_) in enumerate(sisi4):
        kotak(f"rangka{i}", (5.8, 0.22, 0.22) if sx_ == 0 else (0.22, 5.8, 0.22), (sx_ * 2.8, sy_ * 2.8, zr), rg)
    kotak("rangka_x", (5.6, 0.14, 0.14), (0, 0, zr + 0.04), rg)
    kotak("rangka_y", (0.14, 5.6, 0.14), (0, 0, zr + 0.04), rg)
    for sx_ in (-1, 1):
        for sy_ in (-1, 1):
            silinder(f"gantungan_{sx_}_{sy_}", 0.02, 6.0, (sx_ * 2.8, sy_ * 2.8, zr + 3.1), rg, 8)
    em = bahan("emisi", "#FFD7A0", kuat=float(o.get("kuat_lampu_tampak", 40)))
    rumah = bahan("logam", "#151517", kasar=0.4)
    for i, (sx_, sy_) in enumerate(sisi4):
        for j_, d_ in enumerate((-1.8, 0.0, 1.8)):
            x_, y_ = (d_, sy_ * 2.8) if sx_ == 0 else (sx_ * 2.8, d_)
            silinder(f"lampu_rumah{i}{j_}", 0.16, 0.30, (x_, y_, zr - 0.24), rumah, 16)
            silinder(f"lampu_muka{i}{j_}", 0.13, 0.02, (x_, y_, zr - 0.40), em, 16)
    # cahaya: kotak lampu besar di atas ring (kunci lembut) + 4 sorot sudut (silang keras) + isi arena redup
    lampu("ring_atas", "AREA", (0, 0, zr - 0.45), float(o.get("kuat_atas", 1500)), "3000K", (4.4, 4.4), (0, 0, 0), peran="praktis")
    for i, (sx_, sy_) in enumerate(((1, 1), (-1, 1), (1, -1), (-1, -1))):
        p_ = (sx_ * 2.7, sy_ * 2.7, zr - 0.3)
        sp_ = lampu(f"ring_sorot{i}", "SPOT", p_, float(o.get("kuat_sorot", 520)), "2800K", 0.12, None, 34, peran="praktis", blend=0.5)
        tuju = (-sx_ * 0.3, -sy_ * 0.3, 1.1)
        arahkan(sp_, tuju)
        sinar_kerucut(f"sinar_sorot{i}", p_, Vector(tuju) - Vector(p_), 5.8, 1.15, "#FFC98A", 0.7, 0.10)
    sinar_kerucut("sinar_atas", (0, 0, zr - 0.45), (0, 0, -1), 4.7, 2.7, "#FFD6A0", 0.45, 0.05, 2.3)
    lampu("isi_arena", "AREA", (0, 0, 9.0), float(o.get("kuat_isi", 320)), "3200K", (24, 24), (0, 0, 0), peran="isi")
    # titik kilat kamera: fotografer di tepi ring + ponsel penonton
    kilat = []
    for k in range(26):
        if k < 12:
            a_ = r.uniform(0, 2 * math.pi); d_ = r.uniform(4.3, 5.0); z_ = zl + r.uniform(1.2, 1.6)
        else:
            a_ = r.uniform(0, 2 * math.pi); d_ = r.uniform(6.2, 10.2); z_ = zl + 0.42 * (d_ - 5.7) / 0.95 + r.uniform(1.1, 1.6)
        kilat.append((math.cos(a_) * d_, math.sin(a_) * d_, z_))
    tempat = {"tengah": (0, 0, 0), "sudut_merah": (-2.55, 2.55, 0), "sudut_biru": (2.55, -2.55, 0),
              "sudut_putih_1": (2.55, 2.55, 0), "sudut_putih_2": (-2.55, -2.55, 0), "kiri": (-0.7, 0, 0), "kanan": (0.7, 0, 0)}
    return {"tempat": tempat, "batas": (-13, 13, -13, 13, -1.0, 9.0),
            "establishing": {"posisi": (5.8, -7.0, 2.9), "target": (0, 0, 0.7), "lensa": 22},
            "lantai": "kayu", "suasana": "ring_hangat", "dalam": True, "fokus_debu": (0, 0, 1.8), "ukuran_debu": (6.4, 6.4, 3.4),
            "kilat_pos": kilat}


SET = {"bar": set_bar, "lorong": set_lorong, "jalan_malam": set_jalan, "ruang": set_ruang, "asrama": set_asrama, "kosong": set_kosong,
       "ring": set_ring}

# ════════════════ cahaya: 6 preset horor sinematik (Des 2026, referensi/cahaya-horor.md) ════════════════
# Semua suasana (nama lama juga) memakai salah satu preset di blender/cahaya_horor.py:
# EARLY_MORNING · MIDDAY · SUNSET · NIGHT · RAINY · VOLUMETRIC_FOG. Alias nama ada di blender/preset_cahaya.json.
if DIR not in sys.path:
    sys.path.insert(0, DIR)
import cahaya_horor as HL  # noqa: E402

with open(os.path.join(DIR, "preset_cahaya.json"), encoding="utf-8") as _fh:
    PRESET_CAHAYA = json.load(_fh)

# petunjuk untuk mesin animasi (bukan bagian preset cahaya): siang = lampu jalan/jendela padam di set luar,
# emisi_jendela = pengali kaca jendela menyala, rim = energi rim per shot, jendela = pengali cahaya jendela set dalam
PRESET_MESIN = {
    "EARLY_MORNING": {"siang": True, "emisi_jendela": 0.0, "rim": 80, "jendela": 1.6},
    "MIDDAY": {"siang": True, "emisi_jendela": 0.0, "rim": 60, "jendela": 2.0},
    "SUNSET": {"siang": False, "emisi_jendela": 0.4, "rim": 140, "jendela": 1.2},
    "NIGHT": {"siang": False, "emisi_jendela": 1.0, "rim": 220, "jendela": 1.0},
    "RAINY": {"siang": False, "emisi_jendela": 0.8, "rim": 200, "jendela": 1.0},
    "VOLUMETRIC_FOG": {"siang": False, "emisi_jendela": 0.8, "rim": 160, "jendela": 1.2},
}


def nama_suasana(nama):
    """Nama suasana apa pun (lama, Indonesia, Inggris) -> kunci preset cahaya horor."""
    n = str(nama or "").strip().lower()
    if n.upper() in HL.PRESETS:
        return n.upper()
    return PRESET_CAHAYA["alias"].get(n, PRESET_CAHAYA["bawaan"])


def info_suasana(nama):
    """Bawaan yang dibaca bangun() sebelum set dibangun: basah & hujan dari preset."""
    key = nama_suasana(nama)
    P = HL.PRESETS[key]
    tanpa_hujan = str(nama or "").strip().lower() in PRESET_CAHAYA.get("tanpa_hujan", [])
    return {"preset": key, "basah": float(P["wet"]["amount"]), "hujan": bool(P.get("rain")) and not tanpa_hujan}


def _azimut_acuan(set_info):
    """Arah pandang utama set (derajat dari +X): patokan arah matahari relatif."""
    if set_info.get("acuan_matahari") is not None:
        return float(set_info["acuan_matahari"])
    es = set_info.get("establishing") or {}
    p, t = es.get("posisi"), es.get("target")
    if p and t:
        return math.degrees(math.atan2(t[1] - p[1], t[0] - p[0]))
    return 0.0


def _menuju_matahari(elev, azim):
    e, a = math.radians(elev), math.radians(azim)
    return Vector((math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)))


def _skala_emisi(objs, kali):
    sudah = set()
    for ob in objs:
        for slot in getattr(ob, "material_slots", []):
            m = slot.material
            if m is None or m.name in sudah or not getattr(m, "node_tree", None):
                continue
            sudah.add(m.name)
            for nd in m.node_tree.nodes:
                if nd.type == "EMISSION":
                    nd.inputs["Strength"].default_value *= kali
                elif nd.type == "VALUE" and nd.name.startswith("skala_emisi"):
                    nd.outputs[0].default_value *= kali


def _soket(node, ident):
    for s_ in list(node.inputs) + list(node.outputs):
        if s_.identifier == ident:
            return s_
    raise KeyError(ident)


def pasang_kabut_cepat(warna, maks, mulai, jarak):
    """Kabut jarak murah: lintasan mist dicampur ke warna kabut di kompositor (hampir tanpa tambahan waktu render)."""
    sc = bpy.context.scene
    ms = sc.world.mist_settings
    ms.start, ms.depth = mulai, jarak
    try:
        ms.falloff = "QUADRATIC"
    except Exception:
        pass
    sc.view_layers[0].use_pass_mist = True
    if not hasattr(sc, "compositing_node_group"):  # Blender 4.x: pohon kompositor lama milik scene
        sc.use_nodes = True
        tr = sc.node_tree
        for nd in list(tr.nodes):
            tr.nodes.remove(nd)
        rl = tr.nodes.new("CompositorNodeRLayers")
        comp = tr.nodes.new("CompositorNodeComposite")
        kali = tr.nodes.new("CompositorNodeMath"); kali.operation = "MULTIPLY"; kali.use_clamp = True
        kali.inputs[1].default_value = maks
        tr.links.new(rl.outputs["Mist"], kali.inputs[0])
        mix = tr.nodes.new("CompositorNodeMixRGB"); mix.blend_type = "MIX"
        tr.links.new(kali.outputs[0], mix.inputs[0])
        tr.links.new(rl.outputs["Image"], mix.inputs[1])
        mix.inputs[2].default_value = hex_lin(warna)
        tr.links.new(mix.outputs[0], comp.inputs[0])
        sc.render.use_compositing = True
        return
    ng = bpy.data.node_groups.new("KabutCepat", "CompositorNodeTree")
    ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = ng.nodes.new("CompositorNodeRLayers")
    out = ng.nodes.new("NodeGroupOutput")
    kali = ng.nodes.new("ShaderNodeMath"); kali.operation = "MULTIPLY"; kali.use_clamp = True
    kali.inputs[1].default_value = maks
    ng.links.new(rl.outputs["Mist"], kali.inputs[0])
    mix = ng.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MIX"
    ng.links.new(kali.outputs[0], _soket(mix, "Factor_Float"))
    ng.links.new(rl.outputs["Image"], _soket(mix, "A_Color"))
    _soket(mix, "B_Color").default_value = hex_lin(warna)
    ng.links.new(_soket(mix, "Result_Color"), out.inputs[0])
    sc.compositing_node_group = ng
    sc.render.use_compositing = True


def terapkan_suasana(nama, kabut_mode="cepat", kekuatan_kabut=1.0, set_info=None, so=None):
    """Pasang satu dari 6 preset cahaya horor (blender/cahaya_horor.py) di set mesin:
    world (gradasi langit + boost kamera), matahari/bulan + lampu rig key/fill/rim (set luar, relatif arah pandang
    utama set), lampu set sebagai practical, kabut (cepat = mist kompositor, volume = Principled Volume di kubus,
    mati), permukaan basah, look & eksposur. Nama suasana lama dipetakan lewat preset_cahaya.json."""
    set_info, so = set_info or {}, so or {}
    key = nama_suasana(nama)
    P = HL.PRESETS[key]
    pm = PRESET_MESIN[key]
    luar = not set_info.get("dalam", True)
    sc = bpy.context.scene
    sc["hl_ground_z"] = float(set_info.get("lantai_z", 0.0))
    lv = P["practicals"]
    lampu_luar = max(lv.get("porch", 0.0), lv.get("interior", 0.0))
    # 1) lampu bawaan set = practical (punya sumber yang terlihat). Lampu bertag hl_practical diatur HL.set_practicals.
    for ob in bpy.data.objects:
        if ob.type != "LIGHT" or "peran" not in ob or ob.get("hl_practical"):
            continue
        peran = ob["peran"]
        kali = 1.0
        if peran in ("praktis", "neon"):
            kali = lampu_luar if luar else 1.0          # set dalam: lampu ruangan selalu menyala
        elif peran == "jendela":
            if luar:                                     # cahaya dari dalam rumah ke luar
                kali = lv.get("interior", 0.0)
            else:                                        # cahaya langit/bulan masuk lewat jendela
                ob.data.color = HL.hex_rgb(P["sun"]["color"])
                kali = pm["jendela"]
        elif peran == "isi":
            kali = 0.0 if luar else 1.0                  # set luar: isi diganti lampu rig preset
        ob.data.energy = ob["energi_dasar"] * kali
    HL.set_practicals(lv)
    HL.set_portals(P.get("portals", False))
    if luar and pm["siang"]:  # siang hari: kaca lampu jalan padam, berkas palsunya disembunyikan
        _skala_emisi([o for o in bpy.data.objects if o.name.startswith("tiang") and o.name.endswith("_kaca")], 0.004)
        for ob in bpy.data.objects:  # jendela siang: kaca gelap bertirai yang memantulkan langit, tanpa emisi
            if ob.name.startswith("sinar_jalan"):
                ob.hide_render = True
            elif ob.name.startswith("jendela_g") and ob.type == "MESH":
                for slot in ob.material_slots:
                    if slot.material and slot.material.name in JENDELA_ASAL:
                        w_, o_ = JENDELA_ASAL[slot.material.name]
                        slot.material = bahan("jendela", w_, siang=True, **o_)
    _skala_emisi([o for o in bpy.data.objects if o.name.startswith("jendela_g")], pm["emisi_jendela"])
    # 2) world: gradasi tanah/cakrawala/zenit, kamera melihat langit x camera_boost
    HL.build_world(sc, P["world"])
    # 3) matahari/bulan + rig (set luar). Azimuth preset relatif arah pandang utama set (establishing / acuan_matahari)
    acuan = _azimut_acuan(set_info)
    HL.VIEW_DIR = Vector((math.cos(math.radians(acuan)), math.sin(math.radians(acuan)), 0.0))
    target = Vector(set_info.get("fokus_debu", (0, 0, 1.5)))
    kol = koleksi("Cahaya")
    if luar:
        s_ = dict(P["sun"])
        if "tinggi_matahari" in so:
            s_["elevation"] = float(so["tinggi_matahari"])
        if "arah_matahari" in so:  # azimut dunia (derajat dari +X) -> relatif kamera
            s_["azimuth"] = float(so["arah_matahari"]) - (acuan + 180.0)
        sun = HL.build_sun(sc, kol, s_, target)
        sun.data.energy *= float(so.get("kuat_matahari", 1.0))
        sun["peran"], sun["energi_dasar"] = "matahari", sun.data.energy
        for L in P["lights"]:
            L = dict(L)
            if L["role"] == "key":  # set luar luas: sumber langit/bulan dijauhkan 3x supaya rata di seluruh set
                L["distance"] *= 3.0
                L["size"] = L.get("size", 1.0) * 3.0
            ob = HL.build_rig_light(sc, kol, L, target, koleksi("Tokoh"))
            ob["peran"], ob["energi_dasar"] = "rig_" + L["role"], ob.data.energy
    # 4) kabut
    f = dict(P["fog"])
    dens = float(f["density"]) * float(kekuatan_kabut)
    if kabut_mode == "volume" and f["enabled"] and dens > 0:
        f["density"] = dens
        bx = set_info.get("batas_kabut")
        ukuran = (min(200.0, bx[1] - bx[0]), min(200.0, bx[3] - bx[2])) if (luar and bx) else ((90.0, 90.0) if luar else (40.0, 40.0))
        HL.build_fog(sc, kol, f, target, ukuran)
        for ob in bpy.data.objects:
            if ob.name.startswith("sinar"):  # berkas palsu dimatikan: kabut sungguhan yang menangkap cahaya
                ob.hide_render = True
        cy = sc.cycles
        for a_, v_ in (("volume_biased", True), ("volume_step_rate", HL.GLOBAL["volume_step_rate"]), ("volume_max_steps", 256)):
            try:
                setattr(cy, a_, v_)
            except Exception:
                pass
    elif kabut_mode != "mati" and f["enabled"] and dens > 0:  # mist kompositor: warna cakrawala preset, hampir gratis
        maks = min(0.85, 1.0 - math.exp(-dens * 60.0))
        jarak = max(20.0, min(200.0, 3.0 / dens))
        try:
            pasang_kabut_cepat(P["world"]["horizon"], maks, 3.0, jarak)
        except Exception as ex:  # kompositor tidak tersedia: adegan tetap jalan tanpa kabut jarak
            log(f"kabut cepat dilewati: {ex}")
    # 5) basah (material berlabel HL_Wetness; set lama memakai so["basah"] saat dibangun)
    HL.set_wetness(float(so.get("basah", P["wet"]["amount"])), P["wet"]["roughness"])
    log(f"cahaya {key} ({P['label']}) dari suasana '{nama}' · kabut {kabut_mode} {dens:.3g}/m · eksposur {P['exposure']:+.1f}")
    return {"_nama": key, "preset": key, "rim": (HL.PALETTE[key], pm["rim"]),
            "look": "AgX - " + HL.GLOBAL["look"], "eksposur": P["exposure"],
            "basah": P["wet"]["amount"], "hujan": bool(P.get("rain"))}


# ════════════════════════════ animasi ════════════════════════════
KANAL = ("rx", "ry", "rz", "lx", "ly", "lz")


def semantik(sendi, d):
    """Ubah niat ('maju', 'buka', 'tekuk', 'toleh', ...) jadi rotasi/geser mentah [rx,ry,rz,lx,ly,lz] (derajat, meter)."""
    v = [0.0] * 6
    ka = sendi.endswith("_ka")
    for k, a in d.items():
        if k in KANAL:
            v[KANAL.index(k)] += a
        elif sendi.startswith(("lengan_atas", "kaki_atas")):
            if k == "maju":
                v[0] -= a
            elif k == "buka":
                v[1] += a if ka else -a
            elif k == "putar":
                v[2] += -a if ka else a
        elif sendi.startswith("lengan_bawah"):
            if k == "tekuk":
                v[0] -= a
            elif k == "putar":
                v[2] += -a if ka else a
        elif sendi.startswith("kaki_bawah"):
            if k == "tekuk":
                v[0] += a
        elif sendi == "kepala":
            {"angguk": lambda: v.__setitem__(0, v[0] + a), "toleh": lambda: v.__setitem__(2, v[2] + a),
             "miring": lambda: v.__setitem__(1, v[1] + a)}.get(k, lambda: None)()
        elif sendi in ("dada", "pinggul"):
            {"bungkuk": lambda: v.__setitem__(0, v[0] + a), "putar": lambda: v.__setitem__(2, v[2] + a),
             "miring": lambda: v.__setitem__(1, v[1] + a), "naik": lambda: v.__setitem__(5, v[5] + a),
             "maju_geser": lambda: v.__setitem__(4, v[4] - a)}.get(k, lambda: None)()
    return v


POSE = {
    "berdiri": {},
    "duduk_r15": {"kaki_atas_ka": {"maju": 85}, "kaki_atas_ki": {"maju": 85}, "kaki_bawah_ka": {"tekuk": 85}, "kaki_bawah_ki": {"tekuk": 85},
                  "lengan_atas_ka": {"maju": 38, "buka": 6}, "lengan_atas_ki": {"maju": 38, "buka": 6},
                  "lengan_bawah_ka": {"tekuk": 42}, "lengan_bawah_ki": {"tekuk": 42}},
    "duduk_r6": {"kaki_atas_ka": {"maju": 72}, "kaki_atas_ki": {"maju": 72},
                 "lengan_atas_ka": {"maju": 58, "buka": 4}, "lengan_atas_ki": {"maju": 58, "buka": 4}},
    "tangan_pinggang": {"lengan_atas_ka": {"buka": 35, "maju": -10}, "lengan_atas_ki": {"buka": 35, "maju": -10},
                        "lengan_bawah_ka": {"tekuk": 95, "putar": 60}, "lengan_bawah_ki": {"tekuk": 95, "putar": 60}},
    "silang_tangan": {"lengan_atas_ka": {"maju": 32, "buka": -12, "putar": 30}, "lengan_atas_ki": {"maju": 30, "buka": -12, "putar": 30},
                      "lengan_bawah_ka": {"tekuk": 105, "putar": -40}, "lengan_bawah_ki": {"tekuk": 100, "putar": -40}},
}

# ── tinju ── (ditulis untuk kuda-kuda ortodoks: kaki & tangan KIRI di depan; kidal dicerminkan otomatis)
# telapak (x, y, yaw) di koordinat badan (kanan = x negatif, depan = -y); pinggul/dada serong, kepala tetap menatap lawan;
# jaga_* = titik sarung di koordinat dada (x dikali sisi tangan), jadi sarung ikut badan saat berputar/merunduk.
KUDA = {
    "depan": (0.15, -0.21, -5.0), "belakang": (-0.20, 0.19, -35.0),
    "pinggul": {"bungkuk": 5.0, "putar": -22.0, "naik": -0.06}, "dada": {"bungkuk": 6.0, "putar": -5.0},
    "kepala": {"angguk": -6.0, "toleh": 26.0},
    "jaga_depan": (0.40, -0.40, 1.50), "jaga_belakang": (0.36, -0.32, 1.54), "tangkis": (0.24, -0.38, 1.64),
    "rendah_depan": (0.44, -0.34, 1.10), "rendah_belakang": (0.42, -0.22, 1.12),  # jaga rendah: santai/sombong, wajah terbuka
}
# pukulan untuk tangan KIRI (tangan kanan dicerminkan): frame ancang/lontar/tahan/kembali, putar badan mutlak saat kena,
# putar_ancang = putaran pegas berlawanan sebelum melepas pukulan, kutub = arah siku (IK)
PUKULAN = {
    "jab": {"tangan": "depan", "ancang": 0, "lontar": 4, "tahan": 2, "kembali": 6, "antisipasi": 0.10, "getar": 0.55, "bahu": 0.10,
            "pinggul": {"bungkuk": 6, "putar": -26, "naik": -0.06}, "dada": {"bungkuk": 10, "putar": -12}, "kutub": (0.5, 0.3, -1.0)},
    "straight": {"tangan": "belakang", "ancang": 3, "lontar": 4, "tahan": 2, "kembali": 8, "putar_ancang": 6, "getar": 0.9, "bahu": 0.12,
                 "pinggul": {"bungkuk": 7, "putar": -14, "naik": -0.07}, "dada": {"bungkuk": 12, "putar": -12}, "kutub": (0.5, 0.35, -1.0)},
    "hook": {"tangan": "depan", "ancang": 4, "lontar": 4, "tahan": 2, "kembali": 9, "putar_ancang": 14, "getar": 1.1, "bahu": 0.07,
             "pinggul": {"bungkuk": 6, "putar": -24, "naik": -0.08}, "dada": {"bungkuk": 8, "putar": -26}, "kutub": (1.0, 0.25, 0.35)},
    "uppercut": {"tangan": "belakang", "ancang": 5, "lontar": 4, "tahan": 3, "kembali": 10, "putar_ancang": 8, "turun_ancang": 0.08, "bahu": 0.10,
                 "getar": 1.2, "pinggul": {"bungkuk": 2, "putar": -12, "naik": -0.02}, "dada": {"bungkuk": 2, "putar": -14},
                 "kutub": (0.3, 0.6, -1.0)},
}
# menghindar (tambahan di atas pose sekarang): slip = kepala keluar dari garis pukulan, merunduk = di bawah hook
HINDAR = {
    "slip_kiri": {"pinggul": {"miring": 6, "naik": -0.05, "putar": 4}, "dada": {"miring": 14, "bungkuk": 5}, "kepala": {"miring": -8}},
    "merunduk": {"pinggul": {"naik": -0.23, "bungkuk": 12}, "dada": {"bungkuk": 24}, "kepala": {"angguk": -24}},
    "mundur": {"pinggul": {"bungkuk": -4}, "dada": {"bungkuk": -14}, "kepala": {"angguk": 6}},
}


EASE_DIAM_AWAL = ("halus", "masuk")  # ease yang mulai dari laju nol: boleh diberi laju awal supaya sambung mulus


class Trek:
    """Kunci pose satu sendi: (frame, [6 kanal], ease ke kunci ini, laju awal segmen atau None).

    Laju awal (per frame) dipakai saat gerak baru memotong gerak yang masih berjalan: segmen baru mulai
    dengan kecepatan gerak lama (suku Hermite u(1-u)^2), jadi tidak ada 'rem mendadak lalu jalan lagi'."""

    def __init__(self, awal):
        self.k = [(0.0, list(awal), "halus", None)]

    def _cari(self, f):
        k = self.k
        lo, hi = 0, len(k) - 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if k[mid][0] <= f:
                lo = mid
            else:
                hi = mid
        return lo, hi

    def nilai(self, f):
        k = self.k
        if f <= k[0][0]:
            return list(k[0][1])
        if f >= k[-1][0]:
            return list(k[-1][1])
        lo, hi = self._cari(f)
        f0, v0, _, _ = k[lo]; f1, v1, e, m = k[hi]
        u = (f - f0) / max(1e-6, f1 - f0)
        out = lerp(v0, v1, ease(e, u))
        if m is not None:
            h = u * (1 - u) ** 2 * (f1 - f0)
            out = [a + b * h for a, b in zip(out, m)]
        return out

    def hapus(self, f0, f1):
        self.k = [x for x in self.k if not (f0 < x[0] <= f1)]

    def pasang(self, f, v, e="halus", m=None):
        self.k = [x for x in self.k if abs(x[0] - f) > 1e-3]
        self.k.append((float(f), list(v), e, list(m) if m is not None and e in EASE_DIAM_AWAL else None))
        self.k.sort(key=lambda x: x[0])

    def potong(self, f):
        """Siapkan sisipan gerak baru di frame f. Kalau f jatuh di tengah gerak yang masih berjalan, kurva lama
        sebelum f dipertahankan apa adanya (dikunci per frame) dan laju geraknya di f dikembalikan, supaya gerak
        baru bisa menyambung tanpa jeda patah. Kunci di f dipasang di sini."""
        k = self.k
        nol = [0.0] * len(k[0][1])
        if f <= k[0][0] + 1e-6 or f >= k[-1][0] - 1e-6:
            self.pasang(f, self.nilai(f), "linear")
            return nol
        lo, hi = self._cari(f)
        v_f = self.nilai(f)
        laju = [b - a for a, b in zip(self.nilai(f - 1), v_f)]
        bergerak = any(abs(a - b) > 1e-4 for a, b in zip(k[lo][1], k[hi][1]))
        if not bergerak:
            self.pasang(f, v_f, "linear")
            return nol
        g = math.floor(k[lo][0]) + 1
        contoh = [(float(x), self.nilai(x)) for x in range(g, int(math.ceil(f)))]
        for x, v in contoh:
            self.pasang(x, v, "linear")
        self.pasang(f, v_f, "linear")
        return laju


class Pegas:
    """Dinamika orde-2 (t3ssel8r, 'Giving Personality to Procedural Animations using Math').
    f = frekuensi (Hz; besar = cepat), z = redaman (<1 memantul/lewat sedikit, 1 kritis, >1 lamban),
    r = respons awal (<0 ancang-ancang, 0 pelan, 1 langsung, >1 mendahului). Integrasi semi-implisit Euler."""

    def __init__(self, f, z, r, x0):
        self.k1 = z / (math.pi * f)
        self.k2 = 1.0 / ((2 * math.pi * f) ** 2)
        self.k3 = r * z / (2 * math.pi * f)
        self.y = list(x0)
        self.yd = [0.0] * len(x0)

    def langkah(self, x, xd, T):
        k2s = max(self.k2, T * T / 2 + T * self.k1 / 2, T * self.k1)  # penjepit kestabilan
        for i in range(len(x)):
            self.y[i] += T * self.yd[i]
            self.yd[i] += T * (x[i] + self.k3 * xd[i] - self.y[i] - self.k1 * self.yd[i]) / k2s
        return self.y


def saring_pegas(seri, f, z, r, fps, beku=None, sub=4):
    """Saring deret nilai per frame (list of list) dengan Pegas; beku = set frame hit-stop (keadaan ditahan)."""
    if not seri:
        return []
    p = Pegas(f, z, r, seri[0])
    out = [list(seri[0])]
    T = 1.0 / (fps * sub)
    for i in range(1, len(seri)):
        if beku and i in beku:
            out.append(list(out[-1]))
            continue
        a, b = seri[i - 1], seri[i]
        xd = [(y - x) * fps for x, y in zip(a, b)]
        for s in range(1, sub + 1):
            w = s / sub
            p.langkah([x + (y - x) * w for x, y in zip(a, b)], xd, T)
        out.append(list(p.y))
    return out


# gerak sekunder per sendi: (f, z, r, bobot campur). Kaki tidak (diatur IK langkah).
PEGAS = {
    "pinggul": (6.0, 1.0, 1.0, 0.35), "dada": (5.0, 0.9, 1.4, 0.6), "kepala": (3.6, 0.65, 1.2, 0.8),
    "lengan_atas": (4.5, 0.75, 1.3, 0.55), "lengan_bawah": (3.4, 0.6, 0.9, 0.8),
}


def pegas_sendi(nama):
    for k, v in PEGAS.items():
        if nama == k or nama.startswith(k + "_"):
            return v
    return None


# ukuran kaki (satuan lokal sebelum skala tokoh). R15: paha L1, betis L2 (lutut ke pergelangan), mk = tinggi pergelangan
# di atas telapak, tumit/jari = jarak tumit/ujung jari dari tengah telapak. R6: kaki kaku L dari poros pinggul (px).
KAKI = {"r15": {"x": 0.10, "maju": -0.01, "L1": 0.37, "L2": 0.22, "mk": 0.11, "tumit": 0.11, "jari": 0.15},  # proporsi remaja (Low Poly Horror)
        "r6": {"x": 0.175, "px": 0.35, "maju": -0.005, "L": 0.70}}
# siklus langkah: S = panjang satu siklus (2 langkah) di laju v (m/dtk), st = porsi fase tumpu, angkat = tinggi ayun,
# pinggul = putar pinggul (derajat), lengan = ayun lengan, condong = badan condong maju
GAYA_JALAN = {False: {"S": 0.95, "st": 0.60, "angkat": 0.10, "v": 1.3, "pinggul": 5.0, "lengan": 20.0, "condong": 2.5},
              True: {"S": 1.45, "st": 0.40, "angkat": 0.20, "v": 3.4, "pinggul": 8.0, "lengan": 42.0, "condong": 9.0}}


class Animator:
    def __init__(self, tokoh, data, fps, tempat):
        self.T, self.data, self.fps, self.tempat = tokoh, data, fps, tempat
        self.total = int(data["total_frame"])
        self.trek = {}  # (tokoh, sendi) -> Trek
        self.akar = {}  # tokoh -> Trek (x, y, z, yaw, 0, 0)
        self.jalan = {}  # tokoh -> [(f0, f1, jarak_per_frame(list), kecepatan)]
        self.bekukan = {}  # tokoh -> [(f0, f1)] hit-stop
        self.isyarat = []  # cue SFX dari aksi: {"t", "jenis", "tokoh"}
        self.getar = []  # (frame, kuat)
        self.efek = []  # efek turunan aksi (kilat moncong dll.)
        self.ekspresi = {}  # tokoh -> [(frame, ekspresi)]
        self.kedip_tambahan = {}
        self.duduk = {}
        self.lapis = {}  # (tokoh, sendi) -> [(f0, durasi, delta6, bentuk)] gerak tambahan (dagu turun, kaget kecil)
        self.presisi = {}  # (tokoh, sendi) -> [(f0, f1)] pose IK presisi: pegas diperlemah supaya tangan tetap kena
        self.fk_kaki = {}  # tokoh -> [(f0, f1)] kaki dipose bebas (duduk, berdiri dari kursi, jatuh); di luar itu kaki dikunci IK
        self.mata = {}  # tokoh -> (lirik_yaw[], lirik_z[]) hasil bake
        self.kedip_otomatis = {}  # tokoh -> [(frame, cepat)]
        self.laporan = {}  # ringkasan kualitas gerak per tokoh
        self.kuda = {}  # tokoh -> [[f0, f1, pantul]] jendela kuda-kuda tinju
        self.kidal = {}  # tokoh -> True kalau kuda-kuda kidal (kaki kanan di depan)
        for tid, tk in tokoh.items():
            sp = tk.spec
            pos, yaw = self._posisi_awal(sp)
            duduk = sp.get("pose") == "duduk"
            self.duduk[tid] = [(0, duduk)]
            self.fk_kaki[tid] = [(0, 10 ** 9)] if duduk else []
            z = -TURUN_DUDUK if duduk else 0.0
            self.akar[tid] = Trek([pos[0], pos[1], pos[2] + z, yaw, 0, 0])
            dasar = self._pose_dasar(tk, sp.get("pose", "berdiri"))
            for s in tk.sendi:
                if s.startswith("tangan_"):
                    continue
                self.trek[(tid, s)] = Trek(dasar.get(s, [0.0] * 6))
            self.ekspresi[tid] = [(0, sp.get("ekspresi", "datar"))]

    # ── posisi & arah ──
    def _ada(self, x):
        """Apakah x id tokoh? (aman untuk titik [x, y] yang tidak bisa di-hash)"""
        return isinstance(x, str) and x in self.T

    def _xy(self, ref):
        if isinstance(ref, (list, tuple)):
            return (ref[0], ref[1], ref[2] if len(ref) > 2 else 0.0)
        if ref in self.tempat:
            return tuple(self.tempat[ref])
        if self._ada(ref):
            v = self.akar[ref].nilai(0)
            return (v[0], v[1], 0.0)
        return (0.0, 0.0, 0.0)

    def _posisi_awal(self, sp):
        pos = self._xy(sp.get("posisi", (0, 0)))
        hadap = sp.get("hadap", 0)
        if isinstance(hadap, (int, float)):
            yaw = float(hadap)
        else:
            tgt = self._xy(hadap) if not self._ada(hadap) else self._xy(self.T[hadap].spec.get("posisi", (0, 0)))
            yaw = math.degrees(math.atan2(tgt[0] - pos[0], -(tgt[1] - pos[1])))
        return pos, yaw

    def _pose_dasar(self, tk, nama):
        if nama == "duduk":
            nama = "duduk_r6" if tk.rig == "r6" else "duduk_r15"
        d = POSE.get(nama, {})
        return {s: semantik(s, v) for s, v in d.items()}

    def yaw_ke(self, tid, f, target):
        v = self.akar[tid].nilai(f)
        if isinstance(target, (int, float)):
            return float(target)
        tgt = self.posisi(target, f) if self._ada(target) else self._xy(target)
        return math.degrees(math.atan2(tgt[0] - v[0], -(tgt[1] - v[1])))

    def posisi(self, tid, f):
        v = self.akar[tid].nilai(f)
        return (v[0], v[1], v[2])

    def frame(self, t):
        return round(float(t) * self.fps)

    # ── perangkat kunci ──
    def _kembar(self, tid, f):
        """1-2 frame: tangan kiri & kanan tidak bergerak serempak (hindari 'twinning')."""
        return 1 + zlib.crc32(f"{tid}:{f}".encode()) % 2

    def pose_ke(self, tid, f0, durasi_f, pose, ease_="halus", lag=None, antisipasi=0.0, lewat=0.0, settle_f=6, tahan_f=None,
                kembali_f=None, presisi=False):
        """Bawa sendi-sendi ke pose (dict sendi -> niat) mulai f0 selama durasi_f, dengan antisipasi/overshoot/overlap.
        tahan_f: berapa frame ditahan sebelum kembali; kembali_f: lama kembali (None = tetap di pose).
        presisi: pose hasil IK (tangan harus kena titik), pegas gerak sekunder diperlemah di rentang ini.
        Gerak baru yang memotong gerak lama menyambung dengan laju gerak lama (tanpa rem mendadak)."""
        lag = lag or {}
        kembar = self._kembar(tid, f0)
        for s, niat in pose.items():
            if (tid, s) not in self.trek:
                continue
            tr = self.trek[(tid, s)]
            off = lag.get(s, 2 if s.startswith(("lengan_bawah", "kepala", "kaki_bawah")) else 0)
            if s.endswith("_ki") and s[:-3] + "_ka" in pose:  # pasangan simetris: sisi kiri telat 1-2 frame, sedikit lebih kecil
                off += kembar
                if isinstance(niat, dict):
                    k_ = 1.0 - 0.06 * ((zlib.crc32(f"{tid}{f0}{s}".encode()) % 100) / 100.0)
                    niat = {kk: (vv * k_ if isinstance(vv, (int, float)) and not kk.startswith("_") else vv) for kk, vv in niat.items()}
            a0 = f0 + off
            akhir_total = a0 + durasi_f + (settle_f if lewat else 0) + ((tahan_f or 0) + (kembali_f or 0) if kembali_f else 0)
            v0 = tr.nilai(a0)
            v_akhir_lama = tr.nilai(akhir_total)
            target = semantik(s, niat) if isinstance(niat, dict) else list(niat)
            if niat.get("_relatif") if isinstance(niat, dict) else False:
                target = [a + b for a, b in zip(v0, target)]
            tr.k = [x for x in tr.k if not (x[2] == "halus_endap" and a0 < x[0] <= akhir_total + 16)]
            laju = tr.potong(a0)
            tr.hapus(a0, akhir_total + 0.5)
            t = a0
            if antisipasi:
                fa = max(2, int(durasi_f * 0.35))
                tr.pasang(t + fa, [x - (y - x) * antisipasi for x, y in zip(v0, target)], "halus", laju)
                t += fa
                sisa = max(2, durasi_f - fa)
                laju = None
            else:
                sisa = durasi_f
            if lewat:
                tr.pasang(t + sisa, [y + (y - x) * lewat for x, y in zip(v0, target)], ease_, laju)
                tr.pasang(t + sisa + settle_f, target, "halus")
                t += sisa + settle_f
            else:
                tr.pasang(t + sisa, target, ease_, laju)
                t += sisa
            if kembali_f:
                th = tahan_f or 0
                if th >= 8:  # moving hold: pose tetap 'hidup', hanyut sedikit searah gerak terakhir
                    tr.pasang(t + th, [y + (y - x) * 0.035 for x, y in zip(v0, target)], "halus")
                else:
                    tr.pasang(t + th, target, "linear")
                tr.pasang(t + th + kembali_f, v_akhir_lama, "halus")
            elif not any(t < x[0] <= t + 16 for x in tr.k):  # pose akhir: mengendap pelan, tidak membeku
                tr.pasang(t + 14, [y + (y - x) * 0.02 for x, y in zip(v0, target)], "halus_endap")
            if presisi:  # True = pegas x0,35; angka = pengali sendiri (pukulan: 0,12 supaya sarung tepat kena)
                self.presisi.setdefault((tid, s), []).append((a0, akhir_total, 0.35 if presisi is True else float(presisi)))

    def tambah_lapis(self, tid, sendi, f0, durasi, delta, bentuk="bump"):
        """Gerak tambahan yang ditumpuk di atas pose (tidak menghapus kunci lain): bump = naik-turun halus,
        kejut = naik cepat lalu turun pelan (kaget kecil/tersentak)."""
        if (tid, sendi) in self.trek and durasi > 0:
            d = list(delta) + [0.0] * (6 - len(delta))
            self.lapis.setdefault((tid, sendi), []).append((int(f0), int(durasi), d, bentuk))

    @staticmethod
    def _bentuk(bentuk, u):
        if bentuk == "kejut":
            return 1 - (1 - u / 0.2) ** 3 if u < 0.2 else 1 - ease("halus", (u - 0.2) / 0.8)
        return math.sin(math.pi * u) ** 2

    def reaksi_kontak(self, sumber, f, radius, kuat=1.0):
        """Tokoh lain di dekat titik benturan ikut tersentak (kontak terasa), plus kedip kaget."""
        p = self.posisi(sumber, f)
        for tid in self.T:
            if tid == sumber:
                continue
            q = self.posisi(tid, f)
            jarak = math.hypot(p[0] - q[0], p[1] - q[1])
            if jarak > radius:
                continue
            k = kuat * (1.0 - 0.5 * jarak / radius)
            f1 = f + 1 + zlib.crc32(f"{tid}{f}".encode()) % 2
            self.tambah_lapis(tid, "kepala", f1, 14, semantik("kepala", {"angguk": -6 * k}), "kejut")
            self.tambah_lapis(tid, "dada", f1, 16, semantik("dada", {"bungkuk": -3.5 * k, "naik": 0.012 * k}), "kejut")
            for sisi in ("ka", "ki"):
                self.tambah_lapis(tid, f"lengan_atas_{sisi}", f1 + 1, 14, semantik(f"lengan_atas_{sisi}", {"buka": 5 * k, "maju": 4 * k}), "kejut")
            self.kedip_tambahan.setdefault(tid, []).append(f1)

    def akar_ke(self, tid, f0, f1, x=None, y=None, z=None, yaw=None, ease_="halus"):
        tr = self.akar[tid]
        v0 = tr.nilai(f0)
        v1 = list(v0)
        for i, val in enumerate((x, y, z, yaw)):
            if val is not None:
                v1[i] = val
        if yaw is not None:  # ambil jalan putar terpendek
            d = (v1[3] - v0[3] + 180) % 360 - 180
            v1[3] = v0[3] + d
        lama = tr.nilai(f1)
        laju = tr.potong(f0)
        tr.hapus(f0, f1)
        tr.pasang(f1, v1, ease_, laju)
        # pertahankan perubahan arah/posisi untuk kunci sesudahnya
        geser = [b - a for a, b in zip(lama, v1)]
        tr.k = [(f, (v if f <= f1 else [a + d for a, d in zip(v, geser)]), e, m) for f, v, e, m in tr.k]

    # ── IK lengan: tangan sampai ke titik tujuan (mulut, kepala, pinggang, meja, tokoh lain) ──
    TITIK_BADAN = {  # koordinat badan (asal di akar, tokoh menghadap -Y), sisi kanan = x negatif
        "mulut": (0.0, -0.30, 1.50), "dagu": (0.0, -0.30, 1.43), "wajah": (0.0, -0.30, 1.62), "dahi": (0.0, -0.28, 1.72),
        "kepala_samping": (0.24, -0.03, 1.72), "dada": (0.0, -0.33, 1.18), "pinggang": (0.43, 0.02, 0.88),
        "siku_lawan": (-0.22, -0.30, 1.12), "depan": (0.18, -0.75, 1.25), "atas": (0.25, -0.15, 2.45),
    }

    def ke_badan(self, tid, f, p):
        v = self.akar[tid].nilai(f)
        yaw = math.radians(v[3])
        d = Vector(p) - Vector((v[0], v[1], v[2]))
        return Vector((d.x * math.cos(-yaw) - d.y * math.sin(-yaw), d.x * math.sin(-yaw) + d.y * math.cos(-yaw), d.z))

    def titik_tuju(self, tid, f, sisi, tuju):
        """tuju: nama di TITIK_BADAN (dicerminkan per sisi), [x,y,z] badan, atau {'dunia': ref} (tokoh/tempat/benda)."""
        sx = -1 if sisi == "ka" else 1
        if isinstance(tuju, str) and tuju in self.TITIK_BADAN:
            x, y, z = self.TITIK_BADAN[tuju]
            if tuju == "siku_lawan":
                x = -x
            return Vector((x * sx, y, z))
        if isinstance(tuju, (list, tuple)):
            return Vector((tuju[0] * sx, tuju[1], tuju[2]))
        ref = tuju.get("dunia") if isinstance(tuju, dict) else tuju
        if self._ada(ref):
            v = self.akar[ref].nilai(f)
            p = Vector((v[0], v[1], v[2] + 1.45))
        else:
            q = self._xy(ref)
            p = Vector((q[0], q[1], q[2] if q[2] else 1.0))
        if isinstance(tuju, dict) and "tambah" in tuju:
            p += Vector(tuju["tambah"])
        return self.ke_badan(tid, f, p)

    def ik_lengan(self, tid, sisi, T_badan, kutub=None, maju_bahu=0.0):
        """Kembalikan {sendi: [rx,ry,rz,0,0,0] derajat} supaya tangan sampai di T (koordinat badan).
        maju_bahu: bahu ikut terdorong ke depan (meter) seperti petinju 'menjulurkan' bahu saat memukul."""
        tk = self.T[tid]
        sx = -1 if sisi == "ka" else 1
        r6 = tk.rig == "r6"
        h_dada = 0.70 if r6 else 0.90
        S = Vector(((0.35 if r6 else 0.16) * sx, -maju_bahu, (0.525 if r6 else 0.43) + h_dada))
        e0 = Vector((0.175 * sx, -0.05, -0.50)) if r6 else Vector((0.05 * sx, 0, -0.30))
        f0 = Vector((0, -0.06, -0.30))
        L1 = e0.length if r6 else 0.30
        L2 = 0.0 if r6 else f0.length
        kutub = Vector(kutub) if kutub else Vector((0.7 * sx, 0.45, -1.0))
        S2 = S + Vector(((0.175 if r6 else 0.05) * sx, 0, 0))
        tujuan = Vector(T_badan)
        T = tujuan.copy()
        M, beta = Matrix.Identity(3), 0.0
        for _ in range(5):
            d = T - S2
            D = max(0.05, d.length)
            arah = d / D
            if r6:
                u = arah
                beta = 0.0
                n = u.cross(Vector((0, 1, 0)))
                if n.length < 1e-3:
                    n = Vector((1, 0, 0))
                n.normalize()
            else:
                D = min(max(D, abs(L1 - L2) + 0.02), L1 + L2 - 0.002)
                a = math.acos(max(-1, min(1, (L1 * L1 + D * D - L2 * L2) / (2 * L1 * D))))
                beta = math.pi - math.acos(max(-1, min(1, (L1 * L1 + L2 * L2 - D * D) / (2 * L1 * L2))))
                q = kutub - arah * kutub.dot(arah)
                q = q.normalized() if q.length > 1e-4 else Vector((sx, 0, 0))
                u = (arah * math.cos(a) + q * math.sin(a)).normalized()
                E = S2 + u * L1
                w = (T - E).normalized()
                wp = w - u * w.dot(u)
                if wp.length < 1e-4:
                    n = u.cross(Vector((0, 1, 0))).normalized()
                else:
                    n = wp.normalized().cross(u).normalized()
            n2 = u.cross(n)
            M = Matrix((n, n2, u)).transposed() @ Matrix(((1, 0, 0), (0, -1, 0), (0, 0, -1))).transposed()
            Eb = S + M @ e0
            H = Eb if r6 else Eb + M @ (Matrix.Rotation(-beta, 3, "X") @ f0)
            T = T + (tujuan - H)
        e = M.to_euler("YXZ")
        hasil = {f"lengan_atas_{sisi}": [math.degrees(e.x), math.degrees(e.y), math.degrees(e.z), 0, -maju_bahu, 0]}
        if not r6:
            hasil[f"lengan_bawah_{sisi}"] = [-math.degrees(beta), 0, 0, 0, 0, 0]
        return hasil

    def tangan_ke(self, tid, f, sisi_list, tuju, kutub=None):
        pose = {}
        for s_ in sisi_list:
            k_ = None
            if kutub is not None:
                sx = -1 if s_ == "ka" else 1
                k_ = (kutub[0] * sx, kutub[1], kutub[2])
            pose.update(self.ik_lengan(tid, s_, self.titik_tuju(tid, f, s_, tuju), k_))
        return pose

    def ekspresi_di(self, tid, f, nama):
        self.ekspresi.setdefault(tid, []).append((f, nama))

    # ── aksi ──
    def proses(self):
        aksi = sorted(self.data.get("aksi", []), key=lambda a: (0 if a.get("otomatis") else 1, a.get("t", 0)))
        for a in aksi:
            fn = getattr(self, "aksi_" + a.get("jenis", ""), None)
            if fn is None:
                log(f"aksi tidak dikenal: {a.get('jenis')} (dilewati)")
                continue
            if a.get("tokoh") not in self.T:
                log(f"aksi {a.get('jenis')}: tokoh {a.get('tokoh')} tidak ada (dilewati)")
                continue
            try:
                fn(a["tokoh"], self.frame(a.get("t", 0)), a)
            except Exception as ex:
                log(f"aksi {a.get('jenis')} @ {a.get('t')} gagal: {ex}")
        for d in self.data.get("ekspresi", []):
            if d.get("tokoh") in self.T:
                self.ekspresi_di(d["tokoh"], self.frame(d["t"]), d["ekspresi"])

    def _f(self, a, kunci, bawaan):
        return max(1, round(float(a.get(kunci, bawaan)) * self.fps))

    def aksi_toleh(self, tid, f, a):
        """Menoleh ke target (tokoh/tempat/sudut relatif). Kepala dulu, dada ikut 30%."""
        yaw_badan = self.akar[tid].nilai(f)[3]
        if "sudut" in a:
            rel = float(a["sudut"])
        else:
            rel = (self.yaw_ke(tid, f, a.get("ke", 0)) - yaw_badan + 180) % 360 - 180
        rel = max(-80, min(80, rel))
        d = self._f(a, "durasi", 0.45)
        self.pose_ke(tid, f, d, {"kepala": {"toleh": rel * 0.75, "angguk": a.get("angguk", 0)}}, "cepat" if a.get("kaget") else "halus",
                     antisipasi=0.06, lewat=0.08)
        self.pose_ke(tid, f + 2, d + 3, {"dada": {"putar": rel * 0.25}}, "halus")
        if abs(rel) > 20:  # kepala menoleh melengkung: dagu turun sedikit di tengah jalan, bukan geser lurus
            self.tambah_lapis(tid, "kepala", f + 2 + int(d * 0.1), d, semantik("kepala", {"angguk": min(7.0, abs(rel) * 0.09)}))
        # kedip di tengah tolehan cepat dihitung otomatis dari laju kepala saat bake (mata juga mendahului kepala)

    def aksi_hadap(self, tid, f, a):
        """Putar seluruh badan menghadap target: mata & kepala mendahului, dada lalu pinggul menyusul, kaki melangkah."""
        d = self._f(a, "durasi", 0.5)
        yaw_lama = self.akar[tid].nilai(f)[3]
        yaw_baru = self.yaw_ke(tid, f, a.get("ke", 0))
        rel = (yaw_baru - yaw_lama + 180) % 360 - 180
        lead = max(-50.0, min(50.0, rel * 0.4))
        self.pose_ke(tid, f, max(3, d // 2), {"kepala": {"toleh": lead}}, "halus", tahan_f=0, kembali_f=d)
        self.pose_ke(tid, f + 1, max(3, d // 2), {"dada": {"putar": lead * 0.35}}, "halus", tahan_f=0, kembali_f=d)
        self.akar_ke(tid, f + 2, f + 2 + d, yaw=yaw_baru)
        if abs(rel) > 45:
            self.tambah_lapis(tid, "kepala", f + 2, d, semantik("kepala", {"angguk": 4.0}))

    def aksi_lihat(self, tid, f, a):
        arah = a.get("arah", "bawah")
        niat = {"bawah": {"angguk": 22}, "atas": {"angguk": -18}, "kiri": {"toleh": 45}, "kanan": {"toleh": -45}, "depan": {"toleh": 0, "angguk": 0}}[arah]
        self.pose_ke(tid, f, self._f(a, "durasi", 0.4), {"kepala": niat}, "halus", lewat=0.05)

    def aksi_angguk(self, tid, f, a):
        n = int(a.get("kali", 2))
        for i in range(n):
            self.pose_ke(tid, f + i * 7, 3, {"kepala": {"angguk": 12, "_relatif": True}}, "keluar", tahan_f=0, kembali_f=4)

    def aksi_geleng(self, tid, f, a):
        for i in range(int(a.get("kali", 3))):
            s = 14 if i % 2 == 0 else -14
            self.pose_ke(tid, f + i * 6, 3, {"kepala": {"toleh": s, "_relatif": True}}, "keluar", tahan_f=0, kembali_f=3)

    def _tangan(self, a):
        return "ka" if a.get("tangan", "ka") == "ka" else "ki"

    def _rel(self, tid, f, a):
        if "ke" not in a:
            return float(a.get("sudut", 0.0))
        return max(-80, min(80, (self.yaw_ke(tid, f, a["ke"]) - self.akar[tid].nilai(f)[3] + 180) % 360 - 180))

    def aksi_tunjuk(self, tid, f, a):
        s = self._tangan(a)
        rel = self._rel(tid, f, a)
        if "ke" in a:
            pose = self.tangan_ke(tid, f, [s], {"dunia": a["ke"]})
        else:
            r = math.radians(rel)
            pose = self.ik_lengan(tid, s, Vector((1.5 * math.sin(r) + (-0.2 if s == "ka" else 0.2), -1.5 * math.cos(r), 1.35)))
        pose["kepala"] = {"toleh": rel * 0.5}
        self.pose_ke(tid, f, 7, pose, "cepat", antisipasi=0.12, lewat=0.07, tahan_f=self._f(a, "tahan", 1.0), kembali_f=9)

    def aksi_gebrak(self, tid, f, a):
        """Menggebrak meja: ancang-ancang naik, hantam cepat, getar kamera + SFX di frame benturan."""
        kedua = a.get("kedua", True)
        sisi = ["ka", "ki"] if kedua else [self._tangan(a)]
        tinggi_meja = float(a.get("tinggi_meja", (self.tempat.get("meja") or (0, 0, 0.77))[2] or 0.77))
        z_akar = self.akar[tid].nilai(f)[2]
        naik = self.tangan_ke(tid, f, sisi, [0.24, -0.42, 1.78], kutub=(0.6, 0.2, -1.0))
        hantam = self.tangan_ke(tid, f, sisi, [0.2, -0.62, tinggi_meja + 0.05 - z_akar], kutub=(0.8, 0.5, -0.4))
        naik["dada"] = {"bungkuk": -6}
        hantam["dada"] = {"bungkuk": 14}
        hantam["kepala"] = {"angguk": 8}
        self.pose_ke(tid, f, 8, naik, "keluar")
        fi = f + 8 + 3
        self.pose_ke(tid, f + 8, 3, hantam, "masuk", tahan_f=int(self.fps * float(a.get("tahan", 0.5))), kembali_f=10, presisi=True)
        self.bekukan.setdefault(tid, []).append((fi, fi + 2))
        self.isyarat.append({"t": fi / self.fps, "jenis": "gebrak", "tokoh": tid})
        self.getar.append((fi, float(a.get("kuat", 1.0))))
        self.reaksi_kontak(tid, fi, 3.2, float(a.get("kuat", 1.0)))
        if a.get("ekspresi", "marah"):
            self.ekspresi_di(tid, f, a.get("ekspresi", "marah"))

    def aksi_ketuk(self, tid, f, a):
        s = self._tangan(a)
        for i in range(int(a.get("kali", 3))):
            self.pose_ke(tid, f + i * 6, 3, {f"lengan_bawah_{s}": {"tekuk": -12, "_relatif": True}}, "masuk", tahan_f=0, kembali_f=3)
            self.isyarat.append({"t": (f + i * 6 + 3) / self.fps, "jenis": "ketuk", "tokoh": tid})

    def aksi_angkat_bahu(self, tid, f, a):
        p = {"lengan_atas_ka": {"buka": 22, "maju": 12}, "lengan_atas_ki": {"buka": 22, "maju": 12},
             "lengan_bawah_ka": {"tekuk": 70, "putar": -40}, "lengan_bawah_ki": {"tekuk": 70, "putar": -40},
             "dada": {"naik": 0.03}, "kepala": {"miring": 9}}
        self.pose_ke(tid, f, 6, p, "keluar", lewat=0.08, tahan_f=self._f(a, "tahan", 0.5), kembali_f=8)

    def aksi_kaget(self, tid, f, a):
        p = {"lengan_atas_ka": {"maju": 22, "buka": 48}, "lengan_atas_ki": {"maju": 22, "buka": 48},
             "lengan_bawah_ka": {"tekuk": 70}, "lengan_bawah_ki": {"tekuk": 70},
             "dada": {"bungkuk": -10}, "kepala": {"angguk": -10}}
        self.pose_ke(tid, f, 4, p, "cepat", lewat=0.12, tahan_f=self._f(a, "tahan", 0.8), kembali_f=10)
        if not self.duduk_di(tid, f):
            v = self.akar[tid].nilai(f)
            yaw = math.radians(v[3])
            mundur = 0.18
            self.akar_ke(tid, f, f + 5, x=v[0] - math.sin(yaw) * mundur, y=v[1] + math.cos(yaw) * mundur, ease_="cepat")
        self.ekspresi_di(tid, f, "kaget")
        self.isyarat.append({"t": f / self.fps, "jenis": "kaget", "tokoh": tid})
        if a.get("balik"):
            self.ekspresi_di(tid, f + self._f(a, "tahan", 0.8) + 10, a["balik"])

    def aksi_pose(self, tid, f, a):
        nama = a.get("pose", "berdiri")
        if nama in ("tangan_pinggang", "silang_tangan", "tangan_dagu"):
            if nama == "tangan_pinggang":
                ik = self.tangan_ke(tid, f, ["ka", "ki"], [0.40, 0.03, 0.90], kutub=(1.0, 0.6, 0.1))
            elif nama == "silang_tangan":
                ik = self.ik_lengan(tid, "ka", Vector((0.22, -0.30, 1.12)), (-0.6, -0.4, -1.0))
                ik.update(self.ik_lengan(tid, "ki", Vector((-0.20, -0.34, 1.07)), (0.6, -0.4, -1.0)))
            else:
                ik = self.tangan_ke(tid, f, [self._tangan(a)], [0.02, -0.30, 1.42], kutub=(0.5, 0.0, -1.0))
            self.pose_ke(tid, f, self._f(a, "durasi", 0.5), ik, "halus", lewat=0.04, presisi=True)
            return
        p = POSE.get(nama, {})
        semua = {s: [0.0] * 6 for s in ("lengan_atas_ka", "lengan_atas_ki", "lengan_bawah_ka", "lengan_bawah_ki")}
        semua.update({s: semantik(s, v) for s, v in p.items()})
        self.pose_ke(tid, f, self._f(a, "durasi", 0.5), semua, "halus", lewat=0.04)

    def duduk_di(self, tid, f):
        st = False
        for ff, v in self.duduk[tid]:
            if ff <= f:
                st = v
        return st

    def aksi_duduk(self, tid, f, a):
        tk = self.T[tid]
        d = self._f(a, "durasi", 0.8)
        if "di" in a:
            p = self._xy(a["di"])
            self.akar_ke(tid, f, f + d, x=p[0], y=p[1], z=p[2] - TURUN_DUDUK, yaw=self.yaw_ke(tid, f, a.get("hadap", "meja")))
        else:
            v = self.akar[tid].nilai(f)
            self.akar_ke(tid, f, f + d, z=v[2] - TURUN_DUDUK)
        dasar = self._pose_dasar(tk, "duduk")
        self.pose_ke(tid, f, d, {s: v for s, v in dasar.items()}, "halus")
        self.pose_ke(tid, f, d // 2, {"dada": {"bungkuk": 18}}, "keluar", tahan_f=0, kembali_f=d // 2)
        self.duduk[tid].append((f + d, True))
        self.fk_kaki[tid].append((f, 10 ** 9))

    def aksi_berdiri(self, tid, f, a):
        d = self._f(a, "durasi", 0.7)
        v = self.akar[tid].nilai(f)
        self.pose_ke(tid, f, d // 2, {"dada": {"bungkuk": 20}}, "keluar", tahan_f=0, kembali_f=d // 2)
        self.akar_ke(tid, f + 2, f + d, z=v[2] + TURUN_DUDUK)
        nol = {s: [0.0] * 6 for s in ("kaki_atas_ka", "kaki_atas_ki", "kaki_bawah_ka", "kaki_bawah_ki", "lengan_atas_ka", "lengan_atas_ki", "lengan_bawah_ka", "lengan_bawah_ki")}
        self.pose_ke(tid, f, d, nol, "halus")
        self.duduk[tid].append((f, False))
        # kaki kembali dikunci IK setelah berdiri tegak
        self.fk_kaki[tid] = [(a0, min(a1, f + d) if a0 <= f else a1) for a0, a1 in self.fk_kaki[tid]]

    def aksi_jalan(self, tid, f, a, lari=False):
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
            # berbalik dulu baru jalan: mata & kepala menoleh duluan, badan menyusul, kaki melangkah kecil memutar
            f_putar = max(6, round(self.fps * (0.22 + 0.28 * abs(rel) / 180)))
            lead = max(-50.0, min(50.0, rel * 0.4))
            self.pose_ke(tid, f, max(3, f_putar // 2), {"kepala": {"toleh": lead}}, "halus", tahan_f=0, kembali_f=f_putar)
            self.pose_ke(tid, f + 1, max(3, f_putar // 2), {"dada": {"putar": lead * 0.35}}, "halus", tahan_f=0, kembali_f=f_putar)
            self.akar_ke(tid, f + 2, f + 2 + f_putar, yaw=yaw)
            mulai = f + 2 + f_putar
        else:
            f_putar = 6
            self.akar_ke(tid, f, f + f_putar, yaw=yaw)
            mulai = f + 2
        d = max(6, round(jarak / kec * self.fps + 0.5 * self.fps))
        # profil kecepatan trapesium (mulai & berhenti halus)
        tr = self.akar[tid]
        lama = tr.nilai(mulai + d)
        tr.hapus(mulai, mulai + d)
        f_acc = min(int(0.3 * self.fps), d // 3)
        prof = []
        for i in range(d + 1):
            if i < f_acc:
                w = 0.5 * (i / f_acc) ** 2 * f_acc
            elif i > d - f_acc:
                j = d - i
                w = (d - f_acc) - 0.5 * (j / f_acc) ** 2 * f_acc
            else:
                w = 0.5 * f_acc + (i - f_acc)
            prof.append(w)
        tot = prof[-1] or 1
        yaw_saat = tr.nilai(mulai)[3]
        for i in range(0, d + 1):
            u = prof[i] / tot
            tr.pasang(mulai + i, [v[0] + dx * u, v[1] + dy * u, v[2], yaw if i > 3 else yaw_saat + (yaw - yaw_saat) * (i / 4), 0, 0], "linear")
        tr.k = [(ff, (vv if ff <= mulai + d else [vv[0] + (v[0] + dx - lama[0]), vv[1] + (v[1] + dy - lama[1])] + vv[2:]), e, m)
                for ff, vv, e, m in tr.k]
        self.jalan.setdefault(tid, []).append((mulai, mulai + d, [p_ / tot * jarak for p_ in prof], lari))
        # SFX langkah dipasang saat bake, tepat di frame tumit menapak (dari perencana langkah kaki)

    def aksi_lari(self, tid, f, a):
        self.aksi_jalan(tid, f, a, lari=True)

    def aksi_bidik(self, tid, f, a):
        s = self._tangan(a)
        rel = self._rel(tid, f, a)
        tahan = self._f(a, "tahan", 2.0)
        if "ke" in a:
            pose = self.tangan_ke(tid, f, [s], {"dunia": a["ke"]})
        else:
            r = math.radians(rel)
            pose = self.ik_lengan(tid, s, Vector((1.5 * math.sin(r), -1.5 * math.cos(r), 1.4)))
        pose.update({"kepala": {"toleh": rel * 0.8}, "dada": {"putar": rel * 0.2}})
        self.pose_ke(tid, f, 6, pose,
                     "cepat", antisipasi=0.08, lewat=0.05, tahan_f=tahan, kembali_f=10 if a.get("turunkan", True) else None)
        self.isyarat.append({"t": f / self.fps, "jenis": "kokang", "tokoh": tid})

    def aksi_tembak(self, tid, f, a):
        s = self._tangan(a)
        self.pose_ke(tid, f, 2, {f"lengan_atas_{s}": {"maju": 14, "_relatif": True}, "dada": {"bungkuk": -3, "_relatif": True}},
                     "cepat", tahan_f=1, kembali_f=7)
        self.isyarat.append({"t": f / self.fps, "jenis": "tembakan", "tokoh": tid})
        self.getar.append((f, float(a.get("kuat", 1.2))))
        self.efek.append({"jenis": "kilat_moncong", "frame": f, "benda": a.get("benda"), "tokoh": tid})
        self.reaksi_kontak(tid, f, 9.0, 1.3)

    def aksi_jatuh(self, tid, f, a):
        """Rebah ke belakang/depan berporos di telapak (seperti pohon tumbang), mendarat dengan pantulan kecil.
        Akar dinaikkan setebal badan supaya punggung/dada rebah tepat di lantai (tidak tenggelam)."""
        d = self._f(a, "durasi", 0.7)
        s = self.T[tid].skala
        v = self.akar[tid].nilai(f)
        yaw = math.radians(v[3])
        belakang = a.get("arah", "belakang") == "belakang"
        arah = -1 if belakang else 1
        tr = self.akar[tid]
        fw = (math.sin(yaw), -math.cos(yaw))
        geser = float(a.get("geser", 0.25)) * s  # telapak terseret berlawanan arah jatuh
        x1, y1 = v[0] - arah * fw[0] * geser, v[1] - arah * fw[1] * geser
        zt = v[2] + 0.19 * s
        sudut = 88.0 * arah
        self.pose_ke(tid, f, d, {"kaki_atas_ka": {"maju": 8}, "kaki_atas_ki": {"maju": 4}, "kaki_bawah_ka": {"tekuk": 12}, "kaki_bawah_ki": {"tekuk": 6},
                                 "lengan_atas_ka": {"buka": 76, "maju": -35}, "lengan_atas_ki": {"buka": 66, "maju": -30},
                                 "lengan_bawah_ka": {"tekuk": 22}, "lengan_bawah_ki": {"tekuk": 34},
                                 "pinggul": [0.0] * 6, "dada": [0.0] * 6, "kepala": {"angguk": 14 * arah}}, "masuk")
        tr.hapus(f, f + d + 12)
        tr.potong(f)
        tr.pasang(f + d, [x1, y1, zt, v[3], sudut, 0], "masuk")
        tr.pasang(f + d + 3, [x1, y1, zt + 0.05 * s, v[3], sudut * 0.93, 0], "keluar")
        tr.pasang(f + d + 7, [x1, y1, zt, v[3], sudut, 0], "halus")
        # kepala terlambat menghantam kanvas lalu memantul kecil
        self.pose_ke(tid, f + d, 3, {"kepala": {"angguk": -10 * arah}}, "keluar", tahan_f=2, kembali_f=8)
        self.isyarat.append({"t": (f + d) / self.fps, "jenis": "jatuh", "tokoh": tid})
        self.getar.append((f + d, float(a.get("kuat", 1.0))))
        self.fk_kaki[tid].append((f, 10 ** 9))
        if a.get("ekspresi"):
            self.ekspresi_di(tid, f, a["ekspresi"])

    def _ekspresi_terakhir(self, tid, f):
        e = "datar"
        for ff, nm in sorted(self.ekspresi.get(tid, []), key=lambda x: x[0]):
            if ff <= f:
                e = nm
        return e

    # ── tinju: kuda-kuda, pukulan jab/straight/hook/uppercut (IK ke kepala lawan), hindar, tangkis, reaksi & KO ──
    def _kidal(self, tid):
        return bool(self.kidal.get(tid, self.T[tid].spec.get("kidal", False)))

    def _sisi_tinju(self, tid):
        """(tangan/kaki depan, belakang). Ortodoks: kiri di depan."""
        return ("ka", "ki") if self._kidal(tid) else ("ki", "ka")

    def _kaki_kuda(self, tid, j):
        x, y, yw = KUDA["depan"] if j == self._sisi_tinju(tid)[0] else KUDA["belakang"]
        return (-x, y, -yw) if self._kidal(tid) else (x, y, yw)

    def _di_kuda(self, tid, f):
        return any(a <= f < b for a, b, _ in self.kuda.get(tid, []))

    @staticmethod
    def _cermin(d, cm):
        return {k: (v * cm if k in ("putar", "toleh", "miring") else v) for k, v in d.items()}

    def _pose_kuda(self, tid):
        cm = -1.0 if self._kidal(tid) else 1.0
        return (semantik("pinggul", self._cermin(KUDA["pinggul"], cm)), semantik("dada", self._cermin(KUDA["dada"], cm)),
                semantik("kepala", self._cermin(KUDA["kepala"], cm)))

    def _jaga(self, tid, tinggi="normal"):
        """Pose lengan jaga: 'normal' (sarung di depan wajah), 'tinggi'/True (tangkis, menutup wajah), 'rendah' (santai/sombong)."""
        dpn, blk = self._sisi_tinju(tid)
        SX = {"ka": -1.0, "ki": 1.0}
        pose = {}
        for s_, pos_ in ((dpn, "depan"), (blk, "belakang")):
            if tinggi in (True, "tinggi"):
                kunci, kut = "tangkis", (0.35, 0.05, -1.0)
            elif tinggi == "rendah":
                kunci, kut = f"rendah_{pos_}", (0.4, 0.6, -0.8)
            else:
                kunci, kut = f"jaga_{pos_}", (0.35, 0.05, -1.0)
            x, y, z = KUDA[kunci]
            pose.update(self.ik_lengan(tid, s_, Vector((x * SX[s_], y, z)), (kut[0] * SX[s_], kut[1], kut[2])))
        return pose

    def aksi_jaga(self, tid, f, a):
        """Ganti tinggi jaga di tengah kuda-kuda: 'rendah' (sombong, wajah terbuka), 'normal', 'tinggi' (menutup wajah)."""
        pose = self._jaga(tid, a.get("tinggi", "normal"))
        if a.get("tinggi") == "rendah":
            kp = list(self.trek[(tid, "kepala")].nilai(f))
            kp[0] -= 8  # dagu terangkat
            pose["kepala"] = kp
        self.pose_ke(tid, f, self._f(a, "durasi", 0.3), pose, "halus", lewat=0.04, presisi=True)

    def _ke_ik(self, tid, P, pg, dd):
        """Titik di frame akar (satuan lokal) -> koordinat IK lengan (seolah dada tegak di tempat bawaannya)."""
        r15 = self.T[tid].rig != "r6"
        zd = 0.20 if r15 else 0.0
        Rp = Euler([math.radians(x) for x in pg[:3]], "XYZ").to_matrix()
        Rd = Euler([math.radians(x) for x in dd[:3]], "XYZ").to_matrix()
        q = Rp.transposed() @ (Vector(P) - Vector((pg[3], pg[4], 0.70 + pg[5])))
        c = Rd.transposed() @ (q - Vector((dd[3], dd[4], zd + dd[5])))
        return c + Vector((0, 0, 0.70 + zd))

    def _ke_dunia(self, tid, f, p):
        v = self.akar[tid].nilai(f)
        s = self.T[tid].skala
        yaw = math.radians(v[3])
        x, y = p[0] * s, p[1] * s
        return Vector((v[0] + x * math.cos(yaw) - y * math.sin(yaw), v[1] + x * math.sin(yaw) + y * math.cos(yaw), v[2] + p[2] * s))

    def _kepala_di(self, tid, lawan, f):
        """Pusat kepala lawan di frame akar penyerang (satuan lokal penyerang)."""
        v = self.akar[lawan].nilai(f)
        sl = self.T[lawan].skala
        yaw = math.radians(v[3])
        cond = 0.08 if self._di_kuda(lawan, f) else 0.0
        p = Vector((v[0] + math.sin(yaw) * cond * sl, v[1] - math.cos(yaw) * cond * sl, v[2] + (1.56 if cond else 1.63) * sl))
        return self.ke_badan(tid, f, p) / self.T[tid].skala

    def aksi_kuda_kuda(self, tid, f, a):
        """Kuda-kuda tinju: telapak melangkah ke posisi serong, pinggul turun & serong, sarung naik menjaga wajah,
        badan memantul ringan. 'lama' (detik sejak aksi) mengakhiri kuda-kuda; tanpa itu sampai akhir video."""
        if "kidal" in a:
            self.kidal[tid] = bool(a["kidal"])
        f1 = f + self._f(a, "lama", 0) if "lama" in a else 10 ** 9
        self.kuda.setdefault(tid, []).append([f, f1, bool(a.get("pantul", True))])
        pg, dd, kp = self._pose_kuda(tid)
        if a.get("jaga") == "rendah":
            kp = list(kp)
            kp[0] -= 8
        pose = {"pinggul": pg, "dada": dd, "kepala": kp}
        pose.update(self._jaga(tid, a.get("jaga", "normal")))
        if f <= 0:
            for s_, v_ in pose.items():
                if (tid, s_) in self.trek:
                    self.trek[(tid, s_)] = Trek(v_)
        else:
            self.pose_ke(tid, f, self._f(a, "durasi", 0.4), pose, "halus", lewat=0.03)
        if "ke" in a:
            self.akar_ke(tid, f, f + max(4, self._f(a, "durasi", 0.4)), yaw=self.yaw_ke(tid, f, a["ke"]))
        if f1 < 10 ** 8:  # keluar dari kuda-kuda: badan tegak, sarung turun santai
            turun = {"pinggul": [0.0] * 6, "dada": [0.0] * 6, "kepala": [0.0] * 6}
            for s_, sx in (("ka", -1), ("ki", 1)):
                turun[f"lengan_atas_{s_}"] = {"maju": 22, "buka": 8}
                turun[f"lengan_bawah_{s_}"] = {"tekuk": 70}
            self.pose_ke(tid, f1, 10, turun, "halus")

    def aksi_pukul(self, tid, f, a):
        gaya = a.get("gaya")
        if gaya not in PUKULAN:
            return self._pukul_sederhana(tid, f, a)
        P = PUKULAN[gaya]
        dpn, blk = self._sisi_tinju(tid)
        s = a["tangan"] if a.get("tangan") in ("ka", "ki") else (dpn if P["tangan"] == "depan" else blk)
        cm = 1.0 if s == "ki" else -1.0  # tabel ditulis untuk tangan kiri
        lawan = a.get("kena") or a.get("ke")
        hasil = a.get("hasil", "kena" if a.get("kena") else "meleset")
        kuat = float(a.get("kuat", 1.0))
        ko = bool(a.get("ko"))
        fa, fl = P["ancang"], P["lontar"]
        fi = f + fa + fl  # frame benturan
        hs = (3 if ko else 2) if hasil == "kena" else 0
        tahan = max(P["tahan"], hs + 1)
        maju = float(a.get("maju", 0.0)) * self.T[tid].skala
        balik = float(a.get("balik", 0.0)) * self.T[tid].skala  # langkah keluar lagi sesudah memukul (masuk-keluar)
        if maju:  # melangkah masuk sambil memukul; telapak menyusul lewat perencana langkah
            v = self.akar[tid].nilai(f)
            yr = math.radians(v[3])
            self.akar_ke(tid, f, fi, x=v[0] + math.sin(yr) * maju, y=v[1] - math.cos(yr) * maju)
        if hasil == "meleset" and a.get("hindar") and self._ada(lawan):  # lawan menghindar tepat waktu
            g = a["hindar"]
            self.aksi_hindar(lawan, fi - (5 if g == "merunduk" else 4), {"gaya": g, "tetap": a.get("hindar_tetap", False)})
        if hasil == "tangkis" and self._ada(lawan):
            self.aksi_tangkis(lawan, fi - 4, {"tahan": 0.2})
        sendi = [x for x in ("pinggul", "dada", "kepala", f"lengan_atas_{s}", f"lengan_bawah_{s}") if (tid, x) in self.trek]
        asal = {x: self.trek[(tid, x)].nilai(fi + tahan + 1) for x in sendi}
        pg_k = semantik("pinggul", self._cermin(P["pinggul"], cm))
        dd_k = semantik("dada", self._cermin(P["dada"], cm))
        kp_k = semantik("kepala", {"toleh": -(pg_k[2] + dd_k[2]), "angguk": -(pg_k[0] + dd_k[0]) + 5})
        # titik sasaran di frame akar penyerang
        H = self._kepala_di(tid, lawan, fi) if self._ada(lawan) else Vector((0, -1.25, 1.56))
        u = Vector((-H.x, -H.y, 0.0))
        u = u.normalized() if u.length > 1e-4 else Vector((0, 1, 0))
        sv = Vector((u.y, -u.x, 0.0)) * cm  # sisi datangnya pukulan melingkar
        if gaya in ("jab", "straight"):
            C = H + u * (0.82 if hasil == "tangkis" else 0.36) + Vector((0, 0, -0.03))
        elif gaya == "hook":
            C = H + sv * (0.42 if hasil == "tangkis" else 0.36) + u * (0.22 if hasil == "tangkis" else 0.10)
        else:  # uppercut: sarung naik tepat di bawah dagu
            C = H + u * 0.27 + Vector((0, 0, -0.24))
        if hasil == "meleset":  # pukulan terus melaju melewati tempat kepala tadi
            if gaya == "hook":
                C = H - sv * 0.25 + u * 0.10 + Vector((0, 0, 0.06))
            else:
                C = C + (Vector((0, 0, 0.20)) if gaya == "uppercut" else -u * 0.12)
        kut = P["kutub"]
        pose_k = {"pinggul": pg_k, "dada": dd_k, "kepala": kp_k}
        pose_k.update(self.ik_lengan(tid, s, self._ke_ik(tid, C, pg_k, dd_k), (kut[0] * cm, kut[1], kut[2]), P.get("bahu", 0.0)))
        lag0 = {x: 0 for x in sendi}
        lag0["kepala"] = 1
        if fa > 0:  # ancang-ancang: badan memutar berlawanan (memegas), sarung ke titik awal lintasan
            pg_a, dd_a = list(asal["pinggul"]), list(asal["dada"])
            pa = P.get("putar_ancang", 0.0) * cm
            pg_a[2] += pa * 0.6
            dd_a[2] += pa * 0.4
            pg_a[5] -= P.get("turun_ancang", 0.0)
            if gaya == "uppercut":
                dd_a[1] += 7 * cm
                dd_a[0] += 6
            kp_a = semantik("kepala", {"toleh": -(pg_a[2] + dd_a[2]), "angguk": -(pg_a[0] + dd_a[0]) + 5})
            if gaya == "hook":
                Ta, ka_ = Vector((0.66 * cm, -0.28, 1.46)), (1.0 * cm, 0.2, 0.5)
            elif gaya == "uppercut":
                Ta, ka_ = Vector((0.40 * cm, -0.30, 1.04)), (0.4 * cm, 0.6, -1.0)
            else:
                x_, y_, z_ = KUDA["jaga_depan" if s == dpn else "jaga_belakang"]
                Ta, ka_ = Vector((x_ * cm, y_ + 0.07, z_ - 0.04)), (0.5 * cm, 0.3, -1.0)
            pose_a = {"pinggul": pg_a, "dada": dd_a, "kepala": kp_a}
            pose_a.update(self.ik_lengan(tid, s, Ta, ka_))
            self.pose_ke(tid, f, fa, pose_a, "keluar", lag=lag0, presisi=0.12)
        self.pose_ke(tid, f + fa, fl, pose_k, "masuk", lag=lag0, antisipasi=P.get("antisipasi", 0.0), presisi=0.12)
        self.pose_ke(tid, fi + tahan, P["kembali"], asal, "halus", lag=lag0, presisi=0.35)
        for x in sendi:  # tahan di titik kena (termasuk hit-stop) tetap presisi
            self.presisi.setdefault((tid, x), []).append((fi, fi + tahan, 0.12))
        if balik:  # keluar lagi dari jarak pukul: jarak netral tetap renggang, tidak menempel
            v2 = self.akar[tid].nilai(fi + tahan)
            yr2 = math.radians(v2[3])
            self.akar_ke(tid, fi + tahan + 1, fi + tahan + 1 + max(7, P["kembali"]),
                         x=v2[0] - math.sin(yr2) * balik, y=v2[1] + math.cos(yr2) * balik)
        # bunyi, getar, efek, reaksi lawan
        if hasil == "kena":
            self.bekukan.setdefault(tid, []).append((fi, fi + hs))
            self.isyarat.append({"t": round(fi / self.fps, 3), "jenis": "pukulan_keras" if ko else "pukulan", "tokoh": tid})
            if gaya in ("hook", "uppercut"):
                self.isyarat.append({"t": round((fi - 2) / self.fps, 3), "jenis": "whoosh_pukul", "tokoh": tid, "db": -8})
            self.getar.append((fi, P["getar"] * kuat * (1.6 if ko else 1.0)))
            if self._ada(lawan):
                self.bekukan.setdefault(lawan, []).append((fi, fi + hs))
                arah = self._ke_dunia(tid, fi, H) - self._ke_dunia(tid, fi, Vector((0, 0, H.z)))
                arah.z = 0.0
                arah = (arah.normalized() if arah.length > 1e-4 else Vector((0, -1, 0))) + Vector((0, 0, 0.35 if gaya == "uppercut" else 0.15))
                self.efek.append({"frame": fi, "jenis": "keringat", "posisi": tuple(self._ke_dunia(tid, fi, C)), "arah": tuple(arah),
                                  "jumlah": 34 if ko else 18})
                self._reaksi_kena(lawan, fi, hs, tid, gaya, s, kuat, ko, a.get("ekspresi_sesudah"))
        elif hasil == "tangkis":
            self.isyarat.append({"t": round(fi / self.fps, 3), "jenis": "tangkis", "tokoh": tid})
            self.getar.append((fi, 0.35 * kuat))
            if self._ada(lawan):
                for x in ("lengan_atas_ka", "lengan_atas_ki"):
                    self.tambah_lapis(lawan, x, fi, 10, semantik(x, {"maju": -9 * kuat}), "kejut")
                self.tambah_lapis(lawan, "dada", fi, 12, semantik("dada", {"bungkuk": -4 * kuat}), "kejut")
                self.tambah_lapis(lawan, "kepala", fi + 1, 12, semantik("kepala", {"angguk": -5 * kuat}), "kejut")
        else:
            self.isyarat.append({"t": round((fi - 1) / self.fps, 3), "jenis": "whoosh_pukul", "tokoh": tid})

    def _reaksi_kena(self, k, fi, hs, penyerang, gaya, s, kuat, ko, ekspresi_sesudah=None):
        """Kepala tersentak searah pukulan sesudah hit-stop, badan terdorong; KO: lampu padam (lengan jatuh, lutut goyah)."""
        fr = fi + hs
        tanda = 1.0 if s == "ki" else -1.0
        if gaya in ("jab", "straight"):
            d = {"kepala": {"angguk": -16 * kuat, "toleh": 7 * tanda * kuat}, "dada": {"bungkuk": -7 * kuat, "putar": 4 * tanda * kuat}}
            mundur, tahan, kembali = 0.08 * kuat, 3, 10
        elif gaya == "hook":
            d = {"kepala": {"toleh": 40 * tanda * kuat, "miring": -12 * tanda * kuat, "angguk": -6 * kuat},
                 "dada": {"putar": 12 * tanda * kuat, "miring": -6 * tanda * kuat}}
            mundur, tahan, kembali = 0.05 * kuat, 4, 12
        else:
            d = {"kepala": {"angguk": -40 * kuat}, "dada": {"bungkuk": -16 * kuat}, "pinggul": {"naik": 0.03 * kuat, "bungkuk": -6 * kuat}}
            mundur, tahan, kembali = 0.12 * kuat, 4, 12
        asal = {x: self.trek[(k, x)].nilai(fr + 2 + tahan + 1) for x in d if (k, x) in self.trek}
        pose = {x: [p + q for p, q in zip(self.trek[(k, x)].nilai(fr), semantik(x, dd_))] for x, dd_ in d.items() if (k, x) in self.trek}
        self.pose_ke(k, fr, 2, pose, "cepat", lag={x: 0 for x in pose})
        self.ekspresi_di(k, fi, "kaget")
        if mundur:
            v = self.akar[k].nilai(fr)
            pa = self.akar[penyerang].nilai(fi)
            dx, dy = v[0] - pa[0], v[1] - pa[1]
            L = math.hypot(dx, dy) or 1.0
            self.akar_ke(k, fr, fr + 6, x=v[0] + dx / L * mundur, y=v[1] + dy / L * mundur, ease_="keluar")
        if ko:
            for w in self.kuda.get(k, []):
                if w[0] <= fi < w[1]:
                    w[1] = fi + 2
            lemas = {}
            for s_ in ("ka", "ki"):
                lemas[f"lengan_atas_{s_}"] = {"maju": 14, "buka": 16}
                lemas[f"lengan_bawah_{s_}"] = {"tekuk": 30}
            self.pose_ke(k, fr + 3, 12, lemas, "halus")
            pg = list(self.trek[(k, "pinggul")].nilai(fr + 2))
            pg[5] -= 0.05
            self.pose_ke(k, fr + 6, 14, {"pinggul": pg}, "halus")
            self.ekspresi_di(k, fr + 5, "pingsan")
        else:
            self.pose_ke(k, fr + 2 + tahan, kembali, asal, "halus")
            self.ekspresi_di(k, fr + tahan + 8, ekspresi_sesudah or "marah")

    def aksi_hindar(self, tid, f, a):
        """Menghindar: slip_kiri/slip_kanan (kepala keluar garis pukulan), merunduk (di bawah hook), mundur (condong ke belakang).
        Ditumpuk di atas pose sekarang, lalu kembali (kecuali 'tetap': pose dipertahankan untuk aksi berikutnya)."""
        gaya = a.get("gaya", "slip_kiri")
        cm = 1.0
        if gaya == "slip_kanan":
            gaya, cm = "slip_kiri", -1.0
        Hd = HINDAR.get(gaya, HINDAR["slip_kiri"])
        masuk = self._f(a, "durasi", 0.21 if gaya == "merunduk" else 0.17)
        tahan = self._f(a, "tahan", 0.12)
        kembali = self._f(a, "kembali", 0.35)
        asal = {x: self.trek[(tid, x)].nilai(f + masuk + tahan + 1) for x in Hd if (tid, x) in self.trek}
        pose = {x: [p + q for p, q in zip(self.trek[(tid, x)].nilai(f), semantik(x, self._cermin(d, cm)))] for x, d in Hd.items() if (tid, x) in self.trek}
        self.pose_ke(tid, f, masuk, pose, "keluar", lag={"kepala": 1, "pinggul": 0, "dada": 0})
        if not a.get("tetap"):
            self.pose_ke(tid, f + masuk + tahan, kembali, asal, "halus")

    def aksi_tangkis(self, tid, f, a):
        """Kedua sarung naik menutup wajah (high guard), dagu turun; lalu kembali ke jaga."""
        masuk = self._f(a, "durasi", 0.12)
        tahan = self._f(a, "tahan", 0.3)
        sendi = [x for x in ("lengan_atas_ka", "lengan_atas_ki", "lengan_bawah_ka", "lengan_bawah_ki", "kepala") if (tid, x) in self.trek]
        asal = {x: self.trek[(tid, x)].nilai(f + masuk + tahan + 1) for x in sendi}
        pose = self._jaga(tid, tinggi=True)
        kp = list(self.trek[(tid, "kepala")].nilai(f))
        kp[0] += 8
        pose["kepala"] = kp
        self.pose_ke(tid, f, masuk, pose, "keluar", presisi=True)
        self.pose_ke(tid, f + masuk + tahan, self._f(a, "kembali", 0.3), asal, "halus", presisi=True)

    def aksi_geser(self, tid, f, a):
        """Langkah tinju: akar bergeser maju/mundur/kiri/kanan (relatif arah hadap) atau 'ke' tempat/tokoh; telapak menyusul
        dengan langkah seret pendek (kaki depan dulu saat maju, kaki belakang dulu saat mundur)."""
        s = self.T[tid].skala
        d = self._f(a, "durasi", 0.35)
        v = self.akar[tid].nilai(f)
        yr = math.radians(v[3])
        fw, kr = (math.sin(yr), -math.cos(yr)), (math.cos(yr), math.sin(yr))
        if "ke" in a and not isinstance(a["ke"], (int, float)):
            tx, ty, _ = self.posisi(a["ke"], f) if self._ada(a["ke"]) else self._xy(a["ke"])
            if self._ada(a["ke"]):  # berhenti pada jarak tertentu dari tokoh itu
                jaga = float(a.get("jarak_sisa", 1.2)) * s
                dx, dy = tx - v[0], ty - v[1]
                L = math.hypot(dx, dy) or 1.0
                tx, ty = tx - dx / L * jaga, ty - dy / L * jaga
        else:
            jarak = float(a.get("jarak", 0.25)) * s
            vx, vy = {"maju": fw, "mundur": (-fw[0], -fw[1]), "kiri": kr, "kanan": (-kr[0], -kr[1])}.get(a.get("arah", "maju"), fw)
            tx, ty = v[0] + vx * jarak, v[1] + vy * jarak
        yaw = self.yaw_ke(tid, f + d, a["hadap"]) if a.get("hadap") else None
        self.akar_ke(tid, f, f + d, x=tx, y=ty, yaw=yaw, ease_="halus")

    def aksi_angkat_tangan(self, tid, f, a):
        """Kemenangan: satu sarung terangkat lurus ke atas, dada membusung, kepala mendongak."""
        s = self._tangan(a)
        SX = -1.0 if s == "ka" else 1.0
        pose = self.ik_lengan(tid, s, Vector((0.40 * SX, -0.10, 2.05)), (1.0 * SX, 0.3, 0.0))
        pose["dada"] = semantik("dada", {"bungkuk": -6})
        pose["kepala"] = semantik("kepala", {"angguk": -14})
        self.pose_ke(tid, f, self._f(a, "durasi", 0.3), pose, "keluar", lewat=0.08, presisi=True)
        if a.get("ekspresi"):
            self.ekspresi_di(tid, f, a["ekspresi"])

    def aksi_adu_sarung(self, tid, f, a):
        """Mengadu kedua sarung di depan dada (gestur sombong/siap), dengan bunyi 'tuk'."""
        sendi = [x for x in ("lengan_atas_ka", "lengan_atas_ki", "lengan_bawah_ka", "lengan_bawah_ki") if (tid, x) in self.trek]
        kali = int(a.get("kali", 2))
        asal = {x: self.trek[(tid, x)].nilai(f + 8 * kali + 8) for x in sendi}
        temu, buka = {}, {}
        for s_, sx in (("ka", -1), ("ki", 1)):
            temu.update(self.ik_lengan(tid, s_, Vector((0.21 * sx, -0.46, 1.32)), (0.5 * sx, 0.3, -1.0)))
            buka.update(self.ik_lengan(tid, s_, Vector((0.44 * sx, -0.40, 1.38)), (0.5 * sx, 0.3, -1.0)))
        g = f
        for i in range(kali):
            self.pose_ke(tid, g, 4, temu, "masuk", presisi=True)
            self.isyarat.append({"t": round((g + 4) / self.fps, 3), "jenis": "tangkis", "tokoh": tid, "db": -7})
            self.tambah_lapis(tid, "dada", g + 4, 6, semantik("dada", {"bungkuk": 2}), "kejut")
            if i < kali - 1:
                self.pose_ke(tid, g + 5, 3, buka, "keluar", presisi=True)
            g += 8
        self.pose_ke(tid, g - 2, 8, asal, "halus", presisi=True)

    def _pukul_sederhana(self, tid, f, a):
        """Pukulan umum tanpa kuda-kuda (perkelahian jalanan): ancang-ancang, hantam, hit-stop."""
        s = self._tangan(a)
        cm = 1.0 if s == "ki" else -1.0
        sendi = [x for x in (f"lengan_atas_{s}", f"lengan_bawah_{s}", "dada") if (tid, x) in self.trek]
        asal = {x: self.trek[(tid, x)].nilai(f + 6 + 3 + 4) for x in sendi}
        self.pose_ke(tid, f, 6, {f"lengan_atas_{s}": {"maju": 30, "buka": 20}, f"lengan_bawah_{s}": {"tekuk": 110}, "dada": {"putar": 20 * cm}}, "keluar")
        fi = f + 6 + 3
        self.pose_ke(tid, f + 6, 3, {f"lengan_atas_{s}": {"maju": 92, "buka": -5}, f"lengan_bawah_{s}": {"tekuk": 0}, "dada": {"putar": -15 * cm}}, "masuk")
        self.pose_ke(tid, fi + 4, 10, asal, "halus")
        self.bekukan.setdefault(tid, []).append((fi, fi + 2))
        self.isyarat.append({"t": fi / self.fps, "jenis": "pukulan", "tokoh": tid})
        self.getar.append((fi, 1.0))
        if self._ada(a.get("kena")):
            k = a["kena"]
            self.pose_ke(k, fi + 2, 3, {"kepala": {"toleh": 35 * cm, "angguk": -15}, "dada": {"bungkuk": -12}}, "cepat", lewat=0.1, tahan_f=8, kembali_f=14)
            self.ekspresi_di(k, fi, "kaget")
            self.bekukan.setdefault(k, []).append((fi, fi + 2))
        self.reaksi_kontak(tid, fi, 2.5, 0.8)

    def aksi_lambai(self, tid, f, a):
        s = self._tangan(a)
        self.pose_ke(tid, f, 6, {f"lengan_atas_{s}": {"buka": 150}, f"lengan_bawah_{s}": {"tekuk": 20}}, "keluar", lewat=0.05)
        for i in range(3):
            self.pose_ke(tid, f + 8 + i * 8, 4, {f"lengan_bawah_{s}": {"tekuk": 45}}, "halus", tahan_f=0, kembali_f=4)
        self.pose_ke(tid, f + 36, 9, {f"lengan_atas_{s}": {"buka": 0}, f"lengan_bawah_{s}": {"tekuk": 0}}, "halus")

    def aksi_pegang_kepala(self, tid, f, a):
        p = self.tangan_ke(tid, f, ["ka", "ki"], [0.27, -0.04, 1.76], kutub=(1.0, 0.1, 0.25))
        p["kepala"] = {"angguk": 10}
        self.pose_ke(tid, f, 7, p, "keluar", lewat=0.05, tahan_f=self._f(a, "tahan", 1.2), kembali_f=10, presisi=True)
        self.ekspresi_di(tid, f, a.get("ekspresi", "takut"))

    def aksi_minum(self, tid, f, a):
        s = self._tangan(a)
        p = self.tangan_ke(tid, f, [s], [0.05, -0.36, 1.43], kutub=(0.8, 0.3, -1.0))
        p["kepala"] = {"angguk": -16}
        self.pose_ke(tid, f, 10, p, "halus", tahan_f=self._f(a, "tahan", 0.8), kembali_f=10, presisi=True)

    def aksi_bicara(self, tid, f, a):
        """Gestur otomatis saat dialog: tangan bergantian + anggukan kecil di kata penting."""
        f1 = self.frame(a.get("akhir", f / self.fps + 1.5))
        r = random.Random(a.get("id", f))
        g = f + 3
        sisi = r.choice(["ka", "ki"])
        while g < f1 - 10:
            if not a.get("tanpa_tangan") and self.T[tid].rig == "r15" or not a.get("tanpa_tangan"):
                kuat = float(a.get("kuat", 1.0))
                p = {f"lengan_atas_{sisi}": {"maju": r.uniform(22, 40) * kuat, "buka": r.uniform(4, 16)}}
                if self.T[tid].rig == "r15":
                    p[f"lengan_bawah_{sisi}"] = {"tekuk": r.uniform(35, 60) * kuat, "putar": r.uniform(-20, 10)}
                if self.duduk_di(tid, g):
                    p = {k_: {kk: vv * 0.6 for kk, vv in v_.items()} for k_, v_ in p.items()}
                    p[f"lengan_atas_{sisi}"]["maju"] = p[f"lengan_atas_{sisi}"].get("maju", 0) + 40
                lama = r.randint(int(0.6 * self.fps), int(1.3 * self.fps))
                self.pose_ke(tid, g, 6, p, "keluar", lewat=0.06, tahan_f=max(2, lama - 14), kembali_f=8)
            self.pose_ke(tid, g + 2, 3, {"kepala": {"angguk": r.uniform(4, 8), "_relatif": True}}, "keluar", tahan_f=1, kembali_f=5)
            g += r.randint(int(0.9 * self.fps), int(1.6 * self.fps))
            sisi = "ki" if sisi == "ka" else "ka"

    def aksi_tahan(self, tid, f, a):
        """Diam tegang: kurangi gerak idle (dipakai sebelum gerak cepat atau punchline)."""
        self.data.setdefault("_tenang", []).append((tid, f, f + self._f(a, "durasi", 0.6)))

    def aksi_ekspresi(self, tid, f, a):
        self.ekspresi_di(tid, f, a.get("ekspresi", "datar"))

    # ── lapisan prosedural & bake ──
    def _idle(self, tid, f, tenang):
        t = f / self.fps
        s = self.T[tid].seed
        nf = self._n.setdefault(tid, [Derau(s + i, 0.12 + 0.05 * i) for i in range(8)])
        k = 0.25 if tenang else 1.0
        napas = math.sin(6.2832 * t / 3.8 + s)
        out = {
            "dada": [0.9 * napas * k, 0.7 * nf[0](t) * k, 0.8 * nf[1](t) * k, 0, 0, 0.004 * napas * k],
            "kepala": [1.4 * nf[2](t) * k - 0.4 * napas * k, 0.9 * nf[3](t) * k, 2.0 * nf[4](t) * k, 0, 0, 0],
            "lengan_atas_ka": [1.2 * nf[5](t) * k, 1.0 * napas * k, 0, 0, 0, 0],
            "lengan_atas_ki": [1.2 * nf[6](t) * k, 1.0 * napas * k, 0, 0, 0, 0],
            "pinggul": [0, 1.2 * nf[7](t) * k, 0, 0.006 * nf[7](t) * k, 0, 0],
        }
        return out

    def _tumpuan(self, tid, n):
        """Jadwal pindah tumpuan berat (contrapposto) per frame: -1..1 (+ = bertumpu di kaki kanan/ka)."""
        r = random.Random(self.T[tid].seed + 5)
        titik = [(0.0, r.choice([-0.6, 0.0, 0.6]))]
        t = 0.0
        while t * self.fps < n:
            t += r.uniform(3.0, 7.0)
            titik.append((t, r.choice([-1.0, -0.6, 0.0, 0.6, 1.0])))
        tr = 0.9
        out = []
        for f in range(n):
            ts = f / self.fps
            v = titik[-1][1]
            for i in range(1, len(titik)):
                t1, v1 = titik[i]
                v0 = titik[i - 1][1]
                if ts < t1 - tr:
                    v = v0
                    break
                if ts < t1:
                    v = v0 + (v1 - v0) * ease("halus", (ts - (t1 - tr)) / tr)
                    break
            out.append(v)
        return out

    def _bobot_ik(self, tid, n):
        """1 = kaki dikunci IK (berdiri/jalan), 0 = kaki dipose bebas (duduk, jatuh), transisi 7 frame."""
        mask = [0.0 if any(a <= f < b for a, b in self.fk_kaki.get(tid, [])) else 1.0 for f in range(n)]
        out = []
        for f in range(n):
            lo, hi = max(0, f - 3), min(n - 1, f + 3)
            out.append(sum(mask[lo:hi + 1]) / (hi - lo + 1))
        return out

    # ── perencana langkah kaki: telapak menapak diam di lantai, tidak meluncur ──
    def _bobot_kuda(self, tid, n):
        """0..1 per frame: seberapa penuh kuda-kuda tinju (masuk/keluar 8 frame; mulai di frame 0 = langsung penuh)."""
        out = [0.0] * n
        for f0, f1, _ in self.kuda.get(tid, []):
            for f in range(max(0, f0), min(n, f1 + 8)):
                u_in = 1.0 if f0 <= 0 else min(1.0, (f - f0 + 1) / 8.0)
                u_out = 1.0 if f < f1 else max(0.0, 1.0 - (f - f1 + 1) / 8.0)
                out[f] = max(out[f], ease("halus", min(u_in, u_out)))
        return out

    def _rencana_kaki(self, tid, av, w_ik, wk=None):
        wk = wk or [0.0] * len(av)
        tk = self.T[tid]
        r15 = tk.rig != "r6"
        s = tk.skala
        K = KAKI["r15" if r15 else "r6"]
        n = len(av)
        SISI = ("ka", "ki")
        SX = {"ka": -1.0, "ki": 1.0}

        def dunia(f, lx, ly):
            v = av[f]
            y_ = math.radians(v[3])
            c, sn = math.cos(y_), math.sin(y_)
            return Vector((v[0] + (lx * c - ly * sn) * s, v[1] + (lx * sn + ly * c) * s, v[2]))

        kuda = {j: self._kaki_kuda(tid, j) for j in SISI} if self.kuda.get(tid) else None

        def rest(f, j):
            lx, ly = K["x"] * SX[j], K["maju"]
            if kuda and wk[f] > 0.0:  # kuda-kuda tinju: telapak serong (depan-belakang), kaki belakang menghadap keluar
                lx += (kuda[j][0] - lx) * wk[f]
                ly += (kuda[j][1] - ly) * wk[f]
            return dunia(f, lx, ly)

        def yaw_rest(f, j):
            return av[f][3] + (kuda[j][2] * wk[f] if kuda else 0.0)

        def pergelangan(c, yaw, pitch, poros):
            """R15: titik pergelangan dari tengah telapak + arah + pitch (+ = jari naik) + poros (tumit/datar/jari).
            R6: tengah telapak saja (kaki kaku tanpa pergelangan)."""
            c = Vector(c)
            if not r15:
                return c
            R = Matrix.Rotation(math.radians(yaw), 3, "Z")
            Rp = R @ Matrix.Rotation(math.radians(-pitch), 3, "X")
            if poros == "tumit":
                return c + R @ Vector((0, K["tumit"] * s, 0)) + Rp @ (Vector((0, -K["tumit"], K["mk"])) * s)
            if poros == "jari":
                return c + R @ Vector((0, -K["jari"] * s, 0)) + Rp @ (Vector((0, K["jari"], K["mk"])) * s)
            return c + Rp @ (Vector((0, 0, K["mk"])) * s)

        out = {j: {"p": [None] * n, "yaw": [0.0] * n, "pitch": [0.0] * n, "tumpu": [True] * n} for j in SISI}
        gait = [None] * n
        mendarat = []
        tanam = {j: {"c": rest(0, j), "yaw": yaw_rest(0, j)} for j in SISI}
        seg_jalan = sorted(self.jalan.get(tid, []), key=lambda x: x[0])
        selesai = set()
        langkah = None
        f = 0
        while f < n:
            if w_ik[f] <= 0.0:  # kaki dipose bebas: telapak 'ditanam ulang' di bawah pinggul
                for j in SISI:
                    tanam[j] = {"c": rest(f, j), "yaw": yaw_rest(f, j)}
                    out[j]["p"][f] = pergelangan(tanam[j]["c"], tanam[j]["yaw"], 0.0, "datar")
                    out[j]["yaw"][f] = tanam[j]["yaw"]
                langkah = None
                f += 1
                continue
            g = next((x for x in seg_jalan if x[0] <= f <= x[1] and id(x) not in selesai), None)
            if g is not None:
                selesai.add(id(g))
                g = (f, g[1], g[2], g[3])
                if langkah is not None:  # selesaikan langkah kecil yang sedang berjalan
                    tanam[langkah["j"]] = {"c": langkah["c1"], "yaw": langkah["y1"]}
                    langkah = None
                f = self._gaya_jalan(tid, g, av, tanam, out, gait, mendarat, rest, pergelangan)
                continue
            # berdiri: melangkah kecil kalau badan berputar/bergeser menjauhi telapak
            ws = min((x[0] for x in seg_jalan if x[0] > f), default=None)
            if langkah is None and (ws is None or ws - f >= 4):
                fa = min(n - 1, f + 3)
                skor, pilih = 0.0, None
                tinju = wk[f] > 0.5
                if tinju:  # langkah tinju: kaki depan dulu saat maju, kaki belakang dulu saat mundur
                    yr_ = math.radians(av[f][3])
                    gerak = (av[fa][0] - av[f][0]) * math.sin(yr_) - (av[fa][1] - av[f][1]) * math.cos(yr_)
                    dpn_ = self._sisi_tinju(tid)[0]
                for j in SISI:
                    d_ = rest(fa, j) - tanam[j]["c"]
                    d_.z = 0.0
                    dy_ = abs((yaw_rest(fa, j) - tanam[j]["yaw"] + 180) % 360 - 180)
                    sk = max(d_.length / (0.085 * s), dy_ / 22.0)
                    if tinju and ((gerak > 0.003 and j == dpn_) or (gerak < -0.003 and j != dpn_)):
                        sk *= 1.35
                    if sk > skor:
                        skor, pilih = sk, j
                if skor > 1.0:
                    d_ = rest(fa, pilih) - tanam[pilih]["c"]
                    d_.z = 0.0
                    if tinju:  # langkah seret petinju: cepat & rendah
                        nl = int(max(4, min(6, round(self.fps * (0.14 + 0.5 * d_.length / s)))))
                    else:
                        nl = int(max(5, min(9, round(self.fps * (0.20 + 0.8 * d_.length / s)))))
                    if ws is not None:  # langkah harus selesai sebelum mulai berjalan
                        nl = min(nl, ws - f)
                    fe = min(n - 1, f + nl)
                    langkah = {"j": pilih, "f0": f, "f1": fe, "c0": tanam[pilih]["c"].copy(), "y0": tanam[pilih]["yaw"],
                               "c1": rest(fe, pilih), "y1": yaw_rest(fe, pilih), "angkat": 0.035 if tinju else 0.06}
            for j in SISI:
                if langkah is not None and langkah["j"] == j:
                    L_ = langkah
                    u = (f - L_["f0"]) / max(1, L_["f1"] - L_["f0"])
                    e_ = ease("halus", u)
                    c = L_["c0"].lerp(L_["c1"], e_)
                    yw = L_["y0"] + ((L_["y1"] - L_["y0"] + 180) % 360 - 180) * e_
                    pt = -8.0 * math.sin(math.pi * u)
                    p_ = pergelangan(c, yw, pt, "datar")
                    p_.z += L_["angkat"] * s * math.sin(math.pi * u)
                    out[j]["p"][f], out[j]["yaw"][f], out[j]["pitch"][f] = p_, yw, pt
                    out[j]["tumpu"][f] = u >= 1.0
                else:
                    out[j]["p"][f] = pergelangan(tanam[j]["c"], tanam[j]["yaw"], 0.0, "datar")
                    out[j]["yaw"][f] = tanam[j]["yaw"]
            if langkah is not None and f >= langkah["f1"]:
                tanam[langkah["j"]] = {"c": langkah["c1"], "yaw": langkah["y1"]}
                mendarat.append((f, 0.4, False))
                langkah = None
            f += 1
        return out, gait, mendarat

    def _gaya_jalan(self, tid, g, av, tanam, out, gait, mendarat, rest, pergelangan):
        """Siklus jalan/lari berbasis jarak: fase maju sesuai jarak tempuh, telapak menapak tepat di tempatnya
        selama fase tumpu (tumit -> rata -> jinjit), fase ayun melengkung. Kembalikan frame sesudah segmen."""
        tk = self.T[tid]
        s = tk.skala
        n = len(av)
        f0, f1, _, lari = g
        f1 = min(int(f1), n - 1)
        G = GAYA_JALAN[lari]
        idx = list(range(f0, f1 + 1))
        m = len(idx)
        D = [0.0]
        for f in idx[1:]:
            D.append(D[-1] + math.hypot(av[f][0] - av[f - 1][0], av[f][1] - av[f - 1][1]))
        v = []
        for i in range(m):
            a_, b_ = max(0, i - 2), min(m - 1, i + 2)
            v.append((D[b_] - D[a_]) / max(1, b_ - a_) * self.fps)
        amp = [max(0.0, min(1.0, vi / G["v"])) for vi in v]
        S = [G["S"] * s * max(0.6, min(1.15, 0.6 + 0.4 * vi / G["v"])) for vi in v]
        st_ = [0.62 + (G["st"] - 0.62) * a for a in amp] if lari else [G["st"]] * m
        # fase awal: kaki belakang mulai tepat di bawah pinggul (tengah fase tumpu), kaki depan langsung melangkah
        # pendek. Dengan begitu kaki belakang tidak tertinggal terlalu jauh (tidak terseret) di langkah pertama.
        phi = [st_[0] / 2.0 - 0.1]
        for i in range(1, m):
            phi.append(phi[-1] + (D[i] - D[i - 1]) / S[i])
        yr0 = math.radians(av[min(f1, f0 + 6)][3])
        maju = Vector((math.sin(yr0), -math.cos(yr0), 0.0))
        akar0 = Vector(av[f0][:3])
        L = min(("ka", "ki"), key=lambda j: (tanam[j]["c"] - akar0).dot(maju))  # kaki yang lebih belakang melangkah duluan
        T_ = "ki" if L == "ka" else "ka"
        off = {L: 0.6, T_: 0.1}
        keadaan = {L: "tumpu", T_: "tumpu"}
        pit_tapak = {L: 0.0, T_: 0.0}
        ayun = {}
        jinjit = -(30.0 if lari else 22.0)

        def cari(phi_t, i0):
            for i in range(i0, m):
                if phi[i] >= phi_t:
                    return i
            return None

        for i, f in enumerate(idx):
            for j in (L, T_):
                p = (phi[i] + off[j]) % 1.0
                if keadaan[j] == "tumpu" and p >= st_[i] and i < m - 1:
                    il = cari(phi[i] + (1.0 - p), i + 1)
                    paksa = il is None
                    if paksa:
                        il = m - 1
                    fl = idx[il]
                    y1 = av[fl][3]
                    if paksa:
                        c1, pit1 = rest(fl, j), 0.0
                    else:
                        yr = math.radians(y1)
                        fw = Vector((math.sin(yr), -math.cos(yr), 0.0))
                        c1 = rest(fl, j) + fw * (st_[il] * S[il] / 2.0)
                        pit1 = (8.0 if lari else 12.0) * max(0.3, amp[il])
                        akhir = rest(idx[-1], j)  # jangan melangkah melewati tempat berhenti
                        lewat_ = (c1 - akhir).dot(fw)
                        if lewat_ > 0.0:
                            c1 = c1 - fw * lewat_
                            pit1 *= 0.5
                    pit0 = out[j]["pitch"][f - 1] if f > 0 and out[j]["pitch"][f - 1] is not None else 0.0
                    A0 = pergelangan(tanam[j]["c"], tanam[j]["yaw"], pit0, "jari" if pit0 < -0.5 else "datar")
                    A1 = pergelangan(c1, y1, pit1, "tumit" if pit1 > 0.5 else "datar")
                    ayun[j] = {"i0": i, "i1": il, "A0": A0, "A1": A1, "y0": tanam[j]["yaw"], "y1": y1, "p0": pit0, "p1": pit1, "c1": c1}
                    keadaan[j] = "ayun"
                if keadaan[j] == "ayun":
                    A = ayun[j]
                    if i >= A["i1"]:
                        tanam[j] = {"c": A["c1"], "yaw": A["y1"]}
                        pit_tapak[j] = A["p1"]
                        keadaan[j] = "tumpu"
                        mendarat.append((f, 0.55 + 0.45 * amp[i], lari))
                    else:
                        u = (i - A["i0"]) / max(1, A["i1"] - A["i0"])
                        e_ = ease("halus", u)
                        P = A["A0"].lerp(A["A1"], e_)
                        P.z += G["angkat"] * s * max(0.35, amp[i]) * math.sin(math.pi * u) ** 0.8
                        out[j]["p"][f] = P
                        out[j]["yaw"][f] = A["y0"] + ((A["y1"] - A["y0"] + 180) % 360 - 180) * e_
                        out[j]["pitch"][f] = A["p0"] + (A["p1"] - A["p0"]) * e_
                        out[j]["tumpu"][f] = False
                        continue
                # fase tumpu: tumit menapak -> telapak rata -> jinjit sebelum lepas
                q = p / max(0.05, st_[i])
                naik_lagi = (phi[-1] - phi[i]) > (st_[i] - p) + 1e-6 and i < m - 2
                if q < 0.15 and pit_tapak[j] > 0.5:
                    pt, poros = pit_tapak[j] * (1 - ease("halus", q / 0.15)), "tumit"
                elif q >= 0.72 and naik_lagi:
                    pt, poros = jinjit * max(0.3, amp[i]) * ease("halus", (q - 0.72) / 0.28), "jari"
                else:
                    pt, poros = 0.0, "datar"
                out[j]["p"][f] = pergelangan(tanam[j]["c"], tanam[j]["yaw"], pt, poros)
                out[j]["yaw"][f] = tanam[j]["yaw"]
                out[j]["pitch"][f] = pt
                out[j]["tumpu"][f] = True
            gait[f] = (phi[i], amp[i], L, lari, st_[i])
        return f1 + 1

    # ── IK kaki: pinggul -> lutut -> pergelangan (R15), kaki kaku (R6) ──
    def _ik_kaki(self, tk, j, M_hb, R_hb, A, yaw_kaki, pitch, yaw_panggul):
        a = M_hb.inverted() @ A
        tau = max(-40.0, min(40.0, (yaw_kaki - yaw_panggul + 180) % 360 - 180))
        Rz_t = Matrix.Rotation(math.radians(-tau), 3, "Z")
        if tk.rig != "r6":
            K = KAKI["r15"]
            L1, L2 = K["L1"], K["L2"]
            t = a.copy()
            th1 = psi = be = 0.0
            Rt = Matrix.Identity(3)
            for _ in range(4):
                tw = Rz_t @ t
                D = max(abs(L1 - L2) + 0.01, min(L1 + L2 - 0.001, tw.length))
                d = tw.normalized() if tw.length > 1e-6 else Vector((0, 0, -1))
                psi = math.asin(max(-1.0, min(1.0, -d.x)))
                th_l = math.atan2(d.y, -d.z)
                al = math.acos(max(-1.0, min(1.0, (L1 * L1 + D * D - L2 * L2) / (2 * L1 * D))))
                be = math.pi - math.acos(max(-1.0, min(1.0, (L1 * L1 + L2 * L2 - D * D) / (2 * L1 * L2))))
                th1 = th_l - al
                Rt = Euler((th1, psi, math.radians(tau)), "YXZ").to_matrix()
                fk = Rt @ (Vector((0, 0, -L1)) + Matrix.Rotation(be, 3, "X") @ Vector((0, 0, -L2)))
                t = t + (a - fk)
            R_betis = R_hb @ Rt @ Matrix.Rotation(be, 3, "X")
            R_kaki = Matrix.Rotation(math.radians(yaw_kaki), 3, "Z") @ Matrix.Rotation(math.radians(-pitch), 3, "X")
            e = (R_betis.transposed() @ R_kaki).to_euler("XYZ")
            meleset = (a - fk).length
            return {f"kaki_atas_{j}": [math.degrees(th1), math.degrees(psi), tau, 0, 0, 0],
                    f"kaki_bawah_{j}": [math.degrees(be), 0, 0, 0, 0, 0],
                    f"telapak_{j}": [math.degrees(e.x), math.degrees(e.y), math.degrees(e.z), 0, 0, 0]}, meleset
        K = KAKI["r6"]
        sx = -1.0 if j == "ka" else 1.0
        vk = Vector((-K["x"] * sx, K["maju"], -K["L"]))
        vn = vk.normalized()
        psi0 = math.asin(max(-1.0, min(1.0, -vn.x)))
        th0 = math.atan2(vn.y, -vn.z)
        t = a.copy()
        th = psi = 0.0
        fk = vk
        for _ in range(4):
            tw = Rz_t @ t
            d = tw.normalized() if tw.length > 1e-6 else Vector((0, 0, -1))
            psi = math.asin(max(-1.0, min(1.0, -d.x))) - psi0
            th = math.atan2(d.y, -d.z) - th0
            fk = Euler((th, psi, math.radians(tau)), "YXZ").to_matrix() @ vk
            t = t + (a.normalized() * fk.length - fk)
        meleset = (a - fk).length
        return {f"kaki_atas_{j}": [math.degrees(th), math.degrees(psi), tau, 0, 0, 0]}, meleset

    # ── tatapan: mata mendahului kepala + lirikan kecil; kedip yang punya alasan ──
    def _tatapan(self, tid, H, V):
        n = len(H)
        r = random.Random(self.T[tid].seed + 77)
        yaw, z = [0.0] * n, [0.0] * n
        for f in range(n):
            yaw[f] = max(-9.0, min(9.0, 0.85 * (H[min(n - 1, f + 5)] - H[f])))
            z[f] = max(-0.014, min(0.014, -0.0007 * (V[min(n - 1, f + 4)] - V[f])))
        jadwal, t = [], r.uniform(0.6, 1.6)
        while t * self.fps < n:
            jadwal.append((int(t * self.fps), r.choice([-3.0, -2.0, -1.2, 0.0, 0.0, 1.2, 2.0, 3.0])))
            t += r.uniform(0.9, 2.6)
        dart, k = 0.0, 0
        for f in range(n):
            while k < len(jadwal) and jadwal[k][0] <= f:
                dart = jadwal[k][1]
                k += 1
            if abs(H[min(n - 1, f + 3)] - H[max(0, f - 3)]) < 3.0:
                yaw[f] += dart
        hasil = saring_pegas([[a_, b_] for a_, b_ in zip(yaw, z)], 9.0, 0.9, 1.0, self.fps)
        return [h[0] for h in hasil], [h[1] for h in hasil]

    def _kedip_beralasan(self, tid, H):
        """Kedip di tengah tolehan cepat, saat ganti ekspresi (menutupi pergantian stiker), sebelum bicara, saat tersentak."""
        n = len(H)
        out = []
        f = 1
        while f < n - 1:
            if abs(H[f + 1] - H[f - 1]) / 2 > 1.3:
                a_ = f
                while f < n - 1 and abs(H[f + 1] - H[f - 1]) / 2 > 0.6:
                    f += 1
                if abs(H[f] - H[a_]) > 28:
                    puncak = max(range(a_, f + 1), key=lambda i: abs(H[min(n - 1, i + 1)] - H[max(0, i - 1)]))
                    out.append((puncak - 1, True))
            f += 1
        lama = None
        for ff, nm in sorted(self.ekspresi.get(tid, [])):
            if lama is not None and nm != lama and nm != "kaget" and ff > 1:
                out.append((ff - 1, True))
            lama = nm
        r = random.Random(self.T[tid].seed + 31)
        for dl in self.data.get("dialog", []):
            if dl.get("tokoh") == tid and r.random() < 0.5:
                out.append((round(float(dl.get("mulai", 0)) * self.fps) - 3, False))
        out += [(x, True) for x in self.kedip_tambahan.get(tid, [])]
        return sorted((max(0, a_), b_) for a_, b_ in out)

    # ── bake: gabung semua lapisan, gerak sekunder (pegas), IK kaki, tatapan; tulis keyframe ──
    def bake(self):
        self._n = {}
        tenang = self.data.get("_tenang", [])
        n = self.total + 1
        frames = list(range(n))
        for tid, tk in self.T.items():
            r15 = tk.rig != "r6"
            s = tk.skala
            beku = self.bekukan.get(tid, [])
            fs_l = []
            for f in frames:
                fs = f
                for b0, b1 in beku:
                    if b0 <= f <= b1:
                        fs = b0
                fs_l.append(fs)
            beku_set = {f for f in frames if f > 0 and fs_l[f] == fs_l[f - 1]}
            sendi = [x for x in tk.sendi if (tid, x) in self.trek]
            val = {x: [] for x in sendi}
            av = []
            for f in frames:
                fs = fs_l[f]
                tn = any(t_ == tid and a <= f <= b for t_, a, b in tenang)
                idle = self._idle(tid, fs, tn)
                for x in sendi:
                    v = self.trek[(tid, x)].nilai(fs)
                    if x in idle:
                        v = [p + q for p, q in zip(v, idle[x])]
                    val[x].append(v)
                av.append(self.akar[tid].nilai(fs)[:5])
            for (t_, x), daftar in self.lapis.items():
                if t_ != tid or x not in val:
                    continue
                for f0, dur, d, bentuk in daftar:
                    for f in range(max(0, f0), min(n, f0 + dur + 1)):
                        w = self._bentuk(bentuk, (f - f0) / dur)
                        val[x][f] = [p + q * w for p, q in zip(val[x][f], d)]
            # kaki dikunci IK kecuali saat duduk/jatuh
            w_ik = self._bobot_ik(tid, n)
            wk = self._bobot_kuda(tid, n)
            rencana, gait, mendarat = self._rencana_kaki(tid, av, w_ik, wk)
            fase_kuda = (self.T[tid].seed % 97) / 97.0
            tumpu_jadwal = self._tumpuan(tid, n)
            # laju & percepatan akar (arah hadap) untuk condong badan / seret kepala
            laju = [0.0] * n
            for f in frames:
                a_, b_ = max(0, f - 2), min(n - 1, f + 2)
                yr = math.radians(av[f][3])
                dx, dy = av[b_][0] - av[a_][0], av[b_][1] - av[a_][1]
                laju[f] = (dx * math.sin(yr) - dy * math.cos(yr)) / max(1, b_ - a_) * self.fps
            percep = [(laju[min(n - 1, f + 2)] - laju[max(0, f - 2)]) / (min(n - 1, f + 2) - max(0, f - 2) or 1) * self.fps for f in frames]
            for f in frames:
                w = w_ik[f]
                if w <= 0.0:
                    continue
                gi = gait[f]
                gamp = gi[1] if gi else 0.0
                # contrapposto saat berdiri diam
                tp = tumpu_jadwal[f] * w * (1.0 - min(1.0, gamp * 2)) * (1.0 - wk[f])
                wkf = wk[f] * w
                if wkf > 0.0 and any(p_[2] for p_ in self.kuda.get(tid, [])):  # pantulan ringan petinju (ikut membeku saat hit-stop)
                    ph = 2 * math.pi * (1.85 * fs_l[f] / self.fps + fase_kuda)
                    val["pinggul"][f][5] += -0.014 * (0.5 + 0.5 * math.sin(ph)) * wkf
                    val["pinggul"][f][1] += 1.4 * math.sin(ph * 0.5) * wkf
                    val["dada"][f][0] += 0.9 * math.sin(ph - 0.8) * wkf
                    val["kepala"][f][0] += -0.6 * math.sin(ph - 1.2) * wkf
                if "pinggul" in val:
                    val["pinggul"][f] = [a + b for a, b in zip(val["pinggul"][f], [0, 2.2 * tp, 0, -0.022 * tp, 0, 0])]
                if "dada" in val:
                    val["dada"][f] = [a + b for a, b in zip(val["dada"][f], [0, -3.0 * tp, 0, 0, 0, 0])]
                if "kepala" in val:
                    val["kepala"][f] = [a + b for a, b in zip(val["kepala"][f], [0, 0.8 * tp, 0, 0, 0, 0])]
                # condong ke arah percepatan (mulai lari: condong maju; berhenti: badan tertahan ke belakang, kepala menyusul)
                ac = max(-6.0, min(6.0, 1.4 * percep[f])) * w
                if "dada" in val:
                    val["dada"][f][0] += ac
                if "kepala" in val:
                    val["kepala"][f][0] += max(-3.0, min(3.0, -0.5 * percep[f])) * w
                if not gi:
                    continue
                phi, amp, Lk, lari, st = gi
                G = GAYA_JALAN[lari]
                c = math.cos(2 * math.pi * (phi - 0.4))
                cm = math.cos(2 * math.pi * (phi - 0.4 - st / 2))
                sL = 1.0 if Lk == "ka" else -1.0
                prz = G["pinggul"] * amp * c * sL
                pry = (3.0 if r15 else -4.0) * amp * cm * sL
                plx = 0.0 if lari else -0.015 * amp * cm * sL
                val["pinggul"][f] = [a + b * w for a, b in zip(val["pinggul"][f], [0, pry, prz, plx, 0, 0])]
                drz = -1.6 * prz
                # kepala & dada 'terseret' naik-turunnya badan (badan naik -> kepala menunduk sedikit, turun -> mendongak)
                bob_v = math.sin(4 * math.pi * (phi - 0.4))
                val["dada"][f] = [a + b * w for a, b in zip(val["dada"][f], [G["condong"] * amp + (1.5 if lari else 1.0) * amp * bob_v, 0, drz, 0, 0, 0])]
                val["kepala"][f] = [a + b * w for a, b in zip(val["kepala"][f], [-0.4 * G["condong"] * amp + (3.5 if lari else 2.0) * amp * bob_v, 0,
                                                                                -0.9 * (prz + drz), 0, 0, 0])]
                T_ = "ki" if Lk == "ka" else "ka"
                for sisi_, tanda in ((Lk, -1.0), (T_, 1.0)):
                    la = f"lengan_atas_{sisi_}"
                    if la in val:
                        dv = semantik(la, {"maju": tanda * G["lengan"] * amp * c, "buka": (4.0 if lari else 2.0) * amp})
                        val[la][f] = [a + b * w for a, b in zip(val[la][f], dv)]
                    lb = f"lengan_bawah_{sisi_}"
                    if lb in val:
                        maju_ = max(0.0, tanda * c)
                        tek = (75.0 + 10.0 * c * tanda) if lari else (10.0 + 14.0 * maju_)
                        val[lb][f] = [a + b * w for a, b in zip(val[lb][f], semantik(lb, {"tekuk": tek * amp}))]
            # gerak sekunder: overlap & follow-through lewat pegas (rotasi badan atas saja)
            lonjak_awal = self._hitung_lonjakan(val, sendi)
            for x in sendi:
                prm = pegas_sendi(x)
                if prm is None:
                    continue
                fq, z_, r_, bobot = prm
                seri = [v[:3] for v in val[x]]
                hasil = saring_pegas(seri, fq, z_, r_, self.fps, beku_set)
                jendela = self.presisi.get((tid, x), [])
                for f in frames:
                    fq = fs_l[f]  # saat hit-stop bobot ikut membeku (tidak melompat ke pose pegas yang tertinggal)
                    w = bobot * min([j_[2] for j_ in jendela if j_[0] <= fq <= j_[1]], default=1.0)
                    if x.startswith("lengan") and gait[f] and gait[f][3]:  # lari: ayunan lengan cepat, jangan sampai beresonansi
                        w *= 1.0 - 0.5 * gait[f][1]
                    val[x][f] = [p + (q - p) * w for p, q in zip(seri[f], hasil[f])] + val[x][f][3:]
            lonjak_akhir = self._hitung_lonjakan(val, sendi)
            # tinggi pinggul: turun secukupnya supaya telapak yang menapak terjangkau (lutut sedikit menekuk)
            K = KAKI["r15" if r15 else "r6"]
            jangkau = ((K["L1"] + K["L2"]) * 0.995 if r15 else Vector((K["x"], K["maju"], K["L"])).length) * s
            margin = 0.012 * s if r15 else 0.0
            pg = tk.sendi["pinggul"]
            pg_rest = Vector(pg.location)
            hip_lokal = {j: Vector(((K["x"] if r15 else K["px"]) * (-1 if j == "ka" else 1), 0, 0)) for j in ("ka", "ki")}

            def matriks(f, dz=0.0):
                v = av[f]
                M_root = Matrix.Translation(Vector(v[:3])) @ Matrix.Rotation(math.radians(v[3]), 4, "Z") @ Matrix.Scale(s, 4)
                pv = val["pinggul"][f]
                R_pg = Euler([math.radians(x) for x in pv[:3]], "XYZ").to_matrix()
                M_pg = Matrix.Translation(pg_rest + Vector(pv[3:6]) + Vector((0, 0, dz / s))) @ R_pg.to_4x4()
                return M_root, M_pg, R_pg

            dz_mentah = []
            angkat_r6 = {"ka": [0.0] * n, "ki": [0.0] * n}
            for f in frames:
                M_root, M_pg, _ = matriks(f)
                batas = None
                for j in ("ka", "ki"):
                    if not rencana[j]["tumpu"][f] or rencana[j]["p"][f] is None:
                        continue
                    H = (M_root @ M_pg @ Matrix.Translation(hip_lokal[j])).translation
                    A = rencana[j]["p"][f]
                    if not r15:  # kaki kaku R6 miring: sudut sol menyentuh lantai, bukan tengahnya
                        yr = math.radians(av[f][3])
                        maju_ = abs((A.x - H.x) * math.sin(yr) - (A.y - H.y) * math.cos(yr))
                        angkat_r6[j][f] = 0.185 * s * min(1.0, maju_ / jangkau)
                        A = A + Vector((0, 0, angkat_r6[j][f]))
                    dh = math.hypot(A.x - H.x, A.y - H.y)
                    hz = A.z + math.sqrt(max(0.0, jangkau * jangkau - dh * dh))
                    dzj = min(0.0, hz - H.z - margin)
                    batas = dzj if batas is None else min(batas, dzj)
                dz_mentah.append(batas)
            terisi = [x for x in dz_mentah if x is not None]
            isi = terisi[0] if terisi else 0.0
            for f in frames:  # fase melayang (lari): pakai nilai tetangga
                if dz_mentah[f] is None:
                    dz_mentah[f] = isi
                isi = dz_mentah[f]
            erosi = [min(dz_mentah[max(0, f - 2):f + 3]) for f in frames]
            bobot5 = (1, 4, 6, 4, 1)
            dz = []
            for f in frames:
                acc = wsum = 0.0
                for k_, wk in zip(range(f - 2, f + 3), bobot5):
                    if 0 <= k_ < n:
                        acc += erosi[k_] * wk
                        wsum += wk
                dz.append(acc / wsum * w_ik[f])
            for f in frames:
                val["pinggul"][f][5] += dz[f] / s
            # IK kaki per frame (dicampur dengan pose bebas saat duduk/jatuh)
            kaki_sendi = [x for x in sendi if x.startswith(("kaki_atas", "kaki_bawah", "telapak"))]
            fk_simpan = {x: [list(v) for v in val[x]] for x in kaki_sendi}

            def ik_semua():
                mm, mn = 0.0, 0
                for f in frames:
                    w = w_ik[f]
                    if w <= 0.0:
                        continue
                    M_root, M_pg, R_pg = matriks(f)
                    R_hb = Matrix.Rotation(math.radians(av[f][3]), 3, "Z") @ R_pg
                    yaw_pg = av[f][3] + val["pinggul"][f][2]
                    for j in ("ka", "ki"):
                        A = rencana[j]["p"][f]
                        if A is None:
                            continue
                        if not r15:
                            A = A + Vector((0, 0, angkat_r6[j][f]))
                        M_hb = M_root @ M_pg @ Matrix.Translation(hip_lokal[j])
                        hasil, mel = self._ik_kaki(tk, j, M_hb, R_hb, A, rencana[j]["yaw"][f], rencana[j]["pitch"][f], yaw_pg)
                        if rencana[j]["tumpu"][f] and w >= 1.0:
                            mm = max(mm, mel * s)
                            mn += mel * s > 0.02
                        for x, v in hasil.items():
                            if x in val:
                                val[x][f] = [p + (q - p) * w for p, q in zip(fk_simpan[x][f], v)]
                return mm, mn

            meleset_maks, meleset_n = ik_semua()
            if not r15:
                # kaki kaku R6: angkat pinggul secukupnya kalau sudut sepatu yang menapak masih tembus lantai, lalu IK ulang
                tembus = [0.0] * n
                for f in frames:
                    if w_ik[f] <= 0.0:
                        continue
                    M_root, M_pg, _ = matriks(f)
                    for j in ("ka", "ki"):
                        if not rencana[j]["tumpu"][f]:
                            continue
                        sx_ = -1.0 if j == "ka" else 1.0
                        Rl = Euler([math.radians(q) for q in val[f"kaki_atas_{j}"][f][:3]], "YXZ").to_matrix().to_4x4()
                        M_l = M_root @ M_pg @ Matrix.Translation(hip_lokal[j]) @ Rl
                        for cx in (-0.18, 0.18):
                            for cy in (-0.185, 0.185):
                                z_ = (M_l @ Vector((-0.175 * sx_ + cx, -0.005 + cy, -0.70))).z
                                tembus[f] = max(tembus[f], -z_ * w_ik[f])
                tembus = [min(t_, 0.06 * s) for t_ in tembus]  # jangan sampai kaki lain melayang
                dilasi = [max(tembus[max(0, f - 2):f + 3]) for f in frames]
                for f in frames:
                    acc = wsum = 0.0
                    for k_, wk in zip(range(f - 2, f + 3), bobot5):
                        if 0 <= k_ < n:
                            acc += dilasi[k_] * wk
                            wsum += wk
                    val["pinggul"][f][5] += acc / wsum / s
                meleset_maks, meleset_n = ik_semua()
            # tatapan & kedip
            H = [av[f][3] + val["pinggul"][f][2] + val["dada"][f][2] + val["kepala"][f][2] for f in frames]
            V = [val["dada"][f][0] + val["kepala"][f][0] for f in frames]
            self.mata[tid] = self._tatapan(tid, H, V)
            self.kedip_otomatis[tid] = self._kedip_beralasan(tid, H)
            for f, kuat, lari in mendarat:
                self.isyarat.append({"t": round(f / self.fps, 3), "jenis": "langkah_lari" if lari else "langkah", "tokoh": tid,
                                     "kuat": round(kuat, 2)})
            self.laporan[tid] = {"rig": tk.rig, "langkah_menapak": len(mendarat),
                                 "telapak_meleset_maks_cm": round(meleset_maks * 100, 1), "frame_telapak_meleset": meleset_n,
                                 "lonjakan_sendi_sebelum_pegas": lonjak_awal, "lonjakan_sendi_sesudah_pegas": lonjak_akhir}
            # tulis keyframe
            for x in sendi:
                ob = tk.sendi[x]
                kanal = list(zip(*val[x]))
                for i in range(3):
                    kunci_seri(ob, "rotation_euler", i, frames, [math.radians(q) for q in kanal[i]])
                rest = Vector(ob.location)
                for i in range(3):
                    if any(abs(q) > 1e-6 for q in kanal[3 + i]):
                        kunci_seri(ob, "location", i, frames, [rest[i] + q for q in kanal[3 + i]])
            for j in ("ka", "ki"):  # instrumentasi saja (sama dengan mesin baru), tidak mengubah gerak
                tk.akar[f"tumpu_{j}"] = 0.0
                kunci_seri(tk.akar, f'["tumpu_{j}"]', -1, frames,
                           [1.0 if (rencana[j]["tumpu"][f] and w_ik[f] >= 1.0) else 0.0 for f in frames], "CONSTANT")
            akar_v = list(zip(*av))
            for i in range(3):
                kunci_seri(tk.akar, "location", i, frames, list(akar_v[i]))
            kunci_seri(tk.akar, "rotation_euler", 2, frames, [math.radians(q) for q in akar_v[3]])
            if any(abs(q) > 1e-6 for q in akar_v[4]):
                # pitch rebah di sumbu sisi tokoh. Euler XYZ = Rz·Ry·Rx: rotasi X dikerjakan di kerangka tokoh sebelum yaw,
                # jadi pitch langsung masuk ke X (tokoh rebah ke depan/belakang dirinya, ke arah mana pun ia menghadap)
                kunci_seri(tk.akar, "rotation_euler", 0, frames, [math.radians(p) for p in akar_v[4]])
            lirik, lz = self.mata[tid]
            kunci_seri(tk.mata_pivot, "rotation_euler", 2, frames, [math.radians(q) for q in lirik])
            kunci_seri(tk.mata_pivot, "location", 2, frames, [0.23 + q for q in lz])

    @staticmethod
    def _hitung_lonjakan(val, sendi, ambang=6.0):
        """Jumlah frame dengan lonjakan percepatan sudut > ambang (derajat/frame^2) di badan atas: ukuran 'patah-patah'."""
        tot = 0
        for x in sendi:
            if pegas_sendi(x) is None:
                continue
            seri = val[x]
            for f in range(1, len(seri) - 1):
                if max(abs(seri[f + 1][i] - 2 * seri[f][i] + seri[f - 1][i]) for i in range(3)) > ambang:
                    tot += 1
        return tot


# ════════════════════════════ wajah: ekspresi, kedip, mulut ════════════════════════════
def kunci_wajah(anim, data, fps):
    """Ekspresi, kedip (acak + beralasan, dengan frame setengah-tutup), dan mulut bicara.
    Mulut mendahului suara 'mulut_maju' frame (bawaan 2) dan tiap bentuk mulut ditahan minimal 2 frame."""
    total = anim.total
    maju = int(data.get("mulut_maju", 2))
    for tid, tk in anim.T.items():
        r = random.Random(tk.seed)
        kedip = []
        t = r.uniform(0.5, 2.0)
        while t * fps < total:
            kedip.append((round(t * fps), r.random() < 0.3))
            t += r.uniform(2.3, 5.2)
        kedip += list(anim.kedip_otomatis.get(tid, [])) or [(x, True) for x in anim.kedip_tambahan.get(tid, [])]
        kedip.sort()
        rapi = []
        for b, cepat in kedip:
            if rapi and b - rapi[-1][0] < 7:
                continue
            rapi.append((b, cepat))
        tutup = {}
        for b, cepat in rapi:
            # tutup cepat, buka lebih lambat (kedip alami tidak simetris)
            urut = ("setengah", "kedip", "setengah") if cepat else ("setengah", "kedip", "kedip", "setengah", "setengah")
            for i, nm in enumerate(urut):
                if 0 <= b + i <= total and tutup.get(b + i) != "kedip":
                    tutup[b + i] = nm
        eks = sorted(anim.ekspresi.get(tid, [(0, "datar")]))

        def eks_di(f):
            e = "datar"
            for ff, nm in eks:
                if ff <= f:
                    e = nm
            return EKSPRESI.get(e, EKSPRESI["datar"])

        # mulut bicara: dari timeline (dihitung susun_waktu.py) atau tebakan suku kata
        bicara = {}
        for dl in data.get("dialog", []):
            if dl.get("tokoh") != tid:
                continue
            if dl.get("mulut"):
                for t_, st in dl["mulut"]:
                    bicara[max(0, round(float(t_) * fps) - maju)] = int(st)
            else:
                f0, f1 = round(dl["mulai"] * fps) - maju, round(dl["akhir"] * fps) - maju
                rr = random.Random(dl.get("id", f0))
                f = max(0, f0)
                while f < f1:
                    bicara[f] = rr.choice([1, 2, 1, 2, 2])
                    f += rr.randint(2, 4)
                    bicara[f] = 0 if rr.random() < 0.35 else 1
                    f += rr.randint(2, 3)
                bicara[max(0, f1)] = 0
        mulut_st, st = [], 0
        for f in range(total + 1):
            if f in bicara:
                st = bicara[f]
            mulut_st.append(st)
        for f in range(1, total):  # tahan minimal 2 frame: buang kedutan 1 frame
            if mulut_st[f] != mulut_st[f - 1] and mulut_st[f] != mulut_st[f + 1]:
                mulut_st[f] = mulut_st[f - 1]
        mata_v = {nm: [] for nm in MATA}
        mulut_v = {nm: [] for nm in MULUT}
        for f in range(total + 1):
            e = eks_di(f)
            m_nm = tutup.get(f, e[0])
            st = mulut_st[f]
            mu = e[1] if st == 0 else (e[2] if st == 1 else e[3])
            for nm in MATA:
                mata_v[nm].append((f, nm != m_nm))
            for nm in MULUT:
                mulut_v[nm].append((f, nm != mu))
        for nm, ob in tk.stiker_mata.items():
            kunci_bool(ob, "hide_render", mata_v[nm])
            kunci_bool(ob, "hide_viewport", mata_v[nm])
        for nm, ob in tk.stiker_mulut.items():
            kunci_bool(ob, "hide_render", mulut_v[nm])
            kunci_bool(ob, "hide_viewport", mulut_v[nm])


# ════════════════════════════ kamera ════════════════════════════
LENSA = {"establishing": 22, "jauh": 28, "sedang": 45, "dekat": 80, "ekstrem_dekat": 105, "sisip": 100, "ots": 60, "berdua": 40, "pov": 30}
LIPUTAN = {  # tinggi bingkai di subjek (m): (16:9, 9:16)
    "jauh": (2.6, 3.8), "sedang": (1.15, 1.95), "dekat": (0.62, 1.2), "ekstrem_dekat": (0.32, 0.62), "sisip": (0.30, 0.55),
    "ots": (0.85, 1.5), "berdua": (1.25, 2.2), "pov": (1.3, 2.0),
}
FSTOP = {"establishing": 5.6, "jauh": 4.0, "sedang": 2.8, "dekat": 2.0, "ekstrem_dekat": 1.8, "sisip": 2.0, "ots": 2.0, "berdua": 2.8, "pov": 2.8}
GOYANG = {"establishing": 0.08, "jauh": 0.12, "sedang": 0.16, "dekat": 0.2, "ekstrem_dekat": 0.15, "sisip": 0.12, "ots": 0.18, "berdua": 0.15, "pov": 0.35}
SISI = {"depan": 0, "depan_kiri": 35, "depan_kanan": -35, "kiri": 80, "kanan": -80, "belakang_kiri": 145, "belakang_kanan": -145, "belakang": 180}
SUDUT = {"sejajar": 0, "rendah": -14, "tinggi": 22, "atas": 78, "sangat_rendah": -28}


class Sutradara:
    def __init__(self, anim, data, set_info, potret, fps):
        self.A, self.data, self.set, self.potret, self.fps = anim, data, set_info, potret, fps
        self.kamera = []

    def _batas(self, p, aim):
        b = self.set["batas"]
        p = Vector(p)
        aim = Vector(aim)
        for _ in range(40):
            if b[0] <= p.x <= b[1] and b[2] <= p.y <= b[3] and b[4] <= p.z <= b[5]:
                return p, True
            p = aim + (p - aim) * 0.92
        return p, False

    def _titik(self, ref, f, bagian="mata"):
        if isinstance(ref, (list, tuple)):
            return Vector(ref if len(ref) == 3 else (ref[0], ref[1], 1.0))
        if isinstance(ref, str) and "." in ref:
            tid, bag = ref.split(".", 1)
            if tid in self.A.T:
                return self._titik(tid, f, bag)
        if ref in self.A.T:
            v = self.A.akar[ref].nilai(f)
            return self.A.T[ref].titik((v[0], v[1], v[2]), v[3], bagian)
        if ref in self.set["tempat"]:
            p = self.set["tempat"][ref]
            return Vector((p[0], p[1], p[2] if len(p) > 2 and p[2] else 0.9))
        obb = bpy.data.objects.get(ref)
        if obb is not None:
            return obb.matrix_world.translation.copy()
        return Vector((0, 0, 1.0))

    def _fov_v(self, lensa):
        panjang = 2 * math.atan(18.0 / lensa)
        if self.potret:
            return panjang
        return 2 * math.atan(math.tan(panjang / 2) * 9 / 16)

    def _fov_h(self, lensa):
        panjang = 2 * math.atan(18.0 / lensa)
        if not self.potret:
            return panjang
        return 2 * math.atan(math.tan(panjang / 2) * 9 / 16)

    def bingkai(self, k, f):
        """Hitung (posisi, target, lensa, fokus_ref) kamera untuk satu frame dari spesifikasi shot."""
        jenis = k.get("jenis", "sedang")
        if "posisi" in k and "target" in k:
            tgt = self._titik(k["target"], f)
            return Vector(k["posisi"]), tgt, float(k.get("lensa", 35)), k.get("fokus", k["target"])
        if jenis == "establishing":
            e = self.set["establishing"]
            return Vector(e["posisi"]), Vector(e["target"]), float(k.get("lensa", e["lensa"])), e["target"]
        subj = k.get("subjek")
        if isinstance(subj, list):  # subjek boleh titik [x, y, z] (mis. kamera diam di tengah jalur jalan)
            subj = tuple(subj)
        lensa = float(k.get("lensa", LENSA.get(jenis, 45)))
        cov = LIPUTAN.get(jenis, (1.15, 1.55))[1 if self.potret else 0] * float(k.get("jarak", 1.0))
        if subj in self.A.T:
            v = self.A.akar[subj].nilai(f)
            yaw = v[3]
            mata = self._titik(subj, f, "mata")
        else:
            yaw = float(k.get("arah", 0))
            mata = self._titik(subj or "tengah", f)
        if jenis == "jauh":
            aim = mata - Vector((0, 0, 0.75 * self.A.T[subj].skala if subj in self.A.T else 0.6))
        elif jenis in ("sisip",):
            aim = self._titik(k.get("benda", subj), f)
        else:
            aim = mata - Vector((0, 0, cov / 6))
        fokus = subj
        if jenis == "ots" and k.get("lawan") in self.A.T:
            lawan = k["lawan"]
            ml = self._titik(lawan, f, "mata")
            aim_b = mata - Vector((0, 0, cov / 6))
            arah = (aim_b - ml); arah.z = 0; arah.normalize()
            samping = Vector((-arah.y, arah.x, 0)) * (0.42 if k.get("bahu", "kanan") == "kanan" else -0.42)
            pos = ml + arah * -0.75 + samping + Vector((0, 0, 0.05))
            pos = Vector((pos.x, pos.y, pos.z))
            d = (aim_b - pos).length
            if "lensa" not in k:
                lensa = max(35.0, min(120.0, (36.0 if self.potret else 20.25) * d / cov))
            return pos, aim_b, lensa, subj
        if jenis == "berdua" and k.get("lawan") in self.A.T:
            m2 = self._titik(k["lawan"], f, "mata")
            aim = (mata + m2) / 2 - Vector((0, 0, cov / 6))
            lebar = (Vector((mata.x, mata.y, 0)) - Vector((m2.x, m2.y, 0))).length + 1.0
            cov = max(cov, lebar / math.tan(self._fov_h(lensa) / 2) * math.tan(self._fov_v(lensa) / 2))
            dir_tengah = (m2 - mata); dir_tengah.z = 0
            tegak = Vector((-dir_tengah.y, dir_tengah.x, 0)).normalized()
            if "kanan" in str(k.get("sisi", "")):
                tegak = -tegak
            yaw = math.degrees(math.atan2(tegak.x, -tegak.y))
            muka = Vector((math.sin(math.radians(v[3])), -math.cos(math.radians(v[3])), 0)) if subj in self.A.T else Vector((0, -1, 0))
            condong = float(k.get("condong", 28))  # putar ke arah depan subjek
            yaw += condong if (Matrix.Rotation(math.radians(condong), 3, "Z") @ tegak).dot(muka) > tegak.dot(muka) else -condong
            k = dict(k, sisi=0)
        d = (cov / 2) / math.tan(self._fov_v(lensa) / 2)
        sisi = SISI.get(k.get("sisi", "depan_kiri"), 0) if isinstance(k.get("sisi", "depan_kiri"), str) else float(k["sisi"])
        sud = SUDUT.get(k.get("sudut", "sejajar"), 0) if isinstance(k.get("sudut", "sejajar"), str) else float(k["sudut"])
        a = math.radians(yaw + sisi)
        el = math.radians(sud)
        arah = Vector((math.sin(a) * math.cos(el), -math.cos(a) * math.cos(el), math.sin(el)))
        pos = aim + arah * d
        if jenis == "berdua" and k.get("lawan") in self.A.T:
            # mundurkan kamera sampai kedua kepala masuk bingkai (dengan margin), terutama setelah kamera dicondongkan
            kep = [self._titik(subj, f, "kepala"), self._titik(k["lawan"], f, "kepala")]
            setengah = self._fov_h(lensa) / 2 * 0.8
            for _ in range(40):
                maju = (aim - pos); maju.z = 0; maju.normalize()
                muat = True
                for h_ in kep:
                    v_ = h_ - pos; v_.z = 0
                    if v_.length < 0.3 or maju.angle(v_.normalized()) > setengah:
                        muat = False
                if muat:
                    break
                d *= 1.08
                pos = aim + arah * d
        if jenis == "pov":
            pos = mata + Vector((math.sin(math.radians(yaw)), -math.cos(math.radians(yaw)), 0)) * 0.1
            aim = self._titik(k.get("lihat", k.get("lawan", "tengah")), f)
        if not self.potret and jenis not in ("establishing", "sisip", "pov", "berdua"):  # ruang pandang: subjek di sepertiga
            kanan = (-arah).cross(Vector((0, 0, 1))).normalized()
            pandang = Vector((math.sin(math.radians(yaw)), -math.cos(math.radians(yaw)), 0))
            lebar = 2 * d * math.tan(self._fov_h(lensa) / 2)
            geser = (lebar / 6) * (1 if pandang.dot(kanan) > 0 else -1)
            aim = aim + kanan * geser * 0.8
            pos = pos + kanan * geser * 0.8
        pos2, ok = self._batas(pos, aim)
        if not ok or (pos2 - pos).length > 0.01:
            jarak_baru = (pos2 - aim).length
            lensa = max(14.0, lensa * jarak_baru / max(0.01, (pos - aim).length))
            pos = pos2
        return pos, aim, lensa, fokus

    def _milik(self, ob, kecuali):
        while ob is not None:
            if any(isinstance(k, str) and ob.name.startswith(k + ".") for k in kecuali):
                return True
            ob = ob.parent
        return False

    def _cek(self, aim, pos, kecuali):
        """Apakah garis subjek->kamera bebas halangan? Kembalikan (bebas, posisi_aman, jarak_aman)."""
        sc = bpy.context.scene
        dg = bpy.context.evaluated_depsgraph_get()
        arah = pos - aim
        jarak = arah.length
        if jarak < 1e-3:
            return True, pos, jarak
        arah.normalize()
        o = aim + arah * 0.05
        sisa = jarak - 0.05
        for _ in range(30):
            if sisa <= 0.01:
                break
            hit, loc, nor, idx, ob, mt = sc.ray_cast(dg, o, arah, distance=sisa)
            if not hit:
                break
            if ob is None or self._milik(ob, kecuali) or ob.name.startswith(("debu", "sinar", "hujan", "kilat", "percik", "cipratan", "keringat")):
                maju = (loc - o).length + 0.01
                o = loc + arah * 0.01
                sisa -= maju
                continue
            d_aman = max(0.25, (loc - aim).length - 0.12)
            return False, aim + arah * d_aman, d_aman
        return True, pos, jarak

    def bingkai_aman(self, k, f):
        P, T, L, fk = self.bingkai(k, f)
        jenis = k.get("jenis", "sedang")
        if ("posisi" in k and "target" in k) or jenis in ("pov", "establishing") or k.get("bebas_halangan") is False:
            return P, T, L, fk
        kecuali = [x for x in (k.get("subjek"), k.get("lawan") if jenis in ("ots", "berdua") else None) if x]
        bebas, P2, d2 = self._cek(T, P, kecuali)
        if bebas:
            return P, T, L, fk
        d0 = (P - T).length
        terbaik = (d2, P2, T, max(12.0, L * d2 / max(1e-3, d0)), 0)
        kunci = "condong" if jenis == "berdua" else "sisi"
        dasar = k.get(kunci, 28 if kunci == "condong" else "depan_kiri")
        dasar = SISI.get(dasar, 0) if isinstance(dasar, str) else float(dasar)
        for ds in (20, -20, 40, -40, 65, -65, 90, -90):
            k2 = dict(k); k2[kunci] = dasar + ds
            P_, T_, L_, _ = self.bingkai(k2, f)
            b_, P2_, d2_ = self._cek(T_, P_, kecuali)
            if b_:
                log(f"kamera {jenis} '{k.get('subjek')}' terhalang; {kunci} digeser {ds:+d} derajat")
                return P_, T_, L_, fk
            d0_ = (P_ - T_).length
            if d2_ / max(1e-3, d0_) > terbaik[0] / max(1e-3, d0):
                terbaik = (d2_, P2_, T_, max(12.0, L_ * d2_ / max(1e-3, d0_)), ds)
        log(f"kamera {jenis} '{k.get('subjek')}' terhalang di semua sudut; kamera dimajukan ke {terbaik[0]:.2f} m dari subjek")
        return terbaik[1], terbaik[2], terbaik[3], fk

    def bangun(self, shots, total):
        sc = bpy.context.scene
        getar = self.A.getar + [(round(e["t"] * self.fps), float(e.get("kuat", 1.0))) for e in self.data.get("efek", []) if e.get("jenis") == "getar"]
        for si, sh in enumerate(shots):
            f0 = round(sh["mulai"] * self.fps)
            f1 = max(f0 + 1, round(sh["akhir"] * self.fps))
            k = dict(sh.get("kamera", {}))
            jenis = k.get("jenis", "sedang")
            cd = bpy.data.cameras.new(f"kam_{sh['id']}")
            cd.sensor_fit = "VERTICAL" if self.potret else "HORIZONTAL"
            cd.sensor_width = 36.0; cd.sensor_height = 36.0
            cd.clip_start = 0.03; cd.clip_end = float(self.set.get("jarak_pandang", 250))
            cd.dof.use_dof = True
            cd.dof.aperture_fstop = float(k.get("fstop", FSTOP.get(jenis, 2.8)))
            try:
                cd.dof.aperture_blades = 7
            except Exception:
                pass
            cam = objek(f"kam_{sh['id']}", cd, "Kamera")
            cam.rotation_mode = "XYZ"
            self.kamera.append(cam)
            m = sc.timeline_markers.new(sh["id"], frame=f0)
            m.camera = cam
            if si == 0:
                sc.camera = cam
            gerak = k.get("gerak", "diam")
            kecuali = [x for x in (k.get("subjek"), k.get("lawan") if jenis in ("ots", "berdua") else None) if x]
            jarak_halus = None
            kuat = float(k.get("kekuatan", 1.0))
            goy = GOYANG.get(jenis, 0.15) * float(k.get("goyang", 1.0))
            dn = [Derau(si * 31 + i, 0.45 if i < 3 else 0.6) for i in range(5)]
            frames = list(range(f0, f1 + 1))
            sc.frame_set(f0)
            P0, T0, L0, fokus = self.bingkai_aman(k, f0)
            arah0 = (P0 - T0)
            data = {"lx": [], "ly": [], "lz": [], "rx": [], "ry": [], "rz": [], "lensa": [], "fokus": []}
            zf = k.get("zoom_kejut")
            T_redam = None  # "redam": detik kelambatan bidikan kamera lacak (damped track), mis. 0,25 untuk kamera kejar
            P_redam = None  # "kejar": [dx,dy,dz] kamera menempel di belakang tokoh lacak, menyusul dengan "redam_posisi" dtk
            for f in frames:
                u = (f - f0) / max(1, f1 - f0)
                w = ease("halus", u)
                if gerak == "ikuti":
                    sc.frame_set(f)
                    _, T, L, _ = self.bingkai(k, f)
                    off = P0 - T0
                    bebas, _, d_aman = self._cek(T, T + off, kecuali)
                    tuju = off.length if bebas else d_aman
                    jarak_halus = tuju if jarak_halus is None else jarak_halus + (tuju - jarak_halus) * (0.5 if tuju < jarak_halus else 0.15)
                    P = T + off.normalized() * jarak_halus
                    L = L0 * jarak_halus / max(1e-3, off.length)
                else:
                    P, T, L = P0.copy(), T0.copy(), L0
                if gerak in ("dolly_in", "dolly_out"):
                    s_ = (0.15 * kuat) * (w if gerak == "dolly_in" else (1 - w)) - (0 if gerak == "dolly_in" else 0.15 * kuat)
                    P = T + arah0 * (1 - s_)
                elif gerak in ("orbit_kiri", "orbit_kanan"):
                    sgn = 1 if gerak == "orbit_kiri" else -1
                    ang = math.radians(25 * kuat) * (w - 0.5) * sgn
                    rel = P0 - T0
                    P = T0 + Matrix.Rotation(ang, 3, "Z") @ rel
                elif gerak in ("geser_kiri", "geser_kanan"):
                    kanan = arah0.cross(Vector((0, 0, 1))).normalized()
                    sgn = -1 if gerak == "geser_kiri" else 1
                    P = P0 + kanan * sgn * 0.6 * kuat * (w - 0.5)
                    T = T0 + kanan * sgn * 0.6 * kuat * (w - 0.5)
                elif gerak in ("naik", "turun"):
                    sgn = 1 if gerak == "naik" else -1
                    P = P0 + Vector((0, 0, sgn * 0.7 * kuat * (w - 0.5)))
                elif gerak == "maju_pelan":
                    P = T + arah0 * (1 - 0.1 * kuat * w)
                if "posisi_akhir" in k and "posisi" in k:  # kamera manual bergerak lurus (dolly/crane) ke posisi_akhir
                    P = Vector(k["posisi"]).lerp(Vector(k["posisi_akhir"]), ease(k.get("ease", "halus"), u))
                if k.get("lacak") and ("target" in k or isinstance(k.get("lacak"), str)):  # panning mengikuti sasaran bergerak
                    if gerak != "ikuti":
                        sc.frame_set(f)
                    # "lacak": "RAKA" (atau "RAKA.dada") = bidik tokoh itu tiap frame; "lacak": true = bidik "target"
                    sasaran = k["lacak"] if isinstance(k["lacak"], str) and k["lacak"].split(".")[0] in self.A.T else k["target"]
                    T = self._titik(sasaran, f) + Vector(k.get("geser_target", (0, 0, 0)))
                    if k.get("redam"):
                        a_r = 1.0 - math.exp(-1.0 / (self.fps * max(0.01, float(k["redam"]))))
                        T_redam = T.copy() if T_redam is None else T_redam.lerp(T, a_r)
                        T = T_redam
                    if k.get("kejar") is not None:
                        Pk = self._titik(sasaran, f) + Vector(k["kejar"])
                        a_p = 1.0 - math.exp(-1.0 / (self.fps * max(0.01, float(k.get("redam_posisi", 0.3)))))
                        P_redam = Pk.copy() if P_redam is None else P_redam.lerp(Pk, a_p)
                        P = P_redam
                if "target_akhir" in k and "target" in k:
                    T = self._titik(k["target"], f).lerp(self._titik(k["target_akhir"], f), ease(k.get("ease", "halus"), u))
                if zf is not None:
                    fz = f0 + round(float(zf) * self.fps)
                    L = L * (1 + float(k.get("zoom_kali", 0.45)) * ease("cepat", (f - fz) / 3.0)) if f >= fz else L
                t = f / self.fps
                d = (T - P)
                q = d.to_track_quat("-Z", "Y")
                e = q.to_euler("XYZ")
                # dutch + goyang tangan + getar benturan (dalam derajat)
                roll = float(k.get("dutch", 0)) + goy * 1.2 * dn[2](t)
                pitch = goy * 1.0 * dn[0](t)
                yawd = goy * 1.4 * dn[1](t)
                for (fg, kg) in getar:
                    if f >= fg and f < fg + 12:
                        uu = (f - fg) / self.fps
                        amp = kg * 1.6 * math.exp(-9 * uu)
                        pitch += amp * math.sin(2 * math.pi * 17 * uu)
                        yawd += amp * 0.7 * math.sin(2 * math.pi * 13 * uu + 1)
                        roll += amp * 0.5 * math.sin(2 * math.pi * 11 * uu + 2)
                # whip pan
                tr_out = sh.get("transisi") == "whip" and f > f1 - 5
                tr_in = si > 0 and shots[si - 1].get("transisi") == "whip" and f < f0 + 5
                if tr_out:
                    yawd += 70 * ease("masuk", (f - (f1 - 5)) / 5)
                if tr_in:
                    yawd -= 70 * (1 - ease("keluar", (f - f0) / 5))
                mat = q.to_matrix() @ Matrix.Rotation(math.radians(yawd), 3, "Y") @ Matrix.Rotation(math.radians(pitch), 3, "X") @ Matrix.Rotation(math.radians(roll), 3, "Z")
                e = mat.to_euler("XYZ", e)
                pos = P + Vector((goy * 0.004 * dn[3](t), goy * 0.004 * dn[4](t), goy * 0.003 * dn[3](t * 1.3)))
                for key, val in zip(("lx", "ly", "lz", "rx", "ry", "rz"), (pos.x, pos.y, pos.z, e.x, e.y, e.z)):
                    data[key].append(val)
                data["lensa"].append(L)
                fk = k.get("fokus")
                if isinstance(fk, dict):
                    fa = self._titik(fk.get("dari", fokus), f); fb = self._titik(fk.get("ke", fokus), f)
                    uf = ease("halus", (t - (sh["mulai"] + float(fk.get("t", 0.5)))) / float(fk.get("durasi", 0.4)))
                    jarak = (fa - pos).length * (1 - uf) + (fb - pos).length * uf
                else:
                    jarak = (self._titik(fk or fokus or T, f) - pos).length if (fk or fokus) else (T - pos).length
                data["fokus"].append(max(0.05, jarak))
            for i, key in enumerate(("lx", "ly", "lz")):
                kunci_seri(cam, "location", i, frames, data[key])
            # rotasi: jaga kontinuitas euler supaya interpolasi tidak memutar 360
            for i, key in enumerate(("rx", "ry", "rz")):
                vals = data[key]
                for j in range(1, len(vals)):
                    while vals[j] - vals[j - 1] > math.pi:
                        vals[j] -= 2 * math.pi
                    while vals[j] - vals[j - 1] < -math.pi:
                        vals[j] += 2 * math.pi
                kunci_seri(cam, "rotation_euler", i, frames, vals)
            kunci_seri(cd, "lens", -1, frames, data["lensa"])
            kunci_seri(cd, "dof.focus_distance", -1, frames, data["fokus"])
            # rim light curang per shot (selalu di belakang subjek, berlawanan kamera)
            target_rim = [k.get("subjek")] + ([k.get("lawan")] if jenis == "berdua" else [])
            target_rim = [x for x in target_rim if isinstance(x, str) and x in self.A.T]
            for ri, tid_rim in enumerate(target_rim if k.get("rim", jenis in ("dekat", "sedang", "ots", "ekstrem_dekat", "jauh", "berdua")) else []):
                su = self.data.get("_suasana", {})
                warna, energi = su.get("rim", ("#9DB8FF", 240))
                lebar_ = jenis in ("jauh", "berdua")
                kepala = self._titik(tid_rim, f0, "kepala")
                dv = (kepala - P0); dv.z = 0
                dv = dv.normalized() if dv.length > 1e-3 else Vector((0, 1, 0))
                sampingv = Vector((-dv.y, dv.x, 0)) * (0.55 if k.get("rim_sisi", "kiri") == "kiri" else -0.55)
                lp = kepala + dv * (1.9 if lebar_ else 1.3) + sampingv + Vector((0, 0, 0.6 if lebar_ else 0.35))
                rl = lampu(f"rim_{sh['id']}_{ri}", "SPOT", lp, energi * (2.4 if lebar_ else 1.6) * float(k.get("rim_kuat", 1.0)), warna, 0.08, None,
                           40 if lebar_ else 28, peran="rim", blend=0.6)
                arahkan(rl, kepala - Vector((0, 0, 0.55 if lebar_ else 0.25)))
                pasangan = {0: 0.0}
                if f0 > 0:
                    pasangan[f0 - 1] = 0.0
                pasangan[f0] = rl.data.energy; pasangan[f1] = rl.data.energy; pasangan[f1 + 1] = 0.0
                fr = sorted(pasangan)
                kunci_seri(rl.data, "energy", -1, fr, [pasangan[x] for x in fr], "CONSTANT")


# ════════════════════════════ efek ════════════════════════════
def debu(set_info, fps, total, jumlah=220):
    """Tiga awan debu halus yang berputar pelan; hanya berkilau saat kena sinar (realistis & murah)."""
    c = Vector(set_info.get("fokus_debu", (0, 0, 1.5)))
    ux, uy, uz = set_info.get("ukuran_debu", (6, 6, 2.5))
    m = bahan("umum", "#8C8476", kasar=0.8)
    for k in range(3):
        bm = bmesh.new()
        r = random.Random(77 + k)
        for _ in range(jumlah):
            mt = Matrix.Translation((r.uniform(-ux / 2, ux / 2), r.uniform(-uy / 2, uy / 2), r.uniform(-uz / 2, uz / 2)))
            bmesh.ops.create_icosphere(bm, subdivisions=1, radius=r.uniform(0.0015, 0.0035), matrix=mt)
        ob = _jadi_objek(f"debu{k}", bm, m, c, "Efek", None, halus_semua=True)
        try:
            ob.visible_shadow = False
        except Exception:
            pass
        frames = [0, total]
        arah = (1 if k % 2 else -1) * (0.6 + 0.3 * k)
        kunci_seri(ob, "rotation_euler", 2, frames, [0, math.radians(arah * total / fps * 1.2)])
        kunci_seri(ob, "location", 2, frames, [c.z, c.z + (0.05 if k == 1 else -0.04) * total / fps])


def hujan(set_info, fps, total, jumlah=None):
    m = bahan("emisi", "#9FB6D8", kuat=0.8)
    bm = bmesh.new()
    r = random.Random(5)
    ux, uy, cx, cy = 16.0, 12.0, 0.0, 0.0
    bx = set_info.get("batas")
    if bx and not set_info.get("dalam", True):  # set luar: hujan menutupi sepanjang jalan, bukan hanya tengah
        ux, uy = min(36.0, bx[1] - bx[0]), min(16.0, bx[3] - bx[2])
        cx, cy = (bx[0] + bx[1]) / 2, (bx[2] + bx[3]) / 2
    jumlah = jumlah or int(7.3 * ux * uy)  # kerapatan sama dengan versi lama (±7 garis per m2)
    for _ in range(jumlah):
        x, y, z = cx + r.uniform(-ux / 2, ux / 2), cy + r.uniform(-uy / 2, uy / 2), r.uniform(0, 16)
        p = r.uniform(0.18, 0.32)
        vs = [bm.verts.new((x - 0.004, y, z)), bm.verts.new((x + 0.004, y, z)), bm.verts.new((x + 0.004, y, z + p)), bm.verts.new((x - 0.004, y, z + p))]
        bm.faces.new(vs)
    ob = _jadi_objek("hujan", bm, m, (0, 0, 0), "Efek", None)
    try:
        ob.visible_shadow = False
    except Exception:
        pass
    per = int(fps * 0.55)
    kunci_seri(ob, "location", 2, [0, per], [0.0, -8.0])
    fc = _fcurve(ob, "location", 2)
    mod = fc.modifiers.new("CYCLES")
    return ob


def kilat_moncong(nama_benda, frame, fps):
    mon = bpy.data.objects.get(f"{nama_benda}_moncong") if nama_benda else None
    if mon is None:
        kand = [o for o in bpy.data.objects if o.name.endswith("_moncong")]
        mon = kand[0] if kand else None
    if mon is None:
        return
    m = bahan("emisi", "#FFD27A", kuat=80)
    # bintang: satu pancaran panjang searah laras + dua silang pendek
    for i, sk in enumerate(((0.55, 2.4, 0.55), (2.2, 0.35, 0.18), (0.18, 0.35, 2.2))):
        api = bola(f"kilat_{frame}_{i}", 0.02, (0, -0.045, 0), m, 8, "Efek", mon, skala=sk)
        try:
            api.visible_shadow = False
        except Exception:
            pass
        kunci_bool(api, "hide_render", [(0, True), (frame, False), (frame + 2, True)])
    lp = lampu(f"kilat_l_{frame}", "POINT", (0, 0, 0), 0, "#FFB050", 0.05, peran="efek")
    lp.parent = mon; lp.location = (0, -0.1, 0)
    kunci_seri(lp.data, "energy", -1, [0, frame - 1, frame, frame + 1, frame + 2], [0, 0, 1800, 700, 0], "LINEAR")


def percikan(lokasi, frame, fps, n=16, warna="#FFB347"):
    r = random.Random(frame)
    m = bahan("emisi", warna, kuat=40)
    for i in range(n):
        ob = kotak(f"percik_{frame}_{i}", (0.006, 0.006, 0.05), lokasi, m, 0, kol="Efek")
        v = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(0.3, 1.5))).normalized() * r.uniform(2, 4.5)
        frames = list(range(frame, frame + int(0.5 * fps)))
        pos = []
        for f in frames:
            t = (f - frame) / fps
            pos.append(Vector(lokasi) + v * t + Vector((0, 0, -4.9 * t * t)))
        for k in range(3):
            kunci_seri(ob, "location", k, frames, [p[k] for p in pos])
        ob.rotation_euler = v.to_track_quat("Z", "Y").to_euler()
        kunci_bool(ob, "hide_render", [(0, True), (frame, False), (frames[-1], True)])


def cipratan(lokasi, frame, fps, warna="#0A0A12", ukuran=0.6, nama="cipratan"):
    """Genangan darah/tinta yang melebar + tetesan. Default hitam (tinta) supaya aman untuk TikTok."""
    m = bahan("cairan", warna)
    bm = bmesh.new()
    r = random.Random(frame)
    n = 28
    vs = [bm.verts.new((math.cos(a) * ukuran * r.uniform(0.6, 1.0), math.sin(a) * ukuran * r.uniform(0.6, 1.0), 0))
          for a in [i * 6.2832 / n for i in range(n)]]
    bm.faces.new(vs)
    ob = _jadi_objek(f"{nama}_{frame}", bm, m, (lokasi[0], lokasi[1], lokasi[2] + 0.003), "Efek", None)
    frames = [0, frame, frame + int(0.6 * fps)]
    for k in range(2):
        kunci_seri(ob, "scale", k, frames, [0.001, 0.001, 1.0], "BEZIER")
    for i in range(10):
        tt = bola(f"{nama}_tetes_{frame}_{i}", r.uniform(0.01, 0.025), lokasi, m, 8, "Efek")
        v = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(0.6, 1.4))).normalized() * r.uniform(1.5, 3)
        fr = list(range(frame, frame + int(0.45 * fps)))
        pos = [Vector(lokasi) + v * ((f - frame) / fps) + Vector((0, 0, -4.9 * ((f - frame) / fps) ** 2)) for f in fr]
        for k in range(3):
            kunci_seri(tt, "location", k, fr, [max(lokasi[2], p[k]) if k == 2 else p[k] for p in pos])
        kunci_bool(tt, "hide_render", [(0, True), (frame, False), (fr[-1], True)])


def lampu_polisi(fps, total, pos=(7.0, -1.8, 1.6)):
    merah = lampu("polisi_merah", "POINT", (pos[0] - 0.3, pos[1], pos[2]), 0, "#FF1E2E", 0.15, peran="efek")
    biru = lampu("polisi_biru", "POINT", (pos[0] + 0.3, pos[1], pos[2]), 0, "#2A4BFF", 0.15, peran="efek")
    per = max(2, int(fps * 0.22))
    fr = list(range(0, total + per, per))
    kunci_seri(merah.data, "energy", -1, fr, [900 if (i % 2 == 0) else 0 for i in range(len(fr))], "CONSTANT")
    kunci_seri(biru.data, "energy", -1, fr, [0 if (i % 2 == 0) else 900 for i in range(len(fr))], "CONSTANT")


def kedip_neon(fps, total, seed=3):
    r = random.Random(seed)
    for ob in bpy.data.objects:
        if ob.type == "LIGHT" and ob.get("peran") == "neon":
            fr, val = [0], [ob.data.energy]
            t = r.uniform(1, 3)
            while t * fps < total:
                f = round(t * fps)
                fr += [f, f + 1, f + 2, f + 3]
                val += [ob.data.energy, ob.data.energy * 0.15, ob.data.energy, ob.data.energy]
                t += r.uniform(2.5, 6)
            kunci_seri(ob.data, "energy", -1, fr, val, "CONSTANT")


def keringat(lokasi, arah, frame, fps, n=18):
    """Semburan butir keringat saat pukulan kena: bulir mengilap terlempar searah pukulan lalu jatuh (gravitasi)."""
    r = random.Random(frame * 7 + n)
    m = bahan("kaca_murah", "#E6EEF4", pendar=0.55)
    a = Vector(arah)
    a = a.normalized() if a.length > 1e-4 else Vector((0, 0, 1))
    frames = list(range(frame, frame + int(0.55 * fps)))
    for i in range(n):
        ob = bola(f"keringat_{frame}_{i}", r.uniform(0.007, 0.018), lokasi, m, 8, "Efek")
        try:
            ob.visible_shadow = False
        except Exception:
            pass
        acak = Vector((r.uniform(-1, 1), r.uniform(-1, 1), r.uniform(-0.4, 1.0))) * 0.75
        v = (a + acak).normalized() * r.uniform(1.6, 3.8)
        mulai = Vector(lokasi) + Vector((r.uniform(-0.06, 0.06), r.uniform(-0.06, 0.06), r.uniform(-0.05, 0.05)))
        pos = []
        for f in frames:
            t = (f - frame) / fps
            pos.append(mulai + v * t + Vector((0, 0, -4.9 * t * t)))
        for k in range(3):
            kunci_seri(ob, "location", k, frames, [p[k] for p in pos])
        kunci_bool(ob, "hide_render", [(0, True), (frame, False), (frames[-1], True)])


def kilat_kamera(set_info, data, fps, total):
    """Kilat kamera fotografer & ponsel penonton: acak sepanjang video + rentetan di waktu yang diminta (efek 'kilat_kamera')."""
    pos = set_info.get("kilat_pos") or []
    if not pos:
        return
    r = random.Random(29)
    acara = []
    t = r.uniform(0.2, 0.8)
    while t * fps < total:
        acara.append(t)
        t += r.uniform(0.35, 1.1)
    for e in data.get("efek", []):
        if e.get("jenis") == "kilat_kamera":
            t0 = float(e.get("t", 0))
            for k in range(int(e.get("jumlah", 10))):
                acara.append(t0 + r.uniform(0, float(e.get("durasi", 1.0))))
    m = bahan("emisi", "#FFF6EA", kuat=120)
    unit = []
    for i in range(min(12, len(pos))):
        p = pos[i * len(pos) // min(12, len(pos))]
        b = bola(f"kilat_kamera{i}", 0.035, p, m, 8, "Efek")
        try:
            b.visible_shadow = False
        except Exception:
            pass
        lp = lampu(f"kilat_kamera_l{i}", "POINT", p, 0, "6500K", 0.05, peran="efek", bayangan=False)
        unit.append((b, lp, set()))
    for t in sorted(acara):
        f = round(t * fps)
        if 1 < f < total:
            unit[r.randrange(len(unit))][2].add(f)
    for b, lp, fr in unit:
        nyala = {}
        for f in sorted(fr):
            for g, v in ((f - 1, 0.0), (f, 260.0), (f + 1, 0.0)):
                if g >= 0 and not (v == 0.0 and g in fr):
                    nyala[g] = v
        kunci_bool(b, "hide_render", [(0, True)] + [(g, v == 0.0) for g, v in sorted(nyala.items())])
        if nyala:
            kunci_seri(lp.data, "energy", -1, [0] + sorted(nyala), [0.0] + [nyala[g] for g in sorted(nyala)], "CONSTANT")


def pasang_efek(anim, data, set_info, fps, total):
    so = data.get("set", {})
    if so.get("kilat_kamera", bool(set_info.get("kilat_pos"))):
        kilat_kamera(set_info, data, fps, total)
    if so.get("debu", set_info.get("dalam", True)):
        debu(set_info, fps, total)
    if so.get("hujan"):
        hujan(set_info, fps, total)
    if so.get("polisi"):
        lampu_polisi(fps, total)
    kedip_neon(fps, total)
    semua = list(data.get("efek", [])) + [dict(e, t=e["frame"] / fps) for e in anim.efek]
    for e in semua:
        f = round(float(e.get("t", 0)) * fps)
        j = e.get("jenis")
        try:
            if j == "kilat_moncong":
                kilat_moncong(e.get("benda"), f, fps)
            elif j == "percikan":
                percikan(tuple(e.get("posisi", (0, 0, 1))), f, fps, warna=e.get("warna", "#FFB347"))
            elif j == "keringat":
                keringat(tuple(e.get("posisi", (0, 0, 1.5))), tuple(e.get("arah", (0, -1, 0.2))), f, fps, int(e.get("jumlah", 18)))
            elif j == "lumpur":
                lumpur(tuple(e.get("posisi", (0, 0, 0.3))), tuple(e.get("arah", (0, 1, 0.3))), f, fps, int(e.get("jumlah", 26)), float(e.get("durasi", 1.6)))
            elif j in ("cipratan", "tinta", "darah"):
                warna = e.get("warna", "#5A0A0A" if j == "darah" else "#0A0A12")
                cipratan(tuple(e.get("posisi", (0, 0, 0))), f, fps, warna, float(e.get("ukuran", 0.6)))
        except Exception as ex:
            log(f"efek {j} gagal: {ex}")


# ════════════════════════════ benda dari timeline ════════════════════════════
def pasang_benda(data, set_info, tokoh, fps):
    for b in data.get("benda", []):
        nama = b.get("id", b.get("jenis"))
        pos = b.get("posisi", (0, 0, 0))
        off = list(b.get("offset", (0, 0, 0))) + [0, 0, 0]
        if isinstance(pos, str):
            p = list(set_info["tempat"].get(pos, (0, 0, 0))) + [0, 0, 0]
            pos = (p[0] + off[0], p[1] + off[1], p[2] + off[2])
        ob = buat_benda(b.get("jenis"), nama, tuple(pos), float(b.get("rot", 0)), "Benda", None, b)
        sk = float(b.get("skala", 1.5 if b.get("jenis") == "revolver" else 1.0))
        ob.scale = (sk, sk, sk)
        if b.get("tempel") in tokoh and b.get("jenis") == "hp":  # HP di telinga / depan dada (desa.py)
            tempel_hp(ob, b, tokoh[b["tempel"]])
        elif isinstance(b.get("tempel"), str) and "." in b["tempel"]:  # "TID.sendi" + geser + rot_tempel (derajat)
            tid_, sendi_ = b["tempel"].split(".", 1)
            if tid_ in tokoh and sendi_ in tokoh[tid_].sendi:
                ob.parent = tokoh[tid_].sendi[sendi_]
                ob.location = tuple(b.get("geser", (0, 0, 0)))
                ob.rotation_euler = [math.radians(v) for v in b.get("rot_tempel", (0, 0, 0))]
        if b.get("pegang") in tokoh:
            tk = tokoh[b["pegang"]]
            s = b.get("tangan", "ka")
            ob.parent = tk.sendi[f"tangan_{s}"]
            ob.location = (0, 0, 0)
            ob.rotation_euler = (math.radians(90), 0, 0) if b.get("jenis") == "revolver" else (0, 0, 0)
            if b.get("jenis") in ("gelas", "botol"):
                ob.location = (0, -0.10, -0.06)
            if b.get("rot_pegang") is not None:  # [rx, ry, rz] derajat di koordinat tangan
                ob.rotation_euler = [math.radians(a) for a in b["rot_pegang"]]
            if b.get("geser_pegang") is not None:
                ob.location = tuple(b["geser_pegang"])
        elif b.get("gerak"):  # kendaraan/benda berjalan menurut kunci posisi (desa.py)
            gerakkan_benda(ob, b, fps, int(data.get("total_frame", 0)))
        if b.get("layar_mati") is not None:  # HP: layar padam (detik mutlak)
            matikan_layar(ob, b["layar_mati"], fps)
        if b.get("tampil"):  # [{"t": detik mutlak, "lihat": true/false}] -> muncul/hilang (tukar benda di meja <-> di tangan)
            ubah = [(round(float(g["t"]) * fps), not g.get("lihat", True)) for g in b["tampil"]]
            for x in [ob] + list(ob.children_recursive):
                kunci_bool(x, "hide_render", ubah)


# ════════════════════════════ render ════════════════════════════
def nyalakan_gpu():
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except Exception:
        return None
    for tipe in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = tipe
            prefs.get_devices()
        except Exception:
            continue
        devs = [d for d in prefs.devices if d.type == tipe]
        if devs:
            for d in prefs.devices:
                d.use = d.type == tipe
            bpy.context.scene.cycles.device = "GPU"
            return tipe
    return None


def atur_render(sc, potret, kualitas, mesin, gpu, fps, kabut_volume, paksa_blur=False):
    pendek, panjang, sampel, blur = KUALITAS[kualitas]
    blur = blur or paksa_blur  # --blur: motion blur juga di draf (adegan laga: pukulan & jatuh terasa cepat, bukan patah)
    sc.render.resolution_x, sc.render.resolution_y = (pendek, panjang) if potret else (panjang, pendek)
    sc.render.resolution_percentage = 100
    sc.render.fps = fps
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 92
    sc.render.use_motion_blur = blur
    sc.render.motion_blur_shutter = 0.5
    try:
        sc.view_settings.view_transform = "AgX"
        sc.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    sc.view_settings.exposure = 0.0
    if mesin == "eevee":
        sc.render.engine = "BLENDER_EEVEE"
        try:
            sc.eevee.taa_render_samples = max(16, sampel)
            sc.eevee.use_raytracing = True
            sc.eevee.volumetric_tile_size = "4"
        except Exception:
            pass
        return None
    sc.render.engine = "CYCLES"
    cy = sc.cycles
    tipe = nyalakan_gpu() if gpu else None
    if not tipe:
        cy.device = "CPU"
    cy.samples = sampel
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = 0.05 if kualitas != "final" else 0.02
    cy.use_denoising = True
    try:
        cy.denoiser = "OPENIMAGEDENOISE"
        cy.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        cy.denoising_prefilter = "FAST" if kualitas in ("animatic", "draf") else "ACCURATE"
    except Exception:
        pass
    murah = kualitas in ("animatic", "draf") and not gpu
    cy.max_bounces = 4 if murah else 8
    cy.diffuse_bounces = 1 if murah else 4      # preset cahaya horor: Total 8 · Diffuse 4 · Glossy 4 · Transmission 8
    cy.glossy_bounces = 1 if murah else 4
    cy.transmission_bounces = 2 if murah else 8
    cy.volume_bounces = 0 if murah else 1
    cy.transparent_max_bounces = 16
    cy.sample_clamp_indirect = 6.0 if murah else 10.0
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    cy.volume_step_rate = 4.0 if not gpu else 1.5
    try:
        cy.use_light_tree = True
    except Exception:
        pass
    sc.render.use_persistent_data = True
    return tipe


def frame_still(shots, fps):
    return [round((s["mulai"] + s["akhir"]) / 2 * fps) for s in shots]


def render_frames(sc, daftar, out, lanjut):
    os.makedirs(out, exist_ok=True)
    t_awal = time.time()
    for i, f in enumerate(daftar):
        path = os.path.join(out, f"f{f:04d}.jpg")
        if lanjut and os.path.exists(path) and os.path.getsize(path) > 1000:
            continue
        sc.frame_set(f)
        sc.render.filepath = path
        t = time.time()
        bpy.ops.render.render(write_still=True)
        dt = time.time() - t
        sisa = (len(daftar) - i - 1) * (time.time() - t_awal) / (i + 1)
        log(f"frame {f} ({i + 1}/{len(daftar)}) {dt:.1f} dtk · sisa ±{sisa / 60:.1f} mnt")


# ════════════════════════════ utama ════════════════════════════
def args():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    o = {"timeline": "kerja/timeline.json", "out": "frames", "kualitas": None, "still": None, "frames": None, "langkah": 1,
         "lanjut": False, "simpan": None, "mesin": "cycles", "gpu": False, "kabut_volume": False, "tanpa_render": False, "blur": False,
         "persen": None, "sampel": None, "tekstur": None, "bahan_cepat": False, "daftar": None}
    i = 0
    while i < len(argv):
        a = argv[i]
        k = a.lstrip("-").replace("-", "_")
        if k in ("lanjut", "gpu", "kabut_volume", "tanpa_render", "blur", "bahan_cepat"):
            o[k] = True
        elif k in o:
            o[k] = argv[i + 1]; i += 1
        else:
            log(f"opsi tidak dikenal: {a}")
        i += 1
    o["langkah"] = int(o["langkah"])
    return o


def bangun(o):
    t0 = time.time()
    with open(o["timeline"], encoding="utf-8") as fh:
        data = json.load(fh)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    KOL.clear(); BAHAN.clear(); JENDELA_ASAL.clear()
    if o.get("bahan_cepat"):  # bahan permukaan besar memakai resep lama yang lebih ringan (±25-35% lebih cepat per frame)
        os.environ["BAHAN_LAMA"] = "bata,beton,plester,aspal,kayu,papan,logam,karat,cat,kain,kulit,plastik"
    # tekstur CC0 opsional (mode PC): --tekstur <folder> atau aset/tekstur/<jenis>/; tanpa itu semua bahan prosedural
    td = o.get("tekstur") or os.path.join(ASET, "tekstur")
    TEKSTUR_CC0["dir"] = td if os.path.isdir(td) else None
    if TEKSTUR_CC0["dir"]:
        ada = [j for j in CC0_JENIS if _cari_cc0(j)]
        log(f"tekstur CC0 dari {td}: {', '.join(ada) if ada else 'tidak ada peta yang cocok'}")
    sc = bpy.context.scene
    fps = int(data.get("fps", 24))
    total = int(data["total_frame"])
    sc.frame_start, sc.frame_end = 0, total
    potret = data.get("format", "9:16") == "9:16"
    kual = o["kualitas"] or ("final" if o["gpu"] else "draf")
    so = data.get("set", {})
    kb = so.get("kabut", 1.0)  # angka (kekuatan), "cepat" | "volume" | "mati", atau {"mode": ..., "kuat": ...}
    kabut_mode, kabut_kuat = None, 1.0
    if isinstance(kb, str):
        kabut_mode = kb
    elif isinstance(kb, dict):
        kabut_mode, kabut_kuat = kb.get("mode"), float(kb.get("kuat", 1.0))
    else:
        kabut_kuat = float(kb)
    if o["kabut_volume"]:
        kabut_mode = "volume"
    su_awal = info_suasana(so["suasana"]) if so.get("suasana") else {}
    kabut_mode = kabut_mode or ("volume" if kual == "final" else "cepat")
    kabut_volume = kabut_mode == "volume"
    if "basah" in su_awal and "basah" not in so:  # jalan basah saat hujan/malam, kering saat siang
        so["basah"] = su_awal["basah"]
    if su_awal.get("hujan") and "hujan" not in so:
        so["hujan"] = True
    so["_dipakai"] = [t.get("posisi") for t in data.get("tokoh", []) if isinstance(t.get("posisi"), str)] + \
        [a.get("di") for a in data.get("aksi", []) if a.get("jenis") == "duduk"]
    so["_fps"] = fps
    set_info = SET.get(so.get("jenis", "bar"), set_bar)(so)
    su_nama = so.get("suasana", set_info["suasana"])
    su = terapkan_suasana(su_nama, kabut_mode, kabut_kuat, set_info, so)
    data["_suasana"] = su
    tokoh = {}
    for i, sp in enumerate(data.get("tokoh", [])):
        if sp.get("narator"):  # narator: hanya suara (tidak dibangun di 3D)
            continue
        tokoh[sp["id"]] = Tokoh(sp, i)
    anim = Animator(tokoh, data, fps, set_info["tempat"])
    anim.proses()
    anim.bake()
    if "pasang_gaya_tubuh" in globals():  # Low Poly Horror: lapisan postur natural per tokoh (gaya_lowpoly.py)
        mulai_shot = {sh["id"]: sh["mulai"] for sh in data.get("shot", [])}
        for tk_ in tokoh.values():
            for g_ in tk_.spec.get("gaya", []):
                if "shot" in g_:
                    g_["t"] = mulai_shot.get(g_.pop("shot"), 0) + float(g_.get("t", 0))
            pasang_gaya_tubuh(tk_, fps)
    kunci_wajah(anim, data, fps)
    pasang_benda(data, set_info, tokoh, fps)
    for sp in data.get("tokoh", []):  # tokoh muncul/hilang per shot (mis. ladang kosong sesudah tokoh 'hilang')
        if sp.get("tampil") and sp["id"] in tokoh:
            # lewat skala akar (bukan hide_render: kunci hide_render stiker wajah tidak boleh tertimpa)
            tk_ = tokoh[sp["id"]]
            ubah = sorted((round(float(g["t"]) * fps), g.get("lihat", True)) for g in sp["tampil"])
            frs, nil = [], []
            for f_, lihat in ubah:
                if frs and frs[-1] == f_:
                    nil[-1] = lihat
                else:
                    frs.append(f_); nil.append(lihat)
            for i in range(3):
                kunci_seri(tk_.akar, "scale", i, frs, [tk_.skala if v else 0.0001 for v in nil], "CONSTANT")
    bpy.context.view_layer.update()
    sut = Sutradara(anim, data, set_info, potret, fps)
    sut.bangun(data["shot"], total)
    pasang_efek(anim, data, set_info, fps, total)
    if "pasca_bangun" in globals():  # Low Poly Horror v2: gerak sekunder, rim biru, kedip neon, easing (hidup.py)
        pasca_bangun(anim, data, set_info, sut, fps, total)
    tipe = atur_render(sc, potret, kual, o["mesin"], o["gpu"], fps, kabut_volume, o["blur"])
    # eksposur & look AgX per suasana (siang lebih rendah, kabut lebih terang, horor kontras sangat tinggi)
    sc.view_settings.exposure = float(su.get("eksposur", 0.0)) + float(so.get("eksposur", 0.0))
    if su.get("look"):
        try:
            sc.view_settings.look = su["look"]
        except Exception as ex:
            log(f"look {su['look']} tidak tersedia di Blender ini: {ex}")
    if kabut_volume and su.get("volume_bounce") is not None and sc.render.engine == "CYCLES":  # preset: volume bounce 1-2
        sc.cycles.volume_bounces = int(su["volume_bounce"]) if kual not in ("animatic", "draf") else 1
    if su.get("glare"):  # Glare Fog Glow di kompositor (pendaran alami lampu)
        try:
            pasang_glare(float(su["glare"]))
        except Exception as ex:
            log(f"glare dilewati: {ex}")
    if o.get("persen"):  # --persen 50: render setengah resolusi (pratinjau / klip banding)
        sc.render.resolution_percentage = max(10, min(100, int(o["persen"])))
    if o.get("sampel") and sc.render.engine == "CYCLES":  # --sampel 64: kabut volumetrik di draf/sedang tidak berbintik
        sc.cycles.samples = max(1, int(o["sampel"]))
    # simpan isyarat SFX dari aksi + transisi, untuk mix_audio.py
    isy = list(anim.isyarat)
    for i, sh in enumerate(data["shot"]):
        if sh.get("transisi") == "whip":
            isy.append({"t": sh["akhir"] - 0.12, "jenis": "whoosh"})
        if (sh.get("kamera") or {}).get("zoom_kejut") is not None:
            isy.append({"t": sh["mulai"] + float(sh["kamera"]["zoom_kejut"]), "jenis": "zoom"})
    kerja = os.path.dirname(os.path.abspath(o["timeline"]))
    with open(os.path.join(kerja, "isyarat_aksi.json"), "w", encoding="utf-8") as fh:
        json.dump(sorted(isy, key=lambda x: x["t"]), fh, ensure_ascii=False, indent=1)
    # laporan kualitas gerak (dibaca alat/qa_gerak.py): telapak meleset, lonjakan sendi sebelum/sesudah pegas
    with open(os.path.join(kerja, "laporan_gerak.json"), "w", encoding="utf-8") as fh:
        json.dump(anim.laporan, fh, ensure_ascii=False, indent=1)
    for tid, lp in anim.laporan.items():
        log(f"gerak {tid} ({lp['rig']}): {lp['langkah_menapak']} langkah menapak · telapak meleset maks {lp['telapak_meleset_maks_cm']} cm "
            f"· lonjakan sendi {lp['lonjakan_sendi_sebelum_pegas']} -> {lp['lonjakan_sendi_sesudah_pegas']} frame")
    log(f"adegan siap dalam {time.time() - t0:.1f} dtk · {len(tokoh)} tokoh · {len(data['shot'])} shot · {total} frame · "
        f"kualitas {kual} · {sc.render.resolution_x}x{sc.render.resolution_y} · {'GPU ' + tipe if tipe else 'CPU'}"
        f" · suasana {su.get('_nama')} · kabut {kabut_mode}")
    if o["simpan"]:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(o["simpan"]))
        log("tersimpan:", o["simpan"])
    return sc, data, fps, total


def main():
    o = args()
    sc, data, fps, total = bangun(o)
    if o["tanpa_render"]:
        return
    if o["still"]:
        daftar = frame_still(data["shot"], fps) if o["still"] == "auto" else [int(x) for x in o["still"].split(",") if x.strip()]
        render_frames(sc, daftar, os.path.join(o["out"], "uji"), False)
        log(f"still selesai -> {os.path.join(o['out'], 'uji')}")
        return
    if o.get("daftar"):  # berkas berisi nomor frame (dipisah spasi/baris): render sebagian shot saja
        daftar = [int(x) for x in open(o["daftar"]).read().split()]
    elif o["frames"]:
        a, b = [int(x) for x in o["frames"].split("-")]
        daftar = list(range(a, b + 1, max(1, o["langkah"])))
    else:
        daftar = list(range(0, total + 1, max(1, o["langkah"])))
    render_frames(sc, daftar, o["out"], o["lanjut"])
    log(f"render selesai -> {o['out']}")


# Des 2026: dunia pedesaan, pakaian 3D, kendaraan, aksi telepon/setir (lihat desa.py)
exec(compile(open(os.path.join(DIR, "desa.py"), encoding="utf-8").read(), os.path.join(DIR, "desa.py"), "exec"))
# Des 2026: set rumah_tua untuk preset cahaya horor (lihat rumah_tua.py, referensi/cahaya-horor.md)
exec(compile(open(os.path.join(DIR, "rumah_tua.py"), encoding="utf-8").read(), os.path.join(DIR, "rumah_tua.py"), "exec"))

# Low Poly Horror: model remaja (badan, pakaian, rambut helai, rok, pose per tokoh) + set kamar asrama & lorong buntu
# + v2 (hidup.py): wajah stiker ber-shape key, gerak sekunder, aksi berbalik/pegang_pintu/napas_panik, rim biru, kedip neon
for _m in ("gaya_lowpoly.py", "set_asrama.py", "hidup.py"):
    exec(compile(open(os.path.join(DIR, _m), encoding="utf-8").read(), os.path.join(DIR, _m), "exec"))

if __name__ == "__main__":
    main()
