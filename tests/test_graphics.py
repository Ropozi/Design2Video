import importlib.util
import unittest

from PIL import Image

from design2video.scripts import d2v, graphics


class Graphics(unittest.TestCase):
    def test_demo_reuses_clean_frames(self):
        old = d2v.load(d2v.DEMO)
        new = d2v.load(d2v.DEMO.with_name("annotated.json"))
        for a, b in zip(old["shots"], new["shots"], strict=True):
            self.assertEqual(d2v.geometry(old, a), d2v.geometry(new, b))

    def test_invalid_graphics(self):
        for item in [
            {"type": "callout", "text": "Lid"},
            {"type": "flow", "points": [{"target": "A"}]},
            {"type": "dimension", "axis": "W", "target": "Lid"},
            {"type": "dimension", "axis": "x", "target": "A", "anchor": [2, 0, 0]},
            {"type": "subtitle", "text": "short", "start": 2.0},
            {"type": "process", "steps": ["Only"]},
            {"type": "callout", "target": "A", "text": "x", "swatch": "white"},
        ]:
            with self.subTest(item=item), self.assertRaises(ValueError):
                graphics.validate({"seconds": 2, "overlays": [item]})

    def test_prevent_caption_collisions(self):
        items = [
            {"type": "process", "steps": ["Start", "End"], "end": 1.2},
            {"type": "subtitle", "text": "Ready", "start": 1},
        ]
        with self.assertRaisesRegex(ValueError, "Overlapping"):
            graphics.validate({"seconds": 2, "overlays": items})

    def test_perspective_projection_and_clipping(self):
        box = {"basis": [[0, 0, 0, 1], [1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]]}
        self.assertEqual(graphics.project(box, [1, 1, 1], 640, 360), (480, 90))
        box["basis"][0][3] = -1
        self.assertIsNone(graphics.project(box, [0, 0, 0], 640, 360))

    def test_srt_overlap_and_unicode(self):
        job = {
            "fps": 24,
            "shots": [
                {"frames": 48},
                {
                    "frames": 24,
                    "seconds": 1,
                    "transition": {"frames": 12},
                    "overlays": [{"type": "subtitle", "text": "装配", "start": 0.25}],
                },
            ],
        }
        self.assertEqual(
            graphics.subtitles(job), "1\n00:00:01,750 --> 00:00:02,500\n装配\n\n"
        )

    def test_shared_caption_lane(self):
        a = {
            "frames": 48,
            "seconds": 2,
            "overlays": [{"type": "subtitle", "text": "One"}],
        }
        b = {
            "frames": 48,
            "seconds": 2,
            "overlays": [{"type": "subtitle", "text": "Two"}],
            "transition": {"frames": 12},
        }
        job = graphics.caption_timeline({"fps": 24, "shots": [a, b]})
        self.assertEqual(graphics.subtitles(job).count("00:00:01,750"), 2)
        self.assertNotIn("end", a["overlays"][0])

    def test_path_speed(self):
        self.assertEqual(graphics.pulse([(0, 0), (0, 0), (0, 2), (6, 2)], 0.5), (2, 2))

    def test_offscreen(self):
        shot = {
            "id": "a",
            "seconds": 1,
            "overlays": [{"type": "callout", "text": "Part", "target": "A"}],
        }
        data = {"a": {"1": {"A": {"basis": [[2, 0, 0, 1]] + [[0] * 4] * 3}}}}
        warnings = []
        graphics.draw_graphics(
            Image.new("RGB", (320, 180)),
            shot,
            1,
            {"fps": 24},
            (data, 1, "u"),
            None,
            warnings,
        )
        self.assertIn("off-screen", warnings[0])

    @unittest.skipUnless(importlib.util.find_spec("manim"), "optional Manim")
    def test_transparent_manim(self):
        layer = Image.new("RGBA", (320, 180))
        graphics.flow(layer, [(20, 20), (200, 90)], 0.25, "#00FFFF", "manim", 180)
        self.assertIsNotNone(layer.getbbox())
        self.assertEqual(layer.getpixel((0, 0))[3], 0)
