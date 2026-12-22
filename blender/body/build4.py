"""Prepare the current chair's actual dark assembly and its native materials."""
import sys, math
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from source4 import snapshot,CACHE,OUT
sys.path.insert(0,str(snapshot))
import bpy,film,render,mechanism,numpy as np
from views import rail_origin

def build(sc):
    root=render.link('Carrier',None)
    root.scale=(film.S,)*3
    root.rotation_euler.x=math.pi/2
    root.location=rail_origin*.001
    pose=mechanism.build(root, render.materials(), True)
    pose(24)
    sc.objects['carriage'].location=film.OFFSET
    for o in sc.objects:
        if o.name.startswith('Swash bearing'):o.rotation_quaternion=(1,0,0,0)
    bpy.context.view_layer.update()
    return root

def family(o):
    a=o
    side=None
    roller=None
    arm=False
    car=False
    if o.name.startswith(('Twisted nylon','Woven selvedge','Edge cords')):return 'belt'
    while a:
        k=a.name
        if k in ('Left','Right'):side=int(k=='Right')
        if k.startswith('roller_'):roller=int(k.startswith('roller_lower'))
        if k.startswith('Swash bearing'):arm=True
        if k=='carriage':car=True
        a=a.parent
    if roller is not None:return 'wheel'+str(side*2+roller)
    if arm:return 'arm'+str(side)
    return 'car' if car else 'track'
