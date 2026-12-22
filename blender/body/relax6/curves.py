"""Plot the per-frame measurements for the sound editor. Never used in the video."""
from base import *
from score import cuts
from PIL import Image,ImageFont,ImageDraw
S=2
def font(size,b):return ImageFont.truetype('/System/Library/Fonts/AppleSDGothicNeo.ttc',size*S,index=6 if b else 3)
def point(x,y):return round(S*x),round(S*y)
bg='#080d1c'
white,grey,cyan,purple,grid='#e5ecff','#99afce','#62daf3','#c3a2ff','#23334c'
def chart():
    rows=read('checks')
    peaks=read('pressure')['peaks']
    im=Image.new('RGB',point(1460,1380),bg)
    d=ImageDraw.Draw(im)
    def txt(x,y,string,size=22,c=white,b=False,align='l'):
        d.text(point(x,y),string,fill=c,font=font(size,b),anchor=align+'m')
    def line(points,c=grid,w=1):
        d.line([point(x,y) for x,y in points],fill=c,width=round(w*S),joint='curve')
    txt(46,51,'롤러별 함몰 깊이와 효과음 타이밍',38,b=True)
    txt(1408,55,'인서트 기준 초    /    피부 변위 mm    /    30 fps',23,grey,align='r')
    line([(47,99),(1408,99)],w=2)
    items=[(5,'좌우 교대 주무름','왼쪽 상단','오른쪽 상단',2,0),
           (6,'누른 채 하강','상단 함몰','캐리지 하강량  (오른쪽 축)',2,None),
           (8,'상하 순차 압박','상단 한 쌍','하단 한 쌍',(0,2),(1,3))]
    for j,(shot,title,l,r,left,right) in enumerate(items):
        start,stop=cuts[shot-1:shot+1]
        Y=144+398*j
        X0,X1=104,1352
        txt(46,Y,f'{shot:02d}',27,purple,True)
        txt(106,Y,title,27,white,True)
        for x,name,c in [(800,l,cyan),(1040,r,purple)]:
            line([(x,Y),(x+34,Y)],c,4)
            txt(x+48,Y,name,21,c)
        def xp(i):return X0+(X1-X0)*(i-start)/(stop-start)
        def yp(value,ax=25. if shot==8 else 15.):return Y+321-245*value/ax
        for v in range(0,26 if shot==8 else 16,5):
            y=yp(v)
            line([(X0,y),(X1,y)])
            txt(X0-15,y,str(v),18,grey,align='r')
            if right is None:txt(X1+15,y,str(v*3),18,purple)
        for i in range(start,stop+1,12):
            if 0<stop-i<9:continue
            x=xp(i)
            line([(x,Y+76),(x,Y+321)])
            txt(x,Y+348,f'{i/30:.1f}',18,grey,align='m')
        if (stop-start)%12:txt(X1,Y+348,f'{stop/30:.1f}',18,grey,align='m')
        def yv(i,k):
            if k is None:return yp(rows[start]['z']-rows[i]['z'],45.)
            if type(k) is int:k=[k]
            return yp(max(rows[i]['crowns'][n]['dent_mm'] for n in k))
        for idx,c in [(right,purple),(left,cyan)]:
            line([(xp(i),yv(i,idx)) for i in range(start,stop)],c,3.1)
        for e in peaks:
            if e['shot']!=shot:continue
            x=xp(e['frame'])
            y=yv(e['frame'],right if e['description'] in ('right','lower') else left)
            line([(x,Y+68),(x,y-9)],grey)
            d.ellipse([point(x-6,y-6),point(x+6,y+6)],fill=white)
            txt(x,Y+53,f"{e['time_s']:.2f}초",21,white,True,'m')
    txt(47,1342,'흰 점은 각 압박의 최대 함몰 시각입니다. 피부 함몰은 몸통의 공통 이동을 제외했으며, 06의 보라색 선은 캐리지 하강량입니다.',20,grey)
    im.resize((1460,1380),Image.Resampling.LANCZOS).save(OUT/'relax_v6_curves.jpg',quality=96,subsampling=0)
if __name__=='__main__':chart()
