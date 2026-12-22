"""Conform H.264 colour tags used by the clean master and the subtitled encode.
No new encode. Require byte-identical decoded frames before promoting a remux."""
from verify import *
def frame_digest(p):
    return subprocess.check_output([FF,'-v','error','-threads','1','-i',str(p),'-pix_fmt','yuv420p','-f','framemd5','pipe:1'])
def conform(p):
    tmp=WORK/'bt709.mp4'
    subprocess.run([FF,'-v','error','-y','-i',str(p),'-map','0:v:0','-an','-c:v','copy','-bsf:v',
                    'h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1',
                    '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(tmp)],check=True)
    src,tagged=frame_digest(p),frame_digest(tmp)
    assert src==tagged and len([l for l in src.splitlines() if not l.startswith(b'#')])==N
    specs=probe(tmp)
    assert any('bt709, progressive' in s for s in specs)
    print(specs,'decoded identical',N,flush=True)
    tmp.replace(p)
    return dict(spec=specs,sha256=sha(p),bytes=p.stat().st_size,frames=N)
if __name__=='__main__':
    meta=read('validation')
    for name,v in meta['summary']['videos'].items():
        p=OUT/name
        assert sha(p)==v['sha256']
        if not any('bt709, progressive' in s for s in v['spec']):
            meta['summary']['videos'][name]=conform(p)
            save('validation',meta)
