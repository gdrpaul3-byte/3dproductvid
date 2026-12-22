"""A and D dolly on straight tracks. B and C rotate about one fixed aim point."""
from base import *
import math,numpy as np
import camera4
chosen=3
# 9 frames centred at the two reframings. The last edit is a 1:1 pose match.
shots=[(0,94),(86,214),(206,299),(300,359)]
extra=[(0,i) for i in range(90,95)]+[(1,i) for i in range(86,90)]+[(1,i) for i in range(210,215)]+[(2,i) for i in range(206,210)]
def shot(i):return int(i>=90)+int(i>=210)+int(i>=300)
def key(j,i):return i if j==shot(i) else N+extra.index((j,i))
def pair(k):return (shot(k),k) if k<N else extra[k-N]
def pose(k):
    j,i=pair(k)
    start,end=shots[j]
    u=(i-start)/(end-start)
    t=u*u*(3.-2.*u)
    def mix(a,b):return a+t*(b-a)
    if j==0:
        target=(mix(-19.85,0),mix(-19.4,34),mix(1366.56,1343))
        angles=(68,11,12)
        dist=mix(1050,405)
        width=1.04*dist
    elif j==1:
        target=(0,42,1334)
        angles=(mix(64,45),36,17)
        dist=462
        width=245
    elif j==2:
        target=(0,24,1345)
        angles=(mix(127,109),14,-9)
        dist=444
        width=444
    else:
        target=(mix(0,14),mix(24,-12),mix(1345,1360))
        angles=(109,14,-9)
        dist=mix(444,1120)
        width=dist
    return target,angles,width,dist
def camera(k):
    camera4.CAMERAS['back']=pose(k)
    return camera4.camera(200)
def verify():
    rows=[]
    byshot=[]
    for j,(a,b) in enumerate(shots):
        values=[]
        for i in range(a,b+1):
            k=key(j,i)
            target,angles,width,dist=pose(k)
            yaw,pitch,roll=angles
            fov=np.degrees(2*np.arctan(.5*width/dist))
            eye,R,_,_,_=camera(k)
            values.append([yaw,pitch,roll,fov,dist,*target])
            rows.append(dict(frame=i,plate=k,shot=j,target=target,angles=angles,dist=dist,width=width,
                             fov=fov,eye=eye.tolist(),axes=R.tolist()))
        result={}
        for name,v in zip(['yaw','pitch','roll','fov','dist','x','y','z'],np.array(values).T):
            dv=np.diff(v)
            signs=np.sign(dv[np.abs(dv)>1e-8])
            rev=int(np.sum(signs[1:]!=signs[:-1]))
            assert not rev
            result[name]=dict(start=v[0],end=v[-1],reversals=rev,max_step=float(abs(dv).max()))
        assert np.ptp(np.array(values)[:,0])<=25
        byshot.append(result)
    assert pose(299)==pose(300)
    assert sorted(d['plate'] for d in rows)==list(range(N+len(extra)))
    save('camera',dict(summary=byshot,rows=rows))
    print('all camera paths monotone, matched f299/300',len(rows))
if __name__=='__main__':verify()
SAMPLES=[0,52,89,94,122,152,186,209,213,244,280,299,324,339,359]
