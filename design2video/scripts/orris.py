"""Original portable speaker study. All dimensions are illustrative."""

from itertools import pairwise
from math import cos, pi, radians, sin

import bpy
import cinema


def build(make):
    def solid(name, hexcode, metal=0, rough=0.4):
        return make(name, cinema.linear(hexcode), metal, rough)

    def finish(kind, color):
        return cinema.finish(
            {"type": kind, "color": color, "wrap": kind == "knit"}, make
        )

    bronze = finish("bronze", "#CBA67E")
    enamel = finish("ceramic", "#ECE1CB")
    dial = finish("anodized", "#393731")
    dark = solid("Seal", "#201F1B", 0.1, 0.52)
    brass = solid("Bright cut", "#F4D4A1", 0.92, 0.18)
    brown = finish("leather", "#883918")
    yarn = solid("Stitch", "#E5AB6F", 0, 0.8)
    ember = solid("Ember", "#FF6226", 0.16, 0.25)
    knit = finish("knit", "#998C72")

    def add(name, verts, faces, mat, bevel=0):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(obj)
        mesh.materials.append(mat)
        if bevel:
            mod = obj.modifiers.new("Milled edge", "BEVEL")
            mod.width = bevel
            mod.segments = 5
            mod.harden_normals = True
            obj.modifiers.new("Surface normals", "WEIGHTED_NORMAL")
        return obj

    def slab(name, x, y, z, w, d, h, r, mat, b=0.006):
        pts = []
        for i, (a, c) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            for j in range(25):
                t = (i + j / 24) * pi / 2
                pts.append((a * (w / 2 - r) + r * cos(t), c * (d / 2 - r) + r * sin(t)))
        n = len(pts)
        verts = [(u, v, k * h / 2) for k in (-1, 1) for u, v in pts]
        faces = [list(reversed(range(n))), list(range(n, 2 * n))]
        faces.extend((i, (i + 1) % n, (i + 1) % n + n, i + n) for i in range(n))
        obj = add(name, verts, faces, mat, b)
        obj.location = (x, y, z)
        return obj

    def disc(name, x, y, z, r, h, mat, b=0.005):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=128, radius=r, depth=h, location=(x, y, z)
        )
        obj = bpy.context.object
        obj.name = name
        obj.data.materials.append(mat)
        mod = obj.modifiers.new("Turned edge", "BEVEL")
        mod.width = b
        mod.segments = 5
        obj.modifiers.new("Normals", "WEIGHTED_NORMAL")
        return obj

    slab("Foot", 0, 0, 0.061, 3.75, 1.36, 0.122, 0.57, dark, 0.044)
    slab("Plinth", 0, 0, 0.157, 3.99, 1.58, 0.151, 0.64, bronze, 0.04)
    slab("Lower seam", 0, 0, 0.234, 3.97, 1.56, 0.032, 0.635, dark)
    # Wrap continuous arc-length UVs around the grille, including the corner radii.
    body = slab("Grille", 0, 0, 1.09, 4, 1.6, 1.694, 0.65, knit, 0.038)
    mesh = body.data
    uv = mesh.uv_layers.new(name="Wrap")
    n = len(mesh.vertices) // 2
    length = [0.0]
    for i in range(n):
        length.append(
            length[-1] + (mesh.vertices[i].co - mesh.vertices[(i + 1) % n].co).length
        )
    for i, p in enumerate(list(mesh.polygons)[2:]):
        for loop, t, z in zip(
            p.loop_indices, (i, i + 1, i + 1, i), (0, 0, 1, 1), strict=True
        ):
            uv.data[loop].uv = (length[t] / 1.694, z)
        p.use_smooth = True
    slab("Upper seal", 0, 0, 1.936, 3.97, 1.56, 0.032, 0.635, dark)
    slab("Crown", 0, 0, 2.024, 4, 1.6, 0.16, 0.65, bronze, 0.034)
    slab("Chamfer", 0, 0, 2.103, 3.937, 1.537, 0.011, 0.615, brass, 0.004)
    slab("Deck", 0, 0, 2.108, 3.885, 1.485, 0.025, 0.595, enamel, 0.01)
    for i in range(5):
        h = (0.075, 0.17, 0.31, 0.20, 0.114)[i]
        mark = slab(
            "Waveform",
            -0.104 + i * 0.052,
            -0.813,
            1.086,
            0.028,
            h,
            0.033,
            0.013,
            brass,
            0.006,
        )
        mark.rotation_euler.x = pi / 2
    x = 0.99
    disc("Socket", x, 0, 2.124, 0.422, 0.018, dark)
    disc("Copper sleeve", x, 0, 2.146, 0.396, 0.04, brass)
    disc("Volume", x, 0, 2.274, 0.389, 0.25, dial, 0.024)
    disc("Lathed lip", x, 0, 2.4, 0.354, 0.009, brass, 0.003)
    disc("Cap", x, 0, 2.405, 0.339, 0.01, dial, 0.004)
    for i in range(84):
        t = 2 * pi * i / 84
        obj = slab(
            "Flute",
            x + 0.388 * cos(t),
            0.388 * sin(t),
            2.274,
            0.014,
            0.012,
            0.172,
            0.005,
            dial,
            0.003,
        )
        obj.rotation_euler.z = t
    slab("Pointer", x, -0.255, 2.411, 0.021, 0.114, 0.006, 0.01, ember, 0.002)
    for i in range(21):
        t = radians(-50 + i * 14)
        obj = slab(
            "Graduation",
            x + 0.495 * cos(t),
            0.495 * sin(t),
            2.1215,
            0.058 if i % 5 == 0 else 0.026,
            0.012,
            0.003,
            0.005,
            dark,
            0.001,
        )
        obj.rotation_euler.z = t

    for i, k in enumerate((-1.22, -0.72, -0.22)):
        disc("Keywell", k, 0, 2.122, 0.169, 0.012, dark)
        disc("Key", k, 0, 2.145, 0.157, 0.043, bronze, 0.013)
        if i == 1:
            for j in (-1, 1):
                slab(
                    "Pause",
                    k + j * 0.025,
                    0,
                    2.167,
                    0.021,
                    0.102,
                    0.004,
                    0.008,
                    dark,
                    0.001,
                )
        else:
            slab("Minus", k, 0, 2.167, 0.107, 0.018, 0.004, 0.008, dark, 0.001)
            if i == 2:
                slab("Plus", k, 0, 2.167, 0.018, 0.107, 0.004, 0.008, dark, 0.001)
    for i in range(4):
        disc(
            "Status",
            -0.865 + i * 0.089,
            -0.398,
            2.122,
            0.016,
            0.004,
            ember if i == 0 else dark,
            0.001,
        )

    # Bent leather band with constant thickness, rolled corners and inset saddle stitching.
    path = [(-2.058, 1.416, 0), (-2.058, 2.60, 0)]
    for j in range(1, 41):
        t = j * pi / 80
        path.append((-1.448 - 0.61 * cos(t), 2.60 + 0.61 * sin(t), t))
    for j in range(41):
        t = pi / 2 + j * pi / 80
        path.append((1.448 - 0.61 * cos(t), 2.60 + 0.61 * sin(t), t))
    path.append((2.058, 1.416, pi))
    verts = [
        (u + q * cos(t), 0.15 + v, z - q * sin(t))
        for u, z, t in path
        for q, v in ((-0.039, -0.199), (-0.039, 0.199), (0.039, 0.199), (0.039, -0.199))
    ]
    faces = []
    for j in range(len(path) - 1):
        for i in range(4):
            a = 4 * j + i
            b = 4 * j + (i + 1) % 4
            faces.append((a, b, b + 4, a + 4))
    k = len(verts)
    faces.extend([(0, 3, 2, 1), (k - 4, k - 3, k - 2, k - 1)])
    strap = add(
        "Carry strap", verts, [tuple(reversed(face)) for face in faces], brown, 0.015
    )
    for i, poly in enumerate(strap.data.polygons):
        poly.use_smooth = i % 2 == 1
    # Stitch marks follow the outside leather surface.
    thread_verts = []
    thread_faces = []
    for (a, z, t), (b, h, r) in pairwise(path):
        steps = max(1, round(((b - a) ** 2 + (h - z) ** 2) ** 0.5 / 0.045))
        for j in range(steps):
            f = (j + 0.5) / steps
            angle = t + (r - t) * f
            for y in (-0.012, 0.312):
                k = len(thread_verts)
                for d in (-0.012, 0.012):
                    for q, v in (
                        (0.038, -0.003),
                        (0.038, 0.003),
                        (0.041, 0.003),
                        (0.041, -0.003),
                    ):
                        thread_verts.append(
                            (
                                a + (b - a) * f - q * cos(angle) + d * sin(angle),
                                y + v,
                                z + (h - z) * f + q * sin(angle) + d * cos(angle),
                            )
                        )
                thread_faces.extend(
                    (k + i, k + (i + 1) % 4, k + 4 + (i + 1) % 4, k + 4 + i)
                    for i in range(4)
                )
    add("Thread", thread_verts, thread_faces, yarn)
    # Keep the indicator, dial and knurling on a single mechanical axis.
    knob = bpy.data.objects.new("Knob assembly", None)
    bpy.context.scene.collection.objects.link(knob)
    knob.location = (0.99, 0, 2.274)
    bpy.context.view_layer.update()
    for part in list(bpy.context.scene.objects):
        if part.name.split(".")[0] in {
            "Volume",
            "Flute",
            "Lathed lip",
            "Cap",
            "Pointer",
        }:
            part.parent = knob
            part.matrix_parent_inverse = knob.matrix_world.inverted()
    for sign in (-1, 1):
        for rad, distance, depth, mat in (
            (0.172, 2.015, 0.072, dark),
            (0.118, 2.108, 0.042, bronze),
            (0.074, 2.132, 0.012, brass),
            (0.026, 2.139, 0.005, dark),
        ):
            rivet = disc("Rivet", sign * distance, 0.15, 1.714, rad, depth, mat, 0.004)
            rivet.rotation_euler.y = pi / 2
