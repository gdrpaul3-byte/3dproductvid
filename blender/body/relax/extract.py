import sys,runpy
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from base import BODY
runpy.run_path(str(BODY/'export4.py'),run_name='__main__')
