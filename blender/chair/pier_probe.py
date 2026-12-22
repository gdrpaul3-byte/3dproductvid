"""Locate visible sheet and reflection direction at each exposure patch."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import numpy as np
from calibration import M, back, f
from film import build
from mathutils import Vector

sc, pose = build("knead", check=True)
pose(60)
for obj in sc.objects:
    if obj.hide_render or obj.name=="Translucent backrest":
        obj.hide_set(True)
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
for x, y in [
    (1220, 470),
    (1200, 518),
    (1186, 580),
    (1189, 595),
    (1170, 624),
    (1162, 648),
    (1181, 660),
    (1160, 605),
    (1077, 418),
    (1178, 685),
    (1190, 653),
    (1113, 595),
]:
    eye = Vector(f * M[2])
    ray = (Vector(back(x, y, 0)) - eye).normalized()
    ok, p, n, idx, o, _ = sc.ray_cast(dg, eye, ray)
    if not ok:
        continue
    r = ray.reflect(n)
    print(x, y, o.name, np.round(p, 1), np.round(n, 2), np.round(p + r * 150, 0))
