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


def expanded(doc, r, layers, by_index, report):
    """Yield visible leaf objects with their full instance path and world transform."""
    defs = {str(d.Id): d for d in doc.InstanceDefinitions}
    objects = {str(o.Attributes.ObjectId): o for o in doc.Objects}

    def walk(obj, path, ancestry, xform):
        attr = obj.Attributes
        geo = obj.Geometry
        guid = str(attr.ObjectId)
        name = attr.Name or f"Part-{guid[:8]}"
        layer = by_index.get(attr.LayerIndex)
        if (
            (not path and attr.IsInstanceDefinitionObject)
            or not attr.Visible
            or not visible(layer, layers)
        ):
            report["skipped"].append([name, "hidden or block definition"])
            return
        if isinstance(geo, (r.Curve, r.Point, r.TextDot)):
            report["skipped"].append([name, "reference geometry"])
            return
        if isinstance(geo, r.InstanceReferenceGeometry):
            ident = str(geo.ParentIdefId)
            definition = defs.get(ident)
            if not definition or ident in ancestry or len(path) >= 48:
                report["errors"].append([name, "Missing or recursive block definition"])
                return
            children = definition.GetObjectIds()
            if not children:
                report["errors"].append([name, "Empty or unresolved linked block"])
                return
            xf = r.Transform.Multiply(xform, geo.Xform) if path else geo.Xform
            branch = path + [(guid, attr.Name or definition.Name or name)]
            report["instances"] += 1
            for child in children:
                item = objects.get(str(child))
                if item is None:
                    report["errors"].append([name, "Missing block member"])
                else:
                    yield from walk(item, branch, ancestry | {ident}, xf)
            return
        yield obj, layer, name, guid, path, xform

    for obj in objects.values():
        yield from walk(obj, [], set(), None)


def has_mesh(geo, r):
    try:
        meshes = chunks(geo, r)
        found = False
        for m in meshes:
            if m is None or not len(m.Faces) or not len(m.Vertices):
                return False
            found = True
        return found
    except TypeError:
        return False


def write_part(meshes, xf, stream):
    start = stream.tell()
    sizes = []
    try:
        for mesh in meshes:
            if xf is not None and mesh is not None:
                mesh = mesh.DuplicateMesh()
                if not mesh.Transform(xf):
                    raise ValueError("Invalid instance transform")
                if xf.Determinant < 0:
                    mesh.Flip(False, False, True)
            sizes.append(write_chunk(mesh, stream))
        if not sizes:
            raise ValueError("Empty geometry")
    except (TypeError, ValueError):
        # A missing face must not shift every subsequent object's byte offsets.
        stream.seek(start)
        stream.truncate()
        raise
    return sizes


def prepare(path, out, *, quality=None, partial=False):
    try:
        import rhino3dm as r
    except ImportError as exc:
        raise ValueError(
            "Install rhino3dm>=9.2,<10 in the Python environment running d2v.py"
        ) from exc
    if int(r.__version__.split(".")[0]) != 9 or int(r.__version__.split(".")[1]) < 2:
        raise ValueError("Requires rhino3dm>=9.2,<10")
    if (
        quality not in (None, "fast", "standard", "fine", "embedded")
        or type(partial) is not bool
    ):
        raise ValueError("无效的 Rhino 网格设置")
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
        "instances": 0,
        "generated": 0,
        "quality": quality or "embedded",
    }
    leaves = list(expanded(doc, r, layers, by_index, report))
    wanted = set()
    if quality not in (None, "embedded"):
        for obj, _, _, guid, _, _ in leaves:
            geo = obj.Geometry
            if isinstance(
                geo, (r.Brep, r.Surface, r.Extrusion, r.SubD)
            ) and not has_mesh(geo, r):
                wanted.add(guid)
    generated = {}
    if wanted:
        if __package__:
            from . import rhino_mesher
        else:
            import rhino_mesher
        try:
            rebuilt = rhino_mesher.generate(path, wanted, quality, r)
            generated = {o.Attributes.Name.lower(): o.Geometry for o in rebuilt.Objects}
        except (ValueError, OSError) as exc:
            report["repair_error"] = str(exc)
    with (out / "rhino.bin").open("wb") as stream:
        for obj, layer, name, guid, branch, xf in leaves:
            attr, geo = obj.Attributes, obj.Geometry
            mesh = generated.get(guid)
            try:
                sizes = write_part(
                    [mesh] if mesh is not None else chunks(geo, r), xf, stream
                )
            except (TypeError, ValueError) as exc:
                errors.append(
                    [
                        name,
                        "Missing render mesh"
                        if guid in wanted and mesh is None
                        else str(exc),
                    ]
                )
                continue
            part = {
                "name": name,
                "guid": guid,
                "layer": layer.FullPath if layer else "",
                "kind": type(geo).__name__,
                "rgb": list(attr.DrawColor(doc)[:3]),
                "chunks": sizes,
            }
            if mesh is not None:
                part["generated"] = True
                report["generated"] += 1
            if branch:
                part["instancePath"] = branch
                part["guid"] = "/".join([i for i, _ in branch] + [guid])
            parts.append(part)
    (out / "rhino.json").write_text(
        json.dumps(report, ensure_ascii=False), encoding="utf8"
    )
    if (errors and not partial) or not parts:
        (out / "rhino.bin").unlink(missing_ok=True)
        raise ValueError(
            f"Rhino import stopped: {len(errors)} unsupported or incomplete objects, "
            f"{len(parts)} usable. See {out / 'rhino.json'}. "
            + report.get(
                "repair_error", "Save with render meshes or export a meshed copy."
            )
        )
    return report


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


def proxy_geometry(stream, sizes):
    """Cluster vertices per Rhino face in Blender. Never use for final geometry."""
    import numpy as np

    vertices, faces, normals = [], [], []
    for nv, nf, nn in sizes:
        verts = np.fromfile(stream, dtype=np.float32, count=nv).reshape((-1, 3))
        quads = np.fromfile(stream, dtype=np.int32, count=nf).reshape((-1, 4))
        ns = np.fromfile(stream, dtype=np.float32, count=nn).reshape((-1, 3))
        if len(quads) > 800:
            lo = verts.min(axis=0)
            extent = verts.max(axis=0) - lo
            # Adapt density to part complexity, retaining thin structures.
            resolution = min(62, max(12, round(len(quads) ** 0.275 * 1.4)))
            span = np.maximum(extent, extent.max() * 0.16)
            scale = resolution / np.maximum(span, 1e-12)
            cells = np.rint((verts - lo) * scale).astype(np.int32)
            keys = cells[:, 0] + 128 * cells[:, 1] + 16384 * cells[:, 2]
            unique, groups = np.unique(keys, return_inverse=True)
            groups = groups.reshape(-1)
            mapped = groups[quads]
            extra = mapped[mapped[:, 2] != mapped[:, 3]]
            tris = np.concatenate((mapped[:, :3], extra[:, [0, 2, 3]]))
            a, b, c = tris.T
            tris = tris[(a != b) & (a != c) & (b != c)]
            if len(tris) > 0 and len(unique) < len(verts) * 0.9:
                weights = np.bincount(groups)

                def mean(data, groups=groups, weights=weights):
                    return np.stack(
                        [np.bincount(groups, weights=v) / weights for v in data.T],
                        axis=1,
                    )

                pts = mean(verts)
                # Keep the source bounding box and the normalized camera scale.
                span = pts.max(axis=0) - pts.min(axis=0)
                if np.all((span > 0) | (extent == 0)):
                    verts = lo + (pts - pts.min(axis=0)) * extent / np.where(
                        span == 0, 1, span
                    )
                    if len(ns):
                        ns = mean(ns)
                        ns /= np.maximum(
                            np.linalg.norm(ns, axis=1, keepdims=True), 1e-8
                        )
                    offset = len(vertices)
                    vertices.extend(verts.tolist())
                    normals.extend(ns.tolist())
                    faces.extend((tris + offset).tolist())
                    continue
        offset = len(vertices)
        vertices.extend(verts.tolist())
        normals.extend(ns.tolist())
        faces.extend(
            tuple(int(v) + offset for v in (q[:3] if q[2] == q[3] else q))
            for q in quads
        )
    return vertices, faces, normals


def import_scene(out, bpy, scene, material, *, preview=False):
    report = json.loads((Path(out) / "rhino.json").read_text(encoding="utf8"))
    raw = sum(nf // 4 for p in report["parts"] for _, nf, _ in p["chunks"])
    simplify = preview and raw > 1_500_000
    report["source_faces"] = raw
    report["preview_reduced"] = simplify
    report["mesh_faces"] = 0
    colors = {}
    blocks = {}
    with (Path(out) / "rhino.bin").open("rb") as stream:
        for part in report["parts"]:
            reader = proxy_geometry if simplify else read_geometry
            verts, faces, normals = reader(stream, part.pop("chunks"))
            mesh = bpy.data.meshes.new(part["name"])
            mesh.from_pydata(verts, [], faces)
            if simplify:
                # Clustering may collapse adjacent faces onto identical triangles.
                mesh.validate(clean_customdata=False)
            mesh.update()
            report["mesh_faces"] += len(mesh.polygons)
            if len(normals) == len(verts):
                mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
                mesh.normals_split_custom_set_from_vertices(normals)
            obj = bpy.data.objects.new(part["name"], mesh)
            scene.collection.objects.link(obj)
            parent = None
            prefix = ()
            for ident, label in part.get("instancePath", []):
                prefix += (ident,)
                if prefix not in blocks:
                    group = bpy.data.objects.new(label, None)
                    scene.collection.objects.link(group)
                    group.parent = parent
                    blocks[prefix] = group
                parent = blocks[prefix]
            if parent:
                obj.parent = parent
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
