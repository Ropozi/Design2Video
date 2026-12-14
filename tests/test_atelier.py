import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from design2video.scripts import d2v, editorial, finishes


class AtelierTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.job = {
            "model": "demo",
            "shots": [{"id": "proof", "seconds": 1, "label": "Type"}],
        }

    def load(self):
        path = self.root / "job.json"
        d2v.save(path, self.job)
        return d2v.load(path)

    def test_orris(self):
        film = d2v.load(d2v.DEMO.with_name("orris.json"))
        self.assertEqual(film["model"], "orris")
        self.assertEqual(sum(s["frames"] for s in film["shots"]), 336)
        self.assertNotIn("model_sha256", d2v.geometry(film, film["shots"][0]))

    def test_hdr_cache(self):
        path = self.root / "room.exr"
        self.job["hdri"] = {"path": path.name, "rotation": 60}
        path.write_bytes(b"first")
        a = self.load()
        path.write_bytes(b"second")
        b = self.load()
        self.assertNotEqual(
            d2v.geometry(a, a["shots"][0]), d2v.geometry(b, b["shots"][0])
        )

    def test_invalid_inputs(self):
        for opt in (
            {"auto_materials": "all"},
            {"brand": {"accent": "bad"}},
            {"brand": {"logo": "invalid.png"}},
            {"hdri": {"path": "builtin:../invalid"}},
            {"hdri": {"path": "builtin:studio", "strength": -1}},
        ):
            with self.subTest(opt=opt), self.assertRaises(ValueError):
                self.job = {
                    "model": "demo",
                    "shots": [{"id": "a", "seconds": 1}],
                    **opt,
                }
                self.load()

    def test_finish_evidence(self):
        parts = [
            {"object": "杠杆", "role": "hardware"},
            {"object": "Brass Control", "role": "control"},
            {"object": "Surface", "role": "unknown"},
        ]
        self.assertEqual(finishes.assign(parts, "off"), {})
        picks = finishes.assign(parts, "product")
        self.assertEqual(picks["杠杆"]["type"], "aluminum")
        self.assertEqual(picks["Brass Control"]["type"], "bronze")
        self.assertNotIn("Surface", picks)
        self.assertEqual(parts[1]["finish_proposal"]["evidence"], "object/brass")

    def test_brand_no_render(self):
        self.job["brand"] = {"series": "Objects", "mark": "arch"}
        a = self.load()
        self.job["brand"]["series"] = "Studio"
        b = self.load()
        self.assertEqual(d2v.geometry(a, a["shots"][0]), d2v.geometry(b, b["shots"][0]))
        self.assertNotEqual(
            d2v.typography(a, a["shots"][0], 1).tobytes(),
            d2v.typography(b, b["shots"][0], 1).tobytes(),
        )

    def test_logo(self):
        Image.new("RGBA", (96, 32), "red").save(self.root / "logo.png")
        self.job["brand"] = {"logo": "logo.png"}
        a = self.load()
        layer = d2v.typography(a, a["shots"][0], 1)
        self.assertEqual(layer.getpixel((110, 230)), (255, 0, 0, 255))

    def test_signals(self):
        review = editorial.Review()
        for i, color in [(1, "black"), (2, "white"), (2, "blue")]:
            review.sample({"id": "test"}, i, Image.new("RGB", (20, 20), color))
        row = json.loads(json.dumps(review.result()))["test"]
        self.assertEqual(row["frames"], 2)
        self.assertEqual(row["max_step"], 255)
        self.assertIn("brightness jump", row["flags"][1]["issues"])
        self.assertIn("crushed shadows", row["flags"][0]["issues"])
