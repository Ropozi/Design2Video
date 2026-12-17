"""Table placement, phase separation, persistence and old-project compatibility."""

import copy
import itertools
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from design2video.scripts import assembly, d2v
from studio import server


def fixture():
    return {
        "parts": [
            {
                "object": "Frame",
                "uid": "F",
                "parent": None,
                "bounds": [[-1, -1, 0], [1, 1, 0.25]],
            },
            {
                "object": "Lid",
                "uid": "L",
                "parent": "Frame",
                "bounds": [[-1, -1, 0.25], [1, 1, 0.7]],
            },
            {
                "object": "Switch",
                "uid": "S",
                "parent": "Lid",
                "floor": 0.75,
                "bounds": [[0, 0, 0.7], [0.25, 0.25, 1]],
            },
        ]
    }


class AssemblyTests(unittest.TestCase):
    def setUp(self):
        self.data = fixture()
        self.original = copy.deepcopy(self.data)
        self.shots = assembly.generate(self.data, "external", 24)
        self.plan = self.shots[0]["assembly"]

    def test_ground_and_no_overlapping_footprints(self):
        groups = assembly.groups(self.data, "external")
        layout = assembly.scatter(groups, "F", False)
        self.assertEqual(layout, assembly.scatter(groups, "F", False))
        self.assertEqual(self.data, self.original)
        boxes = [(0, 0, 1, 1)]
        for key, pose in layout.items():
            boxes.append(assembly.footprint(groups[key], *pose))
            self.assertNotEqual(pose[2], 0)
        for (x, y, w, h), (a, b, c, d) in itertools.combinations(boxes, 2):
            self.assertTrue(abs(x - a) > w + c or abs(y - b) > h + d)
        self.assertEqual(self.plan["tracks"]["S"]["keys"][0][2], -0.75)

    def test_single_active_and_holds(self):
        p = self.plan
        self.assertEqual(p["baseMembers"], ["Frame"])
        for f in range(1, p["frames"]):
            moving = [
                k
                for k, tr in p["tracks"].items()
                if assembly.pose(tr, f) != assembly.pose(tr, f - 1)
            ]
            self.assertLessEqual(len(moving), 1)
            for track in p["tracks"].values():
                if f < track["start"]:
                    self.assertEqual(assembly.pose(track, f), track["keys"][0])
                if f >= track["start"] + len(track["keys"]) - 1:
                    self.assertEqual(assembly.pose(track, f), assembly.IDENTITY)
        first, second = [p["tracks"][k] for k in p["order"]]
        self.assertGreaterEqual(
            second["start"] - first["start"] - len(first["keys"]), 3
        )
        self.assertEqual(sum(s["seconds"] for s in self.shots), 9)
        self.assertNotIn("assembly", self.shots[1])

    def test_every_direction_decels_along_axis(self):
        for direction, axis in assembly.DIRECTIONS.items():
            with self.subTest(direction=direction):
                p = assembly.generate(
                    self.data, "external", 24, directions={"S": direction}
                )[0]["assembly"]
                k = p["tracks"]["S"]["keys"]
                self.assertGreater(k[1][2], k[0][2])
                self.assertEqual(k[-1], assembly.IDENTITY)
                self.assertEqual(k[-2][3], 0)
                for v, a in zip(k[-2][:3], axis, strict=True):
                    if a:
                        self.assertGreater(-v * a, 0)
                    else:
                        self.assertAlmostEqual(v, 0)
                self.assertLess(sum(map(abs, k[-2])), sum(map(abs, k[-3])) / 2)

    def test_reorder_changes_timing_only(self):
        swapped = assembly.generate(self.data, "external", 24, order=["S", "L"])[0][
            "assembly"
        ]
        for k, track in self.plan["tracks"].items():
            self.assertEqual(track["keys"], swapped["tracks"][k]["keys"])
            self.assertNotEqual(track["start"], swapped["tracks"][k]["start"])
        self.assertEqual(swapped["signature"], self.plan["signature"])
        changed = assembly.generate(self.data, "external", 24, 12, base="S")
        self.assertEqual(changed[0]["assembly"]["baseMembers"], ["Switch"])
        self.assertEqual(sum(s["seconds"] for s in changed), 12)

    def test_invalid_requests(self):
        with self.assertRaisesRegex(ValueError, "需要分件模型"):
            assembly.generate({"parts": self.data["parts"][:1]}, "external", 24)
        for args in (
            {"total": 0.5},
            {"base": "absent"},
            {"order": ["L", "L"]},
            {"directions": {"S": "up"}},
        ):
            with self.assertRaises(ValueError):
                assembly.generate(self.data, "external", 24, **args)
        for field, value in (
            ("start", 0),
            ("keys", [[0, 0, 0, 1], [1, 1, 1, 1]]),
            ("members", ["Frame"]),
        ):
            bad = copy.deepcopy(self.shots[0])
            bad["assembly"]["tracks"]["S"][field] = value
            with self.assertRaises(ValueError):
                assembly.validate(bad)

    def test_studio_roundtrip_queue_and_cache(self):
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(server, "HOME", Path(directory)),
            patch.object(server, "preview", return_value=self.data),
            patch.object(server, "TASKS"),
        ):
            request = {
                "model": "sample",
                "seconds": 9,
                "fps": 24,
                "base": "F",
                "order": ["S", "L"],
                "directions": {"S": "-X"},
            }
            shots = server.dispatch("/api/assembly", request)
            # Assign a local source as in a normal model upload.
            model = "a" * 32
            folder = Path(directory) / "models" / model
            folder.mkdir(parents=True)
            (folder / "source.obj").write_text("o test")
            project = {
                "name": "Roundtrip",
                "size": [640, 360],
                "samples": 2,
                "fps": 24,
                "model": model,
                "shots": shots,
            }
            key = server.save_project({"project": project})["id"]
            saved = server.read(Path(directory) / "projects" / key / "project.json")
            record = server.enqueue({"mode": "film", "project": saved})
            queued = server.read(
                Path(directory) / "jobs" / record["id"] / "project.json"
            )
            self.assertEqual(queued["shots"], shots)
            self.assertEqual(record["total"], 216)
            self.assertEqual(queued["shots"][0]["assembly"]["order"], ["S", "L"])
            self.assertEqual(
                queued["shots"][0]["assembly"]["tracks"]["S"]["direction"], "-X"
            )

    def test_legacy_and_sample(self):
        old = d2v.load(d2v.DEMO)
        self.assertTrue(any(s.get("parts") for s in old["shots"]))
        self.assertTrue(all("assembly" not in s for s in old["shots"]))
        project = d2v.load(d2v.DEMO.with_name("assembly.json"))
        self.assertEqual(
            project["shots"][0]["assembly"]["order"],
            ["Circuit", "Body", "Key", "Key.001", "Dial"],
        )
        self.assertEqual(sum(s["frames"] for s in project["shots"]), 216)
        stamp = json.loads(json.dumps(d2v.geometry(project, project["shots"][0])))
        project["shots"][0]["assembly"]["tracks"]["Dial"]["start"] -= 1
        self.assertNotEqual(d2v.geometry(project, project["shots"][0]), stamp)
