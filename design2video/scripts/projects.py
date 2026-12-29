"""Editable project format. Runtime paths and derived frame counts stay in the job."""

import copy
import re
from pathlib import Path

VERSION = 1
TEMPLATES = (
    "product-profile",
    "competition",
    "listening",
    "annotated",
    "studio",
    "assembly",
    "workspace",
    "dial",
    "orris",
)
PROJECT_FIELDS = frozenset(
    [
        "schemaVersion",
        "product",
        "model",
        "name",
        "title",
        "fps",
        "samples",
        "size",
        "shots",
        "style",
        "space",
        "measurement_mm",
        "roles",
        "palette",
        "auto_materials",
        "sceneState",
        "materials",
        "brand",
        "hdri",
        "rhino",
    ]
)
SHOT_FIELDS = frozenset(
    [
        "id",
        "name",
        "seconds",
        "yaw",
        "pitch",
        "width",
        "lens",
        "lift",
        "slide",
        "shift",
        "target",
        "focus",
        "ease",
        "style",
        "sweep",
        "fstop",
        "rack",
        "clean",
        "label",
        "caption",
        "ink",
        "materials",
        "worktop",
        "tracks",
        "assembly",
        "framing",
        "featureId",
        "reason",
        "visibleParts",
        "stateId",
        "locked",
        "auto_detail",
        "overlays",
        "numbered",
        "parts",
        "spread",
        "transition",
        "spin",
        "daylight",
        "lamp",
        "chapter",
        "section",
        "jury",
        "lineup",
    ]
)


def require(test, message):
    if not test:
        raise ValueError(message)


def versioned(data):
    require(isinstance(data, dict), "工程必须是 JSON 对象")
    version = data.get("schemaVersion", 0)
    require(
        type(version) is int
        and version in (0, VERSION, 2)
        and (version != 2 or "product" in data),
        "不支持此工程版本，请使用匹配的 Design2Video 版本打开",
    )
    result = copy.deepcopy(data)
    result["schemaVersion"] = 2 if "product" in data else VERSION
    return result


def migrate(data):
    """Fill missing editor values from Blender defaults, preserving authored values."""
    p = versioned(data)
    require(
        isinstance(p.get("shots"), list) and p["shots"], "工程缺少分镜，请打开工程 JSON"
    )
    p.setdefault("size", [1280, 720])
    p.setdefault("fps", 24)
    p.setdefault("samples", 16)
    p.setdefault(
        "name",
        str(p.get("title") or Path(str(p.get("model", ""))).stem or "未命名工程")[:80],
    )
    for s in p["shots"]:
        require(isinstance(s, dict), "分镜必须为对象")
        jury = s.get("jury", {})
        require(isinstance(jury, dict), "竞赛分镜格式错误")
        title = jury.get("title") or s.get("label") or s.get("id")
        s.setdefault("name", str(title)[:80])
        for key, value in (("width", 7.4), ("pitch", 32), ("yaw", 25)):
            s.setdefault(key, [value, value])
        s.pop("frames", None)
    return p


def studio(data):
    """Restrict browser-controlled references before filesystem-dependent validation."""
    p = migrate(data)
    unsupported = sorted(set(p) - PROJECT_FIELDS)
    require(
        not unsupported,
        "Studio 不支持工程字段 "
        + ", ".join(unsupported)
        + "，请使用 CLI 打开或移除外部依赖",
    )
    require(
        isinstance(p["name"], str) and 1 <= len(p["name"].strip()) <= 80,
        "请填写项目名称",
    )
    require(len(p["shots"]) <= 64, "分镜应为 1–64 个")
    brand = p.get("brand", {})
    require(
        isinstance(brand, dict)
        and set(brand) <= {"accent", "series", "edition", "mark"},
        "外部品牌图片和字体请在 CLI 使用",
    )
    if "hdri" in p:
        env = p["hdri"]
        require(
            isinstance(env, dict)
            and set(env) <= {"path", "rotation", "strength"}
            and isinstance(env.get("path"), str)
            and re.fullmatch(r"builtin:[a-zA-Z0-9_-]+", env["path"]),
            "仅支持内置 HDRI",
        )
    for s in p["shots"]:
        unknown = sorted(set(s) - SHOT_FIELDS)
        require(not unknown, "分镜含不支持的字段 " + ", ".join(unknown))
        require(isinstance(s.get("name"), str) and len(s["name"]) <= 80, "分镜名称无效")
        require(
            "drawing" not in s.get("jury", {}),
            "外部草图需在 CLI 中渲染，请使用内置轮廓或先移除 drawing",
        )
        frame = s.get("framing", {})
        require(
            isinstance(frame, dict)
            and (frame.get("part") is None or isinstance(frame.get("part"), str)),
            "构图目标无效",
        )
        require(isinstance(s.get("auto_detail", ""), str), "自动细节说明无效")
        for k in ("clean", "worktop"):
            require(k not in s or type(s[k]) is bool, "开关字段格式错误")
    return p


def convert(argv, load):
    """Write a validated portable JSON next to (or separate from) the original."""
    import argparse
    import json
    import os
    import tempfile

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("-o", "--out", type=Path, required=True)
    parser.add_argument(
        "--model", type=Path, help="Explicitly bind a Studio model ID to a local source"
    )
    args = parser.parse_args(argv)
    target = args.out.resolve()
    require(
        not target.exists() and target.suffix.lower() == ".json",
        "请选择一个新的 .json 输出文件",
    )
    config = migrate(json.loads(args.project.read_text(encoding="utf-8-sig")))
    parent = args.project.resolve().parent
    if args.model:
        config["model"] = str(args.model.resolve())
    if re.fullmatch("[a-f0-9]{32}", str(config.get("model"))):
        raise ValueError(
            "Studio 模型编号需要 --model 指定原文件，或使用 Studio 导出的 CLI 工程包"
        )

    def relocate(obj, key):
        if key in obj:
            path = (parent / obj[key]).resolve()
            try:
                obj[key] = os.path.relpath(path, target.parent)
            except ValueError:
                obj[key] = str(path)

    if config.get("model") not in ("demo", "orris"):
        relocate(config, "model")
    relocate(config, "font")
    for key in ("display", "sans", "logo"):
        relocate(config.get("brand", {}), key)
    if not config.get("hdri", {}).get("path", "").startswith("builtin:"):
        relocate(config.get("hdri", {}), "path")
    for s in config["shots"]:
        relocate(s.get("jury", {}), "drawing")
    target.parent.mkdir(exist_ok=True, parents=True)
    payload = json.dumps(config, ensure_ascii=False, indent=2).encode("utf8")
    with tempfile.NamedTemporaryFile(
        dir=target.parent, suffix=".json", delete=False
    ) as f:
        tmp = Path(f.name)
    try:
        tmp.write_bytes(payload)
        load(tmp)
        with target.open("xb") as out:
            out.write(payload)
    finally:
        tmp.unlink(missing_ok=True)
    print(target)
