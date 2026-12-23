"""Remove only this job's temporary render, composition and inspection assets."""
from base import *
import re
def clean(apply):
    assert WORK.resolve()==BODY/'cache'/'relax_v6_hd' and not WORK.is_symlink()
    if apply:
        result=read('validation')
        assert inventory()==read('baseline') and result['video']['frames']==600
        assert result['video']['sha256']==filehash(OUT/NAME)==read('encode')['sha256']
        assert (OUT/(PREFIX+'compare.jpg')).stat().st_size>200000
    groups={
        'passes':r'plates6/f[0-9]{3}\.(png|ready)',
        'streams':r'part[0-8]\.(bgr|json)',
        'native':r'native/(parts|mechanism|film|strap|render|trim|calibration)\.py|native/poses\.json|preview_v4_source\.json|v4_bind_(arm[01]|wheel[0-3]|car|track|belt)\.npz|m4_rig\.json|motion\.npy',
        'qc':r'(qc|dec|proof)[0-9]{3}\.png|strip[0-9]\.png|proof\.jpg|inspect[0-9]+\.png',
        'other':r'(extract|motion|movie|cycles|check|scene|stills|verify|encode|test|monitor)\.log|xcrun_db'
    }
    detail={}
    files=[]
    for p in WORK.rglob('*'):
        assert not p.is_symlink()
        if not p.is_file():continue
        key=p.relative_to(WORK).as_posix()
        name=next((group for group,pattern in groups.items() if re.fullmatch(pattern,key)),None)
        if not name:
            print('retained',key)
            continue
        sub=detail.setdefault(name,dict(count=0,allocated=0))
        sub['count']+=1
        sub['allocated']+=p.stat().st_blocks*512
        files.append(p)
    print(detail)
    print('apply' if apply else 'preview',len(files),round(sum(v['allocated'] for v in detail.values())/2**20,1),'MiB')
    if not apply:return
    for p in files:p.unlink()
    for p in WORK.iterdir():
        if p.is_dir() and re.fullmatch(r'native|plates6|blender_[a-zA-Z0-9]+',p.name) and not any(p.iterdir()):p.rmdir()
    if not any(WORK.iterdir()):WORK.rmdir()
    save('clean',dict(groups=detail,removed=not WORK.exists()))
if __name__=='__main__':clean('--apply' in sys.argv)
