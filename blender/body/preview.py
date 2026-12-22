"""Anatomy preview. Locked cameras, deterministic shading in material space."""

import sys, time
from compose import Scene, np, cv2, normals, norm, draw, smooth, col, rgb, blur, MUSCLE, OUT
from tissue import Setup
from surface import at
from trajectory import smooth as ease
from optics import combine

cv2.setNumThreads(2)
folder = OUT / "preview_stills"
folder.mkdir(exist_ok=True)


def shot(i):
    return "side" if i < 120 else "contact_macro" if i < 195 else "back"


class Preview(Scene):
    def __init__(self, S, which):
        super().__init__(S.parts, which, 0.5, True)
        self.setup = S
        self.dot = np.zeros_like(self.spine)
        j, i = np.ogrid[: self.h, : self.w]
        self.bg = rgb(1, 3, 7) + col(
            [6, 11, 18], np.exp(-((i / self.w - 0.51) ** 2 * 6.7 + (j / self.h - 0.39) ** 2 * 2.45))
        )
        self.pixels[:] = self.bg
        self.layer("bone", ["ribs", "pelvis", "girdle", "skull"])
        self.layer("sacrum", ["sacrum"])
        self.fixed = self.pixels.copy()

        # Spine and disc passes are static. Cache the premultiplied plate and transmission.
        def axial(k):
            self.pixels.fill(k)
            self.layer("spine", ["spine"])
            self.layer("disk", ["disk"])
            return self.pixels.copy()

        self.axial = axial(0)
        self.trans = ((axial(255) - self.axial) / 255)[:, :, :1].copy()
        self.spine = blur(self.spine, 1.25)
        if self.macro:
            # Plane through the near ridge, sampled as an inverse homography.
            x = -53
            uv = np.array([[10, 1230], [100, 1230], [100, 1440], [10, 1440]], "f")
            q = self.project(np.column_stack([np.full(4, x), uv]))
            mat = cv2.getPerspectiveTransform(q[:, :2].astype("f"), uv)
            self.yz = cv2.perspectiveTransform(np.stack(np.broadcast_arrays(i, j), 2).astype("f"), mat)
            self.rows = np.arange(1180, 1490, 0.25)
            self.coords = np.column_stack(
                [np.full_like(self.rows, x), np.zeros_like(self.rows), self.rows]
            )
            self.contour = at(S.maps["skin"], self.coords)
            self.inner = at(S.maps["muscle"], self.coords)
            # An illustrative fine reticulum, anchored at rest and compressed in depth.
            rng = np.random.default_rng(321)
            sub = cv2.Subdiv2D((0, 0, 512, 2048))
            for y0 in np.arange(12, 2047, 29):
                for x0 in np.arange(11, 511, 29):
                    xx, yy = rng.uniform(-10, 10, 2) + [x0, y0]
                    if 0 < xx < 512 and 0 < yy < 2048:
                        sub.insert((float(xx), float(yy)))
            mat = np.zeros((2048, 512), "uint8")
            for contour in sub.getVoronoiFacetList([])[0]:
                pts = cv2.approxPolyDP(contour, 0.13, True).astype("i")
                cv2.fillPoly(mat, [pts], int(rng.uniform(68, 120)))
                cv2.polylines(mat, [pts], True, 206, 2, cv2.LINE_AA)
            self.reticulum = blur(mat.astype("f"), 1.4) / 128 - 0.76

    def buffer(self, groups, patch=False):
        buf = np.zeros((self.h, self.w, 8), "f")
        buf[:, :, 0] = -1e5
        for e, p in self.parts.items():
            if p["kind"] not in groups:
                continue
            v, f = p["v"], p["f"]
            if "n" not in p:
                rest = v.copy()
                if e in self.setup.motion:
                    ix, pos, *_ = self.setup.motion[e]
                    rest[ix] = pos
                p["n"] = normals(rest, f, 4 if p["kind"] == "skin" else 1)
                p.setdefault("d", np.zeros(len(v), "f"))
            d = p["d"]
            if patch:
                if not self.back and e.endswith("M"):
                    continue
                f = f[(d[f] > 0.001).any(1)]
                if not len(f):
                    continue
            n = p["n"]
            if e in self.setup.motion:
                ix, pos, *_ = self.setup.motion[e]
                # Surface normal of y'=y-D(x,z) by inverse transpose.
                xx = ((pos[:, 0] + 160) * 4).round().astype("i")
                zz = ((pos[:, 2] - 750) * 4).round().astype("i")
                grad = self.grad
                n = n.copy()
                n[ix, 0] += n[ix, 1] * grad[0][zz, xx]
                n[ix, 2] += n[ix, 1] * grad[1][zz, xx]
                n[ix] = norm(n[ix])
            draw(buf, np.column_stack([self.project(v), n @ self.axes.T, v, d]), f)
        return buf

    def section_live(self):
        S = self.setup
        if self.macro:
            # Illustrative translucent subcutis between the solved surface and dorsal muscle.
            y, z = self.yz.transpose(2, 0, 1)
            ix = ((z - 1180) * 4).clip(0, len(self.rows) - 1.01)
            lo = ix.astype("i")

            def sample(data):
                return data[lo] + (data[lo + 1] - data[lo]) * (ix - lo).astype("f")

            d = at(S.delta, self.coords)
            depth = sample(self.contour - d) - y
            thickness = sample(np.clip(self.contour - self.inner - 0.52 * d, 9, 43))
            ratio = (depth / thickness).astype("f")
            cover = (
                smooth(-0.6, 0.4, depth) * smooth(1.19, 0.6, ratio) * (1 - 0.73 * blur(self.muscle, 4))
            )
            edge = np.exp(-((depth / 0.29) ** 2))
            tint = 1 + 0.088 * np.sin(6 * ratio + z * 0.48) + 0.047 * np.cos(33 * ratio + 0.12 * z)
            texture = cv2.remap(
                self.reticulum,
                ratio * 348 + 33 + 6 * np.sin(z * 0.85),
                9 * (z - 1240) + 7 * np.sin(9 * ratio),
                cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_REFLECT,
            )
            self.pixels += col([116, 85, 76], cover * tint * (0.72 + 0.13 * ratio + 0.189 * texture))
            self.pixels += col([24, 72, 104], cover * np.exp(-depth.clip(0) / 3))
            self.pixels += col([65, 148, 183], edge + 0.48 * blur(edge, 4))
            self.pixels = blur(self.pixels, 0.49)
            self.pixels *= 1 - col(
                [0.23, 0.21, 0.13], np.exp(-np.abs(depth) / 5.0) * sample(d / 7) * smooth(-0.2, 1, depth)
            )
        else:
            line = np.zeros_like(self.heat)
            centres = S.seq[self.frame][1]
            for k, x in enumerate([-53, -45]):
                z = centres[k, 2]
                h = np.arange(1030, 1461, 0.5)
                v = np.column_stack([x * np.ones_like(h), np.zeros_like(h), h])
                v[:, 1] = at(S.maps["skin"], v) - at(S.delta, v)
                q = self.project(v)
                for j in np.flatnonzero(abs(h - z) < 58):
                    val = ease((58 - abs(h[j] - z)) / 33)
                    cv2.line(
                        line,
                        tuple(np.rint(q[j, :2] * 16).astype(int)),
                        tuple(np.rint(q[j + 1, :2] * 16).astype(int)),
                        val,
                        1,
                        shift=4,
                    )
            self.pixels += col([48, 114, 170], 0.69 * blur(line, 0.54) + 0.38 * blur(line, 2.1))

    def render_at(self, i):
        S = self.setup
        q = S.pose(i, False)
        self.frame = i
        self.reveal = ease((i - 1) / 26)
        spine_in = self.anatomy = ease((i - 12) / 25)
        tail = ease((i - 275) / 24)
        self.pixels[:] = self.fixed
        self.heat.fill(0)
        self.lower.fill(0)
        self.dot.fill(0)
        self.silhouette.fill(0)
        self.muscle.fill(0)
        # Derivatives only over the swept patch.
        self.grad = [
            cv2.Sobel(S.delta, cv2.CV_32F, x, y, ksize=3, scale=0.5) for x, y in [(1, 0), (0, 1)]
        ]
        for k in MUSCLE:
            self.layer("muscle", [k])
        self.pixels = self.bg + (0.02 + 0.98 * ease((i - 6) / 28)) * (self.pixels - self.bg)
        self.pixels += spine_in * (self.axial - self.pixels * (1 - self.trans))
        self.layer("heat", MUSCLE, True)
        self.layer("skin", ["skin"])
        self.pixels += col([77, 188, 243], np.maximum(0, self.silhouette - blur(self.silhouette, 1.25)))
        warm = blur(self.heat, self.ppm * 3.5) * 0.71 + blur(self.heat, self.ppm * 10) * 0.42
        if self.back:
            warm = warm * 0.27 + 0.89 * blur(self.heat, 13 * self.ppm) ** 0.64
            warm += 0.96 * blur(self.lower, 15 * self.ppm) ** 0.64
        warm *= self.muscle * (1 - self.spine) * spine_in
        self.pixels += col([126, 61, 9], warm * (0.67 if self.macro else 1.17))
        self.pixels += col([9, 54, 98], abs(self.silhouette - blur(self.silhouette, 7.5)))
        if self.macro:
            self.pixels += blur(self.spine, 4)[:, :, None] * (
                blur(self.pixels, 1.36) * 0.88 - self.pixels
            )
        if self.back:
            self.pixels = self.bg * (1 - 0.74 * tail) + (1 - 0.97 * tail) * (self.pixels - self.bg)
        combine(self, S, tail)
        if not self.back:
            self.section_live()
        self.pixels += blur(np.maximum(self.pixels - 100, 0), 2.5) * 0.13
        self.pixels += blur(np.maximum(self.pixels - 67, 0), 9.5) * 0.12
        self.pixels = np.minimum(self.pixels, 235) + 20 * (
            1 - np.exp(-np.maximum(self.pixels - 235, 0) / 20)
        )
        assert np.isfinite(self.pixels).all()
        return np.clip(self.pixels[:, :, ::-1] + 0.5, 0, 255).astype("uint8"), q


def qc(n):
    S = Setup()
    scene = None
    images = []
    for i in [0, 56, 136, 158, 243, 299]:
        t = time.monotonic()
        if not scene or scene.name != shot(i):
            scene = Preview(S, shot(i))
        bgr, _ = scene.render_at(i)
        images.append(bgr)
        if i in [56, 158, 243]:
            cv2.imwrite(str(folder / (shot(i) + ".png")), bgr)
        print(i, round(time.monotonic() - t, 3), flush=True)
    sheet = np.vstack([np.hstack(images[i : i + 2]) for i in range(0, len(images), 2)])
    cv2.imwrite(
        str(OUT / f"preview_pass_{n:02d}.jpg"),
        cv2.resize(sheet, (1440, 1215), interpolation=cv2.INTER_AREA),
        [cv2.IMWRITE_JPEG_QUALITY, 95],
    )


if __name__ == "__main__":
    qc(int(sys.argv[1]))
