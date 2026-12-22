"""Locate actual bony relief versus local muscle coverage along the same camera rays."""

import json
import numpy as np
from preview2 import Setup, View, camera, OUT, MUSCLE
import cv2

s = Setup()
v = View(s, "back")
rows = []
for i in [195, 211, 227, 242, 259, 275, 292, 299]:
    s.pose(i, False)
    v.eye, v.axes, w, v.dist, _ = camera(i)
    v.ppm = 960 / w
    v.f = v.ppm * v.dist
    v.grad = [cv2.Sobel(s.delta, cv2.CV_32F, x, y, ksize=3, scale=0.5) for x, y in [(1, 0), (0, 1)]]
    bone = v.buffer(["spine", "sacrum"])
    muscle = v.buffer(MUSCLE)
    use = (bone[:, :, 0] > muscle[:, :, 0]) & (muscle[:, :, 0] > -1e4)
    both = (bone[:, :, 0] > -1e4) & (muscle[:, :, 0] > -1e4)
    b = bone[use]
    m = muscle[use]
    mid = abs(b[:, 4]) < 10
    print(
        i,
        len(b),
        both.sum(),
        mid.sum(),
        np.round(np.percentile(abs(b[:, 4]), [25, 50, 75, 100]), 1),
        np.round(np.percentile(b[:, 6], [0, 100]), 1),
    )
    y, x = np.nonzero(use)
    rows.append(
        dict(
            frame=i,
            both=int(both.sum()),
            bone_ahead=len(b),
            within_midline_10mm=int(mid.sum()),
            samples=[
                dict(
                    x=int(x[j]),
                    y=int(y[j]),
                    bone_xyz_mm=b[j, 4:7].tolist(),
                    muscle_xyz_mm=m[j, 4:7].tolist(),
                    difference_mm=float(b[j, 0] - m[j, 0]),
                )
                for j in range(len(b))
            ],
        )
    )
(OUT / "preview_v2_relief.json").write_text(json.dumps(rows, indent=1))
