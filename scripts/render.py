"""Renders a film's shots with Blender.

    python render.py FILM --stills 8 [shot ...]     quick stills and a contact sheet for each shot
    python render.py FILM --preview [shot ...]      every frame at 40% size, into preview/
    python render.py FILM --time [shot ...]         times a few final-quality frames and estimates the full render
    python render.py FILM [shot ...]                final quality, into frames/

--stills also takes frame numbers: --stills 1,24,60. Finished frames are skipped, so a stopped render resumes.
When a shot's script changes, its old preview frames move to preview/_old. Final frames are expensive, so the
script stops and asks for --fresh (move them aside and render again) or --keep (reuse them). Changes to assets
aren't detected, so use --fresh after replacing one.
"""
import argparse
import glob
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time

from check import make_sheet
from project import Film, find_blender, memory_headroom


def fingerprint(film, shot, count):
    digest = hashlib.sha256(json.dumps([film.fps, film.width, film.height, count]).encode())
    # Any other Python file in shots/ is a helper that the shots may import.
    helpers = [path for path in sorted(glob.glob(film.path("shots", "*.py")))
               if os.path.splitext(os.path.basename(path))[0] not in film.start]
    for path in (film.path("shots", shot + ".py"), film.path("lib", "film3d.py"), *helpers):
        with open(path, "rb") as source:
            digest.update(source.read().replace(b"\r\n", b"\n"))
    return digest.hexdigest()


def frames_in(folder):
    return sorted(glob.glob(os.path.join(folder, "[0-9]*.png")))


def prepare(film, shot, count, root, args):
    """Makes sure frames from an older version of the shot are never mixed with new ones."""
    folder = film.path(root, shot)
    stamp, current = os.path.join(folder, ".source"), fingerprint(film, shot, count)
    if frames_in(folder):
        known = ""
        if os.path.exists(stamp):
            with open(stamp) as source:
                known = source.read().strip()
        if args.fresh or (known != current and root == "preview" and not args.keep):
            old = film.path(root, "_old", f"{shot}-{time.strftime('%Y%m%d-%H%M%S')}")
            os.makedirs(os.path.dirname(old), exist_ok=True)
            shutil.move(folder, old)
            print(f"{shot}: moved the old frames to {old}")
        elif known != current and not args.keep:
            sys.exit(f"{shot}: frames/{shot} was rendered from a different version of this shot. Add --fresh to "
                     "move those frames aside and render again, or --keep to reuse them.")
    os.makedirs(folder, exist_ok=True)
    with open(stamp, "w") as target:
        target.write(current)


def blender(film, shot, *options):
    """Runs one shot and returns True if it worked. Everything Blender prints goes to logs/<shot>.log."""
    os.makedirs(film.path("logs"), exist_ok=True)
    log = film.path("logs", shot + ".log")
    with open(log, "w", encoding="utf-8") as target:
        done = subprocess.run([find_blender(), "-b", "--factory-startup", "--python-exit-code", "1", "-P",
                               film.path("shots", shot + ".py"), "--", *map(str, options)], stdin=subprocess.DEVNULL, stdout=target, stderr=subprocess.STDOUT)
    if done.returncode == 0:
        return True
    with open(log, encoding="utf-8", errors="replace") as source:
        lines = [line.rstrip() for line in source if line.strip() and "Deprecat" not in line]
    print(f"{shot} failed. The end of {log}:\n  " + "\n  ".join(lines[-12:]))
    return False


def stills(film, shot, count, wanted):
    if "," in wanted:
        frames = wanted
    else:
        n = min(int(wanted), count)
        frames = ",".join(str(round(1 + (count - 1) * i / max(n - 1, 1))) for i in range(n))
    folder = film.path("stills", f"{shot}-{time.strftime('%Y%m%d-%H%M%S')}")
    if not blender(film, shot, "--preview", "--frames", frames, "--out", folder):
        return False
    sheet = folder + ".jpg"
    make_sheet(frames_in(folder), sheet)
    print(f"{shot}: {sheet}")
    return True


def estimate(film, shots):
    """Times consecutive frames from each shot's middle, without counting the first one's scene setup."""
    total = 0.0
    for shot, count in shots:
        n = min(4, count)
        first = max(1, min(count // 2, count - n + 1))
        folder = film.path("stills", f"{shot}-timing-{time.strftime('%Y%m%d-%H%M%S')}")
        began = time.time()
        if not blender(film, shot, "--frames", f"{first}-{first + n - 1}", "--out", folder):
            return False
        times = [os.path.getmtime(path) for path in frames_in(folder)]
        each = (times[-1] - times[0]) / (n - 1) if n > 1 else time.time() - began
        setup = max(times[0] - began - each, 0)
        done = len(frames_in(film.path("frames", shot)))
        left = each * (count - done) + (setup if done < count else 0)
        total += left
        print(f"{shot}: {each:.1f} s a frame, {count - done} frames left, about {left / 60:.0f} min. Check {folder}")
    print(f"About {total / 3600:.1f} h in total. Frames with more glass, blur or detail will take longer.")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("film")
    parser.add_argument("shots", nargs="*")
    parser.add_argument("--stills", metavar="COUNT|FRAMES")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--time", action="store_true")
    parser.add_argument("--fresh", action="store_true")
    parser.add_argument("--keep", action="store_true")
    args = parser.parse_args()

    film = Film(args.film)
    unknown = [shot for shot in args.shots if shot not in film.start]
    if unknown:
        sys.exit(f"Not in timeline.json: {', '.join(unknown)}")
    shots = [(shot, count) for shot, count in film.shots if not args.shots or shot in args.shots]

    free = memory_headroom()
    if free is not None and free < 8:
        print(f"Only {free:.1f} GB of memory is free. Cycles may stop with a GPU memory error. Close heavy programs, "
              "and on Windows check for a service that uses far too much memory. Restarting the computer clears it.")
    disk = shutil.disk_usage(film.folder).free / 1024 ** 3
    if disk < 20:
        print(f"Only {disk:.0f} GB of disk space is free. 16-bit 1080p frames are about 5-8 MB each.")

    if args.time:
        sys.exit(0 if estimate(film, shots) else 1)
    failed = []
    for shot, count in shots:
        if args.stills:
            worked = stills(film, shot, count, args.stills)
        else:
            root = "preview" if args.preview else "frames"
            prepare(film, shot, count, root, args)
            worked = blender(film, shot, *(["--preview"] if args.preview else []))
            print(f"{shot}: {len(frames_in(film.path(root, shot)))}/{count} frames at {time.strftime('%H:%M')}", flush=True)
        if not worked:
            failed.append(shot)
    if failed:
        sys.exit(f"Failed: {', '.join(failed)}")


if __name__ == "__main__":
    main()
