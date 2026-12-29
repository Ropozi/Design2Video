"""Run Studio templates through actual Blender CPU rendering on a clean runner."""

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from studio import server

root = Path(sys.argv[1] if len(sys.argv) > 1 else "build/render-smoke").resolve()
server.HOME = root / "本地工作台"
server.HOME.mkdir(parents=True, exist_ok=True)


def run(name, project):
    project.update(size=[640, 360], samples=2, fps=6)
    path = root / (name + ".json")
    server.write(path, server.checked(project))
    output = root / name
    subprocess.run(
        [
            sys.executable,
            str(server.d2v.HERE / "d2v.py"),
            "render",
            str(path),
            "-o",
            str(output),
            "--cpu",
        ],
        check=True,
    )
    result = output / "render"
    report = server.read(result / "report.json")
    length = sum(
        round(s["seconds"] * project["fps"]) - server.d2v.overlap(s)
        for s in project["shots"]
    )
    assert report["frames"] == length == int(report["stream"]["nb_read_frames"])
    assert report["stream"]["codec_name"] == "h264" and report["size"] == [640, 360]
    assert not any("Near black" in x for x in report["warnings"]), report
    assert (result / "film.mp4").is_file()
    print(name, json.dumps(report, ensure_ascii=False), flush=True)
    return result


def template(name):
    return server.dispatch("/api/template", {"template": name})


# Check the profile against the actual Blender inventory, then exercise
# natural-language revision and render the edited product shot.
profile = template("product-profile")
job = server.enqueue({"mode": "film", "project": profile})
assert server.read(server.HOME / "jobs" / job["id"] / "project.json") == profile
proposal = server.dispatch(
    "/api/story", {"project": profile, "prompt": "只把第二镜改为低机位慢推"}
)
edited = proposal["options"][0]["project"]
assert edited["shots"][1]["pitch"] == [12, 12]
assert (
    edited["shots"][:1] + edited["shots"][2:]
    == profile["shots"][:1] + profile["shots"][2:]
)
edited["shots"] = [edited["shots"][1]]
edited["shots"][0]["seconds"] = 1
run("产品分镜", edited)

film = template("competition")
cut = next(s for s in film["shots"] if "section" in s)
cut.update(seconds=1)
cut["jury"].update(title="剖切检查", note="外壳与内部结构")
hero = {
    "id": "close",
    "name": "实渲",
    "seconds": 1,
    "yaw": [-5, 5],
    "pitch": [30, 30],
    "width": [5, 5],
    "transition": {"type": "dissolve", "frames": 2},
    "overlays": [{"type": "callout", "target": "Cap", "text": "旋钮"}],
}
film["shots"] = [cut, hero]
result = run("结构与标注", film)
assert (result / "close" / "projection.json").exists()
room = template("listening")
room["shots"] = room["shots"][:1]
room["shots"][0].update(seconds=0.5, chapter={"title": "空间展示"})
result = run("空间", room)
assert (result / "story.json").exists()
