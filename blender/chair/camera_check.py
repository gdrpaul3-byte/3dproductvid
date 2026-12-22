"""Audit absolute camera transforms, measured rocker paths and tracked indicators."""

import csv
import json

import numpy as np

from calibration import M, f
from film import OUT, TOTAL, plan
from film_edit import roller_hulls
from film_verify import fit

SHOTS = ((0, 90), (90, 369), (369, 531), (531, 651), (651, 810), (810, 900))
NAMES = ("yaw", "pitch", "roll", "horizontal_fov", "distance")


def cameras():
    # Captured from the current working copy of plan() before the R7 edits.
    with np.load(OUT / "camera_r6_baseline.npz") as packed:
        old = dict(packed)
    series = [plan(i) for i in range(TOTAL)]
    new = {k: np.stack([getattr(p, k) for p in series]) for k in old}
    return old, new


def optics(camera):
    b = camera["basis"]
    z = b[:, 2, :]
    return np.column_stack(
        (
            np.degrees(np.arctan2(z[:, 0], z[:, 2])),
            np.degrees(np.arcsin(z[:, 1])),
            np.degrees(np.arctan2(b[:, 0, 1], b[:, 1, 1])),
            np.degrees(2 * np.arctan(camera["width"] / (2 * camera["distance"]))),
            camera["distance"],
        )
    )


def project(camera, xyz):
    delta = np.array(xyz) - camera["eye"]
    xyz = np.einsum("ijk,ik->ij", camera["basis"], delta)
    scale = -960 * camera["distance"] / camera["width"] / xyz[:, 2]
    return (
        xyz[:, :2] * [1.0, -1.0] * scale[:, None] + [480.0, 270.0] + camera["shift"] / 2
    )


def landmarks():
    data = json.loads((OUT / "film_r7_clearance.json").read_text())
    return data["scenes"][0]["landmarks"]


def reversals(v):
    delta = np.diff(v)
    signs = np.sign(delta[np.abs(delta) > 1e-8])
    return int(np.count_nonzero(np.diff(signs)))


def analysis(cam, label):
    points = {k: project(cam, x["world"]) for k, x in landmarks().items()}
    values = optics(cam)
    table = []
    for a, b in SHOTS:
        section = {
            key: {"min": float(min(x)), "max": float(max(x)), "reversals": reversals(x)}
            for key, x in zip(NAMES, values[a:b].T)
        }
        path = cam["eye"][a:b]
        basis = cam["basis"][a]
        dt = (path - path[0]) @ basis.T
        drift = float(np.linalg.norm(dt[:, :2], axis=1).max())
        if label == "r7":
            assert drift < 1.0e-8
            assert np.max(np.ptp(values[a:b, :4], axis=0)) < 1.0e-8
            assert np.max(np.ptp(cam["shift"][a:b], axis=0)) == 0
            assert all(z["reversals"] == 0 for z in section.values())
            if a in [90, 369, 531]:
                assert np.ptp(path, axis=0).max() == 0
                assert all(np.ptp(q[a:b], axis=0).max() == 0 for q in points.values())
            if a == 651:
                assert np.all(np.diff(values[a:b, 4]) > 0)
        table.append(
            {
                "first": a,
                "stop": b,
                "axes": section,
                "lateral_drift": drift,
                "fixed": {
                    key: {
                        "span_px": np.ptp(x[a:b], axis=0).tolist(),
                        "diameter_px": float(max(np.linalg.norm(x[a:b]-q,axis=1).max()
                                                for q in x[a:b])),
                        "reversals": [reversals(c) for c in x[a:b].T],
                    }
                    for key, x in points.items()
                },
            }
        )
    return table, np.column_stack([values, cam["eye"], *points.values()])


def rocker(xyz):
    # Fit the measured separation in the original calibrated view, at 30 fps.
    ref = xyz @ M.T
    x = f * ref[:, :, 0] / (f - ref[:, :, 2])
    result = fit(x[:, 2:] - x[:, :2])
    for k in (2, 3):
        d = np.diff(xyz, n=k, axis=0)
        result[f"delta{k}_rms_mm"] = float(np.sqrt(np.mean(d * d)) * 0.43)
    return result


def leaders():
    with (OUT / "film_r7_anchors.csv").open() as fp:
        rows = list(csv.DictReader(fp))
    result = {}
    for title in sorted({row["callout"] for row in rows if row["callout"]}):
        entries = [e for e in rows if e["callout"] == title]
        uv = np.array([[float(e[c]) for c in ("u", "v")] for e in entries])
        shots = [plan(int(e["frame"])) for e in entries]
        roller = 2 if shots[0].shot in (3, 4) else 0
        origin = np.stack([p.xy(p.anchors[roller]) for p in shots])
        rel = uv - origin
        result[title] = {
            "n": len(uv),
            "relative_max_step_px": float(
                np.linalg.norm(np.diff(rel, axis=0), axis=1).max()
            ),
            "relative_jerk_rms_px": float(
                np.sqrt(np.mean(np.diff(rel, n=3, axis=0) ** 2))
            ),
            "span_px": np.ptp(uv, axis=0).tolist(),
        }
    return result


def main():
    report = {"shots": {}, "motion": {}}
    data = []
    header = ["frame"]
    original, revised = cameras()
    for tag, c in zip(("r6", "r7"), (original, revised)):
        result, series = analysis(c, tag)
        report["shots"][tag] = result
        data.append(series)
        header.extend(tag + "_" + k for k in [*NAMES, "eye_x", "eye_y", "eye_z"])
        header.extend(
            tag + "_" + k + "_" + axis for k in landmarks() for axis in ("x", "y")
        )
        report["motion"][tag] = rocker(c["anchors"][189:369])
        report["motion"][tag]["wide"] = rocker(c["anchors"][651:810])
        close = c["anchors"][810:865]
        report["motion"][tag]["return_delta3_rms_mm"] = float(
            np.sqrt(np.mean(np.diff(close, n=3, axis=0) ** 2)) * 0.43
        )
    np.savetxt(
        OUT / "camera_r7.csv",
        np.column_stack([np.arange(TOTAL), *data]),
        delimiter=",",
        header=",".join(header),
        comments="",
        fmt=["%d"] + ["%.9f"] * (len(header) - 1),
    )
    bounds = np.vstack([np.vstack(roller_hulls(plan(i))) for i in range(90, 369)])
    report["front_safety_px"] = np.r_[
        bounds.min(0), [960, 540] - bounds.max(0)
    ].tolist()
    assert min(report["front_safety_px"]) > 40
    report["lift_mm"] = float(np.ptp([plan(i).car[1] for i in range(90, 189)]) * 0.43)
    assert abs(report["lift_mm"] - 41.25) < 0.01
    report["leaders"] = leaders()
    report["path_max_correction_mm"] = float(
        np.linalg.norm(original["anchors"] - revised["anchors"], axis=2).max() * 0.43
    )
    (OUT / "camera_r7.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False)
    )
    print(report["motion"], report["leaders"])
    for k in ["r6", "r7"]:
        print(k, report["shots"][k][1]["fixed"])


if __name__ == "__main__":
    main()
