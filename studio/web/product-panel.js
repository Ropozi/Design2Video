// Drafts are local until the designer saves a profile or accepts a storyboard.
export function productPanel({
  $,
  html,
  api,
  toast,
  ctx,
  editor,
  renderMesh,
  pause,
  commit,
  openDialog,
  modal,
}) {
  const panel = $("productPanel"),
    button = $("understand");
  let draft = null,
    tab = "modules",
    byId,
    byName,
    missing = 0,
    isolate = false,
    seconds = 15,
    competition = false,
    locks;
  const labels = { confirmed: "已确认", pending: "待确认", stale: "已失效" };
  const tabs = {
    info: "档案",
    modules: "模块",
    states: "状态",
    features: "卖点",
  };
  const status = (s) =>
    `<small class="status-${s}">${labels[s] || "待确认"}</small>`;
  const selected = () =>
    editor
      .selected()
      .map((n) => byName.get(n))
      .filter(Boolean);
  const id = () => crypto.randomUUID().slice(0, 12);
  function close() {
    if (!draft) return;
    draft = null;
    panel.hidden = true;
    document.body.classList.remove("understanding");
    button.classList.remove("active");
    if (editor.active()) {
      editor.show([]);
      editor.toggle(false);
    }
  }
  function sync() {
    const el = $("selectionCount");
    if (draft && el)
      el.textContent = "选中 " + editor.selected().length + " 件";
  }
  function preview(members, solo = false) {
    const names = members.map((k) => byId.get(k)).filter(Boolean);
    if (!names.length) return toast("没有对应的可见对象");
    isolate = solo;
    editor.show(names, solo);
    ctx().view.focus(names);
    sync();
  }
  async function open() {
    if (draft) {
      close();
      return;
    }
    const { project, ready } = ctx();
    if (!ready) return toast("请先等待三维模型加载完成");
    pause();
    button.disabled = true;
    try {
      const data = await api("product", { project, action: "analyze" });
      if (ctx().project !== project) return;
      byId = new Map(
        editor
          .parts()
          .filter((p) => !p.hidden)
          .map((p) => [p.uid || p.guid || "mesh:" + p.object, p.object]),
      );
      byName = new Map([...byId].map(([k, n]) => [n, k]));
      draft = data.product;
      missing = data.missing;
      tab = project.product ? "features" : "modules";
      if (
        draft.modules.some((m) => m.status === "stale") ||
        draft.states.some((s) => s.status === "stale")
      ) {
        tab = "modules";
        toast("源模型发生变化。旧绑定已标为失效，请检查后重新确认。");
      }
      locks = new Set(project.shots.filter((s) => s.locked).map((s) => s.id));
      seconds = project.product
        ? Math.max(
            3,
            Math.round(
              project.shots.reduce(
                (t, s) =>
                  t + s.seconds - (s.transition?.frames || 0) / project.fps,
                0,
              ) * 100,
            ) / 100,
          )
        : 15;
      competition = project.shots.some((s) => s.jury);
      if (!editor.active()) editor.toggle(true);
      document.body.classList.add("understanding");
      panel.hidden = false;
      button.classList.add("active");
      editor.show([]);
      ctx().view.focus([]);
      draw();
      renderMesh();
    } catch (e) {
      toast(e.message);
    } finally {
      button.disabled = false;
    }
  }
  button.onclick = open;
  function draw() {
    const count = draft.features.filter((f) => f.status === "confirmed").length;
    panel.innerHTML = `<div class="profileHead"><b>产品理解</b><small>${byId.size} 件 · ${count}/${draft.features.length} 卖点确认</small><button id="exitProfile" title="放弃未保存的草案">×</button></div>
    <div class="tabs">${Object.entries(tabs)
      .map(
        ([k, v]) =>
          `<button data-tab="${k}" class="${k === tab ? "active" : ""}">${v}</button>`,
      )
      .join("")}</div>
    <div class="profileTools"><small id="selectionCount"></small><button id="soloProfile">隔离选中</button><button id="resetProfile">查看全体</button></div>
    ${missing ? `<p class="profileWarn">部分导入 · 缺少 ${missing} 件，确认前请核查。</p>` : ""}
    <div id="profileBody"></div>
    <div class="profileFoot"><div><input aria-label="目标时长" id="profileSeconds" type="number" min="3" max="600" value="${seconds}"> 秒 <select id="profileStyle"><option value="film">产品展示</option><option value="jury">竞赛叙事</option></select></div>
    <div><button class="border" id="saveProfile">保存档案</button><button class="primary" id="planProfile">预览分镜草案</button></div></div>`;
    $("exitProfile").onclick = close;
    $("profileStyle").value = competition ? "jury" : "film";
    $("profileStyle").onchange = (e) =>
      (competition = e.target.value === "jury");
    $("profileSeconds").oninput = (e) => (seconds = +e.target.value);
    panel.querySelectorAll("[data-tab]").forEach(
      (b) =>
        (b.onclick = () => {
          tab = b.dataset.tab;
          draw();
        }),
    );
    $("soloProfile").onclick = () => preview(selected(), true);
    $("resetProfile").onclick = () => {
      isolate = false;
      editor.show([]);
      ctx().view.focus([]);
    };
    $("saveProfile").onclick = () => submit(false);
    $("planProfile").onclick = () => submit(true);
    const box = $("profileBody");
    if (tab === "info") {
      box.innerHTML =
        Object.entries({
          name: "产品名称",
          user: "目标用户",
          scenario: "使用场景",
          problem: "设计问题",
        })
          .map(
            ([key, label]) =>
              `<label>${label}<input data-info="${key}" maxlength="${key === "name" ? 70 : 160}" value="${html(draft[key])}"></label>`,
          )
          .join("") +
        `<h3>保留现有镜头</h3><p>锁定的镜头保留时长和机位，其他镜头将由新草案替换。</p>` +
        ctx()
          .project.shots.map(
            (s, i) =>
              `<label class="lockShot"><input type="checkbox" data-lock="${i}" ${locks.has(s.id) ? "checked" : ""}>${html(s.name)}</label>`,
          )
          .join("");
      box
        .querySelectorAll("[data-info]")
        .forEach(
          (el) => (el.oninput = () => (draft[el.dataset.info] = el.value)),
        );
      box.querySelectorAll("[data-lock]").forEach(
        (el) =>
          (el.onchange = () => {
            const key = ctx().project.shots[el.dataset.lock].id;
            if (el.checked) locks.add(key);
            else locks.delete(key);
          }),
      );
    } else if (tab === "features") features(box);
    else groups(box);
    sync();
  }
  function invalidate(key) {
    for (const f of draft.features)
      if (f.evidence.ids.includes(key)) f.status = "pending";
    if (draft.activeState === key) delete draft.activeState;
  }
  function groups(box) {
    const states = tab === "states",
      list = draft[tab],
      title = states ? "状态" : "模块";
    const options = list
      .filter((m) => m.status === "confirmed")
      .map((m) => `<option value="${html(m.id)}">${html(m.name)}</option>`)
      .join("");
    box.innerHTML = `<p>${states ? "空间分组仅为候选。请确认它们是工作状态、不同方案或独立产品。共用件可属于多个状态。" : "选择候选查看对应对象。用左侧树或框选调整成员，合并和拆分仅修改档案。"}</p>
    ${states ? `<label>各组的关系<select id="stateKind"><option value="unknown">暂未确定</option><option value="states">同一产品的不同状态</option><option value="variants">同一产品的不同方案</option><option value="products">不同的独立产品</option></select></label><label>拍摄与新装配范围<select id="stateScope"><option value="">全部 · 可对照</option>${options}</select></label>` : ""}
    <div class="profileCreate"><input id="groupTitle" maxlength="70" placeholder="新${title}名称"><button class="border" id="groupAdd">用选中件创建</button></div>
    <input id="groupSearch" placeholder="搜索${title} · ${list.length} 组"><div id="groupList"></div>`;
    if (states) {
      $("stateKind").value = draft.stateKind || "unknown";
      $("stateKind").onchange = (e) => (draft.stateKind = e.target.value);
      $("stateScope").value = draft.activeState || "";
      $("stateScope").onchange = (e) => {
        if (e.target.value) {
          draft.activeState = e.target.value;
          preview(list.find((m) => m.id === draft.activeState).members, true);
        } else {
          delete draft.activeState;
          $("resetProfile").click();
        }
      };
    }
    function create(members, name) {
      if (!members.length || !name.trim())
        return toast("请先选中零件并填写名称");
      list.unshift({
        name: name.trim(),
        id: id(),
        members,
        status: "confirmed",
        source: "手动分组",
      });
      draw();
    }
    $("groupAdd").onclick = () => create(selected(), $("groupTitle").value);
    function render() {
      const query = $("groupSearch").value.toLowerCase().trim();
      $("groupList").innerHTML =
        list
          .map((m, i) =>
            m.name.toLowerCase().includes(query)
              ? `<article data-index="${i}">
      <div><button data-op="pick" class="ellipsis" title="${html(m.name)}">${html(m.name)}</button>${status(m.status)}</div>
      <small>${m.members.length} 件 · ${html(m.source || "模型分析")}</small>
      <div><button data-op="confirm">${m.status === "confirmed" ? "撤销确认" : "确认"}</button><button data-op="edit">改名</button><button data-op="replace">替换</button><button data-op="merge">并入</button><button data-op="split">拆分</button><button data-op="delete">移除</button></div></article>`
              : "",
          )
          .join("") || "<p>没有匹配的候选。可框选后手动创建。</p>";
    }
    $("groupSearch").oninput = render;
    render();
    $("groupList").onclick = (e) => {
      const b = e.target.closest("[data-op]");
      if (!b) return;
      const i = +b.closest("article").dataset.index,
        m = list[i],
        op = b.dataset.op;
      const keys = selected();
      if (op === "pick") return preview(m.members, isolate);
      if (op === "edit") {
        const name = prompt("修改" + title + "名称", m.name);
        if (!name?.trim()) return;
        m.name = name.trim().slice(0, 80);
      } else if (op === "confirm") {
        if (!m.members.every((k) => byId.has(k)))
          return toast("有成员缺失，请先替换");
        m.status = m.status === "confirmed" ? "pending" : "confirmed";
        if (m.status !== "confirmed") invalidate(m.id);
      } else if (op === "delete") {
        invalidate(m.id);
        list.splice(i, 1);
      } else {
        if (!keys.length) return toast("请先选择零件");
        if (op === "split") {
          const keep = new Set(keys),
            subset = m.members.filter((k) => keep.has(k));
          if (!subset.length || subset.length === m.members.length)
            return toast("请选择本组的一部分零件");
          m.members = m.members.filter((k) => !keep.has(k));
          m.source = "人工调整";
          invalidate(m.id);
          return create(subset, m.name + " · 2");
        }
        m.members =
          op === "merge" ? [...new Set([...m.members, ...keys])] : keys;
        m.source = "人工调整";
        m.status = "confirmed";
        invalidate(m.id);
      }
      const top = box.scrollTop;
      draw();
      $("profileBody").scrollTop = top;
    };
  }
  function features(box) {
    const list = draft.features;
    box.innerHTML = `<p>只为确认过的目标生成卖点镜头。模型外的性能声明可作为备注保留。</p><div id="claims"></div><button id="newClaim" class="border">＋ 添加卖点</button>`;
    $("newClaim").onclick = () => {
      list.push({
        id: id(),
        claim: "",
        status: "pending",
        intent: "detail",
        evidence: { kind: "text", ids: [] },
      });
      draw();
      $("claims").lastChild.querySelector("input").focus();
    };
    list.forEach((f, i) => {
      const el = document.createElement("article"),
        ev = f.evidence;
      const options = (group) =>
        group
          .filter((m) => m.status === "confirmed")
          .map(
            (m) =>
              `<option value="${html(m.id)}">${html(m.name)} · ${m.members.length} 件</option>`,
          )
          .join("");
      el.innerHTML = `<div><small>卖点 ${i + 1}</small>${status(f.status)}</div>
     <input aria-label="卖点 ${i + 1}" maxlength="80" placeholder="例如  旋钮边缘采用滚花" value="${html(f.claim)}">
     <select class="evidence"><option value="module">功能模块</option><option value="part">选中零件</option><option value="state">两组状态对照</option><option value="whole">整机</option><option value="text">仅备注 · 不出片</option></select>
     <section></section><select class="intent" aria-label="拍摄意图"><option value="detail">局部特写</option><option value="overview">整机中展示</option></select><div><button data-bind>确认绑定</button><button data-view>定位</button><button data-remove>删除</button></div>`;
      $("claims").append(el);
      const text = el.querySelector("input"),
        kind = el.querySelector(".evidence"),
        area = el.querySelector("section");
      function pending() {
        f.status = "pending";
        panel.querySelector(".profileHead small").textContent =
          byId.size +
          " 件 · " +
          list.filter((v) => v.status === "confirmed").length +
          "/" +
          list.length +
          " 卖点确认";
        el.querySelector("div").lastElementChild.textContent = "待确认";
        el.querySelector("div").lastElementChild.className = "status-pending";
      }
      text.oninput = () => {
        f.claim = text.value;
        pending();
      };
      const intent = el.querySelector(".intent");
      intent.value = f.intent === "overview" ? "overview" : "detail";
      intent.onchange = () => {
        f.intent = intent.value;
        pending();
      };
      function targets() {
        intent.hidden = !["module", "part"].includes(ev.kind);
        const group = ev.kind === "module" ? draft.modules : draft.states;
        if (["module", "state"].includes(ev.kind)) {
          area.innerHTML = Array.from(
            { length: ev.kind === "state" ? 2 : 1 },
            () =>
              `<select class="target"><option value="">选择已确认的目标</option>${options(group)}</select>`,
          ).join("");
          area.querySelectorAll("select").forEach((sel, n) => {
            sel.value = ev.ids[n] || "";
            sel.onchange = () => {
              pending();
              ev.ids = Array.from(
                area.querySelectorAll("select"),
                (x) => x.value,
              );
            };
          });
        } else if (ev.kind === "part")
          area.innerHTML = `<small>已绑定 ${ev.ids.length} 件 · 确认时使用当前选择</small>`;
        else area.replaceChildren();
      }
      kind.value = ev.kind;
      kind.onchange = () => {
        ev.kind = kind.value;
        ev.ids = [];
        pending();
        targets();
      };
      targets();
      el.querySelector("[data-view]").onclick = () => {
        if (ev.kind === "whole") return $("resetProfile").click();
        const group = ev.kind === "module" ? draft.modules : draft.states;
        preview(
          ev.kind === "part"
            ? ev.ids
            : group
                .filter((m) => ev.ids.includes(m.id))
                .flatMap((m) => m.members),
        );
      };
      el.querySelector("[data-remove]").onclick = () => {
        list.splice(i, 1);
        draw();
      };
      el.querySelector("[data-bind]").onclick = () => {
        if (!text.value.trim()) return toast("请填写卖点");
        if (ev.kind === "text") return toast("备注不会作为视觉证据");
        if (ev.kind === "part") ev.ids = selected();
        const opts = Array.from(area.querySelectorAll("select"));
        if (opts.length) ev.ids = opts.map((o) => o.value);
        if (
          (ev.kind !== "whole" && !ev.ids.length) ||
          ev.ids.includes("") ||
          new Set(ev.ids).size !== ev.ids.length
        )
          return toast("请先选择不同的有效目标");
        f.status = "confirmed";
        f.source = "设计师确认";
        f.intent =
          ev.kind === "state"
            ? "compare"
            : ev.kind === "whole"
              ? "overview"
              : intent.value;
        const top = box.scrollTop;
        draw();
        $("profileBody").scrollTop = top;
      };
    });
  }
  async function submit(plan) {
    const project = structuredClone(ctx().project);
    project.product = structuredClone(draft);
    for (const f of project.product.features)
      if (f.status !== "confirmed")
        f.evidence.ids = [...new Set(f.evidence.ids.filter(Boolean))];
    project.schemaVersion = 2;
    for (const s of project.shots) {
      if (locks.has(s.id)) s.locked = true;
      else delete s.locked;
    }
    try {
      const data = await api("product", {
        action: plan ? "plan" : "save",
        project,
        seconds,
        competition,
      });
      if (!draft) return;
      async function apply() {
        const old = !ctx().project.product;
        if (modal.open) modal.close();
        close();
        await commit(data.project, old, plan);
        toast(old ? "已另存为新版工程，旧工程保留" : "已应用，可撤销");
      }
      if (!plan) return await apply();
      const rows = data.project.shots
        .map(
          (s, n) =>
            `<div class="proposal"><em>${n + 1}</em><span>${html(s.name)}<small>${html(s.locked ? "保留锁定镜头" : s.reason || "整机展示")}</small></span><b>${s.seconds.toFixed(2)} s</b></div>`,
        )
        .join("");
      const issues = data.skipped
        .map(
          (f) =>
            `<p class="profileWarn">跳过 · ${html(f.claim)}　${html(f.reason)}</p>`,
        )
        .join("");
      openDialog(
        "proposal",
        "卖点分镜草案",
        `${rows}${issues}<p class="note">应用后替换未锁定分镜。状态对照采用切镜，不推断机构运动。</p><div class="dialogActions"><button data-action="close">返回</button><button id="applyProfile" class="primary">应用分镜</button></div>`,
      );
      $("applyProfile").onclick = apply;
    } catch (e) {
      toast(e.message);
    }
  }
  return { open, close, sync, active: () => !!draft };
}
