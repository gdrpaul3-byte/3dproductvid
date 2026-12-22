"""Tensioned constant-gauge web between the two crossbars, in model units."""

from math import cos, pi, sin


def section(spline, darkshot=False):
    top, bottom = 627, -740
    # A very shallow arc passes over the reducer. No per-view knot fitting.
    path = []
    for k in range(161):
        t = k / 160
        y = top + (bottom - top) * t
        x = 84 - 186 * t + 24 * sin(pi * t)
        z = -69 - 22 * t + 45 * sin(pi * t) ** 2
        path.append((x, y, z, -0.03 + 0.137 * t**2))
    return top, bottom, path


def pt(p, u):
    x, y, z, a = p
    return (
        x + u * cos(a),
        y,
        z + u * sin(a) + 0.0008 * u * u + 0.18 * sin(y * 0.025 + u * 0.06),
    )
