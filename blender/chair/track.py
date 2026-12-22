"""Extract screen-space landmarks. Only numeric measurements go to the rig."""

from pathlib import Path
import numpy as np, cv2, csv
from scipy.signal import find_peaks
from scipy.ndimage import gaussian_filter1d
from scipy.optimize import minimize_scalar

root = Path(__file__).resolve().parents[2]
out = root / "out/massage_chair"


def rolls(frame):
    hsv = cv2.cvtColor(frame[80:955, 730:1420], cv2.COLOR_BGR2HSV)
    mask = cv2.inRange(hsv, (120, 54, 45), (153, 255, 255))
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    result = [(np.nan,) * 4] * 4
    for x, y, w, h, a in sorted(stats[1:], key=lambda v: v[4]):
        if a < 2500 or w < 50 or h < 80:
            continue
        x, y = x + 730 + w / 2, y + 80 + h / 2
        result[int(x > 1100 - (y - 300) * 0.14) + 2 * int(y > 500)] = (x, y, w, h)
    return np.array(result)


def track():
    vid = cv2.VideoCapture(str(root / "refs/chair_ref.mp4"))
    fps = vid.get(cv2.CAP_PROP_FPS)
    ref = cv2.imread(str(root / "refs/chair_full_1s.png"))
    print(fps, rolls(ref))
    logo = ref[861:937, 1032:1230]
    with (out / "tracks.csv").open("w") as fp:
        wr = csv.writer(fp)
        wr.writerow(
            ["frame", "time"]
            + [r + "_" + d for r in ("UL", "UR", "LL", "LR") for d in "xywh"]
            + ["rail_dx", "rail_dy", "ncc"]
        )
        i = 0
        while True:
            ret, bgr = vid.read()
            if not ret:
                break
            corr = cv2.matchTemplate(bgr[690:1060, 930:1340], logo, cv2.TM_CCOEFF_NORMED)
            _, v, _, (dx, dy) = cv2.minMaxLoc(corr)
            wr.writerow([i, round(i / fps, 6), *rolls(bgr).flatten(), dx - 102, dy - 171, round(v, 4)])
            i += 1


def read():
    data = np.loadtxt(out / "tracks.csv", delimiter=",", skiprows=1)
    t = data[:, 1]
    r = data[:, 2:18].reshape((-1, 4, 4))
    return t, r, data[:, 18:]


if __name__ == "__main__":
    track()
    t, r, c = read()
    print(len(r), np.isnan(r[:, :, 0]).sum(axis=0), np.nanmin(r, axis=0), np.nanmax(r, axis=0))
    w = r[:, 1::2, 0] - r[:, ::2, 0]
    for i in range(0, len(t), 30):
        a = slice(i, i + 30)
        print(
            "%2d" % round(t[i]),
            *np.round(
                np.r_[np.nanmin(w[a], 0), np.nanmax(w[a], 0), r[i, :, 1], c[i, :2], c[i, 2] * 100]
            ).astype(int),
        )
