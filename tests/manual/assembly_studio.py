"""Opt-in browser smoke test. Run from the repository root with Playwright Chromium."""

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

root = Path(tempfile.mkdtemp(prefix="d2v-acceptance-"))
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

        def seek(f):
            r = page.locator("#ruler").bounding_box()
            page.mouse.click(r["x"] + (f + 0.1) * r["width"] / 216, r["y"] + 10)
            page.wait_for_timeout(400)

        def preview(name):
            page.locator("#canvas").screenshot(path=str(root / (name + ".png")))

        try:
            page.goto(url, wait_until="networkidle")
            click('[data-lib="models"]')
            click('[data-action="switch:demo"]')
            expect(page.locator("#name")).to_have_text("Dial 桌面旋钮")
            page.locator("#busy").wait_for(state="hidden", timeout=50000)
            click("#assembly")
            expect(page.locator(".assemblyRow")).to_have_count(5)
            assert page.locator("#assemblyBase").input_value() == "Base"
            motion = page.locator("#assemblyMotion")
            expect(motion).to_have_value("smooth")
            motion.select_option("classic")
            expect(page.locator("#blurRow")).to_be_hidden()
            click('[data-action="buildAssembly"]')
            expect(page.locator(".beats span")).to_have_count(5)
            click("#assembly")
            expect(motion).to_have_value("classic")
            motion.select_option("smooth")
            page.locator("#assemblyBlur").select_option("light")
            page.locator("#assemblyBase").select_option("Circuit")
            assert (
                page.locator(".assemblyRow").first.get_attribute("data-group") == "Base"
            )
            page.locator("#assemblyBase").select_option("Base")
            click('[data-action="buildAssembly"]')
            expect(page.locator(".beats span")).to_have_count(5)
            page.wait_for_timeout(700)
            page.wait_for_timeout(3700)
            snap("studio")
            preview("web-first")
            click("#play")
            page.wait_for_timeout(900)
            click("#play")
            seek(99)
            preview("web-before")
            click("#assembly")
            rows = page.locator(".assemblyRow")
            expect(rows).to_have_count(5)
            rows.nth(2).drag_to(rows.nth(3))
            assert rows.nth(2).get_attribute("data-group") == "Key.001"
            rows.nth(3).locator("select").select_option("-X")
            snap("reorder")
            click('[data-action="buildAssembly"]')
            expect(page.locator("#saved")).to_have_text("已保存")
            page.wait_for_timeout(850)
            page.reload(wait_until="networkidle")
            page.locator("#busy").wait_for(state="hidden", timeout=45000)
            expect(page.locator(".beats span")).to_have_count(5)
            seek(99)
            preview("web-after")
            seek(165)
            preview("web-built")
            seek(215)
            preview("web-hero")
            click("#assembly")
            expect(rows).to_have_count(5)
            assert rows.nth(2).get_attribute("data-group") == "Key.001"
            assert rows.nth(3).locator("select").input_value() == "-X"
            expect(motion).to_have_value("smooth")
            expect(page.locator("#assemblyBlur")).to_have_value("light")
            click("#close")
            print("Preview and reorder persisted", flush=True)
            click("#export")
            page.locator("#res").select_option("960x540")
            page.locator("#samples").fill("4")
            click('[data-action="submit:film"]')
            item = page.locator(".dlgitem").first
            item.locator("a[download]").wait_for(timeout=210000)
            with page.expect_download() as info:
                item.locator("a[download]").click()
            info.value.save_as(root / "reordered.mp4")
            print("Downloaded reordered film", flush=True)
            click("#close")
            click('[data-lib="models"]')
            click('[data-action="switch:demo"]')
            expect(page.locator(".shot")).to_have_count(1)
            click("#export")
            page.locator("#res").select_option("960x540")
            page.locator("#rate").select_option("12")
            page.locator("#samples").fill("2")
            click('[data-action="submit:film"]')
            expect(page.locator(".dlgitem")).to_have_count(2)
            item.locator("a[download]").wait_for(timeout=90000)
            with page.expect_download() as info:
                item.locator("a[download]").click()
            info.value.save_as(root / "legacy.mp4")
            print("Legacy passed", errors, flush=True)
            click("#close")
            click("#import")
            page.locator("#file").set_input_files(
                {
                    "name": "Single.obj",
                    "mimeType": "text/plain",
                    "buffer": b"o One\nv 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n",
                }
            )
            expect(page.locator("#name")).to_have_text("Single")
            page.locator("#busy").wait_for(state="hidden")
            click("#assembly")
            expect(page.locator("#readingParts")).to_have_text("需要分件模型")
            print("Single mesh rejected", flush=True)
            jobs = [
                json.loads(path.read_text(encoding="utf8"))
                for path in home.glob("jobs/*/project.json")
            ]
            exported = next(j for j in jobs if "assembly" in j["shots"][0])
            project = next(
                j
                for j in (
                    json.loads(path.read_text(encoding="utf8"))
                    for path in home.glob("projects/*/project.json")
                )
                if "assembly" in j["shots"][0]
            )
            assert exported["shots"] == project["shots"]
            assert exported["shots"][0]["assembly"]["version"] == 2
            assert exported["shots"][0]["assembly"]["blur"]
            assert exported["shots"][0]["assembly"]["order"] == [
                "Circuit",
                "Body",
                "Key.001",
                "Key",
                "Dial",
            ]
            assert (root / "web-before.png").read_bytes() != (
                root / "web-after.png"
            ).read_bytes()
            print("Verified saved project and render snapshot", flush=True)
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
