from base import *
import lens,numpy as np
np.seterr(all="ignore")
a=json.loads((WORK/'m4_rig.json').read_text())
for k in range(len(lens.tests)):
    eye,m,w,d,_=lens.optics(k)
    lo=np.ones(2)*999
    hi=np.zeros(2)
    for j in range(4):
        key='wheel'+str(j)
        v=np.load(WORK/f'v4_bind_{key}.npz')['v'][::18]
        for f in a[:N:5]:
            mat=np.array(f['transforms'][key])
            x,y,z=((v@mat[:3,:3].T+1000*mat[:3,3]-eye)@m.T).T
            xy=np.column_stack([479.5-x*d*960/w/z,269.5+y*d*960/w/z])
            lo=np.minimum(xy.min(0),lo)
            hi=np.maximum(xy.max(0),hi)
    print(k,lo.round(2),hi.round(2))
