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
            click('[data-lib="models"]')
            click('[data-action="switch:demo"]')
            expect(page.locator("#name")).to_have_text("Dial 桌面旋钮")
            click("#understand")
            expect(page.locator("#groupList article")).to_have_count(6, timeout=30000)
            group = page.locator("#groupList article").filter(has_text="Dial").first
            group.locator('[data-op="pick"]').click()
            expect(page.locator("#selectionCount")).to_have_text("选中 100 件")
            group.locator('[data-op="confirm"]').click()
            snap("modules")
            click('[data-tab="features"]')
            click("#newClaim")
            page.locator("#claims input").first.fill("滚花边缘")
            page.locator("#claims .evidence").first.select_option("module")
            page.locator("#claims .target").first.select_option(index=1)
            click("[data-bind]")
            click("#newClaim")
            page.locator("#claims input").last.fill("防水等级待查")
            snap("features")
            click("#planProfile")
            expect(page.locator(".proposal")).to_have_count(3)
            expect(page.locator("#dialogBody")).to_contain_text("跳过")
            snap("plan")
            click("#applyProfile")
            expect(page.locator(".shot")).to_have_count(3, timeout=20000)
            expect(page.locator("#saved")).to_have_text("已保存", timeout=20000)
            page.reload(wait_until="networkidle")
            click("#understand")
            expect(page.locator("#claims article")).to_have_count(2, timeout=25000)
            click("#exitProfile")
            click("#project")
            with page.expect_download() as info:
                click("#bundle")
            info.value.save_as(root / "evidence.zip")
            from zipfile import ZipFile

            with ZipFile(root / "evidence.zip") as archive:
                project = json.loads(archive.read("project.json"))
            assert project["schemaVersion"] == 2
            assert len(project["shots"][1]["framing"]["targets"]) == 100
            assert "防水等级" not in json.dumps(project["shots"], ensure_ascii=False)
            click("#close")
            click('.shot[data-shot="1"]')
            click("#proof")
            link = page.locator(".dlgitem").first.locator("a[download]")
            link.wait_for(timeout=90000)
            with page.expect_download() as out:
                link.click()
            out.value.save_as(root / "proof.jpg")
            print(
                "profile authored, unconfirmed claim excluded, reload + ZIP + real proof",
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
