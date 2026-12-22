from parts import *
import json
from pathlib import Path

rig = json.loads(Path(__file__).with_name("poses.json").read_text())


def state(frame, fps=30, depth=0.0, spin=(0.0,) * 4):
    """Absolute scene frame, zero-based. Optional independent pin angles in radians."""
    poses = rig["poses"]
    t = min(len(poses) - 1, max(0.0, frame * rig["fps"] / fps))
    i = int(t)
    a = t - i
    value = np.array(poses[i]) * (1 - a) + np.array(poses[min(i + 1, len(poses) - 1)]) * a
    return dict(travel=value[:3], angles=value[3:].reshape(2, 3), depth=depth, spin=spin)


def bolt(p, par, axis=2, r=9, hexhead=False):
    root = link("M fastener", None, par, p)
    root.rotation_euler = [(0, pi / 2, 0), (-pi / 2, 0, 0), (0, 0, 0)][axis]
    root.scale = (r / 9,) * 3
    disc("Captive washer", (0, 0, 0.85), 10.7, 1.7, gun, root, 2, 0.6, 32)
    if hexhead:
        plate(
            "Zinc hex",
            [(9 * cos(a * pi / 3), 9 * sin(a * pi / 3)) for a in range(6)],
            2,
            5.6,
            8,
            edge,
            root,
            0.7,
        )
        disc("Thread end", (0, 0, 9.7), 5.5, 1.6, gun, root, 2, 0.25, 24)
        disc("Thread cap", (0, 0, 10.6), 4.3, 0.4, steel, root, 2, 0.12, 24)
    else:
        root.rotation_euler.rotate_axis("Z", rand.random() * pi)
        # four sloped cross recesses in a domed screw
        lathe(
            "Flanged head",
            (0, 0, 0),
            [
                (1.6, 0.1),
                (1.6, 8),
                (2, 9),
                (3.5, 8.95),
                (5.5, 7.3),
                (6.6, 5.4),
                (6.7, 4.8),
                (4, 4.5),
                (4, 0.1),
            ],
            edge,
            root,
            2,
            32,
            close=False,
        )
        disc("Socket shade", (0, 0, 4.3), 4.8, 1, case, root, 2, 0.1, 24)
        for i in range(4):
            b = plate(
                "Phillips land",
                [(1.14, 1.14), (4.95, 1.14), (4.2, 3.1), (3, 4.25), (1.14, 4.95)],
                2,
                5.82,
                2.16,
                steel,
                root,
                0.28,
            )
            b.rotation_euler.z = i * pi / 2


def roller(par, upper):
    if upper:
        crown = [
            (-47, 47),
            (-46.8, 55),
            (-44, 63),
            (-40, 69),
            (-34, 73),
            (-25, 75.2),
            (-15, 74.3),
            (-8, 70.8),
            (-3, 67.3),
            (0, 66.9),
            (3, 67.3),
            (8, 70.8),
            (15, 74.3),
            (25, 75.2),
            (34, 73),
            (40, 69),
            (44, 63),
            (46.8, 55),
            (47, 47),
        ]
    else:
        crown = [
            (-46, 47),
            (-46, 53),
            (-43.5, 61),
            (-38, 68),
            (-30, 72.5),
            (-19, 73.5),
            (-1, 74.2),
            (19, 73.5),
            (30, 72.5),
            (38, 68),
            (43.5, 61),
            (46, 53),
            (46, 47),
        ]
    profile = (
        [(-25, 36), (-25, 40), (-27, 41.2), (-40, 42), (-45, 42.5), (-47, 44)]
        + crown
        + [(46.75, 44), (45, 42), (40, 41), (34, 40), (33, 39), (32, 36)]
    )
    par.scale = (0.906, 0.965, 0.965) if upper else (0.908, 1.0, 1.0)
    tyre = lathe("Split crown" if upper else "Single crown", (0, 0, 0), profile, pu, par, N=112, sub=2)
    tyre.data.materials.append(cup)
    for face in tyre.data.polygons:
        if face.index < 4 * 112:
            face.material_index = 1
    # tiny moulded ring on the inner return
    ring("Mould lip", (-46.45, 0, 0), 45, 0.47, pu, par)
    lathe(
        "Recessed POM hub",
        (0, 0, 0),
        [
            (-26, 16),
            (-26, 27),
            (-26.5, 29),
            (-26.5, 36),
            (-25, 40),
            (-22, 40),
            (30, 39),
            (34, 39),
            (38, 38),
            (39, 35),
            (39, 27),
            (37, 26),
            (37, 15),
        ],
        core,
        par,
        N=88,
        sub=1,
    )
    for x, r in [(-26.4, 34), (-26.7, 30), (39, 33)]:
        ring("Tool line", (x, 0, 0), r, 0.48, core, par)
    # Interrupted tool runout on the rotating POM insert, kept clear of the axle.
    # The scattered burnish and grinding tracks have no logo or painted index.
    for j,(r,a,end) in enumerate([(31.8,0.48,1.10),(32.6,0.54,0.89),(29.2,0.41,1.26),(35.5,3.12,3.37),(31.9,5.38,5.52)]):
        marks = [(-26.58, (r+.47*sin(5*t))*cos(t), (r+.47*sin(5*t))*sin(t)) for t in np.linspace(a,end,21)]
        pipe("Tool runout",marks,.54 if j%2 else .85,burnish,par)
    for j in range(3):
        a = 2.4 + .076*j
        pipe("Radial tooling grain", [(-26.58,r*cos(a+.004*r),r*sin(a+.004*r)) for r in np.linspace(29.6,35-j,5)], .82, burnish, par)
    disc("Pressed bearing", (6, 0, 0), 21, 68, gun, par)
    disc("Bearing face", (-28, 0, 0), 18, 3, steel, par)
    ring("Dust seal", (-29, 0, 0), 14.3, 0.73, gun, par)
    disc("Spindle", (-30, 0, 0), 11.3, 4, gun, par)
    disc("Pin face", (-32, 0, 0), 8.8, 1.15, steel, par)
    # Only a narrow metal annulus is resolved in the bright, open pose.
    ring("Retaining lip", (-31.4, 0, 0), 11.2, 0.54, gun, par)
    if upper:
        ring("Parting line", (0, 0, 0), 67.04, 0.27, pu, par, N=144)


def rocker(par, side):
    """Mirrored bent strip, pressed inwards around the offset crank.
    Stations are height, lateral offset and rear/front edges in depth.
    The return bends are part of the same blank as both pin eyes.
    """
    stations = [
        (226, 204, 108, 114),
        (223, 204, 99, 123),
        (215, 204, 91, 129),
        (205, 204, 85, 131),
        (189, 204, 71, 130),
        (161, 204, 38, 126),
        (150, 203, 22, 121),
        (139, 197, 5, 108),
        (123, 175, -28, 67),
        (116, 171, -53, 45),
        (107, 170, -91, 27),
        (90, 170, -125, 7),
        (72, 170, -148, -11),
        (49, 170, -153, -15),
        (24, 170, -151, -27),
        (-12, 170, -139, -41),
        (-48, 170, -123, -40),
        (-62, 171, -111, -35),
        (-74, 175, -104, -16),
        (-94, 200, -90, 8),
        (-101, 203, -87, 11),
        (-115, 204, -84, 10),
        (-142, 204, -76, 0),
        (-183, 204, -62, -14),
        (-194, 204, -60, -18),
        (-204, 204, -55, -22),
        (-211, 204, -47, -31),
        (-213, 204, -42, -36),
    ]
    # Flat lands, edge radii and the cut edge have different reflection widths.
    rows = []
    for y, x, back_z, front_z in stations:
        rows.append(
            [(x + i, y, z) for i, z in [(-3.5, back_z), (-3.5, front_z), (3.5, front_z), (3.5, back_z)]]
        )
    n = 4 * (len(rows) - 1)
    faces = [(3, 2, 1, 0), (n, n + 1, n + 2, n + 3)]
    for k in range(0, n, 4):
        for j in range(4):
            q = k + (j + 1) % 4
            faces.append((k + j, q, q + 4, k + j + 4))
    arm = mesh("Swing pressing", [v for row in rows for v in row], faces, knuckle, par, bev=1.85)
    arm.data.materials.append(enamel)
    for face in arm.data.polygons:
        if face.index >= 2 and face.index % 2:
            face.material_index = 1
    # A continuous rolled highlight, running out before the end of the pin.
    for sign in (-1, 1):
        pipe(
            "Brake radius",
            [(x + sign * 2.45, y, z - 0.62) for y, x, b, z in stations[12:-2]],
            0.91,
            rim,
            par,
            bez=True,
        )
    plate(
        "Bearing shoulder",
        [
            (117, -150),
            (99, -110),
            (70, -91),
            (42, -97),
            (19, -128),
            (23, -173),
            (34, -200),
            (68, -215),
            (100, -200),
        ],
        0,
        170,
        8,
        enamel,
        par,
        2.8,
    )
    disc("Pivot sleeve", (165, 67, -176.6), 32, 57, enamel, par)
    disc("Eccentric boss", (141, 67, -176.6), 36, 30, gun, par)
    disc("Pivot cap", (204, 67, -176.6), 25, 45, carbon, par, b=5)
    ring("Pivot ferrule", (225, 67, -176.6), 22, 2, gun, par)
    bolt((227, 67, -176.6), par, 0, 9, True)
    # Stamped return around the outside of the bearing.
    pipe(
        "Output stay",
        [
            (176, 16, -99),
            (177, 22, -62),
            (178, 49, -42),
            (179, 80, -46),
            (181, 105, -65),
            (185, 114, -110),
            (192, 105, -142),
            (203, 88, -166),
        ],
        6.3,
        enamel,
        par,
        bez=True,
    )
    pipe(
        "Stay bead",
        [(181, 17, -97), (182, 31, -55), (183, 54, -45), (185, 85, -50), (188, 107, -78), (193, 106, -139)],
        1.7,
        gun,
        par,
        bez=True,
    )
    # The cast carrier and output bush follow the arm. Its inboard face
    # is most exposed on the camera-left assembly in the wide pose.
    hub = link("Moving output", None, par, (170, 52, -77))
    disc("Output bush", (32, 0, 0), 27, 60, zinc, hub, b=3)
    disc("Output flange", (60, 0, 0), 27.9, 5, steel, hub, b=1.6)
    disc("Output plug", (64, 0, 0), 21.8, 5, zinc, hub, b=2)
    disc("Cap seal", (66.6, 0, 0), 12.1, 1.5, carbon, hub, b=0.65)
    disc("Bearing boss", (8, 0, 0), 35, 13, lacquer, hub, b=4)
    ring("Oil seal", (15, 0, 0), 27.5, 2.2, gun, hub)
    if side == 1:
        box("Plug boss", (29, 31, 3), (32, 14, 26), case, hub, 4)
        for i, m in enumerate((red, blue)):
            x = 18 + 24 * i
            disc("Insulator", (x, 39, 1), 5, 9, cord, hub, 1, 1.2)
            pipe(
                "Motor lead",
                [
                    (x, 43, 1),
                    (x + 2, 56, 5 - i * 9),
                    (x + 2 - 6 * i, 64 + i * 4, 3),
                    (21, 75, -4),
                    (16, 83, -15),
                    (13, 91, -37),
                    (11, 101, -62),
                ],
                2.6,
                m,
                hub,
                bez=True,
            )
        pipe("Boot", [(21, 76, -6), (17, 81, -13), (13, 91, -37), (11, 101, -62)], 6, cord, hub, bez=True)
    disc("Output spindle", (-27, 0, 0), 14, 55, steel, hub)
    disc("Bearing washer", (-44, 0, 0), 20, 6, steel, hub)
    nut = link("Axle lock", None, hub, (-47, 0, 0))
    nut.rotation_euler.z = pi
    bolt((0, 0, 0), nut, 0, 11, True)
    # Flat inside web with recessed cells between two annular ribs.
    shell = link("Ribbed carrier", None, hub, (-26, 0, -3))
    shell.scale = (1, 1, 0.96)
    if side == 1:
        shell.scale = (1, 0.82, 0.82)
    disc("Rib bed", (6, 0, 0), 80, 18, case, shell, b=3)
    for r, w in [(26, 4), (51, 2.6), (66, 2.4), (80, 4.3)]:
        lathe(
            "Carriage hoop", (0, 0, 0), [(-14, r - w), (-14, r), (8, r), (8, r - w)], nylon, shell, bev=0.93
        )
    for j in range(24):
        a = j * pi / 12
        start = 26 if j % 2 == 0 else 51
        c = (start + 80) / 2
        o = box(
            "Radial reinforcement", (-8, c * cos(a), c * sin(a)), (12, 80 - start, 3.5), nylon, shell, 1
        )
        o.rotation_euler.x = a
    for a in (0.33, 1.1, 1.89, 3.52, 4.63, 5.54):
        post = link("Bolting lug", None, shell, (-15, 43 * cos(a), 43 * sin(a)))
        post.rotation_euler.z = pi
        disc("Lug", (-4, 0, 0), 9, 15, nylon, post)
        bolt((3, 0, 0), post, 0, 6.4)
    for i, key in enumerate(["upper", "lower"]):
        x, y, z = rig[key]
        seat = link("arm_" + key, None, par, (x, y, z))
        length = 204 - x
        disc("Shoulder bushing", ((length + 35) / 2, 0, 0), 22, length - 35, steel, seat)
        ring("Stop washer", (length - 5.3, 0, 0), 19, 1.6, gun, seat)
        disc("Steel through pin", ((length - 18) / 2, 0, 0), 12.2, length + 28, gun, seat)
        disc("Riveted flange", (length + 5.4, 0, 0), 14.1, 4.1, steel, seat, b=1.6)
        disc("Peened centre", (length + 7.6, 0, 0), 8, 0.6, gun, seat, b=0.2)
        spin = link("roller_" + key, None, seat)
        roller(spin, i == 0)
        yield spin


def guide_z(y):
    # Local slope follows the measured travel. Ends beyond the opening
    # are extrapolated curves, not surveyed track dimensions.
    return -249 - 0.08034 * y + 0.00068 * max(0, y - 282) ** 2 + 0.00084 * max(0, -y - 315) ** 2


def railset(root, darkshot):
    rail_finish = material("Rolled guide • graphite", "1B1D21", 0.32, 0.72, 0.12, "steel")
    top, base = 649, -766
    ys = np.linspace(base, top, 121)
    for s in [-1, 1]:
        par = link("Linear guide", None, root, (6.79, 0, 0))
        par.scale.x = s
        for x, z, w, d, m in [
            (304, -35, 60, 55, pan),
            (336, -17, 10, 96, rail_finish),
            (301, -5, 48, 10, gun),
            (334, 27, 6, 13, steel),
            (276, 6, 7, 33, carbon),
        ]:
            rows = []
            for y in ys:
                rows.append(
                    [
                        (x + i * w / 2, y, guide_z(y) + z + j * d / 2)
                        for i, j in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
                    ]
                )
            grid("Formed rail", rows, m, par, True, flip=True, bev=2.1)
        for y in range(base + 25, top - 24, 14):
            tooth = box("Rack tooth", (267, y, guide_z(y) - 9), (17, 7, 18), carbon, par, 1.2)
            tooth.rotation_euler.x = atan((guide_z(y + 1) - guide_z(y - 1)) / 2)
        for y in range(base + 41, top - 8, 123):
            bolt((331, y, guide_z(y) + 33), par, 2, 6, True)
        for y in (top - 13, base + 13):
            box("End cleat", (305, y, guide_z(y) - 16), (83, 42, 114), enamel, par, 7)
            bolt((305, y, guide_z(y) + 41), par, 2, 11, True)
            box("Buffer", (305, y - copysign(29, y), guide_z(y) + 15), (47, 16, 32), case, par, 5)
    for y in [top - 13, base + 13]:
        box("End tie bar", (6.79, y, guide_z(y) - 22), (579, 38, 50), pan, root, 6)
        for z in (-34, -9):
            box("Box section seam", (6.79, y + 19, guide_z(y) + z), (548, 4, 4), gun, root, 1)


def reduction(side, s):
    # Paired die-cast drums. The port side reveals the recessed inner cover,
    # the starboard side reveals the projecting sleeve and its wiring.
    station = link("Reduction end", None, side, (0, 57, -209))
    station.scale = (0.77, 0.95, 0.94)
    disc("Through shaft", (105, 0, 0), 16.8, 208, steel, station)
    lathe(
        "Reducer bell",
        (0, 0, 0),
        [
            (62, 20),
            (62, 70),
            (65, 83),
            (72, 89),
            (84, 94),
            (115, 94),
            (120, 92),
            (129, 87),
            (136, 72),
            (137, 51),
            (137, 27),
        ],
        nylon,
        station,
        N=96,
        sub=1,
    )
    for x, r in [(66, 84), (78, 92), (112, 95), (117, 95), (130, 83)]:
        ring("Turned shoulder", (x, 0, 0), r, 2.4, enamel if x != 112 else carbon, station)
    disc("Motor wheel", (69, 0, 0), 68, 19, carbon, station, b=4)
    # Cast side cover and concentric gasket around the inboard opening
    if s < 0:
        lathe(
            "Counterbore",
            (0, 0, 0),
            [(49, 52), (47, 80), (50, 86), (57, 89), (72, 90), (78, 86), (79, 76), (74, 59), (54, 52)],
            carbon,
            station,
            N=112,
            sub=1,
        )
        ring("Counterbore lip", (48, 0, 0), 79, 2.6, lacquer, station)
        ring("Inner race", (47, 0, 0), 55, 3.1, gun, station)
        for i in range(19):
            a = i * 2 * pi / 19
            vane = box("Oil rib", (48, 68 * cos(a), 68 * sin(a)), (9, 20, 6), enamel, station, 1.9)
            vane.rotation_euler.x = a
    disc("Recessed hub", (57, 0, 0), 43, 14, lacquer, station, b=4)
    ring("Seal lip", (51, 0, 0), 39, 3.4, enamel, station)
    for v in range(23):
        a = v * 2 * pi / 23 + 0.04
        o = box("Bell reinforcement", (68, 73 * cos(a), 73 * sin(a)), (13, 27, 5), carbon, station, 2.2)
        o.rotation_euler.x = a
    for v in range(6):
        a = v * pi / 3 + 0.35
        b = link("Cover screw", None, station, (47 if s < 0 else 60, 54 * cos(a), 54 * sin(a)))
        b.rotation_euler.z = pi
        disc("Boss", (1, 0, 0), 11, 8, enamel, b)
        bolt((5, 0, 0), b, 0, 7)
    # Crescent outer bearing bridge, rising above the hub.
    for j, x in enumerate((138, 153)):
        lathe(
            "Outboard bearing carrier",
            (x, 0, 7),
            [(-8, 28), (-8, 56), (-5, 65), (0, 67), (7, 64), (9, 53), (9, 29)],
            enamel if j else lacquer,
            station,
            0,
            88,
            1,
        )
        ring("Bearing seat", (x + 7, 0, 7), 56, 1.6, carbon, station)
    for a in [-2.55, -1.28, 0.85, 1.99]:
        y, z = 51 * cos(a), 7 + 51 * sin(a)
        disc("Mounting lug", (158, y, z), 13, 18, lacquer, station, b=4)
        bolt((167, y, z), station, 0, 7, True)
    # The visible barrel and its front support are on the moving output.
    # Laminated output crank, with a shouldered pin through the cheeks
    for x in (106, 124):
        plate(
            "Rising link",
            [
                (-7, -154),
                (-33, -146),
                (-61, -124),
                (-60, -108),
                (-46, -99),
                (-13, -98),
                (7, -81),
                (22, -83),
                (32, -112),
                (16, -142),
            ],
            0,
            x,
            10,
            enamel,
            side,
            3,
        )
    for y, z in [(9, -108), (-39, -122)]:
        disc("Crank boss", (121, y, z), 19, 64, gun, side, b=3.3)
        ring("Bearing seam", (151, y, z), 15, 1.8, steel, side)
        bolt((153, y, z), side, 0, 10.5, True)
    # Vertical drive, end cap, cooling slots and electrical port
    drive = link("Motor barrel", None, side, (153, -105, -248))
    disc("Field casing", (0, 0, 0), 60, 151, carbon, drive, 1, 8)
    disc("Wound end", (0, -75, 0), 53, 20, lacquer, drive, 1, 7)
    disc("Reduction neck", (0, 82, 0), 35, 47, gun, drive, 1, 4)
    for y in (-67, -53, 42, 62, 69):
        ring("Crimped shell", (0, y, 0), 59, 3.3, gun if y == 62 else enamel, drive, 1)
    for k in range(-7, 8):
        a = k * 0.177
        o = box("Cooling slot", (60 * sin(a), -25, 60 * cos(a)), (5, 26, 3.1), dark, drive, 1.45)
        o.rotation_euler.y = a
    plate(
        "Motor saddle",
        [
            (97, -151),
            (114, -158),
            (132, -134),
            (137, -75),
            (157, -62),
            (173, -43),
            (159, -15),
            (114, -31),
            (90, -75),
        ],
        2,
        -158,
        10,
        enamel,
        side,
        3,
    )
    for x, y in [(117, -101), (144, -49), (98, -65)]:
        bolt((x, y, -152), side, 2, 8.6, True)
    disc("Wire terminal", (208, -55, -162), 13, 15, green, side, 2, 3)
    bolt((208, -55, -154), side, 2, 6.5)
    if s == 1:
        disc("Lead socket", (219, -145, -169), 12, 8, cord, side, 2, 2.5)
        ring("Lead gland", (219, -145, -164), 8, 1.9, gun, side, 2)
    disc("Actuator spindle", (51, 96, -105), 14, 95, gun, side)
    disc("Spindle collar", (39, 96, -105), 22, 23, zinc, side, b=2)
    ring("End seal", (51, 96, -105), 20, 2.6, green, side)
    if s > 0:
        # A pierced sheet in the carriage frame. Its four screw centres stay put.
        carrier = link("Fixed pier web", None, side, (10, -5, 24))
        contour = [
            (12, 138),
            (18, 153),
            (87, 156),
            (99, 150),
            (103, 140),
            (102, 34),
            (98, 3),
            (95, -16),
            (92, -36),
            (86, -44),
            (72, -46),
            (4, -46),
            (6, 103),
        ]
        plate_obj = plate("Fixed carriage shield", contour, 2, -86, 8, plate_finish, carrier, 2.3)
        slot = plate(
            "Pierce tool",
            [(51 + 18.5 * cos(a * pi / 36), 83 + 48 * sin(a * pi / 36)) for a in range(72)],
            2,
            -86,
            32,
            case,
            carrier,
            0,
        )

        mod = plate_obj.modifiers.new("Punched oval", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.object = slot
        plate_obj.modifiers.move(2, 0)
        slot.hide_render = True
        slot.display_type = "WIRE"
        slot.hide_set(True)
        for y in (136, 24, -21):
            bolt((70, y, -82), carrier, 2, 9.7)
        return_plate = grid(
            "Lower shield return",
            [
                [(x, y, z) for x in (a, b)]
                for a, b, y, z in [
                    (14, 86, -50, -62),
                    (13, 91, -57, -65),
                    (9, 95, -67, -76),
                    (3, 99, -81, -80),
                    (-1, 98, -90, -85),
                    (-2, 91, -99, -108),
                    (-3, 70, -113, -143),
                    (-6, 50, -123, -154),
                    (-6, 30, -138, -160),
                    (-6, 27, -185, -167),
                ]
            ],
            material("Rolled flange", "111215", .32, .52, .15, "paint"),
            carrier,
            flip=True,
            pos=(-10, 5, -24),
        )
        return_plate.modifiers.new("Sheet", "SOLIDIFY").thickness = 5
        bolt((34, -92, -167), carrier, 2, 10.1)
        pipe(
            "Pier lip",
            [
                (86, -50, -62),
                (91, -57, -65),
                (95, -67, -76),
                (99, -81, -80),
                (98, -90, -85),
                (91, -99, -108),
                (70, -113, -143),
            ],
            1.25,
            gun,
            side,
            bez=True,
        )
        disc("Pilot hole", (51, -36, -81.96), 3.6, 0.42, dark, carrier, 2, b=0.1)
        pipe(
            "Stamped reveal",
            [(51 + 19 * cos(i * pi / 32), 83 + 48.4 * sin(i * pi / 32), -82) for i in range(64)],
            1.2,
            gun,
            carrier,
            cycle=True,
        )
        pipe(
            "Fold return",
            [
                (99, 149, -82),
                (102, 119, -82),
                (101, 34, -82),
                (98, 3, -82),
                (95, -16, -82),
                (92, -36, -82),
                (86, -44, -82),
            ],
            1.45,
            rim,
            carrier,
            bez=True,
        )
        plate(
            "Return flange",
            [(155, -87), (141, -124), (-39, -137), (-39, -97), (3, -89), (109, -84)],
            0,
            97,
            6,
            gun,
            carrier,
            1.5,
        )
    else:
        plate(
            "Port carriage shield",
            [(8, 146), (52, 141), (52, 53), (45, -103), (90, -128), (90, -184), (14, -183)],
            2,
            -131,
            7,
            pan,
            side,
            1.5,
        )
        plate(
            "Port locating tab", [(177, 218), (227, 219), (230, 150), (182, 162)], 2, -164, 6, case, side, 2
        )
        for x in (187, 202, 217):
            disc("Punched tab", (x, 193, -160), 4, 1.2, dark, side, 2, b=0.2)
    # Folded bracket down the sides of the lower motor
    plate(
        "Stirrup",
        [
            (246, -58),
            (259, -64),
            (258, -258),
            (246, -289),
            (183, -297),
            (137, -285),
            (128, -255),
            (130, -233),
            (161, -228),
            (173, -253),
            (214, -252),
            (223, -232),
            (225, -107),
        ],
        2,
        -191,
        14,
        enamel,
        side,
        5,
    )
    pipe(
        "Stirrup turned lip",
        [
            (131, -225, -184),
            (136, -276, -183),
            (160, -294, -183),
            (239, -293, -183),
            (256, -269, -183),
            (255, -221, -183),
        ],
        2.8,
        gun,
        side,
        bez=True,
    )
    for x, y in [(145, -273), (223, -273), (241, -132)]:
        bolt((x, y, -183), side, 2, 9)
    if s == -1:
        disc("Clevis spacer", (171, 5, -104), 10, 42, core, side)
        for x in [142, 194]:
            ring("Spacer rim", (x, 5, -104), 13, 1.8, gun, side)
    else:
        pipe(
            "Return lead",
            [
                (191, -40, -143),
                (222, -79, -150),
                (228, -111, -151),
                (219, -145, -158),
                (216, -169, -185),
                (205, -221, -189),
                (176, -254, -231),
            ],
            3,
            red,
            side,
            bez=True,
        )


def chassis(par):
    # Allow the moving fork a full lower return stroke.
    # These rear components are set back relative to the swash bearings.
    # Rear bed and lower apron with an actual radial concave stamping
    base = [
        (-268, 215),
        (266, 215),
        (266, -290),
        (246, -324),
        (199, -330),
        (167, -316),
        (142, -299),
        (-30, -299),
        (-66, -320),
        (-212, -320),
        (-260, -296),
    ]
    plate("Carriage back", base, 2, -309, 14, pan, par, 4)
    box("Crossmember", (0, 212, -204), (540, 41, 63), enamel, par, 6)
    pipe("Top return", [(-263, 233, -173), (222, 233, -173), (255, 236, -185)], 2.1, gun, par)
    # A flat 3 mm wide ratchet band following the radiused crossmember.
    for x in [-163, -99]:
        outline = []
        for j in range(4):
            for a in np.linspace(j * pi / 2, (j + 1) * pi / 2, 8):
                outline.append(
                    (
                        212 + copysign(14.5, cos(j * pi / 2 + 0.4)) + 6.85 * cos(a),
                        -204 + copysign(25.5, sin(j * pi / 2 + 0.4)) + 6.85 * sin(a),
                    )
                )
        band = grid(
            "Tensioned tie", [[(x + t, y, z) for y, z in outline] for t in (-3.55, 3.55)], core, par, True
        )
        band.modifiers.new("Strap gauge", "SOLIDIFY").thickness = 1.25
        box("Ratchet latch", (x, 232, -175), (9.3, 7, 10), core, par, 1.4)
        box("Catch", (x, 233, -169.8), (6.8, 3, 2), wall, par, 0.55)
    plate(
        "Sill",
        [
            (-239, -268),
            (200, -269),
            (240, -297),
            (241, -326),
            (174, -327),
            (141, -306),
            (118, -299),
            (-72, -299),
            (-95, -313),
            (-239, -313),
        ],
        2,
        -171,
        18,
        pan,
        par,
        4,
    )
    for x in [-201, -144, 26, 161, 213]:
        disc("Punched hole", (x, -285, -161.8), 5.1, 1.2, dark, par, 2, 0.25)
        ring("Rolled burr", (x, -285, -161.3), 5.45, 0.5, gun, par, 2)
    box("Lower service panel", (0, -413, -311), (525, 208, 60), case, par, 15)
    # A recessed stamping with a planar surround and square outer fillet.
    rows = []
    for r, z, rect in [
        (0.01, 0, 0),
        (10, 1, 0),
        (19, 5, 0),
        (26, 11, 0),
        (30, 19, 0),
        (31, 23, 0),
        (32, 24, 0),
        (34, 24, 0),
        (47, 24, 0.8),
        (57, 24, 1),
        (60, 22, 1),
        (60, -8, 1),
    ]:
        row = []
        for j in range(96):
            x, y = cos(j * pi / 48), sin(j * pi / 48)
            rho = r * (1 - rect + rect / max(abs(x), abs(y)))
            row.append((113 + x * rho, -411 + y * rho, -278 + z))
        rows.append(row)
    bowl = material("Drawn recess", "343439", 0.51, 0.18, 0.05, "paint")
    pressing = grid("Square recessed pressing", rows, bowl, par, True, flip=True, sub=2)
    pressing.data.materials.append(material("Satin inset", "202124", .49, .14, .04, "paint"))
    for poly in pressing.data.polygons:
        if poly.index >= 7 * 96:
            poly.material_index = 1
    ring("Stamped throat", (113, -411, -254.7), 32.8, 0.40, case, par, 2)
    for s in (-1, 1):
        side = link("Drive pod", None, par)
        side.scale.x = s
        box("Bogey", (237, -43, -206), (55, 410, 73), case, side, 10)
        for y in (-202, 140):
            # Match the loaded tread of each idler to the stationary guide.
            carrier = link("Slide shoe", None, side, (0, 0, guide_z(y) + 22.8 + 177))
            disc("Guide shaft", (264, y, -177), 8.5, 103, steel, carrier)
            disc("Nylon idler", (303, y, -177), 22, 24, core, carrier, b=3.5)
            ring("Wheel ridge", (303, y, -177), 19, 2.9, wall, carrier)
            disc("Guide cap", (316, y, -177), 11, 4, zinc, carrier)
            box("Keeper plate", (217, y, -169), (29, 77, 66), enamel, carrier, 5)
            for a in (-1, 1):
                bolt((214, y + a * 26, -136), carrier, 2, 7)
        reduction(side, s)
    for s in (-1, 1):
        sub = link("Apron bracket", None, par, (0, 0, -42 if s > 0 else 0))
        sub.scale.x = s
        plate(
            "Base stiffener",
            [
                (106, -267),
                (122, -219),
                (136, -202),
                (169, -222),
                (176, -254),
                (191, -270),
                (226, -268),
                (232, -312),
                (202, -322),
                (151, -313),
                (109, -300),
            ],
            2,
            -155,
            13,
            lacquer,
            sub,
            4,
        )
        bolt((145, -288, -148), sub, 2, 9, True)
        pipe(
            "Fold at sill",
            [(119, -250, -147), (114, -285, -147), (125, -301, -147), (195, -314, -147)],
            2,
            gun,
            sub,
            bez=True,
        )
    box("Reducer bridge", (0, 9, -218), (103, 300, 86), case, par, 21)
    box("Worm drive", (0, -169, -243), (131, 162, 98), carbon, par, 18)
    box("Bearing clamp", (0, 114, -123), (109, 72, 51), lacquer, par, 15)
    pipe(
        "Wire sleeve",
        [
            (208, -55, -157),
            (223, -34, -180),
            (236, 84, -192),
            (211, 140, -146),
            (185, 160, -126),
            (170, 176, -130),
        ],
        5.2,
        cord,
        par,
        bez=True,
    )
    # The bound tail is tucked up against the underside of the sill.
    loom = link("Bottom loom", None, par, (0, 3, -7))
    # Helical strands, then slack fans at the bend. Pinched at two tie stations.
    line = np.array(
        [
            (-44, -273, -186),
            (-36, -312, -179),
            (-28, -342, -162),
            (-11, -333, -161),
            (14, -320, -165),
            (48, -320, -166),
            (87, -319, -169),
            (122, -325, -173),
            (142, -343, -170),
            (122, -349, -174),
            (88, -337, -167),
            (40, -334, -167),
            (8, -332, -161),
            (-9, -315, -171),
            (4, -282, -189),
        ]
    )
    rng = np.random.default_rng(908)
    for i, m in enumerate([red, blue, cord, green, cord, red, blue]):
        offset = rng.normal(size=line.shape) * [3.6, 5.4, 3.8]
        offset[[4, 6, 10, 12]] *= 0.06
        pt = spline(line + offset, 10)
        for j, p in enumerate(pt):
            a = i * pi * 2 / 7 + j * 0.126 + 0.59 * sin(j * 0.098)
            p[1] += 5.35 * cos(a)
            p[2] += 5.35 * sin(a)
        pipe("Service loop", pt, 1.9 if i != 5 else 2.25, m, loom)
    box("Socket body", (41, -327, -166), (34, 24, 21), cord, loom, 3)
    box("Harness lock", (43, -326, -153), (25, 11, 5), case, loom, 1.8)
    for x in (26, 31, 49, 55, 60):
        box("Moulded grip", (x, -327, -155), (2.2, 22, 5.8), carbon, loom, 1)
    for x, y, angle in [(12, -326, -0.26), (87, -328, 0.14)]:
        node = link("Loom clip", None, loom, (x, y, -166))
        node.rotation_euler.z = angle
        node.scale = (1, 1, 0.72)
        lathe("Loom tie", (0, 0, 0), [(-2.6, 14.5), (-2.6, 16), (2.6, 16), (2.6, 14.5)], core, node, 0, 40)
        box("Clip", (0, -13, 9), (7, 7, 7), core, node, 1.1)
    for x in [-217]:
        bolt((x, -293, -161), par, 2, 9)


def webbing(par, darkshot):
    from strap import section, pt
    top, bottom, path = section(spline, darkshot)
    surface = grid(
        "Twisted nylon web",
        [[pt(p, u) for u in np.linspace(-32, 32, 19)] for p in path],
        belt,
        par,
        flip=True,
    )
    surface.modifiers.new("Binding thickness", "SOLIDIFY").thickness = 2.1
    if darkshot:
        for x, y, face in [path[0][:3],path[-1][:3]]:
            z = guide_z(y)
            for sign in (-1, 1):
                box("Tension fork", (x + sign * 39, y, (z + face) / 2), (12, 30, face-z+19), pan, par, 3)
                bolt((x + sign * 37, y, face+14), par, 2, 6, True)
            box("Web anchor", (x, y, z), (96, 31, 31), enamel, par, 6)
            box("Tension shoe", (x, y, face+8), (90, 22, 12), gun, par, 4)
            box("Binding return", (x, y, face-8), (86, 24, 12), carbon, par, 3)
    for u in (-31, 31):
        pipe("Woven selvedge", [pt(p, u) for p in path], 1.32, belt, par)
    # Model the outer binding. Finer picks are resolved by the woven shader.
    # Low crown on the bound outer ribs. Avoid independent microscopic
    # yarn geometry in the projected subpixel range.
    paths("Edge cords", [[pt(p, u) for p in path] for u in (-28.5, 28.5)], 0.74, belt, par, res=1)


def build(root, materials, darkshot):
    globals().update(materials)
    global cup, nylon, plate_finish, burnish
    burnish = material("Tool burnish", "35373E", 0.45, 0.08, 0.03, "steel")
    plate_finish = material("Electrocoated pier", "0F1012", 0.27, 0.16, 0.10, "paint")
    nylon = material("Reinforced nylon", "101112", 0.263, 0.44, 0.18, "paint")
    cup = material("Cup return", "7034AF", 0.41, 0, 0.05, "rubber")
    rails = link("spine_rail", None, root)
    railset(rails, darkshot)
    webbing(rails, darkshot)
    car = link("carriage", None, rails)
    chassis(car)
    # The reference never exposes the Z linkage. Model a telescopic guide
    # only in the isolated cutaway where its function can actually be seen.
    slides = []
    if darkshot:
        for sign in (-1,1):
            along = link("Ram carrier", None, car, (sign*300,67,-200))
            along.scale.x = sign
            lathe("Z guide bush", (0,0,0), [(-42,11.7),(-42,15),(0,15),(0,11.7)],case,along,axis=2,bev=1.1)
            box("Guide foot",(-25,0,-14),(22,37,19),enamel,along,3)
            ring("Scraper seal", (0,0,-1),12.8,2,gun,along,2)
            tube = link("Piston sleeve", None,along)
            slides.append(tube)
            lathe("Sliding barrel",(0,0,0), [(-41,8.5),(-41,11),(7,11),(7,8.5)],zinc,tube,axis=2,bev=.6)
            ring("Rod seal", (0,0,6),10.5,1.5,case,tube,2)
            ram = link("Piston",None,along)
            slides.append(ram)
            disc("Ground Z rod",(0,0,-9),7.9,60,steel,ram,2)
            disc("Ram locknut",(0,0,12),11,7,zinc,ram,2,N=6)
            disc("Trunnion cross pin",(-37,0,23.4),10,89,gun,ram,0,b=1.7)
            disc("Guide eye",(0,0,23.4),14,20,carbon,ram,0)
            bolt((10,0,23.4),ram,0,7.8,True)
    arms = []
    spins = []
    for side in [-1, 1]:
        e = link("Left" if side < 0 else "Right", None, car)
        e.scale.x = side
        pivot = link("Swash bearing", None, e, rig["pivot"])
        arms.append(pivot)
        body = link("Rocker", None, pivot, -V(rig["pivot"]))
        spins.extend(rocker(body, side))

    def pose(frame, key=False, angles=None, **kw):
        s = state(frame, **kw)
        car.location = V(rig["offset"]) + V(s["travel"])
        for slide in slides:
            slide.location.z = s["depth"] * (.5 if "sleeve" in slide.name else 1.)
        for a, v in zip(arms, s["angles"] if angles is None else angles):
            a.location = V(rig["pivot"]) + V((0, 0, s["depth"]))
            a.rotation_mode = "QUATERNION"
            a.rotation_quaternion = Quaternion(V(v).normalized(), V(v).length)
        for o, r in zip(spins, s["spin"]):
            o.rotation_euler.x = r
        if key:
            car.keyframe_insert(data_path="location", frame=frame)
            for a in arms:
                a.keyframe_insert(data_path="rotation_quaternion", frame=frame)

    return pose
