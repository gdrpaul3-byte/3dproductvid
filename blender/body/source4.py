"""Read a coherent set of live chair source files once into body-local cache."""
from pathlib import Path
import hashlib, json
from atlas import CACHE, OUT, HERE
source=HERE.parent/'chair'
snapshot=CACHE/'chair_materials_4'
def capture():
    names='parts.py calibration.py mechanism.py render.py poses.json strap.py trim.py film.py'.split()
    files={k:(source/k).read_bytes() for k in names}
    assert all((source/k).read_bytes()==v for k,v in files.items())
    snapshot.mkdir(exist_ok=True)
    for k,v in files.items():(snapshot/k).write_bytes(v)
    (OUT/'preview_v4_source.json').write_text(json.dumps({k:hashlib.sha256(v).hexdigest() for k,v in files.items()},indent=1))
if __name__=='__main__':capture()
