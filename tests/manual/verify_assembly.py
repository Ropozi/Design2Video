"""Verify actual Blender world matrices against the immutable imported model."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Matrix

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "design2video/scripts"))
import assembly

summary = {}


def difference(a, b):
    return max(abs(x - y) for row, expected in zip(a, b) for x, y in zip(row, expected))


def verify(name, folder, project):
    data = json.loads((folder / "model.json").read_text(encoding="utf8"))
    poses = {part["object"]: Matrix(part["world"]) for part in data["parts"]}
    j = json.loads(project.read_text(encoding="utf8"))
    if reference:
        orig = json.loads(Path(reference).read_text(encoding="utf8"))
        for part in orig["parts"]:
            assert difference(poses[part["object"]], part["world"]) < 1e-6
    plan = j["shots"][0]["assembly"]
    owners = {n: k for k, tr in plan["tracks"].items() for n in tr["members"]}
    assembly.validate(j["shots"][0])
    batches = {}
    ids = iter(plan["order"])
    for i, size in enumerate(plan.get("batches", [1] * len(plan["order"]))):
        for _ in range(size):
            batches[next(ids)] = i
    report = {
        "count": len(poses),
        "order": plan["order"],
        "base": plan["base"],
        "last": {},
    }
    for shot in j["shots"]:
        path = folder / shot["id"] / "scene.blend"
        bpy.ops.wm.open_mainfile(filepath=str(path.resolve()), use_scripts=False)
        scene = bpy.context.scene
        worst = 0
        fixed = 0
        max_changes = 0
        previous = {}
        for frame in range(1, scene.frame_end + 1):
            scene.frame_set(frame)
            changed = set()
            for obj, assembled in poses.items():
                actual = scene.objects[obj].matrix_world.copy()
                group = owners.get(obj)
                expected = assembled
                if group and shot.get("assembly"):
                    tr = plan["tracks"][group]
                    if plan["version"] == 2:
                        tick = (frame - 1) * plan["frames"] / scene.frame_end
                    else:
                        tick = math.floor(
                            (frame - 1) * (plan["frames"] - 1) / (scene.frame_end - 1)
                            + 0.5
                        )
                    x, y, z, r = assembly.pose(tr, tick)
                    expected = (
                        Matrix.Translation((x, y, z))
                        @ Matrix.Rotation(math.radians(r), 4, "Z")
                        @ assembled
                    )
                delta = difference(actual, expected)
                worst = max(worst, delta)
                assert delta < 0.00002, (name, frame, obj, delta)
                if obj in previous and difference(previous[obj], actual) > 1e-6:
                    changed.add(group)
                if not group:
                    fixed = max(fixed, difference(assembled, actual))
                previous[obj] = actual
            assert None not in changed, (name, frame, changed)
            assert len({batches[k] for k in changed}) <= 1, (name, frame, changed)
            if plan["version"] == 2 and shot.get("assembly"):
                for group, tr in plan["tracks"].items():
                    if (
                        tr["start"] + 0.1 * tr["steps"]
                        < tick
                        < tr["start"] + 0.9 * tr["steps"]
                    ):
                        assert group in changed, ("repeated pose", group, frame)
            max_changes = max(max_changes, len(changed))
        end = max(difference(previous[k], v) for k, v in poses.items())
        assert end < 1e-5 and fixed < 1e-5
        report["last"][shot["id"]] = {
            "frames": scene.frame_end,
            "max_active": max_changes,
            "max_world_error": worst,
            "base_error": fixed,
            "end_error": end,
        }
    summary[name] = report
    print(name, report["last"], flush=True)


args = sys.argv[sys.argv.index("--") + 1 :]
project, folder = args[:2]
reference = args[2] if len(args) > 2 else None
verify("assembly", Path(folder), Path(project))
(Path(folder) / "verification.json").write_text(
    json.dumps(summary, indent=2), encoding="utf8"
)
