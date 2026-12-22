#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p cache/relax_v1
export PYTHONDONTWRITEBYTECODE=1 TMPDIR="$PWD/cache/relax_v1" VECLIB_MAXIMUM_THREADS=2 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=2
blender_one() {
  /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -t 3 --python-exit-code 1 -P "relax/$1.py" -- "${@:2}"
}
case "$1" in
  extract) python3 -B relax/base.py && blender_one extract ;;
  plates) shift; blender_one plates "$@" ;;
  *) stage="$1"; shift; python3 -B "relax/$stage.py" "$@" ;;
esac
