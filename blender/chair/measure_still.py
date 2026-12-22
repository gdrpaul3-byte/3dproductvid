"""Remeasure match_ref with the same four masks as the original video tracker."""

import csv
import cv2
import numpy as np
from track import out, root, rolls


def measure():
    real = cv2.imread(str(root / "refs/chair_full_1s.png"))
    still = cv2.imread(str(out / "qc/match_ref.png"))
    assert real.shape == still.shape == (1080, 1920, 3)
    ref, model = map(rolls, (real, still))
    displacement = model[:, :2] - ref[:, :2]
    distance = np.linalg.norm(displacement, axis=1)
    assert np.isfinite(distance).all(), "Missing roller mask"
    with (out / "roller_error.csv").open("w", newline="") as fp:
        w = csv.writer(fp)
        w.writerow(
            [
                "roller",
                *[f"{v}_{k}" for v in ("reference", "render") for k in "xywh"],
                "dx",
                "dy",
                "distance_px",
            ]
        )
        for k, tag in enumerate(("UL", "UR", "LL", "LR")):
            w.writerow([tag, *ref[k], *model[k], *displacement[k], round(distance[k], 4)])
    print("Mean %.3f px, max %.3f px" % (distance.mean(), distance.max()))


if __name__ == "__main__":
    measure()
