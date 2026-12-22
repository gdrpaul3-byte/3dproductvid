"""Independent R4/R5 measurements on finished movies and reference crops."""

import csv
import json

import cv2 as cv
import numpy as np

from film import FPS, OUT, TOTAL, plan
from film_edit import reader

PREV = OUT.parent / "massage_chair_r4"
CUT_FRAMES = (90, 369, 531, 651, 810)


def compare_edits():
    """Show the same frame of each edit, keeping screen magnification equal."""
    for plain, name, indices, left, right in [
        (True, "compare_belt", (657, 704, 755, 804), 130, 830),
        (False, "compare_callouts", (120, 225, 390, 585), 0, 960),
    ]:
        columns = []
        for revision, folder in [(4, PREV), (5, OUT)]:
            suffix = "_clean" if plain else ""
            movie = folder / f"preview_r{revision}{suffix}.mp4"
            tiles = []
            for i, bgr in enumerate(reader(movie)):
                if i not in indices:
                    continue
                tile = cv.copyMakeBorder(
                    bgr[:, left:right],
                    30,
                    2,
                    2,
                    2,
                    cv.BORDER_CONSTANT,
                    value=(22, 18, 18),
                )
                cv.putText(
                    tile,
                    f"R{revision}   /   {i / FPS:.2f} s    f{i}",
                    (12, 21),
                    cv.FONT_HERSHEY_SIMPLEX,
                    0.58,
                    (238, 231, 235),
                    1,
                    cv.LINE_AA,
                )
                tiles.append(tile)
            assert len(tiles) == len(indices)
            columns.append(np.vstack(tiles))
        assert cv.imwrite(
            str(OUT / (name + ".jpg")),
            np.hstack(columns),
            [cv.IMWRITE_JPEG_QUALITY, 97],
        )


def video(directory, version, plain):
    tag = f"preview_r{version}" + ("_clean" if plain else "")
    file = directory / (tag + ".mp4")
    cap = cv.VideoCapture(str(file))
    assert cap.get(cv.CAP_PROP_FRAME_COUNT) == TOTAL and cap.get(cv.CAP_PROP_FPS) == FPS
    cap.release()
    result = {}
    area = {}
    coords = {}
    picks = []
    frames = [
        0,
        50,
        89,
        90,
        120,
        162,
        225,
        330,
        390,
        450,
        555,
        615,
        651,
        777,
        805,
        809,
        810,
        899,
    ]
    tbl = directory / f"film_r{version}_anchors.csv"
    with tbl.open() as f:
        anchors = list(csv.DictReader(f))
    visible = {}
    previous = None
    means = []
    for i, bgr in enumerate(reader(file)):
        assert bgr.shape == (540, 960, 3)
        y = cv.cvtColor(bgr, cv.COLOR_BGR2GRAY)
        means.append(float(np.mean(y)))
        if previous is not None:
            result[i] = float(cv.absdiff(previous, bgr).mean())
        previous = bgr
        if not plain and version == 5 and i in frames:
            tile = cv.resize(bgr, (480, 270), interpolation=cv.INTER_AREA)
            bar = cv.copyMakeBorder(
                tile, 23, 2, 2, 2, cv.BORDER_CONSTANT, value=(22, 18, 18)
            )
            cv.putText(
                bar,
                f"f{i:03}   {i / 30:.2f}s",
                (8, 17),
                cv.FONT_HERSHEY_SIMPLEX,
                0.49,
                (239, 236, 241),
                1,
                cv.LINE_AA,
            )
            picks.append(bar)
        if plain and (anchors[i]["callout"] or i in (775, 800, 804, 805, 809)):
            v = cv.inRange(
                cv.cvtColor(bgr, cv.COLOR_BGR2HSV), (119, 50, 43), (156, 255, 255)
            )
            _, labels, stats, _ = cv.connectedComponentsWithStats(v)
            region = stats[:, -1].copy()
            region[0] = 0
            mask = (region[labels] > 1400).astype(np.uint8)
            if i in (775, 800, 804, 805, 809):
                area[i] = int(mask.sum())
                continue
            row = anchors[i]
            px, py = np.rint([float(row[c]) for c in ("u", "v")]).astype(int)
            gap = float(
                cv.distanceTransform(1 - mask, cv.DIST_L2, cv.DIST_MASK_PRECISE)[py, px]
            )
            visible[i] = [row["callout"], gap]
            coords.setdefault(row["callout"], []).append(gap)
    assert len(means) == TOTAL
    if picks:
        cv.imwrite(
            str(OUT / "preview_r5_check.jpg"),
            np.vstack([np.hstack(picks[i : i + 3]) for i in range(0, len(picks), 3)]),
            [cv.IMWRITE_JPEG_QUALITY, 97],
        )
    if visible:
        with (OUT / f"targets_r{version}_decoded.csv").open("w") as f:
            w = csv.writer(f)
            w.writerow(["frame", "label", "distance_to_purple_px"])
            w.writerows([[i, *v] for i, v in visible.items()])
    return {
        "frames": len(means),
        "dark_area_px": area,
        "sample_luma": {
            i: round(means[i], 4)
            for i in [*range(86, 95), 368, 369, 650, 651, 809, 810]
        },
        "cuts": {
            k: {
                "rgb": result[k],
                "brightness": abs(means[k] - means[k - 1]),
                "peak_near": max(result[j] for j in range(k - 5, k + 6)),
            }
            for k in CUT_FRAMES
        },
        "reveal_steps": {i: result[i] for i in range(86, 95)},
        "lift_peak_f165_188": max(result[i] for i in range(165, 189)),
        "lift_peak_f165_223": max(result[i] for i in range(165, 224)),
        "gap_to_mask_px": {
            name: [min(ns), float(np.median(ns)), max(ns), int(np.count_nonzero(ns))]
            for name, ns in coords.items()
        },
    }


def seam():
    sheet = []
    luma = {}
    for suffix, path in (("R4", PREV), ("R5", OUT)):
        blocks = []
        for name, (x, y, w, h) in [
            ("match_ref", (907, 0, 780, 160)),
            ("xray_reveal", (563, 0, 780, 160)),
        ]:
            a = cv.imread(str(path / "qc" / (name + ".png")))
            l, t, r, b = (
                (1270, 0, 1310, 16) if name == "match_ref" else (1000, 0, 1060, 28)
            )
            region = cv.cvtColor(a[t:b, l:r], cv.COLOR_BGR2GRAY)
            luma[f"{suffix}_{name}"] = [int(region.min()), float(region.mean())]
            blocks.append(a[y : y + h, x : x + w])
        row = cv.copyMakeBorder(
            np.hstack(blocks), 32, 5, 5, 5, cv.BORDER_CONSTANT, value=(23, 19, 19)
        )
        for x, label in [(10, "match_ref"), (790, "xray_reveal")]:
            cv.putText(
                row,
                f"{suffix}   {label}",
                (x, 22),
                cv.FONT_HERSHEY_SIMPLEX,
                0.58,
                (247, 241, 246),
                1,
                cv.LINE_AA,
            )
        sheet.append(row)
    cv.imwrite(
        str(OUT / "upper_r5.jpg"), np.vstack(sheet), [cv.IMWRITE_JPEG_QUALITY, 98]
    )
    return luma


if __name__ == "__main__":
    compare_edits()
    m = {"top": seam()}
    for number, folder in [(4, PREV), (5, OUT)]:
        for clean in [False, True]:
            tag = f"r{number}" + ("_clean" if clean else "")
            m[tag] = video(folder, number, clean)
    samples = json.loads((OUT / "film_r5_contacts.json").read_text())
    m["surface_max_mm"] = max(c["surface_mm"] for c in samples.values())
    m["surface_blocked"] = sum(bool(c["blocked"]) for c in samples.values())
    m["surface_rounding_max_px"] = max(c["rounded_px"] for c in samples.values())
    m["max_rpm"] = float(
        np.max(np.diff([plan(i).spin for i in range(TOTAL)])) * FPS * 60 / (2 * np.pi)
    )
    m["travel_mm_y"] = float(np.ptp([plan(i).car[1] for i in range(TOTAL)]) * 0.43)
    (OUT / "audit_r5.json").write_text(json.dumps(m, ensure_ascii=False, indent=2))
    print(m["r5"]["cuts"], m["r5_clean"]["gap_to_mask_px"])
