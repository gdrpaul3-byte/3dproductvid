"""10-second V2, direct H.264 pipes. Two CPU workers, bounded in-flight frames."""

from concurrent.futures import ProcessPoolExecutor
import time, json
import numpy as np
import cv2
from PIL import Image, ImageDraw, ImageFont
from atlas import CACHE, OUT
from preview2 import View, Setup, folder, shot
from movie import encoder

names = ["preview_body_v2_clean.mp4", "preview_body_v2.mp4"]
box = (641, 471, 910, 511)


def label():
    font = ImageFont.truetype("/System/Library/Fonts/AppleSDGothicNeo.ttc", 88, index=4)
    x, y, u, v = box
    w, h = u - x, v - y
    a = Image.new("L", (4 * w, 4 * h))
    ImageDraw.Draw(a).text(
        (2 * w, 2 * h - 2), "이해를 돕기 위한 연출 이미지", font=font, anchor="mm", fill=255
    )
    k = Image.new("L", a.size)
    ImageDraw.Draw(k).rounded_rectangle((0, 0, w * 4 - 1, h * 4 - 1), radius=26, fill=209)
    return tuple(
        cv2.resize(np.array(p), (w, h), interpolation=cv2.INTER_AREA).astype("f")[:, :, None] / 255
        for p in [a, k]
    )


def marked(bgr, caption):
    alpha, shade = caption
    out = bgr.copy()
    x, y, u, v = box
    a = out[y:v, x:u]
    a[:] = np.clip(
        (a * (1 - shade) + np.array([20, 11, 6]) * shade) * (1 - alpha)
        + np.array([254, 249, 244]) * alpha
        + 0.5,
        0,
        255,
    )
    return out


def init():
    global S, scene, records
    cv2.setNumThreads(1)
    S = Setup()
    scene = None
    records = json.loads((OUT / "preview_v2_checks.json").read_text())


def worker(i):
    global scene
    t = time.monotonic()
    if scene is None or scene.name != shot(i):
        scene = View(S, shot(i))
    bgr, q, r = scene.render_at(i)
    assert S.digest() == records[i]["bone_sha256"]
    for k in ["centres", "spin", "skin", "muscle", "pitch", "raw"]:
        assert np.allclose(q[k], records[i][k], atol=1.0e-5)
    if i in [27, 61, 120, 158, 194, 211, 242, 299]:
        assert np.array_equal(bgr, cv2.imread(str(folder / f"f{i:03d}.png")))
    if i in [0, 10, 60, 119, 137, 178, 195, 275, 287, 292]:
        cv2.imwrite(str(folder / f"f{i:03d}.png"), bgr)
    if i in (0, 120, 195):
        np.save(CACHE / (shot(i) + "_material2.npy"), scene.fixed_dot)
    r.update(energy=float(scene.dot.sum()), seconds=time.monotonic() - t)
    return bgr, r


def main():
    data = json.loads((OUT / "preview_v2_checks.json").read_text())
    assert len(data) == 300 and not any(x["intersections"] for x in data)
    start = time.monotonic()
    cap = label()
    rows = []
    with ProcessPoolExecutor(max_workers=2, initializer=init) as pool:
        enc = [encoder(name) for name in names]
        jobs = {j: pool.submit(worker, j) for j in range(5)}
        for i in range(300):
            bgr, row = jobs.pop(i).result()
            if i + 5 < 300:
                jobs[i + 5] = pool.submit(worker, i + 5)
            enc[0].stdin.write(bgr.tobytes())
            enc[1].stdin.write(marked(bgr, cap).tobytes())
            rows.append(row)
            if i % 15 == 0:
                print(
                    i,
                    round(time.monotonic() - start, 2),
                    row["visible_treads"],
                    row.get("margin"),
                    flush=True,
                )
        for e in enc:
            e.stdin.close()
            assert e.wait() == 0
    elapsed = time.monotonic() - start
    for name in names:
        (CACHE / name).replace(OUT / name)
    (OUT / "preview_v2_depth.json").write_text(
        json.dumps(dict(seconds=elapsed, rows=rows), indent=1, allow_nan=False)
    )
    print("Total seconds", elapsed)


if __name__ == "__main__":
    main()
