"""Finds the sentences and word times in a voice recording, to cut it to a film.

    python voice.py sentences VOICE.mp3 [--quiet -38] [--gap 0.18]
    python voice.py words VOICE.mp3 --language fa [--model medium]

`sentences` lists the parts between pauses. Use their times for the voice lines in timeline.json. `words`
transcribes the recording on this computer with faster-whisper (the first run downloads the model), which gives the
word times for the titles. Compare the transcript with the script: it shows missing or misread words, but a person
still needs to listen to names and tone.
"""
import argparse
import re
import subprocess
import sys

import numpy as np

from project import ffmpeg_report, find_ffmpeg


def sentences(args):
    report = ffmpeg_report("-i", args.voice, "-af", f"silencedetect=noise={args.quiet}dB:d={args.gap}", "-f", "null", "-")
    found = re.search(r"Duration: (\d+):(\d+):([\d.]+)", report)
    if not found:
        sys.exit(f"Couldn't read {args.voice}")
    length = int(found.group(1)) * 3600 + int(found.group(2)) * 60 + float(found.group(3))
    starts = [max(float(t), 0.0) for t in re.findall(r"silence_start: (-?[\d.]+)", report)]
    ends = [float(t) for t in re.findall(r"silence_end: ([\d.]+)", report)]
    edges = [0.0]
    for begin, end in zip(starts, ends + [length] * (len(starts) - len(ends))):
        edges += [begin, end]
    edges.append(length)
    n = 0
    for begin, end in zip(edges[::2], edges[1::2]):
        if end - begin > 0.15:
            n += 1
            # A little air on both sides keeps soft first and last letters.
            begin, end = max(begin - 0.04, 0), min(end + 0.06, length)
            print(f"{n}: {begin:.2f} to {end:.2f}  ({end - begin:.2f} s)")


def words(args):
    from faster_whisper import WhisperModel
    raw = subprocess.run([find_ffmpeg(), "-v", "error", "-i", args.voice, "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         check=True, capture_output=True, stdin=subprocess.DEVNULL).stdout
    model = WhisperModel(args.model, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(np.frombuffer(raw, dtype="<f4"), language=args.language, word_timestamps=True)
    for segment in segments:
        print(f"[{segment.start:.2f} to {segment.end:.2f}] {segment.text.strip()}")
        print("   " + "  ".join(f"{word.word.strip()} {word.start:.2f}" for word in segment.words))


def main():
    # Windows consoles often default to an encoding that can't print Persian.
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commands = parser.add_subparsers(dest="command", required=True)
    part = commands.add_parser("sentences")
    part.add_argument("voice")
    part.add_argument("--quiet", type=float, default=-38)
    part.add_argument("--gap", type=float, default=0.18)
    part.set_defaults(run=sentences)
    part = commands.add_parser("words")
    part.add_argument("voice")
    part.add_argument("--language", required=True)
    part.add_argument("--model", default="medium")
    part.set_defaults(run=words)
    args = parser.parse_args()
    args.run(args)


if __name__ == "__main__":
    main()
