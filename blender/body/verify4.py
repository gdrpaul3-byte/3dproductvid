"""Delivery QC. Decoded image metrics exclude labels. All coordinates are in 960 by 540."""
from pathlib import Path
import subprocess
import hashlib
import json
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from atlas import OUT,CACHE
from refs4 import FF
from surface import at
from camera4 import shot
import cv2

def get(key):
    return json.loads((OUT/f'preview_v4_{key}.json').read_text())

def decode(v):
    p=subprocess.Popen([FF,'-v','error','-i',str(OUT/f'preview_body_v{v}_clean.mp4'),'-pix_fmt','bgr24','-f','rawvideo','pipe:1'],stdout=subprocess.PIPE)
    for i in range(300):
        yield np.frombuffer(p.stdout.read(540*960*3),'uint8').reshape(540,960,3)
    assert not p.stdout.read(1) and p.wait()==0

def orange(frame):
    h,s,v=cv2.split(cv2.cvtColor(frame[:,378:548],cv2.COLOR_BGR2HSV))
    return int(((h>=5)&(h<=26)&(s>50)&(v>145)).sum())

def tissue_sheet(bank):
    page=Image.new('RGB',(1392,626),'#070f1a')
    d=ImageDraw.Draw(page)
    def add(x,y,s,c='#f1f6ff',size=24):
        f=ImageFont.truetype('/System/Library/Fonts/AppleSDGothicNeo.ttc',size,index=5)
        d.text((x,y),s,font=f,anchor='lt',fill=c)
    add(36,30,'접촉부의 빛과 연조직 단면',size=32)
    add(1127,38,'f158   /   최대 압입',size=22,c='#a7bbd3')
    for k,version in enumerate((3,4)):
        frame=bank[version]
        x=36+k*672
        add(x,98,'인체 '+str(version)+'차','#c7b0ff' if k==0 else '#83dded')
        add(x+300,100,'주황색 범위에 든 픽셀   '+format(orange(frame),',')+'개','#b1c2db',20)
        tile=Image.fromarray(np.ascontiguousarray(frame[55:325,246:696,::-1]))
        page.paste(tile.resize((648,389),Image.Resampling.LANCZOS),(x,141))
    add(36,566,'두 클린본을 같은 좌표와 배율로 확대했습니다. 수치는 원본 크기에서 접촉선 주변 x 378–547을 측정한 결과입니다.','#acbed3',20)
    page.save(OUT/'contact_check_v4.jpg',quality=96,subsampling=0)

def run():
    validation=get('validation')['summary']
    assert validation['frames']==300
    for name,meta in validation['videos'].items():
        assert hashlib.sha256((OUT/name).read_bytes()).hexdigest()==meta['sha256']
    assert all((OUT/name).stat().st_size>5000 for name in ('roller_match_v4.jpg','preview_v4_contact.jpg'))
    for file,sha in get('source').items():
        assert hashlib.sha256((CACHE/'chair_materials_4'/file).read_bytes()).hexdigest()==sha
    q=get('checks')
    assert all(not row['intersections'] for row in q)
    assert q[0]['bone_sha256']==json.loads((OUT/'preview_v3_checks.json').read_text())[0]['bone_sha256']
    cycles=get('cycles')
    assert len(cycles)==301 and {v['name'] for v in cycles}=={'rear'}|{f'f{i:03d}' for i in range(300)}
    assert max(v['centre_error_mm'] for v in cycles)<.002
    terr={}
    for k,data in get('stability')['shots'].items():
        assert max(data['furthest_mm'])<60
        assert all(anc['v4']['max_from_first_px']==0 for anc in data['anchors'].values())
        terr[k]=sum(anc['count'] for anc in data['anchors'].values())
    mp=get('depth')['rows']
    for a,b in [(0,120),(120,195),(195,300)]:
        assert len({r['dot_sha'] for r in mp[a:b]})==1
    macro=mp[120:195]
    # Measure actual BP interval at the sagittal section across the loaded vertical extent.
    z0,z1=[p[2] for p in json.loads((CACHE/'m4_patch.json').read_text())[158]['zones'][2]]
    z=np.arange(z0,z1+.001,.25)
    v=np.column_stack((np.full(len(z),46.5),z*0,z))
    with np.load(CACHE/'depth.npz') as m:
        gap=at(m['skin'],v)-at(m['muscle'],v)
    bank={}
    report=dict(fixed_points=terr,cycles_seconds=sum(x['seconds'] for x in cycles),
                soft_interval_mm=np.quantile(gap,[0,.5,1]).tolist(),
                minimum_p05_soft_tissue=min(x['soft_tissue_min_Yp05'] for x in macro),
                orange={},far_delta={},min_margin={},max_step_in_shot={})
    for version in [3,4]:
        scores=[]
        delta={}
        prev=None
        for i,frame in enumerate(decode(version)):
            if i==158:bank[version]=frame
            if 120<=i<195:scores.append(orange(frame))
            if version==4:
                k=shot(i)
                if i in [0,120,195]:
                    far=np.load(CACHE/f'{k}_v4_far.npy')
                    prev=None
                    delta[k]=[]
                y=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)[far].astype('f')
                if i>25 and prev is not None:delta[k].append(float(np.mean(abs(y-prev))))
                prev=y
        report['orange'][version]=dict(peak_press=scores[38],max=max(scores),total=sum(scores))
        for k,seq in delta.items():report['far_delta'][k]=[float(np.mean(seq)),max(seq)]
    for a,b in [(0,120),(120,195),(195,300)]:
        report['min_margin'][shot(a)]=np.min([row['margin'] for row in mp[a:b]],0).tolist()
        report['max_step_in_shot'][shot(a)]=max(row['step'] for row in q[a+1:b])
    tissue_sheet(bank)
    print(json.dumps(report,indent=1))
    (OUT/'preview_v4_final.json').write_text(json.dumps(report,indent=1))
if __name__=='__main__':run()
