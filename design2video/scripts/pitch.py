"""Competition storyboard compiler and technical presentation graphics."""

import argparse
import json
import math
import os
import re
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

if __package__:
    from . import editorial, graphics
else:
    import editorial
    import graphics

STAGES = {
    "sketch": "FORM STUDY",
    "problem": "QUESTION",
    "solution": "PROPOSAL",
    "development": "ASSEMBLY",
    "section": "SECTION",
    "ergonomics": "HUMAN FACTORS",
    "cmf": "CMF STUDY",
    "final": "PRODUCT",
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def valid(s):
    return isinstance(s, str) and bool(s.strip()) and "\n" not in s


def validate(job, shot, folder, look):
    if "jury" in shot:
        require(
            job["size"][0] / job["size"][1] >= 1.4,
            "Competition layout needs a landscape aspect ratio of at least 1.4",
        )
    if "measurement_mm" in job:
        m = job["measurement_mm"]
        require(
            type(m) in (int, float) and math.isfinite(m) and m > 0,
            "measurement_mm must be a positive reference length",
        )
    if "section" in shot:
        require(
            not shot.get("parts") and not shot.get("spin"),
            "Section a stationary assembly",
        )
        spec = shot["section"]
        require(
            isinstance(spec, dict)
            and spec.get("axis") in ("x", "y", "z")
            and spec.get("side", "low") in ("low", "high"),
            "Invalid section axis or side",
        )
        travel = spec.get("travel")
        require(
            isinstance(travel, list)
            and len(travel) == 2
            and all(type(n) in (float, int) and -0.25 <= n <= 1.25 for n in travel),
            "Use two section fractions",
        )
        keys = spec.get("targets")
        require(
            isinstance(keys, list) and keys and all(valid(s) for s in keys),
            "Section requires explicit targets",
        )
        require(
            re.fullmatch("#[0-9a-fA-F]{6}", str(spec.get("color", "#EF602B"))),
            "Invalid cut face color",
        )
    if "lineup" in shot:
        variants = shot["lineup"]
        require(
            isinstance(variants, list) and 2 <= len(variants) <= 3,
            "Use two or three variants",
        )
        require(
            not any(
                k in shot
                for k in (
                    "section",
                    "parts",
                    "spin",
                    "lens",
                    "focus",
                    "slide",
                    "overlays",
                )
            )
            and not job.get("space")
            and not shot.get("shift")
            and not any(shot.get("target", [0])[:2]),
            "Use a centered orthographic studio shot for CMF",
        )
        for v in variants:
            require(
                isinstance(v, dict) and valid(v.get("name")) and v.get("materials"),
                "Supply name and materials for each variant",
            )
            look(v)
    if "jury" not in shot:
        return
    entry = shot["jury"]
    require(
        isinstance(entry, dict)
        and entry.get("stage") in tuple(STAGES)
        and valid(entry.get("title")),
        "Expected competition stage and title",
    )
    require("note" not in entry or valid(entry["note"]), "Use a one-line note")
    require(
        not any(shot.get(k) for k in ("label", "caption", "chapter")),
        "Keep jury titles separate from shot labels",
    )
    if "drawing" in entry:
        require(valid(entry["drawing"]), "Supply an image path")
        path = (folder / entry["drawing"]).resolve()
        require(
            entry["stage"] == "sketch"
            and path.is_file()
            and path.suffix.lower() in (".png", ".jpg", ".jpeg"),
            "Supply a PNG/JPEG for the sketch stage",
        )
        entry["drawing"] = str(path)
    if "tag" in entry:
        require(valid(entry["tag"]), "Use a one-line tag")
    if "measure" in entry:
        m = entry["measure"]
        require(
            isinstance(m, dict)
            and valid(m.get("target"))
            and m.get("axis") in ("x", "y", "z", "height"),
            "Invalid reference measure",
        )
        require(graphics.valid_anchor(m.get("anchor", [0.5] * 3)), "Invalid anchor")
        off = m.get("offset", 0.06)
        require(
            type(off) in (int, float) and -0.45 <= off <= 0.45,
            "Invalid dimension offset",
        )
        if "comparison" in m:
            require(valid(m["comparison"]), "Use a single line comparison label")
        if "relative_to" in m:
            require(
                m["axis"] == "height" and valid(m["relative_to"]),
                "Relative height needs a second mesh",
            )
        require(
            "lineup" not in shot and "section" not in shot, "Measure the uncut model"
        )


@lru_cache(maxsize=2)
def paper(width, height):
    grid = Image.new("RGB", (width, height), "#FAF8EF")
    draw = ImageDraw.Draw(grid)
    step = max(12, round(height / 19))
    for x in range(0, width, step):
        draw.line((x, 0, x, height), fill="#E5E9E2")
    for y in range(0, height, step):
        draw.line((0, y, width, y), fill="#E5E9E2")
    return grid


@lru_cache(maxsize=2)
def drawing(path, size):
    with Image.open(path) as src:
        base = Image.new("RGB", size, "#FAF8EF")
        layer = ImageOps.contain(src.convert("RGBA"), size)
        base.paste(
            layer, ((size[0] - layer.width) // 2, (size[1] - layer.height) // 2), layer
        )
        return base


def reveal(image, entry, t):
    if t >= 0.94:
        return
    w, h = image.size
    if entry.get("drawing"):
        sheet = drawing(entry["drawing"], image.size)
    else:
        sheet = paper(w, h).copy()
        # Use the shaded frame so the moving silhouette and reveal stay registered.
        edges = image.convert("L").filter(ImageFilter.GaussianBlur(max(0.55, h / 1100)))
        edges = edges.filter(ImageFilter.FIND_EDGES).point(
            lambda p: min(248, max(0, p - 4) * 5)
        )
        ImageDraw.Draw(edges).rectangle((0, 0, w - 1, h - 1), outline=0, width=2)
        sheet.paste("#193947", (0, 0, w, h), edges)
    progress = max(0, (t - 0.24) / 0.70)
    progress = progress * progress * (3 - 2 * progress)
    mask = Image.new("L", (256, 1))
    mask.putdata(
        [max(0, min(255, round((x - 286 * progress + 15) * 17))) for x in range(256)]
    )
    image.paste(sheet, mask=mask.resize((w, h), Image.Resampling.BILINEAR))


def size_data(job, measure, box, tracking):
    axis = measure["axis"]
    idx = "xyz".index(axis) if axis != "height" else 2
    span = box["span"][idx]
    length = span + box["low_z"] if axis == "height" else span
    if job.get("measurement_mm"):
        return length * job["measurement_mm"] / 4, "mm", "assumed longest edge"
    return (
        length * tracking[1],
        tracking[2],
        "source bounds" if tracking[2] != "u" else "model units",
    )


def label_size(value, unit):
    return f"{value:.2f}".rstrip("0").rstrip(".") + " " + unit


def dimension(image, job, shot, entry, frame, tracking, font_path, warnings):
    w, h = image.size
    m = entry["measure"]
    box = tracking[0][shot["id"]][str(frame)][m["target"]]
    axis = m["axis"]
    idx = "xyz".index(axis) if axis != "height" else 2
    if box["span"][idx] < 1e-7:
        warnings.append(f"{shot['id']}: zero reference span")
        return
    anchor = list(m.get("anchor", [0.5, 0.5, 0.5]))
    points = []
    for u in ((-box["low_z"] / box["span"][idx] if axis == "height" else 0), 1):
        anchor[idx] = u
        point = graphics.project(box, anchor, w, h)
        if not point:
            warnings.append(f"{shot['id']}: invalid measurement projection")
            return
        points.append(point)
    a, b = points
    distance = math.dist(a, b)
    if distance < 0.025 * h:
        warnings.append(f"{shot['id']}: reference foreshortened")
        return
    nx, ny = (a[1] - b[1]) / distance, (b[0] - a[0]) / distance
    offset = h * m.get("offset", 0.06)
    tips = [(x + nx * offset, y + ny * offset) for x, y in points]
    x, y = graphics.pulse(tips, 0.5)
    label = label_size(*size_data(job, m, box, tracking)[:2])
    face = graphics.font(font_path, max(9, round(0.031 * h)))
    half = face.getlength(label) / 2 + 0.021 * h
    if any(
        not (0 <= u < w and 0 <= v < h)
        for u, v in points
        + tips
        + [(x - half, y - h * 0.035), (x + half, y + h * 0.035)]
    ):
        warnings.append(f"{shot['id']}: measurement outside frame")
        return
    draw = ImageDraw.Draw(image)
    line = max(1, round(0.0023 * h))
    for p, q in zip(points, tips, strict=True):
        draw.line([p, q], fill="#F96C32", width=line)
        draw.circle(p, h * 0.005, fill="#FF823F", outline="#FFF6EB", width=line)
    draw.line(tips, fill="#F96C32", width=line)
    draw.rounded_rectangle(
        (x - half, y - 0.032 * h, x + half, y + 0.032 * h),
        radius=0.01 * h,
        fill="#132D32",
    )
    draw.text((x, y), label, font=face, anchor="mm", fill="white")


def difference(job, measure, boxes, tracking):
    a, unit, _ = size_data(job, measure, boxes[measure["target"]], tracking)
    b, _, _ = size_data(job, measure, boxes[measure["relative_to"]], tracking)
    return a - b, unit


@lru_cache(maxsize=4)
def wash(w, h, cmf):
    band = Image.new("L", (1, 128))
    band.putdata(
        [
            round(214 * math.exp(-(((y / 128) / (0.234 if cmf else 0.188)) ** 2)))
            for y in range(128)
        ]
    )
    return band.resize((w, h), Image.Resampling.BILINEAR)


def draw(im, job, shot, i, tracking, family, warnings):
    entry = shot["jury"]
    stage = entry["stage"]
    w, h = im.size
    t = (i - 1) / max(1, shot["frames"] - 1)
    if stage == "sketch":
        reveal(im, entry, t)
    light = shot.get("ink") == "light"
    im.paste(
        "#161819" if light else "#F3F1E9", (0, 0, w, h), wash(w, h, stage == "cmf")
    )
    if "measure" in entry:
        dimension(im, job, shot, entry, i, tracking, family, warnings)
    u = min(h, w / 1.6)
    ink = "#F9F6E9" if shot.get("ink") == "light" else "#112D31"
    accent = "#F56A2A" if shot.get("ink") == "light" else "#BF491B"
    draw = ImageDraw.Draw(im)
    number = job.get("proof_index") or next(
        j for j, s in enumerate(job["shots"], 1) if s["id"] == shot["id"]
    )
    total = job.get("proof_total", len(job["shots"]))

    def line(text, x, y, scale, limit, kind="sans", align="lm", color=ink):
        if not text:
            return
        custom = job.get("brand", {}).get(kind)
        if not text.isascii() and not custom:
            custom = (
                "C:/Windows/Fonts/STZHONGS.TTF"
                if kind == "display" and Path("C:/Windows/Fonts/STZHONGS.TTF").is_file()
                else family
            )
        px = max(8, round(scale * u))
        while True:
            font = editorial.face(custom, px, kind == "display")
            if font.getlength(text) < limit * w:
                break
            px -= 1
            require(px >= 7, "Shorten competition copy for " + shot["id"])
        draw.text((x, y), text, font=font, fill=color, anchor=align)

    x = 0.056 * w
    line(f"{number:02}    /    {STAGES[stage]}", x, 0.095 * h, 0.023, 0.32)
    line(
        f"{number:02}    —    {total:02}",
        0.945 * w,
        0.095 * h,
        0.021,
        0.17,
        align="rm",
    )
    stroke = max(1, round(0.002 * u))
    draw.line((x, 0.137 * h, 0.944 * w, 0.137 * h), fill=ink, width=stroke)
    draw.line(
        (x, 0.137 * h, x + 0.888 * w * (number - 1 + t) / total, 0.137 * h),
        fill=accent,
        width=2 * stroke,
    )
    if shot.get("lineup"):
        line(entry["title"], x, 0.216 * h, 0.058, 0.34, "display")
        line(entry.get("note"), 0.94 * w, 0.217 * h, 0.026, 0.45, align="rm")
        count = len(shot["lineup"])
        ease = shot.get("ease", "smooth")
        u_time = t if ease == "linear" else t * t * (3 - 2 * t)
        if ease == "cinematic":
            u_time = t**3 * (t * (6 * t - 15) + 10)
        field = shot.get("width", [7.4, 7.4])
        span = (field[0] * (1 - u_time) + field[1] * u_time) * max(1, w / h)
        for j, v in enumerate(shot["lineup"]):
            cx = w * (0.5 + (j - (count - 1) / 2) * 4.95 / span)
            spec = next(iter(v["materials"].values()))
            draw.circle(
                (cx - 0.079 * u, 0.815 * h),
                0.012 * u,
                fill=spec.get("color", "#EFE4D5"),
                outline=ink,
                width=stroke,
            )
            line(v["name"], cx + 0.02 * u, 0.815 * h, 0.031, 0.19, align="mm")
        return
    line(
        entry["title"],
        x,
        0.418 * h,
        0.11 if stage == "final" else 0.068,
        0.247,
        "display",
    )
    draw.line((x, 0.508 * h, x + 0.042 * w, 0.508 * h), fill=accent, width=2 * stroke)
    line(entry.get("note"), x, 0.57 * h, 0.028, 0.242)
    if stage == "sketch":
        source = "SUPPLIED SKETCH" if entry.get("drawing") else "MODEL CONTOURS"
    elif entry.get("measure"):
        source = (
            "ASSUMED SCALE"
            if job.get("measurement_mm")
            else ("MODEL UNITS" if tracking[2] == "u" else "BOUNDING BOX")
        )
    elif shot.get("section"):
        source = "CONCEPT SECTION"
    else:
        source = entry.get("tag", "")
    line(source, x, 0.895 * h, 0.021, 0.25)
    if entry.get("measure", {}).get("relative_to"):
        m = entry["measure"]
        gap, unit = difference(job, m, tracking[0][shot["id"]][str(i)], tracking)
        line(m.get("comparison", "HEIGHT DIFFERENCE"), x, 0.704 * h, 0.024, 0.25)
        line(label_size(gap, unit), x, 0.772 * h, 0.042, 0.22, "display")


def report(job, out, tracking):
    log = []
    cursor = 0
    for s in job["shots"]:
        cursor -= s.get("transition", {}).get("frames", 0)
        row = {"shot": s["id"], "first": cursor + 1, "last": cursor + s["frames"]}
        cursor += s["frames"]
        info = s.get("jury", {})
        row.update({k: v for k, v in info.items() if k in ("stage", "title", "note")})
        if info.get("stage") == "sketch":
            row["drawing"] = (
                "supplied" if info.get("drawing") else "edge pass from rendered frames"
            )
        if s.get("section"):
            row["section"] = s["section"]
            row["concept_only"] = True
            if job["model"] == "demo" and (
                "Housing" in s["section"]["targets"]
                or "Body" in s["section"]["targets"]
            ):
                row["housing"] = "illustrative recessed shell and spindle"
        if info.get("measure"):
            m = info["measure"]
            samples = [
                size_data(job, m, boxes[m["target"]], tracking)
                for boxes in tracking[0][s["id"]].values()
            ]
            row["measurement"] = {
                **m,
                "min": round(min(v[0] for v in samples), 3),
                "max": round(max(v[0] for v in samples), 3),
                "unit": samples[0][1],
                "source": samples[0][2],
            }
            if m.get("relative_to"):
                deltas = [
                    difference(job, m, x, tracking)[0]
                    for x in tracking[0][s["id"]].values()
                ]
                row["measurement"]["delta"] = [
                    round(min(deltas), 3),
                    round(max(deltas), 3),
                ]
        if s.get("lineup"):
            row["variants"] = s["lineup"]
        log.append(row)
    (out / "competition.json").write_text(
        json.dumps(log, indent=2, ensure_ascii=False), encoding="utf8"
    )


def compile_plan(config, info, brief, duration):
    """Translate the evidence in a brief into editable, time-balanced jury shots."""
    if config.get("product"):
        if __package__:
            from . import product
        else:
            import product
        return product.plan(config, info, duration, competition=True)[0]
    if __package__:
        from . import director
    else:
        import director
    require(
        isinstance(brief, dict)
        and all(valid(brief.get(key)) for key in ("title", "problem", "solution")),
        "Provide title, problem and solution in the brief",
    )
    require(6 <= duration <= 600, "Use 6 to 600 whole seconds")
    for key in ("steps", "measures", "lineup"):
        require(isinstance(brief.get(key, []), list), f"{key} must be a list")
    if "drawing" in brief:
        require(valid(brief["drawing"]), "Supply a drawing path")
    for key in (
        "idea",
        "question",
        "answer",
        "section_title",
        "section_note",
        "closing",
        "cmf_title",
        "cmf_note",
    ):
        if key in brief:
            require(valid(brief[key]), f"Use a single line for {key}")
    result = {
        k: config[k]
        for k in (
            "model",
            "fps",
            "size",
            "samples",
            "font",
            "brand",
            "auto_materials",
            "palette",
            "materials",
            "hdri",
            "measurement_mm",
            "roles",
            "sceneState",
            "rhino",
            "schemaVersion",
        )
        if k in config
    }
    result["style"] = "competition"
    if "measurement_mm" in brief:
        result["measurement_mm"] = brief["measurement_mm"]
    parts = {p["object"]: p for p in info["parts"]}
    aspect = config["size"][0] / config["size"][1]
    shots = []

    def add(stage, title, note="", yaw=(18, 18), pitch=(24, 24), **extra):
        item = {
            "id": f"s{len(shots) + 1:02}_{stage}",
            "yaw": list(yaw),
            "pitch": list(pitch),
            "shift": 0.15,
            "ease": "cinematic",
            "jury": {
                "stage": stage,
                "title": title,
                **({"note": note} if note else {}),
            },
            **extra,
        }

        boxes = [p["bounds"] for p in parts.values()]
        item["target"] = director.box_center(
            [
                [fn(v[j] for b in boxes for v in b) for j in range(3)]
                for fn in (min, max)
            ]
        )
        width = director.framing_width(boxes, {**item, "label": title}, aspect) * 1.20
        item["width"] = [round(width, 4)] * 2
        shots.append(item)

        return item

    sketch = add("sketch", brief["title"], brief.get("idea", ""), yaw=(-18, 15))
    if brief.get("drawing"):
        sketch["jury"]["drawing"] = brief["drawing"]
    before = add(
        "problem",
        brief.get("question", "设计问题"),
        brief["problem"],
        materials=brief.get("baseline", {}),
    )
    after = add("solution", brief.get("answer", "设计回应"), brief["solution"])
    if before["materials"]:
        after["transition"] = {
            "type": "wipe",
            "frames": max(1, round(config["fps"] * 0.42)),
        }
    for entry in brief.get("steps", []):
        require(
            isinstance(entry, dict) and valid(entry.get("title")),
            "Explain each development step",
        )
        item = add("development", entry["title"], entry.get("note", ""), yaw=(-12, 12))
        for k in (
            "parts",
            "spread",
            "materials",
            "spin",
            "lift",
            "width",
            "yaw",
            "pitch",
            "target",
        ):
            if k in entry:
                item[k] = entry[k]
    if brief.get("section"):
        add(
            "section",
            brief.get("section_title", "内部结构"),
            brief.get("section_note", "动态剖切示意"),
            yaw=(-12, 16),
            pitch=(17, 24),
            section=brief["section"],
        )
    for item in brief.get("measures", []):
        require(
            isinstance(item, dict) and valid(item.get("title")),
            "Name each human-factor measurement",
        )
        shot = add(
            "ergonomics",
            item["title"],
            item.get("note", "模型参考值"),
            yaw=(6, 6),
            pitch=(9, 9),
        )
        shot["jury"]["measure"] = {
            k: v for k, v in item.items() if k not in ("title", "note")
        }
    if brief.get("lineup"):
        shot = add(
            "cmf",
            brief.get("cmf_title", "材质与配色"),
            brief.get("cmf_note", "表面处理提案"),
            yaw=(12, -12),
            lineup=brief["lineup"],
        )
        shot["shift"] = 0
        span = max(
            4.95 * len(brief["lineup"]) / max(1, aspect) * 1.1,
            max(shot["width"]) * 1.45,
        )
        shot["width"] = [round(span, 4)] * 2
    final = brief.get("final_style", "nocturne")
    add(
        "final",
        brief["title"],
        brief.get("closing", ""),
        yaw=(-26, -6),
        pitch=(14, 24),
        style=final,
        ink="light" if final in ("nocturne", "tech") else "dark",
    )
    fps = config["fps"]
    total = round(fps * duration) + sum(
        s.get("transition", {}).get("frames", 0) for s in shots
    )
    require(total >= len(shots) * max(2, fps), "Allow at least a second per shot")
    for i, shot in enumerate(shots):
        shot["seconds"] = (
            round(total * (i + 1) / len(shots)) - round(total * i / len(shots))
        ) / fps
    result["shots"] = shots
    return result


def retime_demo(project, duration):
    """Keep the authored pacing and scale overlaps to hit the frame budget."""
    require(8 <= duration <= 600, "Use 8 to 600 whole seconds for the eight-shot demo")
    shots = project["shots"]
    fps = project["fps"]
    weights = [s["seconds"] * fps for s in shots]
    overlap = sum(s.get("transition", {}).get("frames", 0) for s in shots)
    factor = duration * fps / (sum(weights) - overlap)
    for shot in shots:
        tr = shot.get("transition")
        if tr:
            tr["frames"] = max(1, round(tr["frames"] * factor))
    budget = duration * fps + sum(
        s.get("transition", {}).get("frames", 0) for s in shots
    )
    for i, shot in enumerate(shots):
        ends = [round(budget * sum(weights[:j]) / sum(weights)) for j in (i, i + 1)]
        shot["seconds"] = (ends[1] - ends[0]) / fps
    return project


def run(api, argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path, nargs="?")
    parser.add_argument("--brief", type=Path)
    parser.add_argument(
        "--profile", type=Path, help="Reviewed product.json from analyze"
    )
    parser.add_argument("--seconds", type=int)
    parser.add_argument("-o", "--out", type=Path, default=Path("build/competition"))
    parser.add_argument("--cpu", action="store_true")
    parser.add_argument("--resume", action="store_true")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--film", action="store_true")
    group.add_argument("--plan-only", action="store_true")
    args = parser.parse_args(argv)
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=True)
    path = root / "project.json"
    if args.resume:
        require(
            not args.model
            and not args.brief
            and not args.profile
            and args.seconds is None,
            "Resume reads project.json directly",
        )
    else:
        require(not path.exists(), "Use --resume or a new output folder")
        if not args.model and not args.brief and not args.profile:
            project = json.loads(
                api.DEMO.with_name("competition.json").read_text(encoding="utf8")
            )
            if args.seconds is not None:
                retime_demo(project, args.seconds)
        else:
            brief = (
                json.loads(args.brief.read_text(encoding="utf-8-sig"))
                if args.brief
                else {}
            )
            require(isinstance(brief, dict), "Brief must be an object")
            if brief.get("drawing"):
                require(valid(brief["drawing"]), "Expected an image path")
                brief["drawing"] = str((args.brief.parent / brief["drawing"]).resolve())
            config = api.load(args.model or api.DEMO, planning=True)
            view = root / "inspect"
            view.mkdir(exist_ok=True)
            config.update(out=str(view), mode="inspect")
            api.render(config, None)
            info = json.loads((view / "model.json").read_text(encoding="utf8"))
            if args.profile:
                config["product"] = json.loads(
                    args.profile.read_text(encoding="utf-8-sig")
                )
            if config.get("product"):
                require(not args.brief, "产品档案已包含卖点，请勿再同时传入 --brief")
                config["shots"] = api.load(args.model or api.DEMO)["shots"]
                api.product.write_review(root, config, info)
            project = compile_plan(
                config, info, brief, 30 if args.seconds is None else args.seconds
            )
            for k in ("model", "font"):
                if k in project and project[k] not in ("demo", "orris"):
                    try:
                        project[k] = os.path.relpath(project[k], root)
                    except ValueError:
                        pass
        pending = root / ".d2v-proposed.json"
        api.save(pending, api.projects.migrate(project))
        api.load(pending)
        pending.replace(path)
    job = api.load(path)
    start = 0
    rows = [
        "# Competition film",
        "",
        "| Frames | Shot | Title | Description |",
        "|---|---|---|---|",
    ]
    for shot in job["shots"]:
        start -= api.overlap(shot)
        end = start + shot["frames"]
        j = {
            k: str(v).replace("|", "∣")
            for k, v in shot.get("jury", {}).items()
            if k in ("title", "note")
        }
        rows.append(
            f"| {start + 1}–{end} | {shot['id']} | {j.get('title', '')} | {j.get('note', '')} |"
        )
        start = end
    (root / "storyboard.md").write_text("\n".join(rows) + "\n", encoding="utf8")
    print(path, start, "frames")
    if args.plan_only:
        return
    board = root / "board"
    board.mkdir(exist_ok=True)
    job.update(out=str(board), mode="board", device="CPU" if args.cpu else "AUTO")
    ratio = min(1, 640 / max(job["size"]))
    job["size"] = [2 * round(x * ratio / 2) for x in job["size"]]
    job["samples"] = min(4, job["samples"])
    api.render(job, None)
    api.compose(job)
    if args.film:
        if __package__:
            from . import director
        else:
            import director
        director.stage(api, path, root, "render", args.cpu)
