"""Unmodified video vs Blender. All measurements on 1920x1080, never on review crops."""

import argparse
import csv
from pathlib import Path

import cv2 as cv
import numpy as np

from calibration import project, spline
from strap import pt, section

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "out/massage_chair"
OLD = ROOT / "out/massage_chair_r4"
FRAMES = (30, 60, 72, 90)
FILES = ("match_ref", "cycle_2", "cycle_3", "cycle_4")
# The top two highlights are covered by the arm for part of the cycle.
POINTS = {
    "upper": (1220, 470),
    "oval": (1200, 518),
    "shoulder": (1186, 580),
    "lip": (1189, 595),
    "toe": (1160, 605),
    "bend": (1170, 624),
    "shadow": (1162, 648),
    "return": (1181, 660),
    "tab": (1077, 418),
}
# Initial manual picks, prior to local edge refinement. Diffuse folds have less
# reliable boundaries than the silhouette against the cavity.
PICKS = [
    (300, 1170, 1231),
    (380, 1143, 1206),
    (450, 1123, 1182),
    (540, 1095, 1150),
    (580, 1082, 1138),
    (620, 1059, 1122),
    (660, 1043, 1106),
    (700, 1034, 1094),
    (740, 1019, 1080),
    (780, 1004, 1066),
    (860, 976, 1038),
    (900, 961, 1023),
    (940, 946, 996),
    (980, 932, 975),
    (1020, 918, 960),
    (1060, 905, 950),
]


def trace(gray, y, x):
    # Follow the hand-picked boundary, using a 9-row slanted sampling strip.
    xx = np.arange(x - 8, x + 9)
    v = np.mean([gray[y + k, xx - round(0.35 * k)] for k in range(-4, 5)], axis=0)
    g = abs(v[4:] - v[:-4])
    score = g * np.exp(-0.5 * ((xx[2:-2] - x) / 3.2) ** 2)
    return int(xx[2:-2][score.argmax()]) if score.max() > 6 else x


def run(n):
    tag = f"pass5_{n:02}" if n else "surface_r5"
    c = cv.VideoCapture(str(ROOT / "refs/chair_ref.mp4"))
    rows = []
    belt = []
    panels = []
    path = section(spline)[2]
    edges = [np.array([project(pt(p, u)) for p in path]) for u in (-32, 32)]
    for j, (frame, file) in enumerate(zip(FRAMES, FILES)):
        c.set(1, frame)
        ok, real = c.read()
        assert ok and real.shape == (1080, 1920, 3)

        def load(folder, file=file):
            return cv.resize(
                cv.imread(str(folder / (file + ".png"))),
                (1920, 1080),
                interpolation=cv.INTER_LANCZOS4,
            )

        old = load(OLD / ("work" if j else "qc"))
        new = load(OUT / ("work" if j or n else "qc"))
        gs = [cv.cvtColor(im, cv.COLOR_BGR2GRAY) for im in (real, old, new)]
        for name, (x, y) in POINTS.items():
            values = [
                round(float(np.mean(im[y - 4 : y + 5, x - 4 : x + 5])), 2) for im in gs
            ]
            rows.append([frame, name, x, y, *values])
        drawn = real.copy()
        for y, l, r in PICKS:
            if y < 420 and (j == 0 or (j == 3 and y < 420)):
                continue
            edges_x = [round(np.interp(y, e[:, 1], e[:, 0]), 1) for e in edges]
            left, right = trace(gs[0], y, l), trace(gs[0], y, r)
            belt.append(
                [
                    frame,
                    y,
                    left,
                    right,
                    right - left,
                    *edges_x,
                    round(edges_x[1] - edges_x[0], 1),
                ]
            )
            for x in (left, right):
                cv.circle(drawn, (x, y), 3, (35, 199, 253), -1, cv.LINE_AA)
        for e in edges:
            cv.polylines(
                drawn,
                [np.rint(e).astype(np.int32)],
                False,
                (215, 205, 35),
                1,
                cv.LINE_AA,
            )
        panels.append(np.hstack([im[250:, 875:1315] for im in (drawn, new)]))
    c.release()
    for kind, head, data in [
        ("luma", "frame,patch,x,y,video,r4,r5", rows),
        ("belt", "frame,y,left,right,width,model_left,model_right,model_width", belt),
    ]:
        with (OUT / (tag + "_" + kind + ".csv")).open("w", newline="") as f:
            w = csv.writer(f)
            w.writerow(head.split(","))
            w.writerows(data)
    cv.imwrite(
        str(OUT / (tag + "_trace.jpg")),
        np.vstack([np.hstack(panels[:2]), np.hstack(panels[2:])]),
        [cv.IMWRITE_JPEG_QUALITY, 96],
    )
    for name in POINTS:
        print(
            name,
            np.round([row[-3:] for row in rows if row[1] == name])
            .astype(int)
            .T.tolist(),
        )
    a = np.array([r[-3:] for r in rows if r[1] != "tab"])
    print("All plate sample MAE R4, R5", abs(a[:, 1:] - a[:, :1]).mean(axis=0))
    b = np.asarray(belt)
    print("Edge and width MAE", abs(b[:, 2:5] - b[:, 5:]).mean(axis=0), len(b))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--passno", type=int)
    run(p.parse_args().passno)
