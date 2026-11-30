# Rendering, checks and problems

## Render in stages

| Stage | Command | What it's for |
|---|---|---|
| Stills | `render.py FILM shot --stills 8` | composition, light and materials |
| Preview | `render.py FILM --preview`, then `edit.py FILM --preview` | pace, motion, titles and sound, at 40% size |
| Timing | `render.py FILM --time` | a realistic estimate from final-quality frames |
| Final | `render.py FILM`, then `edit.py FILM` | after the preview is approved |

`--stills` also takes frame numbers, such as `--stills 1,24,60`. Name one or more shots to render only those.

Look at the `--time` frames too. Final quality can show things the preview hides, such as fine patterns, noise or
glare. If the render will take too long, find out which shot is slow before lowering the quality of the whole film.
Glass, many transparent layers, large blurs and dense geometry take the longest. For one slow shot, try fewer samples
in its `render_shot(...)` call and compare the result.

Run long renders in the background. Finished frames are skipped, so you can run the same command again if it stops.
Blender's messages are in `logs/<shot>.log`.

## When something changes

Each folder of frames records the shot script, shared files in `shots/`, toolkit, size, frame rate and shot length
that made it. If any of them changes, old preview frames move to `preview/_old`. Final frames take longer to make, so the script stops and asks for
`--fresh` or `--keep`. Image, SVG and screen changes aren't detected, so use `--fresh` for the shots that use them.

Old frames and exports aren't deleted. Ask before you remove any of them, even to free up space.

## Final checks

1. `check.py glitch FILM` finds missing frames and single frames that don't match the ones beside them. Compare each
   marked frame with its neighbours. A flash or cut can be deliberate. The check can miss small problems, problems that
   last several frames and problems in a shot's first or last frame, so look at those yourself.
2. `check.py video FILE --film FILM` checks the length, frame count, size, colour tags, loudness, peak level and black
   gaps. A deliberate black or silent section can be fine.
3. `check.py sheet FILE OUT.jpg --at 1.2,3.5` shows chosen moments. Check every cut, title and label, plus the first and
   last frames.
4. Watch the video at full speed if you can. If you can't, say so, and ask the person to watch and listen.

Files over 28 MB also get a smaller `-light` copy for chat apps. Post the full-quality file.

## Problems

| What you see | Likely cause and fix |
|---|---|
| An object goes dark for one frame, often just after it stops | Cycles reused scene data with motion blur on. Set `persistent=False` and render the shot again with `--fresh`. |
| Two glows meet in a straight line | The `glow_disc` objects are on the same plane. Put each one at a different depth. |
| "Out of GPU memory", although the GPU is nearly empty | On Windows, the commit limit may be full. Look in Task Manager for a program or service using far too much memory, and close heavy programs. Ask the person to restart the computer if that doesn't help. |
| Real GPU memory errors | Use smaller textures, less geometry and fewer screen images. Close other programs that use the GPU. |
| Metal looks black | It has nothing to reflect. Add a large light or a bright surface outside the frame, or make the metal rougher. |
| A label disappears in glare | Check the brightest frame. Move the light, make the surface rougher or use `keep_off()`. |
| The edge of the wall or floor is visible | Make the plane bigger, especially for low or landscape cameras. |
| Persian or Arabic letters are separate | Make 3D words with `outline.py`, and never split title words into letters. |
| A screen stays on one image | Check that the folder's images are numbered in order and cover the whole shot. |
| Titles use the wrong font | Load the font from the film folder with `@font-face`, and check the path and weight. |
| The browser doesn't start | Install Chrome or Edge, or run `python -m playwright install chromium`. Ask first, because it's a download. |
| A command hangs or its log keeps growing | It may be waiting for input. Stop it before the disk fills up. Close stdin for any command you run in the background, as these scripts do. |
| Colours look wrong on a phone | Run the video check. It should show bt709. |
