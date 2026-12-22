"""Render native chair dark materials. Inputs and all pass files are body-local."""
import sys, json, time
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import WORK, N, read, save
import build4
from build4 import bpy,render,CACHE,OUT,rail_origin,np
from mathutils import Matrix,Vector
import lens
from argparse import ArgumentParser

def main():
    cli=ArgumentParser()
    cli.add_argument('--spp',type=int,default=6)
    cli.add_argument('--frames',nargs='+',type=int,default=[0,53,78,103,142,165,209])
    cli.add_argument('--batch',action='store_true')
    cli.add_argument('--views',type=int,nargs='+')
    args=cli.parse_args(sys.argv[sys.argv.index('--')+1:])
    dest=WORK/f'plates{lens.chosen}'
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
    def reduction(o):
        while o is not None:
            if o.name.startswith('Reduction end'):return True
            o=o.parent
        return False
    # This subset is visible through the cut-away. The BVH still tests the
    # complete carrier, including the cover, belt and both rails.
    dg=bpy.context.evaluated_depsgraph_get()
    vv,ff=[],[]
    count=0
    for ob,g in meshes:
        if not reduction(ob):continue
        assert g=='car'
        e=ob.evaluated_get(dg)
        m=e.to_mesh()
        m.calc_loop_triangles()
        v=np.empty((len(m.vertices),3),'f')
        f=np.empty((len(m.loop_triangles),3),'i')
        m.vertices.foreach_get('co',v.ravel())
        m.loop_triangles.foreach_get('vertices',f.ravel())
        a=np.array(e.matrix_world)*1000.
        vv.append((v@a[:3,:3].T+a[:3,3]).astype('f'))
        ff.append(f+count)
        count+=len(v)
        e.to_mesh_clear()
    np.savez(WORK/'reduction.npz',v=np.vstack(vv),f=np.vstack(ff))
    # Retain the native object hierarchy, object texture coordinates, bevels and all material slots.
    roots=[o for o in sc.objects if o.name in ('spine_rail','carriage') or o.name.startswith(('Swash bearing','roller_'))]
    bpy.context.view_layer.update()
    bind=[(o,build4.family(o),build4.family(o.parent) if o.parent!=root else None,o.parent.matrix_world.copy(),o.matrix_world.copy()) for o in roots]
    print('rig roots',[(o.name,g,par) for o,g,par,_,_ in bind],flush=True)
    assert len(roots)==8
    frames=list(range(N)) if args.batch else args.frames
    if args.batch:
        checks=read('checks')
        assert len(checks)==N and all(not q['intersections'] for q in checks)
    records=[]
    def plate(i,structure=False):
        t0=time.perf_counter()
        row=rig[i]
        eye,axes,width,dist,_=lens.camera(i)
        cam.location=eye*.001
        cam.rotation_euler=Matrix(axes.T).to_euler()
        cam.data.lens=36*dist/width
        M={k:Matrix(v) for k,v in row['transforms'].items()}
        for o,g,par,bp,b in bind:
            pw=M[par]@bp if par else bp
            o.matrix_basis=pw.inverted()@M[g]@b
        for ob,g in meshes:
            visible=(reduction(ob) if structure else g.startswith(('arm','wheel')))
            if ob.visible_camera!=visible:ob.visible_camera=visible
        bpy.context.view_layer.update()
        err=max(np.linalg.norm(np.array(o.matrix_world.translation)*1000-np.array(row['centres'][int(g[-1])])) for o,g,*_ in bind if g.startswith('wheel'))
        assert err<.002,err
        name=('c' if structure else 'f')+f'{i:03d}'
        sc.render.use_border=True
        sc.render.use_crop_to_border=False
        sc.render.border_min_x=.18
        sc.render.border_max_x=.8
        sc.render.border_min_y=0
        sc.render.border_max_y=.73
        sc.render.filepath=str(dest/(name+'.png'))
        sc.cycles.samples=16 if structure else args.spp
        bpy.ops.render.render(write_still=True)
        (dest/(name+'.ready')).write_text(str(args.spp))
        seconds=time.perf_counter()-t0
        print('PASS',name,'s',round(seconds,3),'centre_mm',err,flush=True)
        records.append(dict(name=name,seconds=seconds,centre_error_mm=float(err),spp=sc.cycles.samples))
    for k in args.views or [lens.chosen]:
        lens.chosen=k
        dest=WORK/f'plates{k}'
        dest.mkdir(exist_ok=True)
        plate(105,True)
        for i in frames:
            if args.batch and i in (0,53,78,103,142,165,209):
                marker=dest/f'f{i:03d}.ready'
                if marker.exists() and int(marker.read_text())==args.spp:
                    records.append(next(r for r in read('test_cycles') if r['name']==f'f{i:03d}'))
                    continue
            plate(i)
    save('cycles' if args.batch else ('view_passes' if args.views else 'test_cycles'),records)
if __name__=='__main__':main()
