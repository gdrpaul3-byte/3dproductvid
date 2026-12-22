"""One clean master. The notice is added to its native YUV planes during verification."""
import subprocess,time
from scene import *
from movie4 import label
from refs4 import FF
NAMES=['relax_insert_v3_clean.mp4','relax_insert_v3.mp4']
def encode():
    return subprocess.Popen([FF,'-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','960x540','-r','30',
        '-i','pipe:0','-vf','scale=out_color_matrix=bt709:out_range=tv,format=yuv420p','-an',
        '-c:v','libx264','-preset','fast','-threads','1','-qp','7','-colorspace','bt709','-color_trc','bt709',
        '-color_primaries','bt709','-movflags','+faststart',str(WORK/NAMES[0])],stdin=subprocess.PIPE)

def edits(i):
    # Nine rendered exposures per transition. Shift both angles over the SAME state.
    for j,mark in enumerate((90,210)):
        if abs(i-mark)<=4:
            a=.5-.5*math.cos(math.pi*(i-mark+5)/10.)
            return [(lens.key(j,i),1.-a),(lens.key(j+1,i),a)]
    return [(i,1.)]
class Probes:
    """Follow the same original material vertices, independently of projection."""
    def __init__(self,S):
        self.skin=S.parts['FJ2810']
        v=self.skin['rest3']
        self.lines=[]
        for z in (1345,1332):
            sel=np.flatnonzero((v[:,1]>-30)&(np.abs(v[:,2]-z)<3)&(np.abs(v[:,0])<114))
            x,y,h=v[sel].T
            self.lines.append([sel[np.argmin((x-p)**2+(h-z)**2-.002*y)] for p in range(-108,109)])
        self.lines=np.array(self.lines)
        self.points=[]
        for side in [-1,1]:
            ix=np.flatnonzero((side*v[:,0]>158)&(side*v[:,0]<191)&(v[:,2]<1400))
            self.points.append(ix[np.argmax(v[ix,2])])
    def add(self,q):
        d=self.skin['v'][self.points]-self.skin['rest3'][self.points]
        q['shoulders_mm']=d.tolist()
        q['skin_profiles']=np.round(-self.skin['d'][self.lines].astype(float),4).tolist()
def main():
    t0=time.monotonic()
    checks=read('checks')
    cycles=read('cycles')
    assert len(checks)==N and all(not q['intersections'] for q in checks)
    assert sorted(r['plate'] for r in cycles)==list(range(N+len(lens.extra)))
    assert max(q['centre_error_mm'] for q in cycles)<.002
    setup=Setup()
    scene=Film(setup)
    probes=Probes(setup)
    cv2.setNumThreads(2)
    stats=[]
    cams={r['plate']:r for r in read('camera')['rows']}
    pipe=encode()
    try:
        for i in range(N):
            frames=[]
            for k,wt in edits(i):
                t=time.monotonic()
                frame,q=scene.render(k)
                c=cams[k]
                assert i==q['frame']==c['frame'] and np.array_equal(scene.eye,c['eye']) and np.array_equal(scene.axes,c['axes'])
                assert abs(q['fov']-c['fov'])<1.e-8
                r=checks[i]
                assert setup.digest()==r['bone_sha256']
                assert np.array_equal(setup.seq[i][1],r['centres'])
                assert abs(r['skin']-q['skin'])<.00001 and abs(r['muscle']-q['muscle'])<.00001
                assert min(q['visible'][::2])>500
                if k in lens.SAMPLES:
                    expected=cv2.imread(str(WORK/f'qc{k:03d}.png'))
                    q['qc_mae']=float(cv2.absdiff(frame,expected).mean())
                    assert q['qc_mae']<.2,q
                q['weight']=wt
                if k==i:probes.add(q)
                q['seconds']=time.monotonic()-t
                stats.append(q)
                frames.append(frame)
            if len(frames)>1:
                # Edit the two display-referred images in a single colour space.
                frame=cv2.addWeighted(frames[0],1.-wt,frames[1],wt,0.)
            pipe.stdin.write(frame.tobytes())
            if i%10==0:print(i,'elapsed',round(time.monotonic()-t0,1),'roller px',q['visible'],'wake',round(q['wake']),flush=True)
    finally:
        pipe.stdin.close()
        rc=pipe.wait()
    assert rc==0 and len(stats)==len(cams)
    save('composite',dict(seconds=time.monotonic()-t0,rows=stats))
    print('complete',N,'frames',len(stats),'projections',flush=True)
if __name__=='__main__':main()
