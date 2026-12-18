// A world-space gizmo projected through the same camera as the model.
export function navigation({
  ctx,
  pause,
  values,
  tool,
  enabled,
  edit,
  cancel,
}) {
  const cube = document.getElementById("navCube"),
    svg = document.getElementById("gizmo");
  const faces = [
    ["前", 0, 0, "rotateY(0deg)"],
    ["右", 90, 0, "rotateY(90deg)"],
    ["后", 180, 0, "rotateY(180deg)"],
    ["左", -90, 0, "rotateY(-90deg)"],
    ["顶", 0, 89.99, "rotateX(90deg)"],
    ["底", 0, -89.99, "rotateX(-90deg)"],
  ];
  for (const [label, yaw, pitch, rot] of faces) {
    const b = document.createElement("button");
    b.textContent = label;
    b.title = label + "视图";
    b.style.transform = rot + " translateZ(21px)";
    b.onclick = () => ctx().view.navigate({ yaw, pitch });
    cube.append(b);
  }
  const home = document.getElementById("homeView");
  home.onclick = () => {
    ctx().view.reset();
    ctx().view.navigate({ yaw: -32, pitch: 28 });
    ctx().view.focus([]);
  };
  home.title = "回到轴测全景";
  let axes = [],
    drag = null;
  const colors = ["#ff695f", "#80dc85", "#60abff"];
  function sync() {
    const { view, playing } = ctx(),
      p = view.pose();
    if (!p) return;
    cube.style.transform = `rotateX(${-p.pitch}deg) rotateY(${-p.yaw}deg)`;
    const current = enabled() && !playing && values();
    if (!current) {
      svg.replaceChildren();
      return;
    }
    const center = current.point,
      project = view.projectPoint;
    const [x, y, depth] = project(center);
    if (Math.abs(depth) > 1) {
      svg.replaceChildren();
      return;
    }
    const unit = svg.clientHeight / p.width;
    const d = 64 / Math.max(unit, 1);
    axes = [];
    let markup = "";
    for (let i = 0; i < 3; i++) {
      const a = center.slice();
      a[i] += d;
      const [ex, ey] = project(a),
        dx = ex - x,
        dy = ey - y,
        l = Math.hypot(dx, dy);
      const c = colors[i],
        axis = "XYZ"[i];
      axes.push({ x, y, dx, dy, l, d });
      const angle = (Math.atan2(dy, dx) * 180) / Math.PI;
      if (tool() === "rotate") {
        const points = [];
        for (let j = 0; j <= 72; j++) {
          const b = center.slice(),
            t = (j * Math.PI) / 36;
          b[(i + 1) % 3] += d * Math.cos(t);
          b[(i + 2) % 3] += d * Math.sin(t);
          points.push(project(b).slice(0, 2).join(","));
        }
        markup += `<g data-axis="${i}" stroke="${c}"><polyline points="${points.join(" ")}" stroke="transparent" stroke-width="12"/><polyline points="${points.join(" ")}" stroke-width="2.5"/></g>`;
      } else if (l > 5) {
        markup += `<g data-axis="${i}" transform="translate(${x},${y}) rotate(${angle})" stroke="${c}">
      <path stroke="transparent" stroke-width="15" d="M0 0H${l}"/><path stroke="#12151990" stroke-width="5" d="M0 0H${l}"/><path stroke-width="3" d="M0 0H${l}"/>
      <path fill="${c}" d="M${l} 0 ${tool() === "move" ? "l-13 -5v10z" : "h-5v-5h10v10h-10v-5z"}"/></g>`;
      }
      if (l > 5)
        markup += `<text x="${ex + (dx * 12) / l}" y="${ey + (dy * 12) / l + 4}" fill="${c}">${axis}</text>`;
    }
    svg.innerHTML =
      markup + `<circle cx="${x}" cy="${y}" r="4" fill="white" stroke="#222"/>`;
  }
  svg.onpointerdown = (e) => {
    const el = e.target.closest("[data-axis]");
    if (!el || e.button !== 0) return;
    pause();
    e.preventDefault();
    const i = +el.dataset.axis;
    drag = { i, ...axes[i], sx: e.clientX, sy: e.clientY, mode: tool() };
    svg.setPointerCapture(e.pointerId);
  };
  function move(e, preview) {
    if (!drag) return;
    const { i, dx, dy, l, d, sx, sy, mode } = drag,
      tx = e.clientX - sx,
      ty = e.clientY - sy;
    if (Math.hypot(tx, ty) < 1) {
      if (!preview) cancel();
      return;
    }
    const delta = ((tx * dx + ty * dy) * d) / Math.max(25, l * l);
    const factor = e.shiftKey ? 0.1 : 1;
    edit(
      (tr, v) => {
        if (mode === "rotate") {
          const r = svg.getBoundingClientRect();
          const x = sx - r.left - drag.x,
            y = sy - r.top - drag.y;
          // The tangent matches a right handed rotation as seen from the positive axis.
          const p = ctx().view.pose(),
            a = (p.yaw * Math.PI) / 180,
            b = (p.pitch * Math.PI) / 180;
          const facing = [
            Math.sin(a) * Math.cos(b),
            -Math.cos(a) * Math.cos(b),
            Math.sin(b),
          ][i];
          const deg =
            (Math.atan2(x * ty - y * tx, x * (x + tx) + y * (y + ty)) * 180) /
            Math.PI;
          v[i + 3] +=
            factor *
            (Math.abs(facing) < 0.1 ? tx - ty : -Math.sign(facing) * deg);
        } else if (mode === "scale")
          v[i + 6] = Math.max(0.01, v[i + 6] + (factor * delta) / d);
        else v[i] += delta * factor;
      },
      true,
      preview,
    );
  }
  svg.onpointermove = (e) => move(e, true);
  svg.onpointerup = (e) => {
    move(e, false);
    drag = null;
  };
  svg.onpointercancel = () => {
    drag = null;
    cancel();
  };
  return { sync };
}
