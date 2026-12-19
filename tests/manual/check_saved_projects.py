"""Read-only regression check for explicitly supplied local Studio projects.
Usage: python tests/manual/check_saved_projects.py <.../projects/id/project.json> [...]
"""

import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from studio import server


def inspect(file):
    raw = file.read_bytes()
    data = json.loads(raw.decode("utf-8-sig"))
    migrated = server.projects.studio(data)
    key = migrated["model"]
    # Resolve the source from the original cache, but validate and save to a scratch home.
    with patch.object(server, "HOME", file.parents[2]):
        source = server.source(key)
    with (
        TemporaryDirectory(prefix="d2v-check-") as tmp,
        patch.object(server, "HOME", Path(tmp)),
        patch.object(server, "source", return_value=source),
    ):
        info = server.save_project({"project": migrated})
        saved = server.read(Path(tmp) / "projects" / info["id"] / "project.json")
        assert saved == migrated and file.read_bytes() == raw
        for i, shot in enumerate(data["shots"]):
            for name, value in shot.items():
                if name != "frames":
                    assert saved["shots"][i][name] == value
    result = {
        "shots": len(saved["shots"]),
        "version": saved["schemaVersion"],
        "unchanged": True,
    }
    if key not in ("orris", "demo"):
        folder = Path(source).parent
        marker = folder / "ready.json"
        if marker.exists() and server.read(marker).get("source"):
            with Path(source).open("rb") as stream:
                assert (
                    hashlib.file_digest(stream, "sha256").hexdigest()
                    == server.read(marker)["source"]
                )
            result["sourceVerified"] = True
        inventory = folder / "model.json"
        if inventory.exists():
            summary = server.read(inventory)
            result.update(
                parts=len(summary["parts"]), sourceFaces=summary.get("source_faces")
            )
    return result


if __name__ == "__main__":
    if not sys.argv[1:]:
        raise SystemExit("Supply paths to saved Studio project.json files")
    failures = 0
    for i, path in enumerate(sys.argv[1:], 1):
        try:
            print(i, json.dumps(inspect(Path(path).resolve())))
        except (OSError, AssertionError, KeyError, TypeError, ValueError) as exc:
            print(i, type(exc).__name__)
            failures += 1
    raise SystemExit(1 if failures else 0)
