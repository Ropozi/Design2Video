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

root = Path(tempfile.mkdtemp(prefix="d2v-product-"))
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
            page.set_default_timeout(60000)
            page.locator("#projectFile").set_input_files(
                str(Path("design2video/assets/product-profile.json").resolve())
            )
            expect(page.locator("#name")).to_have_text("Dial")
            click("#lockStory")
            expect(page.locator("#lockStory")).to_have_text("解锁镜头")
            click("#story")
            page.locator("#requestStory").fill("12 秒暗场，突出旋钮滚花，低机位慢推")
            video = root / "reference.mp4"
            subprocess.run(
                [
                    "ffmpeg",
                    "-loglevel",
                    "error",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=black:s=160x90:d=1",
                    "-f",
                    "lavfi",
                    "-i",
                    "color=c=white:s=160x90:d=2",
                    "-filter_complex",
                    "concat=n=2:v=1:a=0",
                    str(video),
                ],
                check=True,
            )
            page.locator("#refFile").set_input_files(str(video))
            expect(page.locator("#stats")).to_contain_text("1 处硬切", timeout=10000)
            if os.getenv("D2V_LOCAL_TEST"):
                page.locator("#storyEngine").select_option("local")
            click("#generateStory")
            expect(page.locator("#generateStory")).to_be_enabled(timeout=200000)
            expect(page.locator("#proposalTabs button")).to_have_count(3)
            click('[data-option="1"]')
            expect(page.locator("#proposal")).to_contain_text("保留锁定")
            snap("story")
            click("#applyStory")
            click("#undo")
            click("#redo")
            expect(page.locator("#saved")).to_have_text("已保存", timeout=20000)
            page.reload(wait_until="networkidle")
            expect(page.locator("#lockStory")).to_have_text("解锁镜头")
            click('.shot[data-shot="1"]')
            click("#revise")
            page.locator("#requestStory").fill("把第二镜改为俯视，缓慢拉远")
            click("#generateStory")
            expect(page.locator("#proposalTabs button")).to_have_count(3, timeout=30000)
            snap("shot")
            click("#applyStory")
            expect(page.locator("#saved")).to_have_text("已保存", timeout=20000)
            click("#project")
            with page.expect_download() as info:
                click("#bundle")
            info.value.save_as(root / "evidence.zip")
            from zipfile import ZipFile

            with ZipFile(root / "evidence.zip") as archive:
                project = json.loads(archive.read("project.json"))
            shots = project["shots"]
            assert shots[0]["locked"] and shots[1]["pitch"] == [58, 58]
            assert shots[1]["width"][1] > shots[1]["width"][0]
            assert "防水等级" not in json.dumps(shots, ensure_ascii=False)
            click("#close")
            click("#proof")
            link = page.locator(".dlgitem").first.locator("a[download]")
            link.wait_for(timeout=90000)
            with page.expect_download() as out:
                link.click()
            out.value.save_as(root / "proof.jpg")
            print(
                "story, reference, lock, undo/redo, scoped edit, reload + ZIP + real proof",
                errors,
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
