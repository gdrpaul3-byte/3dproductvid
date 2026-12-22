"""Render native chair dark materials. Inputs and all pass files are body-local."""
import sys, json, time
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
import build4
from build4 import bpy,render,CACHE,OUT,rail_origin,np
from mathutils import Matrix,Vector
from camera4 import camera,shot
from argparse import ArgumentParser

def main():
    cli=ArgumentParser()
    cli.add_argument('--spp',type=int,default=6)
    cli.add_argument('--frames',nargs='+',type=int,default=[61,158,240])
    cli.add_argument('--batch',action='store_true')
    args=cli.parse_args(sys.argv[sys.argv.index('--')+1:])
    dest=CACHE/('chair4batch' if args.batch else 'chair4passes')
    dest.mkdir(exist_ok=True)
    rig=json.loads((CACHE/'m4_rig.json').read_text())
    sc=render.setup(args.spp,50)
    sc.render.resolution_x=960
    sc.render.resolution_y=540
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
    sc.cycles.filter_width=1.86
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
    frames=list(range(300)) if args.batch else args.frames
    if args.batch:
        checks=json.loads((OUT/'preview_v4_checks.json').read_text())
        assert len(checks)==300 and all(not q['intersections'] for q in checks)
    records=[]
    def plate(i,mode):
        t0=time.perf_counter()
        row=rig[i]
        eye,axes,width,dist,_=camera(i)
        cam.location=eye*.001
        cam.rotation_euler=Matrix(axes.T).to_euler()
        cam.data.lens=36*dist/width
        M={k:Matrix(v) for k,v in row['transforms'].items()}
        for o,g,par,bp,b in bind:
            pw=M[par]@bp if par else bp
            o.matrix_basis=pw.inverted()@M[g]@b
        for ob,g in meshes:
            if mode=='ghost':visible=g in ('car','track','belt')
            elif 120<=i<195:visible=g in ('arm1','wheel2')
            elif i>=195:visible=g.startswith(('arm','wheel'))
            else:visible=True
            if ob.visible_camera!=visible:ob.visible_camera=visible
        bpy.context.view_layer.update()
        err=max(np.linalg.norm(np.array(o.matrix_world.translation)*1000-np.array(row['centres'][int(g[-1])])) for o,g,*_ in bind if g.startswith('wheel'))
        assert err<.002,err
        name='rear' if mode=='ghost' else f'f{i:03d}'
        # Crop away empty sky inside Cycles. Keep full camera coordinates and size.
        sc.render.use_border=mode!='ghost'
        sc.render.use_crop_to_border=False
        sc.render.border_min_x=.26 if i>=195 else 0
        sc.render.border_max_x=.74 if i>=195 else (.55 if i>=120 else .67)
        sc.render.border_min_y=0
        sc.render.border_max_y=1
        sc.render.filepath=str(dest/(name+'.png'))
        sc.cycles.samples=args.spp if mode!='ghost' else 16
        bpy.ops.render.render(write_still=True)
        (dest/(name+'.ready')).write_text(str(args.spp))
        seconds=time.perf_counter()-t0
        print('PASS',name,'s',round(seconds,3),'centre_mm',err,flush=True)
        records.append(dict(name=name,seconds=seconds,centre_error_mm=float(err),spp=sc.cycles.samples))
    if any(i>=195 for i in frames):plate(240,'ghost')
    for i in frames:plate(i,'body')
    (OUT/('preview_v4_cycles.json' if args.batch else 'preview_v4_cycles_test.json')).write_text(json.dumps(records,indent=1))
if __name__=='__main__':main()
