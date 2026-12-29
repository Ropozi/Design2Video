"""Design2Video Studio: one-user, loopback-only editor and render queue."""

import argparse
import copy
import hashlib
import json
import mimetypes
import os
import queue
import re
import secrets
import shutil
import struct
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import uuid
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

FROZEN = bool(getattr(sys, "frozen", False))
ROOT = Path(sys._MEIPASS) if FROZEN else Path(__file__).resolve().parents[1]
WEB = ROOT / "studio" / "web"
sys.path.insert(0, str(WEB.parents[1] / "design2video" / "scripts"))
import assembly
import d2v
import director
import gateway
import keyframes
import kit
import product
import projects
import reference
import story

if FROZEN:
    d2v.HERE = ROOT / "design2video" / "scripts"
    d2v.WORKER = d2v.HERE / "studio.py"
    d2v.graphics.PROJECT_POINTS = d2v.HERE / "project_points.py"
    d2v.DEMO = d2v.HERE.parent / "assets" / "dial.json"
    if os.name == "nt":
        import ctypes

        ctypes.windll.kernel32.SetDllDirectoryW(None)
        child_process = subprocess.Popen

        class QuietProcess(child_process):
            def __init__(self, *args, **kwargs):
                kwargs.setdefault("creationflags", subprocess.CREATE_NO_WINDOW)
                super().__init__(*args, **kwargs)

        subprocess.Popen = QuietProcess

ID = r"[a-f0-9]{32}"
MODEL = rf"(?:demo|orris|{ID})"
TOKEN = secrets.token_urlsafe(32)
LOCK = threading.RLock()
PREVIEW = threading.Lock()
TASKS = queue.Queue()
HOME = (
    Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local/share"))
    / "Design2Video"
    / "Studio"
)
MODES = {
    "film": "film.mp4",
    "board": "board.jpg",
    "proof": "board.jpg",
    "poster": "cover.png",
}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write(path, data):
    with LOCK:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".part")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
        tmp.replace(path)


def source(key):
    require(isinstance(key, str) and re.fullmatch(MODEL, key), "模型编号无效")
    if key in ("demo", "orris"):
        return key
    folder = HOME / "models" / key
    for ext in ("glb", "obj", "3dm"):
        file = folder / ("source." + ext)
        if file.is_file():
            return str(file)
    raise ValueError("本机缺少此模型，请先重新导入源文件")


def import_options(folder):
    path = folder / "import.json"
    return read(path) if path.is_file() else {"quality": "standard", "partial": False}


def rhino_report(folder):
    report = read(folder / "rhino.json")
    return {
        "usable": len(report["parts"]),
        "generated": report.get("generated", 0),
        "instances": report.get("instances", 0),
        "skipped": len(report["skipped"]),
        "errors": report["errors"],
        "quality": report.get("quality", "embedded"),
        "repair": report.get("repair_error", ""),
    }


class ImportFailure(ValueError):
    def __init__(self, folder):
        self.report = rhino_report(folder)
        n = len(self.report["errors"])
        missing = sum(
            reason == "Missing render mesh" for _, reason in self.report["errors"]
        )
        super().__init__(
            f"可用 {self.report['usable']} 件，{missing} 件缺少渲染网格，{n - missing} 件不支持或无效。"
        )


def preview(key):
    model = source(key)
    folder = HOME / "models" / key
    folder.mkdir(parents=True, exist_ok=True)
    with PREVIEW:
        marker = folder / "ready.json"
        rhino = Path(model).suffix.lower() == ".3dm"
        ready = read(marker) if marker.is_file() else {}
        if (
            not marker.is_file()
            or not (folder / "preview.glb").is_file()
            or ready.get("schema") != 2
            or not (folder / "model.json").is_file()
            or (
                rhino
                and "cacheId" in ready
                and (
                    not (folder / "rhino.bin").is_file()
                    or not (folder / "rhino.json").is_file()
                )
            )
        ):
            marker.unlink(missing_ok=True)
            try:
                d2v.render(
                    {
                        "model": model,
                        "out": str(folder),
                        "mode": "inspect",
                        "web_preview": True,
                        **({"rhino": import_options(folder)} if rhino else {}),
                        "shots": [{"id": "view"}],
                    },
                    None,
                )
            except MemoryError as exc:
                raise ValueError(
                    "解析模型时内存不足，请关闭其他大型项目或导出较轻的网格副本。"
                ) from exc
            except ValueError as exc:
                report = folder / "rhino.json"
                if str(exc).startswith("Rhino import stopped") and report.exists():
                    raise ImportFailure(folder) from exc
                raise
            except subprocess.CalledProcessError as exc:
                report = folder / "rhino.json"
                if report.exists() and read(report).get("errors"):
                    raise ValueError(
                        "3DM 缺少完整渲染网格或包含不支持的对象。请导出网格副本。"
                    ) from exc
                raise ValueError("Blender 无法读取模型，检查文件和网格。") from exc
            require((folder / "preview.glb").stat().st_size > 32, "预览模型为空")
            ready = {"key": key, "schema": 2}
            if rhino:
                digest = hashlib.sha256()
                for name in ("rhino.json", "rhino.bin"):
                    with (folder / name).open("rb") as f:
                        for chunk in iter(lambda: f.read(BLOCK_SIZE), b""):
                            digest.update(chunk)
                with Path(model).open("rb") as f:
                    ready.update(
                        source=hashlib.file_digest(f, "sha256").hexdigest(),
                        cacheId=digest.hexdigest(),
                    )
            write(marker, ready)
        return read(folder / "model.json")


RHINO_LIMIT = 2 * 1024**3
BLOCK_SIZE = 4 * 1024**2


def receive_rhino(stream, size, quality="standard", partial=False):
    """Receive a local file without buffering the whole archive in Python."""
    require(
        quality in ("fast", "standard", "fine", "embedded") and type(partial) is bool,
        "无效的 Rhino 导入选项",
    )
    require(0 < size <= RHINO_LIMIT, "Rhino 3DM 文件为空或超过 2 GiB")
    base = HOME / "models"
    base.mkdir(parents=True, exist_ok=True)
    require(shutil.disk_usage(base).free > size, "本机缓存目录可用磁盘空间不足")
    sha = hashlib.sha256()
    with tempfile.TemporaryDirectory(dir=base, prefix="incoming-") as temp:
        pending = Path(temp) / "source.3dm"
        remaining = size
        with pending.open("wb") as sink:
            while remaining:
                chunk = stream.read(min(BLOCK_SIZE, remaining))
                require(chunk, "传输中断，模型未保存。请重试。")
                sha.update(chunk)
                sink.write(chunk)
                remaining -= len(chunk)
        if quality != "standard" or partial:
            sha.update(f":v1:{quality}:{partial}".encode())
        key = sha.hexdigest()[:32]
        with LOCK:
            folder = base / key
            folder.mkdir(exist_ok=True)
            dest = folder / "source.3dm"
            if not dest.exists() or dest.stat().st_size != size:
                pending.replace(dest)
                (folder / "ready.json").unlink(missing_ok=True)
            write(folder / "import.json", {"quality": quality, "partial": partial})
    cached = (folder / "ready.json").is_file()
    preview(key)
    if (folder / "rhino.json").is_file():
        return {"key": key, "report": rhino_report(folder), "cached": cached}
    return {"key": key}


def upload(ext, data):
    require(ext in ("glb", "obj", "3dm"), "仅支持 GLB、OBJ、3DM")
    if ext == "3dm":
        from io import BytesIO

        return receive_rhino(BytesIO(data), len(data))
    if ext == "obj":
        require(
            not re.search(rb"(?im)^\s*mtllib\b", data),
            "请导入无外部 MTL 的 OBJ，或打包为 GLB",
        )
    if ext == "glb":
        require(
            data[:4] == b"glTF" and len(data) > 20 and data[16:20] == b"JSON",
            "GLB 文件无效",
        )
        meta = json.loads(data[20 : 20 + struct.unpack("<I", data[12:16])[0]])
        for resource in meta.get("buffers", []) + meta.get("images", []):
            require(
                not resource.get("uri") or resource["uri"].startswith("data:"),
                "请使用内嵌贴图与数据的 GLB",
            )
    key = hashlib.sha256(data).hexdigest()[:32]
    folder = HOME / "models" / key
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / ("source." + ext)
    with LOCK:
        if not path.exists():
            path.write_bytes(data)
    return {"key": key, "inventory": preview(key)}


def checked(project):
    project = projects.studio(project)
    model = source(project.get("model"))
    config = copy.deepcopy(project)
    config["model"] = model
    if Path(model).suffix.lower() == ".3dm":
        folder = Path(model).parent
        marker = folder / "ready.json"
        ready = read(marker) if marker.is_file() else {}
        config["rhino"] = import_options(folder)
        if ready.get("cacheId"):
            config["rhino"]["cacheId"] = ready["cacheId"]
    with LOCK:
        path = HOME / "validate.json"
        write(path, config)
        job = d2v.load(path)
    require(
        max(job["size"]) <= 3840 and job["fps"] <= 60 and job["samples"] <= 256,
        "超出工作台渲染规格",
    )
    require(sum(s["frames"] for s in job["shots"]) <= 36000, "工程超过 36000 帧")
    return config


def recent(kind):
    files = sorted(
        (HOME / kind).glob("*/info.json"),
        key=lambda f: f.stat().st_mtime_ns,
        reverse=True,
    )
    return [read(p) for p in files[:100]]


def save_project(data):
    project = projects.studio(data["project"])
    checked(project)
    key = data.get("id") or uuid.uuid4().hex
    require(re.fullmatch(ID, key), "项目编号错误")
    folder = HOME / "projects" / key
    with LOCK:
        write(folder / "project.json", project)
        write(
            folder / "info.json",
            {
                "id": key,
                "name": project["name"],
                "model": project["model"],
                "time": int(time.time()),
            },
        )
    return {"id": key}


def enqueue(data):
    mode = data["mode"]
    require(mode in MODES, "导出类型错误")
    config = checked(data["project"])
    if config.get("product"):
        model = data["project"]["model"]
        product.check_render(
            {**config, "model_sha256": profile_source(model)}, preview(model)
        )
    if mode in ("poster", "proof"):
        require(data["shot"] in {s["id"] for s in config["shots"]}, "镜头编号无效")
    key = uuid.uuid4().hex
    folder = HOME / "jobs" / key
    record = {
        "id": key,
        "mode": mode,
        "name": config["name"],
        "state": "queued",
        "time": int(time.time()),
        "total": sum(round(s["seconds"] * config["fps"]) for s in config["shots"])
        if mode == "film"
        else 1
        if mode == "poster"
        else sum(min(3, round(s["seconds"] * config["fps"])) for s in config["shots"]),
    }
    if mode == "proof":
        shot = next(s for s in config["shots"] if s["id"] == data["shot"])
        record.update(
            shot=shot["id"],
            total=min(3, round(shot["seconds"] * config["fps"])),
            name=config["name"] + " · " + shot["name"],
        )
    if mode == "poster":
        record["shot"] = data["shot"]
        record["frame"] = int(data["frame"])
    write(folder / "project.json", config)
    write(folder / "info.json", record)
    TASKS.put(key)
    return record


def worker():
    while True:
        key = TASKS.get()
        folder = HOME / "jobs" / key
        path = folder / "info.json"
        with LOCK:
            item = read(path)
            if item["state"] != "queued":
                TASKS.task_done()
                continue
            item["state"] = "rendering"
            write(path, item)
        try:
            mode = item["mode"]
            cmd = [
                sys.executable,
                str(d2v.HERE / "d2v.py"),
                "render" if mode == "film" else "board" if mode == "proof" else mode,
                str(folder / "project.json"),
                "-o",
                str(folder),
            ]
            if FROZEN:
                cmd[1] = "--worker"
            if mode in ("board", "proof"):
                cmd.append("--audit")
            if mode == "proof":
                cmd.extend(["--shot", item["shot"]])
            if mode == "poster":
                cmd.extend(["--shot", item["shot"], "--frame", str(item["frame"])])
            with (folder / "render.log").open("wb") as log:
                subprocess.run(
                    cmd,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    check=True,
                    env={
                        **os.environ,
                        "PYTHONUTF8": "1",
                        "D2V_STUDIO_MODELS": str(HOME / "models"),
                    },
                )
            result = (
                folder
                / (
                    "render"
                    if mode == "film"
                    else "board"
                    if mode in ("board", "proof")
                    else "poster/" + item["shot"]
                )
                / MODES[mode]
            )
            require(result.stat().st_size > 0, "未找到成片")
            if mode in ("proof", "board", "film"):
                review = collect_review(folder, result.parent)
                item["warnings"] = review["warnings"]
                item["checks"] = review["checks"]
            item.update(
                state="done",
                result=str(result.relative_to(folder)).replace(chr(92), "/"),
                size=result.stat().st_size,
            )
        except (
            OSError,
            ValueError,
            TypeError,
            KeyError,
            subprocess.SubprocessError,
        ) as exc:
            item.update(state="error", message=str(exc)[:300])
        finally:
            write(path, item)
            TASKS.task_done()


def jobs():
    items = recent("jobs")
    for job in items:
        if job["state"] == "rendering":
            job["count"] = len(list((HOME / "jobs" / job["id"]).glob("*/*/f_*.png")))
    return items


def auto_plan(body):
    project = body["project"]
    config = checked(project)
    inventory = preview(project["model"])
    seconds = body.get("seconds", 30)
    require(type(seconds) is int and 6 <= seconds <= 180, "时长为 6–180 秒")
    title = body.get("title") or project["name"]
    require(isinstance(title, str) and len(title) <= 32, "标题过长")
    brief = {"title": title}
    if body.get("part"):
        brief["features"] = [{"part": body["part"], "text": body["part"]}]
    proposal = director.plan(config, inventory, brief, seconds)
    names = {
        "opening": "开场全景",
        "closing": "产品定格",
        "overview": "整体展示",
        "concept": "造型展示",
    }
    shots = []
    for shot in proposal["shots"]:
        frame = shot["framing"]
        shot["name"] = (frame.get("part") or names.get(frame["purpose"], "细节"))[:70]
        shots.append(shot)
    checked({**project, "shots": shots})
    return shots


def profile_source(model):
    if model in ("demo", "orris"):
        return model
    marker = HOME / "models" / model / "ready.json"
    return read(marker).get("source", model) if marker.exists() else model


def product_action(body):
    cfg = projects.studio(body["project"])
    model = cfg["model"]
    info = preview(model)
    source_id = profile_source(model)
    profile = product.analyze(info, source_id, cfg["name"], cfg.get("product"))
    if body.get("action") == "analyze":
        return {
            "product": profile,
            "missing": len(info.get("errors", [])),
            "count": len(product.inventory(info)),
        }
    require(profile == cfg.get("product"), "模型或模块已变化，请重新确认绑定")
    if body["action"] == "plan":
        cfg["model_sha256"] = source_id
        result, skipped = product.plan(
            cfg, info, body["seconds"], competition=body.get("competition") is True
        )
        checked(result)
        return {"project": result, "skipped": skipped}
    require(body["action"] == "save", "未知产品操作")
    if profile.get("activeState"):
        targets = product.names(
            product.scope(
                profile, info, set(cfg.get("sceneState", {}).get("hidden", []))
            )
        )
        for s in cfg["shots"]:
            if s.get("stateId") == profile["activeState"]:
                continue
            require(
                not any(
                    s.get(k)
                    for k in ("assembly", "tracks", "featureId", "locked", "lineup")
                ),
                "当前镜头与所选状态不兼容，请先预览新分镜",
            )
            s.update(stateId=profile["activeState"], visibleParts=targets)
    checked(cfg)
    product.check_render({**cfg, "model_sha256": source_id}, info)
    return {"project": cfg}


def filter_assembly(body, info):
    p = body.get("product")
    if not p or not p.get("activeState"):
        return info, None
    product.validate(p)
    require(
        p["sourceFingerprint"]
        == product.fingerprint(info, profile_source(body["model"])),
        "模型已变化，请重新确认状态",
    )
    selected = product.names(product.scope(p, info, set(body.get("hidden", []))))
    return product.scoped_info(info, selected), selected


def assembly_plan(body):
    key = body["model"]
    info, selected = filter_assembly(body, preview(key))
    parts = assembly.groups(info, key)
    if body.get("inspect"):
        rows = []
        centers = set()
        for k, g in parts.items():
            row = {"id": k, "name": g["label"], "count": len(g["members"])}
            if re.match(r"^\d{4}_", g["label"]):
                center = tuple(
                    round(a + b, 5) for a, b in zip(*g["bounds"], strict=True)
                )
                if center in centers:
                    row["coincident"] = True
                centers.add(center)
            rows.append(row)
        return rows
    fps = body["fps"]
    require(type(fps) is int and 1 <= fps <= 60, "帧率无效")
    shots = assembly.generate(
        info,
        key,
        fps,
        body["seconds"],
        body.get("base"),
        body.get("order"),
        body.get("directions"),
        body.get("aspect", 16 / 9),
        motion=body.get("motion", "smooth"),
        blur=body.get("blur", False),
        hero_seconds=body.get("heroSeconds"),
    )
    if selected:
        for s in shots:
            s["visibleParts"] = selected
            s["stateId"] = body["product"]["activeState"]
    return shots


def bundle(project):
    """Write an explicit, local CLI transfer copy. Include only this project's model."""
    config = checked(project)
    model = config["model"]
    folder = HOME / "exports" / uuid.uuid4().hex
    folder.mkdir(parents=True)
    result = folder / "project.zip"
    with zipfile.ZipFile(result, "x", allowZip64=True) as z:
        if model not in ("demo", "orris"):
            config["model"] = "model" + Path(model).suffix
            z.write(model, config["model"])
        if "rhino" in config:
            config["rhino"].pop("cacheId", None)
        z.writestr(
            "project.json",
            json.dumps(config, ensure_ascii=False, indent=2).encode("utf8"),
        )
    return {"url": "/api/bundle/" + folder.name, "bytes": result.stat().st_size}


def plan_film(body):
    project = projects.studio(body["project"])
    checked(project)
    seconds = body.get("seconds", 30)
    require(type(seconds) is int and 6 <= seconds <= 180, "时长为 6–180 秒")
    brief = body.get("brief", {})
    require(
        isinstance(brief, dict) and "drawing" not in brief,
        "请使用内置轮廓或在 CLI 指定外部草图",
    )
    info = preview(project["model"])
    mode = body["kind"]
    if project.get("product"):
        require(
            mode in ("product", "competition"),
            "请在产品理解中选择拍摄范围和卖点，保留已有空间设置",
        )
        return product_action(
            {
                "action": "plan",
                "project": project,
                "seconds": seconds,
                "competition": mode == "competition",
            }
        )["project"]
    config = {k: v for k, v in project.items() if k not in ("shots", "space")}
    if mode == "competition":
        result = d2v.pitch.compile_plan(config, info, brief, seconds)
    else:
        require(mode in ("product", "listening", "study"), "未知导演模式")
        if mode != "product":
            space = {
                "set": mode,
                "long_edge_m": body.get("length"),
                "props": body.get("props", True),
            }
            d2v.spatial.layout(space, info)
            config["space"] = space
        result = director.plan(config, info, brief, seconds)
        names = {
            "opening": "开场全景",
            "closing": "产品定格",
            "overview": "整体展示",
            "concept": "造型展示",
        }
        for shot in result["shots"]:
            framing = shot["framing"]
            shot["name"] = (
                framing.get("part") or names.get(framing["purpose"], "细节")
            )[:70]
    result["name"] = brief.get("title") or project["name"]
    result = projects.studio(result)
    checked(result)
    return result


def collect_review(folder, root):
    report = read(root / "report.json")
    checks = {}
    for shot in read(folder / "project.json")["shots"]:
        name = shot["id"]
        path = root / name / "checks.json"
        if path.is_file():
            issues = sorted({issue for row in read(path) for issue in row["issues"]})
            if issues:
                checks[name] = issues
    warnings = report.get("warnings", [])
    for name, item in read(root / "quality.json").items():
        for flag in item.get("flags", []):
            warnings.append(
                f"{name} · 第 {flag['frame']} 帧 · {', '.join(flag['issues'])}"
            )
    return {"warnings": warnings[:50], "checks": checks}


def repair(body):
    require(re.fullmatch(ID, body["id"]), "无效任务")
    folder = HOME / "jobs" / body["id"]
    entry = read(folder / "info.json")
    require(
        entry["state"] == "done" and entry["mode"] in ("board", "proof"),
        "仅支持已完成的分镜复核",
    )
    draft = projects.studio(body["project"])
    config = checked(draft)
    snapshot = read(folder / "project.json")
    original = {s["id"]: s for s in snapshot["shots"]}
    require(
        config["model"] == snapshot["model"]
        and config["size"] == snapshot["size"]
        and config["fps"] == snapshot["fps"]
        and config.get("sceneState") == snapshot.get("sceneState")
        and config.get("space") == snapshot.get("space"),
        "模型、画幅或场景已更改，请重新复核",
    )
    parts = {p["object"]: p for p in read(folder / "board" / "model.json")["parts"]}
    changed = []
    for s in draft["shots"]:
        sid = s["id"]
        if sid not in entry.get("checks", {}):
            continue
        require(s == original[sid], "镜头已更改，请重新复核")
        if director.fix(
            s,
            read(folder / "board" / sid / "checks.json"),
            parts,
            draft["size"][0] / draft["size"][1],
        ):
            changed.append(sid)
    require(changed, "没有可以自动修正的镜头，请手动调整")
    checked(draft)
    return {"project": draft, "changed": changed}


def story_options(body):
    config = projects.studio(body["project"])
    checked(config)
    info = preview(config["model"])
    config["model_sha256"] = profile_source(config["model"])
    result = story.variants(
        config,
        info,
        body.get("prompt"),
        scope=body.get("scope", "film"),
        index=body.get("index", 0),
        engine=body.get("engine", "rules"),
        ref=body.get("reference"),
        requested=body.get("seconds"),
        cloud=body.get("cloud"),
    )
    for option in result["options"]:
        p = option["project"]
        p.pop("model_sha256", None)
        checked(p)
    return result


def analyze_reference(stream, size, ext):
    require(ext in reference.FORMATS, "仅支持 MP4、MOV、M4V 和 WebM")
    require(0 < size <= 512 * 1024**2, "参考片上限 512 MiB")
    with tempfile.TemporaryDirectory(prefix="d2v-ref-") as folder:
        path = Path(folder) / ("reference" + ext)
        with path.open("wb") as sink:
            left = size
            while left:
                chunk = stream.read(min(left, BLOCK_SIZE))
                require(chunk, "参考片传输中断")
                sink.write(chunk)
                left -= len(chunk)
        return reference.analyze(path, d2v.tool("ffmpeg"))


def dispatch(route, body):
    if route == "/api/gateway":
        return gateway.settings(body)
    if route == "/api/instructions":
        return gateway.instructions(body)
    if route == "/api/story":
        return story_options(body)
    if route == "/api/product":
        return product_action(body)
    if route == "/api/explode":
        model = body["model"]
        locked = body.get("locked", [])
        require(keyframes.names(locked), "锁定列表无效")
        info, _ = filter_assembly(body, preview(model))
        return keyframes.explode(info, model, body.get("distance", 1), locked)
    if route == "/api/assembly":
        return assembly_plan(body)
    if route == "/api/direct":
        return auto_plan(body)
    if route == "/api/quit":
        require(not TASKS.unfinished_tasks, "请等待渲染队列完成，再关闭工作台")
        threading.Thread(target=SERVER.shutdown, daemon=True).start()
        return {"ok": True}
    if route == "/api/save":
        return save_project(body)
    if route == "/api/check":
        project = projects.studio(body)
        checked(project)
        return {"valid": True, "project": project}
    if route == "/api/template":
        name = body["template"]
        require(name in projects.TEMPLATES, "未知模板")
        project = projects.studio(read(d2v.DEMO.with_name(name + ".json")))
        checked(project)
        return project
    if route == "/api/director":
        return plan_film(body)
    if route == "/api/bundle":
        return bundle(body["project"])
    if route == "/api/repair":
        return repair(body)
    if route == "/api/queue":
        return enqueue(body)
    if route == "/api/cancel":
        require(re.fullmatch(ID, body["id"]), "无效编号")
        path = HOME / "jobs" / body["id"] / "info.json"
        with LOCK:
            item = read(path)
            require(item["state"] == "queued", "仅可移除等待中的任务")
            item["state"] = "cancelled"
            write(path, item)
        return item
    if route == "/api/preview":
        return preview(body["key"])
    raise ValueError("无效操作")


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Cross-Origin-Resource-Policy", "same-origin")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' blob: data:; style-src 'self' 'unsafe-inline'; connect-src 'self' blob: data:; worker-src blob:; frame-ancestors 'none'; base-uri 'none'",
        )
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def reply(self, data, code=200, mime="application/json"):
        if not isinstance(data, bytes):
            data = json.dumps(data, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def file(self, path, attachment=False):
        if not path.is_file():
            return self.send_error(404)
        size = path.stat().st_size
        start, end = 0, size - 1
        partial = re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range", ""))
        if partial:
            start = int(partial[1])
            end = min(end, int(partial[2] or end))
            if start > end:
                return self.send_error(416)
        self.send_response(206 if partial else 200)
        self.send_header("Accept-Ranges", "bytes")
        if partial:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        if attachment:
            self.send_header(
                "Content-Disposition",
                'attachment; filename="D2V-'
                + path.parents[1].name[:8]
                + "-"
                + path.name
                + '"',
            )
        mime = {
            ".js": "text/javascript",
            ".glb": "model/gltf-binary",
            ".mp4": "video/mp4",
            ".css": "text/css",
        }.get(path.suffix)
        self.send_header(
            "Content-Type",
            mime or mimetypes.guess_type(path.name)[0] or "application/octet-stream",
        )
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        with path.open("rb") as f:
            f.seek(start)
            while start <= end:
                chunk = f.read(min(256 * 1024, end - start + 1))
                if not chunk:
                    break
                self.wfile.write(chunk)
                start += len(chunk)

    def forbidden(self):
        self.send_error(403)
        # On Windows a close with unread POST data can reset the connection
        # before the client receives the denial. Discard at most one small
        # buffer after rejecting. Never parse or dispatch the request body.
        if self.command == "POST":
            try:
                size = int(self.headers.get("Content-Length", "0"))
                if 0 < size <= 8192:
                    self.connection.settimeout(0.25)
                    self.rfile.read1(size)
            except (ValueError, OSError):
                return

    def handle_api(self, post):
        addr = f"127.0.0.1:{self.server.server_port}"
        if (
            self.headers.get("Host") != addr
            or self.headers.get("Origin", f"http://{addr}") != f"http://{addr}"
        ):
            return self.forbidden()
        url = urlsplit(self.path)
        route = url.path
        if post:
            if self.headers.get("X-Studio") != TOKEN:
                return self.forbidden()
            size = int(self.headers.get("Content-Length", "0"))
            if route == "/api/import/kit":
                require(0 < size <= 150 * 1024**2, "零件合计上限 150 MiB")
                return self.reply(upload("glb", kit.unpack(self.rfile.read(size))))
            if route == "/api/manual":
                require(0 < size <= 10 * 1024**2, "说明文件上限 10 MiB")
                return self.reply(
                    {
                        "text": kit.document(
                            self.rfile.read(size), self.headers.get("X-Document", "")
                        )
                    }
                )
            if route == "/api/reference":
                return self.reply(
                    analyze_reference(
                        self.rfile, size, self.headers.get("X-Reference-Ext", "")
                    )
                )
            if route == "/api/import/3dm":
                return self.reply(
                    receive_rhino(
                        self.rfile,
                        size,
                        self.headers.get("X-Mesh-Quality", "standard"),
                        self.headers.get("X-Partial") == "yes",
                    )
                )
            match = re.fullmatch("/api/import/(glb|obj)", route)
            require(
                0 < size <= (150 * 1024 * 1024 if match else 2 * 1024 * 1024),
                "文件为空或超过大小限制",
            )
            data = self.rfile.read(size)
            return self.reply(
                upload(match[1], data) if match else dispatch(route, json.loads(data))
            )
        if route == "/":
            return self.reply(
                (WEB / "index.html")
                .read_bytes()
                .replace(b"STUDIO_TOKEN", TOKEN.encode()),
                mime="text/html; charset=utf-8",
            )
        if route == "/api/ping":
            return self.reply({"app": "Design2Video Studio"})
        if route == "/api/status":
            available = {}
            for name in ("blender", "ffmpeg", "ffprobe"):
                try:
                    d2v.tool(name)
                    available[name] = True
                except ValueError:
                    available[name] = False
            return self.reply(
                {
                    "tools": available,
                    "projects": recent("projects"),
                    "jobs": jobs(),
                    "location": str(HOME),
                }
            )
        if route == "/api/jobs":
            return self.reply(jobs())
        project = re.fullmatch(f"/api/project/({ID})", route)
        if project:
            return self.reply(
                projects.studio(read(HOME / "projects" / project[1] / "project.json"))
            )
        package = re.fullmatch(f"/api/bundle/({ID})", route)
        if package:
            return self.file(HOME / "exports" / package[1] / "project.zip", True)
        model = re.fullmatch(f"/api/mesh/({MODEL})", route)
        if model:
            return self.file(HOME / "models" / model[1] / "preview.glb")
        result = re.fullmatch(f"/api/output/({ID})/(result|log)", route)
        if result:
            folder = HOME / "jobs" / result[1]
            item = read(folder / "info.json")
            if result[2] == "log":
                return self.reply(
                    (folder / "render.log").read_bytes()[-8000:],
                    mime="text/plain; charset=utf-8",
                )
            require(item["state"] == "done", "任务尚未完成")
            return self.file(folder / item["result"], url.query == "download")
        if re.fullmatch(r"/[A-Za-z0-9_.-]+\.(css|js|mp4|jpg|json|txt)", route):
            return self.file(WEB / route[1:])
        self.send_error(404)

    def request_local(self, post):
        try:
            self.handle_api(post)
        except ImportFailure as exc:
            self.reply({"error": str(exc), "report": exc.report}, 400)
        except (ConnectionResetError, BrokenPipeError, ConnectionAbortedError):
            pass
        except (
            ValueError,
            TypeError,
            KeyError,
            OSError,
            AttributeError,
            IndexError,
            subprocess.SubprocessError,
        ) as exc:
            self.reply({"error": str(exc)[:360]}, 400)

    def do_GET(self):
        self.request_local(False)

    def do_POST(self):
        self.request_local(True)


def main():
    global HOME, SERVER
    if FROZEN and sys.argv[1:2] == ["--worker"]:
        sys.argv = sys.argv[1:]
        return d2v.main()
    args = argparse.ArgumentParser()
    args.add_argument("--port", type=int, default=8739)
    args.add_argument("--home", type=Path, default=HOME)
    args.add_argument("--no-browser", action="store_true")
    options = args.parse_args()
    HOME = options.home.resolve()
    try:
        server = SERVER = ThreadingHTTPServer(("127.0.0.1", options.port), Handler)
    except OSError:
        addr = f"http://127.0.0.1:{options.port}/"
        local = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with local.open(addr + "api/ping", timeout=2) as resp:
            require(json.load(resp).get("app") == "Design2Video Studio", "端口已占用")
        if not options.no_browser:
            webbrowser.open(addr)
        return
    for item in reversed(recent("jobs")):
        if item["state"] == "queued":
            TASKS.put(item["id"])
        if item["state"] == "rendering":
            item.update(state="error", message="上次运行已中断，请重新导出")
            write(HOME / "jobs" / item["id"] / "info.json", item)
    threading.Thread(target=worker, daemon=True).start()
    url = f"http://127.0.0.1:{server.server_port}/"
    print("Design2Video Studio", url, flush=True)
    if not options.no_browser:
        webbrowser.open(url)
    with server:
        server.serve_forever()


if __name__ == "__main__":
    if FROZEN:
        os.environ["PYTHONUTF8"] = "1"
        if sys.stdout is None:
            HOME.mkdir(parents=True, exist_ok=True)
            sys.stdout = sys.stderr = (HOME / "studio.log").open("a", encoding="utf8")
    main()
