"""All writes through this build are versioned. Share the earlier solver read-only."""
import os,sys,json,hashlib
from pathlib import Path
sys.dont_write_bytecode=True
HERE=Path(__file__).resolve().parent
BODY=HERE.parent
sys.path[:0]=[str(HERE),str(BODY/'relax2'),str(BODY/'relax'),str(BODY)]
import source4
OUT=source4.OUT
N=360
WORK=source4.CACHE/'relax_v3'
WORK.mkdir(exist_ok=True)
source4.snapshot=WORK/'native'
source4.CACHE=WORK
def save(k,value):
    (OUT/f'relax_v3_{k}.json').write_text(json.dumps(value,indent=1,allow_nan=False))
def read(k):return json.loads((OUT/f'relax_v3_{k}.json').read_text())
def capture():
    source4.OUT=WORK
    source4.capture()
    (WORK/'preview_v4_source.json').replace(OUT/'relax_v3_source.json')
if __name__=='__main__':capture()
