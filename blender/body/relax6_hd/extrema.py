"""Locate sparse channel errors and check moving-interval synchronisation."""
from compare import *
def locate():
    m=read('validation')['metrics']
    rows=m['rows']
    picks=[max((r for r in rows if r['shot']==j),key=lambda r:r['max_channel'])['frame'] for j in range(1,10)]
    picks.append(max(rows,key=lambda r:r['mae'])['frame'])
    threshold=[16,32,64,96,128]
    counts=np.zeros(len(threshold),'int64')
    large=[]
    bank=[]
    for i,(orig,hd) in enumerate(zip(stream(REF,960,540),stream(OUT/NAME,W,H))):
        diff=cv2.absdiff(orig,down(hd))
        counts+=np.array([np.count_nonzero(diff>t) for t in threshold])
        if i not in picks: continue
        y,x,c=map(int,np.unravel_index(diff.argmax(),diff.shape))
        large.append(dict(frame=i,xy=[x,y],channel='BGR'[c],max=int(diff.max())))
        x0=max(0,min(x-72,960-144))
        y0=max(0,min(y-53,540-106))
        a=cv2.resize(orig,(W,H),interpolation=cv2.INTER_LANCZOS4)
        roi=np.s_[2*y0:2*y0+212,2*x0:2*x0+288]
        bank.append(np.hstack([a[roi],hd[roi],cv2.resize(diff,(W,H),interpolation=0)[roi]]))
    cv2.imwrite(str(WORK/'inspect4.png'),np.vstack(bank))
    active=[r for r in rows if r.get('ref_diff',0)>1 and 'against_next' in r]
    matches=sum(r['mae']<min(r['against_prev'],r['against_next']) for r in active)
    results=dict(crops=large,channel_count=600*540*960*3,above=dict(zip(map(str,threshold),map(int,counts))),
       moving_with_two_neighbors=len(active),nearest_exact=matches,
       signed_mean_RGB=np.mean([r['signed_bgr'] for r in rows],axis=0)[::-1].tolist())
    print(results)
    save('extrema',results)
if __name__=='__main__':locate()
