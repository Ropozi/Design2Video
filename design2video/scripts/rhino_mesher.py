"""Use the locally licensed Rhino 8 installation in an isolated Windows process."""

import os
import subprocess
import sys
import tempfile
from pathlib import Path


def installation():
    if os.name != "nt":
        return None
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\McNeel\Rhinoceros\8.0\Install"
        ) as key:
            system = Path(winreg.QueryValueEx(key, "Path")[0])
    except OSError:
        system = Path(os.environ["ProgramFiles"]) / "Rhino 8" / "System"
    if (system / "RhinoCommon.dll").is_file() and (system / "Rhino.exe").is_file():
        return system
    return None


def generate(source, ids, quality, r):
    """Return a disposable 3dm with one mesh named by each original geometry GUID."""
    system = installation()
    if not system:
        raise ValueError("未找到本机 Windows Rhino 8，无法自动补网格")
    compiler = (
        Path(os.environ["WINDIR"]) / "Microsoft.NET/Framework64/v4.0.30319/csc.exe"
    )
    if not compiler.is_file():
        raise ValueError("缺少 Windows .NET Framework 4 编译器")
    with tempfile.TemporaryDirectory(prefix="d2v-mesh-") as temp:
        root = Path(temp)
        code = Path(__file__).resolve().with_name("RhinoMesher.cs")
        if getattr(sys, "frozen", False):
            code = Path(sys._MEIPASS) / "design2video/scripts/RhinoMesher.cs"
        exe = root / "mesher.exe"
        requests = root / "ids.txt"
        result = root / "generated.3dm"
        requests.write_text("\n".join(sorted(ids)), encoding="ascii")
        options = {
            "cwd": root,
            "creationflags": subprocess.CREATE_NO_WINDOW,
            "stdin": subprocess.DEVNULL,
            "stdout": subprocess.PIPE,
            "stderr": subprocess.STDOUT,
        }
        try:
            build = subprocess.run(
                [
                    str(compiler),
                    "/nologo",
                    "/platform:x64",
                    "/target:exe",
                    "/r:" + str(system / "RhinoCommon.dll"),
                    "/out:" + str(exe),
                    str(code),
                ],
                check=False,
                timeout=60,
                **options,
            )
            if build.returncode:
                raise ValueError("本机 Rhino 网格助手编译失败，请检查 Rhino 8 安装")
            env = {
                **os.environ,
                "PATH": str(system) + os.pathsep + os.environ.get("PATH", ""),
            }
            run = subprocess.run(
                [
                    str(exe),
                    str(system),
                    str(Path(source).resolve()),
                    str(requests),
                    str(result),
                    quality,
                ],
                check=False,
                timeout=900,
                env=env,
                **options,
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError("Rhino 补网格超时，请检查授权或改用轻量模式") from exc
        except OSError as exc:
            raise ValueError("无法启动本机 Rhino 网格助手") from exc
        if run.returncode or not result.is_file():
            raise ValueError("Rhino 未能生成网格，请检查 Rhino 8 授权和模型几何")
        doc = r.File3dm.Read(str(result))
        if doc is None:
            raise ValueError("无法读取 Rhino 补网格结果")
        return doc
