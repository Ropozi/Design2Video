import { cloudControls, cloudMarkup } from "./kit.js";
export function storyPanel({
  $,
  html,
  api,
  token,
  modal,
  openDialog,
  replace,
  toast,
  ctx,
  thumb,
}) {
  return (single) => {
    const { project, index } = ctx();
    const choices = project.shots
      .map(
        (s, i) =>
          `<option value="${i}" ${single && index === i ? "selected" : ""}>${i + 1} · ${html(s.name)}${s.locked ? " · 已锁定" : ""}</option>`,
      )
      .join("");
    openDialog(
      "story",
      "AI 导演 · 分镜提案",
      `<div id="storyGrid">
 <fieldset id="briefBox">
 <label>修改范围<select id="scopeStory"><option value="film">全片 · 保留锁定镜头</option>${choices}</select></label>
 <label>导演要求<textarea maxlength="800" id="requestStory" rows="4" placeholder="${single ? "低机位慢推，延长 1 秒" : "12 秒暗场产品片，突出旋钮滚花，缓慢推近"}"></textarea></label>
 <div id="ideas"></div>
 <label>解析方式<select id="storyEngine"><option value="rules">离线规则</option><option value="local">本机 AI · Ollama</option><option value="cloud">云端 API · OpenAI 兼容</option></select></label>
${cloudMarkup}
 <small>本机 AI 仅接收文字要求、镜号、镜名与用途。需预装本地模型，首次加载可能较慢。</small>
 <div id="referenceBox"><label>参考节奏 · 可选<input type="file" id="refFile" accept=".mp4,.mov,.m4v,.webm"></label><small id="stats">仅分析前 180 秒的画面，最大 512 MiB。</small><button id="removeRef" hidden>移除参考片</button></div>
 <button class="primary" id="generateStory">生成分镜提案</button>
 </fieldset>
 <section><div id="storyMessage" role="status"></div><div id="proposal"></div></section>
 </div>`,
      true,
    );
    const box = $("briefBox"),
      scope = $("scopeStory"),
      prompt = $("requestStory"),
      message = $("storyMessage"),
      out = $("proposal"),
      file = $("refFile");
    const cloud = cloudControls($("storyEngine"), api);
    const active = () => modal.open && box.isConnected;
    let ref = null;
    function clear() {
      const s = project.shots[scope.value === "film" ? index : +scope.value];
      out.innerHTML = `<figure class="storyPreview">${thumb(s)}<figcaption>原镜参考　·　${html(s.name)}</figcaption></figure>`;
      message.textContent = "先生成提案再选择应用。可撤销，原始模型保持不变。";
    }
    function hints() {
      const film = scope.value === "film";
      $("referenceBox").hidden = !film;
      const examples = film
        ? [
            "12 秒暗场，低机位慢推",
            "白棚，突出细节，缓慢环绕",
            "暖色，突出整机，缓慢拉远",
          ]
        : ["低机位慢推", "改为正俯视，固定镜头", "延长 1 秒"];
      $("ideas").innerHTML = examples
        .map((t) => `<button class="border">${t}</button>`)
        .join("");
    }
    box.oninput = clear;
    scope.onchange = () => {
      hints();
      clear();
    };
    $("ideas").onclick = (e) => {
      if (e.target.matches("button")) {
        prompt.value = e.target.textContent;
        clear();
      }
    };
    $("removeRef").onclick = () => {
      ref = null;
      file.value = "";
      $("stats").textContent = "仅分析前 180 秒的画面，最大 512 MiB。";
      $("removeRef").hidden = true;
      clear();
    };
    file.onchange = async () => {
      const f = file.files[0];
      ref = null;
      clear();
      if (!f) return;
      box.disabled = true;
      $("stats").textContent = "正在分析画面变化…";
      try {
        if (f.size > 512 * 1024 * 1024 || !f.size)
          throw Error("请选择 512 MiB 以内的非空视频");
        const r = await fetch("/api/reference", {
          method: "POST",
          headers: {
            "X-Studio": token,
            "X-Reference-Ext": f.name
              .slice(f.name.lastIndexOf("."))
              .toLowerCase(),
          },
          body: f,
        });
        const data = await r.json();
        if (!active()) return;
        if (!r.ok) throw Error(data.error || r.statusText);
        ref = data;
        $("stats").textContent =
          `${ref.duration} s · ${ref.cuts.length} 处硬切 · 亮度 ${Math.round(100 * ref.brightness)}%${ref.limitReached ? " · 已达采样上限" : ""}`;
      } catch (e) {
        if (active()) {
          $("stats").textContent = e.message;
          file.value = "";
        }
      } finally {
        box.disabled = false;
        if (active()) $("removeRef").hidden = false;
      }
    };
    const styles = {
      industrial: "工业冷灰",
      nocturne: "暗场",
      competition: "白棚",
      atelier: "暖光",
      nordic: "自然光",
      classic: "柔光",
      tech: "科技",
    };
    function display(data, selected) {
      const option = data.options[selected],
        p = option.project;
      const shotOnly = data.scope === "shot";
      const range = (v) => v.map((x) => +x.toFixed(2)).join(" → ");
      message.textContent = [
        data.intent.provider,
        shotOnly ? `仅改第 ${data.index + 1} 镜` : "全片方案",
        data.intent.note,
        ...data.warnings,
      ]
        .filter(Boolean)
        .join(" · ");
      out.innerHTML = `<div id="proposalTabs">${data.options
        .map((o, i) => {
          const target = shotOnly
            ? data.index
            : i === 2
              ? o.summary.length - 1
              : i === 1
                ? o.summary.findIndex(
                    (x) => x.why.includes("细节") || x.why.includes("主体"),
                  )
                : 0;
          const proposed =
            o.project.shots[
              target < 0 ? Math.min(1, o.project.shots.length - 1) : target
            ];
          const source = project.shots.find((x) => x.id === proposed.id);
          return `<button data-option="${i}" aria-pressed="${i === selected}" class="border"><span class="proposalImage">${source ? thumb(source) : thumb(project.shots[index])}</span><b>${html(o.title)}</b><small>${(o.frames / o.project.fps).toFixed(1)} s</small></button>`;
        })
        .join("")}</div><small>缩略图为原镜参考，应用后可试渲确认。</small>
 <p>${p.shots.length} 镜　/　${+(option.frames / p.fps).toFixed(2)} 秒　/　${p.fps} fps</p>
 <div class="storyList">${option.summary
   .map((s, i) => {
     const t = p.shots[i],
       old = project.shots.find((a) => a.id === s.id);
     return `<article><div><b>${String(i + 1).padStart(2, "0")}　${html(s.name)}</b><span>${+t.seconds.toFixed(2)} s</span></div>
 <small>${html(s.why)} · ${html(styles[t.style || p.style] || t.style || p.style || "默认")}</small>
 ${shotOnly && i === data.index && old ? `<small>原镜　俯角 ${range(old.pitch)}°　视宽 ${range(old.width)}</small>` : ""}
 <small>俯角 ${range(t.pitch)}°　视宽 ${range(t.width)}　方位 ${range(t.yaw)}°</small></article>`;
   })
   .join("")}</div>
 <div class="dialogActions"><button class="border" data-action="close">取消</button><button class="primary" id="applyStory">应用方案</button></div>`;
      $("proposalTabs").onclick = (e) => {
        const b = e.target.closest("[data-option]");
        if (b) display(data, +b.dataset.option);
      };
      $("applyStory").onclick = () => {
        replace(p, data.index);
        toast("分镜已应用，可在导演参数旁试渲本镜");
      };
    }
    $("generateStory").onclick = async () => {
      const film = scope.value === "film",
        engine = $("storyEngine").value;
      box.disabled = true;
      out.replaceChildren();
      message.textContent =
        engine === "local"
          ? "本机 AI 正在分析要求，请稍候…"
          : "正在检查模型和分镜…";
      try {
        const result = await api("story", {
          project,
          scope: film ? "film" : "shot",
          index: film ? index : +scope.value,
          engine,
          cloud: cloud(
            prompt.value,
            project.shots.map((s, i) => [
              i + 1,
              s.name || s.id,
              s.framing?.purpose || "",
            ]),
          ),
          prompt: prompt.value,
          reference: film ? ref : null,
        });
        if (active()) display(result, 0);
      } catch (e) {
        if (active()) message.textContent = e.message;
      } finally {
        box.disabled = false;
      }
    };
    hints();
    clear();
    prompt.focus();
  };
}
