"""Estimate fundamental and phase of each span, preserve the non-uniform time base."""

from track import *

t, r, c = read()
W = r[:, 1::2, 0] - r[:, ::2, 0]


def fit(a, b, frequency):
    i = (t >= a) & (t < b)

    def residual(f, show=False):
        arg = (t[i] - a) * f * 2 * np.pi
        A = np.c_[np.ones_like(arg), np.cos(arg), np.sin(arg)]
        y = np.c_[W[i], r[i, :, :2].reshape((-1, 8))]
        p, q, s = np.linalg.lstsq(A, y, rcond=None)[0]
        err = np.sqrt(np.mean((y - (A @ np.array([p, q, s]))) ** 2, axis=0))
        if show:
            ph = np.degrees(np.arctan2(s, q))
            print(
                "interval",
                a,
                b,
                "period",
                round(1 / f, 4),
                "Hz",
                round(f, 4),
                "lag deg",
                round((ph[1] - ph[0]) % 360, 2),
            )
            for k in [p, np.hypot(q, s), ph, err]:
                print(np.round(k, 2))
        return np.sum(err[:2] ** 2)

    fit = minimize_scalar(residual, bounds=frequency, method="bounded")
    residual(fit.x, True)


if __name__ == "__main__":
    for a, b in [(0, 12), (20.35, 28.5), (48.45, 59.1), (65.45, 74.95)]:
        fit(a, b, (0.33, 0.42))
    for a, b in [(12.6, 20), (29, 35), (36, 48), (60, 65)]:
        mask = (t > a) & (t < b)
        print(a, b, np.percentile(W[mask], [5, 95], 0), np.median(W[mask], 0))
    for k in range(2):
        for sign in [1, -1]:
            idx = find_peaks(sign * gaussian_filter1d(W[:, k], 2), distance=50, prominence=60)[0]
            print(k, sign, t[idx].round(3), W[idx, k])
    print("travel", np.min(c, 0), np.max(c, 0))
    for j in range(1040, 1460, 15):
        print(round(t[j], 2), c[j, :2])
