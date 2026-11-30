# Toolkit

Each film has its own copy of these files in `lib/`. Read a function's docstring before you use it for the first time.

- [Timeline](#timeline)
- [Shots](#shots)
- [3D text and logos](#3d-text-and-logos)
- [Screens](#screens)
- [Physics](#physics)
- [Camera and light](#camera-and-light)
- [Titles](#titles)

## Timeline

`timeline.json` sets the timing for everything. Shots are `[name, frames]` pairs, in order. Only `name`, `fps`, `size`
and `shots` are required.

```json
{
  "name": "my-film",
  "fps": 30,
  "size": [1080, 1920],
  "shots": [["opening", 90], ["turn", 75]],
  "voice": {"source": "assets/voice.mp3", "lines": {"hello": ["opening", 0.4, 0.0, 2.6]}},
  "mix": {"music": -6, "effects": -3, "voice": 0, "duck": 4.5, "loudness": -14},
  "finish": {"bloom": 0, "grain": 0, "filter": ""}
}
```

A voice line is `[shot, seconds into the shot, start in the recording, end in the recording]`. `music`, `effects` and
`voice` are in dB, `duck` is the compression ratio under the voice, and `loudness` is in LUFS. `bloom` is an opacity
from 0 to 1, `grain` is a noise strength (try 2 to 8), and `filter` is any ffmpeg video filter, applied under the
titles.

## Shots

Blender runs each script separately. Times are in seconds and frames start at 1, so `t = 0` is frame 1.

```python
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))

from film3d import (FPS, bake, box, light, look_camera, mix, new_scene, options, out_back, principled,  # noqa: E402
                    render_shot, smooth, span, world)

args = options()
frames = new_scene("opening")
end = frames / FPS

box("table", (8, 8, 0.2), principled("oak", "#8A6A4A", Roughness=0.6)).location.z = -0.1
parcel = box("parcel", (1.2, 0.8, 0.5), principled("card", "#B98D5E", Roughness=0.85), bevel=0.02)
bake(parcel, frames, lambda t: {"location": (0, 0, mix(2.5, 0.25, out_back(span(t, 0.2, 0.9))))})

look_camera(frames, lambda t: ((mix(-3, -2, smooth(span(t, 0, end))), -4, 1.6), (0, 0, 0.4), 50, 0), fstop=2.8)
light("SUN", (-2, -1, 4), (0, 0, 0), 3, angle=2)
world("#9DB4C8", 0.3)
render_shot("opening", args, view="AgX")
```

This shows how a script is put together. Don't copy its look.

If several shots share a set, put it in another file in `shots/`, such as `shots/shared_set.py`, and import it.
When that file changes, every shot counts as changed. To join two shots smoothly, match the camera, objects and
light at the cut. Then compare the last frame of one with the first frame of the next.

- **Timing:** `span(t, a, b)` goes from 0 to 1 between two times. Pass it to `smooth`, `in_cubic`, `out_cubic`,
  `in_out`, `out_expo` or `out_back`, then use `mix(a, b, k)`. `ring_out` is a fading wobble for impacts.
- **Animation:** `bake(object, frames, pose)` handles location, rotation in degrees and scale. `bake_value(owner,
  path, frames, value)` handles anything else, such as `bake_value(lamp.data, "energy", frames, ...)`. Get a material
  input with `shader_input(material, "Roughness")`, then bake its `"default_value"`. `show_between(object, start, end)`
  shows an object only between two frames, and `frame_at(t)` turns seconds into a frame number.
- **Geometry:** `box`, `cylinder`, `ball`, `slab`, `ribbon`, `wire`, `decal`, `svg_solid` and `device`. For custom
  shapes, build a `bmesh` and pass it to `link()`. `soften()` bevels hard edges. Group objects with
  `empty("group", a, b)`.
- **Materials:** `principled("name", "#RRGGBB", Roughness=0.3, Coat_Weight=0.5)` accepts any Principled BSDF input,
  with underscores for spaces. There are also `glowing` and `textured`.
- **Crowds:** `Packer(cell).add(point, radius)` stops objects from overlapping. It looks for neighbours on an XY grid,
  so `cell` must be at least the largest diameter.
- **Colour:** use `view="Standard"` for exact brand colours and `"AgX"` for natural highlights. AgX makes strong
  colours and bright screens look softer, so check the stills.

## 3D text and logos

Blender's text objects don't join Persian or Arabic letters. Turn the words into one clean shape first:

```
python SKILL_DIR/scripts/outline.py "words" FONT.ttf FILM/assets/words.svg --axis wght=900
```

Then use `svg_solid(os.path.join(ASSETS, "words.svg"), width, depth, material, bevel=0.02)`. It returns the root
object and the height. It is centred, flat in XY and faces +Z. To stand it up facing -Y, set
`root.rotation_euler.x = math.pi / 2`. SVG logos work the same way, but convert any text in them to outlines first.

Check that the font licence allows this use.

## Screens

`device(width, height, depth, screen, body)` makes a phone, tablet or monitor and returns its root and screen material.
`screen` is an image, or a folder of numbered images that plays one per film frame, starting at frame 1. Make enough
images for the whole shot and match the screen's proportions. You can capture a real app with Playwright or draw the
frames in Python.

Use 0.9 to 2 for `emission`. If a light reflects on the screen, use `keep_off(lamp, *root.children)`, or move the light.

## Physics

`bake_physics(active, passive, frames, hold=...)` runs a rigid-body simulation once and saves plain keyframes, so
frames can render in any order.

- Active objects can use the `SPHERE`, `BOX` or `CONVEX_HULL` shape.
- Passive objects must be meshes. `svg_solid` makes curves, so use a hidden box as the collider
  (`collider.hide_render = True`).
- Don't parent active objects. Give them real positions and sizes before the bake.
- `hold(object, t)` keeps an object still until it returns false.

## Camera and light

- `look_camera(frames, pose)` needs `pose(t)` to return `(eye, target, lens, roll)`, plus an optional focus point. The
  sensor is 36 mm on the frame's longer side, so an 85 mm lens looks different in portrait and landscape. When the
  camera looks straight down, use `up=(0, 1, 0)`.
- `fit_distance(length, lens, axis)` gives the camera distance for an object to fill the frame.
- To leave room for a title without turning the camera, bake `camera.data`'s `"shift_x"` or `"shift_y"`.
- For cuts inside a shot, add several cameras and call `cut_to(camera, frame)` for each one.
- `light()` makes `AREA`, `SPOT`, `POINT` and `SUN` lights. `follow()` keeps one pointed at an object.
- `glow_disc()` adds a soft glow. Put each disc at its own depth, or they show a hard edge where they meet.
- A large plane as a floor or wall needs to be bigger than the widest view. A low landscape camera sees further than a
  portrait one.

## Titles

`titles/index.html` is a transparent page. Load fonts from the film folder with `@font-face`. `edit.py` writes
`timeline.js` next to it, then captures each frame with Playwright's Chromium, Chrome or Edge. Keep the two script tags
that `new_film.py` adds, and put your titles in the body:

```html
<h1 id="line" dir="auto"></h1>
<script>
const { at, span, mix, ease, words, onFrame } = Titles;
const parts = words(document.getElementById('line'), 'Ready by seven');
onFrame(t => parts.forEach((part, i) => {
  const k = ease.out(span(t, at('opening', 0.3 + i * 0.1), at('opening', 0.8 + i * 0.1)));
  part.style.opacity = k;
  part.style.transform = `translateY(${mix(24, 0, k)}px)`;
}));
</script>
```

- `at(shot, seconds)` is a time inside a shot. `say(line, seconds)` turns a time in the voice recording into a time in
  the film.
- Set every changing style in `onFrame`. Don't use CSS transitions, animations, timers or `Date`.
- Use `Titles.wait(promise)` when the page has to load something else.
- `words()` splits text into words, never letters. Use `dir="rtl"` for Persian and Arabic, and don't add
  `letter-spacing`.
- Run `edit.py --preview` once to create `timeline.js`. After that, you can open the page in a browser to see the
  titles loop over grey.
