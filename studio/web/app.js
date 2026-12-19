import { assemblySlots } from "./motion.js";
import { workspace } from "./workspace.js";
import { assemblyDialog } from "./assembly.js";
import { icons } from "./icons.js";
import { makeView } from "./view.js";
const $ = (id) => document.getElementById(id);
const html = (t = "") =>
  String(t)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const icon = (n) =>
  `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${icons[n] || icons.Box}</svg>`;
document
  .querySelectorAll("[data-i]")
  .forEach((n) => (n.outerHTML = icon(n.dataset.i)));
const token = document.querySelector("meta[name=studio]").content;
const copy = (x) => structuredClone(x);
const limit = (x, min, max) => Math.min(max, Math.max(min, x));
const pad = (n) => String(n).padStart(2, "0");
const uid = () => crypto.randomUUID().replaceAll("-", "");
const selection = (a, b) => (a === b ? "selected" : "");
const active = (a, b) => (a === b ? "active" : "");
const btn = (name, txt, action, klass = "") =>
  `<button class="${klass}" data-action="${action}">${name ? icon(name) : ""}${txt}</button>`;
const opts = (data, key) =>
  Object.entries(data)
    .map(
      ([id, title]) =>
        `<option value="${html(id)}" ${selection(String(key), id)}>${html(title)}</option>`,
    )
    .join("");
const json = JSON.stringify;
let notice;
function toast(s) {
  if ($("modal").open) {
    $("message")?.remove();
    const p = document.createElement("p");
    p.id = "message";
    p.textContent = s;
    p.style = "color:#ffbd83;padding:14px 0 0";
    $("dialogBody").append(p);
    return;
  }
  $("toast").textContent = s;
  $("toast").hidden = false;
  clearTimeout(notice);
  notice = setTimeout(() => ($("toast").hidden = true), 3800);
}
async function api(path, data) {
  const r = await fetch(
    "/api/" + path,
    data === undefined
      ? {}
      : {
          method: "POST",
          headers: {
            "X-Studio": token,
            "Content-Type":
              data instanceof File
                ? "application/octet-stream"
                : "application/json",
          },
          body: data instanceof File ? data : json(data),
        },
  );
  const value = await r.json();
  if (!r.ok) throw Error(value.error || r.statusText);
  return value;
}
window.addEventListener("unhandledrejection", (e) =>
  toast(e.reason.message || "本地服务连接失败"),
);
const movie = $("movie"),
  modal = $("modal");
const original = await (await fetch("/sample.json")).json();
const styles = {
  atelier: "暖光斜影",
  nocturne: "暗场轮廓",
  competition: "竞赛白棚",
  classic: "经典柔光",
  industrial: "工业硬光",
  nordic: "北欧暖光",
  tech: "科技冷光",
};
const colors = {
  atelier: "#dfac77",
  nocturne: "#45382f",
  classic: "#cbcdd1",
  industrial: "#5a7081",
  tech: "#2e4665",
  competition: "#f6f2e7",
  nordic: "#e4d7bb",
};
const types = {
  oak: "白橡木",
  walnut: "胡桃木",
  linen: "亚麻",
  knit: "编织",
  leather: "皮革",
  ceramic: "陶瓷",
  bronze: "青铜",
  aluminum: "铝合金",
  anodized: "阳极氧化",
  matte: "哑光",
};
const finishes = [
  "#cf9e69",
  "#71472d",
  "#91a399",
  "#a89379",
  "#9e4b2c",
  "#e8e0cb",
  "#b68c58",
  "#c4cbd1",
  "#354348",
  "#383e46",
];
const history = [],
  future = [];
let project = copy(original),
  id = "",
  index = 0,
  time = 1.5,
  mode = "video",
  lib = "shots",
  tab = "camera",
  end = 0,
  part = null,
  view = null,
  loaded = "",
  loading = "",
  error = "",
  thumbs = {},
  parts = [],
  loop = false,
  playing = false,
  lastFrame,
  raf,
  zoom = 1,
  dragId = null,
  saveTimer,
  saving = Promise.resolve(),
  revision = 0,
  dialog = "",
  renderJobs = [],
  backup = {},
  renderKey = "",
  renderUrl = "";
const shot = () => project.shots[index];
const duration = (s) => Math.round(s.seconds * project.fps) / project.fps;
const total = () => project.shots.reduce((n, s) => n + duration(s), 0);
const start = (n = index) =>
  project.shots.slice(0, n).reduce((v, s) => v + duration(s), 0);
const local = () =>
  limit(
    (time - start()) /
      Math.max(1 / project.fps, duration(shot()) - 1 / project.fps),
    0,
    1,
  );
const frame = () =>
  limit(
    1 + Math.floor((time - start()) * project.fps + 0.0001),
    1,
    Math.round(duration(shot()) * project.fps),
  );
const fitKey = (p) =>
  json({ ...p, name: "", shots: p.shots.map((s) => ({ ...s, name: "" })) });
const sample = () => fitKey(project) === fitKey(original);
const videoURL = () =>
  renderKey === fitKey(project) ? renderUrl : sample() ? "/orris.mp4" : "";
function stamp(t) {
  const frames = Math.floor(t * project.fps + 0.0001);
  return [
    pad(Math.floor(frames / project.fps / 60)),
    pad(Math.floor(frames / project.fps) % 60),
    pad(frames % project.fps),
  ].join(":");
}
function setSaved(msg) {
  $("saved").innerHTML = icon("CheckCheck") + html(msg);
}
function persist(immediate = false) {
  clearTimeout(saveTimer);
  const r = ++revision,
    snap = copy(project),
    key = id;
  setSaved("保存中…");
  const go = () => {
    saveTimer = null;
    saving = saving
      .catch(() => {})
      .then(async () => {
        const value = await api("save", { id: key, project: snap });
        if (r === revision) {
          id = value.id;
          setSaved("已保存");
          localStorage.setItem("d2v", id);
        }
      })
      .catch((err) => {
        if (r === revision) {
          setSaved("未保存");
          toast(err.message);
        }
      });
    return saving;
  };
  if (immediate) return go();
  saveTimer = setTimeout(go, 480);
}
function snapshot() {
  return { project: copy(project), index, time };
}
function remember() {
  history.push(snapshot());
  if (history.length > 50) history.shift();
  future.length = 0;
  updateHistory();
}
function updateHistory() {
  $("undo").disabled = !history.length;
  $("redo").disabled = !future.length;
}
function restore(source, dest) {
  if (!source.length) return;
  pause();
  dest.push(snapshot());
  ({ project, index, time } = source.pop());
  view?.reset();
  part = null;
  view?.highlight(null);
  persist();
  scheduleThumb();
  refresh();
  switchMode(!editor.active() && videoURL() ? "video" : "mesh");
}
function change(fn, mesh = true) {
  pause();
  remember();
  fn();
  time = limit(time, start(), start() + duration(shot()) - 1 / project.fps);
  persist();
  refresh();
  if (mesh && !videoURL()) switchMode("mesh");
  scheduleThumb();
}
$("undo").onclick = () => restore(history, future);
$("redo").onclick = () => restore(future, history);
function boot(p, key, initial = false) {
  editor.reset();
  pause();
  project = copy(p);
  id = key || uid();
  index = 0;
  time = sample() ? 1.5 : 0;
  part = null;
  history.length = future.length = 0;
  thumbs = {};
  thumbSignatures = {};
  backup = Object.fromEntries(p.shots.map((s) => [s.id, copy(s)]));
  lib = "shots";
  tab = "camera";
  end = 0;
  view?.reset();
  view?.highlight(null);
  if (loaded !== p.model) {
    parts = [];
    rhinoReport = null;
    loaded = "";
    error = "";
  }
  const existing = renderJobs.find(
    (x) =>
      x.state === "done" &&
      x.mode === "film" &&
      x.id === localStorage.getItem("film:" + id),
  );
  if (existing && localStorage.getItem("match:" + id) === fitKey(project)) {
    renderKey = fitKey(project);
    renderUrl = "/api/output/" + existing.id + "/result";
  }
  localStorage.setItem("d2v", id);
  if (!key && !initial) persist(true);
  else setSaved(key ? "已保存" : "示例工程");
  mode = videoURL() ? "video" : "mesh";
  refresh();
  switchMode(mode);
  loadMesh();
}
function paintRange(el) {
  el.style.setProperty(
    "--val",
    ((Number(el.value) - Number(el.min)) / (Number(el.max) - Number(el.min))) *
      100 +
      "%",
  );
}
function refresh() {
  editor.update();
  $("name").textContent = project.name;
  $("format").textContent = project.size.join(" × ");
  $("fps").textContent = project.fps + " FPS";
  $("total").textContent = stamp(total());
  $("remove").disabled = project.shots.length === 1;
  updateHistory();
  library();
  inspector();
  timeline();
  resize();
  sync();
}
function resize() {
  const r = $("stage").getBoundingClientRect(),
    a = project.size[0] / project.size[1];
  const w = Math.min(r.width - 34, (r.height - 4) * a);
  $("screen").style.width = w + "px";
  $("screen").style.height = w / a + "px";
  renderMesh();
}
new ResizeObserver(() => {
  resize();
  timeline();
}).observe($("stage"));
function renderMesh() {
  if (!view || loaded !== project.model || mode !== "mesh") return;
  const count = Math.round(duration(shot()) * project.fps);
  const s = editor.live(shot());
  if (s.assembly?.version === 2) {
    // Camera keys span the first and last frame. Motion ticks measure
    // elapsed time so the same instant aligns at 24, 30 and 60 fps.
    const elapsed = playing ? (time - start()) * project.fps : frame() - 1;
    view.render(
      project,
      s,
      limit(elapsed / (count - 1), 0, 1),
      false,
      elapsed / count,
      playing,
    );
  } else {
    const t =
      s.assembly || (s.tracks && !playing)
        ? (frame() - 1) / (count - 1)
        : local();
    view.render(project, s, t, false, t, playing);
  }
  editor.sync();
}
function busy() {
  $("busy").hidden = mode === "video" || loaded === project.model;
  $("busy").textContent = error || "正在载入三维模型…";
}
async function loadMesh() {
  const key = project.model;
  if (loaded === key || loading === key) return;
  loading = key;
  error = "";
  busy();
  try {
    const data = await api("preview", { key });
    if (project.model !== key) return;
    parts = data.parts.map((p) => p.object);
    rhinoReport = Array.isArray(data.errors)
      ? {
          usable: data.parts.length,
          generated: data.generated || 0,
          instances: data.instances || 0,
          skipped: data.skipped?.length || 0,
          errors: data.errors,
          quality: data.quality || "embedded",
          repair: data.repair_error || "",
        }
      : null;
    if (rhinoReport?.errors.length)
      toast("此项目为部分导入 · 请在模型面板查看诊断");
    else if (data.preview_reduced)
      toast("已启用轻量预览 · 正式渲染保留完整网格");
    modelHeight = (data.dimensions[2] * 2) / Math.max(...data.dimensions);
    if (!view)
      view = makeView(
        $("canvas"),
        (name, event, point) => {
          if (editor.active()) return editor.pick(name, event, point);
          part = name;
          view.highlight(name);
          if (name) {
            tab = "material";
            lib = "models";
          }
          library();
          inspector();
        },
        (moved) => {
          if (moved) pause();
          renderMesh();
          if (moved) $("viewTools").hidden = false;
        },
        (names, e) => editor.box(names, e),
      );
    await view.load(key);
    if (project.model !== key) return;
    loaded = key;
    editor.inventory(data);
    if (!editor.active()) view.highlight(part);
    renderMesh();
    scheduleThumb();
    if (lib === "models") library();
    if (
      tab === "material" ||
      (tab === "camera" && !ins.contains(document.activeElement))
    )
      inspector();
  } catch (e) {
    if (project.model === key) {
      error = "三维预览不可用。" + e.message;
      console.error(e);
    }
  } finally {
    if (loading === key) loading = "";
    busy();
  }
}
function switchMode(next) {
  if (next === "video" && !videoURL()) return exportDialog("board");
  pause();
  if (next === "video" && editor.active()) editor.toggle(false);
  mode = next;
  $("canvas").hidden = mode !== "mesh";
  movie.hidden = mode !== "video";
  $("viewTools").hidden = true;
  for (const b of $("modes").children)
    b.classList.toggle("active", b.dataset.mode === mode);
  if (mode === "video") {
    const src = videoURL();
    if (movie.getAttribute("src") !== src) movie.src = src;
    movie.currentTime = time;
    view?.reset();
  } else {
    loadMesh();
    renderMesh();
    scheduleThumb();
  }
  $("footerNote").textContent = editor.active()
    ? "右键旋转 · 中键平移 · Ctrl 加选 · Tab 收起侧栏"
    : mode === "mesh"
      ? "拖拽环绕 · 滚轮缩放 · 点选零件  /  材质与光照为近似预览"
      : "本地项目  /  " +
        (videoURL() === "/orris.mp4" ? "示例实渲" : "渲染成片");
  busy();
  sync();
}
$("modes").onclick = (e) => {
  const b = e.target.closest("button");
  if (!b) return;
  if (b.dataset.mode === "video" && !videoURL()) {
    exportDialog("film");
    return;
  }
  switchMode(b.dataset.mode);
};
movie.onerror = () => {
  toast("无法播放预览，已切换到三维视图");
  switchMode("mesh");
};
$("fit").onclick = () => {
  view.reset();
  $("viewTools").hidden = true;
  renderMesh();
};
$("apply").onclick = () => {
  const pose = view.orbit();
  if (!pose) return;
  change(() => {
    for (const k of ["yaw", "pitch", "width"])
      shot()[k][end] = Number(pose[k].toFixed(2));
    if (pose.target) shot().target = pose.target.slice();
    time = start() + (end ? duration(shot()) - 1 / project.fps : 0);
    view.reset();
  });
  $("viewTools").hidden = true;
  toast("已写入" + (end ? "结束" : "起始") + "关键帧");
};
$("fullscreen").onclick = async () => {
  if (document.fullscreenElement) await document.exitFullscreen();
  else
    await (
      editor.active() ? document.documentElement : $("center")
    ).requestFullscreen();
};
document.onfullscreenchange = () =>
  ($("fullscreen").innerHTML = icon(
    document.fullscreenElement ? "Minimize" : "Maximize",
  ));
function sync() {
  $("cursor").style.left = (time / total()) * 100 + "%";
  $("now").textContent = stamp(time);
  $("play").innerHTML = icon(playing ? "Pause" : "Play");
  if (
    mode === "video" &&
    !playing &&
    movie.src &&
    Math.abs(movie.currentTime - time) > 0.003
  )
    movie.currentTime = time;
  if (playing && zoom > 1) {
    const x = $("cursor").offsetLeft,
      r = $("scroll");
    if (x > r.scrollLeft + r.clientWidth - 4 || x < r.scrollLeft)
      r.scrollLeft = Math.max(0, x - r.clientWidth * 0.2);
  }
  renderMesh();
}
function seek(t) {
  time = limit(t, 0, total() - 1 / project.fps);
  let ix = project.shots.findIndex(
    (s, n) => time < start(n) + duration(s) - 0.0001,
  );
  if (ix === -1) ix = project.shots.length - 1;
  if (index !== ix) {
    index = ix;
    editor.update();
    end = 0;
    view?.reset();
    $("viewTools").hidden = true;
    scheduleThumb();
    document
      .querySelectorAll("[data-shot]")
      .forEach((el) =>
        el.classList.toggle("selected", Number(el.dataset.shot) === index),
      );
    inspector();
  }
  sync();
}
function pick(n, seekTo = 0) {
  pause();
  view?.reset();
  $("viewTools").hidden = true;
  end = 0;
  seek(start(limit(n, 0, project.shots.length - 1)) + seekTo);
  inspector();
}
function pause() {
  const redraw = playing && mode === "mesh";
  playing = false;
  movie.pause();
  cancelAnimationFrame(raf);
  $("play").innerHTML = icon("Play");
  if (redraw) renderMesh();
}
function tick(now) {
  if (!playing) return;
  const next =
    mode === "video"
      ? movie.currentTime
      : time + Math.min(0.15, (now - lastFrame) / 1000);
  lastFrame = now;
  if (next >= total() - 0.0001 || (mode === "video" && movie.ended)) {
    if (!loop) {
      pause();
      seek(total());
      return;
    }
    movie.currentTime = 0;
    seek(0);
    if (mode === "video") movie.play();
  } else seek(next);
  raf = requestAnimationFrame(tick);
}
async function play() {
  if (playing) {
    pause();
    if (shot().assembly?.version === 2 && mode === "mesh")
      seek(start() + (frame() - 1) / project.fps);
    return;
  }
  if (time >= total() - 1 / project.fps - 0.001) seek(0);
  if (mode === "video") {
    movie.currentTime = time;
    await movie.play();
  }
  view?.reset();
  $("viewTools").hidden = true;
  playing = true;
  lastFrame = performance.now();
  raf = requestAnimationFrame(tick);
}
$("play").onclick = play;
movie.onclick = play;
$("prev").onclick = () => pick(index - 1);
$("next").onclick = () => pick(index + 1);
$("loop").onclick = () => {
  loop = !loop;
  $("loop").classList.toggle("active", loop);
};
let strip = new Image();
const swatches = [];
strip.onload = () => {
  const c = document.createElement("canvas");
  c.width = 208;
  c.height = 117;
  for (let n = 0; n < 28; n++) {
    c.getContext("2d").drawImage(strip, n * 208, 0, 208, 117, 0, 0, 208, 117);
    swatches.push(c.toDataURL("image/jpeg", 0.92));
  }
  library();
  timeline();
};
strip.src = "/strip.jpg";
const sourceIndex = {
  form: [0, 8],
  dial: [8, 5],
  thread: [13, 5],
  strap: [18, 5],
  light: [23, 5],
};
function thumb(s, t = 0.5) {
  const pair = sourceIndex[s.id];
  const src =
    (!sample() && thumbs[s.id]) ||
    (project.model === "orris" && pair
      ? swatches[pair[0] + Math.min(pair[1] - 1, Math.floor(t * pair[1]))]
      : null);
  return src ? `<img draggable="false" alt="" src="${src}">` : icon("Box");
}
function library() {
  for (const btn of $("leftTabs").children)
    btn.classList.toggle("active", btn.dataset.lib === lib);
  const box = $("libBody"),
    old = box.scrollTop;
  if (lib === "shots") {
    box.innerHTML =
      `<div class="labelrow">镜头列表 <em>${pad(project.shots.length)}</em><span class="grow"></span><button data-action="add" title="添加镜头">${icon("Plus")}</button></div>` +
      project.shots
        .map(
          (s, n) =>
            `<div class="shot ${index === n ? "selected" : ""}" role="button" tabindex="0" draggable="true" data-shot="${n}"><div class="thumb">${thumb(s)}<small>${pad(n + 1)}</small></div><div class="info"><b class="ellipsis">${html(s.name)}</b><small>${duration(s).toFixed(1)} s</small></div>${icon("GripVertical").replace("<svg", '<svg class="drag"')}</div>`,
        )
        .join("");
  } else {
    box.innerHTML = `<div class="labelrow">内置模型</div>${[
      ["orris", "Orris 便携音箱"],
      ["demo", "Dial 桌面旋钮"],
    ]
      .map(([key, title]) =>
        btn(
          "Box",
          title,
          "switch:" + key,
          "modelButton border " + selection(key, project.model),
        ),
      )
      .join("")}
    ${rhinoReport ? '<button class="modelButton border" id="rhinoDiagnostics">3DM 导入报告 · ' + rhinoReport.usable + " 件" + (rhinoReport.errors.length ? " · 缺失 " + rhinoReport.errors.length : "") + "</button>" : ""}
    <div class="labelrow">当前模型零件 <em>${parts.length}</em></div><input id="search" placeholder="搜索零件名称">
    <div id="parts"></div>`;
    if ($("rhinoDiagnostics"))
      $("rhinoDiagnostics").onclick = () => diagnosis(rhinoReport);
    $("search").oninput = () => listParts($("search").value);
    listParts("");
  }
  box.scrollTop = old;
}
function listParts(term) {
  $("parts").innerHTML = parts.length
    ? parts
        .filter((n) => n.toLowerCase().includes(term.toLowerCase()))
        .map(
          (n) =>
            `<button class="part ${selection(part, n)}" data-part="${html(n)}">${icon("Box")}<span class="ellipsis">${html(n)}</span></button>`,
        )
        .join("")
    : `<p class="empty">${html(error || "正在读取模型…")}</p>`;
}
$("leftTabs").onclick = (e) => {
  let b = e.target.closest("button");
  if (b) {
    lib = b.dataset.lib;
    library();
  }
};
function timeline() {
  const width = $("scroll").clientWidth * zoom;
  $("rail").style.width = zoom * 100 + "%";
  let step =
    [0.25, 0.5, 1, 2, 5, 10, 20, 30, 60, 120, 300, 600, 1200, 3600].find(
      (v) => (v / total()) * width >= 52,
    ) || 3600;
  let ticks = "";
  for (let j = 0; (j * step) / 4 < total() - 0.001; j++) {
    const n = (j * step) / 4;
    ticks += `<span style="left:${(100 * n) / total()}%" class="${j % 4 ? "minor" : ""}">${j % 4 ? "" : n + "s"}</span>`;
  }
  $("ruler").innerHTML = ticks;
  $("clips").innerHTML = project.shots
    .map((s, n) => {
      const count = limit(
        Math.round(((duration(s) / total()) * width) / 108),
        1,
        14,
      );
      if (s.assembly) {
        const plan = s.assembly;
        return `<div class="clip ${index === n ? "selected" : ""}" draggable="true" data-shot="${n}" style="flex:${duration(s)}">
          <b>${pad(n + 1)}　${html(s.name)}<span>${duration(s).toFixed(1)}s</span></b>
          <div class="beats">${assemblySlots(plan)
            .map((ids, k) => {
              const id = ids[0];
              const tr = plan.tracks[id];
              const label = plan.batches
                ? ids.length + " 组"
                : {
                    foot: "底座",
                    body: "网罩",
                    deck: "顶部控制面板",
                    knob: "旋钮",
                    handle: "提带",
                    Base: "底座",
                    Circuit: "电路板",
                    Body: "上壳",
                    Dial: "旋钮总成",
                    Key: "橙色按键",
                    "Key.001": "黑色按键",
                  }[id] || tr.members[0];
              return `<span title="${html(label)}" style="left:${(100 * tr.start) / plan.frames}%;width:${(100 * (plan.version === 2 ? tr.steps : tr.keys.length)) / plan.frames}%">${pad(k + 1)}　${html(label)}</span>`;
            })
            .join("")}</div></div>`;
      }
      return `<div class="clip ${index === n ? "selected" : ""}" draggable="true" data-shot="${n}" style="flex:${duration(s)}" title="${html(s.name)}"><b>${pad(n + 1)}　${html(s.name)}<span>${duration(s).toFixed(1)}s</span></b><div class="filmstrip">${Array.from({ length: count }, (_, j) => thumb(s, (j + 0.5) / count)).join("")}</div></div>`;
    })
    .join("");
  paintRange($("zoom"));
}
$("zoom").oninput = () => {
  zoom = Number($("zoom").value);
  timeline();
  $("scroll").scrollLeft = Math.max(
    0,
    $("cursor").offsetLeft - $("scroll").clientWidth / 2,
  );
};
for (const [name, v] of [
  ["zoomIn", 0.25],
  ["zoomOut", -0.25],
  ["resetZoom", -4],
])
  $(name).onclick = () => {
    $("zoom").value = zoom + v;
    $("zoom").oninput();
  };
function scrub(e) {
  const rect = $("rail").getBoundingClientRect();
  seek((total() * (e.clientX - rect.left)) / rect.width);
}
$("ruler").onpointerdown = (e) => {
  pause();
  $("ruler").setPointerCapture(e.pointerId);
  scrub(e);
};
$("ruler").onpointermove = (e) => {
  if ($("ruler").hasPointerCapture(e.pointerId)) scrub(e);
};
for (const root of [$("clips"), $("libBody")]) {
  root.onclick = (e) => {
    const s = e.target.closest("[data-shot]"),
      b = e.target.closest("button");
    if (s) {
      if (root.id === "clips") {
        pause();
        scrub(e);
      } else pick(+s.dataset.shot);
    }
    if (b?.dataset.part) {
      if (project.sceneState?.locked?.includes(b.dataset.part))
        return toast("请先在场景编辑中解锁零件");
      part = b.dataset.part;
      tab = "material";
      switchMode("mesh");
      view?.highlight(part);
      library();
      inspector();
    }
    if (b?.dataset.action === "add") add(false);
    if (b?.dataset.action?.startsWith("switch:"))
      newProject(b.dataset.action.slice(7));
  };
  root.ondragstart = (e) => {
    const s = e.target.closest("[data-shot]");
    if (!s) return;
    dragId = +s.dataset.shot;
    e.dataTransfer.setData("text/plain", String(dragId));
    e.dataTransfer.effectAllowed = "move";
  };
  root.ondragover = (e) => {
    if (dragId == null) return;
    e.preventDefault();
    e.target.closest("[data-shot]")?.classList.add("over");
  };
  root.ondragleave = (e) =>
    e.target.closest("[data-shot]")?.classList.remove("over");
  root.ondrop = (e) => {
    const s = e.target.closest("[data-shot]");
    if (!s || dragId == null) return;
    e.preventDefault();
    const n = +s.dataset.shot;
    if (n !== dragId)
      change(() => {
        const [m] = project.shots.splice(dragId, 1);
        project.shots.splice(n, 0, m);
        index = n;
        time = start();
      });
    dragId = null;
  };
}
document.ondragend = () => {
  dragId = null;
  document
    .querySelectorAll(".over")
    .forEach((el) => el.classList.remove("over"));
};
$("libBody").onkeydown = (e) => {
  if (e.key === "Enter" && e.target.dataset.shot) pick(+e.target.dataset.shot);
};
function fresh(n) {
  return {
    id: "take_" + uid().slice(0, 10),
    name: "镜头 " + pad(n),
    seconds: 3,
    yaw: [-25, 28],
    pitch: [24, 36],
    width: [6.6, 5.9],
    lens: [65, 65],
    ease: "smooth",
    style: "competition",
  };
}
function add(clone) {
  if (project.shots.length >= 64) return toast("已达到 64 个镜头");
  change(() => {
    const s = clone
      ? {
          ...copy(shot()),
          id: "take_" + uid().slice(0, 10),
          name: shot().name.slice(0, 72) + " 副本",
        }
      : fresh(project.shots.length + 1);
    project.shots.splice(++index, 0, s);
    end = 0;
    backup[s.id] = copy(s);
    time = start();
    lib = "shots";
    view?.reset();
  });
}
$("copy").onclick = () => add(true);
$("remove").onclick = () => {
  if (project.shots.length > 1)
    change(() => {
      project.shots.splice(index, 1);
      index = Math.min(index, project.shots.length - 1);
      time = start();
    });
};
$("reset").onclick = () =>
  change(() => {
    const initial = backup[shot().id];
    if (initial) project.shots[index] = copy(initial);
    delete thumbs[shot().id];
    view?.reset();
  });

function numeric(k, value, min, max, step, unit = "") {
  return `<div class="numeric"><input type="number" aria-label="${k}" data-number="${k}" min="${min}" max="${max}" step="${step}" value="${value}"><small>${unit}</small></div>`;
}
function param(k, label, value, min, max, step, unit = "") {
  return `<div class="param"><span>${label}</span><input type="range" data-key="${k}" aria-label="${label}" min="${min}" max="${max}" step="${step}" value="${value}">${numeric(k, value, min, max, step, unit)}</div>`;
}
function inspector() {
  const s = shot(),
    box = $("insBody"),
    scroll = box.scrollTop;
  $("shotNumber").textContent = pad(index + 1);
  const buttons = [
    ["camera", "Camera", "相机"],
    ["material", "Palette", "材质"],
    ["light", "Sun", "灯光"],
    ["title", "PenLine", "文字"],
  ];
  let content = `<div class="block"><label class="row"><span>镜头名称</span><input maxlength="50" id="shotName" value="${html(s.name)}"></label><div class="row"><span>时长</span>${numeric("seconds", s.seconds, s.assembly ? ((s.assembly.batches?.length ?? s.assembly.order.length) * 5 + 2) / project.fps : 0.25, s.assembly ? 1500 : 60, 0.25, "s")}</div></div>
 <div id="insTabs" class="tabs">${buttons.map(([k, ic, t]) => btn(ic, t, k, active(tab, k))).join("")}</div>`;
  if (tab === "camera") {
    content += `<div class="block"><div class="seg" id="ends">${btn("", "起始帧", "from", active(end, 0))}${btn("", "结束帧", "to", active(end, 1))}</div>
    ${param("yaw", "水平角", s.yaw[end], -180, 180, 1, "°")}
    ${param("pitch", "俯仰角", s.pitch[end], -90, 90, 1, "°")}
    ${param("width", "视野", s.width[end], 0.08, 40, 0.01)}
    ${s.lens ? param("lens", "焦距", s.lens[end], 12, 180, 1, "mm") : ""}
    ${param("shift", "偏移", s.shift || 0, -0.4, 0.4, 0.005)}
    <label class="row"><span>运镜曲线</span><select id="ease">${opts({ cinematic: "电影缓动", smooth: "平滑", linear: "线性" }, s.ease || "smooth")}</select></label>
    <label class="row"><span>投影</span><select id="projection">${opts({ persp: "透视", ortho: "正交" }, s.lens ? "persp" : "ortho")}</select></label></div>
    <div class="block"><h3>观察点</h3>${["X", "Y", "Z"].map((axis, i) => param("target" + i, axis, s.target?.[i] ?? (i === 2 ? defaultZ() : 0), -5, 5, 0.01)).join("")}</div>`;
  } else if (tab === "light") {
    content += `<div class="block"><h3>摄影棚预设</h3><div class="presets">${Object.entries(
      styles,
    )
      .map(
        ([k, v]) =>
          `<button data-style="${k}" class="${selection(s.style || project.style, k)}"><i class="swatch" style="background:linear-gradient(140deg,white,${colors[k]} 46%,#222)"></i>${v}</button>`,
      )
      .join("")}</div>
   ${param("sweep", "扫光", s.sweep || 0, 0, 1500, 10, "W")}<p class="note">在三维视图中拖动时间轴查看扫光方向。最终阴影和反射请用分镜渲染确认。</p></div>`;
  } else if (tab === "material") {
    if (project.sceneState?.locked?.includes(part)) part = null;
    const spec = project.materials?.[part];
    content += `<div class="block"><h3>零件材质</h3><select id="partList" style="width:100%"><option value="">${parts.length ? "选择零件或点选模型" : "读取模型中…"}</option>${parts.map((n) => `<option value="${html(n)}" ${selection(n, part)}>${html(n)}</option>`).join("")}</select>
    <p class="note" style="margin:10px 0">材质应用到当前产品的全部镜头。</p>
    <div class="presets">${Object.entries(types)
      .map(
        ([k, v], i) =>
          `<button data-material="${k}" ${part ? "" : "disabled"} class="${selection(k, spec?.type)}"><i class="swatch" style="background-color:${finishes[i]}"></i>${v}</button>`,
      )
      .join("")}</div></div>
    ${spec ? `<div class="block"><label class="row">颜色<input id="color" type="color" value="${html(spec.color)}"></label>${param("roughness", "粗糙度", spec.roughness ?? 0.42, 0, 1, 0.01)}${btn("RotateCcw", "恢复原始材质", "clearMaterial", "border")}</div>` : ""}`;
  } else {
    content += `<div class="block"><h3>镜头文字</h3><label class="row">主标题<input id="label" maxlength="25" value="${html(s.label)}" placeholder="产品名称"></label><label class="row">副标题<input id="caption" maxlength="44" value="${html(s.caption)}" placeholder="简短描述"></label>
   <label class="row">文字颜色<select id="ink">${opts({ dark: "深色", light: "浅色" }, s.ink || "dark")}</select></label>
   <button data-action="clean" class="border">${icon(s.clean ? "Eye" : "EyeOff")}${s.clean ? "显示文字" : "隐藏文字"}</button>
   <p class="note" style="margin-top:14px">三维视图仅展示模型。文字排版可在分镜预览、海报和成片中查看。</p></div>`;
  }
  content += `<div class="block"><button data-action="board" class="border" style="width:100%">${icon("Images")}渲染分镜预览</button></div>`;
  box.innerHTML = content;
  box.scrollTop = scroll;
  box.querySelectorAll("[type=range]").forEach(paintRange);
}
let modelHeight = 0.8;
let rhinoReport = null;
const defaultZ = () => Number(modelHeight.toFixed(2));
const ins = $("insBody");
ins.onclick = (e) => {
  const b = e.target.closest("button");
  if (!b || b.disabled) return;
  const act = b.dataset.action;
  if (b.closest("#insTabs")) {
    tab = act;
    inspector();
    if (tab === "material" || tab === "light") switchMode("mesh");
    if (tab !== "material") view?.highlight(null);
    else view?.highlight(part);
    return;
  }
  if (act === "from" || act === "to") {
    pause();
    end = act === "to" ? 1 : 0;
    view?.reset();
    $("viewTools").hidden = true;
    seek(start() + (end ? duration(shot()) - 1 / project.fps : 0));
    inspector();
    return;
  }
  if (act === "clean") change(() => (shot().clean = !shot().clean));
  if (act === "board") exportDialog("board");
  if (b.dataset.style) change(() => (shot().style = b.dataset.style));
  if (b.dataset.material && part)
    change(() => {
      project.materials ??= {};
      const type = b.dataset.material;
      project.materials[part] = {
        type,
        color: finishes[Object.keys(types).indexOf(type)],
        roughness:
          {
            knit: 0.73,
            linen: 0.83,
            bronze: 0.29,
            aluminum: 0.27,
            leather: 0.48,
            anodized: 0.35,
            ceramic: 0.26,
          }[type] ?? 0.42,
      };
    });
  if (act === "clearMaterial" && part)
    change(() => delete project.materials[part]);
};
function setValue(k, x) {
  const s = shot();
  if (k === "roughness") project.materials[part].roughness = x;
  else if (k.startsWith("target")) {
    s.target ??= [0, 0, defaultZ()];
    s.target[Number(k.at(-1))] = x;
  } else if (["yaw", "pitch", "width", "lens"].includes(k)) {
    s[k][end] = x;
    time = start() + (end ? duration(s) - 1 / project.fps : 0);
  } else s[k] = x;
}
let sliding = false;
ins.oninput = (e) => {
  const input = e.target;
  if (input.dataset.key) {
    if (!sliding) {
      pause();
      remember();
      sliding = true;
      view?.reset();
      $("viewTools").hidden = true;
    }
    paintRange(input);
    const k = input.dataset.key;
    ins.querySelector('[data-number="' + k + '"]').value = input.value;
    setValue(k, Number(input.value));
    if (mode !== "mesh") switchMode("mesh");
    sync();
  }
};
ins.onchange = (e) => {
  const input = e.target,
    k = input.dataset.number;
  if (input.dataset.key) {
    sliding = false;
    persist();
    scheduleThumb();
    return;
  }
  if (k) {
    let x = limit(Number(input.value), +input.min, +input.max);
    if (!input.value || !isFinite(x)) {
      inspector();
      return;
    }
    change(() => {
      view?.reset();
      setValue(k, x);
    });
  }
  if (input.id === "partList") {
    part = input.value || null;
    if (project.sceneState?.locked?.includes(part)) {
      toast("请先在场景编辑中解锁零件");
      part = null;
    }
    view?.highlight(part);
    inspector();
    library();
    return;
  }
  if (input.id === "color" && part)
    change(() => (project.materials[part].color = input.value));
  if (input.id === "shotName") {
    if (input.value.trim())
      change(() => (shot().name = input.value.trim()), false);
    else inspector();
  }
  if (["label", "caption", "ink", "ease"].includes(input.id))
    change(() => (shot()[input.id] = input.value));
  if (input.id === "projection")
    change(() => {
      if (input.value === "ortho") {
        delete shot().lens;
        delete shot().rack;
        delete shot().fstop;
      } else shot().lens = [65, 65];
    });
};
let thumbTimer,
  thumbSignatures = {};
function scheduleThumb() {
  clearTimeout(thumbTimer);
  if (sample()) {
    thumbs = {};
    thumbSignatures = {};
    return;
  }
  function capture() {
    if (!view || loaded !== project.model || mode !== "mesh" || sample())
      return;
    if (playing || view.orbit() || sliding || dragId != null) {
      thumbTimer = setTimeout(capture, 600);
      return;
    }
    const key = (s) =>
      json([
        project.model,
        project.style,
        project.materials,
        project.sceneState?.hidden,
        s,
      ]);
    const pending = [shot(), ...project.shots].find(
      (s) => thumbSignatures[s.id] !== key(s),
    );
    if (!pending) return;
    thumbs[pending.id] = view.thumb(project, pending);
    thumbSignatures[pending.id] = key(pending);
    renderMesh();
    for (const el of document.querySelectorAll("[data-shot]")) {
      if (
        project.shots[+el.dataset.shot]?.id !== pending.id ||
        el.querySelector(".beats")
      )
        continue;
      const target =
        el.querySelector(".filmstrip") || el.querySelector(".thumb");
      const number = target.querySelector("small")?.outerHTML || "";
      const count = target.classList.contains("filmstrip")
        ? Math.max(1, target.children.length)
        : 1;
      target.innerHTML = thumb(pending).repeat(count) + number;
    }
    thumbTimer = setTimeout(capture, 180);
  }
  thumbTimer = setTimeout(capture, 260);
}
function openDialog(kind, title, body, wide = false) {
  pause();
  dialog = kind;
  $("dialogTitle").textContent = title;
  modal.classList.toggle("wide", wide);
  $("dialogBody").innerHTML = body;
  if (!modal.open) modal.showModal();
}
$("close").onclick = () => modal.close();
modal.onclick = (e) => {
  if (e.target === modal) modal.close();
};
modal.onclose = () => (dialog = "");
const endBtns = (label, action) =>
  `<div class="dialogActions">${btn("", "取消", "close", "border")}${btn("", label, action, "primary")}</div>`;
async function projectMenu() {
  await persist(true);
  const info = await api("status");
  openDialog(
    "project",
    "项目管理",
    `<label class="row">项目名称<input maxlength="70" id="rename" value="${html(project.name)}"></label>
 <div class="inline wrap">${btn("Plus", "新建项目", "new", "border") + btn("Copy", "另存副本", "cloneProject", "border") + btn("Save", "保存", "rename", "border")}</div>
 <div class="inline wrap" style="margin:14px 0 20px">${btn("FileDown", "下载工程 JSON", "down", "border") + btn("FileUp", "打开工程或模型", "up", "border")}</div>
 <h3 style="margin-bottom:10px">本机项目</h3>
 ${info.projects.map((item) => `<div class="dlgitem"><div class="row"><b class="ellipsis">${html(item.name)}</b>${item.id === id ? "<em>当前</em>" : btn("FolderOpen", "打开", "open:" + item.id)}</div><small>${new Date(item.time * 1000).toLocaleString()}</small></div>`).join("")}
 <p class="note" style="overflow-wrap:anywhere">本机目录 · ${html(info.location)}<br>导入模型保存在本机，工程 JSON 通过编号引用它。换电脑后需先导入同一模型。</p><div class="dialogActions"><button class="border" data-action="quit">退出本地工作台</button></div>`,
  );
}
$("project").onclick = projectMenu;
$("assembly").onclick = () => {
  if (project.sceneState?.locked?.length)
    return toast("开始自动装配前请先解锁零件");
  return assemblyDialog({
    api,
    openDialog,
    endBtns,
    project,
    html,
    icon,
    toast,
    selected: shot(),
    append: editor.active(),
    apply(shots, target) {
      change(() => {
        project.shots = shots;
        index = target;
        time = start();
        lib = "shots";
        tab = "camera";
        end = 0;
        part = null;
        view?.reset();
        view?.highlight(null);
        thumbs = {};
        thumbSignatures = {};
        for (const s of shots) backup[s.id] = copy(s);
      });
      persist(true);
      const batches = shots[target].assembly.batches;
      toast(
        batches
          ? "快速装配已生成 · " + batches.length + " 批同步落位"
          : "自组装已生成，可拖动时间轴检查落位",
      );
    },
  });
};
$("direct").onclick = () =>
  openDialog(
    "direct",
    "自动分镜",
    `<label class="row">产品标题<input maxlength="32" id="planTitle" value="${html(project.name.slice(0, 32))}"></label>
<label class="row">目标时长<select id="planDuration"><option value="15">15 秒</option><option value="30" selected>30 秒</option><option value="60">60 秒</option><option value="90">90 秒</option><option value="180">180 秒</option></select></label>
<label class="row">优先特写<select id="planPart"><option value="">自动选择</option>${parts.map((n) => `<option value="${html(n)}">${html(n)}</option>`).join("")}</select></label>
<p class="note">按当前模型的零件和尺寸编排全景、特写和收尾，替换时间轴。可以撤销。请检查构图后再渲染。</p>${endBtns("生成镜头", "direct")}`,
  );
function makeProject(key, name) {
  const s = fresh(1);
  s.name = "产品全景";
  return {
    model: key,
    name,
    style: "competition",
    size: [1920, 1080],
    fps: 24,
    samples: 16,
    brand: { series: "DESIGN STUDIES", mark: "arch" },
    shots: [s],
  };
}
async function newProject(key, name) {
  await persist(true);
  const p =
    key === "orris"
      ? copy(original)
      : makeProject(key, name || "Dial 桌面旋钮");
  if (modal.open) modal.close();
  boot(p, null);
}
const meshLabels = {
  fast: "轻量",
  standard: "标准",
  fine: "精细",
  embedded: "只读已有网格",
};
function diagnosis(report, file = null, quality = "standard") {
  const failed = report.errors.length;
  const retry = file && report.usable > 0;
  const hint =
    report.repair ||
    (failed
      ? "请在 Rhino 中检查下列对象。可切换到着色模式，执行 _RefreshShade 后另存副本，关闭最小化保存。"
      : "");
  openDialog(
    "diagnostics",
    file ? "3DM 未完整导入" : "3DM 导入报告",
    `<p class="note">可用 ${report.usable} 件 · 补网格 ${report.generated} 件 · 块实例 ${report.instances} 个</p>
    <p class="note">补网格模式 · ${html(meshLabels[report.quality])}　跳过隐藏、定义或参考对象 ${report.skipped} 件</p>
    ${
      failed
        ? `<p style="color:#ffbd83">缺失 ${failed} 件 · ${html(hint)}</p>
    <div style="max-height:190px;overflow:auto">${report.errors
      .slice(0, 80)
      .map(
        ([name, reason]) =>
          `<div class="row"><span class="ellipsis">${html(name)}</span><small>${html(reason === "Missing render mesh" ? "缺少渲染网格" : reason)}</small></div>`,
      )
      .join("")}</div>
    ${failed > 80 ? '<p class="note">仅列出前 80 件，下载报告查看全部。</p>' : ""}`
        : ""
    }
    <div class="dialogActions"><button class="border" id="saveReport">下载诊断 JSON</button>
    ${file ? '<button id="retryImport">重新选择</button>' : ""}
    ${retry ? `<button class="primary" id="partialImport">仅导入可用的 ${report.usable} 件</button>` : ""}</div>`,
  );
  $("saveReport").onclick = () => {
    const a = document.createElement("a");
    a.download = "Rhino-import.json";
    a.href = URL.createObjectURL(
      new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }),
    );
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  };
  if (file) $("retryImport").onclick = importModel;
  if (retry) $("partialImport").onclick = () => upload(file, quality, true);
}
function importModel() {
  openDialog(
    "import",
    "导入三维模型",
    `<p class="note">支持自包含 GLB、无外部材质库的 OBJ、Rhino 3DM。3DM 上限 2 GiB，GLB / OBJ 上限 150 MiB。仅导入可信模型。</p>
      <label class="row">3DM 缺失网格<select id="meshQuality">${opts(meshLabels, "standard")}</select></label>
      <p class="note">优先读取已有网格。可通过本机已授权的 Rhino 8 自动补齐缺失网格，源文件保持不变。</p>
      <button class="border" id="drop" style="width:100%;height:120px;margin:16px 0;border-style:dashed" data-action="choose">${icon("Upload")}选择或拖入模型</button><p class="note">导入会新建项目，当前工程自动保留。模型仅发送到本机服务。</p>`,
  );
  $("drop").ondragover = (e) => e.preventDefault();
  $("drop").ondrop = (e) => {
    e.preventDefault();
    upload(e.dataTransfer.files[0]);
  };
}
$("import").onclick = importModel;
function transmit(file, ext, quality, partial) {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    xhr.open("POST", "/api/import/" + ext);
    xhr.setRequestHeader("X-Studio", token);
    if (ext === "3dm") {
      xhr.setRequestHeader("X-Mesh-Quality", quality);
      if (partial) xhr.setRequestHeader("X-Partial", "yes");
    }
    xhr.responseType = "json";
    xhr.upload.onprogress = (e) => {
      const meter = $("uploadMeter"),
        msg = $("uploadStatus");
      if (!meter || !msg) return;
      const percent = Math.min(100, Math.floor((e.loaded * 100) / file.size));
      meter.value = percent;
      msg.textContent = "正在写入本机缓存 · " + percent + "%";
    };
    xhr.upload.onload = () => {
      const meter = $("uploadMeter"),
        msg = $("uploadStatus");
      if (meter && msg) {
        meter.removeAttribute("value");
        msg.textContent =
          ext === "3dm" && quality !== "embedded"
            ? "正在检查零件、补齐缺失网格并生成预览，首次处理可能需要几分钟…"
            : "正在解析零件并生成预览，大模型需要一些时间…";
      }
    };
    xhr.onload = () =>
      xhr.status === 200 && xhr.response?.key
        ? resolve(xhr.response)
        : reject(
            Object.assign(
              Error(xhr.response?.error || "无法读取模型，请检查本机服务。"),
              { report: xhr.response?.report },
            ),
          );
    xhr.onerror = () => reject(Error("模型传输中断，请检查本机服务并重试。"));
    xhr.send(file);
  });
}
async function upload(
  file,
  quality = $("meshQuality")?.value || "standard",
  partial = false,
) {
  if (!file) return;
  const ext = file.name.split(".").pop().toLowerCase();
  if (!["glb", "obj", "3dm"].includes(ext))
    return toast("请选择 .3dm、.glb 或 .obj 文件");
  const limit = ext === "3dm" ? 2048 : 150;
  if (!file.size || file.size > limit * 1024 ** 2)
    return toast("文件为空或超出 " + limit + " MiB 上限");
  openDialog(
    "loading",
    "正在导入",
    `<p class="note">${html(file.name)} · ${(file.size / 1024 ** 2).toFixed(1)} MiB</p><progress id="uploadMeter" max="100" value="0"></progress><p class="note" id="uploadStatus">正在写入本机缓存…</p>`,
  );
  try {
    const data = await transmit(file, ext, quality, partial);
    if (dialog !== "loading" || !modal.open) return;
    await newProject(data.key, file.name.replace(/\.[^.]+$/, "").slice(0, 70));
    if (data.report) {
      if (data.report.errors.length) diagnosis(data.report);
      else
        toast(
          (data.cached ? "已复用缓存" : "导入完成") +
            " · " +
            data.report.usable +
            " 件 · 补网格 " +
            data.report.generated +
            " 件",
        );
    }
  } catch (err) {
    if (dialog !== "loading" || !modal.open) return;
    if (err.report) return diagnosis(err.report, file, quality);
    importModel();
    toast(err.message);
  }
}
$("file").onchange = async (e) => {
  const f = e.target.files[0];
  e.target.value = "";
  await upload(f);
};
$("projectFile").onchange = async (e) => {
  const f = e.target.files[0];
  e.target.value = "";
  if (!f) return;
  try {
    if (/\.(3dm|obj|glb)$/i.test(f.name)) return upload(f);
    const p = JSON.parse(await f.text());
    await api("check", p);
    await persist(true);
    modal.close();
    boot(p, null);
  } catch (err) {
    toast("无法打开 Studio 项目。" + err.message);
  }
};
function exportDialog(kind = "film") {
  const title = { film: "导出视频", board: "渲染分镜预览", poster: "4K 封面" }[
    kind
  ];
  let size = project.size.join("x");
  openDialog(
    "export",
    title,
    `<div class="row"><b class="ellipsis">${html(project.name)}</b><em>${kind === "poster" ? "镜头 " + pad(index + 1) : project.shots.length + " 个镜头"}</em></div>
 ${
   kind === "film"
     ? `<label class="row">分辨率<select id="res">${opts({ "960x540": "540p · 960 × 540", "1280x720": "720p · 1280 × 720", "1920x1080": "1080p · 1920 × 1080", "3840x2160": "4K · 3840 × 2160" }, size)}</select></label>
 <label class="row">帧率<select id="rate">${opts({ 12: "12 fps", 24: "24 fps", 25: "25 fps", 30: "30 fps", 60: "60 fps" }, project.fps)}</select></label>
 <label class="row">采样数<input id="samples" type="number" min="1" max="256" value="${project.samples}"></label>`
     : ""
 }
 <div class="row">格式<small>${kind === "film" ? "MP4   /   H.264   ·   无声" : kind === "poster" ? "PNG  ·  长边 3840 px" : "JPG  ·  每镜头首、中、尾帧"}</small></div>
 <p class="note">使用本机 Blender Cycles 渲染。加入队列后可继续编辑，已提交的镜头参数会保留。渲染期间请保持本地服务运行。</p>
 ${endBtns("加入渲染队列", "submit:" + kind)}`,
  );
}
$("export").onclick = () => exportDialog();
$("snapshot").onclick = () => exportDialog("poster");
const states = {
  queued: "排队中",
  rendering: "渲染中",
  done: "已完成",
  error: "失败",
  cancelled: "已取消",
};
const kinds = { film: "视频", poster: "封面", board: "分镜" };
function queueView() {
  return renderJobs.length
    ? renderJobs
        .map((j) => {
          const link = "/api/output/" + j.id;
          return `<div class="dlgitem"><div class="row"><b class="ellipsis">${html(j.name)}</b><em>${states[j.state]}</em></div>
    <small>${kinds[j.mode]} · ${new Date(j.time * 1000).toLocaleString()} ${j.state === "rendering" ? " · " + Math.min(j.count, j.total) + " / " + j.total + " 帧" : ""}</small>
    ${j.state === "rendering" ? `<progress max="${j.total}" value="${j.count}"></progress>` : ""}
    ${j.state === "queued" ? btn("X", "移出队列", "cancel:" + j.id) : ""}
    ${j.state === "done" ? `<div class="inline">${btn("Eye", "查看", "watch:" + j.id)}<a download href="${link}/result?download">${icon("Download")}保存文件</a><small>${(j.size / 1048576).toFixed(2)} MB</small></div>` : ""}
    ${j.state === "error" ? `<p class="note">${html(j.message)}</p><a href="${link}/log" target="_blank">查看日志</a>` : ""}</div>`;
        })
        .join("")
    : '<p class="empty">队列为空。导出视频或渲染分镜后，任务会显示在这里。</p>';
}
function statusJobs(items) {
  const changed = json(renderJobs) !== json(items);
  renderJobs = items;
  const ongoing = items.filter((j) =>
    ["queued", "rendering"].includes(j.state),
  );
  $("count").hidden = !ongoing.length;
  $("count").textContent = ongoing.length;
  if (dialog === "queue" && changed) $("dialogBody").innerHTML = queueView();
  const match = items.find((j) => j.id === localStorage.getItem("film:" + id));
  if (
    match?.state === "done" &&
    match.mode === "film" &&
    localStorage.getItem("match:" + id) === fitKey(project) &&
    !renderUrl.includes(match.id)
  ) {
    renderKey = fitKey(project);
    renderUrl = "/api/output/" + match.id + "/result";
    if (!modal.open) toast("视频已完成，点击成片预览查看");
  }
}
$("queue").onclick = () => openDialog("queue", "渲染队列", queueView());
$("dialogBody").onclick = async (e) => {
  const button = e.target.closest("[data-action]");
  if (!button) return;
  const [k, arg] = button.dataset.action.split(":");
  if (k === "close") modal.close();
  if (k === "quit") {
    if (!confirm("退出 Studio 并停止本机服务？项目会自动保存。")) return;
    await persist(true);
    await api("quit", {});
    clearInterval(poll);
    openDialog(
      "stopped",
      "已退出",
      "<p>可以关闭此窗口。下次双击启动程序，即可继续编辑。</p>",
    );
  }
  if (k === "direct") {
    button.disabled = true;
    try {
      const shots = await api("direct", {
        project,
        seconds: +$("planDuration").value,
        title: $("planTitle").value,
        part: $("planPart").value,
      });
      modal.close();
      change(() => {
        project.shots = shots;
        index = 0;
        time = 0;
        lib = "shots";
        tab = "camera";
        end = 0;
        thumbs = {};
        part = null;
        view?.highlight(null);
        view?.reset();
        for (const s of shots) backup[s.id] = copy(s);
      });
      toast("已生成 " + shots.length + " 个镜头，可撤销或继续编辑");
    } finally {
      button.disabled = false;
    }
  }
  if (k === "submit") {
    const p = copy(project);
    if (arg === "film") {
      p.size = $("res").value.split("x").map(Number);
      p.fps = Number($("rate").value);
      p.samples = Number($("samples").value);
      if (!Number.isInteger(p.samples) || p.samples < 1 || p.samples > 256)
        return toast("采样数应为 1 至 256 的整数");
    }
    button.disabled = true;
    try {
      const item = await api("queue", {
        project: p,
        mode: arg,
        shot: shot().id,
        frame: frame(),
      });
      if (arg === "film") {
        localStorage.setItem("film:" + id, item.id);
        localStorage.setItem("match:" + id, fitKey(project));
      }
      statusJobs(await api("jobs"));
      $("queue").click();
    } finally {
      button.disabled = false;
    }
  }
  if (k === "watch") {
    const job = renderJobs.find((j) => j.id === arg),
      url = "/api/output/" + arg + "/result";
    openDialog(
      "result",
      job.name + " · " + kinds[job.mode],
      `${job.mode === "film" ? `<video controls autoplay muted src="${url}"></video>` : `<img alt="渲染结果" src="${url}">`}<div class="dialogActions">${btn("ListVideo", "返回队列", "queue")}<a href="${url}?download" download>下载</a></div>`,
      true,
    );
  }
  if (k === "cancel") {
    await api("cancel", { id: arg });
    statusJobs(await api("jobs"));
  }
  if (k === "queue") $("queue").click();
  if (k === "new")
    openDialog(
      "new",
      "新建项目",
      `<p class="note">选择内置产品或从本机导入模型。</p><div class="inline wrap" style="margin-top:18px">${btn("Box", "Orris 音箱", "model:orris", "border") + btn("Box", "Dial 旋钮", "model:demo", "border") + btn("Upload", "导入模型", "import", "border")}</div>`,
    );
  if (k === "model") newProject(arg);
  if (k === "import") importModel();
  if (k === "choose") $("file").click();
  if (k === "rename") {
    if (!$("rename").value.trim()) return;
    change(() => (project.name = $("rename").value.trim()), false);
    modal.close();
  }
  if (k === "cloneProject") {
    let p = copy(project);
    p.name = ($("rename").value.trim() || p.name).slice(0, 69) + " 副本";
    modal.close();
    boot(p, null);
  }
  if (k === "open") {
    const p = await api("project/" + arg);
    await api("check", p);
    modal.close();
    boot(p, arg);
  }
  if (k === "up") $("projectFile").click();
  if (k === "down") {
    const link = document.createElement("a");
    link.href = URL.createObjectURL(
      new Blob([JSON.stringify(project, null, 2)], {
        type: "application/json",
      }),
    );
    link.download = project.name + ".studio.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 1000);
  }
};
$("help").onclick = () =>
  openDialog(
    "help",
    "键盘与视图操作",
    Object.entries({
      场景编辑: "E · Tab 隐藏侧栏",
      三维导航: "右键旋转 · 中键或 Shift + 右键平移 · 滚轮缩放",
      零件操作: "W 移动 · R 旋转 · S 缩放 · K 加帧 · Z 聚焦",
      播放或暂停: "空格",
      前后逐帧: "←    →",
      复制镜头: "Ctrl + D",
      保存项目: "Ctrl + S",
      "撤销 / 重做": "Ctrl + Z / Y",
      全屏预览: "F",
      "环绕 / 缩放": "拖动 / 滚轮",
      选取材质目标: "点击模型零件",
      镜头排序: "拖动分镜或时间轴片段",
    })
      .map(([k, v]) => `<div class="row">${k}<small>${v}</small></div>`)
      .join(""),
  );
document.onkeydown = (e) => {
  if (modal.open || /INPUT|SELECT|TEXTAREA/.test(e.target.tagName)) return;
  const k = e.key.toLowerCase();
  if (!e.ctrlKey && !e.metaKey && !e.altKey) {
    if (k === "e") {
      e.preventDefault();
      editor.toggle();
      return;
    }
    if (editor.active() && editor.shortcut(k)) {
      e.preventDefault();
      return;
    }
  }
  if (e.ctrlKey || e.metaKey) {
    if (k === "a" && editor.active()) {
      e.preventDefault();
      editor.all();
      return;
    }
    if (!["s", "d", "z", "y"].includes(k)) return;
    e.preventDefault();
    if (k === "s") persist(true);
    else $(k === "d" ? "copy" : k === "z" ? "undo" : "redo").click();
  } else if (e.code === "Space") {
    e.preventDefault();
    play();
  } else if (k === "f") $("fullscreen").click();
  else if (k === "arrowleft" || k === "arrowright") {
    e.preventDefault();
    pause();
    seek(time + (k === "arrowleft" ? -1 : 1) / project.fps);
  }
};
window.addEventListener("pagehide", () => {
  if (saveTimer && revision)
    fetch("/api/save", {
      method: "POST",
      headers: { "X-Studio": token },
      body: json({ id, project }),
      keepalive: true,
    });
});
const editor = workspace({
  ctx: () => ({
    project,
    s: shot(),
    i: index,
    view,
    ready: !!view && loaded === project.model,
    playing,
    f: frame() - 1,
    count: Math.round(duration(shot()) * project.fps),
  }),
  html,
  icon,
  api,
  toast,
  pause,
  change,
  renderMesh,
  mesh: () => switchMode("mesh"),
  jump: (f) => {
    pause();
    seek(start() + f / project.fps);
  },
  pickShot: pick,
  assembly: () => $("assembly").click(),
  addShot: (s) =>
    change(() => {
      project.shots.splice(++index, 0, s);
      backup[s.id] = copy(s);
      time = start();
      view.reset();
    }),
});
const status = await api("status");

const missing = Object.entries(status.tools)
  .filter(([, ok]) => !ok)
  .map(([n]) => n);
$("engine").textContent = missing.length
  ? "未检测到 " + missing.join(", ")
  : "Blender Cycles  ·  就绪";
$("engine").classList.toggle("error", !!missing.length);
renderJobs = status.jobs;
const previous = localStorage.getItem("d2v");
const last = status.projects.some((p) => p.id === previous)
  ? previous
  : status.projects[0]?.id;
let saved =
  last && status.projects.some((p) => p.id === last)
    ? await api("project/" + last)
    : null;
boot(saved || original, saved ? last : null, true);
// Never open a draft for the sample model while the saved project loads.
$("assembly").disabled = false;
statusJobs(status.jobs);
const poll = setInterval(async () => {
  try {
    statusJobs(await api("jobs"));
  } catch {
    $("engine").textContent = "本地服务已断开";
    $("engine").classList.add("error");
  }
}, 2400);
