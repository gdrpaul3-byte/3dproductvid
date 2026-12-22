"""R4 mechanical materials. Studio strip reflections and short-range depth occlusion."""

from compose import np, draw, clamp, col, smooth
from trajectory2 import c0


def equipment(s, keys, ghost=False):
    setup = s.setup
    aa = 1
    h, w = round(s.h * aa), round(s.w * aa)
    buf = np.zeros((h, w, 8), "f")
    buf[:, :, 0] = -1e5
    for key in keys:
        piece = setup.mesh[key]
        v = setup.v[key]
        rot = setup.seq[s.frame][0][key][0]
        n = piece["n"] @ (s.axes @ rot).astype("f").T
        p = s.project(v)
        p[:, :2] = (p[:, :2] + 0.5) * aa - 0.5
        if key.startswith("wheel"):
            # Fixed angular material coordinates on the actual spinning mesh.
            u = piece["v"][:, 1:] - c0[int(key[-1]), 1:].astype("f")
        else:
            u = np.zeros((len(v), 2), "f")
        idcode = (
            (1 + int(key[-1]))
            if key.startswith("wheel")
            else (5 if key == "track" else 6 if key == "car" else 7 if key == "belt" else 0)
        )
        draw(buf, np.column_stack([p, n, piece["mat"], u, np.full(len(u), idcode, "f")]), piece["f"])
    y, x = np.where(buf[:, :, 0] > -1e4)
    z, a, b, c, mat, uy, uz, group = buf[y, x].T
    length = np.sqrt(a * a + b * b + c * c)
    a, b, c = [d / np.maximum(0.0001, length) for d in (a, b, c)]
    mat = mat.round().astype("i")
    # Rim and long studio panels on the satin finish.
    f = (1 - abs(c)) ** 3
    r = 2 * c * a
    t = 2 * c * b
    u = 2 * c * c - 1

    def softbox(x, y, z, fall):
        return clamp((x * r + y * t + z * u) / np.sqrt(x * x + y * y + z * z)) ** fall

    light = (
        softbox(-0.75, 0.84, 0.36, 6)
        + softbox(0.94, 0.35, -0.42, 9) * 0.86
        + softbox(-0.36, -0.75, 0.45, 15) * 0.64
    )
    strip = (
        softbox(-0.62, 0.98, -0.38, 25)
        + softbox(0.88, 0.2, 0.47, 36) * 0.76
        + softbox(-0.83, -0.48, 0.48, 48) * 0.75
    )
    silk = softbox(0.35, -0.8, -0.2, 7) * 0.43 + softbox(-0.6, 0.58, 0.86, 4)
    bright = np.isin(mat, [2, 3, 5, 13, 24])
    ao = np.zeros(len(x), "f")
    for j in range(10):
        radius = s.ppm * aa * (1.4 + j % 4 * 2.25)
        d = (
            buf[
                (y + round(radius * np.sin(j * 2.4))).clip(0, h - 1),
                (x + round(radius * np.cos(j * 2.4))).clip(0, w - 1),
                0,
            ]
            - z
        )
        ao += smooth(0.4, 6, d) * smooth(44, 20, d) * 0.065
    base = 14 + 11 * b + 9 * c + 36 * light + 15 * silk + 64 * strip + 57 * f
    base = np.where(mat == 1, base + 12 + 28 * light + 24 * silk, base)
    base = np.where(np.isin(mat, [8, 10]), 9 + 0.58 * base, base)
    base = np.where(bright, 70 + 45 * b + 38 * c + 89 * light + 72 * strip + 83 * f, base)
    base = np.where(mat == 9, 190 + 21 * b + 16 * c + 44 * light + 11 * strip + 20 * f, base)
    rgb = col([0.86, 0.946, 1.08], base) + col([5, 9, 15], clamp(0.3 - b) * 0.75)
    pu = mat == 23
    arg = np.arctan2(uz[pu], uy[pu])
    radius = np.hypot(uy[pu], uz[pu])
    mark = 1 + 0.065 * np.cos(9 * arg + 0.091 * radius) + 0.023 * np.cos(18 * arg)
    mag = clamp(0.38 - 0.24 * a[pu] + 0.33 * b[pu] + 0.24 * c[pu])
    rgb[pu] = (
        col([82, 34, 176], mark)
        + col([71, 64, 79], mag * mark)
        + col([49, 54, 42], silk[pu])
        + col([67, 71, 57], strip[pu] ** 1.4)
        + col([50, 65, 72], f[pu])
    )
    # Projected strip lighting from the left and below the rail.
    X = x.astype("f") / w
    Y = y.astype("f") / h
    band = np.exp(-(((1.35 * X + 0.64 * Y - 1.04) / 0.193) ** 2))
    band2 = np.exp(-(((X - 0.34 * Y - 0.32) / 0.125) ** 2))
    matblack = ~(pu | bright | (mat == 9))
    sheen = (14 + 39 * band + 21 * band2) * (0.27 + 0.73 * abs(c)) ** 2
    sheen *= np.where(mat == 1, 1.46, np.where(mat == 8, 0.35, 0.84))
    rgb += col([0.71, 0.89, 1.16], matblack * sheen)
    rgb += col([0.86, 0.94, 1.03], bright * (19 + 26 * band2 + 17 * band))
    # Circumferential low-relief polyurethane finish. No graphics on the tread.
    detail = (
        (clamp(np.cos(14 * arg + 0.08 * radius)) ** 15 - 0.24)
        * smooth(19, 21, radius)
        * smooth(27, 24, radius)
    )
    rgb[pu] += col([11, 14, 12], detail) + col([13, 9, 12], mark)
    sheen = (0.27 + band2 * 0.73) * clamp(0.3 + 0.7 * c)
    rgb += col([18, 22, 29], (mat == 22) * sheen)
    studio = np.exp(-(((X + 0.57 * Y - 0.64) / 0.119) ** 2)) + 0.68 * np.exp(
        -(((X - 0.29 * Y - 0.405) / 0.061) ** 2)
    )
    rgb += col([55, 59, 69], studio * ((mat == 22) * 0.85 + bright * 0.43) * clamp(c))
    rgb += col([25, 32, 44], (mat == 1) * band * band)
    rgb[pu] += col([41, 42, 34], softbox(-0.52, 0.65, 0.55, 21)[pu])
    rgb *= 1 - ao[:, None]

    # A set of shallow, unequal moulded flutes on the rotating polyurethane
    # side wall plus satin knurling on the recessed moving hub. Fixed pins stay plain.
    phase = 9 * arg + 0.077 * (radius - 22) + 0.42 * np.sin(2 * arg)
    window = smooth(18, 20, radius) * smooth(29, 25, radius)
    relief = clamp(np.cos(phase)) ** 10 - 0.94 * clamp(np.cos(phase - 0.75)) ** 10
    rgb[pu] += col([38, 39, 30], relief * window)
    rgb[pu] += col([11, 13, 18], window * np.sin(2 * arg))
    pom = (mat == 9) & (np.rint(group) >= 1) & (np.rint(group) <= 4)
    polar = np.arctan2(uz[pom], uy[pom])
    r_h = np.hypot(uy[pom], uz[pom])
    rgb[pom] -= col(
        [56, 51, 42],
        smooth(11.5, 13, r_h)
        * smooth(16, 15, r_h)
        * clamp(np.cos(7 * polar + 0.32 * np.sin(polar))) ** 4,
    )
    out = np.zeros((h, w, 5), "f")
    out[:, :, 0] = -1e5
    if ghost:
        ids = group.round().astype("i")
        # Fixed opacity by part and finish, independent of the bones and time.
        alpha = np.where(ids == 5, 0.83, np.where(ids == 7, 0.18, 0.34)).astype("f")
        alpha += 0.11 * f
        alpha += 0.08 * bright
        if not s.back:
            alpha = np.where(ids == 7, 0.42, 0.95).astype("f")
        alpha = clamp(alpha)
        rgb *= np.where((ids == 6) & bright, 0.81, 1)[:, None]
    else:
        ids = group.round().astype("i")
        alpha = np.ones_like(z)
        s.tread = np.zeros((h, w), "uint8")
        s.tread[y[pu], x[pu]] = ids[pu]
        s.rollers = np.zeros((h, w), "uint8")
        s.rollers[y, x] = np.where(ids <= 4, ids, 0)
    out[y, x, 0] = z
    out[y, x, 1:4] = rgb * alpha[:, None]
    out[y, x, 4] = alpha
    return out
