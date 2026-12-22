"""Geometry, signed contact and the compliant tissue response, in BP millimetres."""
from base import *
import numpy as np, math, cv2
import trajectory4 as tr
import rig4 as rig
from tissue4 import Setup as Contact, taper
from surface import at,field
from atlas import MUSCLE
tr.CACHE=WORK
cv2.setNumThreads(2)
def ramp(i,a,b):return tr.smooth((i-a)/(b-a))
def pulse(i,a,b,c):return ramp(i,a,b)-ramp(i,b,c)
def buzz(i):return ramp(i,211,226)-ramp(i,279,298)
def beat(i):return math.tau*5.5*(i-213)/30.
def sink(i):return 14.*ramp(i,301,356)
def press(i):
    return (1.12+4.55*pulse(i,8,54,101)+6.55*pulse(i,97,150,189)
            +2.8*ramp(i,197,222)+buzz(i)*(.82*math.sin(beat(i))+.18*math.sin(2*beat(i)-.6))
            +1.54*pulse(i,275,298,342)-3.08*ramp(i,302,351))
def squeeze(i):
    return pulse(i,100,155,193)
def width(i):
    top=.46*pulse(i,9,57,102)+squeeze(i)+.57*pulse(i,196,287,354)
    bottom=.44*pulse(i,7,48,95)+.88*pulse(i,91,143,185)+.58*pulse(i,187,273,349)
    return np.array([121.-31.0*top,107.-23*bottom])
tr.widths=width
tr.press=press
tr.height=lambda i:1224+41.25*(1-ramp(i,2,353))

def prepare():
    # Pitch fits both rows. Fine approach follows the actual tread triangles at 4 samples/mm.
    mesh=tr.readmesh()
    skin=np.load(BODY/'cache/depth.npz')['skin']
    pts=tr.samples(mesh)
    pars=np.array([tr.solve(i,pts,skin) for i in range(N)])
    pars[:,0]=cv2.GaussianBlur(pars[:,0:1].copy(),(1,13),0,sigmaY=2.2)[:,0]
    spin=np.zeros(4)
    out=[]
    for i,p in enumerate(pars):
        m,c=tr.transforms(p,i,spin)
        if i:
            for k in range(4):
                a='arm'+str(k//2)
                axle=m[a][0][:,0]
                normal=np.array([0.,-1.,0.])
                tangent=np.cross(axle,normal)
                rad=(31.,31.79)[k%2]
                v=c[k]-prev[k]+(m[a][0]@old[a][0].T@normal-normal)*rad
                spin[k]-=math.degrees(v@tangent/(rad*(tangent@tangent)))
            m,c=tr.transforms(p,i,spin)
        prev,old=c,m
        dep=[]
        for k,g in enumerate(tr.paths[5:]):
            x,z=np.rint(c[k,[0,2]]).astype(int)-40
            front=rig.rowfield(tr.trans(mesh[g]['v'],*m[g]),mesh[g]['f'],x,z)
            t,l=(z-750)*4,(x+160)*4
            dep.append(float((skin[t:t+320,l:l+320]-front).max()))
        p[1]+=max(dep)-press(i)
        out.append([*p,*spin])
    # Preserve rapid taps, suppress individual surface triangles switching the contact maximum.
    p=np.array(out)
    signal=np.array([press(i) for i in range(N)])
    p[:,1]=cv2.GaussianBlur((p[:,1:2]+signal[:,None]).copy(),(1,7),0,sigmaY=1.04)[:,0]-signal
    np.save(WORK/'motion.npy',p)
    rows=[]
    for M,c,_,_ in trajectory(None,None):
        transforms={}
        for g,(r,t) in M.items():
            mat=np.eye(4)
            mat[:3,:3]=r
            mat[:3,3]=.001*t
            transforms[g]=mat.tolist()
        rows.append(dict(centres=c.tolist(),transforms=transforms))
    (WORK/'m4_rig.json').write_text(json.dumps(rows))
    print('pitch range',p[:,0].min(),p[:,0].max(),'rotation',p[-1,3:],flush=True)

def trajectory(mesh,maps):
    return [(*tr.transforms(p[:3],i,p[3:]),p[:3],p[3:]) for i,p in enumerate(np.load(WORK/'motion.npy'))]
rig.trajectory=trajectory

if __name__=='__main__' and 'motion' in sys.argv:prepare()

def ring(x,z,c,i):
    if not buzz(i):return np.zeros_like(x)
    r=np.sqrt((np.abs(x)-abs(c[0]))**2+(z-c[2])**2)
    age=i-211-r*.12
    return (taper(0,12,age)*taper(300,281,i-r*.055)*taper(14,32,r)*np.exp(-.011*r)
            *np.sin(beat(i)-.190*r)*taper(143,105,r))
def echo(i):
    # The unloaded rim briefly moves past its rest position, then settles.
    age=max(0,i-181)
    return math.sin(.285*age)*math.exp(-.135*age)*ramp(i,181,185)

class Setup(rig.Setup):
    certify=Contact.certify
    def __init__(self):
        super().__init__()
        self.shoulder={}
        self.bio={}
        for e,q in self.parts.items():
            if q['kind'] not in ('skin',)+MUSCLE:continue
            v=q['v']
            q['rest3']=v.copy()
            q.setdefault('d',np.zeros(len(v),'f'))
            xx,yy,h=v.T
            ix=np.flatnonzero((np.abs(xx)>88)&(h>1025)&(h<1490))
            w=(taper(88,157,abs(xx[ix]))*taper(1025,1290,h[ix])*taper(1490,1412,h[ix])).astype('f')
            self.shoulder[e]=(ix,w,v[ix,2].copy())
            if e not in self.motion:continue
            ix,v,fall,x,z=self.motion[e]
            mask=(fall>.0001)&(v[:,2]>1085)&(v[:,2]<1420)
            ix,v,fall,x,z=[p[mask] for p in (ix,v,fall,x,z)]
            self.motion[e]=ix,v,fall,x,z
            if not len(v):continue
            # Only contract the softer muscle layer laterally. The contact solution
            # remains in the skin's rest coordinates, with free bulge outside its footprint.
        self.Z,self.X=np.mgrid[1080:1421, -115:116].astype('f')
        self.rect=np.s_[1320:2681,180:1101]
        self.support=taper(114,95,np.abs(self.X))*taper(1420,1392,self.Z)*taper(1085,1115,self.Z)
    def solve(self,i,c):
        load=press(i)/7.67
        X,Z=self.X,self.Z
        free=np.zeros_like(X)
        xx=np.abs(X)
        for k in (0,1):
            xx0=(c[k+2,0]-c[k,0])/2
            d=xx-xx0
            dh=Z-c[k,2]
            # Rise of the displaced tissue on the two flanks of each contact.
            rim=np.sqrt((d/26.)**2+(dh/31.)**2)
            ridge=np.exp(-((rim-1.06)/.34)**2)
            side=np.exp(-((abs(d)-26.)/10.)**2-(dh/23.)**2)
            # The rocker sits over the outer, caudal side of each upper crown.
            room=1.-.35*taper(6,19,d)*taper(5,-13,dh) if k==0 else 1.
            free+=(1.8*ridge+1.28*side)*load*room
            if k==0:
                # A pair of rounded folds above the erectors as the crowns converge.
                fold=np.exp(-((dh-2)/30.)**2)
                free+=squeeze(i)*fold*(2.55*np.exp(-((xx-15)/10.)**2)-.55*np.exp(-(xx/6)**2))
                free+=2.3*echo(i)*np.exp(-((d/32.)**2+(dh/35.)**2))
            if buzz(i):
                free+=1.02*ring(X,Z,c[k],i)
        free*=self.support
        # Signed field. Contact drives the surface forward. A smooth maximum
        # enforces the sampled envelope of the true twin grooves at each pose.
        field0=cv2.resize(-free,(921,1361),interpolation=cv2.INTER_CUBIC)
        self.delta[self.rect]=field0
        for k,g in enumerate(tr.paths[5:]):
            x,z=np.rint(c[k,[0,2]]).astype(int)-40
            l,t=(x+160)*4,(z-750)*4
            patch=np.s_[t:t+320,l:l+320]
            v=self.delta[patch]
            front=rig.rowfield(self.v[g],self.mesh[g]['f'],x,z)
            required=self.maps['skin'][patch]-front+.365
            dep=np.maximum(0,required-v)
            roll=cv2.GaussianBlur(dep,(73,73),11.,borderType=cv2.BORDER_CONSTANT)
            # Round the shoulder where the free field meets the constrained patch.
            join=np.maximum(0.,.83-np.abs(roll-dep))**2/3.32*np.minimum(1,2*roll)
            v+=np.maximum(roll,dep)+join
        return float(free.max())
    def pose(self,i,check=False):
        M,c,p,spin=self.seq[i]
        self.v={g:tr.trans(q['v'],*M[g]) for g,q in self.mesh.items()}
        free=self.solve(i,c)
        skin=muscle=bulge=fold=step=0.
        drop=sink(i)
        shake=.49*buzz(i)*math.sin(beat(i)-1.37)
        for e,(idx,w,z0) in self.shoulder.items():
            self.parts[e]['v'][idx,2]=z0+(shake-drop)*w
        for e,(ix,pos,fall,x,z) in self.motion.items():
            if not len(ix):continue
            q=self.parts[e]
            mm=at(self.delta,pos).astype('f')*fall
            if e!='FJ2810':
                # Inward shear is strongest in the superficial mobile tissue.
                xx=np.abs(pos[:,0]); dz=pos[:,2]-c[0,2]-2
                dx=-np.sign(pos[:,0])*squeeze(i)*4.25*np.exp(-((xx-28)/21.)**2-(dz/30.)**2)*taper(0,12,xx)*np.sqrt(fall)
                q['v'][ix,0]=pos[:,0]+dx
                fold=max(fold,float(np.max(abs(dx))))
                muscle=max(muscle,float(mm.max()))
                bulge=max(bulge,float(-mm.min()))
            else:skin=float(mm.max())
            q['v'][ix,1]=pos[:,1]-mm
            q['d'][ix]=mm
            if check:
                if e in self.previous:step=max(step,float(np.max(abs(self.previous[e]-mm))))
                self.previous[e]=mm
        r=dict(frame=i,centres=c.tolist(),z=p[2],pitch=p[0],pivot_y=p[1],spin=spin.tolist(),raw=press(i),
               skin=skin,muscle=muscle,rise=bulge,fold=fold,step=step,shoulder=shake-drop,echo=echo(i),tap=buzz(i))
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
