"""Table placement, phase separation, persistence and old-project compatibility."""

import copy
import itertools
import json
import math
import shutil
import subprocess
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
        self.shots = assembly.generate(self.data, "external", 24, motion="classic")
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
                    self.data,
                    "external",
                    24,
                    directions={"S": direction},
                    motion="classic",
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
        swapped = assembly.generate(
            self.data, "external", 24, order=["S", "L"], motion="classic"
        )[0]["assembly"]
        for k, track in self.plan["tracks"].items():
            self.assertEqual(track["keys"], swapped["tracks"][k]["keys"])
            self.assertNotEqual(track["start"], swapped["tracks"][k]["start"])
        self.assertEqual(swapped["signature"], self.plan["signature"])
        changed = assembly.generate(self.data, "external", 24, 12, base="S")
        self.assertEqual(changed[0]["assembly"]["baseMembers"], ["Switch"])
        self.assertEqual(sum(s["seconds"] for s in changed), 12)

    def test_smooth_reorder_and_endpoints(self):
        p = assembly.generate(self.data, "external", 24)[0]["assembly"]
        self.assertEqual(p["version"], 2)
        q = assembly.generate(self.data, "external", 24, order=["S", "L"])[0][
            "assembly"
        ]
        for key, track in p["tracks"].items():
            other = q["tracks"][key]
            self.assertNotEqual(track["start"], other["start"])
            self.assertEqual(dict(track, start=0), dict(other, start=0))
            first = assembly.pose(track, 0)
            for a, b in zip(first, self.plan["tracks"][key]["keys"][0], strict=True):
                self.assertAlmostEqual(a, b, places=5)
            self.assertEqual(
                assembly.pose(track, track["start"] + track["steps"]), assembly.IDENTITY
            )
        self.assertEqual(self.data, self.original)

    def test_smooth_final_axis_and_deceleration(self):
        for direction, axis in assembly.DIRECTIONS.items():
            with self.subTest(direction=direction):
                s = assembly.generate(
                    self.data, "external", 24, directions={"L": direction}
                )[0]
                assembly.validate(s)
                tr = s["assembly"]["tracks"]["L"]
                tail = [
                    assembly.pose(tr, tr["start"] + tr["steps"] * f / 100)
                    for f in range(81, 101)
                ]
                for row in tail:
                    self.assertEqual(row[3], 0)
                    for v, a in zip(row[:3], axis, strict=True):
                        if not a:
                            self.assertAlmostEqual(v, 0, places=10)
                        else:
                            self.assertLessEqual(v * a, 0)
                speed = [math.dist(a, b) for a, b in itertools.pairwise(tail)]
                self.assertTrue(all(a > b > 0 for a, b in itertools.pairwise(speed)))

    def test_dial_smooth_sampling(self):
        s = d2v.load(d2v.DEMO.with_name("assembly.json"))["shots"][0]
        p = s["assembly"]
        self.assertEqual(p["version"], 2)
        for fps in (12, 24, 25, 30, 60):
            frames = round(s["seconds"] * fps)
            assembly.validate(dict(s, frames=frames))
            ticks = [f * p["frames"] / frames for f in range(frames)]
            active = [0] * frames
            for key, tr in p["tracks"].items():
                poses = [assembly.pose(tr, t) for t in ticks]
                deltas = [math.dist(a, b) for a, b in itertools.pairwise(poses)]
                self.assertEqual(poses[-1], assembly.IDENTITY)
                for i, d in enumerate(deltas):
                    active[i] += int(d > 0)
                    if tr["start"] < ticks[i] < tr["start"] + tr["steps"]:
                        self.assertGreater(d, 0)
                if fps == 24 and key == "Dial":
                    self.assertLess(
                        max(abs(a[3] - b[3]) for a, b in itertools.pairwise(poses)),
                        10.1,
                    )
                if fps == 24 and key == "Circuit":
                    self.assertLess(
                        max(abs(a[0] - b[0]) for a, b in itertools.pairwise(poses)),
                        0.38,
                    )
            self.assertEqual(max(active), 1)

    @unittest.skipUnless(shutil.which("node"), "Node required for WebGL sampler parity")
    def test_preview_sampler_matches_blender(self):
        cases = []
        for axis in assembly.DIRECTIONS:
            s = assembly.generate(self.data, "external", 24, directions={"S": axis})[0]
            tr = s["assembly"]["tracks"]["S"]
            cases.append(
                [tr, [tr["start"] + tr["steps"] * i / 200 for i in range(-1, 202)]]
            )
        module = Path(__file__).resolve().parents[1] / "studio/web/motion.js"
        script = """
        import {readFileSync} from 'node:fs';
        const source=readFileSync(process.argv[1],'utf8');
        const {continuousPose}=await import('data:text/javascript,'+encodeURIComponent(source));
        console.log(JSON.stringify(JSON.parse(readFileSync(0,'utf8')).map(
           ([track,ticks])=>ticks.map(t=>continuousPose(track,t)))));
        """
        result = subprocess.check_output(
            ["node", "--input-type=module", "-e", script, str(module)],
            input=json.dumps(cases),
            text=True,
        )
        for (tr, ticks), rows in zip(cases, json.loads(result), strict=True):
            for tick, row in zip(ticks, rows, strict=True):
                self.assertLess(math.dist(row, assembly.pose(tr, tick)), 1e-10)

    def test_smooth_validation(self):
        for field, value in [
            ("steps", 0),
            ("pivot", []),
            ("peak", float("inf")),
            ("keys", [[0] * 4] * 2),
        ]:
            shot = assembly.generate(self.data, "external", 24)[0]
            shot["assembly"]["tracks"]["S"][field] = value
            with self.assertRaises(ValueError):
                assembly.validate(shot)
        with self.assertRaises(ValueError):
            assembly.generate(self.data, "external", 24, motion="unsupported")
        with self.assertRaises(ValueError):
            assembly.validate(
                dict(assembly.generate(self.data, "external", 24)[0], frames=12)
            )
        shots = assembly.generate(
            self.data, "external", 24, hero_seconds=2.75, blur=True
        )
        self.assertEqual(
            len(assembly.generate(self.data, "external", 24, hero_seconds=0)), 1
        )
        self.assertEqual(shots[1]["seconds"], 2.75)
        self.assertTrue(shots[0]["assembly"]["blur"])

    def test_rapid_large_model(self):
        info = {
            "parts": [
                {
                    "uid": str(i),
                    "object": f"p{i}",
                    "parent": None,
                    "bounds": [[0, 0, i / 2000], [0.3, 0.2, i / 2000 + 0.02]],
                }
                for i in range(2112)
            ]
        }
        for seconds in (5, 10, 15):
            shots = assembly.generate(
                info,
                "external",
                24,
                total=seconds,
                motion="rapid",
                directions={"8": "+X"},
            )
            self.assertAlmostEqual(sum(s["seconds"] for s in shots), seconds)
            p = shots[0]["assembly"]
            self.assertEqual(sum(p["batches"]), 2111)
            self.assertEqual(p["baseMembers"], ["p0"])
            self.assertEqual(p["tracks"]["8"]["direction"], "+X")
            self.assertEqual(p["order"], list(map(str, range(1, 2112))))
            self.assertEqual(
                p["frames"] + round(shots[1]["seconds"] * 24), seconds * 24
            )
            if seconds == 10:
                self.assertEqual(p["batches"], [191] + [192] * 10)
            for fps in (12, 24, 30, 60):
                assembly.validate(
                    dict(shots[0], frames=round(shots[0]["seconds"] * fps))
                )
            groups = assembly.compact_rig(p)
            self.assertLess(len(groups["order"]), 100)
            self.assertEqual(
                sorted(n for tr in groups["tracks"].values() for n in tr["members"]),
                sorted(f"p{i}" for i in range(1, 2112)),
            )
            pos = 0
            prev = -1
            for size in p["batches"]:
                tracks = [p["tracks"][k] for k in p["order"][pos : pos + size]]
                self.assertEqual(len({(t["start"], t["steps"]) for t in tracks}), 1)
                start = tracks[0]["start"]
                self.assertGreater(start, prev)
                prev = start + tracks[0]["steps"]
                self.assertLess(prev, p["frames"])
                for tr in tracks:
                    self.assertEqual(
                        assembly.pose(tr, p["frames"] - 1), assembly.IDENTITY
                    )
                pos += size

    def test_only_declared_batch_overlap_is_accepted(self):
        s = assembly.generate(
            self.data, "external", 24, 3, motion="rapid", order=["S", "L"]
        )[0]
        p = s["assembly"]
        self.assertEqual(p["order"], ["S", "L"])
        a, b = [p["tracks"][key] for key in p["order"]]
        b.update(start=a["start"], steps=a["steps"])
        with self.assertRaises(ValueError):
            assembly.validate(s)
        p["batches"] = [2]
        assembly.validate(s)
        for bad in (None, [True, 1], [], [3], [0, 2]):
            with self.assertRaises(ValueError):
                assembly.validate(dict(s, assembly=dict(p, batches=bad)))
        b["steps"] -= 1
        with self.assertRaises(ValueError):
            assembly.validate(s)
        del p["batches"]
        with self.assertRaises(ValueError):
            assembly.validate(s)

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
