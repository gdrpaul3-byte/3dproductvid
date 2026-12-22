"""Single poses only. Check blocking before generating preview reels."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import numpy as np
from film import CACHE, apply_pose, build, orbit, plan

out = CACHE / "blocking"
out.mkdir(exist_ok=True, parents=True)
if "--" in sys.argv:
    from film import REELS

    scene = None
    last = None
    for t in sys.argv[sys.argv.index("--") + 1 :]:
        i = int(t)
        k = next(k for k, (a, b) in REELS.items() if a <= i < b)
        if k != last:
            scene, pose = build(k)
            last = k
        apply_pose(scene, pose, plan(i))
        scene.render.filepath = str(out / f"{i}.png")
        bpy.ops.render.render(write_still=True)
else:
    scene, pose = build("lid")
    for i, (a, b, x, y, w) in enumerate(
        [
            (-8, 9, 0, 0, 1710),
            (0, 5, 0, 20, 1840),
            (10, 12, -5, 0, 1820),
            (15, 8, 0, -42, 1715),
            (-13, 3, 0, -70, 1660),
        ]
    ):
        p = plan(0)
        p.basis = orbit(a, b)
        p.width = w
        p.eye = np.array([x, y, -30]) + p.basis[2] * p.distance
        p.shift *= 0
        apply_pose(scene, pose, p)
        scene.render.filepath = str(out / f"context_{i}.png")
        bpy.ops.render.render(write_still=True)
