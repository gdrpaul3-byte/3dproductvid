"""Small camera and lighting probes. Do not touch the still QC directory."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import numpy as np

from calibration import M
from film import OUT, apply_pose, build, orbit, plan

folder = OUT / ".film7" / "probe"
folder.mkdir(parents=True, exist_ok=True)


def render(sc, rig, p, name):
    apply_pose(sc, rig, p)
    sc.render.filepath = str(folder / (name + ".png"))
    bpy.ops.render.render(write_still=True)


if "--front" in sys.argv:
    sc, rig = build("lift", spp=3)
    for i in [0, 84, 90, 120, 162, 219, 273, 829]:
        render(sc, rig, plan(i), str(i))
elif "--macro" in sys.argv:
    sc, rig = build("spin", spp=6)
    for i in [531, 547, 551, 555, 559, 563, 567, 571, 575, 579]:
        render(sc, rig, plan(i), str(i))
elif "--angles" in sys.argv:
    sc, rig = build("lift", spp=2)
    for j, b in enumerate([M, orbit(16, 7)]):
        for i in [120, 162, 229, 272]:
            p = plan(i)
            p.basis = b
            p.width = [1520, 1380][j]
            p.distance = [2600, 2200][j]
            p.shift = np.array([[-24, -6], [0, 0]][j])
            p.eye = b[2] * p.distance
            render(sc, rig, p, f"angle{j}_{i}")
else:
    for k, frames in [
        ("lid", [0, 89, 90, 120, 162, 189, 225, 228, 272, 329, 810, 899]),
        ("depth", [390, 450]),
        ("spin", [555]),
        ("wide", [651, 688, 754, 808]),
    ]:
        sc, rig = build(k, spp=2)
        for i in frames:
            render(sc, rig, plan(i), str(i))
