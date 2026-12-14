import json
import shutil
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from design2video.scripts import d2v


class CinemaTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "scene.json"
        self.project = {
            "model": "demo",
            "fps": 10,
            "size": [320, 180],
            "shots": [
                {"id": "A", "seconds": 0.5},
                {
                    "id": "B",
                    "seconds": 0.6,
                    "transition": {"type": "wipe", "frames": 2},
                },
            ],
        }

    def load(self):
        d2v.save(self.path, self.project)
        return d2v.load(self.path)

    def test_real_preset_timing(self):
        job = d2v.load(d2v.DEMO.with_name("studio.json"))
        self.assertEqual(sum(s["frames"] - d2v.overlap(s) for s in job["shots"]), 240)

    def test_lens_and_material_validation(self):
        for change in [
            {"lens": [50, 0]},
            {"lens": [24]},
            {"rack": [0, 0.2]},
            {"fstop": 2},
            {"style": "nope"},
            {"ease": "nope"},
            {"slide": [1]},
            {"sweep": -1},
            {"materials": {"Lid": {"type": "linen", "roughness": 2}}},
            {"materials": {"Lid": {"type": "oak", "color": "bad"}}},
        ]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.project["shots"][0] = {"id": "A", "seconds": 0.5, **change}
                self.load()

    def test_invalid_overlaps(self):
        for index, n in [(0, 1), (1, 5), (1, 0), (1, True), (1, 2.5)]:
            with self.subTest(n=n), self.assertRaises(ValueError):
                self.project["shots"][index]["transition"] = {
                    "type": "wipe",
                    "frames": n,
                }
                try:
                    self.load()
                finally:
                    self.project["shots"][index].pop("transition")

    def test_disallow_triple_overlap(self):
        self.project["shots"].append(
            {"id": "C", "seconds": 1, "transition": {"type": "wipe", "frames": 4}}
        )
        with self.assertRaises(ValueError):
            self.load()

    def test_composition_cache(self):
        job = self.load()
        shot = job["shots"][1]
        cached = d2v.geometry(job, shot)
        shot["transition"]["type"] = "dissolve"
        self.assertEqual(d2v.geometry(job, shot), cached)
        shot["materials"] = {"Lid": {"type": "oak"}, "@role:top": {"type": "matte"}}
        painted = d2v.geometry(job, shot)
        self.assertNotEqual(painted, cached)
        shot["materials"] = dict(reversed(list(shot["materials"].items())))
        self.assertNotEqual(d2v.geometry(job, shot), painted)
        self.assertEqual(json.loads(json.dumps(painted)), painted)

    def test_mixing(self):
        a, b = [Image.new("RGB", (20, 10), c) for c in ["black", "white"]]
        wipe = d2v.mix_frames(a, b, "wipe", 0.5)
        self.assertEqual(wipe.getpixel((9, 0)), (255, 255, 255))
        self.assertEqual(wipe.getpixel((10, 0)), (0, 0, 0))
        self.assertEqual(
            d2v.mix_frames(a, b, "dissolve", 0.5).getpixel((10, 0)), (127, 127, 127)
        )

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"), "Requires ffmpeg"
    )
    def test_compose_only(self):
        job = self.load()
        job.update(mode="compose", out=str(self.root))
        for shot, color in zip(job["shots"], ["blue", "orange"], strict=True):
            folder = self.root / shot["id"]
            folder.mkdir()
            d2v.save(folder / "complete.json", d2v.geometry(job, shot))
            for i in d2v.frames(shot, False):
                Image.new("RGB", (320, 180), color).save(folder / f"f_{i:04}.png")
        for method, n in [("wipe", 2), ("dissolve", 3)]:
            job["shots"][1]["transition"] = {"type": method, "frames": n}
            d2v.compose(job)
            report = json.loads((self.root / "report.json").read_text())
            self.assertEqual(int(report["stream"]["nb_read_frames"]), 11 - n)
