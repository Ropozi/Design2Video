"""Opt-in, inspectable material proposals. Explicit assignments always win."""

import re

HINTS = {
    "walnut": ("walnut", "胡桃"),
    "oak": ("oak", "橡木", "木板", "木柱", "木框"),
    "bronze": ("bronze", "brass", "青铜", "黄铜"),
    "anodized": ("anodized", "阳极氧化"),
    "aluminum": ("aluminium", "aluminum", "铝合金", "金属"),
    "leather": ("leather", "皮革", "皮带"),
    "ceramic": ("ceramic", "porcelain", "陶瓷"),
    "linen": ("linen", "亚麻"),
    "knit": ("woven", "knit", "织物", "编织"),
    "matte": ("plastic", "塑料", "橡胶"),
}

PROFILES = {
    "product": {
        "hardware": "aluminum",
        "control": "anodized",
        "housing": "matte",
        "foot": "matte",
    },
    "furniture": {
        "hardware": "bronze",
        "cushion": "linen",
        "frame": "walnut",
        "top": "oak",
        "panel": "walnut",
        "step": "oak",
        "foot": "matte",
        "tray": "oak",
    },
}


def proposal(part, profile):
    if profile == "off":
        return None
    for source in ("name", "object", "layer"):
        text = part.get(source, "").casefold()
        for kind, tokens in HINTS.items():
            for token in tokens:
                if (
                    re.search(r"(?<![a-z])" + token + r"(?![a-z])", text)
                    if token.isascii()
                    else token in text
                ):
                    return kind, source + "/" + token
    role = part.get("role", "unknown")
    kind = PROFILES[profile].get(role)
    return (kind, "role/" + role) if kind else None


def assign(parts, profile):
    result = {}
    for part in parts:
        choice = proposal(part, profile)
        if choice:
            kind, evidence = choice
            part["finish_proposal"] = {"type": kind, "evidence": evidence}
            result[part["object"]] = {"type": kind}
    return result
