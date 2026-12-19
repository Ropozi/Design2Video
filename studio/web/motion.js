// Consecutive IDs share one time slot in rapid mode.
export function assemblySlots(plan) {
  if (!plan.batches) return plan.order.map((id) => [id]);
  let offset = 0;
  return plan.batches.map((size) => {
    const ids = plan.order.slice(offset, offset + size);
    offset += size;
    return ids;
  });
}

// Version 2 uses fractional plan ticks. The Python counterpart is continuous_pose.
const axes = {
  "-Z": [0, 0, -1],
  "+X": [1, 0, 0],
  "-X": [-1, 0, 0],
  "+Y": [0, 1, 0],
  "-Y": [0, -1, 0],
};

function ease(t) {
  const u = Math.min(1, Math.max(0, t));
  return u ** 3 * (10 + u * (6 * u - 15));
}

export function continuousPose(track, tick) {
  const u = (tick - track.start) / track.steps;
  if (u >= 1) return [0, 0, 0, 0];
  const [x, y, angle] = track.placement;
  const [px, py, bottom] = track.pivot;
  const yaw = angle * (1 - ease((u - 0.04) / 0.73));
  const a = (yaw * Math.PI) / 180;
  const c = Math.cos(a),
    s = Math.sin(a);
  const h = 1 - ease((u - 0.07) / 0.72);
  const [ax, ay, az] = axes[track.direction];
  const drop = az ? 0.535 : 0.325;
  const z =
    track.peak * ease(u / 0.465) -
    (track.peak - bottom) * ease((u - 0.465) / drop) -
    bottom;
  const offset = 0.48 * (1 - h) * (1 - ease((u - 0.6) / 0.4));
  return [
    (x - px) * h + px * (1 - c) + py * s - ax * offset,
    (y - py) * h + py * (1 - c) - px * s - ay * offset,
    az || u < 0.79 ? z : 0,
    yaw,
  ];
}
