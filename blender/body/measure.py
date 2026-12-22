"""Independent checks in millimetres. Blender provides triangle BVHs."""

import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from atlas import BONE, CACHE, OUT, load
from mathutils.bvhtree import BVHTree


def aggregate(atlas, kinds):
    allv, allf, tags = [], [], []
    k = 0
    for name, p in atlas.items():
        if p["kind"] not in kinds:
            continue
        allv.append(p["v"])
        allf.append(p["f"] + k)
        tags.extend([name] * len(p["f"]))
        k += len(p["v"])
    return BVHTree.FromPolygons(
        np.vstack(allv).tolist(), np.vstack(allf).tolist(), all_triangles=True
    ), tags


def nearest(key, skeleton, tags):
    d = np.load(CACHE / f"{key}.npz")
    v = d["v"]
    n = np.inf
    for pt in v.tolist():
        co, _, idx, dist = skeleton.find_nearest(pt, float(n + 0.001))
        if idx is not None and dist < n:
            n, point, bone, other = dist, pt, tags[idx], list(co)
    return dict(min_sample_mm=n, vertex=point, facing=other, obj=bone, n=len(v))


def main():
    atlas = load()
    all_bones, tags = aggregate(atlas, BONE)
    spine, labels = aggregate(atlas, ("spine", "sacrum"))
    rows = {}
    for key in ["high", "low"]:
        report = json.loads((OUT / f"{key}.json").read_text())
        assert report["intersections"] == {} and report["internal"] == []
        skin = np.load(CACHE / f"{key}_skin.npz")
        assert not any(p["kind"] in (*BONE, "disk") and n in skin for n, p in atlas.items())
        rows[key] = []
        for i in range(4):
            result = dict(
                bone=nearest(key + str(i), all_bones, tags), spine=nearest(key + str(i), spine, labels)
            )
            rows[key].append(result)
            print(
                key, i, [(r["obj"], round(r["min_sample_mm"], 3)) for r in result.values()], flush=True
            )
    (OUT / "clearance.json").write_text(json.dumps(rows, indent=2))


main()
