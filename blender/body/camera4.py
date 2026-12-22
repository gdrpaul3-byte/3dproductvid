import numpy as np
from views import unit
def shot(i):
    return 'side' if i<120 else 'contact_macro' if i<195 else 'back'
# Target (BP mm), yaw elevation and roll (degrees), field width and distance (mm).
# There is no camera keyframe or screen-space correction inside any shot.
CAMERAS = {
    "side": ((0, 35, 1244), (19.5, -18.5, 34), 638, 1660),
    "contact_macro": ((44, 20, 1331), (-4.0, 4, 19.5), 218, 730),
    "back": ((0, 39, 1245), (90, 19.5, 0), 580, 1590),
}


def camera(i):
    target, (yaw, elev, roll), width, dist = CAMERAS[shot(i)]
    a, b, c = np.radians([yaw, elev, roll])
    w = np.array([-np.cos(a) * np.cos(b), np.sin(a) * np.cos(b), np.sin(b)])
    x = unit(np.cross([0, 0, 1], w))
    y = np.cross(w, x)
    axes = np.array([np.cos(c) * x - np.sin(c) * y, np.sin(c) * x + np.cos(c) * y, w])
    return (target + dist * w).astype("f"), axes.astype("f"), width, dist, [yaw, elev, roll]


