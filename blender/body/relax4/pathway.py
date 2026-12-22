"""600 poses. Parallel kinematic branches, signed skin envelope and layer shear in atlas mm."""
from base import *
import numpy as np, math, cv2
import trajectory4 as tr,rig4 as rig
from tissue4 import Setup as Contact,taper
from surface import field,at,draw
from atlas import MUSCLE
tr.CACHE=WORK
cv2.setNumThreads(2)
def ease(i,a,b):return tr.smooth((i-a)/(b-a))
# (start, attack, plateau, return, strength, active sides)
beats=[(49,16,12,28,.91,'LR'),(122,14,12,28,1.,'LR'),
       (180,15,11,27,1.,'LR'),(238,14,11,27,1.,'L'),(268,14,11,27,1.,'R'),
       (301,16,11,29,1.,'LR'),(361,13,13,28,1.02,'LR'),(419,14,10,25,.88,'L'),
       (426,15,11,26,.93,'R'),(467,14,12,30,1.,'LR')]
def amount(i,side):
    return max([0.]+[power*(ease(i,a,a+b)-ease(i,a+b+c,a+b+c+d)) for a,b,c,d,power,s in beats if side in s])
def load(i):return [amount(i,s) for s in 'LR']
def settle(i):
    l,r=load(i)
    return 3.55*(.8*max(l,r)+.1*(l+r))
def approach(i):
    return 21.*(1.-ease(i,1,45))+.22*ease(i,514,540)
def indent(i):
    return np.array(load(i))*9.65+.63-approach(i)
def width(i):
    a,b=load(i)
    grip=.56*(a+b)*.5+.44*max(a,b)
    return np.array([121.-27*grip+14*(1.-ease(i,1,45)),108.-18*grip+10*(1.-ease(i,1,45))])
def height(i):
    keys=[(0,41.25),(45,37),(119,20),(179,5),(239,39),(299,41.25),(359,0),
          (419,9),(447,41.25),(479,0),(521,23),(539,24),(599,28.5)]
    for (a,x),(b,y) in zip(keys,keys[1:]):
        if i<=b:return 1224.+x+(y-x)*ease(i,a,b)
tr.widths=width
tr.height=height
tr.press=lambda i:0.
def transform(row,i,spin):
    # Left on screen is +X in the rear camera. Keep the rocker and both axles rigid together.
    m,c=tr.transforms(row[:3],i,spin)
    off=np.array([0.,row[3],0.])
    for g in ('arm1','wheel2','wheel3'):
        r,t=m[g];m[g]=(r,t+off)
    c[2:]+=off
    return m,c
def prepare():
    mesh=tr.readmesh()
    skin=np.load(BODY/'cache/depth.npz')['skin']
    pts=tr.samples(mesh)
    fit=np.array([tr.solve(i,pts,skin) for i in range(N)])
    fit[:,:2]=cv2.GaussianBlur(fit[:,:2].copy(),(1,9),0,sigmaY=1.4)
    prev=None
    out=[]
    spin=np.zeros(4)
    for i,p in enumerate(fit):
        m,c=tr.transforms(p,i,spin)
        if prev is not None:
            for k in range(4):
                a='arm'+str(k//2)
                n=np.array([0.,-1.,0.])
                t=np.cross(m[a][0][:,0],n)
                radius=(31.,31.79)[k%2]
                slip=c[k]-prev[k]+(m[a][0]@old[a][0].T@n-n)*radius
                spin[k]-=math.degrees(slip@t/(radius*(t@t)))
        prev,old=c,m
        # Fit the normal displacement of each rocker to its own pressure pulse.
        d=indent(i)+settle(i)
        p[1]-=d[1]
        out.append([*p,d[1]-d[0],*spin])
    np.save(WORK/'motion.npy',np.array(out))
    rows=[]
    for M,c,_,_ in trajectory(None,None):
        transforms={}
        for g,(r,t) in M.items():
            mat=np.eye(4);mat[:3,:3]=r;mat[:3,3]=.001*t;transforms[g]=mat.tolist()
        rows.append(dict(centres=c.tolist(),transforms=transforms))
    (WORK/'m4_rig.json').write_text(json.dumps(rows))
    print('inclination',fit[:,0].min(),fit[:,0].max(),'spin range',np.ptp(np.array(out)[:,4:],axis=0))
def trajectory(mesh,maps):
    return [(*transform(p[:4],i,p[4:]),p[:4],p[4:]) for i,p in enumerate(np.load(WORK/'motion.npy'))]
rig.trajectory=trajectory
if __name__=='__main__' and 'motion' in sys.argv:prepare()

def wave(i,side):
    for a,b,_,_,_,s in beats:
        f=i-a-b+5
        if side in s and 0<=f<=16:
            return 19.+9.5*f,math.exp(-.086*f)*ease(f,-1,2)*(1.-ease(f,12,16))
    return 0.,0.
def radius(d,rad=31.):
    return np.sqrt(np.maximum(0.,d*(2*rad-d)))
def ripple(X,Z,i,c):
    mask=np.zeros_like(X)
    for k,ctr in enumerate(c):
        dist,weight=wave(i,'R' if k<2 else 'L')
        if weight:
            r=np.hypot(X-ctr[0],Z-ctr[2])
            mask+=weight*np.exp(-((r-dist)/3.15)**2)
    return mask
def frontfield(v,f,x,z):
    buf=np.full((480,384,1),-500,'f')
    draw(buf,np.column_stack(((v[:,0]-x)*4,(v[:,2]-z)*4,-v[:,1],np.ones(len(v),'f'))),f)
    return -buf[:,:,0]

class Setup(rig.Setup):
    certify=Contact.certify
    def __init__(self):
        super().__init__()
        self.torso={}
        for e,q in self.parts.items():
            if q['kind'] not in ('skin',)+MUSCLE:continue
            v=q['v']
            q['rest4']=v.copy()
            q.setdefault('d',np.zeros(len(v),'f'))
            x,y,h=v.T
            ids=np.flatnonzero((h>810)&(h<1500)&(np.abs(x)<270))
            w=taper(810,1070,h[ids])*taper(1500,1410,h[ids])*taper(270,196,abs(x[ids]))
            self.torso[e]=(ids,w.astype('f'),y[ids].copy())
            if e not in self.motion:continue
            ix,pos,fall,xx,zz=self.motion[e]
            ok=(fall>0)&(pos[:,2]>1080)&(pos[:,2]<1420)
            self.motion[e]=tuple(a[ok] for a in (ix,pos,fall,xx,zz))
        self.Z,self.X=np.mgrid[1075:1426,-115:116].astype('f')
        self.support=taper(114,98,abs(self.X))*taper(1420,1395,self.Z)*taper(1080,1106,self.Z)
        self.rect=np.s_[1300:2701,180:1101]
    def solve(self,i,c):
        # The carrier advances independently of a common 3.55mm compliant torso response.
        sag=settle(i)
        X,Z=self.X,self.Z
        upper=indent(i)
        L,R=load(i)
        free=.46*ripple(X,Z,i,c)
        ridges=np.zeros_like(free)
        squeeze=.52*(L+R)+.48*max(L,R)
        patches=[]
        for k,g in enumerate(tr.paths[5:]):
            px,_,pz=c[k]
            right=k<2
            w=R if right else L
            d=upper[int(right)]
            dx=X-px;dz=Z-pz
            rad=np.hypot(dx,dz)
            # One damped wave front per stroke. The faster local motion is confined
            # to a 60mm patch and affects geometry, never the lamp intensity.
            r=radius(max(.25,d),31. if k%2==0 else 31.79)
            rim=1.44*r
            flank=1.-.55*taper(7,18,dx*np.sign(px))*taper(3,-19,dz) if k%2==0 else 1.
            ridges+=w*flank*np.exp(-((rad-rim)/(4+r*.16))**2)
            if w:
                free+=w*1.25*np.sin(math.tau*6.25*i/30.-.072*rad+2*np.arctan2(dz,dx))*taper(22,29,rad)*taper(60,39,rad)
            x,z=np.rint([px,pz]).astype(int)-[48,60]
            l,t=(x+160)*4,(z-750)*4
            patch=np.s_[t:t+480,l:l+384]
            front=frontfield(self.v[g],self.mesh[g]['f'],x,z)
            guard='arm'+str(k//2)
            arm=frontfield(self.v[guard],self.mesh[guard]['f'],x,z)
            need=self.maps['skin'][patch]-sag-np.minimum(front-.39,arm-.89)
            patches.append((patch,need))
        for k in [0,1]:
            dz=Z-(c[k,2]+c[k+2,2])*.5
            ridges+=squeeze**1.4*np.exp(-((abs(X)-15)/11)**2-(dz/26)**2)*.59
        free*=self.support
        ridges*=self.support
        # Match the displaced volume by integrating the sagittal field.
        # Constrain each layer to the true twin-groove/arm envelope afterwards.
        patchvol=sum(np.maximum(a,0).sum() for _,a in patches)/16.
        gain=np.clip(patchvol/max(1.,float(ridges.sum())),0.,4.3)
        rise=free+ridges*gain
        self.delta[self.rect]=cv2.resize(-rise,(921,1401),interpolation=cv2.INTER_CUBIC)
        for patch,need in patches:
            v=self.delta[patch]
            dep=np.maximum(0,need-v)
            soft=cv2.GaussianBlur(dep,(73,73),11.,borderType=cv2.BORDER_CONSTANT)
            v+=np.maximum(soft,dep)+np.maximum(0.,.83-np.abs(soft-dep))**2/3.32*np.minimum(1,2*soft)
        a=self.delta[self.rect]
        # Project the volume residual onto unconstrained raised areas only.
        # The guard includes the tips of both arms beyond the contact patches.
        if max(L,R)>.06:
            weights=cv2.resize(ridges,(921,1401),interpolation=cv2.INTER_LINEAR)
            for patch,need in patches:
                t,l=patch[0].start-1300,patch[1].start-180
                weights[t:t+480,l:l+384]*=taper(.25,3.4,self.delta[patch]-need)
            correction=np.clip(float(a.sum()/max(1.,float(weights.sum()))),-1.65,1.65)
            a-=correction*weights
        volin=np.maximum(a,0).sum()/16.
        volout=np.maximum(-a,0).sum()/16.
        return float(volin),float(volout),float(gain)
    def pose(self,i,check=False):
        M,c,p,spin=self.seq[i]
        self.v={g:tr.trans(q['v'],*M[g]) for g,q in self.mesh.items()}
        vin,vout,gain=self.solve(i,c)
        skin=muscle=bulge=fold=step=0.
        sag=settle(i)
        for e,(ids,w,y) in self.torso.items():
            self.parts[e]['v'][ids,1]=y-sag*w
        L,R=load(i)
        for e,(ix,pos,fall,x,z) in self.motion.items():
            if not len(ix):continue
            q=self.parts[e]
            mm=at(self.delta,pos).astype('f')*fall
            if e!='FJ2810':
                x0=pos[:,0];ax=abs(x0)
                w=np.where(x0>0,L,R)
                dz=pos[:,2]-(c[0,2]+c[2,2])*.5
                dx=-np.sign(x0)*w*4.05*np.exp(-((ax-26)/20.)**2-(dz/30.)**2)*taper(0,13,ax)*np.sqrt(fall)
                q['v'][ix,0]=x0+dx
                fold=max(fold,float(np.max(abs(dx))))
                muscle=max(muscle,float(mm.max()))
                bulge=max(bulge,float(-mm.min()))
            else:skin=float(mm.max())
            q['v'][ix,1]=pos[:,1]-sag-mm
            q['d'][ix]=mm
            if check:
                if e in self.previous:step=max(step,float(np.max(abs(self.previous[e]-mm))))
                self.previous[e]=mm
        r=dict(frame=i,centres=c.tolist(),z=p[2],pitch=p[0],spin=spin.tolist(),pressure=[L,R],
               skin=skin,muscle=muscle,rise=bulge,fold=fold,step=step,settle=sag,vin=vin,vout=vout,gain=gain)
        if check:r.update(self.certify(i))
        return r
def scan(ids):
    s=Setup()
    rows=[]
    for i in ids:
        r=s.pose(i,True)
        # Sample the actual post-deformation skin, independently from the BVH test.
        body=s.parts['FJ2810']
        f=field([(body['v'],body['f'])])
        gap=[]
        for k,g in enumerate(tr.paths[5:]):
            x,z=np.rint(np.array(r['centres'][k])[[0,2]]).astype(int)-40
            l,t=(x+160)*4,(z-750)*4
            a=rig.rowfield(s.v[g],s.mesh[g]['f'],x,z)-f[t:t+320,l:l+320]
            gap.append(float(a.min()))
        r['gap']=gap
        rows.append(r)
        if i%15==0 or len(ids)<20 or r['intersections']:
            print(i,'press/rise/fold',*[round(r[k],2) for k in ['skin','muscle','rise','fold']],'gaps',np.round(gap,2),r['intersections'],flush=True)
    if len(ids)==N:save('checks',rows)
    assert all(not r['intersections'] for r in rows)
    assert len({r['bone_sha256'] for r in rows})==1
    assert np.ptp([r['z'] for r in rows])<=41.25
if __name__=='__main__' and 'check' in sys.argv:
    scan([int(i) for i in sys.argv[2:]] or range(N))
