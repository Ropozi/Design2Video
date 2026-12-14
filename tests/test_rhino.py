import json
import tempfile
import unittest
from pathlib import Path

import rhino3dm as r

from design2video.scripts import d2v, rhino_bridge, semantics


class RhinoImport(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.out = Path(tmp.name)
        self.path = self.out / "测试.3dm"
        self.doc = r.File3dm()
        for name in ("Body", "Hidden"):
            layer = r.Layer()
            layer.Name = name
            layer.IsVisible = name != "Hidden"
            self.doc.Layers.Add(layer)

    def add(self, name, layer=0):
        mesh = r.Mesh()
        for x, y in [(0, 0), (2, 0), (2, 1), (0, 1)]:
            mesh.Vertices.Add(float(x), float(y), 0.0)
        mesh.Faces.AddFace(0, 1, 2, 3)
        attr = r.ObjectAttributes()
        attr.Name = name
        attr.LayerIndex = layer
        self.doc.Objects.AddMesh(mesh, attr)

    def test_mesh_and_hidden_layer(self):
        self.add("上盖")
        self.add("隐藏", 1)
        self.assertTrue(self.doc.Write(str(self.path), 8))
        original = self.path.read_bytes()
        rhino_bridge.prepare(self.path, self.out)
        self.assertEqual(self.path.read_bytes(), original)
        meta = json.loads((self.out / "rhino.json").read_text(encoding="utf8"))
        self.assertEqual([p["name"] for p in meta["parts"]], ["上盖"])
        self.assertEqual(meta["parts"][0]["layer"], "Body")
        self.assertEqual(meta["skipped"][0][0], "隐藏")
        with (self.out / "rhino.bin").open("rb") as stream:
            vertices, faces, _ = rhino_bridge.read_geometry(
                stream, meta["parts"][0]["chunks"]
            )
        self.assertEqual(vertices[2], (2, 1, 0))
        self.assertEqual(faces, [(0, 1, 2, 3)])

    def test_partial_brep_is_not_silent(self):
        self.add("Base")
        sphere = r.Sphere(r.Point3d(0.0, 0.0, 0.0), 1.0)
        self.doc.Objects.AddBrep(r.Brep.CreateFromSphere(sphere))
        self.assertTrue(self.doc.Write(str(self.path), 8))
        with self.assertRaisesRegex(ValueError, "Rhino import stopped"):
            rhino_bridge.prepare(self.path, self.out)
        self.assertFalse((self.out / "rhino.bin").exists())
        self.assertIn(
            "Missing render mesh", (self.out / "rhino.json").read_text(encoding="utf8")
        )


class Selectors(unittest.TestCase):
    def test_hints(self):
        self.assertEqual(semantics.classify("WheelCover")[0], "top")
        self.assertEqual(semantics.classify("托盘软垫")[0], "cushion")
        self.assertEqual(
            semantics.classify("part_04", "设备::开关"), ("control", "layer:开关")
        )
        self.assertEqual(semantics.classify("Keyboard")[0], "unknown")
        self.assertEqual(
            semantics.classify("螺丝", override="custom"), ("custom", "override")
        )

    def test_group_focus(self):
        parts = [
            {"object": "A", "layer": "Housing::Lid"},
            {"object": "B", "layer": "Housing::Base"},
        ]
        groups = semantics.inventory(parts, {"A": "front"})
        bounds = {"A": [[0, 0, 0], [1, 1, 1]], "B": [[2, 2, 2], [3, 3, 5]]}
        self.assertEqual(
            semantics.center("@layer:Housing", groups, bounds), [1.5, 1.5, 2.5]
        )
        self.assertEqual(
            semantics.movements({"@role:front": [1, 0, 0]}, groups, bounds),
            {"A": [1, 0, 0]},
        )
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            semantics.movements(
                {"A": [0, 0, 0], "@layer:Housing": [1, 0, 1]}, groups, bounds
            )
        with self.assertRaisesRegex(ValueError, "Unknown"):
            semantics.resolve("@role:missing", groups, bounds)

    def test_palette_order_and_cache_roundtrip(self):
        job = {
            "model": "demo",
            "size": [320, 180],
            "fps": 24,
            "samples": 2,
            "palette": {"@role:top": "#ffaa00", "Lid": "#114477"},
        }
        stamp = d2v.geometry(job, {})
        self.assertEqual(json.loads(json.dumps(stamp)), stamp)
        job["palette"] = dict(reversed(list(job["palette"].items())))
        self.assertNotEqual(d2v.geometry(job, {}), stamp)
