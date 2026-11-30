"""Shared by the command-line scripts: film folders, Blender, ffmpeg and free memory."""
import ctypes
import glob
import json
import os
import re
import shutil
import subprocess
import sys

SKILL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Brand settings and the list of past films are personal, so they stay outside the skill folder.
HOME = os.environ.get("VASHT_MOTION_HOME", os.path.join(os.path.expanduser("~"), ".vasht-motion"))


class Film:
    def __init__(self, folder):
        self.folder = os.path.abspath(folder)
        path = self.path("timeline.json")
        if not os.path.exists(path):
            sys.exit(f"No timeline.json in {self.folder}")
        with open(path, encoding="utf-8") as source:
            self.timeline = json.load(source)
        self.name = self.timeline["name"]
        self.fps = self.timeline["fps"]
        self.width, self.height = self.timeline["size"]
        self.shots = [(shot, count) for shot, count in self.timeline["shots"]]
        self.frames = sum(count for _, count in self.shots)
        self.length = self.frames / self.fps
        self.start, total = {}, 0
        for shot, count in self.shots:
            self.start[shot] = total / self.fps
            total += count

    def path(self, *parts):
        return os.path.join(self.folder, *parts)


def find_blender():
    """The BLENDER variable first, then the newest standard install, then PATH."""
    chosen = os.environ.get("BLENDER")
    if chosen:
        return shutil.which(chosen) or sys.exit(f"BLENDER is set to {chosen}, but there is no program there.")
    installs = glob.glob(os.path.join(os.environ.get("PROGRAMFILES", r"C:\Program Files"),
                                      "Blender Foundation", "Blender *", "blender.exe"))
    installs += glob.glob("/Applications/Blender*.app/Contents/MacOS/Blender")

    def version(path):
        found = re.search(r"Blender (\d+)\.(\d+)", path)
        return tuple(map(int, found.groups())) if found else (0, 0)

    if installs:
        return max(installs, key=version)
    return shutil.which("blender") or sys.exit("Blender not found. Install it or set the BLENDER variable to its path.")


def find_ffmpeg():
    found = shutil.which("ffmpeg")
    if found:
        return found
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def run(*command):
    # stdin stays closed so nothing can wait for input in a background run.
    subprocess.run([str(part) for part in command], check=True, stdin=subprocess.DEVNULL)


def ffmpeg(*arguments):
    run(find_ffmpeg(), "-hide_banner", "-v", "error", "-y", *arguments)


def ffmpeg_report(*arguments):
    """Runs ffmpeg and returns what it prints, for probing and measuring."""
    done = subprocess.run([find_ffmpeg(), "-hide_banner", "-nostats", *map(str, arguments)],
                          stdin=subprocess.DEVNULL, capture_output=True)
    return done.stderr.decode("utf-8", "replace")


def memory_headroom():
    """Memory that can still be allocated in GB, or None if unknown.

    On Windows this is the commit limit. When it runs out, Cycles reports "out of GPU memory" even if the GPU is
    nearly empty.
    """
    if sys.platform == "win32":
        class Status(ctypes.Structure):
            _fields_ = [("length", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [
                (name, ctypes.c_ulonglong) for name in
                ("total", "available", "total_commit", "free_commit", "total_virtual", "free_virtual", "extended")]

        status = Status()
        status.length = ctypes.sizeof(Status)
        if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return status.free_commit / 1024 ** 3
        return None
    if os.path.exists("/proc/meminfo"):
        with open("/proc/meminfo") as source:
            found = re.search(r"MemAvailable:\s+(\d+)", source.read())
        return int(found.group(1)) / 1024 ** 2 if found else None
    return None
