---
name: vasht-motion
description: >-
  Vasht Motion makes cinematic 3D motion films in Blender, written entirely in code: launch films, product and app
  videos, reels, ads, title sequences and logo reveals. It includes Cycles rendering, rigid-body physics, 3D text
  (Persian and Arabic letters join correctly), phones with animated screens, synced titles, music and sound effects
  written in code, voice-over editing and quality checks. Use it whenever someone asks for a 3D video, a Blender
  animation, a cinematic or realistic motion video, a 3D reel, a 3D logo animation or "Vasht Motion", in any language,
  including Persian. Use it too when they want a video to look more real, more premium or more like a real film. Every
  film gets its own design. Don't use it for flat 2D motion graphics, website screen recordings or editing existing
  footage.
---

# Vasht Motion

Make short 3D films that look designed and shot, not generated. Blender renders the picture, a web page draws the
titles, Python writes the sound and ffmpeg joins them. Everything is code, so any shot can be changed and rendered
again.

**The tools stay the same. The film never does.** This skill has no default camera, light, colour, title style or
music. When someone asks for something "like the last one", match its quality, not its scenes.

`SKILL_DIR` below is the folder that contains this file.

| Read | When |
|---|---|
| `references/design.md` | before you propose concepts |
| `references/toolkit.md` | before you build shots, 3D text or titles |
| `references/sound.md` | before you write a score or use a voice-over |
| `references/production.md` | before the final render, or when a render fails or looks wrong |

## Setup

Once per computer, check that Blender is installed and run
`python -m pip install -r SKILL_DIR/requirements.txt`. Ask before you install or download anything. The scripts use
the newest Blender they find. Set the `BLENDER` variable to choose another.

Personal files live in `~/.vasht-motion/`, or in the folder named by `VASHT_MOTION_HOME`. Never copy them into this
skill.
- `films.md` lists past films and their designs.
- `brand.json` is optional and holds the logo and colours for `--logo`.

## Process

### 1. Brief and concept

1. Find out the purpose, where the film will be shown, its length and size, the exact on-screen text, the language and
   which assets you can use. Choose sensible defaults, and ask only for what you can't invent.
2. Collect what people recognise about the subject: its main screens, objects, gestures and sounds. Check every fact
   and claim.
3. Read `films.md` if it exists, then `references/design.md`. Think of three concepts that come from this subject and
   couldn't belong to another one.
4. Recommend one concept and explain it in a few lines. If the person asked you to choose, carry on. Otherwise, wait
   for an answer.
5. Compare the chosen concept with every past film. **At least five of the eight design choices must be new against
   each one.** `references/design.md` explains what counts as new. If there aren't enough, change the concept, not just
   the colours.
6. Write the beats, with picture, title and sound together. They give you the shot names and lengths.

### 2. Start the film

Create the folder in the person's project, not in this skill:

```
python SKILL_DIR/scripts/new_film.py FILM --name my-film --size 1080x1920 --shots opening:90,turn:75
```

Copy the concept, comparison and beats into `brief.md`.

`--logo` adds a 3D logo ending, the one ready-made shot here. It's optional and uses the logo and colours in
`brand.json`. Don't use it if a past film already ends this way, unless the person asks for it. Check that the logo
and colours belong to this film.

### 3. Build the shots

Write one script per shot in `shots/`. Each one builds its whole scene, so any shot can be rendered on its own. After
every change, look at stills:

```
python SKILL_DIR/scripts/render.py FILM opening --stills 8
```

Open the contact sheet and judge it like an art director:
- Is it clear where to look?
- Does the light give objects shape?
- Is there room for the title?
- Is anything cut off, washed out, hidden or unreadable?
- Would you know which film this frame comes from?

Expect two or three rounds. Check the brightest frame for glare and the fastest one for blur.

### 4. Titles and sound

Write overlay titles in `titles/index.html`, and music and effects in `titles/score.py`. Take shot times from
`timeline.json` in both, so they still match when a shot changes length. If the film has no overlay titles, leave the
page as it is. Ask before spending voice credits.

### 5. Preview, then wait for a yes

```
python SKILL_DIR/scripts/render.py FILM --preview
python SKILL_DIR/scripts/check.py glitch FILM --preview
python SKILL_DIR/scripts/edit.py FILM --preview
python SKILL_DIR/scripts/check.py video FILM/out/NAME-preview-1.mp4 --film FILM
python SKILL_DIR/scripts/check.py sheet FILM/out/NAME-preview-1.mp4 FILM/stills/cut.jpg --count 24
```

Use the preview filename that `edit.py` prints. Look at the sheet and fix what you see. Then share the preview and ask
what to change. **Don't start the final render until the person approves the preview.** You can't hear the mix, so say
that and ask them to listen with headphones. Write their feedback in `brief.md`.

### 6. Final render

Time it before you promise a delivery time:

```
python SKILL_DIR/scripts/render.py FILM --time
python SKILL_DIR/scripts/render.py FILM
```

Run the second command in the background. If it stops, run it again and it continues where it left off.

If a shot changed after its final frames were rendered, the script stops. Use `--fresh` to render the shot again. Use
`--keep` only if the change can't affect the picture.

### 7. Check and deliver

```
python SKILL_DIR/scripts/check.py glitch FILM
python SKILL_DIR/scripts/edit.py FILM
python SKILL_DIR/scripts/check.py video FILM/out/NAME.mp4 --film FILM
```

Use the filename that `edit.py` prints. Look at every frame the glitch check marks, and make a sheet of the finished
video to look at the cuts. Give the person the video, plus the `-light` copy if there is one. Tell them its length,
size and frame rate, and anything you couldn't check. Then add the film to `films.md`. Be specific enough for the
next comparison, and include the typeface, tempo, key, pace and ending.

Posting or sending the film is a separate step, so ask first.

## Rules

- Every frame is a pure function of time. Use `bake()` and `look_camera()` in Blender, and `Titles.onFrame()` for
  titles. Use a fixed seed for anything random.
- Never mix frames from different versions of a shot. Use `--fresh` after replacing an asset, because asset changes
  aren't detected.
- Keep `persistent=False` when motion blur is on.
- Never split Persian or Arabic words into letters. Make 3D words with `outline.py`.
- Use only assets the person owns or may use. Keep labels such as "concept" or "sample" readable, and never invent
  numbers, reviews or customers.
- Never put keys, passwords or account details in a film folder.
- The film's `lib/` is its own copy. If you fix a bug there, tell the person, and offer to fix it in the skill too.
