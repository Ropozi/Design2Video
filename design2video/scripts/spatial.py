"""Scale decisions and shot cues shared by the CLI and Blender."""

import math

METERS = {
    "Millimeters": 0.001,
    "Centimeters": 0.01,
    "Meters": 1,
    "Inches": 0.0254,
    "Feet": 0.3048,
}


def finite(x):
    return type(x) in (float, int) and math.isfinite(x)


def validate(project):
    space = project.get("space")
    if space is not None:
        if not isinstance(space, dict) or space.get("set") not in (
            "study",
            "listening",
        ):
            raise ValueError("Use space.set study or listening")
        if set(space) - {"set", "long_edge_m", "surface", "rest", "props", "sun"}:
            raise ValueError("Unknown space parameter")
        if "long_edge_m" in space and not finite(space["long_edge_m"]):
            raise ValueError("Use numeric long_edge_m")
        if not finite(space.get("sun", 1)) or not 0 <= space.get("sun", 1) <= 3:
            raise ValueError("Use sun between 0 and 3")
        for key in ("surface", "rest"):
            if key in space and (
                not isinstance(space[key], str)
                or not space[key]
                or space["set"] != "study"
            ):
                raise ValueError(f"{key} requires a study mesh name")
        if type(space.get("props", True)) is not bool:
            raise TypeError("props must be boolean")
    for shot in project["shots"]:
        if not isinstance(shot.get("spin", {}), dict):
            raise TypeError("Use a spin mapping")
        chapter = shot.get("chapter")
        if chapter is not None:
            if (
                not isinstance(chapter, dict)
                or "title" not in chapter
                or set(chapter) - {"title", "note"}
            ):
                raise ValueError("Chapter requires title and optional note")
            if not all(
                isinstance(v, str) and v.strip() and "\n" not in v
                for v in chapter.values()
            ):
                raise ValueError("Use single line chapter text")
            if shot.get("label") or shot.get("caption") or shot.get("clean"):
                raise ValueError("Choose either chapter or legacy titles/clean")
        spin = shot.get("spin", {})
        for rotation in spin.values():
            if not isinstance(rotation, dict) or rotation.get("axis") not in (
                "x",
                "y",
                "z",
            ):
                raise ValueError("spin axis must be x, y or z")
            pair = rotation.get("degrees")
            if (
                not isinstance(pair, list)
                or len(pair) != 2
                or not all(finite(x) for x in pair)
            ):
                raise ValueError("spin requires two angles in degrees")
        if "lamp" in shot or "daylight" in shot:
            if not space:
                raise ValueError("Light cues require a space")
            for key in ("lamp", "daylight"):
                pair = shot.get(key, [0, 1])
                if (
                    not isinstance(pair, list)
                    or len(pair) != 2
                    or not all(finite(n) and 0 <= n <= 1 for n in pair)
                ):
                    raise ValueError(f"{key} requires two fractions")
        if space and shot.get("sweep"):
            raise ValueError("Remove studio strip sweep when using an interior")


def layout(space, info):
    dim = info["dimensions"]
    unit = METERS.get(info.get("units"))
    length = space.get("long_edge_m")
    source = "explicit"
    if length is None and unit:
        length = max(dim) * unit
        source = "model"
    if not finite(length) or length <= 0:
        raise ValueError("Specify space.long_edge_m for models without known units")
    small = space["set"] == "listening"
    lo, hi = (0.12, 0.85) if small else (0.6, 2.4)
    if not lo <= length <= hi:
        raise ValueError(
            f"Model does not fit this set. Expected a longest edge of {lo}–{hi} m"
        )
    scale = 4 / length
    dims = [d * length / max(dim) for d in dim]
    if small and dims[1] > 0.54:
        raise ValueError("Product depth exceeds the listening shelf")
    return {
        "set": space["set"],
        "scale_source": source,
        "dimensions_m": dims,
        "units_per_m": scale,
        "support_height_m": 0.74 if small else 0,
        "back_m": dims[1] / 2 + (0.34 if small else 0.29),
        "window_x_m": -max(1.64, dims[0] / 2 + 0.99),
    }


def narrative(job):
    """Assemble the edit list in film frames and flag unintended state changes."""
    previous = {}
    rows = []
    issues = []
    start = 0
    for shot in job["shots"]:
        start -= shot.get("transition", {}).get("frames", 0)
        end = start + shot["frames"]
        cues = {
            name: shot.get(name, [default, default])
            for name, default in (("lamp", 0.15), ("daylight", 1))
        }
        for name, spec in shot.get("spin", {}).items():
            cues[f"spin/{name}/{spec['axis']}"] = spec["degrees"]
        for name, delta in shot.get("parts", {}).items():
            cues[f"translation/{name}"] = [
                [v * factor for v in delta] for factor in shot["spread"]
            ]
        for name in sorted(set(cues) | set(previous)):
            baseline = [0, 0, 0] if name.startswith("translation/") else 0
            before = previous.get(name, baseline)
            after = cues.get(name, [baseline])[0]
            if rows and before != after:
                issues.append(
                    {"cut": shot["id"], "channel": name, "from": before, "to": after}
                )
        previous = {k: v[1] for k, v in cues.items()}
        rows.append(
            {
                "id": shot["id"],
                "first": start + 1,
                "last": end,
                "heading": shot.get("chapter", {}).get("title", ""),
                "cues": cues,
            }
        )
        start = end
    return {"fps": job["fps"], "frames": start, "shots": rows, "state_changes": issues}
