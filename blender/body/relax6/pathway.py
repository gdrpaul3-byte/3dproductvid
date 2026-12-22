"""Rigid rockers fitted independently to the sampled back, with pressure in millimetres."""
from base import *
import numpy as np, math, cv2
import trajectory4 as tr,rig4 as rig
from tissue4 import Setup as Contact,taper
from surface import field,at,draw
from atlas import MUSCLE
from score import *
tr.CACHE=WORK
cv2.setNumThreads(2)
original_angles=tr.angles
def arm_angles(i):
    result=[]
    for side in range(2):
        tr.widths=lambda _:width(i,side)
        result.append(original_angles(i)[side])
    return result
from functools import lru_cache
tr.angles=lru_cache(None)(arm_angles)
def transform(row,i,spin):
    m,c=tr.transforms(row[:3],i,spin)
    b=tr.rx(-row[3])@tr.angles(i)[1]
    org=tr.p0[1]
    t=np.array([org[0],row[4],row[2]])-b@org
    m['arm1']=(b,t)
    for k in (2,3):
        c[k]=b@tr.c0[k]+t
        rot=b@tr.rx(spin[k])
        m['wheel'+str(k)]=(rot,c[k]-rot@tr.c0[k])
    return m,c
def solve(i,pts,skin):
    z=height(i)
    goals=indent(i)+settle(i)
    row=[0.,0.,z,0.,0.]
    for side,b in enumerate(tr.angles(i)):
        angle=20.
        for rep in range(6):
            a=tr.rx(-angle)@b
            dep=[]
            for k in (side*2,side*2+1):
                p=pts[k]@a.T+[tr.p0[side,0],0,z]
                dep.append((at(skin,p)-p[:,1]).max()-goals[k])
            angle+=(dep[0]-dep[1])/3.15
        row[3*side:3*side+2]=angle,np.mean(dep)
    return row
def prepare():
    mesh=tr.readmesh()
    skin=np.load(BODY/'cache/depth.npz')['skin']
    pts=[mesh['wheel'+str(k)]['v'][::17].astype(float)-tr.p0[k//2] for k in range(4)]
    fit=np.array([solve(i,pts,skin) for i in range(N)])
    # Preserve the pressure schedule. Smooth only submillimetre sampling noise.
    fit[:,[0,1,3,4]]=cv2.GaussianBlur(fit[:,[0,1,3,4]],(1,5),0,sigmaY=.52)
    prev=None
    out=[]
    spin=np.zeros(4)
    for i,p in enumerate(fit):
        m,c=transform(p,i,spin)
        if prev is not None:
            for k in range(4):
                a='arm'+str(k//2)
                n=np.array([0.,-1.,0.])
                t=np.cross(m[a][0][:,0],n)
                slip=c[k]-prev[k]+(m[a][0]@old[a][0].T@n-n)*radii[k]
                spin[k]-=math.degrees(slip@t/(radii[k]*(t@t)))
        prev,old=c,m
        out.append([*p,*spin])
    np.save(WORK/'motion.npy',np.array(out))
    rows=[]
    for M,c,_,_ in trajectory(None,None):
        transforms={}
        for g,(r,t) in M.items():
            mat=np.eye(4);mat[:3,:3]=r;mat[:3,3]=.001*t;transforms[g]=mat.tolist()
        rows.append(dict(centres=c.tolist(),transforms=transforms))
    (WORK/'m4_rig.json').write_text(json.dumps(rows))
    print('pitch',fit[:,[0,3]].min(),fit[:,[0,3]].max(),'spin',np.ptp(np.array(out)[:,5:],axis=0))
    print('z range',np.ptp(np.array([r['centres'] for r in rows])[:,:,2],axis=0))
def trajectory(mesh,maps):
    return [(*transform(p[:5],i,p[5:]),p[:5],p[5:]) for i,p in enumerate(np.load(WORK/'motion.npy'))]
rig.trajectory=trajectory
if __name__=='__main__' and 'motion' in sys.argv:prepare()
def ripple(X,Z,i,c):
    mask=np.zeros_like(X)
    for k,ctr in enumerate(c):
        dist,weight=wave(i,k)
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

        sag=settle(i)
        X,Z=self.X,self.Z
        powers=power(i)
        side=i in range(105,165) or i in range(309,369)
        # The deep rolling shot is the only shot with a larger crown load.
        deep=np.clip((series(i)-12.0)/10.75,0.,1.)
        free=(.09 if side else .24)*ripple(X,Z,i,c)
        ridges=np.zeros_like(free)
        patches=[]
        for k,g in enumerate(tr.paths[5:]):
            px,_,pz=c[k]
            w=powers[k]
            dx=X-px;dz=Z-pz
            rad=np.hypot(dx,dz)
            rim=(1.30 if 165<=i<225 else 1.40)*radii[k]
            # Keep the crest narrow. The sides of the lip displace farther
            # where a direct longitudinal cross-section encounters it.
            span=4.62+2.2*deep[k]
            crest=np.exp(-((rad-rim)/span)**2)*(.64+.36*np.exp(-(dx/23)**2))
            if side:
                # Use a single long, rounded saddle between crowns. Replace
                # the two inward ring crests where they cross the central band.
                inside=(1. if k%2 else -1.)*dz
                crest=np.exp(-((rad-rim)/8.6)**2)*(.48+.52*np.exp(-(dx/15)**2))
                crest*=1.-taper(16,36,inside)*taper(37,16,abs(dx))
            ridges=np.maximum(ridges,w*(1.+.795*deep[k])*crest)
            if w and not side:
                free+=w*.77*np.sin(math.tau*6.25*i/30.-.072*rad+2*np.arctan2(dz,dx))*taper(19,25,rad)*taper(48,30,rad)
            x,z=np.rint([px,pz]).astype(int)-[48,60]
            x=max(-115,min(67,x))
            l,t=(x+160)*4,(z-750)*4
            patch=np.s_[t:t+480,l:l+384]
            front=frontfield(self.v[g],self.mesh[g]['f'],x,z)
            arm=frontfield(self.v['arm'+str(k//2)],self.mesh['arm'+str(k//2)]['f'],x,z)
            # Dilate the narrow arm edge by 2 mm so a vertex lattice cannot
            # bridge the cut between the axle and the contact surface.
            arm=cv2.erode(arm,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(17,17)))
            # Broaden steep sidewalls conservatively so no triangle can bridge
            # the very narrow lip of a heavily loaded tyre.
            if deep[k]>0:
                envelope=cv2.erode(front,cv2.getStructuringElement(cv2.MORPH_ELLIPSE,(11,9)))
                front=np.where(front<450.,front-np.maximum(0.,front-envelope)*taper(0.,.5,deep[k]),envelope+max(0.,(1.-deep[k])*1.85))
            need=self.maps['skin'][patch]-sag-np.minimum(front-.40,arm-1.36)
            patches.append((patch,need))
        for k in (0,2):
            midx,_,midz=(c[k]+c[k+1])*.5
            w=.5*(powers[k]+powers[k+1])
            middle=.88*w*np.exp(-((X-midx)/16)**2-((Z-midz)/17.)**2)
            if side:
                middle=.95*w*np.exp(-((X-midx)/17.5)**2-((Z-midz)/40.)**2)
            ridges=np.maximum(ridges,middle)
        for k in (0,1):
            dz=Z-(c[k,2]+c[k+2,2])*.5
            w=np.where(X>0,powers[k+2],powers[k])
            ridges=np.maximum(ridges,.92*w*np.exp(-((abs(X)-14)/12)**2-(dz/22)**2))
        free*=self.support
        ridges*=self.support
        self.delta[self.rect]=cv2.resize(-free,(921,1401),interpolation=cv2.INTER_CUBIC)
        for patch,need in patches:
            v=self.delta[patch]
            dep=np.maximum(0,need-v)
            soft=cv2.GaussianBlur(dep,(73,73),11.,borderType=cv2.BORDER_CONSTANT)
            v+=np.maximum(soft,dep)+np.maximum(0.,.83-np.abs(soft-dep))**2/3.32*np.minimum(1,2*soft)
        a=self.delta[self.rect]
        weights=cv2.resize(ridges,(921,1401),interpolation=cv2.INTER_CUBIC)
        if 309<=i<369:
            # The long loaded descent is slightly shallower than the side hit.
            # Redistribute the lip toward its apex *before* both diffusion steps,
            # retaining a broad continuous saddle and the 4 mm exterior return.
            weights=np.maximum(0.,weights)
            weights*=1.17*np.minimum(1.,weights/.91)**.34
        # Contact constraints are one-sided. Volume correction only uses free space.
        for patch,need in patches:
            t,l=patch[0].start-1300,patch[1].start-180
            weights[t:t+480,l:l+384]*=taper(1.,7.+6.*max(deep),self.delta[patch]-need)
        a0=float(a.sum())
        weight=float(weights.sum())
        gain=np.clip(a0/max(1.,weight),5.24,5.47)
        a-=gain*weights
        if max(powers)>.06:
            # Redistribute any residual on the shoulders of the ridge, leaving the apex intact.
            edge=np.maximum(0.,weights*(1.-weights/(.0001+float(weights.max()))))
            a-=edge*np.clip(float(a.sum()/max(1.,float(edge.sum()))),-5.20,4.5)
        if side or 369<=i<465 or max(deep)>0:
            # Heat flow on the 0.25 mm rest grid (discrete Laplacian).
            # Project each iterate against the moving unilateral obstacle.
            sigma=9. if side else (5. if max(deep)>0 else 6.)
            for n in range(2):
                a[:]=cv2.GaussianBlur(a,(0,0),sigma)
                for patch,need in patches:
                    v=self.delta[patch]
                    v+=np.maximum(need-v,0.)+np.maximum(.48-np.abs(v-need),0.)**2/1.92
            if max(powers)>.06:
                soft=cv2.GaussianBlur(weights,(0,0),9.)
                for patch,need in patches:
                    t,l=patch[0].start-1300,patch[1].start-180
                    soft[t:t+480,l:l+384]*=taper(1.,8.,self.delta[patch]-need)
                a-=soft*np.clip(float(a.sum()/max(1.,float(soft.sum()))),-2.8,1.5)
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
        powers=power(i)
        skin_lip=0.
        for e,(ix,pos,fall,x,z) in self.motion.items():
            if not len(ix):continue
            q=self.parts[e]
            mm=at(self.delta,pos).astype('f')*fall
            if e!='FJ2810':
                x0=pos[:,0];ax=abs(x0)
                top=pos[:,2]>.5*(c[0,2]+c[1,2])
                idx=np.where(x0>0,2,0)+np.where(top,0,1)
                w=powers[idx]
                dz=pos[:,2]-c[idx,2]
                # Inner erector ribbon x=12..32mm. Keep its outer edge, expand medially.
                expand=.23 if q['kind']=='erector' else .16
                band=np.clip(32-ax,0,20)*taper(0,12,ax)
                dx=-np.sign(x0)*w*expand*band*np.exp(-(dz/36.)**2)
                q['v'][ix,0]=x0+dx
                fold=max(fold,float(np.max(abs(dx))))
                muscle=max(muscle,float(mm.max()))
                bulge=max(bulge,float(-mm.min()))
            else:skin=float(mm.max());skin_lip=float(-mm.min())
            q['v'][ix,1]=pos[:,1]-sag-mm
            q['d'][ix]=mm
            if check:
                if e in self.previous:step=max(step,float(np.max(abs(self.previous[e]-mm))))
                self.previous[e]=mm
        r=dict(frame=i,centres=c.tolist(),z=p[2],pitch=p[0],spin=spin.tolist(),pressure=load(i),loads=powers.tolist(),pitch_l=p[3],lip=skin_lip,
               skin=skin,muscle=muscle,rise=bulge,fold=fold,step=step,settle=sag,vin=vin,vout=vout,gain=gain)
        if check:r.update(self.certify(i))
        return r
def crowns(S,i):
    """Local depression below the displaced torso, per actual roller, in mm."""
    skin=S.parts['FJ2810']
    ix,pos,*_=S.motion['FJ2810']
    points=pos[:,(0,2)]
    local=pos[:,1]-skin['v'][ix,1]-settle(i)
    out=[]
    for k,(x,y,z) in enumerate(S.seq[i][1]):
        radius=(31.,31.79)[k%2]
        near=(abs(points[:,0]-x)<51)&(abs(points[:,1]-z)<51)
        dist=np.hypot(points[near,0]-x,points[near,1]-z)
        delta=local[near]
        depth=max(0.,float(delta[dist<radius].max()))
        rim=(dist>radius*1.23)&(dist<radius*1.55)
        out.append(dict(dent_mm=depth,pct_radius=100*depth/radius,
                        lip_mm=max(0.,float(-delta[rim].min()))))
    return out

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
        r['crowns']=crowns(s,i)
        rows.append(r)
        if i%15==0 or len(ids)<20 or r['intersections']:
            print(i,'press/rise/fold',*[round(r[k],2) for k in ['skin','muscle','lip','fold','gain']],'gaps',np.round(gap,2),r['intersections'],flush=True)
    if len(ids)==N:save('checks',rows)
    assert all(not r['intersections'] for r in rows)
    assert len({r['bone_sha256'] for r in rows})==1
    assert np.ptp([r['z'] for r in rows])<=41.25
    return rows
if __name__=='__main__' and 'check' in sys.argv:
    scan([int(i) for i in sys.argv[2:]] or range(N))
