import * as T from "./three.js";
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

export function cameraPose(shot, t, aspect = 16 / 9) {
  const u =
    shot.ease === "linear"
      ? t
      : shot.ease === "cinematic"
        ? t ** 3 * (t * (6 * t - 15) + 10)
        : t * t * (3 - 2 * t);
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

export function makeView(canvas, onPick, onOrbit) {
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
    selection,
    helper,
    lastPaint;
  const meshes = [];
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
    const tick = smooth ? t * plan.frames : plan ? Math.round(t * (plan.frames - 1)) : 0;
    const previous = applied?.plan === plan ? applied?.tick : undefined;
    const poses = new Map();
    if (applied?.plan === plan && applied?.tick === tick) return;
    for (const obj of meshes) {
      const track = byName?.get(obj.userData.studioPart);
      if (track) {
        // Evaluate a moving group once. Skip groups still resting on the
        // table or already seated, including when scrubbing backwards.
        if (smooth && previous !== undefined &&
          (Math.max(tick, previous) <= track.start ||
           Math.min(tick, previous) >= track.start + track.steps)) continue;
        if (!poses.has(track))
          poses.set(track, smooth
            ? continuousPose(track, tick)
            : track.keys[clip(tick - track.start, 0, track.keys.length - 1)]);
        const [dx, dy, dz, yaw] = poses.get(track);
        obj.matrix
          .makeRotationY(rad(yaw))
          .setPosition(dx, dz, -dy)
          .multiply(obj.rest);
      } else obj.matrix.copy(obj.rest);
      obj.matrixWorldNeedsUpdate = true;
    }
    model.updateMatrixWorld(true);
    helper?.update();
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
  function render(project, shot, t, small = false, motionTime = t) {
    if (!model) return;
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
    const [x, y, z] = shot.target || [0, 0, height];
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
    assemble(shot.assembly, motionTime);
    if (shot.worktop) scene.background.setHex(0xc4a685);
    paint(project, shot);
    draw();
  }
  let last = 0;
  async function load(id) {
    const seq = ++last;
    const gltf = await new T.GLTFLoader().loadAsync("/api/mesh/" + id);
    if (seq !== last) return;
    if (model) {
      scene.remove(model);
      for (const m of meshes) {
        m.geometry.dispose();
        m.material.dispose();
        m.base.dispose();
      }
    }
    highlight(null);
    model = gltf.scene;
    scene.add(model);
    meshes.length = 0;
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
    applied = null;
    const box = new T.Box3().setFromObject(model);
    height = (box.max.y + box.min.y) / 2;
    orbit = null;
  }
  function highlight(name) {
    if (helper) {
      scene.remove(helper);
      helper.geometry.dispose();
      helper.material.dispose();
      helper = null;
    }
    selection = meshes.find((m) => m.userData.studioPart === name);
    if (selection) {
      helper = new T.BoxHelper(selection, 0xc4f479);
      scene.add(helper);
    }
    if (camera && model) draw();
  }
  canvas.onpointerdown = (e) => {
    if (!model || !pose) return;
    canvas.setPointerCapture(e.pointerId);
    drag = {
      x: e.clientX,
      y: e.clientY,
      yaw: pose.yaw,
      pitch: pose.pitch,
      width: pose.width,
    };
  };
  canvas.onpointermove = (e) => {
    if (!drag) return;
    const dx = e.clientX - drag.x,
      dy = e.clientY - drag.y;
    if (Math.abs(dx) + Math.abs(dy) < 3) return;
    drag.moved = true;
    orbit = {
      yaw: clip(drag.yaw - dx * 0.35, -180, 180),
      pitch: clip(drag.pitch + dy * 0.3, 1, 89),
      width: drag.width,
    };
    onOrbit(orbit);
  };
  canvas.onpointercancel = () => (drag = null);
  canvas.onpointerup = (e) => {
    if (!drag) return;
    if (!drag.moved) {
      const r = canvas.getBoundingClientRect();
      ray.setFromCamera(
        new T.Vector2(
          ((e.clientX - r.left) / r.width) * 2 - 1,
          1 - ((e.clientY - r.top) / r.height) * 2,
        ),
        camera,
      );
      const hit = ray.intersectObjects(meshes, false)[0];
      onPick(hit?.object.userData.studioPart || null);
    }
    drag = null;
  };
  canvas.addEventListener(
    "wheel",
    (e) => {
      e.preventDefault();
      if (!pose) return;
      orbit = {
        yaw: pose.yaw,
        pitch: pose.pitch,
        width: clip(pose.width * Math.exp(e.deltaY * 0.001), 0.4, 15),
      };
      onOrbit(orbit);
    },
    { passive: false },
  );
  return {
    load,
    render,
    highlight,
    reset() {
      orbit = null;
    },
    orbit: () => orbit,
    thumb(project, shot) {
      if (helper) helper.visible = false;
      const saved = orbit;
      orbit = null;
      render(project, shot, shot.assembly ? 0 : 0.5, true);
      orbit = saved;
      if (helper) helper.visible = true;
      const c = document.createElement("canvas");
      c.width = 224;
      c.height = 126;
      c.getContext("2d").drawImage(canvas, 0, 0, 224, 126);
      return c.toDataURL("image/jpeg", 0.84);
    },
  };
}
