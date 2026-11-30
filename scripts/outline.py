"""Turns text into one clean SVG outline that film3d.svg_solid() can extrude into real 3D type.

    python outline.py "words" FONT.ttf OUT.svg [--axis wght=900] [--direction rtl]

HarfBuzz shapes the text, so Persian and Arabic letters join correctly. The overlaps between letters are then
merged, so a joined word becomes one solid with no seams. Use \\n for a new line.
"""
import argparse

import pathops
import uharfbuzz as hb
from fontTools.pens.svgPathPen import SVGPathPen
from fontTools.pens.transformPen import TransformPen


def outline(text, font_path, axes, direction=None, leading=1.25, align="center"):
    face = hb.Face(hb.Blob.from_file_path(font_path))
    font = hb.Font(face)
    if axes:
        font.set_variations(axes)
    rows = []
    for line in text.split("\n"):
        buffer = hb.Buffer()
        buffer.add_str(line)
        buffer.guess_segment_properties()
        if direction:
            buffer.direction = direction
        hb.shape(font, buffer)
        rows.append((buffer, sum(position.x_advance for position in buffer.glyph_positions)))
    widest = max(width for _, width in rows)

    path = pathops.Path()
    for row, (buffer, width) in enumerate(rows):
        x = {"left": 0, "center": (widest - width) / 2, "right": widest - width}[align]
        y = -row * leading * face.upem
        for glyph, position in zip(buffer.glyph_infos, buffer.glyph_positions):
            if glyph.codepoint == 0:
                raise SystemExit("This font doesn't have every character in the text")
            # SVG's y axis points down, so the outline is flipped here.
            pen = TransformPen(path.getPen(), (1, 0, 0, -1, x + position.x_offset, -(y + position.y_offset)))
            font.draw_glyph_with_pen(glyph.codepoint, pen)
            x += position.x_advance
    path.simplify(fix_winding=True, keep_starting_points=False)
    svg = SVGPathPen(None)
    path.draw(svg)
    return svg.getCommands(), path.bounds


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("text")
    parser.add_argument("font")
    parser.add_argument("out")
    parser.add_argument("--axis", action="append", default=[], help="a variable font axis, such as wght=900")
    parser.add_argument("--direction", choices=["ltr", "rtl"])
    parser.add_argument("--leading", type=float, default=1.25)
    parser.add_argument("--align", choices=["left", "center", "right"], default="center")
    args = parser.parse_args()
    axes = {name: float(value) for name, value in (axis.split("=") for axis in args.axis)}
    commands, (left, top, right, bottom) = outline(args.text.replace("\\n", "\n"), args.font, axes,
                                                   args.direction, args.leading, args.align)
    with open(args.out, "w", encoding="utf-8") as target:
        target.write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{left:g} {top:g} {right - left:g} {bottom - top:g}">'
                     f'<path d="{commands}"/></svg>')
    print(args.out)


if __name__ == "__main__":
    main()
