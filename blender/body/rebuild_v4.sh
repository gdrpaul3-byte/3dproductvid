#!/bin/bash
# Rebuild from the existing BP3D anatomy cache and read-only chair sources.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
export TMPDIR="$PWD/cache"
blender_bin=/Applications/Blender.app/Contents/MacOS/Blender
render_body_passes() {
    "$blender_bin" -b --factory-startup -t 3 --python-exit-code 1 -P passes4.py -- --spp 6 "$@"
}
case "${1:-stills}" in
    stills)
        python3 -B source4.py
        "$blender_bin" -b --factory-startup -t 3 --python-exit-code 1 -P export4.py
        python3 -B motion4.py
        python3 -B pulse4.py --bake
        python3 -B tissue4.py
        python3 -B pulse4.py
        python3 -B gap_scan4.py
        python3 -B stability4.py
        render_body_passes --frames 0 61 120 158 194 195 240 299
        python3 -B preview4.py 4
        ;;
    movies)
        render_body_passes --batch
        python3 -B movie4.py
        python3 -B inspect4.py
        python3 -B match4.py
        python3 -B verify4.py
        ;;
    clean) python3 -B cleanup4.py ;;
    *) echo "usage: bash rebuild_v4.sh [stills|movies|clean]" >&2; exit 2 ;;
esac
