#!/bin/zsh
# Make inspection sheets from Cycles renders, or encode the approved delivery.
set -eu
cd "$(dirname "$0")"/..
export PATH="$HOME/.local/bin:$PATH"
D=daesung-heatpump
O=out/daesung-heatpump
Q=$O/qc_v7
T=$O/work_v7
P=/Applications/Blender.app/Contents/Resources/5.3/python/bin/python3.13
V=$D/heatpump_principle_v7_6s.mp4
function encode_heatpump_v7 () {
    ffmpeg -y -v error -framerate 24 -start_number 1 -i "$1/f%04d.png" -frames:v 144 -an -map_metadata -1 \
    -vf 'scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709' \
    -c:v libx264 -threads 3 -crf 10 -preset slow -x264-params bframes=0:aq-mode=3:colorprim=bt709:transfer=bt709:colormatrix=bt709 -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
    -color_range tv -movflags +faststart "$2"
}
case "$1" in
preview)
    for i in 0001 0061 0073 0085 0106 0121 0124 0127; do test -s "$Q/master/f$i.png"; done
    "$P" -B "$D/qc_v7.py" --preview
    ffmpeg -y -v error -pattern_type glob -i "$Q/master/f*.png" -vf 'scale=736:414:flags=lanczos,tile=2x4:padding=4:color=0x0e1c31' -frames:v 1 -q:v 1 "$D/qc_stills_v7.jpg"
    ffmpeg -y -v error -pattern_type glob -i "$Q/master/f00[678]*.png" -vf 'scale=448:252:flags=lanczos,tile=3x1:padding=4' -frames:v 1 -q:v 1 "$Q/small.jpg"
    ;;
deliver)
    for i in {0001..0144}; do test -s "$O/png_v7/f$i.png"; done
    encode_heatpump_v7 "$O/png_v7" "$V"
    ffmpeg -v error -y -i "$V" -vf "select='not(mod(n,12))',scale=640:360:flags=lanczos,tile=3x4:padding=4:color=0x0e1c31" -frames:v 1 -q:v 1 "$D/contact_v7.jpg"
    ffmpeg -v error -y -i "$V" -vf "select='eq(n,0)+eq(n,143)',tile=1x2:padding=4" -frames:v 1 -q:v 1 "$Q/ends.jpg"
    ffmpeg -v error -y -i "$V" -vf "scale=288:162,tile=6x6:padding=2" -fps_mode vfr -q:v 2 "$Q/all_%02d.jpg"
    # Frame zero is f0001. Stack matching v6/v7 images vertically, then arrange in two strips.
    marks="select='between(n,60,84)*not(mod(n-60,6))+between(n,108,132)*not(mod(n-108,6))'"
    ffmpeg -v error -y -i "$D/heatpump_principle_v6_6s.mp4" -i "$V" -filter_complex "[0:v]${marks},scale=800:450:flags=lanczos,setsar=1,format=gbrp[a];[1:v]${marks},scale=800:450:flags=lanczos,setsar=1,format=gbrp[b];[a][b]vstack,tile=5x2:padding=10:margin=6:color=0x0e1c31" -frames:v 1 -q:v 1 "$D/compare_v6_v7.jpg"
    ffmpeg -y -v error -start_number 61 -i "$O/png_v7/f%04d.png" -vf "crop=524:352:702:165,scale=236:-2:flags=lanczos,tile=5x5:padding=3:color=0x111f30" -frames:v 1 -q:v 1 "$Q/motion.jpg"
    ffmpeg -y -v error -start_number 115 -i "$O/png_v7/f%04d.png" -vf "crop=960:256:794:540,scale=485:-2:flags=lanczos,tile=2x7:padding=3:color=0x111f30" -frames:v 1 -q:v 1 "$Q/run.jpg"
    "$P" -B "$D/qc_v7.py"
    ;;
*) exit 1 ;;
esac
