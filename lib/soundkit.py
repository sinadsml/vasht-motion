"""Instruments, sound effects and mixing helpers for scores and sound design written in code.

There are no songs or presets in here. A film's titles/score.py picks its own tempo, key, instruments and
structure to fit that film, and writes music.wav and effects.wav to the film's build/ folder:

    import os, sys
    FILM = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sys.path.insert(0, os.path.join(FILM, "lib"))
    from soundkit import Track, bell, film, finish, reverb, save, whoosh

    start, length = film(FILM)                      # start["shot"] is in seconds
    music, effects = Track(length), Track(length)
    music.add(bell(76), start["reveal"], 0.5)
    effects.add(whoosh(0.6), start["reveal"] - 0.3, 0.4)
    save(os.path.join(FILM, "build", "music.wav"), finish(music.audio + reverb(music.audio) * 0.4))
    save(os.path.join(FILM, "build", "effects.wav"), effects.audio)
"""
import json
import os
import wave

import numpy as np

RATE = 48000
rng = np.random.default_rng(1)


def film(folder):
    """Returns ({shot: start in seconds}, film length in seconds) from timeline.json."""
    with open(os.path.join(folder, "timeline.json"), encoding="utf-8") as source:
        timeline = json.load(source)
    start, frames = {}, 0
    for shot, count in timeline["shots"]:
        start[shot] = frames / timeline["fps"]
        frames += count
    return start, frames / timeline["fps"]


def hz(note):
    """MIDI note to frequency. Fractions work too, for quarter tones."""
    return 440 * 2 ** ((note - 69) / 12)


def clock(seconds):
    return np.arange(int(seconds * RATE)) / RATE


def noise(seconds):
    return rng.standard_normal(int(seconds * RATE))


def band(audio, low, high, slope=0.0):
    """Band-passes a mono signal and normalises it. `slope` tilts the spectrum: below 0 is darker, above 0 is brighter."""
    f = np.fft.rfftfreq(len(audio), 1 / RATE)
    shape = 1 / (1 + (low / np.maximum(f, 1)) ** 4) / (1 + (f / high) ** 4)
    shape *= (np.maximum(f, 20) / 1000) ** slope
    out = np.fft.irfft(np.fft.rfft(audio) * shape, len(audio))
    return out / max(np.abs(out).max(), 1e-9)


def fade(audio, start=0.005, end=0.02):
    ramp = np.ones(len(audio))
    a, b = min(max(int(start * RATE), 1), len(audio)), min(max(int(end * RATE), 1), len(audio))
    ramp[:a] *= np.linspace(0, 1, a)
    ramp[-b:] *= np.linspace(1, 0, b)
    return audio * (ramp[:, None] if audio.ndim == 2 else ramp)


def glide(frequencies):
    """A sine that follows an array of frequencies, one per sample."""
    return np.sin(2 * np.pi * np.cumsum(frequencies) / RATE)


def kick(low=46, sweep=105, decay=11, click=0.5, seconds=0.34):
    t = clock(seconds)
    out = np.sin(2 * np.pi * (low * t + sweep / 34 * (1 - np.exp(-34 * t)))) * np.exp(-t * decay)
    n = min(240, len(out))
    out[:n] += band(rng.standard_normal(n), 1500, 9000) * np.linspace(click, 0, n)
    return fade(out, 0.0005, 0.02)


def noise_hit(seconds, decay, low, high):
    """Hats, shakers, brushes, snaps and splashes, depending on the band and decay."""
    return fade(band(noise(seconds), low, high) * np.exp(-clock(seconds) * decay), 0.0005, 0.01)


def clap(low=850, high=6500, seconds=0.3):
    t = clock(seconds)
    slaps = sum(np.exp(-np.abs(t - d) * 420) for d in (0.0, 0.011, 0.022))
    return fade(band(noise(seconds), low, high) * (np.exp(-t * 17) + slaps) * 0.5, 0.0005)


def drum(note=45, bend=0.5, decay=9, skin=0.25, seconds=0.5):
    """A pitched hand drum or tom."""
    t = clock(seconds)
    body = glide(hz(note) * (1 + bend * np.exp(-t * 30))) * np.exp(-t * decay)
    return fade(body + band(noise(seconds), 300, 3500) * np.exp(-t * 60) * skin, 0.0005)


def bass(note, seconds, bright=0.75, drive=1.3):
    t, f = clock(seconds), hz(note)
    tone = np.sin(2 * np.pi * f * t)
    tone += bright * sum(np.sin(2 * np.pi * f * k * t) / k * np.exp(-t * 3.4 * k) for k in range(2, 9))
    return fade(np.tanh(tone * np.exp(-t * 3.2) * drive), 0.003, 0.03)


def pluck(note, bright=1.0, seconds=0.5):
    t, f = clock(seconds), hz(note)
    tone = sum(np.sin(2 * np.pi * f * k * t) / k * np.exp(-t * 7 * k / bright) for k in range(1, 6))
    return fade(tone * np.exp(-t * 9), 0.002, 0.05)


def bell(note, ratio=3.5, depth=2.2, decay=2.4, seconds=2.5):
    """FM bell. Whole-number ratios sound like an electric piano, and other ratios sound metallic."""
    t, f = clock(seconds), hz(note)
    modulator = depth * np.exp(-t * decay * 1.6) * np.sin(2 * np.pi * f * ratio * t)
    return fade(np.sin(2 * np.pi * f * t + modulator) * np.exp(-t * decay), 0.002, 0.1)


def string(note, seconds=2.0, damping=0.996, brightness=0.5):
    """A plucked string (Karplus-Strong): guitar, harp or santur, depending on range and brightness."""
    period = max(int(RATE / hz(note)), 8)
    current = rng.standard_normal(period)
    for _ in range(int((1 - brightness) * 6)):
        current = 0.5 * (current + np.roll(current, 1))
    current -= current.mean()
    current /= max(np.abs(current).max(), 1e-9)
    chunks = []
    for _ in range(int(seconds * RATE / period) + 1):
        chunks.append(current)
        current = damping * 0.5 * (current + np.roll(current, 1))
    audio = np.concatenate(chunks)[:int(seconds * RATE)]
    return fade(audio, 0.001, 0.08)


def felt(note, seconds=2.2, soft=1.0):
    """A soft, close piano with a little hammer noise."""
    t, f = clock(seconds), hz(note)
    tone = sum(np.sin(2 * np.pi * f * k * np.sqrt(1 + 0.0004 * k * k) * t) * np.exp(-t * (1.2 + 0.9 * k)) / k ** (1.5 + 0.5 * soft)
               for k in range(1, 9))
    return fade(tone + band(noise(seconds), 150, 900) * np.exp(-t * 70) * 0.12, 0.004, 0.2)


def saws(notes, seconds, top, voices=5, spread=0.085):
    """A stereo stack of detuned saws with no harmonics above `top` Hz. Low values sound warm, high values bright."""
    t = clock(seconds)
    out = np.zeros((len(t), 2))
    for note in notes:
        for v in range(voices):
            f = hz(note) * 2 ** ((v - (voices - 1) / 2) * spread / 12)
            tone = sum(np.sin(2 * np.pi * f * k * t + rng.uniform(0, 6.28)) / k for k in range(1, max(int(top / f), 1) + 1))
            pan = v / max(voices - 1, 1) * 0.8 + 0.1
            out += tone[:, None] * [1 - pan, pan]
    return out / (len(notes) * voices)


def whoosh(seconds=0.6, low=250, high=5000, across=1.0):
    """Air moving past, loudest in the middle. `across` moves it left to right, and negative values reverse it."""
    u = np.linspace(0, 1, int(seconds * RATE))
    swell = np.sin(np.pi * u) ** 2
    air = band(noise(seconds), low, high * 0.35) * (1 - swell) + band(noise(seconds), low * 2, high) * swell
    pan = 0.5 + 0.5 * across * (u - 0.5) * 2 * 0.8
    return (air * swell)[:, None] * np.stack([np.sqrt(1 - pan), np.sqrt(pan)], axis=1)


def knock(modes, contact=0.4, seconds=0.8):
    """Something solid being touched or struck. `modes` is [(frequency, strength, decay), ...].

    Wood has low modes with fast decays (180-900 Hz, 25-60). Glass has high modes with medium decays (1200-5000 Hz,
    8-30). Metal has many uneven modes with slow decays (3-10). Soft things are mostly `contact` noise.
    """
    t = clock(seconds)
    ring = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, a, d in modes)
    return fade(ring + band(noise(seconds), 300, 7000) * np.exp(-t * 140) * contact, 0.0003, 0.03)


def texture(seconds, low, high, slope=-0.4, flutter=0.0, rate=3.0):
    """Steady stereo ambience: wind, rain, traffic, room tone or a fire, depending on the band and flutter."""
    bed = np.stack([band(noise(seconds), low, high, slope) for _ in range(2)], axis=1)
    if flutter:
        slow = band(noise(seconds), 0.05, rate)
        bed *= (1 - flutter + flutter * (slow * 0.5 + 0.5))[:, None]
    return fade(bed, 0.2, 0.4)


def shimmer(notes, seconds=1.6, spacing=0.05):
    """A quick run of soft high partials."""
    out = np.zeros((int(seconds * RATE), 2))
    for k, note in enumerate(notes):
        tone = bell(note, ratio=2.0, depth=0.5, decay=4, seconds=max(seconds - k * spacing, 0.1))
        i, pan = int(k * spacing * RATE), 0.2 + 0.6 * (k % 2)
        n = min(len(tone), len(out) - i)
        out[i:i + n] += tone[:n, None] * [1 - pan, pan]
    return out / max(len(notes) ** 0.5, 1)


def riser(seconds, low=300, high=12000, tone=0.28, curve=2.2):
    """Place it so that it ends on the hit."""
    u = np.linspace(0, 1, int(seconds * RATE))
    sweep = band(noise(seconds), low, low * 6) * (1 - u) + band(noise(seconds), high / 5, high) * u
    return (sweep + tone * glide(180 * 2 ** (2.2 * u))) * u ** curve


def impact(seconds=2.4, low=34, crash=0.22):
    t = clock(seconds)
    boom = np.sin(2 * np.pi * (low * t + 60 / 9 * (1 - np.exp(-9 * t)))) * np.exp(-t * 2.1)
    return fade(boom * 0.75 + band(noise(seconds), 2200, 14000) * np.exp(-t * 2.6) * crash, 0.001, 0.1)


class Track:
    def __init__(self, length):
        self.audio = np.zeros((round(length * RATE), 2))

    def add(self, sound, at, gain=1.0, pan=0.0):
        """Places a mono or stereo sound so that it starts at `at` seconds."""
        i = round(at * RATE)
        if i < 0:
            sound, i = sound[-i:], 0
        if i >= len(self.audio) or not len(sound):
            return
        sound = sound[:len(self.audio) - i]
        if sound.ndim == 1:
            angle = (pan + 1) * np.pi / 4
            sound = sound[:, None] * [np.cos(angle) * 1.41, np.sin(angle) * 1.41]
        self.audio[i:i + len(sound)] += sound * gain


def reverb(audio, seconds=1.8, decay=3.6):
    """The reverb only, without the dry sound. Takes stereo audio."""
    n = int(seconds * RATE)
    tail = rng.standard_normal((n, 2)) * np.exp(-np.arange(n) / RATE * decay)[:, None]
    size = 2 ** int(np.ceil(np.log2(len(audio) + n)))
    wet = np.fft.irfft(np.fft.rfft(audio, size, axis=0) * np.fft.rfft(tail, size, axis=0), size, axis=0)
    return wet[:len(audio)] / np.sqrt((tail ** 2).sum(axis=0)).max()


def echo(audio, seconds, feedback=0.45, repeats=4):
    """Ping-pong echo of a stereo signal, including the dry sound."""
    out = audio.copy()
    for k in range(1, repeats + 1):
        d = int(k * seconds * RATE)
        if d < len(audio):
            out[d:] += (audio[:-d, ::-1] if k % 2 else audio[:-d]) * feedback ** k
    return out


def duck(length, hits, amount=0.7, recover=11.0):
    """A volume curve that dips at each time in `hits`. Multiply stereo audio by curve[:, None]."""
    curve = np.ones(round(length * RATE))
    n = int(0.5 * RATE)
    for at in hits:
        i = round(at * RATE)
        if 0 <= i < len(curve):
            end = min(i + n, len(curve))
            curve[i:end] = np.minimum(curve[i:end], 1 - amount * np.exp(-np.arange(end - i) / RATE * recover))
    return curve


def silence_before(length, at, seconds=0.2, floor=0.05):
    """A volume curve that drops just before `at`. A moment of near silence makes the next hit land harder."""
    curve = np.ones(round(length * RATE))
    a, b = max(round((at - seconds) * RATE), 0), min(round(at * RATE), len(curve))
    c = min(b + int(0.1 * RATE), len(curve))
    curve[a:b] = np.linspace(1, floor, b - a)
    curve[b:c] = np.linspace(floor, 1, c - b)
    return curve


def finish(audio, drive=1.15, level=0.92, end=0.5):
    out = np.tanh(audio * drive)
    return fade(out / max(np.abs(out).max(), 1e-9) * level, 0.02, end)


def save(path, audio):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    audio = np.clip(audio, -1, 1)
    if audio.ndim == 1:
        audio = np.stack([audio, audio], axis=1)
    with wave.open(path, "wb") as out:
        out.setnchannels(2)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes((audio * 32767).astype("<i2").tobytes())
    print(os.path.basename(path), round(len(audio) / RATE, 2), "s")
