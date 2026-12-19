"""Shot-local technical graphics. No Blender dependency in the compositor."""

import json
import math
import re
import subprocess
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

PROJECT_POINTS = Path(__file__).with_name("project_points.py")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def number(x):
    return type(x) in (float, int) and math.isfinite(x)


def valid_anchor(v):
    return (
        isinstance(v, list)
        and len(v) == 3
        and all(number(x) and 0 <= x <= 1 for x in v)
    )


def validate(shot):
    items = shot.get("overlays", [])
    require(isinstance(items, list), "overlays must be a list")
    require(isinstance(shot.get("numbered", True), bool), "numbered must be boolean")
    bottom = []
    for item in items:
        require(isinstance(item, dict), "Expected overlay object")
        kind = item.get("type")
        require(
            kind in ("callout", "dimension", "subtitle", "flow", "process"),
            "Unknown overlay type",
        )
        start, end = item.get("start", 0), item.get("end", shot["seconds"])
        require(
            number(start) and number(end) and 0 <= start < end <= shot["seconds"],
            "Invalid overlay time range",
        )
        if kind in ("process", "subtitle"):
            require(
                all(end <= a or start >= b for a, b in bottom),
                "Overlapping bottom captions or process bars",
            )
            bottom.append((start, end))
        for key in ("text", "detail"):
            v = item.get(key, "")
            require(
                isinstance(v, str) and "\n" not in v, "Use single-line overlay text"
            )
        if kind in ("callout", "subtitle"):
            require(item.get("text", "").strip(), "Missing overlay text")
        for key in ("color", "swatch"):
            if key in item:
                require(
                    isinstance(item[key], str)
                    and re.fullmatch("#[0-9a-fA-F]{6}", item[key]),
                    "Use #RRGGBB",
                )
        require(item.get("side", "left") in ("left", "right"), "Invalid side")
        if kind == "dimension":
            require(item.get("axis") in ("x", "y", "z"), "Dimension needs x, y or z")
            require(number(item.get("offset", 0.07)), "Invalid dimension offset")
        if kind in ("flow", "process"):
            require(
                item.get("engine", "native") in ("native", "manim"),
                "Unknown flow engine",
            )
        if kind == "process":
            steps = item.get("steps")
            require(
                isinstance(steps, list)
                and 2 <= len(steps) <= 5
                and all(
                    isinstance(s, str) and s.strip() and "\n" not in s for s in steps
                ),
                "Use two to five process labels",
            )
        if kind == "flow":
            require(
                isinstance(item.get("points"), list) and len(item["points"]) >= 2,
                "A flow needs two or more anchors",
            )
            require(
                number(item.get("speed", 1)) and item.get("speed", 1) > 0,
                "Invalid speed",
            )
        for point in points(item):
            require(
                isinstance(point, dict)
                and isinstance(point.get("target"), str)
                and point["target"].strip(),
                "Missing 3D target",
            )
            require(
                valid_anchor(point.get("anchor", [0.5] * 3)),
                "Anchor must be three fractions from 0 to 1",
            )


def points(item):
    if item["type"] in ("subtitle", "process"):
        return []
    return item["points"] if item["type"] == "flow" else [item]


def caption_timeline(job):
    """Split the shared bottom lane at a transition's midpoint if two labels collide."""
    shots = [
        {**s, "overlays": [dict(e) for e in s.get("overlays", [])]}
        for s in job["shots"]
    ]
    for left, right in pairwise(shots):
        shared = right.get("transition", {}).get("frames", 0) / job["fps"]
        if not shared:
            continue
        shift = left["frames"] / job["fps"] - shared
        split = shared / 2
        for first in left["overlays"]:
            if first["type"] not in ("subtitle", "process"):
                continue
            for second in right["overlays"]:
                if second["type"] not in ("subtitle", "process"):
                    continue
                a, b = first.get("start", 0), first.get("end", left["seconds"])
                c, d = second.get("start", 0), second.get("end", right["seconds"])
                if a < shift + d and shift + c < b:
                    require(
                        a < shift + split and d > split,
                        "Move short captions outside the transition",
                    )
                    first["end"] = min(b, shift + split)
                    second["start"] = max(c, split)
    return {**job, "shots": shots}


def subtitles(job):
    def stamp(seconds):
        minutes, ms = divmod(round(seconds * 1000), 60000)
        hours, minutes = divmod(minutes, 60)
        return f"{hours:02}:{minutes:02}:{ms // 1000:02},{ms % 1000:03}"

    cues = []
    frame = 0
    for shot in job["shots"]:
        frame -= shot.get("transition", {}).get("frames", 0)
        base = frame / job["fps"]
        for item in shot.get("overlays", []):
            if item["type"] == "subtitle":
                a = base + item.get("start", 0)
                b = base + min(
                    item.get("end", shot["seconds"]), shot["frames"] / job["fps"]
                )
                if b > a:
                    cues.append((a, b, item["text"]))
        frame += shot["frames"]
    return "".join(
        f"{i}\n{stamp(a)} --> {stamp(b)}\n{text}\n\n"
        for i, (a, b, text) in enumerate(sorted(cues), 1)
    )


def prepare(job, root, frames, tool):
    tasks = {}
    data = {}
    board = job["mode"] == "board"
    for shot in job["shots"]:
        names = sorted(
            {p["target"] for entry in shot.get("overlays", []) for p in points(entry)}
        )
        measure = shot.get("jury", {}).get("measure")
        if (
            measure
            and measure.get("relative_to")
            and measure["relative_to"] not in names
        ):
            names.append(measure["relative_to"])
        if measure and measure["target"] not in names:
            names.append(measure["target"])
        if not names:
            continue
        folder = root / shot["id"]
        scene = folder / "scene.blend"
        require(scene.is_file(), f"Render {shot['id']} to obtain scene.blend")
        info = json.loads((root / "model.json").read_text(encoding="utf8"))
        groups = {n: info.get("selectors", {}).get(n, []) for n in names}
        req = {
            "targets": names,
            "frames": list(frames(shot, board)),
            "groups": groups,
            "modified": scene.stat().st_mtime_ns,
            "version": 2,
        }
        cache = folder / "projection.json"
        if cache.exists():
            old = json.loads(cache.read_text(encoding="utf8"))
            if old["request"] == req:
                data[shot["id"]] = old["data"]
                continue
        tasks[shot["id"]] = req
    if tasks:
        (root / "projections.json").write_text(
            json.dumps(tasks, ensure_ascii=False), encoding="utf8"
        )
        subprocess.run(
            [
                tool("blender"),
                "-b",
                "--factory-startup",
                "--disable-autoexec",
                "--python-exit-code",
                "1",
                "-P",
                str(PROJECT_POINTS),
                "--",
                str(root),
            ],
            check=True,
        )
        for name, expected in tasks.items():
            cache = json.loads(
                (root / name / "projection.json").read_text(encoding="utf8")
            )
            require(cache["request"] == expected, "Projection metadata mismatch")
            data[name] = cache["data"]
    if not data:
        return {}, 1, "u"
    units = {
        "Millimeters": "mm",
        "Centimeters": "cm",
        "Meters": "m",
        "Inches": "in",
        "Feet": "ft",
    }
    return data, max(info["dimensions"]) / 4, units.get(info.get("units"), "u")


def project(box, anchor, w, h):
    basis = box["basis"]
    pos = [
        sum(a * b for a, b in zip((1, *anchor), column, strict=True))
        for column in zip(*basis, strict=True)
    ]
    if pos[3] <= 1e-7 or abs(pos[2]) > pos[3]:
        return None
    return ((1 + pos[0] / pos[3]) * w / 2, (1 - pos[1] / pos[3]) * h / 2)


@lru_cache(maxsize=64)
def font(path, size):
    return ImageFont.truetype(path, size) if path else ImageFont.load_default(size=size)


def timed(item, t, seconds):
    start, end = item.get("start", 0), item.get("end", seconds)
    if not start <= t < end:
        return 0
    return min(1, (t - start) / 0.16, (end - t) / 0.16)


def pulse(path, phase):
    lengths = [math.dist(a, b) for a, b in pairwise(path)]
    cursor = sum(lengths) * (phase % 1)
    for i, length in enumerate(lengths):
        if length > 0 and cursor <= length:
            return tuple(
                a + (b - a) * cursor / length
                for a, b in zip(path[i], path[i + 1], strict=True)
            )
        cursor -= length
    return path[-1]


@lru_cache(maxsize=2)
def manim_camera(w, h):
    try:
        from manim import Camera
    except ImportError as exc:
        raise ValueError(
            "Install optional Manim or select native flow rendering"
        ) from exc
    return Camera(
        pixel_width=w,
        pixel_height=h,
        frame_width=8 * w / h,
        frame_height=8,
        background_opacity=0,
    )


def flow(canvas, path, phase, color, engine, unit, count=3):
    dots = [pulse(path, phase + j / count) for j in range(count)]
    if engine == "manim":
        w, h = canvas.size
        camera = manim_camera(w, h)
        from manim import Dot, VMobject

        def coords(p):
            return [(p[0] - w / 2) * 8 / h, (h / 2 - p[1]) * 8 / h, 0]

        curve = VMobject(stroke_color=color, stroke_width=3, stroke_opacity=0.75)
        curve.set_points_as_corners([coords(p) for p in path])
        camera.reset()
        camera.capture_mobjects(
            [curve, *[Dot(coords(p), color=color, radius=0.052) for p in dots]]
        )
        canvas.alpha_composite(camera.get_image().convert("RGBA"))
    else:
        draw = ImageDraw.Draw(canvas)
        draw.line(path, fill=color, width=max(1, round(unit * 0.003)), joint="curve")
        for p in dots:
            draw.circle(p, unit * 0.006, fill=color)


def draw_graphics(image, shot, index, job, tracking, family, warnings):
    entries = shot.get("overlays", [])
    if not entries:
        return
    data, scale, units = tracking
    frame = data.get(shot["id"], {}).get(str(index), {})
    w, h = image.size
    u = min(h, w / 1.3)
    t = (index - 0.5) / job["fps"]
    lanes = {"left": [], "right": []}
    labels = [e for e in entries if e["type"] == "callout"]
    for k, entry in enumerate(labels):
        side = entry.get("side", "left")
        lanes[side].append(k)
    ink = "#F5FAFF" if shot.get("ink") == "light" else "#142331"
    counter = 0
    for item in entries:
        kind = item["type"]
        if kind == "callout":
            counter += 1
        alpha = timed(item, t, shot["seconds"])
        if not alpha:
            continue
        if job.get("mode") == "board":
            alpha = 1
        target = item.get("target")
        layer = Image.new("RGBA", (w, h))
        draw = ImageDraw.Draw(layer)
        accent = item.get("color", "#F05B23")
        line = max(1, round(0.0021 * u))

        def txt(x, y, string, size, fill=ink, anchor="lm", limit=0.24, draw=draw):
            px = max(9, round(size * u))
            face = font(family, px)
            while face.getlength(string) > limit * w and px > 9:
                px -= 1
                face = font(family, px)
            require(
                face.getlength(string) <= limit * w, "Overlay text too long: " + string
            )
            draw.text((x, y), string, font=face, fill=fill, anchor=anchor)

        path = [
            project(frame[p["target"]], p.get("anchor", [0.5] * 3), w, h)
            for p in points(item)
        ]
        if kind == "dimension":
            axis = "xyz".index(item["axis"])
            a = list(item.get("anchor", [0, 0, 0]))
            path = []
            for end in (0, 1):
                a[axis] = end
                path.append(project(frame[target], a, w, h))
        if any(p is None or not (0 <= p[0] < w and 0 <= p[1] < h) for p in path):
            warnings.append(
                f"{shot['id']}: skipped off-screen {kind} {target or ''} at frame {index}"
            )
            continue
        if kind == "callout":
            side = item.get("side", "left")
            ids = lanes[side]
            row = ids.index(counter - 1)
            x = w * (0.054 if side == "left" else 0.946)
            y = h * (0.5 if len(ids) == 1 else 0.18 + 0.6 * row / (len(ids) - 1))
            sign = 1 if side == "left" else -1
            align = "lm" if sign == 1 else "rm"
            p = path[0]
            elbow = x + sign * 0.19 * w
            draw.line([(x, y), (elbow, y), p], fill=ink, width=line)
            draw.circle(p, 0.010 * u, fill="white")
            draw.circle(p, 0.006 * u, fill=accent)
            number = f"{counter:02d}   " if shot.get("numbered", True) else ""
            txt(
                x, y - 0.033 * u, number + item["text"], 0.032, anchor=align, limit=0.19
            )
            if item.get("swatch"):
                draw.circle(
                    (x + sign * 0.01 * u, y + 0.028 * u),
                    0.009 * u,
                    fill=item["swatch"],
                    outline=ink,
                    width=1,
                )
            if item.get("detail"):
                txt(
                    x + sign * (0.032 * u if item.get("swatch") else 0),
                    y + 0.028 * u,
                    item["detail"],
                    0.021,
                    anchor=align,
                    limit=0.18,
                )
        elif kind == "dimension":
            a, b = path
            length = math.dist(a, b)
            if length < 0.06 * u:
                warnings.append(f"{shot['id']}: foreshortened dimension {target}")
                continue
            nx, ny = (a[1] - b[1]) / length, (b[0] - a[0]) / length
            dist = item.get("offset", 0.07) * u
            ends = [(x + nx * dist, y + ny * dist) for x, y in path]
            if any(x < 0 or x >= w or y < 0 or y >= h for x, y in ends):
                warnings.append(f"{shot['id']}: dimension line outside frame {target}")
                continue
            draw.line(ends, fill=ink, width=line)
            for p, q in zip(path, ends, strict=True):
                draw.line([p, q], fill=ink, width=line)
                draw.circle(q, 0.005 * u, fill=accent)
            mid = pulse(ends, 0.5)
            value = frame[target]["span"][axis] * scale
            label = f"{value:.2f}".rstrip("0").rstrip(".") + " " + units
            face = font(family, max(10, round(u * 0.027)))
            half = face.getlength(label) / 2 + 0.014 * u
            x, y = mid
            if x - half < 0 or x + half > w or y - 0.024 * u < 0 or y + 0.024 * u > h:
                warnings.append(f"{shot['id']}: dimension label outside frame {target}")
                continue
            draw.rounded_rectangle(
                (x - half, y - 0.024 * u, x + half, y + 0.024 * u),
                radius=0.008 * u,
                fill="#162534",
            )
            txt(x, y, label, 0.027, "white", "mm", 0.75)
        elif kind == "flow":
            flow(
                layer,
                path,
                (t - item.get("start", 0)) * item.get("speed", 0.45),
                accent,
                item.get("engine", "native"),
                u,
            )
        elif kind == "process":
            steps = item["steps"]
            start = item.get("start", 0)
            progress = (t - start) / (item.get("end", shot["seconds"]) - start)
            y = h * 0.875
            nodes = [
                (w * (0.21 + 0.58 * i / (len(steps) - 1)), y) for i in range(len(steps))
            ]
            draw.rounded_rectangle(
                (0.10 * w, y - 0.035 * u, 0.90 * w, y + 0.083 * u),
                radius=0.016 * u,
                fill=(15, 26, 36, 225),
            )
            draw.line(nodes, fill="#8794A3", width=line)
            active = min(len(steps) - 1, int(progress * len(steps)))
            flow(
                layer,
                nodes,
                min(0.999, progress * len(steps) / (len(steps) - 1)),
                accent,
                item.get("engine", "native"),
                u,
                1,
            )
            for j, (x, cy) in enumerate(nodes):
                draw.circle(
                    (x, cy),
                    0.012 * u if j == active else 0.008 * u,
                    fill=accent if j <= active else "#A2AEBD",
                )
                txt(
                    x,
                    cy + 0.043 * u,
                    steps[j],
                    0.028,
                    "white" if j == active else "#C5CED5",
                    "mm",
                    min(0.2, 0.52 / (len(steps) - 1)),
                )
        else:
            text = item["text"]
            face = font(family, max(9, round(0.032 * u)))
            half = min(w * 0.46, face.getlength(text) / 2 + 0.03 * u)
            y = h * 0.913 + (1 - alpha) * 0.022 * u
            draw.rounded_rectangle(
                (w / 2 - half, y - 0.035 * u, w / 2 + half, y + 0.035 * u),
                radius=0.015 * u,
                fill=(15, 26, 36, 220),
            )
            txt(w / 2, y, text, 0.032, "white", "mm", 0.85)
        mask = layer.getchannel("A")
        if alpha < 1:
            mask = mask.point(lambda v, alpha=alpha: round(v * alpha))
        image.paste(layer, mask=mask)
