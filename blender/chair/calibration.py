"""View-space calibration. Design coordinates use X right, Y up, Z forward."""

from math import *
import numpy as np


def unit(a):
    return np.asarray(a) / np.linalg.norm(a)


rx = unit([0.898, -0.115, 0.414])
ry = unit(np.cross(rx, [-0.37, 0.285, 0.86]) * -1)
rz = np.cross(rx, ry)
M = np.array((rx, ry, rz)).T
center = np.array([1080.0, 550.0])
f = 2600.0


def back(u, v, z):
    d = np.array([u - center[0], center[1] - v, -f]) @ M
    p = M[2] * f
    return p + d * ((z - p[2]) / d[2])


def project(pt):
    a, b, c = M @ pt
    return center + np.array([a, -b]) * f / (f - c)

def spline(pts, n=8, loop=False):
    a = np.asarray(pts, float)
    v = []
    for i in range(len(a) if loop else len(a) - 1):
        p, q, r, s = [a[j % len(a) if loop else min(max(j, 0), len(a) - 1)] for j in range(i - 1, i + 3)]
        for t in np.arange(n) / n:
            v.append(q + 0.5 * t * (r - p + t * (2 * p - 5 * q + 4 * r - s + t * (3 * q - p - 3 * r + s))))
    if not loop:
        v.append(a[-1])
    return np.array(v)


