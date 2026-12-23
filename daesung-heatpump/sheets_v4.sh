#!/bin/zsh
# Make inspection sheets from Cycles renders, or encode the approved delivery.
set -eu
cd "$(dirname "$0")"/..
export PATH="$HOME/.local/bin:$PATH"
D=daesung-heatpump
O=out/daesung-heatpump
Q=$O/qc_v4
T=$O/work_v4
P=/Applications/Blender.app/Contents/Resources/5.3/python/bin/python3.13
V=$D/heatpump_principle_v4_6s.mp4
function encode_heatpump_v4 () {
    ffmpeg -y -v error -framerate 24 -start_number 1 -i "$1/f%04d.png" -frames:v 144 -an -map_metadata -1 \
    -vf 'scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709' \
    -c:v libx264 -threads 3 -crf 10 -preset slow -x264-params bframes=0:aq-mode=3:colorprim=bt709:transfer=bt709:colormatrix=bt709 -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
    -color_range tv -movflags +faststart "$2"
}
case "$1" in
animatic)
    encode_heatpump_v4 "$T/draft" "$O/animatic_v4.mp4"
    "$P" "$D/motion_v4.py"
    ffmpeg -v error -y -i "$O/animatic_v4.mp4" -vf "select='not(mod(n,6))',tile=4x6:padding=3" -frames:v 1 -q:v 1 "$Q/animatic.jpg"
    ;;
preview)
    for i in 0008 0030 0054 0073 0092 0107 0121 0140; do test -s "$Q/master/f$i.png"; done
    ffmpeg -v error -y -pattern_type glob -i "$Q/master/f*.png" -vf 'scale=832:468:flags=lanczos,tile=2x4:padding=4:color=0x11243a' -frames:v 1 -q:v 1 "$D/qc_stills_v4.jpg"
    ffmpeg -v error -y -pattern_type glob -i "$Q/master/f*.png" -vf 'drawbox=x=0:y=930:w=1920:h=150:color=0x54efa9@0.85:t=4,drawbox=x=0:y=0:w=420:h=140:color=0x54efa9@0.85:t=4,scale=768:432:flags=lanczos,tile=2x4:padding=4:color=0x11243a' -frames:v 1 -q:v 1 "$Q/safe.jpg"
    ;;
deliver)
    for i in {0001..0144}; do test -s "$O/png_v4/f$i.png"; done
    encode_heatpump_v4 "$O/png_v4" "$V"
    ffmpeg -v error -y -i "$V" -vf "select='not(mod(n,12))',scale=640:360:flags=lanczos,tile=3x4:padding=4:color=0x121822" -frames:v 1 -q:v 1 "$D/contact_v4.jpg"
    ffmpeg -v error -y -i "$V" -vf "select='eq(n,0)+eq(n,143)',tile=1x2:padding=3" -frames:v 1 -q:v 1 "$Q/ends.jpg"
    ffmpeg -v error -y -i "$V" -vf "scale=288:162,tile=6x6:padding=2" -fps_mode vfr -q:v 2 "$Q/all_%02d.jpg"
    "$P" "$D/qc_v4.py"
    ;;
*) exit 1 ;;
esac
