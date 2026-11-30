# Vasht Motion

**A Claude Code skill for cinematic 3D motion videos in Blender, written entirely in code.**

Describe a film in plain language. Claude designs it, builds it in Blender, adds titles, music and sound effects, then
checks the finished video. Use it for launch films, product and app videos, 3D reels, ads, title sequences and logo
animations.

![Four shots from the demo: balls falling around the word MOTION, a gold Persian word in 3D, a phone with an animated screen, and a 3D logo reveal](media/demo.webp)

Every shot, title and sound in this demo was made with this skill.
[Watch it in full quality, with sound](https://github.com/sinadsml/vasht-motion/releases/latest).

[Install](#install) · [Use it](#use-it) · [How it works](#how-it-works) · [Use it without Claude](#use-it-without-claude) · [Troubleshooting](#troubleshooting)

## Why Vasht Motion

- **Every film looks different.** There are no default cameras, lights, colours, title styles or music. Claude compares
  each idea with your past films on eight design choices, and at least five must be new.
- **Rendered with Cycles.** Real light, reflections, glass, depth of field and motion blur, using your GPU when Blender
  supports it.
- **Persian and Arabic type in 3D.** Blender's text objects don't join these letters. Vasht Motion shapes the words
  with HarfBuzz and merges them into one solid, with no seams between letters.
- **Real physics.** Rigid-body simulations are saved as keyframes, so every frame renders the same way and a stopped
  render can continue.
- **Screens that move.** Put an image or a frame-by-frame animation on a phone, tablet or monitor.
- **Titles in HTML and CSS.** Use any font or layout, timed to the shots or to a voice-over.
- **Music and sound effects from code.** Drums, strings, piano, bells, impacts, risers and material sounds, made with
  NumPy. No sample packs needed.
- **Voice-over editing.** Find sentences and word times on your own computer, place lines on shots and lower the music
  under the voice.
- **Built-in checks.** Find missing or odd frames, and check the length, size, colour tags, loudness, peaks and black
  gaps.
- **You approve it first.** You see a full preview with sound before the long final render starts.

## Requirements

- [Claude Code](https://code.claude.com/docs/en/overview)
- [Blender](https://www.blender.org/download/)
- Python 3.10 or newer
- Chrome, Edge or Playwright's Chromium for the titles
- A GPU that works with Cycles is strongly recommended. Rendering on a CPU works too, but is much slower.

You don't need to install ffmpeg, because it comes with one of the Python packages.

Tested on Windows 11 with Blender 5.1, Python 3.14 and an NVIDIA RTX 4060. The scripts also look for Blender on macOS
and Linux, but those systems haven't been tested yet. If you try one,
[please share how it went](https://github.com/sinadsml/vasht-motion/issues).

## Install

These commands work in PowerShell, Bash and Zsh. On some systems, use `python3` instead of `python`.

Download the skill:

```
git clone https://github.com/sinadsml/vasht-motion "$HOME/.claude/skills/vasht-motion"
```

Install the Python packages:

```
python -m pip install -r "$HOME/.claude/skills/vasht-motion/requirements.txt"
```

If you don't have Chrome or Edge, install Chromium:

```
python -m playwright install chromium
```

To find word times in a voice-over, also install faster-whisper. It downloads a speech model the first time you use it:

```
python -m pip install faster-whisper
```

Start a new Claude Code session, and the skill is ready. The scripts use the newest Blender they find. To choose a
different one, set the `BLENDER` environment variable to its full path.

To update the skill:

```
git -C "$HOME/.claude/skills/vasht-motion" pull
```

Each film keeps its own copy of the toolkit, so an update won't change how your older films render.

## Use it

Ask Claude for a film. You can also start your message with `/vasht-motion`.

> Make a 20-second vertical 3D launch film for my coffee grinder. I'll add photos and the logo. It should feel like
> early morning.

> Make a cinematic 3D reel for my booking app using these screens. Use Persian titles.

> Turn this SVG logo into a 5-second 3D logo reveal in 4K.

Claude works in six steps:

1. **Concept.** Suggests three ideas that come from your subject and recommends one.
2. **Shots.** Builds each shot and checks test frames.
3. **Titles and sound.** Adds titles, music and sound effects, plus a voice-over if you want one.
4. **Preview.** Makes a smaller version of the whole film, with sound, and waits for your approval.
5. **Final render.** Times a few frames to estimate how long it will take, then renders in full quality.
6. **Checks.** Checks the frames and the finished video before giving it to you.

You'll get better results if you tell Claude:
- who the film is for, and where they'll see it
- the one thing people should remember
- the exact text and language
- which photos, screens, logos and fonts it can use
- the length and size, such as 1080x1920 for reels or 1920x1080 for YouTube

Claude can't judge the music or voice by ear, so listen to the preview before you approve it. Claude asks before using
paid voice credits.

### Your logo and past films

Your own files stay in `~/.vasht-motion/`, outside this repository. To use another folder, set `VASHT_MOTION_HOME`.

`films.md` is the list of your past films, which Claude uses to avoid repeating their designs. It's created with your
first film, and Claude adds each film when it's finished.

For the optional 3D logo ending, create `brand.json`. Use a full path, with forward slashes on Windows too:

```json
{
  "logo": "/full/path/to/logo.svg",
  "background": "#101010",
  "color": "#F5F5F5"
}
```

The logo becomes one colour. Convert any text in the SVG to outlines first.

## How it works

```mermaid
flowchart LR
    A[Brief and concept] --> B[Blender shots]
    A --> C[HTML titles]
    A --> D[Python music and effects]
    T[timeline.json] --> B & C & D
    B --> E[ffmpeg edit]
    C --> E
    D --> E
    V[Voice-over, optional] --> E
    E --> F[Checks] --> G[MP4]
```

`timeline.json` sets the size, frame rate and length of every shot. The picture, titles and sound all read it, so
everything stays in sync.

Every frame depends only on its time. That's why shots can render separately and a stopped render can continue. Each
shot's frames also record which version of its script and toolkit made them. If either changes, old and new frames
don't get mixed by mistake.

```
my-film/
  brief.md          idea, design comparison, beats and feedback
  timeline.json     size, frame rate, shots, voice, sound mix and finish
  shots/            one Blender script for each shot
  titles/           index.html and score.py
  assets/           logos, screens, fonts and voice
  lib/              this film's copy of the toolkit
  preview/          preview frames
  frames/           final 16-bit frames
  out/              finished videos
```

## Use it without Claude

You can run every tool yourself. `SKILL` is the folder where you installed the skill.

| Command | What it does |
|---|---|
| `python SKILL/scripts/new_film.py my-film --name my-film --size 1920x1080 --shots opening:90,reveal:75` | Starts a film. Add `--logo` for the 3D logo ending or `--fps 60` to change the frame rate. |
| `python SKILL/scripts/render.py my-film opening --stills 8` | Makes test frames and a contact sheet |
| `python SKILL/scripts/render.py my-film --preview` | Renders every frame at 40% size |
| `python SKILL/scripts/edit.py my-film --preview` | Makes a preview video with titles and sound |
| `python SKILL/scripts/render.py my-film --time` | Estimates the final render time |
| `python SKILL/scripts/render.py my-film` | Renders or continues the final frames |
| `python SKILL/scripts/edit.py my-film` | Makes the final video |
| `python SKILL/scripts/check.py glitch my-film` | Finds missing and odd frames |
| `python SKILL/scripts/check.py video my-film/out/my-film.mp4 --film my-film` | Checks the finished video |
| `python SKILL/scripts/check.py sheet my-film/out/my-film.mp4 sheet.jpg` | Makes a contact sheet from the video |
| `python SKILL/scripts/outline.py "words" font.ttf words.svg --axis wght=900` | Turns text into a shape for 3D. Leave out `--axis` if the font isn't variable. |
| `python SKILL/scripts/voice.py sentences voice.mp3` | Finds the sentences in a voice-over |
| `python SKILL/scripts/voice.py words voice.mp3 --language en` | Finds word times (needs faster-whisper) |

New shot files stop with an error until you build their scenes. The [toolkit guide](references/toolkit.md) has a
working example and explains the main tools. Add `--help` to any command to see its options.

### Guides

- [Design](references/design.md): how to find a concept that fits only your subject
- [Toolkit](references/toolkit.md): the timeline, shots, 3D text, screens, physics, cameras and titles
- [Sound](references/sound.md): music, sound effects and voice-overs
- [Production](references/production.md): rendering, checks and common problems

## Troubleshooting

**Blender isn't found.** Install Blender, or set `BLENDER` to the full path of its program file.

**The final render stops and asks for `--fresh` or `--keep`.** A shot or its toolkit has changed. `--fresh` moves its
old frames aside and renders it again. Use `--keep` only if the change doesn't affect the picture. Changes to images or
other assets aren't detected, so use `--fresh` after those too.

**Blender runs out of GPU memory.** Close other heavy programs, and use smaller textures or simpler geometry. On
Windows, this error can also mean that the whole computer is low on memory.

**The titles browser doesn't start.** Install Chrome or Edge, or run `python -m playwright install chromium`.

**Something looks wrong in one shot.** Look in `logs/<shot>.log`, then see the
[production guide](references/production.md#problems).

## Contributing

Bug reports, macOS and Linux test results, and fixes are welcome. For bugs, include your system, Blender version, GPU,
the command you ran and the end of the log. For new features, please open an issue first. Contributions should add
tools or fix problems. Please don't add ready-made looks, because they would make films look alike.

If Vasht Motion helps you make something, a star helps other people find it.

## License

[GPL-3.0-or-later](LICENSE) © 2026 VASHT Studio. The licence covers the code and guides, not the VASHT name or logo, or
the demo film. Films you make with this skill don't have to use the GPL. You're responsible for having the right to use
the fonts, images, music and voices in them.

Made by [VASHT Studio](https://vashtstudio.com).
