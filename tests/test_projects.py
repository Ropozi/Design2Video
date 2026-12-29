"""Project migrations, roundtrips, rendering boundaries and stale review safety."""

import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from design2video.scripts import d2v, projects
from studio import server


class ProjectTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for name, obj in (("HOME", self.root), ("TASKS", unittest.mock.Mock())):
            ctx = patch.object(server, name, obj)
            ctx.start()
            self.addCleanup(ctx.stop)
        self.basic = {"model": "demo", "shots": [{"id": "wide", "seconds": 2}]}

    def test_migration_is_idempotent(self):
        old = copy.deepcopy(self.basic)
        p = projects.migrate(old)
        self.assertEqual(p, projects.migrate(p))
        self.assertEqual(old, self.basic)
        self.assertEqual(p["schemaVersion"], 1)
        self.assertEqual(p["shots"][0]["width"], [7.4] * 2)
        with self.assertRaises(ValueError):
            projects.migrate(dict(self.basic, schemaVersion=2))

    def test_all_templates_roundtrip(self):
        for name in projects.TEMPLATES:
            with self.subTest(name=name):
                raw = server.read(d2v.DEMO.with_name(name + ".json"))
                p = server.dispatch("/api/template", {"template": name})
                for i, shot in enumerate(raw["shots"]):
                    for k, v in shot.items():
                        self.assertEqual(p["shots"][i][k], v)
                for k, v in raw.items():
                    if k != "shots":
                        self.assertEqual(p[k], v)
                record = server.save_project({"project": p})
                saved = server.read(
                    self.root / "projects" / record["id"] / "project.json"
                )
                # Keep this serialization test independent of Blender. The CPU
                # render smoke test exercises the real preview and evidence check.
                with (
                    patch.object(server, "preview") as preview,
                    patch.object(server.product, "check_render") as check_render,
                ):
                    job = server.enqueue({"mode": "film", "project": saved})
                    if saved.get("product"):
                        preview.assert_called_once_with(saved["model"])
                        check_render.assert_called_once_with(
                            {**saved, "model_sha256": saved["model"]},
                            preview.return_value,
                        )
                self.assertEqual(
                    p, server.read(self.root / "jobs" / job["id"] / "project.json")
                )
                z = (
                    self.root
                    / "exports"
                    / server.bundle(saved)["url"].split("/")[-1]
                    / "project.zip"
                )
                with ZipFile(z) as archive:
                    self.assertEqual(archive.namelist(), ["project.json"])
                    back = json.loads(archive.read("project.json"))
                self.assertEqual(p, back)
                path = self.root / "back.json"
                server.write(path, back)
                cli = d2v.load(path)
                self.assertEqual(projects.migrate(cli), p)

    def test_reject_external_reads(self):
        for data in (
            {"font": "x.ttf"},
            {"brand": {"sans": "x.ttf"}},
            {"hdri": {"path": "file.exr"}},
            {"out": "somewhere"},
            {"model": "../../outside.glb"},
            {
                "shots": [
                    dict(
                        self.basic["shots"][0],
                        jury={"stage": "sketch", "title": "A", "drawing": "x.png"},
                    )
                ]
            },
        ):
            with self.subTest(key=str(data)), self.assertRaises(ValueError):
                server.checked({**self.basic, **data})
        with self.assertRaises(ValueError):
            server.dispatch("/api/template", {"template": "../secret"})

    def test_cli_transfer_includes_only_owned_model(self):
        key = "b" * 32
        home = self.root / "models" / key
        home.mkdir(parents=True)
        (home / "source.obj").write_bytes(b"o fixture")
        (home / "private.txt").write_bytes(b"ignore")
        p = dict(self.basic, model=key)
        package = server.bundle(p)
        with ZipFile(
            self.root / "exports" / package["url"].split("/")[-1] / "project.zip"
        ) as archive:
            self.assertEqual(sorted(archive.namelist()), ["model.obj", "project.json"])
            archive.extractall(self.root / "unpacked")
        cli = d2v.load(self.root / "unpacked" / "project.json")
        self.assertEqual(Path(cli["model"]).read_bytes(), b"o fixture")
        self.assertEqual(p["model"], key)

    def test_migrate_file_and_keep_source(self):
        src = self.root / "旧稿.json"
        target = self.root / "copy" / "新稿.json"
        server.write(src, dict(self.basic, model="part.obj"))
        (self.root / "part.obj").write_bytes(b"o test")
        before = src.read_bytes()
        args = [str(src), "-o", str(target)]
        projects.convert(args, d2v.load)
        self.assertEqual(src.read_bytes(), before)
        self.assertEqual(Path(d2v.load(target)["model"]), self.root / "part.obj")
        with self.assertRaises(ValueError):
            projects.convert(args, d2v.load)

    def test_director_keeps_overlay_and_framing(self):
        info = {
            "parts": [
                {
                    "object": "Case",
                    "bounds": [[-2, -1, 0], [2, 1, 1]],
                    "role": "housing",
                }
            ],
            "dimensions": [4, 2, 1],
        }
        with patch.object(server, "preview", return_value=info):
            p = projects.migrate(self.basic)
            old = server.auto_plan({"project": p, "part": "Case"})
            self.assertEqual(old[2]["framing"]["part"], "Case")
            self.assertEqual(old[2]["overlays"][0]["text"], "Case")
            for kind in ("competition", "study", "listening", "product"):
                data = server.plan_film(
                    {
                        "project": p,
                        "kind": kind,
                        "length": 1.2 if kind == "study" else 0.35,
                        "brief": {"title": "Test", "problem": "Why", "solution": "How"},
                    }
                )
                if kind == "competition":
                    self.assertEqual(data["shots"][1]["jury"]["note"], "Why")
                elif kind != "product":
                    self.assertEqual(data["space"]["set"], kind)
                self.assertEqual(data["schemaVersion"], 1)

    def test_proof_and_repair_reject_stale_shots(self):
        p = projects.migrate(self.basic)
        s = p["shots"][0]
        s["framing"] = {"purpose": "overview", "part": None}
        s["width"] = [1, 1]
        job = server.enqueue({"mode": "proof", "project": p, "shot": "wide"})
        folder = self.root / "jobs" / job["id"]
        (folder / "board" / "wide").mkdir(parents=True)
        server.write(
            folder / "board" / "model.json",
            {"parts": [{"object": "a", "bounds": [[-2, -1, 0], [2, 1, 1]]}]},
        )
        server.write(folder / "board" / "wide" / "checks.json", [{"issues": ["crop"]}])
        server.write(
            folder / "info.json", dict(job, state="done", checks={"wide": ["crop"]})
        )
        fixed = server.repair({"id": job["id"], "project": p})
        self.assertEqual(fixed["changed"], ["wide"])
        self.assertGreater(fixed["project"]["shots"][0]["width"][0], 1)
        self.assertEqual(s["width"], [1, 1])
        with self.assertRaisesRegex(ValueError, "已更改"):
            server.repair({"id": job["id"], "project": fixed["project"]})
