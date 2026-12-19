// Read-only preview of legacy Blender selectors. The source meshes stay flat.
import { Vector3 } from "./three.js";

export function sceneCues(info, matrix) {
  const parts = new Map(info.parts.map((p) => [p.object, p]));
  const families = new Map();
  for (const name of parts.keys()) {
    let parent = name;
    const seen = new Set();
    while (parent && !seen.has(parent)) {
      seen.add(parent);
      if (!families.has(parent)) families.set(parent, []);
      families.get(parent).push(name);
      parent = info.hierarchy?.[parent]?.parent;
    }
  }
  function resolve(key, project) {
    if (families.has(key)) return [key];
    if (key.startsWith("@role:") && project.roles) {
      return info.parts
        .filter((p) => (project.roles[p.object] ?? p.role) === key.slice(6))
        .map((p) => p.object);
    }
    return info.selectors?.[key] || [];
  }
  function box(names) {
    const low = [Infinity, Infinity, Infinity],
      high = [-Infinity, -Infinity, -Infinity];
    for (const name of names) {
      const part = parts.get(name);
      if (!part) continue;
      for (let i = 0; i < 3; i++) {
        low[i] = Math.min(low[i], part.bounds[0][i]);
        high[i] = Math.max(high[i], part.bounds[1][i]);
      }
    }
    return Number.isFinite(low[0]) ? [low, high] : null;
  }
  function focus(key, project) {
    if (!key) return null;
    const bounds = box(resolve(key, project));
    return bounds?.[0].map((v, i) => (v + bounds[1][i]) / 2);
  }
  function moves(s, t, project) {
    const targets = new Map();
    const matrixFor = (name) => {
      if (!targets.has(name)) targets.set(name, matrix.clone().identity());
      return targets.get(name);
    };
    if (s.parts) {
      const u = s.spread[0] * (1 - t) + s.spread[1] * t;
      for (const [key, [x, y, z]] of Object.entries(s.parts)) {
        const offset = matrix.clone().makeTranslation(x * u, z * u, -y * u);
        for (const parent of resolve(key, project))
          for (const name of families.get(parent) || [])
            matrixFor(name).premultiply(offset);
      }
    }
    for (const [parent, { axis, degrees }] of Object.entries(s.spin || {})) {
      const w = info.hierarchy?.[parent]?.world;
      if (!w) continue;
      const world = matrix.clone().set(...w.flat());
      const rotation = matrix
        .clone()
        [
          "makeRotation" + axis.toUpperCase()
        ](((degrees[0] * (1 - t) + degrees[1] * t) * Math.PI) / 180);
      const basis = matrix.clone().makeRotationX(-Math.PI / 2);
      const delta = basis
        .clone()
        .multiply(world)
        .multiply(rotation)
        .multiply(world.clone().invert())
        .multiply(basis.invert());
      for (const name of families.get(parent) || [])
        matrixFor(name).multiply(delta);
    }
    return targets;
  }
  function clip(spec, t, project) {
    if (!spec) return null;
    const names = new Set(
      spec.targets.flatMap((k) =>
        resolve(k, project).flatMap((n) => families.get(n) || []),
      ),
    );
    const bounds = box(names);
    if (!bounds) return null;
    const i = "xyz".indexOf(spec.axis),
      low = bounds[0][i],
      high = bounds[1][i];
    const u = spec.travel[0] * (1 - t) + spec.travel[1] * t,
      sign = spec.side === "high" ? -1 : 1;
    const normal = [
      new Vector3(1, 0, 0),
      new Vector3(0, 0, -1),
      new Vector3(0, 1, 0),
    ][i].multiplyScalar(sign);
    return {
      names,
      plane: {
        normal,
        constant: (sign === 1 ? -low : high) - (high - low) * u,
      },
    };
  }
  return { focus, moves, clip };
}
