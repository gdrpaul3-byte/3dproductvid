"""Local delivery checks. Invoke with Blender's bundled python3.13 and ffmpeg on PATH."""
import subprocess as sp
import json, struct, re
from pathlib import Path
import numpy as np
D=Path(__file__).parent.resolve()
O=D.parent/'out'/'daesung-heatpump'
Q=O/'qc_v7'
V=D/'heatpump_principle_v7_6s.mp4'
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
import ast,csv,sys
from math import pi
sys.dont_write_bytecode=True
sys.path.insert(0,str(D))
import camera_v5, camera_v6
import transfer_v6,transfer_v7
from qc_v6 import rgb_frames,yprime,sample,hits,holds,inspect
CHECK=[61,73,85,106,121,124,127]
def dump(name,data):
    (Q/name).write_text(json.dumps(data,indent=2,allow_nan=False)+'\n')
    return data
def read(f):
    a,=rgb_frames(['-i',str(f)])
    return a
def pixel_check():
    f='f0001.png'
    # Decode both RGB PNGs directly, with no YUV conversion.
    a,b=[read(p/f) for p in [O/'png_v6',Q/'master']]
    d=np.abs(a.astype('i2')-b)
    return dump('pixel_match.json',dict(frame=1,max_channel_delta=int(d.max()),
          differing_pixels=int((d.max(2)>0).sum()),tested_pixels=d.shape[0]*d.shape[1],
          reuse=bool(d.max()<=1)))

def effects():
    # Replay v5's original transport function alone on black, as in the v6 report.
    src=D/'heatpump_v5.py'
    old=next(node for node in ast.parse(src.read_text()).body if isinstance(node,ast.FunctionDef) and node.name=='transport')
    def sm(x):
        a=np.clip(x,0,1)
        return a*a*(3-2*a)
    H,W=1080,1920
    Y,X=np.ogrid[:H,:W]
    ns=dict(np=np,pi=pi,sm=sm,ratio=1.,W=W,H=H,X=X.astype('f')+.5,Y=Y.astype('f')+.5,
            trans=lambda *p:camera_v5.unit(p),px=lambda p:camera_v5.project(n,p).astype('f'))
    exec(compile(ast.Module(body=[old],type_ignores=[]),str(src),'exec'),ns)
    layer=np.zeros((H,W,3),'f')
    values=[]
    for n in range(60,85):
        row=[n+1,n/24]
        for camera,fn in [(camera_v5,ns['transport']),(camera_v6,transfer_v6.transport),(camera_v6,transfer_v7.transport)]:
            layer.fill(0)
            fn(layer,n/24)
            y=layer[:,:,0]*.2126+layer[:,:,1]*.7152+layer[:,:,2]*.0722
            # Match the same 305 x 100 mm window around each transfer region,
            # including the unlit space. Account for framing on every sample.
            x,z=np.meshgrid(np.linspace(0,.305,306),np.linspace(-.050,.050,101))
            xyz=np.stack([.016+x,.008+.010*x/.305,z],-1)
            means=[sample(y,camera.project(n,camera.unit(xyz+[0,0,h]))).mean() for h in (.246,-.106)]
            row.extend([float(y.max()),float(np.mean(means))])
        values.append(row)
    with (Q/'transfer_y.csv').open('w') as fp:
        w=csv.writer(fp);w.writerow(['frame','time','v5_peak','v5_mean','v6_peak','v6_mean','v7_peak','v7_mean']);w.writerows(values)
    a=np.array(values)
    result={}
    for label,d in [('peak',a[:,2::2].max(0)),('mean',a[:,3::2].mean(0))]:
        result[label]=dict(v5=d[0],v6=d[1],v7=d[2],change_vs_v5_pct=(d[2]/d[0]-1)*100,change_vs_v6_pct=(d[2]/d[1]-1)*100)
    assert result['peak']['change_vs_v5_pct']<=-25
    return dump('transfer_y.json',result)

def pulse_widths():
    # Numerical widths of the *whole* v6 composite waveform at each primary maximum.
    # For v7 the trough value is the continuous background warmth.
    def old(u):
        p=2*pi*u/1.32+.35*np.sin(2*pi*u/2.64)
        return .82*(.5+.5*np.cos(p))**5+.43*(.5+.5*np.cos(2*p-.84))**13+.105*(.5+.5*np.cos(3*p+.97))**7
    out={}
    for version,period,fun in [('v6',2.64,old),('v7',transfer_v7.PITCH,transfer_v7.floor_wave)]:
        x=np.arange(0,period,1.e-5)
        y=fun(x)
        peaks=np.flatnonzero((y>=np.roll(y,1))&(y>np.roll(y,-1))&(y>.66*y.max()))
        data=[]
        for i in peaks:
            def width(sign):
                v=y[(i+sign*np.arange(len(y)))%len(y)]
                z=(v-y.min())/(v[0]-y.min())
                return np.array([np.argmax(z<=m) for m in [.9,.5,.1]])*1e-5
            l,r=width(-1),width(1)
            data.append(dict(fwhm_m=l[1]+r[1],left_10_90_m=l[2]-l[0],right_90_10_m=r[2]-r[0]))
        out[version]=dict(period_m=period,trough=float(y.min()),peak=float(y.max()),mean=float(y.mean()),primary=data)
    assert out['v7']['primary'][0]['fwhm_m']>2*max(row['fwhm_m'] for row in out['v6']['primary'])
    return dump('pulse_widths.json',out)

def profile(y,n):
    # The first three long runs are already full at t=5.00. Clip before the U-turns
    # and avoid the partially filled rear run and furniture throughout the test.
    x,z=np.meshgrid(np.linspace(.46,3.52,307),.645+.627*np.arange(3))
    p=np.stack([x,z,np.full_like(z,.336)],axis=-1)
    uv=camera_v6.project(n,p)
    assert np.all((uv>0)&(uv<[1920,1080]))
    return sample(y,uv)
def describe(p):
    return dict(lo=float(p.min()),hi=float(p.max()),mean=float(p.mean()),ratio=float(p.max()/p.min()))
def preview():
    proof=pixel_check()
    print('control',proof)
    print('transfer',effects())
    print('pulses',pulse_widths())
    s={}
    for f in CHECK:
        name='f%04d.png'%f
        im=read(Q/'master'/name)
        row=s[f]=dict(logo=hits(im[:140,:420]),subtitle=hits(im[930:]))
        if f>=121:
            row['v6']=describe(profile(yprime(read(O/'png_v6'/name)),f-1))
            row['v7']=describe(profile(yprime(im),f-1))
            print(f,row)
    dump('preview.json',s)
    assert all(not (r['logo'] or r['subtitle']) for r in s.values())

def floor_curves(source,versions):
    # Frame-registered Y' from the two versions. PNG and MP4 have separate datasets.
    g=np.load(Q/'circuit.npz')
    s,xyz=g['s'],g['xyz']
    a,b=float(g['feed']),float(g['floor'])
    x,y,z=xyz.T
    tt=np.interp(s,[0,a,b,s[-1]],[3.8,4.176,5.11,5.56])
    active=np.arange(96,144)[:,None]/24>=tt+.028
    areas=dict(floor=(x>.175)&(s>=a)&(z<.39),elbow=(s>.14)&(s<.87),all=np.ones_like(s,dtype=bool))
    detail,scene,ratios,lines=[],[],[],[]
    result={}
    for v,cmd in versions.items():
        cover=[];m=[];pp=[]
        for n,img in enumerate(rgb_frames(cmd,"select='between(n,96,143)',"),96):
            yy=yprime(img)
            xy=camera_v6.project(n,xyz)
            cover.append(np.all((xy>1)&(xy<[1919,1079]),axis=1))
            m.append(sample(yy,xy))
            if 120<=n<=126:
                val=profile(yy,n)
                pp.append(val)
                info=describe(val)
                ratios.append([n+1,n/24,v,*info.values()])
                for j in range(3):
                    lines.append([n+1,n/24,v,j+1,*val[j]])
        assert len(m)==48 and len(pp)==7
        p=np.stack(pp);q=np.stack(m);cover=np.stack(cover)
        info=describe(p)
        info.update(mean_of_ratios=float(np.mean([r[-1] for r in ratios if r[2]==v])),
                    adjacent_mad=float(np.abs(np.diff(p,axis=0)).mean()),
                    adjacent_p95=float(np.percentile(np.abs(np.diff(p,axis=0)),95)))
        result[v]=dict(profile=info)
        for section,area in areas.items():
            mask=cover&area&active
            for period,lo,hi in [('all',96,143),('focus',114,126),('elbows',102,108)]:
                within=(np.arange(96,144)>=lo)&(np.arange(96,144)<=hi)
                hit=mask&within[:,None]
                if hit.any():
                    result[v][section+'_'+period]=dict(mean=float(q[hit].mean()),max=float(q[hit].max()),count=int(hit.sum()))
            for i,row in enumerate(mask):
                if row.any():scene.append([i+97,v,section,int(row.sum()),float(q[i,row].mean())])
    for name,titles,rows in [
        ('profiles',['frame','time','version','min','max','mean','max_min'],ratios),
        ('profile_samples',['frame','time','version','run',*['%.2f'%x for x in np.linspace(.46,3.52,307)]],lines),
        ('circuit',['frame','version','region','n','mean_yprime'],scene)]:
        with (Q/(name+'_'+source+'.csv')).open('w') as fp:
            wr=csv.writer(fp);wr.writerow(titles);wr.writerows(rows)
    return result

def camera_check():
    # Use the measured v7 positions, looking for deviations from the v6 take.
    def poses(v):
        rows=(O/('qc_'+v)/'projection_finish.jsonl').read_text().splitlines()
        return {q['frame']:q for q in map(json.loads,rows)}
    a,b=poses('v6'),poses('v7')
    assert sorted(a)==sorted(b)==list(range(1,145))
    fields='eye axis sensor focus lens shutter alpha interior'.split()
    assert all(a[j][k]==b[j][k] for j in a for k in fields)
    boxes=json.loads((O/'qc_v6/motion.json').read_text())['box']
    assert all(r[0]>=420 or r[1]>=140 for r in boxes['case']+boxes['coil'])
    assert all(r[3]<930 for key in ('case','pad','coil','floor') for r in boxes[key])
    with (Q/'pad_y.csv').open('w') as fp:
        wr=csv.writer(fp);wr.writerow(['frame','seconds','v6_bottom_y','v7_bottom_y','bounding_y','margin_to_y930'])
        for i in sorted(b):
            r=b[i]
            assert abs(r['pad_bevel']-a[i]['pad_bevel'])<.001
            wr.writerow([i,(i-1)/24,a[i]['pad_bevel'],r['pad_bevel'],r['pad_bottom'],930-r['pad_bevel']])
    return dict(frames=len(b),matching=fields,mesh_max_y=max(x['pad_bevel'] for x in b.values()),
               box_max_y=max(x['pad_bottom'] for x in b.values()))

def profile_chart():
    """One unobstructed run, sampled in the identical 3D positions for both versions."""
    with (Q/'profile_samples_mp4.csv').open() as fp:
        rows=list(csv.reader(fp))[1:]
    lines={(int(i),v):np.array(vals,float) for i,t,v,j,*vals in rows if int(j)==1}
    v6='#9dbbd9';v7='#ff9955'
    lo,hi=30,210
    svg=['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1100 740" width="1100" height="740">',
         '<rect width="1100" height="740" rx="14" fill="#0c1928"/>',
         '<g font-family="Apple SD Gothic Neo, sans-serif" fill="#e6edf7">']
    def txt(x,y,s,size=15,c='#ccdaeb'):
        svg.append(f'<text x="{x}" y="{y}" fill="{c}" font-size="{size}">{s}</text>')
    def line(x,y,x2,y2,c,w=1):
        svg.append(f'<path d="M{x} {y}L{x2} {y2}" fill="none" stroke="{c}" stroke-width="{w}"/>')
    txt(46,47,'바닥 난방 배관의 위치별 밝기',26,'#f2f7ff')
    txt(46,78,'거실 앞쪽 첫 번째 직선 구간  ·  MP4  ·  8비트 Y′',16)
    for x,ver,col in [(836,'v6',v6),(947,'v7',v7)]:
        line(x,49,x+40,49,col,3);txt(x+51,55,ver,19,col)
    for j,f in enumerate((121,124,127)):
        top=116+191*j
        def yy(y):return top+152-(y-lo)/(hi-lo)*152
        txt(36,top+22,f'{(f-1)/24:.3f} s',19,'#f2f7ff')
        txt(36,top+48,'f%03d'%f)
        for y in (60,120,180):
            line(176,yy(y),1050,yy(y),'#2a4052')
            txt(132,yy(y)+5,str(y),13)
        for s in (0,1,2,3):
            x=176+s/3.06*874
            line(x,top,x,top+152,'#22394b')
            if j==2:txt(x-4,top+177,str(s),14)
        for v,col in [('v6',v6),('v7',v7)]:
            pts=' '.join(f'{176+k/306*874:.2f},{yy(y):.2f}' for k,y in enumerate(lines[f,v]))
            svg.append(f'<polyline fill="none" stroke="{col}" stroke-width="2.4" stroke-linejoin="round" points="{pts}"/>')
    txt(448,718,'표본 시작점에서 관을 따라 잰 거리 (m)',15)
    svg.append('</g></svg>')
    (Q/'profile.svg').write_text('\n'.join(svg))

def marker_motion(source):
    """Follow the two central particle strips near the full-size exchanger."""
    x=np.arange(.054,.249,.001)
    local=np.stack([np.stack([.016+x,.008+.010*x/.305,np.full_like(x,h)],axis=-1)
                    for z in (.246,-.106) for h in (z-.022,z,z+.022)])
    values=[]
    for n,rgb in enumerate(rgb_frames(['-i',str(source)],"select='between(n,60,84)',"),60):
        values.append(sample(yprime(rgb),camera_v6.project(n,camera_v6.unit(local))))
    assert len(values)==25
    # Removing the local gradient of the background by differencing and centering
    # across time leaves moving particle edges in each row.
    a=np.stack(values)
    a=a-a.mean(0)
    d=a[...,6:]-a[...,:-6]
    out={}
    for name,band in [('upper',d[:,:3]),('lower',d[:,3:])]:
        scores=[]
        for lag in range(-21,22):
            pa=band[:-1,:,22:-22]
            pb=band[1:,:,22+lag:lag-22]
            scores.append(float(np.corrcoef(pa.ravel(),pb.ravel())[0,1]))
        j=int(np.argmax(scores))-21
        out[name]=dict(mm_per_frame=j,peak_corr=max(scores),opposite=scores[21-j],zero=scores[21])
    return out

def detail():
    # Full-resolution paired crops of the original PNGs for visual comparison.
    for kind,first in [('transfer',61),('floor',109)]:
        with sp.Popen(['ffmpeg','-y','-v','error','-f','rawvideo','-pix_fmt','rgb24','-s','480x296','-i','-',
                       '-vf','tile=5x2:padding=3:color=0x122333','-frames:v','1','-q:v','1',str(Q/(kind+'.jpg'))],stdin=sp.PIPE) as proc:
            for v in [6,7]:
                for f in range(first,first+25,6):
                    source=O/('png_v%d'%v)/('f%04d.png'%f)
                    at=camera_v6.unit([.168,.013,.070]) if kind=='transfer' else [1.97,1.54,.336]
                    x,y=np.rint(camera_v6.project(f-1,at)).astype(int)
                    x=np.clip(x,240,1680);y=np.clip(y,148,932)
                    proc.stdin.write(read(source)[y-148:y+148,x-240:x+240].tobytes())
            proc.stdin.close()
            assert proc.wait()==0

def verify_render():
    files=sorted((O/'png_v7').glob('*.png'))
    assert [p.name for p in files]==['f%04d.png'%j for j in range(1,145)]
    control=pixel_check()
    for j,f in enumerate(files,1):
        with f.open('rb') as fp:
            h=fp.read(26)
        assert h[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>IIBB',h[16:26])==(1920,1080,8,2)
        if j<49 and control['reuse']:
            assert f.read_bytes()==(O/'png_v6'/f.name).read_bytes()
    png=['-framerate','24','-start_number','1','-i',str(O/'png_v7'/'f%04d.png')]
    movie=['-i',str(V)]
    out=dict(video=verify(),motion=marker_motion(V),camera=camera_check(),control=control,transfer=effects(),pulse=pulse_widths())
    for source,cmd in [('png',png),('mp4',movie)]:
        info=inspect(cmd)
        assert info['safe_key_counts']==[0,0]
        pair={'v6':['-i',str(D/'heatpump_principle_v6_6s.mp4')] if source=='mp4' else
                   ['-framerate','24','-start_number','1','-i',str(O/'png_v6'/'f%04d.png')],'v7':cmd}
        out[source]=dict(floor=floor_curves(source,pair),checks=info,holds=holds(cmd))
    dump('metrics.json',out)
    profile_chart();detail()
    print('verified',out['video'],out['camera'])
    for key in ('v6','v7'):
        r=out['mp4']['floor'][key];print(key,r['profile'],r['all_all'])
if __name__=='__main__':
    if '--preview' in sys.argv:preview()
    else:verify_render()
