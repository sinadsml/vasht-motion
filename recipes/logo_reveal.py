"""Closing shot: the camera glides along the extruded logo, then pulls back to show it whole as the light sweeps over.

Works with any SVG logo, film size and frame rate. The move scales with the shot's length.
"""
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "lib"))

from film3d import (ASSETS, FPS, H, W, bake, bake_value, fit_distance, follow, in_out, light,  # noqa: E402
                    look_camera, mix, new_scene, options, principled, render_shot, smooth, span, svg_solid, world)

WIDTH, TALLEST = 8.0, 5.0

args = options()
frames = new_scene("logo")
end = frames / FPS
pull_back, whole = end * 0.575, end * 0.765

bpy.ops.mesh.primitive_plane_add(size=4000)
bpy.context.object.data.materials.append(principled("wall", "#101010", Roughness=0.7))

paint = principled("logo", "#F5F5F5", Roughness=0.42, Coat_Weight=0.15, Coat_Roughness=0.2)
logo, height = svg_solid(os.path.join(ASSETS, "logo.svg"), WIDTH, 0.44, paint)
fit = min(1, TALLEST / height)
logo.scale = [side * fit for side in logo.scale]
logo.location.z = 0.25
width, height = WIDTH * fit, height * fit

# Portrait frames keep the glide low, which leaves room for a title above it.
portrait = H > W
close_lens, far_lens = (60, 127) if portrait else (52, 85)
roll, lift = (-13, 0.23) if portrait else (-5, 0.02)
distance = max(fit_distance(width / 0.74, far_lens, "x"), fit_distance(height / 0.5, far_lens, "y"))


def camera_pose(t):
    glide = smooth(span(t, 0, whole))
    target = Vector((width * mix(-0.425, 0.3, glide), 0.1, 0.35))
    eye = target + Vector((mix(-3.6, -0.6, glide), -7.2, mix(4.6, 5.6, glide)))
    k = in_out(span(t, pull_back, whole))
    settle = smooth(span(t, whole - 0.2, end))
    far_eye = Vector((mix(1.6, -0.9, settle), mix(-11, -8, settle), distance * mix(1.05, 1.0, settle)))
    return eye.lerp(far_eye, k), target.lerp(Vector((0, 0, 0)), k), mix(close_lens, far_lens, k), mix(roll, 0, k)


camera = look_camera(frames, camera_pose, up=(0, 1, 0))
bake_value(camera.data, "shift_y", frames, lambda t: lift * (1 - in_out(span(t, pull_back, whole))))


def sweep(t):
    k = smooth(span(t, 0, end * 0.87))
    return {"location": (mix(-15, -5.5, k), mix(3, 10, k), mix(3.6, 12, k))}


key = light("AREA", (-9, 8, 9), (0, 0, 0), 2300, "#FFF3E6", size=1.4)
bake(key, frames, sweep)
follow(key, logo)
light("AREA", (12, -3, 10), (0, 0, 0), 420, "#FFD9C9", size=(6, 8))
world("#FFE9E0", 0.32)
render_shot("logo", args, view="Standard", samples=128)
