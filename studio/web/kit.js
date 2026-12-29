const $ = (id) => document.getElementById(id);
export const manuals = new Map();
export const cloudMarkup = `<div id="cloudBox" hidden>
<label>服务地址 · HTTPS Base URL<input id="endpoint" placeholder="https://api.example.com/v1" autocomplete="off"></label>
<label>API Key · 留空读取对应地址的 Windows 凭据<input id="secret" type="password" autocomplete="off"></label>
<label>模型名称<input id="modelId" list="models" autocomplete="off"></label><datalist id="models"></datalist>
<div class="inline"><button class="border" id="modelsBtn">测试 / 获取模型</button><button class="border" id="saveKey">保存凭据</button><button class="border" id="deleteKey">删除凭据</button></div><small id="connection">仅支持兼容 OpenAI Chat Completions 的服务。生成可能收费。</small></div>`;
export function cloudControls(engine, api) {
  const box = $("cloudBox"),
    url = $("endpoint"),
    model = $("modelId"),
    secret = $("secret"),
    status = $("connection");
  url.value = localStorage.getItem("apiEndpoint") || "";
  model.value = localStorage.getItem("apiModel") || "";
  url.oninput = () => {
    secret.value = "";
    model.value = "";
    status.textContent = "地址已更改，请重新填写";
  };
  engine.onchange = () => (box.hidden = engine.value !== "cloud");
  function config() {
    return {
      url: url.value.trim(),
      model: model.value.trim(),
      key: secret.value,
    };
  }
  for (const [id, action] of [
    ["modelsBtn", "models"],
    ["saveKey", "save"],
    ["deleteKey", "delete"],
  ]) {
    $(id).onclick = async (e) => {
      const b = e.currentTarget,
        c = config();
      if (
        !confirm(
          {
            models: "将用密钥请求模型列表",
            save: "保存或覆盖此地址的 Windows 凭据",
            delete: "删除此地址的 Windows 凭据",
          }[action] +
            "\n" +
            c.url,
        )
      )
        return;
      b.disabled = true;
      try {
        const r = await api("gateway", { action, cloud: c });
        if (action === "models") {
          $("models")?.replaceChildren(
            ...r.models.map((x) => new Option(x, x)),
          );
          if (!model.value) model.value = r.models[0] || "";
          status.textContent = "连接成功 · " + r.models.length + " 个模型";
        } else {
          secret.value = "";
          status.textContent =
            action === "save" ? "已保存至 Windows" : "已删除凭据";
        }
        localStorage.setItem("apiEndpoint", c.url);
      } catch (err) {
        status.textContent = err.message;
      } finally {
        b.disabled = false;
      }
    };
  }
  return (text, names) => {
    if (engine.value !== "cloud") return undefined;
    const c = config();
    if (!c.url || !c.model) throw Error("请填写服务地址与模型名");
    const endpoint = new URL(c.url);
    if (
      endpoint.protocol !== "https:" ||
      endpoint.username ||
      endpoint.password ||
      endpoint.search ||
      endpoint.hash
    )
      throw Error("请填写不含凭据或查询参数的 HTTPS 地址");
    if (
      !confirm(
        "将发送到 " +
          c.url +
          " · " +
          c.model +
          "，可能收费。确认发送以下文字和编号？\n" +
          text +
          "\n" +
          JSON.stringify(names),
      )
    )
      throw Error("已取消发送");
    localStorage.setItem("apiEndpoint", c.url);
    localStorage.setItem("apiModel", c.model);
    return { ...c, consent: true };
  };
}
export async function readDoc(file) {
  if (!file) return "";
  if (file.size > 10 * 1024 ** 2) throw Error("说明文件上限 10 MiB");
  const response = await fetch("/api/manual", {
    method: "POST",
    headers: {
      "X-Studio": document.querySelector("meta[name=studio]").content,
      "X-Document": file.name.split(".").pop().toLowerCase(),
    },
    body: file,
  });
  const r = await response.json();
  if (!response.ok) throw Error(r.error || "读取失败");
  return r.text;
}
export function kitDialog(
  files,
  { openDialog, html, transmit, newProject, modal, toast },
) {
  const mf = files.length === 1 && /\.3mf$/i.test(files[0].name);
  if (!mf && !files.every((f) => /\.stl$/i.test(f.name)))
    return toast("多选仅支持同一组 STL，3MF 请单独导入");
  if (
    files.length > 500 ||
    files.reduce((n, f) => n + f.size, 0) > 149 * 1024 ** 2
  )
    return toast("最多 500 个文件，合计 149 MiB");
  openDialog(
    "kit",
    "零件导入 · " + files.length + " 个文件",
    `<p class="note">${mf ? "读取 3MF 组件与变换。打印排盘可能与装配位置不同。" : "保留原始坐标。分别归零的模型请先设置终点偏移，按 X、Y、Z 顺序绕文件原点旋转后平移。"} 源文件不变。</p>
 ${mf ? "" : '<label class="row">STL 单位<select id="unit"><option value="millimeter">毫米</option><option value="centimeter">厘米</option><option value="meter">米</option><option value="inch">英寸</option></select></label>'}
 <div id="kitFiles">${files.map((f) => `<details><summary>${html(f.name)}</summary>${mf ? "" : '<small>位移 X Y Z · 旋转 X Y Z（度）</small><div class="pose">' + ["X", "Y", "Z", "RX", "RY", "RZ"].map((k) => "<label>" + k + '<input type="number" step="any" value="0"></label>').join("") + "</div>"}</details>`).join("")}</div>
 <label>装配说明 · 可选<input id="kitDoc" type="file" accept=".docx,.txt,.pdf,.md"></label>
 <p class="note" id="kitInfo">导入后请检查整机位置，点「生成散件自组装」核对说明。仅本机转换。</p>
 <div class="dialogActions"><button id="kitSubmit" class="primary">导入并查看整机</button></div>`,
  );
  const b = $("kitSubmit"),
    note = $("kitInfo");
  b.onclick = async () => {
    b.disabled = true;
    try {
      const rows = [...$("kitFiles").querySelectorAll("details")];
      const meta = {
        unit: $("unit")?.value || "millimeter",
        files: files.map((f, i) => ({
          name: f.name,
          size: f.size,
          pose: [...rows[i].querySelectorAll("input")].map((x) => {
            if (!Number.isFinite(x.valueAsNumber))
              throw Error("请输入有效位姿");
            return x.valueAsNumber;
          }),
        })),
      };
      const head = new TextEncoder().encode(JSON.stringify(meta));
      note.textContent = "正在读取零件与说明…";
      const text = await readDoc($("kitDoc").files[0]);
      const data = await transmit(
        new Blob([new Uint32Array([head.length]), head, ...files]),
        "kit",
      );
      if (!b.isConnected || !modal.open) return;
      manuals.set(data.key, text);
      await newProject(
        data.key,
        files[0].name.slice(0, 50) +
          " · " +
          data.inventory.parts.length +
          " 件",
      );
      toast("请检查整机位置，点击「生成散件自组装」核对装配步骤");
    } catch (e) {
      note.textContent = e.message;
    } finally {
      b.disabled = false;
    }
  };
}
export const manualMarkup = `<details id="manualBox"><summary>装配说明 · TXT / DOCX / PDF / MD</summary>
<input type="file" id="manualFile" accept=".txt,.md,.docx,.pdf">
<textarea id="manualText" rows="4" maxlength="20000" placeholder="固定底座，从上方装入旋钮，最后装顶盖"></textarea>
<select id="manualEngine"><option value="rules">离线规则</option><option value="local">本机 AI · Ollama</option><option value="cloud">云端 API</option></select>
${cloudMarkup}
<button id="parseManual" class="border">解析并填入下方列表</button><p class="note" id="manualResult">按名称匹配，请检查底座、顺序与进件方向。</p></details>
<label id="restRow" hidden><input id="restOK" type="checkbox"> 已确认当前模型为装配终点，非打印排盘或归零堆叠</label>`;
export function manualPanel(groups, api, key, apply) {
  const text = $("manualText"),
    engine = $("manualEngine"),
    msg = $("manualResult"),
    b = $("parseManual"),
    names = groups.map((g) => g.name);
  const cloud = cloudControls(engine, api);
  text.value = manuals.get(key) || "";
  $("manualBox").open = !!text.value;
  $("restRow").hidden =
    !manuals.has(key) && !names.some((n) => /^\d{4}_/.test(n));
  if (groups.some((g) => g.coincident))
    $("restRow").prepend("注意：多个零件中心重合，请检查是否分别归零。");
  $("manualFile").onchange = async (e) => {
    b.disabled = true;
    text.value = "";
    try {
      text.value = await readDoc(e.target.files[0]);
      msg.textContent = "已读取，请检查文本后解析";
    } catch (err) {
      msg.textContent = err.message;
    } finally {
      b.disabled = false;
    }
  };
  b.onclick = async () => {
    b.disabled = true;
    const submit = document.querySelector('[data-action="buildAssembly"]');
    submit.disabled = true;
    msg.textContent = "解析中…";
    try {
      const r = await api("instructions", {
        text: text.value,
        names,
        engine: engine.value,
        cloud: cloud(
          text.value,
          names.map((n, i) => [i + 1, n]),
        ),
      });
      if (!b.isConnected) return;
      apply(r);
      manuals.set(key, "");
      msg.textContent =
        r.provider +
        " · 请复核所有建议。" +
        (r.missing.length
          ? "未匹配，已排到最后：" + r.missing.map((i) => names[i]).join("、")
          : "所有零件均已列出");
    } catch (e) {
      msg.textContent = e.message;
    } finally {
      submit.disabled = false;
      b.disabled = false;
    }
  };
}
