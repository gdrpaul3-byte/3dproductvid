#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p cache/relax_v6
export PYTHONDONTWRITEBYTECODE=1 TMPDIR="$PWD/cache/relax_v6" VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
blender_one() {
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -t 3 --python-exit-code 1 -P relax6/engine.py -- "$@"
}
case "$1" in
  extract) python3 -B relax6/base.py && blender_one extract ;;
  plates) blender_one "$@" ;;
  *) stage="$1"; shift; python3 -B "relax6/$stage.py" "$@" ;;
esac
