"""Natural language director. Compile small bounded decisions to ordinary D2V shots."""

import argparse
import copy
import math
import re
from pathlib import Path

if __package__:
    from . import director, local_director, product, projects, reference
else:
    import director
    import local_director
    import product
    import projects
    import reference

NAMES = ("完整叙事", "细节优先", "收尾强化")
CHOICES = {
    "style": {
        "nocturne": "暗场|夜景|黑底|黑色背景|暗调|dark|nocturne",
        "tech": "科技|冷光|tech",
        "industrial": "工业|冷灰|industrial",
        "competition": "白棚|白底|竞赛|比赛|competition",
        "atelier": "暖光|暖色|温暖|warm",
        "nordic": "北欧|自然光|nordic",
        "classic": "柔光|经典",
    },
    "move": {
        "static": "静止|固定机位|固定镜头|不要运镜|静态|static",
        "push": "慢推|推近|推入|推进|推镜|靠近|zoom in|push in",
        "pull": "拉远|拉开|后退|拉镜|zoom out|pull back",
        "orbit": "环绕|绕拍|横移环拍|orbit",
    },
    "angle": {
        "low": "低机位|低角度|仰视|low angle",
        "top": "正俯|垂直俯|顶视|正上方|top down",
        "high": "高机位|俯视|俯拍|鸟瞰|high angle",
    },
    "pace": {
        "slow": "放慢|慢|舒缓|克制|从容|slow",
        "fast": "快速|快节奏|明快|加快|紧凑|fast",
    },
    "priority": {
        "final": "收尾为主|重点.*结尾|突出整机|收尾强化",
        "feature": "突出|重点|细节|特写|强调|detail",
    },
}
PROTECTED = ("assembly", "tracks", "section", "lineup", "parts", "spin")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def numbers(text):
    digits = "零一二三四五六七八九"

    def parse(m):
        x = m[0].replace("两", "二")
        if "十" in x:
            a, b = x.split("十")
            return str(
                (digits.index(a) if a else 1) * 10 + (digits.index(b) if b else 0)
            )
        return str(digits.index(x))

    return re.sub(
        r"(?:[一二两三四五六七八九]?十[一二三四五六七八九]?|[一二两三四五六七八九])(?=个?镜|秒|分钟)",
        parse,
        text,
    )


def intent(prompt, shots, engine, cloud=None):
    require(
        isinstance(prompt, str) and 0 < len(prompt.strip()) <= 800,
        "请输入 1–800 字导演要求",
    )
    require(
        engine in ("rules", "local") or (engine == "cloud" and isinstance(cloud, dict)),
        "未知解析方式",
    )
    text = numbers(prompt.lower())
    targets = [int(n) - 1 for n in re.findall(r"第\s*(\d+)\s*个?镜(?:头)?", text)]
    targets.extend(int(n) - 1 for n in re.findall(r"shot\s*#?(\d+)", text))
    if re.search(r"最后一?镜|最后1镜|尾镜|last shot", text):
        targets.append(len(shots) - 1)
    if re.search(r"首镜|开场镜头|first shot", text):
        targets.append(0)
    require(len(set(targets)) <= 1, "一次局部修改请选择一个镜头")
    if targets:
        require(0 <= targets[0] < len(shots), "指定的镜号超出范围")
    times = list(re.finditer(r"(\d+(?:\.\d+)?)\s*(分钟|秒|seconds?\b|s\b)", text))
    require(len(times) <= 1, "请分别设置全片与局部时长，每次只指定一个时长")
    duration = None
    relative = 0
    if times:
        match = times[0]
        duration = float(match[1]) * (60 if match[2] == "分钟" else 1)
        prefix = text[max(0, match.start() - 6) : match.start()].strip()
        if re.search(r"(延长|增加|加长|多给|加)$", prefix):
            relative = 1
        if re.search(r"(减少|缩短|减)$", prefix):
            relative = -1
        require(0 < duration <= 600, "目标时长需大于 0 且不超过 600 秒")
    values = {"focus": 0, "note": ""}
    provider = "离线规则"
    if engine == "cloud":
        provider, values = local_director.infer(prompt, shots, cloud)
    elif engine == "local":
        provider, values = local_director.infer(prompt, shots)
    for key, table in CHOICES.items():
        values.setdefault(key, "balance" if key == "priority" else "keep")
        for value, pattern in table.items():
            found = re.search(pattern, text)
            if found and not re.search(
                r"(不要|不用|取消|去掉|避免|禁止)$", text[: found.start()]
            ):
                values[key] = value
                break
    if values["move"] in ("keep", "orbit") and re.search(
        r"(不要|禁止|取消|避免)(?:环绕|绕拍)", text
    ):
        values["move"] = "static"
    values["preserveCamera"] = bool(
        re.search(
            r"不(?:改|改变|改动|调整).{0,3}(?:机位|运镜)|保持(?:原有)?(?:机位|运镜)",
            text,
        )
    )
    if values["preserveCamera"]:
        values["move"] = "keep"
        values["angle"] = "keep"
    values["preserveStyle"] = bool(
        re.search(r"不改(?:风格|灯光|颜色)|保持(?:原有)?(?:风格|灯光|颜色)", text)
    )
    if values["preserveStyle"]:
        values["style"] = "keep"
    for i, s in enumerate(shots):
        label = s.get("name", s["id"]).lower()
        if (len(label) >= 2 and label in text) or any(
            word in label and word in text
            for word in (
                "滚花",
                "旋钮",
                "按键",
                "主键",
                "接口",
                "网罩",
                "底座",
                "外壳",
                "剖切",
                "装配",
            )
        ):
            values["focus"] = i + 1
            break
    values.update(
        provider=provider,
        seconds=duration,
        relative=relative,
        shot=targets[0] if targets else None,
    )
    return values


def length(p):
    return sum(
        round(s["seconds"] * p["fps"]) - s.get("transition", {}).get("frames", 0)
        for s in p["shots"]
    )


def minimum(s, fps):
    overlap = s.get("transition", {}).get("frames", 0)
    plan = s.get("assembly") or {}
    return max(
        2 + 5 * len(plan.get("batches") or plan.get("order", [])),
        overlap + 1,
        math.ceil(0.55 * fps),
        max(
            (
                math.ceil((o.get("end", o.get("start", 0) + 0.08)) * fps)
                for o in s.get("overlays", [])
            ),
            default=0,
        ),
    )


def distribute(p, frames, weights):
    """Integer apportionment with lower bounds, transitions and locked material."""
    shots = p["shots"]
    fps = p["fps"]
    floor = []
    for i, s in enumerate(shots):
        incoming = s.get("transition", {}).get("frames", 0)
        outgoing = (
            shots[i + 1].get("transition", {}).get("frames", 0)
            if i + 1 < len(shots)
            else 0
        )
        frames += incoming
        if s.get("locked"):
            frames -= round(s["seconds"] * fps)
        else:
            floor.append((i, max(minimum(s, fps), incoming + outgoing + 1)))
    require(floor, "所有镜头已锁定")
    remaining = frames - sum(n for _, n in floor)
    require(remaining >= 0, "时长不足以容纳锁定镜头、字幕和转场")
    total = sum(weights[i] for i, _ in floor)
    raw = {i: remaining * weights[i] / total for i, _ in floor}
    bonus = remaining - sum(math.floor(n) for n in raw.values())
    extra = set(sorted(raw, key=lambda i: -(raw[i] % 1))[:bonus])
    for i, n in floor:
        shots[i]["seconds"] = (n + math.floor(raw[i]) + (i in extra)) / fps


def cadence(ref, n):
    if not ref or len(ref["durations"]) < 2:
        return [1.0] * n
    samples = ref["durations"]

    # Integrate relative shot lengths over equally spaced bins to adapt cut counts.
    def point(i):
        x = i * len(samples) / n
        idx = int(x)
        return sum(samples[:idx]) + (x - idx) * (
            samples[idx] if idx < len(samples) else 0
        )

    return [
        max(0.3, min(3, (point(i + 1) - point(i)) * n / ref["duration"]))
        for i in range(n)
    ]


def camera(shot, move, angle, amplitude, style, *, local=False):
    frame = shot.get("framing", {})
    if shot.get("locked") or frame.get("purpose") == "compare":
        return
    if style != "keep":
        shot["style"] = style
        if shot.get("label") or shot.get("jury"):
            shot["ink"] = "light" if style in ("tech", "nocturne") else "dark"
    # The assembly rig and technical overlays rely on a fixed projection.
    if not local and any(k in shot for k in PROTECTED):
        return
    if angle != "keep":
        a = {"low": 12, "top": 89, "high": 58}[angle]
        shot["pitch"] = [a, a]
    yaw = sum(shot["yaw"]) / 2
    width = max(shot["width"])
    if move == "keep":
        return
    if move == "static":
        for key in ("yaw", "pitch", "lens", "slide", "width", "lift"):
            if key in shot:
                shot[key] = [shot[key][0]] * 2
    elif move in ("push", "pull"):
        shot["yaw"] = [yaw, yaw]
        shot["pitch"] = [sum(shot["pitch"]) / 2] * 2
        shot["width"] = [round(width * (1 + amplitude), 4), round(width, 4)]
        if move == "pull":
            shot["width"].reverse()
    else:
        sweep = amplitude * 85
        shot["yaw"] = [round(yaw - sweep, 3), round(yaw + sweep, 3)]
        shot["width"] = [width, width]
    shot["ease"] = "cinematic"


def fit_safe(s, parts, ratio):
    if "lens" in s or not s.get("target") or any(k in s for k in PROTECTED):
        return
    framing = s.get("framing", {})
    targets = framing.get("targets") or (
        [framing["part"]] if framing.get("part") else []
    )
    if not targets:
        return
    require(all(n in parts for n in targets), "镜头引用的零件不存在，请重新确认绑定")
    w = director.framing_width([parts[n]["bounds"] for n in targets], s, ratio)
    factor = max(1, w * 1.03 / min(s["width"]))
    if factor > 1:
        s["width"] = [round(x * factor, 5) for x in s["width"]]


def variants(
    project,
    info,
    prompt,
    *,
    scope="film",
    index=0,
    engine="rules",
    ref=None,
    requested=None,
    cloud=None,
):
    """Keep the source and authored evidence intact; proposals are separate draft copies."""
    require(scope in ("film", "shot"), "未知导演范围")
    source = projects.migrate(project)
    shots = source["shots"]
    require(type(index) is int and 0 <= index < len(shots), "选中的镜头不存在")
    if ref is not None:
        reference.validate(ref)
    directive = intent(prompt, shots, engine, cloud)
    warnings = []
    if directive["shot"] is not None:
        require(
            scope != "shot" or index == directive["shot"],
            "文字镜号与选中的镜头不一致，请先核对",
        )
        scope = "shot"
        index = directive["shot"]
    if scope == "shot":
        require(not shots[index].get("locked"), "所选镜头已锁定，请先解锁")
        require(
            shots[index].get("framing", {}).get("purpose") != "compare",
            "状态对照需要成对保持同机位，请在产品档案中重新规划",
        )
        require(not ref, "参考节奏仅用于全片方案")
    fps = source["fps"]
    old = length(source) if scope == "film" else round(shots[index]["seconds"] * fps)
    secs = directive["seconds"]
    if requested is not None:
        require(
            type(requested) in (float, int) and 0 < requested <= 600,
            "请填写 0–600 秒的有效时长",
        )
        secs = requested
        directive["relative"] = 0
    frames = old if secs is None else round(fps * secs)
    if directive["relative"]:
        frames = old + directive["relative"] * frames
    require(2 <= frames <= 36000, "时长超出范围")
    if ref and not ref["cuts"]:
        warnings.append("未检测到明显硬切，仅参考影调和画面变化")
    if source.get("product"):
        product.check_render(source, info)
        _, skipped = product.resolve(
            source["product"], info, set(source.get("sceneState", {}).get("hidden", []))
        )
        warnings.extend(
            "跳过 " + item["claim"] + " · " + item["reason"] for item in skipped
        )
    # Expand plain one-shot imports into a sequence. Preserve custom animation and authored shots.
    if (
        scope == "film"
        and not directive["preserveCamera"]
        and len(shots) == 1
        and not shots[0].get("locked")
        and not any(
            k in shots[0]
            for k in (
                *PROTECTED,
                "jury",
                "overlays",
                "chapter",
                "stateId",
                "featureId",
                "framing",
                "label",
            )
        )
    ):
        if source.get("product"):
            source, _ = product.plan(source, info, frames / fps)
        else:
            require(
                frames >= fps * 6, "单镜模型生成全片至少需要 6 秒，也可切换到单镜修改"
            )
            cfg = {**source, "style": source.get("style", "competition")}
            expanded = director.plan(
                cfg,
                info,
                {"title": source["name"]},
                min(600, max(6, round(frames / fps))),
            )
            source["shots"] = expanded["shots"]
        source = projects.migrate(source)
        shots = source["shots"]
        warnings.append("单镜工程已展开为分镜草案")
    if scope == "film":
        require(any(not s.get("locked") for s in shots), "所有镜头已锁定")
    if any(s.get("locked") for s in shots):
        warnings.append("已保留锁定镜头")
    if any(s.get("framing", {}).get("purpose") == "compare" for s in shots):
        warnings.append("对照镜头保持原机位")
    if any(any(k in s for k in PROTECTED) for s in shots) and scope == "film":
        warnings.append("工程动画保留原始机位与轨迹，缩放时长后请复核运动")
    full = scope == "film"
    emphasis = (
        shots[directive["focus"] - 1]["id"]
        if 0 < directive["focus"] <= len(shots)
        else None
    )
    parts = {p["object"]: p for p in info.get("parts", [])}
    ratio = source["size"][0] / source["size"][1]
    if (
        engine == "rules"
        and secs is None
        and not ref
        and not emphasis
        and not any(directive[k] != "keep" for k in ("angle", "style", "pace", "move"))
        and directive["priority"] == "balance"
    ):
        raise ValueError(
            "没有识别出可执行的要求，请指定时长、机位、风格或运镜，或选择本地 AI"
        )
    if (
        not full
        and secs is None
        and all(directive[k] == "keep" for k in ("angle", "style", "pace", "move"))
    ):
        raise ValueError("请说明如何调整这个镜头，例如「低机位慢推」")
    results = []
    for variant in range(3):
        p = copy.deepcopy(source)
        items = p["shots"]
        if (
            full
            and variant == 1
            and len(items) >= 3
            and all(
                not s.get("transition")
                and not s.get("locked")
                and not s.get("jury")
                and not s.get("chapter")
                and not s.get("stateId")
                and s.get("framing", {}).get("purpose") != "compare"
                and not any(k in s for k in PROTECTED)
                for s in items
            )
        ):
            lead = next(
                (i for i, s in enumerate(items[:-1]) if s["id"] == emphasis), None
            )
            if lead is None:
                lead = next(
                    (
                        i
                        for i, s in enumerate(items[:-1])
                        if s.get("framing", {}).get("part")
                    ),
                    0,
                )
            if lead:
                items.insert(0, items.pop(lead))
        weights = []
        rhythm = cadence(ref, len(items))
        moves = []
        for i, s in enumerate(items):
            feature = bool(s.get("featureId") or s.get("framing", {}).get("part"))
            last = i == len(items) - 1
            weight = (
                (1.35 if feature else 1)
                if variant == 0
                else (1.9 if feature else 0.85)
                if variant == 1
                else (2.2 if last else 1)
            )
            if emphasis == s["id"]:
                weight *= 1.6
            if directive["priority"] == "feature" and feature:
                weight *= 1.3
            if directive["priority"] == "final" and last:
                weight *= 1.5
            if directive["pace"] == "fast":
                weight *= 0.8 if i % 2 else 1.15
            if ref:
                weight = weight**0.35 * rhythm[i]
            weights.append(weight)
            if s.get("locked") or not full and i != index:
                continue
            move = directive["move"]
            angle = directive["angle"]
            style = directive["style"]
            if full:
                if move == "keep" and not directive["preserveCamera"]:
                    move = (
                        ("push" if feature else "orbit"),
                        ("orbit" if feature else "pull"),
                        ("push" if last else "static"),
                    )[variant]
                if (
                    angle == "keep"
                    and not directive["preserveCamera"]
                    and not s.get("jury")
                    and not p.get("space")
                ):
                    angle = (
                        "keep",
                        "high" if not last else "low",
                        "low" if last else "keep",
                    )[variant]
                if (
                    style == "keep"
                    and not directive["preserveStyle"]
                    and not p.get("space")
                    and not s.get("jury")
                ):
                    if ref:
                        style = (
                            "nocturne"
                            if ref["brightness"] < 0.33
                            else "atelier"
                            if ref["warmth"] > 0.08
                            else "nordic"
                            if ref["brightness"] > 0.66
                            else "industrial"
                        )
                    elif not s.get("style"):
                        style = ("industrial", "atelier", "tech")[variant]
            if (
                not full
                and not directive["preserveCamera"]
                and move == "keep"
                and directive["pace"] != "keep"
            ):
                factor = 0.55 if directive["pace"] == "slow" else 1.3
                if not any(
                    s.get(k) and s[k][1] != s[k][0] for k in ("yaw", "width", "pitch")
                ):
                    move = "push"
                else:
                    for key in ("yaw", "width", "pitch"):
                        a, b = s[key]
                        value = round(a + (b - a) * factor, 4)
                        if key == "pitch":
                            value = max(-90, min(90, value))
                        if key == "width":
                            value = max(min(a, b) * 0.75, value)
                        s[key] = [a, value]
            amp = (0.17, 0.28, 0.36)[variant]
            if directive["pace"] == "slow":
                amp *= 0.58
            elif directive["pace"] == "fast":
                amp *= 1.28
            elif ref:
                amp *= min(1.4, max(0.55, 0.55 + ref["motion"] * 18))
            if not full and (move == "keep" or move == "static") and variant:
                break
            camera(s, move, angle, amp, style, local=not full)
            if (
                full
                and not directive["preserveCamera"]
                and s.get("framing", {}).get("purpose") != "compare"
            ):
                fit_safe(s, parts, ratio)
            if not full and secs is not None:
                s["seconds"] = frames / fps
            moves.append(s["id"])
        if full:
            distribute(p, frames, weights)
            require(length(p) == frames, "时间轴帧数不匹配")
        elif variant and not moves:
            continue
        if p["shots"] == shots or any(
            p["shots"] == x["project"]["shots"] for x in results
        ):
            continue
        detail = []
        for i, s in enumerate(items):
            role = s.get("framing", {}).get("purpose")
            why = (
                "保留锁定"
                if s.get("locked")
                else "保持原样"
                if not full and i != index
                else "状态对照"
                if role == "compare"
                else "强调指定主体"
                if s["id"] == emphasis
                else "整机收尾"
                if i == len(items) - 1
                else "展示细节"
                if s.get("featureId")
                else "交代造型"
            )
            detail.append(
                {
                    "name": s["name"],
                    "id": s["id"],
                    "frames": round(s["seconds"] * fps),
                    "why": why,
                    "index": i,
                }
            )
        title = (
            NAMES[variant] if full else ("轻微调整", "适中调整", "加强运动")[variant]
        )
        results.append(
            {"title": title, "project": p, "summary": detail, "frames": length(p)}
        )
    require(results, "当前设置已满足要求，或没有可调整的镜头")
    return {
        "intent": directive,
        "scope": scope,
        "index": 0 if full else index,
        "warnings": warnings,
        "reference": ref,
        "options": results,
    }


def run(api, argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--prompt", required=True)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--local", action="store_true")
    parser.add_argument("--shot", type=int, help="1-based shot number")
    parser.add_argument("--seconds", type=float)
    parser.add_argument("-o", "--out", type=Path, required=True)
    args = parser.parse_args(argv)
    require(not args.out.exists() or not any(args.out.iterdir()), "请使用空输出目录")
    out = args.out.resolve()
    folder = out / "inspect"
    folder.mkdir(parents=True, exist_ok=True)
    config = api.load(args.project)
    inspect = dict(config, shots=[{"id": "view"}], mode="inspect", out=str(folder))
    api.render(inspect, None)
    info = director.read(folder / "model.json")
    ref = (
        reference.analyze(args.reference, api.tool("ffmpeg"))
        if args.reference
        else None
    )
    result = variants(
        config,
        info,
        args.prompt,
        scope="shot" if args.shot is not None else "film",
        index=0 if args.shot is None else args.shot - 1,
        engine="local" if args.local else "rules",
        ref=ref,
        requested=args.seconds,
    )
    for i, option in enumerate(result["options"], 1):
        p = option.pop("project")
        p.pop("model_sha256", None)
        path = out / f"option-{i}.json"
        api.save(path, p)
        api.load(path)
        option["file"] = path.name
    api.save(out / "proposals.json", result)
    print(out / "proposals.json")
