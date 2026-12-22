"""Attach leaders to visible triangles of the evaluated tyre, not to a proxy."""

import numpy as np
from mathutils import Vector

from film import CUTS, S


def contact(p, body, objects, tree, centres, halves):
    s = p.shot
    if s not in (2, 3, 4, 5) or not CUTS[s] + 1 < p.i < CUTS[s + 1] - 2:
        return
    assert not p.cover
    k = 2 if s in (3, 4) else 0
    target = body[k]
    centre = p.xy(p.anchors[k])
    side = 1 if s == 3 else -1
    eye = Vector(p.eye)
    lens = 960 * p.distance / p.width
    principal = [480, 270] + p.shift / 2

    def ray(xy):
        x, y = xy - principal
        return Vector(np.array([x, -y, -lens]) @ p.basis).normalized()

    # Scan horizontally inward onto the selected shoulder. A fixed screen
    # ordinate avoids vertex hopping as the rim rotates or tilts.
    scale = lens / ((p.eye - p.anchors[k]) @ p.basis[2])
    # The left rim has a white specular streak near its equator. Aim on
    # the purple shoulder below that streak, even at the end of the zoom.
    line = centre + [0, {2: 18, 3: 46, 4: 36, 5: 36}[s] * scale]
    tyre = tree(target)

    def cast(dx):
        return tyre.ray_cast(eye, ray(line + [side * dx, 0]))[0]

    start = next(dx for dx in np.linspace(94 * scale, 0, 48) if cast(dx) is not None)
    lo, hi = start, start + 2.1 * scale
    for _ in range(13):
        mid = (lo + hi) * 0.5
        if cast(mid) is None:
            hi = mid
        else:
            lo = mid
    # In the reference orientation the outside arm periodically masks the
    # right shoulder. Follow a fixed offset from the pin instead of switching
    # lobes or chasing the changing projected width of the shoulder.
    if s == 3:
        q = cast(-7 * scale)
    else:
        inset = {2: 6.5, 4: 6.5, 5: 9.5}[s]
        q = cast(lo - inset)
    assert q is not None
    xy = p.xy(np.array(q))
    d = ray(xy)
    # Independent line-of-sight test of all renderable meshes up to the dot.
    # During each labelled shot the panel mesh has alpha zero everywhere.
    a = (centres - halves - p.eye) / np.asarray(d)
    b = (centres + halves - p.eye) / np.asarray(d)
    near = np.minimum(a, b).max(axis=1)
    far = np.maximum(a, b).min(axis=1)
    distance = (q - eye).length
    occluders = []
    for j in np.where((near <= far) & (near < distance) & (far > 0))[0]:
        o = objects[j][0]
        if (
            j == target
            or o.hide_render
            or not o.visible_camera
            or o.name == "Translucent backrest"
        ):
            continue
        if tree(j).ray_cast(eye, d, distance - 0.02)[0] is not None:
            occluders.append(o.name)
    # Rounding at the export resolution must not leave the component either.
    rounded = tyre.ray_cast(eye, ray(np.round(xy)))[0]
    assert rounded is not None
    miss = tyre.find_nearest(q)[3] * S * 1000
    return {
        "frame": p.i,
        "target": objects[target][0].name,
        "world": list(q),
        "uv": xy.tolist(),
        "inset_px": float(lo - abs(xy[0] - centre[0])),
        "surface_mm": miss,
        "rounded_px": float(np.linalg.norm(xy - np.round(xy))),
        "blocked": occluders,
    }
