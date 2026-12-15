"""Editorial title lockup, animation and exposure checks."""

import math
import re
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageStat


def validate(brand, base):
    if not isinstance(brand, dict) or set(brand) - {
        "accent",
        "mark",
        "logo",
        "series",
        "edition",
        "display",
        "sans",
    }:
        raise ValueError("Unknown brand configuration")
    for key, value in brand.items():
        if not isinstance(value, str) or not value.strip() or "\n" in value:
            raise ValueError(f"Expected a single line for brand.{key}")
        if key == "accent" and not re.fullmatch("#[0-9a-fA-F]{6}", value):
            raise ValueError("Use #RRGGBB for accent")
        if key == "mark" and value not in ("wave", "arch", "none"):
            raise ValueError("Use wave, arch or none")
        if key == "logo":
            logo = (base / value).resolve()
            if not logo.is_file() or logo.suffix.lower() != ".png":
                raise ValueError("Expected a local PNG logo")
            brand[key] = str(logo)
        if key in ("display", "sans"):
            file = (base / value).resolve()
            if not file.is_file():
                raise ValueError(f"Missing font: {value}")
            brand[key] = str(file)


@lru_cache(maxsize=64)
def face(override, size, serif):
    choices = ([override] if override else []) + (
        [
            "C:/Windows/Fonts/BOD_R.TTF",
            "/System/Library/Fonts/Supplemental/Baskerville.ttc",
            "/usr/share/fonts/truetype/liberation2/LiberationSerif-Regular.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        ]
        if serif
        else [
            "C:/Windows/Fonts/arial.ttf",
            "/System/Library/Fonts/Helvetica.ttc",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    )
    for path in choices:
        if Path(path).is_file():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default(size=size)


def lockup(job, shot, index):
    brand = job["brand"]
    w, h = job["size"]
    unit = min(h, w / 1.65)
    layer = Image.new("RGBA", (w, h))
    if shot.get("clean"):
        return layer
    dark = shot.get("ink") == "light"
    ink = "#FFF4DA" if dark else "#281F18"
    accent = brand.get("accent", "#BC5832") if not dark else "#E19559"
    draw = ImageDraw.Draw(layer)

    def text(value, x, y, scale, track=0, serif=False, color=ink, limit=0.32):
        if not value:
            return
        path = brand.get("display" if serif else "sans")
        if not path and not value.isascii():
            path = job.get("font") or (
                "C:/Windows/Fonts/msyh.ttc"
                if Path("C:/Windows/Fonts/msyh.ttc").exists()
                else None
            )
        size = max(8, round(unit * scale))
        while True:
            font = face(path, size, serif)
            gap = track * size
            width = font.getlength(value) + gap * (len(value) - 1)
            if width <= w * limit:
                break
            size -= 1
            if size < 7:
                raise ValueError("Shorten editorial copy for " + shot["id"])
        if not track:
            draw.text((x, y), value, font=font, anchor="lm", fill=color)
        else:
            for ch in value:
                draw.text((x, y), ch, font=font, anchor="lm", fill=color)
                x += font.getlength(ch) + gap

    x = 0.083 * w
    if shot.get("label"):
        y = 0.32 * h
        mark = brand.get("mark", "wave")
        extra = 0.057 * unit
        if brand.get("logo"):
            with Image.open(brand["logo"]) as raw:
                logo = raw.convert("RGBA")
                logo.thumbnail(
                    (max(1, round(0.09 * w)), max(1, round(0.052 * unit))),
                    Image.Resampling.LANCZOS,
                )
                layer.alpha_composite(logo, (round(x), round(y - logo.height / 2)))
                extra = logo.width + unit * 0.02
        elif mark == "wave":
            for j, ratio in enumerate((0.3, 0.65, 1, 0.68, 0.34)):
                u = x + j * unit * 0.0076
                d = ratio * unit * 0.017
                draw.rounded_rectangle(
                    (u, y - d, u + unit * 0.0042, y + d),
                    radius=0.002 * unit,
                    fill=accent,
                )
        elif mark == "arch":
            for scale in (0.019, 0.011):
                r = unit * scale
                cx = x + unit * 0.02
                draw.arc(
                    (cx - r, y - r, cx + r, y + r),
                    180,
                    360,
                    fill=accent,
                    width=max(1, round(unit * 0.003)),
                )
                for side in (-1, 1):
                    draw.line(
                        (cx + r * side, y, cx + r * side, y + 0.015 * unit),
                        fill=accent,
                        width=max(1, round(unit * 0.003)),
                    )
        else:
            extra = 0
        text(
            brand.get("series", ""),
            x + extra,
            y,
            0.016,
            0.23,
            limit=min(0.26, 0.32 - extra / w),
        )
        text(shot["label"], x - 0.006 * w, 0.487 * h, 0.184, serif=True, limit=0.28)
        draw.line(
            (x, 0.625 * h, x + 0.048 * unit, 0.625 * h),
            fill=accent,
            width=max(1, round(0.002 * unit)),
        )
        caption = shot.get("caption", "")
        if brand.get("edition"):
            caption += "    /    " + brand["edition"]
        text(caption, x + 0.068 * unit, 0.625 * h, 0.016, 0.18, limit=0.245)
    elif shot.get("caption"):
        # Minimal figure legend, anchored clear of the central detail.
        # Feathered paper wash for small legends across patterned surfaces.
        field = Image.new("L", (128, 72))
        field.putdata(
            [
                round(182 * math.exp(-(((a - 16) / 31) ** 2) - ((b - 68) / 14) ** 2))
                for b in range(72)
                for a in range(128)
            ]
        )
        paper = Image.new("RGBA", (w, h), "#201812" if dark else "#FFF2DD")
        paper.putalpha(field.resize((w, h), Image.Resampling.BICUBIC))
        layer.alpha_composite(paper)
        y = 0.875 * h
        text(f"{index:02}", x, y, 0.041, serif=True)
        draw.line(
            (x + 0.062 * unit, y, x + 0.125 * unit, y),
            fill=ink,
            width=max(1, round(0.0013 * unit)),
        )
        text(shot["caption"], x + 0.15 * unit, y, 0.022, 0.17, limit=0.4)
    return layer


def animate(image, layer, shot, frame, fps):
    edge = min((frame - 0.5) / fps, (shot["frames"] - frame + 0.5) / fps)
    t = min(1.0, edge / 0.48)
    opacity = t * t * (3 - 2 * t)
    mask = layer.getchannel("A")
    if opacity < 1:
        mask = mask.point(lambda v: round(v * opacity))
    offset = round((1 - opacity) * image.height * 0.014)
    image.paste(layer, (0, offset), mask)


class Review:
    """Objective screening. Human or model inspection is still required."""

    def __init__(self):
        self.data = {}

    def sample(self, shot, i, image):
        gray = image.convert("L")
        hist = gray.histogram()
        total = gray.width * gray.height
        state = self.data.setdefault(
            shot["id"],
            {
                "frames": 0,
                "peak_black": 0,
                "peak_white": 0,
                "min_contrast": 255,
                "max_step": 0,
                "flags": [],
            },
        )
        if state.get("last", 0) >= i:
            return
        state["frames"] += 1
        black = sum(hist[:3]) / total
        white = sum(hist[-3:]) / total
        stats = ImageStat.Stat(gray)
        mean = stats.mean[0]
        contrast = stats.stddev[0]
        step = (
            abs(mean - state.get("previous", mean)) if state.get("last") == i - 1 else 0
        )
        state["last"] = i
        state.update(
            previous=mean,
            peak_black=max(state["peak_black"], black),
            peak_white=max(state["peak_white"], white),
            max_step=max(state["max_step"], step),
            min_contrast=min(state["min_contrast"], contrast),
        )
        flags = [
            name
            for test, name in (
                (black > 0.15, "crushed shadows"),
                (white > 0.1, "clipped highlights"),
                (contrast < 10, "low contrast"),
                (step > 19, "brightness jump"),
            )
            if test
        ]
        if flags:
            state["flags"].append({"frame": i, "issues": flags})

    def result(self):
        return {
            key: {
                k: round(v, 4) if isinstance(v, float) and math.isfinite(v) else v
                for k, v in shot.items()
                if k not in ("previous", "last")
            }
            for key, shot in self.data.items()
        }


def chapter(job, shot):
    """Lower-third title for wide room views. A soft falloff protects text contrast."""
    w, h = job["size"]
    unit = min(h, w / 1.6)
    brand = job.get("brand", {})
    layer = Image.new("RGBA", (w, h), "#1E160E")
    field = Image.new("L", (160, 90))
    field.putdata(
        [
            round(168 * math.exp(-(((i - 12) / 45) ** 2) - ((j - 85) / 20) ** 2))
            for j in range(90)
            for i in range(160)
        ]
    )
    layer.putalpha(field.resize((w, h), Image.Resampling.BICUBIC))
    draw = ImageDraw.Draw(layer)
    x = 0.059 * w
    info = shot["chapter"]
    for key, scale, pos in (("title", 0.085, 0.814), ("note", 0.023, 0.898)):
        value = info.get(key)
        if not value:
            continue
        serif = key == "title"
        font_path = brand.get("display" if serif else "sans")
        if not value.isascii() and not font_path:
            font_path = job.get("font") or next(
                (
                    p
                    for p in (
                        "C:/Windows/Fonts/msyh.ttc",
                        "/System/Library/Fonts/PingFang.ttc",
                    )
                    if Path(p).is_file()
                ),
                None,
            )
        size = max(10, round(scale * unit))
        font = face(font_path, size, serif)
        while font.getlength(value) > 0.36 * w and size > 8:
            size -= 1
            font = face(font_path, size, serif)
        if font.getlength(value) > 0.36 * w:
            raise ValueError("Shorten chapter text")
        if not serif:
            draw.line(
                (x, h * pos, x + 0.037 * unit, h * pos),
                fill="#EEC08A",
                width=max(1, round(0.003 * unit)),
            )
        draw.text(
            (x if serif else x + 0.055 * unit, h * pos),
            value,
            font=font,
            fill="#FFFAED",
            anchor="lm",
        )
    return layer
