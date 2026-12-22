"""Check encoded duration, full decodes, contact and editorial continuity."""
from movie import *
from notice import notice,box
from PIL import Image,ImageDraw,ImageFont
def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def decode(path):
    cmd=[FF,'-v','error','-threads','1','-i',str(path),'-pix_fmt','bgr24','-f','rawvideo','pipe:1']
    p=subprocess.Popen(cmd,stdout=subprocess.PIPE)
    for i in range(N):
        raw=p.stdout.read(960*540*3)
        assert len(raw)==960*540*3
        yield np.frombuffer(raw,'uint8').reshape(540,960,3)
    assert not p.stdout.read(1) and p.wait()==0

def probe(p):
    s=subprocess.run([FF,'-hide_banner','-threads','1','-i',str(p),'-f','null','-'],stderr=subprocess.PIPE,check=True).stderr.decode()
    assert all(t in s for t in ['960x540','30 fps','00:00:12.00','Video: h264','yuv420p']) and 'Audio:' not in s
    return [l.strip() for l in s.splitlines() if 'Duration:' in l or 'Video: h264' in l]
def text(draw,x,y,s,size=21,fill='#e1edff',bold=False,right=False):
    font=ImageFont.truetype('/System/Library/Fonts/AppleSDGothicNeo.ttc',size,index=6 if bold else 3)
    draw.text((x,y),s,font=font,fill=fill,anchor='rm' if right else 'lm')

ids=[[0,55,85],[98,152,189],[220,244,280],[303,326,359]]
cuts=[[j+k for k in (-5,-2,0,2,5)] for j in (90,210,300)]
def sheet(bank):
    w,h,g=544,306,16
    W=3*w+2*g+80
    H=4*(h+88)+132
    board=Image.new('RGB',(W,H),'#060d18')
    d=ImageDraw.Draw(board)
    text(d,40,56,'롤러를 따라 움직이는 등 근육',39,bold=True)
    text(d,W-40,58,'인체 인서트 3차     /     12초     ·     30 fps     ·     960 × 540',24,'#96abc5',right=True)
    d.line((40,103,W-40,103),fill='#283d54',width=2)
    headings=['어깨에서 등 위쪽으로 다가가기','두 롤러가 모이며 근육을 누르는 순간','진동에 반응하는 피부와 어깨선','어깨가 내려오며 퍼지는 청백색 빛결']
    times=['0–3초','3–7초','7–10초','10–12초']
    labels=[['시작','접촉','어깨 클로즈업'],['접근','압박','탄성 복원'],['두드림 시작','물결 확산','감쇠 전'],['이완 시작','빛결 확산','끝']]
    for r,group in enumerate(ids):
        y=162+r*(h+88)
        text(d,40,y-29,'0%d'%(1+r),23,'#a8dfff',True)
        text(d,90,y-29,headings[r],27,bold=True)
        text(d,W-40,y-29,times[r],23,'#b2b4ee',right=True)
        for c,i in enumerate(group):
            x=40+(w+g)*c
            board.paste(bank[i].resize((w,h),Image.Resampling.LANCZOS),(x,y))
            text(d,x,y+h+20,f'{i/30:.2f}초   ·   f{i:03}',19,'#8ca2be')
            text(d,x+w-1,y+h+20,labels[r][c],20,'#a3d7ea',right=True)
    board.save(OUT/'relax_v3_contact.jpg',quality=96,subsampling=0)
    w,h=352,198
    board=Image.new('RGB',(1888,953),'#060d18')
    d=ImageDraw.Draw(board)
    text(d,40,53,'카메라 전환과 접촉의 연속성',35,bold=True)
    text(d,1848,55,'클린본     /     컷 전후 5프레임',23,'#96abc5',right=True)
    d.line((40,98,1848,98),fill='#283d54',width=2)
    for r,group in enumerate(cuts):
        y=150+r*268
        text(d,40,y-24,['3초    ·    근육 매크로로 디졸브','7초    ·    반대편으로 디졸브','10초    ·    같은 카메라 위치에서 풀백 시작'][r],23,'#b8cbec',True)
        for c,i in enumerate(group):
            x=40+c*364
            board.paste(bank[i].resize((w,h),Image.Resampling.LANCZOS),(x,y))
            text(d,x,y+h+16,f'f{i:03}    /    {i/30:.2f}초',18,'#8ca2be')
    board.save(OUT/'relax_v3_transitions.jpg',quality=95,subsampling=0)

def verify():
    q=read('checks')
    summary={}
    assert len(q)==N and all(not r['intersections'] for r in q)
    assert len({r['bone_sha256'] for r in q})==1 and q[0]['bone_sha256']==json.loads((OUT/'relax_v2_checks.json').read_text())[0]['bone_sha256']
    gaps=np.array([v['gap'] for v in q])
    assert gaps.min()>0 and gaps.max()<1.
    travel=np.ptp([r['z'] for r in q])
    assert all(np.diff([r['z'] for r in q])<=0) and travel<=41.25
    shots=read('camera')['summary']
    rev=sum(s[k]['reversals'] for s in shots for k in s)
    assert rev==0
    composite=read('composite')
    passes=composite['rows']
    # The first compositor run also measured an unused right-hand placement.
    right_trial=[r.pop('caption_over_tread_px') for r in passes if 'caption_over_tread_px' in r]
    if right_trial:
        composite['rejected_right_notice_max_tread_px']=max(right_trial)
        save('composite',composite)
    assert len(passes)==378 and len({r['plate'] for r in passes})==378
    assert all(abs(sum(r['weight'] for r in passes if r['frame']==i)-1)<1e-8 for i in range(N))
    assert len([r for r in passes if 'qc_mae' in r])==len(lens.SAMPLES)
    max_overlap=notice(WORK/NAMES[0],WORK/NAMES[1])
    videos={}
    for name in NAMES:
        p=WORK/name
        videos[name]=dict(spec=probe(p),sha256=sha(p),bytes=p.stat().st_size,frames=N)
    bank={}
    want={i for group in ids+cuts for i in group}
    caption=np.pad(label()[0][:,:,0]>.85,((0,0),(0,1)))
    x,y,u,v=box
    stats=[]
    seq=list(map(lambda k:decode(WORK/k),NAMES))
    prev=None
    for i in range(N):
        fr,cap=[next(p) for p in seq]
        if i in want:bank[i]=Image.fromarray(fr[:,:,::-1])
        if i==152:cv2.imwrite(str(OUT/'relax_v3_notice.jpg'),cap,[cv2.IMWRITE_JPEG_QUALITY,96])
        diff=cv2.absdiff(fr,cap)
        contrast=diff[y:v,x:u][caption].mean()
        diff[y-16:v+16,x-16:u+16]=0
        h,s,val=cv2.split(cv2.cvtColor(fr,cv2.COLOR_BGR2HSV))
        tread=(h>=122)&(h<=156)&(s>62)&(val>95)
        assert tread.sum()>500
        red=((h<=27)|(h>170))&(s>120)&(val>158)
        light=(h>=85)&(h<=112)&(val>207)&(s>=38)
        stats.append(dict(frame=i,mae=0 if i==0 else float(cv2.absdiff(fr,prev).mean()),
                          purple_rgb=fr[tread].mean(0)[::-1].tolist(),sat=float(s[tread].mean()),
                          warm=int(red.sum()),cool=int(light.sum()),contrast=float(contrast),
                          off_label_mae=float(diff.mean()),luma=float(cv2.cvtColor(fr,cv2.COLOR_BGR2GRAY).mean())))
        prev=fr
    for proc in seq:assert next(proc,None) is None
    assert min(d['contrast'] for d in stats)>72
    assert max(d['off_label_mae'] for d in stats)<1.1
    for v0 in ['preview_v4','relax_v1','relax_v2']:
        older=json.loads((OUT/(v0+'_validation.json')).read_text())['summary']['videos']
        for name,rec in older.items():assert sha(OUT/name)==rec['sha256']
    summary.update(videos=videos,travel=travel,reversals=rev,intersections=0,sha_bones=q[0]['bone_sha256'],
                   depth_samples=sum(r['sampled'] for r in passes),min_gap=gaps.min(),max_gap=gaps.max(),
                   max_qc_mae=max(r.get('qc_mae',0) for r in passes),max_label_overlap=max_overlap,
                   min_contrast=min(d['contrast'] for d in stats),max_outside=max(d['off_label_mae'] for d in stats),
                   max_warm=max(d['warm'] for d in stats),match_mae=stats[300]['mae'],max_light=max(stats[300:],key=lambda v:v['cool'])['frame'],
                   max_tap_luma_change=float(np.max(np.abs(np.diff([v['luma'] for v in stats[216:296]])))))
    for k,(a,b) in enumerate([(0,86),(95,206),(215,300),(300,N)]):
        s=stats[a:b]
        summary['ABCD'[k]]=dict(rgb=np.mean([v['purple_rgb'] for v in s],axis=0).tolist(),
                                  sat=float(np.mean([r['sat'] for r in s])),
                                  max_mae=max(v['mae'] for v in s),avg_mae=float(np.mean([v['mae'] for v in s])))
    print(json.dumps(summary,indent=2))
    sheet(bank)
    save('validation',dict(summary=summary,rows=stats))
    for name in NAMES:(WORK/name).replace(OUT/name)
    print('VERIFIED',flush=True)
if __name__=='__main__':verify()
