"""Produce two video-only masters from the same CPU frame, without an image sequence."""

import subprocess, time, json
from PIL import ImageFont, Image, ImageDraw
from pathlib import Path
from atlas import OUT, CACHE
from preview import Setup, Preview, cv2, np, shot, folder, ease

FF = str(Path.home() / ".local/bin/ffmpeg")


def label():
    caption = "이해를 돕기 위한 연출 이미지"
    font = ImageFont.truetype("/System/Library/Fonts/AppleSDGothicNeo.ttc", 56, index=4)
    mask = Image.new("L", (4 * 236, 4 * 51))
    ImageDraw.Draw(mask).text((4 * 216, 4 * 32), caption, font=font, anchor="rs", fill=255)
    alpha = cv2.resize(np.array(mask), (236, 51), interpolation=cv2.INTER_AREA).astype("f") / 255
    shade = cv2.GaussianBlur(cv2.dilate(alpha, np.ones((3, 3), "uint8")), (0, 0), 1.5) * 0.88
    return alpha[:, :, None] * 0.91, shade[:, :, None]


def marked(bgr, caption):
    alpha, shade = caption
    out = bgr.copy()
    patch = out[-51:, -236:]
    patch[:] = np.clip(
        patch * (1 - shade) * (1 - alpha) + np.array([251, 244, 233]) * alpha + 0.5, 0, 255
    )
    return out


def encoder(name):
    return subprocess.Popen(
        [
            FF,
            "-v",
            "error",
            "-y",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            "960x540",
            "-r",
            "30",
            "-i",
            "pipe:0",
            "-an",
            "-vf",
            "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
            "-colorspace",
            "bt709",
            "-color_primaries",
            "bt709",
            "-color_trc",
            "bt709",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-threads",
            "2",
            "-crf",
            "13",
            "-force_key_frames",
            "4,6.5",
            "-movflags",
            "+faststart",
            str(CACHE / name),
        ],
        stdin=subprocess.PIPE,
    )


def run():
    validated = json.loads((OUT / "preview_checks.json").read_text())
    assert len(validated) == 300 and not any(x["intersections"] for x in validated)
    start = time.monotonic()
    setup = Setup()
    scene = None
    caption = label()
    names = ["preview_body_clean.mp4", "preview_body.mp4"]
    encoders = [encoder(name) for name in names]
    log = []
    for i in range(300):
        t = time.monotonic()
        cut = not scene or scene.name != shot(i)
        if cut:
            scene = Preview(setup, shot(i))
            prev = None
        bgr, q = scene.render_at(i)
        for k in ("centres", "skin", "muscle", "pitch", "z", "spin", "raw"):
            assert np.allclose(q[k], validated[i][k], atol=1e-5)
        assert setup.digest() == validated[i]["bone_sha256"]
        if i in [56, 158, 243]:
            assert np.array_equal(bgr, cv2.imread(str(folder / (scene.name + ".png"))))
        if i in [0, 79, 136, 299]:
            cv2.imwrite(str(folder / ("f%03d.png" % i)), bgr)
        # Raw dot plate before intentional gain, opacity, depth and encoding.
        delta = abs(scene.dot - prev) if prev is not None else np.zeros_like(scene.dot)
        prev = scene.dot.copy()
        if cut:
            np.save(CACHE / (scene.name + "_dot.npy"), prev)
        gain = scene.reveal * (1 - 0.97 * ease((i - 275) / 24))
        encoders[0].stdin.write(bgr.tobytes())
        encoders[1].stdin.write(marked(bgr, caption).tobytes())
        log.append(
            dict(
                frame=i,
                shot=scene.name,
                dot_gain=gain,
                dot_energy=float(scene.dot.sum()),
                dot_delta=float(delta.mean()),
                dot_over_10pct=int(np.sum(delta > 0.10)),
                seconds=time.monotonic() - t,
            )
        )
        if not i % 15:
            print(
                i, scene.name, round(time.monotonic() - start, 2), log[-1]["dot_over_10pct"], flush=True
            )
    for encoder_instance in encoders:
        encoder_instance.stdin.close()
        assert encoder_instance.wait() == 0
    for name in names:
        (CACHE / name).replace(OUT / name)
    (OUT / "preview_render.json").write_text(
        json.dumps(dict(total_s=time.monotonic() - start, rows=log), indent=1)
    )
    print("encoded", round(time.monotonic() - start, 2), flush=True)


if __name__ == "__main__":
    run()
