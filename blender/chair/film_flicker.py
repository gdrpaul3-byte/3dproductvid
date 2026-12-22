"""Analyse the *lossless* 32 spp frames. The H.264 copy is for playback only."""

import json

import cv2
import numpy as np

from film import OUT, TESTS

TEST = range(225, 237)
from film_edit import reader, write_movie

# Sample boxes lie in the common visible area of successive frames.
ROIS = {
    "belt": (980, 276, 56, 158),
    "zip": (428, 262, 48, 160),
    "gear": (766, 342, 102, 138),
    "arm": (1177, 474, 106, 162),
}
# Larger context strips arranged in groups of 4 frames x 3 rows.
STRIPS = [(955, 220, 104), (385, 220, 112), (721, 322, 166), (1128, 450, 190)]


def temporal(g, boxes=ROIS):
    # Forward/backward registration to the current image, then compare to the
    # mean of its neighbors. Glints and occlusions are retained, not masked.
    def align(a, b):
        dy, dx = np.mgrid[: a.shape[0], : a.shape[1]].astype(np.float32)
        flow = cv2.calcOpticalFlowFarneback(a, b, None, 0.5, 3, 19, 4, 5, 1.1, 0)
        return cv2.remap(
            b, dx + flow[:, :, 0], dy + flow[:, :, 1], cv2.INTER_LINEAR
        ).astype(np.float32)

    data = {}
    for name, (x, y, w, h) in boxes.items():
        regions = [img[y - 32 : y + h + 32, x - 32 : x + w + 32] for img in g]
        crop = np.s_[32:-32, 32:-32]
        luma = [float(r[crop].mean()) for r in regions]
        errs = []
        for a, b, c in zip(regions, regions[1:], regions[2:]):
            pred = (align(b, a) + align(b, c)) * 0.5
            errs.append(np.abs(b.astype(np.float32) - pred)[crop])
        data[name] = {
            "rect": [x, y, w, h],
            "mean_luma": luma,
            "abs_mean": float(np.mean(errs)),
            "p95": float(np.percentile(errs, 95)),
            "peak_mean_step": float(np.max(np.abs(np.diff(luma)))),
        }
    return data


def weave(frames):
    # Interior sample avoids both selvedges and the edge of the fastener.
    box = np.s_[290:414, 983:1025]
    values = []
    for im in frames:
        gray = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY).astype(np.float32)
        high = gray - cv2.GaussianBlur(gray, (13, 13), 2.0)
        values.append([gray[box].mean(), high[box].std()])
    levels = np.mean(values, axis=0)
    return {
        "rect": [983, 290, 42, 124],
        "mean": float(levels[0]),
        "spatial_detail": float(levels[1]),
    }


def main(tag="flicker_r6"):
    images = list(reader(OUT / f"{tag}_12.mkv"))
    assert len(images) == len(TEST) and all(x.shape == (1080, 1920, 3) for x in images)
    g = [cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) for img in images]
    m = [float(img.mean()) for img in g]
    data = {
        "frames": list(TEST),
        "luma": m,
        "max_step": float(np.max(np.abs(np.diff(m)))),
        "regions": temporal(g),
    }
    reference = json.loads(
        (OUT.parent / "massage_chair_r3/flicker_r3_metrics.json").read_text()
    )
    data["weave"] = {
        "r3": weave(reader(OUT.parent / "massage_chair_r3/flicker_r3_12.mkv")),
        "r5": weave(reader(OUT / "flicker_r5_12.mkv")),
        "r6": weave(images),
    }
    data["previous_frames"] = reference["frames"]
    data["comparison"] = {}
    for key, value in data["regions"].items():
        base = reference["regions"][key]
        assert value["rect"] == base["rect"]
        data["comparison"][key] = {
            "previous": base["abs_mean"],
            "current": value["abs_mean"],
            "percent_change": 100 * (value["abs_mean"] / base["abs_mean"] - 1),
        }
    (OUT / f"{tag}_metrics.json").write_text(json.dumps(data, indent=2))
    print("Largest full field step", data["max_step"])
    for label, r in data["regions"].items():
        print(label, *(round(r[k], 3) for k in ["abs_mean", "p95", "peak_mean_step"]))
    tiles = []
    for i, img in zip(TEST, images):
        black = np.full((232, 5, 3), 18, np.uint8)
        strip = np.hstack(
            [np.hstack([img[y : y + 232, x : x + w], black]) for x, y, w in STRIPS]
        )
        tile = cv2.copyMakeBorder(
            strip, 28, 6, 6, 6, cv2.BORDER_CONSTANT, value=(18, 18, 18)
        )
        cv2.putText(
            tile,
            str(i)
            + "     BELT          ZIPPER             GEAR CASE                 ARM",
            (9, 18),
            cv2.FONT_HERSHEY_DUPLEX,
            0.43,
            (242, 235, 236),
            1,
            cv2.LINE_AA,
        )
        tiles.append(tile)
    sheet = np.vstack([np.hstack(tiles[j : j + 4]) for j in range(0, 12, 4)])
    cv2.imwrite(str(OUT / f"{tag}_detail.jpg"), sheet, [cv2.IMWRITE_JPEG_QUALITY, 98])
    write_movie(images, OUT / f"{tag}_12.mp4", 12, crf=10, size=(1920, 1080))


# The moving transparency edge intentionally changes luminance, so it is
# reported separately from the static fabric and from the exposed linkage.
def additional(name, boxes):
    _, start = TESTS["test_" + name]
    basename = "flicker_r6_" + name
    images = list(reader(OUT / (basename + "_12.mkv")))
    assert len(images) == 12 and all(x.shape == (1080, 1920, 3) for x in images)
    gray = [cv2.cvtColor(im, cv2.COLOR_BGR2GRAY) for im in images]
    values = temporal(gray, boxes)
    data = {
        "frames": list(range(start, start + 12)),
        "regions": values,
        "luma": [float(g.mean()) for g in gray],
    }
    (OUT / (basename + "_metrics.json")).write_text(json.dumps(data, indent=2))
    tiles = []
    for i, im in enumerate(images):
        patches = [
            cv2.resize(
                im[y : y + h, x : x + w], (168, 168), interpolation=cv2.INTER_AREA
            )
            for x, y, w, h in boxes.values()
        ]
        a = cv2.copyMakeBorder(
            np.hstack(patches), 26, 3, 3, 3, cv2.BORDER_CONSTANT, value=(19, 16, 18)
        )
        cv2.putText(
            a,
            str(i + start) + "      " + "               ".join(boxes),
            (5, 17),
            cv2.FONT_HERSHEY_DUPLEX,
            0.43,
            (245, 240, 244),
            1,
            cv2.LINE_AA,
        )
        tiles.append(a)
    sheet = np.vstack([np.hstack(tiles[i : i + 3]) for i in range(0, 12, 3)])
    cv2.imwrite(
        str(OUT / (basename + "_detail.jpg")), sheet, [cv2.IMWRITE_JPEG_QUALITY, 97]
    )
    write_movie(images, OUT / (basename + "_12.mp4"), 12, crf=10, size=(1920, 1080))
    print(name, [(k, round(v["abs_mean"], 3), v["p95"]) for k, v in values.items()])


if __name__ == "__main__":
    import sys

    choices = sys.argv[1:] or ["knead", "reveal", "spin"]
    if "hq" in choices or (
        not sys.argv[1:] and (OUT / "flicker_r6_hq_12.mkv").exists()
    ):
        main("flicker_r6_hq")
    if "knead" in choices:
        main()
    if "reveal" in choices:
        additional(
            "reveal",
            {
                "sweep": (660, 270, 240, 240),
                "textile": (934, 620, 200, 200),
                "seam": (353, 395, 200, 200),
            },
        )
    if "spin" in choices:
        additional(
            "spin",
            {
                "hub": (1100, 436, 236, 236),
                "tyre": (803, 413, 185, 185),
                "lip": (1068, 142, 190, 190),
            },
        )
