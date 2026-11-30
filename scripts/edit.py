"""Joins the shots, lays the titles over them, mixes the sound and encodes the film.

    python edit.py FILM --preview      from preview/ to the next out/<name>-preview-N.mp4
    python edit.py FILM                from frames/ to out/<name>.mp4, or -2, -3 and so on if that exists

--keep-titles and --keep-sound reuse the last build of each. A video over 28 MB also gets a smaller -light copy,
because many chat and upload tools stop at 30 MB.

Titles come from titles/index.html. Sound comes from titles/score.py, which writes build/music.wav and
build/effects.wav, and from the voice lines in timeline.json:

    "voice":  {"source": "assets/voice.mp3", "lines": {"hello": ["shot", seconds into the shot, from, to]}}
    "mix":    {"music": -6, "effects": -3, "voice": 0, "duck": 4.5, "loudness": -14}
    "finish": {"bloom": 0, "grain": 0, "filter": ""}

All three are optional. The finish is off by default so each film can choose its own. `filter` is any ffmpeg video
filter, such as a LUT or curves. It runs under the titles.
"""
import argparse
import asyncio
import glob
import json
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from playwright.async_api import Error as BrowserError
from playwright.async_api import async_playwright

from project import Film, ffmpeg, ffmpeg_report, find_ffmpeg, run

MIX = {"music": -6, "effects": -3, "voice": 0, "duck": 4.5, "loudness": -14}
RATE = 48000


def check_frames(film, root):
    missing = []
    for shot, count in film.shots:
        gone = [n for n in range(1, count + 1) if not os.path.exists(film.path(root, shot, f"{n:04d}.png"))]
        if gone:
            missing.append(f"{shot}: {len(gone)} frames missing, starting at {gone[0]}")
    if missing:
        sys.exit("\n".join(missing))


async def open_browser(playwright):
    problem = None
    for channel in (None, "chrome", "msedge"):
        try:
            return await playwright.chromium.launch(channel=channel, args=[
                "--allow-file-access-from-files", "--force-color-profile=srgb", "--disable-lcd-text"])
        except BrowserError as error:
            problem = error
    raise problem


async def capture_titles(film, folder):
    url = Path(film.path("titles", "index.html")).as_uri() + "?capture"
    workers = max(1, min(6, (os.cpu_count() or 2) // 3, film.frames))
    async with async_playwright() as playwright:
        browser = await open_browser(playwright)

        async def capture(first):
            page = await browser.new_page(viewport={"width": film.width, "height": film.height})
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            await page.goto(url)
            if errors:
                raise RuntimeError("titles/index.html: " + errors[0])
            await page.evaluate("() => window.__titlesReady()")
            for n in range(first, film.frames, workers):
                await page.evaluate("t => window.__titlesFrame(t)", n / film.fps)
                await page.screenshot(path=os.path.join(folder, f"{n:05d}.png"), omit_background=True)

        await asyncio.gather(*(capture(first) for first in range(workers)))
        await browser.close()


def make_titles(film, keep):
    with open(film.path("titles", "timeline.js"), "w", encoding="utf-8") as target:
        target.write("window.TIMELINE = " + json.dumps(film.timeline) + ";")
    folder = film.path("build", "titles")
    os.makedirs(folder, exist_ok=True)
    # Written only after a complete capture, so --keep-titles never reuses a partial one or one of another length.
    stamp, current = os.path.join(folder, ".frames"), f"{film.frames} {film.width}x{film.height}"
    if keep and os.path.exists(stamp):
        with open(stamp) as source:
            if source.read() == current:
                return os.path.join(folder, "%05d.png")
    if os.path.exists(stamp):
        os.remove(stamp)
    asyncio.run(capture_titles(film, folder))
    with open(stamp, "w") as target:
        target.write(current)
    print(f"Titles: {film.frames} frames")
    return os.path.join(folder, "%05d.png")


def cut_voice(film, out):
    voice = film.timeline["voice"]
    raw = subprocess.run([find_ffmpeg(), "-v", "error", "-i", film.path(voice["source"]), "-af", "highpass=f=70",
                          "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
                         check=True, capture_output=True, stdin=subprocess.DEVNULL).stdout
    source = np.frombuffer(raw, dtype="<f4")
    mix = np.zeros(round(film.length * RATE))
    for name, (shot, offset, begin, end) in voice["lines"].items():
        line = source[int(begin * RATE):int(end * RATE)].copy()
        if not len(line):
            sys.exit(f"The voice line '{name}' is empty. Check its times.")
        rise, fall = min(int(0.02 * RATE), len(line)), min(int(0.05 * RATE), len(line))
        line[:rise] *= np.linspace(0, 1, rise)
        line[-fall:] *= np.linspace(1, 0, fall)
        at = int((film.start[shot] + offset) * RATE)
        if at + len(line) > len(mix):
            print(f"The voice line '{name}' runs past the end of the film")
            line = line[:max(len(mix) - at, 0)]
        mix[at:at + len(line)] += line
    pcm = (mix / max(np.abs(mix).max(), 1e-9) * 0.9 * 32767).astype("<i2")
    with wave.open(out, "wb") as target:
        target.setnchannels(1)
        target.setsampwidth(2)
        target.setframerate(RATE)
        target.writeframes(pcm.tobytes())


def make_sound(film, keep):
    out = film.path("build", "mix.wav")
    if keep and os.path.exists(out):
        return out
    if os.path.exists(film.path("titles", "score.py")):
        run(sys.executable, film.path("titles", "score.py"))
    levels = {**MIX, **film.timeline.get("mix", {})}
    inputs, graph, beds = [], [], []
    for part in ("music", "effects"):
        path = film.path("build", part + ".wav")
        if os.path.exists(path):
            graph.append(f"[{len(inputs)}:a]aformat=channel_layouts=stereo,aresample={RATE},volume={levels[part]}dB[{part}]")
            beds.append(f"[{part}]")
            inputs.append(path)
    if film.timeline.get("voice", {}).get("lines"):
        voice = film.path("build", "voice.wav")
        cut_voice(film, voice)
        graph.append(f"[{len(inputs)}:a]aformat=channel_layouts=stereo,volume={levels['voice']}dB,"
                     f"apad=whole_dur={film.length:.4f}[voice]")
        inputs.append(voice)
        if beds:
            graph.append("[voice]asplit=2[lead][key]")
            graph.append(f"{''.join(beds)}amix=inputs={len(beds)}:duration=longest:normalize=0[bed]")
            graph.append(f"[bed][key]sidechaincompress=threshold=0.03:ratio={levels['duck']}:attack=15:release=300[low]")
            beds = ["[low]", "[lead]"]
        else:
            beds = ["[voice]"]
    if not inputs:
        print("This film has no sound")
        return None

    rough = film.path("build", "mix-rough.wav")
    graph.append(f"{''.join(beds)}amix=inputs={len(beds)}:duration=longest:normalize=0,"
                 f"apad=whole_dur={film.length:.4f},atrim=0:{film.length:.4f}[out]")
    ffmpeg(*[part for path in inputs for part in ("-i", path)], "-filter_complex", ";".join(graph),
           "-map", "[out]", "-c:a", "pcm_f32le", rough)

    # Measuring first lets loudnorm apply one steady gain, so quiet passages stay quiet.
    target = f"loudnorm=I={levels['loudness']}:TP=-1.3:LRA=12"
    found = re.search(r'\{[^{}]*"input_i"[^{}]*\}',
                      ffmpeg_report("-i", rough, "-af", target + ":print_format=json", "-f", "null", "-"))
    measured = json.loads(found.group(0)) if found else {"input_i": "-inf"}
    if "inf" in measured["input_i"]:
        print("The mix is silent")
        ffmpeg("-i", rough, "-ar", RATE, "-c:a", "pcm_s16le", out)
    else:
        ffmpeg("-i", rough, "-af", f"{target}:measured_I={measured['input_i']}:measured_TP={measured['input_tp']}:"
               f"measured_LRA={measured['input_lra']}:measured_thresh={measured['input_thresh']}:"
               f"offset={measured['target_offset']}:linear=true", "-ar", RATE, "-c:a", "pcm_s16le", out)
    return out


def encode(film, root, titles, sound, out, quality):
    inputs, graph = [], []
    for i, (shot, count) in enumerate(film.shots):
        inputs += ["-framerate", film.fps, "-start_number", 1, "-i", film.path(root, shot, "%04d.png")]
        graph.append(f"[{i}:v]trim=end_frame={count},setpts=PTS-STARTPTS,"
                     f"scale={film.width}:{film.height}:flags=lanczos,setsar=1,format=gbrp16le[s{i}]")
    n = len(film.shots)
    graph.append("".join(f"[s{i}]" for i in range(n)) + f"concat=n={n}:v=1:a=0[film]")
    look, finish = "[film]", film.timeline.get("finish", {})
    if finish.get("filter"):
        graph.append(f"{look}{finish['filter']}[graded]")
        look = "[graded]"
    if finish.get("bloom"):
        small = f"{film.width // 8 * 2}:{film.height // 8 * 2}"
        graph += [f"{look}format=gbrp,split[base][bright]",
                  f"[bright]colorlevels=rimin=0.62:gimin=0.62:bimin=0.62,scale={small},gblur=sigma=9,"
                  f"scale={film.width}:{film.height},format=gbrp[glow]",
                  f"[base][glow]blend=all_mode=screen:all_opacity={finish['bloom']}[bloomed]"]
        look = "[bloomed]"
    if titles:
        inputs += ["-framerate", film.fps, "-start_number", 0, "-i", titles]
        graph += [f"{look}format=gbrp[under]", f"[{n}:v]trim=end_frame={film.frames},format=gbrap[text]",
                  "[under][text]overlay=format=gbrp:eof_action=pass[titled]"]
        look = "[titled]"
    grain = f"format=gbrp,noise=alls={finish['grain']}:allf=t," if finish.get("grain") else ""
    graph.append(f"{look}{grain}settb=1/{film.fps},setpts=N,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
                 "setparams=range=tv:color_primaries=bt709:color_trc=bt709:colorspace=bt709[v]")
    audio = []
    if sound:
        inputs += ["-i", sound]
        audio = ["-map", f"{n + bool(titles)}:a", "-c:a", "aac", "-b:a", "256k"]
    ffmpeg(*inputs, "-filter_complex", ";".join(graph), "-map", "[v]", *audio, "-r", film.fps, "-c:v", "libx264", "-preset", "slow",
           "-crf", quality, "-profile:v", "high", "-movflags", "+faststart", "-t", f"{film.length:.4f}", out)


def light_copy(film, video):
    out = video[:-4] + "-light.mp4"
    rate = int(min(25 * 8192 / film.length - 280, 12000))
    options = ["-c:v", "libx264", "-preset", "slow", "-b:v", f"{rate}k", "-maxrate", f"{int(rate * 1.4)}k",
               "-bufsize", f"{rate * 2}k", "-passlogfile", film.path("build", "two-pass")]
    ffmpeg("-i", video, *options, "-pass", 1, "-an", "-f", "null", "-")
    ffmpeg("-i", video, *options, "-pass", 2, "-profile:v", "high", "-pix_fmt", "yuv420p", "-color_primaries",
           "bt709", "-color_trc", "bt709", "-colorspace", "bt709", "-c:a", "copy", "-movflags", "+faststart", out)
    return out


def next_path(film, preview):
    """Never overwrites an earlier export, so versions can be compared and posted files stay as they were."""
    os.makedirs(film.path("out"), exist_ok=True)
    final = film.path("out", film.name + ".mp4")
    if not preview and not os.path.exists(final):
        return final
    prefix = film.name + ("-preview" if preview else "")
    used = [int(found.group(1)) for path in glob.glob(film.path("out", glob.escape(prefix) + "-*.mp4"))
            if (found := re.fullmatch(re.escape(prefix) + r"-(\d+)\.mp4", os.path.basename(path)))]
    return film.path("out", f"{prefix}-{max(used, default=0 if preview else 1) + 1}.mp4")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("film")
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--keep-titles", action="store_true")
    parser.add_argument("--keep-sound", action="store_true")
    args = parser.parse_args()

    film = Film(args.film)
    root = "preview" if args.preview else "frames"
    check_frames(film, root)
    os.makedirs(film.path("build"), exist_ok=True)
    titles = make_titles(film, args.keep_titles) if os.path.exists(film.path("titles", "index.html")) else None
    sound = make_sound(film, args.keep_sound)
    out = next_path(film, args.preview)
    encode(film, root, titles, sound, out, 20 if args.preview else 16)
    print(f"{out}  {os.path.getsize(out) / 1024 ** 2:.1f} MB")
    if os.path.getsize(out) > 28 * 1024 ** 2:
        copy = light_copy(film, out)
        print(f"{copy}  {os.path.getsize(copy) / 1024 ** 2:.1f} MB")


if __name__ == "__main__":
    main()
