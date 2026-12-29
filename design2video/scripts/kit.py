"""Convert a bounded STL set or Core 3MF into one self-contained Y-up GLB."""

import io
import json
import math
import re
import struct
import zipfile
from pathlib import Path

import numpy as np
from defusedxml import ElementTree as ET

UNITS = {
    "micron": 0.001,
    "millimeter": 1,
    "centimeter": 10,
    "meter": 1000,
    "inch": 25.4,
    "foot": 304.8,
}
LIMIT = 2000000


def check(ok, msg="模型数据不完整或超出限制"):
    if not ok:
        raise ValueError(msg)


def stl(raw):
    n = int.from_bytes(raw[80:84], "little")
    if len(raw) == 84 + 50 * n:
        check(0 < n <= LIMIT)
        return np.ndarray(
            (n, 3, 3), dtype="<f4", buffer=raw, offset=96, strides=(50, 12, 4)
        )
    check(len(raw) <= 64000000)
    raw = bytes(raw)
    check(raw.lstrip().lower().startswith(b"solid"), "STL 格式或面数错误")
    rows = []
    for line in raw.splitlines():
        if line.lstrip().lower().startswith(b"vertex"):
            _, x, y, z = line.split()
            rows.append((float(x), float(y), float(z)))
            check(len(rows) <= 1500000)
    check(len(rows) > 0 and len(rows) % 3 == 0, "STL 三角面不完整")
    return np.asarray(rows).reshape(-1, 3, 3)


def archive(raw):
    z = zipfile.ZipFile(io.BytesIO(raw))
    check(
        len(z.infolist()) <= 3000
        and sum(f.file_size for f in z.infolist()) <= 256 * 1024**2,
        "压缩包展开过大",
    )
    return z


def transform(node):
    m = np.eye(4)
    if node.get("transform"):
        m[:3, :] = np.array(node.get("transform").split(), dtype=float).reshape(4, 3).T
    return m


def core(raw):
    with archive(raw) as z:
        names = [n for n in z.namelist() if n.lower().endswith(".model")]
        check(len(names) == 1, "仅支持单个 .model 的 3MF Core，请导出标准 3MF 或多 STL")
        check(z.getinfo(names[0]).file_size <= 64000000, "3MF 模型 XML 超过 64 MB")
        root = ET.fromstring(z.read(names[0]), forbid_dtd=True)
    scale = UNITS[root.get("unit", "millimeter")]
    resources = root.find("{*}resources")
    objs = {n.attrib["id"]: n for n in resources.findall("{*}object")}
    colors = {
        n.attrib["id"]: [b.get("displaycolor") or b.get("color") for b in n]
        for n in resources
        if n.tag.endswith(("basematerials", "colorgroup"))
    }
    cache = {}
    visits = 0

    def visit(item, parent, stack):
        nonlocal visits
        visits += 1
        k = item.attrib["objectid"]
        check(
            k not in stack and len(stack) < 32 and visits <= 10000, "组件循环或层级过深"
        )
        o = objs[k]
        mat = parent @ transform(item)
        check(not any(a.endswith("}path") for a in item.attrib), "暂不支持跨文件组件")
        mesh = o.find("{*}mesh")
        if mesh is None:
            for c in o.find("{*}components").findall("{*}component"):
                yield from visit(c, mat, stack + [k])
            return
        if k not in cache:
            v = np.asarray(
                [[float(t.attrib[a]) for a in "xyz"] for t in mesh.find("{*}vertices")]
            )
            f = np.asarray(
                [
                    [int(t.attrib[a]) for a in ("v1", "v2", "v3")]
                    for t in mesh.find("{*}triangles")
                ]
            )
            check(0 < len(f) <= LIMIT and f.min() >= 0 and f.max() < len(v))
            cache[k] = v[f]
        col = None
        if o.get("pid") in colors:
            hexcode = colors[o.get("pid")][int(o.get("pindex", 0))]
            if hexcode and re.fullmatch("#[0-9A-Fa-f]{6,8}", hexcode):
                col = [(int(hexcode[i : i + 2], 16) / 255) ** 2.2 for i in (1, 3, 5)]
        yield (
            o.get("name") or o.get("partnumber") or "Part_" + k,
            cache[k],
            mat,
            scale,
            col,
        )

    for item in root.find("{*}build").findall("{*}item"):
        yield from visit(item, np.eye(4), [])


def pose(row):
    p = np.array(row, dtype=float)
    check(
        p.shape == (6,) and np.isfinite(p).all() and abs(p).max() < 1e8,
        "位姿需要 XYZ 位移和三个旋转角",
    )
    m = np.eye(4)
    for i, a in enumerate(np.radians(p[3:])):
        c, s = math.cos(a), math.sin(a)
        j, k = (i + 1) % 3, (i + 2) % 3
        m[[j, k]] = np.array([[c, -s], [s, c]]) @ m[[j, k]]
    m[:3, 3] = p[:3]
    return m


def convert(files, unit="millimeter"):
    nodes = []
    views = []
    access = []
    meshes = []
    materials = []
    blob = bytearray()
    count = 0

    def parts():
        for name, raw, offset in files:
            if name.lower().endswith(".3mf"):
                check(len(files) == 1, "3MF 请单独导入")
                yield from core(raw)
            else:
                check(name.lower().endswith(".stl"), "请只选择 STL")
                yield Path(name).stem, stl(raw), pose(offset), UNITS[unit], None

    try:
        for name, t, m, scale, color in parts():
            count += len(t)
            check(
                count <= LIMIT and len(nodes) < 2000, "最多 2000 个实例、200 万三角面"
            )
            det = np.linalg.det(m[:3, :3])
            check(abs(det) > 1e-14, "组件矩阵不可逆")
            v = ((t.reshape(-1, 3) @ m[:3, :3].T + m[:3, 3]) * (scale / 1000))[
                :, [0, 2, 1]
            ].astype("<f4")
            v[:, 2] *= -1
            if det < 0:
                v = v.reshape(-1, 3, 3)[:, ::-1].reshape(-1, 3)
            check(
                np.isfinite(v).all()
                and abs(v).max() < 1e8
                and np.ptp(v, axis=0).max() > 0,
                "无效坐标或空零件",
            )
            i = len(nodes)
            label = re.sub(
                r"[\x00-\x1f/\\]", "_", name.encode()[:48].decode(errors="ignore")
            )
            nodes.append({"name": f"{i + 1:04}_{label}", "mesh": i})
            views.append(
                {
                    "buffer": 0,
                    "byteOffset": len(blob),
                    "byteLength": v.nbytes,
                    "target": 34962,
                }
            )
            access.append(
                {
                    "bufferView": i,
                    "componentType": 5126,
                    "count": len(v),
                    "type": "VEC3",
                    "min": v.min(0).tolist(),
                    "max": v.max(0).tolist(),
                }
            )
            materials.append(
                {
                    "doubleSided": True,
                    "pbrMetallicRoughness": {
                        "baseColorFactor": [*(color or [0.55, 0.58, 0.6]), 1],
                        "metallicFactor": 0.12,
                        "roughnessFactor": 0.38,
                    },
                }
            )
            meshes.append(
                {"primitives": [{"attributes": {"POSITION": i}, "material": i}]}
            )
            blob.extend(v.tobytes())
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("无法读取零件，请检查 3MF 组件引用或 STL 格式") from exc
    check(nodes, "没有可导入的网格")
    meta = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": list(range(len(nodes)))}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": materials,
        "bufferViews": views,
        "accessors": access,
        "buffers": [{"byteLength": len(blob)}],
    }
    js = json.dumps(meta, ensure_ascii=False, allow_nan=False).encode()
    js += b" " * (-len(js) % 4)
    return (
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(js) + len(blob), len(js), b"JSON")
        + js
        + struct.pack("<I4s", len(blob), b"BIN\0")
        + blob
    )


def unpack(data):
    n = int.from_bytes(data[:4], "little")
    check(0 < n <= 256000)
    meta = json.loads(data[4 : 4 + n])
    start = n + 4
    files = []
    for item in meta["files"]:
        size = item["size"]
        check(
            type(size) is int
            and size > 0
            and start + size <= len(data)
            and len(files) < 500
        )
        files.append(
            (item["name"], memoryview(data)[start : start + size], item["pose"])
        )
        start += size
    check(start == len(data))
    return convert(files, meta["unit"])


def document(data, ext):
    try:
        if ext in ("txt", "md"):
            try:
                text = data.decode("utf-8-sig")
            except UnicodeDecodeError:
                text = data.decode("gb18030")
        elif ext == "docx":
            with archive(data) as z:
                check(z.getinfo("word/document.xml").file_size < 8000000)
                root = ET.fromstring(z.read("word/document.xml"), forbid_dtd=True)
                text = "\n".join(
                    "".join(t.text or "" for t in p.iterfind(".//{*}t"))
                    for p in root.iterfind(".//{*}p")
                )
        elif ext == "pdf":
            from pypdf import PdfReader

            pdf = PdfReader(io.BytesIO(data))
            check(
                not pdf.is_encrypted and len(pdf.pages) <= 60,
                "请使用 60 页以内未加密 PDF",
            )
            text = "\n".join(p.extract_text() for p in pdf.pages)
        else:
            raise ValueError("支持 DOCX、PDF、TXT 和 MD")
    except Exception as e:
        raise ValueError("无法提取文字，请使用未加密的文字文档或粘贴步骤") from e
    check(text.strip(), "未读取到文字，扫描件请先 OCR 或粘贴说明")
    check(len(text) <= 20000, "说明超过 2 万字，请只粘贴装配步骤")
    return text.strip()


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("files", nargs="+", type=Path)
    p.add_argument("--unit", choices=list(UNITS), default="millimeter")
    p.add_argument("-o", type=Path, required=True)
    a = p.parse_args()
    result = convert([(x.name, x.read_bytes(), [0] * 6) for x in a.files], a.unit)
    with a.o.open("xb") as f:
        f.write(result)
