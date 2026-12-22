#!/bin/bash
# 540p only. No Blender GPU rendering or changes inside the R4 snapshot.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
mkdir -p cache ../../out/body
if [[ ! -f cache/index.json ]]; then python3 -B atlas.py; fi
for lib in surface collision; do
    clang++ -O3 -std=c++17 -dynamiclib "$lib.cpp" -o "cache/$lib.dylib"
done
if [[ ! -f cache/depth.npz ]]; then python3 -B surface.py; fi
/Applications/Blender.app/Contents/MacOS/Blender -b -t 3 --factory-startup --python-exit-code 1 -P export_r4.py
python3 -B tissue.py
python3 -B gap_scan.py
python3 -B preview.py 4
# Only render after examining preview_pass_04.jpg.
if [[ "${1:-}" == "movies" ]]; then
    python3 -B movie.py
    python3 -B inspect_movie.py
fi
