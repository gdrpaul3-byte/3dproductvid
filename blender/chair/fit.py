"""Rigid rocker inverse projection, optimized for the two pin centres together."""

from calibration import *
from track import read, root, gaussian_filter1d
from scipy.spatial.transform import Rotation
from scipy.optimize import least_squares
import json

t, r, c = read()
obs = gaussian_filter1d(r[:, :, :2], 1.1, axis=0).reshape(-1, 2, 2, 2).transpose(0, 2, 1, 3)
rail = gaussian_filter1d(c[:, 1], 1.3)
# The belt and carriage are behind the rollers. Correct rail shift for perspective.
travel = np.outer(rail, [-0.117, -1.17, 0.094])
pairs = obs.reshape(-1, 2, 2)
mir = np.tile([[-1, 1, 1], [1, 1, 1]], (len(t), 1))


def solve(p, step=1):
    ix = np.ravel(np.arange(len(pairs)).reshape(-1, 2)[::step])
    side = mir[ix]
    base = travel[ix // 2] + p[9:12]
    points = p[:6].reshape(2, 3)
    pivot = p[6:9]

    def evaluate(A):
        R = Rotation.from_rotvec(A).as_matrix()
        pos = (points - pivot) @ R.transpose(0, 2, 1) + pivot
        v = (pos * side[:, None, :] + base[:, None, :]) @ M.T
        return (v[:, :, :2] * [f, -f] / (f - v[:, :, 2:]) + center - pairs[ix]).reshape(len(ix), 4)

    a = np.zeros((len(ix), 3))
    for _ in range(6):
        e = evaluate(a)
        J = np.stack([(evaluate(a + d) - e) * 10000 for d in np.eye(3) * 1e-4], -1)
        jt = J.transpose(0, 2, 1)
        a -= np.linalg.solve(
            jt @ J + np.diag([1300, 600, 600]),
            jt @ e[:, :, None] + a[:, :, None] * np.array([160, 160, 160])[None, :, None],
        )[:, :, 0]
    return a, evaluate(a)


if __name__ == "__main__":
    guess = np.array([156, 207, 90, 146, -194, -30, 177, 68, -152, 0, 0, 0.0])

    def residual(p):
        a, e = solve(p, 13)
        return np.r_[
            e.flatten(),
            (a[0::2] - a[1::2]).flatten() * 20,
            (a.reshape(-1, 2, 3).mean(0) * 200).flatten(),
            (p - guess) * [3, 3, 1, 3, 3, 1, 1, 1, 1, 2, 2, 4],
        ]

    p = least_squares(residual, guess, max_nfev=32).x
    a, e = solve(p)
    print("pins, pivot, origin", p.round(2), "rms", np.sqrt((e**2).mean(0)), "max", np.abs(e).max(0))
    print("angle range", np.degrees(a.min(0)), np.degrees(a.max(0)))
    for i in [0, 16, 30, 45, 54, 71, 400, 1200]:
        print(i, np.degrees(a[2 * i : 2 * i + 2]).round(1), e[2 * i : 2 * i + 2].round(1))
    data = {
        "upper": p[:3].tolist(),
        "lower": p[3:6].tolist(),
        "pivot": p[6:9].tolist(),
        "offset": p[9:].tolist(),
        "fps": 30000 / 1001,
        "poses": np.c_[travel, a.reshape(-1, 6)].round(6).tolist(),
    }
    (root / "blender/chair/poses.json").write_text(json.dumps(data, separators=(",", ":")))
