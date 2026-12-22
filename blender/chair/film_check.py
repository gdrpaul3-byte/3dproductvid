"""Validate actual evaluated geometry at film poses; no images are rendered."""

import json
import sys
import time
from pathlib import Path

from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import numpy as np
from mathutils.bvhtree import BVHTree

from film import CUTS, OUT, S, apply_pose, build, plan
from surface_contacts import contact

contacts = {}


def fixed_points(objects, dg):
    """Pick actual vertices close to nominated screen locations on stationary parts."""
    view = plan(90)
    picks = {}
    for name, part, target in [
        ("left_pad", "Port bladder", (144, 237)),
        ("right_leather", "Starboard bladder", (826, 231)),
        ("zipper", "Zip •", (367, 302)),
        ("frame", "Formed rail", (395, 182)),
        ("web", "Twisted nylon", (541, 303)),
        ("cloth", "Tailored cover", (305, 370)),
    ]:
        candidates = []
        for obj, g in objects:
            if g or not obj.name.startswith(part):
                continue
            ev = obj.evaluated_get(dg)
            co = np.empty(len(ev.data.vertices) * 3, np.float32)
            ev.data.vertices.foreach_get("co", co)
            mat = np.array(ev.matrix_world)
            world = co.reshape(-1, 3) @ mat[:3, :3].T + mat[:3, 3]
            local = (world - view.eye) @ view.basis.T
            screen = (
                local[:, :2]
                * [1, -1]
                * (960 * view.distance / view.width)
                / -local[:, 2:]
                + [480, 270]
                + view.shift / 2
            )
            error = np.linalg.norm(screen - target, axis=1)
            j = int(np.argmin(error))
            candidates.append((error[j], ev.name, j, world[j].tolist()))
        _, part_name, j, world = min(candidates)
        picks[name] = {"object": part_name, "vertex": j, "world": world}
    return picks


def check(stage, first, last):
    sc, pose = build(stage, check=True)
    ticks = set(range(first, last))
    ticks.update(i for t in CUTS for i in (t - 1, t) if first <= i < last)
    ticks.update([first, last - 1])
    if "--probe" in sys.argv:
        ticks = {
            i for i in ticks if i % 5 == 0 and (plan(i).shot in (2, 3, 4, 5, 6, 7))
        } | {
            first,
            last - 1,
        }

    apply_pose(sc, pose, plan(first), True)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    objects = []
    groups = [sc.objects["Film"], sc.objects["carriage"]]
    for o in sc.objects:
        if o.name.startswith(
            ("Swash bearing", "roller_upper", "roller_lower", "Piston")
        ):
            groups.append(o)
    for o in sc.objects:
        if o.type not in ("CURVE", "MESH") or o.name.startswith("Pierce tool"):
            continue
        p = o.parent
        while p and p not in groups:
            p = p.parent
        assert p is not None
        objects.append((o, groups.index(p)))
    idx = np.array([g for o, g in objects])
    names = [o.name for o, g in objects]
    body = [i for i, (o, g) in enumerate(objects) if "crown" in o.name]
    body.sort(
        key=lambda i: (
            objects[i][0].matrix_world.translation.x > 0,
            "Single" in names[i],
        )
    )
    assert len(body) == 4
    arms = [
        i
        for i, n in enumerate(names)
        if n.startswith(("Swing pressing", "Bearing shoulder"))
    ]
    assert len(arms) == 4
    landmarks = fixed_points(objects, dg) if stage == "lid" else {}
    steady = {
        v["object"]: np.array(sc.objects[v["object"]].matrix_world)
        for v in landmarks.values()
    }
    reference_shape = {}
    max_stretch = max_local = max_fixed = 0.0

    # Also include the stationary carriage shield, leads and both idlers in the
    # arm sweep. The bearing and its own journal are a common assembly.
    def ancestors(o):
        while o.parent:
            o = o.parent
            yield o

    fixed = np.array(
        [
            g == 0
            or n.startswith(
                (
                    "Sliding barrel",
                    "Ground Z rod",
                    "Trunnion cross pin",
                    "Ram locknut",
                    "Guide eye",
                    "Z guide bush",
                    "Fixed carriage shield",
                    "Port carriage shield",
                    "Fold return",
                    "Return flange",
                    "Nylon idler",
                    "Gearbox return",
                    "Top return",
                    "Service loop",
                    "Wire sleeve",
                    "Spindle collar",
                    "Pier lip",
                    "Reducer bridge",
                    "Output housing",
                    "Reducer bell",
                    "Stirrup",
                    "Motor saddle",
                    "Rising link",
                    "Bearing clamp",
                    "Bogey",
                    "Wire terminal",
                    "Return lead",
                )
            )
            or (
                any(h.name.startswith("Fixed pier web") for h in ancestors(o))
                and not n.startswith("Pierce tool")
            )
            for (o, g), n in zip(objects, names)
        ]
    )
    web = [
        k
        for k, n in enumerate(names)
        if n.startswith(("Twisted nylon", "Woven selvedge", "Edge cords"))
    ]
    cloth = [
        k
        for k, n in enumerate(names)
        if n.startswith(
            (
                "Facing",
                "Head surround",
                "Head rail liner",
                "Tailored cover",
                "Woven zipper tape",
                "Zip •",
                "Translucent backrest",
                "Coil base",
            )
        )
    ]
    pins = []
    for k in body:
        seat = objects[k][0].parent.parent
        pins.append(
            next(p for p in seat.children if p.name.startswith("Steel through pin"))
        )
    # These are rigid objects. Cache the evaluated vertices and triangle indices
    # in their first world pose and transform them only with the owning rigid group.
    ref = np.array([g.matrix_world for g in groups])
    inv = np.linalg.inv(ref)
    bounds = []
    for o, _ in objects:
        ev = o.evaluated_get(dg)
        bb = np.array([list(ev.matrix_world @ Vector(c)) for c in ev.bound_box])
        bounds.append([bb.min(axis=0), bb.max(axis=0)])
    lo, hi = np.transpose(bounds, (1, 0, 2))
    half = (hi - lo) * 0.5
    centers = (hi + lo) * 0.5
    local = {}
    cache = {}
    rows = []
    start = time.perf_counter()
    seen = {}
    max_axis = max_ctr = 0.0
    min_gap = 10000.0
    for i in sorted(ticks):
        p = plan(i)
        apply_pose(sc, pose, p, True)
        bpy.context.view_layer.update()
        # Independent of the rigid BVH cache: compare fully evaluated, local
        # mesh buffers on every pose. A^T A is invariant under world rotation
        # even with the constant mould scale and mirrored left/right roots.
        for k in body + arms:
            ob = objects[k][0].evaluated_get(dg)
            linear = np.array(ob.matrix_world)[:3, :3]
            gram = linear.T @ linear
            coord = np.empty(len(ob.data.vertices) * 3, dtype=np.float32)
            ob.data.vertices.foreach_get("co", coord)
            ref_gram, ref_co = reference_shape.setdefault(k, (gram, coord))
            assert coord.shape == ref_co.shape
            max_local = max(max_local, float(np.max(np.abs(coord - ref_co))))
            max_stretch = max(max_stretch, float(np.max(np.abs(gram - ref_gram))))
        for name, m in steady.items():
            max_fixed = max(
                max_fixed,
                float(np.max(np.abs(np.array(sc.objects[name].matrix_world) - m))),
            )
        group_mat = np.array([g.matrix_world for g in groups]) @ inv
        R = group_mat[:, :3, :3]
        T = group_mat[:, :3, 3]
        c = np.einsum("nij,nj->ni", R[idx], centers) + T[idx]
        h = np.einsum("nij,nj->ni", np.abs(R[idx]), half)
        # Conservative camera plane clearance of all evaluated bounding boxes.
        closest = np.min((p.eye - c) @ p.basis[2] - h @ np.abs(p.basis[2]))
        min_gap = min(min_gap, closest)

        def tree(k, group_mat=group_mat, R=R, T=T):
            g = idx[k]
            transform = group_mat[g]
            if k in cache and np.array_equal(cache[k][0], transform):
                return cache[k][1]
            if k not in local:
                ev = objects[k][0].evaluated_get(dg)
                mesh = ev.to_mesh()
                mesh.calc_loop_triangles()
                v = np.empty(len(mesh.vertices) * 3, dtype=np.float32)
                mesh.vertices.foreach_get("co", v)
                tris = np.empty(len(mesh.loop_triangles) * 3, dtype=np.int32)
                mesh.loop_triangles.foreach_get("vertices", tris)
                mat = np.array(ev.matrix_world)
                local[k] = (
                    (v.reshape(-1, 3) @ mat[:3, :3].T + mat[:3, 3] - T[g])
                    @ np.linalg.inv(R[g]).T,
                    tris.reshape(-1, 3).tolist(),
                )
                ev.to_mesh_clear()
            v, polys = local[k]
            bvh = BVHTree.FromPolygons(
                (v @ R[g].T + T[g]).tolist(), polys, all_triangles=True
            )
            cache[k] = (transform.copy(), bvh)
            return bvh

        target = contact(p, body, objects, tree, c, h)
        if target:
            contacts[i] = target
            if target["blocked"]:
                print("OCCLUDED", i, target["blocked"], flush=True)
        signature = group_mat.round(7).tobytes()
        if signature not in seen:
            overlaps = []
            for k in body:
                candidates = np.where(
                    np.all(np.abs(c - c[k]) <= h + h[k] + 0.03, axis=1)
                    & (idx != idx[k])
                )[0]
                a = tree(k)
                for j in candidates:
                    if a.overlap(tree(j)):
                        overlaps.append([names[k], names[j]])
            # Arm plates must stay out of the stationary strap, zipper,
            # fabric and rails. Mating bosses within each joint are intentional.
            for k in arms:
                for j in np.where(
                    np.all(np.abs(c - c[k]) <= h + h[k] + 0.03, axis=1) & fixed
                )[0]:
                    if tree(k).overlap(tree(j)):
                        overlaps.append([names[k], names[j]])
            if stage == "depth":
                for k, name in enumerate(names):
                    if name.startswith(
                        (
                            "Ground Z rod",
                            "Sliding barrel",
                            "Ram locknut",
                            "Guide eye",
                            "Trunnion cross pin",
                            "Z guide bush",
                            "Guide foot",
                        )
                    ):
                        for j in np.where(
                            np.all(np.abs(c - c[k]) <= h + h[k] + 0.03, axis=1)
                        )[0]:
                            if names[j].startswith(
                                (
                                    "Formed rail",
                                    "Rack tooth",
                                    "Slide shoe",
                                    "Nylon idler",
                                    "Keeper plate",
                                )
                            ) and tree(k).overlap(tree(j)):
                                overlaps.append([name, names[j]])
            if not seen:
                for k in web:
                    for j in cloth:
                        if tree(k).overlap(tree(j)):
                            overlaps.append([names[k], names[j]])
            # Include the web across the entire mechanism, not just roller contacts.
            for k in web:
                for j in np.where(
                    np.all(np.abs(c - c[k]) <= h + h[k] + 0.03, axis=1) & (idx != 0)
                )[0]:
                    if tree(k).overlap(tree(j)):
                        overlaps.append([names[k], names[j]])
            seen[signature] = overlaps
        collisions = seen[signature]
        for k, pin, anchor in zip(body, pins, p.anchors):
            wheel = np.array(objects[k][0].matrix_world)
            pole = np.array(pin.matrix_world)
            axis = pole[:3, 0] / np.linalg.norm(pole[:3, 0])
            cross = np.linalg.norm(np.cross(wheel[:3, 3] - pole[:3, 3], axis))
            tilt = np.linalg.norm(np.cross(wheel[:3, 0], axis))
            assert tilt < 0.00001 and abs((wheel[:3, 3] - pole[:3, 3]) @ axis) < 35
            max_ctr = max(max_ctr, np.linalg.norm(anchor - wheel[:3, 3]))
            max_axis = max(max_axis, cross)
        if collisions:
            print("OVERLAP", stage, i, collisions, flush=True)
        rows.append(
            {"frame": i, "overlaps": collisions, "near_mm": round(closest * 0.43, 2)}
        )
        if len(rows) % 40 == 0:
            print(
                stage,
                "frames",
                len(rows),
                "unique poses",
                len(seen),
                "elapsed",
                round(time.perf_counter() - start, 1),
                flush=True,
            )
    summary = {
        "rigid_parts": [names[k] for k in body + arms],
        "max_gram_change": max_stretch,
        "max_vertex_delta_mm": max_local * 0.43,
        "max_static_matrix_delta": max_fixed,
        "stage": stage,
        "tests": len(rows),
        "poses": len(seen),
        "intersections": sum(bool(r["overlaps"]) for r in rows),
        "pin_offset_mm": float(max_axis * 0.43),
        "center_error_mm": float(max_ctr * 0.43),
        "camera_clearance_mm": float(min_gap * 0.43),
    }
    print(summary, flush=True)
    assert max_ctr < 0.005 and max_axis < 0.005 and min_gap * S > 0.002
    assert max_stretch < 1e-5 and max_local < 1e-5 and max_fixed == 0
    return {"summary": summary, "frames": rows, "landmarks": landmarks}


if __name__ == "__main__":
    data = [
        check("lid", 0, CUTS[4]),
        check("depth", CUTS[4], CUTS[7]),
        check("close", CUTS[7], 900),
    ]
    frames = sorted({r["frame"] for d in data for r in d["frames"]})
    tag = "probe" if "--probe" in sys.argv else "contacts"
    (OUT / f"film_r7_{tag}.json").write_text(json.dumps(contacts, indent=1))
    if "--probe" in sys.argv:
        print("Probe done", len(frames))
        sys.exit(0)
    assert (
        len(frames) == 900
        and max(np.diff(frames)) == 1
        and frames[0] == 0
        and frames[-1] == 899
    )
    (OUT / "film_r7_clearance.json").write_text(
        json.dumps(
            {"unique_frames": len(frames), "scenes": data}, ensure_ascii=False, indent=1
        )
    )
    assert not any(d["summary"]["intersections"] for d in data)
    assert len(contacts) == 545 and all(
        not q["blocked"] and q["surface_mm"] < 0.001 for q in contacts.values()
    )
    print("PASS", len(frames), "timeline frames")
