"""Cuts are half-open frame ranges. Camera parameters are constants, not keyframes."""
from base import *
import numpy as np, camera4
from score import cuts
chosen=6
names=['접근과 첫 접촉','후측면 두 번 누르기','측면 밀착과 복원','왼쪽 상단 롤러 압박','좌·우·좌 교대 주무름','선압박 후 하강 · 측면과 후면','로우 후사면 하단 연속 압박','후측면 상하 순차 롤링','오른쪽 근육결의 이완']
rear=((0,10,1289),(90,0,0),875,1470)
poses=[rear,((0,11,1260),(105,2,0),657,1390),
       ((52,18,1248),(180,0,0),533,1620),
       ((55,27,1336),(51,19,0),201,490),
       ((0,18,1350),(90,0,0),251,610),
       ((52,20,1340),(180,0,0),293,970),
       ((-10,28,1157),(73,-24,0),252,660),
       ((0,10,1251),(65,0,0),601,1590),
       ((-48,28,1337),(128,-9,0),209,600),
       ((1,22,1337),(96,0,0),400,920)]
extra=list(range(cuts[5],cuts[6]))
def shot(i):return int(np.searchsorted(cuts,i,side='right')-1)
def pair(k):return (9,extra[k-N]) if k>=N else (shot(k),k)
def pose(k):return poses[pair(k)[0]]
def camera(k):
    camera4.CAMERAS['back']=pose(k)
    return camera4.camera(200)
def keys(i):return [i,600+i-cuts[5]] if cuts[5]<=i<cuts[6] else [i]
def timecode(i):return '00:00:%02d:%02d'%divmod(i,30)
def record():
    rows=[]
    for i in range(N):
        for k in keys(i):
            j,_=pair(k)
            eye,axes,w,d,_=camera(k)
            mv=np.eye(4);mv[:3,:3]=axes;mv[:3,3]=-axes@eye
            f=W*d/w
            rows.append(dict(plate=k,frame=i,view=j,eye=eye.tolist(),axes=axes.tolist(),
              matrix=mv.tolist(),intrinsics=[[f,0,CX],[0,f,CY],[0,0,1]],
              fov=np.degrees(2*np.arctan(w/(2*d)))))
    reports=[]
    for j in range(len(poses)):
        subset=[p for p in rows if p['view']==j]
        delta={name:float(np.max(np.abs(np.diff([p[name] for p in subset],axis=0)))) for name in ['matrix','intrinsics','fov']}
        assert not any(delta.values())
        reports.append(dict(view=j,frames=len(subset),pose=poses[j],max_delta=delta))
    save('camera',dict(summary=reports,rows=rows))
    original=ref('camera')['rows']
    assert len(original)==len(rows)
    for r,b in zip(rows,original):
        assert all(r[key]==b[key] for key in ('eye','axes','matrix','frame','view','plate','fov'))
        assert np.array_equal(r['intrinsics'],np.array([[2,0,.5],[0,2,.5],[0,0,1]])@b['intrinsics'])
    tc=(OUT/'relax_v6_cuts.txt').read_text().splitlines()[3:]
    assert len(tc)==9
    for ln,a,b in zip(tc,cuts,cuts[1:]):
        assert ln.split()[1:3]==[timecode(a),timecode(b)]
    print('identical shots and projection',len(rows),len(reports))
STILLS=[14,51,128,187,265,333,394,490,553]
SAMPLES=[k for i in [0,*STILLS,327,352,439,495,599] for k in keys(i)]
if __name__=='__main__':record()
def groups(shot):
    if shot==8:return ['arm0','wheel0','wheel1']
    if shot in (2,3,5):return ['arm1','wheel2','wheel3']
    return ['arm0','arm1','wheel0','wheel1','wheel2','wheel3']
