"""Open-front interior sets. Model coordinates are untouched. Set geometry is in metres."""

import math
import random
from math import cos, pi, sin

import bpy
import cinema
import spatial
from mathutils import Vector


class Room:
    def __init__(self, scene, job, info, make):
        self.scene = scene
        self.spec = job["space"]
        self.info = spatial.layout(self.spec, info)
        self.k = self.info["units_per_m"]
        self.b = self.info["back_m"]
        self.floor = -self.info["support_height_m"]
        self.x = self.info["window_x_m"]
        self.small = self.spec["set"] == "listening"
        self.rng = random.Random(307)
        self.group = bpy.data.collections.new("D2V | Interior")
        scene.collection.children.link(self.group)
        self.mat = lambda name, col, rough=0.62, metal=0: make(
            name, cinema.linear(col), metal, rough
        )
        self.paint = self.mat("Limewash", "#D1C4AA")
        self.bone = self.mat("Porcelain", "#F5ECD7", 0.32)
        self.ink = self.mat("Charcoal", "#262D28")
        self.olive = self.mat("Moss", "#616A4E")
        self.rust = self.mat("Oxide", "#AF4C27")
        self.paper = self.mat("Parchment", "#F7E7C9")
        self.brass = self.mat("Aged brass", "#C5A375", 0.32, 0.8)
        self.wood = cinema.finish({"type": "walnut", "color": "#855437"}, make)
        self.oak = cinema.finish({"type": "oak", "color": "#C69C73"}, make)
        self.felt = cinema.finish({"type": "linen", "color": "#B9A187"}, make)
        self.bounds = {p["object"]: p["bounds"] for p in info["parts"]}
        for key in ("surface", "rest"):
            if key in self.spec and self.spec[key] not in self.bounds:
                raise ValueError(
                    f"Unknown {key} mesh. Use an exact mesh name from model.json"
                )
        self.chest = None
        self.architecture(make)
        self.furnish()
        self.lighting()
        scene.render.use_persistent_data = True

    def finish(self, obj, name, mat, bevel=0):
        obj.name = "Set / " + name
        if mat:
            obj.data.materials.append(mat)
        if bevel:
            mod = obj.modifiers.new("Radius", "BEVEL")
            mod.width = self.k * bevel
            mod.segments = 3
            obj.modifiers.new("Weighted", "WEIGHTED_NORMAL")
        for group in list(obj.users_collection):
            group.objects.unlink(obj)
        self.group.objects.link(obj)
        return obj

    def loc(self, p):
        return Vector(p) * self.k

    def box(self, name, pos, size, mat, bevel=0.001, angle=0):
        bpy.ops.mesh.primitive_cube_add(size=1, location=self.loc(pos))
        obj = bpy.context.object
        obj.scale = self.loc(size)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        obj.rotation_euler.z = angle
        return self.finish(obj, name, mat, bevel)

    def rod(self, name, a, b, r, mat, r2=None):
        v = Vector(b) - Vector(a)
        bpy.ops.mesh.primitive_cone_add(
            vertices=40,
            radius1=r * self.k,
            radius2=(r if r2 is None else r2) * self.k,
            depth=v.length * self.k,
            location=self.loc((Vector(a) + Vector(b)) / 2),
        )
        obj = bpy.context.object
        obj.rotation_euler = v.to_track_quat("Z", "Y").to_euler()
        for p in obj.data.polygons:
            p.use_smooth = len(p.vertices) == 4
        return self.finish(obj, name, mat, min(0.001, r * 0.14))

    def ball(self, name, pos, size, mat, angle=0):
        bpy.ops.mesh.primitive_uv_sphere_add(
            segments=36, ring_count=20, location=self.loc(pos)
        )
        obj = bpy.context.object
        obj.scale = self.loc(size)
        obj.rotation_euler.z = angle
        for p in obj.data.polygons:
            p.use_smooth = True
        return self.finish(obj, name, mat)

    def architecture(self, make):
        b, x, f = self.b, self.x, self.floor
        B = self.box
        B("Plaster", (0, b + 0.06, f + 2), (14, 0.12, 4.5), self.paint)
        B("Skirting", (0, b - 0.01, f + 0.044), (14, 0.025, 0.088), self.bone, 0.004)
        B("Subfloor", (0, 0, f - 0.032), (14, 14, 0.04), self.ink, 0)
        woods = [
            cinema.finish({"type": "oak", "color": c}, make)
            for c in ("#B7916D", "#AA8264", "#B48C69")
        ]
        for i in range(36):
            B(
                "Oak plank",
                (0, b - i * 0.192, f - 0.006),
                (13, 0.191, 0.012),
                self.rng.choice(woods),
                0.0009,
            )
        # A real opening shapes the sunlight and casts the mullions into the room.
        B("Window wall", (x, b - 2.8, f + 0.2), (0.16, 6, 0.4), self.paint)
        B("Lintel", (x, b - 2.8, f + 3.33), (0.16, 6, 1.48), self.paint)
        B("Reveal", (x, b - 0.19, f + 1.5), (0.16, 0.38, 2.25), self.paint)
        B("Return", (x, b - 4.5, f + 1.5), (0.16, 3.5, 2.25), self.paint)
        B("Sill", (x + 0.025, b - 1.57, f + 0.425), (0.27, 2.4, 0.05), self.oak, 0.004)
        for i in range(4):
            B(
                "Mullion",
                (x, b - 0.4 - i * 0.78, f + 1.5),
                (0.095, 0.044, 2.18),
                self.bone,
            )
        for z in (0.47, 1.84, 2.56):
            B("Crossbar", (x, b - 1.57, f + z), (0.088, 2.38, 0.048), self.bone)
        sky = self.mat("Exterior", "#F8FAF8")
        bsdf = sky.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Emission Color"].default_value = (0.82, 0.94, 1, 1)
        bsdf.inputs["Emission Strength"].default_value = 3
        self.sky = bsdf.inputs["Emission Strength"]
        bg = B("Daylight", (x - 1, b - 1.6, f + 1.4), (0.01, 12, 6), sky, 0)
        bg.visible_shadow = bg.visible_diffuse = False
        bg.data.materials[0].cycles.emission_sampling = "NONE"
        for i in range(13):
            B(
                "Blind",
                (x + 0.04, b - 1.58, f + 2.54 - 0.028 * i),
                (0.055, 2.32, 0.006),
                self.oak,
                0.001,
            ).rotation_euler.y = -0.24
        if not self.small:
            B("Rug", (0, -0.64, -0.002), (2.76, 2.34, 0.004), self.felt, 0.0015)
            for j in range(3):
                B(
                    "Selvedge",
                    (1.28 - j * 0.023, -0.64, 0.0006),
                    (0.008, 2.32, 0.001),
                    self.rust,
                    0,
                )
        self.art()

    def art(self):
        b = self.b
        x, z = (0.115, 0.71) if self.small else (0.25, 1.82)
        w, h = (0.54, 0.605) if self.small else (0.78, 0.84)
        self.box("Floating frame", (x, b - 0.028, z), (w, 0.053, h), self.wood, 0.005)
        self.box(
            "Mat board", (x, b - 0.057, z), (w - 0.032, 0.008, h - 0.032), self.paper
        )

        # Cut-paper landscape on the wall, parallel to XZ.
        def disk(name, u, v, r, color, depth):
            spot = self.rod(
                name, (u, b - depth, v), (u, b - depth - 0.0015, v), r, color
            )
            return spot

        disk("Setting sun", x + 0.11 * w, z + 0.146 * h, w * 0.147, self.rust, 0.064)
        for i, (color, base) in enumerate(((self.olive, -0.015), (self.ink, -0.14))):
            points = [(x - 0.38 * w, b - 0.067 - i * 0.003, z - 0.374 * h)]
            for j in range(49):
                u = j / 48
                v = (
                    base
                    + (0.085 if not i else -0.075) * cos((u + 0.15) * pi * 1.3)
                    + 0.025 * sin(u * pi * 2)
                )
                points.append(
                    (x + (u - 0.5) * w * 0.76, b - 0.067 - i * 0.003, z + h * v)
                )
            points.append((x + 0.38 * w, b - 0.067 - i * 0.003, z - 0.374 * h))
            mesh = bpy.data.meshes.new("Print")
            mesh.from_pydata(
                [self.loc(p) for p in points], [], [list(reversed(range(len(points))))]
            )
            obj = bpy.data.objects.new("Gouache", mesh)
            self.finish(obj, "Gouache", color)

    def books(self, x, y, z, scale=1):
        for i, mat in enumerate((self.olive, self.paper, self.rust)):
            w, d, h = (
                (0.29 - 0.022 * i) * scale,
                (0.21 - 0.009 * i) * scale,
                0.032 * scale,
            )
            angle = (0.02, -0.12, 0.05)[i]
            self.box(
                "Leaves",
                (x, y, z + h * 0.5),
                (w - 0.003, d - 0.004, h - 0.004),
                self.paper,
                0.001,
                angle,
            )
            for level in (0.04, 0.96):
                self.box(
                    "Cloth cover",
                    (x, y, z + level * h),
                    (w, d, 0.0025 * scale),
                    mat,
                    0.0008,
                    angle,
                )
            self.box(
                "Spine",
                (x + sin(angle) * d / 2, y - cos(angle) * d / 2, z + h * 0.5),
                (w, 0.005, h),
                mat,
                0.001,
                angle,
            )
            z += h

    def vase(self, x, y, z, s):
        self.ball(
            "Stoneware",
            (x, y, z + 0.098 * s),
            (0.097 * s, 0.097 * s, 0.109 * s),
            self.olive,
        )
        self.rod(
            "Neck",
            (x, y, z + 0.148 * s),
            (x, y, z + 0.233 * s),
            0.045 * s,
            self.olive,
            0.035 * s,
        )
        for j in range(6):
            theta = j * 2.4
            p = Vector((x, y, z + 0.22 * s))
            end = (
                p
                + Vector(
                    (
                        0.192 * cos(theta),
                        0.142 * sin(theta),
                        self.rng.uniform(0.19, 0.44),
                    )
                )
                * s
            )
            self.rod("Stem", p, end, 0.002 * s, self.ink, 0.0008 * s)
            for k in range(7):
                base = p.lerp(end, 0.23 + k * 0.126)
                angle = theta + (-1) ** k * 1.2
                tip = base + s * Vector((0.08 * cos(angle), 0.064 * sin(angle), 0.065))
                leaf = self.ball(
                    "Leaf",
                    (base + tip) * 0.5,
                    (0.018 * s, 0.004 * s, 0.053 * s),
                    self.olive if k % 3 else self.ink,
                )
                leaf.rotation_euler = (tip - base).to_track_quat("Z", "Y").to_euler()

    def furnish(self):
        b = self.b
        if self.small:
            self.box(
                "Credenza", (0, 0.012, -0.036), (2.12, 0.56, 0.072), self.wood, 0.012
            )
            self.box(
                "Sideboard", (0, 0.022, -0.328), (2.06, 0.52, 0.537), self.wood, 0.01
            )
            for i in range(63):
                self.box(
                    "Fluting",
                    (-0.99 + 0.032 * i, -0.244, -0.335),
                    (0.022, 0.016, 0.50),
                    self.oak,
                    0.006,
                )
            for x in (-0.94, 0.94):
                for y in (-0.19, 0.2):
                    self.rod(
                        "Foot", (x, y, -0.74), (x, y, -0.58), 0.022, self.wood, 0.032
                    )
            edge = self.info["dimensions_m"][1] / 2
            if edge > 0.27:
                raise ValueError("Product depth exceeds the listening shelf")
            if self.spec.get("props", True):
                dx = self.info["dimensions_m"][0] / 2
                self.books(dx + 0.195, 0.02, 0, 0.9)
                self.vase(-dx - 0.23, 0.065, 0, 0.79)
            self.lamp(0.68, 0.08, 0.555, 0.144)
        else:
            side = self.info["dimensions_m"][0] / 2 + 0.58
            self.box(
                "Low cabinet",
                (side, b - 0.245, 0.356),
                (0.78, 0.45, 0.712),
                self.wood,
                0.016,
            )
            for i in range(28):
                self.box(
                    "Reed",
                    (side - 0.354 + 0.026 * i, b - 0.473, 0.36),
                    (0.018, 0.016, 0.645),
                    self.oak,
                    0.006,
                )
            if self.spec.get("props", True):
                self.books(side + 0.155, b - 0.25, 0.712)
                self.vase(side - 0.17, b - 0.255, 0.712, 1.05)
                if self.spec.get("surface"):
                    self.desk_props(self.bounds[self.spec["surface"]])
            self.lamp(-1.21, b - 0.34, 1.69, 0.205)
            if self.spec.get("rest"):
                self.cat(self.bounds[self.spec["rest"]])

    def desk_props(self, bounds):
        lo, hi = [Vector(p) / self.k for p in bounds]
        if hi.x - lo.x < 0.8 or hi.y - lo.y < 0.42:
            raise ValueError("Study props need a work surface at least 0.8 by 0.42 m")
        x, y, z = (lo.x + hi.x) / 2, lo.y + 0.226, hi.z + 0.001
        self.box(
            "Sketchbook", (x, y, z + 0.009), (0.341, 0.223, 0.018), self.olive, 0.004
        )
        for side in (-1, 1):
            self.box(
                "Paper",
                (x + side * 0.084, y, z + 0.019),
                (0.165, 0.217, 0.005),
                self.paper,
                0.002,
            )
            for i in range(7):
                self.box(
                    "Graphite",
                    (x + side * 0.084, y + 0.06 - i * 0.012, z + 0.0217),
                    (0.075 + i * 0.006, 0.0006, 0.0003),
                    self.wood,
                    0,
                )
        self.rod(
            "Pencil",
            (x + 0.105, y - 0.086, z + 0.026),
            (x + 0.149, y + 0.046, z + 0.026),
            0.004,
            self.rust,
        )
        x += 0.275
        self.rod("Cup", (x, y, z), (x, y, z + 0.094), 0.034, self.bone, 0.044)
        self.rod("Coffee", (x, y, z + 0.094), (x, y, z + 0.095), 0.040, self.ink)
        bpy.ops.mesh.primitive_torus_add(
            major_radius=0.026 * self.k,
            minor_radius=0.005 * self.k,
            location=self.loc((x + 0.044, y, z + 0.056)),
            rotation=(pi / 2, 0, 0),
        )
        self.finish(bpy.context.object, "Handle", self.bone)

    def lamp(self, x, y, z, r):
        self.rod("Cord", (x, y, z), (x, y, 3.5), 0.003, self.ink)
        shade = self.mat("Washi", "#EFDAB0")
        bsdf = shade.node_tree.nodes.get("Principled BSDF")
        bsdf.inputs["Emission Color"].default_value = (1, 0.58, 0.25, 1)
        self.glow = bsdf.inputs["Emission Strength"]
        self.ball("Paper lantern", (x, y, z), (r, r, r * 0.78), shade)
        for j in range(-10, 11):
            t = j / 11
            bpy.ops.mesh.primitive_torus_add(
                major_segments=48,
                minor_segments=6,
                major_radius=self.k * r * math.sqrt(1 - t * t),
                minor_radius=self.k * 0.0011,
                location=self.loc((x, y, z + t * r * 0.78)),
            )
            self.finish(bpy.context.object, "Lantern rib", self.oak)
        self.bulb = self.light("POINT", (x, y, z - r * 0.83), None, 0, (1, 0.53, 0.22))
        self.bulb.shadow_soft_size = 0.08 * self.k

    def light(self, kind, p, aim, width, color):
        bpy.ops.object.light_add(type=kind, location=self.loc(p))
        obj = self.finish(bpy.context.object, "Light", None)
        obj.data.color = color
        if aim is not None:
            obj.rotation_euler = (
                (Vector(aim) - Vector(p)).to_track_quat("-Z", "Y").to_euler()
            )
        if kind == "AREA":
            obj.data.size = width * self.k
        return obj.data

    def lighting(self):
        aim = (0, 0, 0.15 if self.small else 0.76)
        self.key = self.light(
            "AREA",
            (self.x + 0.12, -0.58, 1.35 + self.floor),
            aim,
            1.75,
            (0.89, 0.94, 1),
        )
        self.fill = self.light("AREA", (1, -2.7, 2.3), aim, 3.8, (1, 0.86, 0.69))
        self.sun = self.light("SUN", (-4, -2.4, 2.05), (0, 0, 0), 0, (1, 0.78, 0.51))
        self.sun.angle = 0.046

    def animate(self, at, frame):
        if self.chest:
            self.chest.scale.z = self.breath * (
                1 + 0.04 * sin(2 * pi * (frame - 1) / (self.scene.render.fps * 2.8))
            )
            self.chest.keyframe_insert("scale", frame=frame)
        d = at("daylight", 1)
        l = at("lamp", 0.15)
        for data, power in [
            (self.key, 76 * d + 5),
            (self.fill, 60 * d + 16),
            (self.bulb, (13 if self.small else 39) * l),
        ]:
            data.energy = power * self.k**2
            data.keyframe_insert("energy", frame=frame)
        self.sun.energy = 5.2 * d * self.spec.get("sun", 1)
        self.sun.keyframe_insert("energy", frame=frame)
        for port, value in [(self.glow, 2.3 * l), (self.sky, 3.4 * d + 0.2)]:
            port.default_value = value
            port.keyframe_insert("default_value", frame=frame)

    def reset(self):
        if self.chest:
            self.chest.animation_data_clear()
        for item in [
            self.key,
            self.fill,
            self.bulb,
            self.sun,
            self.glow.id_data,
            self.sky.id_data,
        ]:
            item.animation_data_clear()

    def cat(self, bounds):
        lo, hi = [Vector(v) / self.k for v in bounds]
        center = (lo + hi) * 0.5
        scale = (hi.x - lo.x) / 0.24
        if not 0.65 <= scale <= 1.8:
            raise ValueError("Rest cue requires a cushion width of 0.16 to 0.43 metres")

        def p(x, y, z):
            return (center.x + x * scale, center.y + y * scale, hi.z + z * scale)

        def shape(name, x, y, z, w, d, h, m):
            return self.ball(name, p(x, y, z), (w * scale, d * scale, h * scale), m)

        coat = self.mat("Ginger", "#C2723F")
        cream = self.mat("Cream", "#F2D9B0")
        pink = self.mat("Ear", "#BB6752")
        shape("Curled cat", 0.012, 0.004, 0.059, 0.119, 0.096, 0.067, coat)
        self.chest = shape("Chest", 0.011, -0.041, 0.052, 0.079, 0.052, 0.049, cream)
        self.breath = self.chest.scale.z
        shape("Head", -0.026, -0.076, 0.076, 0.067, 0.051, 0.055, coat)
        for side in (-1, 1):
            x = -0.026 + side * 0.042
            # Rounded, tapered outer ear with a smaller inset.
            for inner in (False, True):
                t = 0.72 if inner else 1
                depth = 0.006 if inner else 0.018
                a = -0.096 if inner else -0.078
                obj = self.rod(
                    "Ear",
                    p(x, a, 0.106),
                    p(x + side * 0.012, a + 0.004, 0.106 + 0.049 * t),
                    0.025 * t * scale,
                    pink if inner else coat,
                    0.003 * scale,
                )
                obj.scale.y = depth / 0.018
            x = -0.026 + side * 0.014
            shape("Muzzle", x, -0.121, 0.059, 0.022, 0.013, 0.015, cream)
            x = -0.026 + side * 0.029
            for j in range(6):
                a = (j - 3) / 3
                b = (j - 2) / 3
                self.rod(
                    "Closed eyelid",
                    p(x + a * 0.013, -0.123 + side * a * 0.006, 0.082 + 0.004 * a * a),
                    p(x + b * 0.013, -0.123 + side * b * 0.006, 0.082 + 0.004 * b * b),
                    0.00145 * scale,
                    self.ink,
                )
            shape(
                "Paw", -0.019 + side * 0.035, -0.106, 0.023, 0.030, 0.030, 0.019, cream
            )
        shape("Nose", -0.026, -0.135, 0.066, 0.008, 0.004, 0.005, pink)
        shape("Tail", 0.068, -0.067, 0.029, 0.068, 0.033, 0.026, coat)
        shape("Tail tip", 0.031, -0.078, 0.028, 0.034, 0.026, 0.023, cream)
