"""R4 mechanical materials. Studio strip reflections and short-range depth occlusion."""

from compose import np, cv2, draw, clamp, col, smooth, blur
from trajectory import c0, paths


def pass3d(s, setup, keys, aa=1.5):
    h, w = round(s.h * aa), round(s.w * aa)
    buf = np.zeros((h, w, 7), "f")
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
        draw(buf, np.column_stack([p, n, piece["mat"], u]), piece["f"])
    y, x = np.where(buf[:, :, 0] > -1e4)
    z, a, b, c, mat, uy, uz = buf[y, x].T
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
    mark = 1 + 0.038 * np.cos(10 * arg + 0.19 * radius) + 0.014 * np.cos(22 * arg)
    mag = clamp(0.38 - 0.24 * a[pu] + 0.33 * b[pu] + 0.24 * c[pu])
    rgb[pu] = (
        col([82, 34, 176], mark)
        + col([71, 64, 79], mag * mark)
        + col([49, 54, 42], silk[pu])
        + col([90, 102, 76], strip[pu] ** 1.4)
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
    rgb[pu] += col([17, 18, 15], detail) + col([13, 9, 12], mark)
    sheen = (0.27 + band2 * 0.73) * clamp(0.3 + 0.7 * c)
    rgb += col([18, 22, 29], (mat == 22) * sheen)
    studio = np.exp(-(((X + 0.57 * Y - 0.64) / 0.119) ** 2)) + 0.68 * np.exp(
        -(((X - 0.29 * Y - 0.405) / 0.061) ** 2)
    )
    rgb += col([55, 59, 69], studio * ((mat == 22) * 0.85 + bright * 0.43) * clamp(c))
    rgb += col([25, 32, 44], (mat == 1) * band * band)
    rgb[pu] += col([41, 42, 34], softbox(-0.52, 0.65, 0.55, 21)[pu])
    rgb *= 1 - ao[:, None]
    out = np.zeros((h, w, 4), "f")
    out[y, x, :3] = rgb
    out[y, x, 3] = 1
    if aa != 1:
        out = cv2.resize(out, (s.w, s.h), interpolation=cv2.INTER_AREA)
    return out[:, :, :3], out[:, :, 3:4]


def combine(s, setup, tail):
    if not s.back:
        groups = ["arm0", "wheel0"] if s.macro else paths
        pixels, alpha = pass3d(s, setup, groups)
        s.pixels = pixels + s.pixels * (1 - alpha)
    else:
        body, mask = pass3d(s, setup, paths[:3])
        arm, amask = pass3d(s, setup, paths[3:])
        gate = blur(s.spine, 6)
        k = (0.759 - 0.53 * gate - 0.36 * blur(s.heat, 20))[:, :, None]
        p = s.pixels * (1 - mask * k) + body * k
        combined = arm + p * (1 - amask)
        if tail:
            # Fade the depth exception out to a fully occluding chassis.
            end = 0.21 * body + (1 - 0.21 * mask) * (arm + (body + s.pixels * (1 - mask)) * (1 - amask))
            combined += tail * (end - combined)
        s.pixels = combined
