"""Full-resolution fragments, perspective and material-space dot filtering."""
import cv2, numpy as np
from base import H,W,S
from compose import Scene,smooth,blur as native_blur
def blur(a,r):
    return native_blur(a,S*r)
def empty():
    a = np.zeros((H, W, 5), "f")
    a[:, :, 0] = -1e5
    return a


def plate(z, j, i, c, a):
    p = empty()
    p[j, i, 0] = z
    p[j, i, 4] = a
    p[j, i, 1:4] = c * a[:, None]
    return p


class View(Scene):
    def __init__(self,setup,name):
        self.setup=setup
        self.parts=setup.parts
        self.name=name
        self.back=name=='back'
        self.h,self.w=H,W

    def filtered_dots(self, j, i, u, v, nz, falloff):
        # Integrate an elliptical Gaussian footprint in material coordinates.
        # Above Nyquist, converge to mean coverage instead of a changing beat.
        uv = np.zeros((H, W, 2), "f")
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

