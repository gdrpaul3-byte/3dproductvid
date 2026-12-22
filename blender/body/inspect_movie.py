"""Measure decoded output, spacing, label, material stability and shot boundaries."""

import subprocess, math
from movie import OUT, CACHE, FF, cv2, np, json, shot, folder, label
from trajectory import lead, period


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
    fg = ((b - r > 23) & (r - g > 13) & (b > 124)).astype("uint8")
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


def validate():
    checks = read("preview_checks.json")
    logs = read("preview_render.json")
    gaps = read("preview_clearance.json")
    assert len(checks) == len(logs["rows"]) == len(gaps) == 300
    assert len({q["bone_sha256"] for q in checks}) == 1 and all(not q["intersections"] for q in checks)
    assert min(min(q["clearance_y"]) for q in gaps) > 0
    c = np.asarray([q["centres"] for q in checks])
    spin = np.asarray([q["spin"] for q in checks])
    assert (np.diff(spin[120:195], axis=0) * np.diff(c[120:195, :, 2], axis=0) > 0).all()
    motion = fit(c[195:, 2:, 0] - c[195:, :2, 0])
    assert abs(motion["period_sec"] - period) < 1e-4 and abs(motion["lower_lead_deg"] - lead) < 0.01
    streams = {}
    decoders = []
    for suffix in ["_clean", ""]:
        name = "preview_body" + suffix + ".mp4"
        path = str(OUT / name)
        probe = subprocess.run(
            [FF, "-hide_banner", "-i", path, "-map", "0:v", "-f", "null", "-"],
            stderr=subprocess.PIPE,
            check=True,
        ).stderr.decode()
        assert (
            all(t in probe for t in ["960x540", "30 fps", "00:00:10.00", "Video: h264"])
            and "Audio:" not in probe
        )
        streams[name] = dict(
            probe=[
                line.strip()
                for line in probe.splitlines()
                if "Duration:" in line or "Video: h264" in line
            ],
            bytes=(OUT / name).stat().st_size,
        )
        decoders.append(
            subprocess.Popen(
                [FF, "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "bgr24", "pipe:1"],
                stdout=subprocess.PIPE,
            )
        )
    cuts = [*range(105, 135, 3), *range(180, 210, 3), *range(270, 300, 3)]
    overview = [0, 17, 39, 60, 79, 111, 120, 136, 158, 178, 195, 222, 243, 271, 299]
    samples = {}
    marked = {}
    spans = []
    flicker = []
    strength = []
    alpha, _ = label()
    alpha = alpha[:, :, 0] > 0.69
    comparison = {}
    for i in range(300):
        clean, caption = [
            np.frombuffer(d.stdout.read(960 * 540 * 3), "uint8").reshape(540, 960, 3) for d in decoders
        ]
        if i in overview + cuts:
            samples[i] = clean
        if i in [56, 158, 243]:
            marked[i] = caption
        if i >= 195:
            spans.append(components(clean))
        difference = caption[-51:, -236:].astype("f") - clean[-51:, -236:].astype("f")
        strength.append(float(difference[alpha].mean()))
        if i in [56, 158, 243]:
            still = cv2.imread(str(folder / (shot(i) + ".png")))
            comparison[shot(i)] = float(cv2.PSNR(clean, still))
        if i in [0, 120, 195]:
            dot = np.load(CACHE / (shot(i) + "_dot.npy"))
            h, w = dot.shape
            y, x = np.ogrid[:h, :w]
            roi = [(x > 588) & (y < 260), (x > 593) & (y > 28) & (y < 486), (x > 680) & (y < 466)][
                [0, 120, 195].index(i)
            ]
            dots = (dot > 0.24) & roi
            if dots.sum() < 50:
                dots = (dot > 0.08) & roi
            prev = None
        lum = cv2.cvtColor(clean, cv2.COLOR_BGR2GRAY).astype("f")
        hp = (lum - cv2.GaussianBlur(lum, (0, 0), 1.1))[dots]
        flicker.append(
            dict(
                frame=i,
                n=int(dots.sum()),
                highpass_delta=None if prev is None else float(np.mean(abs(hp - prev))),
            )
        )
        prev = hp
    for decoder in decoders:
        assert not decoder.stdout.read(1) and decoder.wait() == 0
    assert min(strength) > 20

    def sheet(sequence, count, size, title, bank=samples):
        w = size
        h = w * 9 // 16

        def tile(i):
            return cv2.resize(bank[i], (w, h), interpolation=cv2.INTER_AREA)

        mat = np.vstack(
            [
                np.hstack([tile(i) for i in sequence[j : j + count]])
                for j in range(0, len(sequence), count)
            ]
        )
        cv2.imwrite(str(OUT / title), mat, [cv2.IMWRITE_JPEG_QUALITY, 96])

    sheet(overview, 3, 512, "preview_contact.jpg")
    sheet(cuts, 5, 352, "preview_transitions_01s.jpg")
    sheet([56, 158, 243], 1, 864, "preview_caption.jpg", marked)
    summary = dict(
        streams=streams,
        frame_count=300,
        physical=motion,
        four_visible=sum(len(s) == 2 for s in spans),
        caption_min_delta=min(strength),
        centroid=fit(np.array(spans)) if all(spans) else None,
        psnr=comparison,
        overview=overview,
        cuts=cuts,
        per_shot={},
    )
    for start, end in [(0, 120), (120, 195), (195, 300)]:
        a = logs["rows"][start:end]
        summary["per_shot"][shot(start)] = dict(
            seconds=np.mean([x["seconds"] for x in a]),
            dot_energy_swing_pct=100 * np.ptp([x["dot_energy"] for x in a]) / a[0]["dot_energy"],
            max_pixels_over_10pct=max(x["dot_over_10pct"] for x in a),
            dot_samples=flicker[start]["n"],
            max_decoded_hp_delta=max(x["highpass_delta"] for x in flicker[start + 1 : end]),
        )
    print(json.dumps(summary, indent=1))
    (OUT / "preview_validation.json").write_text(
        json.dumps(dict(summary=summary, flicker=flicker, spans=spans), indent=1, allow_nan=False)
    )


if __name__ == "__main__":
    validate()
