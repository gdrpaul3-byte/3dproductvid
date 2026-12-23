"""30 fps chair edit. The timeline is usable in plain Python as well as Blender.

A single scene is visible at every instant. Cover visibility is evaluated
on the woven 3D surface. Hard cuts separate different optical setups.
Nothing here targets render.py's still output directory.
"""

import argparse
import json
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from math import cos, pi, radians, sin
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from calibration import M, unit

OUT = HERE.parents[1] / "out/massage_chair"
CACHE = OUT / ".film7"
NATIVE = OUT / ".r7_1080_work"
EDITS = {"A": (0, 290), "B": (385, 470)}  # half-open film time
MATCH_LIFT = (171, 189)  # match reconstruction to the next lens kernel at rest
FF = str(Path.home() / ".local/bin/ffmpeg")
FPS = 30
TOTAL = 900
CUTS = [0, 27, 90, 189, 369, 531, 651, 810, 900]
LABELS = ("", "", "상하 이동", "폭 조절 · 주무름", "3D 깊이", "롤러 회전", "", "")
REELS = dict(
    zip(
        ("lid", "reveal", "lift", "knead", "depth", "spin", "wide", "close"),
        zip(CUTS,CUTS[1:]),
    )
)
DARK = {"depth", "spin", "wide"}
COVERED = set(REELS) - DARK  # Keep identical geometry and light linking across f89/90.
# Same source time as R5, with tripod optics.
TESTS = {
    "test_rack": ("wide", 773),
    "test": ("knead", 225),
    "test_reveal": ("reveal", 47),
    "test_spin": ("spin", 568),
    "test_hq": ("knead", 225),
}
RIG = json.loads((HERE / "poses.json").read_text())
SAMPLES = np.array(RIG["poses"])
S = 0.00043
OFFSET = np.array(RIG["offset"])


def clamp(u):
    return min(1.0, max(0.0, u))


def ease(u):
    u = clamp(u)
    return 4 * u**3 if u < 0.5 else 1 - 4 * (1 - u) ** 3


def ramp(i, start, end):
    return ease((i - start) / (end - start))


def mix(a, b, u):
    return a + (b - a) * u


def smoothed_rotations(raw):
    # A symmetric fourth-order low pass. Applying 2G-G*G to the rotation
    # vectors preserves the slow fundamental and introduces no time delay.
    # Filter the continuous recording before segmenting it into shots.
    x = np.arange(-12, 13)
    g = np.exp(-0.5 * (x / 2.6) ** 2)
    g /= g.sum()
    kernel = 2 * np.pad(g, 12) - np.convolve(g, g)
    return np.stack(
        [np.convolve(np.pad(v, 24, mode="reflect"), kernel, "valid") for v in raw.T],
        axis=1,
    )


FILTERED = SAMPLES.copy()
FILTERED[:, 3:] = smoothed_rotations(SAMPLES[:, 3:])


def sample(i):
    t = i * RIG["fps"] / FPS
    a = int(t)
    return mix(FILTERED[a], FILTERED[a + 1], t - a)


def axis_angle(w):
    theta = np.linalg.norm(w)
    if theta < 1.0e-10:
        return np.eye(3)
    x, y, z = w / theta
    k = np.array([[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]])
    return np.eye(3) + sin(theta) * k + (1 - cos(theta)) * (k @ k)


def easing_travel(i):
    # Endpoints measured from the lower loom. Single up/down traversal with
    # the same resting position at both cuts. No width or spin mixed in.
    hi = SAMPLES[1181, :3]
    lo = SAMPLES[1266, :3]
    if i < 120:
        return hi * ramp(i, 90, 120)
    if i < 162:
        return mix(hi, lo, ramp(i, 120, 162))
    return lo * (1 - ramp(i, 162, 188))


def spin_angle(i):
    # Two turns, angular speed never exceeding 35 rpm including the ramps.
    u = clamp((i - 531) / 119)
    a = 0.105

    def start(t):
        x = t / a
        return a * (x**4 if x <= 0.5 else x - 0.5 + (1 - x) ** 4)

    if u < a:
        q = start(u)
    elif u < 1 - a:
        q = u - 0.5 * a
    else:
        q = 1 - a - start(1 - u)
    return 4 * pi * q / (1 - a)


@dataclass
class Frame:
    i: int
    shot: int
    source: float
    car: np.ndarray
    depth: float
    spin: float
    eye: np.ndarray
    basis: np.ndarray
    width: float
    distance: float
    shift: np.ndarray
    aperture: float
    cover: float
    chair: float
    anchors: np.ndarray

    def xy(self, p):
        a, b, c = self.basis @ (p - self.eye)
        return (
            np.array([480, 270])
            + self.shift / 2
            + np.array([a, -b]) * (960 * self.distance / (-c * self.width))
        )


def centres(source, car, depth):
    angles = sample(source)[3:].reshape(2, 3)
    pivot = np.array(RIG["pivot"])
    pts = []
    for sign, w in zip((-1, 1), angles):
        for k in ("upper", "lower"):
            p = pivot + axis_angle(w) @ (RIG[k] - pivot) + [0.0, 0.0, depth]
            pts.append(OFFSET + car + p * [sign, 1, 1])
    return np.array(pts)


def orbit(yaw, pitch):
    a, b = radians(yaw), radians(pitch)
    z = np.array([sin(a) * cos(b), sin(b), cos(a) * cos(b)])
    x = unit(np.cross([0, 1, 0], z))
    return np.array([x, np.cross(z, x), z])


def orient(a, b, u):
    z = unit(mix(a[2], b[2], u))
    x = unit(np.cross(mix(a[1], b[1], u), z))
    return np.array([x, np.cross(z, x), z])


def glide(t):
    # Integrate one positive velocity with short, smooth start/stop ramps.
    a = 0.20

    def ramp_area(t):
        return a * (t / a) ** 4 if t < a / 2 else t - a * 0.5 + a * (1 - t / a) ** 4

    t = clamp(t)
    if t < a:
        return ramp_area(t) / (1 - a)
    if t > 1 - a:
        return 1 - ramp_area(1 - t) / (1 - a)
    return (t - a * 0.5) / (1 - a)


def knead_time(i):
    # Integrate smoothstep velocity for 12 frames. Start six source frames
    # later at rest, so there is no catch-up or phase change after f201.
    t = clamp((i - 189) / 12)
    first = 36 + 12 * (t**3 - 0.5 * t**4)
    return first + min(167, max(0, i - 201)) + min(214, max(0, i - 650))


def plan(i):
    if not 0 <= i < TOTAL:
        raise ValueError(i)
    shot = int(np.searchsorted(CUTS, i, side="right") - 1)
    # Hold only the kneading channel during the other isolated movements.
    # The second run picks up the next measured sample, through the return.
    source = knead_time(i)
    car = easing_travel(i) if shot == 2 else np.zeros(3)
    # Cosine velocity ramps for the two short reversals, no stationary hold.
    t = clamp(min(i - 369, 530 - i) / 80.5)
    a = 0.125

    def entry(q):
        return 0.5 * (q - a * sin(pi * q / a) / pi)

    depth = (
        80
        * (entry(t) if t < a else (1 - a - entry(1 - t) if t > 1 - a else t - 0.5 * a))
        / (1 - a)
    )
    spin = spin_angle(i)
    pts = centres(source, car, depth)
    cover = 1 - clamp((i - 27) / 62) + clamp((i - 824) / 70)
    chair = float(shot not in (4, 5, 6))
    shift = np.zeros(2)
    aperture = 14
    if shot in (0, 1, 2, 3, 7):
        # One nodal line and a single fixed prime for all upholstered views.
        # The mild bank is part of the calibrated still, never animated.
        basis = orient(M, orbit(14, 4), 0.27)
        target = np.zeros(3)
        shift = np.array([82.0, 78.0])
        travel = 1 - glide(i / 89) if i < 90 else glide((i - 830) / 69)
        dist = 2600 + 230 * travel
        width = dist * (1870 / 2600)
    elif shot == 4:
        basis = orbit(69, 6)
        shift[0] = 188
        width = 1160
        target = np.array([57, -7, -41])
        dist = 1970
        aperture = 19
    elif shot == 5:
        # A fixed macro camera makes the hub's own rotation unambiguous.
        basis = orbit(44, 8)
        target = pts[0] - basis[0] * 36
        width = 394
        dist = 1145
        aperture = 17
    else:
        # Travel on the optical axis. Fixed lens shift allows the end bars
        # to fit without panning to reframe as the camera recedes.
        basis = orbit(19, 41)
        target = np.array([0.0, 0.0, -125.0]) - 171 * basis[1] - 45 * basis[0]
        shift = np.array([-30.0, 116.0])
        u = glide((i - 651) / 158)
        dist = 1.45 * 1210 * (2680 / 1210) ** u
        width = dist / 1.45
        aperture = 18
    eye = target + basis[2] * dist
    return Frame(
        i,
        shot,
        source,
        car,
        depth,
        spin,
        eye,
        basis,
        width,
        dist,
        shift,
        aperture,
        cover,
        chair,
        pts,
    )


def build(stage, quality=False, check=False, spp=2, baseline=False):
    import bpy

    import mechanism
    import render
    import trim
    from parts import link, materials, rand

    rand.seed(171)
    if check:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        sc = bpy.context.scene
    else:
        sc = render.setup(32 if quality else spp)
        sc.render.resolution_percentage = 100 if quality else 50
        if quality and stage == "knead" and not baseline:
            # Narrow moving glints need more in-camera integration. The
            # wider kernel is intentionally restricted to this one segment.
            sc.cycles.filter_width = 3.85
            sc.cycles.samples = 48
            sc.cycles.adaptive_min_samples = 24
            sc.cycles.adaptive_threshold = 0.017
        sc.cycles.use_animated_seed = False
        if not quality:
            sc.cycles.use_adaptive_sampling = False
        sc.render.use_persistent_data = True
        sc.render.image_settings.compression = 3
        if not quality:
            sc.cycles.max_bounces = 3
            sc.cycles.glossy_bounces = 2
            sc.cycles.diffuse_bounces = 1
        dev = bpy.context.preferences.addons["cycles"].preferences.devices
        print("METAL", [(d.name, d.type) for d in dev if d.use], flush=True)
    root = link("Film", None)
    root.scale = (1.0,) * 3 if check else (S,) * 3
    dark = stage in DARK
    m = materials(mould=stage == "spin")
    pose = mechanism.build(root, m, dark)
    if not dark:
        trim.build(root, m, True)
        sheet = sc.objects["Translucent backrest"]
        # Leave the same sheet in every chair reel. Alpha reaches zero in
        # local cloth coordinates, with no light-link change at a reel boundary.
        for o in sc.objects:
            if o.type not in ("CURVE", "MESH"):
                continue
            mat = o.active_material
            if (
                mat
                and mat.node_tree
                and any(n.type == "MIX_SHADER" for n in mat.node_tree.nodes)
            ):
                o.hide_render = True
        if stage in COVERED:
            sheet.hide_render = False
            coords = np.empty(len(sheet.data.vertices) * 3, np.float32)
            sheet.data.vertices.foreach_get("co", coords)
            pose.sweep = (sheet, coords.reshape(-1, 3))
    if not check:
        render.camera(sc, "match_ref")
        render.lights(sc, dark, False)
        if stage in COVERED:
            # These two local light cards belong under the upholstery.
            receivers = bpy.data.collections.new("Inside cloth")
            for obj in sc.objects:
                if obj.type in ("CURVE", "MESH") and obj != sheet:
                    receivers.objects.link(obj)
            for lightname in ("Track bounce", "Sill bounce"):
                sc.objects[lightname].light_linking.receiver_collection = receivers
    return sc, pose


def cloth_alpha(xyz, p):
    # Evaluate coverage on the real cloth vertices, in projected units.
    # The feather passes the lower image gate at the same speed as the
    # interior. The upper stop is above the zipper, the lower one is
    # beyond the frame. No last-frame clear of hidden vertices.
    q = (xyz - p.eye) @ p.basis.T
    y = 270 + p.shift[1] / 2 + q[:, 1] * (960 * p.distance / p.width) / q[:, 2]
    y += 2.1 * np.sin(xyz[:, 0] * 0.034) + 0.014 * xyz[:, 0]
    gate = 48 + (1.0 - p.cover) * (592 - 48)
    a = np.clip(0.5 + (np.clip(y, 76, 562) - gate) / 52, 0, 1)
    return a * a * (3 - 2 * a)


def apply_pose(scene, pose, p, check=False):
    from mathutils import Matrix

    pose(
        p.source,
        angles=sample(p.source)[3:].reshape(2, 3),
        depth=p.depth,
        spin=(p.spin, p.spin, -p.spin, -p.spin),
    )
    scene.objects["carriage"].location = OFFSET + p.car
    if hasattr(pose, "sweep") and not check:
        sheet, xyz = pose.sweep
        a = cloth_alpha(xyz, p)
        sheet.data.attributes["seam_fade"].data.foreach_set(
            "value", a.astype(np.float32)
        )
        sheet.data.update()
    if not check:
        cam = scene.camera
        cam.location = p.eye * S
        cam.rotation_euler = Matrix(p.basis.T).to_euler()
        cam.data.lens = 36 * p.distance / p.width
        cam.data.shift_x = -p.shift[0] / 1920
        cam.data.shift_y = p.shift[1] / 1920
        cam.data.dof.aperture_fstop = p.aperture
        cam.data.dof.focus_distance = p.distance * S


def movie(stage, spp=2, probe=False, span=None, reference=False, match=False):
    import bpy

    quality = span is not None or stage in TESTS
    if span is not None:
        reel = stage
        a, b = span
    elif quality:
        reel, a = TESTS[stage]
        b = a + 12
    else:
        reel = stage
        a, b = REELS[stage]
    if span is not None:
        dest = NATIVE
        name = ("wide" if match else "plate" if reference else "raw") + f"_{a:04d}_{b-1:04d}"
        if (dest / (name + ".json")).exists():
            raise FileExistsError(name)
    else:
        dest = CACHE if not quality else OUT
        name = f"flicker_r7{stage[4:]}_12" if quality else stage
    sc, pose = build(reel, quality, spp=spp, baseline=stage == "test")
    if span is not None:
        # The Cycles reconstruction widths are already calibrated at native
        # 1080p (2.18, or 3.85 on kneading). Screen mattes scale in film_edit.
        assert (sc.render.resolution_x, sc.render.resolution_y,
                sc.render.resolution_percentage) == (1920, 1080, 100)
        if reference:
            sc.cycles.samples = 48
            sc.cycles.use_adaptive_sampling = False
        if match:
            assert not reference and reel == "lift" and span == MATCH_LIFT
            # Persistent Cycles sessions cache their initial sampling LUT.
            # Render a second, constant footprint for the identical frame.
            sc.cycles.filter_width = 3.85
            sc.cycles.samples = 48
            sc.cycles.adaptive_min_samples = 24
            sc.cycles.adaptive_threshold = 0.017
    frames = range(a, b)
    if probe:
        frames = sorted({a, a + (b - a) // 2, b - 1})
    folder = CACHE / "probe" if probe else dest
    folder.mkdir(exist_ok=True, parents=True)
    cmd = [
        FF,
        "-loglevel",
        "error",
        "-y",
        "-f",
        "image2pipe",
        "-threads",
        "1",
        "-vcodec",
        "png",
        "-framerate",
        "30",
        "-i",
        "pipe:0",
        "-an",
        "-c:v",
        "libx264rgb",
        "-crf",
        "0",
        "-preset",
        "ultrafast",
        "-threads",
        "1" if span is not None else "3",
        "-g",
        "15",
    ]
    tic = time.perf_counter()
    times = []
    tmp = folder / (name + ".pending.mkv")
    with tempfile.TemporaryDirectory(dir=NATIVE if span is not None else CACHE) as scratch:
        sc.render.filepath = str(Path(scratch) / "one.png")
        with subprocess.Popen(cmd + [str(tmp)], stdin=subprocess.PIPE) as stream:
            for i in frames:
                t = time.perf_counter()
                p = plan(i)
                apply_pose(sc, pose, p)
                bpy.ops.render.render(write_still=True)
                stream.stdin.write(Path(sc.render.filepath).read_bytes())
                times.append(time.perf_counter() - t)
                if span is not None or len(times) % 20 == 0 or len(times) < 3 or i == b - 1:
                    print(
                        f"STEP {stage} {i} {len(times)}/{len(frames)} avg={np.mean(times):.3f}",
                        flush=True,
                    )
        if stream.returncode:
            raise RuntimeError("ffmpeg pipe failed")
    tmp.replace(folder / (name + ".mkv"))
    info = {
        "stage": reel,
        "reference": reference,
        "adaptive": sc.cycles.use_adaptive_sampling,
        "start": a,
        "stop": b,
        "frames": list(frames),
        "spp": sc.cycles.samples,
        "pixel_filter": sc.cycles.filter_width,
        "times": times,
        "total": time.perf_counter() - tic,
    }
    (folder / (name + ".json")).write_text(json.dumps(info))
    print("DONE", name, len(times), round(info["total"], 2), flush=True)


def split_range(first, last):
    """Inclusive CLI endpoints, retaining absolute frame indices in every shot."""
    if not 0 <= first <= last < TOTAL:
        raise ValueError((first, last))
    for stage, (start, stop) in REELS.items():
        a, b = max(first, start), min(last + 1, stop)
        if a < b:
            yield stage, (a, b)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("stages", nargs="*")
    parser.add_argument("--range", type=int, nargs=2, metavar=("FIRST", "LAST"),
                        help="inclusive absolute film frames, with --quality")
    parser.add_argument("--quality", action="store_true")
    parser.add_argument("--plate", action="store_true", help="48-sample matching exposure")
    parser.add_argument("--match-kernel", action="store_true",
                        help="Ease into the native kneading filter at the end of lift")
    parser.add_argument("--spp", type=int, default=2, choices=range(1, 9))
    parser.add_argument("--probe", action="store_true")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :])
    if args.match_kernel and (args.plate or args.range != [MATCH_LIFT[0], MATCH_LIFT[1]-1]):
        parser.error("--match-kernel requires --quality --range 171 188 only")
    if args.range is not None:
        if not args.quality or args.stages or args.probe:
            parser.error("Use --quality --range FIRST LAST [--plate] without shot names")
        for key, span in split_range(*args.range):
            movie(key, span=span, reference=args.plate, match=args.match_kernel)
    elif args.quality or args.plate or not args.stages or set(args.stages)-set(REELS)-set(TESTS):
        parser.error("Expected a valid shot or --quality --range FIRST LAST")
    else:
        CACHE.mkdir(exist_ok=True, parents=True)
    for key in args.stages:
        if key in TESTS and args.probe:
            parser.error("The full-resolution test is exactly twelve frames")
        movie(key, args.spp, args.probe)
