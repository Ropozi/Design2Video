"""Reversible, world-space solid sections for individual Blender shots."""

import bpy
import cinema
import semantics


class Cut:
    def __init__(self, scene, spec, objects, groups, bounds, model, make):
        self.scene = scene
        self.mods = []
        self.cutters = []
        self.demo_spindle = None
        self.axis = "xyz".index(spec["axis"])
        self.side = spec.get("side", "low")
        self.travel = spec["travel"]
        names = set()
        for selector in spec["targets"]:
            for name in semantics.resolve(selector, groups, objects):
                obj = objects[name]
                if obj.type == "MESH":
                    names.add(name)
                else:
                    names.update(
                        child.name
                        for child in obj.children_recursive
                        if child.type == "MESH"
                    )
        if not names:
            raise ValueError("Section targets have no meshes")
        self.names = sorted(names)
        self.lo = min(bounds[n][0][self.axis] for n in names)
        self.hi = max(bounds[n][1][self.axis] for n in names)
        if self.hi - self.lo < 1e-6:
            raise ValueError("Section target has no depth")
        # The built-in concept uses a solid proxy. Give its housing an open
        # underside only in the cutaway study. Never infer cavities on imports.
        if model == "demo" and "Housing" in names:
            cavity = self.box("Demo recess", (0, 0, 0.586), (3.77, 2.49, 0.635))
            self.difference(objects["Housing"], cavity)
            # Diagrammatic shaft links the demo encoder to the dial. Imported
            # products always rely on their own geometry.
            bpy.ops.mesh.primitive_cylinder_add(
                vertices=64, radius=0.112, depth=0.44, location=(-0.58, 0, 0.825)
            )
            self.demo_spindle = bpy.context.object
            self.demo_spindle.name = "Concept spindle"
            self.demo_spindle.data.materials.append(
                make("Spindle", (0.32, 0.34, 0.36), 0.68, 0.3)
            )
        self.tool = self.box("Section plane", (0, 0, 0), (40, 40, 40))
        self.tool.data.materials.append(
            make("Cut surface", cinema.linear(spec.get("color", "#EF602B")), 0, 0.44)
        )
        for name in self.names:
            self.difference(objects[name], self.tool)

    def box(self, name, position, dimensions):
        bpy.ops.mesh.primitive_cube_add(size=1, location=position)
        cutter = bpy.context.object
        cutter.name = name
        cutter.scale = dimensions
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        cutter.display_type = "WIRE"
        cutter.hide_render = True
        self.cutters.append(cutter)
        return cutter

    def difference(self, obj, tool):
        mod = obj.modifiers.new("D2V section", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.object = tool
        mod.solver = "EXACT"
        if tool.data.materials:
            mod.material_mode = "TRANSFER"
        self.mods.append((obj, mod))

    def key(self, frame, t):
        a, b = self.travel
        u = a + (b - a) * t
        self.tool.location[self.axis] = (
            self.lo + (self.hi - self.lo) * u - 20
            if self.side == "low"
            else self.hi - (self.hi - self.lo) * u + 20
        )
        self.tool.keyframe_insert("location", frame=frame)

    def close(self):
        for obj, mod in reversed(self.mods):
            obj.modifiers.remove(mod)
        if self.demo_spindle is not None:
            bpy.data.objects.remove(self.demo_spindle, do_unlink=True)
        for cutter in self.cutters:
            bpy.data.objects.remove(cutter, do_unlink=True)


class Lineup:
    """Independent, editable colorways laid out across the camera's right axis."""

    def __init__(self, scene, variants, objects, groups, bounds, make):
        self.instances = []
        self.originals = {}
        sources = [
            o for o in objects.values() if o.type == "MESH" and not o.hide_render
        ]
        for obj in sources:
            self.originals[obj] = obj.hide_render
            obj.hide_render = True
            obj.hide_set(True)
        for i, variant in enumerate(variants):
            copies = {}
            for orig in sources:
                obj = orig.copy()
                obj.animation_data_clear()
                obj.parent = None
                obj.matrix_world = orig.matrix_world.copy()
                scene.collection.objects.link(obj)
                obj.hide_render = False
                obj.hide_set(False)
                copies[orig.name] = obj
                self.instances.append(
                    (obj, obj.location.copy(), i - (len(variants) - 1) / 2)
                )
            for key, spec in variant["materials"].items():
                paint = cinema.finish(spec, make)
                for name in semantics.resolve(key, groups, copies):
                    obj = copies[name]
                    if obj.data.users > 1:
                        obj.data = obj.data.copy()
                    obj.data.materials.clear()
                    obj.data.materials.append(paint)
        # Keep evaluated transforms stable as the camera orbits.
        self.gap = 4.95

    def key(self, frame, right):
        for obj, base, index in self.instances:
            obj.location = base + right * (self.gap * index)
            obj.keyframe_insert("location", frame=frame)

    def close(self):
        for obj, _, _ in self.instances:
            bpy.data.objects.remove(obj, do_unlink=True)
        for obj, hidden in self.originals.items():
            obj.hide_render = hidden
            obj.hide_set(False)
