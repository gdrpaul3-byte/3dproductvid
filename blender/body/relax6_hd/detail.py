"""Five consecutive native crops of each surface, taken from the decoded HD master."""
from compare import *
def details():
    report=read('validation')
    assert report['video']['sha256']==filehash(OUT/NAME)
    board=Image.new('RGB',(1792,3090),'#080c18')
    d=ImageDraw.Draw(board)
    label(d,(40,51),'미세 윤곽과 연속 프레임',37,bold=True)
    label(d,(1750,52),'1920 × 1080   /   1:1 크롭    ·    각 열 간격 1프레임',24,'#b2bddc',right=True)
    frames=[126,325,263,551,185]
    names=['03     측면 피부선','06     분할 화면의 접점','05     척추의 가장자리','09     근육 섬유와 피부 도트','04     허브와 실리콘 광택']
    for j,a in enumerate(frames):
        strip=Image.open(WORK/f'strip{j}.png').convert('RGB')
        y=104+j*592
        d.line((42,y,1750,y),fill='#354265',width=2)
        label(d,(42,y+33),names[j],24,'#c9b8ff',True)
        w=strip.width//5
        for c in range(5):
            x=42+c*345
            label(d,(x+324,y+33),f'F{a+c:03d}',20,'#a8b7d2',right=True)
            tile=strip.crop((c*w,0,c*w+w,strip.height))
            board.paste(tile,(x+(324-w)//2,y+60))
    board.save(OUT/(PREFIX+'detail.jpg'),quality=98,subsampling=0)
if __name__=='__main__':details()
