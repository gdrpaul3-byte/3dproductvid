"""Continuous stroke score in frame units. k=0,1: screen right. k=2,3: screen left."""
import math
import numpy as np
all4=(0,1,2,3)
cuts=[0,30,105,165,225,303,363,456,516,576,600]
# attack frame, relative depth, wheels, end of hold, description
events=[
    (36,11.85,all4,60,'both'),
    (109,12.42,all4,133,'both'),
    (168,12.61,all4,192,'both'),
    (228,12.38,(2,3),252,'left'),
    (246,12.38,(0,1),270,'right'),
    (302.5,11.02,all4,355,'loaded descent'),
    (377,12.82,all4,401,'lower view I'),
    (430,12.40,all4,454,'lower view II'),
    (482,12.00,(0,2),506,'upper'),
    (489.5,12.03,(1,3),513.5,'lower')]
radii=np.array([31.,31.79,31.,31.79])
def ease(i,a,b):return .5-.5*math.cos(math.pi*max(0.,min(1.,(i-a)/(b-a))))
def phase(i,event):
    a,d,w,h,name=event
    if i<a or i>=h+27:return 0.
    if i<a+13.5:return ease(i,a,a+13.5)
    # The pressure apex is half way through a nearly constant plateau.
    if name=='loaded descent' and i<=h:return 1.+.022*math.sin(math.pi*min(1.,(i-a-13.5)/9))**2
    if i<=h:return 1.+.023*math.sin(math.pi*(i-a-13.5)/(h-a-13.5))**2
    t=(i-h)/27.
    if name in ('left','right'):t=1.-(1.-t)**3.7
    return 1.-ease(t,0.,1.)
def series(i):
    a=np.zeros(4)
    for e in events:
        d=e[1]*phase(i,e)
        for k in e[2]:a[k]=max(a[k],d)
    return a
def approach(i):return 22*(1-ease(i,0,29))+.21*ease(i,550,579)
def indent(i):return .29-approach(i)+series(i)*.968
def power(i):return np.clip(series(i)/12.35,0.,1.)
def load(i):
    a=power(i)
    return [max(a[2:]),max(a[:2])]
def settle(i):
    a=power(i)
    return (4.15+.51*ease(i,354,380)*(1-ease(i,456,485)))*(.68*max(a)+.32*a.mean())
def width(i,side):
    p=power(i)[side*2:side*2+2]
    a=.77*p+.23*p[::-1]
    open_side=1.5*power(i)[(1-side)*2]*(1-max(p))
    return np.array([122.,108.])+np.array([13.,10.])*(1.-ease(i,0,29))-np.array([27.,18.])*a+open_side*5
def height(i):
    keys=[(0,41.25),(30,37),(104,22),(164,5),(224,39),(302,41.25),
          (316,41.25),(355,0),(365,0),(415,13),(455,4),(487,41.25),(518,4),(564,29),(599,31)]
    for (a,x),(b,y) in zip(keys,keys[1:]):
        if i<=b:return 1224.+x+(y-x)*ease(i,a,b)
def wave(i,k):
    for event in events:
        a,d,w,h,name=event
        f=i-a-10
        if k in w and 0<=f<=16:
            return 26.+8*f,math.exp(-.091*f)*ease(f,-1,2)*(1.-ease(f,12,16))
    return 0.,0.
