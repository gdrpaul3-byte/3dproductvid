"""Use the R4 chair builders without invoking their file output entry points."""

import json
import math
import sys
import time

sys.dont_write_bytecode = True
from pathlib import Path

base = Path(__file__).resolve().parent
sys.path[:0] = [str(base), str(base.parent / "chair_r4")]
import bpy
import film
import mechanism
import numpy as np
from atlas import CACHE, OUT, load
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree
from views import camera, poses, rail_origin, unit

import render

S = film.S


def build(gpu=False, spp=8, scale=50, tensioned=False):
    if gpu:
        sc = render.setup(spp, scale)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
    root = render.link("Stills", None)
    root.scale = (S,) * 3
    root.rotation_euler.x = math.pi / 2
    root.location = rail_origin * 0.001
    import strap

    section = strap.section

    # Local copy of belt path. Clamped at both original anchors.
    def corrected(spline, darkshot):
        t, b, path = section(spline, darkshot)
        if tensioned and darkshot:
            # Keep the snapshot forks and tension shoes. One preloaded span.
            for row in path:
                t0 = (row[1] - b) / (t - b)
                row[0] = -102 + 172 * t0
                row[2] = -91 + 22 * t0 + 35 * math.sin(math.pi * t0)
                row[3] = 0
            return t, b, path
        for row in path:
            row[2] += 35 * max(0, 1 - ((row[1] + 290) / 430) ** 2) ** 2
        return t, b, path

    strap.section = corrected
    try:
        pose = mechanism.build(root, render.materials(), True)
    finally:
        strap.section = section
    return sc, pose, root


def place(sc, pose, which):
    frame, angle, y, z = poses[which]
    c = sc.objects["carriage"]
    pivot = np.array(film.RIG["pivot"])
    car = (z - rail_origin[2]) / (1000 * S) - pivot[1] - film.OFFSET[1]
    dz = mechanism.guide_z(car) - mechanism.guide_z(0)
    depth = (rail_origin[1] - y) / (1000 * S) - film.OFFSET[2] - dz - pivot[2]
    pose(frame, depth=depth)
    c.location = film.OFFSET + [0, car, dz]
    for o in sc.objects:
        if o.name.startswith("Swash bearing"):
            o.rotation_quaternion = Quaternion((1, 0, 0), math.radians(-angle)) @ o.rotation_quaternion
    bpy.context.view_layer.update()
    print(which, "car", car, "dz", dz, "reach", depth, flush=True)
    return dict(
        source=frame,
        pitch_deg=angle,
        travel_mm=car * S * 1000,
        track_mm=dz * S * 1000,
        reach_mm=depth * S * 1000,
    )


def family(o):
    if o.name.startswith(("Twisted nylon", "Woven selvedge", "Edge cords")):
        return "belt"
    while o:
        if o.name.startswith("roller_"):
            return "wheel"
        if o.name.startswith("Swash bearing"):
            return "arm"
        if o.name == "carriage":
            return "car"
        o = o.parent
    return "track"


def geom(o, dg):
    ob = o.evaluated_get(dg)
    mesh = ob.to_mesh()
    mesh.calc_loop_triangles()
    v = np.empty(3 * len(mesh.vertices), dtype="f")
    f = np.empty(3 * len(mesh.loop_triangles), dtype="i")
    mesh.vertices.foreach_get("co", v)
    mesh.loop_triangles.foreach_get("vertices", f)
    m = np.array(ob.matrix_world) * 1000
    ob.to_mesh_clear()
    return ((v.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]).astype("f"), f.reshape(-1, 3))


def tree(v, f):
    return BVHTree.FromPolygons(v.tolist(), f.tolist(), all_triangles=True)


def check(sc, which, info, final):
    dg = bpy.context.evaluated_depsgraph_get()
    objs = [
        o
        for o in sc.objects
        if o.type in ["MESH", "CURVE"] and not o.name.startswith("Pierce tool") and not o.hide_render
    ]
    meshes = {o.name: geom(o, dg) for o in objs}
    groups = {o.name: family(o) for o in objs}
    names = list(meshes)
    lower = np.array([v.min(axis=0) for v, f in meshes.values()])
    upper = np.array([v.max(axis=0) for v, f in meshes.values()])
    trees = {}

    def bvh(n):
        if n not in trees:
            trees[n] = tree(*meshes[n])
        return trees[n]

    crowns = [n for n in names if "crown" in n]
    assert len(crowns) == 4
    ids = sorted(crowns, key=lambda n: (sc.objects[n].matrix_world.translation.x > 0, "Single" in n))
    info["centers_mm"] = []
    info["diameter_mm"] = []
    info["axial_width_mm"] = []
    for i, n in enumerate(ids):
        v, f = meshes[n]
        center = np.array(sc.objects[n].matrix_world.translation) * 1000
        axis = unit(np.array(sc.objects[n].matrix_world)[:3, 0])
        axial = (v - center) @ axis
        diam = 2 * np.max(np.linalg.norm(v - center - axial[:, None] * axis, axis=1))
        np.savez(CACHE / f"{which}{i}.npz", v=v, f=f)
        info["centers_mm"].append(center.tolist())
        info["diameter_mm"].append(float(diam))
        info["axial_width_mm"].append(float(np.ptp(axial)))
    info["gap_x_mm"] = [
        float(meshes[ids[i + 2]][0][:, 0].min() - meshes[ids[i]][0][:, 0].max()) for i in range(2)
    ]
    problems = []
    for n in names:
        if not (
            n in crowns or groups[n] == "belt" or n.startswith(("Swing pressing", "Bearing shoulder"))
        ):
            continue
        i = names.index(n)
        for j in np.flatnonzero(((upper >= lower[i]) & (lower <= upper[i])).all(axis=1)):
            m = names[j]
            if groups[n] == "belt" and groups[m] not in ("arm", "car", "wheel"):
                continue
            if n in crowns and sc.objects[m].parent == sc.objects[n].parent:
                continue
            if groups[n] == "arm" and groups[m] not in ("car", "track"):
                continue
            if bvh(n).overlap(bvh(m)):
                problems.append([n, m])
    print("internal", problems[:40], flush=True)
    info.update(internal=problems, objects=len(objs), triangles=sum(len(f) for v, f in meshes.values()))
    if final:
        hits = {}
        candidates = 0
        atlas = load()
        changes = np.load(CACHE / f"{which}_skin.npz")
        for elem, p in atlas.items():
            if elem in changes.files:
                v, f = changes[elem], changes[elem + "f"]
            else:
                v, f = p["v"], p["f"]
            potential = np.flatnonzero(((upper >= v.min(axis=0)) & (lower <= v.max(axis=0))).all(axis=1))
            if len(potential) == 0:
                continue
            candidates += len(potential)
            anatomy = tree(v, f)
            for j in potential:
                n = names[j]
                trace = anatomy.overlap(bvh(n))
                if trace:
                    hits[elem + " " + n] = len(trace)
        info.update(
            intersections=hits,
            atlas_count=len(atlas),
            aabb_pairs=len(atlas) * len(objs),
            bvh_pairs=candidates,
        )
        print("intersections", hits, flush=True)
    (OUT / f"{which}.json").write_text(json.dumps(info, indent=2))
    if final:
        assert not hits and not problems


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1 :]
    if args[0] in ["probe", "check"]:
        sc, pose, root = build()
        for key in poses:
            check(sc, key, place(sc, pose, key), args[0] == "check")


def plates(spp, scale, shots):
    start = time.perf_counter()
    sc, pose, root = build(True, spp, scale)
    sc.render.film_transparent = True
    sc.render.image_settings.color_mode = "RGBA"
    sc.render.use_persistent_data = True
    sc.render.image_settings.compression = 12
    sc.cycles.filter_width = 1.5
    sc.cycles.adaptive_threshold = 0.015
    sc.cycles.max_bounces = 4
    sc.view_settings.exposure = -0.92
    render.lights(sc, True, False)
    for l in list(sc.objects):
        if l.type == "LIGHT":
            l.location = Vector(rail_origin * 0.001) + root.rotation_euler.to_matrix() @ l.location
            l.rotation_euler = (
                root.rotation_euler.to_matrix() @ l.rotation_euler.to_matrix()
            ).to_euler()

    def light(title, where, target, sizex, sizey, power, rgb):
        render.light(
            title,
            np.array(where) / 0.43,
            np.array(target) / 0.43,
            sizex / 0.43,
            sizey / 0.43,
            power,
            rgb,
        )

    light("Cool softbox", [-495, -115, 1450], [0, 53, 1240], 260, 185, 1.49, (0.82, 0.9, 1))
    light("Silver edge", [135, 477, 1460], [0, 145, 1110], 58, 470, 2.2, (0.55, 0.71, 1))
    light("Bounce", [-310, 345, 995], [0, 87, 1150], 354, 67, 0.65, (0.67, 0.72, 1))
    light("Silicone strip", [105, -186, 1060], [0, 45, 1200], 70, 496, 0.55, (0.76, 0.87, 1))
    light("Rocker key", [-265, 318, 1420], [0, 70, 1200], 218, 55, 1.53, (0.82, 0.87, 1))
    light("Rear bank", [280, 367, 1090], [0, 55, 1170], 96, 295, 0.92, (0.68, 0.74, 1))
    light("Front reflections", [-426, 10, 1140], [0, 0, 1318], 260, 156, 0.55, (0.69, 0.77, 1))
    data = bpy.data.cameras.new("Lens")
    sc.camera = cam = render.link("Lens", data)
    cam.data.clip_start = 0.001
    cam.data.clip_end = 20
    cam.data.sensor_width = 36
    times = {}
    times["setup"] = time.perf_counter() - start
    for shot in shots:
        low = shot == "side_low"
        which = "low" if low else "high"
        place(sc, pose, which)
        eye, axes, width, dist = camera(shot)
        cam.location = eye * 0.001
        cam.rotation_euler = Matrix(axes.T).to_euler()
        data.lens = 36 * dist / width
        data.dof.use_dof = shot == "contact_macro"
        data.dof.aperture_fstop = 22
        data.dof.focus_distance = dist * 0.001
        for passname in ["all", "arm", "wheels"] if shot == "back" else ["all"]:
            for o in sc.objects:
                if (
                    o.type in ("MESH", "CURVE")
                    and not o.name.startswith("Pierce tool")
                    and not o.hide_render
                ):
                    o.visible_camera = (
                        passname == "all"
                        or (passname == "arm" and family(o) == "arm")
                        or family(o) == "wheel"
                        or o.name.startswith(
                            (
                                "Shoulder bushing",
                                "Steel through pin",
                                "Riveted flange",
                                "Peened centre",
                                "Stop washer",
                            )
                        )
                    )
                    if shot == "contact_macro":
                        parent = o
                        while parent and parent.name != "Right":
                            parent = parent.parent
                        if parent or family(o) in ("track", "belt"):
                            o.visible_camera = False
            sc.render.filepath = str(CACHE / (shot + "_" + passname + ".png"))
            bpy.context.view_layer.update()
            t = time.perf_counter()
            bpy.ops.render.render(write_still=True)
            elapsed = time.perf_counter() - t
            times[shot + "_" + passname] = elapsed
            print("timing", shot, passname, elapsed, flush=True)
    with (OUT / "plates.jsonl").open("a") as f:
        f.write(json.dumps(dict(spp=spp, scale=scale, seconds=times)) + "\n")


if __name__ == "__main__" and args[0] == "plates":
    plates(int(args[1]), int(args[2]), args[3:])
