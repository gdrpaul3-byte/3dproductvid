"""Upholstery lofts. The control stations are surveyed in the matching camera,
then unprojected onto shaped 3-D surfaces before adding piping and stitches."""

from parts import *


def lift(a):
    a = np.asarray(a)
    d = np.stack((a[..., 0] - center[0], center[1] - a[..., 1], np.full(a.shape[:-1], -f)), axis=-1) @ M
    p = M[2] * f
    return p + d * ((a[..., 2:3] - p[2]) / d[..., 2:3])


def line(name, pts, r, m, par, cyc=False, interp=True):
    pipe(name, lift(spline(pts, 8, cyc) if interp else np.array(pts)), r, m, par, cycle=cyc)


def sew(points, par, m, step=7, r=0.62):
    a = resample(points, step)
    paths(
        "Needle runs",
        [[p, p * 0.51 + q * 0.49 + [0, 0, 0.65], p * 0.23 + q * 0.77] for p, q in zip(a, a[1:])],
        r,
        m,
        par,
        res=1,
    )


def zipper(v, side, par, m, step=5.4):
    a = resample(v, step)
    t = np.gradient(a, axis=0)
    vertices = []
    faces = []
    for p, x in zip(a, t):
        x = x / np.linalg.norm(x)
        y = np.cross((0, 0, side), x)
        y /= np.linalg.norm(y)
        z = np.cross(x, y) * side
        # individual injection moulded teeth with flared tip
        profile = [
            (-2.73, -2.9),
            (2.73, -2.9),
            (2.73, 1.3),
            (1.67, 2.25),
            (1.67, 3.53),
            (2.42, 4.3),
            (2.42, 5.4),
            (1.4, 6.2),
            (-1.4, 6.2),
            (-2.42, 5.4),
            (-2.42, 4.3),
            (-1.67, 3.53),
            (-1.67, 2.25),
            (-2.73, 1.3),
        ]
        off = len(vertices)
        k = len(profile)
        for d in (-1.1, 1.57):
            vertices.extend([p + x * i * 0.74 + y * (j * 0.86 + 1.26) + z * d for i, j in profile])
        faces.extend([tuple(range(off + k - 1, off - 1, -1)), tuple(range(off + k, off + 2 * k))])
        faces.extend([(off + i, off + (i + 1) % k, off + (i + 1) % k + k, off + i + k) for i in range(k)])
    if side < 0:
        faces = [f[::-1] for f in faces]
    mesh("Zip • moulded chain", vertices, faces, m, par, smooth=False, bev=0.54)


def wrinkle(a):
    u, v = a[..., 0], a[..., 1]
    h = (
        2.7 * np.sin(u * 0.033 + v * 0.021)
        + 2 * np.sin(v * 0.064 - u * 0.009)
        + 1.7 * np.cos(v * 0.017 + u * 0.05)
    )
    for x, y, angle, length, width, amp in folds:
        dx, dy = u - x, v - y
        p = dx * cos(angle) + dy * sin(angle)
        q = dx * sin(angle) - dy * cos(angle) + 0.0012 * p * p
        h += (
            amp
            * np.exp(-((p / length) ** 2))
            * (np.exp(-((q / width) ** 2)) - 0.48 * np.exp(-(((q + width * 1.44) / (width * 1.32)) ** 2)))
        )
    return h


folds = [
    (937, 243, -0.09, 78, 7, -10),
    (771, 427, 0.17, 72, 26, -17),
    (673, 763, 0.10, 65, 36, 19),
    (947, 232, 0.27, 62, 6, -9),
    (988, 210, 0.72, 37, 5, -14),
    (888, 286, -0.28, 47, 6, -8),
    (1053, 214, 0.14, 85, 17, -8),
    (1330, 248, -0.31, 88, 10, -14),
    (1505, 143, -1.29, 83, 8, -9),
    (1541, 115, -1.4, 68, 7, -7),
    (1365, 266, 0.47, 39, 8, 9),
    (766, 657, 0.35, 56, 8, -7),
    (682, 722, 0.24, 99, 33, -27),
    (609, 856, 0.24, 147, 31, -30),
    (704, 907, -0.46, 72, 14, 17),
    (661, 978, -0.78, 49, 10, -9),
    (622, 573, 0.19, 88, 30, 22),
    (651, 620, 0.18, 78, 23, -18),
    (1091, 200, 0.015, 109, 29, -11),
    (1412, 208, -0.29, 135, 33, -27),
    (816, 538, -0.53, 35, 9, -6),
    (1258, 132, 0.5, 64, 21, -13),
    (1283, 112, 0.35, 35, 9, -8),
]


def cover(par, xray=False):
    inn = [
        (566, 1270, -75),
        (662, 1049, -74),
        (730, 892, -69),
        (781, 711, -65),
        (838, 511, -55),
        (873, 370, -50),
        (896, 302, -44),
        (949, 250, -39),
        (999, 241, -38),
        (1110, 246, -33),
        (1233, 258, -35),
        (1309, 276, -38),
        (1359, 294, -48),
        (1390, 289, -49),
        (1439, 314, -56),
        (1442, 399, -62),
        (1396, 598, -67),
        (1324, 864, -74),
        (1243, 1080, -80),
        (1174, 1280, -92),
    ]
    ext = [
        (282, 1270, -55),
        (415, 1060, -57),
        (500, 920, -48),
        (588, 681, -33),
        (654, 475, -21),
        (694, 332, -8),
        (738, 160, 1),
        (800, 43, 6),
        (877, 19, 29),
        (1088, 23, 32),
        (1320, 38, 33),
        (1500, 56, 29),
        (1631, 72, 12),
        (1733, 91, 40),
        (1761, 127, 42),
        (1674, 416, 9),
        (1599, 636, -2),
        (1554, 897, -22),
        (1507, 1100, -40),
        (1471, 1280, -47),
    ]
    inside = spline(inn, 14)
    outside = spline(ext, 14)

    x, y = inside[:, :2].T.copy()
    inside[:, 0] += (
        1.65 * np.sin(0.046 * y) + 1.53 * np.sin(0.079 * y + 1.9) + 3.6 * np.sin(0.024 * y)
    ) * np.clip((y - 318) / 174, 0, 1)
    inside[:, 1] += (2.38 * np.sin(0.029 * x) + 1.24 * np.cos(0.076 * x)) * np.clip((346 - y) / 72, 0, 1)
    x, y = outside[:, :2].T.copy()
    outside[:, 1] += (
        1.9 * np.sin(0.047 * x) + 1.1 * np.cos(0.086 * x) + 3.4 * np.cos(0.023 * x)
    ) * np.clip((136 - y) / 73, 0, 1)
    if xray:
        # Closing the cover pulls up the loose top seam. Fit the same paired
        # rails and the return flange to these stations, in the same 3D space.
        edge3 = lift(inside)
        edge3[:, 0] *= 1.125
        edge3[:, 1] += 95 * (0.5 + 0.5 * np.tanh((edge3[:, 1] - 188) / 116))
        edge3[:, 2] += 27 + 23 * np.tanh(edge3[:, 1] / 220)
        inside = np.array([(*project(p), p[2]) for p in edge3])

    def level(t):
        a = inside * (1 - t) + outside * t
        a[:, 2] += (
            wrinkle(a) * (0.30 + 0.49 * sin(pi * t))
            + 21 * sin(pi * t) ** 0.87
            - 0.9 * exp(-(((t - 0.064) / 0.024) ** 2))
        )
        return a

    surface = grid(
        "Tailored cover", lift(np.stack([level(t) for t in np.linspace(0, 1, 97)])), cloth, par, flip=True
    )
    surface.modifiers.new("Scrim", "SOLIDIFY").thickness = 3
    edge = level(0)
    # return folds inside opening
    under = edge.copy()
    under[:, :2] -= (outside - inside)[:, :2] * np.interp(
        np.arange(len(edge)), [0, 66, 88, 105, 160, 185, 266], [0.22, 0.22, 0.16, 0.021, 0.019, 0.09, 0.1]
    )[:, None]
    under[:, 2] -= 218
    # The concealed return is relieved around the belt. The 15-unit turned
    # edge and all visible zipper points stay in place. Beyond the throat
    # the internal flap stops before reaching the web instead of running
    # across it, both on the loose and the tensioned opening.
    throat = lift(edge)
    tunnel = np.clip((126 - np.abs(throat[:, 0] - 55)) / 30,0,1) * np.clip((throat[:, 1]-220)/60,0,1)
    under = under * (1-tunnel[:,None]) + (edge-[0,0,18])*tunnel[:,None]
    grid("Facing", lift(np.stack([edge, edge + [0, 0, -15], under])), wall, par)
    if not xray:
        # Visible strip of backing on the underside of the left-hand return.
        binding = under[:63].copy()
        binding[:, 0] -= 9
        grid(
            "Backing seam",
            lift(np.stack([binding + v for v in ([-16, 0, -22], [-5, 0, 7], [11, 0, 1], [14, 0, -52])])),
            liner,
            par,
            sub=1,
        )
    grid(
        "Woven zipper tape",
        lift(np.stack([level(t) + [0, 0, 4.5] for t in np.linspace(0.001, 0.048, 9)])),
        tape,
        par,
    )
    v = lift(edge + [0, 0, 13])
    pipe("Coil base", v, 2.28, tape, par)
    zipper(v, -1, par, teeth)
    for d in [0.056, 0.078]:
        v = lift(level(d) + [0, 0, 6])
        pipe("Pinched seam", v, 0.95, seam, par)
        sew(v + [0, 0, 1.27], par, tape, 6.5, 0.65)
    line("Outer binding", level(1)[70:] + [0, 0, 34], 6, tape, par, interp=False)
    line("Return seam", level(0.979)[165:] + [0, 0, 16], 2.6, seam, par, interp=False)
    sew(lift(level(0.96)[168:] + [0, 0, 14]), par, thread, 6.9, 0.92)
    line("Shadow seam", level(1) + [0, 0, -1], 9, wall, par, interp=False)
    out = level(1)
    line("Outer zip tape", out[:71] + [0, 0, 44], 7, case, par, interp=False)
    zipper(lift(out[:70] + [0, 0, 52]), 1, par, gun)
    zipper(lift(out[113:168] + [0, 0, 47]), 1, par, teeth)
    for idx, angle, m in [(63, -0.33, case), (168, -1.89, trim)]:
        o = link("Zip slider", None, par, lift(out[idx] + [0, 0, 48]))
        o.rotation_euler.z = angle
        box("Slider", (0, 0, 0), (18, 32, 10), m, o, 4)
        box("Pull arch", (0, 0, 6), (7, 19, 8), m, o, 2.5)
        for s in [-1, 1]:
            box("Pull", (s * 4, -25, 10), (3.6, 48, 3.7), m, o, 1.4)
        for y in [-46, -35, -7]:
            box("Tab end", (0, y, 10), (10, 4, 3.5), m, o, 1.4)
    dart = np.array([level(t)[70] for t in np.linspace(0.09, 0.99, 75)])
    line("Panel joint", dart + [0, 0, 4], 1.35, seam, par, interp=False)
    sew(lift(dart + [0, 4, 1.5]), par, thread)
    for i in (70,):
        box("Zip stop", lift(out[i] + [0, 0, 43]), (20, 17, 12), case, par, 1.9).rotation_euler.z = -0.14
    return edge


def cushion(name, pts, cp, par, m, thickness=95, bulge=55, piping=6, detail=True, creases=()):
    # Tension across the faces is strongest at the seam. Bring edge around into sidewall.
    a = spline(pts, 10, True)
    if name == "Port bladder B":
        a[:, 2] -= 82
    cp = np.asarray(cp)
    skirt = np.array([0.0, 0.0, -thickness])
    if name.startswith("Port"):
        m = shade_leather
        skirt[:2] = (-1, 46) if name.endswith("A") else (-4, 55)
    if name.startswith("Starboard"):
        m = light_leather
        skirt[:2] = (48, 25) if name.endswith("A") else (17, 19)
    star = name.startswith("Starboard")
    if name == "Starboard bladder A":
        a[:, 0] += 10
        a[:, 1] += 8
    if name == "Starboard bladder B":
        a[:, 0] -= 8
        a[:, 2] -= 22
    if "bladder" in name:
        bulge *= 1.08 if star else 1.19
    # Approximate a fixed distance from the piping, independent of panel width
    seam_t = (12 / np.maximum(np.linalg.norm(a[:, :2] - cp[:2], axis=1), 70)).clip(0.024, 0.09)

    def loop(t):
        b = (1 - t) * a + t * cp
        b[:, 2] = cp[2] + (a[:, 2] - cp[2]) * (1 - t) ** 2 + bulge * (1 - (1 - t) ** 4)
        x, y = b[:, 0], b[:, 1]
        if star:
            # A broad continuous skin with a rolled perimeter. A function of
            # physical x,y replaces interpolation towards a central fan pole.
            dx = x - cp[0]
            dy = y - cp[1]
            plane = cp[2] + bulge - 0.17 * dx - 0.00125 * dx**2 - 0.00014 * dy**2 - 0.00014 * dx * dy
            radius = np.linalg.norm(a[:, :2] - cp[:2], axis=1)
            weight = np.exp(-t * radius / 42) * (1 - t) ** 3
            b[:, 2] = plane * (1 - weight) + a[:, 2] * weight
            b[:, 2] += 1.6 * np.sin(0.019 * y + 0.011 * x) * np.exp(-0.000082 * dx**2)
        elif detail:
            b[:, 2] += (np.sin(x * 0.018 + y * 0.007) * 4.6 + np.cos(0.022 * y - 0.013 * x) * 3.85) * sin(
                t * pi
            ) ** 2
            b[:, 2] -= 0.36 * np.exp(-(((t - seam_t) / 0.022) ** 2))
            for u, v, phase, strength in creases:
                dx, dy = x - u, y - v
                p = dx * cos(phase) - dy * sin(phase)
                q = dx * sin(phase) + dy * cos(phase)
                b[:, 2] -= (
                    0.14
                    * strength
                    * np.exp(-(((q - 0.001 * p * p) / 13) ** 2) - (p / 97) ** 2)
                    * sin(pi * t) ** 0.7
                )
        return b

    normal = a[:, :2] - cp[:2]
    normal /= np.linalg.norm(normal, axis=1)[:, None]
    rows = []
    for v, roundover in [(1, -12), (0.96, -2), (0.81, 5), (0.5, 8), (0.24, 6), (0.09, 3)]:
        wallrow = a + skirt * v
        wallrow[:, :2] += roundover * normal
        rows.append(wallrow)
    rows += [loop(t) for t in np.linspace(0, 1, 81)]
    grid(name, lift(np.stack(rows)), m, par, True, flip=True, sub=1)
    if piping:
        v = lift(a)
        pipe("Corded welt", v, piping, welt if detail else m, par, cycle=True)
        if detail:
            # Follow the leather surface along the outer edge of the face
            stitch = np.stack([rows[6 + round(t * 80)][i] for i, t in enumerate(seam_t)])
            sew(lift(stitch) + [0, 0, 2.35], par, stitch_hide, 6.8, 1.04)
            pipe("Reverse welt", lift(rows[1]), 3.4, base, par, cycle=True)


def shellrail(pts, sections, par, m):
    a = spline(pts, 15)
    rows = [a + [x, y, z] for x, y, z in spline(sections, 6)]
    grid("Wrapped rail", lift(np.stack(rows)), m, par)


def speaker(par):
    a = spline(
        [
            (422, 147, 220),
            (528, 50, 216),
            (683, -28, 201),
            (707, 11, 204),
            (656, 137, 208),
            (594, 218, 216),
            (521, 228, 221),
            (447, 199, 222),
        ],
        10,
        True,
    )
    cp = np.array([568, 118, 222])

    def ring2(t, d):
        return lift(a * (1 - t) + cp * t + [0, 0, d])

    grid(
        "Speaker shell",
        [ring2(t, d) for t, d in [(0, -60), (0, -8), (0.04, 0), (0.09, 0), (0.1, -11), (0.99, -11)]],
        grille,
        par,
        True,
        sub=1,
    )
    for t, d, m, r in [
        (0.01, -3, gun, 4.5),
        (0.066, 1, trim, 2.6),
        (0.094, -2, case, 2.1),
        (0.283, 0, gun, 3.8),
        (0.31, 4, trim, 2),
    ]:
        pipe("Grille reveal", ring2(t, d), r, m, par, cycle=True)
    satin = material("Louvre nickel", "77787C", 0.50, 0.34, 0.05)
    paths("Acoustic fins", [[p, q] for p, q in zip(ring2(0.07, -1), ring2(0.315, 1))], 1.32, satin, par)
    # Planar core with a rolled triangular perimeter. No radial fan in the cap.
    face = lift(0.67 * a + 0.33 * cp + [0, 0, 12])
    face[:, 2] = 231.5 - 0.067 * (face[:, 0] - face[:, 0].mean())
    cap = plate("Acoustic centre", face[:, :2], 2, 228, 14, grille, par, 4.8)
    for p in cap.data.vertices:
        p.co.z -= 0.067 * (p.co.x - float(face[:, 0].mean()))
    pipe("Satin cap edge", face, 2.1, satin, par, cycle=True)


def build(root, materials, xray):
    globals().update(materials)
    global stitch_hide
    stitch_hide = material("Upholstery thread", "929CA1", 0.62)
    par = link("backrest_cover", None, root)
    pads = link("side_pads", None, root)
    outside = link("outer_shell", None, root)
    box("Cavity", (0, 0, -401), (1890, 2250, 69), dark, par, 22)
    # Upholstered header with recessed centre for the top strap attachment.
    for s in (-1,1):
        box("Head surround", (s*552, 777, -98), (765,724,191),base,par,75)
    box("Head rail liner",(0,802,-32),(480,738,41),base,par,18)
    shellrail(
        [
            (-177, 839, 175),
            (-7, 496, 209),
            (109, 257, 213),
            (285, 82, 206),
            (496, -92, 252),
            (759, -220, 218),
        ],
        [(-7, 0, -82), (2, 0, -41), (12, 0, -26), (63, 0, -29), (78, 0, -61), (82, 0, -112)],
        outside,
        shell,
    )
    shellrail(
        [
            (1540, 1210, 250),
            (1651, 1078, 256),
            (1711, 1009, 254),
            (1773, 816, 245),
            (1843, 482, 229),
            (1932, 82, 217),
            (1911, -171, 202),
        ],
        [
            (-64, 0, -139),
            (-46, 0, -41),
            (-25, 0, 3),
            (-20, 0, 9),
            (-16, 0, 3),
            (-10, 0, 9),
            (7, 0, 32),
            (48, 0, 35),
            (111, 0, 6),
            (226, 0, -38),
            (278, 0, -115),
        ],
        outside,
        shell,
    )
    left = [
        (-95, 830, 163),
        (5, 529, 168),
        (116, 265, 192),
        (288, 94, 213),
        (519, -75, 205),
        (750, -142, 208),
    ]
    shellrail(
        left,
        [(-2, 0, -88), (9, 0, -16), (32, 0, 4), (85, 0, 2), (130, 0, -24), (202, 0, -149), (487, 0, -319)],
        pads,
        hide,
    )
    line("Shoulder binding", np.array(left) + [66, 0, 8], 3.3, base, pads)
    line(
        "Nickel moulding",
        [(397, 169, 236), (527, 56, 243), (660, -21, 241), (722, -45, 235)],
        13,
        trim,
        pads,
    )
    # Broad shoulder behind the chrome reveal
    shellrail(
        [(367, 183, 205), (448, 95, 217), (607, -17, 211), (768, -80, 199)],
        [(-53, 0, -85), (-39, 0, 16), (-24, 0, 27), (-7, 0, 25), (16, 0, -49)],
        outside,
        shell,
    )
    speaker(pads)
    cushion(
        "Back bolster",
        [
            (250, 1120, 40),
            (308, 864, 42),
            (523, 293, 54),
            (737, 46, 22),
            (807, 61, -34),
            (652, 535, -92),
            (503, 983, -106),
            (405, 1147, -98),
        ],
        (540, 598, 0),
        pads,
        hide,
        165,
        47,
        3,
        False,
    )
    cushion(
        "Inner sidewall",
        [
            (-250, 824, 37),
            (128, 419, 61),
            (568, 170, 3),
            (503, 560, -13),
            (337, 1073, -7),
            (-189, 1233, 49),
        ],
        (211, 749, 80),
        pads,
        base,
        131,
        23,
        2,
        False,
    )
    # The corner of the seat is a three-sided welt, with a separate cuff passing over it.
    seat = [
        [
            (-152, 955, 91),
            (58, 933, 92),
            (160, 943, 113),
            (245, 910, 126),
            (312, 928, 138),
            (359, 961, 128),
        ],
        [
            (-152, 1010, 98),
            (58, 976, 113),
            (160, 965, 133),
            (246, 921, 139),
            (319, 943, 145),
            (368, 964, 137),
        ],
        [
            (-150, 1108, 125),
            (56, 1034, 136),
            (151, 1001, 157),
            (261, 955, 148),
            (329, 959, 149),
            (371, 973, 147),
        ],
        [
            (-150, 1190, 180),
            (94, 1159, 183),
            (218, 1081, 174),
            (304, 1023, 157),
            (346, 992, 146),
            (374, 974, 149),
        ],
        [
            (-151, 1206, 182),
            (106, 1177, 180),
            (222, 1093, 171),
            (306, 1034, 151),
            (351, 1000, 143),
            (378, 983, 139),
        ],
        [
            (-152, 1291, 123),
            (119, 1255, 123),
            (272, 1166, 109),
            (348, 1127, 102),
            (378, 1086, 102),
            (394, 1055, 102),
        ],
        [
            (-152, 1327, 59),
            (125, 1291, 48),
            (274, 1227, 43),
            (344, 1182, 32),
            (389, 1116, 49),
            (400, 1067, 21),
        ],
    ]
    seat = np.stack([spline(row, 10) for row in seat])
    rows = np.stack([spline(col, 7) for col in seat.transpose(1, 0, 2)], axis=1)
    grid("Bowed seat", lift(rows), hide, pads, sub=1)
    pipe("Seat weld", lift(seat[3]) + [0, 0, 3], 3.4, base, pads)
    sew(lift(seat[3]) + [0, 5, 4], pads, welt, 7, 0.85)
    # Two independently inflated lobes avoid the crease through the corner.
    cushion(
        "Lower cuff",
        [
            (-198, 768, 274),
            (-81, 780, 295),
            (7, 821, 318),
            (41, 861, 321),
            (26, 931, 316),
            (-42, 1033, 296),
            (-195, 1040, 282),
        ],
        (-68, 894, 326),
        pads,
        hide,
        132,
        38,
        5.7,
    )
    cuff = spline(
        [
            (-111, 796, 235),
            (-32, 849, 243),
            (72, 938, 253),
            (148, 995, 261),
            (226, 1082, 257),
            (356, 1243, 265),
        ],
        10,
    )
    cross = spline(
        [
            (-290, 151, 6),
            (-123, 86, 54),
            (-62, 45, 39),
            (-12, 6, 16),
            (0, 0, 3),
            (7, -7, -13),
            (13, -21, -111),
        ],
        8,
    )
    grid("Lower pad return", lift(np.stack([cuff + i for i in cross])), hide, pads, sub=1)
    pipe("Edge roll", lift(cuff) + [0, 0, 8], 5.4, base, pads)
    sew(lift(cuff + [-8, 5, 20]), pads, welt, 7, 0.97)
    cushion(
        "Port bladder B",
        [
            (12, 548, 382),
            (127, 338, 401),
            (231, 200, 440),
            (324, 130, 447),
            (404, 165, 421),
            (452, 257, 400),
            (346, 626, 369),
            (188, 735, 358),
            (36, 653, 376),
        ],
        (208, 444, 328),
        pads,
        hide,
        166,
        69,
        7,
        True,
        [
            (223, 207, 0.41, 17),
            (173, 235, -0.42, 11),
            (169, 263, -0.37, 14),
            (35, 594, 0.13, 24),
            (279, 180, -0.04, 14),
            (51, 464, -0.12, 8),
        ],
    )
    cushion(
        "Port bladder A",
        [
            (162, 665, 446),
            (235, 501, 459),
            (322, 303, 475),
            (399, 168, 485),
            (454, 171, 494),
            (522, 242, 484),
            (598, 329, 456),
            (567, 440, 443),
            (463, 690, 425),
            (360, 798, 425),
            (263, 789, 430),
            (176, 734, 441),
        ],
        (381, 467, 503),
        pads,
        hide,
        164,
        64,
        7.3,
        True,
        [
            (388, 206, 0.3, 11),
            (342, 285, -0.7, 13),
            (283, 426, 0.44, 12),
            (189, 636, 0.64, 18),
            (281, 767, 0.62, 11),
            (253, 746, 0.72, 14),
            (459, 240, -0.2, 11),
            (531, 296, 0.7, 11),
            (204, 683, 0.47, 9),
            (409, 267, -0.15, 9),
            (293, 661, 0.71, 12),
            (346, 642, 0.47, 9),
        ],
    )
    right = [
        (1572, 1213, 157),
        (1648, 991, 160),
        (1722, 645, 219),
        (1791, 321, 225),
        (1853, 29, 228),
        (1853, -203, 194),
    ]
    cushion(
        "Shoulder gusset",
        [(1642, 20, -89), (1770, 58, -70), (1772, 219, -11), (1686, 404, -3), (1617, 203, -129)],
        (1711, 157, -90),
        pads,
        hide,
        77,
        18,
        3,
        False,
    )
    shellrail(
        right,
        [
            (-275, 0, -406),
            (-132, 0, -279),
            (-76, 0, -206),
            (-53, 0, 13),
            (-26, 0, 39),
            (24, 0, 41),
            (74, 0, -39),
        ],
        pads,
        facing_leather,
    )
    line("Outer bead", np.array(right) + [22, 0, 41], 2.8, welt, pads)
    line("Piped return", np.array(right) + [-30, 0, 37], 3.8, welt, pads)
    if not xray:
        shellrail(
            [
                (1661, 1172, 262),
                (1670, 988, 275),
                (1712, 715, 302),
                (1736, 486, 281),
                (1736, 442, 256),
                (1744, 441, 198),
                (1752, 450, 119),
            ],
            [(-88, 0, -109), (-67, 0, -9), (-24, 0, 19), (-8, 0, 17), (4, 0, -76)],
            pads,
            cloth,
        )
    line("Pale trim", [(1699, 451, 144), (1749, 198, 168), (1822, 31, 141)], 18, trim, pads)
    cushion(
        "Starboard bladder B",
        [
            (1309, 877, 364),
            (1325, 597, 389),
            (1395, 346, 422),
            (1455, 263, 455),
            (1523, 270, 449),
            (1619, 398, 413),
            (1575, 917, 389),
            (1518, 1092, 339),
            (1386, 1030, 350),
        ],
        (1466, 644, 414),
        pads,
        hide,
        145,
        52,
        9,
        True,
        [(1448, 287, 0.58, 9), (1329, 856, 0.13, 14)],
    )
    cushion(
        "Starboard bladder A",
        [
            (1465, 909, 475),
            (1468, 626, 495),
            (1510, 402, 503),
            (1569, 274, 519),
            (1622, 284, 516),
            (1684, 402, 463),
            (1651, 652, 445),
            (1608, 967, 435),
            (1568, 1092, 458),
            (1497, 1040, 465),
        ],
        (1569, 650, 489),
        pads,
        hide,
        131,
        58,
        8,
        True,
        [
            (1517, 419, -0.24, 10),
            (1575, 322, -0.32, 8),
            (1530, 462, -0.29, 12),
            (1500, 581, 0.007, 12),
            (1616, 467, -0.15, 9),
            (1502, 658, -0.2, 12),
            (1510, 685, -0.3, 10),
            (1656, 541, 0.67, 12),
            (1522, 962, 0.55, 9),
        ],
    )
    line(
        "Side pocket welt",
        [(1699, 421, 389), (1666, 556, 391), (1633, 800, 383), (1616, 986, 389)],
        8,
        tape,
        pads,
    )
    zipper(
        lift(spline([(1699, 421, 398), (1666, 556, 400), (1633, 800, 392), (1616, 986, 398)])),
        1,
        pads,
        teeth,
        4.6,
    )
    # Small roll of fabric between the seat and bolster.
    cushion(
        "Seat return",
        [
            (-183, 660, 77),
            (177, 728, 101),
            (295, 808, 87),
            (321, 867, 101),
            (313, 949, 102),
            (249, 929, 107),
            (134, 968, 90),
            (-136, 988, 98),
        ],
        (126, 842, 102),
        pads,
        hide,
        60,
        20,
        2.5,
        False,
    )
    edge = cover(par, xray)
    if xray:
        ghost(par, edge)


def ghost(par, edge):
    # A single continuous cloth sheet, pulled taut at the actual zipper.
    # Opacity comes from distance to the seam. The bottom stays clear.
    m = cloth.copy()
    m.name = "Back panel • optical reveal"
    nt = m.node_tree
    n = nt.nodes.new

    def node(name, args={}, **kw):
        a = n("ShaderNode" + name)
        for k, v in kw.items():
            setattr(a, k, v)
        for i, v in args.items():
            if isinstance(v, bpy.types.NodeSocket):
                nt.links.new(v, a.inputs[i])
            else:
                a.inputs[i].default_value = v
        return a

    vis = node("Attribute", attribute_name="seam_fade").outputs["Fac"]
    bs = nt.nodes.get("Principled BSDF")
    bs.inputs["Specular IOR Level"].default_value = 0.055
    bs.inputs["Sheen Weight"].default_value = 0.08
    bs.inputs["Coat Weight"].default_value = 0.0
    surf = node("MixShader", {0: vis, 1: node("BsdfTransparent").outputs[0], 2: bs.outputs[0]})
    nt.links.new(surf.outputs[0], nt.nodes.get("Material Output").inputs[0])
    a = lift(edge)
    # Interpolate across matched heights, preserving both shoulder radii.
    mid = int(a[:, 1].argmax())

    def remesh(points):
        t = np.cumsum([0] + list(np.linalg.norm(np.diff(points, axis=0), axis=1)))
        return np.array([np.interp(np.linspace(0, t[-1], 246), t, c) for c in points.T]).T

    edges = remesh(a[: mid + 1]), remesh(a[mid:][::-1])
    rows = []
    fade = []
    for L, R in zip(*edges):
        row = []
        span = np.linalg.norm(R - L)
        for u in np.linspace(0, 1, 161):
            p = L * (1 - u) + R * u
            x, y, z = p
            margin = min(u, 1 - u) * span
            head = 0.5 + 0.5 * tanh((y - 36) / 150)
            # Fabric bridges the roller tops, then eases back into the closure.
            dome = (sin(u * pi) ** 0.61) * (1 - exp(-((span/293)**2)))
            # Extra ease over the right upper crown at full spread. Even the
            # fully revealed (alpha-zero) panel clears the swept volume.
            relief = exp(-((x-192)/112)**2 - ((y-211)/146)**2)
            p[2] += dome * (170 + 156 * head + 30*relief)
            # Soft bias-cut folds radiate from seams and decay towards centre.
            for y0, slope, amplitude, width in ((302,.41,10,18),(95,-.35,5,16),(-189,.26,8,17),(-280,-.30,6,14)):
                d = (y - y0 + slope*x + .0003*x*x) / (width + margin*.10)
                p[2] += amplitude * sin(2*d) * exp(-d*d*.48-margin/169) * (1-exp(-margin/22))
            p[2] += dome * (6.4*sin(.026*x+.018*y) + 4.3*sin(.049*x-.012*y) + 4*sin(.023*x+.005*y))
            p[2] += (
                min(1, margin / 35)
                * (5.5 * sin(x * 0.019 + y * 0.015) + 3.3 * sin(x * 0.049 - y * 0.007))
                * exp(-margin / 142)
            )
            row.append(p)
            fade.append(
                0.014
                + 0.66 * exp(-((margin / 38) ** 2))
                + 0.29 * exp(-((margin / 75) ** 2))
                + 0.40 * (0.5 + 0.5 * tanh((y - 357) / 14))
                + 0.046 * exp(-(((y - 28 + x * 0.36) / 147) ** 2))
            )
        rows.append(row)
    fade = np.minimum(fade, 0.99)
    o = grid("Translucent backrest", rows, m, par)
    alpha = o.data.attributes.new("seam_fade", "FLOAT", "POINT")
    alpha.data.foreach_set("value", fade)
    o.visible_shadow = False
    # Stitch through the tailored panel, picking the transverse seam lines
    # off the deformed surface so their relief also survives the reveal.
    g = np.array(rows)

    def translucent(source, weight):
        mat = source.copy()
        mix = mat.node_tree.nodes.new("ShaderNodeMixShader")
        mix.inputs[0].default_value = weight
        gauze = mat.node_tree.nodes.new("ShaderNodeBsdfTransparent")
        connect = mat.node_tree.links.new
        connect(gauze.outputs[0], mix.inputs[1])
        connect(mat.node_tree.nodes.get("Principled BSDF").outputs[0], mix.inputs[2])
        connect(mix.outputs[0], mat.node_tree.nodes.get("Material Output").inputs[0])
        return mat

    # There is no evidence for horizontal quilting through the mechanism.
    # Only the edge of the cloth retains a visible row of lockstitch.
    edge_thread = translucent(tape, 0.31)
    edge_roll = translucent(cloth, 0.46)
    # Bound edge and lockstitch lie on the cloth itself, following its relief.
    for j in (3, 5):
        seamrow = np.vstack([g[:-1, j], g[::-1, -1 - j]]) + [0, 0, 2.3]
        if j == 3:
            pipe("Felled lip", seamrow, 1.74, edge_roll, par)
        else:
            sew(seamrow, par, edge_thread, 5.6, 0.61)
    # Both rows of teeth engage on the same tape, with a half-pitch offset.
    rail = lift(edge + [0, 0, 13])
    v = np.gradient(rail, axis=0)
    v /= np.linalg.norm(v, axis=1)[:, None]
    across = np.cross(v, [0, 0, -1])
    zipper(rail + 5.3 * across + 2.7 * v, 1, par, teeth)
    slider = link("Slider at top stop", None, par, a[mid - 3] + [0, 0, 15])
    slider.rotation_euler.z = 1.35
    box("Slider shell", (0, 0, 0), (24, 34, 12), trim, slider, 4)
    box("Pull socket", (0, 0, 6), (8, 21, 12), gun, slider, 3)
    for i in [-1, 1]:
        box("Pull edge", (6 * i, -23, 12), (4, 40, 4), trim, slider, 1.4)
    for y in [-42, -29, -5]:
        box("Tab end", (0, y, 12), (12, 5, 4), trim, slider, 1.6)
