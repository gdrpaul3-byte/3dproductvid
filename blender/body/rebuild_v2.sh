#!/bin/bash
# V2 CPU preview. All caches, including extracted OBJ files, stay under blender/body.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
mkdir -p cache ../../out/body
if [[ ! -f cache/index.json ]]; then python3 -B atlas.py; fi
for lib in surface collision depth2; do
    clang++ -O3 -std=c++17 -dynamiclib "$lib.cpp" -o "cache/$lib.dylib"
done
if [[ ! -f cache/depth.npz ]]; then python3 -B surface.py; fi
/Applications/Blender.app/Contents/MacOS/Blender -b -t 3 --factory-startup --python-exit-code 1 -P export_r4.py -- --v2
python3 -B tissue2.py
python3 -B gap_scan2.py
python3 -B section2.py
python3 -B inspect_relief.py
python3 -B preview2.py 5
if [[ "${1:-}" == "movies" ]]; then
    python3 -B movie2.py
    python3 -B inspect2.py
fi
