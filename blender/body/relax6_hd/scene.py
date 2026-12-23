"""Locked 3D views. All distances in original atlas mm, with linear depth ordering."""
from base import *
from pathway import *
import lens,depth_hd as depth2,optics_hd as optics4,section
from compose import normals,norm,clamp,smooth,col,rgb,draw
from screen import View,empty,plate,blur
from base import S as PX
cv2.setNumThreads(2)
def cached(s,ghost=False):
    a=cv2.imread(str(WORK/'plates6'/f'f{s.key:03d}.png'),-1)
    assert a is not None and a.shape==(H,W,4)
    return a
optics4.read_plate=cached
def plane(buf):
    j,i=np.where(buf[:,:,0]>-1.e4)
    z,nx,ny,nz,x,y,h,d=buf[j,i].T
    s=np.where(nz<0,-1.,1.).astype('f')
    return j,i,z,nx*s,ny*s,nz*s,x,y,h,d
def glow(h,xx,i):
    # The same release propagates along a bundle of slightly offset filaments.
    # No change at all to lighting or fibre phase on the last 15 exposures.
    if i<525 or i>=585:return 0.
    u=(i-525)/60.
    front=h-(1130.+357.*smooth(.05,.93,u))+13*np.sin(.21*xx+.029*h)+4*np.cos(.62*xx-.08*h)
    fade=smooth(0.,.23,u)*smooth(1.,.76,u)
    return fade*(np.exp(-.5*(front/43.)**2)+.24*np.exp(-.5*((front+57.)/72.)**2))
def contact(x,h,c):
    idx=np.where(x>=0,2,0)+np.where(h>(c[0,2]+c[1,2])*.5,0,1)
    dx=abs(x)-np.abs(c[idx,0])
    dh=h-c[idx,2]
    return dx,dh,np.hypot(dx,dh),idx
class Studio(View):
    def __init__(self,setup):
        super().__init__(setup,'back')
        self.last=None
        self.xx,self.yy=np.meshgrid(np.arange(W,dtype='f'),np.arange(H,dtype='f'))
        self.cam_cache={}
    def prepare(self,k):
        j,i=lens.pair(k)
        self.frame=i;self.key=k;self.c=self.setup.seq[i][1]
        self.shot=j
        self.power=load(i)
        self.lift=settle(i)
        self.side=j in (2,5)
        self.eye,self.axes,self.width,self.dist,self.angles=lens.camera(k)
        self.ppm=W/self.width;self.f=self.ppm*self.dist
        if self.last==j:return
        self.last=j
        self.static={}
        u=(self.xx+.5-PX*.5-W/2)/(W/2);v=(self.yy+.5-PX*.5-H/2)/(H/2)
        self.bg=np.ascontiguousarray(rgb(6,9,26)
            +col([17,23,49],np.exp(-1.1*(u-.38)**2-1.32*(v+.54)**2))
            +col([9,14,30],np.exp(-2.5*(u+.53)**2-.85*(v-.2)**2)))
        self.vignette=(1.-.38*smooth(.53,2.15,u*u+.87*v*v))[:,:,None]
        for g,groups in [('spine',['spine','sacrum']),('disk',['disk']),('rib',['ribs','girdle'])]:
            self.static[g]=self.bone(g,groups)
        self.central=blur(self.static['spine'][:,:,4],1.18)
        self.spineedge=blur(self.central,9)
    def buffer(self,groups,element=False):
        buf=np.zeros((H,W,8),'f');buf[:,:,0]=-1.e5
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
        jumps=np.abs(cv2.dilate(s,np.ones((2*PX+1,2*PX+1),'uint8'))-cv2.erode(s,np.ones((2*PX+1,2*PX+1),'uint8')))>0
        joint=blur(jumps.astype('f'),.68)[j,i]
        rim=1.-blur((s>0).astype('f'),1.8)[j,i]
        ao=0.
        for n in range(12):
            r=self.ppm*(1.7+(n%4)*1.8)
            t=buf[np.clip(j+round(r*np.sin(n*2.4)),0,H-1),np.clip(i+round(r*np.cos(n*2.4)),0,W-1),0]-z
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
        if self.shot==5:
            # Keep the cut surface continuous at the cropped upper-left corner.
            a*=smooth(79.,112.,(j+.5)/PX-.5)
        out=plate(z,j,i,c,a)
        out[:,:,1:]+= (blur(out[:,:,1:],.62)-out[:,:,1:])*.34
        out[out[:,:,0]<-1.e4,1:]=0.
        return out
    def fibres(self,g):
        buf=self.buffer([g])
        j,i,z,nx,ny,nz,x,y,h,d=plane(buf)
        if not len(j):return empty()
        ax=abs(x)
        dx,dh,r,idx=contact(x,h,self.c)
        jaw=power(self.frame)[idx].astype('f')
        reach=smooth(89.,17.,r)
        load0=reach*jaw
        clear=smooth(0,1,1.-load0)
        wash=glow(h,ax,self.frame)
        end=smooth(534,582,self.frame)
        # Pearl filaments share one base colour. The fine tangent variation
        # modulates bump and a faint specular return, not the albedo.
        if g=='erector':strand=ax+.12*y-.071*(h-1210)-3.5*np.sin(.014*(h-1100))
        else:strand=.71*ax-.59*(h-1200)+.0016*(h-1215)**2-.00073*ax*ax+.08*y
        # Broaden the local material coordinate period about one fixed fibre.
        anchor=26. if g=='erector' else -25.
        strand=anchor+(strand-anchor)/(1.+.14*end)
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
        c+=col([41,49,54],end*.55+smooth(.2,4.,-d)*.49)
        if g=='erector':
            squeeze=jaw*smooth(42,8,abs(dh))*smooth(4.,12.,ax)*smooth(36.,16.,ax)
            c+=col([30,32,42],squeeze)
            a=clamp(a+.14*squeeze)
        if self.shot==8:
            # Keep the original ridges in the middle of the tone curve. Vary
            # the silk specular return along the same material-space strands.
            c*=.65+.11*end
            c+=col([33,32,42],fibre*(.69+.31*end))
            c+=col([103,94,134],wash*(.67+.27*fibre+.06*np.cos(.5*q)))
        if self.shot==6:
            # Secondary slips of the erector and the trapezius end near the
            # ribs. Fade the optical cut gradually without altering topology.
            a*=smooth(81.,52.,ax)
            a*=.40+.60*smooth(.0,.24,nz)
        c+=col([35,40,45],wash*(.84+.16*fibre))
        out=plate(z,j,i,c,clamp(a))
        soft=blur(out[:,:,1:],3.1)
        fac=.22+.65*smooth(.49,.06,soft[j,i,3])
        if self.shot==6:
            gate=blur((buf[:,:,0]>-1.e4).astype('f'),4.6)[j,i]
            out[j,i,1:]*=smooth(.34,.91,gate[:,None])
            fac=.25+.60*smooth(.8,.08,soft[j,i,3])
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
        mu=clamp(np.abs(nz+nx*(CX-i)/self.f+ny*(j-CY)/self.f))
        fres=(1-mu)**2.9
        rim=clamp((1.-self.contour[j,i])*2.)
        detail=clamp(-.77*nx+.56*ny+.37*nz)**15
        soft=clamp(.56*nx+.48*ny+.62*nz)**13
        dx,dz,r,idx=contact(x,h,self.c)
        load0=power(self.frame)[idx].astype('f')
        # Tangential displacement of the surface dots in material space. The
        # radial derivative changes sign either side of the compressed lip.
        lip=r-25.
        advect=.30*load0*lip*np.exp(-.5*(lip/7.6)**2)/np.maximum(r,.01)
        if self.shot==3:
            crest=r-1.3*31.
            advect+=.36*load0*crest*np.exp(-.5*(crest/6.9)**2)/np.maximum(.1,r)
        px=x+np.sign(x)*dx*advect
        ph=h+dz*advect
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
        col0+=col([139,187,223],wave0*(.57 if self.shot in (0,1,9) else .31))
        col0+=col([68,63,89],glow(h,az,self.frame)*.19*smooth(95,51,az))
        col0+=col([78,100,133],smooth(.1,4.6,-d)*(.15+.26*directed))
        col0*=1.-.37*smooth(.5,8,d)[:,None]
        if self.shot==3:
            # Give the real 1.30 R lip a grazing return and a narrow shadow
            # on its recessed side. Avoid an emissive halo around the roller.
            self.lip_ao=np.zeros((H,W),'f')
            self.lip_ao[j,i]=load0*np.exp(-.5*((crest+4.7)/5.7)**2)
            rimlit=load0*np.exp(-.5*((crest-1.2)/4.5)**2)*smooth(.2,3.6,-d)
            col0+=col([98,120,155],rimlit*(.34+.32*dots)*(.43+.57*directed))
        if self.shot==7:
            col0+=col([74,88,115],smooth(1.,8.,-d)*(.41+.53*directed))
            col0*=1.-.30*smooth(4.,21.,d)[:,None]
        # Thin, transparent optical window over the spinous processes.
        retain=1.-.82*self.central[j,i]
        fall=smooth(855,1005,h)
        p=empty()
        p[j,i,0]=z
        p[j,i,1:4]=col0*(retain*fall)[:,None]
        p[j,i,4]=a*retain*fall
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
        clear=(self.rollers==0)&(self.xx>self.edge[:,None])
        for delay,strength in [(12,.25),(8,.34),(4,.45)]:
            f=self.frame-delay
            if f<a:continue
            buf=np.full((H,W,1),-1.e5,'f')
            S=self.setup
            for g in ('wheel2','wheel3'):
                v=tr.trans(S.mesh[g]['v'],*S.seq[f][0][g])
                draw(buf,self.project(v),S.mesh[g]['f'])
            mask=(buf[:,:,0]>-1.e4).astype('f')
            outline=blur(cv2.dilate(mask,np.ones((2*PX+1,2*PX+1),'uint8'))-mask,.92)
            weight=clamp(outline*2.55+.062*blur(mask,1.6))*strength*clear
            colour+=(rgb(152,145,228)-colour)*weight[:,:,None]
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
        g=self.gear()
        sk=layers['skin']=section.cross(self) if self.side else self.glass()
        layers['moving']=g
        if self.side:
            outside=self.xx>self.edge[:,None]
            for k0 in ('trap','erector'):
                layers[k0][outside,1:]=0.
                layers[k0][outside,0]=-1.e5
            assert not np.any((self.rollers>0)&(sk[:,:,0]>-1.e4))
        # Cast a soft contact shadow at the current depth. No emissive pressure spots.
        tread=(self.tread>0).astype('f')
        dist=cv2.distanceTransform((1.-tread).astype('uint8'),cv2.DIST_L2,5)
        w=np.clip(self.ppm*12.,10.*PX,42.*PX)
        level=max(self.power)
        if self.shot in (4,7):
            # Do not darken the resting side when the other arm squeezes.
            pos=self.project(self.c)
            L,R=self.power
            if self.shot==4:
                split_x=.5*(pos[0,0]+pos[2,0])
                mix=smooth(split_x-18.*PX,split_x+18.*PX,self.xx)
                level=(1.-mix)*L+mix*R
            else:
                split_y=.5*(pos[0,1]+pos[1,1])
                mix=smooth(split_y-22.*PX,split_y+22.*PX,self.yy)
                level=(1.-mix)*power(i)[0]+mix*power(i)[1]
        shade=smooth(w,0.,dist)*(.24+.55*level)*smooth(23,1,approach(i))
        if self.side:shade*=.20
        if self.shot==3:
            shade=clamp(shade*1.16*1.25)
            shade=1.-(1.-shade)*(1.-.25*blur(self.lip_ao,2.1))
        if self.shot==7:shade*=1.12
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
        if self.shot==8:
            # A fixed soft knee keeps the brightest wash below display Y'=205.
            y=.2126*p[:,:,0]+.7152*p[:,:,1]+.0722*p[:,:,2]
            out=np.minimum(y,161.)+44.*(1.-np.exp(-np.maximum(0.,y-161.)/44.))
            p*=(out/np.maximum(.1,y))[:,:,None]
        if self.side:
            stats.update(cut_gap=self.cut_gap,cut_adjust=self.cut_adjust,profile_turns=self.profile_turns,
                         profile_curve=self.profile_curve,edge_x=self.profile)
        if self.shot==6:stats['axilla_edges']=int(np.count_nonzero((self.contour[390*PX:,:200*PX]>.02)&(self.contour[390*PX:,:200*PX]<.98)))
        assert np.isfinite(p).all()
        bgr=np.clip(p[:,:,::-1]+.5,0,255).astype('uint8')
        stats.update(frame=i,plate=k,view=self.shot,skin=r['skin'],rise=r['rise'],pulse=self.ring,
                     tread=[int((self.tread==k).sum()) for k in range(1,5)])
        return bgr,stats
def split(a,b):
    out=np.hstack((a[:,240*PX:720*PX],b[:,240*PX:720*PX]))
    out[:,479*PX:481*PX]=.55*out[:,479*PX:481*PX]+.45*np.array([235,222,203])
    return out
def qc(name,ids):
    S=Setup()
    view=Studio(S)
    aux=Studio(S)
    tiles=[]
    for k in ids:
        if k>=600:continue
        im,data=view.render(k)
        if lens.shot(k)==5:im=split(im,aux.render(lens.keys(k)[1])[0])
        cv2.imwrite(str(WORK/f'qc{k:03d}.png'),im)
        print(k,data['tread'],round(data['skin'],2),'turns',data.get('profile_turns'),data.get('profile_curve'),'axilla',data.get('axilla_edges'),flush=True)
        tiles.append(cv2.resize(im,(460,259),interpolation=cv2.INTER_AREA))
    while len(tiles)%4:tiles.append(np.zeros_like(tiles[0]))
    cv2.imwrite(str(OUT/f'relax_v6_1080_look_{name}.jpg'),np.vstack([np.hstack(tiles[i:i+4]) for i in range(0,len(tiles),4)]),[cv2.IMWRITE_JPEG_QUALITY,96])
if __name__=='__main__':qc(sys.argv[1],list(map(int,sys.argv[2:])) or lens.SAMPLES)
