"""Blender toolkit for film shots: geometry, materials, lights, camera, animation, physics and rendering.

new_film.py copies this file into each film's lib/ folder, so older films keep rendering the same way when the
skill changes. Frame rate, size and shot lengths come from the film's timeline.json.

A shot script (blender -b -P shots/<shot>.py -- [--preview] [--frames 1-10,24] [--samples 64] [--out folder]):

    args = options()
    frames = new_scene("opening")
    ...
    render_shot("opening", args, view="AgX")

There is no default camera, light or background. Those choices belong to each film.
"""
import argparse
import json
import math
import os
import sys

import addon_utils
import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

FILM = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS = os.path.join(FILM, "assets")
with open(os.path.join(FILM, "timeline.json"), encoding="utf-8") as _source:
    TIMELINE = json.load(_source)
FPS = TIMELINE["fps"]
W, H = TIMELINE["size"]
SENSOR = 36


def clamp(v, low=0.0, high=1.0):
    return min(max(v, low), high)


def span(t, a, b):
    """0 before a, 1 after b, linear in between."""
    return clamp((t - a) / (b - a))


def mix(a, b, t):
    return a + (b - a) * t


def smooth(t):
    return t * t * (3 - 2 * t)


def in_cubic(t):
    return t ** 3


def out_cubic(t):
    return 1 - (1 - t) ** 3


def in_out(t):
    return 4 * t ** 3 if t < 0.5 else 1 - (-2 * t + 2) ** 3 / 2


def out_expo(t):
    return 1 if t >= 1 else 1 - 2 ** (-10 * t)


def out_back(t, s=1.4):
    return 1 + (s + 1) * (t - 1) ** 3 + s * (t - 1) ** 2


def ring_out(t, at, power=1.0, decay=9.0, speed=45.0):
    """A damped wobble that starts at `at`, for impacts and camera kicks."""
    u = t - at
    return power * math.exp(-decay * u) * math.sin(speed * u) if u > 0 else 0.0


def frame_at(t):
    return round(t * FPS) + 1


def options():
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--frames", default="")
    parser.add_argument("--samples", type=int, default=0)
    parser.add_argument("--out", default="")
    return parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])


def new_scene(shot):
    """Starts an empty scene and returns the shot's length in frames."""
    frames = dict(TIMELINE["shots"])[shot]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
    scene = bpy.context.scene
    scene.frame_start, scene.frame_end = 1, frames
    scene.render.fps = FPS
    return frames


def empty(name="group", *children):
    item = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(item)
    for child in children:
        child.parent = item
    return item


def linear(hex_color):
    channels = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels) + (1,)


def principled(name, color, **inputs):
    """Keyword names are Principled BSDF inputs with underscores: Roughness=0.3, Coat_Weight=0.5."""
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = linear(color)
    for key, value in inputs.items():
        shader.inputs[key.replace("_", " ")].default_value = value
    return material


def glowing(name, color, strength):
    return principled(name, "#000000", Emission_Color=linear(color), Emission_Strength=strength)


def textured(name, path, socket="Base Color", **inputs):
    """Puts an image on a Principled input. A folder of numbered images plays one image per film frame."""
    material = principled(name, "#000000", **inputs)
    nodes, links = material.node_tree.nodes, material.node_tree.links
    texture = nodes.new("ShaderNodeTexImage")
    texture.interpolation = "Cubic"
    if os.path.isdir(path):
        files = sorted(f for f in os.listdir(path) if f.lower().endswith((".jpg", ".png")))
        texture.image = bpy.data.images.load(os.path.join(path, files[0]))
        texture.image.source = "SEQUENCE"
        user = texture.image_user
        user.frame_duration, user.frame_start, user.frame_offset = len(files), 1, 0
        user.use_auto_refresh = True
    else:
        texture.image = bpy.data.images.load(path)
    links.new(texture.outputs["Color"], nodes["Principled BSDF"].inputs[socket])
    return material


def shader_input(material, name):
    """The Principled input as a socket, ready for bake_value(socket, "default_value", ...)."""
    return material.node_tree.nodes["Principled BSDF"].inputs[name]


def link(name, bm, material, smooth_shading=True):
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    for polygon in mesh.polygons:
        polygon.use_smooth = smooth_shading
    mesh.materials.append(material)
    item = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(item)
    return item


def soften(item, width, segments=4):
    """Bevels hard edges. Real objects always catch light there."""
    modifier = item.modifiers.new("bevel", "BEVEL")
    modifier.width, modifier.segments, modifier.limit_method = width, segments, "ANGLE"
    modifier.angle_limit = math.radians(50)
    item.modifiers.new("normals", "WEIGHTED_NORMAL")
    return item


def box(name, size, material, bevel=0.0):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    item = link(name, bm, material, smooth_shading=bool(bevel))
    return soften(item, bevel) if bevel else item


def cylinder(name, radius, depth, material, bevel=0.0, segments=96):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segments, radius1=radius, radius2=radius, depth=depth)
    return soften(link(name, bm, material), bevel or min(radius, depth) * 0.05)


def ball(name, radius, material, detail=5):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=radius)
    return link(name, bm, material)


def rounded_outline(width, height, radius, steps=24):
    points = []
    for cx, cy, start in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for i in range(steps + 1):
            a = math.radians(start + 90 * i / steps)
            points.append((cx * (width / 2 - radius) + radius * math.cos(a),
                           cy * (height / 2 - radius) + radius * math.sin(a)))
    return points


def slab(name, width, height, depth, radius, material, bevel=0.0):
    """A rounded rectangle in XY, extruded from z=0 to z=depth."""
    bm = bmesh.new()
    face = bm.faces.new([bm.verts.new((x, y, 0)) for x, y in rounded_outline(width, height, radius)])
    top = bmesh.ops.extrude_face_region(bm, geom=[face])
    bmesh.ops.translate(bm, verts=[v for v in top["geom"] if isinstance(v, bmesh.types.BMVert)], vec=(0, 0, depth))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    item = link(name, bm, material)
    if bevel:
        return soften(item, bevel, 6)
    item.modifiers.new("normals", "WEIGHTED_NORMAL")
    return item


def decal(name, width, height, radius, material):
    """A flat rounded rectangle with 0-1 UVs, for screens, labels and printed faces."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new()
    face = bm.faces.new([bm.verts.new((x, y, 0)) for x, y in rounded_outline(width, height, radius)])
    for loop in face.loops:
        loop[uv].uv = (loop.vert.co.x / width + 0.5, loop.vert.co.y / height + 0.5)
    return link(name, bm, material, smooth_shading=False)


def ribbon(name, profile, spine, material, bevel=0.018):
    """Sweeps a closed (side, up) profile along (x, z, scale) stations: rails, blades, mouldings, ramps."""
    bm = bmesh.new()
    rings = [[bm.verts.new((x, side * scale, z + up * scale)) for side, up in profile] for x, z, scale in spine]
    count = len(profile)
    for a, b in zip(rings, rings[1:]):
        for i in range(count):
            bm.faces.new((a[i], a[(i + 1) % count], b[(i + 1) % count], b[i]))
    bm.faces.new(rings[0])
    bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return soften(link(name, bm, material), bevel, 3)


def wire(name, points, thickness, material, closed=False):
    """A round wire through the points. Bake data.bevel_factor_end from 0 to 1 to draw it on."""
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", thickness, 3
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for point, at in zip(spline.points, points):
        point.co = (*at, 1)
    spline.use_cyclic_u = closed
    curve.materials.append(material)
    item = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(item)
    return item


def svg_solid(path, width, depth, material, bevel=0.02):
    """Extrudes an SVG, centred on the origin and `width` wide. Returns (root, height).

    Use it for logos and for text: Blender can't shape Persian or Arabic, so outline the words as SVG first.
    """
    addon_utils.enable("io_curve_svg")
    before = set(bpy.data.objects)
    bpy.ops.import_curve.svg(filepath=path)
    bpy.context.view_layer.update()
    curves = [o for o in bpy.data.objects if o not in before and o.type == "CURVE"]
    corners = [o.matrix_world @ Vector(c) for o in curves for c in o.bound_box]
    low = Vector((min(c.x for c in corners), min(c.y for c in corners), 0))
    high = Vector((max(c.x for c in corners), max(c.y for c in corners), 0))
    size = width / (high.x - low.x)
    for curve in curves:
        local = size * curve.scale.x
        data = curve.data
        data.dimensions, data.fill_mode, data.resolution_u = "2D", "BOTH", 24
        data.extrude, data.bevel_depth, data.bevel_resolution = depth / 2 / local, bevel / local, 4
        data.materials.clear()
        data.materials.append(material)
        curve.location = curve.location - (low + high) / 2
    root = empty("svg", *curves)
    root.scale = (size,) * 3
    return root, (high.y - low.y) * size


def device(width, height, depth, screen, body, bezel=0.033, corner=0.15, emission=0.95):
    """A phone, tablet or monitor with its back at z=0, facing +Z. `screen` is an image or a folder of frames.

    `bezel` and `corner` are fractions of the shorter side. Returns (root, screen material).
    """
    short = min(width, height)
    edge, radius = bezel * short, corner * short
    shell = slab("body", width, height, depth, radius, body, bevel=min(depth * 0.24, radius * 0.5))
    glass = slab("glass", width - edge, height - edge, depth * 0.07, max(radius - edge / 2, 0.001),
                 principled("glass", "#020303", Roughness=0.12))
    glass.location.z = depth - depth * 0.03
    material = textured("screen", screen, "Emission Color", Roughness=0.1, Specular_IOR_Level=0.25,
                        Emission_Strength=emission)
    face = decal("screen", width - 2 * edge, height - 2 * edge, max(radius - edge, 0.001), material)
    face.location.z = depth + depth * 0.05
    return empty("device", shell, glass, face), material


class Packer:
    """Accepts points only where they don't overlap earlier ones, for crowds of drops, grains or parts."""

    def __init__(self, cell):
        """`cell` must be at least the largest diameter you will place."""
        self.cell, self.cells = cell, {}

    def add(self, point, radius, gap=1.04):
        cx, cy = int(point.x // self.cell), int(point.y // self.cell)
        for x in range(cx - 1, cx + 2):
            for y in range(cy - 1, cy + 2):
                if any((point - other).length < (radius + r) * gap for other, r in self.cells.get((x, y), ())):
                    return False
        self.cells.setdefault((cx, cy), []).append((point, radius))
        return True


def light(kind, location, target, power, color="#FFFFFF", size=1.0, angle=45, blend=0.4):
    """kind: AREA (size is a number or (w, h)), SPOT, POINT or SUN. `angle` is in degrees, for SPOT and SUN."""
    data = bpy.data.lights.new(kind.lower(), kind)
    data.energy, data.color = power, linear(color)[:3]
    if kind == "AREA":
        data.shape = "RECTANGLE"
        data.size, data.size_y = size if hasattr(size, "__len__") else (size, size)
    elif kind == "SPOT":
        data.spot_size, data.spot_blend, data.shadow_soft_size = math.radians(angle), blend, size
    elif kind == "SUN":
        data.angle = math.radians(angle)
    else:
        data.shadow_soft_size = size
    item = bpy.data.objects.new(kind.lower(), data)
    item.location = location
    item.rotation_euler = (Vector(target) - Vector(location)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(item)
    return item


def follow(item, target):
    """Keeps a moving lamp pointed at an object."""
    track = item.constraints.new("TRACK_TO")
    track.target, track.track_axis, track.up_axis = target, "TRACK_NEGATIVE_Z", "UP_Y"


def keep_off(lamp, *items):
    """Stops a lamp from lighting the given objects or reflecting in them."""
    receivers = bpy.data.collections.new("receivers")
    lamp.light_linking.receiver_collection = receivers
    for item in items:
        receivers.objects.link(item)
    for entry in receivers.collection_objects:
        entry.light_linking.link_state = "EXCLUDE"


def world(color, strength):
    scene = bpy.context.scene
    scene.world = bpy.data.worlds.new("world")
    scene.world.use_nodes = True
    background = scene.world.node_tree.nodes["Background"]
    background.inputs["Color"].default_value = linear(color)
    background.inputs["Strength"].default_value = strength


def glow_disc(color, location, radius, profile):
    """An additive disc of light facing +Z. `profile` is [(position, strength), ...] from the centre to the rim.

    Returns (object, strength socket). Give every disc its own depth, because discs on one plane show a hard edge.
    """
    material = bpy.data.materials.new("glow")
    material.use_nodes = True
    nodes, links = material.node_tree.nodes, material.node_tree.links
    nodes.clear()
    output, add = nodes.new("ShaderNodeOutputMaterial"), nodes.new("ShaderNodeAddShader")
    clear, emission = nodes.new("ShaderNodeBsdfTransparent"), nodes.new("ShaderNodeEmission")
    coordinates, length = nodes.new("ShaderNodeTexCoord"), nodes.new("ShaderNodeVectorMath")
    ramp, scale = nodes.new("ShaderNodeValToRGB"), nodes.new("ShaderNodeMath")
    length.operation, scale.operation = "LENGTH", "MULTIPLY"
    emission.inputs["Color"].default_value = linear(color)
    ramp.color_ramp.interpolation = "EASE"
    peak = max(value for _, value in profile) or 1
    stops = ramp.color_ramp.elements
    stops[0].position, stops[1].position = profile[0][0], profile[-1][0]
    stops[0].color, stops[1].color = (profile[0][1] / peak,) * 3 + (1,), (profile[-1][1] / peak,) * 3 + (1,)
    for position, value in profile[1:-1]:
        stops.new(position).color = (value / peak,) * 3 + (1,)
    scale.inputs[1].default_value = peak
    links.new(coordinates.outputs["Object"], length.inputs[0])
    links.new(length.outputs["Value"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], scale.inputs[0])
    links.new(scale.outputs[0], emission.inputs["Strength"])
    links.new(clear.outputs[0], add.inputs[0])
    links.new(emission.outputs[0], add.inputs[1])
    links.new(add.outputs[0], output.inputs["Surface"])
    bpy.ops.mesh.primitive_circle_add(vertices=96, radius=1, fill_type="NGON", location=location)
    item = bpy.context.object
    item.scale = (radius, radius, 1)
    item.data.materials.append(material)
    return item, scale.inputs[1]


def bake(item, frames, pose):
    """Keys every frame. pose(t) returns a dict with any of location, rotation (degrees) and scale."""
    for frame in range(0, frames + 2):
        values = pose((frame - 1) / FPS)
        if "location" in values:
            item.location = values["location"]
            item.keyframe_insert("location", frame=frame)
        if "rotation" in values:
            item.rotation_euler = [math.radians(a) for a in values["rotation"]]
            item.keyframe_insert("rotation_euler", frame=frame)
        if "scale" in values:
            scale = values["scale"]
            item.scale = scale if hasattr(scale, "__len__") else (scale,) * 3
            item.keyframe_insert("scale", frame=frame)


def bake_value(owner, path, frames, value):
    for frame in range(0, frames + 2):
        setattr(owner, path, value((frame - 1) / FPS))
        owner.keyframe_insert(path, frame=frame)


def show_between(item, start=None, end=None):
    """Shows an object from frame `start` up to, but not including, frame `end`. Either can be None."""
    keys = [(0, start is not None and start > 0)]
    if start is not None:
        keys.append((max(start, 1), False))
    if end is not None:
        keys.append((max(end, 1), True))
    for frame, hidden in keys:
        item.hide_render = hidden
        item.keyframe_insert("hide_render", frame=frame)


def bake_physics(active, passive, frames, gravity=(0, 0, -9.81), substeps=12, hold=None):
    """Simulates rigid bodies once and keeps plain keyframes, so frames can render in any order.

    `active` maps objects to settings such as {"mass": 1, "friction": 0.5, "restitution": 0.3, "shape": "BOX"}.
    `passive` is a list of static colliders. hold(object, t) can return True to keep an object still until it
    should be released.
    """
    scene = bpy.context.scene
    layer = bpy.context.view_layer
    scene.gravity = gravity
    bpy.ops.rigidbody.world_add()
    simulation = scene.rigidbody_world
    simulation.substeps_per_frame, simulation.solver_iterations = substeps, 20
    simulation.point_cache.frame_start, simulation.point_cache.frame_end = 1, frames + 2

    def add(item, kind):
        for other in list(layer.objects.selected):
            other.select_set(False)
        item.select_set(True)
        layer.objects.active = item
        bpy.ops.rigidbody.object_add(type=kind)
        return item.rigid_body

    for item, settings in active.items():
        body = add(item, "ACTIVE")
        body.collision_shape = settings.get("shape", "CONVEX_HULL")
        body.mass = settings.get("mass", 1.0)
        body.friction, body.restitution = settings.get("friction", 0.5), settings.get("restitution", 0.2)
        body.use_margin, body.collision_margin = True, settings.get("margin", 0.002)
        if hold:
            for frame in range(0, frames + 2):
                body.kinematic = bool(hold(item, (frame - 1) / FPS))
                body.keyframe_insert("kinematic", frame=frame)
    for item in passive:
        body = add(item, "PASSIVE")
        body.collision_shape, body.friction, body.restitution = "MESH", 0.6, 0.25
        body.use_margin, body.collision_margin = True, 0.002

    tracks = {item: [] for item in active}
    for frame in range(1, frames + 2):
        scene.frame_set(frame)
        graph = bpy.context.evaluated_depsgraph_get()
        for item in active:
            tracks[item].append(item.evaluated_get(graph).matrix_world.copy())
    bpy.ops.rigidbody.world_remove()

    for item, matrices in tracks.items():
        item.animation_data_clear()
        item.rotation_mode = "QUATERNION"
        previous = None
        for frame, matrix in enumerate([matrices[0]] + matrices):
            location, rotation, _ = matrix.decompose()
            if previous and previous.dot(rotation) < 0:
                rotation.negate()
            previous = rotation.copy()
            item.location, item.rotation_quaternion = location, rotation
            item.keyframe_insert("location", frame=frame)
            item.keyframe_insert("rotation_quaternion", frame=frame)
    scene.frame_set(1)


def fit_distance(length, lens, axis="y"):
    """How far away the camera must be for `length` units to fill the frame's width (x) or height (y)."""
    visible = SENSOR * (H if axis == "y" else W) / max(W, H)
    return length * lens / visible


def look_rotation(eye, target, up):
    back = (eye - target).normalized()
    right = Vector(up).cross(back).normalized()
    return Matrix((right, back.cross(right), back)).transposed().to_quaternion()


def look_camera(frames, pose, up=(0, 0, 1), fstop=None):
    """pose(t) returns (eye, target, lens, roll) or (eye, target, lens, roll, focus point). Roll is in degrees.

    `up` must not be parallel to the view. Use (0, 1, 0) when the camera looks straight down.
    """
    item = bpy.data.objects.new("camera", bpy.data.cameras.new("camera"))
    data = item.data
    if H > W:
        data.sensor_fit, data.sensor_height = "VERTICAL", SENSOR
    else:
        data.sensor_fit, data.sensor_width = "HORIZONTAL", SENSOR
    data.clip_start, data.clip_end = 0.01, 2000
    if fstop:
        data.dof.use_dof = True
        data.dof.aperture_fstop = fstop
    bpy.context.collection.objects.link(item)
    bpy.context.scene.camera = item
    item.rotation_mode = "QUATERNION"
    previous = None
    for frame in range(0, frames + 2):
        eye, target, lens, roll, *focus = pose((frame - 1) / FPS)
        eye, target = Vector(eye), Vector(target)
        rotation = look_rotation(eye, target, up) @ Quaternion((0, 0, 1), math.radians(roll))
        if previous and previous.dot(rotation) < 0:
            rotation.negate()
        previous = rotation.copy()
        item.location, item.rotation_quaternion, data.lens = eye, rotation, lens
        item.keyframe_insert("location", frame=frame)
        item.keyframe_insert("rotation_quaternion", frame=frame)
        data.keyframe_insert("lens", frame=frame)
        if fstop:
            point = Vector(focus[0]) if focus and focus[0] is not None else target
            data.dof.focus_distance = (point - eye).length
            data.dof.keyframe_insert("focus_distance", frame=frame)
    return item


def cut_to(camera, frame):
    """Switches to a camera at a frame. Call it once per camera when a shot has several."""
    bpy.context.scene.timeline_markers.new(camera.name, frame=frame).camera = camera


def use_gpu(scene):
    preferences = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "METAL", "HIP", "ONEAPI"):
        try:
            preferences.compute_device_type = kind
        except TypeError:
            continue
        preferences.get_devices()
        if any(device.type == kind for device in preferences.devices):
            for device in preferences.devices:
                device.use = device.type == kind
            scene.cycles.device = "GPU"
            return kind
    return "CPU"


def wanted_frames(text, last):
    if not text:
        return list(range(1, last + 1))
    frames = []
    for part in text.split(","):
        first, _, end = part.partition("-")
        frames += range(int(first), int(end or first) + 1)
    return frames


def render_shot(shot, args, view, samples=160, shutter=0.5, persistent=False):
    """Renders the requested frames and skips files that already exist, so a stopped render can resume.

    `view` is the colour transform: "Standard" keeps brand colours exact, "AgX" rolls off highlights like a camera.
    `shutter` is the motion blur length in frames, and 0 turns blur off. Keep `persistent` off with motion blur:
    when Cycles reuses its scene data, objects that have just come to rest can go dark for one frame.
    """
    scene = bpy.context.scene
    render, cycles = scene.render, scene.cycles
    render.engine = "CYCLES"
    print("DEVICE", use_gpu(scene), flush=True)
    cycles.samples = args.samples or (24 if args.preview else samples)
    cycles.use_adaptive_sampling = True
    cycles.adaptive_threshold = 0.05 if args.preview else 0.015
    cycles.use_denoising = True
    cycles.denoiser = "OPENIMAGEDENOISE"
    cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    cycles.denoising_use_gpu = cycles.device == "GPU"
    cycles.sample_clamp_indirect = 6
    cycles.max_bounces, cycles.transmission_bounces, cycles.transparent_max_bounces = 10, 8, 64
    render.use_persistent_data = persistent
    render.use_motion_blur = shutter > 0
    if shutter > 0:
        render.motion_blur_shutter = shutter
    render.resolution_x, render.resolution_y = W, H
    render.resolution_percentage = 40 if args.preview else 100
    render.image_settings.file_format = "PNG"
    render.image_settings.color_mode = "RGB"
    render.image_settings.color_depth = "8" if args.preview else "16"
    scene.view_settings.view_transform = view

    folder = args.out or os.path.join(FILM, "preview" if args.preview else "frames", shot)
    os.makedirs(folder, exist_ok=True)
    for frame in wanted_frames(args.frames, scene.frame_end):
        path = os.path.join(folder, f"{frame:04d}.png")
        if os.path.exists(path):
            continue
        scene.frame_set(frame)
        render.filepath = path
        bpy.ops.render.render(write_still=True)
        print(f"FRAME {shot} {frame}/{scene.frame_end}", flush=True)
