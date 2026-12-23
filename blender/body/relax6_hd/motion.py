"""Reuse the v6 solver directly and require byte-equivalent pose records."""
from base import *
import pathway as solve
import beats
if 'check' in sys.argv:
    rows=solve.scan(range(N))
    prev=ref('checks')
    for j,(r,s) in enumerate(zip(rows,prev)):
        assert r==s,(j,[k for k in r if r[k]!=s[k]])
    table,times=beats.measures(rows)
    assert table==ref('pressure') and times==(OUT/'relax_v6_peaks.txt').read_text()
    print('identical 600 frames, 13 sound events')
else:solve.prepare()
