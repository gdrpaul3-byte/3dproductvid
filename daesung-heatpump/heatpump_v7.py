"""Water circuit edition. Every frame is a fresh Cycles evaluation of the winter set."""
import sys, math, bpy, argparse, random, time
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
import numpy as np
from math import sin, cos, pi, sqrt, exp, atan2, radians, tau


sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import camera_v6 as path
p=argparse.ArgumentParser()
p.add_argument('action',choices=['animatic','preview','finish'])
p.add_argument('--pct',type=int,default=100)
p.add_argument('--samples',type=int,default=32)
p.add_argument('--frames',nargs='+',type=int,default=[1,61,73,85,106,121,124,127])
p.add_argument('--reuse-verified',action='store_true')
p.add_argument('--resume',action='store_true')
p.add_argument('--out',default='master')
args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
ROOT=Path(__file__).resolve().parent.parent
WORK=ROOT/'out'/'daesung-heatpump'
CACHE=WORK/'work_v7'
QC=WORK/'qc_v7'
draft=args.action=='animatic'
if draft:args.pct=20;args.samples=3
for d in (CACHE,QC): d.mkdir(exist_ok=True,parents=True)
# House envelope and finishes in metres. Origin is the left front outside face.
HOUSE_W, HOUSE_D, WALL_H=5.4,4.65,2.80
RIDGE_RISE, EAVE, ROOF_COLOR=1.16,.37,'263543'
HOUSE_X, FLOOR, WALL=-.63,.43,.19
L=HOUSE_X; R=L+HOUSE_W; C=(L+R)/2; D=HOUSE_D; TOP=FLOOR+WALL_H
UX,UY,UZ=-2.69,.25,.825
UNIT_W,UNIT_D,UNIT_H,TURN=1.96,.70,1.12,.235
CAM_Z=3.65
FPS=24
W,H=1920*args.pct//100,1080*args.pct//100
t0=time.monotonic()
def log(*a): print('HP',round(time.monotonic()-t0,2),*a,flush=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc=bpy.context.scene
sc.render.engine='CYCLES'
sc.render.threads_mode='FIXED';sc.render.threads=3
sc.render.resolution_x=W;sc.render.resolution_y=H;sc.render.resolution_percentage=100
sc.render.fps=FPS;sc.frame_end=144
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast'
cy=sc.cycles
cy.max_bounces=5;cy.diffuse_bounces=2;cy.glossy_bounces=2;cy.transmission_bounces=4;cy.transparent_max_bounces=40
cy.use_denoising=True;cy.denoiser='OPENIMAGEDENOISE';cy.denoising_input_passes='RGB_ALBEDO_NORMAL'
cy.use_adaptive_sampling=True;cy.adaptive_threshold=.031;cy.adaptive_min_samples=8
cy.samples=args.samples;cy.sample_clamp_indirect=4;cy.caustics_reflective=False;cy.caustics_refractive=False
sc.render.use_persistent_data=True
def engine():
    dev=bpy.context.preferences.addons['cycles'].preferences
    dev.compute_device_type='METAL';dev.refresh_devices()
    for d in dev.devices: d.use=(d.type=='METAL')
    assert any(d.use for d in dev.devices),'Apple Metal not accessible'
    cy.device='GPU';log('Metal',[(d.name,d.use) for d in dev.devices])
def obj(n,data,loc=(0,0,0),rot=(0,0,0),m=None):
    o=bpy.data.objects.new(n,data);sc.collection.objects.link(o);o.location=loc;o.rotation_euler=rot
    if m: data.materials.append(m)
    return o
cam=obj('Travel | 38 mm',bpy.data.cameras.new('Lens'),(-1.75,-15,CAM_Z))
sc.camera=cam
cam.rotation_euler=(Vector((-.10,0,1.91))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.lens=path.F;cam.data.dof.use_dof=True;cam.data.dof.focus_distance=15.95;cam.data.dof.aperture_fstop=4.5
cam.data.clip_end=190
bpy.context.view_layer.update()
def px(v):
    a=world_to_camera_view(sc,cam,Vector(v))
    return np.array((W*a.x,H*(1-a.y)),dtype='f')
def rgb(h):
    if not isinstance(h,str):return h
    a=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return tuple(c/12.92 if c<.04045 else ((c+.055)/1.055)**2.4 for c in a)+(1.,)
def node(m,name,**kw):
    n=m.node_tree.nodes.new('ShaderNode'+name)
    for k,v in kw.items(): setattr(n,k,v)
    return n
def link(m,a,b):m.node_tree.links.new(a,b)
def bs(m):return m.node_tree.nodes['Principled BSDF']
def surface(m,out):link(m,out,m.node_tree.nodes['Material Output'].inputs[0])
def finish(m,em,strength):
    q=bs(m).inputs;q['Emission Color'].default_value=rgb(em);q['Emission Strength'].default_value=strength
    return q['Emission Strength']
def mat(n,c,r=.5,metal=0,em=None,power=0):
    m=bpy.data.materials.new(n);m.use_nodes=True
    q=bs(m).inputs;q[0].default_value=rgb(c);q['Metallic'].default_value=metal;q['Roughness'].default_value=r
    if em:finish(m,em,power)
    return m
def ramp(m,s,a,b,x=.22,y=.78):
    q=node(m,'ValToRGB');l,r=q.color_ramp.elements;l.position=x;r.position=y
    l.color=rgb(a);r.color=rgb(b);link(m,s,q.inputs[0]);return q.outputs[0]
def noise(m,v,scale,detail=4):
    n=node(m,'TexNoise');link(m,v,n.inputs['Vector']);n.inputs['Scale'].default_value=scale;n.inputs['Detail'].default_value=detail
    n.inputs['Roughness'].default_value=.64
    return n.outputs[0]
def bump(m,h,strength,dist):
    b=node(m,'Bump');b.inputs['Strength'].default_value=strength;b.inputs['Distance'].default_value=dist
    link(m,h,b.inputs['Height']);link(m,b.outputs[0],bs(m).inputs['Normal']);return b
def pbr(n,c,d,r=.65,scale=6,micro=140,amount=.16,dist=.005,metal=0,grain=None,ao=False):
    m=mat(n,c,r,metal);v=node(m,'TexCoord').outputs['Object']
    if grain:
        q=node(m,'VectorMath',operation='MULTIPLY');q.inputs[1].default_value=grain;link(m,v,q.inputs[0]);v=q.outputs[0]
    h=noise(m,v,scale,5);col=ramp(m,h,c,d,.25,.75)
    if ao:
        a=node(m,'AmbientOcclusion');a.inputs['Distance'].default_value=.4;a.samples=4
        mul=node(m,'MixRGB',blend_type='MULTIPLY');mul.inputs[0].default_value=.35
        link(m,col,mul.inputs[1]);link(m,a.outputs[0],mul.inputs[2]);col=mul.outputs[0]
    link(m,col,bs(m).inputs[0])
    link(m,ramp(m,h,(r*.76,)*3+(1,),(min(.98,r*1.18),)*3+(1,)),bs(m).inputs['Roughness'])
    if amount:bump(m,noise(m,v,micro,3),amount,dist)
    return m
def glass(m,minimum=.06,edge=.6,tint='badbfc',rough=.15):
    # Fresnel reflection and diffuse-facing veil; thin sheet without shifting what's beneath.
    tr=node(m,'BsdfTransparent');mx=node(m,'MixShader');f=node(m,'LayerWeight');f.inputs[0].default_value=.25
    a=node(m,'Math',operation='MULTIPLY_ADD');a.inputs[1].default_value=edge-minimum;a.inputs[2].default_value=minimum
    link(m,f.outputs['Fresnel'],a.inputs[0]);link(m,a.outputs[0],mx.inputs[0])
    link(m,tr.outputs[0],mx.inputs[1]);link(m,bs(m).outputs[0],mx.inputs[2])
    bs(m).inputs['IOR'].default_value=1.45;bs(m).inputs['Coat Weight'].default_value=.45
    bs(m).inputs['Coat Roughness'].default_value=rough;bs(m).inputs['Coat Tint'].default_value=rgb(tint)
    surface(m,mx.outputs[0]);return m
def mesh(n,verts,faces,m,loc=(0,0,0),rot=(0,0,0),smooth=False):
    me=bpy.data.meshes.new(n);me.from_pydata(verts,[],faces);me.update()
    if smooth:me.polygons.foreach_set('use_smooth',np.ones(len(faces),dtype=bool))
    return obj(n,me,loc,rot,m)
def bevel(o,b,seg=3):
    if b:
        mod=o.modifiers.new('Edge radius','BEVEL');mod.width=b;mod.segments=seg;mod.harden_normals=True
        norm=o.modifiers.new('Face normals','WEIGHTED_NORMAL');norm.keep_sharp=True
    return o
def box(n,c,s,m,b=.012,rot=(0,0,0),seg=3):
    x,y,z=[v/2 for v in s]
    v=[(i*x,j*y,k*z) for k in (-1,1) for j in (-1,1) for i in (-1,1)]
    f=[(0,2,3,1),(4,5,7,6),(0,1,5,4),(1,3,7,5),(3,2,6,7),(2,0,4,6)]
    return bevel(mesh(n,v,f,m,c,rot),min(b,min(s)*.47),seg)
def post(n,a,b,r,m,r2=None,k=20,edge=.002):
    h=(Vector(b)-Vector(a));l=h.length;a=Vector(a)
    verts=[(rr*cos(i*tau/k),rr*sin(i*tau/k),zz) for rr,zz in [(r,-l*.5),(r2 if r2 is not None else r,l*.5)] for i in range(k)]
    faces=[(i,(i+1)%k,(i+1)%k+k,i+k) for i in range(k)]+[tuple(range(k-1,-1,-1)),tuple(range(k,k*2))]
    return bevel(mesh(n,verts,faces,m,a+h*.5,h.to_track_quat('Z','Y').to_euler()),edge)
def tube(n,pts,r,m,loop=False,res=3):
    data=bpy.data.curves.new(n,'CURVE');data.dimensions='3D'
    spl=data.splines.new('POLY');spl.points.add(len(pts)-1)
    for a,v in zip(spl.points,pts):a.co=(*v[:3],1);a.radius=v[3] if len(v)>3 else 1
    spl.use_cyclic_u=loop;data.bevel_depth=r;data.bevel_resolution=res;data.use_fill_caps=True
    return obj(n,data,m=m)
def lathe(n,loc,profile,m,k=40):
    pts=[(r*cos(i*tau/k),r*sin(i*tau/k),z) for r,z in profile for i in range(k)]
    faces=[(i+j*k,(i+1)%k+j*k,(i+1)%k+(j+1)*k,i+(j+1)*k) for j in range(len(profile)-1) for i in range(k)]
    return mesh(n,pts,faces,m,loc,smooth=True)
def pillow(n,c,s,m,e=.38,rot=(0,0,0),k=48,j=22,jitter=0):
    def powr(a):return math.copysign(abs(a)**e,a)
    def v(i,t):
        a=i*tau/k;b=(t/j-.5)*pi;u=powr(cos(b));w=1+jitter*(.4*sin(a*9+b*5)+.6*cos(a*13-b*2))
        return (s[0]*u*powr(cos(a))*w*.5,s[1]*u*powr(sin(a))*w*.5,s[2]*powr(sin(b))*w*.5)
    return mesh(n,[v(i,t) for t in range(j+1) for i in range(k)],[(t*k+i,t*k+(i+1)%k,(t+1)*k+(i+1)%k,(t+1)*k+i) for t in range(j) for i in range(k)],m,c,rot,True)
def area(n,c,target,col,power,s,sy=None,kind='AREA'):
    l=bpy.data.lights.new(n,kind);l.color=rgb(col)[:3];l.energy=power
    if kind=='AREA':l.shape='RECTANGLE' if sy else 'DISK';l.size=s;l.size_y=sy or s
    elif kind=='SUN':l.angle=radians(s)
    else:l.shadow_soft_size=s
    return obj(n,l,c,(Vector(target)-Vector(c)).to_track_quat('-Z','Y').to_euler())
def sheet(n,nx,ny,fn,m,thick=0):
    pts=[fn(i/nx,j/ny) for j in range(ny+1) for i in range(nx+1)]
    faces=[(a,a+1,a+nx+2,a+nx+1) for j in range(ny) for i in range(nx) for a in [i+j*(nx+1)]]
    o=mesh(n,pts,faces,m,smooth=True)
    if thick:
        a=o.modifiers.new('Thickness','SOLIDIFY');a.thickness=thick
        bevel(o,min(.024,thick*.47))
    return o
def gable(y0,y1,z,rx,rise,m):
    points=[(x,y,t) for y in (y0,y1) for x,t in [(C-rx,z),(C+rx,z),(C,z+rise)]]
    return bevel(mesh('Sealed tympanum',points,[(0,1,2),(3,5,4),(0,3,4,1),(1,4,5,2),(2,5,3,0)],m),.01)
def trans(x,y,z):return (UX+x*cos(TURN)-y*sin(TURN),UY+x*sin(TURN)+y*cos(TURN),UZ+z)
# Single centerline. Lines and genuine circular bends, sampled at subpixel chord error.
def elbow(vertices,r):
    out=[vertices[0]]
    for a,b,c in zip(vertices,vertices[1:],vertices[2:]):
        a,b,c=map(Vector,(a,b,c));u=(a-b).normalized();v=(c-b).normalized()
        rad=min(r,(a-b).length*.49,(c-b).length*.49)
        for i in range(21):
            t=i*pi/40
            out.append(tuple(b+u*(rad-rad*sin(t))+v*(rad-rad*cos(t))))
    return out+[vertices[-1]]
# Distinct schematic circuits: blue collector (closed, no inlet stub),
# dry transfer gap, then the serpentine water exchanger with a complete return.
def rounded_loop(corners,r):
    points=elbow([corners[-1],*corners,corners[0]],r)
    return points[1:-1]
left=[(-.865,.008,.405),(-.865,.008,-.325)]
for i in range(1,6):
    x=-.865+i*.177
    left.append((x,.008,(-.325 if i%2 else .209)))
    left.append((x,.008,((.405 if i==5 else .209) if i%2 else -.325)))

COLD=[trans(*p) for p in rounded_loop(left,.084)]
WATER=[trans(*p) for p in elbow([(.995,.018,.336),(.321,.018,.336),
    (.321,.018,.159),(.856,.018,.159),(.856,.018,-.018),
    (.321,.018,-.018),(.321,.018,-.195),(.995,.018,-.195)],.0885)]
PZ=FLOOR-.094
q=WATER[-1];start=L+.83;end=R-.735
SUPPLY_Y=.645;BACK_Y=1.55
# Route each connector along the port axis, then use a C2 offset in depth.
# The entry stroke stays on the sleeve axis across its entire wall thickness.
def blend5(t):
    t=min(max(t,0.),1.)
    return t**3*(10+t*(-15+6*t))
def extend(vertices,step=.014):
    pts=np.array(vertices);result=[]
    for a,b in zip(pts,pts[1:]):
        n=max(1,math.ceil(np.linalg.norm(b-a)/step))
        result.extend(map(tuple,np.linspace(a,b,n,endpoint=False)))
    return result+[tuple(pts[-1])]
branch_x=q[0]+.36
ext=extend(elbow([q,(branch_x,q[1],q[2]),(branch_x,q[1],PZ),(L-.182,q[1],PZ)],.108))
feed=[(x,y+(SUPPLY_Y-q[1])*blend5((x-q[0]-.10)/.597),z) for x,y,z in ext]
feed.append((start,SUPPLY_Y,PZ))
runs=[feed[-1]];gap=.627
for i in range(5):
    sign=(-1)**i;x=(end if i!=4 else end-.333) if sign==1 else start;y=SUPPLY_Y+gap*i
    runs.append((x,y,PZ))
    for j in range(1,45):
        t=pi*j/44;r=gap/2;runs.append((x+sign*r*sin(t),y+r*(1-cos(t)),PZ))
# A continuous sixth lane turns back along the rear and left edge below the parquet.
p=WATER[0]
back=extend(elbow([runs[-1],(L+.359,y+gap,PZ),(L+.359,BACK_Y,PZ),
            (L-.42,BACK_Y,PZ),(L-.42,BACK_Y,p[2]),(p[0],BACK_Y,p[2])],.105))
def unwind(v):
    x,y,z=v
    if x>L-.171:return v
    u=(.35*(L-.171-x)/(L-.171-p[0]-.152)+.65*(z-PZ)/(p[2]-PZ))
    return x,y+(p[1]-y)*blend5(u),z
back=[unwind(v) for v in back]
back[-1]=p
LOOP=feed+runs[1:]+back[1:]
assert WATER[-1]==LOOP[0] and LOOP[-1]==WATER[0]

for track,cy0 in [(feed,SUPPLY_Y),(back,BACK_Y)]:
    for xx,yy,zz in extend(track):
        if L-.112 <= xx <= L+.238 and abs(yy-cy0)<.20:
            assert math.hypot(zz-PZ,yy-cy0)<.00001
def finishes():
    global snow,stucco,basalt,steel,wood,oak,soffit,plaster,bronze,glazing,coal,warm,linen,fabric,ceramic,ice
    snow=pbr('Blue hour | granulated snow','8fa8cc','e8f3ff',.73,9,290,.29,.005)
    co=node(snow,'TexCoord').outputs['Object']
    v=node(snow,'TexVoronoi');v.inputs['Scale'].default_value=352;link(snow,co,v.inputs[0])
    main=snow.node_tree.nodes['Bump'];d=node(snow,'Bump');d.inputs[0].default_value=.21;d.inputs[1].default_value=.003
    link(snow,v.outputs[0],d.inputs['Height']);link(snow,d.outputs[0],main.inputs['Normal'])
    bs(snow).inputs['Subsurface Weight'].default_value=.12;bs(snow).inputs['Subsurface Scale'].default_value=.018
    stucco=pbr('Lime render','9c9e9e','e9e3d7',.8,24,132,.14,.005,ao=True)
    plaster=pbr('Warm gypsum','c4baaa','e5dbca',.78,12,95,.09,.004,ao=True)
    basalt=pbr('Honed basalt','202632','45494d',.61,13,160)
    steel=pbr('Graphite standing seam',ROOF_COLOR,'535b63',.36,34,158,.06,.002,.66)
    coal=mat('Anodized graphite','202630',.31,.61)
    wood=pbr('Smoked ash','482712','ae7650',.45,5,33,.15,.004,grain=(8,6,.43))
    oak=pbr('Sawn white oak','874e2d','d5a576',.4,4,24,.14,.004,grain=(.45,8,6))
    soffit=pbr('Cedar','563426','ae805b',.52,4,25,.12,.004,grain=(.4,9,6))
    bronze=mat('Satin brass','b58654',.32,.78)
    glazing=glass(mat('Insulated low iron glass','96b7d2',.09,.62),.135,.98,rough=.07)
    ice=glass(mat('Architectural section | frost','c4dff9',.15,.3,'a7d2ff',.15),.027,.88)
    warm=mat('Cove diffuser','ebece8',.5,0,'fff4eb',.023);warm.cycles.emission_sampling='NONE'
    linen=pbr('Ivory voile','c0b29f','f8ecd8',.8,8,220,.25,.004)
    fabric=pbr('Oat boucle','968571','e4cfb8',.84,28,170,.46,.009)
    bs(fabric).inputs['Sheen Weight'].default_value=.35
    ceramic=mat('Celadon glaze','bcc2af',.19)
def architecture():
    box('Recessed footing',(C,D/2,.077),(HOUSE_W+.12,D+.12,.23),basalt,.022)
    box('Cut stone plinth',(C,D/2,.217),(HOUSE_W+.22,D+.24,.105),stucco,.013)
    for j in range(7):
        box('Sawn slate course',(L+(j+.5)*HOUSE_W/7,-.077,.121),(HOUSE_W/7-.008,.096,.149),basalt,.006)
    box('Insulation reveal',(C,D/2,.27),(HOUSE_W+.14,D+.16,.026),coal,.005)
    # Exposed front edge of the transparent cross section, not an opaque wall across the inlet.
    box('Recessed heating bed',(C,D/2,.287),(HOUSE_W,D,.016),soffit,.004)
    floor=glass(pbr('Clear ash | X-ray finish','916442','edc299',.38,3,25,.05,.003,grain=(.38,9,10)),.102,.215)
    for j in range(22):
        gap=D/22;box('Parquet',(C,(j+.5)*gap,.415),(HOUSE_W,gap-.002,.03),floor,.002)
    box('Cutaway nosing',(C,-.007,.412),(HOUSE_W+.02,.031,.019),oak,.006)
    box('Section | fogged top',(C,-.033,.378),(HOUSE_W+.028,.014,.041),ice,.004)
    for i in (-1,1):
        x=C+i*(HOUSE_W/2-WALL/2)
        box('Mineral wool',(x,D/2,(TOP+FLOOR)/2),(WALL-.024,D,WALL_H),stucco)
        box('Section face',(x,-.027,(TOP+FLOOR)/2),(WALL,.064,WALL_H),basalt,.009)
        for k in (-1,1):
            box('Aluminium edging',(x+.084*k,-.066,(TOP+FLOOR)/2),(.012,.013,WALL_H),steel,.003)
        box('Interior reveal',(x-i*WALL*.47,D/2,(TOP+FLOOR)/2),(.026,D,WALL_H),plaster)
        box('Shadow skirting',(x-i*WALL*.59,D/2,FLOOR+.05),(.026,D,.10),soffit,.005)
        box('Outside corner',(x+i*.098,D/2,FLOOR+WALL_H/2),(.04,D,WALL_H),stucco)
        box('Vertical glint',(x-i*.098,-.055,FLOOR+WALL_H/2),(.01,.018,WALL_H),ice,.003)
    # Cut plane: stone veneer, fibre insulation, vapour barrier, reveal, glass edges.
    fibre=pbr('Mineral fibre cut','8a795e','d6c3a2',.89,48,175,.37,.008,grain=(1,1,2.3))
    section=glass(mat('Low iron section edge','bce2f1',.18,.32,'a6e7ff',.103),.134,.87)
    apron=glass(mat('Recessed side light','9bc0da',.14,.46,'8bb8d6',.056),.095,.64)
    # Open a real aperture in the left jamb. The transparent sill ends below the masonry.
    cut=.846
    for n in ['Mineral wool','Section face','Aluminium edging','Aluminium edging.001',
              'Interior reveal','Shadow skirting','Outside corner','Vertical glint']:
        o=bpy.data.objects[n]
        if n=='Shadow skirting':o.hide_render=True;continue
        for v in o.data.vertices:
            if v.co.z<0:v.co.z=cut-o.location.z
    box('Section block | jacket',(L+.09,-.017,(cut+FLOOR)/2),(.184,.106,cut-FLOOR),apron,.011)
    box('Section block | thermal break',(L+.09,.58,(cut+FLOOR)/2),(.175,1.017,cut-FLOOR),ice,.006)
    box('Side sill extension',(L+.09,1.443,(cut+FLOOR)/2),(.176,.7,cut-FLOOR),apron,.007)
    box('Solid side return',(L+.09,(D+1.793)*.5,(cut+FLOOR)/2),(.176,D-1.793,cut-FLOOR),stucco,.007)
    # Small reveals on the side made visible by the opening move.
    for j in range(6):
        box('Control joint',(L-.024,.415+j*.774,(TOP+cut)*.5),(.009,.009,TOP-cut-.008),basalt,.002)
    for j in range(9):
        box('Side screen',(L-.056,1.806+.068*j,(TOP+FLOOR)/2),(.064,.035,WALL_H-.044),wood,.006)
    box('Sill return',(L-.038,1.431,.848),(.075,2.866,.024),steel,.009)
    box('Corner flashing',(L-.027,.026,(TOP+cut)*.5),(.014,.041,TOP-cut),steel,.006)
    box('Jamb grounding edge' ,(L+.087,-.034,cut),(.205,.163,.021),steel,.006)
    for side in (-1,1):
        outside=C+side*HOUSE_W/2
        base=FLOOR if side==1 else cut+.009
        height=TOP-base
        for off,w,m in [(.014,.022,steel),(.075,.085,fibre),(.13,.013,coal),(.16,.035,soffit)]:
            box('Wall buildup',(outside-side*off,-.073,base+height*.5),(w,.026,height),m,.004)
        # Glazed returns frame the view without a central mullion over the coil path.
        x=outside-side*(WALL+.128)
        box('Glazed return',(x,-.088,(TOP+FLOOR)/2),(.241,.017,WALL_H-.126),apron,.008)
        box('End grain | glass',(x-side*.123,-.086,(TOP+FLOOR)/2),(.011,.023,WALL_H-.13),section,.005)
        box('Glass base shoe',(x,-.078,FLOOR-.058),(.264,.073,.012),steel,.004)
    for z,th,m in [(.263,.018,steel),(.225,.047,fibre),(.185,.017,coal),(.163,.022,steel)]:
        box('Cut slab strata',(C,-.134,z),(HOUSE_W+.185,.023,th),m,.004)
    box('Rebated header',(C,-.095,TOP-.055),(HOUSE_W-.351,.05,.054),steel,.006)
    box('Frosted fascia edge',(C,-.114,TOP-.094),(HOUSE_W-.37,.018,.022),section,.004)
    # Slatted entry return and a narrow recessed brass wash, seen edge-on.
    for j in range(19):
        box('Entrance battens',(R-WALL-.026,.174+j*.061,FLOOR+WALL_H*.5),(.046,.039,WALL_H-.12),wood,.007)
    box('Return trim',(R-WALL-.035,1.372,FLOOR+WALL_H*.5),(.038,.032,WALL_H-.118),bronze,.004)
    box('Recessed light slit',(R-WALL-.039,1.409,FLOOR+WALL_H*.5),(.039,.027,WALL_H-.146),warm,.004)
    # Actual masonry opening, frames, stops, sill, separate glass panes and curtain folds.
    x1=C+.15;x2=R-.48;z1=FLOOR+.45;z2=TOP-.235
    for a,b,u,v in [(L+WALL,x1,FLOOR,TOP),(x2,R-WALL,FLOOR,TOP),(x1,x2,FLOOR,z1),(x1,x2,z2,TOP)]:
        box('Window rough opening',((a+b)/2,D-WALL/2,(u+v)/2),(b-a,WALL,v-u),plaster,.002)
    for z in (z1,z2):
        box('Window rail',((x1+x2)/2,D-.125,z),(x2-x1,.11,.064),coal,.006)
    for j in range(4):
        x=x1+j*(x2-x1)/3
        box('Mullion',(x,D-.118,(z1+z2)/2),(.055,.087,z2-z1),coal,.004)
        if j:
            x-=(x2-x1)/6
            box('Double glazing',(x,D-.105,(z1+z2)/2),((x2-x1)/3-.05,.016,z2-z1-.052),glazing,.003)
            box('Glazing bead',(x,D-.148,z1+.033),((x2-x1)/3-.05,.023,.023),steel,.004)
    box('Oak deep sill',((x1+x2)/2,D-.156,z1-.047),(x2-x1+.14,.36,.069),oak)
    for side in (-1,1):
        x0=x1 if side<0 else x2
        def curtain(u,v):
            return (x0+side*(.20-(.48-.105*v)*u), D-.39+.055*cos(10*pi*u+.42*sin(pi*v))+.014*sin(19*pi*u), FLOOR+.038+v*(WALL_H-.08)+.012*cos(10*pi*u))
        sheet('Pinch pleat linen',80,16,curtain,linen,.004)
    box('Oak skirting',(C,D-.216,FLOOR+.046),(HOUSE_W-.4,.055,.09),soffit,.004)
    box('Acoustic slats substrate',(L+.68,D-.218,(TOP+FLOOR)/2),(.93,.056,WALL_H),soffit)
    for j in range(15):
        box('Reeded ash',(L+.26+.06*j,D-.266,(TOP+FLOOR)/2),(.041,.056,WALL_H-.04),wood,.006)
    box('Ceiling',(C,D/2,TOP+.034),(HOUSE_W,D+.04,.092),plaster)
    box('Cut header',(C,-.032,TOP+.022),(HOUSE_W+.053,.081,.15),basalt,.012)
    box('Lintel trim',(C,-.066,TOP-.056),(HOUSE_W,.018,.012),steel,.003)
    # The front gable has a stepped solid backing to below both roof planes.
    half=HOUSE_W/2+EAVE;angle=atan2(RIDGE_RISE,half);peak=TOP+RIDGE_RISE+.013
    gable(-.074,D+.06,TOP+.003,half, RIDGE_RISE,basalt)
    for j in range(-35,36):
        x=j*.077;h=RIDGE_RISE*(1-abs(x)/half)-.045
        if h>0:
            box('Tongue and groove gable',(C+x,-.096,TOP+.07+h/2),(.071,.047,h),wood,.004)
    box('Drip flashing',(C,-.141,TOP+.094),(HOUSE_W+.085,.08,.043),steel,.005)
    for s in (-1,1):
        length=math.hypot(half,RIDGE_RISE);r=(0,s*angle,0)
        def roof(x,y,z):
            return (C+s*(x*cos(angle)+z*sin(angle)),y,peak-x*sin(angle)+z*cos(angle))
        box('Vented soffit',roof(length/2,D/2,-.031),(length,D+.66,.11),soffit,.012,r)
        box('Standing seam roof',roof(length/2,D/2,.057),(length+.05,D+.77,.109),steel,.014,r)
        box('Folded metal fascia',roof(length/2,-.395,.014),(length+.056,.114,.193),steel,.014,r)
        box('Eave drip',roof(length/2,-.457,-.065),(length+.05,.019,.025),coal,.004,r)
        box('Fascia seam',roof(length/2,-.451,.094),(length+.07,.024,.024),steel,.005,r)
        for j in range(12):
            box('Zinc batten',roof(length/2,.02+j*.435,.116),(length,.025,.034),steel,.005,r)
        def cap(u,v):
            if s<0:u=1-u
            x=length*u
            y=-.491+.009*sin(x*9)+.006*cos(21*x)+.003*sin(x*52)+v*(D+.95)
            z=.223+.008*sin(21*x+y)+.005*cos(x*45+13*y)+.021*sin(6*x-y*5)+.015*cos(9*y+4*x)
            return roof(x,y,z)
        sheet('Wind packed ridge snow',130,50,cap,snow,.133)
        x=C+s*(half+.089)
        post('Half-round gutter',(x,-.375,TOP-.015),(x,D+.34,TOP-.015),.074,steel,k=36)
        post('Snow roll',(x,-.36,TOP+.086),(x,D+.34,TOP+.086),.073,snow)
        gutter_y=2.89 if s<0 else .51
        tube('Rain leader',elbow([(x,gutter_y,TOP),(x,gutter_y,TOP-.3),(C+s*(HOUSE_W/2+.085),gutter_y,TOP-.54),(C+s*(HOUSE_W/2+.085),gutter_y,.23)],.09),.048,steel)
    post('Rolled ridge',(C,-.483,peak+.076),(C,D+.44,peak+.076),.089,steel,k=36)
    post('Ridge drift',(C,-.51,peak+.181),(C,D+.44,peak+.181),.104,snow,k=32)
    # Thin specular front with no logo or artwork applied to the glass.
    box('Ghost facade',(C,-.022,FLOOR+WALL_H/2),(HOUSE_W-WALL*2,.012,WALL_H-.09),ice,.004)
def furnish():
    # Sofa, piping and offset throw cushions.
    sx=L+1.57;sy=D-.862
    for i in (-1,1):
        for j in (-1,1):
            x=sx+i*.992;y=sy+j*.315
            post('Walnut feet',(x,y,FLOOR),(x,y,FLOOR+.17),.034,wood,.047)
        pillow('Arm',(sx+1.09*i,sy,FLOOR+.412),(.227,.955,.559),fabric,.29)
    box('Sofa rail',(sx,sy,FLOOR+.158),(2.33,.882,.125),wood,.033)
    pillow('Divan',(sx,sy,FLOOR+.246),(2.303,.929,.202),fabric,.25)
    pillow('Back rail',(sx,sy+.367,FLOOR+.561),(2.25,.233,.695),fabric,.25,(-.10,0,0))
    stitch=mat('Welt cord','a6947b',.8)
    for i in (-1,1):
        x=sx+i*.494
        pillow('Down seat',(x,sy-.102,FLOOR+.389),(.987,.744,.209),fabric,.32,jitter=.006)
        pillow('Down back',(x,sy+.19,FLOOR+.722),(.982,.272,.634),fabric,.4,(-.205,0,i*.019),jitter=.018)
        tube('Seat seam',[(x+.479*math.copysign(abs(cos(t))**.32,cos(t)),sy-.1+.369*math.copysign(abs(sin(t))**.32,sin(t)),FLOOR+.422) for t in np.arange(0,tau,.062)],.005,stitch,True)
    for i,col in enumerate(['a3552a','dbbc89','566263']):
        m=pbr('Woven throw',col,'ddd1b2' if i==1 else col,.83,30,170,.45,.01)
        pillow('Scatter cushion',(sx+[-.77,-.48,.748][i],sy-.105-.11*(i%2),FLOOR+.685),(.465,.213,.459 if i!=1 else .362),m,.49,(-.24,.24 if i==2 else -.18,.22 if i==0 else -.12),jitter=.048)
    # Low elliptical four-legged coffee table.
    x=C+.488;y=D-1.934
    for i in (-1,1):
        for j in (-1,1):
            post('Splayed oak leg',(x+i*.42,y+j*.196,FLOOR),(x+i*.315,y+j*.142,FLOOR+.374),.026,wood,.049)
    o=lathe('Bullnose coffee table',(x,y,FLOOR+.376),[(0,-.041),(.533,-.041),(.607,-.02),(.614,.002),(.604,.017),(.54,.019),(0,.019)],oak,64);o.scale.y=.59
    for j,m in enumerate([coal,linen]):
        box('Book',(x-.173,y,FLOOR+.415+.038*j),(.28,.198,.038),m,.005,(0,0,-.176+j*.292))
    lathe('Cup',(x+.14,y-.04,FLOOR+.396),[(.039,0),(.048,.006),(.057,.097),(.051,.098),(.047,.074),(0,.072)],ceramic)
    lathe('Small vase',(x+.328,y+.09,FLOOR+.396),[(.048,0),(.076,.035),(.074,.11),(.035,.154),(.031,.203),(.023,.203)],bronze)
    # Original framed landscape relief.
    x=L+1.877;z=FLOOR+1.602
    box('Gallery frame',(x,D-.241,z),(1.02,.069,1.143),wood,.012)
    box('Passepartout',(x,D-.282,z),(.967,.018,1.088),linen,.003)
    box('Paper',(x,D-.297,z),(.771,.008,.894),mat('Parchment','d2bb98'),.002)
    post('Printed sun',(x+.143,D-.308,z+.153),(x+.143,D-.305,z+.153),.096,mat('Ochre','af633a'),k=40,edge=0)
    for j,color in enumerate(['a18f77','747b73','4e544d']):
        pts=[(x-.383+u*.766,D-.311-j*.002,z+.092-j*.144+.065*cos(u*6+j*2)+.029*sin(u*12+j)) for u in np.linspace(0,1,40)]
        pts +=[(x+.383,pts[0][1],z-.445),(x-.383,pts[0][1],z-.445)]
        mesh('Woodblock hillside',pts,[tuple(range(len(pts)))],mat('Ink',color))
    # Handmade branching ficus in a ribbed stone pot.
    rng=random.Random(386);x=R-.595;y=D-.917
    lathe('Stoneware planter',(x,y,FLOOR),[(.14,0),(.185,.025),(.228,.365),(.216,.381),(.188,.375),(.18,.328),(0,.325)],stucco)
    leaves=[mat('Wax leaf',c,.42) for c in ['31473a','516141','738054']]
    for i in range(6):
        a=i*2.4;h=rng.uniform(.48,1.302);s=Vector((x,y,FLOOR+.33));e=s+Vector((.26*cos(a),.25*sin(a),h))
        tube('Tree stem',[(*s,1),(*s.lerp(e,.54),.62),(*e,.22)],.015,wood)
        for j in range(10):
            base=s.lerp(e,.43+.06*j);b=j*2.4+a
            v=Vector((cos(b),sin(b),rng.uniform(-.2,1)))*rng.uniform(.128,.243);u=Vector((sin(b),-cos(b),.08))*.063
            tip=base+v+Vector((0,0,-.057));middle=base+.5*v
            mesh('Ficus leaf',[base,middle+u,tip,middle-u,middle+Vector((0,0,.034))],[(0,1,4),(1,2,4),(2,3,4),(3,0,4)],rng.choice(leaves),smooth=True)
    # Pleated silk pendant, recessed lights, cove.
    x=C+.994;y=D-1.741
    post('Canopy',(x,y,TOP-.054),(x,y,TOP),.095,coal)
    post('Fabric cord',(x,y,TOP-.766),(x,y,TOP-.02),.006,coal)
    post('Socket',(x,y,TOP-.762),(x,y,TOP-.648),.046,bronze)
    shade=pbr('Silk shade','b89773','fff7de',.63,10,170,.1,.003);shade.cycles.emission_sampling='NONE'
    dimmers.append((finish(shade,'ffcd90',0),.007,.588))
    sheet('Pleated linen light',152,12,lambda u,v:(x+(.33-.186*v+.009*cos(38*tau*u))*cos(tau*u),y+(.33-.186*v+.009*cos(38*tau*u))*sin(tau*u),TOP-.988+.261*v),shade,.004)
    for j in range(2):
        r=[.331,.144][j]
        tube('Lamp trim',[(x+r*cos(t),y+r*sin(t),TOP-.987+.261*j) for t in np.arange(0,tau,.09)],.006,bronze,True)
    for x in [L+.92,C,R-.92]:
        for y in [.73,D-.95]:
            post('Spot bezel',(x,y,TOP-.032),(x,y,TOP-.011),.061,steel)
            post('Inset light',(x,y,TOP-.034),(x,y,TOP-.032),.045,warm)
    box('Recessed wall wash',(C,D-.402,TOP-.054),(HOUSE_W-.49,.031,.041),warm,.005)
def lights():
    w=bpy.data.worlds.new('Cobalt dusk');sc.world=w;w.use_nodes=True
    coord=node(w,'TexCoord');z=node(w,'SeparateXYZ');link(w,coord.outputs['Normal'],z.inputs[0])
    neg=node(w,'Math',operation='MULTIPLY');neg.inputs[1].default_value=-3.5;link(w,z.outputs[2],neg.inputs[0])
    link(w,ramp(w,neg.outputs[0],'46638e','0b1b3a',0,.91),w.node_tree.nodes['Background'].inputs[0])
    w.node_tree.nodes['Background'].inputs[1].default_value=.69
    # Soft cloud structure above the valley, separate from the lighting dome.
    bg=w.node_tree.nodes['Background']
    sky=ramp(w,neg.outputs[0],'687fa4','142949',0,.47)
    skytex=noise(w,coord.outputs['Normal'],6.5,5)
    clouds=node(w,'MixRGB',blend_type='MULTIPLY');clouds.inputs[0].default_value=.64
    link(w,sky,clouds.inputs[1]);link(w,skytex,clouds.inputs[2])
    dome=node(w,'MixRGB');link(w,node(w,'LightPath').outputs['Is Camera Ray'],dome.inputs[0])
    link(w,bg.inputs[0].links[0].from_socket,dome.inputs[1]);link(w,clouds.outputs[0],dome.inputs[2]);link(w,dome.outputs[0],bg.inputs[0])
    area('Lunar backlight',(5,9,6),(0,0,0),'b3d4ff',1.21,5.5,kind='SUN')
    area('Open sky',(-3,-4,6),(0,0,.3),'b3d5ff',108,5.5)
    area('Blue hour strip',(-5.9,.75,3.6),(UX,UY,.7),'adcfff',95,3,.66)
    area('Snow bounce',(-1.8,-4.1,1.23),(UX,UY,.85),'dbedff',39,3.5,1.12)
    window=area('Shaded interior window',(C+1,D-.34,1.98),(C,1,1),'bcdcff',10.9,1.6,1.8)
    window.data.temperature=4550;window.data.use_temperature=True
    for s in (-1,1):
        x=C+s*1.03
        soffit_lamp=area('Soffit grazer',(x,-.307,TOP+.675),(x,-.079,TOP+.28),'ffc48c',.46,1.92,.067)
        heat_lights.append((soffit_lamp.data,.445,2.12))
    for name,pos,aim,col,lo,hi,s,a in [
       ('Grazing strip',(R-WALL-.17,1.437,1.87),(R-WALL,1.76,1.86),'ffbf79',.48,7,.061,2.29),
       ('Indirect floor',(C,1.95,FLOOR+.126),(C,1.95,3),'ffae60',0,172,4.22,2.72),
       ('Back cove',(C,D-.66,TOP-.13),(C,D-.23,1.32),'ffcd96',1.58,32,4.22,.26),
       ('Wall bounce',(C,1.78,1.95),(C,1,1),'ffbd83',.58,66,.886,0),
       ('Pendant pool',(C+.994,D-1.741,TOP-1.146),(C+.52,D-1.91,.46),'ffbf7d',.69,22,.5,.5),
       ('Floor edge',(C,.44,FLOOR+.319),(C,.35,.37),'ff902e',0,41,4.3,.6)]:
        l=area(name,pos,aim,col,lo,s,a,kind='AREA' if a else 'POINT')
        if name=='Pendant pool':l.visible_glossy=False
        heat_lights.append((l.data,lo,hi))
def render_pass(name,region=None,samples=None):
    if region:
        sc.render.use_border=True;sc.render.use_crop_to_border=True
        sc.render.border_min_x,sc.render.border_max_x,sc.render.border_min_y,sc.render.border_max_y=region
    else:sc.render.use_border=False
    cy.samples=samples or args.samples
    file=CACHE/(name+'.exr');sc.render.filepath=str(file);sc.render.image_settings.file_format='OPEN_EXR'
    sc.render.image_settings.color_depth='16';sc.render.image_settings.color_mode='RGB'
    log('begin',name,W,H,cy.samples)
    bpy.ops.render.render(write_still=True);log('end',name)
heat_lights=[];dimmers=[]
def pipework():
    copper=mat('Circulating water','879da7',.21,.035)
    pipe=thermal_tube('Continuous supply and return',LOOP,copper,False)
    pipe.visible_shadow=False
    jacket=glass(mat('Laminated tube sleeve','c4dff5',.13,.42,'83bfea',.084),.122,.69)
    for track in (feed,back):
        # The cut sleeve shares its axis with the section of the swept centreline inside the wall.
        a,b=next((u,v) for u,v in zip(track,track[1:]) if min(u[0],v[0])<=L<=max(u[0],v[0]) and abs(u[2]-PZ)<1.e-6)
        yy=a[1]+(b[1]-a[1])*(L-a[0])/(b[0]-a[0])
        assert abs(b[1]-a[1])<1e-6 and abs(b[2]-PZ)<1e-6
        x0=L-.112;x1=x0+.35
        # Open tubular sleeve with transparent cut faces and rolled collars.
        def skin(u,v):
            return x0+.35*u,yy+.064*cos(tau*v),PZ+.064*sin(tau*v)
        sheet('Service sleeve | clear jacket',4,64,skin,jacket,.005)
        for xx in (x0,x0+.023,x1-.02,x1):
            tube('Reveal ring',[(xx,yy+.063*cos(t),PZ+.063*sin(t)) for t in np.linspace(0,tau,60,endpoint=False)],.006,steel if xx in (x0,x1) else bronze,True)
    # Open centre fittings. Nothing occludes the bore of either glass channel.
    for xx,yy,zz in [q,p]:
        for along,diam,wire in [(.015,.038,.005),(.047,.037,.004),(.069,.037,.0035)]:
            tube('Compression nut',[(xx+along,yy+diam*cos(t),zz+diam*sin(t))
                 for t in np.linspace(0,tau,56,endpoint=False)],wire,steel if along<.065 else bronze,True)
    cy0=q[1]+(SUPPLY_Y-q[1])*blend5((branch_x-q[0]-.10)/.597)
    for dz in [-.018,.018]:
        tube('Retainer',[(branch_x+.036*cos(t),cy0+.036*sin(t),.471+dz)
             for t in np.linspace(0,tau,48,endpoint=False)],.0038,steel,True)

def landscape():
    rng=random.Random(119)
    def snowfield(u,v):
        x,y=(u-.5)*32,v*28-8
        z=.025*sin(2*x+.87*y)+.033*sin(y*1.8)+.018*cos(x*3-y*4.4)+.007*cos(x*12+y*17)+.004*sin(22*x-3*y)
        a=min(1,max(0,(y-1)*.29)+max(0,-x-4.38)+max(0,-y-1)*.46)
        return x,y,-.004+z*(.19+a)+a*(.074+.09*cos(x*.83+y*.36)+.113*sin(y*.56-x*.6)+.012*y)
    sheet('Unbroken snowpack',310,274,snowfield,snow)
    # Continue the surface beyond the original forward camera path.
    sheet('Near bank extension',98,62,lambda u,v: snowfield(u,-v*.48),snow)
    # Snow wraps around the back of the opening view, beyond the old set boundary.
    def side_bank(u,v):
        x=6.1+u*25.6;y=-21.1+v*34.1
        return x,y,-.071+.023*cos(y*2.1+x)*sin(y*3.6)+.041*sin(x*1.3)+(.92+.344*cos(.682*y)+.61*sin(.274*x+y*.34))*ease(x,6.3,12.6)+1.96*ease(x,12,29)
    sheet('Return | foothills',178,193,side_bank,snow)
    # Snow hugging the building edge and drifts at either side of the pad.
    for x,y,rx,ry,high in [(-4.87,-.66,1.44,.48,.135),(-4.38,-1.03,.62,.211,.081),(-2.86,-1.169,.73,.274,.061),(-1.34,-.81,.72,.48,.073),(1.34,-.179,1.95,.33,.075),(4.425,-.27,.96,.387,.121),(-.82,1.125,.48,1.06,.154)]:
        def drift(u,v):
            a=2*u-1;b=2*v-1
            t=high*(1-a*a-b*b+.11*sin(6*a+2*b)+.092*cos(12*b-6*a)+.06*cos(21*a-17*b))
            return x+a*rx,y+b*ry,t-.071*(a**10+b**10)
        sheet('Drift',62,27,drift,snow)
    # Terrain profiles and tinted aerial perspective, built beyond the set.
    for i,(y,z,sh,col) in enumerate([(70,8.32,2.45,'405883'),(47,5.35,1.84,'31486a'),(30,3.35,.97,'20344f')]):
        m=mat('Haze range',col,.93,0,col,.63)
        def hill(u,v):
            x=(u-.5)*124;yy=y-6*v
            d=sh*(.63*cos(.168*x+i*8)+.32*sin(.417*x-i)+.14*cos(.86*x+i*2)+.06*sin(2.4*x)+.035*sin(5.7*x))
            return x,yy,(z+d)*(1-v)-2.4*v
        sheet('Blue hour ridge',820,2,hill,m)
    # Layered subalpine conifers. Each bough has a branch fan, drooping tips and patchy snow.
    bark=pbr('Pine bark','1c1413','49423d',.91,3,26,grain=(6,6,.37))
    firs=[]
    for k in range(3):
        needle=mat('Needles','0c1b23',.83,0,['101d28','1a2d4b','2a4162'][k],.72)
        frost=mat('Snow on boughs',['7995bb','617697','445677'][k],.84,0,['162942','233b5d','2b4162'][k],.55)
        firs.append((needle,frost))
    def pine(x,y,z,h,k,detail=1):
        portrait=abs(x+5.98)<.001
        vv=[];ff=[];ids=[]
        def tri(a,b,c,typ):
            i=len(vv);vv.extend((a,b,c));ff.append((i,i+1,i+2));ids.append(typ)
        layers=int(15*detail+7)
        for level in range(layers):
            f=(level+rng.uniform(.1,.72))/layers
            n=int(detail*7+6-f*3);off=rng.random()*6
            for j in range(n):
                a=off+j*tau/n+rng.uniform(-.15,.15);dx=cos(a);dy=sin(a)
                r=(1-f)**.78*rng.uniform(.146,.254)
                top=f*.86+.117+rng.uniform(-.021,.025)
                def v(u,w,d):
                    return (x+h*r*(u*dx-w*dy),y+h*r*(u*dy+w*dx),z+h*(top+d*r+u*(.027-.077*(1-f))+.043*u**4*(1-f)))
                base=v(.01,0,.046);tip=v(1.,0,-.012)
                for side in (-1,1):
                    if not portrait:tri(base,v(.616,side*.206,-.07),tip,0)
                    steps=int(4+detail*5)
                    for l in range(steps):
                        u=l/steps;size=rng.uniform(.7,1.3);reach=.32*(1-u*.87)*size
                        t=v(min(u+.29,1.08),side*reach,-.122*size)
                        if not portrait:tri(v(u,0,.01),t,v(u+.24,side*.063,-.016),0)
                        if k==2:
                            tri(v(u,0,.05),v(u+.22,side*reach*.97,-.04),v(u+.28,0,.05),1)
                            continue
                        # Needle fans under lumpy, irregular curved clumps of fresh snow.
                        if rng.random()>.15:
                            zoff=rng.uniform(.024,.122);rw=rng.uniform(.037,.105)
                            prev=None
                            for ll in range(6 if k==0 else 4):
                                frac=ll/(5 if k==0 else 3); a0=u+.227*frac;w0=side*reach*.99*frac
                                rise=zoff-.115*frac+.019*sin(frac*pi)
                                width=rw*(.39+.66*sin(frac*pi))
                                if portrait:
                                    width=rw*(.04+.753*sin(frac*pi)**.65)
                                    rise-=.062*frac**4
                                ix=len(vv)
                                if k==0:
                                    vv.extend([v(a0+width*a,w0,rise-(.04 if portrait else .074)*(a*a)+rng.uniform(-.012,.012)) for a in [-1,-.62,-.26,.26,.62,1]])
                                else:vv.extend([v(a0-width,w0,rise-.055),v(a0,w0,rise),v(a0+width,w0,rise-.062)])
                                if prev is not None:
                                    for j0 in range(5 if k==0 else 2):
                                        ff.append((prev+j0,ix+j0,ix+j0+1,prev+j0+1));ids.append(1)
                                prev=ix
                        for q0 in range(13 if k==0 else 3):
                            it=rng.uniform(.09,1.04)
                            if portrait:
                                length=rng.uniform(.024,.112);drop=rng.uniform(-.271,-.087)
                                b0=u+.148*it;w0=side*reach*it
                                for i0 in range(3):
                                    dx=.024*cos(51*it+3.23*i0);dz=.043*sin(47*it+4*i0)
                                    tri(v(b0+dx,w0,-.044*it),v(b0+dx+.008,w0+.007,-.052*it),v(b0+1.7*dx+.076,w0+side*length,drop*.66+dz),0)
                            else:tri(v(u+.08*it,side*reach*it,-.047*it),v(u+(.104 if k==0 else .174)*it,side*reach*it,-.063*it),v(u+.19*it+.049,side*(reach*it+rng.uniform(.024,.112)),rng.uniform(-.271,-.087)*size),0)
        o=mesh('Norway spruce',vv,ff,firs[k][0],smooth=True);o.data.materials.append(firs[k][1])
        o.data.polygons.foreach_set('material_index',np.array(ids,dtype=np.int32))
        post('Trunk',(x,y,z-.46),(x,y,z+h*.95),.012*h,bark,.002,k=9,edge=0)
    for j in range(47):
        y=rng.uniform(15,27); x=rng.uniform(-18,16)
        pine(x,y,-.33,rng.uniform(2.914,4.56),2,.24)
    for x,y,h in [(-6.64,6.39,4.17),(-5.6,7.33,3.71),(-4.35,10.6,3.79),(-2.88,12.1,3.74),(-.68,8.9,4.27),(.11,9.4,3.52),(6.19,8.4,5.66),(7.26,7.77,4.89),(5.4,10.7,3.69),(8.65,9.44,5.3),(4.57,11.63,4.21)]:
        pine(x,y,.08,h,1,.86)
    for x,y,h in [(-5.98,2.46,4.23),(-1.78,4.106,3.76),(-1.03,3.8,2.97),(6.05,1.52,4.63),(5.964,3.97,3.62)]:
        pine(x,y,.025,h,0,1.21)
    # The right edge of the intake angle looks across this stand, away from the house.
    before=rng.getstate()
    for x,y,h in [(8.26,-1.45,4.7),(8.86,-2.8,3.12),(9.37,-4.04,5.72),(8.22,-6.21,4.31),(9.42,-7.16,3.6)]:
        pine(x,y,.17,h,1,.81)
    rng.setstate(before)
    # Split stone terrace and snow caps.
    rock=pbr('Rough fieldstone','2a3547','606976',.84,4,54,.37,.056)
    for j in range(3):
        x=-10-rng.random()
        while x<L-.11:
            width=min(L-.11-x,rng.uniform(.41,1.1))
            box('Boundary wall',(x+width/2,3.134+rng.uniform(-.022,.022),.084+j*.222),(width-.005,.432,.221),rock,.032,(0,rng.uniform(-.02,.02),0))
            x+=width
    # Wind scour: the cover is thin at the front edge, deeper against the lee side.
    def snowbank(u,v):
        x=-10+u*(10+L-.11)
        n=.009*sin(7.5*x+.7)+.008*cos(17.8*x)+.004*sin(48*x)
        edge=2.905+.016*cos(5.8*x)+.021*sin(3*x+.56)+n
        y=edge+(.56+.021*cos(8*x))*v
        z=.64+(.041+.016*cos(4*x)+n)*sin(pi*v)**.52+.003*sin(72*x+v*7)+.006*cos(19*x-4*v)
        return x,y,z
    sheet('Wind-swept terrace',480,32,snowbank,snow,.028)

def condenser():
    global fan, shell, ghost, pad, fan_origin
    case=pbr('Powder coat | oyster grey','b5bcc2','dce2e4',.38,88,180,.031,.003,.25)
    grate=pbr('Weather guard','242a32','42494d',.36,88,210,.05,.002,.43)
    fin=mat('Blade | satin graphite','798896',.28,.44)
    trim=mat('Rolled edge','8897a0',.28,.69)
    black=mat('Shadow line','0a1016',.44)
    shield=glass(mat('Frosted enamel','a0c1d9',.19,.62,'8fc6ef',.082),.132,.96)
    ghosttrim=glass(mat('X-ray rolled rim','b2cee5',.18,.5,'9fd5fd',.264),.29,.99)
    haze=glass(mat('Reflective veil','8398ac',.14,.53,'a7d9fe',.07),.112,.74)
    pad=pbr('Broomed concrete','747984','c4c6ca',.74,8,107,.28,.011)
    shell=[];ghost=[];fan=[]
    def panel(n,xyz,size,m,b=.008,rot=0,group=shell):
        o=box(n,trans(*xyz),size,m,b,(rot,0,TURN),4);group.append(o);return o
    def arc(n,x,y,z,r,rad,m,group=shell):
        o=tube(n,[trans(x+r*cos(t),y,z+r*sin(t)) for t in np.linspace(0,tau,100,endpoint=False)],rad,m,True)
        group.append(o)
    def disk(n,x,y,z,r,d,m,g=shell):
        o=post(n,trans(x,y+d/2,z),trans(x,y-d/2,z),r,m,k=56,edge=min(.006,d*.3))
        g.append(o)
    u=UNIT_W/2;w=UNIT_D/2;h=UNIT_H/2
    fixed=[]
    panel('Plinth',(0,0,-UZ+.045),(UNIT_W+.296,UNIT_D+.294,.136),pad,.023,group=fixed)
    for x in (-.742,.742):
        panel('Bracket',(x,0,-.634),(.129,.61,.153),steel,.015,group=fixed)
        panel('Shoe',(x,0,-.685),(.228,.706,.031),trim,.008,group=fixed)
        panel('Isolator',(x,0,-.703),(.224,.713,.021),black,.007,group=fixed)
        for i in (-1,1):
            for j in (-1,1):
                a=trans(x+i*.084,j*.313,-.672);post('Anchor',a,Vector(a)+Vector((0,0,.023)),.018,coal,k=6)
    panel('Drain pan',(0,0,-h+.019),(UNIT_W,UNIT_D,.064),steel,.017,group=fixed)
    panel('Carcass',(0,.090,.009),(UNIT_W-.03,.495,UNIT_H-.05),case,.039)
    panel('Raked top',(0,0,h-.015),(UNIT_W+.024,UNIT_D+.026,.049),case,.017)
    panel('Top return',(0,-w-.005,h-.041),(UNIT_W-.021,.021,.027),trim,.007)
    panel('Corner return',(-u+.027,0,0),(.068,UNIT_D,UNIT_H-.05),case,.019)
    panel('Service panel',(u*.603,-.26,0),(u*.786,.201,UNIT_H-.102),case,.017)
    panel('Panel reveal',(.188,-w+.01,0),(.044,.036,UNIT_H-.093),black,.004)
    panel('Lower return',(0,-w+.008,-h+.056),(UNIT_W-.02,.048,.047),case,.011)
    for j in range(18):
        panel('Heat sink slot',(-u-.008,.049,.449-j*.052),(.012,.459,.028),grate,.005)
    for i in (-1,1):
        for j in (-1,1):
            disk('Countersunk bolt',u*.60+i*.328,-w-.014,j*.451,.011,.009,trim)
    # Return flanges and a recessed intake screen. Air enters from positive local Y.
    panel('Intake well',(-.386,w+.001,0),(1.088,.036,.943),black,.017)
    for j in range(43):
        panel('Inlet fin',(-.896+.0243*j,w+.021,0),(.009,.019,.886),grate,.003)
    for j in range(16):
        panel('Back rail',(-.388,w+.034,(j-7.5)*.0578),(1.053,.012,.009),trim,.003)
    for sign in (-1,1):
        panel('Inlet rim',(-.388+sign*.535,w+.031,0),(.028,.035,.951),case)
        panel('Inlet hem',(-.388,w+.031,sign*.468),(1.087,.035,.025),case)
        panel('Rolled side edge',(-u-.006,sign*.315,0),(.016,.025,1.014),trim,.006)
        for z in (-.474,.474):
            shell.append(post('Shoulder screw',trans(-u-.012,.294*sign,z),trans(-u-.022,.294*sign,z),.012,trim,k=24))
            shell.append(post('Hex recess',trans(-u-.022,.294*sign,z),trans(-u-.023,.294*sign,z),.005,black,k=6,edge=0))
            disk('Tool recess',u*.60+sign*.328,-w-.0194,.451*(1 if z>0 else -1),.004,.002,coal)
    panel('Rear service skin',(.561,w-.003,0),(.748,.044,.994),case,.014)
    for j in range(18):
        panel('Bent slot return',(-u-.014,.05,.459-j*.052),(.015,.458,.007),trim,.003,.045)
    for side in (-1,1):
        panel('Crystal rebate',(side*.96,-.347,0),(.011,.009,1.009),ghosttrim,.004,group=ghost)
        panel('Laminated seam',(side*.973,0,.492),(.012,.654,.012),haze,.005,group=ghost)
    # Fan and guards.
    x=-u*.402
    panel('Shroud',(x,-.216,.0),(1.116,.074,1.011),grate,.027)
    disk('Inlet',x,-.264,0,.485,.016,black)
    arc('Venturi',x,-.29,0,.482,.017,trim)
    arc('Shadow bevel',x,-.282,0,.457,.013,coal)
    fan_origin=Vector(trans(x,-.305,0))
    for j in range(5):
        def blade(u,v):
            a=j*tau/5-.61*u+.632*v*(.67+.55*u)
            r=.064+u*(.394-.106*(v-.5)**2)
            return (r*cos(a),.036*(v-.5)+.008*sin(u*pi),r*sin(a))
        o=sheet('Swept blade',18,10,blade,fin,.007)
        o.location=fan_origin;o.rotation_euler.z=TURN;fan.append(o);shell.append(o)
    disk('Fan hub',x,-.318,0,.116,.045,grate)
    disk('Fan cap',x,-.341,0,.083,.015,fin)
    for j in range(5):
        a=j*tau/5;disk('Hub fastening',x+.094*cos(a),-.343,.094*sin(a),.009,.012,trim)
    for i in (-1,1):
        panel('Vertical surround',(x+i*.556,-w,.006),(.036,.055,.999),grate,.008)
        panel('Horizontal surround',(x,-w,i*.485),(1.13,.055,.041),grate,.01)
    for j in range(17):
        z=(j-8)*.056
        panel('Extruded louver',(x,-w-.024,z),(1.103,.043,.015),grate,.004,.133)
        panel('Louver sheen',(x,-w-.045,z+.006),(1.092,.004,.003),trim,.001)
    for i in (-1,1):panel('Brace',(x+i*.282,-w-.009,0),(.013,.016,.96),coal,.004)
    panel('Frost housing',(0,0,0),(UNIT_W,UNIT_D,UNIT_H),shield,.046,group=ghost)
    panel('Glass lid',(0,0,h-.014),(UNIT_W+.027,UNIT_D+.025,.046),ghosttrim,.021,group=ghost)
    for i in (-1,1):
        panel('Tinted end cap',(i*(u-.016),0,0),(.034,UNIT_D,UNIT_H-.036),ghosttrim,.014,group=ghost)
        panel('Glass edge',(0,-w,i*.513),(UNIT_W-.052,.019,.027),ghosttrim,.007,group=ghost)
    panel('Service reveal',(.186,-w,0),(.012,.019,1.031),ghosttrim,.005,group=ghost)
    # An unmarked rolled rim remains. Grille, blades and fasteners fade as one assembly.
    # No connecting tube across the heat transfer gap.
    air=mat('Collector | blue','4ca6c7',.22,.27,'229eff',1.14)
    water=mat('Water side','7797ae',.18,.04)
    for curve,shader,r,cyclic in [(COLD,air,.0215,True),(WATER,water,.0265,False)]:
        shader.cycles.emission_sampling='NONE'
        o=tube(shader.name,curve,r,shader,cyclic,res=14) if cyclic else thermal_tube(shader.name,curve,shader,True)
        o.visible_shadow=False;ghost.append(o);hidden_detail.append(o)
    return water

def turn(a):
    for o in fan:o.rotation_euler=(0,-a,TURN)

def rotor_angle(frame):
    # Integral of the rotor speed. One blade pitch takes ~6.3 frames at full speed.
    n=frame-1;v0=3.62;v1=11.45;stop=35.
    acc=(v1-v0)/stop
    return radians(v0*n+.5*acc*n*n if n<stop else (v0+v1)*.5*stop+v1*(n-stop))
def alpha_channels():
    # Delay internals relative to the opaque shell so the grille can dissolve first.
    channels=[]
    for ob in hidden_detail:
        m=ob.data.materials[0]
        shader=m.node_tree.nodes['Material Output'].inputs[0].links[0].from_socket
        mx=node(m,'MixShader')
        link(m,node(m,'BsdfTransparent').outputs[0],mx.inputs[1])
        link(m,shader,mx.inputs[2]);surface(m,mx.outputs[0]);channels.append(mx.inputs[0])
    return channels

def sm(u):
    u=np.clip(u,0,1);return u*u*(3-2*u)
def ease(t,a,b):
    v=min(1.,max(0.,(t-a)/(b-a)));return v*v*(3-2*v)
def color(*v):return np.asarray(v,dtype='f')
def read(n):
    im=bpy.data.images.load(str(CACHE/(n+'.exr')),check_existing=False)
    w,h=im.size;a=np.empty((h,w,4),'f');im.pixels.foreach_get(a.ravel())
    bpy.data.images.remove(im)
    return np.ascontiguousarray(a[::-1,:,:3])
def blr(a,k):
    if k<1:return a
    for axis in (0,1):
        pad=[(0,0)]*a.ndim;pad[axis]=(k+1,k)
        c=np.cumsum(np.pad(a,pad,mode='edge'),axis=axis,dtype=np.float32)
        a=(c[2*k+1:]-c[:-2*k-1])/(2*k+1) if axis==0 else (c[:,2*k+1:]-c[:,:-2*k-1])/(2*k+1)
    return a
def blur(a,k,step=1):
    # Two separable boxes approximate an optical blur. Bilinear upscale for large kernels.
    w=a.shape[1];h=a.shape[0]
    if step==1:return blr(blr(a,k),k)
    sample=a[:h//step*step,:w//step*step].reshape(h//step,step,w//step,step,-1).mean(axis=(1,3))
    c=blur(sample,max(1,round(k/step)))
    def indices(l):
        u=np.clip((np.arange(l,dtype='f')+.5)/step-.5,0,l//step-1.0001)
        ix=u.astype(int);return ix,(u-ix).astype('f')
    x,u=indices(w);y,v=indices(h)
    b=c[:,x]*(1-u[None,:,None])+c[:,x+1]*u[None,:,None]
    result=b[y]*(1-v[:,None,None])+b[y+1]*v[:,None,None]
    return result if a.ndim==3 else result[:,:,0]
ratio=W/1920
Y,X=np.ogrid[:H,:W];X=(X.astype('f')+.5)/ratio;Y=(Y.astype('f')+.5)/ratio
def polygon(poly):
    pts=np.array(poly)/ratio;ctr=pts.mean(axis=0)
    a=np.full((H,W),10000.,'f')
    for u,v in zip(pts,np.roll(pts,-1,axis=0)):
        n=(v-u)[::-1]*color(1,-1);n*=np.sign(n@(ctr-u))/np.linalg.norm(n)
        a=np.minimum(a,(X-u[0])*n[0]+(Y-u[1])*n[1])
    return a
def air_setup():
    """Two C1-continuous cubic arcs per streamline. Their endpoints are on the rear face."""
    rng=np.random.default_rng(831)
    out=[]
    for j in range(22):
        h=(j+rng.uniform(.08,.92))/22
        depth=rng.uniform(2.38,2.96)
        end=trans(-.62+.28*h,.39,.28*(h-.53))
        # Lower streams roll behind the side; upper ones descend past the rear rim.
        joint=np.array([-4.38+.93*h,1.36+.40*h,1.025+.54*h])
        tangent=np.array([.435-.099*h,-.12,-.215-.214*h])
        spline=[(-6.84,depth,1.88+1.04*h),
                (-5.81,depth+.46,1.65+.441*h+.06*cos(h*5.8)),
                joint-tangent,joint,joint+tangent,(-3.80+.475*h,1.194,.587+.481*h),end]
        out.append((np.asarray(spline,dtype="f"),rng.uniform(0,tau),h,
                    rng.uniform(.86,1.17),rng.uniform(.62,1.5)))
    return out
def wind_trace(track,controls,phase,h,speed,width,t,offset):
    # A spatially continuous moving light texture integrated over the shutter.
    # No sparse moving particles. The finite train has a trailing edge, not a global fade.
    u=np.linspace(0,1,1580,dtype='f')
    v=np.minimum(1,u/.58)
    x=(1-v)**3;y=3*v*(1-v)**2;z=3*v*v*(1-v)
    nd=controls[0,:,None]*x+controls[1,:,None]*y+controls[2,:,None]*z+controls[3,:,None]*v**3
    v=np.maximum(0,(u-.58)/.42)
    nd+=(controls[3,:,None]*((1-v)**3-1)+controls[4,:,None]*3*v*(1-v)**2
          +controls[5,:,None]*3*v*v*(1-v)+controls[6,:,None]*v**3)
    # Project the actual cubic, then soften its luminance at the back grille.
    nd=(path.project(frame-1+offset,nd.T).T*ratio).astype("f")
    wave=8.5*u-3.93*t+phase
    breeze=np.sin(pi*u)**2
    nd[0]+=ratio*breeze*(10.1*np.cos(wave*.71)+6.1*np.sin(9*u-2.86*t+3.7*h))
    nd[1]+=ratio*breeze*(10.8*np.sin(wave)+14.4*np.sin(7*u-3.27*t+5.82*h))
    x,y=nd
    s=u**.89
    # Time-varying stream width and long overlapping luminous filaments average
    # short-scale variation over 0.22 frames. The end of the train travels rearward.
    density=np.zeros_like(u)
    for dt in np.linspace(-.11,.11,7):
        tau0=t+dt/24.
        front=(tau0-1.94-.051*h)/.403
        tail=sm((u-front+.076)/.148)
        p=s-(.46*tau0+.075*tau0*tau0)*speed
        density+=tail*(.081+.376*(.5+.5*np.cos(14.2*p+phase))**3+
                       .146*(.5+.5*np.cos(30.2*p+.61*phase))**6)
    # Uniform optical energy along the full curve independent of vertex spacing.
    density*=np.hypot(np.gradient(x),np.gradient(y))*(.85/7)*sm(u/.145)*(1-sm((u-.953)/.048))
    radius=1.85*(width*(1.13+.36*np.sin(7.7*u-4.25*t+phase))+.28)*ratio
    ix=np.floor(x).astype(int);iy=np.floor(y).astype(int)
    for dx in (0,1):
        xx=ix+dx
        for dy in (0,1):
            yy=iy+dy;ok=(xx>=0)&(xx<track.shape[1])&(yy>=0)&(yy<track.shape[0])
            val=density*(1-np.abs(x-xx))*(1-np.abs(y-yy))*radius
            np.add.at(track,(yy[ok],xx[ok]),val[ok])
def streaks(base,t,paths,unit):
    if t>=2.39:return
    w=W;track=np.zeros((H,w),'f')
    exposures=1 if draft else 5
    for offset in ((np.arange(exposures)+.5)/exposures-.5)*.22:
        for stream in paths:wind_trace(track,*stream,t+offset/24,offset)
    track/=exposures
    # Keep the outermost sources soft and below the logo reserve as the lens passes them.
    track*=1-sm((Y-810)/112)
    track*=1-sm((548-X)/191)*(1-sm((Y-148)/158))
    d=-unit[:,:w]
    # The visible part turns away before the ray meets the rear lip.
    beam=blur(track,max(1,round(1.35*ratio)))*sm((d+3)/29)
    filaments=blur(track,max(1,round(2.7*ratio)))*sm((d+6)/37)
    halo=blur(beam,round(10*ratio),3)
    wide=blur(beam,round(28*ratio),6)
    base[:,:w]+=beam[:,:,None]*color(.321,.832,1.48)+filaments[:,:,None]*color(.13,.519,1.14)
    base[:,:w]+=halo[:,:,None]*color(.054,.379,.89)+wide[:,:,None]*color(.052,.185,.425)

def flakeset():
    # The same three snowfall layers as the wide, backprojected into world space.
    rng=np.random.default_rng(871)
    eye,aim,axes,_=path.pose(143)
    out=[]
    for layer,n,rad,speed,z in [(0,275,1.24,43,19.2),(1,138,1.81,79,14.3),(2,37,4.21,131,10.2)]:
        for j in range(n*3):
            a=rng.uniform(-680,2690);b=rng.uniform(-545,1645)
            r=rng.uniform(.48,1.19)*rad;s=rng.uniform(.73,1.41)*speed
            phase=rng.random()*tau;brightness=rng.uniform(.48,1.33)
            dist=z+rng.uniform(-1.02,1.02)
            pt=eye+np.array([(a-960)/path.FP,(540-b)/path.FP,1.])@axes*dist
            out.append((*pt,r,s,phase,brightness,layer,dist))
    return np.array(out).T
def snowfall(base,t,flakes,house,unit):
    a,b,h,rad,speed,phase,light,layer,dist=flakes
    def fall(t):
        time=t-5.5
        s=speed*dist/path.FP
        xyz=np.stack([a+time*s*.212+s*.201*np.sin(phase+1.879*t),b,
                      h-time*s-np.sin(phase+2.46*t)*s*.054],1)
        n=t*24
        eye,_,axes,_=path.pose(n)
        return path.project(n,xyz),xyz[:,2],(xyz-eye)@axes[2]
    uv,z,d=fall(t)
    # Exposure of a moving point through a 79.2 degree shutter.
    travel=fall(t+.11/24)[0]-fall(t-.11/24)[0]
    for n in np.where((z>.19)&(z<8.5)&(d>3.8)&(uv[:,0]>0)&(uv[:,0]<1920)&(uv[:,1]>0)&(uv[:,1]<1080))[0]:
        x,y=uv[n];vx,vy=travel[n]
        xx=int(x*ratio);yy=int(y*ratio)
        dim=ease(d[n],3.8,7.7)*ease(z[n],.19,.66)
        alpha=light[n]*(.45 if layer[n]==0 else .51 if layer[n]==1 else .128)*dim
        alpha*=ease(-house[yy,xx],2,30)*ease(-unit[yy,xx],2,27)
        alpha*=ease(min(x,y,1920-x,1080-y),0,25)*(1-ease(y,718,947))
        if alpha<.001:continue
        r=min(4.3,rad[n]*(dist[n]/d[n])**.55)
        stretch=max(.001,math.hypot(vx,vy));rx=math.hypot(r,.424*stretch)
        k=int((2.7*rx+1)*ratio+3)
        i=max(0,yy-k);j=max(0,xx-k);l=min(yy+k+1,H);m=min(xx+k+1,W)
        sy=Y[i:l]-y;sx=X[:,j:m]-x
        vx/=stretch;vy/=stretch
        gauss=np.exp(-(((sx*vx+sy*vy)/rx)**2+((sy*vx-sx*vy)/r)**2))
        gauss*=sm((-house[i:l,j:m]-1)/11)*sm((-unit[i:l,j:m]-1)/11)
        base[i:l,j:m]+=gauss[:,:,None]*color(.67,.82,1.)*(alpha*r/rx)
from transfer_v7 import transport, water_pattern
thermal=[];hidden_detail=[]
def thermal_tube(n,pts,m,receiver):
    # A clear wall and a liquid bore share every centreline sample, even through the sleeves.
    arr=np.array(pts);arc=np.r_[0,np.cumsum(np.linalg.norm(np.diff(arr,axis=0),axis=1))]
    samples=np.linspace(0,arc[-1],1+math.ceil(arc[-1]/(.0036 if receiver else .007)))
    def at(s):return np.stack([np.interp(s,arc,v) for v in arr.T],axis=1)
    # Symmetric arc-length differences avoid pinched highlights on the return bends.
    pts=at(samples)
    tang=at(samples+.013)-at(samples-.013)
    norm=lambda x:x/np.maximum(np.linalg.norm(x,axis=1)[:,None],1.e-9)
    tang=norm(tang)
    tang[0]=[-1,0,0] if receiver else [1,0,0]
    tang[-1]=[1,0,0] if receiver else [-1,0,0]
    side=np.array([0.,0.,1.])
    vec=[]
    for t in tang:
        side=side-t*np.dot(side,t);side/=np.linalg.norm(side);vec.append(side)
    a=np.array(vec);b=np.cross(tang,a)
    k=32 if receiver else 28
    ring=np.arange(k)*tau/k
    normals=a[:,None]*np.cos(ring)[None,:,None]+b[:,None]*np.sin(ring)[None,:,None]
    i=np.arange((len(pts)-1)*k);j=i+1-(i%k==k-1)*k
    faces=np.stack([i,j,j+k,i+k],axis=1).tolist()
    def sweep(label,shader,r):
        verts=pts[:,None,:]+r*normals
        ob=mesh(label,verts.reshape(-1,3).tolist(),faces,shader,smooth=True)
        ob.visible_shadow=False
        return ob
    cladding=glass(mat(n+' | clear wall','94b3c4',.145,.27,'bcd1d6',.064),.09,.77,'fffafa',.11)
    bs(cladding).inputs['Coat Weight'].default_value=.73
    wall=sweep(n+' | annulus',cladding,.034 if receiver else .035)
    # A long reflection in the polished outside wall, independent of the liquid.
    rim=wall.data.attributes.new('reflection','FLOAT_VECTOR','POINT')
    line=normals[:,:,2]-.67
    highlight=np.exp(-np.square(line/.108))+.21*np.exp(-np.square((line+1.4)/.125))
    refl=(.077+1.24*highlight[:,:,None])*color(.58,.81,.93)
    rim.data.foreach_set('vector',np.ascontiguousarray(refl,dtype='f').ravel())
    sock=node(cladding,'Attribute');sock.attribute_name='reflection'
    link(cladding,sock.outputs['Vector'],bs(cladding).inputs['Emission Color'])
    bs(cladding).inputs['Emission Strength'].default_value=1.
    cladding.cycles.emission_sampling='NONE'
    if receiver:ghost.append(wall);hidden_detail.append(wall)
    m.cycles.emission_sampling='NONE'
    m0=bs(m).inputs
    m0['Coat Weight'].default_value=.56
    m0['Coat Roughness'].default_value=.12
    m0['IOR'].default_value=1.333
    o=sweep(n,m,.0245 if receiver else .0257)
    if not receiver:
        # Audit the true mesh centroids, including every ring around both bends and the wall.
        def centers(obj):
            xyz=np.empty(len(obj.data.vertices)*3,'f')
            obj.data.vertices.foreach_get('co',xyz)
            return xyz.reshape(len(pts),k,3).astype(float).mean(1)
        liquid,jacket=centers(o),centers(wall)
        err=np.linalg.norm(liquid-jacket,axis=-1)
        assert err.max()<1.e-6
        import json
        normal=(pts[:,0]>=L-.112)&(pts[:,0]<=L+.238)
        offsets=[]
        for yy in (SUPPLY_Y,BACK_Y):
            v=liquid[normal&(np.abs(pts[:,1]-yy)<.10)]
            offsets.append(float(np.max(np.hypot(v[:,1]-yy,v[:,2]-PZ))))
        assert max(offsets)<1.e-6
        (QC/'centerline.json').write_text(json.dumps(dict(rings=len(err),max_mesh_delta_m=float(err.max()),max_sleeve_delta_m=offsets),indent=2)+'\n')
        np.savez(QC/'circuit.npz',xyz=pts,s=samples,feed=arc[len(feed)-1],floor=arc[len(feed)+len(runs)-2])
    if receiver:
        x,y,z=pts.T;local=(x-UX)*cos(TURN)+(y-UY)*sin(TURN)
        tt=2.481+.641*sm((.264-(z-UZ))/.45)+.665*sm((local-.306)/.693)
    else:tt=np.interp(samples,arc[[0,len(feed)-1,len(feed)+len(runs)-2,-1]],[3.8,4.176,5.11,5.56])
    for name,socket in [('water_dye',m0['Base Color']),('water_light',m0['Emission Color'])]:
        o.data.attributes.new(name,'FLOAT_VECTOR','POINT')
        attr=node(m,'Attribute');attr.attribute_name=name
        link(m,attr.outputs['Vector'],socket)
    m0['Emission Strength'].default_value=1.
    thermal.append((o,tt,receiver,samples[:,None],normals,pts,wall,refl))
    return o
def heating(t):
    for ob,tt,rec,s,normals,pts,wall,refl in thermal:
        dt=.16 if rec else np.where(tt<=4.176,.024,np.where(tt<5.11,.019,.028))
        v=sm((t-tt+dt)/(2*dt))[:,None]
        # Cool water recirculates at a lower temperature on the return.
        weight=1. if rec else (1-.31*sm((tt-5.08)/.252))[:,None]
        eye=path.pose(t*24)[0]
        look=eye-pts
        look/=np.linalg.norm(look,axis=1)[:,None]
        front=np.clip((normals*look[:,None,:]).sum(2),0,1)
        # The light path through the water is shorter near the glass edge.
        body=.115+.885*front**1.45
        dry=color(.116,.23,.33) if rec else color(.062,.106,.132)
        amber=color(.83,.124,.012) if rec else color(.76,.108,.0075)
        dye=dry+(amber-dry)*v[...,None]
        rate=.57 if rec else 1.39
        wave=s-rate*t
        # Vary the highlights along true arc length, with a shallow travelling caustic.
        wavelength=.46 if rec else 1.28
        angle=tau*wave/wavelength+.86*normals[:,:,2]+.44*np.sin(s*4.8-3.76*t)
        ripple=(.5+.5*np.cos(angle))**6
        crest=(.5+.5*np.cos(angle*.50+1.1))**16
        sliver=(.5+.5*np.cos(angle+.51))**15
        trace=np.exp(-((normals[:,:,2]-.27-.24*np.sin(8.9*wave))/.17)**2)
        pattern=(.12*ripple+.297*crest+.24*sliver+.68*trace*(.27+.73*ripple))
        cool=color(.023,.117,.21) if rec else color(.004,.012,.021)
        hot=color(.87,.145,.004) if rec else color(.867,.125,.002)
        base=cool+(hot*weight[...,None]-cool)*v[...,None] if not rec else cool+(hot-cool)*v[...,None]
        glint=color(.91,.506,.154) if rec else color(.787,.396,.108)
        e=base*body[...,None] + glint*(v*body*pattern)[...,None]
        e+=color(.22,.297,.252)*(v*(1-v)*3.3*body)[...,None]
        e+=color(.053,.148,.205)*((1-v)*trace*front)[...,None]
        if not rec:
            # Water travels along the swept mesh. Rotationally symmetric shading
            # prevents a highlight from pulling the apparent bore off the elbow.
            u=s-1.31*(t-3.8)
            phi=tau*u/1.32+.35*np.sin(tau*u/2.64)
            wavefront=(.5+.5*np.cos(phi))**5
            caustic=(.5+.5*np.cos(2*phi-.84))**13
            ripple=(.5+.5*np.cos(3*phi+.97))**7
            glint=.82*wavefront+.43*caustic+.105*ripple
            glint=water_pattern(glint,u,s)
            hot=color(.185,.026,.001)+glint[...,None]*color(1.22,.354,.020)
            water=hot*(body*weight)[...,None]
            e=e*(1-v[...,None])+water*v[...,None]
            dye=dry+(color(.41,.069,.003)+glint[...,None]*color(.45,.15,.011)-dry)*v[...,None]
            # On warmed sections suppress the long static streak on top of the tubing.
            rim=.07+.17*np.exp(-((front-.46)/.17)**2)
            jacket=refl*(1-v[...,None])+color(.58,.81,.93)*(v*rim)[...,None]
            wall.data.attributes['reflection'].data.foreach_set('vector',np.ascontiguousarray(jacket,dtype='f').ravel())
            wall.data.update()
        dye=dye*(.42+.58*body)[...,None]
        for name,data in [('water_light',e),('water_dye',dye)]:
            ob.data.attributes[name].data.foreach_set('vector',np.ascontiguousarray(data,dtype='f').ravel())
        ob.data.update()
    blend=lambda a,b,u:tuple(i+(j-i)*u for i,j in zip(rgb(a),rgb(b)))
    for l,a,b in heat_lights:
        delay=.51*ease(bpy.data.objects[l.name].location.z,.47,3.12)
        u=ease(t,4.401+delay,5.909+.14*delay)
        l.energy=a+u*(b-a)
        l.use_temperature=True
        l.temperature=4550-1630*u
        l.color=blend('b5d2fa','fff0e3',u)[:3]
    u=ease(t,4.86,5.977)
    for inp,a,b in dimmers:inp.default_value=a+u*(b-a)
    finish(warm,blend('c6e1fb','ffbe80',u),.028+u*.886)
def project_many(v):return path.project(frame-1,v)*ratio
def mask(pts):
    q=sorted(set(map(tuple,project_many(pts))))
    def chain(pts):
        rows=[]
        for p in pts:
            while len(rows)>1:
                x,y=rows[-2];a,b=rows[-1]
                if (a-x)*(p[1]-y)-(p[0]-x)*(b-y)>1.e-6:break
                rows.pop()
            rows.append(p)
        return rows[:-1]
    return polygon(np.array(chain(q)+chain(q[::-1]),dtype='f'))
def mattes():
    unit=mask(path.unit(path.hull([-.988,-.361,-.56],[.988,.369,.575])))
    house=mask(np.r_[path.hull([L-.13,-.16,0],[R+.13,D+.12,TOP+.14]),
              path.hull([C-HOUSE_W/2-.48,-.49,TOP],[C+HOUSE_W/2+.48,D+.46,TOP+.235]),
              [[C,-.51,TOP+1.49],[C,D+.42,TOP+1.49]]])
    return house,unit
def process(a,f):
    t=(f-1)/24
    house,unit=mattes()
    far=sm((-np.maximum(house,unit)-2.5)/46)*(1-sm((Y-518)/316))
    a+=(blur(a,max(1,round(4*ratio)),2)-a)*(far*.823)[:,:,None]
    a+=far[:,:,None]*(.20+.403*np.exp(-np.square((Y[:,:,None]-349)/218)))*color(.015,.029,.061)
    a*=1-(.35*far)[:,:,None]
    if t<2.41:streaks(a,t,paths,unit)
    snowfall(a,t,flakes,house,unit)
    roll=sm((Y-812)/257)
    base_vig=(1-.128*((X-950)/1060)**2-.09*((Y-485)/615)**2)*(1-.614*roll)
    interior=sm((house-49)/55)
    a*=1-(interior*(1-ease(t,4.54,5.92))*.118)[:,:,None]
    knee=sm((np.max(a,axis=2)-.79)/1.49)
    source=a*knee[:,:,None]
    a+=blur(source,round(7*ratio),4)*.062+blur(source,round(20*ratio),8)*.028
    # Slightly compress orange scatter at grazing angles, while retaining glass glints.
    transport(a,t,ratio)
    a*=base_vig[:,:,None]
    if t>4.35:
        p=px((C+.994,D-1.741,TOP-.85))/ratio
        scale=12.48/path.spline(f-1)[2]
        shade=sm((112-np.abs(X-p[0])/scale)/27)*sm((64-np.abs(Y-p[1])/scale)/24)
        bright=np.max(a,axis=2)
        shoulder=.61+.44*(1-np.exp(-np.maximum(bright-.61,0)/.44))
        a*=1-(shade*np.maximum(0,1-shoulder/np.maximum(.001,bright)))[:,:,None]
    buf[:,:,:3]=np.maximum(a[::-1],0)
    im.pixels.foreach_set(buf.ravel());im.update()
    sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB';sc.render.image_settings.color_depth='8'
    sc.render.image_settings.compression=26
    im.save_render(str(target/('f%04d.png'%f)),scene=sc)
engine();finishes();architecture();furnish();lights();pipework();condenser();landscape()
sc.render.use_motion_blur=True
sc.render.motion_blur_shutter=.22
cy.seed=4827;cy.use_animated_seed=False
if draft:cy.max_bounces=2;cy.diffuse_bounces=1;cy.glossy_bounces=1
cam.data.dof.use_dof=True
for f in range(-1,147):
    eye,aim,orient,focus=path.pose(f-1)
    dx,dy=path.shift(f-1)
    cam.data.shift_x=-dx/1920.
    cam.data.shift_y=dy/1920.
    for prop in ('shift_x','shift_y'):cam.data.keyframe_insert(prop,frame=f)
    cam.location=eye
    cam.rotation_euler=(math.acos(-orient[2,2]),0,-math.atan2(orient[2,0],orient[2,1]))
    cam.keyframe_insert('location',frame=f);cam.keyframe_insert('rotation_euler',frame=f)
    cam.data.dof.focus_distance=focus
    cam.data.dof.aperture_fstop=4.3+7.2*ease(focus,4.1,7.5)
    for prop in ('focus_distance','aperture_fstop'):cam.data.dof.keyframe_insert(prop,frame=f)
    turn(rotor_angle(f))
    for o in fan:o.keyframe_insert('rotation_euler',frame=f)
paths=air_setup();flakes=flakeset()
im=bpy.data.images.new('Delivery',width=W,height=H,alpha=True,float_buffer=True)
buf=np.ones((H,W,4),'f')
target=WORK/'png_v7' if args.action=='finish' else CACHE/'draft' if draft else QC/args.out
target.mkdir(parents=True,exist_ok=True)
frames=args.frames if args.action=='preview' else range(1,145)
channels=alpha_channels()
# Measure the bevelled pad as well as its conservative oriented bounding box.
bpy.context.view_layer.update()
foundation=bpy.data.objects['Plinth'].evaluated_get(bpy.context.evaluated_depsgraph_get())
pad_vertices=np.array([list(foundation.matrix_world@v.co) for v in foundation.data.vertices])

def capture(transparent):
    for o in shell:o.hide_render=transparent
    for o in ghost:o.hide_render=not transparent
    render_pass('moving')
    return read('moving')
# Frame 51 is the first one in the transfer window. Keep two handle frames.
# The softened exterior elbow and floor water run through the last frame.
if args.reuse_verified:
    import json,shutil
    proof=json.loads((QC/'pixel_match.json').read_text())
    assert args.action=='finish' and args.pct==100 and args.samples==32
    assert proof['max_channel_delta']<=1 and proof['frame']==1
for frame in frames:
    if args.resume and (target/('f%04d.png'%frame)).exists():continue
    sc.frame_set(frame);t=(frame-1)/24.
    shell_alpha=1-ease(frame,40,49)
    for chan in channels:chan.default_value=ease(frame,47,53)
    heating(t)
    bpy.context.view_layer.update()
    assert np.linalg.norm(px((UX,UY,UZ))-project_many((UX,UY,UZ)))<.06
    # Include both viewport projection and 3D camera evaluation in the final audit.
    if not draft:
        import json
        with (QC/('projection_'+args.action+'.jsonl')).open('a') as fp:
            print(json.dumps(dict(frame=frame,eye=list(cam.location),axis=list(cam.matrix_world.to_quaternion()@Vector((0,0,-1))),focus=cam.data.dof.focus_distance,lens=cam.data.lens,
                        sensor=[cam.data.shift_x,cam.data.shift_y],alpha=shell_alpha,interior=float(channels[0].default_value),shutter=sc.render.motion_blur_shutter,
                        pad_bevel=float(project_many(pad_vertices)[:,1].max()/ratio),
                        pad_bottom=max(float(px(v)[1]/ratio) for v in path.landmarks['pad']),
                        points=[px(v).tolist() for v in (trans(-.86,.008,.405),WATER[-1],feed[-1],runs[1],(C,-.455,TOP+1.46))])),file=fp)
    # Each alpha endpoint is rendered at the same camera and focus within this frame.
    # Dissolve before the display transform, with no screen-space wipe or bright edge.
    if args.reuse_verified and frame<49:
        # Still evaluate and audit the exact pose of the copied frames.
        name='f%04d.png'%frame
        shutil.copyfile(WORK/'png_v6'/name,target/name)
        log('copied',frame)
        continue
    if shell_alpha>=1:a=capture(False)
    elif shell_alpha<=0:a=capture(True)
    else:
        opaque=capture(False)
        a=opaque*shell_alpha+capture(True)*(1-shell_alpha)
    process(a,frame)
    log('saved',frame)
