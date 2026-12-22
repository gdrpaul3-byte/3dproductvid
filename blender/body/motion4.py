"""One bounded compression/release per shot. Sample actual rigid chair rollers in BP mm."""

import json
import numpy as np
import cv2
from atlas import CACHE, OUT
from rig4 import Setup as Rig, rowfield
from trajectory4 import paths, trans, smooth

shots = ((0, 120), (120, 195), (195, 300))
# Fixed XZ windows for the two rows. Full posterior resolution is 4 samples/mm.
# The four 96 x 114 mm crops cover the sweep, including the release shoulder.
windows = [(-103, 1285), (-103, 1103), (7, 1285), (7, 1103)]
patches = [
    np.s_[(z - 750) * 4 : (z - 750 + 114) * 4, (x + 160) * 4 : (x + 160 + 96) * 4] for x, z in windows
]


def envelope(i):
    # Continuous loaded knead to the edit point. One push/release in A and B.
    if i>=195:return 5.6+0.8*smooth((i-195)/50)
    a, b, c, peak = (
        (2, 61, 117, 6.30) if i < 120 else (120, 158, 194, 6.73) if i < 195 else (195, 240, 287, 6.85)
    )
    return -1.25 + (peak + 1.25) * (smooth((i - a) / (b - a)) - smooth((i - b) / (c - b)))


def sequence(seq,skin=None):
    if skin is None:
        shifts=np.load(CACHE/'m4_shifts.npy')
    else:
        shifts=np.empty(300)
        from trajectory4 import readmesh
        wheels=readmesh()
    out=[]
    for i,(mat,ctr,par,spin) in enumerate(seq):
        if skin is not None:
            dep=[]
            for k,g in enumerate(paths[5:]):
                x,z=np.rint(ctr[k,[0,2]]).astype(int)-40
                f=rowfield(trans(wheels[g]['v'],*mat[g]),wheels[g]['f'],x,z)
                t=(z-750)*4
                l=(x+160)*4
                dep.append(float((skin[t:t+320,l:l+320]-f).max()))
            shifts[i]=max(dep)-envelope(i)
        shift=np.array([0,shifts[i],0])
        m={k:(r,t+shift if k in paths[3:] else t) for k,(r,t) in mat.items()}
        out.append((m,ctr+shift,par+shift,spin))
    if skin is not None:
        np.save(CACHE/'m4_shifts.npy',shifts)
        frames=[]
        for mat,ctr,par,spin in out:
            row={}
            for key,(rot,t) in mat.items():
                m=np.eye(4);m[:3,:3]=rot;m[:3,3]=t*.001
                row[key]=m.tolist()
            frames.append(dict(transforms=row,centres=ctr.tolist()))
        (CACHE/'m4_rig.json').write_text(json.dumps(frames))
    return out

def prepare():
    s = Rig()
    s.seq = sequence(s.seq,s.maps["skin"])
    np.save(CACHE / "m4_seq.npy", np.stack([a[1] for a in s.seq]))
    data = []
    for i, (mat, c, p, spin) in enumerate(s.seq):
        data.append(dict(pressure=envelope(i), zones=[]))
    # One tile at a time so the temporal solve never allocates a full-volume sequence.
    for k, (x, z) in enumerate(windows):
        g = paths[5 + k]
        piece = s.mesh[g]
        patch = patches[k]
        skin = s.maps["skin"][patch]
        traj = np.lib.format.open_memmap(
            CACHE / f"m4_field{k}.npy", mode="w+", dtype="uint16", shape=(300, 456, 384)
        )
        for a, b in shots:
            raw = np.zeros((b - a, 456, 384), "f")
            for i in range(a, b):
                mat, c, p, spin = s.seq[i]
                v = trans(piece["v"], *mat[g])
                x0, z0 = np.rint(c[k, [0, 2]]).astype(int) - 40
                front = rowfield(v, piece["f"], x0, z0)
                # Intersect the moving evaluation rectangle with this fixed tile.
                l = max(0, (x0 - x) * 4)
                r = min(384, (x0 - x + 80) * 4)
                t = max(0, (z0 - z) * 4)
                u = min(456, (z0 - z + 80) * 4)
                f = front[t - (z0 - z) * 4 : u - (z0 - z) * 4, l - (x0 - x) * 4 : r - (x0 - x) * 4]
                d = skin[t:u, l:r] - f
                dep = np.maximum(0, d + 0.31)
                active = dep > 0
                if active.any():
                    dy, dx = np.nonzero(active)
                    # Bounding volume of the whole physical pressure patch, not just its centre.
                    lo = [
                        x + (l + int(dx.min())) / 4,
                        float(f[active].min() - 0.6),
                        z + (t + int(dy.min())) / 4,
                    ]
                    hi = [
                        x + (l + int(dx.max())) / 4,
                        float(skin[t:u, l:r][active].max() + 0.6),
                        z + (t + int(dy.max())) / 4,
                    ]
                    data[i]["zones"].append([lo, hi])
                else:
                    data[i]["zones"].append(None)
                soft = cv2.GaussianBlur(dep, (81, 81), 11.5, borderType=cv2.BORDER_CONSTANT) * 0.96
                blend = np.maximum(0, 0.64 - abs(soft - dep)) ** 2 / 2.56 * np.minimum(1, 2 * soft)
                raw[i - a, t:u, l:r] = np.maximum(dep, soft) + blend
            assert all(np.max(raw[:, j, :]) == 0 for j in (0, -1))
            assert all(np.max(raw[:, :, j]) == 0 for j in (0, -1))
            # Small temporal valleys caused by alternating crown ridges are
            # bridged by the least unimodal majorant, then filtered in time.
            envelope_field = np.minimum(
                np.maximum.accumulate(raw, 0), np.maximum.accumulate(raw[::-1], 0)[::-1]
            )
            if a==195: envelope_field=raw
            spread = float((envelope_field - raw).max())
            for j in range(len(raw)):
                lo, hi = max(j - 3, 0), min(j + 4, b - a)
                w = np.exp(-0.5 * ((np.arange(lo, hi) - j) / 1.05) ** 2)
                f = np.einsum("t,tij->ij", (w / w.sum()).astype("f"), envelope_field[lo:hi])
                # Disengage smoothly while the tread is still within the clearance band.
                f *= smooth((envelope(j + a) + 0.31) / 0.32)
                if a==195: f=np.maximum(raw[j]-.05,f)
                traj[j + a] = np.round(f * 4000).astype("uint16")
            print(
                k,
                a,
                "max valley bridged",
                round(spread, 3),
                "max retreat",
                round(float((raw - traj[a:b].astype("f") / 4000).max()), 3),
                flush=True,
            )
        traj.flush()
    (CACHE / "m4_patch.json").write_text(json.dumps(data))


if __name__ == "__main__":
    prepare()
