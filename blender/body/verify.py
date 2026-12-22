"""Verify deliverable dimensions, contact metrics and four projected treads."""

import json

import cv2
import numpy as np
from atlas import BONE, CACHE, OUT
from views import camera


def read(name):
    return json.loads((OUT / name).read_text())


def validate():
    index = json.loads((CACHE / "index.json").read_text())
    assert len(index) == 132
    assert sum(e["kind"] in BONE for e in index.values()) == 82
    assert sum(e["kind"] == "disk" for e in index.values()) == 23
    assert all(
        (CACHE / f"{key}.obj").exists() and key + ".obj" in (OUT / "PARTS.md").read_text()
        for key in index
    )
    images = {}
    for name in ["side", "back", "contact_macro", "side_low", "style_b"]:
        img = cv2.imread(str(OUT / (name + ".png")), cv2.IMREAD_UNCHANGED)
        assert img.shape == (1080, 1920, 3) and img.dtype == np.uint8
        images[name] = img
    for n in ["style_b", "side_low"]:
        assert all(np.array_equal(a, b) for a, b in zip(camera("side"), camera(n)))
    assert not np.array_equal(images["side"], images["style_b"])
    for i in range(1, 7):
        assert cv2.imread(str(OUT / f"pass_{i:02d}.jpg")).shape == (1728, 1536, 3)
    assert (OUT / "contact_sheet.jpg").read_bytes() == (OUT / "pass_06.jpg").read_bytes()
    back = images["back"]
    mask = cv2.inRange(cv2.cvtColor(back, cv2.COLOR_BGR2HSV), (120, 65, 95), (155, 255, 255))
    _, _, stats, _ = cv2.connectedComponentsWithStats(mask)
    regions = [row.tolist() for row in stats[1:] if row[4] > 2200]
    assert len(regions) == 4, regions
    distances = read("clearance.json")
    result = {"purple_regions_xywh_area": regions}
    for pose in ["high", "low"]:
        rig = read(pose + ".json")
        pres = read(pose + "_pressure.json")
        assert rig["intersections"] == {} and rig["internal"] == [] and rig["atlas_count"] == len(index)
        assert len(rig["centers_mm"]) == len(pres["rollers"]) == 4
        c = np.array(rig["centers_mm"])
        r = []
        for i, m in enumerate(pres["rollers"]):
            assert (
                m["erector_at_peak"]
                and 0 < m["min_skin_gap_y_mm"] < 0.16
                and m["area_within_1mm_mm2"] > 100
            )
            assert min(np.sign(c[i, 0]) * np.array(m["x_span_mm"])) > 0
            r.append(
                [
                    round(v, 3)
                    for v in [
                        m["point"][0],
                        m["point"][2],
                        m["over_erector_pct"],
                        m["min_skin_gap_y_mm"],
                        m["area_within_1mm_mm2"],
                        distances[pose][i]["bone"]["min_sample_mm"],
                        distances[pose][i]["spine"]["min_sample_mm"],
                    ]
                ]
            )
        result[pose] = {
            "span_x_mm": (c[2:, 0] - c[:2, 0]).tolist(),
            "columns": ["x", "z", "erector_pct", "min_gap_y", "area_lt1", "bone_dist", "spine_dist"],
            "data": r,
        }
    (OUT / "validation.json").write_text(json.dumps(result, indent=2))
    print(result)


if __name__ == "__main__":
    validate()
