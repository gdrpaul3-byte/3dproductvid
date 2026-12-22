"""World-space QC. No frame-space tracking or camera motion enters these plots."""
from base import *
import numpy as np
from PIL import Image,ImageDraw,ImageFont
q=read('checks')
co=read('composite')['rows']
probe=[p for p in co if 'skin_profiles' in p]
assert [p['frame'] for p in probe]==list(range(N))
profile=np.array([p['skin_profiles'] for p in probe])
shoulder=np.array([p['shoulders_mm'] for p in probe])[:,:,2]
pressure=np.array([p['skin'] for p in q])
fold=np.array([p['fold'] for p in q])
movement=np.array([p['muscle'] for p in q])
width=np.array([p['centres'][2][0]-p['centres'][0][0] for p in q])
t=np.arange(226,279)
signal=shoulder[t,0]
amp=np.ptp(signal)*.5
def spectrum(v):
    bins=np.linspace(3.,8.,1501)
    dev=v-np.mean(v)
    phasor=np.exp(-2j*np.pi*t[:,None]*bins/30.)
    power=np.abs(np.sum(phasor*(dev*np.hanning(len(dev)))[:,None],axis=0))
    assert np.isfinite(power).all()
    return float(bins[power.argmax()])
hz=spectrum(signal)
# Track micro-oscillation at the inner left flank, independent of the shoulder vertex.
local=profile[t,1,108-18]
check=spectrum(local-np.polyval(np.polyfit(t,local,2),t))
summary=dict(shoulders_end=shoulder[-1].tolist(),amplitude=amp,hz=hz,flank_hz=check,
             peak_folding=float(fold.max()),peak_skin=float(pressure.max()),peak_muscle=float(movement.max()),
             opening=width.max(),closest=width.min(),peak_pose=int(pressure.argmax()),
             profile_min=profile[150,0].min(),profile_max=profile[150,0].max())
print(summary,flush=True)
save('reaction',summary)

W,H=1600,1130
S=2
im=Image.new('RGB',(S*W,S*H),'#060e1b')
d=ImageDraw.Draw(im)
pale='#e3effe'; dim='#93a9c1'; line='#26394c'
blue='#83daff'; lilac='#c5adff'; mint='#6ce1d6'
def text(x,y,s,size=22,c=pale,bold=False,right=False):
    font=ImageFont.truetype('/System/Library/Fonts/AppleSDGothicNeo.ttc',size*S,index=6 if bold else 3)
    d.text((x*S,y*S),s,font=font,fill=c,anchor='rm' if right else 'lm')
def trace(points,c,width=1):
    d.line([(float(x*S),float(y*S)) for x,y in points],fill=c,width=S*width,joint='curve')
def axes(x,y,w,h,bottom,top,marks):
    def yy(k):return y+h*(top-k)/(top-bottom)
    for val in marks:
        trace([(x,yy(val)),(x+w,yy(val))],line if val!=0 else '#4a6380',1)
        text(x-16,yy(val),str(val),18,dim,right=True)
    def graph(a,c,thick=3):
        trace(zip(np.linspace(x,x+w,len(a)),yy(np.asarray(a))),c,thick)
    return graph
text(54,56,'압박에서 이완까지',39,pale,True)
text(1546,58,'인체 인서트 3차    /    3D 메시 변위    ·    단위 mm',24,dim,right=True)
trace([(54,106),(1546,106)],line)
text(54,154,'01    두 롤러가 모이고 풀릴 때',26,pale,True)
text(1546,154,'상단 중심 간격     %.0f → %.0f → %.0f mm'%(width.max(),width.min(),width.max()),22,lilac,True,True)
text(94,211,'피부 눌림',21,blue,True)
text(248,211,'근육 눌림',21,lilac,True)
text(404,211,'근육 안쪽 이동',21,mint,True)
graph=axes(94,250,1428,170,0,8.5,[0,2,4,6,8])
for k in (3,7,10):
    x=94+1428*k*30/359
    trace([(x,250),(x,420)],line)
for val,col in ((pressure,blue),(movement,lilac),(fold,mint)):graph(val,col,4)
for x,s in [(94,'0초'),(452,'3초'),(925,'7초'),(1286,'10초'),(1486,'12초')]:text(x,451,s,19,dim)
text(54,516,'02    피부의 가로 단면 변화',25,pale,True)
text(804,516,'03    진동에 반응한 어깨선',25,pale,True)
text(96,569,'3.27초',20,dim,True)
text(205,569,'5.00초',20,blue,True)
text(316,569,'6.17초',20,lilac,True)
text(856,569,'모형의 진동 주파수   %.1f Hz'%hz,20,mint,True)
text(1520,569,'진폭   %.2f mm'%amp,20,mint,True,True)
graph=axes(94,612,646,161,-9,5,[-8,-4,0,4])
for i,col in [(98,dim),(150,blue),(185,lilac)]:graph(profile[i,0],col)
text(94,802,'왼쪽',18,dim)
text(384,802,'등 중심',18,dim)
text(740,802,'오른쪽',18,dim,right=True)
graph=axes(858,612,664,161,-.65,.65,[-.5,0,.5])
graph(shoulder[210:300,0],mint)
text(858,802,'7초',18,dim)
text(1520,802,'10초',18,dim,right=True)
text(54,875,'04    이완할 때 어깨선의 높이 변화',25,pale,True)
text(1522,875,'왼쪽 %.1f mm    /    오른쪽 %.1f mm'%tuple(shoulder[-1]),22,lilac,True,True)
graph=axes(94,923,1428,106,-15,1,[-14,-7,0])
graph(shoulder[300:,0],lilac,4)
text(94,1056,'10초',18,dim)
text(1522,1056,'12초',18,dim,right=True)
text(54,1101,'카메라 움직임을 제외한 모형의 변위다. 단면의 양수는 솟아오른 양, 음수는 눌린 양을 뜻한다.',20,dim)
im.resize((W,H),Image.Resampling.LANCZOS).save(OUT/'relax_v3_reaction.jpg',quality=96,subsampling=0)
