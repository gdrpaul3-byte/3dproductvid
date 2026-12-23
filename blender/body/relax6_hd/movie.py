"""Sequential native composition with a bounded working set. Completed shots are resumable."""
from scene import *
import time,resource,shutil
def composite():
    checks=read('checks')
    assert len(checks)==N and checks==ref('checks') and not any(q['intersections'] for q in checks)
    cams={r['plate']:r for r in read('camera')['rows']}
    cycles=read('cycles')
    assert {p['plate'] for p in cycles}==set(cams)==set(range(660))
    assert {(p['width'],p['height']) for p in cycles}=={(W,H)}
    anchors={}
    rows=[]
    setup=Setup()
    studio,aux=Studio(setup),Studio(setup)
    # One uncompressed temporary stream per shot. Keep timings independent
    # of the delivery encode and never cache a clip in memory.
    for j,(a,b) in enumerate(zip(lens.cuts,lens.cuts[1:])):
        raw=WORK/f'part{j}.bgr'
        marker=WORK/f'part{j}.json'
        expect=H*W*3*(b-a)
        key=hashlib.sha256((''.join(filehash(HERE/p) for p in ('scene.py','screen.py','optics_hd.py','section.py','lens.py','plates.py'))+
            str([(k,cycles[k]['spp']) for i in range(a,b) for k in lens.keys(i)])).encode()).hexdigest()
        if raw.exists() and marker.exists() and raw.stat().st_size==expect:
            prev=json.loads(marker.read_text())
            if prev['key']==key and prev['sha']==filehash(raw):
                print('resume',j,flush=True)
                rows.extend(prev['rows'])
                continue
        assert shutil.disk_usage(WORK).free>expect+2**30
        start=time.monotonic()
        records=[]
        with raw.open('wb') as out:
            for i in range(a,b):
                state=checks[i]
                images=[]
                for n,k in enumerate(lens.keys(i)):
                    v=aux if n else studio
                    if n:v.state=studio.state
                    t=time.monotonic()
                    frame,record=v.render(k,reuse=bool(n))
                    cam=cams[k]
                    assert frame.shape==(H,W,3) and frame.dtype==np.uint8
                    assert record['frame']==cam['frame']==i and record['view']==cam['view']
                    assert np.array_equal(v.eye,cam['eye']) and np.array_equal(v.axes,cam['axes'])
                    assert abs(v.f-cam['intrinsics'][0][0])<1.e-8
                    assert setup.digest()==state['bone_sha256'] and np.array_equal(v.c,state['centres'])
                    assert all(abs(v.state[u]-state[u])<.001 for u in ('skin','muscle','rise','fold','vin','vout'))
                    if not n:assert crowns(setup,i)==state['crowns']
                    pos=np.vstack([p['v'][::131] for p in setup.parts.values() if p['kind']=='spine'])
                    loc=v.project(pos)[:,:2]
                    d=loc-anchors.setdefault(v.shot,loc)
                    record.update(seconds=time.monotonic()-t,anchor_count=len(pos),bone_shift_px=float(np.max(abs(d))))
                    assert not record['bone_shift_px'] and max(record['tread'])>200
                    records.append(record)
                    images.append(frame)
                full=split(*images) if len(images)==2 else images[0]
                if i in lens.SAMPLES:
                    front=cv2.imread(str(WORK/f'qc{i:03d}.png'))
                    record['qc_mae']=float(cv2.absdiff(front,full).mean())
                    assert record['qc_mae']<.01,(i,record['qc_mae'])
                out.write(memoryview(full))
                if i%10==0 or i==b-1:
                    print('composite',i,'shot_seconds',round(time.monotonic()-start,1),'peak RSS MiB',round(resource.getrusage(0).ru_maxrss/2**20),flush=True)
        assert raw.stat().st_size==expect
        marker.write_text(json.dumps(dict(key=key,rows=records,seconds=time.monotonic()-start,sha=filehash(raw))))
        rows.extend(records)
        if j==5:aux=Studio(setup)
    save('composite',dict(rows=rows,peak_mib=resource.getrusage(0).ru_maxrss/2**20,
         seconds=sum(json.loads((WORK/f'part{j}.json').read_text())['seconds'] for j in range(9))))
if __name__=='__main__':composite()
