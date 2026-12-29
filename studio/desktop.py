"""Optional per-user Windows desktop shortcut for builds of this checkout."""

import hashlib
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from zipfile import ZipFile

NAME = "Design2Video Studio"
PORT = 18725

# Use the Windows known folder, including redirected and OneDrive desktops.
LINK_SCRIPT = r"""
$ErrorActionPreference = "Stop"
$desktop = [Environment]::GetFolderPath("DesktopDirectory")
$path = Join-Path $desktop "Design2Video Studio.lnk"
$shell = New-Object -ComObject WScript.Shell
if (Test-Path -LiteralPath $path) {
    $old = $shell.CreateShortcut($path)
    if ([IO.Path]::GetFileName($old.TargetPath) -ne "Design2Video Studio.exe") {
        throw "The desktop shortcut points to another program."
    }
    $backup = Join-Path $env:D2V_LINK_ROOT "previous-shortcut.lnk"
    if ($old.TargetPath -ne $env:D2V_LINK_EXE) {
        Copy-Item -LiteralPath $path -Destination $backup -Force
    }
}
$link = $shell.CreateShortcut($path)
$link.TargetPath = $env:D2V_LINK_EXE
$link.Arguments = $env:D2V_LINK_ARGS
$link.WorkingDirectory = Split-Path -Parent $env:D2V_LINK_EXE
$link.IconLocation = $env:D2V_LINK_EXE + ",0"
$link.Description = "Design2Video Studio v" + $env:D2V_LINK_VERSION
$link.WindowStyle = 1
$link.Save()
$check = $shell.CreateShortcut($path)
if ($check.TargetPath -ne $env:D2V_LINK_EXE -or $check.Arguments -ne $env:D2V_LINK_ARGS) {
    throw "Shortcut verification failed."
}
"""


def install_build(archive, local):
    """Install a locally built distribution outside build/, never replace a running executable."""
    archive = Path(archive)
    with archive.open("rb") as stream:
        stamp = hashlib.file_digest(stream, "sha256").hexdigest()[:12]
    base = local / "Programs" / "Design2Video"
    base.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive) as z:
        html = (
            z.read(f"{NAME}/_internal/studio/web/index.html")
            .decode("utf8")
            .replace("\r\n", "\n")
        )
        match = re.search(r"<small>v(\d+\.\d+\.\d+)</small>", html)
        if not match or f"{NAME}/{NAME}.exe" not in z.namelist():
            raise ValueError("Expected a versioned Design2Video Windows build")
        version = match[1]
        folder = base / f"{version}-{stamp}"
        exe = folder / NAME / (NAME + ".exe")
        if not folder.exists():
            with tempfile.TemporaryDirectory(dir=base) as tmp:
                z.extractall(tmp)
                folder.mkdir()
                shutil.move(str(Path(tmp) / NAME), str(folder / NAME))
        if (
            not exe.is_file()
            or (exe.parent / "_internal/studio/web/index.html").read_text(
                encoding="utf8"
            )
            != html
        ):
            raise ValueError("Incomplete local installation")
    home = local / "Design2Video" / "Studio-Current"
    home.mkdir(parents=True, exist_ok=True)
    powershell = (
        Path(os.environ["SystemRoot"])
        / "System32/WindowsPowerShell/v1.0/powershell.exe"
    )
    subprocess.run(
        [str(powershell), "-NonInteractive", "-NoProfile", "-Command", LINK_SCRIPT],
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
        env={
            **os.environ,
            "D2V_LINK_EXE": str(exe),
            "D2V_LINK_VERSION": version,
            "D2V_LINK_ROOT": str(base),
            "D2V_LINK_ARGS": f'--port {PORT} --home "{home}"',
        },
    )
    print(f"Desktop shortcut updated to v{version}: {exe}")


def refresh_if_enabled(archive, root):
    local = Path(os.environ["LOCALAPPDATA"])
    preference = local / "Design2Video" / "desktop-checkout.txt"
    if (
        preference.is_file()
        and Path(preference.read_text(encoding="utf-8-sig").strip()) == root
    ):
        install_build(archive, local)
