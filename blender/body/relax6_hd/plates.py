"""Render native chair dark materials. Inputs and all pass files are body-local."""
import sys, json, time, shutil
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import WORK, N, read, save,W,H,ref
import build4
from build4 import bpy,render,CACHE,OUT,rail_origin,np
from mathutils import Matrix,Vector
import lens
from argparse import ArgumentParser

def main():
    cli=ArgumentParser()
    cli.add_argument('--spp',type=int,default=12)
    cli.add_argument('--frames',nargs='+',type=int,default=lens.SAMPLES)
    cli.add_argument('--batch',action='store_true')
    cli.add_argument('--views',type=int,nargs='+')
    args=cli.parse_args(sys.argv[sys.argv.index('--')+1:])
    dest=WORK/f'plates{lens.chosen}'
    dest.mkdir(exist_ok=True)
    rig=json.loads((CACHE/'m4_rig.json').read_text())
    sc=render.setup(args.spp,100)
    sc.render.resolution_x=W
    sc.render.resolution_y=H
    sc.render.resolution_percentage=100
    sc.render.use_persistent_data=True
    sc.render.image_settings.color_mode='RGBA'
    sc.render.image_settings.compression=12
    sc.render.film_transparent=True
    sc.cycles.use_animated_seed=False
    sc.cycles.use_adaptive_sampling=False
    sc.cycles.max_bounces=3
    sc.cycles.glossy_bounces=2
    sc.cycles.diffuse_bounces=1
    sc.cycles.filter_width=1.86  # native per-sample integration, not optical blur
    sc.render.dither_intensity=0
    root=build4.build(sc)
    render.lights(sc,True,False)
    for l in list(sc.objects):
        if l.type=='LIGHT':
            l.location=Vector(rail_origin*.001)+root.rotation_euler.to_matrix()@l.location
            l.rotation_euler=(root.rotation_euler.to_matrix()@l.rotation_euler.to_matrix()).to_euler()
    def panel(name,eye,at,x,y,power,col):
        render.light(name,np.array(eye)/.43,np.array(at)/.43,x/.43,y/.43,power,col)
    panel('Shoulder strip',[-400,266,1410],[0,80,1230],125,440,1.06,(.85,.94,1))
    panel('High rear strip',[350,450,1420],[0,109,1195],90,635,2.15,(.77,.88,1))
    panel('Edge return',[180,272,840],[0,60,1200],465,70,.75,(.78,.86,1))
    panel('Soft hub key',[-390,-145,1460],[50,48,1330],268,115,.86,(.95,.96,1))
    panel('Crown kicker',[-26,-170,1200],[40,46,1290],76,418,.36,(.87,.93,1))
    cam=sc.camera=render.link('Lens',bpy.data.cameras.new('Lens'))
    cam.data.clip_start=.001
    cam.data.clip_end=20
    cam.data.sensor_width=36
    cam.data.sensor_fit='HORIZONTAL'
    meshes=[(ob,build4.family(ob)) for ob in sc.objects if ob.type in ('MESH','CURVE') and not ob.hide_render and not ob.name.startswith('Pierce tool')]
    # Retain the native object hierarchy, object texture coordinates, bevels and all material slots.
    roots=[o for o in sc.objects if o.name in ('spine_rail','carriage') or o.name.startswith(('Swash bearing','roller_'))]
    bpy.context.view_layer.update()
    bind=[(o,build4.family(o),build4.family(o.parent) if o.parent!=root else None,o.parent.matrix_world.copy(),o.matrix_world.copy()) for o in roots]
    print('rig roots',[(o.name,g,par) for o,g,par,_,_ in bind],flush=True)
    assert len(roots)==8
    frames=list(range(N+len(lens.extra))) if args.batch else args.frames
    if args.batch:
        checks=read('checks')
        assert len(checks)==N and all(not q['intersections'] for q in checks)
    records=[]
    dest.mkdir(exist_ok=True)
    # Limit the Cycles region to the projected extent of all arms and crowns.
    bound={}
    for g in ['arm0','arm1']+['wheel%d'%w for w in range(4)]:
        with np.load(WORK/f'v4_bind_{g}.npz') as mesh:bound[g]=mesh['v'][::31].astype('f')
    def plate(i):
        t0=time.perf_counter()
        shot,frame=lens.pair(i)
        row=rig[frame]
        eye,axes,width,dist,_=lens.camera(i)
        marker=dest/f'f{i:03d}.ready'
        image=dest/f'f{i:03d}.png'
        identity=json.dumps([W,H,lens.pose(i),row,args.spp])
        if marker.exists() and image.exists():
            prev=json.loads(marker.read_text())
            if prev['key']==identity:
                records.append(prev['data'])
                print('cached',i,flush=True)
                return
        cam.location=eye*.001
        cam.rotation_euler=Matrix(axes.T).to_euler()
        cam.data.lens=36*dist/width
        M={k:Matrix(v) for k,v in row['transforms'].items()}
        for o,g,par,bp,b in bind:
            pw=M[par]@bp if par else bp
            o.matrix_basis=pw.inverted()@M[g]@b
        for ob,g in meshes:
            visible=g in lens.groups(shot)
            if ob.visible_camera!=visible:ob.visible_camera=visible
        bpy.context.view_layer.update()
        err=max(np.linalg.norm(np.array(o.matrix_world.translation)*1000-np.array(row['centres'][int(g[-1])])) for o,g,*_ in bind if g.startswith('wheel'))
        assert err<.002,err
        pts=[]
        for g,v in bound.items():
            if g not in lens.groups(shot):continue
            mat=np.array(row['transforms'][g])
            pts.append(v@mat[:3,:3].T+mat[:3,3]*1000)
        x,y,z=((np.vstack(pts)-eye)@axes.T).T
        px=.5-x/z*dist/width
        py=.5-y/z*dist/width*W/H
        sc.render.use_border=True
        sc.render.use_crop_to_border=False
        sc.render.border_min_x=max(0.,float(px.min())-.035)
        sc.render.border_max_x=min(1.,float(px.max())+.035)
        sc.render.border_min_y=max(0.,float(py.min())-.055)
        sc.render.border_max_y=min(1.,float(py.max())+.055)
        sc.render.filepath=str(image)
        sc.cycles.samples=args.spp
        bpy.ops.render.render(write_still=True)
        data=dict(width=W,height=H,plate=i,blender_matrix=[list(row) for row in cam.matrix_world],lens=float(cam.data.lens),shot=shot,frame=frame,seconds=time.perf_counter()-t0,centre_error_mm=float(err),spp=sc.cycles.samples)
        marker.write_text(json.dumps(dict(key=identity,data=data)))
        records.append(data)
        print('PASS',i,'s',round(data['seconds'],3),'centre_mm',err,flush=True)
    before=time.perf_counter()
    for i in frames:
        if i%10==0 and shutil.disk_usage(WORK).free<8*(1<<30):
            raise OSError('Insufficient free storage for Metal and temporary streams. Passes can resume.')
        plate(i)
    orig=ref('cycles')
    assert all(all(x[t]==orig[x['plate']][t] for t in ('shot','frame','blender_matrix','lens')) for x in records)
    print('Cycles wall',time.perf_counter()-before,'verified projection records',len(records),flush=True)
    save('cycles' if args.batch else 'test_cycles',records)
if __name__=='__main__':main()
