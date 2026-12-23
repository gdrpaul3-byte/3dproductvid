"""Analytic shot in metres. n is continuous 0-based film time in frames."""
import numpy as np, math, json
from pathlib import Path
from math import radians, degrees,sin,cos,atan,atan2
F=38.; FP=F*1920/36
A=np.array([-2.69,.25,.825])
# Centre-of-unit ray azimuth, elevation, distance, x & y in the image, focus offset.
# Cubic B-spline, repeated control values at the ends give zero first & second derivatives.
knots=[7,14,18,33,48,60,75,85,95,107,121,132]
controls=[
[96,21,6.95,1245,569,.0],
[82,20,6.10,1247,540,0],
[46,16,4.66,1132,477,0],
[17,10,3.83,1005,459,0],
[5,7,3.71,946,486,0],
[-2,7.7,3.73,841,486,0],
[-8,10,4.09,658,508,.12],
[-10,14,5.4,542,563,.37],
[-8,15,8.13,507,620,.96],
[-4.5,13,12.48,526,712,1.46]]
def spline(n):
    ts=np.array([knots[0]]*3+knots+[knots[-1]]*3)
    cs=np.array([controls[0]]*2+controls+[controls[-1]]*2,float)
    assert len(ts)==len(cs)+4,(len(ts),len(cs))
    cs[:,2]=np.log(cs[:,2])
    s=min(knots[-1]-1.e-9,max(knots[0],n))
    k=np.searchsorted(ts,s,side='right')-1
    a=cs[k-3:k+1].copy()
    for l in range(1,4):
        for i in range(3,l-1,-1):
            j=k+i-3
            u=(s-ts[j])/(ts[j+4-l]-ts[j])
            a[i]=a[i-1]*(1-u)+a[i]*u
    a[-1,2]=math.exp(a[-1,2])
    return a[-1]
def pose(n):
    deg,el,d,x,y,off=spline(n)
    az,tilt=radians(deg),radians(el)
    c=A-d*np.array([sin(az)*cos(tilt),cos(az)*cos(tilt),-sin(tilt)])
    # Invert the image coordinates exactly with a horizon-locked camera.
    dx,dy=(x-960)/FP,(540-y)/FP
    z=d/math.sqrt(1+dx*dx+dy*dy)
    pitch=math.asin((c[2]-A[2])/z/math.sqrt(1+dy*dy))+atan(dy)
    yaw=az-atan2(dx,cos(pitch)+dy*sin(pitch))
    right=np.array([cos(yaw),-sin(yaw),0.])
    up=np.array([sin(yaw)*sin(pitch),cos(yaw)*sin(pitch),cos(pitch)])
    front=np.cross(up,right)
    focus=z+off
    return c,c+front*focus,np.stack((right,up,front)),focus
def project(n,p):
    c,target,r,focus=pose(n)
    q=(np.asarray(p)-c)@r.T
    return q[...,:2]/np.maximum(.1,q[...,2:3])*[FP,-FP]+[960,540]
def hull(a,b,steps=2):
    return np.stack(np.meshgrid(*(np.linspace(i,j,steps) for i,j in zip(a,b))),-1).reshape(-1,3)
def unit(v):
    a=.235
    return np.array(v)@[[cos(a),sin(a),0],[-sin(a),cos(a),0],[0,0,1]]+A
landmarks={
 'case':unit(hull([-.995,-.395,-.56],[.995,.368,.58],4)),
 'fan':unit(hull([-.85,-.315,-.46],[.06,-.302,.46])),
 'coil':unit(hull([-.89,-.02,-.351],[1.01,.047,.43],4)),
 'intake':unit(hull([-.87,.36,-.296],[.04,.39,.36])),
 'sleeve':hull([-1.72,.47,.28],[-.33,.705,.70],6),
 'floor':hull([-.17,.645,.306],[4.03,3.79,.38],9),
 'house':np.r_[hull([-.8,-.16,.05],[4.98,.01,3.29],6),[[2.07,-.45,4.68]]],
}
def status():
    n=np.arange(144)
    table=np.stack([pose(i)[0] for i in n])
    for k,v in landmarks.items():
        p=np.stack([project(i,v) for i in n])
        vis=((p[:,:,0]>=0)&(p[:,:,0]<1920)&(p[:,:,1]>0)&(p[:,:,1]<1080))
        vel=np.linalg.norm(np.diff(p,axis=0),axis=2)*(vis[1:]&vis[:-1])
        print(k,'vmax',round(vel.max(),2),np.argmax(np.max(vel,axis=1))+2,'tracking',round(vel[90:115].max(),2))
    print('f / pos / unit / coil / sleeve-x / max velocity of case,coil,sleeve,floor')
    for i in sorted(set([0,7,29,53,72,91,106,120,139]+list(range(11,133,5)))):
        p=project(i,landmarks['case']);c=project(i,landmarks['coil']);s=project(i,landmarks['sleeve'])
        def bb(p):return list(map(int,np.r_[p.min(0),p.max(0)]))
        def speed(k):
            a,b=[project(j,landmarks[k]) for j in (i,i+1)]
            return int(np.max(np.linalg.norm(a-b,axis=1)*((a[:,0]>0)&(a[:,0]<1920)&(a[:,1]>0)&(a[:,1]<1080))))
        print(i+1,np.round(table[i],2),bb(p),bb(c),bb(s),[speed(k) for k in ('case','coil','sleeve','floor')])
if __name__=='__main__':status()
