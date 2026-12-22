"""Only transient files produced by body revision 4, after delivery has passed QC."""
import json,hashlib,sys
from atlas import CACHE,OUT

def remove_v4_temp(dry_run=False):
    if not dry_run:
        summary=json.loads((OUT/'preview_v4_validation.json').read_text())['summary']
        assert summary['frames']==300 and len(summary['videos'])==2
        assert (OUT/'preview_v4_final.json').is_file() and (OUT/'roller_match_v4.jpg').is_file()
        for name,item in summary['videos'].items():
            assert hashlib.sha256((OUT/name).read_bytes()).hexdigest()==item['sha256']
    files=[]
    for k in ['chair4batch','chair4passes']:
        root=CACHE/k
        assert not root.is_symlink()
        for i in ['rear']+[f'f{i:03d}' for i in range(300)]:
            files.extend(root/(i+ext) for ext in ('.png','.ready'))
    files += [CACHE/f'm4_field{k}.npy' for k in range(4)]
    files += [CACHE/f'm4_{name}' for name in ('rig.json','seq.npy','patch.json','shifts.npy','vertices.json')]
    files += [CACHE/f'v4_bind_{k}.npz' for k in ('track','belt','car','arm0','arm1','wheel0','wheel1','wheel2','wheel3')]
    files += [CACHE/f'combo{k}.png' for k in (430,600,990)]
    files += [CACHE/'ref4.jpg',CACHE/'match_test4.jpg',CACHE/'export4.log']
    for name in ['side','contact_macro','back']:
        files += [CACHE/(name+'_v4_far.npy'),CACHE/(name+'_material4.npy')]
    files += [CACHE/f'v4_{k}.log' for k in ('bake','check','encode','film','gap','motion','pass','pass2','pulse','qc1','qc2','qc3','resume','stable')]
    root=CACHE/'chair_materials_4'
    assert not root.is_symlink()
    for name in ['parts.py','calibration.py','mechanism.py','render.py','poses.json','strap.py','trim.py','film.py']:
        files.append(root/name)
    files += [CACHE/name for name in ('v4_decode.log','v4_match.log','v4_final.log','write4.py','report4a.md','v4_qc4.log')]
    total=0
    count=0
    for path in files:
        if not path.is_file() or path.is_symlink():continue
        assert CACHE.resolve() in path.resolve().parents
        total+=path.stat().st_size
        count+=1
        if not dry_run:path.unlink()
    for d in ['chair4batch','chair4passes','chair_materials_4']:
        path=CACHE/d
        if path.is_dir() and not dry_run and not any(path.iterdir()):path.rmdir()
    print('dry run' if dry_run else 'removed',count,'files,',round(total/2**20,2),'MiB')
if __name__=='__main__':remove_v4_temp('--dry-run' in sys.argv)
