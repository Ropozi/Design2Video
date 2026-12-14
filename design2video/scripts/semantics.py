"""Transparent keyword hints, inspectable selectors and normalized framing."""

import re

RULES = {
    "accessory": ("挂绳", "毛线球", "lanyard"),
    "frame": (
        "连接托撑",
        "木柱",
        "承台",
        "前框",
        "连接圈",
        "座架",
        "支架",
        "支撑",
        "木框",
        "立柱",
        "支腿",
        "底座",
        "底圈",
        "frame",
        "base",
        "leg",
        "stand",
        "support",
    ),
    "hardware": (
        "垫圈",
        "轴套",
        "转轴",
        "旋转轴",
        "螺丝",
        "螺钉",
        "紧固",
        "轴承",
        "铰链",
        "washer",
        "bolt",
        "screw",
        "hinge",
        "bearing",
        "shaft",
    ),
    "foot": ("脚垫", "底脚", "foot", "feet"),
    "cushion": ("软垫", "坐垫", "座垫", "猫垫", "可拆垫", "cushion", "pillow"),
    "grip": ("防滑", "麻绳", "握把", "把手", "handle", "knurl", "grip"),
    "top": (
        "桌面",
        "桌板",
        "台面",
        "上盖",
        "顶盖",
        "lid",
        "cover",
        "tabletop",
        "desktop",
    ),
    "step": ("踏板", "阶梯", "step", "stair"),
    "tray": ("托盘", "托架", "tray"),
    "control": (
        "旋钮",
        "开关",
        "按钮",
        "按键",
        "dial",
        "switch",
        "button",
        "key",
        "wheel",
        "knob",
    ),
    "circuit": ("主板", "电路", "芯片", "pcb", "circuit", "encoder"),
    "housing": ("外壳", "箱体", "侧壁", "猫窝", "housing", "shell", "case"),
    "panel": ("隔板", "背板", "横板", "面板", "panel"),
}


def classify(name, layer="", override=None):
    if override:
        return override, "override"
    for source, text in (("name", name), ("layer", layer.split("::")[-1])):
        text = re.sub("([a-z])([A-Z])", r"\1 \2", text).lower()
        for role, words in RULES.items():
            for word in words:
                match = (
                    re.search(r"(?<![a-z])" + word + r"(?![a-z])", text)
                    if word.isascii()
                    else word in text
                )
                if match:
                    return role, source + ":" + word
    return "unknown", "unmatched"


def inventory(parts, overrides):
    selectors = {}
    missing = set(overrides) - {p["object"] for p in parts}
    if missing:
        raise ValueError(f"Unknown role overrides: {sorted(missing)}")
    for part in parts:
        key = part["object"]
        layer = part.get("layer", "")
        role, evidence = classify(part.get("name", key), layer, overrides.get(key))
        part.update(role=role, evidence=evidence)
        selectors.setdefault("@role:" + role, []).append(key)
        if layer:
            levels = layer.split("::")
            for i in range(1, len(levels) + 1):
                selectors.setdefault("@layer:" + "::".join(levels[:i]), []).append(key)
    return selectors


def resolve(key, groups, names):
    if key in names:
        return [key]
    if key in groups:
        return groups[key]
    raise ValueError(f"Unknown part or selector {key}. See model.json")


def movements(parts, groups, names):
    result = {}
    for key, delta in parts.items():
        for name in resolve(key, groups, names):
            if name in result:
                raise ValueError(f"Overlapping motion selectors for {name}")
            result[name] = delta
    return result


def center(key, groups, bounds):
    boxes = [bounds[name] for name in resolve(key, groups, bounds)]
    return [
        (min(b[0][i] for b in boxes) + max(b[1][i] for b in boxes)) / 2
        for i in range(3)
    ]
