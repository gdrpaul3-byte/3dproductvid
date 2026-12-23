"""Blender -b --factory-startup -t 3 -P heatpump_principle.py -- OUTDIR [frame ...]
6.0 s / 24 fps / 144 frames schematic cutaway: cold air -> outdoor unit -> warm water -> floor heating.
No frames listed = render all 144 as PNG. Schematic only; the unit interior is an abstraction."""
import bpy, sys, math, random
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
OUT = args[0]; ONLY = [int(a) for a in args[1:]]
FPS = 24; N = 144
random.seed(7)

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = N
sc.render.resolution_x = 1920; sc.render.resolution_y = 1080; sc.render.resolution_percentage = 100
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try: sc.render.engine = eng; break
    except TypeError: pass
try: sc.eevee.taa_render_samples = 48
except Exception: pass
sc.view_settings.view_transform = "Standard"
sc.render.image_settings.file_format = "PNG"
bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"

def hexc(h, a=1.0):
    h = h.lstrip("#"); v = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in v) + (a,)

def smooth(u):
    u = max(0.0, min(1.0, u)); return u * u * (3 - 2 * u)
def f2t(f): return (f - 1) / FPS

def mat(name, col, rough=0.6, emit=None, estr=0.0, alpha=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = col; b.inputs["Roughness"].default_value = rough
    if emit is not None:
        b.inputs["Emission Color"].default_value = emit; b.inputs["Emission Strength"].default_value = estr
    if alpha is not None:
        b.inputs["Alpha"].default_value = alpha
        try: m.surface_render_method = "BLENDED"
        except Exception: m.blend_method = "BLEND"
    return m
def bsdf(m): return m.node_tree.nodes["Principled BSDF"]
def key(inp, f, v):
    inp.default_value = v; inp.keyframe_insert("default_value", frame=f)

def box(name, c, s, m, rot=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=c)
    o = bpy.context.object; o.name = name; o.scale = s
    if rot: o.rotation_euler = rot
    o.data.materials.append(m); return o
def cyl(name, c, r, d, m, rot=(0, 0, 0), v=48):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d, location=c, rotation=rot, vertices=v)
    o = bpy.context.object; o.name = name; o.data.materials.append(m); return o
def curve(name, pts, r, m, cyclic=False):
    cu = bpy.data.curves.new(name, "CURVE"); cu.dimensions = "3D"
    sp = cu.splines.new("POLY"); sp.points.add(len(pts) - 1)
    for p, q in zip(sp.points, pts): p.co = (*q, 1)
    sp.use_cyclic_u = cyclic
    cu.bevel_depth = r; cu.bevel_resolution = 6; cu.use_fill_caps = True
    o = bpy.data.objects.new(name, cu); sc.collection.objects.link(o); o.data.materials.append(m); return o

BLUE = hexc("#9fd0ff"); ORANGE = hexc("#ff8a1e"); GREY = hexc("#565656")

# ---- world, ground, lights, camera
w = bpy.data.worlds.new("w"); sc.world = w; w.use_nodes = True
w.node_tree.nodes["Background"].inputs[0].default_value = hexc("#0b1430")
w.node_tree.nodes["Background"].inputs[1].default_value = 1.0
box("ground", (0, 4, -0.05), (60, 40, 0.1), mat("snow", hexc("#4a5878"), 0.9))
def light(kind, loc, energy, col, size=None, rot=None):
    d = bpy.data.lights.new(kind, kind); d.energy = energy; d.color = col[:3]
    if size and kind == "AREA": d.size = size
    o = bpy.data.objects.new(kind, d); o.location = loc
    if rot: o.rotation_euler = rot
    sc.collection.objects.link(o); return o
light("SUN", (0, 0, 10), 1.3, hexc("#a9c4ff"), rot=(math.radians(52), 0, math.radians(-35)))
light("AREA", (-4, -6, 5), 500, hexc("#c8d8ff"), size=6, rot=(math.radians(55), 0, math.radians(-25)))
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam")); sc.collection.objects.link(cam); sc.camera = cam
cam.data.lens = 40; cam.location = (0.0, -13.6, 4.7)
cam.rotation_euler = (Vector((0.0, 0, 1.0)) - cam.location).to_track_quat("-Z", "Y").to_euler()

# ---- snow (slow, linear)
msnow = mat("flake", (1, 1, 1, 1), 0.5, (1, 1, 1, 1), 0.15)
for i in range(90):
    x, y, z = random.uniform(-10, 9), random.uniform(-3, 9), random.uniform(0.3, 8)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=random.uniform(0.012, 0.024), location=(x, y, z))
    o = bpy.context.object; o.data.materials.append(msnow)
    o.keyframe_insert("location", frame=1)
    o.location = (x + random.uniform(-0.15, 0.15), y, z - random.uniform(1.0, 1.6)); o.keyframe_insert("location", frame=N)

# ---- house cutaway (front open)
mwall = mat("wall", hexc("#d9d4cc"), 0.8); mroof = mat("roof", hexc("#3b4660"), 0.7)
mfloor = mat("floor", hexc("#8a7f76"), 0.7, ORANGE, 0.0)
HX0, HX1, HY0, HY1, HZ = 0.5, 4.9, -1.6, 1.6, 2.5
box("slab", ((HX0 + HX1) / 2, 0, 0.09), (HX1 - HX0 + 0.3, HY1 - HY0 + 0.3, 0.18), mat("slab", hexc("#6f7480"), 0.9))
floor = box("floor", ((HX0 + HX1) / 2, 0, 0.19), (HX1 - HX0, HY1 - HY0, 0.02), mfloor)
box("wall_back", ((HX0 + HX1) / 2, HY1, 0.18 + HZ / 2), (HX1 - HX0 + 0.3, 0.15, HZ), mwall)
box("wall_l", (HX0, 0, 0.18 + HZ / 2), (0.15, HY1 - HY0 + 0.15, HZ), mwall)
box("wall_r", (HX1, 0, 0.18 + HZ / 2), (0.15, HY1 - HY0 + 0.15, HZ), mwall)
cx = (HX0 + HX1) / 2; rise = 1.15; half = (HX1 - HX0) / 2 + 0.45
ang = math.atan2(rise, half); ln = math.hypot(rise, half)
for sgn in (-1, 1):
    box("roof", (cx + sgn * half / 2, 0, 0.18 + HZ + rise / 2 + 0.03), (ln, HY1 - HY0 + 0.7, 0.14), mroof, rot=(0, sgn * ang, 0))
# gable on back wall
bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=1, depth=0.15, location=(cx, HY1, 0.18 + HZ + rise / 2))
g = bpy.context.object; g.rotation_euler = (math.radians(90), 0, 0); g.data.materials.append(mwall)
g.scale = ((HX1 - HX0 + 0.3) / 1.732, rise / 1.5, 1); g.location.z = 0.18 + HZ + rise / 3
mwin = mat("window", hexc("#22345e"), 0.2, hexc("#31508f"), 0.6)
box("window", (cx + 1.1, HY1 - 0.09, 1.55), (1.3, 0.04, 1.0), mwin)
mfur = mat("furniture", hexc("#6c7689"), 0.8)
box("sofa", (cx - 1.1, 1.0, 0.45), (1.7, 0.7, 0.5), mfur); box("sofa_b", (cx - 1.1, 1.3, 0.8), (1.7, 0.18, 0.7), mfur)
box("table", (cx + 1.0, 0.2, 0.42), (0.9, 0.6, 0.06), mfur)

# ---- outdoor unit (schematic). x-long box, front toward camera.
UX, UY, UZ = -2.5, 0.0, 0.95; UW, UD, UH = 2.5, 0.9, 1.5
mcase = mat("case", hexc("#c9ccd0"), 0.5, alpha=1.0)
mgrille = mat("grille", hexc("#3a3c40"), 0.6, alpha=1.0)
mlouver = mat("louver", hexc("#2a2c30"), 0.5, alpha=1.0)
box("case", (UX, UY, UZ), (UW, UD, UH), mcase)
gx = UX - UW / 2 + UW * 0.3
box("grille", (gx, UY - UD / 2 - 0.006, UZ), (UW * 0.6 - 0.06, 0.012, UH - 0.08), mgrille)
for i in range(15):
    box("louver", (gx, UY - UD / 2 - 0.02, UZ - UH / 2 + 0.12 + i * 0.09), (UW * 0.6 - 0.1, 0.02, 0.022), mlouver)
cyl("fan", (gx, UY - UD / 2 - 0.012, UZ), 0.5, 0.01, mlouver, rot=(math.radians(90), 0, 0))
for dx in (-UW / 2 + 0.15, UW / 2 - 0.15):
    box("leg", (UX + dx, UY, 0.085), (0.12, UD, 0.17), mat("leg", GREY, 0.6))
# abstract coil inside: helix along x, blue -> orange
mcoil = mat("coil", hexc("#20304a"), 0.4, BLUE, 0.0)
pts = []
for i in range(0, 361):
    u = i / 360; a = u * math.tau * 7
    pts.append((UX - UW / 2 + 0.18 + u * (UW - 0.36), UY + 0.28 * math.cos(a), UZ + 0.5 * math.sin(a)))
curve("coil", pts, 0.045, mcoil)
mcore = mat("core", ORANGE, 0.4, ORANGE, 0.0, alpha=0.0)
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.26, location=(UX + UW * 0.3, UY, UZ)); core = bpy.context.object
core.data.materials.append(mcore); bpy.ops.object.shade_smooth()

# casing turns to ghost shell 1.6 -> 2.3 s
for m, a1 in ((mcase, 0.16), (mgrille, 0.22), (mlouver, 0.3)):
    for f in range(1, N + 1):
        u = smooth((f2t(f) - 1.6) / 0.7); key(bsdf(m).inputs["Alpha"], f, 1 + (a1 - 1) * u)
# coil: faint blue at 1.6 s, blue strong 2.2 s, -> orange 2.4..3.8 s
for f in range(1, N + 1):
    t = f2t(f); on = smooth((t - 1.5) / 0.7); u = smooth((t - 2.4) / 1.4)
    col = tuple(BLUE[i] + (ORANGE[i] - BLUE[i]) * u for i in range(3)) + (1,)
    key(bsdf(mcoil).inputs["Emission Color"], f, col)
    key(bsdf(mcoil).inputs["Emission Strength"], f, on * (1.1 + 0.5 * u))
    cu = smooth((t - 3.0) / 0.9)
    key(bsdf(mcore).inputs["Alpha"], f, 0.85 * cu); key(bsdf(mcore).inputs["Emission Strength"], f, 1.6 * cu)
ul = light("POINT", (UX, UY - 0.1, UZ), 0, ORANGE); ul.data.shadow_soft_size = 0.4
for f in range(1, N + 1):
    ul.data.energy = 120 * smooth((f2t(f) - 2.8) / 1.0); ul.data.keyframe_insert("energy", frame=f)

# ---- cold air particles: drawn in from back-left to the unit's rear face (0 .. ~2.9 s)
AIR = hexc("#58aaff"); mair = mat("air", AIR, 0.4, AIR, 1.25)
for i in range(110):
    src = Vector((random.uniform(-6.6, -3.2), random.uniform(1.8, 5.0), random.uniform(0.4, 2.6)))
    dst = Vector((UX + random.uniform(-1.0, 1.0), UY + UD / 2 + 0.02, UZ + random.uniform(-0.55, 0.55)))
    t0 = random.uniform(-0.9, 1.75); dur = random.uniform(1.0, 1.35)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=random.uniform(0.07, 0.11), location=src)
    o = bpy.context.object; o.data.materials.append(mair); bpy.ops.object.shade_smooth()
    bend = Vector((0, random.uniform(0.3, 1.0), random.uniform(-0.2, 0.5)))
    for f in range(1, N + 1):
        u = (f2t(f) - t0) / dur
        if u < 0: s, p = 0.0, src
        elif u > 1: s, p = 0.0, dst
        else:
            e = u * u * (0.6 + 0.4 * u)  # accelerate into the unit
            p = src.lerp(dst, e) + bend * math.sin(math.pi * e) * (1 - e)
            s = min(1.0, u * 6) * (1.0 if u < 0.85 else (1 - u) / 0.15)
        o.location = p; o.scale = (s, s, s)
        o.keyframe_insert("location", frame=f); o.keyframe_insert("scale", frame=f)

# ---- pipe: unit -> ground -> house floor serpentine. grey base + orange fill (4.0 .. 5.3 s)
z = 0.235
path = [(UX + UW / 2 - 0.05, UY, 0.5), (UX + UW / 2 + 0.3, UY, 0.5), (UX + UW / 2 + 0.3, UY, 0.07), (HX0 + 0.35, 0, 0.07), (HX0 + 0.35, 0, z), (HX0 + 0.35, -1.25, z)]
ys = [-1.25, -0.75, -0.25, 0.25, 0.75, 1.25]
for i, y in enumerate(ys):
    xa, xb = (HX0 + 0.35, HX1 - 0.35) if i % 2 == 0 else (HX1 - 0.35, HX0 + 0.35)
    if i: path.append((xa, y, z))
    path.append((xb, y, z))
curve("pipe_base", path, 0.05, mat("pipe", hexc("#5d6470"), 0.5))
mhot = mat("hot", ORANGE, 0.4, ORANGE, 1.5)
hot = curve("pipe_hot", path, 0.064, mhot)
for f in range(1, N + 1):
    hot.data.bevel_factor_end = smooth((f2t(f) - 3.9) / 1.4) * 1.0
    hot.data.keyframe_insert("bevel_factor_end", frame=f)
# floor warms, room fills with warm light (4.6 .. 6.0 s)
room = light("POINT", (cx, -0.2, 1.7), 0, hexc("#ff9a45")); room.data.shadow_soft_size = 1.0
fl = light("AREA", (cx, 0, 0.5), 0, ORANGE, size=4.5, rot=(math.radians(180), 0, 0))
for f in range(1, N + 1):
    t = f2t(f)
    key(bsdf(mfloor).inputs["Emission Strength"], f, 0.45 * smooth((t - 4.5) / 1.2))
    room.data.energy = 420 * smooth((t - 4.7) / 1.2); room.data.keyframe_insert("energy", frame=f)
    fl.data.energy = 160 * smooth((t - 4.5) / 1.2); fl.data.keyframe_insert("energy", frame=f)
    key(bsdf(mwin).inputs["Emission Strength"], f, 0.6)

for f in (ONLY or range(1, N + 1)):
    sc.frame_set(f); sc.render.filepath = f"{OUT}/f{f:04d}.png"; bpy.ops.render.render(write_still=True)
