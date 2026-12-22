import sys,runpy
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import *
stage=sys.argv[sys.argv.index('--')+1]
sys.argv.remove(stage)
if stage=='extract':
    runpy.run_path(str(BODY/'export4.py'),run_name='__main__')
elif stage=='plates':
    import lens
    import plates
    plates.main()
else:
    assert stage=='pathway'
    runpy.run_path(str(BODY/'relax'/f'{stage}.py'),run_name='__main__')
