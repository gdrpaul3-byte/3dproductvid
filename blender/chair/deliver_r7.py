"""Render the clean A/B edit in bounded, independently decodable, native reels."""

import argparse
import json
import os
import subprocess
import time
from datetime import datetime

from film import EDITS, FF, MATCH_LIFT, NATIVE, OUT, split_range
from resume_preview import run

PILOT = [(0,4), (82,86), (119,123), (218,222), (418,422)]
PLATES = [(82,89), (90,91), (385,386)]


def jobs():
    yield from ((a,b,False) for a,b in PILOT)
    taken = {i for a,b in PILOT for i in range(a,b)}
    for first, stop in EDITS.values():
        for key,(a,b) in split_range(first,stop-1):
            while a < b:
                if a in taken:
                    a += 1
                    continue
                end = min(b, a + 24, min((i for i in taken if i>a),default=b))
                yield a,end,False
                a=end
    for a,b in PLATES:
        yield a,b,True


def path(a,b,plate):
    return NATIVE / (("plate" if plate else "raw")+f"_{a:04d}_{b-1:04d}.mkv")


def match_path():
    a,b=MATCH_LIFT
    return NATIVE/f"wide_{a:04d}_{b-1:04d}.mkv"


def verify(job,match=False):
    a,b,plate=job
    file=match_path() if match else path(*job)
    data=json.loads(file.with_suffix(".json").read_text())
    assert data["frames"]==list(range(a,b)) and data["reference"]==plate
    assert data["spp"]==(48 if match or plate or data["stage"]=="knead" else 32)
    if match:
        assert abs(data['pixel_filter']-3.85)<1e-5
    result=subprocess.run([FF,"-hide_banner","-xerror","-nostats","-threads","1",
                           "-i",str(file),"-progress","pipe:1","-f","null","-"],
                          capture_output=True,check=True,text=True)
    assert "1920x1080" in result.stderr
    assert f"frame={b-a}" in result.stdout.splitlines()
    return data


def check_load():
    while True:
        # Avoid sharing the GPU with other rendering / encoding jobs.
        lines=subprocess.check_output(["ps","-A","-o","pid=,%cpu=,rss=,comm="],text=True)
        heavy=[]
        for line in lines.splitlines():
            pid,cpu,rss,exe = line.split(None,3)
            name=os.path.basename(exe).lower()
            if (name in ("blender","ffmpeg","handbrakecli") or float(cpu)>155
                    or (float(cpu)>75 and int(rss)>2*1024**2)):
                heavy.append((pid,name))
        if not heavy:
            return
        print("Waiting for other jobs",heavy,flush=True)
        time.sleep(20)


def render(pilot=False):
    NATIVE.mkdir(exist_ok=True)
    pending=list(jobs())
    assert sorted(i for a,b,ref in pending if not ref for i in range(a,b)) == [
        i for a,b in EDITS.values() for i in range(a,b)]
    if pilot:
        pending=pending[:len(PILOT)]
    if any((OUT/f"r7_1080_{k}.mp4").exists() for k in EDITS):
        raise FileExistsError("A or B already delivered")
    start=time.time()
    print("BEGIN",start,flush=True)
    done=0
    for job in pending:
        a,b,ref=job
        file=path(*job)
        if not file.with_suffix(".json").exists():
            check_load()
            run("film.py",["--quality","--range",str(a),str(b-1)]+(["--plate"] if ref else []),NATIVE)
        d=verify(job)
        done+=b-a
        print("VERIFIED",file.name,done,round(d["total"],2),time.time(),flush=True)
    if not pilot:
        a,b=MATCH_LIFT
        assert (a,b,False) in pending
        if not match_path().with_suffix(".json").exists():
            check_load()
            run("film.py",["--quality","--range",str(a),str(b-1),"--match-kernel"],NATIVE)
        d=verify((a,b,False),match=True)
        print("VERIFIED",match_path().name,done+b-a,round(d["total"],2),time.time(),flush=True)
    print("END",time.time(),round(time.time()-start,2),flush=True)


def finish():
    """Sequential finishing and verification, after all Blender workers exit."""
    from film_edit import native_clean
    import native_qc

    stats={}
    timing=[]
    for job,match in [(j,False) for j in jobs()]+[((*MATCH_LIFT,False),True)]:
        d=verify(job,match)
        stage='match' if match else 'plate' if job[-1] else d['stage']
        entry=stats.setdefault(stage,dict(frames=0,spp=d['spp'],adaptive=d['adaptive'],
            width=round(d['pixel_filter'],2),seconds=0))
        assert entry['spp']==d['spp'] and entry['width']==round(d['pixel_filter'],2)
        entry['frames']+=len(d['frames'])
        entry['seconds']+=d['total']
        timing.append(d)
    for entry in stats.values():
        entry['avg_seconds']=entry['seconds']/entry['frames']
    print('Timing',stats,flush=True)
    begin=time.time()
    native_clean()
    encoded=time.time()
    native_qc.main()
    checked=time.time()
    info=dict(by_stage=stats,encode_seconds=encoded-begin,check_seconds=checked-encoded,
              finished=datetime.fromtimestamp(checked).astimezone().isoformat(),
              render_seconds=sum(v['seconds'] for v in stats.values()),batches=timing)
    (OUT/'r7_1080_timing.json').write_text(json.dumps(info,indent=2))
    print('Encoding and QC',encoded-begin,checked-encoded,flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    group=parser.add_mutually_exclusive_group()
    group.add_argument("--pilot",action="store_true")
    group.add_argument("--finish",action="store_true")
    args=parser.parse_args()
    if args.finish:
        finish()
    else:
        render(args.pilot)
