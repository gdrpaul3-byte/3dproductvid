"""Fit the two rows to the measured skin surface. Positive Y is posterior in BP3D."""

import itertools
import sys

import numpy as np
from atlas import CACHE, HERE
from surface import at

sys.dont_write_bytecode = True
if not hasattr(itertools, "pairwise"):
    itertools.pairwise = lambda a: zip(a, a[1:])
sys.path.insert(0, str(HERE.parent / "chair_r4"))
import film

unit = film.S * 1000
pivot = np.array(film.RIG["pivot"])
offset = film.OFFSET


def rx(deg):
    return film.axis_angle(np.array([np.radians(deg), 0, 0]))


bp = rx(90)


def centres(source, angle):
    return (
        (film.centres(source, np.zeros(3), 0) - pivot * [0, 1, 1] - offset) @ rx(-angle).T @ bp.T * unit
    )


def rotation(source, angle, i):
    w = film.sample(source)[3:].reshape(2, 3)[i // 2]
    return bp @ rx(-angle) @ np.diag([-1 if i < 2 else 1, 1, 1]) @ film.axis_angle(w)


def points(i):
    upper = i % 2 == 0
    a = np.arange(-43, 44, 2)
    r = (
        np.interp(abs(a), [0, 3, 8, 15, 25, 34, 40, 44], [66.9, 67.3, 70.8, 74.3, 75.2, 73, 69, 63])
        * 0.965
        if upper
        else np.interp(abs(a), [0, 19, 30, 38, 43.5], [74.2, 73.5, 72.5, 68, 61])
    )
    t = np.linspace(-1.4, 1.4, 45)
    return (
        np.stack(
            np.broadcast_arrays((a * 0.907)[:, None], r[:, None] * np.sin(t), r[:, None] * np.cos(t)),
            axis=-1,
        ).reshape(-1, 3)
        * unit
    )


def fit(source, pz, target, skin, muscle, deep):
    angle = 22
    for _ in range(5):
        c = centres(source, angle) + [0, 0, pz]
        surf = [c[i] + points(i) @ rotation(source, angle, i).T for i in range(4)]
        dp = np.array([(at(skin, v) - v[:, 1]).max() for v in surf])
        angle += (np.mean(dp[::2]) - np.mean(dp[1::2])) / 3.15
    y = dp.mean() - target
    pos = np.array([-0.7, y, pz])
    pts = []
    for i, v in enumerate(surf):
        j = (at(skin, v) - v[:, 1]).argmax()
        pt = v[j] + [-0.7, y, 0]
        pts.append(
            (
                round(pt[0]),
                round(pt[2]),
                round(at(muscle, pt[None, :])[0]),
                round(at(deep, pt[None, :])[0]),
            )
        )
    print(
        source,
        pz,
        "pitch %.2f pivotY %.2f" % (angle, y),
        "depth",
        np.round(dp - y, 1),
        "XZ muscle,deep",
        pts,
    )
    return angle, pos


if __name__ == "__main__":
    with np.load(CACHE / "depth.npz") as a:
        for pz, depth in [(1218, 8.25), (1068, 10.5)]:
            with np.errstate(all="ignore"):
                fit(24, pz, depth, a["skin"], a["muscle"], a["deep"])
