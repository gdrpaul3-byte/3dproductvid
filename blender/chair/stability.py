"""R7 vs R6 on complete, decoded clean edits. No warping or temporal filtering."""

import csv
import json

import cv2 as cv
import numpy as np

from film import CACHE, OUT, REELS, TOTAL
from film_edit import reader

# Equal-size *screen-locked* rectangles on the same features for both cameras.
# x6,y6,x7,y7,width,height. The left rail runs just inside the open slit.
REGIONS = {
    "front": {
        "pad": (42, 200, 110, 234, 90, 104),
        "leather": (713, 175, 719, 231, 114, 127),
        "upholstery": (202, 208, 305, 254, 40, 118),
        "zip": (258, 208, 348, 258, 36, 98),
        "rail": (353, 30, 423, 121, 50, 14),
        "belt": (488, 238, 536, 286, 12, 22),
    },
    "depth": {
        "rail": (832, 57, 832, 57, 48, 145),
        "belt": (565, 24, 565, 24, 12, 65),
        "frame": (635, 21, 635, 21, 151, 46),
    },
    "spin": {
        "rail": (801, 15, 801, 15, 87, 103),
        "gear": (782, 449, 782, 449, 94, 75),
    },
}
# Keep editorial dips out of the sensor/noise comparison and report those
# same intervals including the dips independently.
RUNS = {
    "front": (90, 364, 90, 369),
    "depth": (374, 531, 369, 531),
    "spin": (531, 646, 531, 651),
}
CHECKS = {120:"front",225:"front",450:"depth",585:"spin"}
CUTS = (27, 90, 189, 369, 531, 651, 810)


def roi(key, legacy=False):
    for label, line in REGIONS[key].items():
        x, y = line[:2] if legacy else line[2:4]
        w, h = line[-2:]
        yield label, (x, y, w, h)


def summarize(deltas):
    a = np.array(deltas)
    return {
        "pairs": len(a),
        "mean": float(a.mean()),
        "p95": float(np.percentile(a, 95)),
        "peak": float(a.max()),
    }


def assess(stream, name, tiles=None):
    previous = None
    prev_bgr = None
    sections = {}
    rows = {}
    delta = []
    legacy = name == "r6"
    for i, img in stream:
        assert img.shape == (540, 960, 3)
        grey = cv.cvtColor(img, cv.COLOR_BGR2GRAY)
        for k, (a, b, start, stop) in RUNS.items():
            if start <= i < stop:
                if i > start:
                    diff = cv.absdiff(previous, grey)
                    for label, (x, y, w, h) in roi(k, legacy):
                        value = float(np.mean(diff[y : y + h, x : x + w]))
                        if a < i < b:
                            sections.setdefault(k, {}).setdefault(label, []).append(
                                value
                            )
                            # Changes in fine structure after removing broad light
                            # changes. Retain the signed difference until filtering.
                            area = np.s_[y : y + h, x : x + w]
                            signed = grey[area].astype(np.float32) - previous[area]
                            detail = signed - cv.GaussianBlur(signed, (0, 0), 1.5)
                            sections.setdefault(k + "_detail", {}).setdefault(
                                label, []
                            ).append(float(np.abs(detail).mean()))
                        sections.setdefault(k + "_full", {}).setdefault(
                            label, []
                        ).append(value)
        if name != "raw":
            if tiles is not None and i in CHECKS:
                draw_region(tiles, img, i, legacy)
            if i > 0:
                delta.append(float(cv.absdiff(img, prev_bgr).mean()))
            for tag, a, b, y in [
                ("top", 90, 369, 128 if legacy else 200),
                ("middle", 90, 369, 256 if legacy else 300),
                ("wide", 651, 810, 252),
            ]:
                if a <= i < b:
                    rows.setdefault(tag, []).append(img[y].copy())
        previous = grey
        prev_bgr = img
    out = {
        k: {n: summarize(d) for n, d in entry.items()} for k, entry in sections.items()
    }
    if name != "raw":
        assert i + 1 == TOTAL
        out["cut_deltas"] = {j: delta[j - 1] for j in CUTS}
        out["reveal"] = {j: delta[j - 1] for j in range(85, 97)}
        out["lift_knead"] = {j: delta[j - 1] for j in range(185, 194)}
        out["min_2s_sum"] = float(np.convolve(delta, np.ones(59), "valid").min())
        out["max_delta"] = float(max(delta))
        out["max_frame"] = int(np.argmax(delta)) + 1
        if not legacy:
            with (OUT / (name + "_rgb_change.csv")).open("w", newline="") as fp:
                w = csv.writer(fp)
                w.writerow(["frame", "mean_abs_rgb"])
                w.writerows(enumerate(delta, 1))
    return out, rows


def raw_stream():
    for key in ("lift", "knead", "depth", "spin"):
        a, b = REELS[key]
        for j, im in enumerate(reader(CACHE / (key + ".mkv")), a):
            yield j, im
        assert j == b - 1


BG = (25, 21, 20)
LIGHT = (241, 241, 241)
TEAL = (202, 221, 104)


def title(img, text, x, y, scale=0.53, color=LIGHT):
    cv.putText(img, text, (x, y), cv.FONT_HERSHEY_SIMPLEX, scale, color, 1, cv.LINE_AA)


def xt_sheet(values):
    # Every image pixel in the horizontal strips is taken at the same
    # screen coordinate. One row equals exactly one video frame.
    pieces = []
    head = np.full((86, 2032, 3), BG, np.uint8)
    title(head, "X / TIME     |     960 x 540     30 fps     /     CLEAN", 30, 33, 0.72)
    title(
        head,
        "x  LEFT TO RIGHT        t  TOP TO BOTTOM       ONE ROW PER FRAME",
        30,
        65,
        0.49,
        TEAL,
    )
    title(head, "R6    /    PREVIOUS", 838, 63, 0.57)
    title(head, "R7    /    LOCKED LENS", 1844 - 32, 63, 0.57, TEAL)
    pieces.append(head)
    for tag, a, b, y, label in [
        ("top", 90, 369, "128 / 200", "01   UPPER ROLLERS   /   LIFT + KNEADING"),
        ("middle", 90, 369, "256 / 300", "02   ZIPPER, BELT AND PADS"),
        ("wide", 651, 810, 252, "03   RAILS   /   PULLBACK"),
    ]:
        block = np.full((b - a + 56, 2032, 3), BG, np.uint8)
        title(block, label + f"     y = {y}px      f{a} - {b - 1}", 29, 26)
        for z, x in enumerate([52, 1060]):
            line = np.stack(values[z][tag])
            block[40 : 40 + len(line), x : x + 960] = line
            for j in sorted(set([a, b - 1] + ([189, 270] if a == 90 else [711, 771]))):
                dy = j - a + 40
                title(block, str(j), x - 42, dy + 4, 0.42, TEAL if z else LIGHT)
                cv.line(block, (x - 9, dy), (x - 1, dy), TEAL, 1)
        pieces.append(block)
    assert cv.imwrite(
        str(OUT / "preview_r7_xt.jpg"), np.vstack(pieces), [cv.IMWRITE_JPEG_QUALITY, 98]
    )


def draw_region(tiles, img, index, legacy):
    y = list(CHECKS).index(index)*575
    x = 0 if legacy else 964
    pair = tiles[y:y+575,x:x+964]
    im = pair[32:572,2:962]
    im[:] = img
    for name,(u,v,w,h) in roi(CHECKS[index],legacy):
        cv.rectangle(im,(u,v),(u+w-1,v+h-1),TEAL,1)
        title(im,name,u+1,v+h+16,.43,TEAL)
    title(pair,f"R{6 if legacy else 7}   /   f{index}",15,23)


def main():
    result = {"regions": REGIONS, "intervals": RUNS}
    tiles = np.full((575*len(CHECKS),1928,3),BG,np.uint8)
    rows = []
    for version in ("r6", "r7"):
        stream = enumerate(reader(OUT / ("preview_" + version + "_clean.mp4")))
        stats, slices = assess(stream, version, tiles)
        result[version] = stats
        rows.append(slices)
    if all((CACHE / (k + ".mkv")).exists() for k in ["lift", "knead", "depth", "spin"]):
        result["raw"] = assess(raw_stream(), "raw")[0]
        (CACHE / "static_raw.json").write_text(json.dumps(result["raw"], indent=2))
    elif (CACHE / "static_raw.json").exists():
        result["raw"] = json.loads((CACHE / "static_raw.json").read_text())
    xt_sheet(rows)
    assert cv.imwrite(str(OUT/"regions_r7.jpg"),tiles,[cv.IMWRITE_JPEG_QUALITY,96])
    for key in REGIONS:
        mask = cv.imread(
            str(OUT / ("plate_r7_" + ("lift" if key == "front" else key) + ".png")),
            cv.IMREAD_GRAYSCALE,
        )
        result.setdefault("reuse", {})[key] = {
            name: float(mask[y : y + h, x : x + w].mean() / 255)
            for name, (x, y, w, h) in roi(key)
        }
    (OUT / "stability_r7.json").write_text(json.dumps(result, indent=2))
    print("Review", result["r7"]["cut_deltas"], result["r7"]["reveal"])


if __name__ == "__main__":
    main()
