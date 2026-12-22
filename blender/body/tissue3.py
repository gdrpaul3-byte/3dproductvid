"""Local contact solve and independently refitted collision hierarchy for v3."""

import time, json
import numpy as np
from atlas import MUSCLE, CACHE, OUT
from motion3 import Rig, sequence, patches, shots
from trajectory2 import trans, paths
from surface import at
from tissue2 import Tree


def taper(a, b, x):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


class Setup(Rig):
    def __init__(self, use_corrections=True):
        super().__init__()
        self.seq = sequence(self.seq)
        self.fields = [np.load(CACHE / f"m3_field{k}.npy", mmap_mode="r") for k in range(4)]
        self.zones = json.loads((CACHE / "m3_patch.json").read_text())
        for e, (ix, pos, fall, x, z) in list(self.motion.items()):
            behind = at(self.maps["skin"], pos) - pos[:, 1]
            # No influence on the anterior chest or deep structures. The
            # posterior field is bounded laterally by the 10mm Gaussian support.
            fall *= taper(43, 28, behind).astype("f")
            ok = (fall > 0) & (pos[:, 2] > 1090) & (pos[:, 2] < 1410) & (abs(pos[:, 0]) < 105)
            self.motion[e] = (ix[ok], pos[ok], fall[ok], x[ok], z[ok])
        self.corrections = (
            json.loads((CACHE / "m3_vertices.json").read_text()) if use_corrections else {}
        )

    def pose(self, i, check=False):
        M, c, p, spin = self.seq[i]
        self.v = {g: trans(data["v"], *M[g]) for g, data in self.mesh.items()}
        for tile, patch in zip(self.fields, patches):
            self.delta[patch] = tile[i].astype("f") * 0.00025
        peak = 0.0
        muscle = 0.0
        jump = 0.0
        for e, (ix, pos, fall, x, z) in self.motion.items():
            elem = self.parts[e]
            if not len(ix):
                continue
            # All samples refer to fixed rest material positions.
            mm = at(self.delta, pos).astype("f") * fall
            # Bilinear interpolation can mix neighbouring samples peaking one
            # frame apart. Close only those tiny valleys at the material vertex.
            for local, value in self.corrections.get(str(i), {}).get(e, ()):
                mm[local] = value
            elem["v"][ix, 1] = pos[:, 1] - mm
            elem["d"][ix] = mm
            if elem["kind"] == "skin":
                peak = float(mm.max())
            else:
                muscle = max(muscle, float(mm.max()))
            if check and e in self.previous:
                jump = max(jump, float(np.max(abs(mm - self.previous[e]))))
            if check:
                self.previous[e] = mm
        r = dict(
            frame=i,
            centres=c.tolist(),
            pitch=p[0],
            pivot_y=p[1],
            z=p[2],
            spin=spin.tolist(),
            raw=self.zones[i]["pressure"],
            skin=peak,
            muscle=muscle,
            step=jump,
        )
        if check:
            r.update(self.certify(i))
        return r

    def certify(self, i):
        hits = {}
        for name, kinds in [("skin", ["skin"]), ("muscle", MUSCLE)]:
            self.body[name].update(
                np.vstack([q["v"] for q in self.parts.values() if q["kind"] in kinds])
            )
        assert self.digest() == self.bone_hash
        for g, v in self.v.items():
            if g not in self.trees:
                self.trees[g] = Tree(v, self.mesh[g]["f"])
            elif g not in ("track", "belt"):
                self.trees[g].update(v)
            for name, t in self.body.items():
                n = t.hits(self.trees[g])
                if n:
                    hits[name + "/" + g] = n
        for g in paths[2:]:
            n = self.trees["belt"].hits(self.trees[g])
            if n:
                hits["belt/" + g] = n
        for g in paths[5:]:
            for name in ["track", "car"] + paths[5 : paths.index(g)]:
                n = self.trees[name].hits(self.trees[g])
                if n:
                    hits[name + "/" + g] = n
        return dict(intersections=hits, bone_sha256=self.bone_hash)


def validate():
    s = Setup()
    rows = []
    t0 = time.monotonic()
    for i in range(300):
        q = s.pose(i, True)
        if i % 25 == 0 or q["intersections"]:
            print(
                i,
                round(time.monotonic() - t0, 2),
                q["skin"],
                q["muscle"],
                q["intersections"],
                flush=True,
            )
        rows.append(q)
    (OUT / "preview_v3_checks.json").write_text(json.dumps(rows, indent=1))
    for a, b in shots:
        print(
            "peaks",
            a,
            [
                (k, np.argmax([q[k] for q in rows[a:b]]) + a, max(q[k] for q in rows[a:b]))
                for k in ("skin", "muscle", "step")
            ],
        )
    assert not any(q["intersections"] for q in rows)


if __name__ == "__main__":
    validate()
