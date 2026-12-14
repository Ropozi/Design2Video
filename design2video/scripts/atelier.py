"""Studio environment, woven upholstery shader and KeyShot handoff."""

import math
from pathlib import Path

import bpy


def textile(mat, spec, linear):
    import numpy as np

    tree = mat.node_tree
    bsdf = tree.nodes.get("Principled BSDF")

    def node(kind, x, y):
        n = tree.nodes.new("ShaderNode" + kind)
        n.location = (x, y)
        return n

    link = tree.links.new
    # Periodic over-under yarns, with a twisted fiber profile and subtle slubs.
    size = 512
    y, x = np.mgrid[0:size, 0:size] * 16.0 / size
    x = x + 0.045 * np.sin(y * math.pi * 2 / 4) + 0.018 * np.cos(x * math.pi * 2 / 8)
    y = y + 0.062 * np.sin(x * math.pi / 2)

    def strand(u, v):
        a = u - np.floor(u) - 0.5
        crossing = np.cos(math.pi * (v - 0.5 + np.floor(u)))
        return (
            0.28
            + 0.33 * np.sqrt(np.maximum(0, 1 - (a * 2) ** 2))
            + 0.23 * crossing
            + 0.05 * np.sin(40 * a + v * math.pi * 4)
            + 0.05 * np.cos(2 * math.pi * np.floor(u) * 3 / 16)
        )

    signal = np.maximum(strand(x, y), strand(y, x + 1))
    signal += np.random.default_rng(86).normal(0, 0.029, (size, size))
    pixels = np.ones((size, size, 4), dtype=np.float32)
    pixels[:, :, :3] = np.clip(signal[:, :, None] ** 2, 0.02, 1)
    tex = bpy.data.images.new(
        "Basket weave", width=size, height=size, float_buffer=True
    )
    tex.colorspace_settings.name = "Non-Color"
    tex.pixels.foreach_set(pixels.ravel())
    tex.pack()
    if spec.get("wrap"):
        mat["weave_repeats"] = spec.get("scale", 1) * 5
    coords = node("TexCoord", -1330, 180)
    uv = node("VectorMath", -1110, 180)
    uv.operation = "MULTIPLY"
    repeats = spec.get("scale", 1) * 5
    uv.inputs[1].default_value = (repeats, repeats, repeats)
    link(coords.outputs["UV" if spec.get("wrap") else "Generated"], uv.inputs[0])
    image = node("TexImage", -880, 180)
    image.image = tex
    if not spec.get("wrap"):
        image.projection = "BOX"
        image.projection_blend = 0.24
    link(uv.outputs[0], image.inputs["Vector"])
    ramp = node("ValToRGB", -490, 260)
    for stop, position, factor in zip(
        ramp.color_ramp.elements, (0.12, 0.84), (0.048, 1.66), strict=True
    ):
        stop.position = position
        stop.color = (
            *[min(1, c * factor) for c in linear(spec.get("color", "#AF9D83"))],
            1,
        )
    link(image.outputs[0], ramp.inputs[0])
    link(ramp.outputs[0], bsdf.inputs["Base Color"])
    bump = node("Bump", -410, -150)
    bump.inputs["Strength"].default_value = 0.67
    bump.inputs["Distance"].default_value = 0.008
    link(image.outputs[0], bump.inputs["Height"])
    link(bump.outputs[0], bsdf.inputs["Normal"])
    bsdf.inputs["Sheen Weight"].default_value = 0.16
    return mat


def environment(scene, settings):
    if not settings:
        return
    path = settings["path"]
    if path.startswith("builtin:"):
        path = (
            Path(bpy.utils.system_resource("DATAFILES"))
            / "studiolights"
            / "world"
            / (path[8:] + ".exr")
        )
    if not Path(path).is_file():
        raise ValueError(f"HDRI not found: {path}")
    world = scene.world
    if not world.node_tree:
        world.use_nodes = True
    tree = world.node_tree
    tree.nodes.clear()

    def node(name, x):
        n = tree.nodes.new("ShaderNode" + name)
        n.location = (x, 0)
        return n

    tex = node("TexCoord", -950)
    mapper = node("Mapping", -720)
    mapper.inputs["Rotation"].default_value[2] = math.radians(
        settings.get("rotation", 0)
    )
    env = node("TexEnvironment", -440)
    env.image = bpy.data.images.load(str(path), check_existing=True)
    background = node("Background", -80)
    background.inputs["Strength"].default_value = settings.get("strength", 0.25)
    output = node("OutputWorld", 230)
    tree.links.new(tex.outputs["Generated"], mapper.inputs["Vector"])
    tree.links.new(mapper.outputs[0], env.inputs["Vector"])
    tree.links.new(env.outputs[0], background.inputs["Color"])
    tree.links.new(background.outputs[0], output.inputs[0])


def handoff(out):
    # Export evaluated geometry with UVs and a diffuse proxy for node-based materials.
    for mat in bpy.data.materials:
        if not mat.node_tree:
            continue
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if not bsdf:
            continue
        color = tuple(bsdf.inputs["Base Color"].default_value)
        if mat.get("weave_repeats"):
            import numpy as np

            image = next(
                node for node in mat.node_tree.nodes if node.type == "TEX_IMAGE"
            )
            old = image.image
            array = np.zeros(old.size[0] * old.size[1] * 4, dtype=np.float32)
            old.pixels.foreach_get(array)
            pixels = array.reshape(-1, 4)
            pixels[:, :3] = np.array(color[:3]) * (
                0.048 + np.clip((pixels[:, :3] - 0.12) / 0.72, 0, 1) * 1.612
            )
            new = bpy.data.images.new(
                "Weave albedo", width=old.size[0], height=old.size[1], float_buffer=True
            )
            new.pixels.foreach_set(pixels.ravel())
            color = (1, 1, 1, 1)
            new.filepath_raw = str(out / "weave.png")
            new.file_format = "PNG"
            new.save()
            image.image = bpy.data.images.load(str(out / "weave.png"))
            mat.node_tree.links.new(image.outputs["Color"], bsdf.inputs["Base Color"])
            for edge in list(image.inputs["Vector"].links):
                mat.node_tree.links.remove(edge)
            for obj in bpy.context.scene.objects:
                if obj.type == "MESH" and obj.active_material == mat:
                    for loop in obj.data.uv_layers.active.data:
                        loop.uv *= mat["weave_repeats"]
        elif mat.name.startswith("D2V / "):
            for edge in list(bsdf.inputs["Base Color"].links):
                mat.node_tree.links.remove(edge)
        bsdf.inputs["Base Color"].default_value = color
        mat.diffuse_color = color
        mat.name = mat.name.replace(" / ", "_")
        for socket in ("Normal", "Roughness"):
            for edge in list(bsdf.inputs[socket].links):
                mat.node_tree.links.remove(edge)
    bpy.ops.export_scene.fbx(
        filepath=str(out / "product.fbx"),
        object_types={"MESH", "EMPTY"},
        path_mode="COPY",
        embed_textures=True,
        use_mesh_modifiers=True,
        bake_anim=False,
        add_leaf_bones=False,
    )
    bpy.ops.wm.obj_export(
        filepath=str(out / "product.obj"),
        export_materials=True,
        export_uv=True,
        export_normals=True,
        export_pbr_extensions=True,
        forward_axis="NEGATIVE_Z",
        up_axis="Y",
    )
