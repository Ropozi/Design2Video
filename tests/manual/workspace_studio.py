"""Scene workspace, interaction, persistence and actual video export. Run from the repository root with Playwright Chromium."""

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

root = Path(tempfile.mkdtemp(prefix="d2v-workspace-"))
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
            click('[data-lib="models"]')
            click('[data-action="switch:demo"]')
            expect(page.locator("#name")).to_have_text("Dial 桌面旋钮")
            page.locator("#busy").wait_for(state="hidden", timeout=50000)
            click("#workspace")
            expect(page.locator("#scenePanel")).to_be_visible()
            area = page.locator("#canvas").bounding_box()
            for direction in (1, -1):
                x = area["x"] + area["width"] * (0.5 - direction * 0.39)
                y = area["y"] + area["height"] * 0.10
                page.mouse.move(x, y)
                page.mouse.down()
                page.mouse.move(
                    x + direction * area["width"] * 0.78,
                    y + area["height"] * 0.8,
                    steps=4,
                )
                page.mouse.up()
                assert not page.locator(".subline small").inner_text().startswith("0 /")
            click("#explode")
            expect(page.locator(".lane")).to_have_count(5)
            r = page.locator("#trackRuler").bounding_box()
            page.mouse.click(r["x"] + r["width"] * 0.51, r["y"] + 10)
            page.wait_for_timeout(500)
            snap("workbench")
            print("workspace ready", errors)

            def drag(locator, dx, dy):
                b = locator.bounding_box()
                x, y = b["x"] + b["width"] / 2, b["y"] + b["height"] / 2
                page.mouse.move(x, y)
                page.mouse.down()
                page.mouse.move(x + dx, y + dy, steps=4)
                page.mouse.up()
                page.wait_for_timeout(180)

            drag(page.locator("#gizmo g[data-axis='0'] path").first, 48, -10)
            expect(page.locator(".lane").first.locator("[data-key]")).to_have_count(3)
            print("axis drag", page.locator('[data-v="0"]').input_value())
            drag(page.locator(".lane").first.locator('[data-key="1"]'), -80, 0)
            drag(page.locator("#bezier circle").first, 0, -35)
            print(
                "key and interpolation",
                page.locator(".lane")
                .first.locator('[data-key="1"]')
                .get_attribute("title"),
                page.locator("#bezier circle").first.get_attribute("cy"),
            )
            click("#rotate")
            snap("rotation")
            for j, value in [(9, "1.16"), (4, "19"), (6, "1.25")]:
                el = page.locator(f'[data-v="{j}"]')
                el.fill(value)
                el.press("Enter")
                el.blur()
            page.locator('[data-v="4"]').blur()
            click("#layers")
            page.locator("#layerName").fill("按键")
            click("#addLayer")
            expect(page.locator(".treeName").first).to_contain_text("按键")
            click('[data-op="rename"]')
            page.locator("#layerName").fill("按键组")
            page.locator("#layerName").press("Enter")
            expect(page.locator(".treeName").first).to_contain_text("按键组")
            click("#solo")
            snap("isolated")
            click("#solo")
            click("#structure")
            grip = page.locator('.treeName[title="Grip"]').first
            grip.click()
            page.locator('.treeName[title="Tray"]').first.click(modifiers=["Control"])
            expect(page.locator(".subline small")).to_contain_text("2 /")
            click("#lockParts")
            expect(page.locator(".subline small")).to_contain_text("0 /")
            click("#layers")
            click("#structure")
            grip.locator("..").locator('[data-op="lock"]').click()
            grip.click()
            click("#hideParts")
            click("#reveal")
            click("#hideParts")
            page.locator("#quality").select_option("light")
            box = page.locator("#canvas").bounding_box()
            x, y = box["x"] + box["width"] * 0.45, box["y"] + box["height"] * 0.42
            for button in ("right", "middle"):
                page.mouse.move(x, y)
                page.mouse.down(button=button)
                page.mouse.move(x + 55, y + 12, steps=3)
                page.mouse.up(button=button)
            page.mouse.wheel(0, -120)
            expect(page.locator("#viewTools")).to_be_visible()
            click("#homeView")
            click('#navCube [title="顶视图"]')
            click("#fit")
            page.keyboard.press("Tab")
            expect(page.locator("body")).to_have_class(re.compile("zen"))
            page.keyboard.press("Tab")
            click("#fullscreen")
            page.wait_for_timeout(500)
            assert page.evaluate("!!document.fullscreenElement")
            click("#fullscreen")
            print("navigation layers visibility ok")
            expect(page.locator("#saved")).to_have_text("已保存")
            page.reload(wait_until="networkidle")
            page.locator("#busy").wait_for(state="hidden", timeout=45000)
            click("#workspace")
            page.locator("#take").select_option("1")
            expect(page.locator(".lane")).to_have_count(5)
            expect(page.locator(".lane").first.locator("[data-key]")).to_have_count(3)
            click('[data-select="0"]')
            click("#layers")
            expect(page.locator(".treeName").first).to_contain_text("按键")
            snap("reopened")
            print("reopen ok", errors)
            assert not errors
            click("#export")
            page.locator("#res").select_option("960x540")
            page.locator("#samples").fill("3")
            click('[data-action="submit:film"]')
            item = page.locator(".dlgitem").first
            item.locator("a[download]").wait_for(timeout=240000)
            with page.expect_download() as download:
                item.locator("a[download]").click()
            download.value.save_as(root / "tracks.mp4")
            click("#close")
            cfg = json.loads(
                next(home.glob("jobs/*/project.json")).read_text(encoding="utf8")
            )
            track = cfg["shots"][1]["tracks"][0]
            assert cfg["sceneState"]["hidden"] == ["Grip"]
            assert cfg["sceneState"]["locked"] == ["Tray"]
            assert track["pivot"][0] == 1.16
            assert track["keys"][1]["v"][4] == 19 and track["keys"][1]["v"][6] == 1.25
            assert track["keys"][1]["ease"][0] > 0
            print("render snapshot and actual export", flush=True)
            click("#structure")
            page.locator('.treeName[title="Tray"]').first.locator("..").locator(
                '[data-op="lock"]'
            ).click()
            click("#reveal")
            click("#build")
            expect(page.locator(".assemblyRow")).to_have_count(5)
            click('[data-action="buildAssembly"]')
            expect(page.locator(".lane")).to_have_count(5)
            expect(page.locator("#take option")).to_have_count(4)
            first = page.locator(".lane").first.locator("[data-key]").last
            before = first.get_attribute("title")
            drag(first, -32, 0)
            assert first.get_attribute("title") != before
            expect(page.locator("#saved")).to_have_text("已保存")
            assert not errors
            print("assembly timing edited", flush=True)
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
