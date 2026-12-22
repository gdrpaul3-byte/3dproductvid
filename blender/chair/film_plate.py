"""High-sample fixed views for the preview only. Output is always 960 x 540."""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from film import CACHE, apply_pose, build, plan

CACHE.mkdir(exist_ok=True, parents=True)
for key, first in [("lift", 90), ("depth", 369), ("spin", 531), ("reveal", 82)]:
    if "--only" in sys.argv and key != sys.argv[sys.argv.index("--only") + 1]:
        continue
    if "--entry-only" in sys.argv and key != "reveal":
        continue
    sc, rig = build(key, spp=48)
    assert sc.render.resolution_percentage == 50
    # On the last moving approach frames reconstruct the samples from each
    # exact camera, so the higher detail does not appear in a single step.
    for i in range(first, 89 if key == "reveal" else first + 1):
        apply_pose(sc, rig, plan(i))
        name = str(i) if key == "reveal" else key
        sc.render.filepath = str(CACHE / f"plate_{name}.png")
        bpy.ops.render.render(write_still=True)
