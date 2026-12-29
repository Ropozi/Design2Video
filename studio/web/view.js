import * as T from "./three.js";
import { sceneCues } from "./scene-cues.js";
import { sample, transform } from "./tracks.js";
import { continuousPose } from "./motion.js";

const rad = (a) => (a * Math.PI) / 180;
const clip = (x, a, b) => Math.max(a, Math.min(b, x));
const styles = {
  classic: [0xbcbfc0, 1, 1],
  competition: [0xd8d9db, 1.2, 1.1],
  nordic: [0xddcdb1, 1.13, 1],
  atelier: [0xc1ae98, 1.02, 1],
  tech: [0x151c29, 0.35, 0.58],
  industrial: [0x535e67, 0.79, 0.8],
  nocturne: [0x221d1a, 0.33, 0.62],
};
const coefficients = {
  oak: [0, 0.41],
  walnut: [0, 0.41],
  knit: [0, 0.73],
  linen: [0, 0.83],
  matte: [0, 0.48],
  ceramic: [0, 0.26],
  leather: [0, 0.48],
  aluminum: [0.94, 0.27],
  bronze: [0.93, 0.29],
  anodized: [0.83, 0.35],
};

export function cameraProgress(shot, t) {
  return shot.ease === "linear"
    ? t
    : shot.ease === "cinematic"
      ? t ** 3 * (t * (6 * t - 15) + 10)
      : t * t * (3 - 2 * t);
}
export function cameraPose(shot, t, aspect = 16 / 9) {
  const u = cameraProgress(shot, t);
  const at = (k, d) => (shot[k] ? shot[k][0] * (1 - u) + shot[k][1] * u : d);
  return {
    yaw: at("yaw", 25),
    pitch: at("pitch", 32),
    width: at("width", 7.4),
    lens: at("lens", 60),
    lift: at("lift", 0),
    slide: at("slide", 0),
    sweep: shot.sweep || 0,
    time: u,
    aspect,
  };
}

export function makeView(canvas, onPick, onOrbit, onBox) {
  const renderer = new T.WebGLRenderer({
    canvas,
    antialias: true,
    preserveDrawingBuffer: true,
  });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
  renderer.toneMapping = T.ACESFilmicToneMapping;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = T.PCFSoftShadowMap;
  const scene = new T.Scene();
  const pm = new T.PMREMGenerator(renderer),
    env = new T.RoomEnvironment();
  const generated = pm.fromScene(env, 0.04);
  scene.environment = generated.texture;
  env.dispose();
  pm.dispose();
  const hemi = new T.HemisphereLight(0xfff7e6, 0x9aa0aa, 0.52);
  const key = new T.DirectionalLight(0xffeedb, 2.1);
  key.position.set(-3.8, 6, 3);
  key.castShadow = true;
  key.shadow.mapSize.set(1536, 1536);
  Object.assign(key.shadow.camera, {
    left: -5,
    right: 5,
    top: 5,
    bottom: -5,
    near: 0.1,
    far: 30,
  });
  key.shadow.normalBias = 0.005;
  const fill = new T.DirectionalLight(0xf3f8ff, 1.25);
  fill.position.set(4, 4, -3);
  const strip = new T.DirectionalLight(0xffedd9, 0);
  const plane = new T.Mesh(
    new T.PlaneGeometry(200, 200),
    new T.ShadowMaterial({ opacity: 0.25 }),
  );
  plane.rotation.x = -Math.PI / 2;
  plane.position.y = -0.007;
  plane.receiveShadow = true;
  scene.add(hemi, key, fill, strip, plane);
  const ortho = new T.OrthographicCamera(),
    persp = new T.PerspectiveCamera();
  const ray = new T.Raycaster();
  let camera,
    model,
    height = 1,
    drag = null,
    pose,
    orbit = null,
    lastPaint;
  const meshes = [];
  // A non-rendered group supplies bounds only. Do not reparent the product.
  const selectionBounds = new T.Group();
  const outline = new T.BoxHelper(selectionBounds, 0xff793b);
  outline.visible = false;
  scene.add(outline);
  let enabled = false,
    isolated = null,
    locked = new Set(),
    selection = [],
    pickPivot = false;
  let light = false,
    heavy = false,
    quality = "auto",
    timer = 0,
    navigating = false;
  let manual = false,
    stats = {};
  function qualityMode(active) {
    const next =
      active && (quality === "light" || (quality === "auto" && heavy));
    if (next === light) return;
    light = next;
    renderer.shadowMap.enabled = !light;
    renderer.setPixelRatio(
      light ? 0.65 : Math.min(window.devicePixelRatio, 1.5),
    );
    document.getElementById("lod").hidden = !light;
  }
  function interact() {
    navigating = true;
    clearTimeout(timer);
    timer = setTimeout(() => {
      navigating = false;
      if (light && model) onOrbit(false);
    }, 190);
  }
  let cues;
  function tracks(list, t, targets = new Map()) {
    if (!list?.length && !manual && !targets.size) return;
    for (const tr of list || []) {
      const m = model.matrix.clone();
      transform(m, model.matrix.clone(), tr.pivot, sample(tr, t));
      for (const n of tr.members) targets.set(n, m);
    }
    for (const m of meshes) {
      const delta = targets.get(m.userData.studioPart);
      m.matrix.copy(m.rest);
      if (delta) m.matrix.premultiply(delta);
      m.matrixWorldNeedsUpdate = true;
    }
    manual = targets.size > 0;
    model.updateMatrixWorld(true);
  }
  const bindings = new WeakMap();
  let applied = null;
  function assemble(plan, t) {
    if (!plan && !applied) return;
    let byName = bindings.get(plan);
    if (plan && !byName) {
      byName = new Map();
      for (const id of plan.order) {
        const track = plan.tracks[id];
        for (const member of track.members) byName.set(member, track);
      }
      bindings.set(plan, byName);
    }
    const smooth = plan?.version === 2;
    const tick = smooth
      ? t * plan.frames
      : plan
        ? Math.round(t * (plan.frames - 1))
        : 0;
    const previous = applied?.plan === plan ? applied?.tick : undefined;
    const poses = new Map();
    if (applied?.plan === plan && applied?.tick === tick) return;
    for (const obj of meshes) {
      const track = byName?.get(obj.userData.studioPart);
      if (track) {
        // Evaluate a moving group once. Skip groups still resting on the
        // table or already seated, including when scrubbing backwards.
        if (
          smooth &&
          previous !== undefined &&
          (Math.max(tick, previous) <= track.start ||
            Math.min(tick, previous) >= track.start + track.steps)
        )
          continue;
        if (!poses.has(track))
          poses.set(
            track,
            smooth
              ? continuousPose(track, tick)
              : track.keys[clip(tick - track.start, 0, track.keys.length - 1)],
          );
        const [dx, dy, dz, yaw] = poses.get(track);
        obj.matrix
          .makeRotationY(rad(yaw))
          .setPosition(dx, dz, -dy)
          .multiply(obj.rest);
      } else obj.matrix.copy(obj.rest);
      obj.matrixWorldNeedsUpdate = true;
    }
    model.updateMatrixWorld(true);
    applied = plan ? { plan, tick } : null;
  }
  const draw = () => renderer.render(scene, camera);
  function paint(project, shot) {
    const rules = { ...project.materials, ...shot.materials };
    const state = JSON.stringify(rules);
    if (state === lastPaint) return;
    lastPaint = state;
    for (const obj of meshes) {
      const name = obj.userData.studioPart;
      const spec = rules[name];
      if (obj.material !== obj.base) obj.material.dispose();
      obj.material = obj.base;
      if (!spec) continue;
      const [metal, rough] = coefficients[spec.type] || [0, 0.4];
      obj.material = new T.MeshStandardMaterial({
        color: spec.color,
        roughness: spec.roughness ?? rough,
        metalness: metal,
      });
    }
  }
  function render(
    project,
    shot,
    t,
    small = false,
    motionTime = t,
    playing = false,
  ) {
    if (!model) return;
    qualityMode(!small && (playing || navigating));
    const w = small ? 224 : canvas.clientWidth,
      h = small
        ? Math.round((224 * project.size[1]) / project.size[0])
        : canvas.clientHeight;
    if (!w || !h) return;
    if (
      canvas.width !== Math.round(w * renderer.getPixelRatio()) ||
      canvas.height !== Math.round(h * renderer.getPixelRatio())
    )
      renderer.setSize(w, h, false);
    const ratio = w / h;
    pose = cameraPose(shot, t, ratio);
    if (orbit) Object.assign(pose, orbit);
    const a = rad(pose.yaw),
      b = rad(pose.pitch),
      span = pose.width * Math.max(1, ratio);
    camera = shot.lens ? persp : ortho;
    camera.near = 0.005;
    camera.far = 900;
    if (shot.lens) {
      camera.aspect = ratio;
      camera.fov = (2 * Math.atan(18 / pose.lens / ratio) * 180) / Math.PI;
    } else
      Object.assign(camera, {
        left: -span / 2,
        right: span / 2,
        top: span / 2 / ratio,
        bottom: -span / 2 / ratio,
      });
    const [x, y, z] = pose.target ||
      cues.focus(shot.focus, project) ||
      shot.target || [0, 0, height];
    pose.target = [x, y, z];
    const right = new T.Vector3(Math.cos(a), 0, -Math.sin(a));
    const look = new T.Vector3(x, z + pose.lift, -y).addScaledVector(
      right,
      pose.slide - (shot.shift || 0) * span,
    );
    const dir = new T.Vector3(
      Math.sin(a) * Math.cos(b),
      Math.sin(b),
      Math.cos(a) * Math.cos(b),
    );
    camera.position
      .copy(look)
      .addScaledVector(dir, shot.lens ? (span * pose.lens) / 36 : 24);
    camera.lookAt(look);
    camera.updateProjectionMatrix();
    const style = shot.style || project.style || "classic";
    const [color, power, exposure] = styles[style];
    scene.background = new T.Color(color);
    scene.environmentIntensity = power * 0.55;
    renderer.toneMappingExposure = exposure;
    key.intensity = power * 1.65;
    key.color.setHex(
      style === "atelier" || style === "nordic" ? 0xffe0b4 : 0xe5edf9,
    );
    fill.color.setHex(style === "nocturne" ? 0xffb77a : 0xffffff);
    strip.position.set(-5 + 10 * pose.time, 4.6, -2.4);
    strip.intensity = pose.sweep / 640;
    // Clear the previous rig before writing the new one, even on a cut.
    if (shot.tracks?.length || shot.parts || shot.spin) {
      assemble(null, 0);
      tracks(shot.tracks, t, cues.moves(shot, pose.time, project));
    } else {
      tracks(null, t);
      assemble(shot.assembly, motionTime);
    }
    const hidden = new Set(project.sceneState?.hidden);
    locked = new Set(project.sceneState?.locked);
    const scope = shot.visibleParts ? new Set(shot.visibleParts) : null;
    const pixels = h / pose.width;
    for (const m of meshes) {
      const name = m.userData.studioPart;
      m.visible =
        !hidden.has(name) &&
        (!scope || scope.has(name)) &&
        (!enabled || small || !isolated || isolated.has(name)) &&
        !(light && m.radius * pixels < 0.55 && !selectedSet.has(name));
    }
    updateOutline(small);
    plane.visible = Math.min(...(shot.pitch || [32])) > 0 && pose.pitch > 0;
    if (shot.worktop) scene.background.setHex(0xc4a685);
    paint(project, shot);
    const section = cues.clip(shot.section, pose.time, project);
    renderer.localClippingEnabled = !!section;
    if (section) {
      // Different nodes can share a GLB material. Isolate only the cut surface.
      for (const m of meshes)
        if (section.names.has(m.userData.studioPart)) {
          if (!m.cutMat || m.cutSource !== m.material) {
            m.cutMat?.dispose();
            m.cutMat = m.material.clone();
            m.cutSource = m.material;
            m.cutMat.side = 2;
          }
          m.cutMat.clippingPlanes = [section.plane];
          m.material = m.cutMat;
        }
    }
    try {
      draw();
    } finally {
      if (section)
        for (const m of meshes)
          if (m.material === m.cutMat) m.material = m.cutSource;
    }
  }
  let last = 0;
  async function load(id, info) {
    const seq = ++last;
    const gltf = await new T.GLTFLoader().loadAsync("/api/mesh/" + id);
    if (seq !== last) return;
    if (model) {
      scene.remove(model);
      for (const m of meshes) {
        m.cutMat?.dispose();
        m.geometry.dispose();
        m.material.dispose();
        m.base.dispose();
      }
    }
    highlight(null);
    model = gltf.scene;
    cues = sceneCues(info, model.matrix);
    scene.add(model);
    meshes.length = 0;
    manual = false;
    isolated = null;
    lastPaint = null;
    model.traverse((obj) => {
      if (obj.isMesh) {
        obj.base = obj.material;
        obj.castShadow = true;
        obj.receiveShadow = true;
        obj.userData.studioPart ??= obj.parent?.userData.studioPart || obj.name;
        meshes.push(obj);
      }
    });
    // Use a flat preview hierarchy so each mesh gets exactly one world delta.
    model.updateMatrixWorld(true);
    for (const mesh of meshes) mesh.rest = mesh.matrixWorld.clone();
    for (const mesh of meshes) {
      model.add(mesh);
      mesh.matrixAutoUpdate = false;
      mesh.matrix.copy(mesh.rest);
    }
    let faces = 0;
    const scale = new T.Vector3();
    for (const m of meshes) {
      const g = m.geometry;
      faces += (g.index || g.attributes.position).count / 3;
      if (!g.boundingSphere) g.computeBoundingSphere();
      if (!g.boundingBox) g.computeBoundingBox();
      m.radius =
        g.boundingSphere.radius * scale.setFromMatrixScale(m.rest).length();
    }
    heavy = faces > 250000 || meshes.length > 400;
    stats = { faces: Math.round(faces), heavy };
    applied = null;
    const box = new T.Box3().setFromObject(model);
    height = (box.max.y + box.min.y) / 2;
    orbit = null;
  }
  let selectedSet = new Set();
  function updateOutline(small) {
    selectionBounds.children = selection.filter((m) => m.visible);
    outline.visible = !small && selectionBounds.children.length > 0;
    if (outline.visible) outline.update();
  }
  function highlight(names) {
    selectedSet = new Set(Array.isArray(names) ? names : names ? [names] : []);
    selection = meshes.filter((m) => selectedSet.has(m.userData.studioPart));
    updateOutline(false);
    if (camera && model) draw();
  }
  function navigate(patch) {
    if (!pose) return;
    orbit = { ...orbit, ...patch };
    onOrbit(true);
  }
  function projectPoint([x, y, z]) {
    if (!camera) return null;
    const v = new T.Vector3(x, z, -y).project(camera);
    return [
      ((1 + v.x) * canvas.clientWidth) / 2,
      ((1 - v.y) * canvas.clientHeight) / 2,
      v.z,
    ];
  }
  function focus(names) {
    if (!camera) return;
    const include = new Set(names);
    const box = new T.Box3();
    for (const m of meshes)
      if (m.visible && (!include.size || include.has(m.userData.studioPart)))
        box.union(m.geometry.boundingBox.clone().applyMatrix4(m.matrixWorld));
    if (box.isEmpty()) return;
    const v = box.getCenter(new T.Vector3());
    navigate({
      target: [v.x, -v.z, v.y],
      width: clip(box.getSize(new T.Vector3()).length() * 1.18, 0.08, 40),
    });
  }
  function shift(p, dx, dy) {
    const a = rad(p.yaw),
      b = rad(p.pitch),
      k = p.width / canvas.clientHeight;
    const [x, y, z] = p.target;
    return [
      x - k * (dx * Math.cos(a) + dy * Math.sin(a) * Math.sin(b)),
      y + k * (-dx * Math.sin(a) + dy * Math.cos(a) * Math.sin(b)),
      z + k * dy * Math.cos(b),
    ];
  }
  const marquee = document.createElement("div");
  marquee.id = "marquee";
  marquee.hidden = true;
  canvas.parentNode.append(marquee);
  function inRectangle(box, crossing) {
    const hits = new Set(),
      v = new T.Vector3();
    for (const m of meshes) {
      const name = m.userData.studioPart;
      if (!m.visible || locked.has(name)) continue;
      const { min, max } = m.geometry.boundingBox;
      let left = Infinity,
        right = -Infinity,
        top = Infinity,
        bottom = -Infinity;
      for (let i = 0; i < 8; i++) {
        v.set(
          i & 1 ? min.x : max.x,
          i & 2 ? min.y : max.y,
          i & 4 ? min.z : max.z,
        )
          .applyMatrix4(m.matrixWorld)
          .project(camera);
        const x = ((1 + v.x) * canvas.clientWidth) / 2,
          y = ((1 - v.y) * canvas.clientHeight) / 2;
        left = Math.min(left, x);
        right = Math.max(right, x);
        top = Math.min(top, y);
        bottom = Math.max(bottom, y);
      }
      if (
        crossing
          ? left <= box.x2 &&
            right >= box.x1 &&
            top <= box.y2 &&
            bottom >= box.y1
          : left >= box.x1 &&
            right <= box.x2 &&
            top >= box.y1 &&
            bottom <= box.y2
      )
        hits.add(name);
    }
    return [...hits];
  }
  canvas.oncontextmenu = (e) => e.preventDefault();
  canvas.onpointerdown = (e) => {
    if (!model || !pose || e.button > 2) return;
    e.preventDefault();
    canvas.setPointerCapture(e.pointerId);
    drag = {
      x: e.clientX,
      y: e.clientY,
      button: e.button,
      pan: e.button === 1 || (e.shiftKey && e.button === 2),
      p: { ...pose },
    };
  };
  canvas.onpointermove = (e) => {
    if (!drag) return;
    const dx = e.clientX - drag.x,
      dy = e.clientY - drag.y,
      p = drag.p;
    if (!drag.moved && Math.abs(dx) + Math.abs(dy) < 3) return;
    drag.moved = true;
    if (enabled && drag.button === 0) {
      if (pickPivot) return;
      const r = canvas.getBoundingClientRect();
      const x1 = Math.min(drag.x, e.clientX) - r.left,
        y1 = Math.min(drag.y, e.clientY) - r.top;
      const w = Math.abs(dx),
        h = Math.abs(dy);
      drag.rect = { x1, y1, x2: x1 + w, y2: y1 + h };
      drag.crossing = dx < 0;
      marquee.hidden = false;
      marquee.classList.toggle("crossing", drag.crossing);
      Object.assign(marquee.style, {
        left: x1 + "px",
        top: y1 + "px",
        width: w + "px",
        height: h + "px",
      });
      return;
    }
    interact();
    navigate(
      drag.pan
        ? { target: shift(p, dx, dy) }
        : {
            yaw: ((((p.yaw - dx * 0.35 + 540) % 360) + 360) % 360) - 180,
            pitch: clip(p.pitch + dy * 0.3, -89.99, 89.99),
          },
    );
  };
  canvas.onpointercancel = canvas.onlostpointercapture = () => {
    drag = null;
    marquee.hidden = true;
  };
  canvas.onpointerup = (e) => {
    if (!drag) return;
    if (drag.rect && camera) {
      const hits = inRectangle(drag.rect, drag.crossing);
      drag = null;
      marquee.hidden = true;
      onBox(hits, e);
      return;
    }
    const click = !drag.moved && drag.button === 0;
    drag = null;
    if (!click || !camera) return;
    const r = canvas.getBoundingClientRect();
    ray.setFromCamera(
      new T.Vector2(
        (2 * (e.clientX - r.left)) / r.width - 1,
        1 - (2 * (e.clientY - r.top)) / r.height,
      ),
      camera,
    );
    const hit = ray.intersectObjects(
      meshes.filter(
        (m) => m.visible && (pickPivot || !locked.has(m.userData.studioPart)),
      ),
      false,
    )[0];
    const v = hit?.point;
    onPick(
      hit?.object.userData.studioPart || null,
      e,
      v ? [v.x, -v.z, v.y] : null,
    );
  };
  canvas.onwheel = (e) => {
    e.preventDefault();
    if (!pose) return;
    interact();
    const width = clip(pose.width * Math.exp(e.deltaY * 0.001), 0.08, 40);
    const r = canvas.getBoundingClientRect(),
      f = width / pose.width - 1;
    navigate({
      width,
      target: shift(
        pose,
        (e.clientX - r.left - r.width / 2) * f,
        (e.clientY - r.top - r.height / 2) * f,
      ),
    });
  };
  return {
    load,
    render,
    highlight,
    projectPoint,
    navigate,
    focus,
    pose: () => pose,
    stats: () => stats,
    options(opts) {
      enabled = opts.enabled;
      isolated = opts.isolated;
      quality = opts.quality;
      pickPivot = opts.pickPivot;
    },
    reset() {
      orbit = null;
    },
    orbit: () => orbit,
    thumb(project, shot) {
      const saved = orbit;
      orbit = null;
      render(project, shot, shot.assembly ? 0 : 0.5, true);
      orbit = saved;
      const c = document.createElement("canvas");
      c.width = 224;
      c.height = 126;
      c.getContext("2d").drawImage(canvas, 0, 0, 224, 126);
      return c.toDataURL("image/jpeg", 0.84);
    },
  };
}
