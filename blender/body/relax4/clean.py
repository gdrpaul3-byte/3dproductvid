"""Remove only isolated insert render caches, after verifying the clean delivery."""
from base import *
import re
def clean(dry=True):
    assert not WORK.is_symlink() and WORK.resolve()==BODY/'cache'/'relax_v4'
    if not dry:
        summary=read('validation')['summary']
        assert list(summary['videos'])==['relax_insert_v4_clean.mp4']
        for name,v in summary['videos'].items():
            assert v['frames']==N and v['sha256']==hashlib.sha256((OUT/name).read_bytes()).hexdigest()
        for name in ('relax_v4_contact.jpg','relax_v4_edges.jpg','relax_v4_validation.json'):
            assert (OUT/name).stat().st_size>10000
        assert (OUT/'relax_v4_cuts.txt').stat().st_size>500
    files=[]
    def allowed(k):
        return any(re.fullmatch(pattern,k) for pattern in [
          r'plates[0-9]+/[fc][0-9]{3}\.(png|ready)',
          r'native/(parts|mechanism|film|strap|render|trim|calibration)\.py',r'native/poses\.json',
          r'(extract|motion|movie|cycles|check|scene|stills|verify|test)\.log',
          r'ref_(bodyfriend_module_24-30s|ceragem_v9_126-160s|ceragem_v9_52-72s|panasonic_ma102_overview)\.jpg',
          r'qc[0-9]{3}\.png',r'xcrun_db',r'motion\.npy',
          r'v4_bind_(arm[01]|wheel[0-3]|car|track|belt)\.npz',r'm4_rig\.json'])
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
