"""Build a Windows onedir distribution with Python, Pillow and rhino3dm."""

import shutil
import subprocess
import sys
from importlib.metadata import distribution
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "build" / "windows"
NAME = "Design2Video Studio"
SCRIPTS = ROOT / "design2video/scripts"


def main():
    if sys.platform != "win32":
        raise SystemExit(
            "Run on Windows in a clean environment with PyInstaller and requirements.txt"
        )
    args = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--windowed",
        "--onedir",
        "--name",
        NAME,
        "--icon",
        str(ROOT / "studio/studio.ico"),
        "--distpath",
        str(OUT),
        "--workpath",
        "build/freeze",
        "--specpath",
        "build",
        "--paths",
        str(SCRIPTS),
        "--hidden-import",
        "rhino3dm",
        "--add-data",
        str(ROOT / "studio/web") + ":studio/web",
        "--add-data",
        str(ROOT / "design2video/assets") + ":design2video/assets",
        "--add-data",
        str(SCRIPTS / "*.py") + ":design2video/scripts",
        "--add-data",
        str(SCRIPTS / "RhinoMesher.cs") + ":design2video/scripts",
        "studio/server.py",
    ]
    subprocess.run(args, check=True, cwd=ROOT)
    release = OUT / NAME
    shutil.copy2(ROOT / "LICENSE", release)
    shutil.copy2(ROOT / "studio/README.md", release / "Studio.md")
    shutil.copy2(ROOT / "studio/ASSEMBLY.md", release / "ASSEMBLY.md")
    shutil.copy2(ROOT / "studio/WORKSPACE.md", release / "WORKSPACE.md")
    shutil.copy2(ROOT / "studio/PROJECTS.md", release / "PROJECTS.md")
    notice = release / "licenses"
    notice.mkdir(exist_ok=True)
    shutil.copy2(Path(sys.base_prefix) / "LICENSE.txt", notice / "Python.txt")
    for name in (
        "Pillow",
        "rhino3dm",
        "pyinstaller",
        "numpy",
        "pypdf",
        "defusedxml",
        "pywin32",
    ):
        dist = distribution(name)
        for file in dist.files or ():
            if file.as_posix().endswith(".dist-info/LICENSE"):
                (notice / name).mkdir(exist_ok=True)
                shutil.copy2(dist.locate_file(file), notice / name / "LICENSE")
            if ".dist-info/licenses/" in file.as_posix():
                destination = (
                    notice / name / file.as_posix().split(".dist-info/licenses/")[1]
                )
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(dist.locate_file(file), destination)
    for file in (ROOT / "studio/web").glob("LICENSE*"):
        shutil.copy2(file, notice)
    archive = shutil.make_archive(
        str(OUT / "Design2Video-Studio-Windows-x64"), "zip", root_dir=OUT, base_dir=NAME
    )
    print(release / (NAME + ".exe"))
    if __package__:
        from .desktop import refresh_if_enabled
    else:
        from desktop import refresh_if_enabled
    refresh_if_enabled(archive, ROOT)


if __name__ == "__main__":
    main()
