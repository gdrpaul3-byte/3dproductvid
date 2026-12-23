#!/bin/zsh
# Run after visual approval of the six 1080p stills. Reuses the same linear caches.
set -eu
cd "$(dirname "$0")"/..
D=daesung-heatpump
O=out/daesung-heatpump
Q=$O/qc_v2
V=$D/heatpump_principle_v2_6s.mp4
B=/Applications/Blender.app/Contents/MacOS/Blender
P=/Applications/Blender.app/Contents/Resources/5.3/python/bin/python3.13
export PATH="$HOME/.local/bin:$PATH"
for i in 0013 0037 0063 0083 0111 0140; do test -s "$Q/master/f$i.png"; done
if [[ "${1:-}" != "--encode-only" ]]; then
"$B" -b --factory-startup -t 3 --python-exit-code 1 -P "$D/heatpump_v2.py" -- finish
fi
for i in 0013 0037 0063 0083 0111 0140; do cmp "$Q/master/f$i.png" "$O/png_v2/f$i.png"; done
ffmpeg -loglevel error -y -framerate 24 -start_number 1 -i "$O/png_v2/f%04d.png" -frames:v 144 -an -map_metadata -1 \
    -vf 'scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709' \
    -c:v libx264 -threads 3 -crf 15 -preset slow -x264-params colorprim=bt709:transfer=bt709:colormatrix=bt709 -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
    -color_range tv -movflags +faststart "$V"
ffmpeg -v error -y -i "$V" -vf "select='not(mod(n,12))',scale=640:360:flags=lanczos,tile=3x4:padding=4:color=0x121822" -frames:v 1 -q:v 1 "$D/contact_v2.jpg"
six="select='eq(n,12)+eq(n,36)+eq(n,62)+eq(n,82)+eq(n,110)+eq(n,139)'"
ffmpeg -v error -y -i "$D/heatpump_principle_6s.mp4" -i "$V" -filter_complex "[0:v]${six},scale=800:450:flags=lanczos,setsar=1,format=gbrp[a];[1:v]${six},scale=800:450:flags=lanczos,setsar=1,format=gbrp[b];[a][b]hstack,tile=1x6:padding=5:color=0x131a25" -frames:v 1 -q:v 1 "$D/compare_v1_v2.jpg"
ffmpeg -v error -y -i "$V" -vf "select='eq(n,0)+eq(n,143)',tile=1x2:padding=3" -frames:v 1 -q:v 1 "$Q/ends.jpg"
ffmpeg -v error -y -i "$V" -vf "select='eq(n,143)',drawbox=x=0:y=930:w=1920:h=150:color=0x65f0ab@0.7:t=2,drawbox=x=0:y=0:w=420:h=140:color=0x65f0ab@0.7:t=2" -frames:v 1 -q:v 1 "$Q/safe.jpg"
"$P" "$D/qc_v2.py"
