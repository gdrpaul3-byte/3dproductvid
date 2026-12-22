#!/bin/bash
# Rebuild the finished stills in the local macOS environment.
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONDONTWRITEBYTECODE=1
blender_exe=/Applications/Blender.app/Contents/MacOS/Blender
run_stage() {
    "$blender_exe" -b -t 6 --factory-startup --python-exit-code 1 -P stage.py -- "$@"
}
python3 -B atlas.py
clang++ -O3 -std=c++17 -dynamiclib surface.cpp -o cache/surface.dylib
python3 -B surface.py
run_stage probe
python3 -B press.py
run_stage check
"$blender_exe" -b -t 3 --factory-startup --python-exit-code 1 -P measure.py
run_stage plates 40 100 side back contact_macro side_low
python3 -B compose.py 6 2
python3 -B verify.py
