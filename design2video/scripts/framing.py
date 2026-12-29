"""Sample projected object extents and test focus visibility inside Blender."""

import math
from itertools import product

import bpy
from mathutils import Vector


def visible(scene, obj, direction):
    graph = bpy.context.evaluated_depsgraph_get()
    points = [Vector(p) for p in obj.bound_box]
    center = sum(points, Vector()) / 8
    # Probe the center and eight inset corners, not just one ray through a cavity.
    hits = 0
    for local in [center] + [center.lerp(p, 0.68) for p in points]:
        origin = obj.matrix_world @ local + direction * 24
        hit = scene.ray_cast(graph, origin, -direction, distance=48)
        # A light flag can cast shadows without obscuring the camera.
        for _ in range(12):
            if not hit[0] or (hit[4].visible_camera and not hit[4].hide_render):
                break
            hit = scene.ray_cast(
                graph, hit[1] - direction * 0.0001, -direction, distance=48
            )
        if hit[0] and hit[4] == obj:
            hits += 1
    return hits


def measure(scene, objects, shot):
    target = shot["framing"].get("part")
    targets = shot["framing"].get("targets")
    meshes = (
        [objects[n] for n in targets]
        if targets
        else (
            [objects[target]]
            if target
            else [o for o in objects.values() if o.type == "MESH" and not o.hide_render]
        )
    )
    camera = scene.camera
    r = scene.render
    matrix = (
        camera.calc_matrix_camera(
            bpy.context.evaluated_depsgraph_get(), x=r.resolution_x, y=r.resolution_y
        )
        @ camera.matrix_world.normalized().inverted()
    )
    xy = []
    for obj in meshes:
        for corner in obj.bound_box:
            clip = matrix @ (obj.matrix_world @ Vector(corner)).to_4d()
            if clip.w <= 0:
                return {"frame": scene.frame_current, "issues": ["behind_camera"]}
            xy.append(((1 + clip.x / clip.w) * 0.5, (1 - clip.y / clip.w) * 0.5))
    xs, ys = zip(*xy, strict=True)
    l, t, b, h = min(xs), min(ys), max(xs), max(ys)
    issues = []
    if min(l, t, 1 - b, 1 - h) < 0.025:
        issues.append("crop")
    if (
        shot.get("label")
        and not shot.get("clean")
        and l < 0.315
        and h > 0.32
        and t < 0.62
    ):
        issues.append("title_overlap")
    if any(e["type"] == "subtitle" for e in shot.get("overlays", [])) and h > 0.86:
        issues.append("subtitle_overlap")
    report = {
        "frame": scene.frame_current,
        "box": [round(v, 4) for v in (l, t, b, h)],
        "issues": issues,
    }
    if targets and any(o.hide_render for o in meshes):
        issues.append("target_hidden")
    if target:
        direction = camera.matrix_world.to_quaternion() @ Vector((0, 0, 1))
        probes = [objects[target]]
        if targets:
            probes = sorted(meshes, key=lambda m: m.dimensions.length, reverse=True)[:5]
        hits = {obj.name: visible(scene, obj, direction) for obj in probes}
        report["target_hits"] = hits
        count = max(hits.values())
        report["hits"] = count
        if count == 0:
            issues.append("focus_hidden")
            candidates = []
            for yaw, pitch in product((0, 45, -45, 90, -90, 180), (35, 67)):
                a, e = math.radians(yaw), math.radians(pitch)
                v = Vector(
                    (math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))
                )
                candidates.append((visible(scene, objects[target], v), yaw, pitch))
            hits, yaw, pitch = max(candidates, key=lambda c: c[0])
            if hits:
                report["alternative"] = [yaw, pitch]
    return report
