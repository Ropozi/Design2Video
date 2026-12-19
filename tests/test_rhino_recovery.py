"""Missing render meshes, partial import, block transforms and render reuse."""

import hashlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import rhino3dm as r

from design2video.scripts import d2v, rhino_bridge, rhino_mesher
from studio import server


def triangle():
    m = r.Mesh()
    for x, y in [(0, 0), (2, 0), (0, 1)]:
        m.Vertices.Add(x, y, 0)
    m.Faces.AddFace(0, 1, 2)
    return m


class Recovery(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name)
        self.path = self.out / "曲面.3dm"
        self.doc = r.File3dm()
        layer = r.Layer()
        layer.Name = "Shell"
        self.doc.Layers.Add(layer)

    def sphere(self):
        s = r.Sphere(r.Point3d(0, 0, 0), 1)
        return str(self.doc.Objects.AddBrep(r.Brep.CreateFromSphere(s)))

    def save(self):
        self.assertTrue(self.doc.Write(str(self.path), 8))
        return self.path.read_bytes()

    def test_recover_only_missing(self):
        self.doc.Objects.AddMesh(triangle())
        guid = self.sphere()
        original = self.save()
        output = r.File3dm()
        attr = r.ObjectAttributes()
        attr.Name = guid
        output.Objects.AddMesh(triangle(), attr)
        with patch.object(rhino_mesher, "generate", return_value=output) as generate:
            info = rhino_bridge.prepare(self.path, self.out, quality="fast")
        generate.assert_called_once_with(self.path, {guid}, "fast", r)
        self.assertEqual(info["generated"], 1)
        self.assertEqual(info["parts"][-1]["guid"], guid)
        self.assertEqual(info["parts"][-1]["layer"], "Shell")
        self.assertEqual(info["errors"], [])
        self.assertEqual(self.path.read_bytes(), original)

    def test_offline_and_partial_are_explicit(self):
        self.sphere()
        self.doc.Objects.AddMesh(triangle())
        self.save()
        with patch.object(rhino_mesher, "installation", return_value=None):
            with self.assertRaisesRegex(ValueError, "Rhino 8"):
                rhino_bridge.prepare(self.path, self.out, quality="standard")
            self.assertFalse((self.out / "rhino.bin").exists())
        with patch.object(rhino_mesher, "generate") as generate:
            info = rhino_bridge.prepare(
                self.path, self.out, quality="embedded", partial=True
            )
        generate.assert_not_called()
        self.assertEqual(len(info["parts"]), 1)
        self.assertEqual(len(info["errors"]), 1)
        self.assertEqual(server.rhino_report(self.out)["usable"], 1)

    def test_partial_cannot_be_empty(self):
        self.sphere()
        self.save()
        with self.assertRaisesRegex(ValueError, "Rhino import stopped"):
            rhino_bridge.prepare(self.path, self.out, quality="embedded", partial=True)
        self.assertFalse((self.out / "rhino.bin").exists())

    def test_failed_face_does_not_corrupt_next_part(self):
        stream = io.BytesIO()
        with self.assertRaises(ValueError):
            rhino_bridge.write_part([triangle(), None], None, stream)
        self.assertEqual(stream.tell(), 0)
        sizes = rhino_bridge.write_part(
            [triangle()], r.Transform.Translation(7, 2, 1), stream
        )
        stream.seek(0)
        vertices, _, _ = rhino_bridge.read_geometry(stream, sizes)
        self.assertEqual(vertices[0], (7, 2, 1))

    def test_nested_block_instances(self):
        definitions = self.doc.InstanceDefinitions
        attrs = r.ObjectAttributes()
        attrs.Name = "cap"
        i = definitions.Add("Inner", "", r.Point3d(0, 0, 0), [triangle()], [attrs])
        inner = r.InstanceReferenceGeometry(
            definitions.FindIndex(i).Id, r.Transform.Translation(2, 0, 0)
        )
        j = definitions.Add(
            "Outer", "", r.Point3d(0, 0, 0), [inner], [r.ObjectAttributes()]
        )
        for x in (4, 8):
            self.doc.Objects.AddInstanceObject(j, r.Transform.Translation(x, 3, 0))
        self.save()
        info = rhino_bridge.prepare(self.path, self.out)
        self.assertEqual(info["instances"], 4)
        self.assertEqual(len(info["parts"]), 2)
        self.assertEqual(len({p["guid"] for p in info["parts"]}), 2)
        with (self.out / "rhino.bin").open("rb") as stream:
            for p, x in zip(info["parts"], [6, 10], strict=True):
                self.assertEqual([n for _, n in p["instancePath"]], ["Outer", "Inner"])
                self.assertEqual(
                    rhino_bridge.read_geometry(stream, p["chunks"])[0][0], (x, 3, 0)
                )

    def test_import_options_separate_studio_cache(self):
        content = b"abc"
        with patch.object(server, "HOME", self.out), patch.object(server, "preview"):
            keys = [
                server.receive_rhino(io.BytesIO(content), 3, q, partial)["key"]
                for q, partial in [
                    ("standard", False),
                    ("fine", False),
                    ("fast", False),
                    ("embedded", False),
                    ("standard", True),
                ]
            ]
            self.assertEqual(len(set(keys)), 5)
            self.assertEqual(keys[0], hashlib.sha256(content).hexdigest()[:32])
            with self.assertRaises(ValueError):
                server.receive_rhino(io.BytesIO(content), 3, "unknown")

    def test_cache_digest_and_source(self):
        folder = self.out / "models" / "key"
        folder.mkdir(parents=True)
        src = folder / "source.3dm"
        src.write_bytes(b"fixture")
        (folder / "rhino.json").write_bytes(b"{}")
        (folder / "rhino.bin").write_bytes(b"mesh")
        digest = hashlib.sha256(b"{}mesh").hexdigest()
        original = hashlib.sha256(b"fixture").hexdigest()
        (folder / "ready.json").write_text(
            json.dumps({"source": original, "cacheId": digest})
        )
        job = {
            "model": str(src),
            "rhino": {"cacheId": digest},
            "model_sha256": original,
        }
        with patch.dict(os.environ, {"D2V_STUDIO_MODELS": str(folder.parent)}):
            self.assertTrue(d2v.reuse_rhino(job, self.out))
            self.assertEqual((self.out / "rhino.bin").read_bytes(), b"mesh")
            (folder / "rhino.bin").write_bytes(b"modified")
            with self.assertRaisesRegex(ValueError, "损坏"):
                d2v.reuse_rhino(job, self.out)
            job["model_sha256"] = "changed"
            with self.assertRaisesRegex(ValueError, "发生变化"):
                d2v.reuse_rhino(job, self.out)
