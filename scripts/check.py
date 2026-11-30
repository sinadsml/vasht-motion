"""Checks frames and finished videos.

    python check.py glitch FILM [--preview]                      finds single frames that don't belong
    python check.py sheet SOURCE OUT.jpg [--count 24] [--at 1.2,3.5] [--columns 6]
                                                                 contact sheet of a frame folder or a video
    python check.py video VIDEO [--film FILM]                    size, length, colour tags, loudness, black frames
"""
import argparse
import glob
import os
import re
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw

from project import Film, ffmpeg, ffmpeg_report


def make_sheet(files, out, columns=None, labels=None):
    if not files:
        sys.exit("No frames to put on the sheet")
    first = Image.open(files[0])
    tall = first.height > first.width
    columns = min(columns or (7 if tall else 4), len(files))
    width = 1960 // max(columns, 4)
    height = round(width * first.height / first.width)
    sheet = Image.new("RGB", (width * columns, height * -(-len(files) // columns)), "#222222")
    for i, path in enumerate(files):
        image = Image.open(path).convert("RGB").resize((width, height), Image.LANCZOS)
        label = labels[i] if labels else os.path.splitext(os.path.basename(path))[0]
        ImageDraw.Draw(image).text((8, 8), label, fill="white", stroke_width=2, stroke_fill="black")
        sheet.paste(image, ((i % columns) * width, (i // columns) * height))
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    sheet.save(out, quality=92)


def find_glitches(files):
    """Frames that differ from both neighbours much more than those neighbours differ from each other."""
    small = []
    for path in files:
        image = Image.open(path).convert("RGB")
        scale = 96 / max(image.size)
        small.append(np.asarray(image.resize([max(round(side * scale), 1) for side in image.size])).astype(float))
    found = []
    for i in range(1, len(small) - 1):
        before, after = np.abs(small[i] - small[i - 1]).mean(), np.abs(small[i] - small[i + 1]).mean()
        across = np.abs(small[i + 1] - small[i - 1]).mean()
        if min(before, after) > 6 and min(before, after) > 1.6 * across:
            found.append(os.path.splitext(os.path.basename(files[i]))[0])
    return found


def glitch(args):
    film, bad = Film(args.film), False
    for shot, count in film.shots:
        files = sorted(glob.glob(film.path("preview" if args.preview else "frames", shot, "[0-9]*.png")))[:count]
        found = find_glitches(files)
        bad = bad or bool(found) or len(files) < count
        missing = f", {count - len(files)} MISSING" if len(files) < count else ""
        print(f"{shot}: {len(files)} frames{missing}, " + (f"CHECK {', '.join(found)}" if found else "no odd frames"))
    if bad:
        print("Look at each marked frame beside its neighbours. A deliberate flash or a cut inside a shot is fine.")
    sys.exit(1 if bad else 0)


def sheet(args):
    if os.path.isdir(args.source):
        files = sorted(glob.glob(os.path.join(args.source, "[0-9]*.png")))
        n = min(args.count, len(files))
        make_sheet([files[round(i * (len(files) - 1) / max(n - 1, 1))] for i in range(n)], args.out, args.columns)
    else:
        length = duration(ffmpeg_report("-i", args.source))
        times = [float(t) for t in args.at.split(",")] if args.at else [
            length * (i + 0.5) / args.count for i in range(args.count)]
        with tempfile.TemporaryDirectory() as folder:
            files, labels = [], []
            for i, t in enumerate(times):
                path = os.path.join(folder, f"{i:04d}.png")
                ffmpeg("-ss", f"{t:.3f}", "-i", args.source, "-frames:v", 1, path)
                if os.path.exists(path):
                    files.append(path)
                    labels.append(f"{t:.2f}s")
            make_sheet(files, args.out, args.columns, labels)
    print(args.out)


def duration(report):
    found = re.search(r"Duration: (\d+):(\d+):([\d.]+)", report)
    if not found:
        sys.exit("Couldn't read this video")
    hours, minutes, seconds = found.groups()
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def video(args):
    report = ffmpeg_report("-i", args.video)
    length = duration(report)
    stream = re.search(r"Video: .*", report).group(0).strip()
    decoded = re.findall(r"frame=\s*(\d+)", ffmpeg_report("-stats", "-i", args.video, "-map", "0:v", "-f", "null", "-"))
    print(stream)
    print(f"{length:.2f} s, {decoded[-1] if decoded else '?'} frames, {os.path.getsize(args.video) / 1024 ** 2:.1f} MB")
    problems = []
    if args.film:
        film = Film(args.film)
        if abs(length - film.length) > 1.5 / film.fps:
            problems.append(f"length should be {film.length:.2f} s")
        if decoded and int(decoded[-1]) != film.frames:
            problems.append(f"there should be {film.frames} frames")
        if f"{film.width}x{film.height}" not in stream:
            problems.append(f"size should be {film.width}x{film.height}")
    if "bt709" not in stream:
        problems.append("no bt709 tag, so phones may shift the colours")
    if "Audio:" in report:
        levels = ffmpeg_report("-i", args.video, "-af", "ebur128=peak=true", "-f", "null", "-")
        summary = levels[levels.rfind("Summary"):]
        loudness, peak = re.search(r"I:\s+(-?[\d.]+|-inf)", summary), re.search(r"Peak:\s+(-?[\d.]+|-inf)", summary)
        print(f"Loudness {loudness.group(1)} LUFS, true peak {peak.group(1)} dBFS")
        if loudness.group(1) != "-inf" and not -16 <= float(loudness.group(1)) <= -12:
            problems.append("loudness is outside -16 to -12 LUFS")
        if peak.group(1) != "-inf" and float(peak.group(1)) > -0.9:
            problems.append("the true peak is too high")
    else:
        problems.append("there is no sound")
    black = re.findall(r"black_start:([\d.]+) black_end:([\d.]+)",
                       ffmpeg_report("-i", args.video, "-vf", "blackdetect=d=0.1:pix_th=0.04", "-an", "-f", "null", "-"))
    if black:
        problems.append("black gaps at " + ", ".join(f"{a}-{b} s" for a, b in black))
    print("CHECK: " + "; ".join(problems) if problems else "No problems found")
    sys.exit(1 if problems else 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    part = commands.add_parser("glitch")
    part.add_argument("film")
    part.add_argument("--preview", action="store_true")
    part.set_defaults(run=glitch)
    part = commands.add_parser("sheet")
    part.add_argument("source")
    part.add_argument("out")
    part.add_argument("--count", type=int, default=24)
    part.add_argument("--at")
    part.add_argument("--columns", type=int)
    part.set_defaults(run=sheet)
    part = commands.add_parser("video")
    part.add_argument("video")
    part.add_argument("--film")
    part.set_defaults(run=video)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
