"""Per-shot rigid group tracks, relative to the original normalized world space."""

import math
from bisect import bisect_right

if __package__:
    from . import assembly
else:
    import assembly

check = assembly.check
REST = [0, 0, 0, 0, 0, 0, 1, 1, 1]


def scalar(x):
    return type(x) in (int, float) and -1e6 <= x <= 1e6


def vector(x, size):
    return isinstance(x, list) and len(x) == size and all(map(scalar, x))


def names(items):
    return (
        isinstance(items, list)
        and all(isinstance(n, str) and n for n in items)
        and len(items) == len(set(items))
    )


def validate_state(state):
    check(
        isinstance(state, dict) and set(state) <= {"hidden", "locked", "layers"},
        "场景设置无效",
    )
    for k in ("hidden", "locked"):
        check(names(state.get(k, [])), "零件列表无效")
    layers = state.get("layers", [])
    check(isinstance(layers, list), "图层设置无效")
    labels, assigned = [], []
    for layer in layers:
        check(
            isinstance(layer, dict)
            and names(layer.get("members"))
            and isinstance(layer.get("name"), str)
            and 0 < len(layer["name"].strip()) <= 80,
            "图层无效",
        )
        labels.append(layer["name"])
        assigned.extend(layer["members"])
    check(names(labels) and names(assigned), "图层名称或归属重复")


def validate(shot):
    if "tracks" not in shot:
        return
    tracks = shot["tracks"]
    check(
        isinstance(tracks, list)
        and not any(
            k in shot for k in ("assembly", "section", "lineup", "parts", "spin")
        ),
        "零件轨道与现有动画冲突",
    )
    assigned = []
    for track in tracks:
        check(
            isinstance(track, dict)
            and names(track.get("members"))
            and track["members"]
            and vector(track.get("pivot"), 3)
            and isinstance(track.get("keys"), list)
            and track["keys"]
            and isinstance(track.get("label", ""), str),
            "零件轨道无效",
        )
        assigned.extend(track["members"])
        last = -1
        for key in track["keys"]:
            check(
                isinstance(key, dict)
                and scalar(key.get("t"))
                and 0 <= key["t"] <= 1
                and key["t"] > last
                and vector(key.get("v"), 9)
                and min(key["v"][6:]) > 0
                and vector(key.get("ease"), 2)
                and all(0 <= v <= 1 for v in key["ease"]),
                "关键帧时间、变换或曲线无效",
            )
            last = key["t"]
    check(names(assigned), "一个零件只能绑定一条轨道")


def sample(track, t):
    keys = track["keys"]
    i = bisect_right(keys, t, key=lambda k: k["t"])
    if not i or i == len(keys):
        return keys[0 if not i else -1]["v"]
    a, b = keys[i - 1 : i + 1]
    u = (t - a["t"]) / (b["t"] - a["t"])
    p, q = a["ease"]
    f = u**3 + 3 * u * (1 - u) * ((1 - u) * p + u * q)
    return [x + (y - x) * f for x, y in zip(a["v"], b["v"], strict=True)]


def explode(info, model, distance=1, locked=()):
    """Keep the base fixed, pull functional groups apart along their dominant axis."""
    check(scalar(distance) and 0 < distance <= 5, "展开距离无效")
    parts = assembly.groups(info, model)
    base = next(iter(parts))

    def center(g):
        return [(x + y) / 2 for x, y in zip(*g["bounds"], strict=True)]

    origin = center(parts[base])
    tracks = []
    locked = set(locked)
    for key, g in parts.items():
        if key == base or locked.intersection(g["members"]):
            continue
        pivot = center(g)
        delta = [a - b for a, b in zip(pivot, origin, strict=True)]
        axis = max(range(3), key=lambda i: abs(delta[i]))
        if (
            model == "demo"
            and key in ("Circuit", "Body", "Dial")
            or max(map(abs, delta)) < 1e-6
        ):
            axis = 2
        tracks.append((axis, -1 if delta[axis] < 0 else 1, abs(delta[axis]), key, g, pivot))
    check(tracks, "没有可展开的活动部件")
    result = []
    offsets = {}
    for axis, sign, _, key, g, pivot in sorted(tracks, key=lambda tr: tr[:3]):
        side = (axis, sign)
        extent = g["bounds"][1][axis] - g["bounds"][0][axis]
        offsets[side] = offsets.get(side, 0) + min(1.3, 0.54 + extent * 0.55)
        target = REST.copy()
        target[axis] = round(sign * distance * offsets[side], 6)
        if model=="demo" and key in ("Key","Key.001"):
            # These caps sit on the upper housing. Clear it before sliding out.
            target[2]=round(2.12 * distance,6)
        result.append(
            {
                "members": g["members"],
                "label": g["label"],
                "pivot": pivot,
                "keys": [
                    {"t": 0.09, "v": REST.copy(), "ease": [0, 1]},
                    {"t": 0.84, "v": target, "ease": [0, 1]},
                ],
            }
        )
    return result


class TrackRig(assembly.Rig):
    """Detach inherited mesh motion once, just as in the assembly rig."""

    def __init__(self, scene, objects, tracks, info):
        visible = {p["object"] for p in info["parts"] if not p["hidden"]}
        used = {n for tr in tracks for n in tr["members"]}
        check(used <= visible, "轨道中的零件与模型不匹配")
        mapping = {str(i): tr for i, tr in enumerate(tracks)}
        super().__init__(
            scene,
            objects,
            {
                "tracks": mapping,
                "order": list(mapping),
                "signature": assembly.fingerprint(info),
                "baseMembers": sorted(visible - used),
            },
            info,
        )

    def key(self, frame, count):
        from mathutils import Vector

        t = (frame - 1) / (count - 1)
        for k, track in self.plan["tracks"].items():
            keys = track["keys"]
            if frame not in (1, count) and (
                len(keys) == 1
                or t + 1 / (count - 1) < keys[0]["t"]
                or t - 1 / (count - 1) > keys[-1]["t"]
            ):
                continue
            v = sample(track, t)
            node = self.nodes[k]
            node.rotation_euler = [math.radians(a) for a in v[3:6]]
            node.scale = v[6:]
            pivot = Vector(track["pivot"])
            node.location = (
                pivot
                + Vector(v[:3])
                - node.rotation_euler.to_matrix()
                @ Vector([x * s for x, s in zip(pivot, v[6:], strict=True)])
            )
            for prop in ("location", "rotation_euler", "scale"):
                node.keyframe_insert(prop, frame=frame)
