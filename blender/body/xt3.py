"""Compare the delivered clean masters at identical pixel addresses, no registration."""

import json, subprocess
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
from atlas import CACHE, OUT
from movie import FF
from preview3 import shot, CAMERAS, camera
from preview2 import camera as old
from surface import draw
from stability3 import project


def common_skin(a, b):
    # Use mesh visibility, independent of dot colour, texture or exposure.
    with np.load(CACHE / "motion_v2_FJ2810.npz") as mesh:
        v, f = mesh["v"], mesh["f"]
    m = np.ones((540, 960), "uint8")
    for cam in [camera(a)] + [old(i) for i in np.linspace(a, b - 1, 13).round().astype(int)]:
        buf = np.zeros((540, 960, 1), "f")
        draw(buf, np.column_stack((project(cam, v), np.ones((len(v), 2), "f"))), f)
        m &= buf[:, :, 0] > 0
    return cv2.erode(m, np.ones((7, 7), "uint8")).astype(bool)


# a through b-1. The clean, full-exposure interval starts at l and stops before h.
spans = [
    (0, 120, 25, 120, 240, 225, "측면"),
    (120, 195, 120, 195, 228, 251, "접촉 확대"),
    (195, 300, 195, 262, 190, 167, "후면"),
]


def statistics(f, r):
    # mean absolute step of full-range 8-bit display luma
    y = np.stack([cv2.transform(frame, np.array([[0.0722, 0.7152, 0.2126]], "f"))[r] for frame in f])
    diff = np.abs(np.diff(y.astype("int16"), axis=0))
    return dict(
        MAD=float(diff.mean()),
        max_pair_MAD=float(diff.mean(1).max()),
        over_2_pct=100 * float((diff > 2).mean()),
        pairs=len(diff),
    )


def compare():
    result = {}
    panels = []
    rois = []
    for ver in (2, 3):
        path = str(OUT / f"preview_body_v{ver}_clean.mp4")
        panels.append(
            subprocess.Popen(
                [FF, "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "bgr24", "pipe:1"],
                stdout=subprocess.PIPE,
            )
        )
    data = json.loads((OUT / "preview_v3_depth.json").read_text())["rows"]
    strips = []
    for a, b, l, h, x, y, name in spans:
        key = shot(a)
        r = data[a:b]
        cameras = np.array(
            [
                [
                    *q["angles"],
                    q["width"],
                    q["distance_mm"],
                    q["fov_x_deg"],
                    *q["eye_mm"],
                    *np.ravel(q["camera_basis"]),
                ]
                for q in r
            ]
        )
        assert np.ptp(cameras, axis=0).max() == 0
        q = dict(
            camera_min=cameras.min(0).tolist(),
            camera_max=cameras.max(0).tolist(),
            target=CAMERAS[key][0],
            crop_xywh=[x, y, 700, 1],
            min_margin_px=np.min([p["margin"] for p in r], 0).tolist(),
            unique_dot_maps=len({p["dot_sha"] for p in r}),
            unique_steady_patches=len({p["raw_sha"] for p in data[l:h]}),
            dot_region=r[0]["dot_region"],
        )
        assert q["unique_dot_maps"] == q["unique_steady_patches"] == 1
        far = np.load(CACHE / f"{key}_v3_far.npy")
        images = [[], []]
        for i in range(a, b):
            for k, d in enumerate(panels):
                v = np.frombuffer(d.stdout.read(960 * 540 * 3), "uint8").reshape(540, 960, 3)
                images[k].append(v)
        far &= common_skin(a, b)
        q["pixels"] = int(far.sum())
        assert far.sum() > 3000
        q["frames_full_gain"] = [l, h - 1]
        strips.append([])
        overlay = []
        for k, f in enumerate(images):
            q[f"v{k + 2}"] = dict(all=statistics(f, far), steady=statistics(f[l - a : h - a], far))
            line = np.stack([v[y, x : x + 700, ::-1] for v in f])
            strips[-1].append(np.repeat(line, 2, axis=0))
            m = f[(b - a) // 2].copy()
            m[far] = 0.5 * m[far] + np.array([98, 95, 15])
            cv2.line(m, (x, y), (x + 699, y), (120, 208, 255), 1)
            overlay.append(cv2.resize(m, (640, 360), interpolation=cv2.INTER_AREA))
        rois.append(np.hstack(overlay))
        for t in ["all", "steady"]:
            q[t + "_reduction_pct"] = 100 * (1 - q["v3"][t]["MAD"] / q["v2"][t]["MAD"])
        result[key] = q
        print(key, {k: v for k, v in q.items() if not k.startswith("camera")}, flush=True)
    for d in panels:
        assert not d.stdout.read(1) and d.wait() == 0
    cv2.imwrite(str(OUT / "preview_v3_masks.jpg"), np.vstack(rois), [cv2.IMWRITE_JPEG_QUALITY, 96])
    (OUT / "preview_v3_xt.json").write_text(json.dumps(result, indent=1))
    diagram(strips, result)


def diagram(strips, result):
    bg = "#091221"
    blue = "#80def8"
    white = "#eef5ff"
    light = "#aac0d6"
    canvas = Image.new("RGB", (1516, 1004), bg)
    draw = ImageDraw.Draw(canvas)

    def label(x, y, text, sz=20, c=light, bold=False, anchor="lt"):
        font = ImageFont.truetype(
            "/System/Library/Fonts/AppleSDGothicNeo.ttc", sz, index=6 if bold else 4
        )
        draw.text((x, y), text, font=font, fill=c, anchor=anchor)

    cols = [44, 772]
    label(44, 29, "화면 흔들림 비교", 35, white, True)
    label(
        1471,
        37,
        "가로는 화면의 x 위치   ·   아래로 갈수록 시간 경과   ·   한 프레임당 2행",
        21,
        light,
        False,
        "rt",
    )
    label(cols[0], 92, "2차     이동 카메라", 25, white, True)
    label(cols[1], 92, "3차     고정 카메라", 25, blue, True)
    top = 137
    for n, (a, b, l, h, x, y, name) in enumerate(spans):
        q = result[shot(a)]
        for k, col in enumerate(cols):
            label(col, top, f"{name}    f{a:03d}–{b - 1:03d}   ·   y {y}   ·   x {x}–{x + 699}", 19)
            mad = q["v" + str(k + 2)]["steady"]["MAD"]
            value = "0.001 미만" if 0 < mad < 0.001 else f"{mad:.3f}"
            label(col + 700, top, f"평균 휘도 차이   {value}", 19, blue if k else white, True, "rt")
            block = Image.fromarray(strips[n][k])
            canvas.paste(block, (col, top + 32))
            # Full exposure against the side of the strip.
            draw.rectangle([col - 7, top + 32 + 2 * (l - a), col - 5, top + 31 + 2 * (h - a)], fill=blue)
        top += 2 * (b - a) + 66
    draw.line((44, 927, 1472, 927), fill="#243a54", width=1)
    label(
        44,
        952,
        "고정된 무늬는 수직선으로 보입니다. 청록색 막대 구간에서 접촉부와 60 mm 이상 떨어진 영역의 프레임 간 휘도 차이를 절댓값으로 평균했습니다.",
        20,
    )
    canvas.save(OUT / "preview_v3_xt.jpg", quality=97, subsampling=0)


if __name__ == "__main__":
    compare()
