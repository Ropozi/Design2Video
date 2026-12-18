"""Compare Three.js world deltas against rendered Blender matrices on every track frame.

Pass the render directory to Blender after --. Requires Node.js in PATH.
"""

import json
import subprocess
import sys
from pathlib import Path

import bpy
from mathutils import Matrix

folder = Path(sys.argv[sys.argv.index("--") + 1])
job = json.loads((folder / "job.json").read_text(encoding="utf8"))
parts = json.loads((folder / "model.json").read_text(encoding="utf8"))["parts"]
web = Path(__file__).resolve().parents[2] / "studio/web"
script = """
import {readFileSync} from 'node:fs';
import {Group} from './three.js';
import {sample,transform} from './tracks.js';
const {tracks,frames}=JSON.parse(readFileSync(0,'utf8'));
const m=new Group().matrix;
const result=tracks.map(tr=>Array.from({length:frames},(_,f)=>
    transform(m,m.clone(),tr.pivot,sample(tr,f/(frames-1))).toArray()));
console.log(JSON.stringify(result));
"""
convert = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
hidden = job.get("sceneState", {}).get("hidden", [])
report = {}
for shot in job["shots"]:
    if not shot.get("tracks"):
        continue
    poses = json.loads(
        subprocess.check_output(
            [
                "node",
                "--input-type=module",
                "-e",
                script,
            ],
            input=json.dumps(shot),
            text=True,
            cwd=web,
        )
    )
    bpy.ops.wm.open_mainfile(
        filepath=str((folder / shot["id"] / "scene.blend").resolve()), use_scripts=False
    )
    scene = bpy.context.scene
    indices = {n: i for i, tr in enumerate(shot["tracks"]) for n in tr["members"]}
    worst = 0
    for f in range(shot["frames"]):
        scene.frame_set(f + 1)
        basis = []
        for track in poses:
            v = track[f]
            delta = Matrix([v[i : i + 4] for i in range(0, 16, 4)]).transposed()
            basis.append(convert.transposed() @ delta @ convert)
        for p in parts:
            name = p["object"]
            obj = scene.objects[name]
            assert obj.hide_render == (name in hidden or p["hidden"]), name
            expected = Matrix(p["world"])
            if name in indices:
                expected = basis[indices[name]] @ expected
            worst = max(
                worst,
                max(
                    abs(a - b)
                    for row, target in zip(obj.matrix_world, expected, strict=True)
                    for a, b in zip(row, target, strict=True)
                ),
            )
    print(shot["id"], len(parts), shot["frames"], worst, flush=True)
    assert worst < 2e-5
    report[shot["id"]] = {
        "frames": shot["frames"],
        "parts": len(parts),
        "maxError": worst,
    }
assert report
(folder / "track-check.json").write_text(json.dumps(report, indent=2), encoding="utf8")
