"""Decode every delivered frame. Check both edit handles and the two pressure releases."""
from movie import *
from PIL import Image,ImageDraw,ImageFont
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def sheet(frames,caption,checks):
    # Keep editorial timecodes outside the clean picture.
    ids=[0,53,76,103,142,164,184,209]
    w,h=624,351
    board=Image.new('RGB',(1344,1782),'#050c17')
    d=ImageDraw.Draw(board)
    def text(x,y,t,size,color='#dce8fa',bold=False,right=False):
        face=ImageFont.truetype('/System/Library/Fonts/AppleSDGothicNeo.ttc',size,index=6 if bold else 3)
        d.text((x,y),t,fill=color,font=face,anchor='rm' if right else 'lm')
    text(38,53,'목에서 어깨로 이어지는 등 윤곽',35,bold=True)
    text(1306,55,'인체 인서트 2차    /    7초     ·     30 fps     ·     960 × 540',21,'#95abca',right=True)
    d.line((38,94,1306,94),fill='#294057',width=2)
    tags=['시작','첫 눌림','이완','두 동작 사이','두 번째 눌림','이완','잔광','끝']
    for j,i in enumerate(ids):
        x=38+(j%2)*(w+20)
        y=117+(j//2)*411
        im=Image.fromarray(frames[i][:,:,::-1]).resize((w,h),Image.Resampling.LANCZOS)
        board.paste(im,(x,y))
        text(x+1,y+h+24,'%02d초 %02d프레임'%(i//30,i%30),19,'#93adc8')
        text(x+w-3,y+h+24,tags[j],22,'#92e4ff' if j in (2,5) else '#dfdcff',True,True)
    board.save(OUT/'relax_v2_contact.jpg',quality=95,subsampling=0)
    cv2.imwrite(str(OUT/'relax_v2_still.png'),frames[164])
    cv2.imwrite(str(OUT/'relax_v2_notice.jpg'),caption,[cv2.IMWRITE_JPEG_QUALITY,97])
def decode(path):
    info=subprocess.run([FF,'-hide_banner','-threads','1','-i',str(path),'-f','null','-'],stderr=subprocess.PIPE,check=True).stderr.decode()
    assert all(t in info for t in ('960x540','30 fps','00:00:07.00','Video: h264')) and 'Audio:' not in info
    specs=[x.strip() for x in info.splitlines() if 'Video: h264' in x or 'Duration:' in x]
    proc=subprocess.Popen([FF,'-v','error','-threads','1','-i',str(path),'-pix_fmt','bgr24','-f','rawvideo','pipe:1'],stdout=subprocess.PIPE)
    for i in range(N):
        raw=proc.stdout.read(960*540*3)
        yield np.frombuffer(raw,'uint8').reshape(540,960,3),specs
    assert not proc.stdout.read(1) and proc.wait()==0

def verify():
    checks=read('checks')
    data=read('composite')['rows']
    assert len(data)==len(checks)==N and all(not q['intersections'] for q in checks)
    assert len({v['bone_sha256'] for v in checks})==1
    assert checks[0]['bone_sha256']==json.loads((OUT/'preview_v4_checks.json').read_text())[0]['bone_sha256']
    assert max(q['far_movement_px'] for q in data)==0
    cams=lens.camera(0)
    report={'videos':{},'angles':cams[-1],'fov':float(np.rad2deg(2*np.arctan(cams[2]/(2*cams[3]))))}
    stats=[]
    samples={}
    caption=None
    x,y,x1,y1=box
    logo=label()[0][:,:,0]>.86
    text_contrast=[]
    targets=[0,14,15,29,30,53,63,76,90,103,120,142,155,164,174,184,195,209]
    for ix,name in enumerate(NAMES):
        path=WORK/name
        prev=None
        for i,(frame,specs) in enumerate(decode(path)):
            if ix==0:
                if i in targets:samples[i]=frame.copy()
                hsv=cv2.cvtColor(frame,cv2.COLOR_BGR2HSV)
                h,s,v=cv2.split(hsv)
                purple=(h>=122)&(h<=156)&(s>62)&(v>95)
                ice=(h>=85)&(h<=112)&(v>207)&(s>=38)
                warm=((h<=27)|(h>170))&(s>55)&(v>145)
                orange=((h<=27)|(h>170))&(s>120)&(v>158)
                delta=float(cv2.absdiff(frame,prev).mean()) if i else 0.
                stats.append(dict(i=i,rgb=frame[purple].mean(0)[::-1].tolist(),s=float(s[purple].mean()),
                                  cool=int(ice.sum()),warm=int(warm.sum()),hot=int(orange.sum()),mae=delta))
                prev=frame
            else:
                if i==164:caption=frame.copy()
                if i in targets:
                    diff=cv2.absdiff(frame,samples[i])
                    text_contrast.append(float(diff[y:y1,x:x1][logo].mean()))
                    diff[y-12:y1+12,x-12:x1+12]=0
                    assert diff.mean()<.85
        report['videos'][name]=dict(sha256=sha(path),bytes=path.stat().st_size,frames=i+1,spec=specs)
    assert min(text_contrast)>80
    report.update(contrast_min=min(text_contrast),rgb=np.mean([q['rgb'] for q in stats],axis=0).tolist(),
        mean_s=float(np.mean([q['s'] for q in stats])),warm_max=max(q['warm'] for q in stats),
        saturated_warm_max=max(q['hot'] for q in stats),
        cool_peaks=[max(stats[a:b],key=lambda q:q['cool'])['i'] for a,b in [(0,103),(103,N)]],
        travel=float(np.ptp([q['z'] for q in checks])),depth_samples=sum(r['sampled'] for r in data),
        bone_hash=checks[0]['bone_sha256'],max_delta_mm=max(q['step'] for q in checks),
        min_clearance_px=float(np.min([q['margins'] for q in data])),
        fixed_points=data[0]['far_sample_count'],max_displacement_px=max(q['far_movement_px'] for q in data))
    for key,a,b in [('opening',0,15),('middle',15,195),('closing',195,N)]:
        mae=[q['mae'] for q in stats[a+1:b]]
        report[key]=dict(mean_mae=float(np.mean(mae)),peak_mae=max(mae),motion_mm=float(np.ptp([q['z'] for q in checks[a:b]])))
    assert report['opening']['mean_mae']<.25 and report['closing']['mean_mae']<.25
    assert all(q['wake']==0 for q in data[:15]+data[-15:])
    assert all(np.diff([q['z'] for q in checks])<=0) and report['travel']<=41.25
    assert (np.diff([q['spin'] for q in checks],axis=0).sum(axis=0)<0).all()
    assert all(not q['intersections'] for q in checks)
    v4=json.loads((OUT/'preview_v4_validation.json').read_text())['summary']['videos']
    assert all(sha(OUT/k)==v['sha256'] for k,v in v4.items())
    v1=json.loads((OUT/'relax_v1_validation.json').read_text())['summary']['videos']
    assert all(sha(OUT/k)==v['sha256'] for k,v in v1.items())
    assert (OUT/'relax_v1_checks.json').read_bytes()==(OUT/'relax_v2_checks.json').read_bytes()
    assert (OUT/'relax_v1_clearance.json').read_bytes()==(OUT/'relax_v2_clearance.json').read_bytes()
    assert (OUT/'relax_v1_source.json').read_bytes()==(OUT/'relax_v2_source.json').read_bytes()
    q=np.array([v['portrait'] for v in data])
    assert q[:,:,:2].min()>0 and q[:,:,2].max()<959 and q[:,:,3].max()<539
    report['landmarks_xyxy_count']=q[0].tolist()
    report['min_portrait_areas']=q[:,:,4].min(0).tolist()
    report['headroom_px']=int(q[:,0,1].min())
    report['first_second_visible']=np.min([v['visible'] for v in data[:30]],axis=0).tolist()
    report['first_second_overlap']=np.min([v['over_back'] for v in data[:30]],axis=0).tolist()
    report['all_frames_overlap']=np.min([v['over_back'] for v in data],axis=0).tolist()
    report['v1_preserved']=True
    sheet(samples,caption,checks)
    comparison(samples)
    print(json.dumps(report,indent=1))
    save('validation',dict(summary=report,frames=stats))
    for name in NAMES:(WORK/name).replace(OUT/name)

def comparison(samples):
    # Rendered footage only, with all captions in the margins of the sheet.
    ids=[0,15,29]
    prev={}
    for i,(fr,_) in enumerate(decode(OUT/'relax_insert_v1_clean.mp4')):
        if i in ids:prev[i]=fr.copy()
    board=Image.new('RGB',(1432,1480),'#060c15')
    d=ImageDraw.Draw(board)
    def put(x,y,t,sz,c='#e1edff',strong=False,right=False):
        font=ImageFont.truetype('/System/Library/Fonts/AppleSDGothicNeo.ttc',sz,index=6 if strong else 3)
        d.text((x,y),t,font=font,fill=c,anchor='rm' if right else 'lm')
    put(38,54,'첫 1초의 구도 비교',38,strong=True)
    put(1394,55,'동일한 동작    ·    30 fps',22,'#91a8be',right=True)
    d.line((38,99,1394,99),fill='#274260',width=2)
    put(38,140,'1차    /    접촉부 중심',25,'#b2bfd5')
    put(730,140,'2차    /    뒤통수와 양 어깨까지',25,'#96deff',True)
    for n,i in enumerate(ids):
        yy=174+431*n
        for x,bank in [(38,prev),(730,samples)]:
            board.paste(Image.fromarray(bank[i][:,:,::-1]).resize((664,374),Image.Resampling.LANCZOS),(x,yy))
            put(x+2,yy+21+374,f'{i/30:.2f}초     ·     f{i:03}',20,'#a4bdd3')
    board.save(OUT/'relax_v2_first_second.jpg',quality=96,subsampling=0)
    choices=[53,63,76,142,155,164]
    tile=[cv2.resize(samples[i],(608,342),interpolation=cv2.INTER_AREA) for i in choices]
    cv2.imwrite(str(WORK/'posters.jpg'),np.vstack([np.hstack(tile[i:i+2]) for i in range(0,len(tile),2)]),[cv2.IMWRITE_JPEG_QUALITY,98])
if __name__=='__main__':verify()
