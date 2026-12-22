"""Sample posterior Y separation on the actual pressed triangles. Independent of BVH/SAT."""

import json
import numpy as np
from atlas import OUT
from tissue3 import Setup
from tissue2 import rowfield
from trajectory2 import paths
from surface import field
from trajectory2 import p0


def inspect():
    s = Setup()
    rows = []
    old = before = None
    for i, (m, c, p, spin) in enumerate(s.seq):
        s.pose(i, False)
        skin = s.parts["FJ2810"]
        back = field([(skin["v"], skin["f"])])
        gaps = []
        in_contact = []
        deep = []
        for k, g in enumerate(paths[5:]):
            x, y, z = c[k]
            x0, z0 = int(round(x)) - 40, int(round(z)) - 40
            crop = np.s_[(z0 - 750) * 4 : (z0 - 750) * 4 + 320, (x0 + 160) * 4 : (x0 + 160) * 4 + 320]
            front = rowfield(s.v[g], s.mesh[g]["f"], x0, z0)
            gap = front - back[crop]
            gaps.append(float(gap.min()))
            in_contact.append(float((gap < 1).sum() / 16))
            d = s.maps["skin"][crop] - front
            deep.append(float((s.maps["deep"][crop][d > 0] > -400).mean()) if (d > 0).any() else None)
        # Surface velocity along the vertical tangent, in mm per interval.
        residual = []
        if i:
            for k in range(4):
                a = "wheel" + str(k)
                n = np.array([0.0, -1.0, 0.0])
                v = c[k] - before[k] + (m[a][0] @ old[a][0].T @ n - n) * (31.0, 31.79)[k % 2]
                t = np.cross(m[a][0][:, 0], n)
                residual.append(float(v @ t / np.linalg.norm(t)))
        old, before = m, c
        rows.append(
            dict(
                frame=i,
                clearance_y=gaps,
                area_under_1_mm2=in_contact,
                erector_projection=deep,
                reach_mm=float(p0[0, 1] + m["car"][1][1] - p[1]),
                tangent_mm=residual,
            )
        )
        if i % 50 == 0:
            print(i, gaps, flush=True)
    (OUT / "preview_v3_clearance.json").write_text(json.dumps(rows, indent=1))
    for key in rows[0]:
        v = np.asarray([q[key] for q in rows[1:]])
        print(key, np.nanmin(v.astype(float)), np.nanmax(v.astype(float)))


if __name__ == "__main__":
    inspect()
