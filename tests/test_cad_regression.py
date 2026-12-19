"""Reproducible CAD edge cases, all generated locally without private design assets."""

import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import rhino3dm as r

from design2video.scripts import rhino_bridge
from studio import server


def mesh(x=0, thickness=1, reverse=False):
    m = r.Mesh()
    for px, py in [(0, 0), (2, 0), (0, thickness)]:
        m.Vertices.Add(x + px, py, 0)
    m.Faces.AddFace(0, 2 if reverse else 1, 1 if reverse else 2)
    return m


class CadRegression(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        self.path = self.home / "样机 01.3dm"
        self.doc = r.File3dm()
        self.layer("Default")

    def layer(self, name, parent=None, visible=True):
        layer = r.Layer()
        layer.Name = name
        layer.IsVisible = visible
        if parent is not None:
            layer.ParentLayerId = parent
        self.doc.Layers.Add(layer)
        return self.doc.Layers.FindIndex(len(self.doc.Layers)-1)

    def add(self, m, name="Default", layer=0):
        a = r.ObjectAttributes()
        a.LayerIndex = layer
        a.Name = name
        self.doc.Objects.AddMesh(m, a)

    def prepare(self):
        self.assertTrue(self.doc.Write(str(self.path), 8))
        return rhino_bridge.prepare(self.path, self.home, quality="embedded")

    def test_duplicate_names_are_distinct_by_guid(self):
        for i in range(50):
            self.add(mesh(i))
        parts = self.prepare()["parts"]
        self.assertEqual(len({p["guid"] for p in parts}), 50)

    def test_deep_unicode_layers(self):
        parent = None
        for i in range(100):
            parent = self.layer(f"支架 {i}", parent.Id if parent else None)
        self.add(mesh(), "内侧", parent.Index)
        part = self.prepare()["parts"][0]
        self.assertEqual(part["layer"].count("::"), 99)

    def test_hidden_ancestor(self):
        parent = self.layer("隐藏", visible=False)
        child = self.layer("child", parent.Id)
        self.add(mesh(), "Invisible", child.Index)
        self.add(mesh())
        result = self.prepare()
        self.assertEqual(len(result["parts"]), 1)
        self.assertEqual(result["skipped"][0][0], "Invisible")

    def test_micron_wall_large_translation_and_winding(self):
        self.add(mesh(10000, 0.000001, True))
        part = self.prepare()["parts"][0]
        with (self.home / "rhino.bin").open("rb") as f:
            vertices, faces, _ = rhino_bridge.read_geometry(f, part["chunks"])
        self.assertGreater(vertices[2][1], 0)
        self.assertEqual(vertices[0][0], 10000)
        self.assertEqual(faces, [(0, 2, 1)])

    def test_units_retained(self):
        self.doc.Settings.ModelUnitSystem = r.UnitSystem.Inches
        self.add(mesh())
        self.assertEqual(self.prepare()["units"], "Inches")

    def test_empty_and_truncated_file(self):
        with self.assertRaisesRegex(ValueError, "Rhino import stopped"):
            self.prepare()
        self.path.write_bytes(b"3D Geometry File Format")
        with self.assertRaisesRegex(ValueError, "Cannot read"):
            rhino_bridge.prepare(self.path, self.home)

    def test_glb_linked_texture_and_obj_library_rejected(self):
        data = json.dumps({"images": [{"uri": "../map.png"}]}).encode()
        raw = (
            struct.pack("<4sIIII", b"glTF", 2, 20 + len(data), len(data), 0x4E4F534A)
            + data
        )
        with patch.object(server, "HOME", self.home):
            for ext, value in [("glb", raw), ("obj", b"mtllib ../paint.mtl\n")]:
                with self.subTest(ext=ext), self.assertRaises(ValueError):
                    server.upload(ext, value)
