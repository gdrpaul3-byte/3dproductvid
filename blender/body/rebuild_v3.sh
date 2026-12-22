#!/bin/bash
# V3 uses the existing v2 BodyParts3D + chair_r4 bind cache and v2 inspection data.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
test -f cache/v2_bind_wheel0.npz
test -f ../../out/body/preview_v2_checks.json
if [[ "${1:-}" == movies ]]; then
    python3 -B movie3.py
    python3 -B inspect3.py
    python3 -B xt3.py
else
    python3 -B motion3.py
    python3 -B pulse3.py --bake
    python3 -B tissue3.py
    python3 -B gap_scan3.py
    python3 -B stability3.py
    python3 -B pulse3.py
    python3 -B preview3.py 3
fi
