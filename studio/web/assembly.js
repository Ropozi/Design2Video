// The dialog edits a draft. Only applying it replaces the existing timeline.
export function assemblyDialog({
  api,
  openDialog,
  endBtns,
  project,
  html,
  icon,
  apply,
  toast,
}) {
  const get = (id) => document.getElementById(id);
  const directionNames = {
    "-Z": "从上向下 ↓",
    "+X": "从左向右 →",
    "-X": "从右向左 ←",
    "+Y": "从前向后",
    "-Y": "从后向前",
  };
  const existing = project.shots.find((s) => s.assembly)?.assembly;
  const directions = new Map();
  let order = [],
    base,
    items,
    dragged = null;
  const move = (i, j) => {
    if (i === j || j < 0 || j >= order.length) return;
    order.splice(j, 0, ...order.splice(i, 1));
    draw();
  };
  function draw() {
    const list = get("assemblyRows");
    list.replaceChildren();
    order.forEach((key, i) => {
      const part = items.get(key);
      const row = document.createElement("div");
      row.className = "assemblyRow";
      row.draggable = true;
      row.dataset.group = key;
      row.innerHTML = `${icon("GripVertical")}<em>${String(i + 1).padStart(2, "0")}</em><b class="ellipsis" title="${html(part.name)}">${html(part.name)}</b>
       <select aria-label="${html(part.name)}的进件方向"></select>
       <button title="上移">${icon("ArrowUp")}</button><button title="下移">${icon("ArrowDown")}</button>`;
      const sel = row.querySelector("select");
      for (const [v, title] of Object.entries(directionNames))
        sel.add(new Option(title, v));
      sel.value = directions.get(key) || "-Z";
      sel.onchange = () => directions.set(key, sel.value);
      const [up, down] = row.querySelectorAll("button");
      up.disabled = i === 0;
      down.disabled = i === order.length - 1;
      up.onclick = () => move(i, i - 1);
      down.onclick = () => move(i, i + 1);
      row.ondragstart = (e) => {
        dragged = i;
        e.dataTransfer.setData("text/plain", key);
        e.dataTransfer.effectAllowed = "move";
      };
      row.ondragover = (e) => {
        if (dragged !== null) {
          e.preventDefault();
          row.classList.add("over");
        }
      };
      row.ondragleave = () => row.classList.remove("over");
      row.ondragend = () => {
        dragged = null;
        row.classList.remove("over");
      };
      row.ondrop = (e) => {
        e.preventDefault();
        if (dragged !== null) move(dragged, i);
        dragged = null;
      };
      list.append(row);
    });
    get("assemblyCount").textContent = order.length + " 组";
  }
  async function open() {
    openDialog(
      "assembly",
      "生成散件自组装",
      '<p class="note" id="readingParts">正在读取模型与装配位姿…</p>',
    );
    let groups;
    try {
      groups = await api("assembly", { model: project.model, inspect: true });
    } catch (e) {
      if (get("readingParts")) get("readingParts").textContent = e.message;
      return;
    }
    if (!get("readingParts") || !get("modal").open) return;
    items = new Map(groups.map((p) => [p.id, p]));
    base = items.has(existing?.base) ? existing.base : groups[0].id;
    order = groups.map((g) => g.id).filter((k) => k !== base);
    if (
      existing &&
      existing.order.length === order.length &&
      existing.order.every((k) => order.includes(k))
    ) {
      order = existing.order.slice();
      for (const k of order) directions.set(k, existing.tracks[k].direction);
    }
    const duration = existing
      ? project.shots.reduce((t, s) => t + s.seconds, 0)
      : Math.max(9, Math.ceil((order.length * 12) / project.fps + 3.2));
    openDialog(
      "assembly",
      "生成散件自组装",
      `<label class="row">固定底座<select id="assemblyBase"></select></label>
      <label class="row">总时长（秒）<input type="number" min="3" max="1500" step="0.1" id="assemblySeconds" value="${+duration.toFixed(3)}"></label>
      <div class="row">拖动排序 · 进件方向<em id="assemblyCount"></em></div>
      <div id="assemblyRows"></div><p class="note">含收尾整机特写。应用后替换当前分镜，可撤销。顺序为展示建议，未进行装配工艺或碰撞验证。</p>
      ${endBtns(existing ? "应用装配顺序" : "生成并预览", "buildAssembly")}`,
    );
    const chooser = get("assemblyBase");
    for (const g of groups)
      chooser.add(new Option(g.name + " · " + g.count + " 件", g.id));
    chooser.value = base;
    chooser.onchange = () => {
      const next = chooser.value;
      order = order.map((k) => (k === next ? base : k));
      base = next;
      draw();
    };
    draw();
    const button = get("dialogBody").querySelector(
      '[data-action="buildAssembly"]',
    );
    button.onclick = async () => {
      button.disabled = true;
      try {
        const shots = await api("assembly", {
          model: project.model,
          aspect: project.size[0] / project.size[1],
          base,
          order,
          directions: Object.fromEntries(directions),
          fps: project.fps,
          seconds: +get("assemblySeconds").value,
        });
        if (!button.isConnected || !get("modal").open) return;
        get("modal").close();
        apply(shots);
      } catch (err) {
        toast(err.message);
      } finally {
        button.disabled = false;
      }
    };
  }
  return open();
}
