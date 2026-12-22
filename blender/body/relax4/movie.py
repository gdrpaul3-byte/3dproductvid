"""Single exposure per frame. No interpolation across camera boundaries."""
import subprocess,time
from scene import *
from refs4 import FF
NAME='relax_insert_v4_clean.mp4'
def crowns(S,i):
    """Local depression below the displaced torso, per actual roller, in mm."""
    skin=S.parts['FJ2810']
    ix,pos,*_=S.motion['FJ2810']
    points=pos[:,(0,2)]
    local=pos[:,1]-skin['v'][ix,1]-settle(i)
    out=[]
    for k,(x,y,z) in enumerate(S.seq[i][1]):
        radius=(31.,31.79)[k%2]
        near=(abs(points[:,0]-x)<43)&(abs(points[:,1]-z)<43)
        dist=np.hypot(points[near,0]-x,points[near,1]-z)
        delta=local[near]
        depth=max(0.,float(delta[dist<radius].max()))
        rim=(dist>radius*.65)&(dist<42.)
        out.append(dict(dent_mm=depth,pct_radius=100*depth/radius,
                        lip_mm=max(0.,float(-delta[rim].min()))))
    return out

def encode():
    return subprocess.Popen([FF,'-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','960x540','-r','30',
        '-i','pipe:0','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1','-an',
        '-c:v','libx264','-preset','fast','-threads','1','-qp','7','-colorspace','bt709','-color_trc','bt709',
        '-color_primaries','bt709','-movflags','+faststart',str(WORK/NAME)],stdin=subprocess.PIPE)

def main():
    t0=time.monotonic()
    checks=read('checks')
    cycles=read('cycles')
    cams={r['plate']:r for r in read('camera')['rows']}
    assert len(checks)==N and not any(r['intersections'] for r in checks)
    assert sorted(r['plate'] for r in cycles)==sorted(cams)==list(range(N+len(lens.extra)))
    assert max(r['centre_error_mm'] for r in cycles)<.002
    S=Setup()
    main=Studio(S)
    aux=Studio(S)
    anchors={}
    stats=[]
    pipe=encode()
    try:
        for i in range(N):
            ref=checks[i]
            pics=[]
            for j,k in enumerate(lens.keys(i)):
                t=time.monotonic()
                view=aux if j else main
                if j:view.state=main.state
                im,r=view.render(k,reuse=bool(j))
                cam=cams[k]
                assert r['frame']==cam['frame']==i and r['view']==cam['view']
                assert np.array_equal(view.eye,cam['eye']) and np.array_equal(view.axes,cam['axes'])
                assert abs(view.f-cam['intrinsics'][0][0])<1.e-8
                assert S.digest()==ref['bone_sha256'] and np.array_equal(S.seq[i][1],ref['centres'])
                for key in ('skin','muscle','rise','fold','vin','vout'):
                    assert abs(view.state[key]-ref[key])<.001,key
                assert max(r['tread'])>200
                if not j:r['crowns']=crowns(S,i)
                # Independently project the current vertebral positions in each view.
                pos=np.vstack([p['v'][::131] for p in S.parts.values() if p['kind']=='spine'])
                points=view.project(pos)[:,:2]
                delta=points-anchors.setdefault(r['view'],points)
                r['anchor_count']=len(pos)
                r['bone_shift_px']=float(np.max(abs(delta)))
                assert r['bone_shift_px']==0
                r['seconds']=time.monotonic()-t
                stats.append(r)
                pics.append(im)
            frame=split(*pics) if len(pics)==2 else pics[0]
            if i in lens.SAMPLES:
                test=cv2.imread(str(WORK/f'qc{i:03d}.png'))
                err=float(cv2.absdiff(frame,test).mean())
                stats[-1]['qc_mae']=err
                assert err<.1,(i,err)
            pipe.stdin.write(frame.tobytes())
            if i%10==0 or i==N-1:print('encoded',i,'sec',round(time.monotonic()-t0,1),flush=True)
    finally:
        pipe.stdin.close()
        code=pipe.wait()
    assert code==0
    save('composite',dict(seconds=time.monotonic()-t0,rows=stats))
if __name__=='__main__':main()
