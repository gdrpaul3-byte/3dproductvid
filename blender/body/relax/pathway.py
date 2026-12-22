"""Two long contact strokes on a single downhill run. Coordinates are atlas mm."""
from base import *
import numpy as np
import cv2, math
import trajectory4 as tr
import motion4 as mot
import tissue4 as tissue
tr.CACHE=mot.CACHE=tissue.CACHE=WORK
tr.z0=1224
cv2.setNumThreads(2)
def ease(u):
    u=min(1.,max(0.,u))
    return u*u*u*(10.+u*(-15.+6*u))
def fall(i):
    # Advance throughout the middle. Long ease on and off into the dissolve handles.
    t=max(0.,min(1.,(i-11)/186.))
    return t-math.sin(math.tau*t)/math.tau*.55
def gate(i,start,crest,end):
    # Cosine lobes have soft curvature through maximum pressure
    return tr.smooth((i-start)/(crest-start))-tr.smooth((i-crest)/(end-crest))
def compression(i):
    return .65+6.55*gate(i,15,53,103)+6.86*gate(i,103,142,192)
def spacing(i):
    top=gate(i,16,59,105)+gate(i,105,147,193)
    bottom=gate(i,14,49,99)+gate(i,99,138,190)
    return np.array([117.5-20*top,104.5-17.5*bottom])
def height(i):
    return tr.z0+tr.travel*(1-fall(i))
tr.widths=spacing
tr.press=mot.envelope=compression
tr.height=height
mot.shots=tissue.shots=((0,103),(103,N))
class Setup(tissue.Setup):
    def __init__(self):
        super().__init__(use_corrections=False)
        self.seq=self.seq[:N]
def assess():
    s=Setup()
    rows=[]
    for i in range(N):
        v=s.pose(i,True)
        if i%20==0 or v['intersections']:print(i,'peak skin/muscle',round(v['skin'],2),round(v['muscle'],2),v['intersections'],flush=True)
        rows.append(v)
    save('checks',rows)
    assert len(set(v['bone_sha256'] for v in rows))==1
    assert all(not v['intersections'] for v in rows)
    assert np.all(np.diff([v['z'] for v in rows])<=0) and np.ptp([v['z'] for v in rows])<=41.25001
    print('max displacement/frame',max(v['step'] for v in rows))
if __name__=='__main__':
    if 'motion' in sys.argv:mot.prepare()
    if 'check' in sys.argv:assess()
