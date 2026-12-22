"""Remove only isolated insert render caches, after verifying the two deliveries."""
from base import *
import re
def clean(dry=True):
    assert not WORK.is_symlink() and WORK.resolve()==BODY/'cache'/'relax_v2'
    if not dry:
        summary=read('validation')['summary']
        assert len(summary['videos'])==2
        for name,v in summary['videos'].items():
            assert v['frames']==N and v['sha256']==hashlib.sha256((OUT/name).read_bytes()).hexdigest()
        for name in ('relax_v2_contact.jpg','relax_v2_notice.jpg','relax_v2_first_second.jpg','relax_v2_still.png'):
            assert (OUT/name).stat().st_size>10000
    files=[]
    def allowed(k):
        return any(re.fullmatch(pattern,k) for pattern in [
          r'plates[0-9]+/[fc][0-9]{3}\.(png|ready)',
          r'native/(parts|mechanism|film|strap|render|trim|calibration)\.py',r'native/poses\.json',
          r'(bridge|extract|motion|movie|test|cycles|views|check|angles2?|stills|verify|gaps)\.log',
          r'(qc[0-9]+_[0-9]{3}|a[0-9]{2}_[0-9]+)\.png',r'angles\.jpg',r'posters\.jpg',r'lenses\.json',r'xcrun_db',r'reduction\.npz',
          r'v4_bind_(arm[01]|wheel[0-3]|car|track|belt)\.npz',r'm4_(shifts|seq|field[0-3])\.npy',
          r'm4_(rig|patch)\.json'])
    for p in WORK.rglob('*'):
        assert not p.is_symlink()
        if p.is_file():
            if allowed(p.relative_to(WORK).as_posix()):files.append(p)
            else:print('kept',p)
    blocks=sum(p.stat().st_blocks for p in files)
    print('dry run' if dry else 'cleaned',len(files),'files, allocated MiB',round(blocks/2048,1))
    if not dry:
        for p in files:p.unlink()
        for d in WORK.iterdir():
            if d.is_dir() and re.fullmatch(r'(native|plates[0-9]+|blender_[0-9A-Za-z]+)',d.name) and not any(d.iterdir()):d.rmdir()
        if not any(WORK.iterdir()):WORK.rmdir()
if __name__=='__main__':clean('--apply' not in sys.argv)
