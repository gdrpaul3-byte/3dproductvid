"""Blender background spot-check of tread contact against adjacent meshes."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from parts import *
from mathutils.bvhtree import BVHTree
import mechanism, trim

bpy.ops.wm.read_factory_settings(use_empty=True)
root = link("root", None)
mat = materials()
pose = mechanism.build(root, mat, False)
xray = "--closed" in sys.argv
trim.build(root, mat, xray)
print("Closure", "zipped" if xray else "open")
scene = bpy.context.scene
issues = []
frames = [30, 29, 71, 54, 68, 49, 16, 400, 1200]
if "--extremes" in sys.argv:
    last = int((len(mechanism.rig["poses"]) - 1) * 30 / mechanism.rig["fps"])
    channels = []
    for i in range(last + 1):
        state = mechanism.state(i)
        channels.append(np.r_[state["travel"][1], state["angles"].ravel()])
    extreme_frames = np.r_[np.argmin(channels, axis=0), np.argmax(channels, axis=0)]
    frames = sorted(set(frames + [0, last] + extreme_frames.tolist()))
print("Tested frames", frames, flush=True)
for frame in frames:
    pose(frame)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()

    def tree(o):
        data = o.to_mesh()
        v = [o.matrix_world @ p.co for p in data.vertices]
        result = BVHTree.FromPolygons(v, [p.vertices[:] for p in data.polygons])
        o.to_mesh_clear()
        return result

    rolls = [o.evaluated_get(dg) for o in scene.objects if o.type == "MESH" and "crown" in o.name]
    assert len(rolls) == 4
    for roll in rolls:
        bvh = tree(roll)
        p = roll.matrix_world.translation
        overlap = []
        for orig in scene.objects:
            if orig.type not in ["CURVE", "MESH"] or orig.parent == roll.parent.original:
                continue
            o = orig.evaluated_get(dg)
            corners = [o.matrix_world @ V(c) for c in o.bound_box]
            if any(
                min(q[j] for q in corners) > p[j] + 91 or max(q[j] for q in corners) < p[j] - 91
                for j in range(3)
            ):
                continue
            if bvh.overlap(tree(o)):
                overlap.append(o.name)
        if overlap:
            issues.append((frame, roll.name, overlap))
            print(frame, roll.name, overlap, flush=True)
    print("checked", frame, flush=True)
assert not issues, "Crown clearance failure"
print(f"PASS • 4 rollers, {len(frames)} poses")
