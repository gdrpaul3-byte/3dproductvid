"""Deterministic layered anatomy renderer. All passes use the calibrated 3D camera.
Run with system Python (NumPy, OpenCV). Only chair passes come from Cycles.
"""

import json
import sys
import time

import cv2
import numpy as np
from atlas import CACHE, MUSCLE, OUT, load
from surface import at, draw, field
from views import camera

cv2.setNumThreads(4)
np.seterr(over="ignore", invalid="ignore", divide="ignore")
shots = ["side", "back", "contact_macro", "side_low", "style_b"]


def clamp(a):
    return np.clip(a, 0, 1)


def smooth(a, b, x):
    t = clamp((x - a) / (b - a))
    return t * t * (3 - 2 * t)


def rgb(r, g, b):
    return np.array([r, g, b], dtype="f")


def col(c, k):
    return np.asarray(k, dtype="f")[..., None] * np.asarray(c, dtype="f")


def norm(v):
    return v / np.maximum(1.0e-9, np.linalg.norm(v, axis=-1, keepdims=True))


def normals(v, f, smooth_steps):
    a, b, c = v[f.T]
    fn = norm(np.cross(b - a, c - a))

    def add(faces):
        return np.array(
            [sum(np.bincount(idx, weights=u, minlength=len(v)) for idx in f.T) for u in faces.T],
            dtype="f",
        ).T

    n = norm(add(fn))
    for _ in range(smooth_steps):
        n = norm(add(n[f[:, 0]] + n[f[:, 1]] + n[f[:, 2]]))
    return n


def blur(a, r):
    factor = max(1, int(r / 5))
    h, w = a.shape[:2]
    if factor > 1:
        a = cv2.resize(a, (w // factor, h // factor), interpolation=cv2.INTER_AREA)
    a = cv2.GaussianBlur(a, (0, 0), r / factor)
    if factor > 1:
        a = cv2.resize(a, (w, h))
    return a


def plate(name, layer, h, w):
    a = cv2.imread(str(CACHE / f"{name}_{layer}.png"), cv2.IMREAD_UNCHANGED)
    a = cv2.resize(a, (w, h), interpolation=cv2.INTER_LANCZOS4).astype("f")
    return a[:, :, 2::-1], a[:, :, 3:4] / 255


class Scene:
    def __init__(self, parts, shot, scale, preview=False):
        self.preview = preview
        self.name = shot
        self.macro = shot == "contact_macro"
        self.back = shot == "back"
        self.which = "low" if shot == "side_low" else "high"
        if not preview:
            check = json.loads((OUT / (self.which + ".json")).read_text())
            assert check["intersections"] == {} and not check["internal"], (
                "Run the BVH checks before rendering"
            )
            self.contacts = json.loads((OUT / (self.which + "_pressure.json")).read_text())["rollers"]
            self.changes = np.load(CACHE / f"{self.which}_skin.npz")
        self.h, self.w = round(1080 * scale), round(1920 * scale)
        self.scale = scale
        self.parts = parts
        eye, axes, width, dist = camera(shot, preview)
        self.eye = eye.astype("f")
        self.axes = axes.astype("f")
        self.ppm = self.w / width
        self.f = self.ppm * dist
        self.dist = dist
        self.pixels = np.zeros((self.h, self.w, 3), dtype="f")
        self.silhouette = np.zeros((self.h, self.w), dtype="f")
        self.heat = np.zeros_like(self.silhouette)
        self.muscle = np.zeros_like(self.silhouette)
        self.lower = np.zeros_like(self.silhouette)
        self.spine = np.zeros_like(self.silhouette)
        self.depth = np.zeros_like(self.silhouette) - 1e5

    def project(self, v):
        u, t, z = ((v - self.eye) @ self.axes.T).T
        k = -self.f / z
        return np.column_stack([self.w * 0.5 - 0.5 + u * k, self.h * 0.5 - 0.5 - t * k, z, -1 / z])

    def buffer(self, groups, patch=False):
        buf = np.zeros((self.h, self.w, 8), dtype="f")
        buf[:, :, 0] = -1e5
        for e, p in self.parts.items():
            if p["kind"] not in groups:
                continue
            skin = p["kind"] == "skin"
            if e in self.changes.files:
                v, f, d = (self.changes[e + k] for k in ["", "f", "d"])
            else:
                v, f = p["v"], p["f"]
                d = np.zeros(len(v), dtype="f")
            if patch:
                if not self.back and e.endswith("M"):
                    continue
                f = f[d[f].max(axis=1) > 0.001]
            if not len(f):
                continue
            n = normals(v, f, 4 if skin else 1)
            draw(buf, np.column_stack([self.project(v), n @ self.axes.T, v, d]), f)
        return buf

    def layer(self, kind, groups, patch=False):
        buf = self.buffer(groups, patch)
        j, i = np.where(buf[:, :, 0] > -1e4)
        if len(i) == 0:
            return
        z, nx, ny, nz, x, y, h, d = buf[j, i].T
        side = np.where(nz > 0, 1.0, -1.0).astype("f")
        nx, ny, nz = nx * side, ny * side, nz * side
        rim = (1 - nz) ** 2
        key = clamp(0.43 - 0.42 * nx + 0.45 * ny + 0.20 * nz)
        spec = (
            clamp(-0.42 * nx + 0.68 * ny + 0.601 * nz) ** 18
            + 0.6 * clamp(0.875 * nx + 0.26 * ny + 0.41 * nz) ** 29
        )
        mask = smooth(770, 905, h) * smooth(1570, 1485, h)
        mask *= 1 - smooth(1410, 1490, h) * smooth(-68, -116, y)
        back = self.pixels[j, i]
        if kind == "skin":
            clarity = 1 - 0.86 * self.spine[j, i] * (self.anatomy if self.preview else 1.0)
            # Surface grid. Use rest positions so that dots follow pressure.
            dot_scale = 4.9
            # Dorsal and flank charts. The side chart avoids polar stretch at the arm.
            u = (
                (x + 0.00041 * x * (h - 1200) + 0.17 * (y + d))
                if self.back
                else (y + d + 0.00042 * (h - 1240) ** 2 + 0.21 * x)
            )
            u /= dot_scale
            v = (h + 0.00062 * x**2 + 0.031 * (y + d)) / dot_scale
            r2 = (u - np.round(u)) ** 2 + (v - np.round(v)) ** 2
            dot = np.exp(-r2 / 0.008)
            if self.preview:
                # Gaussian pixel footprint at half resolution. Stay in rest-space UV.
                sigma = 0.008 if self.macro else (0.017 if self.back else 0.024)
                dot = np.exp(-r2 / sigma) * (0.83 if self.back else 0.65)
                self.dot[j, i] = dot * smooth(0.15, 0.72, nz) * mask
                dot *= self.reveal
            coverage = smooth(0.075, 0.63, nz)
            fresnel = (1 - nz) ** 2.55
            glow = (
                col([3, 13, 27], 0.52 + 0.37 * key)
                + col([35, 110, 184], fresnel)
                + col([13, 53, 96], spec * 0.43)
            )
            if self.name != "style_b":
                glow += col(
                    [65, 146, 206], dot * (0.37 + 0.6 * key) * coverage * (0.43 if self.macro else 1.0)
                )
            glow *= clarity[:, None]
            if self.macro:
                glow *= 0.53
            self.silhouette[j, i] = mask * (0.25 if self.macro else 1.0)
            result = back * col([0.94, 0.95, 0.99], 1 - 0.18 * fresnel) + glow
        elif kind == "muscle":
            # Material-space fibre modulation only. Displacement drives the local amber wash.
            self.muscle[j, i] = mask
            s = np.sin(0.083 * h + 0.16 * x) + 0.002 * (h - 1150)
            u0 = 1.8 * x + 2.6 * y + 0.32 * h + 1.6 * s
            fibers = 1 + 0.062 * np.sin(u0) + 0.035 * np.sin(3.3 * u0 + 0.02 * h)
            factor = 0.48 if groups == ["erector"] else 0.34
            if self.back:
                factor += 0.067
            if self.macro:
                factor += 0.04
            a = factor * (0.56 + 0.38 * key + 0.39 * rim)
            c = (
                col([160, 63, 38], (0.54 + 0.63 * key) * fibers)
                + col([111, 58, 37], rim)
                + col([109, 78, 54], spec * 0.56)
            )
            result = back * (1 - a[:, None]) + c * a[:, None]
        elif kind == "heat":
            lower = smooth(
                1230 if self.which == "high" else 1100, 1190 if self.which == "high" else 1060, h
            )
            target = 2.95 - 1.63 * lower if self.which == "high" else 3.45
            hot = smooth(0.0, target, d) ** 0.48 * (1 - 0.97 * self.spine[j, i])
            if self.preview:
                hot = (
                    self.anatomy
                    * smooth(0.02, 3.85 if self.macro else 3.1, d) ** 0.62
                    * (1 - 0.99 * self.spine[j, i])
                )
            self.heat[j, i] = hot
            self.lower[j, i] = hot * lower
            result = back + col([66, 35, 5], hot * (0.69 + 0.31 * key))
        elif kind == "bone":
            depth = clamp((z + self.dist + 165) / 260)
            lum = 0.32 + 0.64 * key + 0.8 * rim + 0.33 * spec
            k = (0.112 + 0.10 * depth) * lum
            if not self.back:
                k *= 1 - 0.43 * smooth(130, 165, np.abs(x))
            if self.macro:
                k *= 0.55
            result = back * (1 - k[:, None] * 0.24) + col([106, 162, 197], k)
        else:
            # Short range screen-space occlusion at the facet joints and transverse processes.
            ao = np.zeros_like(z)
            for m in range(18):
                a = m * 2.4
                r = self.ppm * (1.8 + (m % 5) * 2.1)
                q = (
                    buf[
                        (j + round(r * np.sin(a))).clip(0, self.h - 1),
                        (i + round(r * np.cos(a))).clip(0, self.w - 1),
                        0,
                    ]
                    - z
                )
                ao += smooth(0.6, 6, q) * smooth(39, 21, q) / 18
            l = clamp((0.05 + 0.92 * key) * (1 - 1.17 * ao))
            if kind == "spine":
                self.depth[j, i] = z
            if kind == "disk":
                alpha = 0.19 if not self.back else 0.16
                mask *= alpha + (1 - alpha) * smooth(-1.5, 0.5, z - self.depth[j, i])
            if kind in ("spine", "disk"):
                self.spine[j, i] = 1
            if kind == "disk":
                c = col([245, 199, 83], 0.48 + 0.55 * l) + col([50, 46, 47], spec + rim)
                k = 0.83
            else:
                c = (
                    col([167, 205, 225], 0.13 + 0.82 * l)
                    + col([130, 170, 190], rim)
                    + col([113, 131, 134], spec)
                )
                c += col([23, 55, 78], clamp(0.74 * nx - 0.38 * ny + 0.42 * nz) ** 3)
                c += col([18, 24, 28], clamp(nz) ** 6)
                k = 0.82 if kind == "spine" else 0.48
                # Back-scatter and grazing reflection, accent on the thinner edges.
                flash = clamp(-0.87 * nx - 0.32 * ny + 0.38 * nz) ** 16
                c += col([52, 81, 107], flash) + col([9, 15, 19], (1 - l) * nz)
            result = back * (1 - k) + c * k
        self.pixels[j, i] = back + (result - back) * mask[:, None]

    def section(self):
        # Trace a sagittal sample of the pressed skin through the near tread.
        skin = field([(self.changes["FJ2810"], self.changes["FJ2810f"])])
        line = np.zeros_like(self.heat)
        width = (2.0 if self.macro else 1.05) * self.scale
        film = np.zeros_like(line)
        for point in self.contacts[:2]:
            x, _y, z = point["point"]
            axis = np.arange(z - 79, z + 79, 0.25)
            verts = np.column_stack([np.full_like(axis, x), np.zeros_like(axis), axis])
            verts[:, 1] = at(skin, verts)
            q = self.project(verts)
            # A translucent ribbon on the inside of the surface under pressure.
            if self.macro:
                inner = verts.copy()
                inner[:, 1] -= 29
                band = np.vstack([q[:, :2], self.project(inner)[::-1, :2]])
                cv2.fillPoly(film, [np.rint(band).astype("i")], 1.0)
            for idx in range(len(q) - 1):
                e = abs(axis[idx] - z)
                val = smooth(76, 25, e)
                cv2.line(
                    line,
                    tuple(np.round(q[idx, :2] * 16).astype(int)),
                    tuple(np.round(q[idx + 1, :2] * 16).astype(int)),
                    float(val),
                    max(1, round(width)),
                    shift=4,
                )
        power = 0.79 if self.macro else 0.56
        if self.macro:
            # Continuous attenuation across the subcutaneous field.
            t = cv2.distanceTransform((line < 0.001).astype("uint8"), cv2.DIST_L2, 5) / self.ppm
            film *= 0.54 * np.exp(-t / 2.2) + 0.46 * np.exp(-t / 12)
            self.pixels += col([49, 126, 156], blur(film, 1.25 * self.scale))
            self.pixels += col([35, 47, 55], blur(film, 14 * self.scale))
            self.pixels += col([17, 28, 30], np.exp(-t / 1.15))
        self.pixels += col(
            [67, 161, 215], power * (blur(line, 0.6 * self.scale) + 0.72 * blur(line, 4 * self.scale))
        )

    def render(self):
        j, i = np.ogrid[: self.h, : self.w]
        radial = np.exp(-((i / self.w - 0.51) ** 2 * 6.7 + (j / self.h - 0.39) ** 2 * 2.45)).astype("f")
        self.pixels[:] = rgb(1, 3, 7) + col([6, 11, 18], radial)
        self.layer("bone", ["ribs", "pelvis", "girdle", "skull"])
        self.layer("sacrum", ["sacrum"])
        for k in MUSCLE:
            self.layer("muscle", [k])
        self.layer("spine", ["spine"])
        self.layer("disk", ["disk"])
        self.spine = blur(self.spine, self.scale * 2.7)
        self.layer("heat", MUSCLE, True)
        self.layer("skin", ["skin"])
        edge = np.maximum(0, self.silhouette - blur(self.silhouette, 2.5 * self.scale))
        self.pixels += col([77, 188, 243], edge)
        # Attenuate the colour at the muscle boundary. The four centres are
        # determined by the pressed vertices, never painted into screen space.
        charge = blur(self.heat, self.ppm * 3.5)
        soft = blur(self.heat, self.ppm * 10.5)
        tissue = blur(self.muscle, self.scale * 1.2) * (1 - self.spine)
        pulse = (charge * 0.69 + soft * 0.38) * tissue
        if self.back:
            pulse = 0.39 * pulse + blur(self.heat, 14 * self.ppm) ** 0.72 * tissue * 0.80
            pulse += blur(self.lower, 15 * self.ppm) ** 0.56 * tissue * 1.14
        elif self.macro:
            pulse *= 0.68
        elif self.which == "high":
            pulse += 0.77 * blur(self.lower, 5 * self.ppm) ** 0.7 * tissue
        self.pixels += col([126, 61, 9], pulse)
        self.pixels += col([26, 9, 2], soft)
        if self.macro:
            # Narrow focus on the contact, retain crisp actual muscle and pressure profiles.
            outside = smooth(0.05, 0.91, self.spine)
            mix = blur(outside, 7 * self.scale)[:, :, None]
            self.pixels += mix * (blur(self.pixels, 2.9 * self.scale) * 0.88 - self.pixels)
            self.pixels = blur(self.pixels, 0.62 * self.scale)
        self.pixels += col([9, 54, 98], np.abs(self.silhouette - blur(self.silhouette, 15 * self.scale)))

        shot = "side" if self.name == "style_b" else self.name
        mech, alpha = plate(shot, "all", self.h, self.w)
        if self.back:
            ghost = (0.38 - 0.22 * self.silhouette - 0.09 * self.spine).clip(0.08, 0.38)
            alpha *= ghost[:, :, None]

        # Increase chroma on the cast lilac treads, keep steel neutral.
        def chroma(c):
            k = smooth(12, 58, c[:, :, 2] - c[:, :, 1]) * smooth(-5, 10, c[:, :, 0] - c[:, :, 1])
            c[:] *= 1 - col([0.13, 0.27, 0.015], k)
            return c

        mech = chroma(mech)
        self.pixels = self.pixels * (1 - alpha) + mech * alpha
        if self.back:
            c, a = plate(shot, "arm", self.h, self.w)
            a *= 0.95 - 0.33 * self.spine[:, :, None]
            self.pixels = self.pixels * (1 - a) + c * a
            c, a = plate(shot, "wheels", self.h, self.w)
            c = chroma(c)
            self.pixels = self.pixels * (1 - a) + c * a
        if not self.back:
            self.section()
        self.pixels += blur(np.maximum(self.pixels - 100, 0), 5 * self.scale) * 0.13
        self.pixels += blur(np.maximum(self.pixels - 67, 0), 19 * self.scale) * 0.12
        # Gentle roll-off on the specular peaks.
        self.pixels = (
            235
            + np.minimum(self.pixels - 235, 0)
            + 20 * (1 - np.exp(-np.maximum(self.pixels - 235, 0) / 20))
        )
        self.changes.close()
        return self.pixels


def sheet(images, number):
    w = 768
    h = w * 9 // 16

    def scaled(n, s=1):
        return cv2.resize(images[n], (w * s, h * s), interpolation=cv2.INTER_AREA)

    tile = np.vstack(
        [
            scaled("side", 2),
            np.hstack([scaled("back"), scaled("contact_macro")]),
            np.hstack([scaled("side_low"), scaled("style_b")]),
        ]
    )
    cv2.imwrite(str(OUT / f"pass_{number:02d}.jpg"), tile, [cv2.IMWRITE_JPEG_QUALITY, 95])
    if number >= 5:
        cv2.imwrite(str(OUT / "contact_sheet.jpg"), tile, [cv2.IMWRITE_JPEG_QUALITY, 95])


if __name__ == "__main__":
    number = int(sys.argv[1])
    scale = float(sys.argv[2])
    parts = load()
    results = {}
    images = {}
    for shot in sys.argv[3:] or shots:
        t = time.perf_counter()
        scene = Scene(parts, shot, scale)
        frame = scene.render()
        if scale > 1:
            frame = cv2.resize(frame, (1920, 1080), interpolation=cv2.INTER_AREA)
        # Sub-LSB monochrome dither for dark gradients.
        grain = np.random.default_rng(171).normal(0, 0.42, frame.shape[:2]).astype("f")
        bgr = np.clip(frame[:, :, ::-1] + 0.5 + grain[:, :, None], 0, 255).astype("uint8")
        images[shot] = bgr
        cv2.imwrite(str((OUT if number >= 5 else CACHE) / f"{shot}.png"), bgr)
        results[shot] = round(time.perf_counter() - t, 3)
        print(shot, results[shot], flush=True)
        del scene, frame
    if len(images) == 5:
        sheet(images, number)
    with (OUT / "passes.jsonl").open("a") as f:
        f.write(json.dumps(dict(iteration=number, scale=scale, seconds=results)) + "\n")
