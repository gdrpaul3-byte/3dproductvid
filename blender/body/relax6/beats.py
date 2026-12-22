"""Editorial peaks measured on actual post-deformation skin vertices."""
from base import *
from score import *
import lens

def measures(rows):
    timing=[]
    lines=[]
    # Each event is one SFX cue, merging only synchronous crowns.
    for e in events:
        a,d,idx,hold,name=e
        window=range(math.ceil(a) if name=="touch" else math.ceil(a+10),math.floor(hold+2)+1)
        depth,frame,k=max((rows[i]['crowns'][k]['dent_mm'],i,k) for i in window for k in idx)
        timing.append(dict(frame=frame,time_s=round(frame/30,2),shot=lens.shot(frame)+1,
            wheel=k,mm=depth,ratio=depth/radii[k],description=name))
    ref=max(t['mm'] for t in timing)
    for t in timing:
        t['intensity']=round(t['mm']/ref,3)
        t['cut_margin_frames']=cuts[t['shot']]-t['frame']
        assert t['cut_margin_frames']>=15,t
        lines.append(f"{t['time_s']:.2f}\t{t['shot']:02d}\t{t['intensity']:.3f}")
    assert len(set(x['frame'] for x in timing))==len(events)
    assert all(t['frame']<u['frame'] for t,u in zip(timing,timing[1:]))
    shots=[]
    for shot,(a,b) in enumerate(zip(cuts,cuts[1:]),1):
        depth,t,k=max((rows[i]['crowns'][k]['dent_mm'],i,k) for i in range(a,b) for k in all4)
        lips=[max(r['crowns'][k]['lip_mm'] for r in rows[a:b]) for k in all4]
        ratio=depth/radii[k]
        r=rows[t]
        sample=dict(shot=shot,peak_frame=t,wheel=k,depth_mm=depth,radius_mm=radii[k],ratio=ratio,
            lip_mm=lips,peak_settle_mm=max(r['settle'] for r in rows[a:b]),
            roller_peaks_mm=[max(r['crowns'][j]['dent_mm'] for r in rows[a:b]) for j in all4],
            dot_density_gain_pct=30*max(max(r['loads']) for r in rows[a:b]),
            medial_width_gain_pct=23*max(max(r['loads']) for r in rows[a:b]))
        if 2<=shot<=7:
            assert .35<=ratio<=.45 and min(lips)>=4. and max(lips)<=6.,sample
            assert all(.35<=depth/r<=.45 for depth,r in zip(sample['roller_peaks_mm'],radii)),sample
        shots.append(sample)
    assert [r['shot'] for r in timing]==[1,2,2,3,4,5,5,5,6,7,7,8,8]
    assert all(abs((timing[k+1]['frame']-timing[k]['frame'])-19.5)<=1.5 for k in (5,6))
    assert abs(timing[-1]['frame']-timing[-2]['frame']-13.5)<=1.5
    assert .15<=timing[0]['ratio']<=.25
    report=dict(peaks=timing,shots=shots)
    return report,'\n'.join(lines)+'\n'

def export(rows):
    table,txt=measures(rows)
    save('pressure',table)
    (OUT/'relax_v6_peaks.txt').write_text(txt)
    return table
if __name__=='__main__':
    table=export(read('checks'))
    for t in table['peaks']:print(t['frame'],t['description'],round(t['mm'],3),t['time_s'])
    for s in table['shots']:print(s['shot'],round(s['ratio'],3),np.round(s['lip_mm'],2))
