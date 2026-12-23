"""Two parallel bands of soft, round heat markers. All lengths in unit space."""
import numpy as np
from pathlib import Path
import camera_v6 as cam

BANDS=((.246,2.06,3.57),(-.106,2.31,3.86))
RGB=((.022,.18,.54),(.10,.264,.39),(.38,.181,.046),(.60,.103,.009))
def fade(t):
    t=min(max(0.,t),1.)
    return t*t*(3.-2.*t)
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
                r=max(.69,r)
                x0=max(0,int(p[0]-2*r));x1=min(w,1+int(p[0]+2*r))
                y0=max(0,int(p[1]-2*r));y1=min(h,1+int(p[1]+2*r))
                if x1<=x0 or y1<=y0:continue
                yy,xx=np.ogrid[y0:y1,x0:x1]
                d2=((xx+.5-p[0])**2+(yy+.5-p[1])**2)/r**2
                disc=.88*np.exp(-1.14*d2*d2)+.12*np.exp(-.86*d2)
                alpha=opacity*mix*(.95+.05*np.sin(2.35*i+row))
                a[y0:y1,x0:x1]+=rgb*(disc*alpha)[:,:,None]

def compare():
    # Re-evaluate the original v5 function in isolation on black. No Blender scene
    # operations from that file run here. Keep the two layers in scene-linear RGB.
    import ast, json, csv
    from math import pi
    import camera_v5 as prev
    source=Path(__file__).with_name('heatpump_v5.py')
    original=next(e for e in ast.parse(source.read_text()).body if isinstance(e,ast.FunctionDef) and e.name=='transport')
    H,W=1080,1920
    Y,X=np.ogrid[:H,:W]
    def sm(x):
        v=np.clip(x,0,1)
        return v*v*(3-2*v)
    ns=dict(np=np,pi=pi,sm=sm,ratio=1.,W=W,H=H,X=X.astype('f')+.5,Y=Y.astype('f')+.5,
            trans=lambda *p:prev.unit(p),px=lambda p:prev.project(n,p).astype('f'))
    exec(compile(ast.Module(body=[original],type_ignores=[]),str(source),'exec'),ns)
    frames=[]
    layer=np.zeros((H,W,3),'f')
    for n in range(49,94):
        row=[n+1,n/24]
        for fn in (ns['transport'],transport):
            layer.fill(0);fn(layer,n/24)
            peak=(layer[:,:,0]*.2126+layer[:,:,1]*.7152+layer[:,:,2]*.0722).max()
            row.append(float(peak))
        frames.append(row)
    q=source.parent.parent/'out'/'daesung-heatpump'/'qc_v6'
    with (q/'transfer_y.csv').open('w') as f:
        w=csv.writer(f);w.writerow(['frame','second','v5_linear_Y','v6_linear_Y']);w.writerows(frames)
    out={}
    for k,lo,hi in [('focus',61,85),('all',50,94)]:
        vals=np.array([r for r in frames if lo<=r[0]<=hi])
        v5,v6=vals[:,2:].max(0)
        out[k]=dict(v5=float(v5),v6=float(v6),drop_percent=float(100*(1-v6/v5)))
    print(out)
    (q/'transfer_y.json').write_text(json.dumps(out,indent=2)+'\n')
    assert min(m['drop_percent'] for m in out.values())>=30
if __name__=='__main__':compare()
