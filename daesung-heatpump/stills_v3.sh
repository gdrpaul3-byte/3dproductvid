#!/bin/zsh
# After building the Cycles caches, check the shot at eight timestamps plus transition details.
set -eu
cd "$(dirname "$0")"/..
D=daesung-heatpump
Q=out/daesung-heatpump/qc_v3
B=/Applications/Blender.app/Contents/MacOS/Blender
export PATH="$HOME/.local/bin:$PATH"
"$B" -b --factory-startup -t 3 --python-exit-code 1 -P "$D/heatpump_v3.py" -- measure
"$B" -b --factory-startup -t 3 --python-exit-code 1 -P "$D/heatpump_v3.py" -- preview
ffmpeg -loglevel error -y -pattern_type glob -i "$Q/master/f*.png" -vf 'scale=800:450:flags=lanczos,tile=2x4:padding=4:color=0x0c141b' -frames:v 1 -q:v 1 "$D/qc_stills_v3.jpg"
"$B" -b --factory-startup -t 3 --python-exit-code 1 -P "$D/heatpump_v3.py" -- preview --out study --frames 31 32 33 34 41 43 45 47 49 50 51 52 53 55 56 57 58 61 63 66 71 74 79 85 92 94 96 97 98 99 100 101 102 127 130 134
ffmpeg -loglevel error -y -pattern_type glob -i "$Q/study/*.png" -vf 'crop=487:279:309:580,tile=4x6:padding=3' -frames:v 1 -q:v 1 "$Q/transition.jpg"
ffmpeg -loglevel error -y -pattern_type glob -i "$Q/study/*.png" -vf 'trim=start_frame=8:end_frame=16,crop=590:418:0:280,scale=464:-1,tile=2x4:padding=3' -frames:v 1 -q:v 1 "$Q/air.jpg"
ffmpeg -loglevel error -y -pattern_type glob -i "$Q/study/*.png" -vf 'trim=start_frame=24,crop=470:227:633:606,tile=3x4:padding=3' -frames:v 1 -q:v 1 "$Q/pipe.jpg"
