"""Resolve a one-sided soft contact from the evaluated (subdivided) four treads."""

import json
import time

import cv2
import numpy as np
from atlas import CACHE, MUSCLE, OUT, load
from surface import RES, at, field
from views import poses


def refine(v, f, centers, edge):
    # A shared midpoint per long edge, only inside the pressure neighbourhood.
    # Bisect all triangles sharing the edge to preserve the original surface.
    for _ in range(18):
        near = np.zeros(len(v), bool)
        for x, y, z in centers:
            near |= ((v[:, 0] - x) ** 2 + (v[:, 2] - z) ** 2 < 53**2) & (v[:, 1] > -55)
        tris = f[near[f].any(axis=1)]
        pairs = np.vstack([tris[:, [0, 1]], tris[:, [1, 2]], tris[:, [2, 0]]])
        a, b = pairs.T
        long = ((v[a] - v[b]) ** 2).sum(axis=1) > edge**2
        if not long.any():
            break
        n = len(v)
        ids = np.unique(np.minimum(a[long], b[long]).astype("int64") * n + np.maximum(a[long], b[long]))
        mids = (v[ids // n] + v[ids % n]) * 0.5
        v = np.vstack([v, mids])
        # Split the longest eligible edge per triangle, then the remaining
        # edges on the next iteration. No changes to positions at rest.
        a = f
        b = f[:, [1, 2, 0]]
        code = np.minimum(a, b).astype("int64") * n + np.maximum(a, b)
        j = np.searchsorted(ids, code).clip(0, len(ids) - 1)
        lengths = np.where(ids[j] == code, ((v[a] - v[b]) ** 2).sum(axis=2), 0)
        ok = lengths.max(axis=1) > 0
        t = lengths[ok].argmax(axis=1)
        i = np.flatnonzero(ok)
        x, y, z = [f[i, (t + k) % 3] for k in range(3)]
        m = n + j[i, t]
        f = np.vstack([f[~ok], np.stack([x, m, z], 1), np.stack([m, y, z], 1)]).astype("i")
    return v, f


def blur(field, r):
    # Fine pixel-size relative to the blur radius. Separate pressure field from sampling mesh.
    return cv2.GaussianBlur(field, (0, 0), r * RES)


def run(parts, which, a):
    t0 = time.perf_counter()
    ctr = json.loads((OUT / (which + ".json")).read_text())["centers_mm"]
    skin, bone, muscle = a["skin"], a["bone"], a["muscle"]
    deformation = np.zeros_like(skin)
    marks = []
    for i in range(4):
        d = np.load(CACHE / f"{which}{i}.npz")
        front = field([(d["v"], d["f"])], -1)
        delta = skin - front
        footprint = delta > 0
        z, x = np.unravel_index(delta.argmax(), delta.shape)
        point = [x / RES - 160, float(front[z, x]), z / RES + 750]
        # Smooth positive part with a small guard band at the tessellated boundary.
        # Seed clearances from the previous pass. Validate again on full triangles in stage.py.
        guard_mm = 0.085 if which == "high" else 0.138
        dep = np.maximum(delta + guard_mm, 0)
        soft = blur(dep, 3.8) * 0.95
        smoothmax = np.maximum(dep, soft) + np.maximum(
            0, 0.55 - abs(soft - dep)
        ) ** 2 / 2.2 * np.minimum(1, 2 * soft)
        deformation = np.maximum(deformation, smoothmax)
        marks.append(
            dict(
                point=point,
                raw_overlap_mm=float(delta.max()),
                area_xz_mm2=float(footprint.sum() / RES**2),
                x_span_mm=[
                    float(xx / RES - 160)
                    for xx in [np.where(footprint)[1].min(), np.where(footprint)[1].max()]
                ],
                over_muscle_pct=float((muscle[footprint] > -400).mean() * 100),
                over_erector_pct=float((a["deep"][footprint] > -400).mean() * 100),
                posterior_bone_gap_mm=float((front - bone).min()),
            )
        )
    changes = {}
    max_d = 0
    max_m = 0
    muscles = []
    # Protect tissue adjacent to the skeleton. This is an illustrative falloff, not a tissue simulation.
    guard = cv2.dilate(bone, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (25, 25)))
    for e, p in parts.items():
        is_skin = p["kind"] == "skin"
        if not is_skin and p["kind"] not in MUSCLE:
            continue
        v, f = p["v"], p["f"]
        if not is_skin and (np.max(v[:, 2]) < ctr[1][2] - 65 or np.min(v[:, 2]) > ctr[0][2] + 65):
            continue
        v, f = refine(v, f, ctr, 0.84 if is_skin else 2.25)
        ok = (v[:, 1] > -70) & (v[:, 2] > 800) & (v[:, 2] < 1500) & (np.abs(v[:, 0]) < 140)
        ix = np.flatnonzero(ok)
        pos = v[ix]
        mm = at(deformation, pos)
        behind = np.maximum(0, at(skin, pos) - pos[:, 1])
        if is_skin:
            mm *= np.clip((32 - behind) / 20, 0, 1)
            max_d = float(mm.max())
        else:
            mm *= np.exp(-behind / 32.0)
            slack = np.clip((pos[:, 1] - at(guard, pos) - 1) / 14, 0, 1)
            mm *= slack**2 * (3 - 2 * slack)
            if mm.max() > 0.05:
                muscles.append(e)
            max_m = max(max_m, float(mm.max()))
        new = v.copy()
        new[ix, 1] -= mm
        changes[e] = new
        changes[e + "f"] = f
        changes[e + "d"] = v[:, 1] - new[:, 1]
    np.savez(CACHE / f"{which}_skin.npz", **changes)
    surf = field([(changes["FJ2810"], changes["FJ2810f"])])
    for i, m in enumerate(marks):
        d = np.load(CACHE / f"{which}{i}.npz")
        front = field([(d["v"], d["f"])], -1)
        gap = front - surf
        m["min_skin_gap_y_mm"] = float(gap.min())
        assert 0 < gap.min() < 0.16, "Review skin clearance"
        p = np.array(m["point"])[None, :]
        m["erector_at_peak"] = bool(at(a["deep"], p)[0] > -400)
        assert m["erector_at_peak"]
        m["area_within_1mm_mm2"] = float((gap < 1).sum() / RES**2)
    result = dict(
        peak_skin_mm=max_d,
        peak_muscle_mm=max_m,
        deformed_muscles=muscles,
        rollers=marks,
        seconds=time.perf_counter() - t0,
    )
    print(which, result, flush=True)
    (OUT / (which + "_pressure.json")).write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    parts = load()
    maps = dict(np.load(CACHE / "depth.npz"))
    for which in poses:
        run(parts, which, maps)
