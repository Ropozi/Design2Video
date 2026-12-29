import { queueView as reviewView, kinds } from "./review.js";
import { assemblySlots } from "./motion.js";
import { directorPanel, featureNames } from "./director-panel.js";
import { transfer } from "./transfer.js";
import { productPanel } from "./product-panel.js";
import { workspace } from "./workspace.js";
import { storyPanel } from "./story.js";
import { assemblyDialog } from "./assembly.js";
import { icons } from "./icons.js";
import { appearance, graph } from "./appearance.js";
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
    p.style = "color:var(--warn);padding:14px 0 0";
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
let understanding;
const look = appearance({ $, icon, pick, playing: () => playing });
const shot = () => project.shots[index];
const duration = (s) => Math.round(s.seconds * project.fps) / project.fps;
const span = (s, n) =>
  duration(s) - (project.shots[n + 1]?.transition?.frames || 0) / project.fps;
const total = () => project.shots.reduce((t, s, n) => t + span(s, n), 0);
const start = (n = index) =>
  project.shots.slice(0, n).reduce((v, s, i) => v + span(s, i), 0);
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
        return true;
      })
      .catch((err) => {
        if (r === revision) {
          setSaved("未保存");
          toast(err.message);
        }
        return false;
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
  understanding?.close();
  editor.reset();
  pause();
  project = copy(p);
  project.schemaVersion ??= 1;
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
    $("understand").disabled = true;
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
  const full = document.fullscreenElement === $("center");
  const w = Math.max(
    1,
    Math.min(r.width - (full ? 0 : 34), (r.height - (full ? 0 : 4)) * a),
  );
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
  understanding?.sync();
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
    await view.load(key, data);
    if (project.model !== key) return;
    loaded = key;
    editor.inventory(data);
    $("understand").disabled = false;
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
    if (pose.target) {
      delete shot().focus;
      shot().target = pose.target.slice();
    }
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
document.onfullscreenchange = () => {
  $("fullscreen").innerHTML = icon(
    document.fullscreenElement ? "Minimize" : "Maximize",
  );
  look.progress(time / total());
  resize();
};
function sync() {
  $("cursor").style.left = (time / total()) * 100 + "%";
  $("now").textContent = stamp(time);
  if (document.fullscreenElement === $("center")) look.progress(time / total());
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
    (s, n) => time < start(n) + span(s, n) - 0.0001,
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
    look.reveal();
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
  look.wake();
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
  look.wake();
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
      `<div class="labelrow">镜头列表 <em>${pad(project.shots.length)}</em><span class="grow"></span><button id="gallery" aria-pressed="${document.body.classList.contains("gallery")}" title="切换分镜画廊">${icon(document.body.classList.contains("gallery") ? "List" : "LayoutGrid")}</button><button data-action="add" title="添加镜头">${icon("Plus")}</button></div>` +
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
      $("rhinoDiagnostics").onclick = () => files.diagnosis(rhinoReport);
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
        return `<div class="clip ${index === n ? "selected" : ""}" draggable="true" data-shot="${n}" style="flex:${span(s, n)}">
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
      return `<div class="clip ${index === n ? "selected" : ""}" draggable="true" data-shot="${n}" style="flex:${span(s, n)}" title="${html(s.name)}"><b>${pad(n + 1)}　${html(s.name)}<span>${duration(s).toFixed(1)}s</span></b><div class="filmstrip">${Array.from({ length: count }, (_, j) => thumb(s, (j + 0.5) / count)).join("")}</div></div>`;
    })
    .join("");
  look.tracks(project.shots, span);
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
    if (b?.id === "gallery") look.gallery();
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
        if (project.shots[0].transition) {
          delete project.shots[0].transition;
          toast("首镜不使用入场转场，撤销可恢复");
        }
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
    if (!clone && project.product?.activeState) {
      s.stateId = shot().stateId;
      s.visibleParts = shot().visibleParts?.slice();
    }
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
      delete project.shots[0].transition;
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
  $("shotNumber").textContent =
    pad(index + 1) + " / " + pad(project.shots.length);
  $("chapter").textContent = pad(index + 1) + "　" + s.name;
  const buttons = [
    ["camera", "Camera", "相机"],
    ["material", "Palette", "材质"],
    ["light", "Sun", "灯光"],
    ["title", "PenLine", "文字"],
  ];
  $("directorTools").innerHTML =
    `<div class="inline"><button class="border" id="revise">${icon("WandSparkles")}改这一镜</button><button class="border" id="lockStory">${s.locked ? "解锁镜头" : "锁定镜头"}</button></div><div class="inline"><button id="shotSettings" class="border">${icon("SlidersHorizontal")}导演参数</button><button id="proof" class="border">${icon("ScanEye")}试渲本镜</button></div><small>${html(featureNames(project, s).join(" · ") || "")}</small>`;
  let content = `<div class="block" id="shotMeta"><label class="row"><span>镜头名称</span><input maxlength="50" id="shotName" title="镜头名称" value="${html(s.name)}"></label><div class="row"><span>时长</span>${numeric("seconds", s.seconds, s.assembly ? ((s.assembly.batches?.length ?? s.assembly.order.length) * 5 + 2) / project.fps : 0.25, s.assembly ? 1500 : 60, 0.25, "s")}</div></div>
 <div id="insTabs" class="tabs">${buttons.map(([k, ic, t]) => btn(ic, t, k, active(tab, k))).join("")}</div>`;
  if (tab === "camera") {
    content += `<div class="block"><div class="seg" id="ends">${btn("", "起始帧", "from", active(end, 0))}${btn("", "结束帧", "to", active(end, 1))}</div>
    ${param("yaw", "水平角", s.yaw[end], -180, 180, 1, "°")}
    ${param("pitch", "俯仰角", s.pitch[end], -90, 90, 1, "°")}
    ${param("width", "视野", s.width[end], 0.08, 40, 0.01)}
    ${s.lens ? param("lens", "焦距", s.lens[end], 12, 180, 1, "mm") : ""}
    ${param("shift", "偏移", s.shift || 0, -0.4, 0.4, 0.005)}
    <label class="row"><span>运镜曲线</span><select id="ease">${opts({ cinematic: "电影缓动", smooth: "平滑", linear: "线性" }, s.ease || "smooth")}</select></label>
    ${graph(s, duration(s))}<label class="row"><span>投影</span><select id="projection">${opts({ persp: "透视", ortho: "正交" }, s.lens ? "persp" : "ortho")}</select></label></div>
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
  } else if (s.jury || s.chapter) {
    const story = s.jury || s.chapter;
    content += `<div class="block"><h3>${html(story.title)}</h3><p class="note">${html(story.note || "")}</p><button class="border" data-action="story">编辑标题与说明</button></div>`;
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
$("inspector").onclick = (e) => {
  const b = e.target.closest("button");
  if (!b || b.disabled) return;
  const act = b.dataset.action;
  if (b.id === "shotSettings" || act === "story") return panel.settings();
  if (b.id === "revise") return storyPanelOpen(true);
  if (b.id === "lockStory")
    return change(() => {
      if (shot().locked) delete shot().locked;
      else shot().locked = true;
    });
  if (b.id === "proof") return proof().catch((e) => toast(e.message));
  if (b.closest("#insTabs")) {
    tab = act;
    ins.scrollTop = 0;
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
  if (k.startsWith("target")) delete s.focus;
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
    look.tracks(project.shots, span);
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
$("direct").onclick = () => panel.open();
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
  if (!(await persist(true))) return;
  const p =
    key === "orris"
      ? copy(original)
      : makeProject(key, name || "Dial 桌面旋钮");
  if (modal.open) modal.close();
  boot(p, null);
}
function exportDialog(kind = "film") {
  const title = { film: "导出视频", board: "渲染分镜预览", poster: "4K 封面" }[
    kind
  ];
  let size = project.size.join("x");
  openDialog(
    "export",
    title,
    `<div class="exportCover">${thumb(shot())}<span>当前镜头参考 · ${html(shot().name)}</span></div>
    <div class="row"><b class="ellipsis">${html(project.name)}</b><em>${kind === "poster" ? "镜头 " + pad(index + 1) : project.shots.length + " 个镜头"}</em></div>
 ${
   kind === "film"
     ? `<label class="row">分辨率<select id="res">${opts({ [size]: size.replace("x", " × "), "960x540": "540p · 960 × 540", "1280x720": "720p · 1280 × 720", "1920x1080": "1080p · 1920 × 1080", "3840x2160": "4K · 3840 × 2160" }, size)}</select></label>
 <label class="row">帧率<select id="rate">${opts({ [project.fps]: project.fps + " fps", 12: "12 fps", 24: "24 fps", 25: "25 fps", 30: "30 fps", 60: "60 fps" }, project.fps)}</select></label>
 <div class="row"><span>预计时长</span><small id="filmLength"></small></div>
 <label class="row">采样数<input id="samples" type="number" min="1" max="256" value="${project.samples}"></label>`
     : ""
 }
 <div class="row">格式<small>${kind === "film" ? "MP4   /   H.264   ·   无声" : kind === "poster" ? "PNG  ·  长边 3840 px" : "JPG  ·  每镜头首、中、尾帧"}</small></div>
 <p class="note">使用本机 Blender Cycles 渲染。加入队列后可继续编辑，已提交的镜头参数会保留。渲染期间请保持本地服务运行。</p>
 ${endBtns("加入渲染队列", "submit:" + kind)}`,
  );
  if (kind === "film") {
    const rate = $("rate");
    rate.onchange = () => {
      const fps = +rate.value;
      const frames = project.shots.reduce(
        (sum, s) =>
          sum +
          Math.round(s.seconds * fps) -
          (s.transition
            ? Math.max(1, Math.round((s.transition.frames * fps) / project.fps))
            : 0),
        0,
      );
      $("filmLength").textContent =
        (frames / fps).toFixed(2) + " 秒 · " + frames + " 帧";
    };
    rate.onchange();
  }
}
$("export").onclick = () => exportDialog();
$("snapshot").onclick = () => exportDialog("poster");
const queueView = () => reviewView(renderJobs, { html, btn, icon });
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
    if (!(await persist(true))) return;
    await api("quit", {});
    clearInterval(poll);
    openDialog(
      "stopped",
      "已退出",
      "<p>可以关闭此窗口。下次双击启动程序，即可继续编辑。</p>",
    );
  }
  if (k === "repair") {
    try {
      const data = await api("repair", { id: arg, project });
      replace(data.project, index);
      toast("已修正 " + data.changed.length + " 镜，可撤销。请重新试渲检查。");
    } catch (e) {
      toast(e.message);
    }
    return;
  }
  if (k === "submit") {
    const p = copy(project);
    if (arg === "film") {
      p.size = $("res").value.split("x").map(Number);
      p.fps = Number($("rate").value);
      if (p.fps !== project.fps)
        for (const s of p.shots)
          if (s.transition)
            s.transition.frames = Math.max(
              1,
              Math.round((s.transition.frames * p.fps) / project.fps),
            );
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
    } catch (e) {
      toast(e.message);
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
  try {
    await files.action(k, arg);
  } catch (e) {
    toast(e.message);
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
      外观: "T · 切换石墨黑与雾银白",
      构图线: "G",
      侧栏宽度: "宽屏拖动分隔线 · 双击或 Home 还原",
      改这一镜: "R · 非场景编辑时",
      "环绕 / 缩放": "拖动 / 滚轮",
      选取材质目标: "点击模型零件",
      镜头排序: "拖动分镜或时间轴片段",
    })
      .map(([k, v]) => `<div class="row">${k}<small>${v}</small></div>`)
      .join(""),
  );
document.onkeydown = (e) => {
  if (
    document.body.inert ||
    modal.open ||
    /INPUT|SELECT|TEXTAREA/.test(e.target.tagName)
  )
    return;
  const k = e.key.toLowerCase();
  if (understanding?.active() && !["f", "z", "a"].includes(k)) {
    if (k === "escape") understanding.close();
    e.preventDefault();
    return;
  }
  if (!e.ctrlKey && !e.metaKey && !e.altKey) {
    if (e.repeat && ["t", "g", "f", "r"].includes(k)) return;
    if (k === "t") return $("theme").click();
    if (k === "g") return $("gridToggle").click();
    if (document.fullscreenElement === $("center") && ["e", "r"].includes(k))
      return;
    if (k === "r" && !editor.active()) return storyPanelOpen(true);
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
async function newDraft(p) {
  if (!(await persist(true))) return;
  if (modal.open) modal.close();
  boot(p, null);
}
function replace(p, n) {
  if (modal.open) modal.close();
  change(() => {
    project = p;
    index = n;
    time = start();
    part = null;
    end = 0;
    thumbs = {};
    thumbSignatures = {};
    backup = Object.fromEntries(p.shots.map((s) => [s.id, copy(s)]));
    view?.highlight(null);
    view?.reset();
  });
  persist(true);
}
async function proof() {
  pause();
  await api("queue", { project, mode: "proof", shot: shot().id });
  statusJobs(await api("jobs"));
  $("queue").click();
}
const files = transfer({
  $,
  api,
  btn,
  token,
  opts,
  dialog: () => dialog,
  toast,
  copy,
  html,
  icon,
  openDialog,
  modal,
  boot,
  persist,
  change,
  state: () => ({ project, id }),
  newProject,
  newDraft,
});
const panel = directorPanel({
  $,
  api,
  openDialog,
  modal,
  html,
  opts,
  icon,
  toast,
  ctx: () => ({ project, s: shot(), i: index, parts }),
  replace,
  newDraft,
  proof,
});
understanding = productPanel({
  $,
  html,
  api,
  toast,
  editor,
  renderMesh,
  pause,
  openDialog,
  modal,
  ctx: () => ({ project, view, ready: view && loaded === project.model }),
  commit: async (p, fork, plan) => {
    if (fork) await newDraft(p);
    else replace(p, plan ? 0 : index);
  },
});
const storyPanelOpen = storyPanel({
  thumb,
  $,
  html,
  api,
  token,
  modal,
  openDialog,
  replace,
  toast,
  ctx: () => ({ project, index }),
});
$("story").onclick = () => storyPanelOpen(false);
document.body.inert = true;
const status = await api("status").catch((e) => {
  document.body.inert = false;
  toast("无法连接工作台，请重新启动本机服务");
  throw e;
});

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
let saved = null;
if (last) {
  try {
    const raw = await api("project/" + last);
    saved = (await api("check", raw)).project;
  } catch (e) {
    toast("上次工程未能载入，原文件保留。" + e.message);
  }
}
boot(saved || original, saved ? last : null, true);
document.body.inert = false;
// Never open a draft for the sample model while the saved project loads.
$("story").disabled = false;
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
