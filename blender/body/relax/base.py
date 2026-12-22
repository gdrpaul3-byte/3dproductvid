"""Work only in a fresh body-local staging directory. Original v4 stays read-only."""
import os,sys,json,hashlib
from pathlib import Path
sys.dont_write_bytecode=True
BODY=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BODY))
import source4
OUT=source4.OUT
WORK=source4.CACHE/'relax_v1'
WORK.mkdir(exist_ok=True)
source4.snapshot=WORK/'native'
source4.CACHE=WORK
N=210
def save(k,value):
    (OUT/f'relax_v1_{k}.json').write_text(json.dumps(value,indent=1,allow_nan=False))
def read(k):
    return json.loads((OUT/f'relax_v1_{k}.json').read_text())
def capture():
    source4.OUT=WORK
    source4.capture()
    (WORK/'preview_v4_source.json').replace(OUT/'relax_v1_source.json')
if __name__=='__main__':capture()
