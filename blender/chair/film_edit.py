"""Assemble real rendered frames, add optional tracked Korean graphics and inspect the encoded film."""

import argparse
import csv
import json
import os
import subprocess
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from film import (
    CACHE,
    CUTS,
    EDITS,
    FF,
    FPS,
    LABELS,
    MATCH_LIFT,
    NATIVE,
    OUT,
    REELS,
    TOTAL,
    axis_angle,
    plan,
    ramp,
    sample,
)

FONT = Path("/System/Library/Fonts/AppleSDGothicNeo.ttc")
AA = 3
W, H = 960, 540
cv2.setNumThreads(1)


@lru_cache(None)
def face(size):
    return ImageFont.truetype(os.environ.get("CHAIR_FONT", str(FONT)), size, index=6)


# The whole roller, including the unseen half, hub, flange return and mould
# lip, is inside this circumscribed cylinder in its local coordinates.
def roller_hulls(p):
    angles = sample(p.source)[3:].reshape(2, 3)
    theta = np.arange(80) * (np.pi / 40)
    # max axial 47*.908, radius 75.2*.965 or 74.2, plus tessellation margin
    cs, sn = 75.4 * np.cos(theta), 75.4 * np.sin(theta)
    ends = np.vstack([np.stack([np.full_like(theta, x), cs, sn], 1) for x in (-44, 44)])
    hulls = []
    for k, center in enumerate(p.anchors):
        side = -1 if k < 2 else 1
        rot = np.diag([side, 1, 1]) @ axis_angle(angles[k // 2])
        v = (ends @ rot.T + center - p.eye) @ p.basis.T
        q = (
            v[:, :2] * [1, -1] * (960 * p.distance / p.width) / (-v[:, 2, None])
            + [480, 270]
            + p.shift / 2
        )
        hulls.append(cv2.convexHull(q.astype(np.float32))[:, 0, :])
    return hulls


@lru_cache(None)
def contacts():
    return json.loads((OUT / "film_r7_contacts.json").read_text())


def terminal(i):
    pt = contacts()[str(i)]
    uv = plan(i).xy(np.array(pt["world"]))
    assert np.linalg.norm(uv - pt["uv"]) < 0.005 and not pt["blocked"]
    return uv


def graphic(p, check=False):
    s = p.shot
    if not LABELS[s]:
        return None
    start, stop = CUTS[s : s + 2]
    opacity = ramp(p.i, start + 1, start + 12) * (1 - ramp(p.i, stop - 13, stop - 2))
    if opacity <= 0:
        return None
    hulls = roller_hulls(p)
    right = s == 3
    t = face(AA * 23)
    title = LABELS[s]
    width = int(np.ceil(t.getlength(title) / AA)) + 36
    x = W - 90 - width if right else 90
    y = {2: 261, 3: 303, 4: 249, 5: 345}[s]
    # Each point was ray-cast onto the subdivided, posed polyurethane tyre.
    # Keep the panel out of the tyre silhouettes. The leader must touch.
    anchor = terminal(p.i)
    ticks = []
    if s == 2:
        hi, lo = terminal(120)[1], terminal(162)[1]
        ruler = 381.0
        ticks.extend(
            [
                [(ruler + 7, hi), (ruler, hi), (ruler, lo), (ruler + 7, lo)],
                [(ruler - 3, anchor[1]), anchor],
            ]
        )
        positions = [
            (x + width + 10, y),
            (x + width + 29, y),
            (ruler - 13, lo),
            (ruler, lo),
        ]
    elif s == 3:
        joint = x + width * 0.48
        positions = [
            (joint, y - 31),
            (joint, 241),
            (anchor[0] + 40, anchor[1] + 10),
            anchor,
        ]
        # Bilateral cue is kept on the free side of the leader.
        a = anchor + [38, -12]
        ticks.extend(
            [
                [a, a + [25, 0]],
                [a + [5, -5], a, a + [5, 5]],
                [a + [20, -5], a + [25, 0], a + [20, 5]],
            ]
        )
    elif s == 4:
        # Fixed datum under the foreground tread, extending towards screen left.
        front, rest = terminal(450)[0], terminal(375)[0]
        pos = 234.0
        ticks.extend(
            [
                [(front, pos - 5), (front, pos), (rest, pos), (rest, pos - 5)],
                [(anchor[0], pos - 8), (anchor[0], pos + 3)],
            ]
        )
        positions = [
            (x + width + 10, y),
            (x + width + 33, y),
            anchor + [-55, 43],
            anchor + [-11, 43],
            anchor,
        ]
    else:
        positions = [(x + width + 10, y), (x + width + 36, y), anchor]
        # Upper-left rim, counter-clockwise as seen from the exposed cup.
        centre = p.xy(p.anchors[0])
        radius = 82 * W / p.width
        theta = np.linspace(2.38, 3.02, 50)
        arc = centre + np.stack([np.cos(theta), -np.sin(theta)], 1) * radius
        u = (arc[-1] - arc[-2]) / np.linalg.norm(arc[-1] - arc[-2])
        v = np.array([u[1], -u[0]])
        ticks.extend(
            [list(arc), [arc[-1] - u * 11 + v * 5, arc[-1], arc[-1] - u * 11 - v * 5]]
        )
    allpts = np.array(
        positions
        + [(x, y - 22), (x + width, y + 22), anchor]
        + [v for pair in ticks for v in pair]
    )
    lo = np.floor(allpts.min(0) - 8).astype(int)
    hi = np.ceil(allpts.max(0) + 8).astype(int)
    assert np.all(lo >= 80) and np.all(hi <= [W - 80, H - 80]), (p.i, lo, hi)
    canvas = Image.new("RGBA", tuple((hi - lo) * AA))
    d = ImageDraw.Draw(canvas)

    def xy(q):
        return tuple(np.rint((np.array(q) - lo) * AA).astype(int))

    def disc(center, r, fill):
        d.ellipse([xy(center - r), xy(center + r)], fill=fill)

    ink = (252, 251, 255, 255)
    glow = (218, 196, 255, 255)
    shade = (10, 10, 18, 185)
    for pts in [positions] + ticks:
        line = [xy(q) for q in pts]
        d.line(line, fill=shade, width=9, joint="curve")
        d.line(line, fill=ink, width=3, joint="curve")
    disc(anchor, 6.5, shade)
    disc(anchor, 5.3, ink)
    disc(anchor, 3.9, (49, 39, 68, 255))
    disc(anchor, 2.5, glow)
    if check:
        # Check independent alpha masks including filter fringes.
        pointer = (
            np.asarray(canvas.resize(tuple(hi - lo), Image.Resampling.LANCZOS))[:, :, 3]
            > 0
        )
        canvas = Image.new("RGBA", canvas.size)
        d = ImageDraw.Draw(canvas)
    d.rounded_rectangle(
        [xy((x, y - 22)), xy((x + width, y + 22))],
        radius=7 * AA,
        fill=(20, 19, 30, 233),
    )
    d.rounded_rectangle(
        [xy((x + 1, y - 11)), xy((x + 3, y + 11))], radius=AA, fill=glow
    )
    l, top, r, b = t.getbbox(title)
    d.text(
        (xy((x + width / 2 + 1, y))[0] - (r + l) / 2, xy((x, y))[1] - (top + b) / 2),
        title,
        font=t,
        fill=ink,
    )
    layer = np.asarray(canvas.resize(tuple(hi - lo), Image.Resampling.LANCZOS))
    if check:
        badge = layer[:, :, 3] > 0
        mask = np.zeros(badge.shape, np.uint8)
        for hull in hulls:
            cv2.fillConvexPoly(mask, np.rint(hull - lo).astype(np.int32), 255)
        roller = cv2.dilate(mask, np.ones((7, 7), np.uint8)) > 0
        return lo, hi, anchor, opacity, badge, pointer, roller
    return lo, hi, layer, opacity, anchor


def overlay(frame, p):
    result = frame.copy()
    data = graphic(p)
    if data:
        (x, y), (X, Y), layer, opacity, _ = data
        a = layer[:, :, 3:] * np.float32(opacity / 255.0)
        base = result[y:Y, x:X]
        base[:] = np.rint(base * (1 - a) + layer[:, :, 2::-1] * a).astype(np.uint8)
    return result


def validate_graphics(clean=None):
    details = []
    panels = {}
    gap_rows = []
    cleanvideo = reader(clean) if clean else None
    totals = np.zeros(4, dtype=int)
    for i in range(TOTAL):
        im = next(cleanvideo) if cleanvideo else None
        p = plan(i)
        info = graphic(p, check=True)
        if info is None:
            details.append([i, "", "", "", 0, "", "", "", "", 0, 0, 0, 0, 0, 0])
            continue
        low, high, anchor, alpha, badge, pointer, roller = info
        by, bx = np.where(badge)
        panel = (
            int(bx.min() + low[0]),
            int(by.min() + low[1]),
            int(bx.max() + low[0]),
            int(by.max() + low[1]),
        )
        assert panels.setdefault(p.shot, panel) == panel
        pixels = specks = max_speck = 0
        if im is not None:
            x, y = low
            X, Y = high
            # Independent image check. Segment on the full clean frame, using
            # the same connected area criterion as motion tracking. A bluish
            # specular pixel on a zip tooth is not a wheel. Retain the raw
            # counts and largest non-wheel component for review. No color
            # or area filtering is used in the three projected geometry tests.
            hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
            purple = cv2.inRange(hsv, (119, 50, 43), (156, 255, 255))
            _, ids, stats, _ = cv2.connectedComponentsWithStats(purple)
            areas = stats[:, cv2.CC_STAT_AREA].copy()
            areas[0] = 0
            assert areas.max() > 1400, i
            hit = areas[ids[y:Y, x:X][badge]]
            pixels = int(np.count_nonzero(hit > 1400))
            others = hit[(hit > 0) & (hit <= 1400)]
            specks = len(others)
            max_speck = int(others.max(initial=0))
            px, py = np.rint(anchor).astype(int)
            gap = 0.0
            if areas[ids[py, px]] <= 1400:
                outside = (areas[ids] <= 1400).astype(np.uint8)
                gap = float(
                    cv2.distanceTransform(outside, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)[
                        py, px
                    ]
                )
            gap_rows.append([i, LABELS[p.shot], gap, *panel])
        counts = np.array(
            [
                (badge & roller).sum(),
                int(not roller[tuple((np.rint(anchor).astype(int) - low)[::-1])]),
                (badge & pointer).sum(),
                pixels,
            ]
        )
        totals += counts
        if counts.any():
            print("Overlap", i, counts)
        details.append(
            [i, LABELS[p.shot], *anchor, alpha, *low, *high, *counts, specks, max_speck]
        )
    if cleanvideo:
        assert next(cleanvideo, None) is None
        with (OUT / "targets_r7_decoded.csv").open("w", newline="") as fp:
            writer = csv.writer(fp)
            writer.writerow(
                [
                    "frame",
                    "label",
                    "gap_px",
                    "badge_left",
                    "badge_top",
                    "badge_right",
                    "badge_bottom",
                ]
            )
            writer.writerows(gap_rows)
        print("Outside purple mask", sum(line[2] > 0 for line in gap_rows))
    with (OUT / "film_r7_anchors.csv").open("w", newline="") as fp:
        w = csv.writer(fp)
        w.writerow(
            [
                "frame",
                "callout",
                "u",
                "v",
                "opacity",
                "left",
                "top",
                "right",
                "bottom",
                "label_roller",
                "missing_surface",
                "label_line",
                "badge_purple_pixels",
                "smaller_hsv_pixels",
                "largest_small_component_area",
            ]
        )
        w.writerows(details)
    print(
        "Labelled frames",
        sum(bool(d[1]) for d in details),
        "pixel intersections",
        totals,
    )
    assert not totals.any()


def reader(path):
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    assert cap.isOpened(), path
    try:
        while True:
            ok, image = cap.read()
            if not ok:
                return
            yield image
    finally:
        cap.release()


def write_movie(frames, path, count, crf=15, size=(W, H), native=False):
    tmp = path.with_suffix(".pending.mp4")
    args = [
        FF,
        "-hide_banner",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "bgr24",
        "-s",
        f"{size[0]}x{size[1]}",
        "-framerate",
        "30",
        "-i",
        "pipe:0",
        "-an",
        "-vf",
        "scale=in_range=full:out_range=tv:out_color_matrix=bt709,format=yuv420p",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-colorspace",
        "bt709",
        "-c:v",
        "libx264",
        "-crf",
        str(crf),
        "-preset",
        "fast",
        "-threads",
        "2",
        "-tune",
        "zerolatency",
        "-g",
        "450",
        "-sc_threshold",
        "0",
        "-force_key_frames",
        "expr:eq(n,369)+eq(n,531)+eq(n,651)+eq(n,810)",
        "-movflags",
        "+faststart",
        str(tmp),
    ]
    if native:
        if path.exists():
            raise FileExistsError(path)
        # Explicit H.264 VUI signalling in addition to the MP4 colour tags.
        args[-1:-1] = [
            "-x264-params","colorprim=bt709:transfer=bt709:colormatrix=bt709",
            "-bsf:v","h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",
        ]
    received = 0
    with subprocess.Popen(args, stdin=subprocess.PIPE) as stream:
        for image in frames:
            assert image.shape == (size[1], size[0], 3)
            stream.stdin.write(np.ascontiguousarray(image))
            received += 1
    assert stream.returncode == 0 and count == received, (
        received,
        count,
        stream.returncode,
    )
    tmp.replace(path)


def preview_cloth(frame, scale=1):
    """Limit undersampling of pale woven panels in the clean edit.

    Preserve hard boundaries and the zipper. Compute a soft fabric matte from
    low saturation, dye tint and continuous luminance, not a screen rectangle.
    Distances are specified in the original preview's screen coordinates.
    """
    b, g, r = [ch.astype(np.float32) for ch in cv2.split(frame)]
    grey = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

    def ramp01(v):
        return np.clip(v, 0.0, 1.0)

    cloth = (
        ramp01((r - g + 4) * 0.25)
        * ramp01((b - g + 3) * 0.22)
        * ramp01((31 - (b - g)) * 0.12)
        * ramp01((g - 94) * 0.048)
        * ramp01((224 - g) * 0.05)
    )
    # Erode away zipper teeth, needles and other edges before filtering.
    radius = np.ones((4*scale+1,)*2, np.uint8)
    spread = cv2.dilate(grey, radius) - cv2.erode(grey, radius)
    cloth *= ramp01((97.0 - spread) * 0.04)
    matte = cv2.GaussianBlur(cv2.erode(cloth, radius), (12*scale+1,)*2, 2.25*scale)
    medium = cv2.GaussianBlur(grey, (0, 0), 0.44*scale)
    low = cv2.GaussianBlur(grey, (0, 0), 4.15*scale)
    residual = low.astype(np.float32) - medium
    correction = matte * 0.92 * np.clip(residual, -32, 32)
    return np.clip(frame + correction[:, :, None] + 0.5, 0, 255).astype(np.uint8)


def grade_cut(frame, i):
    """Dip the current exposure only. Two sides never share image data.

    Reels stay lossless and ungraded for replacements or insertions.
    A cool residual in the shadows avoids a blank black interframe.
    """
    # The final reveal is independent from the end of the preceding reel.
    # A 20-frame half-cosine opens the studio from black with zero end slope.
    if 810 <= i <= 830:
        gain = 0.5 - 0.5 * np.cos(np.pi * (i - 810) / 20)
        return cv2.convertScaleAbs(frame, alpha=gain)
    if 798 <= i < 810:
        gain = 0.5 + 0.5 * np.cos(np.pi * (i - 798) / 12)
        return cv2.convertScaleAbs(frame, alpha=gain)
    for edge, half, floor in ((369, 5, 0.22), (651, 5, 0.39)):
        t = abs(i + 0.5 - edge) / half
        if t < 1:
            gain = floor + (1 - floor) * (0.5 - 0.5 * np.cos(np.pi * t))
            # Studio display-domain dip to the dark background.
            return cv2.convertScaleAbs(frame, alpha=gain, beta=round(8 * (1 - gain)))
    return frame


# Reuse a *single camera's* high-sample radiance only on demonstrably
# stationary surfaces. The front plate spans both lift and knead.
LOCKS = {"lift": ("lift", "knead"), "depth": ("depth",), "spin": ("spin",)}


def plate_mask(key, clips=None, scale=1, output=OUT):
    """Build one time-invariant mask from the full sweep, unrelated to alpha.

    Keep all live light transport in the swept tyre bounds, at disocclusions,
    at changing silhouettes and wherever illumination varies materially.
    Isolated +/-1 code-value noise does not punch a moving hole in the plate.
    """
    if clips is None:
        clips = [(a, b, CACHE/(name+".mkv")) for name in LOCKS[key]
                 for a,b in [REELS[name]]]
    low = np.full((H*scale, W*scale, 3), 255, np.uint8)
    high = np.zeros_like(low)
    swept = np.zeros(low.shape[:2], np.uint8)
    variation = np.zeros_like(swept)
    for first, stop, path in clips:
        if scale == 2 and key == "lift" and first == CUTS[3]:
            # Both shots meet in exactly the same pose. Use the maximum
            # variation WITHIN each kernel, so the change of pixel footprint
            # cannot unfreeze a stationary zip tooth, cushion or shell.
            variation = np.max(high - low, axis=-1)
            low.fill(255)
            high.fill(0)
        i = first-1
        for i, im in enumerate(reader(path), first):
            assert im.shape == low.shape
            cv2.min(im, low, low)
            cv2.max(im, high, high)
            for hull in roller_hulls(plan(i)):
                cv2.fillConvexPoly(swept, np.rint(hull*scale).astype(np.int32), 255)
        assert i + 1 == stop
    # Expand the protected region beyond the tyre by 6 px. Keep temporally
    # varying indirect light outside that region, including on the strap.
    swept = cv2.dilate(swept, np.ones((12*scale+1,)*2, np.uint8))
    variation = np.maximum(variation, np.max(high - low, axis=-1))
    # A compact guard for hard edges and a separate guard for broad shadows.
    edges = cv2.dilate(variation, np.ones((4*scale+1,)*2, np.uint8))
    broad = cv2.GaussianBlur(variation.astype(np.float32), (10*scale+1,)*2, 2.0*scale)
    live = np.maximum(
        np.clip((edges.astype(np.float32) - 6) / 6, 0, 1),
        np.clip((broad - 3) / 4, 0, 1),
    )
    live[swept > 0] = 1
    mix = np.minimum(1 - live, 1 - cv2.GaussianBlur(live, (12*scale+1,)*2, 2.2*scale))
    mix = np.clip(mix, 0, 1)
    assert np.max(mix[swept > 0]) == 0 and np.max(mix[variation >= 12], initial=0) == 0
    assert cv2.imwrite(
        str(output / f"plate_r7_{key}.png"), np.rint(255 * mix).astype(np.uint8)
    )
    print("Static plate", key, "effective area", round(float(mix.mean()), 4))
    if key == "lift":
        # The belt itself is stationary but its broad cast shadows move.
        # Keep its high-sample fine weave only on the unoccluded interior.
        from strap import pt, section
        path=section(None)[-1]
        view=plan(90)
        outline=[view.xy(pt(p, -27)) for p in path]
        outline.extend(view.xy(pt(p, 27)) for p in reversed(path))
        strip=np.zeros_like(swept)
        cv2.fillPoly(strip, [np.rint(np.asarray(outline)*scale).astype(np.int32)], 255)
        inside = cv2.erode(strip,np.ones((4*scale+1,)*2,np.uint8)).astype(np.float32)/255
        detail = inside * np.clip((32.-edges.astype(np.float32))/12.,0,1)
        detail[swept>0] = 0
        detail *= cv2.GaussianBlur(detail,(10*scale+1,)*2,2.0*scale)
        assert not np.any(detail[swept>0])
        assert cv2.imwrite(str(output/"weave_r7.png"),np.rint(255*detail).astype(np.uint8))
    return mix


def plate_inputs():
    values = {}
    for key, names in LOCKS.items():
        frame = cv2.imread(str(CACHE / f"plate_{key}.png"))
        assert frame.shape == (H, W, 3)
        mask = plate_mask(key)
        for name in names:
            values[name] = (frame, mask)
    return values


def graded(frames, plates, scale=1, cache=CACHE, masks=OUT):
    # The web and camera have exactly the same transform from f89 through
    # f368. Work inside a strip, without sampling any other time index.
    from rack_qc import optical_filter

    if "lift" in plates:
        weave = cv2.imread(str(masks/"weave_r7.png"),cv2.IMREAD_GRAYSCALE)
        x,y,w,h = cv2.boundingRect(weave)
        roi=np.s_[y:y+h,x:x+w]
        detail = weave[roi][:,:,None].astype(np.float32)/255.
    for index, name, frame in frames:
        # f89 has the same camera, pose and alpha as f90.
        k = "lift" if index == 89 else name
        if 82 <= index < 89:
            base = cv2.imread(str(cache / f"plate_{index}.png"))
            assert base.shape == frame.shape
            mix = plates["lift"][1] * (0.5 - 0.5 * np.cos(np.pi * (index - 81) / 8))
            frame = cv2.blendLinear(
                frame, base, 1 - mix.astype(np.float32), mix.astype(np.float32)
            )
        elif k in plates:
            base, mix = plates[k]
            frame = cv2.blendLinear(frame, base, 1 - mix, mix)
            if k in ("lift","knead"):
                # Preserve this frame's local illumination. Suppress noise
                # only where the high-frequency residual is small. A real
                # moving hard shadow or glint keeps its own rendered edge.
                delta = base[roi].astype(np.float32)-frame[roi]
                light = cv2.GaussianBlur(delta, (0, 0), 2.8*scale)
                fine = delta - light
                guard = np.clip((9 - np.max(np.abs(fine), axis=2, keepdims=True)) / 5, 0, 1)
                # Softly shrink sub-code fluctuations. At most 0.75/255,
                # with the entire illumination difference retained above 7.
                quiet = 0.75 * np.tanh(light / 0.75) * np.clip((7 - abs(light)) / 4, 0, 1)
                corrected = frame[roi] + detail * guard * (fine + quiet)
                frame[roi] = np.clip(np.rint(corrected), 0, 255).astype(np.uint8)
        if index < CUTS[4] or index >= CUTS[7]:
            frame = preview_cloth(frame, scale)
        if name == "wide":
            frame = optical_filter(frame, index)
        yield grade_cut(frame, index)


def reels():
    index = 0
    for name, (first, stop) in REELS.items():
        assert index == first
        for frame in reader(CACHE / (name + ".mkv")):
            yield index, name, frame
            index += 1
        assert index == stop
    assert index == TOTAL


def assemble():
    yield from graded(reels(), plate_inputs())


def native_clips():
    """Validate coverage, not just the total count, before either encode."""
    from deliver_r7 import jobs, path

    clips = []
    for a, b, ref in sorted(jobs()):
        movie = path(a,b,ref)
        meta = json.loads(movie.with_suffix(".json").read_text())
        assert meta["frames"] == list(range(a,b)) and meta["reference"] == ref
        key = meta["stage"]
        assert REELS[key][0] <= a < b <= REELS[key][1]
        if ref:
            i = a-1
            for i, im in enumerate(reader(movie), a):
                assert im.shape == (1080,1920,3)
                tag = i if key == "reveal" else key
                assert cv2.imwrite(str(NATIVE / f"plate_{tag}.png"), im,
                                   [cv2.IMWRITE_PNG_COMPRESSION, 1])
            assert i == b-1
        else:
            clips.append((a,b,movie,key))
    assert [i for a,b,_,_ in clips for i in range(a,b)] == [
        i for a,b in EDITS.values() for i in range(a,b)]
    return clips


def native_clean():
    """Only native, lossless Blender reels enter the finishing graph."""
    from deliver_r7 import match_path
    clips = native_clips()
    for part, (start, stop) in EDITS.items():
        selected = [(a,b,path,key) for a,b,path,key in clips if start <= a < stop]
        group = "lift" if part == "A" else "depth"
        sources = [(a,b,path) for a,b,path,key in selected if key in LOCKS[group]]
        mix = plate_mask(group, sources, 2, NATIVE)
        base = cv2.imread(str(NATIVE/f"plate_{group}.png"))
        assert base.shape == (1080,1920,3)
        plates = {name:(base,mix) for name in LOCKS[group]}

        def frames():
            pos = start
            for a, b, path, key in selected:
                assert pos == a
                # Change only the spatial footprint, never the frame time.
                # Use two fixed Cycles filters for each identical pose.
                wide = reader(match_path()) if (a,b) == MATCH_LIFT else None
                for im in reader(path):
                    assert im.shape == (1080,1920,3) and pos < b
                    if wide is not None:
                        u = (pos - a + 1) / (b - a)
                        weight = u*u*(3-2*u)
                        alt = next(wide)
                        assert alt.shape == im.shape
                        im = cv2.addWeighted(im,1-weight,alt,weight,0)
                    yield pos, key, im
                    pos += 1
                assert pos == b
                assert wide is None or next(wide,None) is None
            assert pos == stop

        dest = OUT / f"r7_1080_{part}.mp4"
        write_movie(graded(frames(), plates, 2, NATIVE, NATIVE), dest, stop-start,
                    crf=10, size=(1920,1080), native=True)
        print("Encoded",dest,start,stop-1,flush=True)


def make_sheets(path):
    cap = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    assert int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) == TOTAL
    assert abs(cap.get(cv2.CAP_PROP_FPS) - FPS) < 1.0e-6
    cap.release()
    sec = list(range(0, TOTAL, 30))
    cuts = [f + d for f in CUTS[1:-1] for d in range(-15, 16, 3)]
    # Fill the final contact sheets directly. Never retain decoded source
    # frames for a later stack, even for the 77 transition thumbnails.
    grids=[]
    for indices, cols, w, filename in [(sec,5,416,"preview_r7_contact"),(cuts,11,288,"preview_r7_cuts")]:
        h = w * 9 // 16
        sheet = np.full(((h+24)*(len(indices)//cols),cols*(w+4),3),18,np.uint8)
        grids.append((dict(zip(indices,range(len(indices)))),cols,w,h,filename,sheet))
    prev = None
    delta = []
    for i, img in enumerate(reader(path)):
        assert img.shape == (H, W, 3)
        for positions,cols,w,h,filename,sheet in grids:
            if i not in positions:
                continue
            row,col=divmod(positions[i],cols)
            y,x=row*(h+24),col*(w+4)+2
            sheet[y:y+h,x:x+w]=cv2.resize(img,(w,h),interpolation=cv2.INTER_AREA)
            mark=filename=="preview_r7_cuts" and col==5
            color=(247,196,188) if mark else (211,211,211)
            if mark:
                cv2.rectangle(sheet,(x-1,y),(x+w,y+h+1),color,2)
            cv2.putText(sheet, f"{i / 30:04.1f} s   /   {i:03d}", (x+5,y+h+16),
                        cv2.FONT_HERSHEY_DUPLEX,0.44,color,1,cv2.LINE_AA)
        if prev is not None:
            delta.append([i, float(cv2.absdiff(prev, img).mean())])
        prev = img
    assert i == 899
    np.savetxt(
        OUT / "preview_r7_delta.csv",
        delta,
        delimiter=",",
        fmt=("%d", "%.5f"),
        header="frame,mean_abs_rgb",
        comments="",
    )
    print("Largest frame changes", sorted(delta, key=lambda d: -d[1])[:6])

    for *_,filename,sheet in grids:
        assert cv2.imwrite(str(OUT/(filename+".jpg")),sheet,[cv2.IMWRITE_JPEG_QUALITY,96])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--native",action="store_true",
                        help="With --clean, deliver 1920x1080 ranges A and B only")
    parser.add_argument(
        "--clean",
        action="store_true",
        help="Build the unlabelled master from the camera reels",
    )
    parser.add_argument(
        "--no-callouts", action="store_true", help="Use the unlabelled master directly"
    )
    parser.add_argument(
        "--sheets", action="store_true", help="Inspect the existing preview only"
    )
    args = parser.parse_args()
    if args.native:
        if not args.clean or args.sheets or args.no_callouts:
            parser.error("Use --native --clean by itself")
        native_clean()
        return
    plain = OUT / "preview_r7_clean.mp4"
    dst = OUT / "preview_r7.mp4"
    if not args.sheets:
        plates = plate_inputs() if args.clean else None
        if plates is not None:
            write_movie(graded(reels(), plates), plain, TOTAL, crf=8)
        if args.no_callouts:
            import shutil

            shutil.copyfile(plain, dst)
        else:
            validate_graphics(plain)
            # Both editions get one encoding pass from the lossless reels.
            # Graphics-only edits can also start from the existing master.
            source = graded(reels(), plates) if plates is not None else reader(plain)
            write_movie(
                (overlay(im, plan(i)) for i, im in enumerate(source)),
                dst,
                TOTAL,
                crf=8,
            )
    make_sheets(dst)


if __name__ == "__main__":
    main()
