"""Studio project exchange and actual rendering. Run from the repository root with Playwright Chromium."""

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

root = Path(tempfile.mkdtemp(prefix="d2v-project-"))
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
        page.on("pageerror", lambda e: (print(e), errors.append(str(e))))

        def click(sel):
            page.locator(sel).first.click()

        def snap(n):
            page.screenshot(path=str(root / (n + ".png")))

        try:
            page.goto(url, wait_until="networkidle")
            click("#direct")
            click("#templateTab")
            snap("templates")
            click("#tpl-competition")
            expect(page.locator(".shot")).to_have_count(8)
            expect(page.locator("#total")).to_have_text("00:24:00")
            page.locator("#busy").wait_for(state="hidden", timeout=60000)
            click('.shot[data-shot="4"]')
            click("#shotSettings")
            expect(page.locator("#cutPart")).to_have_value("Body")
            page.locator("#storyTitle").fill("结构验证")
            page.locator("#travel1").fill("0.67")
            snap("editor")
            click("#acceptShot")
            expect(page.locator("#modal")).not_to_be_visible()
            expect(page.locator("#saved")).to_have_text("已保存")
            click("#project")
            with page.expect_download() as info:
                click("#bundle")
            info.value.save_as(root / "project.zip")
            click("#close")
            from zipfile import ZipFile

            with ZipFile(root / "project.zip") as archive:
                project = json.loads(archive.read("project.json"))
                assert archive.namelist() == ["project.json"]
                assert project["schemaVersion"] == 1 and project["shots"][4]["section"][
                    "travel"
                ] == [-0.04, 0.67]
                assert project["shots"][4]["jury"]["title"] == "结构验证"
                assert project["shots"][2]["transition"]["frames"] == 12
            page.reload(wait_until="networkidle")
            expect(page.locator("#total")).to_have_text("00:24:00")
            click('.shot[data-shot="4"]')
            r = page.locator("#ruler").bounding_box()
            page.mouse.click(r["x"] + r["width"] * 0.535, r["y"] + 8)
            page.wait_for_timeout(900)
            snap("studio")
            click("#proof")

            def download(name):
                link = page.locator(".dlgitem").first.locator("a[download]")
                link.wait_for(timeout=180000)
                with page.expect_download() as info:
                    link.click()
                info.value.save_as(root / name)
                click("#close")

            download("cutaway.jpg")
            print(
                "template, transition, edit, ZIP, reopen and proof passed", flush=True
            )
            click("#direct")
            page.locator("#planTitle").fill("Dial")
            page.locator("#planDuration").fill("6")
            page.locator("#problem").fill("可见性")
            page.locator("#feature").fill("主控旋钮")
            page.locator("#planPart").select_option("Cap")
            click("#makePlan")
            expect(page.locator(".shot")).to_have_count(4, timeout=20000)
            expect(page.locator("#saved")).to_have_text("已保存")
            click("#project")
            with page.expect_download() as info:
                click('[data-action="down"]')
            info.value.save_as(root / "auto.json")
            click("#close")
            auto = json.loads((root / "auto.json").read_text(encoding="utf8"))
            detail = auto["shots"][2]
            assert (
                detail["framing"]["part"] == "Cap"
                and detail["overlays"][0]["text"] == "主控旋钮"
            )
            print("director metadata preserved", flush=True)
            click("#export")
            page.locator("#res").select_option("960x540")
            page.locator("#rate").select_option("12")
            page.locator("#samples").fill("3")
            click('[data-action="submit:film"]')
            download("auto.mp4")
            print("film passed", flush=True)
            # Force a crop, then request a real Blender check and apply its fix.
            field = page.locator('[data-number="width"]')
            field.fill("0.5")
            field.blur()
            click("#proof")
            first = page.locator(".dlgitem").first
            first.locator('[data-action^="repair:"]').wait_for(timeout=90000)
            first.locator('[data-action^="repair:"]').click()
            expect(page.locator("#modal")).not_to_be_visible()
            assert float(field.input_value()) > 1
            click("#proof")
            download("repaired.jpg")
            print("framing audit and repair passed", flush=True)
            page.locator("#projectFile").set_input_files(
                str(Path("design2video/assets/listening.json").resolve())
            )
            expect(page.locator("#name")).to_have_text("orris", timeout=10000)
            expect(page.locator("#directorTools")).to_contain_text("听音室")
            click("#shotSettings")
            expect(page.locator("#storyTitle")).to_have_value("Orris")
            snap("room")
            click("#close")
            click("#proof")
            download("room.jpg")
            print("spatial import & render", errors, flush=True)
            external = {
                "model": "part.obj",
                "shots": [{"id": "body", "seconds": 1}],
                "name": "关联测试",
            }
            imported = root / "external.json"
            imported.write_text(json.dumps(external), encoding="utf8")
            page.locator("#projectFile").set_input_files(str(imported))
            page.locator("#bindFile").set_input_files(
                {
                    "name": "part.obj",
                    "mimeType": "text/plain",
                    "buffer": b"o Part\nv 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n",
                }
            )
            expect(page.locator("#name")).to_have_text("关联测试", timeout=30000)
            click("#project")
            with page.expect_download() as info:
                click("#bundle")
            info.value.save_as(root / "external.zip")
            with ZipFile(root / "external.zip") as archive:
                assert set(archive.namelist()) == {"model.obj", "project.json"}
                assert json.loads(archive.read("project.json"))["model"] == "model.obj"
            print("relink and model bundle passed", flush=True)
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
