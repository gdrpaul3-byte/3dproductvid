"""Resolve pre-multiplied materials by camera depth. Audit the exact pixels fed to it."""

import ctypes as ct
import numpy as np
from atlas import CACHE

lib = ct.CDLL(str(CACHE / "depth2.dylib"))
lib.resolve.argtypes = [ct.c_int, ct.c_int] + [ct.c_void_p] * 4
lib.resolve.restype = None


def resolve(layers, bg):
    plates = list(layers.values())
    h, w = bg.shape[:2]
    k = len(plates)
    assert k <= 16 and bg.flags.c_contiguous and bg.dtype == np.float32
    assert all(a.shape == (h, w, 5) and a.flags.c_contiguous and a.dtype == np.float32 for a in plates)
    ptr = (ct.c_void_p * k)(*[a.ctypes.data for a in plates])
    rgb = np.empty_like(bg)
    rank = np.zeros((h, w, k), "uint8")
    lib.resolve(h * w, k, ptr, bg.ctypes.data, rgb.ctypes.data, rank.ctypes.data)
    return rgb, rank


def audit(i, layers, bg, rgb, rank, wheel):
    names = list(layers)
    # Include overlaps even after the body dissolve. Compare the recorded order
    # AND colour to an independent back-to-front implementation on a moving lattice.
    y, x = np.mgrid[i % 7 : bg.shape[0] : 7, (i // 7) % 7 : bg.shape[1] : 7]
    y, x = y.ravel(), x.ravel()
    data = np.stack([p[y, x] for p in layers.values()], axis=1)
    z = data[:, :, 0]
    order = np.argsort(-z, axis=1, kind="stable")
    expected = (np.argsort(order, axis=1) + 1) * (z > -1e4)
    assert np.array_equal(rank[y, x], expected)
    truth = bg[y, x].copy()
    for a in order.T[::-1]:
        p = data[np.arange(len(x)), a]
        truth = p[:, 1:4] + truth * (1 - p[:, 4:])
    error = float(np.max(abs(rgb[y, x] - truth)))
    assert error < 0.001
    report = dict(sampled=len(x), max_rgb_error=error, pairs={})

    def take(keys):
        idx = [names.index(k) for k in keys.split() if k in names]
        if not idx:
            return None
        closest = np.argmax(z[:, idx], axis=1)
        sel = np.array(idx)[closest]
        return z[np.arange(len(x)), sel], expected[np.arange(len(x)), sel]

    for left, right in [
        ("chassis", "roller"),
        ("chassis", "skin"),
        ("chassis", "muscle"),
        ("chassis", "spine"),
        ("roller", "skin"),
        ("roller", "spine"),
        ("skin", "muscle"),
        ("muscle", "spine"),
    ]:

        def group(g):
            return take({"muscle": "trap rhomboid erector", "roller": "moving"}.get(g, g))

        A, B = group(left), group(right)
        if A is None or B is None:
            continue
        a, ar = A
        b, br = B
        use = (a > -1e4) & (b > -1e4)
        if left == "roller" or right == "roller":
            use &= wheel[y, x] > 0
        ahead = use & (a > b)
        assert (ar[ahead] < br[ahead]).all()
        report["pairs"][left + ">" + right] = [int(ahead.sum()), int((use & (a < b)).sum())]
    return report
