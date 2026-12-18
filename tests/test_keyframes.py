"""Studio motion tracks, interpolation, selection metadata and render cache."""

import copy
import json
import math
import shutil
import subprocess
import unittest
from pathlib import Path

from design2video.scripts import d2v, keyframes

ROOT = Path(__file__).resolve().parents[1]


def example():
    return json.loads(
        (ROOT / "design2video/assets/workspace.json").read_text(encoding="utf8")
    )


class WorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.project = example()
        self.shot = self.project["shots"][0]
        self.track = self.shot["tracks"][0]

    def test_hold_and_easing(self):
        keyframes.validate(self.shot)
        a, b = self.track["keys"]
        self.assertEqual(keyframes.sample(self.track, 0), keyframes.REST)
        self.assertEqual(keyframes.sample(self.track, 1), b["v"])
        for ease, y in [([0, 1], 0.5), ([0, 0], 0.125), ([1, 1], 0.875)]:
            a["ease"] = ease
            self.assertAlmostEqual(
                keyframes.sample(self.track, (a["t"] + b["t"]) / 2)[0], y * b["v"][0]
            )

    def test_track_validation(self):
        for field, value in (("pivot", [1, 2]), ("members", []), ("keys", [])):
            with self.assertRaises(ValueError):
                keyframes.validate({"tracks": [dict(self.track, **{field: value})]})
        for field, value in (
            ("v", [1] * 8 + [0]),
            ("v", [math.nan] * 9),
            ("ease", [-1, 1]),
            ("t", 0.99),
        ):
            tr = copy.deepcopy(self.track)
            tr["keys"][0][field] = value
            with self.assertRaises(ValueError):
                keyframes.validate({"tracks": [tr]})
        with self.assertRaises(ValueError):
            keyframes.validate({"tracks": [self.track, self.track]})
        with self.assertRaises(ValueError):
            keyframes.validate(dict(self.shot, assembly={}))

    def test_layers_and_visibility_cache(self):
        p = self.project
        original = d2v.geometry(p, self.shot)
        p["sceneState"] = {
            "locked": ["Tray"],
            "layers": [{"name": "Keys", "members": ["Key"]}],
        }
        keyframes.validate_state(p["sceneState"])
        self.assertEqual(original, d2v.geometry(p, self.shot))
        p["sceneState"]["hidden"] = ["Key"]
        self.assertNotEqual(original, d2v.geometry(p, self.shot))
        p["sceneState"]["layers"].append({"name": "Buttons", "members": ["Key"]})
        with self.assertRaises(ValueError):
            keyframes.validate_state(p["sceneState"])

    def test_automatic_explosion(self):
        info = {
            "parts": [
                {
                    "object": n,
                    "uid": n,
                    "parent": None,
                    "bounds": [[0, 0, i], [1, 1, i + 0.2]],
                }
                for i, n in enumerate(["Ground", "Inner", "Shell"])
            ]
        }
        tracks = keyframes.explode(info, "external")
        self.assertEqual([t["members"] for t in tracks], [["Inner"], ["Shell"]])
        self.assertGreater(tracks[1]["keys"][1]["v"][2], tracks[0]["keys"][1]["v"][2])
        self.assertEqual(
            keyframes.explode(info, "external", locked=["Shell"]), tracks[:1]
        )
        with self.assertRaisesRegex(ValueError, "需要分件模型"):
            keyframes.explode({"parts": info["parts"][:1]}, "external")

    @unittest.skipUnless(shutil.which("node"), "Node required for sampler comparison")
    def test_webgl_interpolation(self):
        tr = copy.deepcopy(self.track)
        tr["keys"][0]["ease"] = [0.241, 0.932]
        tr["keys"][1]["v"] = [-1, 3, 0.8, 60, 45, -90, 1.2, 0.8, 2]
        source = (ROOT / "studio/web/tracks.js").read_text(encoding="utf8")
        script = """
        import {readFileSync} from 'node:fs';
        const [source,tr]=JSON.parse(readFileSync(0,'utf8'));
        const {sample}=await import('data:text/javascript,'+encodeURIComponent(source));
        console.log(JSON.stringify(Array.from({length:101},(_,i)=>sample(tr,i/100))));
        """
        actual = json.loads(
            subprocess.check_output(
                ["node", "--input-type=module", "-e", script],
                text=True,
                input=json.dumps([source, tr]),
            )
        )
        for i, row in enumerate(actual):
            self.assertLess(math.dist(row, keyframes.sample(tr, i / 100)), 1e-10)
