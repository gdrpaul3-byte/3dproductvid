from base import *
import numpy as np
from compose import Scene,draw,normals,smooth,clamp,col,blur
import lens,camera4,cv2
from trajectory4 import trans
cv2.setNumThreads(1)
rig=json.loads((WORK/'m4_rig.json').read_text())
skin=np.load(BODY/'cache/FJ2810.npz')
v=skin['v']
f=skin['f']
ns=normals(v,f,4)
def equipment(i):
    result=[]
    for key in ['arm0','arm1','wheel0','wheel1','wheel2','wheel3']:
        with np.load(WORK/f'v4_bind_{key}.npz') as q:
            m=np.array(rig[i]['transforms'][key])
            xyz=trans(q['v'],m[:3,:3],m[:3,3]*1000)
            result.append((xyz,q['f'],q['n']@m[:3,:3].T,q['mat']))
    return result
eq=equipment(0)
head=v[v[:,2]>=1410]
shoulders=v[(v[:,2]>1260)&(v[:,2]<1360)]
points=np.vstack([head,*[d[0][::10] for d in eq[2:]],*[d[0][::10] for d in equipment(209)[2:]]])
def fit(k):
    a,b,c,d=lens.tests[k]
    target=np.array([0.,-10.,1360.])
    w=960
    for l in range(6):
        camera4.CAMERAS['back']=(target,(a,b,c),w,d)
        eye,r,_,_,_=camera4.camera(200)
        x,y,z=((points-eye)@r.T).T
        px,py=-x*d/z,-y*d/z
        w=max((py.max()-py.min())*960/486,(px.max()-px.min())*960/864)
        target+=r[1]*(py.max()+py.min())/2+r[0]*((px.max()+px.min())*.5)
    if k>=24:target+=r[0]*25.
    return (target.tolist(),[a,b,c],float(w),d)
data=[fit(k) for k in range(len(lens.tests))]
(WORK/'lenses.json').write_text(json.dumps(data,indent=1))
class Scout:
    w,h=960,540
    project=Scene.project
    def render(self,k):
        lens.chosen=k
        self.eye,self.axes,width,self.dist,_=lens.camera(0)
        self.f=960/width*self.dist
        buf=np.zeros((540,960,6),'f')
        buf[:,:,0]=-1e5
        draw(buf,np.column_stack([self.project(v),ns@self.axes.T,v[:,0],v[:,2]]),f)
        z,x,y,n,s,h=buf.transpose(2,0,1)
        a=(z>-1e4)
        edge=(1-clamp(abs(n)))**2
        img=np.zeros((540,960,3),'f')+[13,6,3]
        img+=col([112,81,51],(.6-.28*x+.25*y)*a)+col([124,126,105],edge*a)
        img+=col([31,58,103],smooth(126,62,abs(s))*a*smooth(1470,1370,h))
        buf=np.zeros((540,960,5),'f')
        buf[:,:,0]=-1e5
        for xyz,idx,nn,mat in eq:draw(buf,np.column_stack([self.project(xyz),nn@self.axes.T,mat]),idx)
        depth,x,y,n,mat=buf.transpose(2,0,1)
        b=(depth>z)&(depth>-1.e4)
        c=np.where((abs(mat-24)<.5)[:,:,None],[224,131,158],[33,24,22]).astype('f')
        c*=((.43+.65*clamp(.18-.44*x+.52*y+.42*n)))[:,:,None]
        c+=((1-clamp(abs(n)))**2*75)[:,:,None]
        img[b]=c[b]
        img=np.clip(img,0,255).astype('uint8')
        cv2.putText(img,str(k),(18,52),cv2.FONT_HERSHEY_SIMPLEX,1.35,(250,250,250),2)
        return cv2.resize(img,(480,270),interpolation=cv2.INTER_AREA)
sc=Scout()
rows=[sc.render(k) for k in range(len(data)-12,len(data))]
cv2.imwrite(str(WORK/'angles.jpg'),np.vstack([np.hstack(rows[k:k+3]) for k in range(0,len(rows),3)]),[cv2.IMWRITE_JPEG_QUALITY,96])
