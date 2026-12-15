import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from design2video.scripts import d2v, pitch


class PitchTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.config = {"model": "demo", "fps": 24, "samples": 4, "size": [1280, 720]}
        self.info = {"parts": [{"object": "Body", "bounds": [[-2, -1, 0], [2, 1, 1]]}]}
        self.brief = {
            "title": "Dial",
            "problem": "Same keys",
            "solution": "Highlight one",
        }

    def load(self, project):
        path = self.root / "movie.json"
        d2v.save(path, project)
        return d2v.load(path)

    def test_demo_length(self):
        job = d2v.load(d2v.DEMO.with_name("competition.json"))
        self.assertEqual(
            sum(s["frames"] - d2v.overlap(s) for s in job["shots"]), 24 * 24
        )
        self.assertEqual({s["jury"]["stage"] for s in job["shots"]}, set(pitch.STAGES))

    def test_optional_evidence(self):
        p = pitch.compile_plan(self.config, self.info, self.brief, 30)
        self.assertEqual(
            [s["jury"]["stage"] for s in p["shots"]],
            ["sketch", "problem", "solution", "final"],
        )
        self.assertNotIn("section", p["shots"][1])
        self.assertNotIn("measurement_mm", p)
        with self.assertRaises(ValueError):
            pitch.compile_plan(self.config, self.info, {}, 30)

    def test_brief_duration_and_camera(self):
        brief = json.loads(
            d2v.DEMO.with_name("competition-brief.json").read_text(encoding="utf8")
        )
        for duration in [15, 30, 60, 90, 180]:
            p = self.load(pitch.compile_plan(self.config, self.info, brief, duration))
            self.assertEqual(
                sum(s["frames"] - d2v.overlap(s) for s in p["shots"]), duration * 24
            )
            for key in ["target", "shift", "pitch", "width", "yaw"]:
                self.assertEqual(p["shots"][1][key], p["shots"][2][key])

    def test_demo_retiming(self):
        for seconds in (8, 15, 24, 30, 60, 90, 180):
            demo = json.loads(
                d2v.DEMO.with_name("competition.json").read_text(encoding="utf8")
            )
            job = self.load(pitch.retime_demo(demo, seconds))
            self.assertEqual(
                sum(s["frames"] - d2v.overlap(s) for s in job["shots"]),
                seconds * job["fps"],
            )

    def test_incompatible(self):
        for patch in [
            {"section": {"axis": "y", "travel": [0, 1], "targets": []}},
            {"section": {"axis": "q", "travel": [0, 1], "targets": ["Tray"]}},
            {
                "section": {"axis": "y", "travel": [0, 1], "targets": ["Tray"]},
                "spin": {"Tray": {"axis": "z", "degrees": [0, 90]}},
            },
            {"lineup": []},
            {
                "jury": {
                    "stage": "ergonomics",
                    "title": "X",
                    "measure": {"target": "Wheel", "axis": "x", "relative_to": "Seat"},
                }
            },
            {"jury": {"stage": "sketch", "title": "Test", "drawing": "missing.png"}},
        ]:
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                self.load(
                    {**self.config, "shots": [{"id": "test", "seconds": 1, **patch}]}
                )

    def test_image_reveal(self):
        Image.new("RGB", (320, 180), "orange").save(self.root / "drawing.png")
        frame = Image.new("RGB", (320, 180), "blue")
        pitch.reveal(frame, {"drawing": str(self.root / "drawing.png")}, 0)
        self.assertEqual(frame.getpixel((160, 90)), (255, 165, 0))
        end = Image.new("RGB", (320, 180), "blue")
        pitch.reveal(end, {}, 1)
        self.assertEqual(end.getpixel((160, 90)), (0, 0, 255))

    def test_height_reference(self):
        boxes = {
            "desk": {"span": [3, 1, 0.07], "low_z": 0.67},
            "seat": {"span": [1, 1, 0.05], "low_z": 0.4},
        }
        m = {"target": "desk", "axis": "height", "relative_to": "seat"}
        value, unit = pitch.difference({}, m, boxes, ({}, 1000, "mm"))
        self.assertAlmostEqual(value, 290)
        self.assertEqual(unit, "mm")
        self.assertEqual(
            pitch.size_data({}, m, boxes["desk"], ({}, 1, "u"))[2], "model units"
        )
        self.assertEqual(
            pitch.size_data({"measurement_mm": 200}, m, boxes["desk"], ({}, 1, "u")),
            (37, "mm", "assumed longest edge"),
        )

    def test_cache_boundaries(self):
        job = d2v.load(d2v.DEMO.with_name("competition.json"))
        shot = job["shots"][4]
        old = json.loads(json.dumps(d2v.geometry(job, shot)))
        shot["jury"]["title"] = "New"
        self.assertEqual(old, d2v.geometry(job, shot))
        shot["section"]["axis"] = "x"
        self.assertNotEqual(old, d2v.geometry(job, shot))
