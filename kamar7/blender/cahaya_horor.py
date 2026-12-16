"""
HORROR CINEMATIC LIGHTING SYSTEM  ·  Blender Cycles  ·  v1.0
=================================================================
Six switchable, independently adjustable lighting presets for realistic
cinematic horror environments:

    EARLY_MORNING · MIDDAY · SUNSET · NIGHT · RAINY · VOLUMETRIC_FOG

Tested on Blender 5.3 (bpy). Written to also run on Blender 4.2+.

HOW TO USE
----------
A) Blender UI (Scripting workspace → Text Editor → Open → Run Script):
   A panel appears in  3D View › Sidebar (N) › "Horror Light".
   Pick a preset, set the Subject object, press "Apply Preset".
   Fog density / exposure / light multipliers are sliders in the same panel.

B) Python / headless:
       import horror_lighting as hl
       hl.apply_preset("NIGHT", subject="RIO.akar")       # build + switch
       hl.set_fog(density=0.05)                           # heavy fog
       hl.set_render_quality(final=True)                  # 256 samples
       bpy.ops.render.render(write_still=True)

WHAT EACH PRESET BUILDS (all inside the collection "HL_Lighting", wiped on every switch)
   • Sun (key, or moon direction)          • World shader (sky gradient + camera-only boost)
   • Rig lights placed RELATIVE to subject & camera (key / fill / rim, three-point when useful)
   • Practicals: your own lamps tagged with  obj["hl_practical"] = "porch" | "interior" | "flashlight" | ...
   • Fog volume (bounded cube, ground-hugging, noise broken, density on a slider)
   • Rain streaks + a light-linked backlight that only lights the rain
   • Wet ground: any material node labelled "HL_Wetness" / "HL_WetRoughness" is driven

SCENE SCALE
   Everything is authored in METERS and converted with UNITS_PER_METER:
       None  -> auto from Scene › Units › Unit Scale (1 BU = 1 m by default)
       3.571 -> Roblox import where 1 BU = 1 stud (1 stud ≈ 0.28 m)
       100   -> scenes modelled in centimeters
   Light distances & sizes scale by k, point/spot/area power by k², fog density by 1/k.
   Sun strength and world strength are scale-independent.

SUN UNITS
   The brief lists real-world irradiance (350–1000 W/m²). Blender's Sun lamp at
   exposure 0 expects artist units (~1–5). SUN_IRRADIANCE_TO_BLENDER = 1/250 keeps
   the ratios between presets: Midday 950 → 3.8, Morning 420 → 1.68, Sunset 300 → 1.2.
   Set it to 1.0 to use the literal numbers (then lower exposure by about −8 EV).
"""

import math
import random

import bpy
from mathutils import Vector

# ════════════════════════════════════════════════════════════════════════
# 0. UNITS & GLOBAL SETTINGS
# ════════════════════════════════════════════════════════════════════════
UNITS_PER_METER = None              # None = auto (Scene Unit Scale). Roblox studs: 3.571
SUN_IRRADIANCE_TO_BLENDER = 1 / 250  # brief's W/m² → Blender Sun Strength

GLOBAL = {
    "engine": "CYCLES",
    "device": "GPU",                 # falls back to CPU when no GPU is found
    "samples_preview": 128,          # "Render Samples"
    "samples_final": 256,            # "Final Render Samples"
    "viewport_samples": 32,
    "denoiser": "OPENIMAGEDENOISE",
    "adaptive_threshold": 0.02,
    "max_bounces": 8,                # Light Paths › Total
    "diffuse_bounces": 4,
    "glossy_bounces": 4,
    "transmission_bounces": 8,
    "volume_bounces": 1,             # keep fog cheap
    "transparent_bounces": 16,       # rain streaks overlap
    "clamp_indirect": 10.0,          # kills fireflies without flattening light
    "view_transform": "AgX",
    "look": "Medium High Contrast",
    "exposure": 0.0,
    "gamma": 1.0,
    "volume_step_rate": 2.0,         # biased ray-marching: 1 = finer/slower, 4 = faster
}

PALETTE = {
    "EARLY_MORNING": "#FFE2B8",
    "MIDDAY": "#FFFFFF",
    "SUNSET": "#FFAB70",
    "NIGHT": "#8299C2",
    "RAINY": "#A9BDCD",
    "VOLUMETRIC_FOG": "#8994A5",
}


FOG_LIGHT = 0.01   # Principled Volume density per meter, light fog
FOG_ALBEDO = 0.92  # fog droplets barely absorb: the hex gives the HUE, brightest channel is scaled to this.
#                    Set None to use the hex literally (fog then absorbs ~70% and darkens the frame).
FOG_HEAVY = 0.05   # heavy fog

# ════════════════════════════════════════════════════════════════════════
# 1. PRESETS
#    Angles: azimuth is measured around the SUBJECT, relative to the CAMERA:
#      0 = light sits on the camera side (front light), +90 = frame right,
#      -90 = frame left, 180 = straight behind the subject (back/rim light).
#    elevation = degrees above the horizon.
#    Rig light brightness is given as irradiance at the subject (W/m², same
#    scale as Sun Strength), so ratios stay correct at any distance or scale.
# ════════════════════════════════════════════════════════════════════════
PRESETS = {
    "EARLY_MORNING": {
        "label": "Early Morning",
        "exposure": 0.0,
        "sun": {"irradiance": 420, "angle": 0.8, "elevation": 14, "azimuth": 72, "color": PALETTE["EARLY_MORNING"]},
        "world": {"strength": 0.2, "zenith": "#6F8CB8", "horizon": "#D9D0C4", "ground": "#4A443C", "camera_boost": 2.5},
        "lights": [
            {"name": "Fill_SkyBounce", "role": "fill", "type": "AREA", "azimuth": -55, "elevation": 30, "distance": 6.0,
             "size": 3.0, "irradiance": 0.12, "color": "#A9BCD8",
             "why": "cold skylight from the open side of the yard"},
        ],
        "practicals": {"porch": 0.0, "interior": 0.0, "flashlight": 0.0},
        "fog": {"enabled": True, "density": 0.006, "anisotropy": 0.6, "color": "#E6DED2", "height": 4.0},
        "wet": {"amount": 0.2, "roughness": 0.25},
        "rain": None,
        "portals": True,
    },
    "MIDDAY": {
        "label": "Midday",
        "exposure": 0.0,
        "sun": {"irradiance": 950, "angle": 0.526, "elevation": 68, "azimuth": 62, "color": PALETTE["MIDDAY"]},
        "world": {"strength": 0.3, "zenith": "#5E86C2", "horizon": "#CBD5DF", "ground": "#5A5246", "camera_boost": 2.0},
        "lights": [],  # bounce light comes from Cycles GI: hard sun, honest shadows, dark interiors
        "practicals": {"porch": 0.0, "interior": 0.0, "flashlight": 0.0},
        "fog": {"enabled": False, "density": 0.0, "anisotropy": 0.5, "color": "#DDE3EA", "height": 6.0},
        "wet": {"amount": 0.0, "roughness": 0.25},
        "rain": None,
        "portals": True,
    },
    "SUNSET": {
        "label": "Sunset / Late Afternoon",
        "exposure": 0.5,   # golden hour is ~2–3 stops under midday; +0.5 EV keeps the facade readable
        "sun": {"irradiance": 400, "angle": 1.5, "elevation": 8, "azimuth": -25, "color": PALETTE["SUNSET"]},
        "world": {"strength": 0.15, "zenith": "#3E5A8C", "horizon": "#E39A68", "ground": "#3A2E28", "camera_boost": 3.0},
        "lights": [
            {"name": "Fill_BlueSky", "role": "fill", "type": "AREA", "azimuth": 60, "elevation": 25, "distance": 6.0,
             "size": 4.0, "irradiance": 0.1, "color": "#7F9CCB",
             "why": "blue sky opposite the sun = cool shadows"},
        ],
        "practicals": {"porch": 1.0, "interior": 0.5, "flashlight": 0.0},
        "fog": {"enabled": True, "density": 0.004, "anisotropy": 0.7, "color": "#F2C9A4", "height": 5.0},
        "wet": {"amount": 0.0, "roughness": 0.25},
        "rain": None,
        "portals": True,
    },
    "NIGHT": {
        "label": "Night",
        "exposure": -0.5,  # brief: -0.5 to -1.5
        # brief: 0.001–0.01 "if used". Kept as the moon's direction cue only; the area light below is the real moonlight.
        "sun": {"strength": 0.005, "angle": 0.526, "elevation": 30, "azimuth": -35, "color": PALETTE["NIGHT"]},
        "world": {"strength": 0.02, "zenith": "#1B2638", "horizon": "#34415B", "ground": "#0A0B0D", "camera_boost": 20.0},
        "lights": [
            {"name": "Key_Moon", "role": "key", "type": "AREA", "azimuth": -35, "elevation": 30, "distance": 25.0,
             "size": 6.0, "irradiance": 1.6, "color": PALETTE["NIGHT"],
             "why": "large soft moon disc from frame-left: cold raking light, warm practicals on the right"},
            {"name": "Fill_MoonBounce", "role": "fill", "type": "AREA", "azimuth": 35, "elevation": 20, "distance": 6.0,
             "size": 2.0, "irradiance": 0.1, "color": PALETTE["NIGHT"],
             "why": "moonlight bouncing off the yard: keeps shadows from crushing"},
            {"name": "Rim_DoorSpill", "role": "rim", "type": "AREA", "azimuth": 115, "elevation": 20, "distance": 2.2,
             "size": 0.6, "irradiance": 1.5, "kelvin": 2700, "link_subject": True,
             "why": "warm spill from the open doorway, lights only the character"},
        ],
        "practicals": {"porch": 1.0, "interior": 1.0, "flashlight": 1.0},
        "fog": {"enabled": True, "density": 0.004, "anisotropy": 0.65, "color": "#6E7C93", "height": 3.0},
        "wet": {"amount": 0.35, "roughness": 0.2},
        "rain": None,
        "portals": False,
    },
    "RAINY": {
        "label": "Rainy Weather",
        "exposure": -0.2,
        "sun": {"irradiance": 180, "angle": 2.0, "elevation": 40, "azimuth": 40, "color": PALETTE["RAINY"]},
        "world": {"strength": 0.25, "zenith": "#7D8B99", "horizon": "#A9B6C2", "ground": "#3A3D40", "camera_boost": 1.6},
        "lights": [
            {"name": "Key_OvercastSky", "role": "key", "type": "AREA", "azimuth": 15, "elevation": 55, "distance": 12.0,
             "size": 20.0, "irradiance": 1.6, "color": PALETTE["RAINY"],
             "why": "the whole overcast sky: soft top light, soft shadows"},
        ],
        "practicals": {"porch": 1.0, "interior": 0.7, "flashlight": 1.0},
        "fog": {"enabled": True, "density": 0.008, "anisotropy": 0.5, "color": "#9AA9B8", "height": 6.0},
        "wet": {"amount": 1.0, "roughness": 0.12},  # brief: 0.08–0.25
        "rain": {"count": 3000, "near": 1.6, "far": 16.0, "length": (0.35, 0.6), "width": 0.006, "wind_deg": 8,
                 "backlight_power": 400.0, "backlight_kelvin": 3200},
        "portals": True,
    },
    "VOLUMETRIC_FOG": {
        "label": "Volumetric Fog / Heavy Fog",
        "exposure": 0.0,
        "sun": {"irradiance": 300, "angle": 1.0, "elevation": 18, "azimuth": -112, "color": "#E9E4DA"},
        "world": {"strength": 0.25, "zenith": "#8994A5", "horizon": "#A7B0BC", "ground": "#44484E", "camera_boost": 1.5},
        "lights": [],
        "practicals": {"porch": 1.0, "interior": 1.0, "flashlight": 1.0},
        "fog": {"enabled": True, "density": FOG_HEAVY, "anisotropy": 0.6, "color": PALETTE["VOLUMETRIC_FOG"], "height": 7.0},
        "wet": {"amount": 0.3, "roughness": 0.2},
        "rain": None,
        "portals": True,
    },
}

# Default strength of every practical role (watts at 1 m scale). Presets multiply these (0 = off).
PRACTICAL_DEFAULTS = {
    "porch": {"power": 35.0, "kelvin": 2700},
    "interior": {"power": 40.0, "kelvin": 2400},
    "flashlight": {"power": 18.0, "kelvin": 5200, "spot_deg": 38.0, "blend": 0.2},
    "street": {"power": 250.0, "kelvin": 3000},
    "ceiling": {"power": 60.0, "kelvin": 3000},
    "hallway": {"power": 40.0, "kelvin": 2800},
    "window": {"power": 80.0, "kelvin": 6500},
    "emergency": {"power": 30.0, "kelvin": 1900},
}

COLLECTION = "HL_Lighting"
RAIN_COLLECTION = "HL_Rain"


# ════════════════════════════════════════════════════════════════════════
# 2. HELPERS
# ════════════════════════════════════════════════════════════════════════
def _k(scene=None):
    """Blender units per meter."""
    if UNITS_PER_METER:
        return float(UNITS_PER_METER)
    scene = scene or bpy.context.scene
    s = scene.unit_settings.scale_length or 1.0
    return 1.0 / s


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255.0) for i in (0, 2, 4))


def hex_rgba(h):
    return (*hex_rgb(h), 1.0)


def kelvin_rgb(k):
    """Blackbody approximation (Tanner Helland), returned as linear RGB normalised to max 1."""
    t = k / 100.0
    r = 255 if t <= 66 else 329.698727446 * ((t - 60) ** -0.1332047592)
    g = 99.4708025861 * math.log(t) - 161.1195681661 if t <= 66 else 288.1221695283 * ((t - 60) ** -0.0755148492)
    b = 255 if t >= 66 else (0 if t <= 19 else 138.5177312231 * math.log(t - 10) - 305.0447927307)
    rgb = [min(max(v, 0), 255) / 255.0 for v in (r, g, b)]
    lin = [srgb_to_linear(v) for v in rgb]
    m = max(lin)
    return tuple(v / m for v in lin)


def _collection(name, parent=None):
    coll = bpy.data.collections.get(name)
    if coll is None:
        coll = bpy.data.collections.new(name)
    parent = parent or bpy.context.scene.collection
    if coll.name not in [c.name for c in parent.children]:
        parent.children.link(coll)
    return coll


def _wipe_collection(name):
    coll = bpy.data.collections.get(name)
    if not coll:
        return
    for ob in list(coll.objects):
        data = ob.data
        bpy.data.objects.remove(ob, do_unlink=True)
        if data is not None and data.users == 0:
            if isinstance(data, bpy.types.Light):
                bpy.data.lights.remove(data)
            elif isinstance(data, bpy.types.Mesh):
                bpy.data.meshes.remove(data)


def _bbox_center(ob):
    """World-space center of an object and all its children (mesh bounds)."""
    pts = []
    for o in [ob] + list(ob.children_recursive):
        if o.type == "MESH":
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    if not pts:
        return ob.matrix_world.translation.copy()
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return (lo + hi) / 2


def subject_point(subject=None, scene=None):
    scene = scene or bpy.context.scene
    if isinstance(subject, (tuple, list, Vector)):
        return Vector(subject)
    name = subject or scene.get("hl_subject", "")
    ob = bpy.data.objects.get(name) if name else None
    if ob:
        return _bbox_center(ob)
    return scene.cursor.location.copy()


VIEW_DIR = None  # optional fixed horizontal view direction (Vector). Used by animation engines whose camera moves.


def _camera_basis(scene, target):
    cam = scene.camera
    if VIEW_DIR is not None:
        f = Vector((VIEW_DIR[0], VIEW_DIR[1], 0.0)).normalized()
        loc = target - f * 8.0
        return f, f.cross(Vector((0, 0, 1))).normalized(), loc
    if cam is None:
        return Vector((0, -1, 0)), Vector((1, 0, 0)), target + Vector((0, -8, 1.6))
    loc = cam.matrix_world.translation.copy()
    f = target - loc
    f.z = 0
    if f.length < 1e-6:
        f = Vector((0, 1, 0))
    f.normalize()
    right = f.cross(Vector((0, 0, 1))).normalized()
    return f, right, loc


def direction(azimuth, elevation, scene, target):
    """Unit vector from the subject toward the light, using camera-relative azimuth."""
    f, _, _ = _camera_basis(scene, target)
    v0 = -f  # toward camera
    a = math.radians(azimuth)
    hx = v0.x * math.cos(a) - v0.y * math.sin(a)
    hy = v0.x * math.sin(a) + v0.y * math.cos(a)
    e = math.radians(elevation)
    return Vector((hx * math.cos(e), hy * math.cos(e), math.sin(e))).normalized()


def _aim(ob, toward_light_dir):
    """Lights shine along their local -Z: point +Z back toward the light direction."""
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = toward_light_dir.to_track_quat("Z", "Y")


def power_from_irradiance(light_type, irradiance, distance_m, k):
    """Watts that give `irradiance` (W/m²) at `distance_m`, corrected for scene scale k."""
    d = distance_m * k
    if light_type == "AREA":
        return irradiance * math.pi * d * d
    return irradiance * 4.0 * math.pi * d * d  # point & spot


def _set_light_color(light, color=None, kelvin=None):
    if kelvin and hasattr(light, "use_temperature"):
        light.use_temperature = True
        light.temperature = float(kelvin)
        light.color = (1, 1, 1)
    elif kelvin:
        light.color = kelvin_rgb(kelvin)
    elif color:
        if hasattr(light, "use_temperature"):
            light.use_temperature = False
        light.color = hex_rgb(color)


def _new_light(name, ltype, coll):
    data = bpy.data.lights.new(name, ltype)
    ob = bpy.data.objects.new(name, data)
    coll.objects.link(ob)
    return ob


# ════════════════════════════════════════════════════════════════════════
# 3. RENDER & COLOR MANAGEMENT
# ════════════════════════════════════════════════════════════════════════
def _enable_gpu():
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
    except Exception:
        return False
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type != "CPU"]
            if gpus:
                for d in prefs.devices:
                    d.use = d.type != "CPU"
                return True
        except Exception:
            continue
    return False


def setup_render(scene=None, final=False):
    scene = scene or bpy.context.scene
    g = GLOBAL
    scene.render.engine = g["engine"]
    cy = scene.cycles
    cy.device = "GPU" if (g["device"] == "GPU" and _enable_gpu()) else "CPU"
    cy.samples = g["samples_final"] if final else g["samples_preview"]
    cy.preview_samples = g["viewport_samples"]
    cy.use_adaptive_sampling = True
    cy.adaptive_threshold = g["adaptive_threshold"]
    cy.use_denoising = True
    cy.denoiser = g["denoiser"]
    cy.use_preview_denoising = True
    cy.max_bounces = g["max_bounces"]
    cy.diffuse_bounces = g["diffuse_bounces"]
    cy.glossy_bounces = g["glossy_bounces"]
    cy.transmission_bounces = g["transmission_bounces"]
    cy.volume_bounces = g["volume_bounces"]
    cy.transparent_max_bounces = g["transparent_bounces"]
    cy.sample_clamp_indirect = g["clamp_indirect"]
    cy.caustics_reflective = False
    cy.caustics_refractive = False
    if hasattr(cy, "volume_biased"):
        cy.volume_biased = True
    cy.volume_step_rate = g["volume_step_rate"]
    cy.volume_max_steps = 256
    scene.render.use_persistent_data = True
    return cy.device


def set_render_quality(final=True, scene=None):
    scene = scene or bpy.context.scene
    scene.cycles.samples = GLOBAL["samples_final"] if final else GLOBAL["samples_preview"]


def setup_color_management(scene=None, exposure=None, look=None):
    scene = scene or bpy.context.scene
    vs = scene.view_settings
    scene.display_settings.display_device = "sRGB"
    vs.view_transform = GLOBAL["view_transform"]
    look = look or GLOBAL["look"]
    for name in (f"AgX - {look}", look, "AgX - Medium High Contrast", "Medium High Contrast"):
        try:
            vs.look = name
            break
        except TypeError:
            continue
    vs.exposure = GLOBAL["exposure"] if exposure is None else exposure
    vs.gamma = GLOBAL["gamma"]


# ════════════════════════════════════════════════════════════════════════
# 4. WORLD SHADER
#    Texture Coordinate(Generated = view dir) → Separate XYZ(Z) → Map Range(-0.05..0.6)
#    → Color Ramp(ground · horizon · zenith) → Background(strength)
#    Light Path.Is Camera Ray → Mix Shader: camera sees the sky × camera_boost,
#    while the scene is lit at the true world strength from the brief.
# ════════════════════════════════════════════════════════════════════════
def build_world(scene, w):
    world = scene.world or bpy.data.worlds.new("HL_World")
    scene.world = world
    world.name = "HL_World"
    if hasattr(world, "use_nodes") and not world.use_nodes:
        world.use_nodes = True
    nt = world.node_tree
    nt.nodes.clear()
    n = nt.nodes
    tc = n.new("ShaderNodeTexCoord"); tc.location = (-1000, 0)
    sep = n.new("ShaderNodeSeparateXYZ"); sep.location = (-820, 0)
    mr = n.new("ShaderNodeMapRange"); mr.location = (-640, 0)
    mr.inputs["From Min"].default_value = -0.05
    mr.inputs["From Max"].default_value = 0.6
    ramp = n.new("ShaderNodeValToRGB"); ramp.location = (-440, 0); ramp.label = "HL_SkyGradient"
    el = ramp.color_ramp.elements
    el[0].position, el[0].color = 0.0, hex_rgba(w["ground"])
    el[1].position, el[1].color = 1.0, hex_rgba(w["zenith"])
    mid = el.new(0.1); mid.color = hex_rgba(w["horizon"])
    bg = n.new("ShaderNodeBackground"); bg.location = (-120, 80); bg.label = "HL_WorldLight"
    bg.inputs["Strength"].default_value = w["strength"]
    bg_cam = n.new("ShaderNodeBackground"); bg_cam.location = (-120, -80); bg_cam.label = "HL_SkyVisible"
    bg_cam.inputs["Strength"].default_value = w["strength"] * w.get("camera_boost", 1.0)
    lp = n.new("ShaderNodeLightPath"); lp.location = (-120, 300)
    mix = n.new("ShaderNodeMixShader"); mix.location = (120, 0)
    out = n.new("ShaderNodeOutputWorld"); out.location = (320, 0)
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], mr.inputs["Value"])
    nt.links.new(mr.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(ramp.outputs["Color"], bg_cam.inputs["Color"])
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg.outputs[0], mix.inputs[1])
    nt.links.new(bg_cam.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return world


# ════════════════════════════════════════════════════════════════════════
# 5. SUN, RIG LIGHTS, PRACTICALS
# ════════════════════════════════════════════════════════════════════════
def build_sun(scene, coll, s, target):
    ob = _new_light("HL_Sun", "SUN", coll)
    strength = s["strength"] if "strength" in s else s["irradiance"] * SUN_IRRADIANCE_TO_BLENDER
    ob.data.energy = strength
    ob.data.angle = math.radians(s["angle"])
    _set_light_color(ob.data, color=s.get("color"), kelvin=s.get("kelvin"))
    d = direction(s["azimuth"], s["elevation"], scene, target)
    ob.location = target + d * 30.0 * _k(scene)
    _aim(ob, d)
    ob["hl_role"] = "key/sun"
    return ob


def build_rig_light(scene, coll, L, target, subject_coll=None):
    k = _k(scene)
    ob = _new_light("HL_" + L["name"], L["type"], coll)
    d = direction(L["azimuth"], L["elevation"], scene, target)
    ob.location = target + d * L["distance"] * k
    _aim(ob, d)
    li = ob.data
    if L["type"] == "AREA":
        li.shape = "SQUARE"
        li.size = L.get("size", 1.0) * k
    else:
        li.shadow_soft_size = L.get("radius", 0.1) * k
    li.energy = power_from_irradiance(L["type"], L["irradiance"], L["distance"], k)
    _set_light_color(li, color=L.get("color"), kelvin=L.get("kelvin"))
    ob.visible_camera = False
    ob["hl_role"] = L["role"]
    ob["hl_why"] = L.get("why", "")
    if L.get("link_subject") and subject_coll is not None:
        ob.light_linking.receiver_collection = subject_coll
    return ob


def set_practicals(levels, multiplier=1.0):
    """Turn tagged lamps on/off. Tag lights with obj["hl_practical"] = role,
    and bulb meshes with obj["hl_emitter"] = role (their Emission strength follows)."""
    for ob in bpy.data.objects:
        role = ob.get("hl_practical")
        if role and ob.type == "LIGHT":
            base = ob.get("hl_base_power", PRACTICAL_DEFAULTS.get(role, {}).get("power", 50.0))
            ob["hl_base_power"] = base
            lvl = levels.get(role, 0.0) * multiplier
            ob.data.energy = base * lvl
            ob.hide_render = lvl <= 0
            ob.hide_viewport = lvl <= 0
        erole = ob.get("hl_emitter")
        if erole and ob.type == "MESH":
            lvl = levels.get(erole, 0.0) * multiplier
            for slot in ob.material_slots:
                m = slot.material
                if not (m and m.node_tree):
                    continue
                for node in m.node_tree.nodes:
                    if node.type == "EMISSION" or node.label == "HL_Emitter":
                        inp = node.inputs["Strength"]
                        if "hl_base_emission" not in m:
                            m["hl_base_emission"] = float(inp.default_value)
                        inp.default_value = m["hl_base_emission"] * lvl


def set_portals(enabled):
    for ob in bpy.data.objects:
        if ob.get("hl_portal") and ob.type == "LIGHT":
            ob.hide_render = not enabled
            ob.hide_viewport = not enabled


# ════════════════════════════════════════════════════════════════════════
# 6. VOLUMETRIC FOG  (Principled Volume in a bounded cube, not in the World)
#    Density = slider × noise(0.6..1.4) × height falloff  → natural, ground-hugging fog
#    Scene custom properties drive it (no Python drivers needed):
#        scene["hl_fog_density"], scene["hl_fog_anisotropy"]
# ════════════════════════════════════════════════════════════════════════
def fog_albedo_color(hex_color):
    """Principled Volume 'Color' is the scattering albedo. Keep the palette hue, set brightness to FOG_ALBEDO."""
    c = hex_rgb(hex_color)
    if FOG_ALBEDO:
        m = max(c) or 1.0
        c = tuple(v / m * FOG_ALBEDO for v in c)
    return (*c, 1.0)


def _drive(socket, scene, prop):
    fc = socket.driver_add("default_value")
    drv = fc.driver
    drv.type = "AVERAGE"
    var = drv.variables.new()
    var.name = "v"
    var.type = "SINGLE_PROP"
    var.targets[0].id_type = "SCENE"
    var.targets[0].id = scene
    var.targets[0].data_path = f'["{prop}"]'


def build_fog(scene, coll, fog, target, size_m=(60.0, 60.0)):
    k = _k(scene)
    height = fog.get("height", 6.0)
    me = bpy.data.meshes.new("HL_FogVolume")
    ob = bpy.data.objects.new("HL_FogVolume", me)
    coll.objects.link(ob)
    sx, sy, sz = size_m[0] * k, size_m[1] * k, (height * 2.0) * k
    verts = [(x, y, z) for x in (-sx / 2, sx / 2) for y in (-sy / 2, sy / 2) for z in (0, sz)]
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me.from_pydata(verts, [], faces)
    ground_z = float(scene.get("hl_ground_z", 0.0)) * k  # set scene["hl_ground_z"] (meters) if your floor isn't at 0
    ob.location = (target.x, target.y, ground_z - 0.2 * k)
    ob.visible_shadow = False
    ob["hl_role"] = "fog"

    scene["hl_fog_density"] = float(fog["density"]) / k
    scene["hl_fog_anisotropy"] = float(fog["anisotropy"])

    mat = bpy.data.materials.new("HL_Fog")
    if hasattr(mat, "use_nodes") and not mat.use_nodes:
        mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    n = nt.nodes
    tc = n.new("ShaderNodeTexCoord"); tc.location = (-1100, 0)
    noise = n.new("ShaderNodeTexNoise"); noise.location = (-880, 120)
    noise.inputs["Scale"].default_value = 0.08 / k
    noise.inputs["Detail"].default_value = 3.0
    nmr = n.new("ShaderNodeMapRange"); nmr.location = (-680, 120)
    nmr.inputs["To Min"].default_value = 0.6
    nmr.inputs["To Max"].default_value = 1.4
    sep = n.new("ShaderNodeSeparateXYZ"); sep.location = (-880, -120)
    hmr = n.new("ShaderNodeMapRange"); hmr.location = (-680, -120); hmr.label = "HL_FogHeight"
    hmr.inputs["From Min"].default_value = 0.0
    hmr.inputs["From Max"].default_value = height * k
    hmr.inputs["To Min"].default_value = 1.0
    hmr.inputs["To Max"].default_value = 0.25
    dens = n.new("ShaderNodeValue"); dens.location = (-680, -340); dens.label = "HL_FogDensity"
    m1 = n.new("ShaderNodeMath"); m1.operation = "MULTIPLY"; m1.location = (-460, 60)
    m2 = n.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; m2.location = (-280, 0)
    anis = n.new("ShaderNodeValue"); anis.location = (-280, -220); anis.label = "HL_FogAnisotropy"
    vol = n.new("ShaderNodeVolumePrincipled"); vol.location = (-60, 0)
    vol.inputs["Color"].default_value = fog_albedo_color(fog["color"])
    vol.inputs["Emission Strength"].default_value = 0.0
    out = n.new("ShaderNodeOutputMaterial"); out.location = (220, 0)
    L = nt.links.new
    L(tc.outputs["Object"], noise.inputs["Vector"])
    L(noise.outputs["Fac"], nmr.inputs["Value"])
    L(tc.outputs["Object"], sep.inputs[0])
    L(sep.outputs["Z"], hmr.inputs["Value"])
    L(nmr.outputs["Result"], m1.inputs[0])
    L(hmr.outputs["Result"], m1.inputs[1])
    L(m1.outputs[0], m2.inputs[0])
    L(dens.outputs[0], m2.inputs[1])
    L(m2.outputs[0], vol.inputs["Density"])
    L(anis.outputs[0], vol.inputs["Anisotropy"])
    L(vol.outputs["Volume"], out.inputs["Volume"])
    _drive(dens.outputs[0], scene, "hl_fog_density")
    _drive(anis.outputs[0], scene, "hl_fog_anisotropy")
    dens.outputs[0].default_value = scene["hl_fog_density"]
    anis.outputs[0].default_value = scene["hl_fog_anisotropy"]
    me.materials.append(mat)
    return ob


def set_fog(density=None, anisotropy=None, color=None, enabled=None, scene=None):
    """Adjust fog independently of the preset. density is per METER (0.01 light … 0.05 heavy)."""
    scene = scene or bpy.context.scene
    k = _k(scene)
    ob = bpy.data.objects.get("HL_FogVolume")
    if density is not None:
        scene["hl_fog_density"] = float(density) / k
    if anisotropy is not None:
        scene["hl_fog_anisotropy"] = float(anisotropy)
    if ob:
        mat = ob.data.materials[0]
        for node in mat.node_tree.nodes:
            if node.label == "HL_FogDensity":
                node.outputs[0].default_value = scene["hl_fog_density"]
            if node.label == "HL_FogAnisotropy":
                node.outputs[0].default_value = scene["hl_fog_anisotropy"]
            if color and node.type == "PRINCIPLED_VOLUME":
                node.inputs["Color"].default_value = fog_albedo_color(color)
        if enabled is not None:
            ob.hide_render = not enabled
            ob.hide_viewport = not enabled


# ════════════════════════════════════════════════════════════════════════
# 7. WET SURFACES  (materials expose Value nodes labelled HL_Wetness / HL_WetRoughness)
# ════════════════════════════════════════════════════════════════════════
def set_wetness(amount, roughness=0.15):
    for m in bpy.data.materials:
        if not m.node_tree:
            continue
        for node in m.node_tree.nodes:
            if node.label == "HL_Wetness":
                node.outputs[0].default_value = amount
            elif node.label == "HL_WetRoughness":
                node.outputs[0].default_value = roughness


def make_wet_ground_material(name="HL_WetGround", dry="#4A3B2E", dry2="#5E5A3A"):
    """Ready-made ground with puddles. Wetness 0 = dry dirt, 1 = soaked with mirror puddles."""
    mat = bpy.data.materials.new(name)
    if hasattr(mat, "use_nodes") and not mat.use_nodes:
        mat.use_nodes = True
    nt = mat.node_tree
    n = nt.nodes
    n.clear()
    tc = n.new("ShaderNodeTexCoord")
    nz = n.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 0.6; nz.inputs["Detail"].default_value = 8
    mix_c = n.new("ShaderNodeMix"); mix_c.data_type = "RGBA"
    mix_c.inputs[6].default_value = hex_rgba(dry); mix_c.inputs[7].default_value = hex_rgba(dry2)
    pud = n.new("ShaderNodeTexNoise"); pud.inputs["Scale"].default_value = 0.35; pud.inputs["Detail"].default_value = 2
    pr = n.new("ShaderNodeValToRGB")
    pr.color_ramp.elements[0].position = 0.52; pr.color_ramp.elements[1].position = 0.56
    wet = n.new("ShaderNodeValue"); wet.label = "HL_Wetness"; wet.outputs[0].default_value = 0.0
    wr = n.new("ShaderNodeValue"); wr.label = "HL_WetRoughness"; wr.outputs[0].default_value = 0.15
    pm = n.new("ShaderNodeMath"); pm.operation = "MULTIPLY"
    dark = n.new("ShaderNodeMix"); dark.data_type = "RGBA"; dark.blend_type = "MULTIPLY"
    dark.inputs[7].default_value = (0.45, 0.45, 0.45, 1)
    rough = n.new("ShaderNodeMix"); rough.data_type = "FLOAT"
    rough.inputs[2].default_value = 0.9
    bsdf = n.new("ShaderNodePrincipledBSDF")
    out = n.new("ShaderNodeOutputMaterial")
    L = nt.links.new
    L(tc.outputs["Object"], nz.inputs["Vector"]); L(nz.outputs["Fac"], mix_c.inputs[0])
    L(tc.outputs["Object"], pud.inputs["Vector"]); L(pud.outputs["Fac"], pr.inputs["Fac"])
    L(pr.outputs["Color"], pm.inputs[0]); L(wet.outputs[0], pm.inputs[1])
    L(wet.outputs[0], dark.inputs[0]); L(mix_c.outputs[2], dark.inputs[6])
    L(pm.outputs[0], rough.inputs[0]); L(wr.outputs[0], rough.inputs[3])
    L(dark.outputs[2], bsdf.inputs["Base Color"]); L(rough.outputs[0], bsdf.inputs["Roughness"])
    L(bsdf.outputs[0], out.inputs["Surface"])
    return mat


# ════════════════════════════════════════════════════════════════════════
# 8. RAIN  (camera-facing streaks inside the camera frustum + light-linked backlight)
# ════════════════════════════════════════════════════════════════════════
def _rain_material():
    mat = bpy.data.materials.get("HL_RainStreak")
    if mat:
        return mat
    mat = bpy.data.materials.new("HL_RainStreak")
    if hasattr(mat, "use_nodes") and not mat.use_nodes:
        mat.use_nodes = True
    nt = mat.node_tree
    n = nt.nodes
    n.clear()
    tr = n.new("ShaderNodeBsdfTransparent")
    tl = n.new("ShaderNodeBsdfTranslucent"); tl.inputs["Color"].default_value = (0.9, 0.95, 1.0, 1)
    gl = n.new("ShaderNodeBsdfGlossy")
    gl.inputs["Roughness"].default_value = 0.15
    add = n.new("ShaderNodeAddShader")
    mix = n.new("ShaderNodeMixShader"); mix.inputs["Fac"].default_value = 0.35
    out = n.new("ShaderNodeOutputMaterial")
    L = nt.links.new
    L(tl.outputs[0], add.inputs[0]); L(gl.outputs[0], add.inputs[1])
    L(tr.outputs[0], mix.inputs[1]); L(add.outputs[0], mix.inputs[2])
    L(mix.outputs[0], out.inputs["Surface"])
    return mat


def _covered(scene, dg, p, max_hits=6):
    """True when real geometry (not our fog box / rain / lights) is above point p."""
    origin = p.copy()
    for _ in range(max_hits):
        hit, loc, _n, _i, ob, _m = scene.ray_cast(dg, origin, Vector((0, 0, 1)))
        if not hit:
            return False
        if not ob.name.startswith("HL_"):
            return True
        origin = loc + Vector((0, 0, 1e-3))
    return False


def build_rain(scene, coll_parent, r, target, seed=7):
    k = _k(scene)
    rain_coll = _collection(RAIN_COLLECTION, coll_parent)
    _wipe_collection(RAIN_COLLECTION)
    cam = scene.camera
    cm = cam.matrix_world
    loc = cm.translation
    fwd = (cm.to_3x3() @ Vector((0, 0, -1))).normalized()
    right = (cm.to_3x3() @ Vector((1, 0, 0))).normalized()
    up_cam = (cm.to_3x3() @ Vector((0, 1, 0))).normalized()
    ar = scene.render.resolution_x / scene.render.resolution_y
    half_w = math.tan(cam.data.angle / 2) if ar >= 1 else math.tan(cam.data.angle / 2) * ar
    half_h = half_w / ar
    rnd = random.Random(seed)
    wind = math.radians(r.get("wind_deg", 8))
    down = Vector((math.sin(wind), 0, -math.cos(wind)))
    verts, faces = [], []
    dg = bpy.context.evaluated_depsgraph_get()
    ground_z = float(scene.get("hl_ground_z", 0.0)) * k
    tries = 0
    while len(faces) < int(r["count"]) and tries < int(r["count"]) * 4:
        tries += 1
        t = rnd.random() ** 0.8
        d = (r["near"] + (r["far"] - r["near"]) * t) * k
        u = rnd.uniform(-1.15, 1.15) * half_w * d
        v = rnd.uniform(-1.25, 1.25) * half_h * d
        p = loc + fwd * d + right * u + up_cam * v
        if p.z < ground_z:
            continue
        if _covered(scene, dg, p):   # under a roof / porch → no rain here
            continue
        length = rnd.uniform(*r["length"]) * k
        w = r["width"] * k * (1.0 + d / (8.0 * k))
        side = fwd.cross(down).normalized() * (w / 2)
        a = p - down * (length / 2)
        b = p + down * (length / 2)
        base = len(verts)
        verts += [tuple(a - side), tuple(a + side), tuple(b + side), tuple(b - side)]
        faces.append((base, base + 1, base + 2, base + 3))
    me = bpy.data.meshes.new("HL_RainStreaks")
    me.from_pydata(verts, [], faces)
    me.materials.append(_rain_material())
    ob = bpy.data.objects.new("HL_RainStreaks", me)
    rain_coll.objects.link(ob)
    for attr in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_volume_scatter"):
        setattr(ob, attr, False)
    ob["hl_role"] = "rain"
    # Backlight: motivated by the porch lamp / any practical behind the rain, aimed at the camera,
    # light-linked so it lights ONLY the rain (walls and actor stay untouched).
    bl = _new_light("HL_RainBacklight", "SPOT", coll_parent)
    to_cam = (loc - target)
    to_cam.z = 0
    to_cam.normalize()
    porch = [o for o in bpy.data.objects if o.get("hl_practical") in ("porch", "street") and o.type == "LIGHT"]
    if porch:  # sit on the real lamp so the backlight is motivated
        bl.location = porch[0].matrix_world.translation + to_cam * 0.3 * k
    else:
        bl.location = target - to_cam * 1.0 * k + Vector((0, 0, 2.4 * k))
    _aim(bl, (loc - bl.location).normalized())
    bl.data.energy = r["backlight_power"] * k * k
    bl.data.spot_size = math.radians(80)
    bl.data.spot_blend = 0.6
    bl.data.shadow_soft_size = 0.3 * k
    _set_light_color(bl.data, kelvin=r.get("backlight_kelvin", 3200))
    bl.light_linking.receiver_collection = rain_coll
    bl.visible_camera = False
    bl["hl_role"] = "rain backlight"
    return ob


# ════════════════════════════════════════════════════════════════════════
# 9. APPLY PRESET  (switch any time; everything generated is rebuilt)
# ════════════════════════════════════════════════════════════════════════
def apply_preset(name, subject=None, subject_collection=None, final=False, scene=None,
                 fog_density=None, exposure=None, practical_multiplier=1.0, fog_size_m=(90.0, 90.0)):
    scene = scene or bpy.context.scene
    name = name.upper()
    P = PRESETS[name]
    target = subject_point(subject, scene)
    if subject:
        scene["hl_subject"] = subject if isinstance(subject, str) else ""

    setup_render(scene, final=final)
    setup_color_management(scene, exposure=P["exposure"] if exposure is None else exposure, look=P.get("look"))
    build_world(scene, P["world"])

    _wipe_collection(RAIN_COLLECTION)
    _wipe_collection(COLLECTION)
    for m in [m for m in bpy.data.materials if m.name.startswith("HL_Fog") and m.users == 0]:
        bpy.data.materials.remove(m)
    coll = _collection(COLLECTION)

    if subject_collection is None and isinstance(subject, str) and bpy.data.objects.get(subject):
        cols = bpy.data.objects[subject].users_collection
        subject_collection = cols[0] if cols else None
    if isinstance(subject_collection, str):
        subject_collection = bpy.data.collections.get(subject_collection)

    build_sun(scene, coll, P["sun"], target)
    for L in P["lights"]:
        build_rig_light(scene, coll, L, target, subject_collection)
    set_practicals(P["practicals"], practical_multiplier)
    set_portals(P.get("portals", False))
    fog = dict(P["fog"])
    if fog_density is not None:
        fog["density"] = fog_density
        fog["enabled"] = fog_density > 0
    if fog["enabled"] and fog["density"] > 0:
        build_fog(scene, coll, fog, target, fog_size_m)
    else:
        scene["hl_fog_density"] = 0.0
    set_wetness(P["wet"]["amount"], P["wet"]["roughness"])
    if P.get("rain"):
        build_rain(scene, coll, P["rain"], target)
    scene["hl_preset"] = name
    return P


def describe(name):
    """Human-readable summary of a preset in Blender units (for logs / notes)."""
    P = PRESETS[name.upper()]
    s = P["sun"]
    strength = s["strength"] if "strength" in s else s["irradiance"] * SUN_IRRADIANCE_TO_BLENDER
    rows = [f"{P['label']}: sun {strength:.3g} @ {s['elevation']}° elev, angle {s['angle']}°, "
            f"world {P['world']['strength']}, exposure {P['exposure']:+.1f}"]
    for L in P["lights"]:
        rows.append(f"  {L['role']:<4} {L['name']}: {L['type']} {L.get('size', '')} m @ {L['distance']} m, "
                    f"{L['irradiance']} W/m² at subject ({L.get('why', '')})")
    f = P["fog"]
    rows.append(f"  fog {'on' if f['enabled'] else 'off'} density {f['density']} anisotropy {f['anisotropy']} {f['color']}")
    return "\n".join(rows)


# ════════════════════════════════════════════════════════════════════════
# 10. UI PANEL  (View3D › Sidebar › Horror Light)
# ════════════════════════════════════════════════════════════════════════
def _preset_items(self, context):
    return [(k, v["label"], "") for k, v in PRESETS.items()]


def _fog_update(self, context):
    set_fog(density=self.fog_density, anisotropy=self.fog_anisotropy, scene=context.scene)


class HL_Settings(bpy.types.PropertyGroup):
    preset: bpy.props.EnumProperty(name="Preset", items=_preset_items)
    subject: bpy.props.PointerProperty(name="Subject", type=bpy.types.Object)
    final: bpy.props.BoolProperty(name="Final (256 samples)", default=False)
    practicals: bpy.props.FloatProperty(name="Practicals ×", default=1.0, min=0.0, max=5.0)
    fog_density: bpy.props.FloatProperty(name="Fog density /m", default=FOG_LIGHT, min=0.0, max=0.2,
                                         precision=4, update=_fog_update)
    fog_anisotropy: bpy.props.FloatProperty(name="Fog anisotropy", default=0.6, min=-0.95, max=0.95, update=_fog_update)


class HL_OT_apply(bpy.types.Operator):
    bl_idname = "hl.apply_preset"
    bl_label = "Apply Preset"
    bl_options = {"REGISTER", "UNDO"}

    def execute(self, context):
        s = context.scene.hl_settings
        apply_preset(s.preset, subject=s.subject.name if s.subject else None, final=s.final,
                     practical_multiplier=s.practicals)
        P = PRESETS[s.preset]
        s["fog_density"] = P["fog"]["density"]
        s["fog_anisotropy"] = P["fog"]["anisotropy"]
        self.report({"INFO"}, f"Horror Light: {P['label']}")
        return {"FINISHED"}


class HL_PT_panel(bpy.types.Panel):
    bl_label = "Horror Light"
    bl_space_type = "VIEW_3D"
    bl_region_type = "UI"
    bl_category = "Horror Light"

    def draw(self, context):
        s = context.scene.hl_settings
        col = self.layout.column(align=True)
        col.prop(s, "preset")
        col.prop(s, "subject")
        col.prop(s, "practicals")
        col.prop(s, "final")
        col.operator("hl.apply_preset", icon="LIGHT_SUN")
        self.layout.separator()
        box = self.layout.box()
        box.label(text="Fog (independent)")
        box.prop(s, "fog_density")
        box.prop(s, "fog_anisotropy")
        box.label(text=f"light {FOG_LIGHT} · heavy {FOG_HEAVY}")
        box2 = self.layout.box()
        box2.label(text="Exposure / Look")
        box2.prop(context.scene.view_settings, "exposure")
        box2.prop(context.scene.view_settings, "look", text="")


_CLASSES = (HL_Settings, HL_OT_apply, HL_PT_panel)


def register():
    for c in _CLASSES:
        try:
            bpy.utils.register_class(c)
        except ValueError:
            bpy.utils.unregister_class(c)
            bpy.utils.register_class(c)
    bpy.types.Scene.hl_settings = bpy.props.PointerProperty(type=HL_Settings)


def unregister():
    del bpy.types.Scene.hl_settings
    for c in reversed(_CLASSES):
        bpy.utils.unregister_class(c)


if __name__ == "__main__":
    register()
