import tempfile
import unittest
from pathlib import Path

from design2video.scripts import d2v, director


class Planner(unittest.TestCase):
    def setUp(self):
        self.config = {"model": "demo", "fps": 24, "samples": 4, "size": [1280, 720]}
        self.info = {
            "parts": [
                {
                    "object": "Housing",
                    "role": "housing",
                    "bounds": [[-2, -1, 0], [2, 1, 1]],
                },
                {
                    "object": "Wheel",
                    "role": "control",
                    "bounds": [[-1, 0, 1], [0, 1, 1.5]],
                },
            ]
        }
        self.brief = {"title": "Dial", "features": [{"text": "Wheel detail"}]}

    def test_templates(self):
        for length, count in [(30, 6), (60, 10), (90, 14), (180, 26), (11, 4)]:
            with self.subTest(seconds=length):
                project = director.plan(self.config, self.info, self.brief, length)
                self.assertEqual(len(project["shots"]), count)
                self.assertEqual(
                    sum(round(s["seconds"] * 24) for s in project["shots"]), 24 * length
                )
                self.assertEqual(project["shots"][2]["framing"]["part"], "Wheel")
                self.assertNotEqual(
                    project["shots"][0]["yaw"], project["shots"][-1]["yaw"]
                )
                with tempfile.TemporaryDirectory() as tmp:
                    path = Path(tmp) / "plan.json"
                    d2v.save(path, project)
                    self.assertEqual(len(d2v.load(path)["shots"]), count)

    def test_bad_part(self):
        self.brief["features"][0]["part"] = "absent"
        with self.assertRaisesRegex(ValueError, "Unknown focus"):
            director.plan(self.config, self.info, self.brief, 30)

    def test_explicit_part_priority(self):
        self.brief["features"][0]["part"] = "Housing"
        p = director.plan(self.config, self.info, self.brief, 30)
        self.assertEqual(p["shots"][2]["framing"]["part"], "Housing")

    def test_fit(self):
        boxes = [self.info["parts"][0]["bounds"]]
        shot = {"yaw": [0, 0], "pitch": [20, 20], "target": [0, 0, 0.5]}
        wide = director.framing_width(boxes, shot, 16 / 9)
        narrow = director.framing_width(boxes, shot, 9 / 16)
        self.assertGreater(narrow, wide)
        self.assertGreaterEqual(narrow, 4 / 0.87)
        shot["label"] = "Title"
        self.assertGreater(director.framing_width(boxes, shot, 16 / 9), wide)

    def test_repair_limits(self):
        p = director.plan(self.config, self.info, self.brief, 30)
        shot = p["shots"][2]
        parts = {x["object"]: x for x in self.info["parts"]}
        self.assertFalse(director.fix(shot, [{"issues": []}], parts, 16 / 9))
        shot["width"] = [0.1, 0.1]
        self.assertTrue(director.fix(shot, [{"issues": ["crop"]}], parts, 16 / 9))
        self.assertGreater(shot["width"][1], 1)
        self.assertFalse(
            director.fix(shot, [{"issues": ["focus_hidden"]}], parts, 16 / 9)
        )
        self.assertEqual(shot["framing"]["part"], "Wheel")
        self.assertTrue(
            director.fix(
                shot,
                [{"issues": ["focus_hidden"], "alternative": [90, 32]}],
                parts,
                16 / 9,
            )
        )
        self.assertEqual(shot["yaw"], [85, 95])

    def test_read_text_and_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "brief.txt"
            p.write_text("灯具\n眩光\n间接照明\n可调灯罩", encoding="utf8")
            self.assertEqual(director.brief_from(p)["features"], [{"text": "可调灯罩"}])
            p = p.with_suffix(".json")
            d2v.save(p, self.config)
            self.assertEqual(d2v.load(p, planning=True)["model"], "demo")
            with self.assertRaises(ValueError):
                d2v.load(p)
