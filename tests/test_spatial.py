import json
import tempfile
import unittest
from pathlib import Path

from design2video.scripts import d2v, director, spatial


class SpatialTests(unittest.TestCase):
    def setUp(self):
        self.room = {"set": "listening", "long_edge_m": 0.42}
        self.config = {
            "model": "orris",
            "fps": 24,
            "size": [960, 540],
            "samples": 4,
            "space": self.room,
            "shots": [{"id": "room", "seconds": 2}],
        }
        self.info = {
            "dimensions": [4, 1.6, 3],
            "parts": [
                {
                    "object": "Volume",
                    "role": "control",
                    "bounds": [[0.3, 0, 1], [1, 0.5, 1.5]],
                },
                {
                    "object": "Grille",
                    "role": "housing",
                    "bounds": [[-2, -0.8, 0], [2, 0.8, 3]],
                },
            ],
        }

    def test_scale_from_rhino(self):
        layout = spatial.layout(
            {"set": "study"}, {"dimensions": [1600, 800, 750], "units": "Millimeters"}
        )
        self.assertEqual(layout["dimensions_m"], [1.6, 0.8, 0.75])
        self.assertEqual(layout["units_per_m"], 2.5)
        self.assertEqual(layout["scale_source"], "model")

    def test_explicit_scale(self):
        result = spatial.layout(self.room, self.info)
        self.assertAlmostEqual(result["dimensions_m"][1], 0.168)
        self.assertAlmostEqual(result["support_height_m"], 0.74)
        self.assertEqual(result["scale_source"], "explicit")

    def test_no_guessed_dimensions(self):
        with self.assertRaisesRegex(ValueError, "long_edge_m"):
            spatial.layout({"set": "study"}, self.info)
        with self.assertRaisesRegex(ValueError, "depth"):
            spatial.layout(
                {"set": "listening", "long_edge_m": 0.75}, {"dimensions": [4, 4, 1]}
            )

    def test_invalid_cues(self):
        for opt in [
            {"lamp": [1, 2]},
            {"daylight": False},
            {"spin": {"A": {"axis": "x", "degrees": [0]}}},
            {"spin": {"A": {"axis": "a", "degrees": [0, 20]}}},
            {"chapter": {"title": "x"}, "clean": True},
            {"sweep": 50},
        ]:
            with self.subTest(opt=opt), self.assertRaises(ValueError):
                spatial.validate({"space": self.room, "shots": [opt]})
        with self.assertRaises(ValueError):
            spatial.validate({"shots": [{"daylight": [1, 0]}]})

    def test_cache_policy(self):
        shot = self.config["shots"][0]
        first = d2v.geometry(self.config, shot)
        shot["chapter"] = {"title": "Afternoon"}
        self.assertEqual(first, d2v.geometry(self.config, shot))
        shot["lamp"] = [0, 1]
        self.assertNotEqual(first, d2v.geometry(self.config, shot))
        b = {**self.config, "space": {"set": "study"}}
        self.assertNotEqual(d2v.geometry(self.config, shot), d2v.geometry(b, shot))

    def test_continuity(self):
        movie = d2v.load(d2v.DEMO.with_name("listening.json"))
        report = spatial.narrative(movie)
        self.assertEqual(report["frames"], 288)
        self.assertEqual(report["state_changes"], [])
        movie["shots"][2].pop("spin")
        changes = spatial.narrative(movie)["state_changes"]
        self.assertEqual(len(changes), 2)
        self.assertEqual(changes[0]["channel"], "spin/Knob assembly/z")

    def test_seat_reset_and_transition(self):
        story = spatial.narrative(
            {
                "fps": 24,
                "shots": [
                    {
                        "id": "a",
                        "frames": 48,
                        "parts": {"Seat": [0, -1, 0]},
                        "spread": [0, 1],
                    },
                    {
                        "id": "b",
                        "frames": 48,
                        "transition": {"type": "dissolve", "frames": 12},
                    },
                ],
            }
        )
        self.assertEqual(story["frames"], 84)
        self.assertEqual(story["shots"][1]["first"], 37)
        self.assertEqual(story["state_changes"][0]["from"], [0, -1, 0])

    def test_spatial_planner(self):
        plan = director.plan(
            self.config, self.info, {"title": "Orris", "closing": "At dusk"}, 30
        )
        self.assertEqual(plan["space"], self.room)
        self.assertIn("chapter", plan["shots"][0])
        self.assertEqual(plan["shots"][-1]["lamp"], [0.15, 1])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "p.json"
            path.write_text(json.dumps(plan), encoding="utf8")
            checked = d2v.load(path)
            self.assertEqual(spatial.narrative(checked)["frames"], 720)
            self.assertEqual(
                d2v.typography(checked, checked["shots"][0], 1).size, (960, 540)
            )
