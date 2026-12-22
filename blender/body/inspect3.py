"""End-to-end decode, fixed-camera skin checks, depth counts, sheet generation."""

import subprocess, json, hashlib
import numpy as np
import cv2
from inspect_movie import fit, read, components, FF
from movie3 import box, names, label, CACHE, OUT, shot
from preview3 import camera


def project(i, v):
    e, r, w, d, _ = camera(i)
    x, y, z = ((v - e) @ r.T).T
    return np.stack([479.5 - x * 960 * d / w / z, 269.5 + y * 960 * d / w / z], 1).astype("f")


def tracking(a, b):
    # Use the uncompressed rest mesh. Track every chosen sample through the
    # locked camera. Discard points that leave the frame or approach the rig.
    points = np.load(CACHE / (shot(a) + "_material3.npy"))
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
    rows = read("preview_v3_depth.json")["rows"]
    checks = read("preview_v3_checks.json")
    gaps = read("preview_v3_clearance.json")
    assert len(checks) == len(gaps) == len(rows) == 300
    assert len({q["bone_sha256"] for q in checks}) == 1 and all(not q["intersections"] for q in checks)
    assert min(min(g["clearance_y"]) for g in gaps) > 0
    assert max(r["max_rgb_error"] for r in rows) < 0.001
    assert all(r["body"] == 0 for r in rows[287:])
    assert min(min(r["margin"]) for r in rows) > 0
    for a, b, top in [(0, 120, 61), (120, 195, 158), (195, 300, 240)]:
        for key in ("angles", "camera_basis", "width", "distance_mm", "eye_mm", "fov_x_deg"):
            assert np.max(np.ptp(np.array([r[key] for r in rows[a:b]]), axis=0)) == 0
        d = np.array([r["skin"] for r in checks[a:b]])
        assert d[0] == d[-1] == 0 and d.argmax() + a == top
        assert np.all(np.diff(d[: top - a + 1]) >= 0) and np.all(np.diff(d[top - a :]) <= 0)
    for a, b in [(0, 120), (195, 300)]:
        assert min(min(r["visible_treads"]) for r in rows[a:b]) > 0
    c = np.asarray([q["centres"] for q in checks])
    spin = np.asarray([q["spin"] for q in checks])
    assert (np.diff(spin[120:195], axis=0) * np.diff(c[120:195, :, 2], axis=0) > 0).all()
    physical = fit(c[195:278, 2:, 0] - c[195:278, :2, 0])
    assert abs(physical["period_sec"] - 2.726) < 0.0001 and abs(physical["lower_lead_deg"] - 71.9) < 0.01
    assert abs(np.ptp([q["z"] for q in checks]) - 41.25) < 1e-5
    overview = [0, 14, 34, 61, 88, 116, 120, 138, 158, 181, 194, 206, 222, 242, 267, 281, 292, 299]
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
        if i in [61, 158, 242]:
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
    sheet(overview, 3, 464, "preview_v3_contact.jpg", samples)
    sheet(cuts, 5, 320, "preview_v3_transitions_01s.jpg", samples)
    sheet([61, 158, 242], 1, 864, "preview_v3_caption.jpg", notice)
    sheet(list(range(292, 300)), 4, 368, "preview_v3_tail.jpg", samples)
    result = dict(
        videos=videos,
        frames=300,
        physical=physical,
        all_four_count=sum(len(x) == 2 for x in spans),
        decoded_motion=fit(np.array(spans[:83])) if all(spans[:83]) else None,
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
        [(0, 120, 26, 120), (120, 195, 121, 195), (195, 300, 196, 261)]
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
    print(json.dumps(result, ensure_ascii=False))
    (OUT / "preview_v3_validation.json").write_text(
        json.dumps(
            dict(summary=result, frame_delta=hpdelta, tracked_signal=signal, colour_spans=spans),
            indent=1,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    validate()
