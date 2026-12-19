"""Rhino import diagnostics and partial opt-in. Run from the repository root with Playwright Chromium."""

import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

root = Path(tempfile.mkdtemp(prefix="d2v-rhino-"))
print(root, flush=True)
with socket.socket() as probe:
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
url = f"http://127.0.0.1:{port}/"
home = root / "data"
exe = os.environ.get("D2V_STUDIO_EXE")
launch = [exe] if exe else [sys.executable, "studio/server.py"]
server = subprocess.Popen(
    [
        *launch,
        "--port",
        str(port),
        "--home",
        str(home),
        "--no-browser",
    ],
    stdout=(root / "server.log").open("wb"),
    stderr=subprocess.STDOUT,
)
req = urllib.request.build_opener(urllib.request.ProxyHandler({}))
token = ""
try:
    for _ in range(80):
        if server.poll() is not None:
            raise RuntimeError("server failed")
        try:
            html = req.open(url, timeout=1).read().decode()
            token = re.search('name="studio" content="(.*?)"', html)[1]
            break
        except OSError:
            time.sleep(0.25)
    assert token
    with sync_playwright() as p:
        b = p.chromium.launch(
            executable_path=os.environ.get("D2V_CHROMIUM"),
            headless=True,
            args=["--enable-unsafe-swiftshader", "--no-proxy-server"],
        )
        page = b.new_page(
            viewport={"width": 1440, "height": 900}, accept_downloads=True
        )
        page.set_default_timeout(45000)
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))

        def click(sel):
            page.locator(sel).first.click()

        def snap(n):
            page.screenshot(path=str(root / (n + ".png")))

        try:
            page.goto(url, wait_until="networkidle")
            import rhino3dm as r

            doc = r.File3dm()
            layer = r.Layer()
            layer.Name = "Body"
            doc.Layers.Add(layer)
            m = r.Mesh()
            for x, y in [(0, 0), (1, 0), (0, 1)]:
                m.Vertices.Add(x, y, 0)
            m.Faces.AddFace(0, 1, 2)
            doc.Objects.AddMesh(m)
            doc.Objects.AddBrep(
                r.Brep.CreateFromSphere(r.Sphere(r.Point3d(0, 0, 1), 0.2))
            )
            source = root / "mixed.3dm"
            assert doc.Write(str(source), 8)
            before = source.read_bytes()
            click("#import")
            page.locator("#meshQuality").select_option("embedded")
            page.locator("#file").set_input_files(str(source))
            expect(page.locator("#partialImport")).to_be_visible(timeout=45000)
            expect(page.locator("#dialogBody")).to_contain_text("缺失 1 件")
            with page.expect_download() as report:
                click("#saveReport")
            report.value.save_as(root / "diagnostics.json")
            data = json.loads((root / "diagnostics.json").read_text(encoding="utf8"))
            assert data["usable"] == 1 and len(data["errors"]) == 1
            click("#partialImport")
            expect(page.locator("#name")).to_have_text("mixed", timeout=45000)
            expect(page.locator("#dialogTitle")).to_have_text("3DM 导入报告")
            click("#close")
            page.locator("#busy").wait_for(state="hidden", timeout=45000)
            click('[data-lib="models"]')
            expect(page.locator("#rhinoDiagnostics")).to_contain_text("缺失 1")
            snap("partial")
            assert source.read_bytes() == before
            print(
                "strict rejection, explicit partial import and local diagnostic verified",
                flush=True,
            )
            assert not errors
        except Exception:
            print(errors, page.locator("body").inner_text()[-550:], flush=True)
            snap("failure")
            raise
        finally:
            b.close()
finally:
    try:
        req.open(
            urllib.request.Request(
                url + "api/quit", data=b"{}", headers={"X-Studio": token}
            )
        ).read()
        server.wait(timeout=6)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        server.terminate()
