"""Measure the two decoded streams in presentation order, including cut boundaries."""
from compare import *
import re, time
def probe(path):
    msg=subprocess.run([FF,'-hide_banner','-threads','1','-i',str(path),'-vf','showinfo=checksum=0','-an','-f','null','-'],
        stderr=subprocess.PIPE,check=True).stderr.decode()
    spec=[ln.strip() for ln in msg.splitlines() if 'Duration:' in ln or 'Video: h264' in ln]
    assert 'Audio:' not in msg and all(k in ' '.join(spec) for k in ['1920x1080','30 fps','00:00:20.00','yuv420p(tv, bt709, progressive)','Video: h264'])
    ticks=[(int(i),int(t),int(key)) for i,t,key in re.findall(r'\bn:\s*(\d+)\s+pts:\s*(\d+)\s.*?iskey:(\d+)',msg)]
    assert len(ticks)==N and all(i==k and t==k*ticks[1][1] for k,(i,t,_) in enumerate(ticks))
    keys=[i for i,t,key in ticks if key]
    assert keys==lens.cuts[:-1],keys
    return dict(frames=len(ticks),pts_step=ticks[1][1],keyframes=keys,spec=spec,sha256=filehash(path),bytes=path.stat().st_size)
def geometry():
    cam=read('camera')['rows']
    cycles=read('cycles')
    comp=read('composite')
    old=ref('cycles')
    q=read('checks')
    assert q==ref('checks') and len(q)==600 and not any(r['intersections'] for r in q)
    assert len({r['bone_sha256'] for r in q})==1
    assert len(cam)==len(comp['rows'])==len(cycles)==660
    for c in cycles:
        assert all(c[k]==old[c['plate']][k] for k in ('frame','shot','lens','blender_matrix'))
        assert [c['width'],c['height']]==[W,H]
    drift=[]
    for j in range(10):
        v=[r for r in cam if r['view']==j]
        cg=[r for r in cycles if r['shot']==j]
        cp=[r for r in comp['rows'] if r['view']==j]
        assert [r['plate'] for r in cp]==[r['plate'] for r in v]==[r['plate'] for r in cg]
        ds=[float(abs(np.diff([r[k] for r in lst],axis=0)).max()) for lst,keys in [(v,('eye','axes','matrix','intrinsics','fov')),(cg,('blender_matrix','lens'))] for k in keys]
        drift.append(dict(view=j,frames=len(v),camera=max(ds),bones_px=max(r['bone_shift_px'] for r in cp)))
        assert max(ds)==drift[-1]['bones_px']==0
    assert len([r for r in comp['rows'] if r.get('qc_mae')==0])==len([k for k in lens.SAMPLES if k<N])
    sag=[r for r in comp['rows'] if 'cut_gap' in r]
    assert len(sag)==120 and min(r['cut_gap'] for r in sag)>0
    assert max(r.get('axilla_edges',0) for r in comp['rows'])==0
    turns={str(j+1):max(r['profile_turns'] for r in sag if r['view']==j and r['skin']>10.) for j in (2,5)}
    return dict(views=drift,intersections=0,min_gap_mm=min(min(r['gap']) for r in q),min_gap_px=min(r['cut_gap'] for r in sag),
       max_turns=turns,travel_mm=float(np.ptp([r['z'] for r in q])),bone_anchors=comp['rows'][0]['anchor_count'],
       samples=sorted(set(c['spp'] for c in cycles)),cycles_total_s=sum(r['seconds'] for r in cycles),
       composite_s=comp['seconds'],peak_mib=comp['peak_mib'],encode_s=read('encode')['seconds'],
       centre_error_mm=max(x['centre_error_mm'] for x in cycles),depth_samples=sum(r['sampled'] for r in comp['rows']))
def read_rim(img,j):
    # Rows in the visible free span, excluding bright bearings above and below.
    x,y,w,h=(449,168,80,206) if j==2 else (193,325,141,198)
    yy,xx=y*2,x*2
    d=img[yy:yy+h*2,xx:xx+w*2,1].astype('f')
    mask=d>=152
    if (not mask.any(axis=1).all()) or mask[:,-1].any():return None
    a=np.arange(len(d))
    b=w*2-1-np.argmax(mask[:,::-1],axis=1)
    cross=b+(d[a,b]-152)/(d[a,b]-d[a,b+1])
    sm=cv2.GaussianBlur(cross[:,None],(1,25),0,sigmaY=4.)[:,0]
    slope=np.diff(sm)
    slope=slope[abs(slope)>.025]
    return dict(turns=int((slope[1:]*slope[:-1]<0).sum()),max_d2=float(np.max(abs(np.diff(sm,2)))))
def compare(path):
    rows=[]
    pairs={}
    prev=lowlast=smalllast=signedlast=None
    # Captures are made from the encoded master only. Probe a static tail and
    # temporally adjacent moving frames at full resolution for visual inspection.
    samples=[0,599,128,327,394,553,187,265]
    groups=[[126,127,128,129,130],[325,326,327,328,329],[263,264,265,266,267],[551,552,553,554,555],[185,186,187,188,189]]
    boxes=[(872,208,250,490),(331,279,265,500),(846,80,294,504),(448,241,324,516),(862,292,340,502)]
    strips=[[] for g in groups]
    for i,(original,frame) in enumerate(zip(stream(REF,960,540),stream(path,W,H))):
        j=lens.shot(i)
        if i in lens.STILLS:pairs[i]=crops(i,original,frame)
        if i in samples:cv2.imwrite(str(WORK/f'dec{i:03d}.png'),frame)
        for g,ids in enumerate(groups):
            if i in ids:
                x,y,w,h=boxes[g]
                strips[g].append(frame[y:y+h,x:x+w].copy())
        low=down(frame)
        diff=cv2.absdiff(low,original)
        err=float(diff.mean())
        signed=cv2.subtract(low,original,dtype=cv2.CV_16S)
        rec=dict(frame=i,shot=j+1,mae=err,max_channel=int(diff.max()),signed_bgr=signed.mean(axis=(0,1)).tolist())
        if i not in lens.cuts:
            rec['hd_diff']=meanerr(frame,prev)
            rec['ref_diff']=meanerr(original,smalllast)
            rec['reduced_diff']=meanerr(low,lowlast)
            rec['delta_error']=meanerr(signed,signedlast)
            rec['against_prev']=meanerr(low,smalllast)
            rows[-1]['against_next']=meanerr(lowlast,original)
        if j==8:
            b,g,r=cv2.split(frame)
            val=.2126*r.astype('f')+.7152*g+.0722*b
            rec['max_Y']=float(val.max())
            rec['over210']=int(np.count_nonzero(val>210.))
        if i in (128,327):rec['rim']=read_rim(frame,j)
        hsv=cv2.cvtColor(frame,cv2.COLOR_BGR2HSV)
        rec['warm']=int(cv2.countNonZero(cv2.inRange(hsv,(0,121,159),(27,255,255)))+cv2.countNonZero(cv2.inRange(hsv,(171,121,159),(179,255,255))))
        rows.append(rec)
        prev,lowlast,smalllast,signedlast=frame,low,original,signed
    assert len(rows)==600
    for g,item in enumerate(strips):cv2.imwrite(str(WORK/f'strip{g}.png'),np.hstack(item))
    sheet(pairs,OUT/'relax_v6_1080_compare.jpg')
    summary=[]
    for j,(a,b) in enumerate(zip(lens.cuts,lens.cuts[1:])):
        q=rows[a:b]
        peak=max(q,key=lambda r:r['mae'])
        means={k:float(np.mean([r[k] for r in q if k in r])) for k in ['mae','against_prev','against_next','hd_diff','reduced_diff','ref_diff','delta_error']}
        summary.append(dict(shot=j+1,frames=b-a,max_mae=peak['mae'],max_frame=peak['frame'],max_channel=max(r['max_channel'] for r in q),
            peak_temporal_residual=max((r['delta_error'],r['frame']) for r in q[1:]),**means))
    return dict(shots=summary,rows=rows,mean_mae=float(np.mean([r['mae'] for r in rows])),max_mae=max(r['mae'] for r in rows),
       warm=sum(r['warm'] for r in rows),tail_diff=max(r['hd_diff'] for r in rows[586:]),
       max_Y09=max(r['max_Y'] for r in rows[525:]),over210=sum(r['over210'] for r in rows[525:]))
def main():
    movie=WORK/NAME if (WORK/NAME).exists() else OUT/NAME
    info=probe(movie)
    assert read('encode')['sha256']==info['sha256']
    geo=geometry()
    metrics=compare(movie)
    assert inventory()==read('baseline')
    print('video',info,'geometry',geo)
    print('comparisons', {k:v for k,v in metrics.items() if k not in ('rows','shots')})
    save('validation',dict(video=info,geometry=geo,metrics=metrics,baseline_unchanged=True))
    if movie!=OUT/NAME:
        assert not (OUT/NAME).exists()
        movie.replace(OUT/NAME)
if __name__=='__main__':main()
