"""Starts a film folder.

    python new_film.py FOLDER --name my-film --size 1080x1920 --shots opening:90,turn:75 [--fps 30] [--logo]

It copies the toolkit and adds a timeline, an empty brief and a blank script for each shot. There is no camera,
light, colour, title style or music to start from, so every film has to choose its own.

--logo adds a closing shot with your logo in 3D. The logo and its colours come from brand.json in your
vasht-motion folder: {"logo": "path to an SVG", "background": "#101010", "color": "#F5F5F5"}
"""
import argparse
import json
import os
import re
import shutil
import sys

from project import HOME, SKILL

SHOT = '''"""{title}: what happens in this shot and why.

Render with scripts/render.py. This file only builds and animates the scene.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))

from film3d import new_scene, options, render_shot  # noqa: E402

args = options()
frames = new_scene("{shot}")

raise NotImplementedError("Build the {shot} shot")

render_shot("{shot}", args, view="AgX")
'''

TITLES = '''<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>{name} titles</title>
<script src="timeline.js"></script>
<script src="../lib/titles.js"></script>
<style>
  html, body {{ margin: 0; width: {width}px; height: {height}px; overflow: hidden; background: transparent; }}
</style>
</head>
<body>
<script>
Titles.onFrame(t => {{
}});
</script>
</body>
</html>
'''

BRIEF = '''# {name}

## Subject
Who watches this, where, and what should they feel or do afterwards?
The most recognisable things about the subject (its key screens, objects, sounds and gestures):
Facts that must be right, and claims to avoid:

## Three concepts
Each one grows out of the subject itself. Describe its world, the hero moment and what the camera does.
1.
2.
3.

## Chosen concept

## How it differs from past films
Compare it with every film in films.md. At least five of the eight must be new against each one. A choice with two
parts, such as palette and light, is only new if both parts are.

| | This film | Closest past film | New? |
|---|---|---|---|
| World | | | |
| Palette and light | | | |
| Hero object | | | |
| Camera language | | | |
| Cuts and transitions | | | |
| Titles | | | |
| Music and sound | | | |
| Signature moment | | | |

New choices against each past film (film: number out of 8):

## Beats
| Time | Shot | Picture | Title | Sound |
|---|---|---|---|---|

## Feedback
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("folder")
    parser.add_argument("--name", required=True)
    parser.add_argument("--size", required=True, help="for example 1080x1920, 1920x1080 or 1080x1080")
    parser.add_argument("--shots", required=True, help="name:frames pairs separated by commas")
    parser.add_argument("--fps", type=int, default=30)
    parser.add_argument("--logo", action="store_true")
    args = parser.parse_args()

    folder = os.path.abspath(args.folder)
    if os.path.exists(os.path.join(folder, "timeline.json")):
        sys.exit(f"There is already a film in {folder}")
    if not re.fullmatch(r"[\w-]+", args.name):
        sys.exit("The name can only contain letters, numbers, hyphens and underscores")
    size = re.fullmatch(r"(\d+)x(\d+)", args.size.lower())
    if not size:
        sys.exit("Write the size like 1080x1920")
    width, height = int(size.group(1)), int(size.group(2))
    if width % 2 or height % 2:
        sys.exit("Both sides must be even numbers")
    shots = []
    for pair in args.shots.split(","):
        found = re.fullmatch(r"([A-Za-z]\w*):([1-9]\d*)", pair.strip())
        if not found:
            sys.exit(f"'{pair}' isn't a valid shot. Write shots like opening:90")
        shots.append([found.group(1), int(found.group(2))])

    brand = None
    if args.logo:
        path = os.path.join(HOME, "brand.json")
        if not os.path.exists(path):
            sys.exit(f"--logo needs {path}. Run with --help to see what goes in it.")
        with open(path, encoding="utf-8") as source:
            brand = json.load(source)
        shots.append(["logo", round(5.3 * args.fps)])
    if len({shot for shot, _ in shots}) < len(shots):
        sys.exit("Each shot needs its own name" + (", and --logo already adds one called logo" if brand else ""))

    for part in ("assets", "lib", "shots", "titles"):
        os.makedirs(os.path.join(folder, part), exist_ok=True)
    for part in ("film3d.py", "soundkit.py", "titles.js"):
        shutil.copy(os.path.join(SKILL, "lib", part), os.path.join(folder, "lib", part))

    def write(name, text):
        with open(os.path.join(folder, name), "w", encoding="utf-8", newline="\n") as target:
            target.write(text)

    rows = ",\n".join("    " + json.dumps(shot) for shot in shots)
    write("timeline.json", f'{{\n  "name": {json.dumps(args.name)},\n  "fps": {args.fps},\n'
                           f'  "size": [{width}, {height}],\n  "shots": [\n{rows}\n  ]\n}}\n')
    write("brief.md", BRIEF.format(name=args.name))
    write(os.path.join("titles", "index.html"), TITLES.format(name=args.name, width=width, height=height))
    write(".gitignore", "frames/\npreview/\nstills/\nbuild/\nlogs/\n__pycache__/\n")
    for shot, _ in shots:
        if brand and shot == "logo":
            shutil.copy(os.path.expanduser(brand["logo"]), os.path.join(folder, "assets", "logo.svg"))
            with open(os.path.join(SKILL, "recipes", "logo_reveal.py"), encoding="utf-8") as source:
                recipe = source.read()
            write(os.path.join("shots", "logo.py"),
                  recipe.replace("#101010", brand["background"]).replace("#F5F5F5", brand["color"]))
        else:
            write(os.path.join("shots", shot + ".py"), SHOT.format(shot=shot, title=shot.replace("_", " ").capitalize()))

    print(folder)
    ledger = os.path.join(HOME, "films.md")
    if not os.path.exists(ledger):
        os.makedirs(HOME, exist_ok=True)
        shutil.copy(os.path.join(SKILL, "references", "films.example.md"), ledger)
    print(f"Read {ledger}, then fill in brief.md before building anything.")


if __name__ == "__main__":
    main()
