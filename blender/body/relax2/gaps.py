"""Check true clearance against the pressed skin. Same native meshes and field resolution as the contact solve."""
from base import *
from pathway import *
import gap_scan4 as gap
gap.Setup=Setup
gap.OUT=WORK
gap.inspect()
(WORK/'preview_v4_clearance.json').replace(OUT/'relax_v2_clearance.json')
