"""AgX Cycles colour and corresponding per-fragment geometry from the identical rig."""
from atlas import CACHE
from compose import draw,smooth
import cv2
import numpy as np

def read_plate(s,ghost):
    id='rear' if s.back and ghost else f'f{s.frame:03d}'
    sub='chair4batch' if getattr(s,'batch',False) else 'chair4passes'
    img=cv2.imread(str(CACHE/sub/(id+'.png')),cv2.IMREAD_UNCHANGED)
    assert img is not None and img.shape==(540,960,4),id
    return img

def equipment(s,keys,ghost=False):
    S=s.setup
    h,w=540,960
    buf=np.zeros((h,w,3),'f')
    buf[:,:,0]=-1e5
    for key in keys:
        piece=S.mesh[key]
        v=S.v[key]
        n=int(key[-1])+1 if key.startswith('wheel') else {'car':6,'belt':7,'track':5}.get(key,0)
        draw(buf,np.column_stack((s.project(v),piece['mat'],np.full(len(v),n,'f'))),piece['f'])
    y,x=np.where(buf[:,:,0]>-1.e4)
    z,mat,obj=buf[y,x].T
    ids=obj.round().astype('i')
    idx=mat.round().astype('i')
    pu=(idx==24)
    wheel=(ids>=1)&(ids<=4)
    im=read_plate(s,ghost)
    rgba=im[y,x]
    c=rgba[:,2::-1].astype('f')
    # One fixed exposure/white balance per shot. No animated paint or procedural tread relief.
    if ghost:
        if s.back:
            alpha=np.where(ids==5,.94,np.where(ids==7,.155,.115)).astype('f')
            alpha+=.23*smooth(37,185,c.mean(1))
        else:alpha=np.ones_like(z)
        c*=np.array([.78,.77,.73],'f')
    else:
        alpha=np.ones_like(z)
        s.tread=np.zeros((h,w),'uint8')
        s.tread[y[pu],x[pu]]=ids[pu]
        s.rollers=np.zeros((h,w),'uint8')
        s.rollers[y[wheel],x[wheel]]=ids[wheel]
        s.hub=np.zeros((h,w),'uint8')
        s.hub[y[wheel&~pu],x[wheel&~pu]]=ids[wheel&~pu]
        # Offset extra edge cards in the otherwise dark studio, retaining the exposed metal.
        c[~pu]*=np.array([.82,.82,.80],'f')
        white=c[pu]
        gain={'side':[.874,.801,.922],'back':[1.149,1.173,1.047],'contact_macro':[.848,.797,.905]}[s.name]
        c[pu]=white*np.array(gain,'f')
        if s.back:
            # A small, constant lift for the lower crowns behind the dark carriage.
            lower=pu & ((ids==2)|(ids==4))
            c[lower]*=np.array([1.095,1.08,1.055],'f')
            c[lower]+=np.array([5.,4.,6.],'f')
    # Depth is taken at pixel centre. Cycles integrates the contour over its filter footprint.
    alpha*=rgba[:,3].astype('f')/255
    out=np.zeros((h,w,5),'f')
    out[:,:,0]=-1e5
    out[y,x,0]=z
    out[y,x,1:4]=c*alpha[:,None]
    out[y,x,4]=alpha
    return out
