"""Blender worker. Run via d2v.py, with a normalized job after --."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assembly
import atelier
import cinema
import finishes
import framing
import interior
import keyframes
import product
import rhino_bridge
import sections
import semantics

job = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf8"))
out = Path(job["out"])
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def material(name, color, metal=0.0, rough=0.35):
    mat = bpy.data.materials.new(name)
    if not mat.node_tree:
        mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    return mat


def demo():
    shell = material("Chalk", (0.79, 0.765, 0.70), 0.12)
    black = material("Basalt", (0.024, 0.029, 0.033), 0.4, 0.29)
    rubber = material("Silicone", (0.013, 0.015, 0.017), 0, 0.65)
    orange = material("Vermilion", (1, 0.105, 0.009), 0.2)
    steel = material("Aluminium", (0.42, 0.44, 0.46), 0.88, 0.26)
    pcb = material("Slate PCB", (0.024, 0.081, 0.076), 0.24)
    groups = {}

    def part(group, name, loc, size, mat, bevel=0.02, angle=0):
        if group not in groups:
            root = bpy.data.objects.new(group, None)
            scene.collection.objects.link(root)
            groups[group] = root
        if len(size) == 2:
            bpy.ops.mesh.primitive_cylinder_add(
                vertices=96, radius=size[0], depth=size[1], location=loc
            )
        else:
            bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
        obj = bpy.context.object
        obj.name = name
        if len(size) == 3:
            obj.scale = size
            bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        obj.rotation_euler.z = angle
        obj.parent = groups[group]
        obj.data.materials.append(mat)
        if bevel:
            mod = obj.modifiers.new("Edge radius", "BEVEL")
            mod.width, mod.segments = bevel, 6
            obj.modifiers.new("Normals", "WEIGHTED_NORMAL")
        return obj

    part("Base", "Grip", (0, 0, 0.055), (3.68, 2.43, 0.11), rubber, 0.05)
    part("Base", "Tray", (0, 0, 0.21), (4, 2.72, 0.23), black, 0.105)
    part("Circuit", "Board", (0, 0, 0.35), (3.59, 2.34, 0.045), pcb)
    for x in (-1.63, 1.63):
        for y in (-1, 1):
            part("Circuit", "Mount", (x, y, 0.39), (0.073, 0.034), steel, 0.01)
    for i in range(7):
        part(
            "Circuit",
            "IC",
            (1.12, -0.8 + i * 0.25, 0.42),
            (0.44, 0.135, 0.086),
            black,
            0.01,
        )
    part("Circuit", "Encoder", (-0.58, 0, 0.49), (0.32, 0.24), steel)
    part("Body", "Housing", (0, 0, 0.695), (4, 2.72, 0.64), shell, 0.215)
    part("Body", "Seat", (-0.58, 0, 1.02), (1.065, 0.028), rubber, 0.01)
    part("Dial", "Index ring", (-0.58, 0, 1.066), (0.978, 0.062), orange)
    part("Dial", "Wheel", (-0.58, 0, 1.37), (0.969, 0.57), black, 0.065)
    part("Dial", "Cap", (-0.58, 0, 1.654), (0.864, 0.022), rubber, 0.01)
    for i in range(96):
        a = i * math.tau / 96
        part(
            "Dial",
            "Knurl",
            (-0.58 + 0.969 * math.cos(a), 0.969 * math.sin(a), 1.37),
            (0.024, 0.026, 0.398),
            black,
            0.009,
            a,
        )
    part("Dial", "Pointer", (-0.58, 0.706, 1.667), (0.046, 0.245, 0.009), orange, 0.004)
    for i in range(9):
        a = math.radians(-30 + i * 30)
        part(
            "Body",
            "Scale",
            (-0.58 + 1.126 * math.cos(a), 1.126 * math.sin(a), 1.016),
            (0.082, 0.019, 0.004),
            black,
            0,
            a,
        )
    for i in range(5):
        for j in range(10):
            part(
                "Body",
                "Port",
                (0.79 + j * 0.088, 0.57 + i * 0.088, 1.016),
                (0.022, 0.004),
                rubber,
                0,
            )
    for i, mat in enumerate((orange, black)):
        y = -0.746 + i * 0.535
        part("Body", "Inset", (1.19, y, 1.02), (0.873, 0.442, 0.064), rubber, 0.03)
        part("Body", "Key", (1.19, y, 1.075), (0.822, 0.385, 0.12), mat, 0.056)
    part("Body", "Indicator", (1.535, 0.215, 1.02), (0.052, 0.015), orange, 0.007)


def import_model():
    path = job["model"]
    source = {}
    if path == "demo":
        demo()
    elif path == "orris":
        import orris

        orris.build(material)
    elif Path(path).suffix.lower() == ".3dm":
        source = rhino_bridge.import_scene(
            out,
            bpy,
            scene,
            material,
            preview=job.get("web_preview", False) and job["mode"] == "inspect",
        )
    elif Path(path).suffix.lower() == ".obj":
        bpy.ops.wm.obj_import(filepath=path)
    else:
        bpy.ops.import_scene.gltf(filepath=path)
    for obj in list(scene.objects):
        obj.animation_data_clear()
        if obj.type in {"CAMERA", "LIGHT"}:
            bpy.data.objects.remove(obj, do_unlink=True)
    bpy.context.view_layer.update()
    points = [
        obj.matrix_world @ Vector(v)
        for obj in scene.objects
        if obj.type == "MESH" and not obj.hide_render
        for v in obj.bound_box
    ]
    if not points:
        raise ValueError("No visible mesh in model")
    lo, hi = [Vector([fn(p[i] for p in points) for i in range(3)]) for fn in (min, max)]
    size = max(hi - lo)
    if size <= 0:
        raise ValueError("Model has zero extent")
    root = bpy.data.objects.new("D2V origin", None)
    roots = [obj for obj in scene.objects if obj.parent is None]
    scene.collection.objects.link(root)
    for obj in roots:
        obj.parent = root
    root.scale = (4 / size,) * 3
    root.location = Vector((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z)) * (4 / size)
    bpy.context.view_layer.update()
    parts = source.pop("parts", [])
    if not parts:
        parts = [{"object": o.name} for o in scene.objects if o.type == "MESH"]
    bounds = {}
    for part in parts:
        obj = scene.objects[part["object"]]
        corners = [obj.matrix_world @ Vector(v) for v in obj.bound_box]
        box = [[fn(v[i] for v in corners) for i in range(3)] for fn in (min, max)]
        bounds[obj.name] = box
        part["bounds"] = box
    groups = semantics.inventory(parts, job.get("roles", {}))
    inferred = finishes.assign(parts, job.get("auto_materials", "off"))
    cinema.apply_finishes(scene, inferred, groups, bounds, semantics.resolve, material)
    for selector, hexcode in job.get("palette", {}).items():
        rgb = bytes.fromhex(hexcode[1:])
        color = [
            (c / 255 / 12.92 if c <= 10 else ((c / 255 + 0.055) / 1.055) ** 2.4)
            for c in rgb
        ]
        paint = material("D2V " + hexcode, color)
        for key in semantics.resolve(selector, groups, bounds):
            obj = scene.objects[key]
            if obj.data.users > 1:
                obj.data = obj.data.copy()
            obj.data.materials.clear()
            obj.data.materials.append(paint)
    cinema.apply_finishes(
        scene, job.get("materials", {}), groups, bounds, semantics.resolve, material
    )
    info = {
        **source,
        "parts": parts,
        "selectors": groups,
        "dimensions": list(hi - lo),
        "objects": [o.name for o in scene.objects if o != root],
    }
    if (
        job.get("web_preview")
        or job.get("product")
        or job["mode"] == "inspect"
        or any("assembly" in s or s.get("tracks") for s in job["shots"])
    ):
        assembly.record({o.name: o for o in scene.objects if o != root}, info)
    (out / "model.json").write_text(
        json.dumps(info, ensure_ascii=False, indent=2), encoding="utf8"
    )
    return (
        (hi.z - lo.z) * 2 / size,
        {o.name: o for o in scene.objects if o != root},
        groups,
        bounds,
    )


def studio():
    scene.render.engine = "CYCLES"
    scene.cycles.samples = job["samples"]
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 4
    if job.get("device", "AUTO") != "CPU":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for backend in ("OPTIX", "CUDA", "METAL", "HIP", "ONEAPI"):
            try:
                prefs.compute_device_type = backend
                prefs.refresh_devices()
            except (TypeError, RuntimeError):
                continue
            if any(d.type == backend for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == backend
                scene.cycles.device = "GPU"
                if backend == "OPTIX":
                    scene.cycles.denoiser = "OPTIX"
                break
    r = scene.render
    r.resolution_x, r.resolution_y = job["size"]
    r.resolution_percentage = 100
    r.fps = job["fps"]
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.compression = 12
    r.use_persistent_data = True
    rig = None if job.get("space") else cinema.rig(scene, material)
    bpy.ops.object.camera_add()
    cam = scene.camera = bpy.context.object
    cam.data.type = "ORTHO"
    return cam, rig


height, objects, groups, bounds = import_model()
if job.get("web_preview") and job["mode"] == "inspect":
    # A disposable export scene. Bake object names into extras because GLTFLoader
    # can sanitize names. Preserve the normalized hierarchy and the original file.
    for obj in objects.values():
        if obj.type == "MESH":
            obj["studioPart"] = obj.name
    for mat in bpy.data.materials:
        if not mat.node_tree:
            continue
        shader = mat.node_tree.nodes.get("Principled BSDF")
        if shader:
            for name in ("Base Color", "Normal", "Roughness"):
                socket = shader.inputs[name]
                for link in list(socket.links):
                    if link.from_node.type != "TEX_IMAGE":
                        mat.node_tree.links.remove(link)
    bpy.ops.export_scene.gltf(
        filepath=str(out / "preview.glb"),
        export_format="GLB",
        export_extras=True,
        export_apply=True,
        export_animations=False,
        export_yup=True,
    )
if job["mode"] == "handoff":
    atelier.handoff(out)
    sys.exit(0)
if job["mode"] == "inspect":
    sys.exit(0)
for name in job.get("sceneState", {}).get("hidden", []):
    if name not in objects or objects[name].type != "MESH":
        raise ValueError("隐藏零件与模型不匹配")
    objects[name].hide_render = True
if job.get("product"):
    product.check_render(
        job, json.loads((out / "model.json").read_text(encoding="utf8"))
    )
initial_visibility = {n: o.hide_render for n, o in objects.items() if o.type == "MESH"}
cam, rig = studio()
room = None
if job.get("space"):
    scene.world = bpy.data.worlds.new("Window light")
    scene.world.color = (0.095, 0.105, 0.13)
    info = json.loads((out / "model.json").read_text(encoding="utf8"))
    room = interior.Room(scene, job, info, material)
    (out / "space.json").write_text(json.dumps(room.info, indent=2), encoding="utf8")
atelier.environment(scene, job.get("hdri"))
aspect = scene.render.resolution_x / scene.render.resolution_y
for shot in job["shots"]:
    allowed = set(shot["visibleParts"]) if "visibleParts" in shot else None
    if allowed is not None and not allowed <= initial_visibility.keys():
        raise ValueError("状态零件不存在")
    for name, hidden in initial_visibility.items():
        objects[name].hide_render = hidden or (
            allowed is not None and name not in allowed
        )
    originals = {}
    for selector in shot.get("materials", {}):
        for name in semantics.resolve(selector, groups, bounds):
            if name not in originals:
                originals[name] = objects[name].data
                objects[name].data = originals[name].copy()
    cinema.apply_finishes(
        scene, shot.get("materials", {}), groups, bounds, semantics.resolve, material
    )
    strip = (
        None
        if room
        else cinema.light(
            scene,
            rig,
            shot.get("style", job.get("style", "classic")),
            shot.get("sweep", 0),
        )
    )
    if rig:
        # Hide the ground throughout views crossing the horizon. Otherwise
        # cameras below the product would render the underside of the stage.
        rig[0].hide_render = min(shot.get("pitch", [32])) <= 0
    if shot.get("worktop") and rig:
        cinema.worktop(rig[0], material)
    scene.frame_start, scene.frame_end = 1, shot["frames"]
    bpy.context.view_layer.update()
    cut = (
        sections.Cut(
            scene, shot["section"], objects, groups, bounds, job["model"], material
        )
        if "section" in shot
        else None
    )
    lineup = (
        sections.Lineup(scene, shot["lineup"], objects, groups, bounds, material)
        if "lineup" in shot
        else None
    )
    folder = out / shot["id"]
    folder.mkdir(exist_ok=True)
    motion = (
        assembly.Rig(
            scene,
            objects,
            shot["assembly"],
            product.scoped_info(
                json.loads((out / "model.json").read_text(encoding="utf8")), allowed
            )
            if allowed is not None
            else json.loads((out / "model.json").read_text(encoding="utf8")),
        )
        if "assembly" in shot
        else None
    )
    if shot.get("tracks"):
        motion = keyframes.TrackRig(
            scene,
            objects,
            shot["tracks"],
            json.loads((out / "model.json").read_text(encoding="utf8")),
        )
    scene.render.use_motion_blur = bool(
        "assembly" in shot
        and shot["assembly"]["version"] == 2
        and shot["assembly"].get("blur")
    )
    if scene.render.use_motion_blur:
        scene.render.motion_blur_shutter = 0.22
    offsets = {}
    aim = (
        semantics.center(shot["focus"], groups, bounds)
        if "focus" in shot
        else shot.get("target", [0, 0, height])
    )
    for name, delta in semantics.movements(
        shot.get("parts", {}), groups, objects
    ).items():
        obj = objects[name]
        parent = (
            obj.parent.matrix_world @ obj.matrix_parent_inverse if obj.parent else None
        )
        local = parent.to_3x3().inverted() @ Vector(delta) if parent else Vector(delta)
        offsets[obj] = (obj.location.copy(), local)
    turns = {}
    for name, spec in shot.get("spin", {}).items():
        if name not in objects:
            raise ValueError(f"Unknown pivot {name}")
        obj = objects[name]
        mode = obj.rotation_mode
        if mode in ("QUATERNION", "AXIS_ANGLE"):
            obj.rotation_mode = "XYZ"
        turns[obj] = (
            obj.delta_rotation_euler.copy(),
            "xyz".index(spec["axis"]),
            spec["degrees"],
            mode,
        )
    for frame in range(1, scene.frame_end + 1):
        t = (frame - 1) / max(1, scene.frame_end - 1)
        if shot.get("ease") == "cinematic":
            t = t * t * t * (t * (6 * t - 15) + 10)
        elif shot.get("ease") != "linear":
            t = t * t * (3 - 2 * t)

        def at(key, default, shot=shot, t=t):
            start, end = shot.get(key, [default, default])
            return start + (end - start) * t

        if room:
            room.animate(at, frame)
        else:
            cinema.animate_strip(strip, t, frame)
        direction, right, distance, span = cinema.camera(cam, shot, aspect, at, frame)
        if motion:
            motion.key(frame, scene.frame_end)
        if cut:
            cut.key(frame, t)
        if lineup:
            lineup.key(frame, right)
        cam.rotation_euler = (-direction).to_track_quat("-Z", "Y").to_euler()
        target = Vector(aim)
        target.z += at("lift", 0)
        cam.location = (
            target
            + direction * distance
            + right * (at("slide", 0) - shot.get("shift", 0) * span)
        )
        cam.keyframe_insert("location", frame=frame)
        cam.keyframe_insert("rotation_euler", frame=frame)
        cam.data.keyframe_insert("ortho_scale", frame=frame)
        cam.data.keyframe_insert("lens", frame=frame)
        for obj, (base, axis, (start, end), _) in turns.items():
            obj.delta_rotation_euler[axis] = base[axis] + math.radians(
                start + (end - start) * t
            )
            obj.keyframe_insert("delta_rotation_euler", frame=frame)
        for obj, (base, delta) in offsets.items():
            obj.location = base + delta * at("spread", 0)
            obj.keyframe_insert("location", frame=frame)
    if "assembly" in shot:
        motion.verify(scene, folder)
    scene.render.filepath = str(folder / "f_")
    scene.frame_set(1)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(folder / "scene.blend"), compress=True)
    if job["mode"] == "poster":
        scene.frame_set(job["frame"])
        scene.render.filepath = str(folder / "clean.png")
        bpy.ops.render.render(write_still=True)
    elif job["mode"] == "board":
        checks = []
        for frame in sorted({1, (scene.frame_end + 1) // 2, scene.frame_end}):
            scene.frame_set(frame)
            if job.get("audit") and shot.get("framing"):
                checks.append(framing.measure(scene, objects, shot))
            scene.render.filepath = str(folder / f"f_{frame:04}.png")
            bpy.ops.render.render(write_still=True)
        if checks:
            (folder / "checks.json").write_text(
                json.dumps(checks, indent=2), encoding="utf8"
            )
    else:
        result = bpy.ops.render.render(animation=True)
        if "FINISHED" not in result:
            raise RuntimeError(f"Interrupted shot {shot['id']}")
        # Keep completed takes reusable even if a later shot is interrupted.
        if "stamps" in job:
            pending = folder / "complete.tmp"
            pending.write_text(
                json.dumps(job["stamps"][shot["id"]], ensure_ascii=False),
                encoding="utf8",
            )
            pending.replace(folder / "complete.json")
    if motion:
        motion.close()
    if cut:
        cut.close()
    if lineup:
        lineup.close()
    if room:
        room.reset()
    for item in [cam, cam.data, *offsets, *turns]:
        item.animation_data_clear()
    for obj, (base, _, _, mode) in turns.items():
        obj.delta_rotation_euler = base
        obj.rotation_mode = mode
    for obj, (base, _) in offsets.items():
        obj.location = base
    for name, mesh in originals.items():
        temporary = objects[name].data
        objects[name].data = mesh
        bpy.data.meshes.remove(temporary)
    bpy.context.view_layer.update()
