"""Render still dari blend pasca (kamera dipilih dari marker). Pakai:
python3 alat/still_dari_blend.py kerja_p1/pasca.blend frames_p1/uji 36,108,... [persen] [sampel]"""
import bpy, sys, os
blend, out, fr = sys.argv[1], sys.argv[2], sys.argv[3]
persen = int(sys.argv[4]) if len(sys.argv) > 4 else 25
sampel = int(sys.argv[5]) if len(sys.argv) > 5 else 4
bpy.ops.wm.open_mainfile(filepath=os.path.abspath(blend))
sc = bpy.context.scene; r = sc.render
r.resolution_percentage = persen; sc.eevee.taa_render_samples = sampel
mk = sorted(((m.frame, m.camera) for m in sc.timeline_markers), key=lambda x: x[0])
os.makedirs(out, exist_ok=True)
for f in [int(x) for x in fr.split(",") if x]:
    p = os.path.abspath(os.path.join(out, f"f_{f:04d}.png"))
    if os.path.exists(p):
        continue
    sc.frame_set(f)
    sc.camera = [c for a, c in mk if a <= f][-1]
    r.filepath = p
    bpy.ops.render.render(write_still=True)
    print("[still]", p, flush=True)
