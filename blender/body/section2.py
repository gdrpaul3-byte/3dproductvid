"""Measure actual sagittal Y intervals, independent of the translucent film."""

import json
from atlas import MUSCLE, OUT
from tissue2 import Setup
from surface import field


def run():
    s = Setup()
    rows = []
    for i in (120, 138, 158, 178, 194):
        s.pose(i, False)
        skin = field([(p["v"], p["f"]) for p in s.parts.values() if p["kind"] == "skin"])
        muscle = field([(p["v"], p["f"]) for p in s.parts.values() if p["kind"] in MUSCLE])
        x = (160 - 53) * 4
        # One fixed vertical level, one sample that follows the moving centre.
        for z in (1326, 1346.75, round(s.seq[i][1][0, 2] * 4) / 4):
            k = (int((z - 750) * 4), x)
            rest = s.maps["skin"][k] - s.maps["muscle"][k]
            observed = skin[k] - muscle[k]
            rows.append(dict(frame=i, x=-53, z=float(z), rest_y=float(rest), actual_y=float(observed)))
            print(i, z, round(float(rest), 2), round(float(observed), 2))
    (OUT / "preview_v2_section.json").write_text(json.dumps(rows, indent=1))


if __name__ == "__main__":
    run()
