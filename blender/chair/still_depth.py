"""World-space upper-left tyre to cloth and zip measurement, open knead B."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import mechanism
import numpy as np
import trim
from calibration import project
from film import OUT, S
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from parts import link, materials

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
mat = materials()
root = link("Survey", None)
pose = mechanism.build(root, mat, False)
trim.build(root, mat, False)
pose(71)
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()


def data(o):
    evaluated = o.evaluated_get(dg)
    mesh = evaluated.to_mesh()
    mesh.calc_loop_triangles()
    verts = [evaluated.matrix_world @ v.co for v in mesh.vertices]
    faces = [tuple(t.vertices) for t in mesh.loop_triangles]
    bvh = BVHTree.FromPolygons(verts, faces, all_triangles=True)
    evaluated.to_mesh_clear()
    return verts, bvh


wheel = min(
    (o for o in sc.objects if o.name.startswith("Split crown")),
    key=lambda o: o.matrix_world.translation.x,
)
points, tyre = data(wheel)
# The open cloth has a different upper seam from the swept film panel.
# Test the full static strap against that edge, including both selvedges.
web = [
    data(o)[1]
    for o in sc.objects
    if o.name.startswith(("Twisted nylon", "Woven selvedge", "Edge cords"))
]
assert web
web_hits = {}
report = {}
for o in sc.objects:
    if not o.name.startswith(
        (
            "Coil base",
            "Zip •",
            "Woven zipper tape",
            "Facing",
            "Head surround",
            "Head rail liner",
            "Tailored cover",
            "Pinched seam",
        )
    ):
        continue
    verts, obj = data(o)
    web_hits[o.name] = sum(len(w.overlap(obj)) for w in web)
    overlap = tyre.overlap(obj)
    p, q, d = min(
        (
            (p, h[0], h[3])
            for p in points
            if (h := obj.find_nearest(p, 400))[0] is not None
        ),
        key=lambda x: x[2],
        default=(None, None, 1e6),
    )
    if p is None:
        continue
    q2, p2, d2 = min(
        (
            (q, h[0], h[3])
            for q in verts
            if (h := tyre.find_nearest(q, d))[0] is not None
        ),
        key=lambda x: x[2],
        default=(None, None, 1e6),
    )
    if d2 < d:
        p, q, d = p2, q2, d2
    report[o.name] = {
        "distance_mm": d * S * 1000,
        "depth_component_mm": (p.z - q.z) * S * 1000,
        "tread_xyz": list(p),
        "other_xyz": list(q),
        "crossings": len(overlap),
    }
print(
    "Nearest",
    sorted((v["distance_mm"], k, v["depth_component_mm"]) for k, v in report.items())[
        :6
    ],
)
(OUT / "side_gap.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
assert report and not any(r["crossings"] for r in report.values())

# Locate the cap of each real fastener in the evaluated scene rather than
# hardcoding the centers in an image overlay.


def crop(v):
    return (1.5 * (project(np.array(v)) - [900, 250])).tolist()


def under(o, prefix):
    while o:
        if o.name.startswith(prefix):
            return True
        o = o.parent
    return False


study = {}
bolts = [
    o
    for o in sc.objects
    if o.name.startswith("Flanged head") and under(o, "Fixed pier web")
]
assert len(bolts) == 4
for i in (30, 60, 72, 90):
    pose(i)
    bpy.context.view_layer.update()
    studs = [crop(o.matrix_world @ Vector((0, 0, 6.7))) for o in bolts]
    pins = {
        o.name: crop(o.matrix_world.translation)
        for o in sc.objects
        if o.name.startswith("Riveted flange")
    }
    study[i] = {"screws": studs, "pins": pins}
    assert np.max(np.abs(np.array(studs) - study[30]["screws"])) < 0.1
(OUT / "arm_projection.json").write_text(
    json.dumps(study, ensure_ascii=False, indent=2)
)
print("Studs", study[30]["screws"])
(OUT / "open_strap_r5.json").write_text(
    json.dumps(web_hits, ensure_ascii=False, indent=2)
)
print("Open web intersections", web_hits)
assert not any(web_hits.values())
