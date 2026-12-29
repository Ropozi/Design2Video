import { assemblySlots } from "./motion.js";
import { clamp, editable } from "./tracks.js";
export function channels({
  ctx,
  icon,
  html,
  pause,
  jump,
  change,
  choose,
  pickShot,
  matching,
  locked,
  tick,
  toast,
  preview,
}) {
  const $ = (id) => document.getElementById(id),
    root = $("channels");
  let rows = [],
    focus = null,
    drag = null,
    segment = -1,
    curveDrag = false;
  function update() {
    const { project, s, i, count } = ctx(),
      fixed = locked(),
      old = $("lanes")?.scrollTop || 0;
    const plan = s.assembly,
      selected = matching();
    rows = plan
      ? assemblySlots(plan).map((ids, n) => {
          const tr = {
            ...plan.tracks[ids[0]],
            members: ids.flatMap((id) => plan.tracks[id].members),
          };
          return {
            ids,
            name: plan.batches
              ? "第 " + (n + 1) + " 批 · " + ids.length + " 组"
              : tr.members[0],
            tr,
            group: n,
            ts: [tr.start, tr.start + (tr.steps ?? tr.keys.length - 1)].map(
              (f) => f / plan.frames,
            ),
            frozen: plan.version !== 2 || !editable(tr, fixed),
          };
        })
      : (s.tracks || []).map((tr, n) => ({
          tr,
          name: tr.label || tr.members[0],
          group: n,
          ts: tr.keys.map((k) => k.t),
          frozen: !editable(tr, fixed),
        }));
    const rowHTML = rows
      .map(
        (
          { tr, name, ts, frozen },
          j,
        ) => `<div class="lane ${selected.includes(tr) ? "current" : ""}" data-lane="${j}">
   <div class="laneName"><button data-select="${j}" class="ellipsis" title="${html(name)}">${frozen ? "▣ " : ""}${html(name)}</button>${plan ? "" : `<button data-delete="${j}" title="删除轨道" ${frozen ? "disabled" : ""}>×</button>`}</div>
   <div class="timeLine"><i style="left:${ts[0] * 100}%;width:${(ts.at(-1) - ts[0]) * 100}%"></i>${ts.map((t, k) => `<button data-key="${k}" title="第 ${Math.round(t * (count - 1)) + 1} 帧" style="left:${100 * t}%"></button>`).join("")}</div></div>`,
      )
      .join("");
    root.innerHTML = `<div class="channelHead"><b>${icon("Layers")} 动画轨道</b><select id="take">${project.shots.map((x, n) => `<option value="${n}" ${i === n ? "selected" : ""}>${n + 1}　${html(x.name)}</option>`).join("")}</select><small>${rows.length} 轨</small><span class="grow"></span><small id="frameNumber"></small>${plan ? "" : '<button id="deleteKey">删除当前帧</button>'}<button id="toClips">返回分镜</button></div>
   <div class="rulerRow"><small>${project.fps} fps</small><div id="trackRuler" class="timeLine">${Array.from({ length: 9 }, (_, j) => `<span style="left:${j * 12.5}%">${Math.round(((count - 1) * j) / 8) + 1}</span>`).join("")}</div></div>
   <div id="lanes">${rowHTML || '<small class="emptyTracks">选中零件后拖动 XYZ 手柄，或按 K 添加关键帧</small>'}</div><div id="trackCursor"></div>`;
    $("take").onchange = (e) => pickShot(+e.target.value);
    $("toClips").onclick = () => $("workspace").click();
    $("lanes").scrollTop = old;
    $("lanes").onclick = (e) => {
      const b = e.target.closest("button");
      if (!b) return;
      if (b.dataset.select != null)
        choose(rows[+b.dataset.select].tr.members, e.ctrlKey || e.shiftKey);
      if (b.dataset.delete != null)
        change(() => {
          s.tracks.splice(+b.dataset.delete, 1);
          if (!s.tracks.length) delete s.tracks;
        });
    };
    if ($("deleteKey"))
      $("deleteKey").onclick = () => {
        const tr = matching()[0];
        if (!tr || !editable(tr, locked())) return toast("请选中可编辑的轨道");
        const at = tr.keys.findIndex(
          (k) => Math.round(k.t * (count - 1)) === ctx().f,
        );
        if (at === -1) return toast("当前帧没有关键帧");
        change(() => {
          tr.keys.splice(at, 1);
          if (!tr.keys.length) s.tracks.splice(s.tracks.indexOf(tr), 1);
          if (!s.tracks.length) delete s.tracks;
        });
      };
    focus = selected[0];
    segment = -1;
    sync();
  }
  function at(e) {
    const box = $("trackRuler").getBoundingClientRect();
    return clamp((e.clientX - box.left) / box.width, 0, 1);
  }
  root.onpointerdown = (e) => {
    const line = e.target.closest(".timeLine");
    if (!line || e.button !== 0) return;
    pause();
    e.preventDefault();
    const key = e.target.closest("[data-key]"),
      row = key ? rows[+line.parentElement.dataset.lane] : null;
    if (row?.frozen) return toast("轨道已锁定或使用经典装配");
    drag = { row, key, k: +key?.dataset.key, x: e.clientX };
    root.setPointerCapture(e.pointerId);
    if (!key) jump(Math.round(at(e) * (ctx().count - 1)));
  };
  function move(e, commit) {
    if (!drag) return;
    const { s, count } = ctx(),
      { row, key, k, x } = drag;
    if (!row) return jump(Math.round(at(e) * (count - 1)));
    if (Math.abs(e.clientX - x) < 2 && !drag.moved) {
      if (commit) {
        choose(row.tr.members);
        jump(Math.round(row.ts[k] * (count - 1)));
      }
      return;
    }
    drag.moved = true;
    const copy = structuredClone(s),
      plan = copy.assembly;
    let pos = at(e);
    if (plan) {
      const n = row.group,
        tr = plan.tracks[row.ids[0]];
      const prev = rows[n - 1]?.tr,
        next = rows[n + 1]?.tr;
      const gap = Math.ceil(plan.frames / count);
      const end = tr.start + tr.steps;
      const min = k
        ? tr.start + Math.max(8, 4 * gap)
        : prev
          ? prev.start + prev.steps + gap
          : 0;
      const max = k
        ? (next?.start ?? plan.frames) - gap
        : end - Math.max(8, 4 * gap);
      if (min > max) return;
      const index = clamp(Math.round(pos * plan.frames), min, max);
      if (!k) tr.start = index;
      tr.steps = (k ? index : end) - tr.start;
      for (const id of row.ids) {
        plan.tracks[id].start = tr.start;
        plan.tracks[id].steps = tr.steps;
      }
      pos = index / plan.frames;
    } else {
      const keys = copy.tracks[row.group].keys;
      const low = k ? Math.floor(keys[k - 1].t * (count - 1)) + 1 : 0;
      const high =
        k + 1 < keys.length
          ? Math.ceil(keys[k + 1].t * (count - 1)) - 1
          : count - 1;
      if (low > high) return;
      pos = clamp(Math.round(pos * (count - 1)), low, high) / (count - 1);
      keys[k].t = pos;
    }
    key.style.left = pos * 100 + "%";
    preview(copy);
    jump(Math.round(pos * (count - 1)));
    if (commit) {
      preview(null);
      change(() => Object.assign(s, copy));
    }
  }
  root.onpointermove = (e) => move(e, false);
  root.onpointerup = (e) => {
    move(e, true);
    drag = null;
  };
  root.onpointercancel = () => {
    drag = null;
    preview(null);
    update();
  };
  function curve(tr, i) {
    const box = $("curveBox");
    if (!box || !tr || tr.keys.length < 2) return;
    const keys = tr.keys;
    box.innerHTML = `<div class="curveHead"><b>速度曲线</b><small>${i + 1} → ${i + 2}</small></div>
  <svg id="bezier" viewBox="0 0 240 124" aria-label="区间进度曲线"><path d="M12 10H228M12 62H228M12 114H228M120 10V114" stroke="var(--stroke)"/>
  <path id="handles" stroke="#82898e"/><path id="spline" stroke="var(--key)" stroke-width="2.5"/>
  <circle data-h="0" cx="84" r="6"/><circle data-h="1" cx="156" r="6"/></svg>
  <div class="poseBtns"><button>线性</button><button>缓入</button><button>缓出</button><button>平滑</button></div>`;
    const svg = $("bezier");
    function paint([a, b]) {
      const y = 114 - a * 104,
        z = 114 - b * 104;
      $("handles").setAttribute("d", `M12 114L84 ${y}M156 ${z}L228 10`);
      $("spline").setAttribute("d", `M12 114C84 ${y} 156 ${z} 228 10`);
      svg
        .querySelectorAll("circle")
        .forEach((c, j) => c.setAttribute("cy", j ? z : y));
    }
    paint(keys[i].ease);
    const save = (values) => {
      if (editable(tr, locked())) change(() => (keys[i].ease = values));
    };
    box.querySelectorAll("button").forEach(
      (b, j) =>
        (b.onclick = () =>
          save(
            [
              [1 / 3, 2 / 3],
              [0, 1 / 3],
              [2 / 3, 1],
              [0, 1],
            ][j],
          )),
    );
    let h = 0;
    svg.onpointerdown = (e) => {
      if (!e.target.matches("circle") || !editable(tr, locked())) return;
      pause();
      h = +e.target.dataset.h;
      curveDrag = true;
      svg.setPointerCapture(e.pointerId);
    };
    function adjust(e, commit) {
      if (!curveDrag) return;
      const y = new DOMPoint(e.clientX, e.clientY).matrixTransform(
        svg.getScreenCTM().inverse(),
      ).y;
      const values = keys[i].ease.slice();
      values[h] = clamp((114 - y) / 104, 0, 1);
      paint(values);
      if (commit) {
        curveDrag = false;
        preview(null);
        save(values);
      } else {
        const s = ctx().s,
          copy = structuredClone(s);
        copy.tracks[s.tracks.indexOf(tr)].keys[i].ease = values;
        preview(copy);
      }
    }
    svg.onpointermove = (e) => adjust(e, false);
    svg.onpointerup = (e) => adjust(e, true);
    svg.onpointercancel = () => {
      curveDrag = false;
      preview(null);
      paint(keys[i].ease);
    };
  }
  function sync() {
    if (!$("trackCursor")) return;
    const { f, count } = ctx();
    $("frameNumber").textContent = `${f + 1} / ${count} 帧`;
    $("trackCursor").style.left =
      `calc(var(--nameW) + (100% - var(--nameW) - 24px)*${tick()})`;
    if (focus && !curveDrag && !drag) {
      const n = focus.keys.findLastIndex((k) => k.t <= tick() + 1e-7);
      const i = clamp(n, 0, focus.keys.length - 2);
      if (i !== segment) {
        segment = i;
        curve(focus, i);
      }
    }
  }
  return { update, sync };
}
