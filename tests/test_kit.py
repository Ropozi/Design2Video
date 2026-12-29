"""STL/3MF ingestion, document matching and cloud isolation."""

import io
import json
import unittest
import zipfile
from unittest.mock import patch

from design2video.scripts import gateway, kit, story


def archive(name, text):
    f = io.BytesIO()
    with zipfile.ZipFile(f, "w") as z:
        z.writestr(name, text)
    return f.getvalue()


def sample():
    return archive(
        "3D/3dmodel.model",
        """<model unit="centimeter" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">
 <resources><basematerials id="5"><base name="orange" displaycolor="#FF8000"/></basematerials>
 <object id="1" name="楔块" pid="5" pindex="0"><mesh><vertices>
 <vertex x="0" y="0" z="0"/><vertex x="2" y="0" z="0"/><vertex x="0" y="2" z="0"/><vertex x="0" y="0" z="2"/>
 </vertices><triangles><triangle v1="0" v2="2" v3="1"/><triangle v1="0" v2="1" v3="3"/><triangle v1="1" v2="2" v3="3"/><triangle v1="2" v2="0" v3="3"/></triangles></mesh></object>
 <object id="2"><components><component objectid="1" transform="1 0 0 0 1 0 0 0 1 1 0 0"/></components></object>
 <object id="3"><components><component objectid="2"/><component objectid="2" transform="1 0 0 0 1 0 0 0 1 4 0 0"/></components></object>
 </resources><build><item objectid="3" transform="1 0 0 0 1 0 0 0 1 0 0 3"/></build></model>""",
    )


def meta(blob):
    n = int.from_bytes(blob[12:16], "little")
    return json.loads(blob[20 : 20 + n])


class KitTest(unittest.TestCase):
    def test_nested(self):
        result = meta(kit.convert([("x.3mf", sample(), [])]))
        self.assertEqual(len(result["nodes"]), 2)
        self.assertAlmostEqual(result["accessors"][1]["min"][0], 0.05)
        self.assertAlmostEqual(result["accessors"][0]["min"][1], 0.03)
        self.assertEqual(
            result["materials"][0]["pbrMetallicRoughness"]["baseColorFactor"][0], 1
        )

    def test_stl(self):
        raw = b"solid x\nvertex 0 0 0\nvertex 10 0 0\nvertex 0 10 0\nendsolid"
        result = meta(kit.convert([("a.stl", raw, [5, 0, 0, 0, 0, 90])]))
        self.assertAlmostEqual(result["accessors"][0]["min"][0], -0.005)
        with self.assertRaises(ValueError):
            kit.convert([("a.stl", raw.replace(b"10", b"NaN"), [0] * 6)])
        with self.assertRaises(ValueError):
            kit.unpack(b"bad")

    def test_doc(self):
        raw = archive(
            "word/document.xml",
            '<w:document xmlns:w="x"><w:tbl><w:p><w:r><w:t>固定底座</w:t></w:r></w:p></w:tbl></w:document>',
        )
        self.assertEqual(kit.document(raw, "docx"), "固定底座")
        self.assertEqual(kit.document("底座".encode("gb18030"), "txt"), "底座")
        with self.assertRaises(ValueError):
            kit.document(b"invalid", "pdf")

    def test_order(self):
        opts = {
            "text": "固定底座，从左装入旋钮",
            "names": ["0001_顶盖", "0002_旋钮", "0003_底座"],
            "engine": "rules",
        }
        r = gateway.instructions(opts)
        self.assertEqual(
            (r["base"], r["order"], r["missing"], r["directions"]["1"]),
            (2, [1, 0], [0], "+X"),
        )
        with (
            patch.object(
                gateway.local_director,
                "generate",
                return_value=(
                    "mock",
                    {"base": 3, "steps": [{"part": 10, "direction": "-Z"}]},
                ),
            ),
            self.assertRaises(ValueError),
        ):
            gateway.instructions(dict(opts, engine="local"))

    def test_ambiguous(self):
        result = gateway.instructions(
            {
                "names": ["0001_底座", "0002_螺丝", "0003_螺丝"],
                "text": "固定底座，再装螺丝",
                "engine": "rules",
            }
        )
        self.assertEqual(result["missing"], [1, 2])

    def test_cloud(self):
        c = {"url": "https://example.invalid/v1", "key": "test-secret", "model": "fake"}
        with self.assertRaises(ValueError):
            gateway.endpoint({"url": "http://example.invalid"})
        shots = [{"id": "hero", "name": "Dial", "private": "hidden.glb"}]
        answer = {
            "focus": 1,
            "style": "tech",
            "angle": "low",
            "priority": "feature",
            "pace": "slow",
            "move": "push",
            "note": "detail",
        }
        with patch.object(
            gateway,
            "request",
            return_value={"choices": [{"message": {"content": json.dumps(answer)}}]},
        ) as req:
            with self.assertRaises(ValueError):
                story.intent("拍摄", shots, "cloud", c)
            req.assert_not_called()
            result = story.intent("拍摄", shots, "cloud", dict(c, consent=True))
            self.assertEqual(result["provider"], "API · fake")
            self.assertNotIn("hidden.glb", str(req.call_args.args[1]))
            self.assertNotIn("test-secret", str(result))
