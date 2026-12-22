"""Reload check: compare the baked scene against the direct frame function."""

from pathlib import Path
import bpy, sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mechanism import *
from bpy_extras.object_utils import world_to_camera_view

sc = bpy.context.scene
assert sc.render.engine == "CYCLES" and sc.cycles.device == "GPU" and sc.cycles.use_denoising
assert (sc.render.resolution_x, sc.render.resolution_y) == (1920, 1080)
assert not [x for x in bpy.data.images if x.filepath]
rollers = [o for o in sc.objects if "crown" in o.name]
assert len(rollers) == 4
for frame in (0, 29, 30, 71, 54, 68, 49, 1200, sc.frame_end, 30):
    sc.frame_set(frame)
    s = state(frame)
    print(frame, end="  ")
    for tyre in rollers:
        p = tyre.matrix_world.translation / S
        sign = -1 if p.x < 0 else 1
        ang = V(s["angles"][0 if sign < 0 else 1])
        q = Quaternion(ang.normalized(), ang.length)
        pin = V(rig["upper" if "Split" in tyre.name else "lower"])
        base = V(rig["pivot"])
        expect = base + q @ (pin - base)
        expect.x *= sign
        expect += V(rig["offset"]) + V(s["travel"])
        assert (p - expect).length < 0.01, (frame, p, expect)
        pos = world_to_camera_view(sc, sc.camera, tyre.matrix_world.translation)
        print(round(pos.x * 1920), round((1 - pos.y) * 1080), end="  ")
    print()
print("PASS", sc.frame_end, sc.cycles.device, sc.cycles.samples, sc.cycles.denoiser)
