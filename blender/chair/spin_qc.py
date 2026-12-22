"""Track metalworking traces in the unlabelled video, independent of lens and orbit."""

import json

import cv2 as cv
import numpy as np

from film import CUTS, FPS, OUT, axis_angle, plan, sample

cv.setNumThreads(1)


def projected_patch(p):
    # Project the annular face BEFORE spin, updating the view and carrier only.
    # The POM surface sits 26.58 units behind the inboard mould lip.
    r, a = np.meshgrid(
        np.linspace(29.2, 35.3, 13), np.arange(360) * np.pi / 180, indexing="ij"
    )
    local = np.stack(
        [np.full_like(r, -26.58), r * np.cos(a), r * np.sin(a)], axis=2
    ) * [0.906, 0.965, 0.965]
    pose = np.diag([-1.0, 1.0, 1.0]) @ axis_angle(sample(p.source)[3:6])
    world = local @ pose.T + p.anchors[0]
    cam = (world - p.eye) @ p.basis.T
    img = (
        [480, 270]
        + p.shift / 2
        + cam[:, :, :2] * [1, -1] * (960 * p.distance / p.width) / (-cam[:, :, 2:])
    )
    return img.astype(np.float32)


def angular_motion(samples):
    """Cross-correlate annular texture 0.2 s apart without reading drive angles."""
    gap = FPS // 5
    spectrum = np.fft.rfft(samples, axis=-1)
    correlation = np.fft.irfft(
        (spectrum[gap:] * spectrum[:-gap].conj()).sum(axis=1), axis=1
    )
    # Signed angle in degrees. Include backwards motion and stationary matches.
    shifts = np.argmax(np.roll(correlation, 90, axis=1)[:, :181], axis=1) - 90
    # Leave both 0.42-second acceleration ramps out of the cruise statistic.
    cruise = shifts[14:-14]
    return {
        "frame_gap": gap,
        "cruise_percentiles_deg": np.percentile(cruise, [5, 50, 95]).tolist(),
        "cruise_rpm": float(np.median(cruise)) * FPS / (6 * gap),
        "positive_pairs": int((shifts > 0).sum()),
        "shifts_deg": shifts.tolist(),
    }


def main():
    start, end = CUTS[5:7]
    cap = cv.VideoCapture(str(OUT / "preview_r7_clean.mp4"), cv.CAP_FFMPEG, [cv.CAP_PROP_N_THREADS, 1])
    cap.set(cv.CAP_PROP_POS_FRAMES, start)
    samples = []
    tiles = []
    turns = []
    for i in range(start, end):
        ok, bgr = cap.read()
        assert ok
        p = plan(i)
        xy = projected_patch(p)
        patch = cv.remap(
            cv.cvtColor(bgr, cv.COLOR_BGR2GRAY), xy, None, cv.INTER_LINEAR
        ).astype(float)
        # Bandpass along circumference to suppress the key light gradient.
        samples.append(
            patch - np.mean([np.roll(patch, j, 1) for j in range(-13, 14)], axis=0)
        )
        turns.append(round(np.degrees(p.spin)))
        if (i - start) % 15 == 0:
            x, y = np.mean(xy, axis=(0, 1)).round().astype(int)
            tile = bgr[y - 127 : y + 127, x - 127 : x + 127]
            assert tile.shape[:2] == (254, 254)
            tile = cv.copyMakeBorder(
                tile, 28, 4, 4, 4, cv.BORDER_CONSTANT, value=(21, 17, 19)
            )
            cv.putText(
                tile,
                f"{i / 30:.2f}s  /  f{i}",
                (8, 19),
                cv.FONT_HERSHEY_SIMPLEX,
                0.5,
                (242, 242, 242),
                1,
                cv.LINE_AA,
            )
            tiles.append(tile)
    cap.release()
    sheet = np.vstack([np.hstack(tiles[j : j + 4]) for j in (0, 4)])
    cv.imwrite(str(OUT / "rotation_r7.jpg"), sheet, [cv.IMWRITE_JPEG_QUALITY, 97])
    a = np.asarray(samples)
    # Fixed lighting and occlusion stay at the same angle. Remove their median.
    a -= np.median(a, axis=0)

    def aligned(sign):
        stack = np.stack([np.roll(b, sign * t, axis=1) for b, t in zip(a, turns)])
        return float(np.sqrt(np.mean(np.mean(stack, axis=0) ** 2)))

    levels = {"forward": aligned(-1), "static": aligned(0), "reverse": aligned(1)}
    print(levels)
    levels["texture"] = angular_motion(a)
    (OUT / "rotation_r7.json").write_text(json.dumps(levels, indent=2))


if __name__ == "__main__":
    main()
