// Templates create a separate project. Briefs and shot changes are undoable.
const templates = {
  "product-profile": ["产品理解", "Dial · 卖点与零件绑定"],
  competition: ["竞赛叙事", "Dial · 剖切、尺寸、CMF"],
  listening: ["真实空间", "Orris · 听音室与光线变化"],
  annotated: ["技术标注", "Dial · 引线、尺寸与信号路径"],
  studio: ["摄影棚", "Dial · 材质、景深与转场"],
  workspace: ["爆炸与组装", "Dial · 多轨与装配时序"],
  orris: ["材质特写", "Orris · 内置环境光"],
  assembly: ["散件自组装", "Dial · 逐件落位"],
  dial: ["拆装演示", "Dial · 结构展开"],
};
export const featureNames = (project, s) =>
  [
    project.space && (project.space.set === "study" ? "书房" : "听音室"),
    s.jury && "竞赛",
    s.section && "剖切",
    s.lineup && "CMF",
    s.overlays?.length && "标注",
    s.chapter && "章标题",
    s.spin && "旋转",
    s.parts && "展开",
    s.focus && "焦点",
    s.transition && "转场",
    s.framing && "构图复核",
  ].filter(Boolean);
export function directorPanel({
  $,
  api,
  openDialog,
  modal,
  html,
  opts,
  icon,
  toast,
  ctx,
  replace,
  newDraft,
  proof,
}) {
  const val = (id) => $(id).value.trim();
  function bind(id, run) {
    const b = $(id);
    b.onclick = async () => {
      b.disabled = true;
      try {
        await run();
      } catch (e) {
        toast(e.message);
      } finally {
        b.disabled = false;
      }
    };
  }
  function open() {
    const { project, parts } = ctx();
    openDialog(
      "director",
      "导演与模板",
      `
    <div class="seg filmTabs"><button id="planTab" class="active">使用当前模型</button><button id="templateTab">打开示例工程</button></div>
    <section id="planForm">
    <button class="border" id="openProduct" style="width:100%;margin-bottom:16px">产品理解 · 确认模块与卖点</button>
    <label class="row">影片类型<select id="filmType">${opts({ product: "产品展示", competition: "工业设计竞赛", listening: "空间 · 听音室", study: "空间 · 书房" }, project.space?.set || "product")}</select></label>
    <label class="row">产品名称<input maxlength="32" id="planTitle" value="${html(project.name.slice(0, 32))}"></label>
    <label class="row">目标时长（秒）<input id="planDuration" type="number" min="6" max="180" value="30"></label>
    <label class="row" id="lengthRow" hidden>产品最长边（米）<input type="number" step=".01" id="productLength" placeholder="填写实际尺寸" value="${project.space?.long_edge_m || ""}"></label>
    <label class="row">设计问题<input maxlength="80" id="problem" placeholder="要解决什么问题"></label>
    <label class="row">设计回应<input maxlength="80" id="solution" placeholder="产品如何回应"></label>
    <label class="row">优先零件<select id="planPart"><option value="">自动选择</option>${parts.map((n) => `<option value="${html(n)}">${html(n)}</option>`).join("")}</select></label>
    <label class="row" id="partNote">展示重点<input id="feature" maxlength="60" placeholder="要说明的功能或结构"></label>
    <p class="note" id="instructions"></p>
    <p class="note">生成后替换当前分镜，可撤销。先检查分镜实渲，再导出成片。</p>
    <div class="dialogActions"><button data-action="close">取消</button><button class="primary" id="makePlan">生成分镜</button></div></section>
    <section hidden id="templateGrid">
    ${Object.entries(templates)
      .map(
        ([id, [title, note]]) =>
          `<button class="border" id="tpl-${id}"><b>${title}</b><small>${note}</small></button>`,
      )
      .join("")}
    <p class="note">示例将另存为新项目，当前工程会保留。</p></section>`,
    );
    $("openProduct").onclick = () => {
      modal.close();
      $("understand").click();
    };
    function select(template) {
      $("planForm").hidden = template;
      $("templateGrid").hidden = !template;
      $("planTab").classList.toggle("active", !template);
      $("templateTab").classList.toggle("active", template);
    }
    $("planTab").onclick = () => select(false);
    $("templateTab").onclick = () => select(true);
    for (const [id, [name]] of Object.entries(templates)) {
      bind("tpl-" + id, async () => {
        const p = await api("template", { template: id });
        if (p.name === p.model) p.name = name + " · " + p.model;
        if (modal.open && $("templateGrid")) await newDraft(p);
      });
    }
    function hint() {
      const mode = val("filmType"),
        room = ["listening", "study"].includes(mode);
      $("lengthRow").hidden = !room;
      $("instructions").textContent =
        mode === "competition"
          ? "请填写设计问题和回应。选择优先零件会添加动态剖切镜头。"
          : room
            ? "按实际尺寸搭建空间。" +
              (mode === "study"
                ? "书房适合最长边 0.6–2.4 米。"
                : "听音室适合最长边 0.12–0.85 米。")
            : "自动分镜保留构图目标、细节说明和字幕。";
    }
    if (project.product) {
      $("planForm").innerHTML =
        '<p class="note">此工程已绑定产品档案。请在产品理解中调整确认状态、影片类型和时长。</p><button class="primary" id="resumeProfile">打开产品理解</button>';
      $("resumeProfile").onclick = () => {
        modal.close();
        $("understand").click();
      };
      return;
    }
    $("filmType").onchange = hint;
    hint();
    bind("makePlan", async () => {
      const kind = val("filmType"),
        part = val("planPart"),
        feature = val("feature");
      const brief = { title: val("planTitle") };
      if (!brief.title) throw Error("请填写产品名称");
      if (kind === "competition") {
        Object.assign(brief, {
          problem: val("problem"),
          solution: val("solution"),
        });
        if (!brief.problem || !brief.solution)
          throw Error("竞赛分镜需要设计问题和回应");
        if (part)
          brief.section = {
            axis: "y",
            side: "low",
            travel: [0, 0.65],
            targets: [part],
          };
        if (feature) brief[part ? "section_note" : "idea"] = feature;
      } else {
        if (val("problem")) brief.problem = val("problem");
        if (val("solution")) brief.concept = val("solution");
        if (part || feature)
          brief.features = [
            { text: feature || part, ...(part ? { part } : {}) },
          ];
      }
      const p = await api("director", {
        project,
        kind,
        brief,
        seconds: +val("planDuration"),
        length: +val("productLength"),
      });
      if (modal.open && $("makePlan")) replace(p, 0);
    });
  }
  function settings() {
    const { project, s, i, parts } = ctx();
    const cut = s.section,
      entry = s.jury || s.chapter,
      overlays = s.overlays || [];
    const list = Array.from(new Set([...(cut?.targets || []), ...parts]));
    const canCut = !(s.parts || s.spin || s.tracks || s.assembly || s.lineup);
    const select = (active) =>
      list
        .map(
          (n) =>
            `<option value="${html(n)}" ${n === active ? "selected" : ""}>${html(n)}</option>`,
        )
        .join("");
    const fields = `<label class="row">标题<input id="storyTitle" value="${html(entry?.title || "")}"></label>
    <label class="row">说明<input id="storyNote" value="${html(entry?.note || "")}"></label>`;
    openDialog(
      "shotSettings",
      "导演参数 · " + s.name,
      `
   <p class="note">${html(featureNames(project, s).join(" · ") || "基础镜头")}　${s.framing ? html("构图目标 " + (s.framing.part || "整机")) : ""}</p>
   ${entry ? fields : ""}
   ${
     i && !s.assembly
       ? `<label class="row">入场转场<select id="transitionType">${opts({ none: "直接切换", dissolve: "叠化", wipe: "擦除" }, s.transition?.type || "none")}</select></label>
   <label class="row" id="trLength">重叠帧数<input id="transitionFrames" type="number" min="1" step="1" value="${s.transition?.frames ?? Math.max(1, Math.round(project.fps / 3))}"></label>`
       : ""
   }
   ${
     s.lineup
       ? `<h3>CMF 方案 · 名称与主色</h3>${s.lineup
           .map((v, j) => {
             const spec = Object.values(v.materials)[0];
             return `<label class="row"><input id="variant${j}" value="${html(v.name)}"><input type="color" id="tone${j}" style="width:70px" value="${spec.color || "#888888"}"></label>`;
           })
           .join("")}`
       : ""
   }
   ${project.space ? `<label class="row">日光（起 / 止）<span>${[0, 1].map((k) => `<input id="sun${k}" style="width:75px" type="number" min="0" max="1" step=".05" value="${s.daylight?.[k] ?? 1}">`).join("")}</span></label>` : ""}
   <h3>动态剖切</h3>
   <label class="row">剖切对象<select id="cutPart"><option value="">关闭</option>${cut?.targets.length > 1 ? '<option selected value="*">保留原有多个目标</option>' : ""}${select(cut?.targets.length === 1 ? cut.targets[0] : null)}</select></label>
   <div id="cutOptions">
   <label class="row">切面法向<select id="cutAxis">${opts({ x: "X", y: "Y", z: "Z" }, cut?.axis || "y")}</select></label>
   <label class="row">起止比例<span>${[0, 1].map((k) => `<input id="travel${k}" style="width:75px" type="number" min="-.25" max="1.25" step=".05" value="${cut?.travel[k] ?? (k ? 0.68 : 0)}">`).join("")}</span></label></div>
   <h3>技术标注</h3><div id="overlayList"></div>
   <label class="row">添加<select id="overlayType">${opts({ none: "不添加", callout: "零件引线", dimension: "尺寸参考", subtitle: "字幕" }, "none")}</select></label>
   <label class="row" id="targetRow">目标<select id="overlayTarget">${select("")}</select></label>
   <label class="row" id="axisRow">方向<select id="overlayAxis"><option>x</option><option>y</option><option>z</option></select></label>
   <label class="row" id="textRow">内容<input id="overlayText" maxlength="72"></label>
   <p class="note">室内环境、剖切、文字与标注请用 Blender 试渲确认。试渲使用已应用的参数。</p>
   <div class="dialogActions"><button id="proofNow">试渲本镜</button><button data-action="close">取消</button><button class="primary" id="acceptShot">应用参数</button></div>`,
    );
    if (!canCut) $("cutPart").disabled = true;
    if (s.lineup) $("overlayType").disabled = true;
    const removed = new Set();
    function renderList() {
      $("overlayList").innerHTML = overlays
        .map(
          (o, n) =>
            `<div class="row"><span class="ellipsis">${html(o.text || o.target || o.type)}</span><button data-hide="${n}">${removed.has(n) ? "恢复" : "移除"}</button></div>`,
        )
        .join("");
    }
    renderList();
    $("overlayList").onclick = (e) => {
      const b = e.target.closest("[data-hide]");
      if (!b) return;
      const n = +b.dataset.hide;
      if (removed.has(n)) removed.delete(n);
      else removed.add(n);
      renderList();
    };
    const show = () => {
      if ($("trLength"))
        $("trLength").hidden = val("transitionType") === "none";
      $("cutOptions").hidden = !val("cutPart");
      const type = val("overlayType");
      $("targetRow").hidden = !["dimension", "callout"].includes(type);
      $("axisRow").hidden = type !== "dimension";
      $("textRow").hidden = type === "none" || type === "dimension";
    };
    if ($("transitionType")) $("transitionType").onchange = show;
    $("overlayType").onchange = $("cutPart").onchange = show;
    show();
    bind("proofNow", proof);
    bind("acceptShot", async () => {
      const p = structuredClone(project),
        draft = p.shots[i];
      if (entry) {
        const title = draft.jury || draft.chapter;
        title.title = val("storyTitle");
        if (val("storyNote")) title.note = val("storyNote");
        else delete title.note;
      }
      if ($("transitionType")) {
        if (val("transitionType") === "none") delete draft.transition;
        else
          draft.transition = {
            ...draft.transition,
            type: val("transitionType"),
            frames: $("transitionFrames").valueAsNumber,
          };
      }
      draft.lineup?.forEach((v, j) => {
        v.name = val("variant" + j);
        const spec = Object.values(v.materials)[0];
        if (val("tone" + j) !== (spec.color || "#888888").toLowerCase())
          spec.color = val("tone" + j);
      });
      if (project.space) {
        const values = [+$("sun0").value, +$("sun1").value];
        if (s.daylight || values.some((v) => v !== 1)) draft.daylight = values;
      }
      const target = val("cutPart");
      if (target) {
        draft.section = {
          ...cut,
          targets: target === "*" ? cut.targets : [target],
          axis: val("cutAxis"),
          travel: [0, 1].map((k) => $("travel" + k).valueAsNumber),
        };
        if (!cut) draft.section.side = "low";
      } else delete draft.section;
      const list = overlays.filter((_, n) => !removed.has(n));
      const type = val("overlayType");
      if (type !== "none") {
        const item = { type, text: val("overlayText") };
        if (type !== "subtitle") item.target = val("overlayTarget");
        if (type === "dimension") item.axis = val("overlayAxis");
        list.push(item);
      }
      if (list.length || s.overlays) draft.overlays = list;
      const checked = await api("check", p);
      if (modal.open && $("acceptShot")) replace(checked.project, i);
    });
  }
  return { open, settings };
}
