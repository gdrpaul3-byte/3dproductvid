"""Sagittal optical window sampled on the loaded crown and its two lips."""
import numpy as np, cv2
from compose import blur,smooth,clamp,col,draw
from preview4 import empty
from score import power
from pathway import ripple,tr
import lens

def cross(self):
    target=lens.pose(self.key)[0]
    S=self.setup
    # Move the *slice* across the two lobes with their actual contact centres.
    # For each scanline use the nearest loaded band, retaining the valley in
    # between. Convert every sample to the same perspective as the metal pass.
    z0=target[2]+(269.5-self.yy[:,0])/self.ppm
    m=smooth(self.c[3,2]+65,self.c[2,2]-65,z0)
    x0=m*self.c[2,0]+(1.-m)*self.c[3,0]
    X=x0[:,None]+np.linspace(-14.,14.,37,dtype='f')
    ratio=1+(target[0]-X)/self.dist
    H=target[2]+(z0[:,None]-target[2])*ratio
    xx=((X+160.)*4).astype('f')
    hh=((H-750.)*4).astype('f')
    def get(a):return cv2.remap(a,xx,hh,cv2.INTER_LINEAR)
    raw=get(S.maps['skin'])
    off=get(S.delta)
    skin=479.5+(raw-self.lift-off-target[1])*self.ppm/ratio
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
    sheet=diffuse(sheet-relief,2.45)+diffuse(relief,3.48)
    p=self.rollers>0
    wheel=np.where(p.any(axis=1),np.argmax(p,axis=1),1.e4)
    limit=wheel-.72
    edge=np.minimum(sheet,limit)
    edge=diffuse(edge,.90)
    edge=np.minimum(edge,limit)
    self.cut_gap=float(np.min(wheel-edge))
    self.cut_adjust=float(np.max(sheet-edge))
    self.edge=edge
    sig=(edge[:,None]-self.xx)/self.ppm
    # The solid part of the cut has a bright, thin membrane, a translucent
    # pearly cushion and successively fainter lamellae following its curvature.
    j,i=np.where((sig>=0)&(sig<186.))
    dist=sig[j,i]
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
    skin=np.exp(-(d*self.ppm/1.95)**2)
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
    exposure=smooth(186,45,d)
    out=empty()
    out[j,i,0]=-self.dist+21
    out[j,i,1:4]=C*exposure[:,None]
    out[j,i,4]=a*exposure
    self.halo=blur((sig>=0).astype('f'),7)*(sig<0)
    self.contour=None
    return out
