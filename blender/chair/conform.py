"""Optional frame-exact alternate chair cut. Original reels, QC and captions stay intact."""

import argparse
import json
import math
from pathlib import Path

import cv2

from film import FPS, OUT, REELS
from film_edit import reader, write_movie

BASE = OUT / "preview_r7.mp4"
CLEAN = OUT / "preview_r7_clean.mp4"


def length(movie):
    cap = cv2.VideoCapture(str(movie))
    try:
        if not cap.isOpened() or abs(cap.get(cv2.CAP_PROP_FPS) - FPS) > 0.001:
            raise ValueError(f"Expected {FPS} fps in {movie}")
        size = tuple(int(cap.get(prop)) for prop in (3, 4))
        if size != (960, 540):
            raise ValueError(f"Expected a 960 by 540 insert, got {size}")
        n = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        if not math.isfinite(n) or n < 1:
            raise ValueError(movie)
        return int(n)
    finally:
        cap.release()


def sequence(source=BASE, insert=None, replace=None):
    """Spans are half open. Positions in downstream sources do not shift."""
    offset = 0
    spans = []

    def add(key, file, a, b):
        nonlocal offset
        spans.append(
            {
                "reel": key,
                "file": Path(file).name,
                "source": [a, b],
                "edit": [offset, offset + b - a],
            }
        )
        offset += b - a

    for key, (first, stop) in REELS.items():
        other = (replace or {}).get(key)
        if other:
            add(key, other, 0, length(other))
        else:
            add(key, source, first, stop)
        if key == "depth" and insert:
            add("insert", insert, 0, length(insert))
    return spans


def conform(source, insert, replace):
    spans = sequence(source, insert, replace)
    files = {k: v for k, v in replace.items()}
    if insert:
        files["insert"] = insert

    def stream():
        base = reader(source)
        idx = 0
        for span in spans:
            a, b = span["source"]
            if span["reel"] in files:
                yield from reader(files[span["reel"]])
            else:
                while idx < b:
                    frame = next(base)
                    if idx >= a:
                        yield frame
                    idx += 1

    name = source.stem + "_alternate"
    dest = OUT / (name + ".mp4")
    write_movie(stream(), dest, spans[-1]["edit"][1], crf=12)
    assert length(dest) == spans[-1]["edit"][1]
    (OUT / (name + ".json")).write_text(json.dumps(spans, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--after-depth", type=Path)
    cli.add_argument(
        "--replace", nargs=2, action="append", default=[], metavar=("REEL", "FILE")
    )
    cli.add_argument("--clean", action="store_true")
    args = cli.parse_args()
    edits = {k: Path(path) for k, path in args.replace}
    if set(edits) - REELS.keys():
        cli.error("Expected reel in " + str(list(REELS)))
    if not edits and not args.after_depth:
        data = {
            "fps": FPS,
            "source": sequence(),
            "clean": sequence(CLEAN),
            "insert_after": "depth",
            "insert_at": REELS["depth"][1],
        }
        (OUT / "edit_r7.json").write_text(json.dumps(data, indent=2))
    else:
        conform(CLEAN if args.clean else BASE, args.after_depth, edits)
