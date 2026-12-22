"""Same-shot inspection crops from the two encoded masters, without overlays."""
from verify import *
def rim_profile(frame,rect):
    """Measure the decoded contour in free space, excluding the crowns and arm."""
    x,y,w,h=rect
    green=np.array(frame)[y:y+h,x:x+w,1].astype(float)
    # Search from the navy side. The white rim is the last crossing of G=152.
    mask=green>=152
    assert mask.any(axis=1).all() and not mask[:,-1].any()
    a=np.arange(h)
    edge=w-1-np.argmax(mask[:,::-1],axis=1)
    value=green[a,edge]
    xx=edge+x+(value-152)/(value-green[a,edge+1])
    # Same subpixel threshold and 2-pixel filter for the two encodes.
    line=cv2.GaussianBlur(xx[:,None],(1,13),0,sigmaY=2.)[:,0]
    d=np.diff(line)
    d=d[abs(d)>.025]
    return dict(xywh=rect,turns=int(np.sum(d[1:]*d[:-1]<0)),
                max_curvature_px=float(np.abs(np.diff(line,2)).max()),
                x_px=line.round(3).tolist())
def main():
    clips=[[128,321,396,187,547],[128,327,394,187,560]]
    # Decode each final 960x540 stream before selecting a crop for the sheet.
    regions=[(220,20,540,500),(0,44,464,406),(0,0,960,540),(210,80,524,433),(30,86,658,449)]
    pairs=[]
    for ver,frames in zip([5,6],clips):
        bank={}
        for i,frame in enumerate(decode(OUT/f'relax_insert_v{ver}_clean.mp4')):
            if i in frames:bank[i]=Image.fromarray(frame[:,:,::-1])
        pairs.append([bank[i] for i in frames])
    data={}
    for shot,roi,index in [(3,(449,168,80,206),0),(6,(193,325,141,198),1)]:
        for version in range(2):
            key=f'v{version+5}_shot{shot:02d}'
            data[key]=rim_profile(pairs[version][index],roi)
            data[key]['frame']=clips[version][index]
            print(key,'turns',data[key]['turns'],'max abs second diff',round(data[key]['max_curvature_px'],4))
    save('profiles',data)
    w=1420
    board=Image.new('RGB',(w,2320),'#080d1c')
    d=ImageDraw.Draw(board)
    label(d,36,49,'압박 실루엣과 이완  /  5차·6차 대조',35,bold=True)
    label(d,w-36,49,'디코딩한 영상의 같은 동작 구간',22,'#abbcdb',right=True)
    d.line((36,94,w-36,94),fill='#364569',width=2)
    headings=['03   두 롤러 사이 피부 곡선','06   하강 중인 접촉부','07   하단 롤러와 근육 가장자리','04   매크로의 밀착 음영','09   근육결을 따라 퍼지는 빛']
    for j,(x,y,cw,ch) in enumerate(regions):
        yy=155+436*j
        label(d,36,yy-30,headings[j],25,'#e0ebff',True)
        label(d,w-36,yy-30,'왼쪽 5차     /     오른쪽 6차',21,'#bbbcf8',right=True)
        for k in range(2):
            tile=pairs[k][j].crop((x,y,x+cw,y+ch))
            tile.thumbnail((661,368),Image.Resampling.LANCZOS)
            x0=36+k*686
            board.paste(tile,(x0+int((661-tile.width)/2),yy+int((368-tile.height)/2)))
    board.save(OUT/'relax_v6_comparison.jpg',quality=95,subsampling=0)
if __name__=='__main__':main()
