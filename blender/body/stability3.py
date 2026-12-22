"""World and screen stability checks. No registration or optical flow."""

import json
import cv2
import numpy as np
from atlas import OUT, CACHE, BONE, MUSCLE
from tissue3 import Setup
from motion3 import shots
from tissue2 import rowfield
from trajectory2 import paths
from preview3 import camera, shot
from preview2 import camera as old
from trajectory2 import c0


def project(cam, v):
    eye, rot, w, d, _ = cam
    x, y, z = ((v - eye) @ rot.T).T
    f = d * 960 / w
    return np.column_stack((479.5 - x * f / z, 269.5 + y * f / z))


def read(ver):
    return json.loads((OUT / f"preview_v{ver}_checks.json").read_text())


def mask(a, b, checks):
    # Project a sphere of radius 95mm about every centre in both movies.
    # For any point within R of that centre, its projected offset is bounded
    # by f*R*sqrt(1+(lateral/depth)^2)/(depth-R). Add rounding clearance.
    r = 95.0
    near = np.zeros((540, 960), "uint8")
    for fun, rows in zip((old, camera), checks):
        for i in range(a, b):
            cam = fun(i)
            eye, rot, w, d, _ = cam
            v = np.array(rows[i]["centres"])
            for xy, p in zip(project(cam, v), (v - eye) @ rot.T):
                rad = r * (960 * d / w) * np.linalg.norm(p) / (-p[2]) / (-p[2] - r)
                cv2.circle(near, tuple(np.rint(xy).astype(int)), int(np.ceil(rad)) + 2, 1, -1)
    yy, xx = np.indices(near.shape)
    right = {0: 596, 120: 555, 195: 803}[a]
    ok = (near == 0) & (xx >= right) & (xx < 941) & (yy >= 18) & (yy < 518)
    return ok


def anchors(s, a, b, centres):
    # Fixed, in-frame points on skin, muscle, and bone/disc. For soft
    # tissue require >95mm from every wheel centre at every time.
    result = {}
    for kind, groups in [("skin", ["skin"]), ("muscle", MUSCLE), ("bone", BONE + ("disk",))]:
        pts = np.vstack([q["v"] for q in s.parts.values() if q["kind"] in groups])
        pts = pts[:: max(1, len(pts) // 20000)].copy()
        for cam in (camera(a), old(a), old(b - 1)):
            uv = project(cam, pts)
            pts = pts[((uv > [5, 5]) & (uv < [954, 534])).all(1)]
        if kind != "bone":
            for ctr in centres:
                dist = np.maximum(0, np.maximum(ctr.min(0) - pts, pts - ctr.max(0)))
                pts = pts[(dist**2).sum(1) > 95**2]
        pts = pts[:: max(1, len(pts) // 800)]
        assert len(pts) > 0
        result[kind] = dict(count=len(pts))
        for name, fun in [("v2", old), ("v3", camera)]:
            uv = np.stack([project(fun(i), pts) for i in range(a, b)])
            disp = np.linalg.norm(uv - uv[0], axis=-1)
            result[kind][name] = dict(
                max_from_first_px=float(disp.max()),
                max_step_px=float(np.linalg.norm(np.diff(uv, axis=0), axis=-1).max()),
            )
        assert result[kind]["v3"]["max_from_first_px"] == 0
    return result


def witness(s, i):
    # For every displaced vertex, find an explicit point on its wheel's
    # anterior surface. A distance to any such point bounds nearest distance.
    moved = [[], []]
    for e, (ix, pos, *_) in s.motion.items():
        p = s.parts[e]
        v = p["v"][ix]
        sel = v[:, 1] != pos[:, 1]
        if sel.any():
            moved[int(p["kind"] != "skin")].append(np.hstack([pos[sel], v[sel, 1:2]]))
    far = np.zeros(2)
    count = np.zeros(2, int)
    largest_gap = 0.0
    if not any(moved):
        return far, count, largest_gap
    c = s.seq[i][1]
    for k, g in enumerate(paths[5:]):
        x0, z0 = np.rint(c[k, [0, 2]]).astype(int) - 40
        patch = np.s_[(z0 - 750) * 4 : (z0 - 750) * 4 + 320, (x0 + 160) * 4 : (x0 + 160) * 4 + 320]
        f = rowfield(s.v[g], s.mesh[g]["f"], x0, z0)
        sep = f - (s.maps["skin"][patch] - s.delta[patch])
        # Find a witness for each vertex on the finite contact patch.
        # Using the centre alone overbounds lateral distance near the edge.
        active = (abs(sep) <= 1.0) & (f < 400)
        if not active.any():
            active[np.unravel_index(abs(sep).argmin(), sep.shape)] = True
        yy, xx = np.where(active)
        _, labels = cv2.distanceTransformWithLabels(
            (~active).astype("uint8"), cv2.DIST_L2, 5, labelType=cv2.DIST_LABEL_PIXEL
        )
        lut = np.empty((len(xx) + 1, 3))
        lut[labels[active]] = np.column_stack((x0 + xx / 4, f[active], z0 + yy / 4))
        for n, sub in enumerate(moved):
            if not sub:
                continue
            v = np.vstack(sub)
            sel = ((v[:, 0] > 0) == (k >= 2)) & ((v[:, 2] > 1255) == (k % 2 == 0))
            if not sel.any():
                continue
            count[n] += sel.sum()
            X, Z = np.clip(np.rint((v[sel, :3:2] - [x0, z0]) * 4).astype(int), 0, 319).T
            point = lut[labels[Z, X]]
            dif = v[sel, :3] - point
            dif[:, 1] = np.maximum(abs(dif[:, 1]), abs(v[sel, 3] - point[:, 1]))
            far[n] = max(far[n], np.linalg.norm(dif, axis=1).max())
            largest_gap = max(largest_gap, float(abs(sep[active]).max()))
    return far, count, largest_gap


def main():
    cv2.setNumThreads(1)
    checks = [read(2), read(3)]
    s = Setup()
    radius = max(np.linalg.norm(s.mesh[g]["v"] - c0[k], axis=1).max() for k, g in enumerate(paths[5:]))
    assert radius < 33
    result = dict(wheel_radius_bound=float(radius), shots={})
    for a, b in shots:
        name = shot(a)
        ctr = np.array([q["centres"] for rows in checks for q in rows[a:b]]).transpose(1, 0, 2)
        anchors_at = anchors(s, a, b, ctr)
        bounds = []
        for i in range(a, b):
            s.pose(i)
            bounds.append(witness(s, i))
        dist, num, sep = zip(*bounds)
        band = mask(a, b, checks)
        np.save(CACHE / f"{name}_v3_far.npy", band)
        details = dict(
            anchors=anchors_at,
            furthest_mm=np.max(dist, 0).tolist(),
            displaced_vertex_frames=np.sum(num, 0).tolist(),
            witness_gap_max=float(max(sep)),
            mask_pixels=int(band.sum()),
        )
        print(name, details, flush=True)
        result["shots"][name] = details
    (OUT / "preview_v3_stability.json").write_text(json.dumps(result, indent=1))
    assert max(max(q["furthest_mm"]) for q in result["shots"].values()) < 60


if __name__ == "__main__":
    main()
