"""V4. Shot-locked cameras, rest-space materials, filtered dot coverage."""

import time, sys
import numpy as np
import cv2
from compose import Scene, smooth, clamp, blur, col, rgb, MUSCLE
from atlas import OUT
from camera4 import shot,camera
from compose import normals, norm, draw
from trajectory4 import paths
from tissue4 import Setup

from surface import at
from optics4 import equipment
import depth2

cv2.setNumThreads(2)
folder = OUT / "preview_v4_stills"
folder.mkdir(exist_ok=True)


def empty():
    a = np.zeros((540, 960, 5), "f")
    a[:, :, 0] = -1e5
    return a


def plate(z, j, i, c, a):
    p = empty()
    p[j, i, 0] = z
    p[j, i, 4] = a
    p[j, i, 1:4] = c * a[:, None]
    return p


class View(Scene):
    def __init__(self, S, name):
        Scene.__init__(self, S.parts, name, 0.5, True)
        self.setup = S
        self.dot = np.zeros((540, 960), "f")
        self.j, self.i = np.ogrid[: self.h, : self.w]
        self.bg = np.ascontiguousarray(
            rgb(3, 7, 12)
            + col(
                [8, 13, 17], np.exp(-((self.i / 960 - 0.54) ** 2 * 7.4 + (self.j / 540 - 0.47) ** 2 * 5.8))
            )
        )
        self.fixed_dot = None

    def buffer(self, groups):
        # Pass the undeformed BP coordinates as perspective-correct material
        # attributes. Geometry and depth still come from the pressed surface.
        buf = np.zeros((540, 960, 8), "f")
        buf[:, :, 0] = -1e5
        for e, p in self.parts.items():
            if p["kind"] not in groups:
                continue
            v, f = p["v"], p["f"]
            if "rest" not in p:
                rest = v.copy()
                if e in self.setup.motion:
                    ix, pos, *_ = self.setup.motion[e]
                    rest[ix] = pos
                p["rest"] = rest
                p["n"] = normals(rest, f, 4 if p["kind"] == "skin" else 1)
                p.setdefault("d", np.zeros(len(v), "f"))
            n = p["n"]
            if e in self.setup.motion:
                ix, pos, atten, *_ = self.setup.motion[e]
                moved = p["d"][ix] > 0.00001
                if moved.any():
                    j = ix[moved]
                    xx = ((pos[moved, 0] + 160) * 4).round().astype("i")
                    zz = ((pos[moved, 2] - 750) * 4).round().astype("i")
                    n = n.copy()
                    strength = atten[moved] * smooth(0, 0.09, p["d"][j])
                    n[j, 0] += n[j, 1] * self.grad[0][zz, xx] * strength
                    n[j, 2] += n[j, 1] * self.grad[1][zz, xx] * strength
                    n[j] = norm(n[j])
            draw(buf, np.column_stack([self.project(v), n @ self.axes.T, p["rest"], p["d"]]), f)
        return buf

    def filtered_dots(self, j, i, u, v, nz, falloff):
        # Integrate an elliptical Gaussian footprint in material coordinates.
        # Above Nyquist, converge to mean coverage instead of a changing beat.
        uv = np.zeros((540, 960, 2), "f")
        uv[j, i, 0] = u
        uv[j, i, 1] = v
        ux, vx = cv2.Sobel(uv, cv2.CV_32F, 1, 0, ksize=3, scale=0.125)[j, i].T
        uy, vy = cv2.Sobel(uv, cv2.CV_32F, 0, 1, ksize=3, scale=0.125)[j, i].T
        cu = ux * ux + uy * uy
        cv = vx * vx + vy * vy
        uv2 = ux * vx + uy * vy
        freq = np.sqrt(0.5 * (cu + cv + np.sqrt((cu - cv) ** 2 + 4 * uv2**2)))
        base = 0.015 if self.back else 0.018
        broad = 0.34
        a = base + broad * cu
        b = base + broad * cv
        c = broad * uv2
        det = np.maximum(base**2, a * b - c * c)
        du = u - np.round(u)
        dv = v - np.round(v)
        phase = np.exp(-np.maximum(0, b * du**2 - 2 * c * du * dv + a * dv**2) / det)
        intensity = phase * base / np.sqrt(det)
        mix = smooth(0.23, 0.43, freq)
        return (intensity * (1 - mix) + mix * np.pi * base) * smooth(0.21, 0.77, nz) * falloff

    def anatomy(self, k, groups):
        buf = self.buffer(groups)
        j, i = np.where(buf[:, :, 0] > -1e4)
        if not len(i):
            return empty()
        z, nx, ny, nz, x, y, h, d = buf[j, i].T
        sign = np.where(nz < 0, -1, 1).astype("f")
        nx, ny, nz = nx * sign, ny * sign, clamp(nz * sign)
        falloff = smooth(790, 930, h) * smooth(1560, 1460, h)
        edge = (1 - nz) ** 2.45
        key = clamp(0.46 - 0.42 * nx + 0.44 * ny + 0.19 * nz)
        gloss = (
            clamp(-0.46 * nx + 0.58 * ny + 0.67 * nz) ** 18
            + 0.66 * clamp(0.88 * nx + 0.29 * ny + 0.37 * nz) ** 26
        )
        if k == "skin":
            u = (
                (x + 0.00041 * x * (h - 1200) + 0.17 * y)
                if self.back
                else (y + 0.00042 * (h - 1240) ** 2 + 0.21 * x)
            )
            u = u / 5.05
            v = (h + 0.00062 * x**2 + 0.031 * y) / 5.05
            dots = self.filtered_dots(j, i, u, v, nz, falloff)
            self.dot.fill(0)
            self.dot[j, i] = dots
            if self.fixed_dot is None:
                keep = (dots > 0.25) & (abs(x) > 116) & (h > 1090) & (h < 1390)
                if self.macro:
                    keep = (dots > 0.24) & (abs(x) > 108)
                self.fixed_dot = np.column_stack((x[keep], y[keep], h[keep]))
            mask = (buf[:, :, 0] > -1e4).astype("f")
            rim = (1 - blur(mask, 2.2))[j, i]
            outer = smooth(60, 165, abs(x))
            a = 0.115 + 0.3 * edge + 0.12 * outer + 0.29 * rim + 0.11 * dots * self.on
            c = (
                col([10, 48, 91], 0.72 + 0.48 * key)
                + col([29, 115, 194], edge)
                + col([107, 205, 254], 1.32 * rim)
            )
            c += col([59, 136, 208], dots * (0.31 + 0.4 * key) * self.on / a)
            c += col([23, 62, 96], gloss * 0.27)
            # Subtle pressure tint on the actual skin contact patch.
            c += col([17, 16, 14], smooth(0, 6, d))
            if self.macro:
                a *= 0.007
            out = plate(z, j, i, c, a * falloff * self.body)
            return out
        if k in MUSCLE:
            # Satin anisotropy follows anatomical rest coordinates. No emissive heat map.
            g = MUSCLE.index(k)
            direction = (0.11, 0.85 if self.back else 0.34, 0.62)[g]
            wave = 1.55 * x + 1.21 * y + direction * h + 0.8 * np.sin(0.11 * h + 0.068 * x)
            fiber = 1 + 0.055 * np.sin(wave) + 0.039 * np.sin(2.53 * wave + 1)
            tone = [(179, 81, 64), (177, 87, 74), (167, 68, 53)][g]
            c = col(tone, (0.49 + 0.58 * key) * fiber) + col([75, 58, 52], 0.56 * edge + 0.42 * gloss)
            a = [0.61, 0.46, 0.42][g] * (0.81 + 0.24 * key + 0.2 * edge)
            if self.macro:
                a *= 0.92
                c *= 0.90
            # Translucent fibre layers, reduced density near the anterior crop.
            if self.macro:
                a *= 0.32 + 0.68 * smooth(-72, -28, y)
                c += col([19, 16, 14], np.sin(x * 1.91 + y * 3.18 + h * (0.18 + g * 0.3)) * 0.52)
            if self.back:
                a *= 0.77
            if not self.macro and not self.back:
                a *= 0.88
            c += col([10, 9, 8], smooth(0.4, 4.3, d))
            if self.macro:
                c += col(
                    [17, 14, 13], np.sin(0.16 * h + 2.85 * y + 0.91 * x + 0.3 * np.sin(0.28 * h)) * 0.83
                )
                c *= col([1, 0.99, 0.97], 0.82 + 0.19 * key)
            p = plate(z, j, i, c, a * falloff * self.body * self.inside)
            if self.macro:
                # Antialias the cutaway boundary in premultiplied colour, keep original geometry.
                q = blur(p[:, :, 1:], 2.8)
                edge_alpha=blur(p[:,:,4],6)
                softness=1-smooth(.17,.45,edge_alpha)
                q+= (blur(p[:,:,1:],5.2)-q)*softness[:,:,None]
                p[j, i, 1:] = q[j, i]
                border = (p[:, :, 0] < -1e4) & (q[:, :, 3] > 0.005)
                p[border, 0] = cv2.dilate(p[:, :, 0], np.ones((35, 35), "uint8"))[border]
                p[border, 1:] = q[border]
            return p
        if k == "bone":
            a = (0.068 + 0.06 * key + 0.07 * edge) * (0.36 if self.macro else 1.0)
            if not self.back:
                a *= 1 - 0.49 * smooth(94, 149, abs(x))
            c = col([113, 166, 197], 0.81 + 0.24 * key)
        else:
            ao = np.zeros_like(z)
            for m in range(12):
                r = self.ppm * (2 + m % 4 * 1.9)
                dz = (
                    buf[
                        (j + round(r * np.sin(2.4 * m))).clip(0, 539),
                        (i + round(r * np.cos(2.4 * m))).clip(0, 959),
                        0,
                    ]
                    - z
                )
                ao += smooth(0.6, 6, dz) * smooth(34, 21, dz) / 12
            key = clamp((0.13 + 0.79 * key) * (1 - ao))
            a = (0.59 if k == "spine" else 0.44) * (0.69 if self.macro else 1.0)
            c = col([144, 175, 192] if k == "spine" else [199, 182, 134], 0.26 + 0.73 * key)
            c += col([69, 92, 104], edge + 0.61 * gloss) + col([13, 22, 27], nz**6)
        return plate(z, j, i, c, a * falloff * self.body * self.inside)

    def section(self, x):
        # A single sagittal slice with true camera depth. The thin inner film
        # represents attenuation only. No volumetric mesh is inserted.
        uv = np.array([[10, 1200], [100, 1200], [100, 1450], [10, 1450]], "f")
        q = self.project(np.column_stack([np.full(4, x, "f"), uv]))
        mat = cv2.getPerspectiveTransform(np.ascontiguousarray(q[:, :2], "f"), uv)
        y, z = cv2.perspectiveTransform(
            np.stack(np.broadcast_arrays(self.i, self.j), 2).astype("f"), mat
        ).transpose(2, 0, 1)
        axis = np.arange(950, 1500, 0.25, dtype="f")
        verts = np.column_stack((np.full_like(axis, x), np.zeros_like(axis), axis))
        resting = at(self.setup.maps["skin"], verts)
        press = at(self.setup.delta, verts)
        s = ((z - 950) * 4).clip(0, len(axis) - 1.01)
        k = s.astype("i")

        def sample(p):
            return (p[k] + (p[k + 1] - p[k]) * (s - k)).astype("f")

        b = sample(press)
        rest_depth = sample(resting) - y
        dep = rest_depth - b
        inner = np.maximum(0, dep)
        if self.macro:
            # Rest-space attenuation, independent of pressing. Interpolate through
            # the naturally wide subcutaneous gap, leave the muscle geometry intact.
            gap=np.clip(resting-at(self.setup.maps["muscle"],verts),8,35)
            width=sample(cv2.GaussianBlur(gap[:,None],(1,97),0,sigmaY=19).ravel())
            ratio=clamp(rest_depth/width)
            line=np.exp(-((dep/.38)**2))
            alpha=smooth(-.34,.16,dep)*(.46+.13*np.exp(-inner/3.4)+.06*np.sin(ratio*np.pi))*smooth(1.35,.75,rest_depth/width)
            alpha=clamp(alpha+line*.33)
        else:
            mask = smooth(64, 32, np.minimum(abs(z - 1341), abs(z - 1160)))
            line = np.exp(-((dep / 0.74) ** 2))
            alpha = (line * 0.55 + 0.26 * np.exp(-abs(dep) / 2.2)) * mask
        near = smooth(.08,5.6,b)*np.exp(-(abs(dep)/.83)**2)
        j,i=np.where(alpha>.002)
        if self.macro:
            u=ratio[j,i,None]
            c=rgb(116,148,179)*(1-u)+rgb(201,116,106)*u
            c+=col([21,13,7],np.sin(np.pi*u[:,0]))
            c+=col([13,43,52],line[j,i])
        else:
            c=col([98,172,208],.78+.28*line[j,i])
        c+=near[j,i,None]*(rgb(208,203,189)-c)*.94
        self.rim=near
        if self.macro:
            self.gap=width
            self.rest_depth=rest_depth
            self.contact_depth=dep
        pos = np.column_stack([np.full(len(j), x, "f"), y[j, i], z[j, i]])
        depth = self.project(pos)[:, 2]
        return plate(depth, j, i, c, alpha[j, i] * self.body)

    def render_at(self, i):
        self.frame = i
        S = self.setup
        state = S.pose(i, False)
        self.eye, self.axes, width, self.dist, angles = camera(i)
        self.ppm = 960 / width
        self.f = self.ppm * self.dist
        self.on = float(smooth(0, 20, i))
        self.inside = float(smooth(3, 25, i)) * 0.86 + 0.14
        self.body = 1.0
        self.grad = [
            cv2.Sobel(S.delta, cv2.CV_32F, x, y, ksize=3, scale=0.5) for x, y in [(1, 0), (0, 1)]
        ]
        layers = {"skin": self.anatomy("skin", ["skin"])}
        for k in MUSCLE:
            layers[k] = self.anatomy(k, [k])
        layers["spine"] = self.anatomy("spine", ["spine", "sacrum"])
        layers["disk"] = self.anatomy("disk", ["disk"])
        layers["rib"] = self.anatomy("bone", ["ribs", "pelvis", "girdle", "skull"])
        if not self.back:
            layers["profile"] = self.section(46.5 if self.macro else -65)
        if self.macro:
            # Taper the anatomical cutaway towards the same dark stage as the two wides.
            feather=smooth(934,785,self.i.astype("f"))
            for layer in layers.values():layer[:,:,1:]*=feather[:,:,None]
        if not self.macro:
            layers["chassis"] = equipment(self, paths[:3], True)
        layers["moving"] = equipment(self, ["arm1", "wheel2"] if self.macro else paths[3:])
        # A thin cream reflection along the pressure-facing tread.
        rim_distance = cv2.distanceTransform((self.tread == 0).astype("uint8"), cv2.DIST_L2, 3)
        if not self.macro:
            sk = layers["skin"]
            j, x = np.where((rim_distance < 10) & (sk[:, :, 0] > -1e4))
            rim = rim_distance[j, x]
            shade = smooth(10, 0, rim)
            sk[j, x, 4] = np.clip(sk[j, x, 4] + 0.48 * shade * self.body, 0, 1)
            sk[j, x, 1:4] += col(
                [28, 27, 24], np.exp(-rim / 1.42) * self.body * clamp(state["skin"] / 6.4)
            )
        # Remove bright skin speckle directly below the translucent metal.
        # Constant material opacity for the whole shot, even during the dissolve.
        if not self.macro:
            ch = layers["chassis"]
            sk = layers["skin"]
            cover = (ch[:, :, 0] > sk[:, :, 0]) & (sk[:, :, 0] > -1e4)
            sk[cover, 1:4] *= 0.17
        p, rank = depth2.resolve(layers, self.bg)
        stats = depth2.audit(i, layers, self.bg, p, rank, self.rollers)
        stats.update(frame=i, angles=angles, width=width, body=self.body)
        if self.macro:
            # Sample the visible rim only after depth resolve, before bloom.
            visible=(layers['profile'][:,:,0]>layers['moving'][:,:,0])
            q=visible & (self.rim>.48)
            stats['rim_pixels']=int(q.sum())
            stats['rim_rgb']=p[q].mean(0).tolist() if q.any() else None
            band=(self.rest_depth>6)&(self.rest_depth<self.gap*.76)&(self.contact_depth>2.5)
            stats['soft_tissue_rgb']=p[band].mean(0).tolist()
            stats['soft_tissue_min_Yp05']=float(np.percentile(p[band]@[.2126,.7152,.0722],5))
            stats['orange_pixels']=int((q & (p[:,:,0]-p[:,:,2]>45)&(p[:,:,0]>150)).sum())
        stats["skin_on_rail_pixels"] = (
            int(
                (
                    (layers["chassis"][:, :, 0] > layers["skin"][:, :, 0])
                    & (layers["skin"][:, :, 0] > -1e4)
                ).sum()
            )
            if "chassis" in layers
            else 0
        )
        stats["fov_x_deg"] = float(np.degrees(2 * np.arctan(width * 0.5 / self.dist)))
        stats["eye_mm"] = self.eye.tolist()
        stats["distance_mm"] = self.dist
        stats["camera_basis"] = self.axes.tolist()
        stats["projected_centres"] = self.project(S.seq[i][1])[:, :2].tolist()
        stats["visible_treads"] = []
        for n in range(1, 5):
            vis = self.tread == n
            if "chassis" in layers:
                ch = layers["chassis"]
                vis &= (ch[:, :, 0] < layers["moving"][:, :, 0]) | (ch[:, :, 4] < 0.7)
            stats["visible_treads"].append(int(vis.sum()))
        stats["treads"] = [int((self.tread == k).sum()) for k in range(1, 5)]
        margins = []
        for g in ["wheel2"] if self.macro else paths[5:]:
            uv = self.project(S.v[g])[:, :2]
            margins.append(np.minimum(uv.min(0), [959, 539] - uv.max(0)))
        stats["margin"] = np.min(margins, axis=0).tolist()
        # Restrained bloom and final sensor filter apply after the depth resolve.
        p += blur(np.maximum(p - 142, 0), 1.85)*.034+blur(np.maximum(p - 130,0),8)*.022
        if self.macro:
            # Resolve the jagged partially occluded bone/soft-tissue boundaries
            # after sorting. Only the anatomical side of the frame is softened.
            blend=smooth(497,557,self.i.astype('f'))[:,:,None]
            p += blend*(blur(p,1.38)-p)
        p = blur(p, 0.46 if not self.macro else 0.49)
        p = np.minimum(p, 235) + 20 * (1 - np.exp(-np.maximum(p - 235, 0) / 20))
        assert np.isfinite(p).all()
        return np.clip(p[:, :, ::-1] + 0.5, 0, 255).astype("uint8"), state, stats


def qc(n):
    S = Setup()
    scene = None
    imgs = []
    for i in [0, 61, 120, 158, 194, 195, 240, 299]:
        t = time.monotonic()
        if not scene or scene.name != shot(i):
            scene = View(S, shot(i))
        frame, _, r = scene.render_at(i)
        imgs.append(frame)
        cv2.imwrite(str(folder / f"f{i:03d}.png"), frame)
        if i in (61, 158, 240):
            cv2.imwrite(str(folder / (scene.name + ".png")), frame)
        hsv=cv2.cvtColor(frame,cv2.COLOR_BGR2HSV)
        sel=(scene.tread>0)&(hsv[:,:,0]>=122)&(hsv[:,:,0]<=156)&(hsv[:,:,1]>62)&(hsv[:,:,2]>95)
        print(i,r["treads"],r["margin"],frame[sel].mean(0)[::-1].round(1),round(hsv[sel,1].mean(),1),flush=True)
    sheet = np.vstack([np.hstack(imgs[j : j + 2]) for j in range(0, len(imgs), 2)])
    cv2.imwrite(
        str(OUT / f"preview_v4_pass_{n:02d}.jpg"),
        cv2.resize(sheet, (1344, 1512), interpolation=cv2.INTER_AREA),
        [cv2.IMWRITE_JPEG_QUALITY, 96],
    )


if __name__ == "__main__":
    qc(int(sys.argv[1]))
