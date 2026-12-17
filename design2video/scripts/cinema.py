"""Blender studio rigs and object-space procedural finishes for Design2Video."""

import math

import atelier
import bpy
from mathutils import Vector

# Environment, cyclorama, key/fill/rim power and key tint.
LOOKS = {
    "atelier": (
        (0.22, 0.2, 0.165),
        (0.42, 0.32, 0.24),
        (640, 370, 55),
        (1, 0.88, 0.73),
    ),
    "nocturne": (
        (0.016, 0.021, 0.027),
        (0.008, 0.011, 0.015),
        (115, 890, 84),
        (0.7, 0.83, 1),
    ),
    "classic": ((0.34, 0.36, 0.40), (0.53, 0.55, 0.565), (870, 960, 220), (1, 1, 1)),
    "nordic": (
        (0.41, 0.38, 0.34),
        (0.72, 0.655, 0.55),
        (1080, 740, 140),
        (1, 0.89, 0.75),
    ),
    "tech": (
        (0.018, 0.025, 0.045),
        (0.009, 0.013, 0.02),
        (255, 990, 50),
        (0.78, 0.87, 1),
    ),
    "industrial": (
        (0.095, 0.12, 0.16),
        (0.10, 0.128, 0.16),
        (1030, 1250, 130),
        (0.84, 0.93, 1),
    ),
    "competition": (
        (0.52, 0.54, 0.58),
        (0.79, 0.80, 0.83),
        (920, 750, 360),
        (1, 0.99, 0.97),
    ),
}
FINISHES = {
    "bronze": ("#B68C58", 0.93, 0.29),
    "ceramic": ("#E8E0CB", 0, 0.26),
    "anodized": ("#354348", 0.83, 0.35),
    "leather": ("#9E4B2C", 0, 0.48),
    "knit": ("#A89379", 0, 0.73),
    "walnut": ("#71472D", 0, 0.41),
    "oak": ("#CF9E69", 0, 0.41),
    "linen": ("#91A399", 0, 0.83),
    "aluminum": ("#C4CBD1", 0.94, 0.27),
    "matte": ("#383E46", 0, 0.48),
}


def linear(hexcode):
    return tuple(
        c / 3294.6 if c <= 10 else ((c / 255 + 0.055) / 1.055) ** 2.4
        for c in bytes.fromhex(hexcode[1:])
    )


def finish(spec, make):
    kind = spec["type"]
    base, metal, rough = FINISHES[kind]
    color = linear(spec.get("color", base))
    mat = make("D2V / " + kind, color, metal, spec.get("roughness", rough))
    if kind == "knit":
        return atelier.textile(mat, spec, linear)
    return refine(spec, kind, color, mat)


def refine(spec, kind, color, mat):
    tree = mat.node_tree
    bsdf = tree.nodes.get("Principled BSDF")
    link = tree.links.new

    def node(type_name, x, y):
        item = tree.nodes.new("ShaderNode" + type_name)
        item.location = (x, y)
        return item

    coord = node("TexCoord", -1320, 230)
    scale = node("VectorMath", -1080, 230)
    scale.operation = "MULTIPLY"
    surface = kind
    if kind in ("bronze", "anodized"):
        kind = "aluminum"
    if kind == "walnut":
        kind = "oak"
    if kind == "ceramic":
        bsdf.inputs["Coat Weight"].default_value = 0.35
        bsdf.inputs["Coat Roughness"].default_value = 0.17
        kind = "matte"
    if kind == "leather":
        bsdf.inputs["Sheen Weight"].default_value = 0.11
        bsdf.inputs["Coat Weight"].default_value = 0.09
        kind = "matte"
    axes = {
        "oak": (1.8, 22, 9),
        "linen": (1, 1, 1),
        "aluminum": (2, 190, 125),
        "matte": (88, 88, 88),
    }
    if surface == "leather":
        axes["matte"] = (34, 11, 34)
    if surface == "anodized":
        axes["aluminum"] = (120, 120, 120)
    scale.inputs[1].default_value = tuple(a * spec.get("scale", 1) for a in axes[kind])
    link(coord.outputs["Generated"], scale.inputs[0])
    if kind == "linen":
        weave = node("Math", -590, 160)
        weave.operation = "MULTIPLY"
        for i, axis in enumerate("XY"):
            wave = node("TexWave", -820, 360 - i * 440)
            wave.bands_direction = axis
            wave.inputs["Scale"].default_value = 36
            wave.inputs["Distortion"].default_value = 1.2
            link(scale.outputs[0], wave.inputs["Vector"])
            link(wave.outputs["Fac"], weave.inputs[i])
        signal = weave.outputs[0]
        bsdf.inputs["Sheen Weight"].default_value = 0.29
    else:
        noise = node("TexNoise", -820, 240)
        noise.inputs["Scale"].default_value = 2.4
        noise.inputs["Detail"].default_value = 4
        noise.inputs["Roughness"].default_value = 0.58
        noise.inputs["Distortion"].default_value = 0.38 if kind == "oak" else 0
        link(scale.outputs[0], noise.inputs["Vector"])
        signal = noise.outputs["Fac"]
        if kind == "aluminum":
            bsdf.inputs["Anisotropic"].default_value = 0.5
    ramp = node("ValToRGB", -380, 320)
    contrast = {"oak": 0.42, "linen": 0.24, "aluminum": 0.14, "matte": 0.055}[kind]
    contrast = {"leather": 0.34, "walnut": 0.6, "anodized": 0.06}.get(surface, contrast)
    for i, stop in enumerate(ramp.color_ramp.elements):
        stop.position = (0.28, 0.72)[i] if kind != "linen" else float(i)
        stop.color = (*[min(1, c * (1 + contrast * (i * 2 - 1))) for c in color], 1)
    link(signal, ramp.inputs["Fac"])
    link(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bump = node("Bump", -340, -70)
    bump.inputs["Strength"].default_value = {
        "oak": 0.14,
        "linen": 0.32,
        "aluminum": 0.09,
        "matte": 0.08,
    }[kind]
    bump.inputs["Distance"].default_value = 0.0016 if kind == "linen" else 0.00065
    if surface == "leather":
        bump.inputs["Strength"].default_value = 0.36
        bump.inputs["Distance"].default_value = 0.004
    variation = node("MapRange", -380, -360)
    roughness = bsdf.inputs["Roughness"].default_value
    variation.inputs["To Min"].default_value = max(0.02, roughness - 0.06)
    variation.inputs["To Max"].default_value = min(0.98, roughness + 0.08)
    link(signal, variation.inputs["Value"])
    link(variation.outputs["Result"], bsdf.inputs["Roughness"])
    link(signal, bump.inputs["Height"])
    link(bump.outputs[0], bsdf.inputs["Normal"])
    return mat


def apply_finishes(scene, rules, groups, bounds, resolve, make):
    shared = {}
    for selector, spec in rules.items():
        key = tuple(sorted(spec.items()))
        if key not in shared:
            shared[key] = finish(spec, make)
        mat = shared[key]
        for name in resolve(selector, groups, bounds):
            obj = scene.objects[name]
            if obj.data.users > 1:
                obj.data = obj.data.copy()
            obj.data.materials.clear()
            obj.data.materials.append(mat)


def rig(scene, make):
    scene.world = bpy.data.worlds.new("Softbox")
    bpy.ops.mesh.primitive_plane_add(size=1200, location=(0, 0, -0.005))
    floor = bpy.context.object
    lights = []
    for name, pos, size in [
        ("Key", (-4, -4, 8), 5),
        ("Rim", (3, 5, 6), 4),
        ("Fill", (5, -3, 3), 3),
        ("Strip", (0, 0, 8), 0.55),
    ]:
        bpy.ops.object.light_add(type="AREA", location=pos)
        obj = bpy.context.object
        obj.name = "D2V / " + name
        obj.data.size = size
        obj.rotation_euler = (-Vector(pos)).to_track_quat("-Z", "Y").to_euler()
        lights.append(obj)
    strip = lights[-1]
    strip.data.shape = "RECTANGLE"
    strip.data.size_y = 5.6
    floors = {
        key: make("Stage / " + key, look[1], 0, 0.39 if key == "tech" else 0.72)
        for key, look in LOOKS.items()
    }
    for name, brightness in (("atelier", 0.34), ("nocturne", 0.025)):
        bsdf = floors[name].node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Emission Color"].default_value = (*LOOKS[name][1], 1)
        bsdf.inputs["Emission Strength"].default_value = brightness
    bpy.ops.object.light_add(type="SUN", location=(-6, -4, 7))
    sunlight = bpy.context.object
    sunlight.name = "D2V / Late sun"
    sunlight.rotation_euler = Vector((6, 4, -7)).to_track_quat("-Z", "Y").to_euler()
    sunlight.data.angle = 0.13
    sunlight.data.color = (1, 0.79, 0.57)
    shutters = []
    for offset, width in ((-5.75, 6), (3.35, 0.31), (6.6, 4.6)):
        angle = math.radians(-28)
        bpy.ops.mesh.primitive_cube_add(
            size=1,
            location=(-6 + offset * math.cos(angle), -4 + offset * math.sin(angle), 7),
        )
        blade = bpy.context.object
        blade.name = "D2V / Flag"
        blade.rotation_euler.z = angle
        blade.scale = (width, 35, 0.02)
        blade.visible_camera = False
        blade.visible_glossy = False
        blade.visible_diffuse = False
        shutters.append(blade)
    return floor, lights, floors, sunlight, shutters


def light(scene, rig_data, style, sweep):
    floor, lights, floors, sunlight, shutters = rig_data
    sunlight.data.energy = 5.2 if style == "atelier" else 0
    for blade in shutters:
        blade.hide_render = style != "atelier"
    world, _, power, tint = LOOKS[style]
    scene.world.color = world
    floor.data.materials.clear()
    floor.data.materials.append(floors[style])
    for obj, strength in zip(lights[:3], power, strict=True):
        obj.data.energy = strength
    lights[0].data.color = tint
    lights[0].data.size = 2.5 if style in ("industrial", "tech") else 5
    lights[1].data.color = (0.60, 0.78, 1) if style == "tech" else (1, 1, 1)
    lights[1].data.shape = "RECTANGLE" if style == "tech" else "SQUARE"
    lights[1].data.size_y = 1 if style == "tech" else 4
    strip = lights[-1]
    strip.animation_data_clear()
    lights[0].location = (-5, -3, 5) if style == "atelier" else (-4, -4, 8)
    lights[0].rotation_euler = (
        (Vector((0, 0, 0.6)) - lights[0].location).to_track_quat("-Z", "Y").to_euler()
    )
    lights[0].data.size = {"atelier": 2.3, "nocturne": 4}.get(
        style, lights[0].data.size
    )
    if style == "nocturne":
        lights[1].data.color = (1, 0.69, 0.41)
        lights[1].data.shape = "RECTANGLE"
        lights[1].data.size_y = 0.5
    strip.data.energy = sweep
    return strip


def animate_strip(strip, t, frame):
    if not strip.data.energy:
        return
    strip.location = (-5 + 10 * t, 2.4, 4.6)
    strip.rotation_euler = (
        (Vector((0, 0, 0.9)) - strip.location).to_track_quat("-Z", "Y").to_euler()
    )
    strip.keyframe_insert("location", frame=frame)
    strip.keyframe_insert("rotation_euler", frame=frame)


def camera(cam, shot, aspect, at, frame):
    data = cam.data
    span = at("width", 7.4) * max(1, aspect)
    data.ortho_scale = span
    data.type = "PERSP" if "lens" in shot else "ORTHO"
    data.sensor_fit = "HORIZONTAL" if data.type == "PERSP" else "AUTO"
    data.sensor_width = 36
    data.lens = at("lens", 60)
    distance = span * data.lens / 36 if data.type == "PERSP" else 24
    data.clip_end = max(1600, distance * 2)
    data.dof.use_dof = "fstop" in shot
    if data.dof.use_dof:
        data.dof.aperture_fstop = shot["fstop"]
        data.dof.focus_distance = max(0.01, distance + at("rack", 0))
        data.keyframe_insert("dof.focus_distance", frame=frame)
    a, e = math.radians(at("yaw", 25)), math.radians(at("pitch", 32))
    direction = Vector(
        (math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))
    )
    right = Vector((math.cos(a), math.sin(a), 0))
    return direction, right, distance, span


def worktop(plane, make):
    """Subtle maple grain in object coordinates on the 1200-unit studio floor."""
    mat = make("Maple bench", (0.4, 0.31, 0.23), 0, 0.55)
    tree = mat.node_tree
    bsdf = tree.nodes.get("Principled BSDF")
    tex = tree.nodes.new("ShaderNodeTexCoord")
    scale = tree.nodes.new("ShaderNodeVectorMath")
    scale.operation = "MULTIPLY"
    scale.inputs[1].default_value = (0.31, 9, 1)
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 1.9
    noise.inputs["Detail"].default_value = 5
    noise.inputs["Distortion"].default_value = 0.23
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].color = (0.265, 0.164, 0.093, 1)
    ramp.color_ramp.elements[1].color = (0.63, 0.46, 0.29, 1)
    for i, node in enumerate([tex, scale, noise, ramp]):
        node.location = (-1200 + 245 * i, 160)
    tree.links.new(tex.outputs["Object"], scale.inputs[0])
    tree.links.new(scale.outputs[0], noise.inputs["Vector"])
    tree.links.new(noise.outputs[0], ramp.inputs[0])
    tree.links.new(ramp.outputs[0], bsdf.inputs["Base Color"])
    plane.data.materials.clear()
    plane.data.materials.append(mat)
