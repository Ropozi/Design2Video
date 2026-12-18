// World axes are Blender XYZ; WebGL displays (x,z,-y).
export const rest = [0, 0, 0, 0, 0, 0, 1, 1, 1];
export function progress([p, q], u) {
  return u ** 3 + 3 * u * (1 - u) * ((1 - u) * p + u * q);
}
export function sample(track, t) {
  const keys = track.keys;
  let lo = 0,
    hi = keys.length;
  while (lo < hi) {
    const mid = (lo + hi) >> 1;
    if (keys[mid].t <= t) lo = mid + 1;
    else hi = mid;
  }
  if (!lo || lo === keys.length) return keys[lo ? lo - 1 : 0].v.slice();
  const a = keys[lo - 1],
    b = keys[lo];
  const f = progress(a.ease, (t - a.t) / (b.t - a.t));
  return a.v.map((x, i) => x + (b.v[i] - x) * f);
}
export function transform(matrix, tmp, pivot, v) {
  const [x, y, z] = pivot,
    r = Math.PI / 180;
  matrix
    .makeTranslation(x + v[0], z + v[2], -y - v[1])
    .multiply(tmp.makeRotationY(v[5] * r))
    .multiply(tmp.makeRotationZ(-v[4] * r))
    .multiply(tmp.makeRotationX(v[3] * r))
    .multiply(tmp.makeScale(v[6], v[8], v[7]))
    .multiply(tmp.makeTranslation(-x, -z, y));
  return matrix;
}
export function put(track, t, value, count) {
  const near = track.keys.find(
    (k) => Math.round(k.t * (count - 1)) === Math.round(t * (count - 1)),
  );
  if (near) near.v = value.slice();
  else {
    track.keys.push({ t, v: value.slice(), ease: [0, 1] });
    track.keys.sort((a, b) => a.t - b.t);
  }
}
export const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
export function editable(track, locked) {
  return !track.members.some((n) => locked.has(n));
}
// Fit both ends of a linear explosion in the camera plane.
export function explosionCamera(tracks, parts, size) {
  const offsets = new Map();
  for (const tr of tracks)
    for (const n of tr.members) offsets.set(n, tr.keys.at(-1).v);
  const yaw = -27,
    pitch = 25,
    a = (yaw * Math.PI) / 180,
    b = (pitch * Math.PI) / 180;
  const right = [Math.cos(a), Math.sin(a), 0],
    up = [-Math.sin(a) * Math.sin(b), Math.cos(a) * Math.sin(b), Math.cos(b)];
  const extent = (axis) => {
    let min = Infinity,
      max = -Infinity;
    for (const [n, p] of parts) {
      let lo = 0,
        hi = 0,
        shift = 0;
      for (let j = 0; j < 3; j++) {
        const u = axis[j] * p.bounds[0][j],
          v = axis[j] * p.bounds[1][j];
        lo += Math.min(u, v);
        hi += Math.max(u, v);
        shift += axis[j] * (offsets.get(n)?.[j] || 0);
      }
      min = Math.min(min, lo, lo + shift);
      max = Math.max(max, hi, hi + shift);
    }
    return [(min + max) / 2, max - min];
  };
  const [x, w] = extent(right),
    [y, h] = extent(up);
  const aspect = size[0] / size[1];
  const span = (Math.max(w, h * aspect) * 1.13) / Math.max(1, aspect);
  return {
    yaw: [yaw, yaw],
    pitch: [pitch, pitch],
    width: [span, span],
    target: right.map((v, i) => v * x + up[i] * y),
  };
}
