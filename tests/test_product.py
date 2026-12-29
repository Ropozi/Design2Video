"""Evidence selection, model revisions, scope and locked plans."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from design2video.scripts import d2v, director, product, projects
from studio import server


def inventory():
    return {
        "parts": [
            {
                "uid": f"id-{i}",
                "object": f"B{i}",
                "parent": "Shared name",
                "role": "housing",
                "bounds": [
                    [i // 10 + i % 10 * 0.01, 0, 0],
                    [i // 10 + i % 10 * 0.01 + 0.02, 0.01, 0.1],
                ],
            }
            for i in range(40)
        ]
    }


class ProductTests(unittest.TestCase):
    def setUp(self):
        self.info = inventory()
        self.p = product.analyze(self.info, "custom", "Demo")
        self.cfg = {
            "model": "custom",
            "product": self.p,
            "size": [1280, 720],
            "fps": 24,
            "samples": 2,
        }
        self.f = {
            "id": "one",
            "claim": "Feature A",
            "status": "confirmed",
            "evidence": {"kind": "part", "ids": ["id-0", "id-1"]},
        }
        self.p["features"] = [
            self.f,
            {
                "id": "two",
                "claim": "IP68",
                "status": "pending",
                "evidence": {"kind": "text", "ids": []},
            },
        ]

    def test_unknown_feature_never_uses_ranked_fallback(self):
        with self.assertRaisesRegex(ValueError, "绑定"):
            director.plan(
                {**self.cfg, "product": None},
                self.info,
                {"features": [{"text": "防水等级"}]},
                15,
            )

    def test_candidates_and_omission(self):
        self.assertEqual([len(s["members"]) for s in self.p["states"]], [10] * 4)
        plan, skips = product.plan(self.cfg, self.info, 15)
        self.assertEqual([x["id"] for x in skips], ["two"])
        self.assertNotIn("IP68", json.dumps(plan["shots"]))
        shot = plan["shots"][1]
        self.assertEqual(shot["framing"]["targets"], ["B0", "B1"])
        self.assertEqual(sum(round(s["seconds"] * 24) for s in plan["shots"]), 360)
        product.check_render(plan, self.info)
        shot["framing"]["targets"] = ["B3"]
        with self.assertRaises(ValueError):
            product.check_render(plan, self.info)

    def test_no_implicit_confirmation(self):
        module = self.p["modules"][0]
        self.f["evidence"] = {"kind": "module", "ids": [module["id"]]}
        with self.assertRaises(ValueError):
            product.plan(self.cfg, self.info, 15)
        module["status"] = "confirmed"
        plan, _ = product.plan(self.cfg, self.info, 15, competition=True)
        self.assertEqual(len(plan["shots"][1]["framing"]["targets"]), 40)
        self.assertEqual(plan["shots"][1]["jury"]["title"], "Feature A")

    def test_different_geometry_stale_even_if_names_equal(self):
        self.assertEqual(self.p, product.analyze(self.info, "custom", old=self.p))
        new = product.analyze(self.info, "replaced", old=self.p)
        self.assertEqual(new["features"][0]["status"], "stale")
        self.assertEqual(self.f["status"], "confirmed")
        newinfo = copy.deepcopy(self.info)
        newinfo["parts"][1]["uid"] = "id-0"
        with self.assertRaisesRegex(ValueError, "冲突"):
            product.inventory(newinfo)

    def test_states_and_global_visibility(self):
        a, b = self.p["states"][:2]
        for entry in (a, b):
            entry["status"] = "confirmed"
        self.f["evidence"] = {"kind": "state", "ids": [a["id"], b["id"]]}
        self.cfg["sceneState"] = {"hidden": ["B0"]}
        plan, _ = product.plan(self.cfg, self.info, 10)
        x, y = plan["shots"][1:3]
        self.assertEqual(x["yaw"], y["yaw"])
        self.assertEqual(x["width"], y["width"])
        self.assertNotEqual(x["target"], y["target"])
        self.assertNotIn("B0", x["visibleParts"])
        self.assertFalse(set(x["visibleParts"]) & set(y["visibleParts"]))
        self.p["activeState"] = a["id"]
        with self.assertRaises(ValueError):
            product.plan(self.cfg, self.info, 10)
        self.f["evidence"] = {"kind": "part", "ids": ["id-1"]}
        plan, _ = product.plan(self.cfg, self.info, 10)
        self.assertTrue(
            all(s["visibleParts"] == x["visibleParts"] for s in plan["shots"])
        )
        self.assertEqual(len(self.info["parts"]), 40)

    def test_state_assembly(self):
        a = self.p["states"][0]
        a["status"] = "confirmed"
        self.p["activeState"] = a["id"]
        with (
            patch.object(server, "preview", return_value=self.info),
            patch.object(server, "profile_source", return_value="custom"),
        ):
            shots = server.assembly_plan(dict(self.cfg, seconds=10, motion="rapid"))
        tr = shots[0]["assembly"]
        names = tr["baseMembers"] + [
            n for t in tr["tracks"].values() for n in t["members"]
        ]
        self.assertEqual(sorted(names), [f"B{i}" for i in range(10)])
        self.assertEqual(set(shots[1]["visibleParts"]), set(names))
        self.assertEqual(
            len(
                product.events(
                    {
                        "shots": [
                            dict(s, frames=round(s["seconds"] * 24)) for s in shots
                        ],
                        "fps": 24,
                    }
                )["events"]
            ),
            11,
        )

    def test_locked_replan(self):
        plan, _ = product.plan(self.cfg, self.info, 15)
        shot = plan["shots"][1]
        shot.update(locked=True, yaw=[16, 18])
        updated, _ = product.plan(plan, self.info, 21)
        self.assertEqual(updated["shots"][1], shot)
        self.assertEqual(sum(s["seconds"] for s in updated["shots"]), 21)
        plan["product"]["features"][0]["evidence"]["ids"] = ["id-4"]
        with self.assertRaisesRegex(ValueError, "锁定"):
            product.plan(plan, self.info, 21)

    def test_studio_exchange_and_migration(self):
        old = {"shots": [{"id": "intro", "seconds": 2}], "model": "demo"}
        self.assertEqual(projects.migrate(old)["schemaVersion"], 1)
        with (
            tempfile.TemporaryDirectory() as folder,
            patch.object(server, "HOME", Path(folder)),
        ):
            sample = server.dispatch("/api/template", {"template": "product-profile"})
            key = server.save_project({"project": sample})["id"]
            saved = server.read(Path(folder) / "projects" / key / "project.json")
            self.assertEqual(saved, sample)
            pack = server.bundle(saved)
            with ZipFile(
                Path(folder) / "exports" / pack["url"].split("/")[-1] / "project.zip"
            ) as z:
                reopened = json.loads(z.read("project.json"))
            self.assertEqual(reopened, sample)
            self.assertEqual(reopened["schemaVersion"], 2)
            self.assertEqual(len(reopened["product"]["features"]), 3)

    def test_cache_ignores_descriptions_not_visibility(self):
        plan, _ = product.plan(self.cfg, self.info, 15)
        plan["model_sha256"] = "a" * 64
        s = plan["shots"][1]
        old = d2v.geometry(plan, s)
        self.assertEqual(
            old, d2v.geometry(plan, dict(s, reason="different", overlays=[]))
        )
        self.assertNotEqual(old, d2v.geometry(plan, dict(s, visibleParts=["B0"])))
