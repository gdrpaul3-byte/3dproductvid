"""Apply the notice on native 4:2:0 planes, with the original BT.709 levels."""
from base import *
import numpy as np, subprocess, cv2
from movie4 import label
from refs4 import FF
from surface import draw

# Align all four sides of the label with the chroma grid.
box=(50,470,320,510)
def coverage():
    rig=json.loads((WORK/'m4_rig.json').read_text())
    geos=[]
    for k in range(4):
        with np.load(WORK/f'v4_bind_wheel{k}.npz') as p:
            geos.append((p['v'],p['f']))
    x0,y0,x1,y1=box
    scores=[]
    for q in read('camera')['rows']:
        i=q['frame']
        buf=np.full((y1-y0,x1-x0,1),-1.e5,dtype='f')
        for k,(v,faces) in enumerate(geos):
            M=np.array(rig[i]['transforms'][f'wheel{k}'])
            X,Y,Z=((v@M[:3,:3].T+M[:3,3]*1000-q['eye'])@np.array(q['axes']).T).T
            x,y=479.5-X/Z*960*q['dist']/q['width']-x0,269.5+Y/Z*960*q['dist']/q['width']-y0
            if x.max()<0 or y.max()<0 or x.min()>x1-x0 or y.min()>y1-y0:continue
            draw(buf,np.column_stack((x,y,Z,-1/Z)),faces)
        scores.append(int((buf>-1.e4).sum()))
    return scores
def notice(clean,path):
    scores=coverage()
    print('notice overlap',max(scores),flush=True)
    assert max(scores)==0
    def codes(r,g,b):
        l=.2126*r+.7152*g+.0722*b
        return np.array([16+219*l/255,128+112*(b-l)/(.9278*255),128+112*(r-l)/(.7874*255)],'f')
    ink,bg=label()
    ink,bg=ink[:,:,0],bg[:,:,0]
    ink,bg=np.pad(ink,((0,0),(0,1))),np.pad(bg,((0,0),(0,1)))
    k=(1.-ink)*(1.-bg)
    paint=ink[:,:,None]*codes(244,249,254)+(1.-ink[:,:,None])*bg[:,:,None]*codes(6,11,20)
    x,y,u,v=box
    def half(a):return cv2.resize(a,((u-x)//2,(v-y)//2),interpolation=cv2.INTER_AREA)
    ops=[(k,paint[:,:,0])]+[(half(k),half(paint[:,:,i])) for i in [1,2]]
    src=subprocess.Popen([FF,'-v','error','-threads','1','-i',str(clean),'-pix_fmt','yuv420p','-f','rawvideo','pipe:1'],stdout=subprocess.PIPE)
    dst=subprocess.Popen([FF,'-v','error','-y','-f','rawvideo','-pix_fmt','yuv420p','-s','960x540','-r','30',
        '-colorspace','bt709','-color_range','tv','-color_primaries','bt709','-color_trc','bt709','-i','pipe:0',
        '-an','-c:v','libx264','-threads','1','-qp','6','-preset','fast','-pix_fmt','yuv420p',
        '-colorspace','bt709','-color_trc','bt709','-color_primaries','bt709','-movflags','+faststart',str(path)],stdin=subprocess.PIPE)
    for i in range(N):
        for f,(factor,add) in zip((1,2,2),ops):
            raw=bytearray(src.stdout.read(960*540//(f*f)))
            plane=np.frombuffer(raw,'uint8').reshape(540//f,960//f)
            roi=plane[y//f:v//f,x//f:u//f]
            roi[:]=np.rint(roi*factor+add)
            dst.stdin.write(raw)
    dst.stdin.close()
    assert not src.stdout.read(1) and src.wait()==dst.wait()==0
    return max(scores)
