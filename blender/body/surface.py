import ctypes as ct

import numpy as np
from atlas import BONE, CACHE, MUSCLE, load

lib = ct.CDLL(str(CACHE / "surface.dylib"))
lib.draw.argtypes = [ct.c_int] * 3 + [ct.c_void_p] * 3 + [ct.c_int]
lib.draw.restype = None


def draw(out, verts, f):
    h, w, k = out.shape
    v = np.ascontiguousarray(verts, dtype="f")
    idx = np.ascontiguousarray(f, dtype="i")
    assert (
        v.shape[1] == k + 3 and idx.shape[1] == 3 and out.flags.c_contiguous and out.dtype == np.float32
    )
    lib.draw(w, h, k, out.ctypes.data, v.ctypes.data, idx.ctypes.data, len(idx))


RES = 4


def field(pairlist, sign=1):
    a = np.full((800 * RES, 320 * RES, 1), -500, dtype="f")
    for v, f in pairlist:
        draw(
            a,
            np.column_stack(
                ((v[:, 0] + 160) * RES, (v[:, 2] - 750) * RES, sign * v[:, 1], np.ones(len(v)))
            ),
            f,
        )
    return a[:, :, 0] * sign


def at(a, v):
    x = np.clip((v[:, 0] + 160) * RES, 0, a.shape[1] - 1.01)
    z = np.clip((v[:, 2] - 750) * RES, 0, a.shape[0] - 1.01)
    i = x.astype("i")
    j = z.astype("i")
    u = x - i
    t = z - j
    return ((1 - u) * a[j, i] + u * a[j, i + 1]) * (1 - t) + (
        (1 - u) * a[j + 1, i] + u * a[j + 1, i + 1]
    ) * t


def get(parts, *kinds):
    return [(p["v"], p["f"]) for p in parts.values() if p["kind"] in kinds]


if __name__ == "__main__":
    parts = load()
    fields = [field(get(parts, *k)) for k in [("skin",), MUSCLE, BONE, ("erector",)]]
    np.savez(CACHE / "depth.npz", skin=fields[0], muscle=fields[1], bone=fields[2], deep=fields[3])
    for z in range(860, 1441, 20):
        print(
            z,
            "skin/muscle/bone/erector",
            " ".join(
                "/".join(str(round(float(a[(z - 750) * RES, (x + 160) * RES]))) for a in fields)
                for x in [0, 30, 40, 50, 60, 80, 125]
            ),
        )
