"""Single compositor and single ffmpeg. Both encodes see exactly the same pixels."""
import subprocess,time
from portrait import *
from movie4 import label,marked,box
from refs4 import FF
NAMES=['relax_insert_v2_clean.mp4','relax_insert_v2.mp4']
def encode():
    cmd=[FF,'-hide_banner','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24',
        '-s','960x1080','-r','30','-i','pipe:0','-filter_complex_threads','1',
        '-filter_complex','[0:v]split=2[a][b];[a]crop=960:540:0:0,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[clean];[b]crop=960:540:0:540,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p[notice]']
    for tag,name in zip(['clean','notice'],NAMES):
        cmd+=['-map','['+tag+']','-an','-c:v','libx264','-preset','fast','-threads','1','-qp','7',
              '-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709',
              '-movflags','+faststart',str(WORK/name)]
    return subprocess.Popen(cmd,stdin=subprocess.PIPE)

def main():
    t0=time.monotonic()
    checks=read('checks')
    cycles=read('cycles')
    assert len(checks)==N and all(not q['intersections'] for q in checks)
    assert sorted(r['name'] for r in cycles)==['c105']+[f'f{i:03d}' for i in range(N)]
    assert max(q['centre_error_mm'] for q in cycles)<.002
    setup=Setup()
    scene=Insert(setup)
    caption=label()
    cv2.setNumThreads(2)
    camera0=lens.camera(0)
    stats=[]
    # Verify 3D position and projection of fixed tissue and of the full bone set.
    far=[]
    for name,(ix,pos,*_) in setup.motion.items():
        keep=np.where((abs(pos[:,0])>92)|(pos[:,2]>1401)|(pos[:,2]<1096))[0][::9]
        if len(keep):
            far.append((name,ix[keep],scene.project(pos[keep])[:,:2]))
    pipe=encode()
    try:
        for i in range(N):
            t=time.monotonic()
            frame,q=scene.render(i)
            assert setup.digest()==checks[i]['bone_sha256']
            m,c,p,spin=setup.seq[i]
            for k,v in zip(['centres','spin','skin','muscle'],[c,spin,q['skin'],q['muscle']]):
                assert np.allclose(checks[i][k],v,atol=1e-5)
            assert all(np.array_equal(a,b) for a,b in zip(camera0,lens.camera(i)))
            assert min(q['visible'])>0 and np.min(q['margins'])>0
            if i in SAMPLES:
                # Stills have the same exposure, sampling, and colour transforms.
                expected=cv2.imread(str(WORK/f'qc{lens.chosen}_{i:03d}.png'))
                q['qc_mae']=float(cv2.absdiff(frame,expected).mean())
                assert q['qc_mae']<.4
            q['far_sample_count']=sum(len(ix) for _,ix,_ in far)
            q['far_movement_px']=float(max(np.abs(scene.project(setup.parts[name]['v'][ix])[:,:2]-origin).max()
                  for name,ix,origin in far))
            q['seconds']=float(time.monotonic()-t)
            stats.append(q)
            pipe.stdin.write(frame.tobytes())
            pipe.stdin.write(marked(frame,caption).tobytes())
            if i%10==0:print(i,'elapsed',round(time.monotonic()-t0,2),'blue-white',round(q['wake']),'far',q['far_movement_px'],flush=True)
    finally:
        pipe.stdin.close()
        rc=pipe.wait()
    assert rc==0 and len(stats)==N
    save('composite',dict(seconds=time.monotonic()-t0,rows=stats))
    print('done',len(stats),'far movement',max(q['far_movement_px'] for q in stats),flush=True)
if __name__=='__main__':main()
