"""Local, deterministic shot planning and bounded review for static products."""

import argparse
import itertools
import json
import math
import os
from pathlib import Path


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def line(value, field):
    if not isinstance(value, str) or not value.strip() or "\n" in value:
        raise ValueError(f"Expected one line for {field}")
    return value.strip()


def brief_from(path):
    if not path:
        return {}
    if path.suffix.lower() == ".json":
        brief = read(path)
        if not isinstance(brief, dict):
            raise ValueError("Brief must be a JSON object")
        return brief
    lines = [
        s.strip()
        for s in path.read_text(encoding="utf-8-sig").splitlines()
        if s.strip()
    ]
    return dict(zip(("title", "problem", "concept"), lines[:3])) | {
        "features": [{"text": s} for s in lines[3:]]
    }


def box_center(box):
    return [(a + b) / 2 for a, b in zip(*box, strict=True)]


def framing_width(boxes, shot, aspect):
    """Fit world boxes in an orthographic safe area over the planned arc."""
    corners = [p for box in boxes for p in itertools.product(*zip(*box, strict=True))]
    center = shot["target"]
    shift = shot.get("shift", 0)
    left = 0.335 if shot.get("label") and not shot.get("clean") else 0.065
    bottom = 0.835 if shot.get("overlays") else 0.93
    margins = (0.5 + shift - left, 0.435 - shift, 0.43, bottom - 0.5)
    if min(margins) <= 0:
        raise ValueError("Camera shift leaves no space for subject")
    width = 0
    for i in range(13):

        def angle(key, i=i):
            start, end = shot[key]
            return math.radians(start + (end - start) * i / 12)

        a, e = angle("yaw"), angle("pitch")
        ca, sa, ce, se = math.cos(a), math.sin(a), math.cos(e), math.sin(e)
        for x, y, z in corners:
            x, y, z = x - center[0], y - center[1], z - center[2]
            u = x * ca + y * sa
            v = -x * sa * se + y * ca * se + z * ce
            width = max(
                width,
                -u / margins[0] / max(1, aspect),
                u / margins[1] / max(1, aspect),
                v / margins[2] / max(1, 1 / aspect),
                -v / margins[3] / max(1, 1 / aspect),
            )
    return max(0.05, round(width * 1.015, 4))


def fit(shot, parts, aspect):
    name = shot["framing"].get("part")
    targets = shot["framing"].get("targets")
    boxes = (
        [parts[k]["bounds"] for k in targets]
        if targets
        else [parts[name]["bounds"]]
        if name
        else [p["bounds"] for p in parts.values()]
    )
    box = [[fn(v[j] for b in boxes for v in b) for j in range(3)] for fn in (min, max)]
    shot["target"] = box_center(box)
    width = framing_width(boxes, shot, aspect)
    if name:
        width = max(width, 1.28)
    shot["width"] = [round(width * 1.12, 4), width]
    if shot["framing"]["purpose"] == "closing":
        shot["width"].reverse()


def choices(parts):
    roles = {
        "control": 6,
        "top": 5,
        "cushion": 5,
        "tray": 5,
        "housing": 4,
        "frame": 3,
        "panel": 3,
        "grip": 2,
        "unknown": 1,
    }

    def score(p):
        span = max(b - a for a, b in zip(*p["bounds"], strict=True))
        return (span > 0.18, roles.get(p["role"], 0), span)

    ranked = sorted(parts.values(), key=score, reverse=True)
    found = {}
    for p in ranked:
        found.setdefault(p["role"], p["object"])
    return list(found.values()) + [
        p["object"] for p in ranked if p["object"] not in found.values()
    ]


def plan(config, info, brief, seconds):
    if config.get("product"):
        if __package__:
            from . import product
        else:
            import product
        return product.plan(config, info, seconds)[0]
    parts = {p["object"]: p for p in info["parts"]}
    if not parts:
        raise ValueError("No parts to frame")
    fps = config["fps"]
    if not 6 <= seconds <= 600:
        raise ValueError("Choose 6–600 seconds")
    story = {
        k: line(brief[k], k)
        for k in ("title", "problem", "concept", "closing")
        if k in brief
    }
    title = story.get(
        "title", "Dial" if config["model"] == "demo" else Path(config["model"]).stem
    )
    features = brief.get("features", [])
    if not isinstance(features, list):
        raise TypeError("features must be a list")
    ranked = choices(parts)
    details = []
    for feature in features:
        if not isinstance(feature, dict):
            raise TypeError("Use feature objects with text and optional part")
        text = line(feature.get("text"), "feature text")
        import re

        matches = [
            n
            for n in ranked
            if len(n) >= 2
            and n.lower() != "default"
            and re.search(
                r"(?<![a-z0-9_.])" + re.escape(n) + r"(?![a-z0-9_.])",
                text,
                re.IGNORECASE,
            )
        ]
        name = feature.get("part", matches[0] if len(matches) == 1 else None)
        if name is None:
            raise ValueError("卖点缺少唯一的零件绑定，请指定 part 或在产品理解中确认")
        if not isinstance(name, str) or name not in parts:
            raise ValueError(f"Unknown focus mesh {name}. See inspect/model.json")
        details.append((name, text))
    count = max(
        {30: 6, 60: 10, 90: 14, 180: 26}.get(seconds, max(4, round(seconds / 6))),
        len(details) + 3,
    )
    frames = round(seconds * fps)
    if frames < count * max(2, fps):
        raise ValueError("Allow at least one second per shot or shorten the brief")
    wide = config["size"][0] / config["size"][1]
    style = brief.get("style", config.get("style", "competition"))
    result = {
        k: config[k]
        for k in (
            "model",
            "size",
            "fps",
            "samples",
            "font",
            "roles",
            "palette",
            "auto_materials",
            "hdri",
            "brand",
            "space",
            "sceneState",
            "rhino",
            "schemaVersion",
            "materials",
        )
        if k in config
    }
    result.update(style=style, shots=[])
    arcs = [
        (-32, 16, 20, 32),
        (40, 10, 32, 19),
        (-12, 26, 42, 56),
        (20, -24, 16, 23),
        (5, -30, 58, 38),
    ]
    index = 0
    roles_seen = set()
    room = config.get("space")
    if room:
        arcs = [
            (21, 7, 13, 9),
            (9, 27, 25, 16),
            (26, 8, 33, 25),
            (5, 22, 17, 24),
            (24, 12, 35, 27),
        ]
    for i in range(count):
        number = i + 1
        part = None
        caption = ""
        if i == 0:
            purpose = "opening"
            caption = story.get("problem", "")
        elif i == 1:
            purpose = "concept"
            caption = story.get("concept", "")
        elif i == count - 1:
            purpose = "closing"
            caption = story.get("closing", "")
        elif index < len(details):
            purpose = "feature"
            part, caption = details[index]
            index += 1
        elif (i - 2) % 3 == 2 or len(parts) == 1:
            purpose = "overview"
        else:
            purpose = "detail"
            part = next(
                (n for n in ranked if n not in roles_seen), ranked[i % len(ranked)]
            )
            caption = parts[part].get("name", part)
        if part:
            roles_seen.add(part)
        a, b, e, f = arcs[i % len(arcs)]
        if purpose == "closing":
            a, b, e, f = (9, 22, 15, 9) if room else (32, 4, 43, 26)
        if part:
            a, b, e, f = a * 0.6, b * 0.6, max(e, 30), max(f, 36)
        start, end = round(i * frames / count), round(number * frames / count)
        shot = {
            "id": f"s{number:02}_{purpose}",
            "seconds": (end - start) / fps,
            "yaw": [a, b],
            "pitch": [e, f],
            "framing": {"purpose": purpose, "part": part},
        }
        if purpose == "detail":
            shot["auto_detail"] = caption
        if style in ("tech", "nocturne"):
            shot["ink"] = "light"
        if purpose in ("opening", "closing") and wide >= 1.25:
            shot.update(label=title, shift=0.14)
        elif purpose in ("opening", "closing") and not caption:
            caption = title
        if caption:
            shot["overlays"] = [{"type": "subtitle", "text": caption}]
        fit(shot, parts, wide)
        if room:
            shot.update(ease="cinematic")
            if purpose in ("opening", "closing"):
                shot.pop("label", None)
                shot.pop("overlays", None)
                shot["shift"] = 0
                shot.pop("ink", None)
                shot["chapter"] = {"title": title}
                if caption:
                    shot["chapter"]["note"] = caption
                fit(shot, parts, wide)
                factor = 1.65 if room["set"] == "listening" else 1.36
                shot["width"] = [round(w * factor, 4) for w in shot["width"]]
                shot["target"][2] += 0.38
            if purpose == "closing":
                shot.update(daylight=[1, 0.16], lamp=[0.15, 1])
        result["shots"].append(shot)
    return result


def fix(shot, checks, parts, aspect):
    if shot.get("locked") or shot.get("framing", {}).get("purpose") == "compare":
        return False
    issues = {item for check in checks for item in check["issues"]}
    if not issues:
        return False
    before = json.dumps(shot, sort_keys=True)
    alt = None
    if "focus_hidden" in issues:
        alt = next((c["alternative"] for c in checks if "alternative" in c), None)
        if alt:
            a, e = alt
            shot.update(yaw=[a - 5, a + 5], pitch=[e, e])
        elif (
            shot["framing"]["purpose"] == "detail"
            and shot.get("auto_detail")
            and shot.get("overlays")
            == [{"type": "subtitle", "text": shot["auto_detail"]}]
        ):
            # Only automatic suggestions may be replaced with an overview.
            shot["framing"].update(part=None, purpose="overview")
            shot.pop("overlays")
            shot.pop("auto_detail")
            issues.add("reframe")
    if issues - {"focus_hidden"} or alt:
        shot["shift"] = 0.14 if shot.get("label") else 0
        fit(shot, parts, aspect)
    return json.dumps(shot, sort_keys=True) != before


def script(project):
    rows = [
        "# Storyboard",
        "",
        "| Frames | Shot | Subject | Yaw | Pitch | Copy |",
        "|---|---|---|---|---|---|",
    ]
    start = 0
    for s in project["shots"]:
        start -= s.get("transition", {}).get("frames", 0)
        end = start + round(project["fps"] * s["seconds"])
        text = " · ".join(
            [
                s.get("label", ""),
                s.get("chapter", {}).get("title", ""),
                s.get("chapter", {}).get("note", ""),
            ]
            + [v["text"] for v in s.get("overlays", []) if v["type"] == "subtitle"]
        ).strip(" ·")
        subject = s.get("framing", {}).get("part") or "Full product"
        yaw, pitch = (
            " → ".join(f"{angle:g}°" for angle in s[k]) for k in ("yaw", "pitch")
        )
        rows.append(
            f"| {start + 1}–{end} | {s['id']} | {subject.replace('|', '/')} | {yaw} | {pitch} | {text.replace('|', '/')} |"
        )
        start = end
    return "\n".join(rows) + "\n"


def cached(api, job, shot):
    folder = Path(job["out"]) / shot["id"]
    board = job["mode"] == "board"
    stamp = folder / ("review.json" if board else "complete.json")
    if not stamp.exists():
        return False
    expected = api.geometry(job, shot)
    if board:
        expected = {"shot": shot, "geometry": api.geometry(job, shot)}
        if not (folder / "checks.json").is_file():
            return False
    try:
        recorded = read(stamp)
    except (OSError, ValueError):
        return False
    return (
        recorded == expected
        and (folder / "scene.blend").is_file()
        and all((folder / f"f_{i:04}.png").is_file() for i in api.frames(shot, board))
    )


def stage(api, path, root, mode, cpu):
    job = api.load(path)
    out = root / mode
    out.mkdir(exist_ok=True)
    board = mode == "board"
    job.update(mode=mode, out=str(out), device="CPU" if cpu else "AUTO", audit=board)
    if board:
        ratio = min(1, 640 / max(job["size"]))
        job["size"] = [2 * round(x * ratio / 2) for x in job["size"]]
        job["samples"] = min(4, job["samples"])
    changed = [s["id"] for s in job["shots"] if not cached(api, job, s)]
    if changed:
        if board:
            for name in changed:
                (out / name / "review.json").unlink(missing_ok=True)
        api.render(job, changed)
        if board:
            for s in job["shots"]:
                if s["id"] in changed:
                    api.save(
                        out / s["id"] / "review.json",
                        {"shot": s, "geometry": api.geometry(job, s)},
                    )
    api.compose(job)
    api.save(out / "timeline.json", job)
    return changed


def run(api, argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", default=api.DEMO)
    parser.add_argument("--brief", type=Path)
    parser.add_argument(
        "--profile", type=Path, help="Reviewed product.json from analyze"
    )
    parser.add_argument("--seconds", type=int)
    parser.add_argument("-o", "--out", type=Path, default=Path("build/direct"))
    parser.add_argument("--cpu", action="store_true")
    parser.add_argument("--resume", action="store_true")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--plan-only", action="store_true")
    modes.add_argument("--film", action="store_true")
    args = parser.parse_args(argv)
    root = args.out.resolve()
    path = root / "project.json"
    folder = root / "inspect"
    folder.mkdir(parents=True, exist_ok=True)
    if args.resume:
        if (
            args.brief
            or args.profile
            or args.source != api.DEMO
            or args.seconds is not None
        ):
            parser.error(
                "--resume uses the existing project.json. Omit source, --brief and --seconds."
            )
        project = read(path)
        info = read(folder / "model.json")
        original = read(folder / "job.json")
        current = api.load(path)
        if any(
            current.get(k) != original.get(k)
            for k in ("model", "model_sha256", "roles")
        ):
            raise ValueError(
                "Model or role mapping changed. Start in a fresh output directory."
            )
    else:
        if path.exists():
            raise ValueError(
                "Existing project.json. Use --resume or a new output directory."
            )
        config = api.load(args.source, planning=True)
        config.update(mode="inspect", out=str(folder))
        api.render(config, None)
        info = read(folder / "model.json")
        if args.profile:
            config["product"] = read(args.profile)
        if config.get("product"):
            if args.brief:
                parser.error("产品档案已包含卖点，请勿再同时传入 --brief")
            config["shots"] = api.load(args.source)["shots"]
            api.product.write_review(root, config, info)
        project = plan(
            config,
            info,
            brief_from(args.brief),
            args.seconds if args.seconds is not None else 30,
        )
        for k in ("model", "font"):
            if k in project and project[k] not in ("demo", "orris"):
                try:
                    project[k] = os.path.relpath(project[k], root)
                except ValueError:
                    pass
        project = api.projects.migrate(project)
        api.save(path, project)
        api.load(path)
    parts = {p["object"]: p for p in info["parts"]}
    for s in project["shots"]:
        if s.get("locked"):
            continue
        spec = s.get("framing")
        if (
            not isinstance(spec, dict)
            or not spec.get("purpose")
            or "part" not in spec
            or (spec["part"] is not None and spec["part"] not in parts)
            or not all(k in s for k in ("yaw", "pitch", "target", "width"))
        ):
            raise ValueError(
                "Keep director framing metadata and camera arrays, or use the regular render command"
            )
    (root / "storyboard.md").write_text(script(project), encoding="utf8")
    if args.plan_only:
        print(path)
        return
    report = {"passes": []}
    for attempt in range(2):
        changed = stage(api, path, root, "board", args.cpu)
        checks = {
            s["id"]: read(root / "board" / s["id"] / "checks.json")
            for s in project["shots"]
        }
        report["passes"].append({"rendered": changed, "checks": checks})
        if attempt:
            break
        aspect = project["size"][0] / project["size"][1]
        changes = [
            s["id"] for s in project["shots"] if fix(s, checks[s["id"]], parts, aspect)
        ]
        if not changes:
            break
        api.save(root / "before-repair.json", read(path))
        api.save(path, project)
    report["unresolved"] = [
        name for name, rows in checks.items() if any(r["issues"] for r in rows)
    ]
    report["warnings"] = read(root / "board" / "report.json")["warnings"]
    (root / "storyboard.md").write_text(script(project), encoding="utf8")
    api.save(root / "review.json", report)
    if args.film:
        if report["unresolved"] or report["warnings"]:
            raise ValueError(
                f"Review remaining issues before encoding: {root / 'review.json'}"
            )
        report["rendered"] = stage(api, path, root, "render", args.cpu)
        api.save(root / "review.json", report)
    print(root, "unresolved:", report["unresolved"])
