const reasons = {
  crop: "主体出框",
  focus_hidden: "焦点被遮挡",
  target_hidden: "卖点目标已隐藏",
  title_overlap: "标题与主体重叠",
  subtitle_overlap: "字幕与主体重叠",
  behind_camera: "主体在相机后方",
};
const states = {
  queued: "排队中",
  rendering: "渲染中",
  done: "已完成",
  error: "失败",
  cancelled: "已取消",
};
export const kinds = {
  film: "视频",
  board: "分镜",
  proof: "本镜试渲",
  poster: "封面",
};
export function queueView(renderJobs, { html, btn, icon }) {
  return renderJobs.length
    ? renderJobs
        .map((j) => {
          const link = "/api/output/" + j.id;
          return `<div class="dlgitem"><div class="row"><b class="ellipsis">${html(j.name)}</b><em>${states[j.state]}</em></div>
    <small>${kinds[j.mode]} · ${new Date(j.time * 1000).toLocaleString()} ${j.state === "rendering" ? " · " + Math.min(j.count, j.total) + " / " + j.total + " 帧" : ""}</small>
    ${j.state === "rendering" ? `<progress max="${j.total}" value="${j.count}"></progress>` : ""}
    ${j.state === "queued" ? btn("X", "移出队列", "cancel:" + j.id) : ""}
    ${j.state === "done" ? `<div class="inline">${btn("Eye", "查看", "watch:" + j.id)}<a download href="${link}/result?download">${icon("Download")}保存文件</a><small>${(j.size / 1048576).toFixed(2)} MB</small></div>` : ""}
    ${j.warnings?.length ? `<p class="note">${html(j.warnings.slice(0, 4).join(" · "))}</p>` : ""}
    ${
      Object.keys(j.checks || {}).length
        ? `<p class="note">构图提醒 · ${html(
            Object.entries(j.checks)
              .map(
                ([id, tags]) =>
                  id + " · " + tags.map((t) => reasons[t] || t).join("、"),
              )
              .join(" / "),
          )}</p>${btn("Scan", "应用构图修正", "repair:" + j.id, "border")}`
        : ""
    }
    ${j.state === "error" ? `<p class="note">${html(j.message)}</p><a href="${link}/log" target="_blank">查看日志</a>` : ""}</div>`;
        })
        .join("")
    : '<p class="empty">队列为空。导出视频或渲染分镜后，任务会显示在这里。</p>';
}
