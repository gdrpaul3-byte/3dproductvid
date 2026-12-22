"""Solve and certify the same deformed mesh for each frame."""

import ctypes as ct
import hashlib, time, json
import cv2
import numpy as np
from atlas import CACHE, BONE, MUSCLE, OUT, load
from surface import draw, at
from press import refine
from trajectory2 import paths, readmesh, trajectory, trans

cv2.setNumThreads(2)
native = ct.CDLL(str(CACHE / "collision.dylib"))
for fn, args, ret in [
    (native.makeTree, [ct.c_void_p, ct.c_void_p, ct.c_int], ct.c_void_p),
    (native.refit, [ct.c_void_p] * 2, None),
    (native.check, [ct.c_void_p] * 2, ct.c_int),
    (native.release, [ct.c_void_p], None),
]:
    fn.argtypes = args
    fn.restype = ret


class Tree:
    def __init__(self, v, f):
        self.v, self.f = np.ascontiguousarray(v, "f"), np.ascontiguousarray(f, "i")
        self.handle = native.makeTree(self.v.ctypes.data, self.f.ctypes.data, len(f))

    def update(self, v):
        self.v = np.ascontiguousarray(v, "f")
        native.refit(self.handle, self.v.ctypes.data)

    def hits(self, other):
        return native.check(self.handle, other.handle)

    def __del__(self):
        native.release(self.handle)


def merged(parts, kinds):
    points, faces = [], []
    n = 0
    for p in parts.values():
        if p["kind"] in kinds:
            points.append(p["v"])
            faces.append(p["f"] + n)
            n += len(p["v"])
    return Tree(np.vstack(points), np.vstack(faces))


def rowfield(v, f, x0, z0):
    out = np.full((320, 320, 1), -500, dtype="f")
    draw(
        out, np.column_stack([(v[:, 0] - x0) * 4, (v[:, 2] - z0) * 4, -v[:, 1], np.ones(len(v), "f")]), f
    )
    return -out[:, :, 0]


class Setup:
    def __init__(self):
        self.parts = load()
        self.mesh = readmesh()
        self.maps = dict(np.load(CACHE / "depth.npz"))
        self.seq = trajectory(self.mesh, self.maps)
        centers = np.vstack([self.seq[j][1] for j in (0, 61, 158, 243)])
        guard = cv2.dilate(self.maps["bone"], cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))
        self.motion = {}
        self.trees = {}
        for e, p in self.parts.items():
            if p["kind"] not in ("skin",) + MUSCLE:
                continue
            skin = p["kind"] == "skin"
            v, f = p["v"], p["f"]
            if v[:, 2].max() < 1080 or v[:, 2].min() > 1420:
                continue
            path = CACHE / ("motion_v2_" + e + ".npz")
            if not path.exists():
                v, f = refine(v, f, centers, 1.02 if skin else 2.4)
                np.savez(path, v=v, f=f)
            with np.load(path) as d:
                v, f = d["v"], d["f"]
            p.update(v=v, f=f, d=np.zeros(len(v), "f"))
            ix = np.flatnonzero(
                (v[:, 1] > -68) & (v[:, 2] > 1080) & (v[:, 2] < 1420) & (abs(v[:, 0]) < 115)
            )
            if not len(ix):
                continue
            pos = v[ix]
            behind = np.maximum(0, at(self.maps["skin"], pos) - pos[:, 1])
            if skin:
                fall = np.clip((32 - behind) / 20, 0, 1)
            else:
                slack = np.clip((pos[:, 1] - at(guard, pos) - 1) / 14, 0, 1)
                fall = np.exp(-behind / 32) * slack**2 * (3 - 2 * slack)
            self.motion[e] = (
                ix,
                pos,
                fall.astype("f"),
                np.ascontiguousarray((pos[:, 0:1] + 160) * 4),
                np.ascontiguousarray((pos[:, 2:3] - 750) * 4),
            )
        self.bones = merged(self.parts, BONE + ("disk",))
        self.bone_hash = self.digest()
        self.body = {
            "bone_disc": self.bones,
            "skin": merged(self.parts, ["skin"]),
            "muscle": merged(self.parts, MUSCLE),
        }
        self.delta = np.zeros_like(self.maps["skin"])
        self.previous = {}

    def digest(self):
        h = hashlib.sha256()
        for p in self.parts.values():
            if p["kind"] in BONE + ("disk",):
                h.update(p["v"].tobytes())
                h.update(p["f"].tobytes())
        return h.hexdigest()

    def pose(self, i, check=True):
        M, c, p, spin = self.seq[i]
        self.v = {g: trans(data["v"], *M[g]) for g, data in self.mesh.items()}
        self.delta.fill(0)
        raw = []
        gaps = []
        coverage = []
        for k in range(4):
            g = "wheel" + str(k)
            x, y, z = c[k]
            x0, z0 = int(round(x)) - 40, int(round(z)) - 40
            s = np.s_[(z0 - 750) * 4 : (z0 - 750) * 4 + 320, (x0 + 160) * 4 : (x0 + 160) * 4 + 320]
            front = rowfield(self.v[g], self.mesh[g]["f"], x0, z0)
            d = self.maps["skin"][s] - front
            raw.append(float(d.max()))
            gaps.append(float((front - self.maps["bone"][s]).min()))
            contact = d > 0
            coverage.append(
                float(np.mean(self.maps["muscle"][s][contact] > -400)) if contact.any() else None
            )
            dep = np.maximum(0, d + 0.31)
            soft = cv2.GaussianBlur(dep, (0, 0), 13.5) * 0.96
            blend = np.maximum(0, 0.58 - abs(soft - dep)) ** 2 / 2.32 * np.minimum(1, 2 * soft)
            self.delta[s] = np.maximum(self.delta[s], np.maximum(dep, soft) + blend)
        peak = 0.0
        muscle = 0.0
        jump = 0.0
        for e, (ix, pos, fall, x, z) in self.motion.items():
            elt = self.parts[e]
            mm = (
                cv2.remap(self.delta, x, z, cv2.INTER_LINEAR).ravel()
                if len(x) < 32767
                else at(self.delta, pos).astype("f")
            )
            mm *= fall
            elt["v"][ix, 1] = pos[:, 1] - mm
            elt["d"][ix] = mm
            if elt["kind"] == "skin":
                peak = float(mm.max())
            else:
                muscle = max(muscle, float(mm.max()))
            if e in self.previous:
                jump = max(jump, float(np.max(abs(mm - self.previous[e]))))
            self.previous[e] = mm
        hits = {}
        if check:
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
        return dict(
            frame=i,
            centres=c.tolist(),
            pitch=p[0],
            pivot_y=p[1],
            z=p[2],
            spin=spin.tolist(),
            raw=raw,
            skin=peak,
            muscle=muscle,
            step=jump,
            bone_y=min(gaps),
            coverage=coverage,
            intersections=hits,
            bone_sha256=self.bone_hash if check else None,
        )


if __name__ == "__main__":
    import sys

    start = time.monotonic()
    S = Setup()
    print("setup", time.monotonic() - start, flush=True)
    results = []
    for j in list(map(int, sys.argv[1:])) or range(300):
        q = S.pose(j)
        results.append(q)
        if j % 25 == 0 or len(sys.argv) > 1 or q["intersections"]:
            print(
                j,
                round(time.monotonic() - start, 2),
                np.round([q[k] for k in ["skin", "muscle", "step", "bone_y"]], 3),
                [round(x, 2) if x != None else None for x in q["coverage"]],
                q["intersections"],
                flush=True,
            )
    if len(results) == 300:
        (OUT / "preview_v2_checks.json").write_text(json.dumps(results, indent=1))
