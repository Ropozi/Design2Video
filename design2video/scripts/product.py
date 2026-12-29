"""Auditable product bindings. Geometry suggests groups, only an author confirms claims."""

import argparse
import copy
import hashlib
import itertools
import json
import math
import re
from collections import defaultdict
from pathlib import Path


def check(ok, message):
    if not ok:
        raise ValueError(message)


def uid(p):
    return p.get("uid") or p.get("guid") or "mesh:" + p["object"]


def fingerprint(info, source):
    # Use source content, not preview triangle counts or tessellation parameters.
    rows = sorted((uid(p), p["object"], p.get("parent") or "") for p in info["parts"])
    return hashlib.sha256(
        json.dumps([source[:32], rows], ensure_ascii=False).encode()
    ).hexdigest()


def inventory(info):
    rows = [p for p in info["parts"] if not p.get("hidden")]
    parts = {uid(p): p for p in rows}
    check(
        len(rows) == len(parts) and len({p["object"] for p in rows}) == len(rows),
        "零件标识冲突，请先检查模型",
    )
    return parts


def ident(prefix, keys):
    return prefix + hashlib.sha256(json.dumps(sorted(keys)).encode()).hexdigest()[:16]


def spatial_candidates(parts):
    """Conservative spatial partitions, not assertions of functional relationships."""
    if len(parts) < 20:
        return []
    best = []
    for axis in range(3):
        points = sorted(
            ((p["bounds"][0][axis] + p["bounds"][1][axis]) / 2, k)
            for k, p in parts.items()
        )
        span = points[-1][0] - points[0][0]
        if span < 1e-6:
            continue
        cuts = [
            i
            for i in range(1, len(points))
            if points[i][0] - points[i - 1][0] > span * 0.08
        ]
        edges = [0, *cuts, len(points)]
        buckets = [[k for _, k in points[a:b]] for a, b in itertools.pairwise(edges)]
        if (
            2 <= len(buckets) <= 8
            and min(map(len, buckets)) >= max(3, len(parts) * 0.06)
            and len(buckets) > len(best)
        ):
            best = buckets
    return [
        {
            "id": ident("s", members),
            "name": "候选 " + chr(65 + i),
            "members": members,
            "source": "空间分布",
            "status": "pending",
        }
        for i, members in enumerate(best)
    ]


def analyze(info, source, name="产品", old=None):
    parts = inventory(info)
    stamp = fingerprint(info, source)
    if old is not None:
        validate(old)
        p = copy.deepcopy(old)
        changed = p["sourceFingerprint"] != stamp
        p["sourceFingerprint"] = stamp
        bad = set()
        for item in p["modules"] + p["states"]:
            if changed or not set(item["members"]) <= parts.keys():
                item["status"] = "stale"
            if item["status"] != "confirmed":
                bad.add(item["id"])
        for f in p["features"]:
            ev = f["evidence"]
            if (
                changed
                or (f["status"] == "confirmed" and bad.intersection(ev["ids"]))
                or (ev["kind"] == "part" and not set(ev["ids"]) <= parts.keys())
            ):
                f["status"] = "stale"
        if p.get("activeState") in bad:
            p.pop("activeState")
        return p
    groups = defaultdict(list)
    for k, item in parts.items():
        label = item.get("parent")
        origin = "父级"
        if (
            item.get("object") in ("Key", "Key.001", "Inset", "Inset.001")
            and source == "demo"
        ):
            label = "黑色按键" if item["object"].endswith(".001") else "橙色主键"
            origin = "内置模型"
        elif not label:
            layer = item.get("layer", "")
            role = item.get("role", "unknown")
            stem = re.sub(r"(?:[._ -]+-?\d+)+$", "", item["object"])
            if layer and layer.lower() != "default":
                label = (
                    layer + " / " + (role if role != "unknown" else stem.split("_")[0])
                )
                origin = "图层与名称"
            else:
                label = role if role != "unknown" else stem or "未分类"
                origin = "角色或名称"
        groups[origin, label].append(k)
    modules = [
        {
            "id": ident("m", members),
            "name": label[:100],
            "source": origin,
            "status": "pending",
            "members": members,
        }
        for (origin, label), members in groups.items()
    ]
    return {
        "sourceFingerprint": stamp,
        "name": name,
        "user": "",
        "scenario": "",
        "problem": "",
        "modules": modules,
        "states": spatial_candidates(parts),
        "features": [],
    }


def validate(p):
    check(
        isinstance(p, dict)
        and isinstance(p.get("sourceFingerprint"), str)
        and p["sourceFingerprint"],
        "产品指纹缺失",
    )
    for key in ("name", "user", "scenario", "problem"):
        check(
            isinstance(p.get(key, ""), str)
            and len(p.get(key, "")) <= 200
            and "\n" not in p.get(key, ""),
            "产品说明需为单行文字",
        )
    check(
        p.get("name", "").strip() and len(p["name"]) <= 80,
        "请填写产品名称（最多 80 字）",
    )
    check(
        p.get("stateKind", "unknown") in ("unknown", "states", "variants", "products"),
        "分组关系无效",
    )
    ids = set()
    for key in ("modules", "states", "features"):
        rows = p.get(key)
        check(isinstance(rows, list), "产品档案缺少 " + key)
        for row in rows:
            check(
                isinstance(row, dict)
                and isinstance(row.get("id"), str)
                and row["id"]
                and row["id"] not in ids,
                "产品档案标识无效或重复",
            )
            ids.add(row["id"])
            check(
                row.get("status") in ("pending", "confirmed", "stale"), "确认状态无效"
            )
            title = row.get("claim" if key == "features" else "name")
            check(
                isinstance(title, str)
                and title.strip()
                and len(title) <= 200
                and "\n" not in title,
                "请填写名称或卖点",
            )
            if key == "features":
                check(
                    row.get("intent", "detail") in ("overview", "detail", "compare"),
                    "未知拍摄意图",
                )
                ev = row.get("evidence")
                check(
                    isinstance(ev, dict)
                    and ev.get("kind") in ("part", "module", "state", "whole", "text"),
                    "证据类型无效",
                )
                members = ev.get("ids")
            else:
                members = row.get("members")
            check(
                isinstance(members, list)
                and all(isinstance(x, str) and x for x in members)
                and len(set(members)) == len(members),
                "成员无效或重复",
            )
            if key != "features":
                check(members, "空模块或状态")
    check(
        not p.get("activeState")
        or any(
            s["id"] == p["activeState"] and s["status"] == "confirmed"
            for s in p["states"]
        ),
        "展示状态尚未确认",
    )


def scope(p, info, hidden=(), state=None):
    parts = inventory(info)
    state = state or p.get("activeState")
    if state:
        choice = next(
            (s for s in p["states"] if s["id"] == state and s["status"] == "confirmed"),
            None,
        )
        check(choice and set(choice["members"]) <= parts.keys(), "状态成员缺失或未确认")
        parts = {k: parts[k] for k in choice["members"]}
    keep = {k: v for k, v in parts.items() if v["object"] not in hidden}
    check(keep, "该状态没有可见件")
    return keep


def scoped_info(info, names):
    allowed = set(names)
    return {
        **info,
        "scoped": True,
        "parts": [
            {**p, "hidden": bool(p.get("hidden") or p["object"] not in allowed)}
            for p in info["parts"]
        ],
    }


def resolve(p, info, hidden=()):
    validate(p)
    modules = {m["id"]: m for m in p["modules"]}
    states = {s["id"]: s for s in p["states"]}
    active = scope(p, info, hidden)
    tasks, skipped = [], []
    for f in p["features"]:
        ev = f["evidence"]
        kind, keys = ev["kind"], ev["ids"]
        why = None
        if f["status"] != "confirmed":
            why = "待确认或绑定失效"
        elif kind == "text":
            why = "仅有文字说明，不生成证明镜头"
        elif kind == "state":
            if p.get("activeState"):
                why = "仅展示单一状态时不混入对照组"
            elif len(keys) != 2 or not all(
                states.get(k, {}).get("status") == "confirmed" for k in keys
            ):
                why = "请选择两个已确认的状态"
            else:
                sets = [scope(p, info, hidden, k) for k in keys]
                if set(sets[0]) == set(sets[1]):
                    why = "两个状态的可见成员完全相同"
                else:
                    for key, group in zip(keys, sets, strict=True):
                        tasks.append((f, group, states[key]))
        else:
            members = []
            if kind == "module":
                if not keys or any(
                    modules.get(k, {}).get("status") != "confirmed" for k in keys
                ):
                    why = "模块缺失或未确认"
                else:
                    members = [n for k in keys for n in modules[k]["members"]]
            elif kind == "part":
                members = keys
            elif kind == "whole":
                members = list(active)
            if not why:
                if not members or not set(members) <= active.keys():
                    why = "目标缺失、已隐藏或不属于当前状态"
                else:
                    tasks.append((f, {n: active[n] for n in members}, None))
        if why:
            skipped.append({"id": f["id"], "claim": f["claim"], "reason": why})
    return tasks, skipped


def bounds(parts):
    boxes = [p["bounds"] for p in parts.values()]
    return [
        [fn(box[j][i] for box in boxes) for i in range(3)]
        for j, fn in enumerate((min, max))
    ]


def names(parts):
    return [p["object"] for p in parts.values()]


def plan(config, info, seconds, *, competition=False):
    if __package__:
        from . import director
    else:
        import director
    p = config["product"]
    validate(p)
    check(
        p["sourceFingerprint"]
        == fingerprint(info, config.get("model_sha256", config["model"])),
        "模型已变更，请重新分析并确认档案",
    )
    hidden = set(config.get("sceneState", {}).get("hidden", []))
    active = scope(p, info, hidden)
    tasks, skipped = resolve(p, info, hidden)
    check(tasks, "没有可拍摄的已确认卖点，请确认模块和卖点绑定")
    check(type(seconds) in (int, float) and 3 <= seconds <= 600, "请设置 3–600 秒")
    result = {
        key: copy.deepcopy(config[key])
        for key in (
            "model",
            "size",
            "fps",
            "samples",
            "style",
            "space",
            "materials",
            "roles",
            "palette",
            "auto_materials",
            "sceneState",
            "brand",
            "hdri",
            "font",
            "rhino",
            "measurement_mm",
            "product",
        )
        if key in config
    }
    result.update(name=p["name"], schemaVersion=2)
    fps = config["fps"]
    wide = config["size"][0] / config["size"][1]
    shots = []

    def take(group, caption, purpose, feature=None, state=None):
        targets = names(group)
        rep = max(group.values(), key=lambda x: math.dist(*x["bounds"]))["object"]
        name = state["name"] if state else caption
        detail = purpose == "feature"
        s = {
            "id": f"p{len(shots) + 1:02}_{purpose}",
            "name": name[:70],
            "yaw": [-24, -4],
            "pitch": [32, 23],
            "ease": "cinematic",
            "framing": {
                "purpose": purpose,
                "part": rep if detail else None,
                "targets": targets,
            },
        }
        if feature:
            s["featureId"] = feature["id"]
            s["reason"] = (
                "已确认的"
                + {
                    "part": "零件",
                    "module": "模块",
                    "state": "状态对照",
                    "whole": "整机",
                }[feature["evidence"]["kind"]]
                + " · "
                + feature["claim"]
            )
        if state or p.get("activeState"):
            s["visibleParts"] = targets if state else names(active)
            s["stateId"] = state["id"] if state else p["activeState"]
        if state:
            s.update(yaw=[-15, -15], pitch=[20, 20])
            caption = caption + " · " + name
        elif detail:
            s.update(yaw=[-12, 10], pitch=[42, 32])
        elif purpose == "closing":
            s.update(yaw=[-23, -10], pitch=[22, 16])
        if purpose == "opening" and p.get("scenario"):
            s["reason"] = "使用场景 · " + p["scenario"]
        if purpose == "closing" and p.get("user"):
            s["reason"] = "使用者 · " + p["user"]
        if competition:
            s["jury"] = {
                "stage": {"opening": "sketch", "closing": "final"}.get(
                    purpose, "development"
                ),
                "title": caption,
            }
            if purpose == "opening" and p.get("problem"):
                s["jury"]["note"] = p["problem"]
            s["shift"] = 0.15
        elif purpose == "opening" and wide >= 1.25:
            s.update(label=caption, shift=0.14)
            if p.get("problem"):
                s["overlays"] = [{"type": "subtitle", "text": p["problem"]}]
        else:
            s["overlays"] = [{"type": "subtitle", "text": caption}]
        director.fit(s, {v["object"]: v for v in group.values()}, wide)
        if competition:
            s["width"] = [v * 1.38 for v in s["width"]]
        if feature and feature.get("intent") == "overview" and not state:
            context = {v["object"]: v for v in active.values()}
            frame = s["framing"]
            s["framing"] = {"purpose": "overview", "part": None}
            director.fit(s, context, wide)
            s["framing"] = frame
        if state or feature and feature.get("intent") == "overview":
            s["width"] = [max(s["width"])] * 2
        shots.append(s)

    take(active, p["name"], "opening")
    for f, group, state in tasks:
        take(group, f["claim"], "compare" if state else "feature", f, state)
        if state and shots[-2].get("featureId") == f["id"]:
            width = max(shots[-2]["width"] + shots[-1]["width"])
            for s in shots[-2:]:
                s["width"] = [width, width]
    take(active, p["name"], "closing")
    locks = [(i, s) for i, s in enumerate(config.get("shots", [])) if s.get("locked")]
    for i, s in locks:
        check(not s.get("transition"), "请先解除带入场转场的镜头锁定")
        check(
            not p.get("activeState") or s.get("stateId") == p["activeState"],
            "锁定镜头与展示状态冲突",
        )
        if s.get("featureId"):
            match = next(
                (
                    k
                    for k, v in enumerate(shots)
                    if v.get("featureId") == s["featureId"]
                    and v.get("stateId") == s.get("stateId")
                ),
                None,
            )
            check(
                match is not None and shots[match]["framing"] == s.get("framing"),
                "锁定镜头绑定已变更",
            )
            check(
                s.get("reason") == shots[match].get("reason"),
                "锁定镜头文案已变化，请先解锁",
            )
            shots.pop(match)
        else:
            # A locked establishing or closing shot already fills that slot.
            role = s.get("framing", {}).get("purpose")
            if role in ("opening", "closing"):
                idx = next(
                    (
                        i
                        for i, row in enumerate(shots)
                        if not row.get("locked") and row["framing"]["purpose"] == role
                    ),
                    None,
                )
                if idx is not None:
                    shots.pop(idx)
        shots.insert(min(i, len(shots)), copy.deepcopy(s))
    used = {s["id"] for _, s in locks}
    fresh = [s for s in shots if not s.get("locked")]
    remaining = round(seconds * fps) - sum(round(s["seconds"] * fps) for _, s in locks)
    check(
        (bool(fresh) or remaining == 0)
        and remaining >= len(fresh) * max(2, round(0.6 * fps)),
        "时长不足，请延长影片或减少锁定镜头",
    )
    for i, s in enumerate(fresh):
        while s["id"] in used:
            s["id"] += "_new"
        used.add(s["id"])
        s["seconds"] = (
            round((i + 1) * remaining / len(fresh)) - round(i * remaining / len(fresh))
        ) / fps
    for s in shots:
        if s.get("locked") and not s.get("framing"):
            s["framing"] = {"purpose": "locked", "part": None}
    result["shots"] = shots
    return result, skipped


def validate_shots(config):
    p = config.get("product")
    if "product" in config:
        validate(p)
    for s in config.get("shots", []):
        if "visibleParts" in s:
            ns = s["visibleParts"]
            check(
                isinstance(ns, list)
                and ns
                and all(isinstance(x, str) for x in ns)
                and len(ns) == len(set(ns)),
                "可见零件列表无效",
            )
            check(not s.get("lineup"), "多状态镜头不支持 CMF 阵列")
        if s.get("stateId"):
            check(
                p
                and s.get("visibleParts")
                and any(
                    st["id"] == s["stateId"] and st["status"] == "confirmed"
                    for st in p["states"]
                ),
                "状态引用无效",
            )
        if "reason" in s:
            check(isinstance(s["reason"], str), "镜头依据格式错误")
        if "locked" in s:
            check(type(s["locked"]) is bool, "镜头锁定格式错误")
        if s.get("featureId"):
            check(
                p
                and any(
                    f["id"] == s["featureId"] and f["status"] == "confirmed"
                    for f in p["features"]
                ),
                "卖点已变更，请重新生成分镜",
            )
        target = (
            s.get("framing", {}).get("targets")
            if isinstance(s.get("framing"), dict)
            else None
        )
        if target is not None:
            check(
                isinstance(target, list)
                and target
                and all(isinstance(n, str) for n in target),
                "多件取景目标无效",
            )


def check_render(config, info):
    p = config.get("product")
    if not p:
        return
    check(
        p["sourceFingerprint"]
        == fingerprint(info, config.get("model_sha256", config["model"])),
        "源模型已变更，请重新确认档案",
    )
    hidden = set(config.get("sceneState", {}).get("hidden", []))
    tasks, _ = resolve(p, info, hidden)
    targets = {
        (f["id"], state["id"] if state else p.get("activeState")): set(names(group))
        for f, group, state in tasks
    }
    for s in config["shots"]:
        if p.get("activeState"):
            check(
                s.get("stateId") == p["activeState"],
                "当前镜头不属于所选状态，请重新规划",
            )
        if s.get("featureId"):
            feature = next(f for f in p["features"] if f["id"] == s["featureId"])
            if s.get("reason"):
                check(
                    s["reason"].endswith(" · " + feature["claim"]),
                    "卖点文案已更改，请重新生成分镜",
                )
            expected = targets.get((s["featureId"], s.get("stateId")))
            check(
                expected and expected == set(s.get("framing", {}).get("targets", [])),
                "卖点绑定与镜头不符，请重新生成分镜",
            )
        if s.get("stateId"):
            allowed = set(names(scope(p, info, hidden, s["stateId"])))
            check(
                allowed == set(s["visibleParts"]) - hidden,
                "状态成员已变更，请重新生成分镜",
            )


def write_review(root, config, info):
    tasks, skipped = resolve(
        config["product"], info, set(config.get("sceneState", {}).get("hidden", []))
    )
    review = {
        "bindings": [
            {
                "id": f["id"],
                "claim": f["claim"],
                "objects": names(group),
                "state": s["id"] if s else None,
            }
            for f, group, s in tasks
        ],
        "skipped": skipped,
    }
    (root / "bindings.json").write_text(
        json.dumps(review, ensure_ascii=False, indent=2), encoding="utf8"
    )


def events(job):
    offset = 0
    result = []
    for shot in job["shots"]:
        offset -= shot.get("transition", {}).get("frames", 0)
        count = shot["frames"]
        row = {
            "shot": shot["id"],
            "frame": offset,
            "endExclusive": offset + count,
            "type": "shot",
        }
        if shot.get("featureId"):
            row["featureId"] = shot["featureId"]
        result.append(row)
        plan = shot.get("assembly")
        if plan:
            slots = defaultdict(int)
            for tr in plan["tracks"].values():
                if plan["version"] == 2:
                    f = math.ceil((tr["start"] + tr["steps"]) * count / plan["frames"])
                else:
                    f = math.ceil(
                        (tr["start"] + len(tr["keys"]) - 1.5)
                        * (count - 1)
                        / (plan["frames"] - 1)
                    )
                slots[f] += len(tr["members"])
            result.extend(
                {
                    "type": "assembly_landed",
                    "frame": offset + f,
                    "members": n,
                    "shot": shot["id"],
                }
                for f, n in slots.items()
            )
        for item in shot.get("overlays", []):
            result.append(
                {
                    "type": item["type"],
                    "shot": shot["id"],
                    "frame": offset + round(item.get("start", 0) * job["fps"]),
                    "endExclusive": offset
                    + round(item.get("end", shot["seconds"]) * job["fps"]),
                }
            )
        offset += count
    return {
        "fps": job["fps"],
        "frames": offset,
        "events": sorted(result, key=lambda x: x["frame"]),
    }


def run(api, argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", default=api.DEMO)
    parser.add_argument("-o", "--out", type=Path, default=Path("build/analysis"))
    args = parser.parse_args(argv)
    out = args.out.resolve()
    check(not (out / "product.json").exists(), "请选择新的分析目录，已有档案不会被覆盖")
    folder = out / "inspect"
    folder.mkdir(exist_ok=True, parents=True)
    config = api.load(args.source, planning=True)
    config.update(mode="inspect", out=str(folder))
    api.render(config, None)
    info = json.loads((folder / "model.json").read_text(encoding="utf8"))
    p = analyze(
        info,
        config.get("model_sha256", config["model"]),
        config.get("name") or args.source.stem,
        config.get("product"),
    )
    items = {
        "inventory": info,
        "product": p,
        "modules": p["modules"],
        "states": p["states"],
        "evidence": p["features"],
    }
    for name, item in items.items():
        api.save(out / (name + ".json"), item)
    lines = [
        "# 产品理解 · " + p["name"],
        f"可见对象 {len(inventory(info))}，异常 {len(info.get('errors', []))}。",
        "请确认候选模块和各组结构的关系。",
    ]
    lines.extend(
        f"- {item['name']} · {len(item['members'])} 件 · {item['status']}"
        for item in p["modules"] + p["states"]
    )
    (out / "review.md").write_text("\n".join(lines), encoding="utf8")
    print(out / "product.json")
