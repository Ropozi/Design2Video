import copy
import hashlib
import http.client
import queue
import tempfile
import threading
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

from studio import server


class StudioTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        for name, value in (("HOME", self.home), ("TASKS", queue.Queue())):
            p = patch.object(server, name, value)
            p.start()
            self.addCleanup(p.stop)
        self.project = server.read(server.WEB / "sample.json")

    def test_open_saved_project(self):
        record = server.save_project({"project": self.project})
        self.assertEqual(server.recent("projects")[0]["id"], record["id"])
        self.assertEqual(
            server.read(self.home / "projects" / record["id"] / "project.json"),
            self.project,
        )
        self.project["name"] = "Revised"
        server.save_project(dict(record, project=self.project))
        self.assertEqual(len(server.recent("projects")), 1)
        self.assertEqual(server.recent("projects")[0]["name"], "Revised")

    def test_queue_snapshot_and_cancel(self):
        record = server.enqueue({"mode": "film", "project": self.project})
        self.project["shots"][0]["seconds"] = 2
        self.assertEqual(
            server.read(self.home / "jobs" / record["id"] / "project.json")["shots"][0][
                "seconds"
            ],
            4,
        )
        self.assertEqual(record["total"], 336)
        server.dispatch("/api/cancel", record)
        self.assertEqual(server.jobs()[0]["state"], "cancelled")
        with self.assertRaises(ValueError):
            server.dispatch("/api/cancel", record)

    def test_local_models_only(self):
        for update in [
            {"model": "missing.glb"},
            {"hdri": {"path": "outside.exr"}},
            {"brand": {"logo": "link.png"}},
            {"shots": []},
            {"size": [1281, 720]},
        ]:
            with self.subTest(update=update), self.assertRaises(ValueError):
                server.checked({**self.project, **update})
        with self.assertRaises(ValueError):
            server.upload("obj", b"mtllib other.mtl")
        with self.assertRaises(ValueError):
            server.upload("glb", b"invalid")
        with self.assertRaises(ValueError):
            server.upload("zip", b"invalid")

    def test_stream_rhino(self):
        content = b"3D Geometry File Format" + bytes(90)
        with (
            patch.object(server, "BLOCK_SIZE", 8),
            patch.object(server, "preview") as preview,
        ):
            stream = BytesIO(content)
            item = server.receive_rhino(stream, len(content))
            preview.assert_called_once_with(item["key"])
            self.assertEqual(item["key"], hashlib.sha256(content).hexdigest()[:32])
            self.assertEqual(Path(server.source(item["key"])).read_bytes(), content)
            self.assertEqual(server.receive_rhino(BytesIO(content), len(content)), item)

    def test_incomplete_rhino(self):
        with self.assertRaises(ValueError):
            server.receive_rhino(BytesIO(b"truncated"), 100)
        with self.assertRaises(ValueError):
            server.receive_rhino(BytesIO(), server.RHINO_LIMIT + 1)
        self.assertEqual(list((self.home / "models").iterdir()), [])

    def test_auto_plan_by_part(self):
        info = {
            "parts": [
                {
                    "object": "Switch",
                    "role": "control",
                    "bounds": [[0, 0, 0], [1, 1, 1]],
                },
                {
                    "object": "Case",
                    "role": "housing",
                    "bounds": [[-2, -1, 0], [2, 1, 1]],
                },
            ]
        }
        original = copy.deepcopy(self.project)
        with patch.object(server, "preview", return_value=info):
            shots = server.auto_plan(
                {"project": self.project, "part": "Switch", "seconds": 30}
            )
        self.assertEqual(self.project, original)
        self.assertEqual(len(shots), 6)
        self.assertEqual(shots[2]["name"], "Switch")
        self.assertEqual(sum(s["seconds"] for s in shots), 30)
        self.assertTrue(all("target" in shot for shot in shots))

    def test_page_and_seek(self):
        httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        client = http.client.HTTPConnection("127.0.0.1", httpd.server_port, timeout=5)
        self.addCleanup(client.close)
        client.request("GET", "/")
        page = client.getresponse()
        self.assertIn(server.TOKEN.encode(), page.read())
        client.request("GET", "/orris.mp4", headers={"Range": "bytes=0-63"})
        response = client.getresponse()
        self.assertEqual(response.status, 206)
        self.assertEqual(len(response.read()), 64)
        with patch.object(server, "dispatch") as dispatch:
            for headers in (
                {},
                {"X-Studio": "wrong"},
                {"Origin": "null", "X-Studio": server.TOKEN},
            ):
                client.request("POST", "/api/save", body=b"{}", headers=headers)
                with client.getresponse() as denied:
                    self.assertEqual(denied.status, 403)
                    self.assertTrue(denied.read())
            dispatch.assert_not_called()
