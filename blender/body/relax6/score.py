"""Insert timing, in 30 fps frame units. k=0,1: screen right, k=2,3: screen left."""
import math
import numpy as np
all4=(0,1,2,3)
cuts=[0,30,105,165,225,309,369,465,525,600]
# Attack, target at the crown, wheels, end of hold and sound-editor cue.
events=[
 (9,5.68,all4,16.,'touch'),
 (32,11.85,all4,56.,'power'),
 (66,7.19,all4,90.,'echo'),
 (109,12.42,all4,133.,'side'),
 (168,12.61,all4,192.,'macro'),
 (227,12.38,(2,3),251.,'left'),
 (246.5,12.38,(0,1),270.5,'right'),
 (266,12.38,(2,3),290.,'left II'),
 (308.5,11.02,all4,361.,'loaded descent'),
 (375,12.82,all4,399.,'lower view I'),
 (420,12.40,all4,444.,'lower view II'),
 (463,21.92,(0,2),487.,'upper'),
 (476.5,22.02,(1,3),500.5,'lower')]
radii=np.array([31.,31.79,31.,31.79])
def ease(i,a,b):return .5-.5*math.cos(math.pi*max(0.,min(1.,(i-a)/(b-a))))
def phase(i,event):
    a,d,w,h,name=event
    if i<a or i>=h+27:return 0.
    if name=='touch':return ease(i,9,14)*(1.-ease(i,14,33))
    if i<a+13.5:return ease(i,a,a+13.5)
    if name=='loaded descent' and i<=h:return 1.+.022*math.sin(math.pi*min(1.,(i-a-13.5)/9))**2
    if i<=h:return 1.+.023*math.sin(math.pi*(i-a-13.5)/(h-a-13.5))**2
    t=(i-h)/27.
    if name in ('left','right'):t=1.-(1.-t)**3.25
    if name=='left II':t=1.-(1.-t)**1.42
    return 1.-ease(t,0.,1.)
def series(i):
    p=np.zeros(4)
    for event in events:
        a,d,idx,h,name=event
        val=d*phase(i,event)
        for k in idx:p[k]=max(p[k],val)
    if 447<i<524:
        # Maintain continuous purchase during the climb. No new impact on release.
        contact=ease(i,447,464)*(1.-ease(i,495,524))
        floor=(radii*.25-.27)*contact
        for k in range(4):
            diff=max(0.,1.85-abs(floor[k]-p[k]))
            p[k]=max(p[k],floor[k])+(diff*diff/7.4)*contact
    return p
def approach(i):return 17.*(1-ease(i,0,9))+.23*ease(i,537,577)
def indent(i):return .29-approach(i)+series(i)*.968
def power(i):return np.clip(series(i)/12.35,0.,1.)
def load(i):
    a=power(i)
    return [max(a[2:]),max(a[:2])]
def settle(i):
    a=power(i)
    c=4.15+.54*ease(i,355,380)*(1-ease(i,448,465))+.68*ease(i,18,33)*(1-ease(i,85,105))
    if 28<i<105:
        w=ease(i,28,46)*(1.-ease(i,88,105))
        return c*((1-w)*max(a)+w*min(1.,(max(a)/.965)**.39))
    return c*(.68*max(a)+.32*a.mean())
def width(i,side):
    p=power(i)[side*2:side*2+2]
    a=.77*p+.23*p[::-1]
    open_side=1.5*power(i)[(1-side)*2]*(1-max(p))
    return np.array([122.,108.])+np.array([13.,10.])*(1.-ease(i,0,13))-np.array([27.,18.])*a+open_side*5
def height(i):
    keys=[(0,41.25),(30,37),(104,22),(164,5),(224,39),(308,41.25),
          (322,41.25),(361,0),(371,0),(409,13),(465,1),(496,41.25),(529,6),(583,29),(599,29)]
    for (a,x),(b,y) in zip(keys,keys[1:]):
        if i<=b:return 1224.+x+(y-x)*ease(i,a,b)
def wave(i,k):
    for a,d,w,h,name in events:
        f=i-a-(2 if name=='touch' else 10)
        if k in w and 0<=f<=16:
            return 26.+8*f,math.exp(-.091*f)*ease(f,-1,2)*(1.-ease(f,12,16))
    return 0.,0.
