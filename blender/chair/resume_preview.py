"""Resume only the 540p R7 reels, one bounded Blender process per shot."""
import json
import argparse
import os
import re
import shutil
import subprocess
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
CACHE = HERE.parents[1] / "out/massage_chair/.film7"
BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"
FF = str(Path.home() / ".local/bin/ffmpeg")


def available():
    info = subprocess.check_output(["memory_pressure", "-Q"], text=True)
    return int(re.search(r"(\d+)%", info).group(1))


def run(script, args, cache_dir=CACHE):
    env = {**os.environ, "OMP_NUM_THREADS": "3", "OPENBLAS_NUM_THREADS": "1",
           "VECLIB_MAXIMUM_THREADS": "1", "TBB_NUM_THREADS": "3"}
    while True:
        found = subprocess.run(["pgrep", "-x", "Blender"], capture_output=True)
        if found.returncode not in (0, 1) or found.stderr:
            raise RuntimeError("Cannot check for another Blender process")
        if found.returncode == 1 and available() >= 30 and shutil.disk_usage(cache_dir).free > 5 * 2**30:
            break
        print("Waiting for Blender, memory or disk", flush=True)
        time.sleep(20)
    cmd = [BLENDER, "-b", "-t", "3", "--factory-startup", "--python-exit-code",
           "1", "-P", str(HERE / script), "--", *args]
    print("RUN", cmd, flush=True)
    with subprocess.Popen(cmd, env=env) as child:
        low_polls = 0
        while child.poll() is None:
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                free = available()
                rss = subprocess.run(["ps","-o","rss=","-p",str(child.pid)],
                                     capture_output=True,text=True).stdout.strip()
                print("MEM", free, rss, flush=True)
                low_polls = low_polls + 1 if free < 18 else 0
                if free < 15 or low_polls >= 2 or int(rss or 0) > 5 * 1024**2:
                    child.terminate()
                    raise MemoryError("Stopped this renderer to protect the machine")
        if child.returncode:
            raise RuntimeError(child.returncode)


def complete(key, a, b):
    movie = CACHE / (key + ".mkv")
    meta = CACHE / (key + ".json")
    if not meta.exists() or not movie.exists():
        return False
    data = json.loads(meta.read_text())
    if data["frames"] != list(range(a,b)) or data["spp"] != 6:
        return False
    proc = subprocess.run([FF, "-v", "error", "-xerror", "-threads", "1",
                           "-i", str(movie), "-progress", "pipe:1", "-f", "null", "-"],
                          text=True, stdout=subprocess.PIPE)
    return proc.returncode == 0 and re.findall(r"^frame=(\d+)$", proc.stdout, re.M)[-1:] == [str(b-a)]


def batch(keys):
    from film import REELS

    CACHE.mkdir(parents=True, exist_ok=True)
    for key in keys:
        a, b = REELS[key]
        if not complete(key,a,b):
            run("film.py",[key,"--spp","6"])
            assert complete(key,a,b), key
        print("VERIFIED",key,b-a,flush=True)
        if key in ("lift", "depth", "spin", "reveal"):
            names = list(range(82,89)) if key == "reveal" else [key]
            if not all((CACHE / f"plate_{i}.png").is_file() for i in names):
                run("film_plate.py", ["--only", key])
    print("Finished sequential preview renders", flush=True)


if __name__ == "__main__":
    from film import REELS

    parser = argparse.ArgumentParser()
    parser.add_argument("shots", nargs="*")
    args = parser.parse_args()
    if set(args.shots) - set(REELS):
        parser.error("Unknown reel")
    batch(args.shots or list(REELS))
