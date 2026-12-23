"""Separate working tree and output prefix. No writes to the 540p pipeline."""
from pathlib import Path
import json,sys,hashlib,os
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
BODY=HERE.parent
ORIG=BODY/'relax6'
sys.path[:0]=[str(HERE),str(ORIG),str(BODY/'relax2'),str(BODY/'relax'),str(BODY)]
import source4
OUT=source4.OUT
N=600
W,H,S=1920,1080,2
CX,CY=(W-1)*.5,(H-1)*.5
WORK=source4.CACHE/'relax_v6_hd'
WORK.mkdir(exist_ok=True)
source4.snapshot=WORK/'native'
source4.CACHE=WORK
source4.OUT=WORK
NAME='relax_insert_v6_1080_clean.mp4'
REF=OUT/'relax_insert_v6_clean.mp4'
PREFIX='relax_v6_1080_'
FF=str(Path.home()/'.local/bin/ffmpeg')
def filehash(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for chunk in iter(lambda:f.read(1<<20),b''): h.update(chunk)
    return h.hexdigest()
def save(k,v):
    (OUT/(PREFIX+k+'.json')).write_text(json.dumps(v,ensure_ascii=False,allow_nan=False,indent=1))
def read(k):
    return json.loads((OUT/(PREFIX+k+'.json')).read_text())
def ref(k):return json.loads((OUT/('relax_v6_'+k+'.json')).read_text())
def inventory():
    data={str(p.relative_to(OUT)):filehash(p) for p in OUT.rglob('*') if p.is_file() and
        not p.name.startswith(PREFIX) and p.name not in (NAME,'REPORT.md','.DS_Store')}
    return dict(outputs=data,src={p.name:filehash(p) for p in ORIG.glob('*') if p.is_file()})
def capture():
    assert not (OUT/NAME).exists()
    assert filehash(REF)==ref('validation')['summary']['videos'][REF.name]['sha256']
    if (OUT/(PREFIX+'baseline.json')).exists():assert inventory()==read('baseline')
    else:save('baseline',inventory())
    source4.capture()
    assert json.loads((WORK/'preview_v4_source.json').read_text())==ref('source')
    print('unchanged chair source, inputs',len(read('baseline')['outputs']),filehash(REF))
if __name__=='__main__':capture()
