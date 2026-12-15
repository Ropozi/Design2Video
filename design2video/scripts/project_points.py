"""Run in background Blender to project animated assembly bounds into each camera."""

import json
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector


def meshes(scene, target, groups):
    names = [target] if target in scene.objects else groups.get(target, [])
    result = set()
    for name in names:
        obj = scene.objects.get(name)
        if obj is None:
            raise ValueError(f"Missing object {name}")
        if obj.type == "MESH":
            result.add(obj)
        else:
            result.update(o for o in obj.children_recursive if o.type == "MESH")
    if not result:
        raise ValueError(f"Unknown or empty anchor: {target}")
    return result


def project(folder, request, groups):
    bpy.ops.wm.open_mainfile(filepath=str(folder / "scene.blend"), use_scripts=False)
    scene = bpy.context.scene
    targets = {key: meshes(scene, key, groups) for key in request["targets"]}
    result = {}
    for i in request["frames"]:
        scene.frame_set(i)
        frame = {}
        for key, items in targets.items():
            corners = [o.matrix_world @ Vector(v) for o in items for v in o.bound_box]
            lo, hi = [
                Vector([fn(v[j] for v in corners) for j in range(3)])
                for fn in (min, max)
            ]
            # Store an affine camera-space map of the world-axis-aligned box.
            # Perspective division runs in host Python for editable anchors.
            camera = scene.camera
            inv = camera.matrix_world.normalized().inverted()
            r = scene.render
            matrix = (
                camera.calc_matrix_camera(
                    bpy.context.evaluated_depsgraph_get(),
                    x=r.resolution_x,
                    y=r.resolution_y,
                    scale_x=r.pixel_aspect_x,
                    scale_y=r.pixel_aspect_y,
                )
                @ inv
            )
            basis = [matrix @ Vector((*lo, 1))]
            for axis in range(3):
                offset = Vector((0, 0, 0, 0))
                offset[axis] = hi[axis] - lo[axis]
                basis.append(matrix @ offset)
            # Cross-check against Blender's own coordinate conversion.
            reference = world_to_camera_view(scene, camera, lo)
            p = basis[0]
            if (
                reference.z > 0
                and abs(p.w) > 0.01
                and max(abs((p[j] / p.w + 1) / 2 - reference[j]) for j in (0, 1))
                > 0.001
            ):
                raise ValueError(f"Camera projection mismatch: {key} frame {i}")
            frame[key] = {
                "basis": [list(v) for v in basis],
                "low_z": lo.z,
                "span": list(hi - lo),
            }
        result[str(i)] = frame
    (folder / "projection.json").write_text(
        json.dumps({"request": request, "data": result}, ensure_ascii=False),
        encoding="utf8",
    )


root = Path(sys.argv[sys.argv.index("--") + 1])
tasks = json.loads((root / "projections.json").read_text(encoding="utf8"))
for shot_id, request in tasks.items():
    project(root / shot_id, request, request["groups"])
