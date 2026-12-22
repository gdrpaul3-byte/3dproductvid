"""Side-by-side review and final contact sheet, no reference pixels enter Blender."""

import argparse
import struct
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / "out/massage_chair"
ref = root / "refs/chair_full_1s.png"
ff = Path.home() / ".local/bin/ffmpeg"


def compose(inputs, filters, destination):
    files = [s for f in inputs for s in ["-i", str(f)]]
    subprocess.run(
        [
            str(ff),
            "-loglevel",
            "error",
            *files,
            "-filter_complex",
            filters,
            "-frames:v",
            "1",
            "-q:v",
            "1",
            "-y",
            str(destination),
        ],
        check=True,
    )


def compare(n=None):
    file = out / ("work" if n else "qc") / "match_ref.png"
    # The supplied enlargement is exactly a 2x crop of the full photo.
    # Every pass retains both the native enlarged pair and the full view.
    compose(
        [root / "refs/chair_mech_1s.png", file],
        "[1]scale=1920:1080:flags=lanczos,crop=720:900:760:180,scale=1440:1800:flags=lanczos[b];[0][b]hstack",
        out / (f"pass5_{n:02}.jpg" if n else "compare_mech.jpg"),
    )
    compose(
        [ref, file],
        "[1]scale=1920:1080:flags=lanczos[b];[0][b]hstack",
        out / (f"pass5_{n:02}_full.jpg" if n else "compare.jpg"),
    )


def cycle(n=None):
    files = []
    parts = []
    for i, shot in enumerate(("match_ref", "cycle_2", "cycle_3", "cycle_4")):
        ref = root / f"refs/chair_arm_bright_{i + 1}.png"
        frame = out / ("work" if n or i else "qc") / (shot + ".png")
        files.extend([ref, frame])
        # Same 480 x 640 rectangle, x1.5 display gain in size. The display lift
        # is only applied to the render in this diagnostic pairing.
        parts.append(
            f"[{2 * i + 1}]scale=1920:1080:flags=lanczos,crop=480:640:900:250,scale=720:960:flags=lanczos,eq=gamma=1.52[b{i}]"
        )
        parts.append(f"[{2 * i}][b{i}]hstack[p{i}]")
    parts += ["[p0][p1]hstack[top]", "[p2][p3]hstack[bottom]", "[top][bottom]vstack"]
    compose(
        files,
        ";".join(parts),
        out / (f"pass5_{n:02}_cycle.jpg" if n else "compare_cycle.jpg"),
    )


def port_cycle():
    # The left travel limit is outside the supplied right-arm reference crop.
    video = root / "refs/chair_ref.mp4"
    filters = [
        "[0]select='eq(n,30)+eq(n,60)+eq(n,72)+eq(n,90)',crop=320:488:764:278,eq=gamma=1.68,tile=4x1[real]"
    ]
    files = [video]
    for i, name in enumerate(["match_ref", "cycle_2", "cycle_3", "cycle_4"], 1):
        files.append(out / ("qc" if i == 1 else "work") / (name + ".png"))
        filters.append(f"[{i}]crop=320:488:764:278,eq=gamma=1.68[r{i}]")
    filters += ["[r1][r2][r3][r4]hstack=inputs=4[model]", "[real][model]vstack"]
    compose(files, ";".join(filters), out / "compare_cycle_left.jpg")


def contact():
    names = [
        "match_ref",
        "mech_closeup",
        "roller_macro",
        "knead_a",
        "knead_b",
        "xray_reveal",
        "dark_chassis",
        "side_depth",
        "travel_top",
        "travel_bottom",
    ]
    files = [out / "qc" / (x + ".png") for x in names]
    filters = []
    for i, path in enumerate(files):
        with path.open("rb") as fp:
            assert struct.unpack(">II", fp.read(24)[16:]) == (1920, 1080), path
        filters.append(f"[{i}]scale=896:504:flags=lanczos[v{i}]")
    layout = "|".join(f"{i % 2 * 904}_{i // 2 * 512}" for i in range(10))
    filters.append(
        "".join(f"[v{i}]" for i in range(10))
        + f"xstack=inputs=10:layout={layout}:fill=0x15171C"
    )
    compose(files, ";".join(filters), out / "contact_sheet.jpg")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--passno", type=int)
    args = p.parse_args()
    compare(args.passno)
    cycle(args.passno)
    if not args.passno:
        port_cycle()
        contact()
