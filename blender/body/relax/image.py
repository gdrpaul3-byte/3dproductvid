"""One locked oblique beauty shot. Shader positions in undeformed BP millimetres."""
from pathway import *
import lens, depth2, optics4
from compose import smooth,clamp,norm,blur,col,rgb,MUSCLE,draw
from preview4 import View,plate,empty
SAMPLES=[0,53,78,103,142,165,209]
def load_pass(s,ghost=False):
    fn=WORK/f'plates{lens.chosen}'/(('c' if ghost else 'f')+f'{s.frame:03d}.png')
    a=cv2.imread(str(fn),cv2.IMREAD_UNCHANGED)
    assert a is not None and a.shape==(540,960,4),fn
    return a
optics4.read_plate=load_pass
class Insert(View):
    def __init__(self,setup):
        super().__init__(setup,'back')
        self.eye,self.axes,self.width,self.dist,self.angles=lens.camera(0)
        self.ppm=960/self.width
        self.f=self.ppm*self.dist
        self.on=self.body=self.inside=1.
        self.rig=np.array([m[1] for m in setup.seq])
        v=(self.i.astype('f')-470)/480
        u=(self.j.astype('f')-250)/270
        self.bg=np.ascontiguousarray(rgb(2,4,10)+col((7,17,31),np.exp(-1.6*(v+.48)**2-2.7*(u+.65)**2))
                       +col((4,6,13),np.exp(-4*(u-.45*v)**2-1.2*v*v)))
        self.vignette=(1-.42*smooth(.46,1.9,v**2+.72*u**2))[:,:,None]
        self.static={}
    def wake(self,x,h,kind):
        """Two branching, diffuse bands move back up the fibres as the load eases.
        The streaks are a light mask for extant geometry, never a new part."""
        w=np.zeros_like(x)
        for m,peak in enumerate((53,142)):
            age=(self.frame-peak)/30.
            if age<-1.01 or age>1.76:continue
            s=smooth(-1.01,.12,age)*smooth(1.76,.56,age)
            k=smooth(-.66,1.83,age)
            for row in (0,1):
                p=self.rig[peak,row]
                dx=abs(x)-abs(p[0])
                a=h-p[2]
                drift=5*np.sin(.031*a+.4+m*.24)+.059*a
                line=dx-drift
                spread=14+17*k
                phase=(a-9-99*k+.26*line+5*np.sin(line*.12))
                envelope=np.exp(-.5*(phase/(25+20*k))**2-.5*(line/spread)**2)
                branch=np.exp(-.5*((phase+22-14*np.sin(.056*line))/(13+6*k))**2-.5*((line-13)/spread)**2)
                w+=s*(.83*envelope+.37*branch)
        return w*smooth(4,24,abs(x))*smooth(120,94,abs(x))
    def anatomy(self,k,groups):
        if k not in MUSCLE and k!='skin':
            if k not in self.static:
                p=super().anatomy(k,groups)
                p[:,:,1:]*={'spine':.215,'disk':.178,'bone':.28}[k]
                if k=='disk':p[:,:,1:4]*=rgb(.59,.82,1.24)
                self.static[k]=p
            return self.static[k]
        buf=self.buffer(groups)
        j,i=np.where(buf[:,:,0]>-1e4)
        if not len(i):return empty()
        z,nx,ny,nz,x,y,h,d=buf[j,i].T
        sgn=np.where(nz<0,-1,1).astype('f')
        nx,ny,nz=nx*sgn,ny*sgn,clamp(nz*sgn)
        fall=smooth(1580,1430,h)*smooth(880,1035,h)
        edge=(1-nz)**2.8
        key=clamp(.45-.38*nx+.44*ny+.22*nz)
        spec=clamp(.47*nx+.68*ny+.55*nz)**23+.56*clamp(-.81*nx+.38*ny+.43*nz)**22
        wake=self.wake(x,h,k)
        if k=='skin':
            u=(x+.00043*x*(h-1200)+.23*y)/4.65
            v=(h+.00057*x**2+.038*y)/4.65
            dots=self.filtered_dots(j,i,u,v,nz,fall)
            self.dot.fill(0)
            self.dot[j,i]=dots
            silhouette=1-blur((buf[:,:,0]>-1e4).astype('f'),4.1)[j,i]
            outer=smooth(65,156,abs(x))
            a=.115+.43*edge+.137*outer+.33*silhouette+.14*dots
            c=col([10,53,99],.51+.68*key)+col([52,136,209],edge)+col([154,231,252],1.55*silhouette)
            c+=col([76,167,235],dots*(.16+.37*key)/a)
            c+=col([82,155,205],spec*.38)
            c+=col([85,162,202],smooth(.05,5.2,d)*.56)
            c+=col([69,156,206],wake*.52)
            return plate(z,j,i,c,clamp(a*fall))
        g=MUSCLE.index(k)
        t=np.abs(x)
        longitudinal=t-3.5*np.sin((h-1130)*.014)-.065*(h-1230)
        # Local fibre families follow the craniocaudal extensors and the
        # ascending/descending directions of the superficial scapular muscles.
        if g==0:cross=longitudinal+.14*y
        elif g==1:cross=.61*t-.57*(h-1220)+.18*y+.00165*(h-1250)**2
        else:cross=.51*t+.68*(h-1250)+.1*y
        theta=1.42*cross+.54*np.sin(.225*cross+.025*h)+.25*np.sin(.06*h)
        stripe=np.sin(theta)*.54+np.sin(theta*1.59+.4)*.31+np.sin(theta*.47+.81)*.38
        silk=clamp(.47+.53*np.cos(theta+.85*np.sin(.16*cross)))**4
        c=col([(75,111,154),(91,106,146),(69,105,139)][g],(.42+.51*key)*(.90+.178*stripe))
        c+=col([72,149,190],edge*.37+spec*.52+silk*.12)
        c+=col([37,76,102],smooth(.01,3.6,d))
        sheen=.68+.63*silk+.25*np.sin(theta*.59)+.24*np.cos(theta*.33)
        w=wake*(1.,.49,.52)[g]*sheen
        c+=col([121,167,184],w)
        a=[.81,.46,.44][g]*(.85+.11*key+.16*edge)
        a*=smooth(-74,-25,y)
        if k=='erector':self.signal=float(w.sum())
        p=plate(z,j,i,c,a*fall)
        # Pearl-like soft scattering reduces hard boundaries between bundles.
        q=blur(p[:,:,1:],1.8)
        p[j,i,1:]=q[j,i]*.65+p[j,i,1:]*.35
        return p
    def gear(self):
        p=optics4.equipment(self,tr.paths[3:])
        present=p[:,:,0]>-1e4
        arm=present&(self.rollers==0)
        # Preserve the native AgX wheel pass. Reveal only the two arms and
        # rollers in this view. Cut away the rail and carriage.
        m=self.tread>0
        correction=np.array([1.068,1.094,.923],'f')/rgb(1.149,1.173,1.047)
        lower=m&((self.tread==2)|(self.tread==4))
        p[lower,1:4]=(p[lower,1:4]-p[lower,4:5]*rgb(5,4,6))/rgb(1.095,1.08,1.055)
        p[m,1:4]*=correction
        y,x=np.where(arm)
        depth=p[y,x,0]
        # Depth into the carriage, measured along the body's posterior axis.
        h=self.eye[1]+depth*(self.axes[2,1]-(x-479.5)/self.f*self.axes[0,1]+(y-269.5)/self.f*self.axes[1,1])
        v=smooth(175,72,h)
        p[y,x,1:4]*=col([.93,.98,1.05],(.62+.34*v))
        p[y,x,4]*=.95+.05*v
        return p
    def support(self):
        # Reproject a single, softly lit Cycles pass on the original reduction drums.
        # Their orientation stays constant. Rasterise the moving 3D mesh for true Z.
        S=self.setup
        if not hasattr(self,'drum'):
            self.drum=dict(np.load(WORK/'reduction.npz'))
            original=tr.trans(self.drum['v'],*S.seq[105][0]['car'])
            self.drum['uv']=self.project(original)[:,:2].copy()
            ref=cv2.imread(str(WORK/f'plates{lens.chosen}'/'c105.png'),-1)
            self.drum['light']=blur(ref[:,:,2::-1].astype('f'),1.1)
        v=tr.trans(self.drum['v'],*S.seq[self.frame][0]['car'])
        buf=np.zeros((540,960,3),'f')
        buf[:,:,0]=-1.e5
        draw(buf,np.column_stack((self.project(v),self.drum['uv'])),self.drum['f'])
        y,x=np.where(buf[:,:,0]>-1.e4)
        color=cv2.remap(self.drum['light'],buf[:,:,1:].copy(),None,cv2.INTER_LINEAR)[y,x]
        a=.34+.31*smooth(12.,104.,np.mean(color,1))
        q=plate(buf[y,x,0],y,x,color*rgb(.78,.88,.99),a)
        q[y,x,1:]=blur(q[:,:,1:],1.16)[y,x]
        return q
    def render(self,i):
        self.frame=i
        S=self.setup
        state=S.pose(i,False)
        self.grad=[cv2.Sobel(S.delta,cv2.CV_32F,x,y,ksize=3,scale=.5) for x,y in ((1,0),(0,1))]
        layers={'skin':self.anatomy('skin',['skin'])}
        for k in MUSCLE:layers[k]=self.anatomy(k,[k])
        layers['spine']=self.anatomy('spine',['spine','sacrum'])
        layers['disk']=self.anatomy('disk',['disk'])
        layers['rib']=self.anatomy('bone',['ribs','pelvis','girdle','skull'])
        layers['moving']=self.gear()
        # Cool bounce at the nearest soft tissue, with penumbra beneath the tyre lip.
        rim=cv2.distanceTransform((self.tread==0).astype('uint8'),cv2.DIST_L2,3)
        sk=layers['skin']
        j,x=np.where((rim<26)&(sk[:,:,0]>-1e4))
        r=rim[j,x]
        w=smooth(.0,7.6,state['skin'])
        # A broad contact shadow gives the wheel mass. The cool reflection is
        # restricted to the anterior edge facing the back, never a full ring.
        b=(self.tread>0).astype('f')
        influence=blur(b,19.)
        ygrad,xgrad=np.gradient(influence)
        facing=clamp(.43+46*xgrad[j,x]-57*ygrad[j,x])
        sk[j,x,1:4]*=1.-col([.46,.44,.38],smooth(21,0,r)*(.38+.58*w))
        sk[j,x,1:4]+=col([71,147,176],(np.exp(-r/2.85)*.65+np.exp(-r/10.)*.14)*w*(.13+.87*facing))
        sk[j,x,4]=clamp(sk[j,x,4]+smooth(22,0,r)*(.23+.29*w))
        # Diffuse light scattered through the dermis. No new muscle geometry.
        scatter=sum(layers[k][:,:,1:4] for k in MUSCLE)
        sk[:,:,1:4]+=(blur(scatter,8)*.225+blur(scatter,24)*.21)*(sk[:,:,0:1]>-1e4)
        layers['chassis']=self.support()
        layers['chassis'][:,:,1:]*=smooth(1,42,rim)[:,:,None]*.62
        p,order=depth2.resolve(layers,self.bg)
        stats=depth2.audit(i,layers,self.bg,p,order,self.rollers)
        margins=[]
        for key in tr.paths[5:]:
            uv=self.project(S.v[key])[:,:2]
            margins.append(np.minimum(uv.min(0),[959,539]-uv.max(0)).tolist())
        stats.update(frame=i,margins=margins,wake=self.signal,skin=state['skin'],muscle=state['muscle'],
            visible=[int((self.tread==k).sum()) for k in range(1,5)])
        p*=self.vignette
        # Small circle of confusion at the edge of the portrait, away from
        # the four crowns. The focus plane and the optical axis remain locked.
        defocus=smooth(655,971,self.i.astype('f'))+.54*smooth(282,103,self.i.astype('f'))
        p+=(blur(p,2.5)-p)*defocus[:,:,None]
        p=blur(p,.47)
        hot=np.maximum(p-105,0)
        p+=blur(hot,3.6)*.105+blur(hot,14.)*.17+blur(hot,34)*.078
        p=np.minimum(p,216)+39*(1-np.exp(-np.maximum(p-216,0)/39))
        assert np.isfinite(p).all()
        bgr=np.clip(p[:,:,::-1]+.5,0,255).astype('uint8')
        hsv=cv2.cvtColor(bgr,cv2.COLOR_BGR2HSV)
        h,s,v=cv2.split(hsv)
        visible=(self.tread>0)&(h>=122)&(h<=156)&(s>62)&(v>95)
        stats['rgb']=bgr[visible].mean(0)[::-1].tolist()
        stats['S']=float(s[visible].mean())
        return bgr,stats
def qc(run):
    setup=Setup()
    view=Insert(setup)
    imgs=[]
    for i in SAMPLES:
        im,stats=view.render(i)
        cv2.imwrite(str(WORK/f'qc{i:03d}.png'),im)
        print(i, np.round(stats['rgb'],1),round(stats['S'],1), np.min(stats['margins']),stats['visible'],round(stats['wake']),flush=True)
        imgs.append(im)
    sheet=np.vstack([np.hstack([imgs[k],imgs[k+1]]) for k in (0,2,4)])
    cv2.imwrite(str(OUT/f'relax_v1_look_{run}.jpg'),cv2.resize(sheet,(1344,1134),interpolation=cv2.INTER_AREA),[cv2.IMWRITE_JPEG_QUALITY,96])
if __name__=='__main__':qc(sys.argv[1])
