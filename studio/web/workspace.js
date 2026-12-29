import { sample, rest, put, editable } from "./tracks.js";
import { channels } from "./channels.js";
import { navigation } from "./navigation.js";
import { explosionCamera } from "./tracks.js";

export function workspace({
  ctx,
  html,
  icon,
  api,
  toast,
  pause,
  change,
  renderMesh,
  mesh,
  jump,
  pickShot,
  assembly,
  addShot,
}) {
  const $ = (id) => document.getElementById(id);
  const left = $("scenePanel"),
    right = $("posePanel");
  let enabled = false,
    data = null,
    byName = new Map(),
    selection = [],
    isolated = null,
    quality = "auto",
    tool = "move",
    pivotMode = false,
    draft = null;
  let pane = "tree",
    filter = "",
    collapsed = new Set(),
    shown = 250;
  const locked = () => new Set(ctx().project.sceneState?.locked);
  const tools = {
    move: ["Move3D", "移动 W"],
    rotate: ["Rotate3D", "旋转 R"],
    scale: ["Expand", "缩放 S"],
  };
  const btn = (id, label, ic = "", title = label) =>
    `<button id="${id}" title="${title}">${ic ? icon(ic) : ""}${label}</button>`;
  const selected = () => new Set(selection);
  function stateMask(project) {
    const p = project.product;
    const state = p?.states.find((s) => s.id === p.activeState);
    if (!state) return {};
    const ids = new Set(state.members);
    return {
      stateId: state.id,
      visibleParts: data.parts
        .filter((x) => ids.has(x.uid))
        .map((x) => x.object),
    };
  }
  function options() {
    ctx().view?.options({ enabled, isolated, quality, pickPivot: pivotMode });
  }
  function reset() {
    pane = "tree";
    shown = 250;
    tool = "move";
    enabled = false;
    selection = [];
    draft = isolated = null;
    pivotMode = false;
    filter = "";
    collapsed.clear();
    document.body.classList.remove("editing", "zen");
    $("workspace").classList.remove("active");
    $("workspace").lastChild.textContent = "场景编辑";
    if (ctx().project) options();
  }
  function toggle(value = !enabled) {
    pause();
    if (value && !ctx().ready) return toast("三维模型载入后可进入场景编辑");
    enabled = value;
    isolated = null;
    draft = null;
    pivotMode = false;
    document.body.classList.toggle("editing", enabled);
    document.body.classList.remove("zen");
    $("workspace").classList.toggle("active", enabled);
    $("workspace").lastChild.textContent = enabled ? "退出编辑" : "场景编辑";
    options();
    if (enabled) mesh();
    $("footerNote").textContent = enabled
      ? "右键旋转 · 中键平移 · Ctrl 加选 · Tab 收起侧栏"
      : "拖拽环绕 · 滚轮缩放 · 点选零件";
    if (!enabled) ctx().view?.highlight(null);
    update();
    renderMesh();
  }
  $("workspace").onclick = () => toggle();
  function inventory(info) {
    data = info;
    byName = new Map(
      info.parts.filter((p) => !p.hidden).map((p) => [p.object, p]),
    );
    update();
  }
  function bounds(names) {
    const lo = [Infinity, Infinity, Infinity],
      hi = lo.map(() => -Infinity);
    for (const n of names) {
      const part = byName.get(n);
      if (!part) continue;
      part.bounds[0].forEach((x, i) => {
        lo[i] = Math.min(lo[i], x);
        hi[i] = Math.max(hi[i], part.bounds[1][i]);
      });
    }
    return lo.map((x, i) => (Number.isFinite(x) ? (x + hi[i]) / 2 : 0));
  }
  function state(fn) {
    change(() => {
      const p = ctx().project;
      p.sceneState ??= {};
      fn(p.sceneState);
    });
  }
  function mark(field, names) {
    if (!names.length) return;
    state((s) => {
      const set = new Set(s[field]),
        remove = names.every((n) => set.has(n));
      names.forEach((n) => (remove ? set.delete(n) : set.add(n)));
      s[field] = [...set];
    });
  }
  function choose(names, add = false) {
    pause();
    pivotMode = false;
    const set = add ? selected() : new Set(),
      blocked = locked();
    const remove = names.every((n) => set.has(n));
    for (const n of names)
      if (byName.has(n) && !blocked.has(n)) {
        if (remove) set.delete(n);
        else set.add(n);
      }
    selection = [...set];
    update();
    renderMesh();
  }
  function pick(name, e, point) {
    if (pivotMode) {
      if (!point) return toast("请点选零件表面");
      pivotMode = false;
      edit((tr, v) => {
        tr.pivot = point.map((a, i) => a - v[i]);
      }, false);
      return;
    }
    choose(name ? [name] : [], e.ctrlKey || e.shiftKey || e.metaKey);
  }
  function sceneTree() {
    const { project, view } = ctx(),
      scene = project.sceneState || {},
      hidden = new Set(scene.hidden),
      fixed = locked(),
      sel = selected();
    const scroll = $("treeRows")?.scrollTop || 0;
    left.innerHTML = `<div class="tabs"><button id="structure" class="${pane === "tree" ? "active" : ""}">${icon("Boxes")}零件树</button><button id="layers" class="${pane === "layers" ? "active" : ""}">${icon("Layers")}图层</button></div>
  <div class="sceneTools"><input id="sceneSearch" placeholder="搜索名称或图层" value="${html(filter)}"><div>${btn("hideParts", "隐藏", "EyeOff", "隐藏选中 · 影响导出")}${btn("solo", isolated ? "退出" : "隔离", "Focus", "仅临时隔离")}${btn("lockParts", "锁定", "", "锁定选中")}${btn("reveal", "恢复", "", "显示全部并退出隔离")}</div></div>
  <div id="treeRows"></div>
  <div class="sceneTools"><div class="subline"><small>${sel.size} / ${byName.size} 件 · ${Math.round((view?.stats().faces || 0) / 1000)}k 面</small><select id="quality" title="交互轻量化"><option value="auto">自动轻量</option><option value="light">操作时轻量</option><option value="full">全质量</option></select></div>
  <div>${btn("explode", "自动爆炸", "Expand")}${btn("build", "散件装配", "Boxes")}</div></div>`;
    $("quality").value = quality;
    $("quality").onchange = (e) => {
      quality = e.target.value;
      options();
      renderMesh();
    };
    $("structure").onclick = () => {
      pane = "tree";
      filter = "";
      sceneTree();
    };
    $("layers").onclick = () => {
      pane = "layers";
      filter = "";
      sceneTree();
    };
    $("sceneSearch").oninput = (e) => {
      filter = e.target.value;
      shown = 250;
      drawTree();
      $("treeRows").scrollTop = 0;
    };
    $("hideParts").onclick = () => mark("hidden", selection);
    $("solo").onclick = () => {
      if (!isolated && !selection.length) return toast("先选择零件");
      isolated = isolated ? null : selected();
      update();
      renderMesh();
    };
    $("lockParts").onclick = () => mark("locked", selection);
    $("reveal").onclick = () => {
      isolated = null;
      state((s) => (s.hidden = []));
    };
    $("build").onclick = () => {
      if (fixed.size) return toast("开始自动装配前请先解锁零件");
      assembly();
    };
    $("explode").onclick = async () => {
      if (project.shots.length >= 64) return toast("已达到镜头上限");
      try {
        const tracks = await api("explode", {
          model: project.model,
          locked: [...fixed],
          product: project.product,
          hidden: project.sceneState?.hidden,
        });
        if (ctx().project !== project || !enabled) return;
        for (const tr of tracks)
          for (const k of tr.keys)
            k.t =
              Math.round(k.t * (4 * project.fps - 1)) / (4 * project.fps - 1);
        selection = tracks[0].members.slice();
        const mask = stateMask(project);
        const keep = new Set(mask.visibleParts);
        const camera = explosionCamera(
          tracks,
          keep.size
            ? new Map([...byName].filter(([n]) => keep.has(n)))
            : byName,
          project.size,
        );
        addShot({
          id: "explode_" + crypto.randomUUID().slice(0, 8),
          name: "分层爆炸",
          ...mask,
          seconds: 4,
          tracks,
          ...camera,
          style: "competition",
          clean: true,
        });
        toast("已在本镜后添加爆炸镜头 · 可逐轨调整");
      } catch (e) {
        toast(e.message);
      }
    };
    const custom = scene.layers || [],
      assigned = new Set(custom.flatMap((l) => l.members));
    const groups = new Map();
    for (const [name, p] of byName) {
      if (assigned.has(name)) continue;
      const label = p.layer || "默认图层";
      if (!groups.has(label)) groups.set(label, []);
      groups.get(label).push(name);
    }
    const layers = [
      ...custom,
      ...Array.from(groups, ([name, members]) => ({ name, members })),
    ];
    const children = new Map();
    for (const name of byName.keys()) {
      let n = name,
        visited = new Set();
      while (n && !visited.has(n)) {
        visited.add(n);
        const parent =
          data.hierarchy?.[n]?.parent ?? byName.get(n)?.parent ?? null;
        if (!children.has(parent)) children.set(parent, new Set());
        if (children.get(parent).has(n)) break;
        children.get(parent).add(n);
        n = parent;
      }
    }
    function drawTree() {
      const rows = [],
        render = [],
        query = filter.toLowerCase().trim();
      const box = $("treeRows");
      function row(label, names, depth, id, folder, index = -1) {
        if (!names.length && index < 0) return;
        const i = rows.length;
        rows.push({ id, names, index });
        if (i >= shown) return;
        const off = names.length && names.every((n) => hidden.has(n)),
          lock = names.length && names.every((n) => fixed.has(n));
        render.push(`<div class="treeRow ${names.length && names.every((n) => sel.has(n)) ? "chosen" : ""}" data-row="${i}" style="padding-left:${Math.min(depth, 5) * 10 + 4}px">
      <button data-op="fold" ${folder ? "" : "disabled"}>${folder ? icon(collapsed.has(id) ? "ChevronRight" : "ChevronDown") : "·"}</button>
      <button data-op="select" class="treeName" title="${html(label)}"><span class="ellipsis">${html(label)}</span>${folder ? "<small>" + names.length + "</small>" : ""}</button>
      ${index >= 0 ? '<button data-op="rename" title="重命名图层">✎</button><button data-op="assign" title="移入选中件">＋</button><button data-op="drop" title="删除此图层，零件归回原层">×</button>' : ""}
      <button data-op="visible" title="显示或隐藏">${icon(off ? "EyeOff" : "Eye")}</button>
      <button data-op="lock" title="${lock ? "解锁" : "锁定"}" class="${lock ? "fixed" : ""}">${lock ? "锁" : "○"}</button></div>`);
      }
      function branch(n, depth) {
        const kids = children.get(n);
        if (!kids) return row(n, [n], depth, n, false);
        const names = [],
          queue = [n];
        for (const k of queue) {
          if (byName.has(k)) names.push(k);
          if (children.has(k)) queue.push(...children.get(k));
        }
        row(n, names, depth, n, true);
        if (!collapsed.has(n)) {
          if (byName.has(n)) row(n, [n], depth + 1, n + "#mesh", false);
          for (const k of kids) branch(k, depth + 1);
        }
      }
      if (pane === "layers") {
        render.push(
          `<div class="newLayer"><input id="layerName" maxlength="60" placeholder="图层名称"><button id="addLayer" title="新建图层并移入选中件">${icon("FolderPlus")}</button></div>`,
        );
        layers.forEach(({ name, members }, i) => {
          const id = "layer:" + i,
            match = name.toLowerCase().includes(query);
          const list = match
            ? members
            : members.filter((n) => n.toLowerCase().includes(query));
          if (!match && !list.length) return;
          row(name, list, 0, id, true, i < custom.length ? i : -1);
          if (!collapsed.has(id))
            for (const n of list) row(n, [n], 1, n, false);
        });
      } else if (query) {
        for (const [n, p] of byName)
          if ((n + " " + (p.layer || "")).toLowerCase().includes(query))
            row(n, [n], 0, n, false);
      } else for (const n of children.get(null) || []) branch(n, 0);
      box.innerHTML =
        render.join("") +
        (rows.length > shown ? btn("moreParts", "显示更多") : "");
      if ($("moreParts"))
        $("moreParts").onclick = () => {
          shown += 250;
          drawTree();
        };
      const assign = (i, name) =>
        state((s) => {
          s.layers ??= [];
          if (name) s.layers.push({ name, members: [] });
          for (const l of s.layers)
            l.members = l.members.filter((n) => !sel.has(n));
          s.layers[i].members.push(...selection);
        });
      if ($("addLayer"))
        $("addLayer").onclick = () => {
          const name = $("layerName").value.trim();
          if (!name || layers.some((l) => l.name === name))
            return toast("请输入未使用的图层名");
          assign(custom.length, name);
        };
      function rename(row) {
        const input = $("layerName");
        input.value = custom[row.index].name;
        input.focus();
        input.select();
        const save = $("addLayer");
        save.innerHTML = icon("Check");
        save.title = "保存图层名";
        save.onclick = () => {
          const name = input.value.trim();
          if (
            !name ||
            layers.some((l, i) => l.name === name && i !== row.index)
          )
            return toast("请输入未使用的图层名");
          state((s) => (s.layers[row.index].name = name));
        };
        input.onkeydown = (e) => {
          if (e.key === "Enter") save.click();
          if (e.key === "Escape") drawTree();
        };
      }
      box.onclick = (e) => {
        const b = e.target.closest("[data-op]");
        if (!b) return;
        const { names, id, index } = rows[+b.closest(".treeRow").dataset.row];
        switch (b.dataset.op) {
          case "fold":
            if (collapsed.has(id)) collapsed.delete(id);
            else collapsed.add(id);
            drawTree();
            break;
          case "select":
            choose(names, e.ctrlKey || e.shiftKey || e.metaKey);
            break;
          case "visible":
            mark("hidden", names);
            break;
          case "lock":
            mark("locked", names);
            break;
          case "rename":
            rename(rows[+b.closest(".treeRow").dataset.row]);
            break;
          case "drop":
            state((s) => s.layers.splice(index, 1));
            break;
          case "assign":
            if (selection.length) assign(index);
            else toast("先选择零件");
            break;
        }
      };
    }
    drawTree();
    $("treeRows").scrollTop = scroll;
  }
  function tick() {
    const { f, count } = ctx();
    return f / Math.max(count - 1, 1);
  }
  function matching() {
    const set = selected();
    return (ctx().s.tracks || []).filter((tr) =>
      tr.members.some((n) => set.has(n)),
    );
  }
  function baseTrack(names) {
    return {
      members: names,
      pivot: bounds(names),
      keys: [{ t: 0, v: rest.slice(), ease: [0, 1] }],
    };
  }
  function primary() {
    return matching()[0] || (selection.length ? baseTrack(selection) : null);
  }
  function edit(fn, auto = true, preview = false) {
    const { s } = ctx(),
      fixed = locked();
    if (s.assembly || directorOnly(s) || !selection.length) return;
    const set = selected(),
      t = tick(),
      tracks = (s.tracks || []).slice();
    let touched = false;
    function apply(tr) {
      const near = tr.keys.find(
        (k) => Math.round(k.t * (ctx().count - 1)) === ctx().f,
      );
      const v = near ? near.v.slice() : sample(tr, t);
      fn(tr, v);
      if (auto) put(tr, t, v, ctx().count);
      touched = true;
    }
    for (let i = 0; i < tracks.length; i++) {
      const tr = tracks[i];
      if (!tr.members.some((n) => set.has(n))) continue;
      for (const n of tr.members) set.delete(n);
      if (!editable(tr, fixed)) continue;
      apply((tracks[i] = structuredClone(tr)));
    }
    if (set.size) {
      const tr = baseTrack([...set]);
      apply(tr);
      tracks.push(tr);
    }
    if (!touched) {
      if (!preview) toast("此轨道含锁定件");
      return;
    }
    if (preview) {
      draft = { ...s, tracks };
      renderMesh();
    } else {
      draft = null;
      change(() => {
        s.tracks = tracks;
      });
    }
  }
  function directorOnly(s) {
    return !!(s.parts || s.section || s.spin || s.lineup);
  }
  function toolsUI() {
    const { s } = ctx(),
      tr = primary(),
      active = !!tr && !s.assembly && !directorOnly(s);
    $("viewModes").innerHTML =
      Object.entries(tools)
        .map(([k, [ic, title]]) => btn(k, "", ic, title))
        .join("") +
      btn("pivotPick", "", "CircleDot", "拾取表面轴心") +
      btn("focusSel", "", "Focus", "聚焦选中 · Z");
    for (const k of Object.keys(tools)) {
      $(k).classList.toggle("pressed", tool === k && !pivotMode);
      $(k).onclick = () => {
        tool = k;
        pivotMode = false;
        update();
        renderMesh();
      };
    }
    $("focusSel").onclick = () => ctx().view.focus(selection);
    $("pivotPick").disabled = !active;
    $("pivotPick").classList.toggle("pressed", pivotMode);
    $("pivotPick").onclick = () => {
      pivotMode = !pivotMode;
      update();
      if (pivotMode) toast("点击模型表面设置轴心 · Esc 取消");
    };
    const title = s.assembly
      ? "装配时序"
      : active
        ? "变换与关键帧"
        : "零件变换";
    right.innerHTML = `<div class="paneltitle"><b>${title}</b><span class="grow"></span><small>${s.assembly ? "自动装配" : "世界坐标"}</small></div><div id="poseContents"></div>`;
    const box = $("poseContents");
    if (s.assembly) {
      box.innerHTML = `<p>${s.assembly.batches ? "快速装配按批次显示。拖动菱形可同步调整整批的抬起和落位时间。" : s.assembly.version === 2 ? "拖动轨道两端的菱形，调整抬起和落位时间。" : "经典装配保留原始采样。切换丝滑装配后可编辑时序。"}</p>${btn("rebuild", "编辑装配顺序", "Boxes")}`;
      $("rebuild").onclick = assembly;
      return;
    }
    if (directorOnly(s)) {
      box.innerHTML =
        "<p>此镜头使用专用动画。请在分镜的导演参数中调整或添加独立镜头后编辑变换轨道。</p>";
      return;
    }
    if (!active) {
      box.innerHTML = `<div class="guide">${icon("MousePointer2")}<b>选择要制作动画的零件</b><p>左键选择，Ctrl 或 Shift 加选。从左向右框选完整零件，反向框选相交零件。可点树中的父节点选择整组。</p><p>右键旋转 · 中键平移 · 滚轮缩放<br>W 移动 · R 旋转 · S 缩放<br>K 插入关键帧 · Z 聚焦</p><p>隐藏会影响导出。隔离只在编辑视图中生效。</p></div>`;
      return;
    }
    const v = sample(tr, tick());
    const row = (title, values, i) =>
      `<div class="axisRow"><span>${title}</span>${values.map((x, j) => `<input type="number" aria-label="${title}${"XYZ"[j]}" step="${i === 3 ? 1 : 0.01}" data-v="${i + j}" value="${+x.toFixed(4)}">`).join("")}</div>`;
    box.innerHTML = `<div class="itemName ellipsis">${html(tr.label || tr.members[0])} · ${matching().length > 1 ? "多轨" : tr.members.length + " 件"}</div>
   <div class="axisRow"><small>XYZ</small><b>X</b><b>Y</b><b>Z</b></div>
   ${row("移动", v.slice(0, 3), 0)}${row("旋转°", v.slice(3, 6), 3)}${row("缩放", v.slice(6), 6)}
   ${row("轴心", tr.pivot, 9)}
   <div class="poseBtns">${btn("choosePivot", "拾取轴心", "CircleDot")}${btn("centerPivot", "回到中心")}</div>
   <div class="poseBtns">${btn("insertKey", "插入关键帧", "Plus")}${btn("restKey", "原位帧", "RotateCcw")}</div>
   <div id="curveBox"></div>
   <p class="note">变换自动写入当前帧。轴心作用于整条轨道。多选未绑定的零件会创建组轨。</p>`;
    for (const el of box.querySelectorAll("[data-v]"))
      el.onchange = () => {
        const i = +el.dataset.v,
          x = el.valueAsNumber;
        if (
          !Number.isFinite(x) ||
          Math.abs(x) > 1e6 ||
          (i >= 6 && i < 9 && x <= 0)
        ) {
          update();
          return toast("请输入有效数值，缩放须大于零");
        }
        edit((tr, v) => {
          if (i >= 9) tr.pivot[i - 9] = x;
          else v[i] = x;
        }, i < 9);
      };
    $("choosePivot").onclick = () => $("pivotPick").click();
    $("centerPivot").onclick = () =>
      edit((tr) => (tr.pivot = bounds(tr.members)), false);
    $("insertKey").onclick = () => edit(() => {});
    $("restKey").onclick = () => edit((tr, v) => v.splice(0, 9, ...rest));
  }
  function values() {
    const tr = primary();
    if (!tr || ctx().s.assembly || directorOnly(ctx().s)) return null;
    const preview =
      draft?.tracks.find((t) => t.members.includes(tr.members[0])) || tr;
    const v = sample(preview, tick());
    return { v, point: preview.pivot.map((x, i) => x + v[i]) };
  }
  const nav = navigation({
    ctx,
    pause,
    values,
    tool: () => tool,
    enabled: () =>
      enabled &&
      !pivotMode &&
      !document.body.classList.contains("understanding"),
    edit,
    cancel: () => {
      draft = null;
      renderMesh();
    },
  });
  const timeline = channels({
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
    preview: (shot) => {
      draft = shot;
      renderMesh();
    },
  });
  function update() {
    if (!enabled) return;
    const blocked = locked();
    selection = selection.filter((n) => byName.has(n) && !blocked.has(n));
    options();
    ctx().view?.highlight(selection);
    sceneTree();
    toolsUI();
    timeline.update();
  }
  function sync() {
    if (!enabled) return;
    timeline.sync();
    nav.sync();
    const d = values();
    if (d)
      for (const el of right.querySelectorAll("[data-v]")) {
        const i = +el.dataset.v;
        if (i < 9 && document.activeElement !== el)
          el.value = +d.v[i].toFixed(4);
      }
  }
  function shortcut(k) {
    const keys = {
      w: "move",
      r: "rotate",
      s: "scale",
      k: "insertKey",
      z: "focusSel",
    };
    if (keys[k]) {
      $(keys[k])?.click();
      return true;
    }
    if (k === "tab") {
      document.body.classList.toggle("zen");
      return true;
    }
    if (k === "escape") {
      pivotMode = false;
      isolated = null;
      choose([]);
      return true;
    }
    return false;
  }
  return {
    toggle,
    reset,
    inventory,
    update,
    pick,
    sync,
    shortcut,
    box: (names, e) => choose(names, e.ctrlKey || e.shiftKey || e.metaKey),
    all: () => {
      const hidden = new Set(ctx().project.sceneState?.hidden);
      choose(
        [...byName.keys()].filter(
          (n) => !hidden.has(n) && (!isolated || isolated.has(n)),
        ),
      );
    },
    selected: () => selection.slice(),
    parts: () => data?.parts || [],
    show(names, solo = false) {
      isolated = solo ? new Set(names) : null;
      choose(names);
    },
    active: () => enabled,
    live: (s) =>
      document.body.classList.contains("understanding")
        ? {
            ...s,
            assembly: undefined,
            visibleParts: undefined,
            tracks: undefined,
            spin: undefined,
            parts: undefined,
            section: undefined,
          }
        : draft || s,
  };
}
