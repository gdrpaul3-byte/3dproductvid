"""Locked 3D views. All distances in original atlas mm, with linear depth ordering."""
from base import *
from pathway import *
import lens,depth2,optics4
from compose import normals,norm,blur,clamp,smooth,col,rgb,draw
from preview4 import View,empty,plate
cv2.setNumThreads(2)
def cached(s,ghost=False):
    a=cv2.imread(str(WORK/'plates4'/f'f{s.key:03d}.png'),-1)
    assert a is not None and a.shape==(540,960,4)
    return a
optics4.read_plate=cached
def plane(buf):
    j,i=np.where(buf[:,:,0]>-1.e4)
    z,nx,ny,nz,x,y,h,d=buf[j,i].T
    s=np.where(nz<0,-1.,1.).astype('f')
    return j,i,z,nx*s,ny*s,nz*s,x,y,h,d
def glow(h,xx,i):
    if i<480:return 0.
    t=(i-480)/60.
    reach=1060+430*smooth(0,1.19,t)
    front=h-reach+9*np.cos(.115*xx+.03*h)
    s=smooth(.15,.50,t)*smooth(1.25,.95,t)
    return (np.exp(-.5*(front/74)**2)+.45*np.exp(-.5*((front+90)/140)**2))*s
def contact(x,h,c):
    a=abs(x)
    dx=a-abs(c[0,0])
    dh=h-c[0,2]
    dx1=a-abs(c[1,0])
    dh1=h-c[1,2]
    upper=(h>(c[0,2]+c[1,2])*.5)
    dx=np.where(upper,dx,dx1)
    dh=np.where(upper,dh,dh1)
    return dx,dh,np.sqrt(dx**2+dh**2)
class Studio(View):
    def __init__(self,setup):
        super().__init__(setup,'back')
        self.last=None
        self.xx,self.yy=np.meshgrid(np.arange(960,dtype='f'),np.arange(540,dtype='f'))
        self.cam_cache={}
    def prepare(self,k):
        j,i=lens.pair(k)
        self.frame=i;self.key=k;self.c=self.setup.seq[i][1]
        self.shot=j
        self.power=load(i)
        self.lift=settle(i)
        self.side=j in (2,5)
        self.eye,self.axes,self.width,self.dist,self.angles=lens.camera(k)
        self.ppm=960/self.width;self.f=self.ppm*self.dist
        if self.last==j:return
        self.last=j
        self.static={}
        u=(self.xx-480)/480.;v=(self.yy-270)/270.
        self.bg=np.ascontiguousarray(rgb(6,9,26)
            +col([17,23,49],np.exp(-1.1*(u-.38)**2-1.32*(v+.54)**2))
            +col([9,14,30],np.exp(-2.5*(u+.53)**2-.85*(v-.2)**2)))
        self.vignette=(1.-.38*smooth(.53,2.15,u*u+.87*v*v))[:,:,None]
        for g,groups in [('spine',['spine','sacrum']),('disk',['disk']),('rib',['ribs','girdle'])]:
            self.static[g]=self.bone(g,groups)
        self.central=blur(self.static['spine'][:,:,4],1.18)
        self.spineedge=blur(self.central,9)
    def buffer(self,groups,element=False):
        buf=np.zeros((540,960,8),'f');buf[:,:,0]=-1.e5
        for a,(e,p) in enumerate(self.parts.items()):
            if p['kind'] not in groups:continue
            v,f=p['v'],p['f']
            if 'n4' not in p:
                p['rest4']=p.get('rest4',v)
                p['n4']=normals(p['rest4'],f,4 if p['kind']=='skin' else 2)
                p.setdefault('d',np.zeros(len(v),'f'))
            n=p['n4']
            if e in self.setup.motion:
                ix,pos,atten,*_=self.setup.motion[e]
                moved=abs(p['d'][ix])>.0001
                if moved.any():
                    if 'xp' not in p:
                        p['xp']=np.rint((pos[:,0]+160)*4).astype('i')
                        p['zp']=np.rint((pos[:,2]-750)*4).astype('i')
                    j=ix[moved]
                    xx,zz=p['xp'][moved],p['zp'][moved]
                    n=n.copy()
                    w=atten[moved]
                    n[j,0]+=n[j,1]*self.grad[0][zz,xx]*w
                    n[j,2]+=n[j,1]*self.grad[1][zz,xx]*w
                    n[j]=norm(n[j])
            code=np.full(len(v),a+1,'f') if element else p['d']
            draw(buf,np.column_stack([self.project(v),n@self.axes.T,p['rest4'],code]),f)
        return buf
    def bone(self,g,groups):
        buf=self.buffer(groups,True)
        j,i,z,nx,ny,nz,x,y,h,code=plane(buf)
        if not len(j):return empty()
        face=clamp(.57-.46*nx+.43*ny+.18*nz)
        edge=clamp(1-nz)**1.6
        s=np.rint(buf[:,:,7]).astype('f')
        jumps=np.abs(cv2.dilate(s,np.ones((3,3),'uint8'))-cv2.erode(s,np.ones((3,3),'uint8')))>0
        joint=blur(jumps.astype('f'),.68)[j,i]
        rim=1.-blur((s>0).astype('f'),1.8)[j,i]
        ao=0.
        for n in range(12):
            r=self.ppm*(1.7+(n%4)*1.8)
            t=buf[np.clip(j+round(r*np.sin(n*2.4)),0,539),np.clip(i+round(r*np.cos(n*2.4)),0,959),0]-z
            ao+=smooth(.65,5,t)*smooth(32,25,t)/12
        if g=='spine':
            l=(.37+.64*face+.17*edge+.24*rim)*(1.-.83*ao)
            c=col([232,236,245],l)+col([12,18,24],.73+edge)
            c*=(1.-.53*joint)[:,None]
            a=clamp(.965+.04*edge-.11*joint)
            # The cutaway opens over the spinous processes. Fade the deep,
            # lateral transverse processes gently through the columns.
            if not self.side:
                a*=1.-.87*smooth(13,32,abs(x))
            else:
                a*=.97-.21*smooth(12,35,abs(x))
        elif g=='disk':
            c=col([137,169,233],(.42+.43*face+.31*edge)*(1.-.32*joint))
            a=.73+.14*edge
        else:
            c=col([151,171,212],(.41+.44*face+.32*edge)*(1.-.61*ao))
            a=(.414+.073*edge)*smooth(1477,1410,h)
            if self.side:a*=.7*smooth(-183,-38,y)
            if self.shot in (3,8):a*=.75
            a*=smooth(240,139,abs(x))
        out=plate(z,j,i,c,a)
        out[:,:,1:]+= (blur(out[:,:,1:],.62)-out[:,:,1:])*.34
        out[out[:,:,0]<-1.e4,1:]=0.
        return out
    def fibres(self,g):
        buf=self.buffer([g])
        j,i,z,nx,ny,nz,x,y,h,d=plane(buf)
        if not len(j):return empty()
        ax=abs(x)
        jaw=np.where(x>=0,*self.power).astype('f')
        dx,dh,r=contact(x,h,self.c)
        reach=smooth(89.,17.,r)
        load0=reach*jaw
        clear=smooth(0,1,1.-load0)
        wash=glow(h,ax,self.frame)
        end=smooth(484,529,self.frame)
        # Pearl filaments share one base colour. The fine tangent variation
        # modulates bump and a faint specular return, not the albedo.
        if g=='erector':strand=ax+.12*y-.071*(h-1210)-3.5*np.sin(.014*(h-1100))
        else:strand=.71*ax-.59*(h-1200)+.0016*(h-1215)**2-.00073*ax*ax+.08*y
        strand-=end*3.2*smooth(4,80,ax)*smooth(1060,1190,h)
        strand+=load0*3.7*dx/27.*np.exp(-.5*((r-26)/17)**2)
        q=2.04*strand+.62*np.sin(.28*strand+.046*h)+.34*np.sin(.064*h)
        fibre=.56*np.sin(q)+.29*np.sin(q*1.46+.4)+.15*np.sin(.63*q)
        key=clamp(.47-.36*nx+.48*ny+.33*nz)
        fres=clamp(1.-nz)**2.4
        lobe=clamp(.33*nx+.43*ny+.81*nz+.045*fibre)**12
        a=(.77 if g=='erector' else .45)*(.85+.15*key+.14*fres)
        a*=smooth(-90,-28,y)*smooth(965,1105,h)*smooth(1470,1415,h)
        a*=smooth(1.,13.,ax)*smooth(.95,.07,self.central[j,i])
        a*=1.-.18*end
        c=col([181,184,213],(.41+.47*key+.11*clear)*(1.-.24*load0))
        c+=col([49,59,68],smooth(11,36,ax)*smooth(95,43,ax)*(.73+.27*key))
        c+=col([197,218,246],.235*fres+.18*lobe+.046*fibre)
        c+=col([41,49,54],end*.79+smooth(.2,2.5,-d)*.77)
        c+=col([31,48,61],wash*(.85+.15*fibre))
        out=plate(z,j,i,c,clamp(a))
        soft=blur(out[:,:,1:],3.1)
        fac=.22+.65*smooth(.49,.06,soft[j,i,3])
        out[j,i,1:]+=(soft[j,i]-out[j,i,1:])*fac[:,None]
        return out
    def glass(self):
        buf=self.buffer(['skin'])
        j,i,z,nx,ny,nz,x,y,h,d=plane(buf)
        az=abs(x)
        solid=(buf[:,:,0]>-1.e4).astype('f')
        outside=1-solid
        self.halo=blur(solid,12.)*outside
        self.contour=blur(solid,1.65)
        key=clamp(.49-.52*nx+.52*ny+.16*nz)
        outer=smooth(68,172,az)
        head=smooth(1420,1510,h)
        mu=clamp(np.abs(nz+nx*(479.5-i)/self.f+ny*(j-269.5)/self.f))
        fres=(1-mu)**2.9
        rim=clamp((1.-self.contour[j,i])*2.)
        detail=clamp(-.77*nx+.56*ny+.37*nz)**15
        soft=clamp(.56*nx+.48*ny+.62*nz)**13
        dx,dz,r=contact(x,h,self.c)
        load0=np.where(x>0,*self.power).astype('f')
        # Tangential displacement of the surface dots in material space. The
        # radial derivative changes sign either side of the compressed lip.
        advect=load0*(.205*np.exp(-.5*((r-17.)/8.)**2)-.077*np.exp(-.5*((r-36.)/6.)**2))
        px=x-np.sign(x)*dx*advect
        ph=h-dz*advect
        u=(px+.17*y+.00028*px*(ph-1210))/5.18
        v=(ph+.00055*px**2+.044*y)/5.18
        dots=self.filtered_dots(j,i,u,v,mu,1-head*.89)
        directed=clamp(.7-.51*nx+.27*ny)
        wave0=ripple(x,h,self.frame,self.c)*smooth(-75,-18,y)
        self.ring=float(wave0.max())
        active=load0*smooth(60,18,r)
        a=clamp(.108+.245*outer+.44*head+.25*fres+.34*rim+.145*dots+.14*active)
        col0=col([37,49,93],(.65+.39*key+.07*outer)*a)
        col0+=col([142,179,220],.34*fres+.43*rim+.13*detail+.094*soft)
        col0+=col([140,181,236],dots*(.26+.22*key+.43*active))
        col0+=col([139,187,223],wave0*.37)
        col0+=col([41,79,105],glow(h,az,self.frame)*.30)
        col0+=col([78,100,133],smooth(.1,2.,-d)*(.22+.39*directed))
        col0*=1.-.37*smooth(.5,8,d)[:,None]
        # Thin, transparent optical window over the spinous processes.
        retain=1.-.82*self.central[j,i]
        fall=smooth(855,1005,h)
        p=empty()
        p[j,i,0]=z
        p[j,i,1:4]=col0*(retain*fall)[:,None]
        p[j,i,4]=a*retain*fall
        return p
    def section(self):
        # Sagittal sample near the centre of the contact. Each scanline comes
        # from the actual posterior skin envelope, not an animated 2D outline.
        t,_,_,_=lens.pose(self.key)
        S=self.setup
        h=t[2]+(269.5-self.yy[:,0])/self.ppm
        y=t[1]+(self.xx-479.5)/self.ppm
        # A 12mm slice spans the two crown ridges.
        x=np.linspace(45,57,25,dtype='f')
        xx,hh=np.meshgrid(x,h)
        def sample(a):
            return cv2.remap(a,(xx+160)*4,(hh-750)*4,cv2.INTER_LINEAR)
        raw=sample(S.maps['skin'])
        offset=sample(S.delta)
        boundary=np.min(raw-offset,axis=1)-self.lift
        boundary=cv2.GaussianBlur(boundary[:,None],(1,11),0,sigmaY=1.25)[:,0]
        sig=(boundary[:,None]-y)
        slope=np.gradient(boundary)*self.ppm
        # A dim, translucent layer between muscle and skin. Its lattice
        # follows the instantaneous cut and is compressed at the perimeter.
        start=np.mean(raw,axis=1)
        indent=start-boundary-self.lift
        j,i=np.where((sig>-.6/self.ppm)&(sig<195))
        d=sig[j,i]
        ph=h[j]
        exposure=smooth(190,42,d)
        n=slope[j]
        crease=np.exp(-(d/2.4)**2)
        line=np.exp(-(d*self.ppm/1.25)**2)
        X=np.full_like(ph,52.)
        _,dz,r=contact(X,ph,self.c)
        pwr=self.power[0]
        wave0=ripple(X,ph,self.frame,self.c)
        self.ring=float(wave0.max())
        q=(ph-dz*pwr*.13*np.exp(-((r-17)/10)**2))/5.1
        u=d/4.85
        dots=np.exp(-((q-np.round(q))**2+(u-np.round(u))**2)/.023)*np.exp(-d/9.6)
        a=clamp(.146+.51*line+.29*np.exp(-d/14.)+.12*dots)
        C=col([71,96,147],(.56+.26*clamp(.45+n))*a)
        C+=col([172,213,249],.70*line+.22*crease+.56*dots+.36*wave0*np.exp(-d/13))
        C+=col([102,131,169],(.28+.28*clamp(n))*np.exp(-d/20))
        C+=col([83,97,129],np.exp(-((d-9)/8)**2)*(.25+.22*clamp(-n))*(.85+.15*np.sin(.62*ph+.26*d)))
        p=empty()
        p[j,i,0]=-self.dist
        p[j,i,1:4]=C*exposure[:,None]
        p[j,i,4]=a*exposure
        self.halo=blur((sig>=0).astype('f'),9)*(sig<0)
        self.edge=boundary
        self.contour=None
        return p
    def gear(self):
        g=optics4.equipment(self,lens.groups(self.shot))
        m=self.tread>0
        lo=(self.tread==2)|(self.tread==4)
        sub=m&lo
        g[sub,1:4]=(g[sub,1:4]-g[sub,4:5]*rgb(5,4,6))/rgb(1.095,1.08,1.055)
        # Preserve native edge reflections. Restrained, time-independent grade.
        c=g[m,1:4]*rgb(.91,.883,.883)
        if self.side:c*=rgb(.97,.965,1.015)
        if self.shot in (3,8):c*=rgb(.95,.945,.99)
        g[m,1:4]=c
        return g
    def traces(self,colour):
        # Three faint, actual historical profiles, visible only behind today's tyre.
        # Trails terminate on the shot boundary, never mix successive cameras.
        a=lens.cuts[self.shot]
        clear=(self.rollers==0)
        for delay,strength in [(12,.17),(8,.27),(4,.40)]:
            f=self.frame-delay
            if f<a:continue
            buf=np.full((540,960,1),-1.e5,'f')
            S=self.setup
            for g in ('wheel2','wheel3'):
                v=tr.trans(S.mesh[g]['v'],*S.seq[f][0][g])
                draw(buf,self.project(v),S.mesh[g]['f'])
            mask=(buf[:,:,0]>-1.e4).astype('f')
            outline=blur(cv2.dilate(mask,np.ones((3,3),'uint8'))-mask,.92)
            colour+=col([134,125,224],(outline+.11*blur(mask,1.6))*strength*clear)
        return colour
    def render(self,k,reuse=False):
        self.prepare(k)
        i=self.frame
        S=self.setup
        if not reuse:self.state=S.pose(i)
        r=self.state
        self.grad=[cv2.Sobel(S.delta,cv2.CV_32F,x,y,ksize=3,scale=.5) for x,y in ((1,0),(0,1))]
        layers=dict(self.static)
        for g in ['erector','trap']:layers[g]=self.fibres(g)
        sk=layers['skin']=self.section() if self.side else self.glass()
        g=layers['moving']=self.gear()
        # Cast a soft contact shadow at the current depth. No emissive pressure spots.
        tread=(self.tread>0).astype('f')
        dist=cv2.distanceTransform((1.-tread).astype('uint8'),cv2.DIST_L2,5)
        w=np.clip(self.ppm*12.,10.,42.)
        shade=smooth(w,0.,dist)*(.27+.52*max(self.power))*smooth(23,1,approach(i))
        for g0 in ['skin','erector','trap']:
            layers[g0][:,:,1:4]*=1.-shade[:,:,None]
        p,order=depth2.resolve(layers,self.bg)
        stats=depth2.audit(i,layers,self.bg,p,order,self.rollers)
        clear=1.-blur((g[:,:,0]>-1.e4).astype('f'),1.15)
        if self.contour is not None:
            edge=(self.contour-.5)*4.2
            p+=col([149,195,242],np.exp(-(edge/.86)**2)*clear*.68*smooth(.03,.17,self.contour)*smooth(.99,.8,self.contour))
        p+=col([28,45,81],self.halo*clear)
        p+=col([6,9,19],self.spineedge*clear)
        if self.side:p=self.traces(p)
        # Stationary focus interval. All rollers and central vertebrae stay legible.
        z=np.maximum(g[:,:,0],sk[:,:,0])
        z=np.where(self.central>.4,self.static['spine'][:,:,0],z)
        coc=np.abs(-z-self.dist)/self.dist
        dof=blur(smooth(.065,.31,coc)*smooth(1.e4,4.e3,-z),3.6)
        p+=(blur(p,3.05)-p)*(.88*dof)[:,:,None]
        p*=self.vignette
        p=blur(p,.54)
        hot=np.maximum(p-142,0.)
        p+=blur(hot,3.)*.115+blur(hot,14.)*.125
        p=np.minimum(p,218)+37*(1-np.exp(-np.maximum(p-218,0)/37))
        assert np.isfinite(p).all()
        bgr=np.clip(p[:,:,::-1]+.5,0,255).astype('uint8')
        stats.update(frame=i,plate=k,view=self.shot,skin=r['skin'],rise=r['rise'],pulse=self.ring,
                     tread=[int((self.tread==k).sum()) for k in range(1,5)])
        return bgr,stats
def split(a,b):
    out=np.hstack((a[:,240:720],b[:,240:720]))
    out[:,479:481]=[55,42,33]
    return out
def qc(name,ids):
    S=Setup()
    view=Studio(S)
    aux=Studio(S)
    tiles=[]
    for k in ids:
        if k>=600:continue
        im,data=view.render(k)
        if lens.shot(k)==5:im=split(im,aux.render(k+300)[0])
        cv2.imwrite(str(WORK/f'qc{k:03d}.png'),im)
        print(k,data['tread'],round(data['skin'],2),flush=True)
        tiles.append(cv2.resize(im,(460,259),interpolation=cv2.INTER_AREA))
    while len(tiles)%4:tiles.append(tiles[-1])
    cv2.imwrite(str(OUT/f'relax_v4_look_{name}.jpg'),np.vstack([np.hstack(tiles[i:i+4]) for i in range(0,len(tiles),4)]),[cv2.IMWRITE_JPEG_QUALITY,96])
if __name__=='__main__':qc(sys.argv[1],list(map(int,sys.argv[2:])) or lens.SAMPLES)
