"""Set rumah_tua (Des 2026): rumah pertanian tua terbengkalai untuk preset cahaya horor.
Dimuat otomatis oleh bangun.py (exec ke namespace mesin, sama seperti desa.py). Semua nama di file ini berawalan _rt_ / RT_
supaya tidak bertabrakan dengan nama mesin. Bahan prosedural memakai koordinat Object (objek berorigin di 0,0,0)."""

# ───────────────────────────── materials ─────────────────────────────
def _rt_mat_new(name):
    m = bpy.data.materials.new(name)
    if hasattr(m, "use_nodes") and not m.use_nodes:
        m.use_nodes = True
    m.node_tree.nodes.clear()
    return m, m.node_tree.nodes, m.node_tree.links.new


def _rt_rgba(h):
    return HL.hex_rgba(h)


def _rt_coord(n, scale=(1, 1, 1)):
    tc = n.new("ShaderNodeTexCoord")
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = scale
    return tc, mp


def _rt_mat_basic(name, color, rough=0.8, metal=0.0, noise_amt=0.15, noise_scale=6.0, bump=0.15):
    m, n, L = _rt_mat_new(name)
    tc = n.new("ShaderNodeTexCoord")
    nz = n.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = noise_scale; nz.inputs["Detail"].default_value = 8
    mix = n.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
    mix.inputs[0].default_value = noise_amt
    mix.inputs[6].default_value = _rt_rgba(color)
    bp = n.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump; bp.inputs["Distance"].default_value = 0.02
    b = n.new("ShaderNodeBsdfPrincipled")
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    out = n.new("ShaderNodeOutputMaterial")
    L(tc.outputs["Object"], nz.inputs["Vector"])
    L(nz.outputs["Color"], mix.inputs[7])
    L(mix.outputs[2], b.inputs["Base Color"])
    L(nz.outputs["Fac"], bp.inputs["Height"])
    L(bp.outputs[0], b.inputs["Normal"])
    L(b.outputs[0], out.inputs["Surface"])
    return m


def _rt_mat_siding():
    """Weathered lap siding: saw-profile boards every 18 cm, peeling paint over grey wood, rain grime streaks."""
    m, n, L = _rt_mat_new("Siding_Weathered")
    tc = n.new("ShaderNodeTexCoord")
    wave = n.new("ShaderNodeTexWave"); wave.bands_direction = "Z"; wave.wave_profile = "SAW"
    wave.inputs["Scale"].default_value = 2 * math.pi / (20 * 0.18)
    wave.inputs["Distortion"].default_value = 0.0
    peel = n.new("ShaderNodeTexNoise"); peel.inputs["Scale"].default_value = 4.5; peel.inputs["Detail"].default_value = 12
    pr = n.new("ShaderNodeValToRGB"); pr.color_ramp.elements[0].position = 0.62; pr.color_ramp.elements[1].position = 0.65
    paint = n.new("ShaderNodeMix"); paint.data_type = "RGBA"
    paint.inputs[6].default_value = _rt_rgba("#B7B0A1"); paint.inputs[7].default_value = _rt_rgba("#6F665B")
    # grime streaks: noise stretched vertically
    mp = n.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (3.0, 3.0, 0.25)
    gr = n.new("ShaderNodeTexNoise"); gr.inputs["Scale"].default_value = 3.0; gr.inputs["Detail"].default_value = 6
    grr = n.new("ShaderNodeValToRGB"); grr.color_ramp.elements[0].color = (0.35, 0.33, 0.3, 1); grr.color_ramp.elements[1].color = (1, 1, 1, 1)
    grr.color_ramp.elements[0].position = 0.35; grr.color_ramp.elements[1].position = 0.7
    grime = n.new("ShaderNodeMix"); grime.data_type = "RGBA"; grime.blend_type = "MULTIPLY"; grime.inputs[0].default_value = 1.0
    # damp base: darker + greenish below 1.2 m
    sep = n.new("ShaderNodeSeparateXYZ")
    base_r = n.new("ShaderNodeMapRange"); base_r.inputs["From Min"].default_value = 0.4; base_r.inputs["From Max"].default_value = 1.6
    base_r.inputs["To Min"].default_value = 1.0; base_r.inputs["To Max"].default_value = 0.0
    damp = n.new("ShaderNodeMix"); damp.data_type = "RGBA"; damp.blend_type = "MULTIPLY"
    damp.inputs[7].default_value = _rt_rgba("#6F7558")
    edge = n.new("ShaderNodeMath"); edge.operation = "POWER"; edge.inputs[1].default_value = 6.0
    shade = n.new("ShaderNodeMix"); shade.data_type = "RGBA"; shade.blend_type = "MULTIPLY"
    shade.inputs[7].default_value = (0.55, 0.55, 0.55, 1)
    bp = n.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.6; bp.inputs["Distance"].default_value = 0.02
    bp2 = n.new("ShaderNodeBump"); bp2.inputs["Strength"].default_value = 0.25; bp2.inputs["Distance"].default_value = 0.004
    b = n.new("ShaderNodeBsdfPrincipled"); b.inputs["Roughness"].default_value = 0.82
    out = n.new("ShaderNodeOutputMaterial")
    L(tc.outputs["Object"], wave.inputs["Vector"]); L(tc.outputs["Object"], peel.inputs["Vector"])
    L(peel.outputs["Fac"], pr.inputs["Fac"]); L(pr.outputs["Color"], paint.inputs[0])
    L(tc.outputs["Object"], mp.inputs["Vector"]); L(mp.outputs[0], gr.inputs["Vector"]); L(gr.outputs["Fac"], grr.inputs["Fac"])
    L(paint.outputs[2], grime.inputs[6]); L(grr.outputs["Color"], grime.inputs[7])
    L(tc.outputs["Object"], sep.inputs[0]); L(sep.outputs["Z"], base_r.inputs["Value"])
    L(base_r.outputs[0], damp.inputs[0]); L(grime.outputs[2], damp.inputs[6])
    L(wave.outputs["Fac"], edge.inputs[0]); L(edge.outputs[0], shade.inputs[0]); L(damp.outputs[2], shade.inputs[6])
    L(shade.outputs[2], b.inputs["Base Color"])
    L(wave.outputs["Fac"], bp.inputs["Height"]); L(pr.outputs["Color"], bp2.inputs["Height"])
    L(bp2.outputs[0], bp.inputs["Normal"]); L(bp.outputs[0], b.inputs["Normal"])
    L(b.outputs[0], out.inputs["Surface"])
    return m


def _rt_mat_planks(name, c1, c2, axis="X", wet=False, plank=0.14):
    """Old boards along `axis` with grain; optional HL_Wetness hookup (porch deck)."""
    m, n, L = _rt_mat_new(name)
    tc = n.new("ShaderNodeTexCoord")
    wave = n.new("ShaderNodeTexWave"); wave.bands_direction = "Y" if axis == "X" else "X"; wave.wave_profile = "SAW"
    wave.inputs["Scale"].default_value = 2 * math.pi / (20 * plank)
    mp = n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (0.12, 6.0, 6.0) if axis == "X" else (6.0, 0.12, 6.0)
    grain = n.new("ShaderNodeTexNoise"); grain.inputs["Scale"].default_value = 4.0; grain.inputs["Detail"].default_value = 10
    col = n.new("ShaderNodeMix"); col.data_type = "RGBA"
    col.inputs[6].default_value = _rt_rgba(c1); col.inputs[7].default_value = _rt_rgba(c2)
    gap = n.new("ShaderNodeValToRGB"); gap.color_ramp.elements[0].position = 0.0; gap.color_ramp.elements[1].position = 0.06
    gap.color_ramp.elements[0].color = (0.15, 0.15, 0.15, 1)
    gapm = n.new("ShaderNodeMix"); gapm.data_type = "RGBA"; gapm.blend_type = "MULTIPLY"; gapm.inputs[0].default_value = 1.0
    b = n.new("ShaderNodeBsdfPrincipled")
    bp = n.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.4; bp.inputs["Distance"].default_value = 0.01
    out = n.new("ShaderNodeOutputMaterial")
    L(tc.outputs["Object"], wave.inputs["Vector"]); L(tc.outputs["Object"], mp.inputs["Vector"])
    L(mp.outputs[0], grain.inputs["Vector"]); L(grain.outputs["Fac"], col.inputs[0])
    L(wave.outputs["Fac"], gap.inputs["Fac"]); L(col.outputs[2], gapm.inputs[6]); L(gap.outputs["Color"], gapm.inputs[7])
    L(grain.outputs["Fac"], bp.inputs["Height"]); L(bp.outputs[0], b.inputs["Normal"])
    if wet:
        w = n.new("ShaderNodeValue"); w.label = "HL_Wetness"
        wr = n.new("ShaderNodeValue"); wr.label = "HL_WetRoughness"; wr.outputs[0].default_value = 0.15
        dk = n.new("ShaderNodeMix"); dk.data_type = "RGBA"; dk.blend_type = "MULTIPLY"; dk.inputs[7].default_value = (0.5, 0.5, 0.5, 1)
        rf = n.new("ShaderNodeMix"); rf.data_type = "FLOAT"; rf.inputs[2].default_value = 0.78
        L(w.outputs[0], dk.inputs[0]); L(gapm.outputs[2], dk.inputs[6]); L(dk.outputs[2], b.inputs["Base Color"])
        L(w.outputs[0], rf.inputs[0]); L(wr.outputs[0], rf.inputs[3]); L(rf.outputs[0], b.inputs["Roughness"])
    else:
        b.inputs["Roughness"].default_value = 0.75
        L(gapm.outputs[2], b.inputs["Base Color"])
    L(b.outputs[0], out.inputs["Surface"])
    return m


def _rt_mat_wallpaper():
    m, n, L = _rt_mat_new("Wallpaper_Rotting")
    tc = n.new("ShaderNodeTexCoord")
    stripes = n.new("ShaderNodeTexWave"); stripes.bands_direction = "X"; stripes.inputs["Scale"].default_value = 2.2
    stripes2 = n.new("ShaderNodeTexWave"); stripes2.bands_direction = "Y"; stripes2.inputs["Scale"].default_value = 2.2
    add = n.new("ShaderNodeMath"); add.operation = "MAXIMUM"
    pat = n.new("ShaderNodeMix"); pat.data_type = "RGBA"
    pat.inputs[6].default_value = _rt_rgba("#3D4A3C"); pat.inputs[7].default_value = _rt_rgba("#55604C")
    stain = n.new("ShaderNodeTexNoise"); stain.inputs["Scale"].default_value = 1.4; stain.inputs["Detail"].default_value = 9
    sr = n.new("ShaderNodeValToRGB"); sr.color_ramp.elements[0].position = 0.45; sr.color_ramp.elements[1].position = 0.75
    sr.color_ramp.elements[0].color = _rt_rgba("#2A2620"); sr.color_ramp.elements[1].color = (1, 1, 1, 1)
    smul = n.new("ShaderNodeMix"); smul.data_type = "RGBA"; smul.blend_type = "MULTIPLY"; smul.inputs[0].default_value = 1.0
    peel = n.new("ShaderNodeTexNoise"); peel.inputs["Scale"].default_value = 3.0; peel.inputs["Detail"].default_value = 12
    pr = n.new("ShaderNodeValToRGB"); pr.color_ramp.elements[0].position = 0.62; pr.color_ramp.elements[1].position = 0.64
    plaster = n.new("ShaderNodeMix"); plaster.data_type = "RGBA"; plaster.inputs[7].default_value = _rt_rgba("#8A8170")
    bp = n.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = 0.5; bp.inputs["Distance"].default_value = 0.005
    b = n.new("ShaderNodeBsdfPrincipled"); b.inputs["Roughness"].default_value = 0.88
    out = n.new("ShaderNodeOutputMaterial")
    for s_ in (stripes, stripes2):
        L(tc.outputs["Object"], s_.inputs["Vector"])
    L(stripes.outputs["Fac"], add.inputs[0]); L(stripes2.outputs["Fac"], add.inputs[1]); L(add.outputs[0], pat.inputs[0])
    L(tc.outputs["Object"], stain.inputs["Vector"]); L(stain.outputs["Fac"], sr.inputs["Fac"])
    L(pat.outputs[2], smul.inputs[6]); L(sr.outputs["Color"], smul.inputs[7])
    L(tc.outputs["Object"], peel.inputs["Vector"]); L(peel.outputs["Fac"], pr.inputs["Fac"])
    L(pr.outputs["Color"], plaster.inputs[0]); L(smul.outputs[2], plaster.inputs[6])
    L(plaster.outputs[2], b.inputs["Base Color"]); L(pr.outputs["Color"], bp.inputs["Height"]); L(bp.outputs[0], b.inputs["Normal"])
    L(b.outputs[0], out.inputs["Surface"])
    return m


def _rt_mat_ground():
    """Dirt + dry grass + gravel path to the steps; puddles collect on the path. HL_Wetness drives it."""
    m, n, L = _rt_mat_new("Ground_Yard")
    tc = n.new("ShaderNodeTexCoord")
    nz = n.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.35; nz.inputs["Detail"].default_value = 10
    nzr = n.new("ShaderNodeValToRGB"); nzr.color_ramp.elements[0].position = 0.4; nzr.color_ramp.elements[1].position = 0.62
    base = n.new("ShaderNodeMix"); base.data_type = "RGBA"
    base.inputs[6].default_value = _rt_rgba("#4A3C2E"); base.inputs[7].default_value = _rt_rgba("#6A6340")
    fine = n.new("ShaderNodeTexNoise"); fine.inputs["Scale"].default_value = 18.0; fine.inputs["Detail"].default_value = 6
    fmul = n.new("ShaderNodeMix"); fmul.data_type = "RGBA"; fmul.blend_type = "MULTIPLY"; fmul.inputs[0].default_value = 0.35
    # path mask: |x| < 0.9 in front of the steps, wobbling
    sep = n.new("ShaderNodeSeparateXYZ")
    wob = n.new("ShaderNodeTexNoise"); wob.inputs["Scale"].default_value = 0.6
    wobm = n.new("ShaderNodeMath"); wobm.operation = "MULTIPLY_ADD"; wobm.inputs[1].default_value = 0.8; wobm.inputs[2].default_value = -0.4
    px = n.new("ShaderNodeMath"); px.operation = "ADD"
    ax = n.new("ShaderNodeMath"); ax.operation = "ABSOLUTE"
    pm = n.new("ShaderNodeMapRange"); pm.inputs["From Min"].default_value = 0.75; pm.inputs["From Max"].default_value = 1.05
    pm.inputs["To Min"].default_value = 1.0; pm.inputs["To Max"].default_value = 0.0
    yb = n.new("ShaderNodeMapRange"); yb.inputs["From Min"].default_value = -2.6; yb.inputs["From Max"].default_value = -3.4
    pmy = n.new("ShaderNodeMath"); pmy.operation = "MULTIPLY"
    path = n.new("ShaderNodeMix"); path.data_type = "RGBA"; path.inputs[7].default_value = _rt_rgba("#7A7060")
    # puddles: low-frequency noise, mostly on the path
    pud = n.new("ShaderNodeTexNoise"); pud.inputs["Scale"].default_value = 0.55; pud.inputs["Detail"].default_value = 3
    pr = n.new("ShaderNodeValToRGB"); pr.color_ramp.elements[0].position = 0.5; pr.color_ramp.elements[1].position = 0.53
    pboost = n.new("ShaderNodeMath"); pboost.operation = "MULTIPLY_ADD"; pboost.inputs[1].default_value = 0.6; pboost.inputs[2].default_value = 0.4
    pmask = n.new("ShaderNodeMath"); pmask.operation = "MULTIPLY"
    wet = n.new("ShaderNodeValue"); wet.label = "HL_Wetness"
    wr = n.new("ShaderNodeValue"); wr.label = "HL_WetRoughness"; wr.outputs[0].default_value = 0.12
    puddle = n.new("ShaderNodeMath"); puddle.operation = "MULTIPLY"
    pclamp = n.new("ShaderNodeMath"); pclamp.operation = "MINIMUM"; pclamp.inputs[1].default_value = 1.0
    darken = n.new("ShaderNodeMix"); darken.data_type = "RGBA"; darken.blend_type = "MULTIPLY"
    darken.inputs[7].default_value = (0.5, 0.5, 0.52, 1)
    darkp = n.new("ShaderNodeMix"); darkp.data_type = "RGBA"; darkp.blend_type = "MULTIPLY"
    darkp.inputs[7].default_value = (0.35, 0.37, 0.4, 1)
    rough_wet = n.new("ShaderNodeMix"); rough_wet.data_type = "FLOAT"; rough_wet.inputs[2].default_value = 0.95; rough_wet.inputs[3].default_value = 0.55
    rough = n.new("ShaderNodeMix"); rough.data_type = "FLOAT"
    bp = n.new("ShaderNodeBump"); bp.inputs["Distance"].default_value = 0.03
    bstr = n.new("ShaderNodeMath"); bstr.operation = "MULTIPLY_ADD"; bstr.inputs[1].default_value = -0.5; bstr.inputs[2].default_value = 0.5
    b = n.new("ShaderNodeBsdfPrincipled")
    out = n.new("ShaderNodeOutputMaterial")
    O = tc.outputs["Object"]
    L(O, nz.inputs["Vector"]); L(nz.outputs["Fac"], nzr.inputs["Fac"]); L(nzr.outputs["Color"], base.inputs[0])
    L(O, fine.inputs["Vector"]); L(base.outputs[2], fmul.inputs[6]); L(fine.outputs["Color"], fmul.inputs[7])
    L(O, sep.inputs[0]); L(O, wob.inputs["Vector"]); L(wob.outputs["Fac"], wobm.inputs[0])
    L(sep.outputs["X"], px.inputs[0]); L(wobm.outputs[0], px.inputs[1]); L(px.outputs[0], ax.inputs[0]); L(ax.outputs[0], pm.inputs["Value"])
    L(sep.outputs["Y"], yb.inputs["Value"]); L(pm.outputs[0], pmy.inputs[0]); L(yb.outputs[0], pmy.inputs[1])
    L(pmy.outputs[0], path.inputs[0]); L(fmul.outputs[2], path.inputs[6])
    L(O, pud.inputs["Vector"]); L(pud.outputs["Fac"], pr.inputs["Fac"])
    L(pmy.outputs[0], pboost.inputs[0]); L(pr.outputs["Color"], pmask.inputs[0]); L(pboost.outputs[0], pmask.inputs[1])
    L(pmask.outputs[0], puddle.inputs[0]); L(wet.outputs[0], puddle.inputs[1]); L(puddle.outputs[0], pclamp.inputs[0])
    L(wet.outputs[0], darken.inputs[0]); L(path.outputs[2], darken.inputs[6])
    L(pclamp.outputs[0], darkp.inputs[0]); L(darken.outputs[2], darkp.inputs[6])
    L(wet.outputs[0], rough_wet.inputs[0]); L(pclamp.outputs[0], rough.inputs[0])
    L(rough_wet.outputs[0], rough.inputs[2]); L(wr.outputs[0], rough.inputs[3])
    L(fine.outputs["Fac"], bp.inputs["Height"]); L(pclamp.outputs[0], bstr.inputs[0]); L(bstr.outputs[0], bp.inputs["Strength"])
    L(darkp.outputs[2], b.inputs["Base Color"]); L(rough.outputs[0], b.inputs["Roughness"]); L(bp.outputs[0], b.inputs["Normal"])
    L(b.outputs[0], out.inputs["Surface"])
    return m


def _rt_mat_emission(name, kelvin, strength):
    m, n, L = _rt_mat_new(name)
    bb = n.new("ShaderNodeBlackbody"); bb.inputs[0].default_value = kelvin
    e = n.new("ShaderNodeEmission"); e.inputs["Strength"].default_value = strength
    out = n.new("ShaderNodeOutputMaterial")
    L(bb.outputs[0], e.inputs["Color"]); L(e.outputs[0], out.inputs["Surface"])
    return m


def _rt_mat_glass_dirty():
    m, n, L = _rt_mat_new("Glass_Dirty")
    tr = n.new("ShaderNodeBsdfTransparent"); tr.inputs["Color"].default_value = (0.75, 0.77, 0.72, 1)
    gl = n.new("ShaderNodeBsdfGlossy"); gl.inputs["Roughness"].default_value = 0.08
    tc = n.new("ShaderNodeTexCoord")
    dirt = n.new("ShaderNodeTexNoise"); dirt.inputs["Scale"].default_value = 6
    dr = n.new("ShaderNodeValToRGB"); dr.color_ramp.elements[0].position = 0.35; dr.color_ramp.elements[1].position = 0.75
    df = n.new("ShaderNodeBsdfDiffuse"); df.inputs["Color"].default_value = _rt_rgba("#6A6455")
    m1 = n.new("ShaderNodeMixShader"); m1.inputs["Fac"].default_value = 0.18
    m2 = n.new("ShaderNodeMixShader")
    sc = n.new("ShaderNodeMath"); sc.operation = "MULTIPLY"; sc.inputs[1].default_value = 0.55
    out = n.new("ShaderNodeOutputMaterial")
    L(tr.outputs[0], m1.inputs[1]); L(gl.outputs[0], m1.inputs[2])
    L(tc.outputs["Object"], dirt.inputs["Vector"]); L(dirt.outputs["Fac"], dr.inputs["Fac"]); L(dr.outputs["Color"], sc.inputs[0])
    L(sc.outputs[0], m2.inputs["Fac"]); L(m1.outputs[0], m2.inputs[1]); L(df.outputs[0], m2.inputs[2])
    L(m2.outputs[0], out.inputs["Surface"])
    return m


def _rt_mat_grass():
    m, n, L = _rt_mat_new("Grass_Dry")
    tc = n.new("ShaderNodeTexCoord")
    sep = n.new("ShaderNodeSeparateXYZ")
    rng = n.new("ShaderNodeMapRange"); rng.inputs["From Max"].default_value = 0.5
    col = n.new("ShaderNodeMix"); col.data_type = "RGBA"
    col.inputs[6].default_value = _rt_rgba("#3E3B24"); col.inputs[7].default_value = _rt_rgba("#8C8352")
    b = n.new("ShaderNodeBsdfPrincipled"); b.inputs["Roughness"].default_value = 0.7
    try:
        b.inputs["Subsurface Weight"].default_value = 0.0
        b.inputs["Transmission Weight"].default_value = 0.0
    except KeyError:
        pass
    tl = n.new("ShaderNodeBsdfTranslucent")
    mix = n.new("ShaderNodeMixShader"); mix.inputs["Fac"].default_value = 0.25
    out = n.new("ShaderNodeOutputMaterial")
    L(tc.outputs["Object"], sep.inputs[0]); L(sep.outputs["Z"], rng.inputs["Value"]); L(rng.outputs[0], col.inputs[0])
    L(col.outputs[2], b.inputs["Base Color"]); L(col.outputs[2], tl.inputs["Color"])
    L(b.outputs[0], mix.inputs[1]); L(tl.outputs[0], mix.inputs[2]); L(mix.outputs[0], out.inputs["Surface"])
    return m


# ───────────────────────────── geometry kit ─────────────────────────────
class _RTKit:
    """Collect boxes / prisms per material, then emit one object per material (origin = world origin,
    so Object texture coordinates are world coordinates and textures line up across pieces)."""

    def __init__(self, prefix, coll):
        self.prefix, self.coll, self.parts = prefix, coll, {}

    def _bm(self, mat):
        if mat.name not in self.parts:
            self.parts[mat.name] = (bmesh.new(), mat)
        return self.parts[mat.name][0]

    def box(self, mat, center, size, rot=(0, 0, 0)):
        M = Matrix.Translation(Vector(center)) @ Euler([math.radians(a) for a in rot]).to_matrix().to_4x4() \
            @ Matrix.Diagonal((size[0], size[1], size[2], 1.0))
        bmesh.ops.create_cube(self._bm(mat), size=1.0, matrix=M)

    def span(self, mat, a, b):
        """Box between x/y/z ranges: a=(x0,y0,z0), b=(x1,y1,z1)."""
        c = [(a[i] + b[i]) / 2 for i in range(3)]
        s = [abs(b[i] - a[i]) for i in range(3)]
        self.box(mat, c, s)

    def cyl(self, mat, p0, p1, r0, r1=None, seg=7):
        p0, p1 = Vector(p0), Vector(p1)
        r1 = r0 if r1 is None else r1
        d = p1 - p0
        ln = d.length
        if ln < 1e-5:
            return
        q = d.normalized().to_track_quat("Z", "Y")
        M = Matrix.Translation(p0 + d / 2) @ q.to_matrix().to_4x4()
        bmesh.ops.create_cone(self._bm(mat), cap_ends=True, segments=seg, radius1=r0, radius2=r1, depth=ln, matrix=M)

    def poly(self, mat, verts):
        bm = self._bm(mat)
        bm.faces.new([bm.verts.new(v) for v in verts])

    def finish(self, smooth=False):
        obs = []
        for name, (bm, mat) in self.parts.items():
            me = bpy.data.meshes.new(f"{self.prefix}_{name}")
            bm.normal_update()
            bm.to_mesh(me)
            bm.free()
            if smooth:
                for p in me.polygons:
                    p.use_smooth = True
            me.materials.append(mat)
            ob = bpy.data.objects.new(f"{self.prefix}_{name}", me)
            self.coll.objects.link(ob)
            obs.append(ob)
        return obs


def _rt_pohon(kit, mat, base, height, seed, depth=4, lean=0.0):
    rnd = random.Random(seed)

    def grow(p, d, length, radius, level):
        end = p + d * length
        kit.cyl(mat, p, end, radius, radius * 0.68, seg=6 if level < 2 else 4)
        if level >= depth:
            return
        n_br = rnd.randint(2, 3)
        for i in range(n_br):
            ang = rnd.uniform(25, 55)
            az = rnd.uniform(0, 360)
            axis = d.orthogonal().normalized()
            rot = Matrix.Rotation(math.radians(az), 3, d) @ Matrix.Rotation(math.radians(ang), 3, axis)
            nd = (rot @ d).normalized()
            nd.z += 0.15
            nd.normalize()
            start = p + d * length * rnd.uniform(0.55, 1.0)
            grow(start, nd, length * rnd.uniform(0.55, 0.75), radius * 0.6, level + 1)

    d0 = Vector((math.sin(lean), 0.0, math.cos(lean))).normalized()
    grow(Vector(base), d0, height * 0.45, height * 0.03, 0)




# ───────────────────────────── set: rumah_tua ─────────────────────────────
def _rt_bohlam(nama, peran, loc, r, kelvin_, kuat, kol):
    me = bpy.data.meshes.new(nama)
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=r)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(nama, me)
    kol.objects.link(ob)
    ob.location = loc
    me.materials.append(_rt_mat_emission(nama + "_mat", kelvin_, kuat))
    ob["hl_emitter"] = peran
    ob.visible_shadow = False
    return ob


def set_rumah_tua(o):
    """Rumah pertanian tua terbengkalai di tepi hutan mati (dibuat untuk preset cahaya horor, Des 2026).
    Teras kayu tanpa atap 0,55 m di atas tanah, pintu terbuka ke lorong dalam (bohlam gantung, jendela belakang + portal),
    jendela kiri dipapan, jendela kanan kaca kotor, lampu dinding teras, pagar rusak, tiang listrik, 44 pohon mati,
    rumput kering, tanah + jalan setapak dengan genangan (HL_Wetness). o: sosok (bayangan di ujung lorong, bawaan true),
    pintu_buka (derajat, bawaan 72)."""
    env = koleksi("Set")
    W0, WH, T = 0.55, 3.6, 0.15
    R_ = random.Random(int(o.get("seed_rumah", 13)))
    M = {
        "siding": _rt_mat_siding(),
        "trim": _rt_mat_basic("RT_Trim", "#C4BDAD", 0.7, noise_amt=0.35, noise_scale=9),
        "door": _rt_mat_basic("RT_Pintu", "#4A2622", 0.6, noise_amt=0.4, noise_scale=5),
        "deck": _rt_mat_planks("RT_Teras", "#5E5246", "#3E352C", axis="X", wet=True),
        "floor": _rt_mat_planks("RT_Lantai", "#4A3A2C", "#2C231B", axis="Y"),
        "board": _rt_mat_planks("RT_Papan", "#7A6A58", "#4F4337", axis="X", plank=0.2),
        "paper": _rt_mat_wallpaper(),
        "concrete": _rt_mat_basic("RT_Beton", "#6A665E", 0.9, noise_amt=0.4, noise_scale=3, bump=0.3),
        "roof": _rt_mat_planks("RT_Atap", "#2A2B2D", "#1B1C1E", axis="X", plank=0.22),
        "bark": _rt_mat_basic("RT_Kulit_Kayu", "#3A332D", 0.9, noise_amt=0.5, noise_scale=14, bump=0.5),
        "fence": _rt_mat_basic("RT_Pagar", "#77716A", 0.85, noise_amt=0.45, noise_scale=7),
        "metal": _rt_mat_basic("RT_Besi_Karat", "#3B3530", 0.55, metal=0.6, noise_amt=0.6, noise_scale=12),
        "glass": _rt_mat_glass_dirty(),
        "black": _rt_mat_basic("RT_Gelap", "#141414", 0.9, noise_amt=0.1),
        "shadow": _rt_mat_basic("RT_Sosok", "#0B0B0C", 0.55, noise_amt=0.05),
    }
    gme = bpy.data.meshes.new("RT_Tanah")
    gme.from_pydata([(-120, -120, 0), (120, -120, 0), (120, 120, 0), (-120, 120, 0)], [], [(0, 1, 2, 3)])
    gme.materials.append(_rt_mat_ground())
    env.objects.link(bpy.data.objects.new("RT_Tanah", gme))

    K = _RTKit("RT_Rumah", env)
    K.span(M["concrete"], (-5.1, 0.0, 0.0), (5.1, 7.1, W0 - 0.05))
    K.span(M["floor"], (-5.0, T, W0 - 0.05), (5.0, 7.0 - T, W0))
    s = M["siding"]
    for a, b in (((-5.0, 0, W0), (-3.3, T, WH)), ((-3.3, 0, W0), (-2.2, T, 1.35)), ((-3.3, 0, 2.75), (-2.2, T, WH)),
                 ((-2.2, 0, W0), (-0.5, T, WH)), ((-0.5, 0, 2.65), (0.5, T, WH)), ((0.5, 0, W0), (1.5, T, WH)),
                 ((1.5, 0, W0), (2.6, T, 1.35)), ((1.5, 0, 2.75), (2.6, T, WH)), ((2.6, 0, W0), (5.0, T, WH)),
                 ((-5.0, 0, W0), (-5.0 + T, 7.0, WH)), ((5.0 - T, 0, W0), (5.0, 7.0, WH)),
                 ((-5.0, 7.0 - T, W0), (0.0, 7.0, WH)), ((1.1, 7.0 - T, W0), (5.0, 7.0, WH)),
                 ((0.0, 7.0 - T, W0), (1.1, 7.0, 1.2)), ((0.0, 7.0 - T, 2.5), (1.1, 7.0, WH))):
        K.span(s, a, b)
    K.poly(s, [(5.0, 0, WH), (5.0, 7.0, WH), (5.0, 3.5, 6.1)])
    K.poly(s, [(-5.0, 7.0, WH), (-5.0, 0, WH), (-5.0, 3.5, 6.1)])
    for (y0, y1) in ((-0.55, 3.5), (7.55, 3.5)):
        z0 = WH - 0.25
        a = Vector((0, y1 - y0, 6.25 - z0))
        ang = math.degrees(math.atan2(a.z, abs(a.y)))
        K.box(M["roof"], (0, (y0 + y1) / 2, (z0 + 6.25) / 2), (10.8, a.length, 0.12), rot=(ang if y0 < y1 else -ang, 0, 0))
    K.span(M["black"], (-5.0, T, 3.25), (5.0, 7.0 - T, 3.35))
    p = M["paper"]
    K.span(p, (-1.72, T, W0), (-1.6, 7.0 - T, 3.25)); K.span(p, (2.4, T, W0), (2.52, 7.0 - T, 3.25))
    K.span(p, (-1.6, 6.82, W0), (0.0, 6.85, 3.25)); K.span(p, (1.1, 6.82, W0), (2.4, 6.85, 3.25))
    K.span(p, (-1.6, 0.16, 2.66), (2.4, 0.2, 3.25))
    K.span(M["black"], (-5.0 + T, 1.6, W0), (-1.72, 1.7, 3.25)); K.span(M["black"], (2.52, 1.6, W0), (5.0 - T, 1.7, 3.25))
    t = M["trim"]
    K.span(t, (-0.62, -0.04, W0), (-0.5, 0.17, 2.77)); K.span(t, (0.5, -0.04, W0), (0.62, 0.17, 2.77))
    K.span(t, (-0.62, -0.04, 2.65), (0.62, 0.17, 2.79))
    a = math.radians(float(o.get("pintu_buka", 72)))
    hinge = Vector((0.47, 0.12, 0))
    dvec = Vector((-math.cos(a), math.sin(a), 0))
    K.box(M["door"], hinge + dvec * 0.47 + Vector((0, 0, W0 + 1.04)), (0.94, 0.05, 2.06), rot=(0, 0, math.degrees(math.atan2(dvec.y, dvec.x))))
    for x0, x1 in ((-3.3, -2.2), (1.5, 2.6)):
        K.span(t, (x0 - 0.1, -0.05, 1.25), (x1 + 0.1, 0.02, 1.35)); K.span(t, (x0 - 0.1, -0.05, 2.75), (x1 + 0.1, 0.02, 2.87))
        K.span(t, (x0 - 0.1, -0.05, 1.35), (x0, 0.02, 2.75)); K.span(t, (x1, -0.05, 1.35), (x1 + 0.1, 0.02, 2.75))
    for z, r_ in ((1.6, 8), (2.05, -11), (2.5, 4)):
        K.box(M["board"], (-2.75 + R_.uniform(-0.05, 0.05), -0.08, z), (1.35, 0.03, 0.2), rot=(0, r_, 0))
    K.span(M["glass"], (1.5, 0.06, 1.35), (2.6, 0.075, 2.75))
    K.span(t, (2.02, 0.04, 1.35), (2.08, 0.08, 2.75)); K.span(t, (1.5, 0.04, 2.02), (2.6, 0.08, 2.08))
    K.span(M["glass"], (0.0, 6.9, 1.2), (1.1, 6.92, 2.5))
    d = M["deck"]
    K.span(d, (-4.2, -2.4, W0 - 0.08), (2.6, 0.0, W0))
    K.span(M["board"], (-4.2, -2.42, 0.0), (2.6, -2.36, W0 - 0.08))
    for k_ in range(3):
        K.span(d, (-0.7, -2.4 - 0.3 * (k_ + 1), 0.0), (0.7, -2.1 - 0.3 * (k_ + 1), W0 - 0.14 * (k_ + 1)))
    for x_ in (-4.1, -2.6, 1.3, 2.5):
        K.span(t, (x_ - 0.06, -2.36, W0), (x_ + 0.06, -2.24, W0 + 1.0))
    K.span(t, (-4.1, -2.33, W0 + 0.92), (-2.6, -2.27, W0 + 0.98))
    K.box(t, (-3.55, -2.3, W0 + 0.6), (0.9, 0.05, 0.06), rot=(0, -28, 0))
    K.span(t, (1.3, -2.33, W0 + 0.92), (2.5, -2.27, W0 + 0.98))
    K.span(t, (-4.15, -2.3, W0 + 0.92), (-4.09, 0.0, W0 + 0.98))
    for i in range(7):
        if i in (3, 4):
            continue
        x_ = -3.95 + i * 0.2
        K.span(t, (x_ - 0.02, -2.32, W0), (x_ + 0.02, -2.28, W0 + 0.92))
    K.box(M["board"], (1.35, 2.3, W0 + 0.22), (0.45, 0.45, 0.05), rot=(70, 0, 25))
    for dx, dy in ((0.0, 0.0), (0.38, 0.0), (0.0, 0.38), (0.38, 0.38)):
        K.box(M["board"], (1.18 + dx, 2.1 + dy * 0.5, W0 + 0.1 + dy * 0.4), (0.04, 0.04, 0.45), rot=(70, 0, 25))
    K.box(M["trim"], (-1.58, 3.2, 1.9), (0.04, 0.55, 0.7))
    K.box(M["black"], (-1.555, 3.2, 1.9), (0.02, 0.45, 0.6), rot=(6, 0, 0))
    for i in range(5):
        K.box(M["board"], (R_.uniform(-1.2, 2.0), R_.uniform(1.0, 6.0), W0 + 0.03), (R_.uniform(0.6, 1.4), 0.12, 0.03), rot=(0, 0, R_.uniform(0, 180)))
    K.cyl(M["black"], (0.45, 2.6, 3.25), (0.45, 2.6, 2.98), 0.006)
    if o.get("sosok", True):  # sosok bayangan di ujung lorong: ada sesuatu di dalam rumah
        fx, fy, sh = 0.95, 6.2, M["shadow"]
        K.box(sh, (fx, fy, W0 + 0.42), (0.36, 0.2, 0.84)); K.box(sh, (fx, fy, W0 + 1.22), (0.72, 0.36, 0.76))
        K.box(sh, (fx - 0.54, fy, W0 + 1.2), (0.34, 0.34, 0.78)); K.box(sh, (fx + 0.54, fy, W0 + 1.2), (0.34, 0.34, 0.78))
        K.box(sh, (fx, fy, W0 + 1.88), (0.5, 0.48, 0.5))
    K.cyl(M["bark"], (6.8, -5.5, 0), (6.8, -5.5, 8.5), 0.14, 0.11)
    K.box(M["bark"], (6.8, -5.5, 7.9), (1.8, 0.12, 0.12))
    f = M["fence"]
    for i in range(12):
        if i in (5, 6, 10):
            continue
        hgt = R_.uniform(0.85, 1.15)
        K.box(f, (-13.0 + i * 0.5, -6.0, hgt / 2), (0.09, 0.03, hgt), rot=(0, R_.uniform(-6, 6), 0))
    K.span(f, (-13.1, -6.04, 0.75), (-7.4, -5.98, 0.83))
    K.box(f, (-9.4, -6.0, 0.35), (2.2, 0.04, 0.08), rot=(0, 12, 0))
    K.box(M["metal"], (0.85, -0.05, 2.4), (0.16, 0.1, 0.12))  # rumah lampu dinding teras
    K.finish()
    TK = _RTKit("RT_Pohon", env)
    for i, (x, y, h) in enumerate([(-8.5, -0.5, 7.5), (-12.5, 5.5, 9.0), (8.5, 2.5, 8.0), (12.0, -2.0, 7.0), (-6.5, 11.0, 10.0),
                                   (3.5, 13.5, 11.0), (14.5, 9.0, 9.5), (-17.0, -1.5, 8.5), (-19.0, 12.0, 10.0), (-4.0, -14.0, 6.0)]):
        _rt_pohon(TK, M["bark"], (x, y, 0), h, 100 + i, depth=4, lean=R_.uniform(-0.12, 0.12))
    for i in range(34):
        ang, dist = math.radians(R_.uniform(15, 165)), R_.uniform(24, 42)
        _rt_pohon(TK, M["bark"], (math.cos(ang) * dist * 1.2, math.sin(ang) * dist, 0), R_.uniform(9, 15), 300 + i, depth=3)
    TK.finish()
    GK = _RTKit("RT_Rumput", env)
    gm = _rt_mat_grass()
    n = 0
    while n < int(o.get("rumput", 650)):
        x, y = R_.uniform(-16, 16), R_.uniform(-16, 12)
        if (-5.3 < x < 5.3 and -2.6 < y < 7.4) or (abs(x) < 1.1 and y < -2.4):
            continue
        n += 1
        h = R_.uniform(0.18, 0.5)
        for _k in range(3):
            a_ = math.radians(R_.uniform(0, 180))
            dx, dy = math.cos(a_) * 0.06, math.sin(a_) * 0.06
            lean = Vector((R_.uniform(-0.08, 0.08), R_.uniform(-0.08, 0.08), 0))
            GK.poly(gm, [(x - dx, y - dy, 0), (x + dx, y + dy, 0), tuple(Vector((x, y, h)) + lean)])
    GK.finish()
    # practical bertag (diatur preset: porch / interior) + bohlam yang ikut menyala/padam
    kol = koleksi("Cahaya")
    _rt_bohlam("RT_Bohlam_Teras", "porch", (0.85, -0.14, 2.33), 0.045, 2700, 12.0, env)
    lt = lampu("lampu_teras", "POINT", (0.85, -0.22, 2.33), HL.PRACTICAL_DEFAULTS["porch"]["power"], "2700K", 0.05, peran="praktis")
    lt["hl_practical"], lt["hl_base_power"] = "porch", HL.PRACTICAL_DEFAULTS["porch"]["power"]
    _rt_bohlam("RT_Bohlam_Lorong", "interior", (0.45, 2.6, 2.94), 0.04, 2400, 20.0, env)
    ll = lampu("lampu_lorong", "POINT", (0.45, 2.6, 2.9), HL.PRACTICAL_DEFAULTS["interior"]["power"], "2400K", 0.04, peran="praktis")
    ll["hl_practical"], ll["hl_base_power"] = "interior", HL.PRACTICAL_DEFAULTS["interior"]["power"]
    li = bpy.data.lights.new("RT_Portal_Belakang", "AREA")
    li.shape = "RECTANGLE"; li.size, li.size_y = 1.1, 1.3
    li.cycles.is_portal = True
    po = bpy.data.objects.new("RT_Portal_Belakang", li)
    kol.objects.link(po)
    po.location, po.rotation_euler = (0.55, 7.05, 1.85), (math.radians(-90), 0, 0)
    po["hl_portal"] = True
    tempat = {"teras": (-1.0, -1.35, W0), "teras_kanan": (1.6, -1.3, W0), "pintu": (0.0, -0.45, W0), "ambang": (0.0, 0.35, W0),
              "lorong": (0.4, 3.0, W0), "ujung_lorong": (0.5, 5.6, W0), "tangga": (0.0, -3.7, 0.0), "halaman": (-1.5, -6.5, 0.0),
              "halaman_kanan": (3.5, -5.0, 0.0), "pagar": (-9.0, -6.7, 0.0), "pohon": (-8.0, -2.0, 0.0), "tiang": (6.3, -6.0, 0.0),
              "tengah": (-0.5, -1.3, W0)}
    return {"tempat": tempat, "batas": (-60, 60, -60, 60, 0.12, 25), "batas_kabut": (-45, 45, -45, 45, 0, 14),
            "establishing": {"posisi": (-5.4, -8.6, 1.3), "target": (-1.2, -0.6, 1.75), "lensa": 27},
            "lantai": "kayu", "suasana": "NIGHT", "dalam": False, "fokus_debu": (-0.6, -1.2, 1.5), "ukuran_debu": (8, 6, 3),
            "jarak_pandang": 400}


SET["rumah_tua"] = set_rumah_tua
