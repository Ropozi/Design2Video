"""Local visual-only shot rhythm estimation. Never decode or store the audio track."""

import itertools
import math
import statistics
import subprocess
from pathlib import Path

WIDTH, HEIGHT, HZ = 48, 27, 5
LIMIT = 180
FORMATS = {".mp4": "mov", ".mov": "mov", ".m4v": "mov", ".webm": "matroska"}


def measure(raw):
    size = WIDTH * HEIGHT * 3
    count = len(raw) // size
    if count < 3 or len(raw) % size:
        raise ValueError("参考片至少需要 0.6 秒可解码画面")
    values = []
    movement = []
    previous = None
    for i in range(count):
        data = raw[size * i : size * (i + 1)]
        r, g, b = (statistics.fmean(data[j::3]) for j in range(3))
        values.append(((r * 0.21 + g * 0.72 + b * 0.07) / 255, (r - b) / 255))
        if previous is not None:
            movement.append(
                sum(abs(a - b) for a, b in zip(data, previous, strict=True))
                / (size * 255)
            )
        previous = data
    baseline = statistics.median(movement)
    cuts = []
    for i, delta in enumerate(movement):
        neighbors = movement[max(0, i - 5) : i] + movement[i + 1 : i + 6]
        if delta < max(0.052, statistics.median(neighbors) * 2.6):
            continue
        if cuts and i + 1 - cuts[-1] < 2:
            if delta > movement[cuts[-1] - 1]:
                cuts[-1] = i + 1
        else:
            cuts.append(i + 1)
    bounds = [0, *cuts, count]
    return {
        "duration": count / HZ,
        "sampleFps": HZ,
        "cuts": [i / HZ for i in cuts],
        "durations": [(b - a) / HZ for a, b in itertools.pairwise(bounds)],
        "brightness": round(statistics.fmean(x[0] for x in values), 4),
        "warmth": round(statistics.fmean(x[1] for x in values), 4),
        "motion": round(baseline, 5),
        "limitReached": count >= HZ * LIMIT,
    }


def analyze(path, ffmpeg):
    path = Path(path).resolve()
    kind = FORMATS.get(path.suffix.lower())
    if not kind or not path.is_file():
        raise ValueError("请选择本机 MP4、MOV、M4V 或 WebM 参考片")
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-nostdin",
        "-v",
        "error",
        "-protocol_whitelist",
        "file,pipe",
        "-threads",
        "2",
        "-f",
        kind,
        "-i",
        str(path),
        "-map",
        "0:v:0",
        "-an",
        "-sn",
        "-dn",
        "-t",
        str(LIMIT),
        "-vf",
        f"fps={HZ},scale={WIDTH}:{HEIGHT}:flags=area",
        "-frames:v",
        str(HZ * LIMIT),
        "-pix_fmt",
        "rgb24",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    try:
        data = subprocess.run(
            cmd,
            timeout=90,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=True,
        )
    except (subprocess.SubprocessError, OSError) as exc:
        raise ValueError("无法读取参考视频，请检查格式、编码与 FFmpeg") from exc
    return measure(data.stdout)


def validate(ref):
    if not isinstance(ref, dict) or set(ref) != {
        "duration",
        "sampleFps",
        "cuts",
        "durations",
        "brightness",
        "warmth",
        "motion",
        "limitReached",
    }:
        raise ValueError("参考片统计格式无效")

    def number(n, lo, hi):
        return type(n) in (int, float) and lo <= n <= hi

    d = ref["durations"]
    if not (
        number(ref["duration"], 0.6, LIMIT)
        and ref["sampleFps"] == HZ
        and type(ref["limitReached"]) is bool
        and number(ref["brightness"], 0, 1)
        and number(ref["warmth"], -1, 1)
        and number(ref["motion"], 0, 1)
        and isinstance(d, list)
        and 1 <= len(d) <= HZ * LIMIT
        and all(number(n, 0.19, LIMIT) for n in d)
        and math.isclose(sum(d), ref["duration"], abs_tol=0.001)
        and isinstance(ref["cuts"], list)
        and len(ref["cuts"]) == len(d) - 1
        and all(
            number(n, 0, LIMIT) and abs(n - sum(d[: i + 1])) < 0.001
            for i, n in enumerate(ref["cuts"])
        )
    ):
        raise ValueError("参考片统计数值无效")
