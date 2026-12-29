"""Studio appearance, layout and interaction checks. Run from the repository root with Playwright Chromium."""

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

root = Path(tempfile.mkdtemp(prefix="d2v-ui-"))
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
            page.set_default_timeout(45000)
            expect(page.locator(".shot")).to_have_count(5)
            expect(page.locator("#moves button")).to_have_count(5)
            expect(page.locator("#understand")).to_be_enabled(timeout=45000)

            def layout():
                return page.evaluate(
                    """()=>Object.fromEntries(["header",".viewbar","#transport","#libBody","#insBody","#directorTools"].map(s=>{const a=document.querySelector(s);return [s,[a.scrollWidth-a.clientWidth,a.scrollHeight-a.clientHeight]]}))"""
                )

            for w, h in (
                (1536, 960),
                (1366, 768),
                (1280, 720),
                (1920, 1080),
                (1024, 768),
            ):
                page.set_viewport_size({"width": w, "height": h})
                page.wait_for_timeout(350)
                sizes = layout()
                print(w, sizes, flush=True)
                snap("dark" + str(w))
                assert all(x <= 2 for x, y in sizes.values())
            page.set_viewport_size({"width": 1536, "height": 960})
            stamp = page.locator("#now").inner_text()
            click("#theme")
            page.wait_for_timeout(300)
            snap("silver")
            bar = page.locator("#leftGrip")
            width = page.locator("#library").bounding_box()["width"]
            bar.press("ArrowRight")
            assert page.locator("#library").bounding_box()["width"] > width
            bar.press("Home")
            assert page.locator("#library").bounding_box()["width"] == width
            click("#leftPanel")
            expect(page.locator("#library")).to_be_hidden()
            click("#rightPanel")
            expect(page.locator("#inspector")).to_be_hidden()
            click("#leftPanel")
            click("#rightPanel")
            click("#gallery")
            click("#gridToggle")
            expect(page.locator("#gridGuide")).to_be_visible()
            click("#motionToggle")
            expect(page.locator("#moves")).to_be_hidden()
            assert stamp == page.locator("#now").inner_text()
            click("#gridToggle")
            click("#motionToggle")
            click("#gallery")
            click("#fullscreen")
            expect(page.locator("#chapters")).to_be_visible()
            page.wait_for_timeout(250)
            snap("focus")
            click("#fullscreen")
            expect(page.locator("#chapters")).to_be_hidden()
            assert stamp == page.locator("#now").inner_text()
            click("#story")
            page.fill("#requestStory", "12秒暗场，突出细节，低机位慢推")
            click("#generateStory")
            expect(page.locator("#proposalTabs button")).to_have_count(3, timeout=30000)
            page.wait_for_timeout(350)
            snap("director")
            click("#close")
            click("#import")
            page.wait_for_timeout(300)
            snap("import")
            click("#close")
            click("#export")
            expect(page.locator("#res")).to_be_visible()
            page.wait_for_timeout(300)
            expect(page.locator("#filmLength")).to_contain_text("336 帧")
            snap("export")
            click("#close")
            page.reload(wait_until="domcontentloaded")
            expect(page.locator("#theme")).to_have_attribute("aria-pressed", "true")
            expect(page.locator("#understand")).to_be_enabled(timeout=45000)
            click("#moves button:nth-child(2)")
            expect(page.locator("#shotName")).to_have_value("旋钮特写")
            curve = page.locator(".motionChart polyline").get_attribute("points")
            page.select_option("#ease", "linear")
            assert (
                page.locator(".motionChart polyline").get_attribute("points") != curve
            )
            click("#undo")
            expect(page.locator("#ease")).to_have_value("cinematic")
            click("#workspace")
            expect(page.locator("#scenePanel")).to_be_visible()
            page.wait_for_timeout(500)
            snap("scene")
            print("appearance OK")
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
