import { kitDialog } from "./kit.js";
export function transfer({
  $,
  api,
  btn,
  token,
  opts,
  dialog,
  toast,
  copy,
  html,
  icon,
  openDialog,
  modal,
  boot,
  persist,
  change,
  state,
  newProject,
  newDraft,
}) {
  async function projectMenu() {
    await persist(true);
    const info = await api("status");
    const { project, id } = state();
    openDialog(
      "project",
      "项目管理",
      `<label class="row">项目名称<input maxlength="70" id="rename" value="${html(project.name)}"></label>
 <div class="inline wrap">${btn("Plus", "新建项目", "new", "border") + btn("Copy", "另存副本", "cloneProject", "border") + btn("Save", "保存", "rename", "border")}</div>
 <div class="inline wrap" style="margin:14px 0 20px">${btn("FileDown", "下载工程 JSON", "down", "border") + btn("FileUp", "打开工程或模型", "up", "border")}</div>
 <div class="inline wrap" style="margin:10px 0 16px"><button class="border" id="bundle">导出 CLI 工程包</button><small>${["demo", "orris"].includes(project.model) ? "包含工程 JSON" : "包含原始模型，请谨慎分享"}</small></div>
 <h3 style="margin-bottom:10px">本机项目</h3>
 ${info.projects.map((item) => `<div class="dlgitem"><div class="row"><b class="ellipsis">${html(item.name)}</b>${item.id === id ? "<em>当前</em>" : btn("FolderOpen", "打开", "open:" + item.id)}</div><small>${new Date(item.time * 1000).toLocaleString()}</small></div>`).join("")}
 <p class="note" style="overflow-wrap:anywhere">本机目录 · ${html(info.location)}<br>导入模型保存在本机，工程 JSON 通过编号引用它。换电脑后需先导入同一模型。</p><div class="dialogActions"><button class="border" data-action="quit">退出本地工作台</button></div>`,
    );
    $("bundle").onclick = async (e) => {
      const button = e.currentTarget;
      button.disabled = true;
      try {
        const { url } = await api("bundle", { project });
        const link = document.createElement("a");
        link.download = "project.zip";
        link.href = url;
        link.click();
        toast("工程包已准备好，解压后用 CLI 打开 project.json");
      } catch (err) {
        toast(err.message);
      } finally {
        button.disabled = false;
      }
    };
  }
  $("project").onclick = projectMenu;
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
        ? `<p style="color:var(--warn)">缺失 ${failed} 件 · ${html(hint)}</p>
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
        new Blob([JSON.stringify(report, null, 2)], {
          type: "application/json",
        }),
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
      `<button class="border" id="drop" data-action="choose">${icon("Upload")}<b>选择或拖入模型</b><small>STL　3MF　3DM　GLB　OBJ</small></button><div class="sourceKinds"><p><b>多件装配</b><small>多选 STL 或单个 3MF Core · 可附说明书</small></p><p><b>单个模型</b><small>3DM ≤ 2 GiB · 自包含 GLB 或无 MTL 的 OBJ ≤ 150 MiB</small></p></div>
      <label class="row">3DM 缺失网格<select id="meshQuality">${opts(meshLabels, "standard")}</select></label>
      <p class="note">优先读取已有网格。可通过本机已授权的 Rhino 8 自动补齐缺失网格，源文件保持不变。</p>
      <p class="note">仅导入可信模型。文件保留在本机，导入将新建项目。</p>`,
    );
    $("drop").ondragover = (e) => e.preventDefault();
    $("drop").ondrop = (e) => {
      e.preventDefault();
      chooseModels([...e.dataTransfer.files]);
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
      if (dialog() !== "loading" || !modal.open) return;
      await newProject(
        data.key,
        file.name.replace(/\.[^.]+$/, "").slice(0, 70),
      );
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
      if (dialog() !== "loading" || !modal.open) return;
      if (err.report) return diagnosis(err.report, file, quality);
      importModel();
      toast(err.message);
    }
  }
  function chooseModels(files) {
    if (!files.length) return;
    if (files.length > 1 || /\.(3mf|stl)$/i.test(files[0].name))
      return kitDialog(files, {
        openDialog,
        html,
        transmit,
        newProject,
        modal,
        toast,
      });
    return upload(files[0]);
  }
  $("file").onchange = async (e) => {
    const files = [...e.target.files];
    e.target.value = "";
    await chooseModels(files);
  };
  $("projectFile").onchange = async (e) => {
    const f = e.target.files[0];
    e.target.value = "";
    if (!f) return;
    try {
      if (/\.(3dm|obj|glb|stl|3mf)$/i.test(f.name)) return chooseModels([f]);
      const p = JSON.parse(await f.text());
      await openJson(p);
    } catch (err) {
      toast("无法打开 Studio 项目。" + err.message);
    }
  };
  async function openJson(p) {
    const builtin = ["demo", "orris"].includes(p.model);
    const local = /^[0-9a-f]{32}$/.test(p.model);
    if (builtin || local) {
      try {
        const { project } = await api("check", p);
        return await newDraft(project);
      } catch (e) {
        if (!local || !e.message.includes("本机缺少")) throw e;
      }
    }
    if (typeof p.model !== "string" || !p.model)
      throw Error("请选择含模型和分镜的工程文件");
    if (!local && !/\.(glb|obj|3dm)$/i.test(p.model))
      throw Error("请先将外部模型转换为自包含 GLB、OBJ 或 3DM");
    openDialog(
      "relink",
      "关联本地源模型",
      `<p class="note">工程引用了 ${html(p.model.split(/[\\/]/).at(-1))}。请选择对应的原始模型。不会自动访问 JSON 中的文件路径。</p><input id="bindFile" type="file" accept=".glb,.obj,.3dm"><p class="note">请核对模型和零件名称。仅在本机创建副本，保留原始分镜。</p>`,
    );
    $("bindFile").onchange = async () => {
      const file = $("bindFile").files[0];
      if (!file) return;
      try {
        const ext = file.name.split(".").pop().toLowerCase();
        if (!["glb", "obj", "3dm"].includes(ext))
          throw Error("请选择 GLB、OBJ 或 3DM");
        if (!local && !p.model.toLowerCase().endsWith("." + ext))
          throw Error("文件扩展名不一致");
        openDialog(
          "loading",
          "关联模型",
          '<progress id="uploadMeter" max="100"></progress><p id="uploadStatus">正在校验模型…</p>',
        );
        const partial = ext === "3dm" && p.rhino?.partial === true;
        if (
          partial &&
          !confirm(
            "原工程允许部分导入。继续将可能缺少部分 Rhino 零件，是否继续？",
          )
        )
          return modal.close();
        const data = await transmit(
          file,
          ext,
          p.rhino?.quality || "standard",
          partial,
        );
        if (local && p.model !== data.key)
          throw Error("文件或网格设置与原工程的模型编号不匹配");
        if (!modal.open || dialog() !== "loading") return;
        const response = await api("check", { ...p, model: data.key });
        await newDraft(response.project);
      } catch (e) {
        toast(e.message);
      }
    };
  }
  async function action(k, arg) {
    const { project } = state();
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
      const valid = await api("check", p);
      if (!(await persist(true))) return;
      modal.close();
      boot(valid.project, arg);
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
  }
  return { action, diagnosis };
}
