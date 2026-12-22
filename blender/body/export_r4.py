"""Extract evaluated, rigid Blender parts in their bind pose. Never invoke the R4 writers."""

import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import stage as s
from stage import bpy, film, np, CACHE

v2 = "--v2" in sys.argv
sc, pose, root = s.build(tensioned=v2)
pose(24)
sc.objects["carriage"].location = film.OFFSET
for o in sc.objects:
    if o.name.startswith("Swash bearing"):
        o.rotation_quaternion = (1, 0, 0, 0)
bpy.context.view_layer.update()
dg = bpy.context.evaluated_depsgraph_get()
parts = {}
materials = []
count = 0


def parents(o):
    while o.parent:
        o = o.parent
        yield o


for o in sc.objects:
    if o.type not in ("MESH", "CURVE") or o.hide_render or o.name.startswith("Pierce tool"):
        continue
    ob = o.evaluated_get(dg)
    m = ob.to_mesh()
    m.calc_loop_triangles()
    g = s.family(o)
    if g in ("arm", "wheel"):
        index = 0 if any(p.name == "Left" for p in parents(o)) else 1
        if g == "wheel":
            index = 2 * index + int(any(p.name.startswith("roller_lower") for p in parents(o)))
        g += str(index)
    mat = o.active_material.name if o.active_material else "none"
    if mat not in materials:
        materials.append(mat)

    def get(src, key, k, dt="f"):
        a = np.empty((len(src), k), dtype=dt)
        src.foreach_get(key, a.ravel())
        return a

    v = get(m.vertices, "co", 3)
    a = np.array(ob.matrix_world) * 1000
    v = v @ a[:3, :3].T + a[:3, 3]
    f = get(m.loop_triangles, "vertices", 3, "i")
    if not len(f):
        ob.to_mesh_clear()
        continue
    # Preserve native split normals and edge bevels.
    loops = get(m.loops, "vertex_index", 1, "i").ravel()
    n = get(m.corner_normals, "vector", 3) @ np.linalg.inv(a[:3, :3])
    n /= np.maximum(1.0e-9, np.linalg.norm(n, axis=1)[:, None])
    code = (np.rint(n * 500) + 501).astype("int64")
    key = ((loops.astype("int64") * 1024 + code[:, 0]) * 1024 + code[:, 1]) * 1024 + code[:, 2]
    _, idx, rev = np.unique(key, return_index=True, return_inverse=True)
    f = rev[get(m.loop_triangles, "loops", 3, "i")].astype("i")
    data = parts.setdefault(g, [[], [], [], [], 0])
    data[0].append(v[loops[idx]].astype("f"))
    data[1].append(n[idx].astype("f"))
    data[2].append(f + data[-1])
    data[3].append(np.full(len(idx), materials.index(mat), dtype="i"))
    data[-1] += len(idx)
    ob.to_mesh_clear()
    count += 1
print("objects", count, "materials", list(enumerate(materials)))
for k, (v, n, f, mat, N) in parts.items():
    print(k, N, sum(map(len, f)), np.vstack(v).min(0), np.vstack(v).max(0))
    np.savez(
        CACHE / (("v2_" if v2 else "") + f"bind_{k}.npz"),
        v=np.vstack(v),
        n=np.vstack(n),
        f=np.vstack(f),
        mat=np.concatenate(mat),
        names=materials,
    )
