from base import *
import lens,time,subprocess,shutil
def encode():
    t0=time.monotonic()
    options=['-c:v','libx264','-threads','3','-crf','12','-preset','slow','-vf',
        'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1',
        '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-color_range','tv',
        '-bsf:v','h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1',
        '-sc_threshold','0','-force_key_frames','expr:'+'+'.join(f'eq(n,{a})' for a in lens.cuts[:-1]),'-movflags','+faststart']
    pipe=subprocess.Popen([FF,'-hide_banner','-y','-threads','1','-filter_threads','2',
        '-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-framerate','30','-i','pipe:0',
        '-an',*options,str(WORK/NAME)],stdin=subprocess.PIPE)
    try:
        for j,(a,b) in enumerate(zip(lens.cuts,lens.cuts[1:])):
            f=WORK/f'part{j}.bgr'
            assert f.stat().st_size==(b-a)*H*W*3
            with f.open('rb') as inp: shutil.copyfileobj(inp,pipe.stdin,1<<20)
    finally:
        pipe.stdin.close()
        ret=pipe.wait()
    assert ret==0
    save('encode',dict(seconds=time.monotonic()-t0,sha256=filehash(WORK/NAME),options=options))
if __name__=='__main__':encode()
