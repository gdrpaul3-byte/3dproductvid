"""Fixed posterior view. Keep the actual scalp, neck and both acromial contours."""
from base import *
from image import *
import image as previous
import optics4
from compose import Scene
from preview4 import View

class Insert(previous.Insert):
    def __init__(self,setup):
        super().__init__(setup)
        self.u=(self.i.astype('f')-478.)/480
        self.v=(self.j.astype('f')-252.)/270
        u,v=self.u,self.v
        self.bg=np.ascontiguousarray(rgb(2.1,4.1,9.5)
            +col([8,21,34],np.exp(-((u+.36)*2.19)**2-((v+.42)*1.44)**2))
            +col([6,10,17],np.exp(-((u-.37)*2.52)**2-((v+.14)*1.32)**2))
            +col([3,6,10],np.exp(-((u+v*.32+.25)*2.35)**2-(v*.76)**2)))
        self.vignette=(1-.47*smooth(.62,1.69,u**2+.59*v**2))[:,:,None]
        self.xy={}
        self.light={}
    def skin(self,buf,j,i,m,nx,ny,nz,mu,xx,yy,h,d):
        # Fresnel and reflections from two elongated studio sources. Shoulder,
        # ear and neck creases come from mesh normals and actual depth jumps.
        fall=smooth(940,1080,h)
        cranium=smooth(1410,1495,h)
        outer=smooth(66,155,abs(xx))
        facing=1-mu
        fres=.041+.959*facing**3.5
        p=.52-.51*nx+.51*ny+.15*nz
        key=clamp(p)
        broad=clamp(-.66*nx+.56*ny+.50*nz)**8
        edge=clamp(.73*nx+.67*ny+.13*nz)**9
        card=np.exp(-((nx+.7-.26*ny)/.17)**2-((ny-.57)/.48)**2)
        card2=np.exp(-((nx-.81+.18*ny)/.115)**2-((ny-.11)/.71)**2)
        lobe=clamp(-nx*.08+.93*ny+.36*nz)**16
        silver=clamp(.49*nx+.72*ny+.492*nz)**23
        solid=buf[:,:,0]>-1e4
        if 'outer' not in self.xy:
            mask=solid.astype('f')
            self.xy['outer']=1-blur(mask,2.9)
            # Discontinuities between the two arms, torso and contours of the neck.
            self.xy['narrow']=1-blur(mask,1.33)
            # Estimate subpixel contour from a local plane fitted to the coverage,
            # not from unfiltered boundary pixels on the low-resolution atlas.
            coverage=blur(mask,1.65)
            pixel=(coverage-.5)*4.42
            dy,dx=np.gradient(coverage)
            direction=clamp(.56+1.16*dx+1.26*dy)
            tint=col([122,192,227],.42+.58*direction)
            self.xy['line']=tint*np.exp(-((pixel/.84)**2))[:,:,None]
            self.xy['line']*=smooth(.03,.25,coverage)[:,:,None]*smooth(.99,.77,coverage)[:,:,None]
            self.xy['feather']=np.exp(-(pixel/1.17)**2)[:,:,None]
            self.xy['outer_glow']=blur(mask,13.)*(1-mask)
            self.xy['glass']=np.exp(-((blur(mask,5.3)-.854)/.083)**2)*mask
            self.xy['head_box']=[int(k) for k in cv2.boundingRect((buf[:,:,6]>1430).astype('uint8'))]
            z=buf[:,:,0]
            ahead=np.maximum(0,cv2.dilate(z,np.ones((7,7),'uint8'))-z)
            self.xy['ao']=blur(smooth(14,56,ahead)*mask,4.7)
        rise=self.xy['outer'][j,i]
        trace=self.xy['narrow'][j,i]
        shadow=self.xy['ao'][j,i]
        shade=(.53+.56*key+.18*nz)*(1-.68*shadow)
        density=.155+.22*outer+.35*cranium+.09*key+.24*fres+.36*rise
        # Mute dotted coverage on the skull to keep the head recognisable at phone size.
        u=(xx+.00029*xx*(h-1200)+.22*yy)/6.15
        v=(h+.00056*xx**2+.047*yy)/6.15
        dots=self.filtered_dots(j,i,u,v,mu,fall)*(1-.90*cranium)
        self.dot.fill(0)
        self.dot[j,i]=dots
        alpha=clamp(density+.15*dots)
        c=col([26,56,86],shade)+col([29,53,72],facing**2)
        c+=col([5,11,16],key*(.25+.7*outer))
        c*=alpha[:,None]
        c+=col([36,74,95],fres*(.41+.59*key))
        c+=col([97,161,206],(.27*card+.24*card2+.215*broad+.24*edge+.30*lobe+.17*silver)*(1-.53*shadow))
        c+=col([148,209,237],(.14*rise+.09*trace)*(.45+.4*key))
        c+=col([107,167,192],self.xy['glass'][j,i]*(.036+.18*card+.062*edge+.07*key**3))
        c+=col([105,185,222],(.065+.13*outer)*card2)
        c+=col([100,172,218],dots*(.105+.185*key))
        c+=col([37,122,158],.42*self.wake(xx,h,'skin')*smooth(1480,1380,h))
        c+=col([41,98,122],.52*smooth(.3,6.,d))
        c+=col([72,108,128],clamp(.88*nx+.42*ny+.22*nz)**28*.25*outer)
        self.skin_h=h
        self.surface=(j,i,xx,yy,h)
        ret=empty()
        ret[j,i,0]=m
        ret[j,i,1:4]=c*fall[:,None]
        ret[j,i,4]=alpha*fall
        return ret
    def anatomy(self,k,groups):
        if k not in MUSCLE and k!='skin':
            if k not in self.static:
                p=View.anatomy(self,k,groups)
                p[:,:,1:]*={'spine':.24,'disk':.17,'bone':.19}[k]
                if k=='disk':p[:,:,1:4]*=rgb(.72,.89,1.18)
                # Fade the top cervical cross sections before they enter the skull.
                Y,X=np.where(p[:,:,0]>-1.e4)
                H=self.eye[2]+p[Y,X,0]*(self.axes[2,2]-(X-479.5)*self.axes[0,2]/self.f+(Y-269.5)*self.axes[1,2]/self.f)
                p[Y,X,1:]*=smooth(1460,1400,H)[:,None]
                self.static[k]=p
            return self.static[k]
        buf=self.buffer(groups)
        j,i=np.where(buf[:,:,0]>-1e4)
        z,nx,ny,nz,x,y,h,d=buf[j,i].T
        if not len(i):return empty()
        rayx=((479.5-i)/self.f).astype('f')
        rayy=((j-269.5)/self.f).astype('f')
        cos=(nx*rayx+ny*rayy+nz)/np.sqrt(1+rayx**2+rayy**2)
        sign=np.where(cos<0,-1,1).astype('f')
        nx,ny,nz=nx*sign,ny*sign,nz*sign
        mu=clamp(abs(cos))
        if k=='skin':
            return self.skin(buf,j,i,z,nx,ny,nz,mu,x,y,h,d)
        g=MUSCLE.index(k)
        key=clamp(.42-.39*nx+.39*ny+.30*nz)
        edge=(1-mu)**2.2
        highlight=clamp(.35*nx+.57*ny+.743*nz)**12+.69*clamp(-.68*nx+.54*ny+.50*nz)**11
        # Cool light advances proximally in coordinates fixed to the original muscles.
        wake=self.wake(x,h,k)*smooth(1490,1410,h)
        ax=abs(x)
        if g==0:
            uv=ax-4.2*np.sin((h-1140)*.015)-.067*(h-1220)+.185*y
        elif g==1:
            uv=.49*ax-.81*(h-1200)+.22*y+.00155*(h-1220)**2-.0011*ax**2
        else:uv=.57*ax+.68*(h-1220)+.13*y
        strand=1.24*uv+.76*np.sin(.165*uv+.026*h)+.39*np.sin(.061*h)+.21*np.cos(.24*ax-.061*h)
        detail=.68*np.sin(strand)+.36*np.sin(.547*strand+.2)+.29*np.sin(strand*1.43)
        silk=clamp(.53+.47*np.sin(strand+.62*np.sin(.12*uv)))**5
        tone=[(193,150,124),(211,167,141),(185,152,133)][g]
        a=[.74,.60,.49][g]*(.77+.18*key+.13*edge)*smooth(-92,-37,y)
        a*=smooth(1001,1150,h)*smooth(1467,1416,h)
        c=col(tone,(.37+.54*key)*(.90+.131*detail))
        c+=col([74,72,76],.24*edge+.32*highlight+.265*silk)
        c-=col([19,18,17],smooth(.02,3.6,d))
        w=wake*(1.,.72,.57)[g]*(.78+.52*silk+.20*np.sin(.62*strand))
        c=c*(1-clamp(w)[:,None]*rgb(.31,.20,.16))+col([64,177,231],w)
        if g==0:self.signal=float(w.sum())
        q=plate(z,j,i,c,a)
        soft=blur(q[:,:,1:],3.15)
        amount=.78*smooth(.51,.13,soft[j,i,3])+.085
        q[j,i,1:]+=amount[:,None]*(soft[j,i]-q[j,i,1:])
        # Ease the exit of the transparent layer, especially the tiny spurs
        # at its lateral edge. Never extend the geometry outside original faces.
        q[j,i,1:]*=(.53+.47*smooth(.07,.35,soft[j,i,3]))[:,None]
        return q
    def gear(self):
        p=super().gear()
        m=self.tread>0
        p[m,1:4]*=rgb(.977,.935,1.002)
        return p
    def render(self,i):
        self.frame=i
        S=self.setup
        state=S.pose(i,False)
        self.grad=[cv2.Sobel(S.delta,cv2.CV_32F,x,y,ksize=3,scale=.5) for x,y in ((1,0),(0,1))]
        layers={'skin':self.anatomy('skin',['skin'])}
        for k in MUSCLE:layers[k]=self.anatomy(k,[k])
        layers['spine']=self.anatomy('spine',['spine','sacrum'])
        layers['disk']=self.anatomy('disk',['disk'])
        layers['rib']=self.anatomy('bone',['ribs','girdle'])
        layers['moving']=self.gear()
        sk=layers['skin']
        j,x,xx,yy,h=self.surface
        # Light wrap follows the skin. Underlying volumes stay unmodified.
        scatter=sum(layers[k][:,:,1:4] for k in MUSCLE)
        wrap=blur(scatter,6)*.08+blur(scatter,16)*.07
        sk[j,x,1:4]+=wrap[j,x]*smooth(1485,1415,h)[:,None]
        # Ambient occlusion and grazing reflections around the four contact patches.
        rim=cv2.distanceTransform((self.tread==0).astype('uint8'),cv2.DIST_L2,3)
        j,x=np.where((rim<17)&(sk[:,:,0]>-1e4))
        r=rim[j,x]
        load=smooth(.15,7.65,state['skin'])
        bar=blur((self.tread>0).astype('f'),8)
        gy,gx=np.gradient(bar)
        facing=clamp(.57+13*gx[j,x]-13*gy[j,x])
        sk[j,x,1:4]*=(1.-.62*smooth(14,0,r)*(.53+.44*load))[:,None]
        sk[j,x,1:4]+=col([68,162,188],np.exp(-r/2.5)*(.08+.88*load)*(.15+.85*facing))
        sk[j,x,4]=clamp(sk[j,x,4]+smooth(14,0,r)*(.19+.34*load))
        # The falloff of the projected contact shadow is wider at rest. It
        # tightens against the surface in the direction opposite the key light.
        yy0=np.clip(j-3,0,539)
        xx0=np.clip(x-3,0,959)
        shadow=smooth(15.-load*5,0,rim[yy0,xx0])*(.31+.18*load)
        for k in MUSCLE:
            layers[k][j,x,1:4]*=(1-shadow[:,None])
        layers['chassis']=self.support()
        layers['chassis'][:,:,1:]*=smooth(0,20,rim)[:,:,None]*.48
        p,order=depth2.resolve(layers,self.bg)
        stats=depth2.audit(i,layers,self.bg,p,order,self.rollers)
        margins=[]
        for key in tr.paths[5:]:
            uv=self.project(S.v[key])[:,:2]
            margins.append(np.minimum(uv.min(0),[959,539]-uv.max(0)).tolist())
        stats.update(frame=i,margins=margins,wake=self.signal,skin=state['skin'],muscle=state['muscle'],
            visible=[int((self.tread==k).sum()) for k in range(1,5)],
            head_box=self.xy['head_box'],fov=float(np.rad2deg(2*np.arctan(self.width/2/self.dist))))
        protect=(1-blur((layers['moving'][:,:,0]>-1e4).astype('f'),1.3))[:,:,None]
        p+=(blur(p,1.15)-p)*self.xy['feather']*.88*protect
        p+=self.xy['line']*.77*protect
        p+=col([9,24,41],self.xy['outer_glow'])
        # Test what is visible in camera space, using the original skin coordinates.
        # Back-of-head, neck and shoulder landmarks deliberately exclude the rollers.
        sy,sx,ax,_,az=self.surface
        clear=layers['moving'][sy,sx,0] < sk[sy,sx,0]
        labels=[az>=1430,(az>1380)&(az<1430)&(abs(ax)<81),
                (ax>120)&(az>1260)&(az<1370),(ax< -120)&(az>1260)&(az<1370)]
        bounds=[]
        for mask in labels:
            m=clear&mask
            bounds.append([int(sx[m].min()),int(sy[m].min()),int(sx[m].max()),int(sy[m].max()),int(m.sum())])
        stats['portrait']=bounds
        # Footprint fraction lying over a real skin fragment, in each wheel's foreground.
        stats['over_back']=[float(np.mean(sk[:,:,0][self.tread==k]>-1e4)) for k in range(1,5)]
        p*=self.vignette
        p=blur(p,.50)
        hot=np.maximum(p-107,0)
        p+=blur(hot,2.7)*.11+blur(hot,12.)*.14+blur(hot,27.)*.09
        p=np.minimum(p,218)+37*(1-np.exp(-np.maximum(p-218,0)/37))
        assert np.isfinite(p).all()
        bgr=np.clip(p[:,:,::-1]+.5,0,255).astype('uint8')
        hsv=cv2.cvtColor(bgr,cv2.COLOR_BGR2HSV)
        hl,sl,vl=cv2.split(hsv)
        visible=(self.tread>0)&(hl>=122)&(hl<=156)&(sl>62)&(vl>95)
        stats['rgb']=bgr[visible].mean(0)[::-1].tolist()
        stats['S']=float(sl[visible].mean())
        return bgr,stats
def qc(run):
    s=Setup()
    imgs=[]
    views={'01':[0,12,14,15,18,21],'02':[24,25,26]}.get(run,[lens.chosen])
    for k in views:
        lens.chosen=k
        scene=Insert(s)
        for i in ([0,64] if len(views)>1 else SAMPLES):
            im,r=scene.render(i)
            cv2.imwrite(str(WORK/f'qc{k}_{i:03d}.png'),im)
            if len(views)>1 or i!=103:imgs.append(im)
            print(k,i,np.round(r['rgb'],1),round(r['S'],1),round(min(min(b) for b in r['margins']),1),r['visible'],flush=True)
        del scene
    columns=3 if len(views)>3 else 2
    size=(1536,1152) if len(views)>3 else (1408,1188)
    sheet=np.vstack([np.hstack(imgs[j:j+columns]) for j in range(0,len(imgs),columns)])
    cv2.imwrite(str(OUT/f'relax_v2_look_{run}.jpg'),cv2.resize(sheet,size,interpolation=cv2.INTER_AREA),[cv2.IMWRITE_JPEG_QUALITY,96])
if __name__=='__main__':qc(sys.argv[1])
