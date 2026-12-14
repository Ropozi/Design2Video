import json
import shutil
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from design2video.scripts import d2v


class Director(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "project.json"
        self.project = {
            "model": "demo",
            "size": [320, 180],
            "fps": 10,
            "shots": [{"id": "hero", "seconds": 0.5}],
        }

    def load(self):
        d2v.save(self.path, self.project)
        return d2v.load(self.path)

    def test_demo(self):
        shots = d2v.load(d2v.DEMO)["shots"]
        self.assertEqual(sum(s["frames"] for s in shots), 264)
        self.assertEqual(shots[-1]["parts"], shots[-2]["parts"])

    def test_bad_input(self):
        for patch in [
            {"id": "../foo"},
            {"seconds": 0},
            {"yaw": [1]},
            {"width": [0, 1]},
            {"parts": {"top": [0, 0, 1]}},
            {"pitch": [1, 91]},
        ]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                self.project["shots"] = [{"id": "ok", "seconds": 1, **patch}]
                self.load()

    def test_unique_ids(self):
        self.project["shots"].append({"id": "HERO", "seconds": 1})
        with self.assertRaises(ValueError):
            self.load()

    def test_model_revision(self):
        model = self.root / "模型.obj"
        self.project["model"] = model.name
        model.write_bytes(b"v 0 0 0")
        a = self.load()
        model.write_bytes(b"v 1 0 0")
        b = self.load()
        self.assertNotEqual(
            d2v.geometry(a, a["shots"][0]), d2v.geometry(b, b["shots"][0])
        )

    def test_caption_cache(self):
        job = self.load()
        shot = job["shots"][0]
        cache = d2v.geometry(job, shot)
        shot["label"] = "New"
        self.assertEqual(cache, d2v.geometry(job, shot))
        shot["yaw"] = [0, 60]
        self.assertNotEqual(cache, d2v.geometry(job, shot))

    @unittest.skipUnless(
        shutil.which("ffmpeg") and shutil.which("ffprobe"), "Requires ffmpeg"
    )
    def test_real_encode(self):
        job = self.load()
        job.update(mode="compose", out=str(self.root))
        shot = job["shots"][0]
        folder = self.root / "hero"
        folder.mkdir()
        with self.assertRaises(ValueError):
            d2v.compose(job)
        d2v.save(folder / "complete.json", d2v.geometry(job, shot))
        for i in d2v.frames(shot, False):
            Image.new("RGB", (320, 180), "black" if i == 2 else "white").save(
                folder / f"f_{i:04}.png"
            )
        d2v.compose(job)
        report = json.loads((self.root / "report.json").read_text())
        self.assertEqual(report["frames"], 5)
        self.assertEqual(report["warnings"], ["Near black: hero frame 2"])
        self.assertEqual(report["stream"]["nb_read_frames"], "5")
