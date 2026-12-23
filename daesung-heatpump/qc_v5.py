"""Local delivery checks. Invoke with Blender's bundled python3.13 and ffmpeg on PATH."""
import subprocess as sp
import json, struct, re
from pathlib import Path
import numpy as np
D=Path(__file__).parent.resolve()
O=D.parent/'out'/'daesung-heatpump'
Q=O/'qc_v5'
V=D/'heatpump_principle_v5_6s.mp4'
def boxes(data,start,end):
    while start+8<=end:
        n,k=struct.unpack_from('>I4s',data,start)
        if n==1:
            n=struct.unpack_from('>Q',data,start+8)[0];pad=16
        else:pad=8
        if not n:n=end-start
        assert n>=pad and n<=end-start
        yield k.decode('latin1'),start+pad,start+n
        if k in (b'moov',b'trak',b'mdia',b'minf',b'stbl'):
            yield from boxes(data,start+pad,start+n)
        start+=n
def verify():
    data=V.read_bytes()
    tracks=[];results={}
    for k,a,b in boxes(data,0,len(data)):
        if k=='hdlr':tracks.append(data[a+8:a+12].decode())
        if k=='mdhd':
            assert data[a]==0
            scale,duration=struct.unpack_from('>II',data,a+12)
        if k=='stts':
            n=struct.unpack_from('>I',data,a+4)[0]
            stts=[struct.unpack_from('>II',data,a+8+i*8) for i in range(n)]
        if k=='stsz':count=struct.unpack_from('>I',data,a+8)[0]
        if k=='stsd':
            fmt=data[a+12:a+16].decode()
            w,h=struct.unpack_from('>HH',data,a+40)
            col=data.index(b'colrnclx',a,b)+8
            levels=struct.unpack_from('>HHHB',data,col)
    assert tracks==['vide'] and count==144 and len(stts)==1 and stts[0][0]==144 and stts[0][1]*24==scale
    print("Movie header",duration,scale,fmt,w,h,levels,stts,tracks)
    assert duration==6*scale and fmt=='avc1' and (w,h)==(1920,1080) and levels==(1,1,1,0)
    assert b'crf=10.0' in data
    info=sp.run(['ffmpeg','-hide_banner','-nostats','-i',str(V),'-f','null','-'],capture_output=True,check=True,text=True).stderr
    assert 'yuv420p(tv, bt709' in info and '24 fps' in info and 'Audio:' not in info
    header=sp.run(['ffmpeg','-hide_banner','-i',str(V),'-frames:v','1','-c','copy','-bsf:v','trace_headers','-f','null','-'],
                  capture_output=True,text=True,check=True).stderr
    for field,value in [('colour_primaries',1),('transfer_characteristics',1),('matrix_coefficients',1),
                        ('video_full_range_flag',0),('chroma_format_idc',1),('bit_depth_luma_minus8',0)]:
        assert re.search(r'\b'+field+r'\s+[01]+ = '+str(value)+r'\b',header)
    (Q/'decode.log').write_text(info)
    return dict(video=fmt,size=[w,h],media_timescale=scale,duration_ticks=duration,stts=stts,tracks=tracks,frames=count,seconds=duration/scale,CRF=10,colour_nclx=levels)
def rgb_frames(cmd, filt=''):
    with sp.Popen(['ffmpeg','-loglevel','error','-threads','3']+cmd+['-vf',filt+
            'scale=in_color_matrix=bt709:out_range=full,format=rgb24','-fps_mode','vfr','-f','rawvideo','-'],stdout=sp.PIPE) as decoder:
        while True:
            block=decoder.stdout.read(1920*1080*3)
            if not block:break
            yield np.frombuffer(block,dtype=np.uint8).reshape(1080,1920,3)
        assert decoder.wait()==0
import sys,math
sys.dont_write_bytecode=True
sys.path.insert(0,str(D))
import camera_v5 as path
def check_pose(preview=False):
    # Use projections recorded by Blender itself. Compare to analytic path and full feature grid.
    f=Q/'projection_preview.jsonl' if preview else Q/'projection_finish.jsonl'
    rec={r['frame']:r for r in map(json.loads,f.read_text().splitlines())}
    if not preview:assert sorted(rec)==list(range(1,145))
    err=[];delta=[];orientation=[]
    points=np.array([path.unit([-.86,.008,.405]),path.unit([.995,.018,-.195]),[.20,.645,.336],[4.035,.645,.336],[2.07,-.455,4.69]])
    for n,r in rec.items():
        eye,aim,m,focus=path.pose(n-1)
        err.append(float(np.linalg.norm(path.project(n-1,points)-np.array(r['points']),axis=1).max()))
        orientation.append(float(np.max(np.abs(m[2]-r['axis']))))
        assert np.linalg.norm(eye-r['eye'])<1.e-4 and abs(focus-r['focus'])<1.e-4
        if (1<n<=8 or 133<n<=144) and n-1 in rec:
            delta.append(float(np.max(np.linalg.norm(np.array(r['points'])-rec[n-1]['points'],axis=1))))
    print('projection error',max(err),'camera axis',max(orientation),'hold',max(delta or [0]))
    assert max(err)<.1
    motion=json.loads((Q/'motion.json').read_text())
    b=motion['box']
    assert all(i[3]<930 and (i[0]>=420 or i[1]>=140) for i in b['case'])
    assert all(i[3]<930 and (i[0]>=420 or i[1]>=140) for i in b['coil'])
    assert motion['max_subject']['value']<48
    assert all(max(b[k][j][3] for k in ('case','plinth','pad'))<=920 for j in range(144))
    assert max(r['shutter'] for r in rec.values()) <= .25
    assert max(r['pad_bevel'] for r in rec.values())<=920
    audit=sorted(rec.values(),key=lambda r:r['frame'])
    if not preview:
        import csv
        with (Q/'pad_y.csv').open('w') as fp:
            wr=csv.writer(fp)
            wr.writerow(['frame','seconds','pad_mesh_bottom_y','pad_bound_y','body_bound_y','plinth_bound_y','gap_to_subtitles','shell_opacity','internal_fade'])
            for r in audit:
                j=r['frame']-1;pad_y=b['pad'][j][3]
                wr.writerow([j+1,round(j/24,6),round(r['pad_bevel'],3),pad_y,b['case'][j][3],b['plinth'][j][3],930-pad_y,round(r['alpha'],5),round(r['interior'],5)])
    return dict(mesh_bottom_px=max(r['pad_bevel'] for r in rec.values()),pad_bound_px=motion['low_pad'],
                intro_angle=motion['rotation_deg_1p5s'],intro_orbit=motion['orbit_deg_1p5s'],
                max_landmark_motion=motion['peak_all'],max_projection_error_px=max(err),max_axis_error=max(orientation),hold=max(delta or [0]),
                maximum_subject_motion=motion['max_subject'],tracked=motion['tracking'])
def yprime(img):
    return img[...,0]*.2126+img[...,1]*.7152+img[...,2]*.0722
def sample(img,uv):
    x,y=np.moveaxis(np.clip(uv-.5,[0,0],[1918.999,1078.999]),-1,0)
    i=x.astype('i');j=y.astype('i');u=x-i;v=y-j
    return (img[j,i]*(1-u)+img[j,i+1]*u)*(1-v)+(img[j+1,i]*(1-u)+img[j+1,i+1]*u)*v
def fan_crop(img,n):
    # Rectify the fan plane; include all grille and blade details except hub and edge.
    a,r=np.meshgrid(np.arange(360)*np.pi/180,np.linspace(.157,.39,60))
    p=path.unit(np.stack([-.98*.402+r*np.cos(a),np.full_like(r,-.31),r*np.sin(a)],axis=-1))
    return sample(img,path.project(n,p))
def air_crop(img,n):
    # Matched sampling strip at the incoming turn, aligned by projection (not by brightness).
    x,z=np.meshgrid(np.linspace(.11,.89,96),np.linspace(-.113,.113,60))
    p=np.stack([-4.38+.93*x,1.36+.40*x,1.025+.54*x+z],axis=-1)
    return sample(img,path.project(n,p))
def diff(series):
    p=np.stack(series)
    out={}
    for lag in (1,2,3,4,5):
        a=np.abs(p[lag:]-p[:-lag])
        out['lag%d'%lag]=round(float(a.mean()),5)
        if lag==1:
            out['p99']=round(float(np.percentile(a,99)),3)
            out['over30_percent']=round(float((a>30).mean()*100),4)
    out['ratio_3_to_1']=round(out['lag3']/max(.0001,out['lag1']),4)
    return out
def phase(a,b):
    # Subpixel displacement from adjacent edge-rich crops using a windowed phase correlation.
    window=np.outer(np.hanning(a.shape[0]),np.hanning(a.shape[1]))
    def fft(u):return np.fft.rfft2((u-u.mean())*window)
    p=fft(a)*np.conj(fft(b))
    x=np.fft.irfft2(p/(np.abs(p)+1.e-5),s=a.shape,axes=(0,1))
    k,j=np.unravel_index(np.argmax(x),x.shape)
    def parab(m):return .5*(m[0]-m[2])/(m[0]-2*m[1]+m[2]+1.e-8)
    dy=parab(x[np.array([k-1,k,k+1])%x.shape[0],j])
    dx=parab(x[k,np.array([j-1,j,j+1])%x.shape[1]])
    return float(math.hypot((k if k<x.shape[0]/2 else k-x.shape[0])+dy,(j if j<x.shape[1]/2 else j-x.shape[1])+dx))
def region(patches):
    p=np.stack(patches)
    delta=np.diff(p,axis=0)
    noise=delta-np.median(delta,axis=(1,2),keepdims=True)
    return dict(pairs=len(delta),mad=float(np.abs(delta).mean()),residual_mad=float(np.abs(noise).mean()),
                p99=float(np.percentile(np.abs(noise),99)),max_mean=float(np.abs(noise).mean(axis=(1,2)).max()),
                max_translation=max(phase(a,b) for a,b in zip(p,p[1:])))
def hits(sample):
    r,g,b=np.moveaxis(sample.astype('i2'),-1,0)
    return int(np.sum(((r>175)&(r-g>32)&(r-b>70))|((b>207)&(b-r>82)&(g>135))))

def still_checks(final=False):
    out={}
    for f in [8,30,46,64,80,99,115,136]:
        name='f%04d.png'%f
        def read(folder):
            image,=rgb_frames(['-i',str(folder/name)])
            return image
        a=read(Q/'master')
        stats=dict(logo_hits=hits(a[:140,:420]),sub_hits=hits(a[930:]))
        if final:
            b=read(O/'png_v5')
            stats['abs_luma_diff']=float(np.abs(yprime(a)-yprime(b)).mean())
        out[f]=stats
    if not final:
        (Q/'precheck.json').write_text(json.dumps(dict(camera=check_pose(True),stills=out),indent=2)+'\n')
    return out
def holds(cmd):
    # Compare frame registration with a physical boundary next to the warming wall.
    # Compute the position of the falling edge at half contrast on each scanline.
    y=[yprime(im).astype('f') for im in rgb_frames(cmd,"select='lt(n,8)+gte(n,132)',")]
    assert len(y)==20
    def adjacent(crops):return [phase(a,b) for a,b in zip(crops,crops[1:])]
    pos=[]
    for a in y[8:]:
        rows=a[392:570,1570:1608].astype('d')
        threshold=(rows[:,:10].mean(1)+rows.min(1))*.5
        j=np.argmax(rows<threshold[:,None],axis=1)
        assert j.min()>0
        i=np.arange(len(rows))
        hi,lo=rows[i,j-1],rows[i,j]
        pos.append(1570+j-1+(hi-threshold)/(hi-lo))
    dp=np.abs(np.diff(pos,axis=0))
    return dict(first_fullframe=adjacent(y[:8]),last_fullframe=adjacent(y[8:]),
                last_plaster=adjacent([a[392:570,1511:1593] for a in y[8:]]),
                trim_edge_median=np.median(dp,axis=1).tolist(),trim_edge_p95=float(np.percentile(dp,95)))
def verify_holds():
    d={'movie':holds(['-i',str(V)]),'png':holds(['-framerate','24','-start_number','1','-i',str(O/'png_v5'/'f%04d.png')])}
    (Q/'holds.json').write_text(json.dumps(d,indent=2)+'\n')
    for key,v in d.items():
        print(key,{k:max(a) if isinstance(a,list) else a for k,a in v.items()})
def inspect(cmd):
    from collections import defaultdict
    data=defaultdict(list)
    top=[];bot=[];lamp=[];adj=[];previous=None
    for n,img in enumerate(rgb_frames(cmd)):
        f=n+1
        y=yprime(img).astype('f')
        if previous is not None:adj.append(float(np.abs(y-previous).mean()))
        previous=y
        if f<=8:
            data['initial_unit'].append(y[591:854,487:747])
            data['initial_wall'].append(y[152:309,1105:1513])
        if f>=133:
            data['end_unit'].append(y[617:815,363:699])
            data['end_roof'].append(y[75:290,1076:1560])
            data['end_stone'].append(y[813:851,917:1545])
            data['end_wall'].append(y[392:570,1511:1593])
            # Add the room corner and header. The flat, warming plaster alone has
            # weak phase response as small tone changes shift the quantized gradient.
            data['end_wall_edges'].append(y[272:748,1430:1762])
            data['end_structure'].append(y[210:882,825:1775])
        if 31<=f<=42:data['fan'].append(fan_crop(y,n))
        if f<=49:data['air'].append(air_crop(y,n))
        top.append(hits(img[:140,:420]));bot.append(hits(img[930:]))
        if f>90 or f<30:
            x,y0=path.project(n,[3.064,2.909,2.38])
            d=math.ceil(800/path.pose(n)[3]);x=int(x);y0=int(y0)
            a=img[max(0,y0-d):max(0,y0+d),max(0,x-d):max(0,x+d)]
            if a.size:lamp.append((int(a.max()),f))
    assert f==144
    out={k:diff(v) if k in ('fan','air') else region(v) for k,v in data.items()}
    out['safe_key_counts']=[max(top),max(bot)]
    out['safe_nonzero_frames']=[(j+1,x,y) for j,(x,y) in enumerate(zip(top,bot)) if x+y]
    out['lamp_peak']=max(lamp)
    out['brightness_delta']=dict(average=float(np.mean(adj)),maximum=max(adj),frame=int(np.argmax(adj))+2,values=adj)
    return out
def glint_flow(cmd):
    """Measure the direction of glints in the four straight runs after pose registration."""
    samples=[]
    x=np.linspace(.417,.746,166)
    z=np.array([.336,.159,-.018,-.195])
    coords=np.array([[[u,-.005,h+d] for u in (x if i%2 else x[::-1])] for i,h in enumerate(z) for d in [.001,.005,.009]])
    for f,img in enumerate(rgb_frames(cmd,"select='between(n,87,101)',"),87):
        xy=path.project(f,path.unit(coords))
        g=sample(yprime(img),xy).reshape(4,3,len(x)).mean(1)
        samples.append(g)
    assert len(samples)==15,len(samples)
    w=np.array(samples)
    def score(center,other):
        return np.mean((center-center.mean(axis=-1,keepdims=True))*(other-other.mean(axis=-1,keepdims=True)))/(center.std()*other.std())
    # Framewise gradient profiles suppress common illumination ramps.
    grad=w[:,:,6:]-w[:,:,:-6]
    ref=grad[:-1,:,23:-23]
    res=[]
    for i in range(4):
        scores=np.array([score(ref[:,i],grad[1:,i,23+j:grad.shape[-1]-23+j]) for j in range(-22,23)])
        best=int(np.argmax(scores))-22
        res.append(dict(straight=i+1,best_along_mm_f=round(float(best*np.diff(x)[0]*1000),2),corr=float(scores.max()),zero=float(scores[22])))
    return res

def loop_levels():
    """Compare matching visible sections of the six floor runs, 5.50 through 5.75 s inclusive."""
    import camera_v4 as previous
    x,y=np.meshgrid(np.linspace(.46,3.42,200),.645+.627*np.arange(6))
    p=np.stack((x,y,np.full_like(x,.336)),axis=2)
    xy=path.project(132,p)
    assert all(np.max(abs(mapping.project(n,p)-xy))<.01 for mapping in (previous,path) for n in range(132,139))
    out={}
    for v in ('v4','v5'):
        series=[]
        for img in rgb_frames(['-i',str(D/('heatpump_principle_'+v+'_6s.mp4'))],
                              "select='between(n,132,138)',"):
            # +/- 2 pixels compensates for refraction through the floor and film sampling.
            luma=yprime(img)
            series.append(np.max([sample(luma,xy+[0,j]) for j in range(-2,3)],axis=0))
        assert len(series)==7
        a=np.array(series)
        out[v]=dict(mean_Y=float(a.mean()),p95_Y=float(np.percentile(a,95)),peak_Y=float(a.max()),
                    per_frame_mean=a.mean(axis=(1,2)).tolist())
    return out
if __name__=='__main__':
    if '--preview' in sys.argv:
        print(still_checks())
        sys.exit(0)
    verify_holds()
    if '--holds' in sys.argv:sys.exit(0)
    files=sorted((O/'png_v5').glob('*.png'))
    assert [p.name for p in files]==['f%04d.png'%j for j in range(1,145)]
    result={'mp4':verify(),'camera':check_pose(),'loops':loop_levels(),'glint_flow':glint_flow(['-i',str(V)]),'still_match':still_checks(True),
            'animatic':len(sp.check_output(['ffmpeg','-v','error','-i',str(O/'animatic_v5.mp4'),'-vf','scale=1:1,format=gray','-f','rawvideo','-'])),
            'movie':inspect(['-i',str(V)]),'png':inspect(['-framerate','24','-start_number','1','-i',str(O/'png_v5'/'f%04d.png')])}
    assert result['animatic']==144
    (Q/'metrics.json').write_text(json.dumps(result,indent=2)+'\n')
    for k in ['movie','png']:result[k]['brightness_delta'].pop('values')
    print(json.dumps(result,indent=2))
