"""Tabletop assembly. Each pose is a world-space delta from the untouched source."""

import hashlib
import json
import math
import random
from itertools import pairwise

DIRECTIONS = {
    "-Z": (0, 0, -1),
    "+X": (1, 0, 0),
    "-X": (-1, 0, 0),
    "+Y": (0, 1, 0),
    "-Y": (0, -1, 0),
}
IDENTITY = [0, 0, 0, 0]
DIAL = {
    "Base": ("底座", None),
    "Circuit": ("电路板", (-4.38, 0.42, 74)),
    "Body": ("上壳", (4.48, 0.25, -68)),
    "Key": ("橙色按键", (0.45, -2.67, -21)),
    "Key.001": ("黑色按键", (2.01, -2.32, 32)),
    "Dial": ("旋钮总成", (-1.51, -2.76, 133)),
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def groups(info, model):
    parts = [p for p in info["parts"] if not p.get("hidden")]
    check(len(parts) > 1, "需要分件模型")
    result = {}
    for p in parts:
        name = p["object"]
        if model == "demo":
            key = {
                "Inset": "Key",
                "Inset.001": "Key.001",
                "Key": "Key",
                "Key.001": "Key.001",
            }.get(name, p["parent"])
            title = DIAL[key][0]
        elif model == "orris":
            short = name.split(".")[0]
            if short in {"Foot", "Plinth", "Lower seam"}:
                key, title = "foot", "底座"
            elif short in {"Grille", "Waveform"}:
                key, title = "body", "网罩"
            elif short in {"Carry strap", "Thread", "Rivet"}:
                key, title = "handle", "提带"
            elif p["parent"] == "Knob assembly":
                key, title = "knob", "旋钮"
            else:
                key, title = "deck", "顶部控制面板"
        else:
            key = p["uid"]
            title = name
        g = result.setdefault(
            key,
            {
                "id": key,
                "label": title,
                "members": [],
                "bounds": [[math.inf] * 3, [-math.inf] * 3],
            },
        )
        g["members"].append(name)
        for i, fn in enumerate((min, max)):
            g["bounds"][i] = [
                fn(x, y) for x, y in zip(g["bounds"][i], p["bounds"][i], strict=True)
            ]
    check(len(result) > 1, "需要分件模型")
    if model == "demo":
        return {key: result[key] for key in DIAL if key in result}
    if model == "orris":
        return {
            key: result[key]
            for key in ("foot", "body", "deck", "knob", "handle")
            if key in result
        }

    def rank(g):
        lo, hi = result[g]["bounds"]
        return (lo[2], -(hi[0] - lo[0]) * (hi[1] - lo[1]), g)

    return {key: result[key] for key in sorted(result, key=rank)}


def footprint(g, x, y, yaw):
    lo, hi = g["bounds"]
    a = abs(math.cos(math.radians(yaw)))
    b = abs(math.sin(math.radians(yaw)))
    w, d = hi[0] - lo[0], hi[1] - lo[1]
    return x, y, (a * w + b * d) / 2, (b * w + a * d) / 2


def scatter(parts, base, dial):
    # Layout is independent of the installation order. Reserve the center.
    if dial and base == "Base":
        return {k: v[1] for k, v in DIAL.items() if k != base}

    def extent(k):
        return math.dist(*parts[k]["bounds"])

    waiting = sorted((k for k in parts if k != base), key=lambda k: (-extent(k), k))
    area = sum(max(0.12, extent(k)) ** 2 for k in waiting)
    radius = max(3, math.sqrt(area) * 0.62)
    occupied = [(0, 0, 2.04, 2.04)]
    layout = {}
    for key in waiting:
        rng = random.Random(key)
        yaw = rng.choice([-1, 1]) * rng.uniform(18, 164)
        span = radius
        for attempt in range(3000):
            if attempt and attempt % 80 == 0:
                span *= 1.18
            x = rng.uniform(-1.72, 1.72) * span
            y = rng.uniform(-1, 1) * span
            box = footprint(parts[key], x, y, yaw)
            if all(
                abs(x - u) > box[2] + a + 0.09 or abs(y - v) > box[3] + b + 0.09
                for u, v, a, b in occupied
            ):
                occupied.append(box)
                layout[key] = (x, y, yaw)
                break
        else:
            raise ValueError("散放区域不足，请减少分件数")
    return layout


def poses(part, start, direction, beat, ceiling):
    lo, hi = part["bounds"]
    center = [(a + b) / 2 for a, b in zip(lo, hi, strict=True)]
    x, y, angle = start
    axis = DIRECTIONS[direction]
    align = [-v * 0.48 for v in axis]
    bottom = part.get("table_z", lo[2])
    raised = max(0.78, ceiling + 0.2 - bottom)
    # Relative translation of the pivot, then yaw. The exact rest delta is zero.
    stages = [
        (0, [x - center[0], y - center[1], -bottom, angle]),
        (0.21, [x - center[0], y - center[1], raised * 0.72, angle]),
        (0.48, [(x - center[0]) * 0.68, (y - center[1]) * 0.68, raised, 0]),
        (0.68, [align[0], align[1], raised, 0]),
        (0.81, [*align, 0]),
        (1, IDENTITY),
    ]
    steps = max(6, round(beat * 0.82))
    keys = []
    for k in range(steps + 1):
        u = k / steps
        for (a, src), (b, dst) in pairwise(stages):
            if u <= b:
                f = (u - a) / (b - a)
                f = 1 - (1 - f) ** 2 if b == 1 else f * f * (3 - 2 * f)
                dx, dy, dz, r = [v + (z - v) * f for v, z in zip(src, dst, strict=True)]
                cos, sin = math.cos(math.radians(r)), math.sin(math.radians(r))
                px, py, _ = center
                keys.append(
                    [
                        round(dx + px * (1 - cos) + py * sin, 7),
                        round(dy + py * (1 - cos) - px * sin, 7),
                        round(dz, 7),
                        round(r, 6),
                    ]
                )
                break
    keys[-1] = IDENTITY.copy()
    return keys


# Duration weights and maximum height of the lowest point in the Dial study.
DIAL_MOTION = {
    "Circuit": (30, 1.12),
    "Body": (32, 1.31),
    "Key": (18, 1.54),
    "Key.001": (19, 1.59),
    "Dial": (34, 1.91),
}


def timing(weights, budget):
    """Use the same allocation after reorder, including fractional ties."""
    minimum = 8
    lengths = {}
    pending = dict(weights)
    while pending:
        unit = budget / sum(pending.values())
        small = [k for k, w in pending.items() if w * unit < minimum]
        if not small:
            raw = {k: w * unit for k, w in pending.items()}
            lengths.update({k: math.floor(x) for k, x in raw.items()})
            left = budget - sum(lengths[k] for k in pending)
            for k in sorted(pending, key=lambda k: (lengths[k] - raw[k], k))[:left]:
                lengths[k] += 1
            break
        for k in small:
            lengths[k] = minimum
            budget -= minimum
            del pending[k]
    return lengths


def ease(u):
    u = min(1, max(0, u))
    return u**3 * (10 + u * (6 * u - 15))


def continuous_pose(track, tick):
    """Version 2. Keep in sync with studio/web/motion.js at fractional ticks."""
    u = (tick - track["start"]) / track["steps"]
    if u >= 1:
        return IDENTITY.copy()
    x, y, angle = track["placement"]
    px, py, bottom = track["pivot"]
    peak = track["peak"]
    yaw = angle * (1 - ease((u - 0.04) / 0.73))
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    h = 1 - ease((u - 0.07) / 0.72)
    # Overlap lift and turn. For a side entry finish descending while
    # already moving along the entry axis, without a stop at the elbow.
    ax, ay, az = DIRECTIONS[track["direction"]]
    drop = 0.535 if az else 0.325
    z = peak * ease(u / 0.465) - (peak - bottom) * ease((u - 0.465) / drop) - bottom
    offset = 0.48 * (1 - h) * (1 - ease((u - 0.60) / 0.40))
    return [
        (x - px) * h + px * (1 - c) + py * s - ax * offset,
        (y - py) * h + py * (1 - c) - px * s - ay * offset,
        z if az or u < 0.79 else 0.0,
        yaw,
    ]


def travel(part, placement):
    lo, hi = part["bounds"]
    x, y, angle = placement
    distance = math.hypot(x - (lo[0] + hi[0]) / 2, y - (lo[1] + hi[1]) / 2)
    return 1 + math.sqrt(distance) + 0.32 * math.dist(lo, hi) + abs(angle) / 100


def fingerprint(info):
    return hashlib.sha256(
        json.dumps(
            [(p["uid"], p["parent"]) for p in info["parts"]], ensure_ascii=False
        ).encode()
    ).hexdigest()


def rapid_tracks(plan, parts, floor, directions, fps, aspect):
    """Consecutive batches share a clock. Nearby parts in one batch travel together."""
    order = plan["order"]
    frames = plan["frames"]
    lead = min(round(0.4 * fps), frames // 6)
    hold = max(1, min(round(0.32 * fps), frames // 6))
    gap = math.ceil(fps / 12)
    available = frames - lead - hold
    check(available >= 8, "快速装配时间不足，请为装配段至少保留 12 帧")
    count = min(
        len(order), 64, (available + gap) // (max(8, round(0.55 * fps)) + gap) or 1
    )
    plan["batches"] = []
    clusters = {}
    times = {}
    for b in range(count):
        batch = order[b * len(order) // count : (b + 1) * len(order) // count]
        plan["batches"].append(len(batch))
        start = lead + b * (available + gap) // count
        end = lead + (b + 1) * (available + gap) // count - gap
        for key in batch:
            direction = directions.get(key, "-Z")
            lo, hi = parts[key]["bounds"]
            # Small jobs keep independent pieces. Large jobs form local subassemblies
            # without crossing a time or insertion-direction boundary.
            cell = (
                tuple(math.floor((x + y) / 1.6) for x, y in zip(lo, hi, strict=True))
                if len(batch) > 12
                else key
            )
            clusters.setdefault((b, direction, cell), []).append(key)
            times[key] = (start, end - start)
    cloud = {}
    for ids in clusters.values():
        bounds = [
            [fn(parts[k]["bounds"][j][i] for k in ids) for i in range(3)]
            for j, fn in enumerate((min, max))
        ]
        cloud[ids[0]] = {
            "bounds": bounds,
            "table_z": min(floor[n] for k in ids for n in parts[k]["members"]),
        }
    full = [
        [fn(p["bounds"][j][i] for p in parts.values()) for i in range(3)]
        for j, fn in enumerate((min, max))
    ]
    pitch = 54
    # Leave the complete footprint free. Pack two staggered bands around it.
    layout = {}
    boxes = []
    for k, g in cloud.items():
        yaw = random.Random(k).uniform(-55, 55)
        _, _, w, h = footprint(g, 0, 0, yaw)
        boxes.append((h + 0.025, w + 0.025, k, yaw))
    area = sum(4 * h * w for h, w, _, _ in boxes)
    half = (
        max(
            abs(full[0][0]),
            abs(full[1][0]),
            max(b[1] for b in boxes),
            math.sqrt(area * aspect) * 0.58,
        )
        + 0.1
    )
    depth = max(abs(full[0][1]), abs(full[1][1])) + 0.1
    edges = [depth, depth]
    cursor = [-half, -half]
    heights = [0.0, 0.0]
    for h, w, k, yaw in sorted(boxes, reverse=True):
        side = min(
            range(2),
            key=lambda i: (
                edges[i] + (heights[i] if cursor[i] + 2 * w > half else 0),
                cursor[i],
            ),
        )
        if cursor[side] + 2 * w > half:
            cursor[side] = -half
            edges[side] += heights[side]
            heights[side] = 0
        x = cursor[side] + w
        y = edges[side] + h
        layout[k] = [x if side else -x, y if side else -y, yaw]
        cursor[side] += 2 * w
        heights[side] = max(heights[side], 2 * h)
    ceiling = full[1][2]
    for (_, direction, _), ids in clusters.items():
        name = ids[0]
        lo, hi = cloud[name]["bounds"]
        z = cloud[name]["table_z"]
        for key in ids:
            start, steps = times[key]
            plan["tracks"][key] = {
                "members": parts[key]["members"],
                "direction": direction,
                "start": start,
                "steps": steps,
                "placement": layout[name],
                "pivot": [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, z],
                "peak": max(ceiling + 0.15, z + 0.5),
            }
    a = math.radians(pitch)
    depth = max(edges[i] + heights[i] for i in range(2))
    span = 2.12 * max(
        half, aspect * (math.sin(a) * depth + math.cos(a) * ceiling * 0.65)
    )
    return span / max(1, aspect), pitch


def compact_rig(plan):
    """Identical motion needs only one Blender node, even with thousands of meshes."""
    grouped = {}
    for key in plan["order"]:
        tr = plan["tracks"][key]
        identity = (
            tr["start"],
            tr["steps"],
            tr["direction"],
            tuple(tr["placement"]),
            tuple(tr["pivot"]),
            tr["peak"],
        )
        if identity not in grouped:
            grouped[identity] = (key, {**tr, "members": []})
        grouped[identity][1]["members"].extend(tr["members"])
    tracks = dict(grouped.values())
    return {**plan, "order": list(tracks), "tracks": tracks}


def generate(
    info,
    model,
    fps,
    total=9,
    base=None,
    order=None,
    directions=None,
    aspect=16 / 9,
    motion="smooth",
    blur=False,
    hero_seconds=None,
):
    check(
        type(fps) is int
        and 1 <= fps <= 120
        and type(aspect) in (int, float)
        and math.isfinite(aspect)
        and aspect > 0,
        "无效帧率或画幅",
    )
    parts = groups(info, model)
    base = base or next(iter(parts))
    check(isinstance(base, str) and base in parts, "未知底座")
    order = [k for k in parts if k != base] if order is None else order
    check(
        isinstance(order, list)
        and all(isinstance(k, str) for k in order)
        and len(order) == len(parts) - 1
        and set(order) == set(parts) - {base},
        "装配顺序必须包含每个活动件且不能重复",
    )
    check(
        type(total) in (int, float) and math.isfinite(total) and total > 0,
        "请输入有效时长",
    )
    directions = directions or {}
    check(
        isinstance(directions, dict)
        and set(directions) <= set(parts)
        and all(isinstance(x, str) and x in DIRECTIONS for x in directions.values()),
        "进件方向无效",
    )
    check(total * fps <= 36000, "总帧数超过 36000，请减少部件数量或降低帧率")
    check(
        motion in ("smooth", "classic", "rapid") and type(blur) is bool, "动作风格无效"
    )
    rapid = motion == "rapid"
    smooth = motion != "classic"
    if hero_seconds is None:
        hero_seconds = min(2, total * 0.23)
    check(
        type(hero_seconds) in (int, float) and 0 <= hero_seconds < total,
        "整机镜头时长无效",
    )
    hero = round(hero_seconds * fps)
    frames = round(total * fps) - hero
    dial = model == "demo" and base == "Base"
    check(hero_seconds == 0 or hero >= 2, "整机展示至少需要 2 帧")
    floor = {p["object"]: p.get("floor", p["bounds"][0][2]) for p in info["parts"]}
    plan = {
        "version": 2 if smooth else 1,
        "base": base,
        "signature": fingerprint(info),
        "frames": frames,
        "baseMembers": parts[base]["members"],
        "order": order,
        "tracks": {},
    }
    if smooth:
        plan["blur"] = blur
    if rapid:
        width, pitch = rapid_tracks(plan, parts, floor, directions, fps, aspect)
    else:
        lead = round((0.54 if smooth else 0.65) * fps)
        hold = max(1, round((0.42 if smooth else 0.48) * fps))
        gap = max(1, round(0.125 * fps))
        count = len(order)
        required = 8 * count + gap * (count - 1) if smooth else 10 * count
        check(
            frames >= required + lead + hold,
            f"时长不足，建议至少 {math.ceil((required + lead + hold + hero) / fps)} 秒，或切换到快速装配",
        )
        placements = scatter(parts, base, dial)
        if smooth:
            weights = {
                k: DIAL_MOTION[k][0] if dial else travel(parts[k], placements[k])
                for k in order
            }
            lengths = timing(weights, frames - lead - hold - gap * (count - 1))
        else:
            beat = (frames - lead - hold) // count
        cursor = lead
        span = 0
        ceiling = max(g["bounds"][1][2] for g in parts.values())
        for key in order:
            g = parts[key]
            g["table_z"] = min(floor[n] for n in g["members"])
            direction = directions.get(key, "-Z")
            x, y, w, h = footprint(g, *placements[key])
            span = max(
                span,
                (abs(x) + w) / aspect,
                abs(y) + h + (g["bounds"][1][2] - g["table_z"]) * 0.45,
            )
            track = {"members": g["members"], "direction": direction, "start": cursor}
            if smooth:
                lo, hi = g["bounds"]
                peak = (
                    DIAL_MOTION[key][1]
                    if dial
                    else max(ceiling + 0.2, g["table_z"] + 0.78)
                )
                track.update(
                    steps=lengths[key],
                    placement=list(placements[key]),
                    pivot=[(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, g["table_z"]],
                    peak=peak,
                )
                cursor += lengths[key] + gap
            else:
                track["keys"] = poses(g, placements[key], direction, beat, ceiling)
                cursor += beat
            plan["tracks"][key] = track
        width = 8.9 * max(1, (16 / 9) / aspect) if dial else max(7, span * 2.4 + 1.5)
        pitch = 56 if dial else 66
    shots = [
        {
            "id": "assembly",
            "name": "快速装配" if rapid else "桌面散件自组装",
            "seconds": frames / fps,
            "assembly": plan,
            "clean": True,
            "width": [width, width],
            "yaw": [0, 0] if rapid else [-5, -5],
            "pitch": [pitch, pitch],
            "target": [
                0,
                0,
                max(p["bounds"][1][2] for p in parts.values()) / 2 if rapid else 0.38,
            ],
            "style": "nordic",
            "worktop": True,
        },
        {
            "id": "complete",
            "name": "整机展示",
            "seconds": hero / fps,
            "clean": True,
            "ease": "cinematic",
            "width": [3.98, 3.72] if model == "demo" else [6.5, 6.1],
            "yaw": [-21, -14],
            "pitch": [19, 16],
            "lens": [75, 80],
            "sweep": 450,
            "style": "nocturne",
        },
    ]
    if info.get("scoped"):
        # A state can occupy one corner of a much larger document. Reframe
        # the completed product without changing any source transforms.
        lo, hi = (
            [fn(g["bounds"][j][i] for g in parts.values()) for i in range(3)]
            for j, fn in enumerate((min, max))
        )
        final = shots[1]
        final["target"] = [(a + b) / 2 for a, b in zip(lo, hi, strict=True)]
        span = max(0.1, math.dist(lo, hi) / min(1, aspect))
        final["width"] = [span * 1.24, span * 1.13]
    return shots if hero else shots[:1]


def validate(shot):
    plan = shot.get("assembly")
    if "assembly" not in shot:
        return
    check(
        isinstance(plan, dict)
        and type(plan.get("version")) is int
        and plan["version"] in (1, 2),
        "未知装配配置",
    )
    smooth = plan["version"] == 2
    check(type(plan.get("blur", False)) is bool, "运动模糊配置无效")
    check(
        not any(
            k in shot for k in ("parts", "spin", "section", "lineup", "transition")
        ),
        "自组装镜头不能叠加其他零件动画或入场转场",
    )
    order = plan.get("order", [])
    tracks = plan.get("tracks", {})
    count = plan.get("frames")
    check(
        type(count) is int
        and 2 <= count <= 36000
        and isinstance(order, list)
        and order
        and all(isinstance(k, str) for k in order)
        and isinstance(tracks, dict)
        and len(order) == len(tracks)
        and set(order) == set(tracks)
        and isinstance(plan.get("base"), str)
        and plan["base"] not in tracks,
        "装配顺序无效",
    )
    batches = plan.get("batches", [1] * len(order))
    check(
        isinstance(batches, list)
        and all(type(n) is int and n > 0 for n in batches)
        and sum(batches) == len(order)
        and ("batches" not in plan or smooth),
        "快速装配分批信息无效",
    )
    check(
        shot.get("frames", count) >= len(batches) * 5 + 2,
        "组装镜头过短，请在散件自组装面板延长时长",
    )
    check(
        isinstance(plan.get("signature"), str),
        "装配记录缺失",
    )
    last = -1
    check(isinstance(plan.get("baseMembers"), list), "底座记录无效")
    names = list(plan.get("baseMembers", []))
    check(names, "底座不能为空")
    batch_start = -1
    first = 0
    boundaries = iter(batches)
    for index, key in enumerate(order):
        same = index < first
        if not same:
            first += next(boundaries)
        tr = tracks[key]
        check(
            isinstance(tr, dict)
            and all(k in tr for k in ("members", "direction", "start"))
            and isinstance(tr["members"], list),
            "装配轨迹不完整",
        )
        keys = tr.get("keys")
        start = tr["start"]
        check(
            type(start) is int
            and (start == batch_start if same else start > last)
            and isinstance(tr["direction"], str)
            and tr["direction"] in DIRECTIONS,
            "装配时段重叠或方向无效",
        )
        if not same:
            batch_start = start
        if smooth:
            check(
                "keys" not in tr
                and type(tr.get("steps")) is int
                and tr["steps"] >= 8
                and all(
                    isinstance(tr.get(k), list) and len(tr[k]) == 3
                    for k in ("placement", "pivot")
                )
                and all(
                    type(x) in (float, int) and math.isfinite(x)
                    for x in [*tr["placement"], *tr["pivot"], tr.get("peak")]
                )
                and tr["peak"] > max(0, tr["pivot"][2]),
                "连续装配曲线无效",
            )
            output = shot.get("frames", count)
            check(
                (
                    (start + tr["steps"] == last)
                    if same
                    else (last < 0 or (start - last) * output >= count)
                )
                and tr["steps"] * output >= 4 * count,
                "帧率过低或镜头过短，请延长装配时长或提高帧率",
            )
            last = start + tr["steps"]
        else:
            check(
                isinstance(keys, list)
                and len(keys) >= 2
                and keys[-1] == IDENTITY
                and all(
                    isinstance(row, list)
                    and len(row) == 4
                    and all(type(v) in (int, float) and math.isfinite(v) for v in row)
                    for row in keys
                ),
                "关键帧必须回到原始装配位姿",
            )
            last = start + len(keys) - 1
        check(last < count and tr["members"], "装配时长或分组无效")
        names.extend(tr["members"])
    if smooth:
        check(
            (count - last) * shot.get("frames", count) >= count,
            "帧率过低，请为装配结束留出至少一帧",
        )
    check(
        all(isinstance(x, str) for x in names) and len(set(names)) == len(names),
        "零件不能重复绑定",
    )


def pose(track, frame):
    if "keys" not in track:
        return continuous_pose(track, frame)
    return track["keys"][max(0, min(len(track["keys"]) - 1, frame - track["start"]))]


def record(objects, info):
    import numpy as np

    for part in info["parts"]:
        obj = objects[part["object"]]
        part["uid"] = part.get("guid") or "mesh:" + obj.name
        part["parent"] = (
            obj.parent.name if obj.parent and obj.parent.name in objects else None
        )
        part["world"] = [list(row) for row in obj.matrix_world]
        part["hidden"] = obj.hide_render
        # The lowest real vertex can be above a rotated bounding box corner.
        z = obj.matrix_world[2]
        if len(obj.data.vertices):
            co = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
            obj.data.vertices.foreach_get("co", co)
            part["floor"] = float((co.reshape(-1, 3) @ np.array(z[:3])).min() + z[3])
    info["hierarchy"] = {
        n: {
            "parent": o.parent.name if o.parent and o.parent.name in objects else None,
            "local": [list(row) for row in o.matrix_local],
            "world": [list(row) for row in o.matrix_world],
        }
        for n, o in objects.items()
    }


class Rig:
    """Apply exactly one rigid delta per mesh, even for nested source objects."""

    def __init__(self, scene, objects, plan, info):
        import bpy
        from mathutils import Matrix

        if "batches" in plan:
            plan = compact_rig(plan)
        self.plan = plan
        check(
            plan["signature"] == fingerprint(info),
            "零件层级不匹配，请重新生成散件自组装",
        )
        self.saved = {}
        self.nodes = {}
        owners = {n: key for key, tr in plan["tracks"].items() for n in tr["members"]}
        owners.update({n: None for n in plan["baseMembers"]})
        check(
            set(owners) == {p["object"] for p in info["parts"] if not p["hidden"]},
            "零件不完整，请重新生成",
        )
        for key in plan["order"]:
            node = bpy.data.objects.new("D2V motion " + key, None)
            node["assembly_id"] = key
            scene.collection.objects.link(node)
            self.nodes[key] = node
        # Snapshot all transforms before reparenting any node. Keep basis, scale and shear.
        for name in owners:
            obj = objects[name]
            self.saved[obj] = (
                obj.parent,
                obj.matrix_parent_inverse.copy(),
                obj.matrix_world.copy(),
            )
        inherited = {
            ob: parent.matrix_world @ inv if parent else Matrix.Identity(4)
            for ob, (parent, inv, _) in self.saved.items()
        }
        self.nodes[None] = bpy.data.objects.new("D2V fixed", None)
        scene.collection.objects.link(self.nodes[None])
        for name, key in owners.items():
            obj = objects[name]
            obj.parent = self.nodes[key]
            obj.matrix_parent_inverse = inherited[obj]

    def key(self, frame, count):
        smooth = self.plan["version"] == 2
        scale = (
            self.plan["frames"] / count
            if smooth
            else (self.plan["frames"] - 1) / (count - 1)
        )
        tick = (frame - 1) * scale
        if not smooth:
            tick = math.floor(tick + 0.5)
        padding = math.ceil(scale)
        for key in self.plan["order"]:
            track = self.plan["tracks"][key]
            length = track["steps"] if smooth else len(track["keys"]) - 1
            if (
                frame not in (1, count)
                and not track["start"] - padding
                <= tick
                <= track["start"] + length + padding
            ):
                continue
            node = self.nodes[key]
            x, y, z, yaw = pose(track, tick)
            node.location = (x, y, z)
            node.rotation_euler.z = math.radians(yaw)
            node.keyframe_insert("location", frame=frame)
            node.keyframe_insert("rotation_euler", frame=frame)

    def verify(self, scene, folder):
        scene.frame_set(scene.frame_end)
        errors = {
            obj.name: max(
                abs(a - b)
                for ar, br in zip(obj.matrix_world, rest, strict=True)
                for a, b in zip(ar, br, strict=True)
            )
            for obj, (_, _, rest) in self.saved.items()
        }
        maximum = max(errors.values())
        (folder / "alignment.json").write_text(
            json.dumps(
                {"max_error": maximum, "errors": errors}, ensure_ascii=False, indent=2
            ),
            encoding="utf8",
        )
        check(maximum < 1e-5, f"装配终点偏差 {maximum} 超出容差")

    def close(self):
        import bpy

        for obj, (parent, inv, _) in self.saved.items():
            obj.parent = parent
            obj.matrix_parent_inverse = inv
        for node in self.nodes.values():
            bpy.data.objects.remove(node, do_unlink=True)
        bpy.context.view_layer.update()
