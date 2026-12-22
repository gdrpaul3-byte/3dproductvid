"""Shot-continuous light response. All shading uses BP rest coordinates."""
from base import *
import portrait
from portrait import *
from compose import normals
from pathway import *
import lens
cv2.setNumThreads(2)

def cached(view,ghost=False):
    p=WORK/'plates3'/f'f{view.k:03d}.png'
    im=cv2.imread(str(p),cv2.IMREAD_UNCHANGED)
    assert im is not None and im.shape==(540,960,4),p
    return im
optics4.read_plate=cached

class Film(portrait.Insert):
    def __init__(self,setup):
        super().__init__(setup)
        self.y,self.x=np.mgrid[:540,:960].astype('f')
    def buffer(self,groups):
        buf=np.zeros((540,960,8),'f')
        buf[:,:,0]=-1.e5
        for e,p in self.parts.items():
            if p['kind'] not in groups:continue
            v,f=p['v'],p['f']
            if 'rest' not in p:
                rest=p.get('rest3',v)
                p['rest']=rest
                p['n']=normals(rest,f,4 if p['kind']=='skin' else 1)
                p.setdefault('d',np.zeros(len(v),'f'))
            n=p['n']
            if e in self.setup.motion:
                ix,pos,atten,*_=self.setup.motion[e]
                moved=abs(p['d'][ix])>.0001
                if moved.any():
                    j=ix[moved]
                    xx=((pos[moved,0]+160)*4).round().astype('i')
                    zz=((pos[moved,2]-750)*4).round().astype('i')
                    n=n.copy()
                    w=atten[moved]
                    n[j,0]+=n[j,1]*self.grad[0][zz,xx]*w
                    n[j,2]+=n[j,1]*self.grad[1][zz,xx]*w
                    n[j]=norm(n[j])
            draw(buf,np.column_stack([self.project(v),n@self.axes.T,p['rest'],p['d']]),f)
        return buf
    def wake(self,x,h,kind):
        i=self.frame
        a=abs(x)
        w=np.zeros_like(x)
        for crest,strength in [(55,.50),(162,.37)]:
            age=(i-crest)/30.
            if age<-.65 or age>1.75:continue
            c=self.rig[crest,0]
            k=smooth(-.55,1.75,age)
            d=h-c[2]
            line=a-abs(c[0])-6*np.sin(.032*d+.04*a)
            u=d-7-92*k+.31*line
            w+=strength*smooth(-.65,.43,age)*smooth(1.75,.58,age)*np.exp(-.5*((u/(27+19*k))**2+(line/(17+14*k))**2))
        if i>=291:
            u=(i-291)/68.
            # Split the final wash upwards and downwards. The lateral branch
            # runs out along the scapular fibres towards the shoulders.
            for direction in [-1,1]:
                t=(h-1246)*direction
                h0=244*u+10*np.sin(.084*a+.02*t)
                b=a-43-6*np.sin(.032*t)-.12*t
                w+=np.exp(-.5*((t-h0)/71)**2-.5*(b/(31+30*u))**2)*smooth(-72,32,t)*1.23
            w+=.79*np.exp(-.5*((h-1340-.36*(a-60))/48)**2-.5*((a-208*u)/48)**2)
            w*=.71*smooth(0,.36,u)*smooth(1.10,.68,u)
        return w*smooth(2,20,a)
    def filtered_dots(self,*args):
        return super().filtered_dots(*args)*(.20 if self.shot==1 else .84)
    def skin(self,buf,j,x,m,nx,ny,nz,mu,xx,yy,h,d):
        out=super().skin(buf,j,x,m,nx,ny,nz,mu,xx,yy,h,d)
        if self.shot==1:
            # Compliant folds along either side of the midline.
            pinch=squeeze(self.frame)
            axis=abs(xx)+1.6*np.sin(.054*h)
            raised=np.exp(-((axis-15.)/7.)**2)
            slope=np.exp(-((axis-25.)/7.5)**2)
            blend=pinch*np.exp(-((h-self.rig[self.frame,0,2])/36.)**2)
            out[j,x,1:4]+=col([66,85,99],blend*raised*(.5+.5*nz))
            # Raking reflection over the moving crest and a dark central furrow.
            gleam=np.exp(-((axis-12.)/3.7)**2)
            furrow=np.exp(-((axis-3.)/5.)**2)
            out[j,x,1:4]+=col([29,43,52],blend*(gleam-.61*furrow))
            out[j,x,1:4]*=(.82-.44*slope*blend)[:,None]
            out[j,x,4]*=.68
        # Catch the grazing light on both raised flanks. No marks or symbols.
        lift=smooth(0,2.9,-d)
        crest=clamp(.84*nz-.52*nx+.25*ny)**9
        light=(.19+.53*crest)*lift
        out[j,x,1:4]+=col([47,76,92],light)
        out[j,x,1:4]*=1.-col([.24,.23,.21],smooth(.2,4.7,d))
        if buzz(self.frame):
            w=ring(xx,h,self.rig[self.frame,0],self.frame)
            w+=.66*ring(xx,h,self.rig[self.frame,1],self.frame)
            out[j,x,1:4]+=col([31,75,94],np.maximum(w,0)**1.7+.19*w)
        return out
    def anatomy(self,k,groups):
        out=super().anatomy(k,groups)
        if k in MUSCLE and self.shot==1:
            q=out[:,:,4]
            # A warmer, defined surface with restrained subsurface scatter.
            out[:,:,1:4]*=rgb(1.01,.994,.97)
            # Soften exposed bundle boundaries but retain the original muscle silhouettes.
            soft=blur(out[:,:,1:5],5.)
            blend=.73*smooth(.58,.11,soft[:,:,3])*smooth(.02,.16,q)
            out[:,:,1:5]+=blend[:,:,None]*(soft-out[:,:,1:5])
            q[:]=np.minimum(.94,1.13*q)
        return out
    def gear(self):
        p=super().gear()
        if self.shot==1:
            j,x=np.where(self.tread>0)
            c=p[j,x,1:4]
            c*=rgb(.947,.933,.994)
            c-=col([20,20,10],smooth(142,245,c[:,1]))
            p[j,x,1:4]=c
        return p
    def photo(self,p,z):
        # Thin-lens approximation. Keep the tread and the skin directly under
        # it together in focus. Both distant and near surfaces lose detail.
        d=np.where(z>-1.e4,-z,self.dist+250)
        depth=np.maximum(d,50)
        coc=abs(depth-self.dist)/depth
        if self.shot==1:
            strength=smooth(.07,.26,coc)
            p+=(blur(p,3.9)-p)*blur(strength,2.)[:,:,None]*.89
        else:
            strength=smooth(.047,.30,coc)
            p+=(blur(p,3.4)-p)*blur(strength,1.6)[:,:,None]*.8
        # Short centred shutter. Reproject per-pixel 3D depth to neighbouring
        # camera poses, with known 3D centre velocities on the spinning wheels.
        a,b=lens.shots[self.shot]
        i=self.frame
        if a<i<b:
            disp=[]
            for di in (-1,1):
                eye,R,ww,dist,_=lens.camera(lens.key(self.shot,i+di))
                T=R@self.axes.T
                vec=R@(self.eye-eye)
                rx=(self.x-479.5)/self.f
                ry=(269.5-self.y)/self.f
                X,Y,Z=[(row[0]*rx+row[1]*ry-row[2])*depth+t for row,t in zip(T,vec)]
                disp.append([479.5-X*(960*dist/ww)/Z,269.5+Y*(960*dist/ww)/Z])
            dx,dy=[.5*(x-y) for x,y in zip(disp[1],disp[0])]
            for w in range(4):
                ind=self.rollers==w+1
                if not ind.any():continue
                delta=self.axes@(self.rig[i+1,w]-self.rig[i-1,w])*(.5*self.f/self.dist)
                dx[ind]+=delta[0]
                dy[ind]-=delta[1]
            dx,dy=[np.clip(flow*.148,-2.8,2.8) for flow in (dx,dy)]
            def sample(u):
                return cv2.remap(p,self.x+dx*u,self.y+dy*u,cv2.INTER_LINEAR,borderMode=cv2.BORDER_REPLICATE)
            p=.5*p+.25*(sample(1)+sample(-1))
        return p
    def render(self,k):
        self.k=k
        self.shot,self.frame=lens.pair(k)
        i=self.frame
        self.eye,self.axes,self.width,self.dist,self.angles=lens.camera(k)
        self.ppm=960/self.width
        self.f=self.ppm*self.dist
        self.xy={}
        self.static={}
        self.signal=0.
        S=self.setup
        state=S.pose(i,False)
        self.grad=[cv2.Sobel(S.delta,cv2.CV_32F,x,y,ksize=3,scale=.5) for x,y in ((1,0),(0,1))]
        layers={'skin':self.anatomy('skin',['skin'])}
        for g in MUSCLE:layers[g]=self.anatomy(g,[g])
        for name,q,g in [('spine','spine',['spine','sacrum']),('disk','disk',['disk']),('rib','bone',['ribs','girdle'])]:
            layers[name]=self.anatomy(q,g)
        layers['moving']=self.gear()
        sk=layers['skin']
        scatter=sum(layers[g][:,:,1:4] for g in MUSCLE)
        j,x,_,_,h=self.surface
        wrap=blur(scatter,6)*.08+blur(scatter,16)*.07
        sk[j,x,1:4]+=wrap[j,x]*smooth(1485,1415,h)[:,None]
        rim=cv2.distanceTransform((self.tread==0).astype('uint8'),cv2.DIST_L2,5)
        extent=np.clip(11*self.ppm,14,49)
        j,x=np.where((rim<extent)&(sk[:,:,0]>-1e4))
        r=rim[j,x]
        load=smooth(.6,8.,state['skin'])
        bar=blur((self.tread>0).astype('f'),extent*.52)
        gy,gx=np.gradient(bar)
        facing=clamp(.50+extent*(gx[j,x]-gy[j,x]))
        damp=smooth(extent,0,r)*(.49+.47*load)
        sk[j,x,1:4]*=(1.-.58*damp)[:,None]
        sk[j,x,1:4]+=col([63,148,182],np.exp(-r/(extent*.17))*(.13+.81*load)*(.14+.86*facing))
        sk[j,x,4]=clamp(sk[j,x,4]+.40*damp)
        offset=int(extent*.23)
        shadow=smooth(extent*(1.-.34*load),0,rim[np.maximum(0,j-offset),np.maximum(0,x-offset)])*(.35+.24*load)
        for g in MUSCLE:layers[g][j,x,1:4]*=(1.-shadow[:,None])
        p,order=depth2.resolve(layers,self.bg)
        stats=depth2.audit(i,layers,self.bg,p,order,self.rollers)
        protect=(1-blur((layers['moving'][:,:,0]>-1e4).astype('f'),1.3))[:,:,None]
        p+=(blur(p,1.15)-p)*self.xy['feather']*.88*protect
        p+=self.xy['line']*.77*protect+col([9,24,41],self.xy['outer_glow'])
        p*=self.vignette
        p=self.photo(p,np.maximum(sk[:,:,0],layers['moving'][:,:,0]))
        p=blur(p,.55)
        hot=np.maximum(p-107,0)
        p+=blur(hot,2.7)*.11+blur(hot,12.)*.14+blur(hot,27.)*.09
        p=np.minimum(p,218)+37*(1-np.exp(-np.maximum(p-218,0)/37))
        assert np.isfinite(p).all()
        bgr=np.clip(p[:,:,::-1]+.5,0,255).astype('uint8')
        stats.update(plate=k,frame=i,shot=self.shot,wake=float(self.signal),skin=state['skin'],muscle=state['muscle'],
                     visible=[int((self.tread==a).sum()) for a in range(1,5)],fov=float(np.rad2deg(2*np.arctan(self.width/2/self.dist))))
        return bgr,stats
def qc(run,frames):
    s=Setup()
    sc=Film(s)
    tiles=[]
    for i in frames:
        im,r=sc.render(i)
        print(i,r['visible'],round(r['skin'],2),flush=True)
        cv2.imwrite(str(WORK/f'qc{i:03}.png'),im)
        tiles.append(cv2.resize(im,(496,279),interpolation=cv2.INTER_AREA))
    while len(tiles)%3:tiles.append(tiles[-1])
    cv2.imwrite(str(OUT/f'relax_v3_look_{run}.jpg'),np.vstack([np.hstack(tiles[j:j+3]) for j in range(0,len(tiles),3)]),[cv2.IMWRITE_JPEG_QUALITY,96])
if __name__=='__main__':qc(sys.argv[1],[int(i) for i in sys.argv[2:]] or lens.SAMPLES)
