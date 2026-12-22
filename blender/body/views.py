import numpy as np

# Dimensions are in the atlas frame, millimetres. X to subject left, +Y dorsal, +Z cranial.
rail_origin = np.array([-3.62, 88.0, 1110.0])
poses = {"high": (24, 26.83, 148.25, 1218.0), "low": (24, 35.75, 129.08, 1068.0)}


def unit(v):
    return np.asarray(v) / np.linalg.norm(v)


def camera(name, preview=False):
    target, direction, width, dist, roll = ([0, -5, 1187], [-1, 0.026, 0.018], 1068, 2100, 43)
    if name == "back":
        target, direction, width, dist, roll = ([0, 14, 1218], [-0.243, 0.97, 0.53], 750, 1540, 11)
    if name == "contact_macro":
        target, direction, width, dist, roll = ([-54, 19, 1318], [-1, -0.083, 0.11], 156, 590, 26)
    if preview:
        if name == "side":
            target, direction, width, dist, roll = ([0, 15, 1204], [-1, 0.042, 0.02], 974, 2100, 48)
        elif name == "contact_macro":
            target, direction, width, dist, roll = ([-49, 22, 1340], [-1, -0.047, 0.05], 179, 655, 24)
        else:
            target, direction, width, dist, roll = ([0, 38, 1229], [-0.106, 0.97, 0.39], 656, 1540, 10)
    w = unit(direction)
    x = unit(np.cross([0, 0, 1], w))
    y = np.cross(w, x)
    c, s = np.cos(np.radians(roll)), np.sin(np.radians(roll))
    axes = np.array([c * x - s * y, s * x + c * y, w])
    return target + dist * w, axes, width, dist
