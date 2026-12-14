"""Read Rhino display geometry in host Python. Blender needs no Rhino plugin."""

import json
from array import array
from pathlib import Path


def visible(layer, layers):
    seen = set()
    while layer is not None:
        if not layer.IsVisible or layer.Id in seen:
            return False
        seen.add(layer.Id)
        layer = layers.get(layer.ParentLayerId)
    return True


def chunks(geo, r):
    if isinstance(geo, r.Mesh):
        yield geo
    elif isinstance(geo, r.Brep):
        for face in geo.Faces:
            yield face.GetMesh(r.MeshType.Render)
    elif isinstance(geo, r.Extrusion):
        yield geo.GetMesh(r.MeshType.Render)
    else:
        raise TypeError(f"Unsupported geometry: {type(geo).__name__}")


def write_chunk(mesh, stream):
    if mesh is None or not len(mesh.Faces) or not len(mesh.Vertices):
        raise ValueError("Missing render mesh")
    vertices = array("f", mesh.Vertices.ToFloatArray())
    faces = array("i", mesh.Faces.ToIntArray(False))
    normals = array("f", mesh.Normals.ToFloatArray())
    if len(normals) != len(vertices):
        normals = array("f")
    if min(faces) < 0 or max(faces) >= len(vertices) // 3:
        raise ValueError("Invalid mesh vertex index")
    for buf in (vertices, faces, normals):
        buf.tofile(stream)
    return [len(vertices), len(faces), len(normals)]


def prepare(path, out):
    try:
        import rhino3dm as r
    except ImportError as exc:
        raise ValueError(
            "Install rhino3dm>=9.2,<10 in the Python environment running d2v.py"
        ) from exc
    if int(r.__version__.split(".")[0]) != 9 or int(r.__version__.split(".")[1]) < 2:
        raise ValueError("Requires rhino3dm>=9.2,<10")
    doc = r.File3dm.Read(str(path))
    if doc is None:
        raise ValueError(f"Cannot read Rhino file: {path}")
    layers = {layer.Id: layer for layer in doc.Layers}
    by_index = {layer.Index: layer for layer in layers.values()}
    parts, skipped, errors = [], [], []
    report = {
        "units": str(doc.Settings.ModelUnitSystem).split(".")[-1],
        "parts": parts,
        "skipped": skipped,
        "errors": errors,
    }
    with (out / "rhino.bin").open("wb") as stream:
        for obj in doc.Objects:
            attr, geo = obj.Attributes, obj.Geometry
            layer = by_index.get(attr.LayerIndex)
            name = attr.Name or f"Part-{str(attr.ObjectId)[:8]}"
            if (
                attr.IsInstanceDefinitionObject
                or not attr.Visible
                or not visible(layer, layers)
            ):
                skipped.append([name, "hidden or block definition"])
                continue
            if isinstance(geo, (r.Curve, r.Point, r.TextDot)):
                skipped.append([name, "reference geometry"])
                continue
            try:
                sizes = [write_chunk(m, stream) for m in chunks(geo, r)]
                if not sizes:
                    raise ValueError("Empty geometry")
            except (TypeError, ValueError) as exc:
                errors.append([name, str(exc)])
                continue
            parts.append(
                {
                    "name": name,
                    "guid": str(attr.ObjectId),
                    "layer": layer.FullPath if layer else "",
                    "kind": type(geo).__name__,
                    "rgb": list(attr.DrawColor(doc)[:3]),
                    "chunks": sizes,
                }
            )
    (out / "rhino.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )
    if errors or not parts:
        (out / "rhino.bin").unlink(missing_ok=True)
        raise ValueError(
            f"Rhino import stopped: {len(errors)} unsupported or incomplete objects, "
            f"{len(parts)} usable. See {out / 'rhino.json'}. Save with render meshes or export a meshed copy."
        )


def read_geometry(stream, sizes):
    vertices, faces, normals = [], [], []
    for nv, nf, nn in sizes:
        coords, indices, ns = array("f"), array("i"), array("f")
        coords.fromfile(stream, nv)
        indices.fromfile(stream, nf)
        ns.fromfile(stream, nn)
        offset = len(vertices)
        vertices.extend(zip(*[iter(coords)] * 3, strict=True))
        normals.extend(zip(*[iter(ns)] * 3, strict=True))
        for a, b, c, d in zip(*[iter(indices)] * 4, strict=True):
            face = (a, b, c) if c == d else (a, b, c, d)
            faces.append(tuple(i + offset for i in face))
    return vertices, faces, normals


def import_scene(out, bpy, scene, material):
    report = json.loads((Path(out) / "rhino.json").read_text(encoding="utf8"))
    colors = {}
    with (Path(out) / "rhino.bin").open("rb") as stream:
        for part in report["parts"]:
            verts, faces, normals = read_geometry(stream, part.pop("chunks"))
            mesh = bpy.data.meshes.new(part["name"])
            mesh.from_pydata(verts, [], faces)
            mesh.update()
            if len(normals) == len(verts):
                mesh.polygons.foreach_set("use_smooth", [True] * len(faces))
                mesh.normals_split_custom_set_from_vertices(normals)
            obj = bpy.data.objects.new(part["name"], mesh)
            scene.collection.objects.link(obj)
            part["object"] = obj.name
            for k in ("guid", "layer", "name"):
                obj["rhino_" + k] = part[k]
            rgb = tuple(part["rgb"])
            if rgb not in colors:
                linear = [
                    (c / 255 / 12.92 if c <= 10 else ((c / 255 + 0.055) / 1.055) ** 2.4)
                    for c in rgb
                ]
                colors[rgb] = material("Rhino " + bytes(rgb).hex(), linear)
            mesh.materials.append(colors[rgb])
    return report
