#!/bin/zsh
# Make inspection sheets from Cycles renders, or encode the approved delivery.
set -eu
cd "$(dirname "$0")"/..
export PATH="$HOME/.local/bin:$PATH"
D=daesung-heatpump
O=out/daesung-heatpump
Q=$O/qc_v6
T=$O/work_v6
P=/Applications/Blender.app/Contents/Resources/5.3/python/bin/python3.13
V=$D/heatpump_principle_v6_6s.mp4
function encode_heatpump_v6 () {
    ffmpeg -y -v error -framerate 24 -start_number 1 -i "$1/f%04d.png" -frames:v 144 -an -map_metadata -1 \
    -vf 'scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p,setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709' \
    -c:v libx264 -threads 3 -crf 10 -preset slow -x264-params bframes=0:aq-mode=3:colorprim=bt709:transfer=bt709:colormatrix=bt709 -colorspace bt709 -color_primaries bt709 -color_trc bt709 \
    -color_range tv -movflags +faststart "$2"
}
case "$1" in
animatic)
    encode_heatpump_v6 "$T/draft" "$O/animatic_v6.mp4"
    "$P" "$D/motion_v6.py"
    ffmpeg -v error -y -i "$O/animatic_v6.mp4" -vf "select='not(mod(n,6))',tile=4x6:padding=3" -frames:v 1 -q:v 1 "$Q/animatic.jpg"
    ;;
preview)
    for i in 0061 0073 0084 0100 0115 0136; do test -s "$Q/master/f$i.png"; done
    ffmpeg -v error -y -pattern_type glob -i "$Q/master/f*.png" -vf 'scale=832:468:flags=lanczos,tile=2x3:padding=4:color=0x11243a' -frames:v 1 -q:v 1 "$D/qc_stills_v6.jpg"
    ffmpeg -v error -y -pattern_type glob -i "$Q/master/f*.png" -vf 'drawbox=x=0:y=890:w=1920:h=2:color=0xe9be63@0.85:t=2,drawbox=x=0:y=930:w=1920:h=150:color=0x54efa9@0.85:t=4,drawbox=x=0:y=0:w=420:h=140:color=0x54efa9@0.85:t=4,scale=768:432:flags=lanczos,tile=2x3:padding=4:color=0x11243a' -frames:v 1 -q:v 1 "$Q/safe.jpg"
    ffmpeg -y -v error -pattern_type glob -i "$Q/master/f00*.png" -vf 'crop=476:334:784:168,tile=3x1:padding=6' -frames:v 1 -q:v 1 "$Q/particle_stills.jpg"
    "$P" "$D/motion_v6.py" > "$Q/motion.log"
    "$P" "$D/transfer_v6.py"
    "$P" "$D/qc_v6.py" --preview
    ;;
deliver)
    for i in {0001..0144}; do test -s "$O/png_v6/f$i.png"; done
    encode_heatpump_v6 "$O/png_v6" "$V"
    ffmpeg -v error -y -i "$V" -vf "select='between(n,39,54)',crop=1040:612:288:166,scale=448:-2:flags=lanczos,tile=4x4:padding=4:color=0x0d1b2e" -frames:v 1 -q:v 1 "$Q/dissolve.jpg"
    ffmpeg -v error -y -i "$V" -vf "select='between(n,54,74)*not(mod(n-54,4))',crop=568:432:824:138,tile=3x2:padding=4:color=0x0d1b2e" -frames:v 1 -q:v 1 "$Q/transfer.jpg"
    ffmpeg -v error -y -i "$V" -vf "select='between(n,92,102)*not(mod(n-92,2))',crop=780:376:766:366,scale=544:-2:flags=lanczos,tile=3x2:padding=4:color=0x0d1b2e" -frames:v 1 -q:v 1 "$Q/sleeve.jpg"
    ffmpeg -v error -y -i "$V" -vf "select='not(mod(n,12))',scale=640:360:flags=lanczos,tile=3x4:padding=4:color=0x121822" -frames:v 1 -q:v 1 "$D/contact_v6.jpg"
    ffmpeg -v error -y -i "$V" -vf "select='eq(n,0)+eq(n,143)',tile=1x2:padding=3" -frames:v 1 -q:v 1 "$Q/ends.jpg"
    ffmpeg -v error -y -i "$V" -vf "scale=288:162,tile=6x6:padding=2" -fps_mode vfr -q:v 2 "$Q/all_%02d.jpg"
    marks="select='eq(n,60)+eq(n,72)+eq(n,83)+eq(n,99)+eq(n,114)+eq(n,135)'"
    ffmpeg -v error -y -i "$D/heatpump_principle_v5_6s.mp4" -i "$V" -filter_complex "[0:v]${marks},scale=800:450:flags=lanczos,setsar=1,format=gbrp[a];[1:v]${marks},scale=800:450:flags=lanczos,setsar=1,format=gbrp[b];[a][b]hstack,tile=1x6:padding=5:color=0x131a25" -frames:v 1 -q:v 1 "$D/compare_v5_v6.jpg"
    "$P" "$D/qc_v6.py"
    ;;
*) exit 1 ;;
esac
