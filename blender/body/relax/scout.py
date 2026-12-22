from pathway import *
import lens
from compose import Scene,draw,smooth,clamp,normals,norm
from preview4 import View
from optics4 import equipment
import optics4
def frame(v,k):
    v.eye,v.axes,width,v.dist,_=lens.optics(k)
    v.f=960/width*v.dist
    def placeholder(s,ghost):
        buf=np.zeros((540,960,6),'f')
        buf[:,:,0]=-1e5
        for n,key in enumerate(tr.paths[3:]):
            part=S.mesh[key]
            draw(buf,np.column_stack([s.project(S.v[key]),part['n']@S.seq[i][0][key][0].T@s.axes.T,part['mat'],np.full(len(part['v']),n+1)]),part['f'])
        x,y,z,mat,num=buf[:,:,1:6].transpose(2,0,1)
        pu=abs(mat-24)<.5
        c=np.where(pu[:,:,None],[227,140,165,255],[36,25,21,255]).astype('f')
        c[:,:,:3]*=(.39+.70*clamp(.18-.55*x+.52*y+.42*z))[:,:,None]
        c[:,:,:3]+=((1-clamp(abs(z)))**2*75)[:,:,None]
        return np.clip(c,0,255).astype('uint8')
    optics4.read_plate=placeholder
    buf=v.buffer(['skin'])
    n=buf[:,:,1:4]
    mask=(buf[:,:,0]>-1e4)
    p=np.zeros((540,960,3),'f')
    p[:]=[8,5,2]
    p[mask]=np.array([90,57,30])*(.72+ .39*n[:,:,1][mask,None]-.3*n[:,:,0][mask,None]+.36*(1-n[:,:,2][mask,None]))
    p[mask& (np.abs(buf[:,:,4])<72)]+=np.array([30,19,20])
    plate=equipment(v,tr.paths[3:])
    mask=(plate[:,:,0]>-1e4)
    p[mask]=plate[mask,3:0:-1]
    p=np.clip(p,0,255).astype("uint8"); cv2.putText(p,str(k),(18,52),cv2.FONT_HERSHEY_SIMPLEX,1.35,(250,250,250),2)
    return cv2.resize(np.clip(p,0,255).astype('uint8'),(504,284),interpolation=cv2.INTER_AREA)
S=Setup()
i=53
S.pose(i)
v=View(S,'back')
v.frame=i
v.grad=[np.zeros_like(S.delta)]*2
a=[frame(v,k) for k in range(6,len(lens.tests))]
cv2.imwrite(str(WORK/'scout.jpg'),np.vstack([np.hstack(a[j:j+2]) for j in range(0,len(a),2)]))
