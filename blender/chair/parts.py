"""Construction primitives in the calibrated product frame. 1 design unit ≈ 0.43 mm."""

import bpy, mathutils, random
from mathutils import Vector, Matrix, Quaternion
from math import *
from calibration import back, M, f, center, np, project, spline

S = 0.00043
V = Vector
pi2 = pi * 2
rand = random.Random(171)


def link(name, data, parent=None, pos=(0, 0, 0)):
    o = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    o.location = pos
    return o


def mesh(name, v, faces, m, parent, pos=(0, 0, 0), smooth=True, bev=0, sub=0):
    data = bpy.data.meshes.new(name)
    data.from_pydata(v, [], faces)
    data.update()
    if m:
        data.materials.append(m)
    if smooth:
        data.polygons.foreach_set("use_smooth", [True] * len(data.polygons))
    o = link(name, data, parent, pos)
    if bev:
        b = o.modifiers.new("Tool radius", "BEVEL")
        b.width = bev
        b.segments = 3
        b.harden_normals = True
        b.limit_method = "ANGLE"
        b.angle_limit = 0.42
        n = o.modifiers.new("Face weighted", "WEIGHTED_NORMAL")
        n.keep_sharp = True
    if sub:
        b = o.modifiers.new("Radius fairing", "SUBSURF")
        b.levels = b.render_levels = sub
    return o


def grid(name, rows, m, parent, wrap=False, close=False, flip=False, **kw):
    n, k = len(rows), len(rows[0])

    def quad(i, j):
        a, b = i * k, (i + 1) % n * k
        l = (j + 1) % k
        face = (a + j, a + l, b + l, b + j)
        return face[::-1] if flip else face

    faces = [quad(i, j) for i in range(n if close else n - 1) for j in range(k if wrap else k - 1)]
    return mesh(name, [p for row in rows for p in row], faces, m, parent, **kw)


def box(name, loc, size, m, par, bev=1):
    x, y, z = [s / 2 for s in size]
    v = [(i * x, j * y, k * z) for k in (-1, 1) for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]]
    return mesh(
        name,
        v,
        [(3, 2, 1, 0), (4, 5, 6, 7)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)],
        m,
        par,
        loc,
        False,
        bev,
    )


def plate(name, points, axis, d, w, m, par, bev=1):
    # cyclic axes, e.g. 0 = a stamped plate in YZ
    def p(a, b, c):
        return [(c, a, b), (b, c, a), (a, b, c)][axis]

    pts = list(points)
    if sum(a * y - b * x for (a, b), (x, y) in zip(pts, pts[1:] + pts[:1])) < 0:
        pts.reverse()
    n = len(pts)
    verts = [p(x, y, z) for z in (d - w / 2, d + w / 2) for x, y in pts]
    return mesh(
        name,
        verts,
        [tuple(range(n))[::-1], tuple(range(n, 2 * n))]
        + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)],
        m,
        par,
        smooth=False,
        bev=bev,
    )


def lathe(name, loc, profile, m, par, axis=0, N=72, sub=0, bev=0, close=True):
    rows = []
    for t, r in profile:
        row = []
        for i in range(N):
            a = 2 * pi * i / N
            h, k = r * cos(a), r * sin(a)
            row.append(((t, h, k), (k, t, h), (h, k, t))[axis])
        rows.append(row)
    return grid(name, rows, m, par, True, close, pos=loc, sub=sub, bev=bev)


def disc(name, p, r, l, m, par, axis=0, b=1, N=48):
    w = l / 2
    h = min(b, w * 0.96, r * 0.55)
    return lathe(
        name,
        p,
        [
            (-w, 0.01),
            (-w, r - h),
            (-w + 0.29 * h, r - 0.29 * h),
            (-w + h, r),
            (w - h, r),
            (w - 0.29 * h, r - 0.29 * h),
            (w, r - h),
            (w, 0.01),
        ],
        m,
        par,
        axis,
        N,
        close=False,
    )


def ring(name, p, r, t, m, par, axis=0, N=64):
    return lathe(
        name, p, [(t * sin(a * pi / 6), r + t * cos(a * pi / 6)) for a in range(12)], m, par, axis, N
    )


def paths(name, sets, r, m, par, cycle=False, bez=False, res=2):
    data = bpy.data.curves.new(name, "CURVE")
    data.dimensions = "3D"
    data.bevel_depth = r
    data.bevel_resolution = res
    data.resolution_u = 8
    data.use_fill_caps = True
    data.materials.append(m)
    for pts in sets:
        s = data.splines.new("BEZIER" if bez else "POLY")
        v = s.bezier_points if bez else s.points
        v.add(len(pts) - 1)
        for p, xyz in zip(v, pts):
            if bez:
                p.co = xyz
                p.handle_left_type = p.handle_right_type = "AUTO"
            else:
                p.co = (*xyz, 1)
        s.use_cyclic_u = cycle
    return link(name, data, par)


def pipe(name, pts, r, m, par, **kw):
    return paths(name, [pts], r, m, par, **kw)


def resample(a, step):
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1))]
    return np.array([np.interp(np.arange(0, l[-1], step), l, x) for x in a.T]).T


def color(h):
    return tuple(((int(h[i : i + 2], 16) / 255 + 0.055) / 1.055) ** 2.4 for i in range(0, 6, 2)) + (1.0,)


def material(name, h, rough, metal=0, coat=0, grain=None, mould=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    tree = m.node_tree
    n = tree.nodes.new

    def setval(sock, x):
        if isinstance(x, bpy.types.NodeSocket):
            tree.links.new(x, sock)
        else:
            sock.default_value = x

    def node(typ, inputs, output=0, **attrs):
        a = n("ShaderNode" + typ)
        for k, v in attrs.items():
            setattr(a, k, v)
        for k, v in inputs.items():
            setval(a.inputs[k], v)
        return a.outputs[output]

    def op(op, a, b):
        return node("Math", {0: a, 1: b}, operation=op)

    def times(a, b):
        return op("MULTIPLY", a, b)

    def add(a, b):
        return op("ADD", a, b)

    def vec(a, sc):
        return node("VectorMath", {0: a, 1: sc}, operation="MULTIPLY")

    def noise(a, sc, d=3):
        return node("TexNoise", {"Vector": a, "Scale": sc, "Detail": d, "Roughness": 0.68})

    bs = tree.nodes.get("Principled BSDF")

    def put(k, x):
        setval(bs.inputs[k], x)

    put("Base Color", color(h))
    put("Metallic", metal)
    put("Roughness", rough)
    put("Coat Weight", coat)
    put("Coat Roughness", max(0.11, rough * 0.7))
    if not grain:
        return m
    obj = node("TexCoord", {}, "Object")
    dry = noise(obj, 0.034)
    speck = noise(obj, 1.48, 2)
    height = speck
    power = 0.22
    depth = 0.00007
    var = 0.13
    if grain in ("belt", "fabric"):
        v = node("SeparateXYZ", {0: obj})
        u = node("SeparateXYZ", {0: obj}, 1)
        pitch = 2.1 if grain == "belt" else 6.3
        warp = op("SINE", times(pitch, add(v, times(u, 0.27))), 0.0)
        weft = op("SINE", times(pitch * 1.3, add(u, times(v, -0.27))), 0.0)
        height = add(times(0.45, times(warp, weft)), add(times(0.25, weft), times(0.8, speck)))
        power = 0.84
        depth = 0.00028
        put("Sheen Weight", 0.13 if grain == "fabric" else 0.034)
        put("Sheen Roughness", 0.68)
        var = 0.65
        if grain == "belt":
            # Smoother distant response, coarse two-over-two twill in close shots.
            distance = node("CameraData", {}, "View Distance")
            fade = node(
                "MapRange",
                {"Value": distance, "From Min": 0.43, "From Max": 1.26, "To Min": 1.0, "To Max": 0.48},
            )
            warp = op("SINE", times(1.23, add(v, times(u, -0.14))), 0.0)
            pick = op("SINE", times(1.44, add(u, times(v, 0.16))), 0.0)
            diagonal = op("SINE", times(1.05, add(u, times(v, 0.58))), 0.0)
            height = add(
                0.5, times(fade, add(times(warp, 0.39), times(pick, add(0.27, times(0.64, warp)))))
            )
            height = add(height, times(0.105, diagonal))
            power = 0.62
            depth = 0.000185
            var = 1.86
            put("Specular IOR Level", 0.32)
    if grain == "leather":
        cells = node(
            "TexVoronoi", {"Vector": vec(obj, (0.75, 1.0, 0.85)), "Scale": 0.75}, feature="DISTANCE_TO_EDGE"
        )
        height = add(times(0.55, cells), times(0.7, speck))
        power = 0.75
        depth = 0.00032
        var = 0.28
    if grain in ("rubber", "paint", "steel"):
        streak = noise(vec(obj, (0.036, 1.42, 1.42)), 0.95, 2)
        cuts = op("MAXIMUM", 0.0, add(streak, -0.61))
        height = add(times(cuts, 2), times(speck, 0.48))
        power = 0.38 if grain == "rubber" else 0.26
        depth = 0.00015 if grain == "rubber" else 0.00016
        var = 0.14
        if grain == "rubber":
            power = 0.14
            depth = 0.000076
            put("Coat Roughness", add(0.109,times(0.119, noise(obj,0.049,2))))
            # Non-periodic roller-fixed gloss, low contrast casting variation.
            put("Coat Weight", times(coat,add(0.44,times(1.12,noise(obj,0.026,2)))))
            put("Subsurface Weight", 0.125)
            put("Subsurface Scale", 0.00136)
            put("Subsurface Radius", (0.7, 0.35, 1.0))
    roughness = add(rough, add(times(0.165, add(dry, -0.5)), times(0.095, add(speck, -0.5))))
    if name=="Rolled flange":
        x = node("SeparateXYZ", {0:obj})
        polish = node("MapRange", {"Value":x, "From Min": 80., "From Max": 90., "To Min": 0., "To Max": 1.})
        put("Coat Weight", times(coat,polish))
        put("Metallic", times(metal,polish))
        put("Specular IOR Level", add(.009,times(.37,polish)))
    if name == "Electrocoated pier":
        # The turned-under flange has a satin e-coat. Glossier above the bend.
        y = node("SeparateXYZ", {0: obj}, 1)
        mask = node("MapRange", {"Value": y, "From Min": -22., "From Max": 19., "To Min": 0., "To Max": 1.})
        x = node("SeparateXYZ", {0: obj})
        fold = node("MapRange", {"Value":x, "From Min": 67., "From Max": 83., "To Min": 0., "To Max": 1.})
        mask = op("MAXIMUM",mask,times(.77,fold))
        put("Specular IOR Level", add(.005,times(.40,mask)))
        put("Coat Weight", times(coat,mask))
    if mould:
        # The split plane of a two-piece mould intersects the revolving
        # crowns in two opposite, fine flash lines. Object space is fixed
        # to the axle. Only micro-normal and gloss change, never the profile.
        y = node("SeparateXYZ", {0: obj}, 1)
        z = node("SeparateXYZ", {0: obj}, 2)
        d = add(add(times(y, 0.93), times(z, 0.368)), times(add(dry, -0.5), 0.64))
        seam = op("EXPONENT", times(-2.9, times(d, d)), 0.)
        # Irregular satin and polished areas on the two mould halves.
        haze = noise(vec(obj, (0.012, 0.053, 0.053)), 1.0, 2)
        satin = node("MapRange", {"Value": haze, "From Min": 0.30, "From Max": 0.70,
                                  "To Min": -1., "To Max": 1.})
        roughness = add(roughness, add(times(0.118, satin), times(seam, 0.17)))
        put("Coat Roughness", add(0.188, add(times(0.115, satin), times(seam, 0.21))))
        put("Coat Weight", add(coat, times(-0.205, satin)))
    put("Roughness", roughness)
    val = add(1 - var * 0.5, times(var, height))
    if grain in ("leather", "fabric"):
        # Fine mottling over low-frequency changes in dye uptake.
        yarn = noise(vec(obj, (0.61, 1.0, 0.77)), 0.005, 4)
        val = times(val, add(0.82, times(yarn, 0.36)))
        val = times(val, add(0.89, times(dry, 0.22)))
    if grain == "leather":
        u = node("SeparateXYZ", {0: obj}, 1)
        shade = node(
            "MapRange", {"Value": u, "From Min": -385.0, "From Max": 286.0, "To Min": 0.67, "To Max": 1.07}
        )
        val = times(val, shade)
        put("Specular IOR Level", times(shade, 0.39))
    if name == "Rolled flange":
        val = times(val, add(.38,times(.62,polish)))
    put("Base Color", node("VectorMath", {0: color(h)[:3], "Scale": val}, operation="SCALE"))
    normal = node("Bump", {"Height": height, "Strength": power, "Distance": depth})
    if mould:
        normal = node("Bump", {"Height": haze, "Strength": 0.70, "Distance": 0.000114,
                               "Normal": normal})
        normal = node("Bump", {"Height": seam, "Strength": 0.74, "Distance": 0.000075,
                               "Normal": normal})
        put("Coat Normal", normal)
    put("Normal", normal)
    return m


def materials(mould=False):
    return dict(
        pu=material("Cast lilac polyurethane", "9542D9", 0.268, 0, 0.295, "rubber", mould=mould),
        core=material("Pale POM", "D1D4DE", 0.38, 0.08, 0.14, "paint"),
        steel=material("Machined stainless", "B9C0C8", 0.27, 0.84, 0.12, "steel"),
        edge=material("Bright zinc", "E0E5EB", 0.21, 0.89, 0.2, "steel"),
        gun=material("Burnished shaft", "686C70", 0.29, 0.72, 0.09, "steel"),
        enamel=material("Black powder coat", "121414", 0.173, 0.56, 0.48, "paint"),
        knuckle=material("Knuckle • satin black", "111214", 0.26, 0.63, 0.15, "paint"),
        pan=material("Stamping", "17191D", 0.209, 0.62, 0.27, "paint"),
        lacquer=material("Wet black e-coat", "111314", 0.206, 0.34, 0.43, "paint"),
        rim=material("Die cut edge", "727478", 0.305, 0.73, 0.13, "steel"),
        carbon=material("Motor black", "1A1B1C", 0.24, 0.44, 0.31, "paint"),
        zinc=material("Spun zinc", "4E5050", 0.365, 0.8, 0.055, "steel"),
        case=material("Moulded ABS", "0F1012", 0.32, 0.28, 0.105, "paint"),
        dark=material("Gasket", "08090B", 0.55),
        belt=material("Woven strap", "212225", 0.69, 0, 0, "belt"),
        cord=material("Loom", "12131A", 0.48),
        red=material("Signal red", "781328", 0.42),
        blue=material("Cobalt", "133476", 0.4),
        pur=material("Violet", "53368C", 0.36),
        green=material("Solder mask", "105245", 0.36),
        cloth=material("Woven lilac grey", "AEA9B2", 0.79, 0, 0, "fabric"),
        wall=material("Backed fabric", "88818D", 0.69, 0, 0, "fabric"),
        tape=material("Zip tape", "948E99", 0.68, 0, 0, "fabric"),
        teeth=material("Nylon teeth", "AFA9B2", 0.58, 0.01, 0.035),
        thread=material("Lockstitch", "D3CBD4", 0.62),
        seam=material("Seam shadow", "686672", 0.61),
        hide=material("Blue grey leather", "697177", 0.635, 0, 0.008, "leather"),
        shade_leather=material("Port cushion • slate", "5C6369", 0.657, 0, 0.012, "leather"),
        light_leather=material("Right cushion • pearl grey", "808990", 0.61, 0, 0.018, "leather"),
        facing_leather=material("Right facing • pale grey", "A0A8AE", 0.62, 0, 0.03, "leather"),
        liner=material("Olive binding", "424134", 0.74, 0, 0, "fabric"),
        welt=material("Piping", "7F888E", 0.55, 0, 0.025, "leather"),
        base=material("Shadow leather", "646A70", 0.58, 0, 0, "leather"),
        shell=material("Ivory ABS", "F8F4E9", 0.205, 0.02, 0.5),
        trim=material("Cool nickel", "A3A6AD", 0.3, 0.56, 0.28),
        grille=material("Anodised insert", "55585C", 0.38, 0.52, 0.14, "steel"),
    )
