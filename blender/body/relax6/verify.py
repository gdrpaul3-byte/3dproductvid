"""Decode the delivery, verify projection and contact records, then publish it."""
import re,subprocess
from movie import NAME,FF
from base import *
from PIL import Image, ImageDraw, ImageFont
import numpy as np,cv2,lens,beats
cv2.setNumThreads(1)

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def colour_tags(p):
    # An RGB pipe can leave primaries and transfer unspecified in the AVC VUI.
    target=WORK/'bt709.mp4'
    subprocess.run([FF,'-v','error','-y','-i',str(p),'-map','0:v:0','-an','-c:v','copy','-bsf:v',
        'h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1',
        '-colorspace','bt709','-color_primaries','bt709','-color_trc','bt709','-movflags','+faststart',str(target)],check=True)
    def frames(path):
        out=subprocess.check_output([FF,'-v','error','-threads','1','-i',str(path),'-pix_fmt','yuv420p',
              '-threads','1','-f','framemd5','pipe:1'])
        return [s for s in out.splitlines() if not s.startswith(b'#')]
    before=frames(p)
    assert len(before)==N and before==frames(target)
    data=probe(target)
    assert any('bt709, progressive' in s for s in data['spec'])
    data['tagged_without_reencode_frames']=len(before)
    return target,data
def probe(p):
    s=subprocess.run([FF,'-hide_banner','-threads','1','-i',str(p),'-vf','showinfo=checksum=0',
        '-an','-f','null','-'],stderr=subprocess.PIPE,check=True).stderr.decode()
    tags=[l.strip() for l in s.splitlines() if 'Duration:' in l or 'Video: h264' in l]
    assert all(t in ' '.join(tags) for t in ['960x540','30 fps','00:00:20.00','Video: h264','yuv420p','bt709'])
    assert 'Audio:' not in s
    ticks=[int(t) for t in re.findall(r'\bn:\s*\d+\s+pts:\s*(\d+)\s',s)]
    assert len(ticks)==N and ticks[0]==0 and np.ptp(np.diff(ticks))==0 and ticks[1]>0
    return dict(spec=tags,pts_step=ticks[1],sha256=sha(p),bytes=p.stat().st_size,frames=len(ticks))

def decode(p):
    proc=subprocess.Popen([FF,'-v','error','-threads','1','-i',str(p),'-pix_fmt','bgr24',
        '-threads','1','-f','rawvideo','pipe:1'],stdout=subprocess.PIPE)
    for i in range(N):
        raw=proc.stdout.read(960*540*3)
        assert len(raw)==960*540*3
        yield np.frombuffer(raw,'uint8').reshape(540,960,3)
    assert not proc.stdout.read(1) and proc.wait()==0

def label(draw,x,y,s,size=22,colour='#e6efff',bold=False,right=False):
    f=ImageFont.truetype('/System/Library/Fonts/AppleSDGothicNeo.ttc',size,index=6 if bold else 3)
    draw.text((x,y),s,font=f,fill=colour,anchor='rm' if right else 'lm')

still=[14,51,128,187,265,333,394,490,553]
edges=[i for j in range(9) for i in (lens.cuts[j],lens.cuts[j+1]-1)]
contact=[[106,117,128,159],[225,246,265,285],[310,323,340,358]]
def pressure_sheet(bank,records):
    # Pair every decoded exposure with the corresponding local vertex readings.
    board=Image.new('RGB',(1752,1164),'#080d1c')
    d=ImageDraw.Draw(board)
    label(d,40,49,'눌림과 복원',36,bold=True)
    label(d,1712,49,'상단 롤러 아래 피부 함몰 깊이   /   몸통의 공통 이동 제외',22,'#a1b5d6',right=True)
    d.line((40,90,1712,90),fill='#34415e',width=2)
    peaks={r['frame']:r['crowns'] for r in records if 'crowns' in r}
    for j,strip in enumerate(contact):
        y=154+340*j
        label(d,40,y-28,['03   측면 밀착과 복원','05   좌우 교대 주무름','06   선압박을 유지하며 하강'][j],24,'#dbcaff',True)
        for col,i in enumerate(strip):
            x=40+420*col
            board.paste(bank[i].resize((408,230),Image.Resampling.LANCZOS),(x,y))
            label(d,x,y+253,lens.timecode(i),19,'#9aaed3')
            a,b=[peaks[i][idx]['dent_mm'] for idx in (2,0)]
            desc=f'{a:.1f} mm' if j!=1 else f'좌 {a:.1f}  /  우 {b:.1f} mm'
            label(d,x+407,y+253,desc,21,'#e7efff',True,True)
    board.save(OUT/'relax_v6_press.jpg',quality=96,subsampling=0)
def sheet(bank):
    w,h,g,m=544,306,24,40
    W=3*w+2*m+2*g
    H=140+3*(h+74)
    board=Image.new('RGB',(W,H),'#080d1c')
    d=ImageDraw.Draw(board)
    label(d,m,54,'4구 롤러의 압박과 이완',39,bold=True)
    label(d,W-m,54,'인체 인서트  06      /      20초      ·      30 fps      ·      960 × 540',23,'#a1b5d6',right=True)
    d.line((m,100,W-m,100),fill='#34415e',width=2)
    for a,i in enumerate(still):
        x=m+(a%3)*(w+g)
        y=125+(a//3)*(h+74)
        board.paste(bank[i].resize((w,h),Image.Resampling.LANCZOS),(x,y))
        label(d,x,y+h+29,f'{a+1:02d}',25,'#c4abff',True)
        label(d,x+50,y+h+29,lens.names[a],24,'#e0eaff',True)
        label(d,x+w-1,y+h+29,lens.timecode(i),21,'#9aaed3',right=True)
    board.save(OUT/'relax_v6_contact.jpg',quality=96,subsampling=0)
    tiles=[]
    for i in edges:
        b=bank[i].resize((304,171),Image.Resampling.LANCZOS)
        tiles.append(np.array(b))
    first_last=np.vstack([np.hstack(tiles[i:i+6]) for i in range(0,len(tiles),6)])
    Image.fromarray(first_last).save(OUT/'relax_v6_edges.jpg',quality=95,subsampling=0)

def per_view(records):
    cam=read('camera')['rows']
    plates=read('cycles')
    views=[]
    assert all(sorted(p['plate'] for p in rows)==list(range(N+len(lens.extra))) for rows in (cam,plates,records))
    for rows,tag in [(cam,'view'),(plates,'shot'),(records,'view')]:
        assert all(lens.pair(r['plate'])==(r[tag],r['frame']) for r in rows)
    for j in range(len(lens.poses)):
        c=[r for r in cam if r['view']==j]
        p=[r for r in plates if r['shot']==j]
        s=[r for r in records if r['view']==j]
        def drift(rows,key):return float(np.max(np.abs(np.diff([row[key] for row in rows],axis=0))))
        values={k:drift(c,k) for k in ['eye','axes','matrix','intrinsics','fov']}
        values.update({k:drift(p,k) for k in ['blender_matrix','lens']})
        values['vertebrae_px']=max(r['bone_shift_px'] for r in s)
        assert not any(values.values()) and all(r['anchor_count']>0 for r in s)
        views.append(dict(view=j,frames=len(c),start=c[0]['frame'],end=c[-1]['frame'],
          horizontal_fov_deg=c[0]['fov'],anchors=s[0]['anchor_count'],max_delta=values))
    return views

def motion(q):
    assert len(q)==N and [r['frame'] for r in q]==list(range(N))
    assert len({r['bone_sha256'] for r in q})==1 and not any(r['intersections'] for r in q)
    assert q[0]['bone_sha256']==json.loads((OUT/'relax_v5_checks.json').read_text())[0]['bone_sha256']
    def measure(rows):
        peaks={k:max(r[k] for r in rows) for k in ('skin','muscle','rise','fold','settle')}
        peaks['local_skin_pct_R31']=peaks['skin']/31*100
        return dict(peaks_mm=peaks,carrier_travel_mm=float(np.ptp([r['z'] for r in rows])),
            wheel_travel_mm=np.ptp([np.array(r['centres'])[:,2] for r in rows],axis=0).tolist(),
            closest_sagittal_mm=np.min([r['gap'] for r in rows],axis=0).tolist(),
            spin_deg=np.ptp([r['spin'] for r in rows],axis=0).tolist())
    total=measure(q)
    assert max([total['carrier_travel_mm']]+total['wheel_travel_mm'])<=41.25 and min(total['closest_sagittal_mm'])>0
    peak=[r for r in q if max(r['pressure'])>=.85]
    total.update(high_load_frames=len(peak),signed_volume_relative_error_max=max(abs(r['vin']-r['vout'])/r['vin'] for r in peak),
       pitch_deg=[min(min(r['pitch_l'],r['pitch']) for r in q),max(max(r['pitch_l'],r['pitch']) for r in q)],
       hits=0,bone_sha256=q[0]['bone_sha256'])
    return dict(total=total,shots=[measure(q[a:b]) for a,b in zip(lens.cuts,lens.cuts[1:])])

def previous():
    old={}
    for i in ['relax_v1','relax_v2','relax_v3','relax_v4','relax_v5','preview_v4']:
        prev=json.loads((OUT/(i+'_validation.json')).read_text())['summary']['videos']
        for p,x in prev.items():old[p]=sha(OUT/p)==x['sha256']
    return old
def run():
    path=WORK/NAME if (WORK/NAME).is_file() else OUT/NAME
    stats=probe(path)
    if not any('bt709, progressive' in s for s in stats['spec']):
        path,stats=colour_tags(path)
    q=read('checks')
    combo=read('composite')
    records=combo['rows']
    plates=read('cycles')
    err=[r['qc_mae'] for r in records if 'qc_mae' in r]
    assert len(err)==len([k for k in lens.SAMPLES if k<N]) and max(err)<.1
    views=per_view(records)
    summary=dict(videos={NAME:stats},views=views,motion=motion(q),previous=previous(),
       depth_samples=sum(r['sampled'] for r in records),depth_max_rgb_error=max(r['max_rgb_error'] for r in records),
       qc_stills=len(err),qc_mae_max=max(err),cycles_seconds=sum(r['seconds'] for r in plates),
       centre_error_mm=max(r['centre_error_mm'] for r in plates),composite_seconds=combo['seconds'])
    cut_records=[r for r in records if 'cut_gap' in r]
    assert len(cut_records)==120 and min(r['cut_gap'] for r in cut_records)>0
    summary['sagittal_pixels']=dict(overlaps=0,min_gap=min(r['cut_gap'] for r in cut_records),max_adjust=max(r['cut_adjust'] for r in cut_records))
    summary['cues']=beats.export(q)['peaks']
    summary['axilla_edges_max']=max(r.get('axilla_edges',0) for r in records)
    for j in (2,5):
        group=[r for r in cut_records if r['view']==j]
        pressed=[r for r in group if r['skin']>10.0]
        summary['profile%02d'%(j+1)]=dict(frames=len(group),pressed=len(pressed),
            max_turns=max(r['profile_turns'] for r in pressed),max_second_difference=max(r['profile_curve'] for r in group))
    summary['camera_min_cut_tail']=min(r['cut_margin_frames'] for r in summary['cues'])
    summary['ascent_min_pct_radius']=min(c['pct_radius'] for r in q[465:497] for c in r['crowns'])
    bank={}
    prev=None
    rows=[]
    for i,fr in enumerate(decode(path)):
        if i in edges+still+sum(contact,[]):bank[i]=Image.fromarray(fr[:,:,::-1])
        h,s,v=cv2.split(cv2.cvtColor(fr,cv2.COLOR_BGR2HSV))
        hot=((h<=27)|(h>170))&(s>120)&(v>158)
        purple=(h>=122)&(h<=156)&(s>62)&(v>95)
        r=dict(frame=i,shot=lens.shot(i)+1,hot_pixels=int(hot.sum()),purple_pixels=int(purple.sum()),
           purple_rgb=fr[purple].mean(0)[::-1].tolist() if purple.any() else None,
           mean_diff=float(cv2.absdiff(fr,prev).mean()) if prev is not None else 0.)
        if lens.shot(i)==8:
            Y=.2126*fr[:,:,2]+.7152*fr[:,:,1]+.0722*fr[:,:,0]
            r.update(max_luma=float(Y.max()),p99=float(np.percentile(Y,99)),fibre_region=float(Y[140:425,270:370].mean()),over210=int((Y>210).sum()))
        rows.append(r)
        prev=fr
    summary.update(hot_pixels=sum(r['hot_pixels'] for r in rows),purple_min_pixels=min(r['purple_pixels'] for r in rows),
        inside_shot_max_diff=max((r['mean_diff'],r['frame']) for r in rows if r['frame'] not in lens.cuts))
    summary['luma09_max']=max(r.get('max_luma',0) for r in rows)
    summary['luma09_over210']=sum(r.get('over210',0) for r in rows)
    assert not summary['luma09_over210'],summary['luma09_max']
    summary['last_half_mean_diff_max']=max(r['mean_diff'] for r in rows[586:])
    summary['wash_region_luma_range']=[min(r['fibre_region'] for r in rows[525:]),max(r['fibre_region'] for r in rows[525:])]
    # Check the two former pauses on the decoded signal as well as in the mesh.
    summary['tails']={}
    for j in (2,5):
        b=lens.cuts[j]
        a=b-24
        k=3 if j==2 else 2
        values=[q[i]['crowns'][k]['dent_mm'] for i in range(a,b)]
        pixel=[r['mean_diff'] for r in rows[a+1:b]]
        summary['tails'][str(j)]=dict(first=a,last=b-1,wheel=k,depth_mm=[values[0],max(values),values[-1]],
            mean_pixel_change=float(np.mean(pixel)),still_pairs=sum(v==0 for v in pixel))
        assert np.ptp(values)>2.0 and min(pixel)>0.
    assert summary['axilla_edges_max']==0 and summary['ascent_min_pct_radius']>=25.
    assert summary['camera_min_cut_tail']>=15 and all(summary['previous'].values())
    sheet(bank)
    pressure_sheet(bank,records)
    save('validation',dict(summary=summary,rows=rows))
    print(json.dumps({k:v for k,v in summary.items() if k not in ('views','motion')},ensure_ascii=False,indent=1))
    if path!=OUT/NAME:path.replace(OUT/NAME)
    if path.name=='bt709.mp4' and (WORK/NAME).is_file():(WORK/NAME).unlink()
if __name__=='__main__':run()
