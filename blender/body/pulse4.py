"""Check the temporal profile after interpolation at the actual moving vertices."""

import json, sys
import numpy as np
from motion4 import shots
from tissue4 import Setup
from camera4 import shot
from atlas import OUT, CACHE


def validate(bake=False):
    s = Setup(use_corrections=not bake)
    fixes = {}
    result = {}
    for a, b in shots[:2]:
        result[shot(a)] = {}
        groups = [
            [e for e in s.motion if (s.parts[e]["kind"] == "skin") == skin] for skin in [True, False]
        ]
        series = [np.empty((b - a, sum(len(s.motion[e][0]) for e in group)), "f") for group in groups]
        for i in range(a, b):
            s.pose(i)
            for arr, group in zip(series, groups):
                arr[i - a] = np.concatenate([s.parts[e]["d"][s.motion[e][0]] for e in group])
        for name, arr, group in zip(["skin", "muscle"], series, groups):
            offsets = np.cumsum([0] + [len(s.motion[e][0]) for e in group])
            assert np.all(arr[[0, -1]] == 0)
            used = 0
            rebound = 0.0
            count = 0
            for j in range(0, arr.shape[1], 8192):
                q = arr[:, j : j + 8192]
                used += int((q.max(0) > 0).sum())
                lifted = np.minimum(np.maximum.accumulate(q, 0), np.maximum.accumulate(q[::-1], 0)[::-1])
                valley = lifted - q
                if bake:
                    for t, m in zip(*np.where(valley > 0)):
                        v = j + m
                        g = int(np.searchsorted(offsets, v, side="right") - 1)
                        fixes.setdefault(str(a + t), {}).setdefault(group[g], []).append(
                            [int(v - offsets[g]), float(lifted[t, m])]
                        )
                else:
                    assert not valley.any()
                count += int((valley.max(0) > 0.01).sum())
                rebound = max(rebound, float(valley.max()))
            result[shot(a)][name] = dict(
                active_vertices=used, largest_secondary_dip_mm=rebound, dip_over_001_mm=count
            )
        print(shot(a), result[shot(a)], flush=True)
    if bake:
        (CACHE / "m4_vertices.json").write_text(json.dumps(fixes))
        print("Affected frames", sorted(map(int, fixes)))
    fname = "preview_v4_before_pulse.json" if bake else "preview_v4_pulse.json"
    (OUT / fname).write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    validate("--bake" in sys.argv)
