"""Cuts are half-open frame ranges. Camera parameters are constants, not keyframes."""
from base import *
import numpy as np, camera4
chosen=4
cuts=[0,45,120,180,240,300,360,420,480,540,600]
names=['정후면 접근','정후면 동시 압박','측면 단면과 깊이 잔상','상단 왼쪽 롤러 밀착','척추 양옆 교대 주무름','분할 화면 · 측면 압박과 후면 반응','로우 후사면 하단 압박','정후면 와이드 상하 롤링','근육결 이완과 청백색 빛결','정후면 정리']
rear=((0,10,1289),(90,0,0),875,1470)
poses=[rear,rear,((52,-10,1242),(180,0,0),584,1430),
       ((55,27,1336),(51,19,0),201,490),
       ((0,18,1350),(90,0,0),246,610),
       ((52,23,1338),(180,0,0),328,820),
       ((0,29,1140),(73,-24,0),332,660),
       ((0,0,1341),(90,0,0),1168,1590),
       ((53,33,1337),(68,-10,0),197,555),rear,
       ((0,16,1337),(90,0,0),380,920)]
extra=list(range(300,360))
def shot(i):return int(np.searchsorted(cuts,i,side='right')-1)
def pair(k):return (10,extra[k-N]) if k>=N else (shot(k),k)
def pose(k):return poses[pair(k)[0]]
def camera(k):
    camera4.CAMERAS['back']=pose(k)
    return camera4.camera(200)
def keys(i):return [i,600+i-300] if 300<=i<360 else [i]
def timecode(i):return '00:00:%02d:%02d'%divmod(i,30)
def record():
    rows=[]
    for i in range(N):
        for k in keys(i):
            j,_=pair(k)
            eye,axes,w,d,_=camera(k)
            mv=np.eye(4);mv[:3,:3]=axes;mv[:3,3]=-axes@eye
            f=960*d/w
            rows.append(dict(plate=k,frame=i,view=j,eye=eye.tolist(),axes=axes.tolist(),
              matrix=mv.tolist(),intrinsics=[[f,0,479.5],[0,f,269.5],[0,0,1]],
              fov=np.degrees(2*np.arctan(w/(2*d)))))
    reports=[]
    for j in range(len(poses)):
        subset=[p for p in rows if p['view']==j]
        delta={name:float(np.max(np.abs(np.diff([p[name] for p in subset],axis=0)))) for name in ['matrix','intrinsics','fov']}
        assert not any(delta.values())
        reports.append(dict(view=j,frames=len(subset),pose=poses[j],max_delta=delta))
    save('camera',dict(summary=reports,rows=rows))
    lines=['인체 인서트 4차  /  30fps  /  960×540  /  20초  /  무음',
           'SMPTE 30 NDF  ·  IN 포함, OUT 제외  ·  모든 카메라 고정  ·  하드컷',
           '번호   IN             OUT            구간(프레임)   길이     내용']
    for j,(a,b) in enumerate(zip(cuts,cuts[1:])):
        lines.append(f'{j+1:02}     {timecode(a)}    {timecode(b)}    {a:03}–{b-1:03}         {(b-a)/30:.1f}초    {names[j]}')
    (OUT/'relax_v4_cuts.txt').write_text('\n'.join(lines)+'\n')
    print('locked matrices and projection',len(rows),len(reports))
SAMPLES=[0,41,68,121,139,180,198,231,256,285,321,621,380,451,484,511,575]
if __name__=='__main__':record()
def groups(shot):
    if shot in (2,3,5,8):return ['arm1','wheel2','wheel3']
    return ['arm0','arm1','wheel0','wheel1','wheel2','wheel3']
