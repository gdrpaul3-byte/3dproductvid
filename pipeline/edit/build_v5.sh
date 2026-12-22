set -e
cd /Users/sunwhikim_macmini1/games/3dvideo-astra; R=repo/out; T=/private/tmp/claude-501/s/007082993670/scratchpad/ed5
N="scale=1920:1080:flags=lanczos,format=yuv420p,setsar=1"
E="-c:v libx264 -crf 12 -preset fast -pix_fmt yuv420p -an"
MI="minterpolate=fps=30:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"
ffmpeg -v error -y -i hf/shotH2.mp4 -vf "$MI,$N" -frames:v 96 $E $T/a.mp4
ffmpeg -v error -y -i hf/shotK2.mp4 -vf "mpdecimate=hi=200:lo=100:frac=0.1,setpts=N/24/TB,$MI,$N" -frames:v 126 $E $T/e.mp4
ffmpeg -v error -y -ss 13.0 -i $R/massage_chair/preview_r7_clean.mp4 -vf "fps=30,$N" -frames:v 60 $E $T/c.mp4
ffmpeg -v error -y -i $R/body/relax_insert_v6_clean.mp4 -vf "fps=30,$N" -frames:v 600 $E $T/d.mp4
ffmpeg -v error -y -i $T/a.mp4 -i $T/c.mp4 -filter_complex "[0:v][1:v]xfade=transition=fade:duration=0.4:offset=2.8,fade=t=in:st=0:d=0.5[v]" -map "[v]" -r 30 $E $T/ac.mp4
ffmpeg -v error -y -i $T/d.mp4 -i $T/e.mp4 -filter_complex "[0:v][1:v]xfade=transition=fadeblack:duration=0.6:offset=19.4[x];[x]fade=t=out:st=22.7:d=0.9[v]" -map "[v]" -r 30 $E $T/de.mp4
printf "file '$T/ac.mp4'\nfile '$T/de.mp4'\n" > $T/list.txt
ffmpeg -v error -y -f concat -safe 0 -i $T/list.txt -c copy $T/video.mp4
ffmpeg -v error -y -i hf/thump.wav -af "atrim=0:0.9,lowpass=f=140,highpass=f=30,afade=t=out:st=0.3:d=0.4,volume=3" $T/thump.wav
ffmpeg -v error -y -i hf/music_v1.m4a -i hf/music_v1.m4a -filter_complex "[0:a]atrim=0:24.8,asetpts=PTS-STARTPTS[a];[1:a]atrim=27.0:32,asetpts=PTS-STARTPTS[b];[a][b]acrossfade=d=0.6:c1=tri:c2=tri[o]" -map "[o]" $T/music.wav
python3 - <<EOF
T='$T'; R='$R'
peaks=[l.split('\t') for l in open(R+'/body/relax_v6_peaks.txt').read().strip().split('\n')]
off=4.8; n=len(peaks); L=28.4
ins=''.join(f" -i {T}/thump.wav" for _ in peaks)
fc=[f"[0:a]atrim=0:{L},asetpts=PTS-STARTPTS,afade=t=in:st=0:d=0.6,afade=t=out:st={L-2.4}:d=2.4[m]",
    "[1:a]atrim=0:19.5,asetpts=PTS-STARTPTS,volume=0.18,afade=t=in:st=0:d=1,afade=t=out:st=17.5:d=2,adelay=4800|4800[bed]"]
for i,p in enumerate(peaks):
    w=0.3+0.3*min(1.0,float(p[2])/0.6)
    ms=int((off+float(p[0])-0.06)*1000); fc.append(f"[{i+2}:a]volume={w:.2f},adelay={ms}|{ms}[t{i}]")
fc.append("[m][bed]"+''.join(f"[t{i}]" for i in range(n))+f"amix=inputs={n+2}:duration=first:normalize=0,alimiter=limit=0.9,loudnorm=I=-16:TP=-1.5,aresample=48000[au]")
open(T+'/cmd.sh','w').write(f"ffmpeg -v error -y -i {T}/music.wav -i hf/sfx_v1.wav{ins} -filter_complex \"{';'.join(fc)}\" -map \"[au]\" -t {L} -c:a aac -b:a 192k {T}/audio.m4a\n")
EOF
bash $T/cmd.sh
ffmpeg -v error -y -i $T/video.mp4 -i $T/audio.m4a -c:v libx264 -crf 18 -preset slow -pix_fmt yuv420p -profile:v high -c:a copy -movflags +faststart -shortest edit/relax_ad_v5.mp4
ffmpeg -i edit/relax_ad_v5.mp4 2>&1 | grep -o "Duration: [0-9:.]*"
