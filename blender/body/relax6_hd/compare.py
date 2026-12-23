"""Native-size comparative inspection. Never supplies a pixel to the movie."""
from base import *
import lens
import subprocess,numpy as np,cv2
from PIL import Image,ImageFont,ImageDraw
cv2.setNumThreads(2)
# Frame centres in original raster pixels. Exact same crop on both sides.
centres=[(484,201),(531,247),(496,126),(510,292),(526,210),
         (334,264),(625,232),(442,325),(341,271)]
subjects=['어깨와 상단 롤러','검정 암과 관절','측면 피부선','실리콘 하이라이트와 허브',
          '추체 사이와 도트','분할 화면의 밀착부','근육 끝과 실리콘','하단 롤러와 부풀음','은백색 근육결']
def stream(path,w,h):
    p=subprocess.Popen([FF,'-v','error','-threads','1','-filter_threads','1','-i',str(path),
        '-pix_fmt','bgr24','-threads','1','-f','rawvideo','pipe:1'],stdout=subprocess.PIPE)
    try:
        for i in range(N):
            buf=p.stdout.read(w*h*3)
            assert len(buf)==w*h*3,i
            yield np.frombuffer(buf,np.uint8).reshape(h,w,3)
        assert p.stdout.read(1)==b''
    finally:
        p.stdout.close()
        assert p.wait()==0
def meanerr(a,b):return float(np.mean(cv2.absdiff(a,b)))
def down(hd):return cv2.resize(hd,(W//S,H//S),interpolation=cv2.INTER_AREA)
def crops(i,small,large):
    assert large.shape==(H,W,3)
    x,y=centres[lens.STILLS.index(i)]
    x,y=2*x-368,2*y-166
    up=cv2.resize(small,(W,H),interpolation=cv2.INTER_LANCZOS4)
    return [Image.fromarray(p[y:y+332,x:x+736,::-1].copy()) for p in (up,large)]
def label(d,pos,msg,size,color='#ecf0ff',bold=False,right=False):
    font=ImageFont.truetype('/System/Library/Fonts/AppleSDGothicNeo.ttc',size,index=6 if bold else 3)
    d.text(pos,msg,fill=color,font=font,anchor='rm' if right else 'lm')
def sheet(pairs,path):
    bg='#080c18'
    muted='#a9b6cf'
    lilac='#c3acff'
    img=Image.new('RGB',(1584,130+404*9+40),bg)
    d=ImageDraw.Draw(img)
    label(d,(42,52),'인체 인서트   /   6차 해상도 비교',39,bold=True)
    label(d,(1542,55),'9개 샷    ·    30 fps    ·    동일 프레임    ·    736 × 332 px 크롭',22,muted,right=True)
    for x,txt in [(42,'960 × 540   /   Lanczos 2배 확대'),(806,'1920 × 1080   /   원본 픽셀 1:1')]:
        label(d,(x,111),txt,24,lilac,True)
        d.line((x,139,x+735,139),fill='#394561',width=2)
    for j,i in enumerate(lens.STILLS):
        y=144+404*j
        label(d,(42,y+33),f'{j+1:02d}',24,lilac,True)
        label(d,(97,y+33),subjects[j],25,bold=True)
        label(d,(1542,y+33),f'F{i:03d}      {lens.timecode(i)}',21,muted,right=True)
        for x,tile in zip((42,806),pairs[i]):
            assert tile.size==(736,332)
            img.paste(tile,(x,y+62))
    img.save(path,quality=98,subsampling=0)
def proof():
    pairs={}
    for i,refpic in enumerate(stream(REF,W//S,H//S)):
        if i in lens.STILLS:
            frame=cv2.imread(str(WORK/f'qc{i:03d}.png'))
            pairs[i]=crops(i,refpic,frame)
            print(i,round(meanerr(down(frame),refpic),3))
    sheet(pairs,WORK/'proof.jpg')
    for i,pair in pairs.items():
        strip=Image.new('RGB',(1472,332))
        for j,tile in enumerate(pair):strip.paste(tile,(j*736,0))
        strip.save(WORK/f'proof{i:03d}.png')
if __name__=='__main__':proof()
