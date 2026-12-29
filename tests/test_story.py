"""Offline director, model boundary and reference timing regressions."""

import copy
import json
import unittest
from contextlib import nullcontext
from unittest.mock import patch

from design2video.scripts import local_director, projects, reference, story


class StoryTest(unittest.TestCase):
    def setUp(self):
        self.p = projects.migrate(
            {
                "model": "demo",
                "shots": [
                    {
                        "id": f"s{i}",
                        "name": n,
                        "seconds": 3,
                        "yaw": [-8, 10],
                        "pitch": [30, 20],
                        "width": [6, 5],
                    }
                    for i, n in enumerate(("开场", "旋钮滚花", "整机"))
                ],
            }
        )
        self.info = {
            "parts": [
                {
                    "object": "Case",
                    "bounds": [[-2, -1, 0], [2, 1, 1]],
                    "role": "housing",
                }
            ]
        }

    def plan(self, text, **kw):
        return story.variants(self.p, self.info, text, **kw)["options"]

    def test_scoped(self):
        old = copy.deepcopy(self.p)
        opts = self.plan("只把第二镜改成低机位慢推，延长一秒")
        self.assertEqual(len(opts), 3)
        for result in opts:
            a, b, c = result["project"]["shots"]
            self.assertEqual([a, c], old["shots"][::2])
            self.assertEqual(b["pitch"], [12, 12])
            self.assertEqual(b["seconds"], 4)
            self.assertGreater(*b["width"])
        self.assertEqual(old, self.p)

    def test_lock_and_transition(self):
        a, b, _c = self.p["shots"]
        a["locked"] = True
        b["transition"] = {"frames": 6, "type": "crossfade"}
        for o in self.plan("十二秒暖色产品片，突出滚花"):
            shots = o["project"]["shots"]
            self.assertEqual(shots[0], a)
            self.assertEqual(shots[1]["transition"], b["transition"])
            self.assertEqual(sum(round(s["seconds"] * 24) for s in shots), 294)
        for prompt in (
            "首镜延长一秒",
            "只有3秒",
            "第二镜和第三镜拉远",
            "第九镜静止",
            "增加0秒",
            "飞翔吧",
        ):
            with self.subTest(prompt=prompt), self.assertRaises(ValueError):
                self.plan(prompt)
        with self.assertRaises(ValueError):
            self.plan("第二镜拉远", scope="shot", index=2)

    def test_preserve(self):
        for o in self.plan("10秒，保持机位，保持风格"):
            for s in o["project"]["shots"]:
                self.assertEqual(s["yaw"], [-8, 10])
                self.assertNotIn("style", s)
        for o in self.plan("不要环绕"):
            for s in o["project"]["shots"]:
                self.assertEqual(*s["yaw"])

    def test_new_import(self):
        self.p["shots"] = self.p["shots"][:1]
        opts = self.plan("12秒白棚")
        self.assertGreater(len(opts[0]["summary"]), 1)
        self.assertEqual(opts[0]["frames"], 288)
        self.assertEqual(len(self.p["shots"]), 1)

    def test_cuts(self):
        size = reference.WIDTH * reference.HEIGHT * 3
        stats = reference.measure(bytes(size * 5) + b"\xff" * size * 10)
        self.assertEqual(stats["cuts"], [1])
        self.assertEqual(stats["durations"], [1, 2])
        reference.validate(stats)
        self.assertGreater(story.cadence(stats, 3)[2], story.cadence(stats, 3)[0])
        self.assertEqual(self.plan("12秒", ref=stats)[0]["frames"], 288)
        with self.assertRaises(ValueError):
            self.plan("第二镜慢推", ref=stats)
        with self.assertRaises(ValueError):
            reference.validate(dict(stats, cuts=[2]))
        with self.assertRaises(ValueError):
            reference.measure(bytes(size * 2))

    def test_local_constraints(self):
        model = {"name": "qwen3:14b", "size": 10**9, "details": {"format": "gguf"}}
        bad = {
            "style": "classic",
            "move": "push",
            "angle": "high",
            "pace": "fast",
            "focus": 1,
            "note": "",
            "priority": "balance",
            "shots": [],
        }
        responses = [{"models": [model]}, {"message": {"content": json.dumps(bad)}}]
        self.p["model"] = "secret.obj"
        with (
            patch.object(
                local_director, "local_server", return_value=nullcontext(1234)
            ),
            patch.object(local_director, "request", side_effect=responses) as call,
        ):
            with self.assertRaisesRegex(ValueError, "格式无效"):
                self.plan("蓝色", engine="local")
            self.assertNotIn("secret.obj", str(call.call_args))
        with patch.object(local_director, "infer", side_effect=ValueError("无模型")):
            with self.assertRaisesRegex(ValueError, "无模型"):
                self.plan("低机位", engine="local")
            self.plan("低机位", engine="rules")
