"""Kinematic and edit checks from the decoded preview. No renders."""

import csv
import itertools
import json

import cv2
import numpy as np

from calibration import M, f
from film import CACHE, CUTS, DARK, FPS, OUT, REELS, TOTAL, plan
from film_edit import reader


def fit(width):
    def score(t):
        a = 2 * np.pi * np.arange(len(width)) / FPS / t
        mat = np.stack([np.ones(len(a)), np.cos(a), np.sin(a)], axis=1)
        b, c, s = np.linalg.lstsq(mat, width, rcond=None)[0]
        phase = np.degrees(np.arctan2(s, c))
        err = mat @ np.array([b, c, s]) - width
        return (
            np.sum(err**2),
            float((phase[0] - phase[1]) % 360),
            np.hypot(c, s).tolist(),
            np.sqrt(np.mean(err**2, axis=0)).tolist(),
        )

    # One fundamental in this measured interval. Keep the validation runnable
    # with just NumPy, Pillow and OpenCV on the system Python.
    lo, hi = 2.4, 3.1
    for _ in range(44):
        step = (hi - lo) / 3
        if score(lo + step)[0] < score(hi - step)[0]:
            hi -= step
        else:
            lo += step
    t = (lo + hi) / 2
    _, lead, amplitude, residual = score(t)
    return {
        "period_s": float(t),
        "lower_lead_deg": lead,
        "amplitude": amplitude,
        "rms": residual,
    }


def roller_centres(im, index):
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, (119, 50, 43), (156, 255, 255))
    _n, _lab, stats, _c = cv2.connectedComponentsWithStats(mask)
    boxes = stats[1:][stats[1:, -1] > 1400]
    assert len(boxes) == 4, (index, boxes)
    return boxes[:, :2] + 0.5 * boxes[:, 2:4]


def measure_travel(path, frames):
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    try:
        centres = []
        for i in frames:
            cap.set(cv2.CAP_PROP_POS_FRAMES, i)
            ok, im = cap.read()
            assert ok and im.shape == (540, 960, 3)
            xy = roller_centres(im, i)
            # Return left upper, left lower, right upper, right lower.
            a, b = np.split(xy[np.argsort(xy[:, 0])], 2)
            centres.append(np.vstack([a[np.argsort(a[:, 1])], b[np.argsort(b[:, 1])]]))
        dy = (centres[1] - centres[0])[:, 1]
        return {
            "frames": frames,
            "displacement_y": dy.tolist(),
            "mean_px": float(np.mean(dy)),
        }
    finally:
        cap.release()


def inspect_kn(frames, count=180):
    er = []
    widths = []
    nominal = []
    for j, im in enumerate(frames):
        mid = roller_centres(im, j)
        p = plan(CUTS[3] + j)
        gt = np.array([p.xy(t) for t in p.anchors])
        ix = np.linalg.norm(gt[:, None, :] - mid[None, :, :], axis=2).argmin(axis=1)
        assert len(set(ix)) == 4
        mid = mid[ix]
        er.append(np.linalg.norm(mid - gt, axis=1))
        widths.append(mid[2:, 0] - mid[:2, 0])
        # Return to fixed reference projection to separate width from camera motion.
        projected = (M @ p.anchors.T).T
        x = projected[:, 0] * f / (f - projected[:, 2])
        nominal.append(x[2:] - x[:2])
    assert len(er) == count
    return {
        "frames": len(er),
        "reference_view": fit(nominal),
        "preview": fit(widths),
        "projected_distance_mean": float(np.mean(er)),
        "projected_distance_peak": float(np.max(er)),
    }


def worst_centre():
    """Keep the raw worst detection visible including connected reflections."""
    candidate = None
    for offset, img in enumerate(reader(CACHE / "knead.mkv")):
        i = CUTS[3] + offset
        p = plan(i)
        targets = np.array([p.xy(point) for point in p.anchors])
        centres = roller_centres(img, i)
        distances = np.linalg.norm(targets[:, None] - centres[None], axis=2)
        k = np.argmax(distances.min(axis=1))
        j = np.argmin(distances[k])
        value = float(distances[k, j])
        if candidate is None or candidate[0] < value:
            candidate = (value, i, img, targets[k], centres[j], int(k))
    value, i, img, xy, box, k = candidate
    x, y = np.rint(xy).astype(int) - [100, 100]
    roi = img[y : y + 200, x : x + 200]
    mask = cv2.inRange(
        cv2.cvtColor(roi, cv2.COLOR_BGR2HSV), (119, 50, 43), (156, 255, 255)
    )
    tile = cv2.resize(
        np.hstack([roi, cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)]),
        None,
        fx=3,
        fy=3,
        interpolation=cv2.INTER_NEAREST,
    )
    for dx in [0, 600]:
        for point, color in [(xy, (255, 202, 40)), (box, (30, 80, 248))]:
            pos = tuple(np.rint((point - [x, y]) * 3).astype(int) + [dx, 0])
            cv2.drawMarker(tile, pos, color, cv2.MARKER_CROSS, 21, 3)
    assert cv2.imwrite(str(OUT / "centre_r7_peak.png"), tile)
    return {
        "frame": i,
        "roller": k,
        "rig_px": xy.tolist(),
        "mask_px": box.tolist(),
        "error_px": value,
    }


def measure():
    result = {}
    shots = []
    plans = [plan(i) for i in range(TOTAL)]
    for a, b in zip(CUTS, CUTS[1:]):
        frames = plans[a:b]
        bases = np.stack([p.basis for p in frames])
        # Frobenius chord length of two rotations is 2 sqrt(2) sin(theta / 2).
        chord = np.linalg.norm(np.diff(bases, axis=0), axis=(1, 2))
        distance = float(np.degrees(2*np.arcsin(np.clip(chord/np.sqrt(8),0,1))).sum())
        assert distance <= 25, (a, b, distance)
        angles = [p.source for p in frames]
        depth = [p.depth for p in frames]
        travel = [p.car[1] for p in frames]
        spin = [p.spin for p in frames]
        spans = np.ptp(np.array([travel, angles, depth, spin]), axis=1)
        assert int(np.count_nonzero(spans > 0.0001)) <= 1
        shots.append(
            {"frames": [a, b - 1], "orbit_deg": distance, "channels": spans.tolist()}
        )
    result["shots"] = shots
    # Evaluate channel changes and distinguish deliberate cuts from in-shot zoom.
    channels = np.array([[*p.car, p.source, p.depth, p.spin] for p in plans])
    changed = np.any(np.abs(np.diff(channels, axis=0)) > 1e-8, axis=1)
    result["changing_mechanism_steps"] = int(changed.sum())
    result["still_mechanism_seconds"] = (TOTAL - int(changed.sum())) / FPS
    for k, (a, b) in REELS.items():
        seg = plans[a:b]
        assert all(p.chair == float(k not in DARK) for p in seg)
        width = np.array([p.width for p in seg])
        if k in ("wide", "close"):
            assert np.min(np.diff(width)) >= -1e-6
        if k == "wide":
            assert all(p.source - q.source == 1 for q, p in zip(seg,seg[1:]))
        shots[seg[0].shot].update(
            {
                "stage": k,
                "max_width_step_percent": 100
                * float(np.max(np.abs(np.diff(width) / width[:-1]))),
                "width_range": [float(width.min()), float(width.max())],
            }
        )
    with (OUT / "film_r7_anchors.csv").open() as fp:
        anchors = list(csv.DictReader(fp))
    assert len(anchors) == TOTAL
    result["callouts"] = {}
    for name in sorted({a["callout"] for a in anchors if a["callout"]}):
        entries = [a for a in anchors if a["callout"] == name]
        result["callouts"][name] = {
            "frames": len(entries),
            "solid": sum(float(a["opacity"]) >= 0.999999 for a in entries),
            "min_margin": min(
                min(
                    int(a["left"]),
                    int(a["top"]),
                    960 - int(a["right"]),
                    540 - int(a["bottom"]),
                )
                for a in entries
            ),
            "overlaps": {
                k: sum(int(a[k]) for a in entries)
                for k in [
                    "label_roller",
                    "missing_surface",
                    "label_line",
                    "badge_purple_pixels",
                ]
            },
        }
    # Compare the local, measured travel.
    # Track the finished clean encode so an overlay never contributes to HSV.
    clean = OUT / "preview_r7_clean.mp4"
    result["tracking_source"] = clean.name
    result["lift"] = measure_travel(clean, [120, 162])
    im = reader(clean)

    def select():
        for i, img in enumerate(im):
            if CUTS[3] <= i < CUTS[4] - 5:  # outgoing exposure dip
                yield img

    result["knead"] = inspect_kn(select(), 175)
    if (CACHE / "knead.mkv").is_file():
        result["knead_raw"] = inspect_kn(reader(CACHE / "knead.mkv"))
        result["worst_centre"] = worst_centre()
        result["knead_common_150"] = inspect_kn(
            itertools.islice(reader(CACHE / "knead.mkv"), 150), 150
        )
    cap = cv2.VideoCapture(str(OUT / "preview_r7.mp4"), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    assert int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) == TOTAL
    assert abs(cap.get(cv2.CAP_PROP_FPS) - FPS) < 1.0e-6
    cap.release()
    delta = np.loadtxt(OUT / "preview_r7_delta.csv", skiprows=1, delimiter=",")
    # A two-second window including the slowest ease still has to change.
    assert len(delta) == 899
    result["min_two_second_delta_sum"] = float(
        np.min(np.convolve(delta[:, 1], np.ones(59), "valid"))
    )
    assert result["min_two_second_delta_sum"] > 0
    result["changes"] = {str(k): float(delta[k - 1, 1]) for k in CUTS[1:-1]}
    result["max_cover_change"] = float(
        np.max(np.abs(np.diff([p.cover for p in plans])))
    )
    amp = np.array([p.xy(p.anchors[2]) for p in plans[CUTS[4] : CUTS[5]]])
    result["depth_screen_span_px"] = np.ptp(amp, axis=0).tolist()
    result["max_carriage_travel"] = np.ptp([p.car for p in plans], axis=0).tolist()
    result["preview_times"] = {}
    for file in (CACHE / (name+".json") for name in REELS):
        if not file.is_file():
            continue
        data = json.loads(file.read_text())
        result["preview_times"][file.stem] = {
            "total": data["total"],
            "mean": float(np.mean(data["times"])),
            "spp": data["spp"],
        }
    (OUT / "film_r7_metrics.json").write_text(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    print(json.dumps(measure(), indent=2))
