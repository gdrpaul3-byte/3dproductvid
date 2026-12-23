"""Measure actual camera and projected features at delivery resolution."""
from pathlib import Path
import csv, json, sys, math
import OpenImageIO as oi
import numpy as np
sys.dont_write_bytecode=True
import camera_v6 as cam
Q=Path(__file__).resolve().parent.parent/'out/daesung-heatpump/qc_v6'
Q.mkdir(exist_ok=True,parents=True)
n=np.arange(144)
C,T,rot,focus=map(np.stack,zip(*(cam.pose(i) for i in n)))
def norm(a):return np.linalg.norm(a,axis=-1)
def md(a):return np.max(a,axis=1)
def kinematics(fn):
    p=np.array([cam.pose(i)[fn] for i in n])
    h=.02
    l,r=[np.stack([cam.pose(i+t)[fn] for i in n]) for t in [-h,h]]
    return norm((r-l)*12/h),norm((r+l-2*p)*(24/h)**2)
speed,acc=kinematics(0)
tv,ta=kinematics(1)
w=rot[:,2]
yaw=np.degrees(np.unwrap(np.arctan2(w[:,0],w[:,1])))
tilt=np.degrees(np.arcsin(-w[:,2]))
angular=np.r_[0,np.rad2deg(np.arccos(np.clip((w[1:]*w[:-1]).sum(axis=1),-1,1)))*24]
items=dict(cam.landmarks)
items['floor']=cam.hull([-.34,.625,.30],[4.36,3.82,.382],23)[::2]
items['pipe']=cam.hull([-1.736,.45,.30],[.2,.67,.655],10)
items['floor_hot']=np.vstack([np.stack([np.linspace(-.168,4.,80),np.full(80,.645+j*.627),np.full(80,.336)],axis=1) for j in range(6)])
items['front']=cam.hull([-.7,-.1,.08],[4.88,.1,3.27],14)
items['intake']=cam.unit(cam.hull([-.89,.38,-.468],[.14,.40,.47],4))
items['case']=cam.unit(cam.hull([-.993,-.393,-.56],[.993,.37,.58],6))
items['heatwater']=cam.unit(cam.hull([.291,-.01,-.222],[1,.047,.365],5))
items['glass']=cam.unit(cam.hull([-.99,-.35,-.55],[.99,.35,.55]))
deltas={};boxes={};ranges={}
for k,points in items.items():
    p=np.stack([cam.project(i,points) for i in n])
    vis=((p[:,:,0]>=0)&(p[:,:,0]<1920)&(p[:,:,1]>=0)&(p[:,:,1]<1080))
    d=norm(np.diff(p,axis=0))*(vis[1:]&vis[:-1])
    deltas[k]=np.r_[0,md(d)]
    boxes[k]=np.c_[np.floor(p.min(1)),np.ceil(p.max(1))].astype(int)
    ranges[k]=np.array([(p[j].min(0)[0],p[j].min(0)[1],p[j].max(0)[0],p[j].max(0)[1]) for j in n])
def peak(y):return dict(value=round(float(max(y)),4),frame=int(np.argmax(y))+1)
anchor=np.zeros(144)
for j in n:
    parts=['case','intake'] if j<40 else ['case','coil'] if j<91 else ['pipe','floor','coil','sleeve'] if j<116 else ['house','floor','pipe','case']
    anchor[j]=max(deltas[k][j] for k in parts+['pad'])
out=dict(camera_v=peak(speed),camera_a=peak(acc),target_v=peak(tv),target_a=peak(ta),
         angular=peak(angular),max_subject=peak(anchor),
         tracking={k:peak(np.where((n>=91)&(n<=116),d,0)) for k,d in deltas.items()},
         endpoints=[max(float(max(v[i:j])) for v in deltas.values()) for i,j in [(1,8),(133,144)]])
out['rotation_deg_1p5s']=float(np.sum(angular[:37])/24)
out['orbit_deg_1p5s']=float(np.abs(np.diff([cam.spline(i)[0] for i in range(37)])).sum())
out['peak_all']=peak(np.max(np.stack(list(deltas.values())),axis=0))
out['coverage']={k:[int(a[:,0].min()),int(a[:,1].min()),int(a[:,2].max()),int(a[:,3].max())] for k,a in boxes.items()}
out['low_pad']=peak(boxes['pad'][:,3])
print(out)
for f in [1,8,30,49,54,73,83,92,100,107,116,121,133,140,144]:
    j=f-1
    print(f,*(np.round(p[j],3) for p in [C,T,focus]),'unit',boxes['case'][j],'coil',boxes['coil'][j],'tube',boxes['sleeve'][j],'floor',boxes['floor'][j],'roof',boxes['house'][j])
out['box']={k:v.tolist() for k,v in boxes.items()}
(Q/'motion.json').write_text(json.dumps(out,indent=1))
metrics={'frame':n+1,'t':n/24,'cx':C[:,0],'cy':C[:,1],'cz':C[:,2],'tx':T[:,0],'ty':T[:,1],'tz':T[:,2],'lens_mm':np.full(144,cam.F),'focus':focus,'pan':yaw,'down_deg':tilt,'camera_m_s':speed,'camera_m_s2':acc,'aim_m_s':tv,'aim_m_s2':ta,'angular_deg_s':angular,'subject_px_f':anchor}
metrics['image_dx_px'],metrics['image_dy_px']=np.stack([cam.shift(i) for i in n]).T
metrics.update({k+'_bottom_y':boxes[k][:,3] for k in ['pad','case','plinth','coil']})
metrics.update({k+'_px_f':v for k,v in deltas.items()})
with (Q/'camera.csv').open('w') as fp:
    wr=csv.writer(fp);wr.writerow(metrics.keys())
    for row in zip(*metrics.values()):wr.writerow([round(float(a),6) for a in row])
# Draw the frame-by-frame plots at 2x for antialiasing.
S=2
out=oi.ImageBuf(oi.ImageSpec(1520*S,1000*S,3,oi.FLOAT))
def color(v):return tuple(z/255 for z in bytes.fromhex(v))
def rect(x,y,w,h,c):
    oi.ImageBufAlgo.render_box(out,int(x*S),int(y*S),int((x+w)*S),int((y+h)*S),color(c),True)
labels=[]
def text(x,y,s,c='a7b9cf',size=16):
    labels.append(f"drawtext=fontfile=/System/Library/Fonts/Supplemental/Arial.ttf:fontsize={size}:x={x}:y={y-size}:fontcolor=0x{c}:text='{str(s).replace(':',' ')}'")
def line(x0,y0,x1,y1,c):
    for i in [-2,-1,0,1,2]:
        oi.ImageBufAlgo.render_line(out,int(x0*S),int(y0*S)+i,int(x1*S),int(y1*S)+i,color(c))
rect(0,0,1520,1000,'0c1829')
text(54,52,'CAMERA    /    SINGLE TAKE     +     38 mm', 'eef6ff',24)
text(1110,50,'24 FPS       144 FRAMES       6.000 s','bdd2e8',17)
for j,(y1,y2,label) in enumerate([(speed,tv,'Velocity   m/s'),(acc,ta,'Acceleration   m/s2'),(angular,None,'Viewing axis   deg/s'),(anchor,None,'Primary subject   px / frame')]):
    top=117+j*211;h=148;left=101;right=1463;span=right-left
    def xx(a):return left+a*span/143
    mx=math.ceil(max(y1.max(),y2.max() if y2 is not None else 0,50 if j==3 else 0)*1.07)
    def yy(v):return top+h-v/mx*h
    text(53,top-14,label,'d6e7f8',19)
    if j<2:text(1035,top-14,'Camera    %.2f peak'%y1.max(),'69d6ff',17);text(1280,top-14,'Target    %.2f peak'%y2.max(),'ffaf6b',17)
    else:text(1267,top-14,'Peak    %.2f'%y1.max(),'69d6ff',17)
    for u,v in [(0,7),(132,143)]:rect(xx(u),top,xx(v)-xx(u),h,'1b3451')
    for u in [48,91.2,115.2]:rect(xx(u),top,1,h,'465874')
    for u in [0,mx*.5,mx]:
        rect(left,yy(u),span,.5,'32445e');text(46,yy(u)+5,'%g'%u)
    if j==3:rect(left,yy(48),span,.72,'df785a');text(left+85,yy(48)+18,'48 px','f9ad89')
    for values,col in [(y2,'ffaf6b'),(y1,'69d6ff')]:
        if values is None:continue
        for i,(a,b) in enumerate(zip(values,values[1:])):line(xx(i),yy(a),xx(i+1),yy(b),col)
for i in [0,7,24,48,72,91,115,132,143]:text(xx(i)-6,938,i+1)
text(55,975,'Frame     /     Shaded areas: first 8 and last 12 frames.   Vertical rules: 2.0, 3.8 and 4.8 seconds.','9fb3cd',16)
buf=oi.ImageBuf(oi.ImageSpec(1520,1000,3,oi.UINT8))
oi.ImageBufAlgo.resize(buf,out)
import subprocess
bg=Q.parent/'work_v6'/'chart.png'
bg.parent.mkdir(exist_ok=True,parents=True)
buf.write(str(bg))
subprocess.run(['ffmpeg','-v','error','-y','-i',str(bg),'-vf',','.join(labels),'-frames:v','1',str(Q/'motion.png')],check=True)
