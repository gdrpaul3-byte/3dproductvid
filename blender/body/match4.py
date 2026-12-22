"""Roller comparison from decoded clean H.264 frames. No recolouring of the comparison."""
import json
import subprocess
import sys
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
from atlas import OUT,CACHE
from refs4 import FF, capture
from camera4 import shot, camera
from trajectory4 import c0, rx
from stability4 import project

def colour(im):
    hsv=cv2.cvtColor(im,cv2.COLOR_BGR2HSV)
    sel=(hsv[:,:,0]>=122)&(hsv[:,:,0]<=156)&(hsv[:,:,1]>62)&(hsv[:,:,2]>95)
    assert sel.sum()>4500
    return dict(pixels=int(sel.sum()),RGB=im[sel,::-1].mean(0).tolist(),S=float(hsv[sel,1].mean()),
                upper_right_RGB=im[:40,-40:,::-1].mean((0,1)).tolist())

def hub_probe():
    # Sample the actual off-axis tooling vertices in the original POM insert.
    # Shift the same sample cloud along the ring as a brightness control.
    with np.load(CACHE/'v4_bind_wheel2.npz') as obj:
        v=obj['v'][obj['mat']==list(obj['names']).index('Tool burnish')][::6]
    assert len(v)>10
    return np.stack([(v-c0[2])@rx(angle).T+c0[2] for angle in [0,-30,30]])

def hub_score(v,i,im,mat):
    m=np.asarray(mat['transforms']['wheel2'])
    pts=v.reshape(-1,3)@m[:3,:3].T +m[:3,3]*1000
    xy=project(camera(i),pts).reshape(*v.shape[:2],2).astype('f')
    y=cv2.remap(cv2.cvtColor(im,cv2.COLOR_BGR2GRAY),xy,None,cv2.INTER_LINEAR)
    raw=y.mean(axis=1)
    return float(raw[1:].mean()-raw[0])

def summarise(values):
    return dict(frames=len(values),**{k:np.mean([v[k] for v in values],0).tolist() for k in ['RGB','S','upper_right_RGB']})

def draw_compare(frames,stats,path):
    # Equal displayed diameter for the two macro views. The wider shots retain context.
    page=Image.new('RGB',(1488,1256),'#070f1a')
    d=ImageDraw.Draw(page)
    white='#f0f5ff'
    muted='#b1bfd2'
    lilac='#c1afff'
    cyan='#84def2'
    def text(x,y,msg,size,fill=white,bold=False,anchor='lt'):
        font=ImageFont.truetype('/System/Library/Fonts/AppleSDGothicNeo.ttc',size,index=6 if bold else 4)
        d.text((x,y),msg,fill=fill,font=font,anchor=anchor)
    def image_at(x,y,frame,rect,w,h):
        im=Image.fromarray(np.ascontiguousarray(frames[frame][:,:,::-1])).crop(rect)
        page.paste(im.resize((w,h),Image.Resampling.LANCZOS),(x,y))
    def swatch(x,y,v):
        rgb=tuple(round(a) for a in v['RGB'])
        d.rounded_rectangle([x,y,x+50,y+29],6,fill=rgb)
        text(x+66,y+4,'RGB   '+'   '.join(str(k) for k in rgb),23)
        text(x+343,y+4,'채도   %.1f'%v['S'],23,muted)
    text(44,36,'4구 롤러  /  부품과 색상 비교',39,white,True)
    text(1444,49,'960 × 540   ·   30 fps   ·   원본 영상에서 발췌',21,muted,False,'rt')
    d.line((44,100,1444,100),fill='#2a394e',width=2)
    for x,label,sub,accent in [(44,'기구 영상','합본 1차   ·   f600',lilac),(756,'인체 영상 4차','접촉 확대   ·   f158',cyan)]:
        text(x,128,label,28,accent,True)
        text(x+688,132,sub,21,muted,False,'rt')
    image_at(44,178,600,(262,65,864,485),688,480)
    image_at(756,178,158,(85,29,558,359),688,480)
    for x,k in [(44,600),(756,158)]:swatch(x,678,stats[k])
    for x,title,i,rect in [(44,'기구 다크 컷   ·   f990',990,(60,24,895,469)),(756,'인체 후면   ·   f240',240,(24,21,936,507))]:
        text(x,755,title,22,muted,True)
        image_at(x,797,i,rect,688,366)
    text(44,1199,'보라 외주 전체의 평균값입니다. 같은 색상 범위로 네이비 배경과 금속 허브를 제외했습니다.',21,muted)
    text(1444,1199,'RGB 및 HSV 채도   ·   0–255',21,muted,False,'rt')
    page.save(path,quality=96,subsampling=0)

def run(test=False):
    if not (CACHE/'combo600.png').exists():capture()
    bank={i:cv2.imread(str(CACHE/f'combo{i}.png')) for i in [430,600,990]}
    ref={k:colour(im) for k,im in bank.items()}
    pairs=dict(ref)
    values=[]
    contrast=[]
    rig=json.loads((CACHE/'m4_rig.json').read_text())
    probe=hub_probe()
    if test:
        for i in [158,240]:
            bank[i]=cv2.imread(str(OUT/'preview_v4_stills'/f'f{i:03d}.png'))
            pairs[i]=colour(bank[i])
        print(pairs[158],hub_score(probe,158,bank[158],rig[158]))
        draw_compare(bank,pairs,CACHE/'match_test4.jpg')
        return
    d=subprocess.Popen([FF,'-v','error','-i',str(OUT/'preview_body_v4_clean.mp4'),'-f','rawvideo','-pix_fmt','bgr24','pipe:1'],stdout=subprocess.PIPE)
    for i in range(300):
        im=np.frombuffer(d.stdout.read(960*540*3),'uint8').reshape(540,960,3)
        values.append(colour(im))
        if i in [61,158,240,299]:
            bank[i]=im
            pairs[i]=values[-1]
        if 120<=i<195:
            contrast.append(hub_score(probe,i,im,rig[i]))
    assert not d.stdout.read(1) and d.wait()==0
    summary={'reference':ref,'mech_avg':summarise(list(ref.values())),'v4':summarise(values),
             'frames':{i:pairs[i] for i in (61,158,240,299)},
             'mark_luma_contrast_min_mean_max':list(map(float,[np.min(contrast),np.mean(contrast),np.max(contrast)]))}
    for a,b in [(0,120),(120,195),(195,300)]:summary[shot(a)]=summarise(values[a:b])
    print(json.dumps(summary,indent=1))
    (OUT/'preview_v4_colour.json').write_text(json.dumps(dict(summary=summary,rows=values,mark_contrast=contrast),indent=1))
    draw_compare(bank,pairs,OUT/'roller_match_v4.jpg')
if __name__=='__main__':run('--test' in sys.argv)
