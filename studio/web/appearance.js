import { cameraProgress } from "./view.js";

// Display preferences never become part of a project or its render cache key.
export function appearance({ $, icon, pick, playing }) {
  const body = document.body,
    center = $("center");
  const pref = (k) => "studio.ui." + k;
  function toggle(name, button, apply) {
    const control = $(button);
    const set = (value) => {
      body.classList.toggle(name, value);
      control.setAttribute("aria-pressed", value);
      apply?.(value);
    };
    set(localStorage.getItem(pref(name)) === "1");
    control.onclick = () => {
      const next = !body.classList.contains(name);
      set(next);
      localStorage.setItem(pref(name), next ? "1" : "0");
    };
  }
  toggle("silver", "theme", (on) => {
    $("theme").innerHTML = icon(on ? "SunMedium" : "Sun");
    $("theme").title = on ? "切换石墨黑 · T" : "切换雾银白 · T";
  });
  toggle("compactTimeline", "motionToggle", (compact) =>
    $("motionToggle").setAttribute("aria-pressed", !compact),
  );
  for (const side of ["left", "right"]) {
    const button = $(side + "Panel");
    splitter(side, pref(side + "Width"));
    button.setAttribute("aria-expanded", "true");
    button.onclick = () =>
      button.setAttribute(
        "aria-expanded",
        !body.classList.toggle(side + "Closed"),
      );
  }
  $("gridToggle").onclick = () => {
    const guide = $("gridGuide");
    guide.hidden = !guide.hidden;
    $("gridToggle").setAttribute("aria-pressed", !guide.hidden);
  };
  body.classList.toggle(
    "gallery",
    localStorage.getItem(pref("gallery")) === "1",
  );
  function gallery() {
    const on = body.classList.toggle("gallery");
    localStorage.setItem(pref("gallery"), on ? "1" : "0");
    $("gallery").innerHTML = icon(on ? "List" : "LayoutGrid");
    $("gallery").setAttribute("aria-pressed", on);
    reveal();
  }
  function reveal() {
    const list = $("libBody"),
      item = list.querySelector(".shot.selected");
    if (!item || !list.clientHeight) return;
    const y =
      item.getBoundingClientRect().top - list.getBoundingClientRect().top;
    if (y < 0 || y + item.offsetHeight > list.clientHeight)
      list.scrollTop += y - (list.clientHeight - item.offsetHeight) / 2;
  }
  let timer;
  function wake() {
    center.classList.remove("quiet");
    clearTimeout(timer);
    if (document.fullscreenElement === center && playing())
      timer = setTimeout(() => center.classList.add("quiet"), 2400);
  }
  center.addEventListener("pointermove", () => {
    if (document.fullscreenElement === center) wake();
  });
  document.addEventListener("fullscreenchange", wake);
  document.addEventListener("keydown", () => {
    if (document.fullscreenElement === center) wake();
  });
  function motion(s) {
    if (s.assembly) return s.assembly.batches ? "分批装配" : "逐件装配";
    if (s.tracks) return "关键帧";
    const delta = (k) => (s[k]?.[1] ?? 0) - (s[k]?.[0] ?? 0);
    return (
      [
        delta("yaw") && "环绕",
        delta("slide") && "横移",
        delta("width") && (delta("width") > 0 ? "拉远" : "推近"),
        delta("pitch") && "俯仰",
        delta("lens") && "变焦",
      ]
        .filter(Boolean)
        .slice(0, 2)
        .join(" · ") || "固定机位"
    );
  }
  function tracks(shots, span) {
    for (const id of ["moves", "chapters"]) {
      const root = $(id);
      const frag = document.createDocumentFragment();
      shots.forEach((s, i) => {
        const item = document.createElement("button");
        item.style.flex = span(s, i);
        item.title = i + 1 + " · " + s.name + " · " + motion(s);
        item.setAttribute("aria-label", item.title);
        item.onclick = () => pick(i);
        if (id === "moves")
          item.innerHTML = `<i></i><span>${motion(s)}</span><i></i>`;
        frag.append(item);
      });
      root.replaceChildren(frag);
    }
  }
  function progress(x) {
    $("chapters").style.setProperty("--position", x * 100 + "%");
  }
  return { gallery, reveal, wake, tracks, progress };
}
export function graph(shot, seconds) {
  const points = Array.from(
    { length: 65 },
    (_, i) =>
      `${4 + 3 * i},${(60 - 56 * cameraProgress(shot, i / 64)).toFixed(2)}`,
  );
  return `<div class="motionChart"><svg viewBox="0 0 200 64" preserveAspectRatio="none" aria-label="相机插值进度">
 <path d="M4 4H196M4 18H196M4 32H196M4 46H196M4 60H196M4 4V60M52 4V60M100 4V60M148 4V60M196 4V60" stroke="var(--edge)"/>
 <path d="M4 60L196 4" stroke="var(--dim)" opacity=".4" stroke-dasharray="3 4"/>
 <polyline points="${points.join(" ")}" stroke="var(--key)" stroke-width="2" vector-effect="non-scaling-stroke"/>
 <g fill="var(--key)"><circle cx="4" cy="60" r="3"/><circle cx="196" cy="4" r="3"/></g></svg>
 <div>0.0 s<span>${seconds.toFixed(2)} s</span></div></div>`;
}

// Move only the guide while dragging. Resizing a large WebGL view on every
// pointer event would also force a rebuild of the timeline and thumbnails.
function splitter(side, storage) {
  const left = side === "left",
    dir = left ? 1 : -1,
    min = left ? 212 : 260,
    max = left ? 352 : 388;
  const bar = document.getElementById(side + "Grip"),
    main = bar.parentElement;
  const panel = document.getElementById(bar.getAttribute("aria-controls"));
  const prop = "--" + side + "Width";
  const clamp = (x) => Math.min(max, Math.max(min, Math.round(x)));
  bar.setAttribute("aria-valuemin", min);
  bar.setAttribute("aria-valuemax", max);
  const set = (x) => {
    if (x == null) {
      main.style.removeProperty(prop);
      localStorage.removeItem(storage);
    } else {
      main.style.setProperty(prop, clamp(x) + "px");
      localStorage.setItem(storage, clamp(x));
    }
  };
  const initial = Number(localStorage.getItem(storage));
  if (initial >= min && initial <= max) set(initial);
  new ResizeObserver(() => {
    if (panel.offsetWidth) bar.setAttribute("aria-valuenow", panel.offsetWidth);
  }).observe(panel);
  let origin, width, last;
  bar.onpointerdown = (e) => {
    if (!e.isPrimary || e.button !== 0) return;
    bar.setPointerCapture(e.pointerId);
    width = panel.offsetWidth;
    origin = e.clientX;
    last = width;
    bar.classList.add("dragging");
  };
  bar.onpointermove = (e) => {
    if (!bar.hasPointerCapture(e.pointerId)) return;
    last = clamp(width + dir * (e.clientX - origin));
    bar.style.transform = "translateX(" + dir * (last - width) + "px)";
  };
  bar.onpointerup = (e) => {
    if (bar.hasPointerCapture(e.pointerId) && last !== width) set(last);
  };
  bar.onlostpointercapture = () => {
    bar.style.transform = "";
    bar.classList.remove("dragging");
  };
  bar.ondblclick = () => set(null);
  bar.onkeydown = (e) => {
    if (e.key === "Home") set(null);
    else if (["ArrowLeft", "ArrowRight"].includes(e.key))
      set(panel.offsetWidth + dir * (e.key === "ArrowRight" ? 10 : -10));
    else return;
    e.preventDefault();
    e.stopPropagation();
  };
}
