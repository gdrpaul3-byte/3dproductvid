"""End-to-end decode, fixed-camera skin checks, depth counts, sheet generation."""

import math, subprocess, json, hashlib
import numpy as np
import cv2
from refs4 import FF
from movie4 import box, names, label, CACHE, OUT, shot
from camera4 import camera


def read(name):
    return json.loads((OUT / name).read_text())


def fit(span):
    # An independent shared-frequency least squares search.
    t = np.arange(len(span)) / 30
    best = None
    for k in range(25000, 30001):
        theta = math.tau * t / (k / 10000)
        design = np.column_stack((np.ones(len(t)), np.cos(theta), np.sin(theta)))
        coeff = np.linalg.lstsq(design, span, rcond=None)[0]
        err = np.mean((design @ coeff - span) ** 2)
        if best is None or err < best[0]:
            a = np.degrees(np.arctan2(coeff[2], coeff[1]))
            best = (err, k / 10000, (a[0] - a[1]) % 360)
    return dict(period_sec=best[1], lower_lead_deg=best[2], rmse=best[0] ** 0.5)


def components(im):
    b, g, r = cv2.split(im.astype("i"))
    fg = ((b - r > 23) & (r - g > 7) & (b > 124)).astype("uint8")
    n, _, stats, p = cv2.connectedComponentsWithStats(
        cv2.morphologyEx(fg, cv2.MORPH_CLOSE, np.ones((5, 5), "uint8"))
    )
    area = stats[1:, 4]
    keep = area > 780
    pts = p[1:][keep]
    if len(pts) == 4:
        pts = pts[np.argsort(pts[:, 1])]
        return list(map(float, [np.linalg.norm(row[0] - row[1]) for row in [pts[:2], pts[2:]]]))
    return []


def project(i, v):
    e, r, w, d, _ = camera(i)
    x, y, z = ((v - e) @ r.T).T
    return np.stack([479.5 - x * 960 * d / w / z, 269.5 + y * 960 * d / w / z], 1).astype("f")


def tracking(a, b):
    # Use the uncompressed rest mesh. Track every chosen sample through the
    # locked camera. Discard points that leave the frame or approach the rig.
    points = np.load(CACHE / (shot(a) + "_material4.npy"))
    xy = np.stack([project(i, points) for i in range(a, b)])
    minx = 560 if a == 0 else 590 if a == 120 else 802
    ok = (
        (xy[:, :, 0].min(0) > minx)
        & (xy[:, :, 0].max(0) < 954)
        & (xy[:, :, 1].min(0) > 8)
        & (xy[:, :, 1].max(0) < 527)
    )
    assert ok.sum() > 10, (a, len(points), ok.sum())
    return xy[:, ok, :]


def sheet(sequence, count, size, title, bank):
    def tile(i):
        return cv2.resize(bank[i], (size, size * 9 // 16), interpolation=cv2.INTER_AREA)

    mat = np.vstack(
        [np.hstack([tile(i) for i in sequence[j : j + count]]) for j in range(0, len(sequence), count)]
    )
    cv2.imwrite(str(OUT / title), mat, [cv2.IMWRITE_JPEG_QUALITY, 96])


def stats(seq):
    a = np.array(seq)
    return [float(a.min()), float(a.mean()), float(a.max())]


def validate():
    rows = read("preview_v4_depth.json")["rows"]
    checks = read("preview_v4_checks.json")
    gaps = read("preview_v4_clearance.json")
    assert len(checks) == len(gaps) == len(rows) == 300
    assert len({q["bone_sha256"] for q in checks}) == 1 and all(not q["intersections"] for q in checks)
    assert min(min(g["clearance_y"]) for g in gaps) > 0
    assert max(r["max_rgb_error"] for r in rows) < 0.001
    assert all(r["body"] == 1 for r in rows)
    assert min(min(r["margin"]) for r in rows) > 0
    for a, b, top in [(0, 120, 61), (120, 195, 158), (195, 300, 240)]:
        for key in ("angles", "camera_basis", "width", "distance_mm", "eye_mm", "fov_x_deg"):
            assert np.max(np.ptp(np.array([r[key] for r in rows[a:b]]), axis=0)) == 0
        d = np.array([r["skin"] for r in checks[a:b]])
        if a==195:
            assert np.min(d)>5.0
            continue
        assert d[0] == d[-1] == 0 and d.argmax() + a == top
        assert np.all(np.diff(d[: top - a + 1]) >= 0) and np.all(np.diff(d[top - a :]) <= 0)
    for a, b in [(0, 120), (195, 300)]:
        assert min(min(r["visible_treads"]) for r in rows[a:b]) > 0
    c = np.asarray([q["centres"] for q in checks])
    spin = np.asarray([q["spin"] for q in checks])
    assert (np.diff(spin[120:195], axis=0) * np.diff(c[120:195, :, 2], axis=0) > 0).all()
    assert np.min(np.max(np.abs(np.diff(c[195:],axis=0)),axis=(1,2)))>.01
    physical = fit(c[195:, 2:, 0] - c[195:, :2, 0])
    assert abs(physical["period_sec"] - 2.726) < 0.0001 and abs(physical["lower_lead_deg"] - 71.9) < 0.01
    assert abs(np.ptp([q["z"] for q in checks]) - 41.25) < 1e-5
    overview = [0, 14, 34, 61, 88, 116, 120, 138, 158, 181, 194, 206, 222, 240, 267, 281, 292, 299]
    cuts = [*range(105, 135, 3), *range(180, 210, 3), *range(240, 300, 3)]
    videos = {}
    decoders = []
    for name in names:
        path = str(OUT / name)
        text = subprocess.run(
            [FF, "-hide_banner", "-i", path, "-map", "0:v", "-f", "null", "-"],
            stderr=subprocess.PIPE,
            check=True,
        ).stderr.decode()
        assert (
            all(t in text for t in ["960x540", "30 fps", "00:00:10.00", "Video: h264"])
            and "Audio:" not in text
        )
        videos[name] = dict(
            bytes=(OUT / name).stat().st_size,
            sha256=hashlib.sha256((OUT / name).read_bytes()).hexdigest(),
            spec=[u.strip() for u in text.splitlines() if "Video: h264" in u or "Duration:" in u],
        )
        decoders.append(
            subprocess.Popen(
                [FF, "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "bgr24", "pipe:1"],
                stdout=subprocess.PIPE,
            )
        )
    samples = {}
    notice = {}
    hpdelta = []
    contrast = []
    spans = []
    signal = []
    dotN = []
    x, y, u, v = box
    mask = label()[0][:, :, 0] > 0.7
    for i in range(300):
        clean, marked = [
            np.frombuffer(d.stdout.read(960 * 540 * 3), "uint8").reshape(540, 960, 3) for d in decoders
        ]
        if i in cuts + overview or i >= 292:
            samples[i] = clean
        if i in [61, 158, 240]:
            notice[i] = marked
        if i >= 195:
            spans.append(components(clean))
        contrast.append(float(np.mean((marked[y:v, x:u].astype("f") - clean[y:v, x:u])[mask])))
        if i in [0, 120, 195]:
            base = i
            uv = tracking(i, {0: 120, 120: 195, 195: 300}[i])
            dotN.append(uv.shape[1])
            prev = None
        gray = cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY).astype("f")
        hp = gray - cv2.GaussianBlur(gray, (0, 0), 1.29)
        points = uv[i - base].reshape(1, -1, 2)
        z = cv2.remap(hp, points, None, cv2.INTER_LINEAR)
        hpdelta.append(float(np.mean(abs(z - prev))) if prev is not None else 0.0)
        signal.append(float(z.mean()))
        prev = z
    for decoder in decoders:
        assert not decoder.stdout.read(1) and decoder.wait() == 0
    assert min(contrast) > 25
    sheet(overview, 3, 464, "preview_v4_contact.jpg", samples)
    sheet(cuts, 5, 320, "preview_v4_transitions_01s.jpg", samples)
    sheet([61, 158, 240], 1, 864, "preview_v4_caption.jpg", notice)
    sheet(list(range(292, 300)), 4, 368, "preview_v4_tail.jpg", samples)
    result = dict(
        videos=videos,
        frames=300,
        physical=physical,
        all_four_count=sum(len(x) == 2 for x in spans),
        decoded_motion=fit(np.array(spans)) if all(spans) else None,
        caption_contrast=stats(contrast),
        safe_padding=[960 - u, 540 - v],
        caption_bbox=cv2.boundingRect((label()[0][:, :, 0] > 0.2).astype("uint8")),
        macro_margin=np.min([q["margin"] for q in rows[120:195]], 0).tolist(),
        total_depth_samples=sum(r["sampled"] for r in rows),
        max_err=max(q["max_rgb_error"] for q in rows),
        overview=overview,
        cuts=cuts,
    )
    result["tail_mae"] = max(
        float(np.mean(abs(samples[i].astype("f") - samples[292]))) for i in range(293, 300)
    )
    for n, (a, b, start, end) in enumerate(
        [(0, 120, 26, 120), (120, 195, 121, 195), (195, 300, 196, 300)]
    ):
        pair_totals = {
            k: np.sum([q["pairs"][k] for q in rows[a:b]], axis=0).tolist() for k in rows[a]["pairs"]
        }
        energy = np.array([q["energy"] for q in rows[a:b]])
        result[shot(a)] = dict(
            pairs=pair_totals,
            tracked=dotN[n],
            peak_energy_step_pct=100 * np.max(abs(np.diff(energy))) / np.mean(energy),
            max_highpass_change=max(hpdelta[start:end]),
            max_mean_signal_change=float(np.max(abs(np.diff(signal[start:end])))),
            visible_pixels_min=np.min([q["visible_treads"] for q in rows[a:b]], axis=0).tolist(),
        )
    result["ending_pairs"] = {
        k: np.sum([q["pairs"][k] for q in rows[292:]], axis=0).tolist() for k in rows[-1]["pairs"]
    }
    assert all(1==len({q["dot_sha"] for q in rows[a:b]}) for a,b in [(0,120),(120,195),(195,300)])
    result["fixed_patch_counts"]=[len({q["raw_sha"] for q in rows[a:b]}) for a,b in [(25,120),(120,195),(195,300)]]
    result["last_pair_mae"]=float(cv2.absdiff(samples[299],samples[298]).mean())
    result["min_tail_mae"]=float(min(cv2.absdiff(samples[i],samples[i-1]).mean() for i in range(293,300)))
    assert result["min_tail_mae"]>0
    result["max_roller_center_error_mm"]=float(max(q["centre_error_mm"] for q in read("preview_v4_cycles.json")))
    result["max_hot_pixels"]=max(q['orange_pixels'] for q in rows[120:195])
    result["rim_rgb_peak"]=rows[158]["rim_rgb"]
    print(json.dumps(result, ensure_ascii=False))
    (OUT / "preview_v4_validation.json").write_text(
        json.dumps(
            dict(summary=result, frame_delta=hpdelta, tracked_signal=signal, colour_spans=spans),
            indent=1,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    validate()
