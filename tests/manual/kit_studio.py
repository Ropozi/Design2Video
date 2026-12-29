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
            import struct

            files = []
            for i, name in enumerate(("底座", "顶盖", "旋钮")):
                z = (0, 30, 10)[i]
                r = (30, 12, 15)[i]
                top = (10, 34, 30)[i]
                v = [
                    (x, y, h)
                    for h in (z, top)
                    for x, y in [(-r, -r), (r, -r), (r, r), (-r, r)]
                ]
                faces = [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7)]
                for j in range(4):
                    k = (j + 1) % 4
                    faces.extend([(j, k, j + 4), (k, k + 4, j + 4)])
                path = root / (name + ".stl")
                path.write_bytes(
                    bytes(80)
                    + struct.pack("<I", 12)
                    + b"".join(
                        struct.pack("<12fH", 0, 0, 0, *v[a], *v[b], *v[c], 0)
                        for a, b, c in faces
                    )
                )
                files.append(str(path))
            click("#story")
            page.locator("#storyEngine").select_option("cloud")
            expect(page.locator("#secret")).to_be_visible()
            snap("cloud")
            click("#close")
            click("#import")
            page.locator("#file").set_input_files(files)
            manual = root / "装配.txt"
            manual.write_text("固定底座，从左装入旋钮，最后放上顶盖", encoding="utf8")
            page.locator("#kitDoc").set_input_files(str(manual))
            snap("kit")
            click("#kitSubmit")
            expect(page.locator("#modal")).not_to_be_visible(timeout=25000)
            click("#assembly")
            click("#parseManual")
            expect(page.locator("#manualResult")).to_contain_text("所有零件")
            expect(page.locator(".assemblyRow").first).to_contain_text("旋钮")
            expect(page.locator(".assemblyRow select").first).to_have_value("+X")
            page.locator("#restOK").check()
            snap("manual")
            click('[data-action="buildAssembly"]')
            expect(page.locator(".shot")).to_have_count(2, timeout=10000)
            expect(page.locator("#saved")).to_have_text("已保存")
            page.reload(wait_until="networkidle")
            expect(page.locator(".shot")).to_have_count(2)
            snap("assembled")
            click("#project")
            with page.expect_download() as info:
                click("#bundle")
            info.value.save_as(root / "evidence.zip")
            from zipfile import ZipFile

            with ZipFile(root / "evidence.zip") as archive:
                project = json.loads(archive.read("project.json"))
            shots = project["shots"]
            plan = shots[0]["assembly"]
            assert plan["tracks"][plan["order"][0]]["direction"] == "+X"
            click("#close")
            click("#proof")
            link = page.locator(".dlgitem").first.locator("a[download]")
            link.wait_for(timeout=90000)
            with page.expect_download() as out:
                link.click()
            out.value.save_as(root / "proof.jpg")
            print("kit assembly passed", flush=True)
            click("#close")
            bulk = []
            for i in range(100):
                path = root / f"Part_{i}.stl"
                path.write_bytes(Path(files[0]).read_bytes())
                bulk.append(str(path))
            click("#import")
            page.locator("#file").set_input_files(bulk)
            click("#kitSubmit")
            expect(page.locator("#name")).to_contain_text("100 件", timeout=45000)
            click("#assembly")
            expect(page.locator("#assemblyCount")).to_have_text("99 组", timeout=15000)
            expect(page.locator("#restRow")).to_contain_text("重合")
            snap("bulk")
            print("100 STL objects passed", flush=True)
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
