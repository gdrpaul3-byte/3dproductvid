"""Winter / air to water. Blender 5.3, no linked libraries.
Blender -b --factory-startup -t 3 -P heatpump_v2.py -- --help
The locked camera lets Cycles radiance passes be reused without temporal denoising.
"""
import sys, math, bpy, argparse, random, time
from pathlib import Path
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
import numpy as np
from math import sin, cos, pi, sqrt, exp, atan2, radians, tau

p=argparse.ArgumentParser()
p.add_argument('action',choices=['angle','plates','preview','finish','measure'])
p.add_argument('--height',type=float,default=3.65)
p.add_argument('--pct',type=int,default=100)
p.add_argument('--samples',type=int,default=64)
p.add_argument('--passes',nargs='+')
p.add_argument('--cache',default='master')
p.add_argument('--frames',nargs='+',type=int,default=[13,37,63,83,111,140])
args=p.parse_args(sys.argv[sys.argv.index('--')+1:])
ROOT=Path(__file__).resolve().parent.parent
WORK=ROOT/'out'/'daesung-heatpump'
CACHE=WORK/'work'/args.cache
QC=WORK/'qc_v2'
for d in (CACHE,QC): d.mkdir(exist_ok=True,parents=True)
# House envelope and finishes in metres. Origin is the left front outside face.
HOUSE_W, HOUSE_D, WALL_H=5.4,4.65,2.80
RIDGE_RISE, EAVE, ROOF_COLOR=1.16,.37,'263543'
HOUSE_X, FLOOR, WALL=-.63,.43,.19
L=HOUSE_X; R=L+HOUSE_W; C=(L+R)/2; D=HOUSE_D; TOP=FLOOR+WALL_H
UX,UY,UZ=-2.675,-.47,.825
UNIT_W,UNIT_D,UNIT_H,TURN=1.96,.70,1.12,.235
CAM_Z=args.height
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
cy.max_bounces=5;cy.diffuse_bounces=2;cy.glossy_bounces=2;cy.transmission_bounces=4;cy.transparent_max_bounces=12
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
cam=obj('Fixed 48 mm',bpy.data.cameras.new('Lens'),(-1.75,-15,CAM_Z))
sc.camera=cam
cam.rotation_euler=(Vector((-.10,0,1.91))-cam.location).to_track_quat('-Z','Y').to_euler()
cam.data.lens=48;cam.data.dof.use_dof=True;cam.data.dof.focus_distance=15.95;cam.data.dof.aperture_fstop=4.5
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
coil=[(-.98,.015,.038),(-.855,.015,.038),(-.855,.015,.36)]
for i in range(8):
    x=-.855+(i+1)*.194
    coil+=[(x,.015,.36*(-1)**i),(x,.015,-.36*(-1)**i)]
coil+=[(.87,.015,.36),(.87,.015,-.123),(.99,.015,-.123)]
COIL=[trans(*v) for v in elbow(coil,.097)]
PZ=FLOOR-.094
q=COIL[-1];start=L+.78;end=R-.775
feed=elbow([q,(q[0]+.375,q[1],q[2]),(q[0]+.375,q[1],PZ),(L-.26,q[1],PZ),(L-.26,.66,PZ),(start,.66,PZ)],.125)
runs=[feed[-1]]; gap=.64
for i in range(5):
    sign=(-1)**i;x=end if sign==1 else start;y=.66+gap*i
    runs.append((x,y,PZ))
    if i<4:
        for j in range(1,41):
            t=pi*j/40;r=gap/2;runs.append((x+sign*r*sin(t),y+r*(1-cos(t)),PZ))
runs+=elbow([runs[-1],(end+.23,y,PZ),(end+.23,D-.16,PZ)],.21)[1:]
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
    warm=mat('Cove diffuser','ffe7bf',.5,0,'ffbc70',3.8);warm.cycles.emission_sampling='NONE'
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
        tube('Rain leader',elbow([(x,.51,TOP),(x,.51,TOP-.3),(C+s*(HOUSE_W/2+.085),.51,TOP-.54),(C+s*(HOUSE_W/2+.085),.51,.23)],.09),.048,steel)
    post('Rolled ridge',(C,-.483,peak+.076),(C,D+.44,peak+.076),.089,steel,k=36)
    post('Ridge drift',(C,-.51,peak+.181),(C,D+.44,peak+.181),.104,snow,k=32)
    # Thin specular front with no logo or artwork applied to the glass.
    box('Ghost facade',(C,-.022,FLOOR+WALL_H/2),(HOUSE_W-WALL*2,.012,WALL_H-.09),ice,.004)
def furnish():
    # Sofa, piping and offset throw cushions.
    sx=L+1.57;sy=D-.981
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
    rng=random.Random(386);x=R-.677;y=D-1.11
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
    dimmers.append((finish(shade,'ffca86',0),.46,3.8))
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
    area('Shaded interior window',(C+1,D-.34,1.98),(C,1,1),'accfff',28,1.6,1.8)
    for s in (-1,1):
        x=C+s*1.03
        area('Soffit grazer',(x,-.307,TOP+.675),(x,-.079,TOP+.28),'ffc48c',1.89,1.92,.067)
    for name,pos,aim,col,lo,hi,s,a in [
       ('Grazing strip',(R-WALL-.17,1.437,1.87),(R-WALL,1.76,1.86),'ffbf79',1.26,7,.061,2.29),
       ('Indirect floor',(C,1.95,FLOOR+.126),(C,1.95,3),'ffae60',0,172,4.22,2.72),
       ('Back cove',(C,D-.66,TOP-.13),(C,D-.23,1.32),'ffcd96',4.1,32,4.22,.26),
       ('Wall bounce',(C,1.78,1.95),(C,1,1),'ffbd83',1.5,66,.886,0),
       ('Pendant pool',(C+.994,D-1.741,TOP-1.01),(C+.52,D-1.91,.46),'ffbf7d',1.8,26,.5,.5),
       ('Floor edge',(C,.44,FLOOR+.319),(C,.35,.37),'ff902e',0,41,4.3,.6)]:
        l=area(name,pos,aim,col,lo,s,a,kind='AREA' if a else 'POINT');heat_lights.append((l.data,lo,hi))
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
def light_level(u):
    for l,a,b in heat_lights:l.energy=a+u*(b-a)
    for q,a,b in dimmers:q.default_value=a+u*(b-a)
heat_lights=[];dimmers=[]
def pipework():
    copper=pbr('Insulated line','6a5140','b89e74',.35,28,120,.05,.002,.56)
    hot=mat('Test flow','ce6b33',.28,.25,'ff6104',4.8)
    tube('Hydronic tube',feed+runs[1:],.029,hot if args.action=='angle' else copper)
    for x,y,z in [(L-.078,.66,PZ),(L+.072,.66,PZ),(q[0]+.056,q[1],q[2]),(q[0]+.135,q[1],q[2])]:
        post('Coupler',(x-.035,y,z),(x+.035,y,z),.064,steel,k=10,edge=.005)
        for d in [-1,1]:post('Gasket',(x+d*.034,y,z),(x+d*.045,y,z),.053,bronze)
    post('Inlet sleeve',(L-.099,.66,PZ),(L+.115,.66,PZ),.055,coal)
    for x in (L-.024,L+.012):
        post('Sleeve flange',(x-.01,.66,PZ),(x+.01,.66,PZ),.076,steel)
    for z in (.502,.553):
        post('Compression joint',(q[0]+.375,q[1],z-.013),(q[0]+.375,q[1],z+.013),.045,steel)
if args.action=='angle':
    engine();finishes();architecture();furnish();lights();pipework()
    box('Snow',(0,0,-.1),(70,70,.20),snow)
    light_level(.82)
    render_pass('z%.2f'%CAM_Z)
    for h in [2.0,2.8,3.2,4.2]:
        cam.location.z=h;cam.rotation_euler=(Vector((-.10,0,1.91))-cam.location).to_track_quat("-Z","Y").to_euler()
        render_pass("z%.2f"%h)
def landscape():
    rng=random.Random(119)
    def snowfield(u,v):
        x,y=(u-.5)*32,v*28-8
        z=.025*sin(2*x+.87*y)+.033*sin(y*1.8)+.018*cos(x*3-y*4.4)+.007*cos(x*12+y*17)+.004*sin(22*x-3*y)
        a=min(1,max(0,(y-1)*.29)+max(0,-x-4.38)+max(0,-y-1)*.46)
        return x,y,-.004+z*(.19+a)+a*(.074+.09*cos(x*.83+y*.36)+.113*sin(y*.56-x*.6)+.012*y)
    sheet('Unbroken snowpack',310,274,snowfield,snow)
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
                    tri(base,v(.616,side*.206,-.07),tip,0)
                    steps=int(4+detail*5)
                    for l in range(steps):
                        u=l/steps;size=rng.uniform(.7,1.3);reach=.32*(1-u*.87)*size
                        t=v(min(u+.29,1.08),side*reach,-.122*size)
                        tri(v(u,0,.01),t,v(u+.24,side*.063,-.016),0)
                        if k==2:
                            tri(v(u,0,.05),v(u+.22,side*reach*.97,-.04),v(u+.28,0,.05),1)
                            continue
                        # Needle fans under lumpy, irregular curved clumps of fresh snow.
                        if rng.random()>.15:
                            zoff=rng.uniform(.024,.122);rw=rng.uniform(.037,.105)
                            prev=None
                            for ll in range(4):
                                frac=ll/3; a0=u+.227*frac;w0=side*reach*.99*frac
                                rise=zoff-.115*frac+.019*sin(frac*pi)
                                width=rw*(.39+.66*sin(frac*pi))
                                ix=len(vv);vv.extend([v(a0-width,w0,rise-.055),v(a0,w0,rise),v(a0+width,w0,rise-.062)])
                                if prev is not None:
                                    ff.extend([(prev,ix,ix+1,prev+1),(prev+1,ix+1,ix+2,prev+2)]);ids.extend([1,1])
                                prev=ix
                        for q0 in range(7 if k==0 else 3):
                            it=rng.uniform(.09,1.04)
                            tri(v(u+.08*it,side*reach*it,-.047*it),v(u+.174*it,side*reach*it,-.07*it),v(u+.19*it+.049,side*(reach*it+rng.uniform(.024,.112)),rng.uniform(-.271,-.087)*size),0)
        o=mesh('Norway spruce',vv,ff,firs[k][0],smooth=True);o.data.materials.append(firs[k][1])
        o.data.polygons.foreach_set('material_index',np.array(ids,dtype=np.int32))
        post('Trunk',(x,y,z-.46),(x,y,z+h*.95),.012*h,bark,.002,k=9,edge=0)
    for j in range(47):
        y=rng.uniform(15,27); x=rng.uniform(-18,16)
        pine(x,y,-.33,rng.uniform(2.914,4.56),2,.24)
    for x,y,h in [(-6.64,6.39,4.17),(-5.6,7.33,3.71),(-4.35,10.6,3.79),(-2.88,12.1,3.74),(-.68,8.9,4.27),(.11,9.4,3.52),(6.19,8.4,5.66),(7.26,7.77,4.89),(5.4,10.7,3.69),(8.65,9.44,5.3),(4.57,11.63,4.21)]:
        pine(x,y,.08,h,1,.86)
    for x,y,h in [(-5.94,2.05,3.86),(-1.78,4.106,3.76),(-1.03,3.8,2.97),(5.9,1.43,4.653),(5.964,3.97,3.62)]:
        pine(x,y,0,h,0,1.27)
    # Split stone terrace, snow caps and distant amber windows.
    rock=pbr('Rough fieldstone','2a3547','606976',.84,4,54,.37,.056)
    for j in range(3):
        x=-10-rng.random()
        while x<L-.11:
            width=min(L-.11-x,rng.uniform(.41,1.1))
            box('Boundary wall',(x+width/2,3.134+rng.uniform(-.022,.022),.084+j*.222),(width-.005,.432,.221),rock,.032,(0,rng.uniform(-.02,.02),0))
            x+=width
    sheet('Snow cap',230,17,lambda u,v:(-10+u*(10+L-.11),2.871+.574*v,.706+.029*cos(u*68)+.018*sin(u*187+v*9)+.042*sin(v*pi)),snow,.124)
    candle=mat('Distant windows','d9ad68',.5,0,'ffb66a',1.33);candle.cycles.emission_sampling='NONE'
    for x,y,z in [(-7.5,11,1.36),(-5.161,16,1.102),(-4.21,14.5,1.024),(5,12,1.69),(5.35,12,1.69),(4.58,14,1.73)]:
        for j in range(3):
            box('Distant glass',(x+j*.14,y,z),(.073,.121,.132),candle,.016)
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
    # Real rotor behind the louvers. A 72-degree phase library avoids temporal aliasing.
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
    arc('Ghost venturi',x,-.283,0,.469,.011,haze,ghost)
    for j in range(17):
        panel('Ghost louver',(x,-w,(j-8)*.056),(1.114,.013,.012),haze,.005,group=ghost)
    # Completely schematic thermal path. No purported compressor anatomy.
    emitter=mat('Transfer','6d99c0',.2,.36,'45baff',2.9)
    emitter.cycles.emission_sampling='NONE'
    t=tube('Heat exchange',COIL,.028,emitter,res=5);t.visible_shadow=False;ghost.append(t)
    return emitter
def turn(a):
    for o in fan:o.rotation_euler=(0,-a,TURN)
FAN_N=16
def plates():
    engine();finishes();architecture();furnish();lights();pipework()
    emit=condenser();landscape();light_level(0)
    wet=bpy.data.materials['Insulated line'];wet.cycles.emission_sampling='NONE'
    def keep(n):return not args.passes or n in args.passes
    def phase(opened):
        for o in shell:o.hide_render=opened
        for o in ghost:o.hide_render=not opened
    def paint(n):
        if keep(n):render_pass(n)
    phase(False);paint('closed')
    if keep('fan'):
        for i in range(FAN_N):
            turn(i*tau/5/FAN_N)
            render_pass('fan%02d'%i,(.16,.326,.208,.49),min(args.samples,24))
    phase(True);paint('blue')
    finish(emit,'ff7601',2.71);bs(emit).inputs[0].default_value=rgb('db6921')
    finish(wet,'ff7200',3.31)
    paint('amber')
    light_level(1);paint('room')
if args.action=='plates':plates()
# Temporal compositing in Blender scene-linear Rec.709. All positions are projected
# from the same 3-D stage; no footage, sprites or downloaded images.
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
def curve_param(pts,a,b):
    d=np.array(pts);s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(d,axis=0),axis=1))]
    return np.array([px(v) for v in pts]),a+(b-a)*s/s[-1]
def paint_path():
    # Store true distance of every visible thermal path sample, including the returns.
    dist=np.full((H,W),1e3,'f');clock=np.full((H,W),20.,'f');selector=np.zeros((H,W),'f')
    for group,(curve,a,b) in enumerate([(COIL,2.08,3.815),(feed,3.815,4.15),(runs,4.15,5.115)]):
        pp,tt=curve_param(curve,a,b)
        for v,w,s,e in zip(pp,pp[1:],tt,tt[1:]):
            dd=w-v
            margin=round(28*ratio)
            x=max(0,int(min(v[0],w[0]))-margin);y=max(0,int(min(v[1],w[1]))-margin)
            rx=min(W,int(max(v[0],w[0]))+margin);ry=min(H,int(max(v[1],w[1]))+margin)
            ix=np.s_[y:ry,x:rx]
            xx=X[:,x:rx]*ratio-v[0];yy=Y[y:ry]*ratio-v[1]
            u=np.clip((xx*dd[0]+yy*dd[1])/max(.0001,dd@dd),0,1)
            d=np.hypot(xx-dd[0]*u,yy-dd[1]*u)/ratio
            closer=d<dist[ix]
            clock[ix][closer]=(s+u*(e-s))[closer];dist[ix][closer]=d[closer];selector[ix][closer]=group+1
    return dist,clock,selector
def polygon(poly):
    pts=np.array(poly)/ratio;ctr=pts.mean(axis=0)
    a=np.full((H,W),10000.,'f')
    for u,v in zip(pts,np.roll(pts,-1,axis=0)):
        n=(v-u)[::-1]*color(1,-1);n*=np.sign(n@(ctr-u))/np.linalg.norm(n)
        a=np.minimum(a,(X-u[0])*n[0]+(Y-u[1])*n[1])
    return a
def mattes():
    # Foreground holdouts for mist, defocused snow and rear air intake.
    l,r=HOUSE_W/2+EAVE, RIDGE_RISE
    corner=px((C-l-.216,-.49,TOP+.235));ridge=px((C,-.51,TOP+r+.337));edge=px((C+l+.201,-.49,TOP+.232))
    wall=polygon([px((L-.18,.53,TOP)),px((R+.19,-.04,TOP)),px((R+.15,-.14,0)),px((L-.145,-.14,0))])
    roof=polygon([ridge,edge,edge+color(-4,44)*ratio,corner+color(3,45)*ratio,corner])
    unit=polygon([px(trans(x,y,z)) for x,y,z in [(-.987,.35,.582),(.982,.35,.582),(.987,-.365,.562),(.987,-.36,-.552),(-.987,-.36,-.55),(-.987,.35,-.55)]])
    return np.maximum(wall,roof),unit
def air_setup():
    rng=np.random.default_rng(312)
    paths=[]
    for j in range(20):
        h=rng.uniform(-1,1);depth=rng.uniform(1.2,3.43)
        path=[(-6.61+rng.uniform(-.35,.39),depth,2.563+.927*h),
              (-4.8+rng.uniform(-.47,.38),depth+.69,1.965+1.002*h),
              (-3.42+rng.uniform(-.61,.34),.87,2.975+.474*h),
              trans(rng.uniform(-.845,-.058),.361,rng.uniform(.0,.356))]
        paths.append(([px(a) for a in path],rng.random(),rng.uniform(.82,1.02),rng.uniform(.54,1.424)))
    return paths
def streaks(base,t,paths,unit):
    if t>2.31:return
    track=np.zeros((H,round(W*.396)),'f')
    life=1-ease(t,1.934,2.283)
    rng=np.random.default_rng(9142)
    for j,(points,off,speed,weight) in enumerate(paths):
        p,q,r,s=points
        def coord(u):
            u=u[None,:];inv=1-u
            a=(p[:,None]*inv**3+3*q[:,None]*inv**2*u+3*r[:,None]*inv*u*u+s[:,None]*u**3)
            u=u[0]
            a[1]+=np.sin(u*6.12-3.51*t+off*6)*np.sin(pi*u)*ratio*(9+7*weight)
            a[0]+=np.cos(u*4.95-2.86*t+j)*np.sin(pi*u)*ratio*11
            return a
        # Varying width, foreshortened, tapering light ribbons instead of spherical particles.
        prog=(.92*t+.134*t*t)*speed+off
        u=np.linspace(0,1,880,dtype='f')
        tip=prog%1
        v=(tip-u**.88)%1
        gain=(.028+.86*(np.exp(-v*6.4)*sm(v/.052)))*sm(u/.28)*(1-sm((u-.82)/.18))
        x,y=coord(u)
        w=(weight*ratio*(1.41+.53*np.cos(8*u-6*t+j))+.5)
        x=x[None,:];y=y[None,:]
        a=np.floor(x).astype(int);b=np.floor(y).astype(int)
        for dx in [0,1]:
            xx=a+dx;yy=b+np.arange(-6,7)[:,None]
            bit=(xx>=0)&(xx<track.shape[1])&(yy>0)&(yy<H)
            alpha=gain[None,:]*np.exp(-((yy-y)/w[None,:])**2)*(1-np.abs(xx-x))*.70
            np.add.at(track,(yy[bit],np.broadcast_to(xx,bit.shape)[bit]),alpha[bit])
        n=18 if j<10 else 17
        z=(rng.random(n)+prog)%1;u=z**1.22
        x,y=coord(u)
        x+=rng.normal(0,14,n)*ratio*(1-u);y+=rng.normal(0,28,n)*ratio*(1-u)
        x1,y1=coord(u+.007);x2,y2=coord(u)
        for i in range(n):
            rr=rng.uniform(.56,1.6)*ratio;power=rng.uniform(.18,1.04)*ease(u[i],0,.3)
            a=int(x[i]);b=int(y[i])
            if a<10 or a>track.shape[1]-11 or b<9 or b>H-10:continue
            dx=x1[i]-x2[i];dy=y1[i]-y2[i];l=max(1.,math.hypot(dx,dy))
            xx=np.arange(a-8,a+9)[None,:]-x[i];yy=np.arange(b-8,b+9)[:,None]-y[i]
            g=((xx*dx+yy*dy)/l/(rr+l*.56))**2+((yy*dx-xx*dy)/l/rr)**2
            track[b-8:b+9,a-8:a+9]+=power*np.exp(-g)
    u=unit[:,:track.shape[1]]
    track*=sm((-u+1.6)/4.6)*life
    wide=blur(track,round(13*ratio),4)
    mid=blur(track,round(3*ratio))
    base[:,:track.shape[1]]+=track[:,:,None]*color(.24,.76,1.76)+mid[:,:,None]*color(.066,.42,.96)+wide[:,:,None]*color(.074,.54,1.4)
def flakeset():
    rng=np.random.default_rng(871)
    out=[]
    for layer,n,rad,speed in [(0,275,1.24,43),(1,138,1.81,79),(2,37,4.21,131)]:
        for j in range(n):
            out.append((layer,rng.uniform(-80,2010),rng.uniform(-75,1165),rng.uniform(.48,1.19)*rad,rng.uniform(.73,1.41)*speed,rng.random()*tau,rng.uniform(.48,1.33)))
    return out
def snowfall(base,t,flakes,house,unit):
    for layer,a,b,r,s,phase,brightness in flakes:
        x=(a+t*s*.212+s*.201*sin(phase+1.879*t)+65)%2050-65
        y=(b+t*s+sin(phase+2.46*t)*s*.054+65)%1210-65
        xx=int(x*ratio);yy=int(y*ratio)
        if xx<0 or yy<0 or xx>=W or yy>=H:continue
        alpha=brightness*(.45 if layer==0 else .51 if layer==1 else .128)
        if layer!=2:
            alpha*=ease(-house[yy,xx],0,14)*ease(-unit[yy,xx],0,10)
            alpha*=1-ease(y,620 if layer==0 else 790,785 if layer==0 else 948)
        else:alpha*=1-.53*ease(house[yy,xx],-7,7)
        alpha*=ease(min(x,y,1920-x,1080-y),0,25)*(1-.69*ease(y,872,1000))
        if alpha<.001:continue
        k=int(3*r*ratio+4)
        i=max(0,yy-k);j=max(0,xx-k);l=min(yy+k+1,H);m=min(xx+k+1,W)
        sy=(Y[i:l]-y);sx=(X[:,j:m]-x)-sy*.23
        gauss=np.exp(-((sx/r)**2+(sy/(r+.009*s))**2))
        base[i:l,j:m]+=gauss[:,:,None]*color(.67,.82,1.)*alpha
def rotor(a,t,rot):
    turns=.27*t+.454*t*t if t<1.24 else (.27*1.24+.454*1.24**2)+(t-1.24)*1.39592
    velocity=.27+.908*min(t,1.24)
    phase=turns*5*FAN_N
    stack=np.zeros_like(rot[0])
    for dt in np.linspace(-.25,.25,5):
        f=(phase+dt/24*velocity*FAN_N*5)%FAN_N;i=math.floor(f)
        stack+=rot[i]*(1-(f-i))+rot[(i+1)%FAN_N]*(f-i)
    h,w=stack.shape[:2];x=int(.16*W);y=H-int(.49*H)
    mask=sm(np.minimum(np.arange(w),np.arange(w)[::-1]).astype('f')/13)[None,:]*sm(np.minimum(np.arange(h),np.arange(h)[::-1]).astype('f')/13)[:,None]
    a[y:y+h,x:x+w]+=(stack*.2-a[y:y+h,x:x+w])*mask[:,:,None]
def composite(frames):
    closed,blue,amber,room=[read(n) for n in ('closed','blue','amber','room')]
    assert blue.shape[:2]==(H,W)
    rot=[read('fan%02d'%j) for j in range(FAN_N)]
    house,unit=mattes();paths=air_setup();flakes=flakeset()
    dist,clock,seg=paint_path();core=np.exp(-np.square(dist/3.93));flow=sm((8-dist)/4.8)
    occl=sm((-np.maximum(house,unit)-2.5)/9)
    far=occl*(1-sm((Y-518)/316))
    roll=sm((Y-812)/257)
    # A few octaves of stationary mist impart atmospheric texture to distant silhouettes.
    rng=np.random.default_rng(3349)
    mist=np.zeros((H,W),'f')
    for grid,amount in [(240,.37),(107,.21),(62,.13),(21,.062),(8,.026)]:
        x=X/grid;y=Y/(grid*.48);i=x.astype(int);j=y.astype(int)
        g=rng.standard_normal((int(j.max()+2),int(i.max()+2))).astype('f')
        u=sm(x-i).astype('f');v=sm(y-j).astype('f')
        mist+=amount*((g[j,i]*(1-u)+g[j,i+1]*u)*(1-v)+(g[j+1,i]*(1-u)+g[j+1,i+1]*u)*v)
    mist*=1-sm((Y-181)/448)
    # Thin cyan mountain haze and selective diffusion behind the focal plane.
    def grade(a):
        # Keep any distant warm windows much dimmer than the heat trace.
        a*=1-.933*(far*sm((a[:,:,0]-.058)*11)*sm((a[:,:,0]-a[:,:,2])/.082))[:,:,None]
        b=blur(a,round(4*ratio),2)
        a+=(b-a)*(far*.863)[:,:,None]
        a+=far[:,:,None]*(.20+.403*np.exp(-np.square((Y[:,:,None]-349)/218)))*color(.015,.029,.061)
        a*=1+((-.35+.34*mist)*far)[:,:,None]
        a+=((far*mist)*.29)[:,:,None]*color(.009,.016,.027)
        return a
    closed=grade(closed);blue=grade(blue);amber=grade(amber);room=grade(room)
    # Limit pass differencing to the optical changes, preserving stable static surfaces.
    unitmask=sm((unit+53)/49)
    houselight=sm((X-560)/383)*sm((house+256)/232)
    airglow=sm((unit+105)/86)
    closed_delta=(closed-blue)*airglow[:,:,None]
    red_delta=(amber-blue)*sm((21-dist)/11)[:,:,None]
    warm_delta=(room-amber)*houselight[:,:,None]
    syrup=sm((X-682)/35)*sm((934-X)/25)
    nose=sm((X-810)/28)*sm((933-X)/15)
    base_vig=(1-.128*((X-950)/1060)**2-.09*((Y-485)/615)**2)*(1-.614*roll)
    # Distinct intervals for transfer, supply and each run of hot water.
    dt=np.where(seg==1,.087,np.where(seg==2,.022,.017)).astype('f')
    # Add a restrained, spatially continuous contact glow even behind the wall sleeve.
    path_color=color(1.,.224,.012)
    outline=(.006+.105*np.exp(-np.square((unit-2)/1.57))+.064*np.exp(-np.square((unit-1)/5)))*unitmask
    glowcoil=(seg==1)*np.exp(-np.square(dist/13.8))
    warmth=(seg>=2)*np.exp(-np.square(dist/10.25))
    # Distance-modulated bounce and a thin moving glint inside the water line.
    contact=np.exp(-np.square((X-386)/135)-np.square((Y-622)/48))
    heatspread=sm((X-836)/95)*sm((1741-X)/86)*sm((Y-622)/69)*sm((828-Y)/63)
    # Area reflection from the outdoor schematic falling over snow.
    spill=np.exp(-np.square((X-525)/184)-np.square((Y-873)/41))*sm((-unit+1)/21)
    im=bpy.data.images.new('Final | AgX delivery',width=W,height=H,alpha=True,float_buffer=True)
    sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_mode='RGB';sc.render.image_settings.color_depth='8'
    sc.render.image_settings.compression=27
    buf=np.ones((H,W,4),'f')
    target=WORK/'png_v2' if args.action=='finish' else QC/args.cache
    target.mkdir(exist_ok=True,parents=True)
    log('ready',len(frames))
    for f in frames:
        t=(f-1)/24
        shell=ease(t,1.708,2.213)
        a=blue.copy()
        if shell<1:
            d=blue+closed_delta;rotor(d,t,rot);a=d+(a-d)*shell
        if shell>0:
            v=sm((t-clock+dt)/(2*dt))
            white=4*v*(1-v)*(seg==1)
            a+=red_delta*(v*shell)[:,:,None]
            glow=glowcoil[:,:,None]*((1-v[:,:,None])*color(.008,.116,.32)+v[:,:,None]*color(.296,.045,.002))
            glow+=(white*flow)[:,:,None]*color(1.88,2.53,.92)
            glow+=outline[:,:,None]*color(.56,1,1.51)
            glow+=spill[:,:,None]*((1-ease(t,2.246,3.766))*color(.002,.043,.115)+ease(t,2.246,3.766)*color(.224,.052,.006))
            a+=glow*shell
            if t>=3.76:
                front=4*v*(1-v)
                # An optical cross-section through the fittings. The wall remains legible.
                light=core*syrup*(.77+1.25*nose)
                a+=((light+warmth*.152)*v)[:,:,None]*path_color
                a+=(flow*front*(seg>=2))[:,:,None]*color(2.737,1.141,.109)
                a+=(warmth*v)[:,:,None]*color(.071,.016,.001)
            if t>=4.3:
                # Rise from the lower room into the cove, while the line fills from front to rear.
                delay=.527*sm((771-Y)/451)
                u=sm((t-4.31-delay)/(1.556-.81*delay))
                a+=warm_delta*u[:,:,None]
                a+=heatspread[:,:,None]*color(.093,.02,.001)*ease(t,4.32,5.68)
        if t<2.31:
            a+=contact[:,:,None]*color(.016,.074,.205)*(1-ease(t,1.814,2.268))
        streaks(a,t,paths,unit)
        snowfall(a,t,flakes,house,unit)
        # Scene-linear glare, before AgX. Tint scattered light by its own source.
        knee=sm((np.max(a,axis=2)-.46)/1.21)
        source=a*knee[:,:,None]
        a+=blur(source,round(8*ratio),4)*.139+blur(source,round(30*ratio),8)*.107
        a*=base_vig[:,:,None]
        # Preserve the amber hue through the AgX shoulder, without shifting snow whites.
        heat=sm((a[:,:,0]-a[:,:,2]-.286)*1.334)*sm((13-dist)/8)
        a[:,:,2]*=1-.81*heat
        a[:,:,1]+=a[:,:,0]*heat*.037
        a[:,:,0]*=1+.115*heat
        # Encode with Blender's display transform.
        buf[:,:,:3]=np.maximum(a[::-1],0)
        im.pixels.foreach_set(buf.ravel());im.update()
        im.save_render(str(target/('f%04d.png'%f)),scene=sc)
        if len(frames)<24 or f%6==0:log('frame',f,round(t,3))
if args.action in ('preview','finish'):
    composite(args.frames if args.action=='preview' else list(range(1,145)))
if args.action=='measure':
    import json
    house,unit=mattes()
    def bounds(mask):
        y,x=np.nonzero(mask)
        return [int(x.min()),int(y.min()),int(x.max()),int(y.max())]
    def box_bounds(pts):
        uv=np.array([px(v) for v in pts])
        return np.r_[np.floor(uv.min(axis=0)),np.ceil(uv.max(axis=0))].astype(int).tolist()
    def ground(w,d,b,z):
        return [trans(i*w/2,j*d/2,v) for v in (z-b/2,z+b/2) for i in (-1,1) for j in (-1,1)]
    masks={'housing':bounds(unit>0),'house_holdout':bounds(house>0),
           'heat_path_centerline':box_bounds(COIL+feed+runs),
           'pad':box_bounds(ground(UNIT_W+.296,UNIT_D+.294,.136,-UZ+.045)),
           'feet':box_bounds(ground(1.71,.713,.21,-.61)),
           'plinth':box_bounds([(x,y,z) for x in (L-.11,R+.11) for y in (-.12,D+.12) for z in (-.038,.27)])}
    masks['spacing_px']={}
    for h in [2.,2.8,3.2,3.65,4.2]:
        cam.location.z=h;cam.rotation_euler=(Vector((-.10,0,1.91))-cam.location).to_track_quat('-Z','Y').to_euler()
        bpy.context.view_layer.update()
        ys=[px((C,.66+gap*j,PZ))[1] for j in range(5)]
        masks['spacing_px'][str(h)]={'span':round(float(ys[0]-ys[-1]),2),'min_delta':round(float(-np.diff(ys).max()),2)}
    print(json.dumps(masks,indent=2));(QC/'projection.json').write_text(json.dumps(masks,indent=2)+'\n')
