"""Design2Video command-line director."""

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

if (Path(__file__).parent / "_deps").is_dir():
    sys.path.insert(0, str(Path(__file__).parent / "_deps"))

from PIL import Image, ImageDraw, ImageFont, ImageStat

if __package__:
    from . import (
        assembly,
        editorial,
        graphics,
        keyframes,
        pitch,
        product,
        projects,
        spatial,
    )
else:
    import assembly
    import editorial
    import graphics
    import keyframes
    import pitch
    import product
    import projects
    import spatial

HERE = Path(__file__).resolve().parent
DEMO = HERE.parent / "assets" / "dial.json"
WORKER = HERE / "studio.py"


def tool(name):
    path = shutil.which(os.environ.get(name.upper(), name))
    if not path and name == "blender":
        candidates = sorted(
            Path(os.getenv("ProgramFiles", "C:/Program Files")).glob(
                "Blender Foundation/Blender */blender.exe"
            )
        )
        candidates += [Path("/Applications/Blender.app/Contents/MacOS/Blender")]
        path = next((str(p) for p in reversed(candidates) if p.is_file()), None)
    if not path:
        raise ValueError(f"Set {name.upper()} to the executable path")
    return path


def check(ok, message):
    if not ok:
        raise ValueError(message)


def vector(value, n):
    return (
        isinstance(value, list)
        and len(value) == n
        and all(type(x) in (int, float) and math.isfinite(x) for x in value)
    )


def validate_look(config):
    check(
        config.get("style", "classic")
        in (
            "classic",
            "tech",
            "industrial",
            "nordic",
            "competition",
            "atelier",
            "nocturne",
        ),
        "Unknown style",
    )
    rules = config.get("materials", {})
    check(isinstance(rules, dict), "Expected a materials object")
    for name, spec in rules.items():
        check(
            isinstance(spec, dict)
            and spec.get("type")
            in (
                "oak",
                "linen",
                "aluminum",
                "matte",
                "bronze",
                "ceramic",
                "anodized",
                "leather",
                "knit",
                "walnut",
            ),
            f"{name}: invalid material type",
        )
        check(
            set(spec) <= {"type", "color", "roughness", "scale"},
            f"{name}: unknown material parameter",
        )
        if "color" in spec:
            check(
                isinstance(spec["color"], str)
                and re.fullmatch("#[0-9a-fA-F]{6}", spec["color"]),
                f"{name}: expected #RRGGBB",
            )
        rough, scale = spec.get("roughness", 0.5), spec.get("scale", 1)
        check(
            vector([rough, scale], 2) and 0 <= rough <= 1 and 0 < scale <= 50,
            f"{name}: invalid roughness or scale",
        )


def overlap(shot):
    return shot.get("transition", {}).get("frames", 0)


def validate_timing(shots):
    for i, shot in enumerate(shots):
        if "transition" in shot:
            tr = shot["transition"]
            check(
                i > 0
                and isinstance(tr, dict)
                and tr.get("type") in ("wipe", "dissolve")
                and type(tr.get("frames")) is int
                and tr["frames"] > 0,
                f"{shot['id']}: invalid incoming transition",
            )
    for i, shot in enumerate(shots):
        outgoing = overlap(shots[i + 1]) if i + 1 < len(shots) else 0
        check(
            overlap(shot) + outgoing < shot["frames"],
            f"{shot['id']}: transitions exceed shot length",
        )


def load(path, *, planning=False):
    if path.suffix.lower() in {".3dm", ".glb", ".gltf", ".obj"}:
        data = {
            "model": path.name,
            "shots": [
                {
                    "id": "orbit",
                    "seconds": 4,
                    "yaw": [-35, 35],
                    "pitch": [24, 35],
                    "width": [7.4, 6.7],
                    "clean": True,
                }
            ],
        }
    else:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    data = projects.versioned(data)
    keyframes.validate_state(data.get("sceneState", {}))
    if "rhino" in data:
        options = data["rhino"]
        check(
            isinstance(options, dict)
            and set(options) <= {"quality", "partial", "cacheId"}
            and options.get("quality", "standard")
            in ("fast", "standard", "fine", "embedded")
            and type(options.get("partial", False)) is bool,
            "Invalid Rhino import settings",
        )
    if planning:
        data["shots"] = [{"id": "inspect", "seconds": 2}]
    model = data.get("model")
    check(isinstance(model, str), "Set model to demo or a model file")
    if model not in ("demo", "orris"):
        src = (path.parent / model).resolve()
        check(
            src.is_file() and src.suffix.lower() in {".obj", ".glb", ".gltf", ".3dm"},
            "Expected an existing 3DM, OBJ, GLB or glTF",
        )
        data["model"] = str(src)
        with src.open("rb") as stream:
            digest = hashlib.sha256()
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        data["model_sha256"] = digest.hexdigest()
    if "brand" in data:
        editorial.validate(data["brand"], path.parent)
    check(
        data.get("auto_materials", "off") in ("off", "product", "furniture"),
        "Invalid material profile",
    )
    if "hdri" in data:
        env = data["hdri"]
        check(
            isinstance(env, dict) and isinstance(env.get("path"), str), "Set hdri.path"
        )
        strength, rotation = env.get("strength", 0.25), env.get("rotation", 0)
        check(
            vector([strength, rotation], 2) and 0 <= strength <= 20,
            "Invalid environment settings",
        )
        if env["path"].startswith("builtin:"):
            check(
                re.fullmatch("builtin:[a-zA-Z0-9_-]+", env["path"]),
                "Invalid built-in HDRI",
            )
        else:
            image = (path.parent / env["path"]).resolve()
            check(
                image.suffix.lower() in (".hdr", ".exr") and image.is_file(),
                "Missing HDR/EXR environment",
            )
            env["path"] = str(image)
            with image.open("rb") as stream:
                digest = hashlib.sha256()
                for block in iter(lambda: stream.read(1048576), b""):
                    digest.update(block)
                env["sha256"] = digest.hexdigest()
    size = data.setdefault("size", [1280, 720])
    check(
        vector(size, 2)
        and all(type(x) is int and 128 <= x <= 8192 and x % 2 == 0 for x in size),
        "Use even dimensions 128–8192",
    )
    for key, default, limit in [("fps", 24, 120), ("samples", 16, 4096)]:
        x = data.setdefault(key, default)
        check(type(x) is int and 1 <= x <= limit, f"Invalid {key}")
    if "font" in data:
        check(
            isinstance(data["font"], str) and (path.parent / data["font"]).is_file(),
            "Missing font",
        )
        data["font"] = str((path.parent / data["font"]).resolve())
    roles = data.get("roles", {})
    palette = data.get("palette", {})
    check(
        isinstance(palette, dict)
        and all(
            isinstance(v, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", v)
            for v in palette.values()
        ),
        "Expected palette colors in #RRGGBB",
    )
    check(
        isinstance(roles, dict)
        and all(isinstance(v, str) and v.strip() for v in roles.values()),
        "Expected object to role mapping",
    )
    validate_look(data)
    shots = data.get("shots")
    check(isinstance(shots, list) and shots, "Add shots")
    seen = set()
    for shot in shots:
        check(isinstance(shot, dict), "Expected shot object")
        name = shot.get("id", "")
        check(
            isinstance(name, str)
            and re.fullmatch("[a-zA-Z0-9_-]{1,64}", name)
            and name.lower() not in seen,
            "Use unique, simple shot IDs",
        )
        seen.add(name.lower())
        if "focus" in shot:
            check(
                isinstance(shot["focus"], str)
                and shot["focus"]
                and "target" not in shot,
                "Use either a focus selector or target coordinates",
            )
        for key in ("label", "caption"):
            check(
                isinstance(shot.get(key, ""), str) and "\n" not in shot.get(key, ""),
                f"{name}: use single-line {key}",
            )
        seconds = shot.get("seconds")
        check(vector([seconds], 1) and 0 < seconds <= 3600, f"{name}: invalid seconds")
        shot["frames"] = round(seconds * data["fps"])
        check(2 <= shot["frames"] <= 1048574, f"{name}: need at least 2 frames")
        validate_look(shot)
        graphics.validate(shot)
        assembly.validate(shot)
        keyframes.validate(shot)
        pitch.validate(data, shot, path.parent, validate_look)
        for key in (
            "pitch",
            "yaw",
            "width",
            "lift",
            "spread",
            "target",
            "slide",
            "rack",
            "lens",
        ):
            if key in shot:
                check(
                    vector(shot[key], 3 if key == "target" else 2),
                    f"{name}: invalid {key}",
                )
        check(
            min(shot.get("width", [1])) > 0 and vector([shot.get("shift", 0)], 1),
            f"{name}: invalid framing",
        )
        check(
            all(-90 <= x <= 90 for x in shot.get("pitch", [])),
            "Use pitch between -90 and 90",
        )
        check(
            all(10 <= x <= 300 for x in shot.get("lens", [])),
            f"{name}: lens must be 10–300 mm",
        )
        check("rack" not in shot or "fstop" in shot, f"{name}: rack needs fstop")
        if "fstop" in shot:
            check(
                "lens" in shot
                and vector([shot["fstop"]], 1)
                and 0.1 <= shot["fstop"] <= 64,
                f"{name}: fstop needs perspective lens and range 0.1–64",
            )
        check(
            shot.get("ease", "smooth") in ("smooth", "linear", "cinematic"),
            f"{name}: invalid easing",
        )
        check(
            vector([shot.get("sweep", 0)], 1) and 0 <= shot.get("sweep", 0) <= 10000,
            f"{name}: invalid sweep power",
        )
        parts = shot.get("parts", {})
        check(
            isinstance(parts, dict) and all(vector(v, 3) for v in parts.values()),
            f"{name}: invalid parts",
        )
        check(not parts or "spread" in shot, f"{name}: missing spread")
    product.validate_shots(data)
    spatial.validate(data)
    validate_timing(shots)
    return data


def frames(shot, board):
    n = shot["frames"]
    return sorted({1, (n + 1) // 2, n}) if board else range(1, n + 1)


def save(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")


def geometry(job, shot):
    return {
        **({"rhino": job["rhino"]} if "rhino" in job else {}),
        **(
            {"hidden": job["sceneState"]["hidden"]}
            if job.get("sceneState", {}).get("hidden")
            else {}
        ),
        **({"space": job["space"]} if job.get("space") else {}),
        **(
            {"auto_materials": job["auto_materials"]}
            if job.get("auto_materials")
            else {}
        ),
        **({"hdri": job["hdri"]} if job.get("hdri") else {}),
        **(
            {"style": shot.get("style", job.get("style"))}
            if "style" in shot or "style" in job
            else {}
        ),
        **(
            {"materials": [[k, v] for k, v in job["materials"].items()]}
            if job.get("materials")
            else {}
        ),
        **(
            {"shot_materials": [[k, v] for k, v in shot["materials"].items()]}
            if shot.get("materials")
            else {}
        ),
        **({"roles": job["roles"]} if job.get("roles") else {}),
        **(
            {"palette": [[k, v] for k, v in job["palette"].items()]}
            if job.get("palette")
            else {}
        ),
        **{k: job[k] for k in ("model", "fps", "size", "samples")},
        **(
            {"model_sha256": job["model_sha256"]}
            if job["model"] not in ("demo", "orris")
            else {}
        ),
        "shot": {
            k: v
            for k, v in shot.items()
            if k
            not in (
                "featureId",
                "locked",
                "reason",
                "stateId",
                "framing",
                "jury",
                "chapter",
                "auto_detail",
                "label",
                "caption",
                "ink",
                "clean",
                "transition",
                "overlays",
                "numbered",
                "materials",
                "style",
            )
        },
    }


def reuse_rhino(job, out):
    """Only Studio's worker can reuse the full mesh stream from a verified upload."""
    root = os.getenv("D2V_STUDIO_MODELS")
    source = Path(job["model"]).resolve()
    folder = source.parent
    key = job.get("rhino", {}).get("cacheId")
    if (
        not root
        or not key
        or folder.parent != Path(root).resolve()
        or source.name != "source.3dm"
    ):
        return False
    marker = folder / "ready.json"
    if not marker.is_file():
        raise ValueError("Rhino 网格缓存不可用，请重新导入")
    info = json.loads(marker.read_text(encoding="utf8"))
    if info.get("source") != job["model_sha256"] or info.get("cacheId") != key:
        raise ValueError("Rhino 源文件或网格缓存发生变化，请重新导入")
    digest = hashlib.sha256()
    for name in ("rhino.json", "rhino.bin"):
        with (folder / name).open("rb") as src, (out / name).open("wb") as dest:
            for chunk in iter(lambda: src.read(4 * 1024 * 1024), b""):
                digest.update(chunk)
                dest.write(chunk)
    check(digest.hexdigest() == key, "Rhino 网格缓存损坏，请重新导入")
    return True


def render(job, only):
    out = Path(job["out"])
    ids = {only} if isinstance(only, str) else only
    selected = [s for s in job["shots"] if not ids or s["id"] in ids]
    check(selected, "Unknown --shot")
    (out / "model.json").unlink(missing_ok=True)
    if Path(job["model"]).suffix.lower() == ".3dm":
        if __package__:
            from .rhino_bridge import prepare
        else:
            from rhino_bridge import prepare
        options = job.get("rhino", {})
        if not reuse_rhino(job, out):
            prepare(
                job["model"],
                out,
                quality=options.get("quality", "standard"),
                partial=options.get("partial", False),
            )
    if job["mode"] != "inspect":
        for shot in selected:
            (out / shot["id"] / "complete.json").unlink(missing_ok=True)
    request = dict(job, shots=selected)
    if job["mode"] == "render":
        request["stamps"] = {s["id"]: geometry(job, s) for s in selected}
    save(out / "job.json", request)
    subprocess.run(
        [
            tool("blender"),
            "-b",
            "--factory-startup",
            "--disable-autoexec",
            "--python-exit-code",
            "1",
            "-P",
            str(WORKER),
            "--",
            str(out / "job.json"),
        ],
        check=True,
    )
    check((out / "model.json").exists(), "Missing model inventory")
    if job["mode"] == "render":
        for shot in selected:
            check(
                (out / shot["id"] / "complete.json").is_file(),
                f"Unfinished shot {shot['id']}",
            )


def font_family(job):
    family = job.get("font")
    if not family:
        family = next(
            (
                p
                for p in (
                    "C:/Windows/Fonts/msyhbd.ttc",
                    editorial.cjk_font(),
                    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
                    "/System/Library/Fonts/Helvetica.ttc",
                )
                if p and Path(p).exists()
            ),
            None,
        )

    return family


def typography(job, shot, index):
    index = job.get("proof_index", index)
    if shot.get("chapter"):
        return editorial.chapter(job, shot)
    if job.get("brand"):
        return editorial.lockup(job, shot, index)
    w, h = job["size"]
    layer = Image.new("RGBA", (w, h))
    if shot.get("clean") or not shot.get("label"):
        return layer
    draw = ImageDraw.Draw(layer)
    color = "#ffffff" if shot.get("ink") == "light" else "#171d22"
    x, y = int(0.058 * w), int(0.33 * h)
    unit = min(w / 1.77, h)
    family = font_family(job)

    def line(text, at, scale, max_width):
        size = max(9, round(unit * scale))
        while True:
            font = (
                ImageFont.truetype(family, size)
                if family
                else ImageFont.load_default(size=size)
            )
            if font.getlength(text) <= max_width * w:
                break
            size -= 1
            check(size >= 8, f"Shorten text in {shot['id']}")
        draw.text((x, at), text, font=font, fill=color, anchor="lt")

    line(
        f"{index:02d}   /   {job.get('proof_total', len(job['shots'])):02d}",
        y,
        0.025,
        0.2,
    )
    draw.rectangle(
        (x, y + 0.052 * unit, x + 0.052 * unit, y + 0.06 * unit), fill="#fa521d"
    )
    line(shot["label"], y + 0.098 * unit, 0.104, 0.237)
    line(shot.get("caption", ""), y + 0.24 * unit, 0.021, 0.249)
    return layer


def mix_frames(a, b, kind, t):
    if kind == "dissolve":
        return Image.blend(a, b, t)
    if kind != "wipe":
        raise ValueError("Unknown transition")
    edge = round(a.width * t)
    result = a.copy()
    result.paste(b.crop((0, 0, edge, a.height)), (0, 0))
    return result


def compose(job):
    out = Path(job["out"])
    board = job["mode"] == "board"
    if not board:
        job = graphics.caption_timeline(job)
    w, h = job["size"]
    tiles = []
    warnings = []
    total = 0
    pipe = None
    family = font_family(job)
    review = editorial.Review()
    tracking = graphics.prepare(job, out, frames, tool)
    if not board:
        for shot in job["shots"]:
            stamp = out / shot["id"] / "complete.json"
            check(
                stamp.is_file()
                and json.loads(stamp.read_text(encoding="utf8")) == geometry(job, shot),
                f"Render shot {shot['id']} before composing",
            )
        pipe = subprocess.Popen(
            [
                tool("ffmpeg"),
                "-v",
                "error",
                "-y",
                "-f",
                "rawvideo",
                "-pix_fmt",
                "rgb24",
                "-s",
                f"{w}x{h}",
                "-r",
                str(job["fps"]),
                "-i",
                "-",
                "-an",
                "-c:v",
                "libx264",
                "-crf",
                "16",
                "-preset",
                "fast",
                "-pix_fmt",
                "yuv420p",
                "-movflags",
                "+faststart",
                str(out / "pending.mp4"),
            ],
            stdin=subprocess.PIPE,
        )

    def read_frame(shot, i, layer):
        path = out / shot["id"] / f"f_{i:04}.png"
        with Image.open(path) as src:
            check(src.size == (w, h), f"Wrong dimensions {path}")
            im = src.convert("RGB")
        if ImageStat.Stat(im.resize((32, 18)).convert("L")).mean[0] < 5:
            warnings.append(f"Near black: {shot['id']} frame {i}")
        if shot.get("jury"):
            pitch.draw(im, job, shot, i, tracking, family, warnings)
        if (job.get("brand") or shot.get("chapter")) and not board:
            editorial.animate(im, layer, shot, i, job["fps"])
        else:
            im.paste(layer, mask=layer.getchannel("A"))
        graphics.draw_graphics(im, shot, i, job, tracking, family, warnings)
        review.sample(shot, i, im)
        return im

    try:
        for index, shot in enumerate(job["shots"], 1):
            layer = typography(job, shot, index)
            following = job["shots"][index] if index < len(job["shots"]) else {}
            n = overlap(following)
            if n and pipe:
                incoming = typography(job, following, index + 1)
            for i in frames(shot, board):
                if pipe and i <= overlap(shot) and i not in frames(shot, True):
                    continue
                im = read_frame(shot, i, layer)
                if i in frames(shot, True):
                    scale = min(480 / w, 720 / h)
                    tile = im.resize(
                        (round(w * scale), round(h * scale)), Image.Resampling.LANCZOS
                    )
                    tiles.append(tile)
                    if shot["frames"] == 2 and i == 1:
                        tiles.append(tile)
                if pipe:
                    if i <= overlap(shot):
                        continue
                    j = i - shot["frames"] + n
                    if j > 0:
                        other = read_frame(following, j, incoming)
                        im = mix_frames(
                            im, other, following["transition"]["type"], j / (n + 1)
                        )
                    pipe.stdin.write(im.tobytes())
                total += 1
    finally:
        if pipe:
            pipe.stdin.close()
            pipe.wait()
    tw, th = tiles[0].size
    sheet = Image.new("RGB", (3 * tw, len(job["shots"]) * th), "#151515")
    for t, tile in enumerate(tiles):
        sheet.paste(tile, (t % 3 * tw, t // 3 * th))
    sheet.save(out / "board.jpg", quality=93)
    report = {
        "frames": total,
        "size": [w, h],
        "warnings": list(dict.fromkeys(warnings)),
    }
    if pipe:
        check(
            total == sum(s["frames"] - overlap(s) for s in job["shots"]),
            "Unexpected timeline duration",
        )
        check(pipe.returncode == 0, "Encoding failed")
        info = json.loads(
            subprocess.check_output(
                [
                    tool("ffprobe"),
                    "-v",
                    "error",
                    "-count_frames",
                    "-show_entries",
                    "stream=width,height,nb_read_frames,codec_name,duration",
                    "-of",
                    "json",
                    str(out / "pending.mp4"),
                ]
            )
        )["streams"]
        check(
            len(info) == 1
            and info[0]["codec_name"] == "h264"
            and int(info[0]["nb_read_frames"]) == total
            and [info[0]["width"], info[0]["height"]] == [w, h],
            "Output verification failed",
        )
        report["stream"] = info[0]
        (out / "pending.mp4").replace(out / "film.mp4")
        captions = graphics.subtitles(job)
        if captions or (out / "subtitles.srt").is_file():
            (out / "subtitles.srt").write_text(captions, encoding="utf8")
    if job.get("space") or any(s.get("spin") for s in job["shots"]):
        save(out / "story.json", spatial.narrative(job))
    if any(s.get("jury") for s in job["shots"]):
        pitch.report(job, out, tracking)
    if not board:
        save(out / "events.json", product.events(job))
    save(out / "quality.json", review.result())
    save(out / "report.json", report)
    print(out, report)


def main():
    if sys.argv[1:2] == ["story"]:
        if __package__:
            from . import story
        else:
            import story
        return story.run(sys.modules[__name__], sys.argv[2:])
    if sys.argv[1:2] == ["analyze"]:
        return product.run(sys.modules[__name__], sys.argv[2:])
    if sys.argv[1:2] == ["migrate"]:
        return projects.convert(sys.argv[2:], load)
    if sys.argv[1:2] == ["compete"]:
        return pitch.run(sys.modules[__name__], sys.argv[2:])
    if sys.argv[1:2] == ["direct"]:
        if __package__:
            from . import director
        else:
            import director
        return director.run(sys.modules[__name__], sys.argv[2:])
    p = argparse.ArgumentParser(
        description=__doc__,
        epilog="For planning, run d2v.py story --help, direct --help or compete --help.",
    )
    p.add_argument(
        "mode",
        choices=[
            "doctor",
            "inspect",
            "board",
            "render",
            "compose",
            "handoff",
            "poster",
        ],
    )
    p.add_argument("project", nargs="?", type=Path, default=DEMO)
    p.add_argument("-o", "--out", type=Path, default=Path("build"))
    p.add_argument("--shot", help="Re-render one shot, reusing completed shots")
    p.add_argument("--frame", type=int, help="Poster frame, numbered from one")
    p.add_argument("--cpu", action="store_true")
    p.add_argument(
        "--audit",
        action="store_true",
        help="Check planned framing during board rendering",
    )
    p.add_argument("--resume", action="store_true", help="Reuse completed render shots")
    args = p.parse_args()
    if args.mode == "doctor":
        for name in ("blender", "ffmpeg", "ffprobe"):
            print(name, tool(name))
        import importlib.metadata

        try:
            print("rhino3dm", importlib.metadata.version("rhino3dm"))
        except importlib.metadata.PackageNotFoundError:
            print("rhino3dm missing (needed for .3dm)")
        return
    check(
        not args.shot or args.mode in ("render", "poster", "board"),
        "--shot requires render, board or poster",
    )
    check(args.frame is None or args.mode == "poster", "--frame requires poster")
    job = load(args.project)
    out = args.out.resolve() / ("render" if args.mode == "compose" else args.mode)
    out.mkdir(parents=True, exist_ok=True)
    job.update(out=str(out), mode=args.mode, device="CPU" if args.cpu else "AUTO")
    if args.mode == "poster":
        args.shot = args.shot or job["shots"][0]["id"]
        shot = next((s for s in job["shots"] if s["id"] == args.shot), None)
        check(shot is not None, "Unknown poster shot")
        job["frame"] = (
            args.frame if args.frame is not None else (shot["frames"] + 1) // 2
        )
        check(1 <= job["frame"] <= shot["frames"], "Poster frame outside shot")
        scale = 3840 / max(job["size"])
        job["size"] = [2 * round(x * scale / 2) for x in job["size"]]
        job["samples"] = max(96, job["samples"])
    if args.mode == "board":
        if args.shot:
            selected = next(
                (i for i, s in enumerate(job["shots"]) if s["id"] == args.shot), None
            )
            check(selected is not None, "Unknown board shot")
            job["proof_index"] = selected + 1
            job["proof_total"] = len(job["shots"])
            job["shots"] = [job["shots"][selected]]
            job["shots"][0].pop("transition", None)
        job["audit"] = args.audit
        ratio = min(1, 640 / max(job["size"]))
        job["size"] = [2 * round(x * ratio / 2) for x in job["size"]]
        job["samples"] = min(4, job["samples"])
    if args.resume:
        check(
            args.mode == "render" and not args.shot,
            "--resume requires render without --shot",
        )
        if __package__:
            from . import director
        else:
            import director
        missing = [
            s["id"]
            for s in job["shots"]
            if not director.cached(sys.modules[__name__], job, s)
        ]
        if missing or not (out / "model.json").is_file():
            render(job, missing or None)
    elif args.mode != "compose":
        render(job, args.shot)
    if args.mode == "poster":
        folder = out / args.shot
        overlay = typography(job, shot, job["shots"].index(shot) + 1)
        with Image.open(folder / "clean.png") as image:
            check(image.size == tuple(job["size"]), "Unexpected poster size")
            if shot.get("jury"):
                single = dict(job, shots=[shot])
                tracking = graphics.prepare(
                    single, out, lambda *_: [job["frame"]], tool
                )
                pitch.draw(
                    image, job, shot, job["frame"], tracking, font_family(job), []
                )
            image.paste(overlay, mask=overlay.getchannel("A"))
            image.save(folder / "cover.png")
        print(folder / "cover.png")
    elif args.mode == "handoff":
        check((out / "product.obj").is_file(), "Missing OBJ")
        check((out / "product.fbx").is_file(), "Missing FBX")
        print(out / "product.fbx", out / "product.obj")
    elif args.mode == "inspect":
        print((out / "model.json").read_text(encoding="utf8"))
    else:
        compose(job)
        save(out / "timeline.json", job)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, subprocess.CalledProcessError) as e:
        sys.exit(str(e))
