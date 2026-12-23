"""Sagittal optical window sampled on the loaded crown and its two lips."""
import numpy as np, cv2
from screen import blur,empty
from base import S,CX,CY
from compose import smooth,clamp,col,draw

from score import power
from pathway import ripple,tr
import lens

def cross(self):
    target=lens.pose(self.key)[0]
    setup=self.setup
    # Move the *slice* across the two lobes with their actual contact centres.
    # For each scanline use the nearest loaded band, retaining the valley in
    # between. Convert every sample to the same perspective as the metal pass.
    z0=target[2]+(CY-self.yy[:,0])/self.ppm
    m=smooth(self.c[3,2]+65,self.c[2,2]-65,z0)
    x0=m*self.c[2,0]+(1.-m)*self.c[3,0]
    X=x0[:,None]+np.linspace(-14.,14.,37,dtype='f')
    ratio=1+(target[0]-X)/self.dist
    H=target[2]+(z0[:,None]-target[2])*ratio
    xx=((X+160.)*4).astype('f')
    hh=((H-750.)*4).astype('f')
    def get(a):return cv2.remap(a,xx,hh,cv2.INTER_LINEAR)
    raw=get(setup.maps['skin'])
    off=get(setup.delta)
    skin=CX+(raw-self.lift-off-target[1])*self.ppm/ratio
    # Projection of the actual double crown. Keep the cut face on the
    # inside of both tread ridges, including their projected overhang.
    sheet=np.min(skin,axis=1)
    mid=skin[:,18]
    lip=np.maximum(-off,0).max(axis=1)
    # Round the optical contour over the thickness of the slab. The inside
    # boundary under the wheel still comes from the nearer of its two lobes.
    sheet+=(mid-sheet)*(.40+.52*smooth(.1,3,lip))
    def diffuse(line,sigma):
        return cv2.GaussianBlur(line.astype('f')[:,None],(1,0),0,sigmaY=sigma*self.ppm)[:,0]
    relief=(np.maximum(-off,0)*self.ppm/ratio).mean(axis=1)
    sheet=diffuse(sheet-relief,5.4)+diffuse(relief,7.6)
    # Smooth the free span along the entire longitudinal section, in mm.
    # The bulk response is a single rounded arc between the two wheels.
    lo,hi=self.c[3,2],self.c[2,2]
    q=np.clip((z0-lo)/(hi-lo),0.,1.)
    span=smooth(.12,.31,q)*smooth(.88,.69,q)
    sheet=sheet+(diffuse(sheet,15.)-sheet)*span
    p=self.rollers>0
    wheel=np.where(p.any(axis=1),np.argmax(p,axis=1),1.e4)
    # Solve the tangent join using a soft obstacle and not an integer
    # scanline min. Oversampling avoids a staircase along the silicone.
    live=wheel<9000.
    weights=diffuse(live.astype('f'),1.0)
    obstacle=diffuse(np.where(live,wheel,0.),1.0)/np.maximum(1.e-5,weights)
    limit=np.where(live,obstacle-S*1.28,1.e4)
    edge=np.minimum(sheet,limit)
    for _ in range(4):
        rounded=diffuse(edge,2.0)
        diff=rounded-limit
        edge=rounded-np.maximum(0.,diff)-np.maximum(0.,S*1.28-np.abs(diff))**2/(5.12*S)
    edge=diffuse(edge,.82)
    # Spread remaining subpixel corrections over a finite physical radius.
    for _ in range(3):
        excess=np.maximum(0.,edge-wheel+S*.52).astype('f')
        edge-=diffuse(cv2.dilate(excess[:,None],np.ones((S*10+1,1),'uint8'))[:,0],.63)
    edge=np.minimum(edge,wheel-S*.33)
    part=(q>.035)&(q<.965)
    def turns(u):
        s=np.diff(u)
        s=s[np.abs(s)>.012]
        return int((s[:-1]*s[1:]<0.).sum())
    self.profile_turns=turns(edge[part])
    self.profile_curve=float(np.abs(np.diff(edge[part],2)).max())
    self.profile=edge.astype(float).round(4).tolist()
    self.cut_gap=float(np.min(wheel-edge))
    self.cut_adjust=float(np.max(sheet-edge))
    self.edge=edge
    sig=(edge[:,None]-self.xx)/self.ppm
    # The solid part of the cut has a bright, thin membrane, a translucent
    # pearly cushion and successively fainter lamellae following its curvature.
    j,i=np.where((sig>=-.48/self.ppm)&(sig<186.)&~p)
    coverage=clamp(.5+sig[j,i]*self.ppm)
    dist=np.maximum(0.,sig[j,i])
    h=z0[j]
    n=np.gradient(diffuse(edge,1.36))[j]
    d=dist/np.sqrt(1.+n*n*.52)
    phase=power(self.frame)
    idx=np.where(h>(self.c[2,2]+self.c[3,2])*.5,2,3)
    force=phase[idx]
    dz=h-self.c[idx,2]
    rad=np.abs(dz)
    xl=x0[j]
    wave=ripple(xl,h,self.frame,self.c)
    self.ring=float(wave.max())
    s=rad-25.
    q=(h+np.sign(dz)*.30*force*s*np.exp(-.5*(s/7.6)**2))/4.42
    u=(dist-1.7)/4.35
    dots=np.exp(-((q-np.round(q))**2+(u-np.round(u))**2)/.022)*np.exp(-d/12.2)
    # A shallow fault in the index of refraction traces the moving inner boundary.
    skin=np.exp(-(d*self.ppm/(S*1.95))**2)
    body=np.exp(-d/20.)
    halo=np.exp(-(d/3.7)**2)
    inner=np.exp(-((dist-8.9+.33*diffuse(off[:,18],2.4)[j])/7.5)**2)
    axis=clamp(.58+.41*n)
    crease=force*np.exp(-((rad-22.)/5.4)**2)
    scallop=.61+.22*np.cos(.81*dist+.083*h)+.09*np.cos(1.65*dist+.041*h)
    a=clamp(.175+.31*body+.24*skin+.13*inner+.12*dots)
    C=col([58,78,129],(.63+.27*axis)*a)
    C+=col([135,166,209],(.21+.25*axis+.12*scallop)*body)
    C+=col([181,184,225],inner*(.25+.18*scallop)*(.73+.27*axis))
    C*=1.-.33*crease[:,None]
    C+=col([172,220,250],.68*skin+.14*halo+.68*dots+.27*wave*np.exp(-d/13))
    C+=col([104,131,174],np.exp(-((d-13.)/1.2)**2)*.15)
    exposure=smooth(186,45,d)*coverage
    out=empty()
    out[j,i,0]=-self.dist+21
    out[j,i,1:4]=C*exposure[:,None]
    out[j,i,4]=a*exposure
    self.halo=blur((sig>=0).astype('f'),7)*(sig<0)
    self.contour=None
    return out
