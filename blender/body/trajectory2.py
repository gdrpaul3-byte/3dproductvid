"""BP frame rigid transforms for snapshot meshes, 30 fps."""

from fit_body import film, pivot, offset, unit, bp, rx
from views import rail_origin
from atlas import CACHE
from surface import at
import numpy as np
import math

np.seterr(all="ignore")
travel = 41.25
period = 2.726
lead = 71.9
z0 = 1224
lift = 36.0
paths = ["track", "belt", "car", "arm0", "arm1"] + ["wheel" + str(i) for i in range(4)]
base = rail_origin + unit * bp @ offset
D = np.array([film.RIG[k] - pivot for k in ("upper", "lower")]) * unit


def mirror(i):
    return np.diag([(-1, 1)[i], 1, 1])


p0 = np.array([base + bp @ mirror(i) @ pivot * unit for i in range(2)])
c0 = np.vstack([p0[i] + D @ (bp @ mirror(i)).T for i in range(2)])


def readmesh():
    mesh = {}
    for g in paths:
        with np.load(CACHE / f"v2_bind_{g}.npz") as data:
            mesh[g] = dict(data)
    return mesh


def trans(a, r, t):
    return (a @ r.astype("f").T + t.astype("f")).astype("f")


def smooth(t):
    return 0.5 - 0.5 * math.cos(math.pi * max(0, min(1, t)))


def widths(i):
    t = np.clip(i - 195, 0, 92)
    # Fade velocity for 10 frames after a complete measured period.
    if t > 82:
        t = 82 + (t - 82) * (0.5 + 0.5 * (1 - (t - 82) / 10))
    a = 2 * math.pi * t / (period * 30) + math.radians(146)
    knead = np.array([106 + 20 * np.cos(a), 94 + 18 * np.cos(a + math.radians(lead))])
    return knead + (np.array([124, 110]) - knead) * (1 - smooth((i - 96) / 24))


def angles(i):
    # Use the two width constraints to drive the mirrored R4 rigid rockers.
    # Solve simultaneously. Keep the remaining rotational DOF at its reference.
    result = []
    for side in range(2):
        w = np.array([0.012, -0.15, -0.1])
        goal = widths(i) * 0.5 - pivot[0] * unit
        for _ in range(5):
            r = film.axis_angle(w)
            xy = D @ r[0]
            J = np.column_stack(
                [D @ (film.axis_angle(w + delta)[0] - r[0]) / 1e-5 for delta in np.eye(3)[1:] * 1e-5]
            )
            w[1:] += np.linalg.solve(J, goal - xy)
        result.append(bp @ mirror(side) @ film.axis_angle(w) @ mirror(side) @ bp.T)
    return result


def height(i):
    return z0 + travel * (
        smooth((i - 10) / 51) - smooth((i - 61) / 58) + smooth((i - 119) / 39) - smooth((i - 158) / 36)
    )


def press(i):
    if i < 120:
        return -1.1 + 7.1 * smooth((i - 2) / 21) - 8.65 * smooth((i - 97) / 22)
    if i < 195:
        return -2.65 + 9.25 * smooth((i - 120) / 38) - 8.1 * smooth((i - 158) / 36)
    t = min(i - 195, 92)
    return -1.5 + (7.95 + 0.55 * math.sin(t * math.tau / 30 / period)) * smooth((i - 194) / 15)


def samples(mesh):
    return [np.asarray(mesh["wheel" + str(i)]["v"][::31], float) - p0[i // 2] for i in range(4)]


def solve(i, pts, skin):
    b = angles(i)
    z = height(i)
    pitch = 20
    for _ in range(5):
        rot = [rx(-pitch) @ a for a in b]
        points = [p @ rot[k // 2].T + [p0[k // 2, 0], 0, z] for k, p in enumerate(pts)]
        deps = np.array([(at(skin, p) - p[:, 1]).max() for p in points])
        pitch += (deps[::2].mean() - deps[1::2].mean()) / 3.15
    return [pitch, deps.mean() - press(i), z]


def transforms(params, frame, spin):
    pitch, y, z = params
    car = (z - lift - p0[0, 2]) / unit
    dz = -0.08034 * car + 0.00068 * max(0, car - 282) ** 2 + 0.00084 * max(0, -car - 315) ** 2
    ident = np.eye(3)
    m = {g: (ident, np.array([0.0, 0.0, lift])) for g in paths[:2]}
    m["car"] = (ident, np.array([0.0, -dz * unit, z - p0[0, 2]]))
    centres = []
    for side, r in enumerate(angles(frame)):
        a = rx(-pitch) @ r
        t = np.array([p0[side, 0], y, z]) - a @ p0[side]
        m["arm" + str(side)] = a, t
        for k in [side * 2, side * 2 + 1]:
            c = a @ c0[k] + t
            centres.append(c)
            mat = a @ rx(spin[k])
            m["wheel" + str(k)] = mat, c - mat @ c0[k]
    return m, np.array(centres)


def trajectory(mesh, depth):
    pts = samples(mesh)
    pars = np.array([solve(i, pts, depth["skin"]) for i in range(300)])
    from cv2 import GaussianBlur

    # Low-pass fit to prevent switching pressure maxima from shaking the arms.
    pars[:, :2] = GaussianBlur(pars[:, :2], (1, 9), 0, sigmaY=1.4)
    rows = []
    spin = np.zeros(4)
    prev = previous = None
    for i, p in enumerate(pars):
        m, c = transforms(p, i, spin)
        if i:
            # In the contact plane, (+X) spin carries the anterior tread downwards.
            # Compensate for angular velocity already present in the rocker.
            for k in range(4):
                a = "arm" + str(k // 2)
                axle = m[a][0][:, 0]
                normal = np.array([0.0, -1.0, 0.0])
                tangent = np.cross(axle, normal)
                tangent /= np.linalg.norm(tangent)
                rad = (31.0, 31.79)[k % 2]
                v = c[k] - prev[k] + (m[a][0] @ previous[a][0].T @ normal - normal) * rad
                spin[k] -= math.degrees(v @ tangent / (rad * np.linalg.norm(np.cross(axle, normal))))
            m, c = transforms(p, i, spin)
        prev, previous = c, m
        rows.append((m, c, p, spin.copy()))
    return rows


if __name__ == "__main__":
    mesh = readmesh()
    depth = dict(np.load(CACHE / "depth.npz"))
    seq = trajectory(mesh, depth)
    for i in [0, 56, 79, 136, 159, 178, *range(195, 300, 8)]:
        m, c, p, spin = seq[i]

        def gap(g):
            v = trans(mesh[g]["v"], *m[g])
            d = v[:, 1] - at(depth["skin"], v)
            return d.min().round(2)

        print(
            i,
            p.round(2),
            widths(i).round(1),
            spin[:2].round(1),
            np.round([gap(g) for g in paths], 1),
            c[0].round(1),
        )
