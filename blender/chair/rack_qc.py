"""Compare a single 12-frame 1080p Cycles test with a rack-only optical filter.

All frame-sized data has a constant working set. No temporal filtering.
"""
import json

import cv2 as cv
import numpy as np

from film import OUT, plan

cv.setNumThreads(1)


def rack_xy(p, side, y, dx, scale):
    # The same bent spine and pitch line as mechanism.railset, on the
    # front of the teeth. Pixel centres are at (0,0) for cv.remap.
    y, dx = np.broadcast_arrays(y, dx)
    z = (-249 - 0.08034 * y + 0.00068 * np.maximum(0, y - 282)**2
         + 0.00084 * np.maximum(0, -y - 315)**2)
    xyz = np.stack([6.79 + side * (267 + dx), y, z], -1)
    ray = (xyz - p.eye) @ p.basis.T
    image = ([480., 270.] + p.shift / 2 +
             ray[..., :2] * [1., -1.] * (960 * p.distance / p.width) / -ray[..., 2:])
    return (image * scale - 0.5).astype(np.float32)


def optical_filter(im, index):
    # Follow the projection of the strips, leaving the drive, surrounds,
    # end blocks and horizontal steel edges untouched. Both rails are nearly
    # vertical here. A narrow 1D blur integrates the subpixel glints.
    p = plan(index)
    strength = np.clip((p.width - 1660) / 620, 0, 1)
    if strength == 0:
        return im
    scale = im.shape[1] / 960
    sigma = 1.02 if scale == 2 else 0.65
    result = im.copy()
    for side in [1, -1]:
        for a, b in [(251, 589), (-698, -365)]:
            ys = np.linspace(a, b, 51)
            outline = np.vstack([rack_xy(p, side, ys, -11, scale),
                                 rack_xy(p, side, ys[::-1], 7, scale)])
            left, top = np.floor(outline.min(axis=0) - 8).astype(int).clip(min=0)
            right, bottom = np.ceil(outline.max(axis=0) + 8).astype(int)
            if right <= left or bottom <= top:
                continue
            roi = np.s_[top:bottom, left:right]
            patch = im[roi]
            if not patch.size:
                continue
            mask = np.zeros(patch.shape[:2], np.uint8)
            cv.fillPoly(mask, [np.rint(16 * (outline-[left,top])).astype(np.int32)], 255, shift=4)
            weight = cv.GaussianBlur(mask, (9,9), 1.2).astype(np.float32) * np.float32(strength / 255)
            soft = cv.GaussianBlur(patch, (1,9), 0, sigmaY=sigma)
            result[roi] = cv.blendLinear(patch, soft, 1 - weight, weight)
    return result


def aligned(p, img):
    # Nineteen pitches on the upper right, away from end-stops and occlusions.
    # Integrate an identical local window for each tooth in every frame.
    y = np.arange(561, 295, -14)[:,None,None] + np.linspace(7, -7, 28, endpoint=False)[None,:,None]
    xy = rack_xy(p, 1, y, np.arange(-5, 1)[None,None,:], 2)
    grey = cv.cvtColor(img, cv.COLOR_BGR2GRAY)
    sample = cv.remap(grey, xy.reshape(-1,6,2), None, cv.INTER_CUBIC)
    return sample.reshape(19,28,6).astype(np.float32), xy


def stats(series):
    a = np.array(series)
    delta = np.abs(np.diff(a, axis=0))
    peak = a.mean(axis=3).max(axis=2)
    # Fundamental contrast and high spatial harmonics along the pitch.
    spec = np.fft.rfft(a.mean(axis=3), axis=2) / 28
    return dict(mad=float(delta.mean()), p95=float(np.percentile(delta,95)),
                peak_jitter=float(peak.std(axis=0).mean()),
                pitch_contrast=float(2 * np.abs(spec[:,:,1]).mean()),
                fine_rms=float(np.sqrt(2*np.mean(np.sum(abs(spec[:,:,4:])**2,axis=2)))),
                pair_mad=delta.mean(axis=(1,2,3)).tolist())


def main():
    from film_edit import reader
    versions = {"original":[], "filtered":[]}
    pitch = []
    sheet = np.full((1194, 1560, 3), (25,20,18), np.uint8)

    def text(msg,x,y,size=.50,colour=(242,242,239)):
        cv.putText(sheet,msg,(x,y),cv.FONT_HERSHEY_SIMPLEX,size,colour,1,cv.LINE_AA)

    text("RIGHT RACK    /    1920 x 1080    /    f773 - 784    /    32 spp",30,37,.73)
    text("A   CYCLES    |    B   LOCAL FILTER     /    same exposure, same render     /    detail at 3x",30,70,.56,(187,213,127))
    for j, im in enumerate(reader(OUT/"flicker_r7_rack_12.mkv")):
        assert im.shape == (1080,1920,3)
        i = 773+j
        p = plan(i)
        pair = (im, optical_filter(im,i))
        for k,(key,raw) in enumerate(zip(versions,pair)):
            sample,xy = aligned(p,raw)
            versions[key].append(sample)
            if k == 0:
                pitch.append(float(np.linalg.norm(np.diff(xy[:,14,2],axis=0),axis=1).mean()))
            x,y = np.rint(xy[7,14,2]).astype(int)
            left, top = 22 + (j%6)*254 + k*121, 120 + (j//6)*455
            patch = raw[y-65:y+65, x-20:x+19]
            sheet[top:top+390,left:left+117] = cv.resize(patch, (117,390), interpolation=cv.INTER_NEAREST)
            if k==0:
                text(f"f{i}        A                   B",left,top-10,.46)
    assert j == 11
    metrics = {k: stats(v) for k,v in versions.items()}
    metrics.update(frames=[773,784], pitch_px=pitch, teeth=19, sigma_px=1.02)
    for k, (key,series) in enumerate(versions.items()):
        values=metrics[key]
        y=1013+86*k
        text("{}    Aligned MAD  {:.2f}     |     peak SD  {:.2f}     |     pitch amplitude  {:.2f}".format(
             "A" if not k else "B",values['mad'],values['peak_jitter'],values['pitch_contrast']),25,y,.57)
        # Horizontal position along the rack, time down in twelve steps.
        stripe = np.array(series).mean(axis=-1).reshape(12,-1)
        strip = cv.resize(np.clip(stripe*1.95,0,255).astype(np.uint8), (1500,48), interpolation=cv.INTER_NEAREST)
        sheet[y+10:y+58,25:1525] = strip[:,:,None]
    text("Strips show projected tooth coordinates over 12 frames, brightness x1.95.  No temporal blend.",25,1180,.48)
    assert cv.imwrite(str(OUT/"rack_r7_1080_compare.png"),sheet)
    (OUT/"rack_r7_1080.json").write_text(json.dumps(metrics,indent=2))
    print(metrics)


if __name__ == '__main__':
    main()
