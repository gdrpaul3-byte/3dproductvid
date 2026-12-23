"""Two parallel bands of soft, round heat markers. All lengths in unit space."""
import numpy as np
from pathlib import Path
import camera_v6 as cam

BANDS=((.246,2.06,3.57),(-.106,2.31,3.86))
RGB=((.022,.18,.54),(.10,.264,.39),(.38,.181,.046),(.60,.103,.009))
def fade(t):
    t=min(max(0.,t),1.)
    return t*t*(3.-2.*t)
SIZE=1.26
EMISSION=1.25
PITCH=3.08
BASE=.040
DEPTH=.405

def floor_wave(u):
    # cos^3 profile, continuous through second derivative at each trough.
    return BASE+DEPTH*np.maximum(0.,.5+.5*np.cos(2*np.pi*u/PITCH))**1.5

def water_pattern(original,u,s):
    # s and u are arc lengths in metres on the unmodified v6 loop.
    def ramp(x):
        v=np.clip(x,0,1)
        return v*v*(3-2*v)
    # Limit only the high points of the old exposed elbow glint.
    bend=ramp((s-.14)/.15)*ramp((.87-s)/.16)
    excess=np.maximum(original-.34,0.)
    exposed=original-bend*excess**2/(excess+.365)
    # Blend in the two sleeves. The transfer coil and the return outside are unchanged.
    underfloor=ramp((s-1.18)/.41)*ramp((32.51-s)/.36)
    return exposed+(floor_wave(u)-exposed)*underfloor

def transport(a,t,ratio=1.):
    # Constant speed in the exchanger. Light is composited after the bloom pass.
    if not 2.06<t<3.86:return
    h,w=a.shape[:2]
    for band,(z,begin,stop) in enumerate(BANDS):
        if t<=begin or t>=stop:continue
        opacity=fade((t-begin)/.16)*fade((stop-t)/.16)
        # The three rows have the same width, including at their ends.
        for row,(height,lead) in enumerate(((-.022,.006),(0.,.021),(.022,.0))):
            # The film samples a marker at less than a third of its pitch per frame.
            # Fixed spacing variations break repetition without changing velocity.
            for i in range(-20,1):
                x=.136+(t-begin)*.32+i*.046+lead+band*.008+.003*np.sin(2.43*i+row)
                if not .019<x<.297:continue
                u=x/.305
                mix=fade((x-.019)/.025)*fade((.297-x)/.034)
                # Opacity, not radius, falls as a particle reaches the coil.
                rgb=np.array([np.interp(u,[.11,.40,.62,.85],col) for col in zip(*RGB)],'f')
                centre=cam.unit([.016+x,.008+.010*u,z+height+.0024*np.sin(2.15*i+1.37*row)])
                p,q=cam.project(t*24,[centre,centre+[0.,0.,.01]])*ratio
                r=np.linalg.norm(q-p)*(.81+.105*np.cos(4.*i+row))
                r=max(.69,SIZE*r)
                x0=max(0,int(p[0]-2*r));x1=min(w,1+int(p[0]+2*r))
                y0=max(0,int(p[1]-2*r));y1=min(h,1+int(p[1]+2*r))
                if x1<=x0 or y1<=y0:continue
                yy,xx=np.ogrid[y0:y1,x0:x1]
                d2=((xx+.5-p[0])**2+(yy+.5-p[1])**2)/r**2
                disc=.88*np.exp(-1.14*d2*d2)+.12*np.exp(-.86*d2)
                alpha=opacity*mix*(.95+.05*np.sin(2.35*i+row))
                a[y0:y1,x0:x1]+=rgb*(disc*alpha*EMISSION)[:,:,None]

