"""Stream the finished A/B files, check PTS, registration and surface stability.

The old clean edit is opened only here, never as a source for rendering.
Coordinates for charts are in the 960-wide reference grid. All temporal
measurements are performed on original decoded 1920-wide frames.
"""
import csv
import json
import re
import subprocess
from collections import deque
from contextlib import contextmanager

import cv2 as cv
import numpy as np

from film import EDITS, OUT, FF, NATIVE, plan

cv.setNumThreads(1)
REF = OUT / 'preview_r7_clean.mp4'
CROPS = {
    47: ('Reveal', 340, 73),
    120: ('Lift', 344, 111),
    219: ('Kneading', 365, 125),
    385: ('Upper roller', 283, 28),
    427: ('Arm and drive', 467, 112),
    469: ('Lower rollers', 359, 325)
}
SCALE = 2


@contextmanager
def stream(path,w,h,limit):
    cmd=[FF,'-nostdin','-v','error','-xerror','-threads','1','-i',str(path),
         '-filter_threads','1','-an','-vf',
         'scale=in_color_matrix=bt709:in_range=tv:out_range=full,format=bgr24',
         '-frames:v',str(limit),'-fps_mode','passthrough','-threads','1',
         '-f','rawvideo','pipe:1']
    with subprocess.Popen(cmd,stdout=subprocess.PIPE) as proc:
        def frames():
            while True:
                buf=proc.stdout.read(w*h*3)
                if not buf:
                    break
                assert len(buf)==w*h*3
                yield np.frombuffer(buf,np.uint8).reshape(h,w,3)
        try:
            yield frames()
        finally:
            proc.stdout.close()
    assert proc.returncode==0


def check_encoded(file, expected):
    cmd = [FF,'-hide_banner','-nostats','-xerror','-threads','1','-i',str(file),
           '-filter_threads','1','-vf','showinfo','-f','null','-']
    lines = subprocess.run(cmd,capture_output=True,text=True,check=True).stderr
    video=next(l.strip() for l in lines.splitlines() if 'Video: h264' in l)
    assert all(s in video for s in ('yuv420p','bt709','1920x1080','30 fps')),video
    assert 'Audio:' not in lines
    tb=re.search(r'config in time_base:\s*(\d+)/(\d+)',lines)
    num,den=map(int,tb.groups())
    nums=re.findall(r'\bn:\s*(\d+)\s+pts:\s*(-?\d+)',lines)
    assert len(nums)==expected, len(nums)
    for i,(index,pts) in enumerate(nums):
        assert i==int(index) and int(pts)*num*30==den*i, (i,index,pts)
    tags=next(l.split('color_range:')[-1] for l in lines.splitlines() if 'color_range:' in l)
    assert all(f'{k}:bt709' in tags for k in ('color_space','color_primaries','color_trc')),tags
    return dict(video=video,frames=len(nums),timebase=[num,den],tags=tags,
                first_pts=0,last_pts=int(nums[-1][1]),bytes=file.stat().st_size)


def text(pic,msg,x,y,size=.56,color=(244,241,237)):
    cv.putText(pic,msg,(x,y),cv.FONT_HERSHEY_SIMPLEX,size,color,1,cv.LINE_AA)


ACCENT = (190,216,131)
def layout():
    sheet=np.full((122+6*386+55,1720,3),(27,22,19),np.uint8)
    text(sheet,'R7    /    CLEAN EDITS       +       NATIVE RESOLUTION CHECK',28,42,.81)
    for x,msg in [(28,'FRAMING   /   FILM INDEX'),(414,'540p   /   2x BICUBIC'),(1066,'1080p   /   1:1 CROP')]:
        text(sheet,msg,x,94,.60,ACCENT)
    text(sheet,'Frames are zero-based.  Each crop covers the same 320 x 180 reference pixels.  Both columns show decoded H.264.',28,sheet.shape[0]-20,.53)
    return sheet


def tile(sheet, key, index, ref, hd):
    label,x,y=CROPS[index]
    offset=EDITS[key][0]
    top=122+386*list(CROPS).index(index)
    small=cv.resize(hd,(360,203),interpolation=cv.INTER_AREA)
    x0,y0=round(x*360/960), round(y*203/540)
    cv.rectangle(small,(x0,y0),(x0+120,y0+67),ACCENT,1,cv.LINE_AA)
    sheet[top+47:top+250,28:388]=small
    text(sheet,key+'    /    '+label,28,top+27,.64)
    text(sheet,'FILM    '+str(index).zfill(3),28,top+293,.59,ACCENT)
    text(sheet,'CLIP    '+str(index-offset).zfill(3),28,top+324,.52)
    sheet[top:top+360,414:1054]=cv.resize(ref[y:y+180,x:x+320],(640,360),interpolation=cv.INTER_CUBIC)
    sheet[top:top+360,1066:1706]=hd[y*2:y*2+360,x*2:x*2+640]


def align(center,adjacent):
    h,w=center.shape
    g=cv.calcOpticalFlowFarneback(center,adjacent,None,.5,3,19,4,5,1.1,0)
    g[:,:,0]+=np.arange(w,dtype=np.float32)
    g[:,:,1]+=np.arange(h,dtype=np.float32)[:,None]
    return cv.remap(adjacent,g,None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)


def surface_boxes(i):
    # The travelling reveal itself must not contaminate the cloth statistic.
    p=plan(i)
    if i<290:
        if i<=46:
            yield 'covered_center',(430,263,146,101)
        yield 'fabric_side',(322,254,18,68)
        # The top seam rises by ~22 preview pixels over the approach.
        # Follow the camera's nodal travel, keeping a narrow band on teeth.
        top=round(21 + 22*(p.distance-2600)/230)
        yield 'top_zip',(456,top,165,18)
        if i>=90:
            yield 'belt',(536,286,12,22)
        if i<90:
            return
    else:
        yield 'belt',(572,13,9,42)
    k=0 if i<290 else 2
    x,y=np.rint(p.xy(p.anchors[k])).astype(int)
    r=50 if i<290 else 74
    yield 'roller_highlight',(x-r,y-r,2*r,2*r)


def surface_samples(window,i,records):
    (a,_),(b,bgr),(c,_)=window
    for name,(x,y,w,h) in surface_boxes(i):
        x,y,w,h=[q*SCALE for q in [x,y,w,h]]
        pad=min(x,y,1920-x-w,1080-y-h,24)
        roi=np.s_[y-pad:y+h+pad,x-pad:x+w+pad]
        center=b[roi]
        u,v=align(center,a[roi]),align(center,c[roi])
        core=np.s_[pad:pad+h,pad:pad+w]
        diff=np.abs(center.astype(np.float32)-(u.astype(np.float32)+v)*.5)[core]
        plain=np.abs(center.astype(np.float32)-(a[roi].astype(np.float32)+c[roi])*.5)[core]
        mask=np.ones((h,w),bool)
        if name=='roller_highlight':
            hsv=cv.cvtColor(bgr[roi][core],cv.COLOR_BGR2HSV)
            mask=cv.erode(cv.inRange(hsv,(118,30,58),(160,255,255)),np.ones((5,5),np.uint8))>0
            gray=center[core]
            mask &= gray>=np.percentile(gray[mask],85)
        assert mask.sum()>50
        section=('opening' if i<90 else 'lift' if i<189 else 'knead' if i<290 else 'depth')
        records.append([i,section,name,x,y,w,h,int(mask.sum()),float(diff[mask].mean()),
                        float(plain[mask].mean()),float(np.percentile(diff[mask],95))])


def aggregate(records):
    results={}
    for section,name in sorted({(row[1],row[2]) for row in records}):
        rows=np.array([[row[0],*row[8:]] for row in records if row[1:3]==[section,name]])
        err=rows[:,1]
        results[section+'_'+name]=dict(n=len(rows),mean=float(err.mean()),
            p95_frame=float(np.percentile(err,95)),peak=float(err.max()),
            frame=int(rows[err.argmax(),0]),unregistered=float(rows[:,2].mean()))
    return results


def compare(part,ref,start,stop,chart,frames,surfaces):
    file=OUT/f'r7_1080_{part}.mp4'
    report=check_encoded(file,stop-start)
    window=deque(maxlen=3)
    recent=deque(maxlen=5)
    old_low=old_ref=None
    samples=[]
    # Sweep lags in [-2,+2]. All five use the same central film frames.
    scores=[]
    events={}
    peak=(-1,None,None,None)
    with stream(file,1920,1080,stop-start) as decoded:
        for j,im in enumerate(decoded):
            i=start+j
            base=next(ref)
            low=cv.resize(im,(960,540),interpolation=cv.INTER_AREA)
            d=cv.absdiff(low,base)
            if d.max()>peak[0]:
                yy,xx,channel=np.unravel_index(d.argmax(),d.shape)
                peak=(int(d.max()),i,[int(xx),int(yy)],'BGR'[channel])
            y=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
            basey=cv.cvtColor(base,cv.COLOR_BGR2GRAY)
            ly=cv.cvtColor(low,cv.COLOR_BGR2GRAY)
            # Centred on the mechanism, excluding the near-static surrounds.
            box=np.s_[80:510,315:733] if part=='A' else np.s_[30:520,238:715]
            recent.append((basey[box].copy(),ly[box].copy()))
            if len(recent)==5:
                scores.append([float(cv.absdiff(src,recent[2][1]).mean()) for src,_ in recent])
            # Phase correlation is a separate, subpixel framing check.
            c1=cv.GaussianBlur(basey.astype(np.float32),(5,5),0.9)
            c2=cv.GaussianBlur(ly.astype(np.float32),(5,5),0.9)
            (dx,dy),strength=cv.phaseCorrelate(c1,c2,cv.createHanningWindow((960,540),cv.CV_32F))
            row=[part,j,i,float(d.mean()),int(d.max()),float(cv.absdiff(basey,ly).mean()),
                 dx,dy,strength]
            step=[None]*9
            if old_low is not None:
                old_y=window[-1][0]
                hdiff=cv.absdiff(y,old_y)
                ldiff=cv.absdiff(ly,old_low)
                rdiff=cv.absdiff(basey,old_ref)
                bottom=np.s_[380:540,220:500]
                center=np.s_[390:540,350:660]
                step=[float(hdiff.mean()),float(hdiff[760:,440:1000].mean()),
                      float(ldiff.mean()),float(ldiff[bottom].mean()),
                      float(rdiff.mean()),float(rdiff[bottom].mean()),
                      float(hdiff[780:,700:1320].mean()),float(ldiff[center].mean()),
                      float(rdiff[center].mean())]
                if 78<=i<=94 or 183<=i<=204 or i in [27,28]:
                    events[i]=step
            frames.append(row+step)
            samples.append(row[3:])
            old_low,old_ref=ly,basey
            window.append((y,im))
            if len(window)==3:
                surface_samples(window,i-1,surfaces)
            if i in CROPS:
                tile(chart,part,i,base,im)
        assert j+1==stop-start
    values=np.array(samples)
    errors=values[:,0]
    lags=np.array(scores).mean(0)
    report.update(first_film=start,last_film=stop-1,mean_mae=float(errors.mean()),
        max_mae=float(errors.max()),max_mae_at=start+int(errors.argmax()),
        max_channel_film=peak[1],max_channel_xy=peak[2],max_channel_color=peak[3],
        max_channel=int(values[:,1].max()),mean_gray_mae=float(values[:,2].mean()),
        shift_median_xy=np.median(values[:,3:5],axis=0).tolist(),
        shift_max_distance=float(np.linalg.norm(values[:,3:5],axis=1).max()),
        lags_mae=lags.tolist(),best_lag=int(lags.argmin())-2,steps=events)
    return report


def write_csv(path,columns,rows):
    with (OUT/path).open('w',newline='') as fp:
        writer=csv.writer(fp)
        writer.writerow(columns.split())
        writer.writerows(rows)


def main():
    chart=layout()
    out={}
    surfaces=[]
    frames=[]
    stop=max(b for a,b in EDITS.values())
    with stream(REF,960,540,stop) as ref:
        cursor=0
        for k,(first,b) in EDITS.items():
            for _ in range(cursor,first):
                next(ref)
            out[k]=compare(k,ref,first,b,chart,frames,surfaces)
            cursor=b
        assert next(ref,None) is None
    write_csv('r7_1080_frames.csv',
              'clip local film RGB_MAE max_channel gray_MAE phase_dx phase_dy phase_response '
              'delta_HD lower_HD delta_down lower_down delta_ref lower_ref '
              'lower_center_HD lower_center_down lower_center_ref',frames)
    write_csv('r7_1080_flicker.csv',
              'film phase material x y w h n residual_MAE unregistered_MAE residual_pixel_P95',surfaces)
    out['temporal']=aggregate(surfaces)
    (OUT/'r7_1080_qc.json').write_text(json.dumps(out,indent=2))
    assert cv.imwrite(str(OUT/'r7_1080_compare.jpg'),chart,[cv.IMWRITE_JPEG_QUALITY,97])
    for k in EDITS:
        print(k, out[k]['mean_mae'],out[k]['max_mae'],out[k]['best_lag'])
        assert out[k]['best_lag']==0


if __name__=='__main__':
    main()
