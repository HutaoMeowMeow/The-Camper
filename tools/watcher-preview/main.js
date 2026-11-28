// Dev-only Watcher validation page. Not imported by the game; Vite's build only bundles the root index.html.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { clone as cloneSkinned } from 'three/addons/utils/SkeletonUtils.js';
import { addEyeshine, precompile } from '../../src/world/watcher.js';

const MODEL_URL = `${import.meta.env.BASE_URL}models/watcher.glb`;
const CROSSFADE = 0.4;
// ?firstSight=cold|warm holds the model back for 2 s, then adds it and times that frame; warm precompiles it first, as level loading will.
const FIRST_SIGHT = new URLSearchParams(location.search).get('firstSight');

// Same output settings as src/core/Renderer.js, so colours read as they will in the game.
const renderer = new THREE.WebGLRenderer({ antialias: window.devicePixelRatio < 1.5, powerPreference: 'high-performance' });
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.1;
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
document.body.prepend(renderer.domElement);

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(50, 1, 0.05, 80);
camera.position.set(2.6, 1.9, 4.6);
scene.add(camera);
const controls = new OrbitControls(camera, renderer.domElement);
controls.target.set(0, 1.3, 0);
controls.enableDamping = true;
controls.minDistance = 0.6;
controls.maxDistance = 20;

// --- Environment -----------------------------------------------------------
// Forest values copied from src/world/Forest.js and src/player/Flashlight.js.
const FOREST_FOG = 0x0b1424;
const forest = new THREE.Group();
forest.add(new THREE.HemisphereLight(0x4b5d8a, 0x15170f, 1.5));
const moon = new THREE.DirectionalLight(0xaabbe0, 0.9);
moon.position.copy(new THREE.Vector3(-0.3, 0.6, -0.75).normalize()).multiplyScalar(100);
forest.add(moon);
{
  // One InstancedMesh of trunks: a single draw call of scenery for scale and silhouette.
  const trunks = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.18, 0.26, 14, 7), new THREE.MeshStandardMaterial({ color: 0x2a2520, roughness: 1 }), 26);
  const m = new THREE.Matrix4();
  for (let i = 0; i < trunks.count; i++) {
    const a = i * 2.39996; // golden angle spread
    const r = 4 + (i % 7) * 1.6;
    m.makeTranslation(Math.cos(a) * r, 7, Math.sin(a) * r);
    trunks.setMatrixAt(i, m);
  }
  forest.add(trunks);
}

const neutral = new THREE.Group();
neutral.add(new THREE.HemisphereLight(0xffffff, 0x555555, 1.6));
const key = new THREE.DirectionalLight(0xffffff, 2.2);
key.position.set(3, 5, 6);
neutral.add(key);

const ground = new THREE.Mesh(new THREE.CircleGeometry(30, 48).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0x1d2118, roughness: 1 }));
const grid = new THREE.GridHelper(10, 10, 0x55657f, 0x2c3445);
grid.position.y = 0.002;
scene.add(ground, grid);

// Height ruler at x = -1.2: ticks every 0.5 m, a long tick at the 2.6 m design height.
{
  const pts = [-1.2, 0, 0, -1.2, 3, 0];
  for (let h = 0; h <= 3.001; h += 0.5) pts.push(-1.3, h, 0, -1.1, h, 0);
  pts.push(-1.45, 2.6, 0, -0.95, 2.6, 0);
  const g = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute(pts, 3));
  scene.add(new THREE.LineSegments(g, new THREE.LineBasicMaterial({ color: 0xc8a050, fog: false })));
}
const human = new THREE.Mesh(new THREE.CapsuleGeometry(0.22, 1.36, 4, 12), new THREE.MeshStandardMaterial({ color: 0x6d7a6a, roughness: 0.9 }));
human.position.set(1.3, 0.9, 0); // 0.22 + 1.36 + 0.22 = 1.8 m tall
scene.add(human);

const flashlight = new THREE.SpotLight(0xfff1dc, 13, 32, 0.44, 0.55, 1.2);
flashlight.position.set(0.18, -0.16, 0.45);
flashlight.target.position.set(0, 0, -6);
camera.add(flashlight, flashlight.target);

function setMode(mode) {
  const isForest = mode === 'forest';
  scene.remove(forest, neutral);
  scene.add(isForest ? forest : neutral);
  scene.fog = isForest ? new THREE.FogExp2(FOREST_FOG, 0.03) : null;
  scene.background = new THREE.Color(isForest ? FOREST_FOG : 0x5b6068);
  ground.material.color.set(isForest ? 0x1d2118 : 0x7a7d80);
  document.querySelectorAll('[data-mode]').forEach((b) => b.classList.toggle('on', b.dataset.mode === mode));
  state.mode = mode;
}

// --- State and UI ----------------------------------------------------------
const $ = (id) => document.getElementById(id);
const state = { mode: 'forest', paused: false, speed: 1, current: null, report: null };
const report = { load: 'pending' };
window.__watcher = { report, state, camera, controls, renderer, scene }; // read by automated checks

document.querySelectorAll('[data-mode]').forEach((b) => b.addEventListener('click', () => setMode(b.dataset.mode)));
$('flashlight').addEventListener('change', (e) => { flashlight.intensity = e.target.checked ? 13 : 0; });
$('human').addEventListener('change', (e) => { human.visible = e.target.checked; });
setMode('forest');

let model, mixer, skeletonHelper;
const actions = new Map();
const originalMaterials = new Map();

function play(name) {
  const next = actions.get(name);
  const prev = state.current && actions.get(state.current);
  if (!next || next === prev) return;
  next.reset().setEffectiveWeight(1).play();
  if (prev) {
    if ($('crossfade').checked) prev.crossFadeTo(next, CROSSFADE, false);
    else prev.stop();
  }
  state.current = name;
  $('scrub').max = next.getClip().duration;
  document.querySelectorAll('#clips button').forEach((b) => b.classList.toggle('on', b.textContent === name));
}

function setPaused(paused) {
  state.paused = paused;
  $('play').textContent = paused ? 'Play' : 'Pause';
}
$('play').addEventListener('click', () => setPaused(!state.paused));
$('speed').addEventListener('input', (e) => { state.speed = +e.target.value; $('speedOut').textContent = state.speed.toFixed(2); });
$('scrub').addEventListener('input', (e) => {
  setPaused(true);
  const action = actions.get(state.current);
  // Scrubbing shows one clip at full weight, so stop any crossfade in progress.
  actions.forEach((a) => { if (a !== action) a.stop(); });
  action.setEffectiveWeight(1).play().time = +e.target.value;
  mixer.update(0);
});

$('rawColors').addEventListener('change', (e) => {
  model.traverse((o) => {
    if (!o.isMesh) return;
    o.material = e.target.checked
      ? new THREE.MeshBasicMaterial({ vertexColors: !!o.geometry.attributes.color, color: o.geometry.attributes.color ? 0xffffff : originalMaterials.get(o).color })
      : originalMaterials.get(o);
  });
});
$('skeleton').addEventListener('change', (e) => { skeletonHelper.visible = e.target.checked; });

// --- Validation helpers ----------------------------------------------------
const box = new THREE.Box3();
function measure(object) {
  box.setFromObject(object, true); // precise: uses skinned vertex positions
  const size = box.getSize(new THREE.Vector3());
  return { minY: box.min.y, maxY: box.max.y, height: size.y, width: size.x, depth: size.z, center: box.getCenter(new THREE.Vector3()) };
}

/** Samples each clip on an independent clone: root drift, heading change, height range. */
function analyseClips(gltf) {
  const out = {};
  for (const clip of gltf.animations) {
    const probe = cloneSkinned(gltf.scene);
    const m = new THREE.AnimationMixer(probe);
    const a = m.clipAction(clip).play();
    const eyes = probe.getObjectByName('Watcher_Eyes');
    const root = probe.getObjectByProperty('isBone', true);
    const sample = (t) => {
      a.time = t;
      m.update(0);
      probe.updateMatrixWorld(true);
      const all = measure(probe);
      const eye = new THREE.Box3().setFromObject(eyes, true).getCenter(new THREE.Vector3());
      const rootPos = root.getWorldPosition(new THREE.Vector3());
      return { all, eye, rootPos, heading: Math.atan2(eye.x - rootPos.x, eye.z - rootPos.z) };
    };
    const steps = 24;
    let minH = Infinity, maxH = -Infinity, minFoot = Infinity, maxDrift = 0;
    const start = sample(0);
    const headings = [];
    for (let i = 0; i <= steps; i++) {
      const s = sample((clip.duration * i) / steps);
      minH = Math.min(minH, s.all.maxY);
      maxH = Math.max(maxH, s.all.maxY);
      minFoot = Math.min(minFoot, s.all.minY);
      maxDrift = Math.max(maxDrift, Math.hypot(s.rootPos.x - start.rootPos.x, s.rootPos.z - start.rootPos.z));
      headings.push(THREE.MathUtils.radToDeg(s.heading));
    }
    const end = sample(clip.duration);
    // Loop seam: the pose at t=0 vs t=duration should match for a seamless loop.
    let seam = 0;
    probe.traverse((o) => { if (o.isBone) o.userData.p = o.getWorldPosition(new THREE.Vector3()); });
    sample(0);
    probe.traverse((o) => { if (o.isBone) seam = Math.max(seam, o.userData.p.distanceTo(o.getWorldPosition(new THREE.Vector3()))); });
    let maxScaleDev = 0;
    for (const track of clip.tracks) {
      if (!track.name.endsWith('.scale')) continue;
      for (const v of track.values) maxScaleDev = Math.max(maxScaleDev, Math.abs(v - 1));
    }
    out[clip.name] = {
      duration: +clip.duration.toFixed(3),
      tracks: clip.tracks.length,
      topOfHead_m: [+minH.toFixed(3), +maxH.toFixed(3)],
      lowestPoint_m: +minFoot.toFixed(3),
      rootHorizontalDrift_m: +maxDrift.toFixed(3),
      rootDriftStartToEnd_m: +Math.hypot(end.rootPos.x - start.rootPos.x, end.rootPos.z - start.rootPos.z).toFixed(3),
      headingRange_deg: [+Math.min(...headings).toFixed(1), +Math.max(...headings).toFixed(1)],
      headingStartToEnd_deg: +(THREE.MathUtils.radToDeg(end.heading - start.heading)).toFixed(1),
      loopSeam_m: +seam.toFixed(4),
      maxScaleKeyDeviation: +maxScaleDev.toFixed(4),
    };
    m.uncacheRoot(probe);
  }
  return out;
}

function inspect(gltf) {
  const meshes = [];
  let tris = 0, textures = 0;
  const materials = new Set();
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    const g = o.geometry;
    const t = (g.index ? g.index.count : g.attributes.position.count) / 3;
    tris += t;
    materials.add(o.material);
    for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap', 'aoMap']) if (o.material[k]) textures++;
    let colorInfo = null;
    if (g.attributes.color) {
      const c = g.attributes.color, avg = [0, 0, 0];
      let min = Infinity, max = -Infinity;
      for (let i = 0; i < c.count; i++) for (let k = 0; k < 3; k++) {
        const v = c.getComponent(i, k);
        avg[k] += v; min = Math.min(min, v); max = Math.max(max, v);
      }
      const lin = new THREE.Color(avg[0] / c.count, avg[1] / c.count, avg[2] / c.count);
      colorInfo = { itemSize: c.itemSize, min: +min.toFixed(3), max: +max.toFixed(3), avgLinear: lin.toArray().map((v) => +v.toFixed(3)), avgSRGBHex: '#' + lin.getHexString(THREE.SRGBColorSpace) };
    }
    // Skin weights should sum to 1 per vertex, or the mesh drifts/shrinks when posed.
    let maxWeightError = 0;
    const w = g.attributes.skinWeight;
    if (w) for (let i = 0; i < w.count; i++) maxWeightError = Math.max(maxWeightError, Math.abs(w.getX(i) + w.getY(i) + w.getZ(i) + w.getW(i) - 1));
    meshes.push({
      name: o.name, skinned: !!o.isSkinnedMesh, triangles: t, vertices: g.attributes.position.count,
      material: o.material.name, materialType: o.material.type, vertexColorsFlag: o.material.vertexColors,
      baseColor: '#' + o.material.color.getHexString(THREE.SRGBColorSpace), roughness: o.material.roughness, metalness: o.material.metalness,
      emissive: '#' + o.material.emissive.getHexString(), colorAttribute: colorInfo, maxSkinWeightError: +maxWeightError.toFixed(5),
    });
  });
  const skinned = meshes.find((m) => m.skinned) && gltf.scene.getObjectByProperty('isSkinnedMesh', true);
  return { triangles: tris, drawCallsForModel: meshes.length, materials: materials.size, textures, bones: skinned ? skinned.skeleton.bones.length : 0, meshes };
}

// --- Load ------------------------------------------------------------------
const t0 = performance.now();
new GLTFLoader().load(MODEL_URL, async (gltf) => {
  report.load = 'ok';
  report.loadMs = Math.round(performance.now() - t0);
  model = gltf.scene;
  model.traverse((o) => { if (o.isMesh && o.material.name === 'Watcher_Eye') addEyeshine(o, flashlight); });
  model.traverse((o) => { if (o.isMesh) originalMaterials.set(o, o.material); });
  Object.assign(report, inspect(gltf));
  report.bindPose = (() => { model.updateMatrixWorld(true); const m = measure(model); return { height: +m.height.toFixed(3), minY: +m.minY.toFixed(3), width: +m.width.toFixed(3), depth: +m.depth.toFixed(3) }; })();
  // Facing: the eyes sit in front of the body, so their offset from the root gives the forward axis.
  {
    const eye = new THREE.Box3().setFromObject(model.getObjectByName('Watcher_Eyes'), true).getCenter(new THREE.Vector3());
    report.eyeHeight_m = +eye.y.toFixed(3);
    report.facing = Math.abs(eye.z) > Math.abs(eye.x) ? (eye.z > 0 ? '+Z' : '-Z') : (eye.x > 0 ? '+X' : '-X');
  }
  report.clips = analyseClips(gltf);
  if (FIRST_SIGHT) {
    report.firstSight = { mode: FIRST_SIGHT, programsBefore: renderer.info.programs.length };
    if (FIRST_SIGHT === 'warm') {
      const p0 = performance.now();
      await precompile(renderer, model, camera, scene);
      report.firstSight.precompileMs = Math.round(performance.now() - p0);
    }
    setTimeout(() => { scene.add(model); state.timeFirstSight = true; }, 2000);
  } else scene.add(model);

  skeletonHelper = new THREE.SkeletonHelper(model);
  skeletonHelper.visible = false;
  scene.add(skeletonHelper);

  mixer = new THREE.AnimationMixer(model);
  for (const clip of gltf.animations) {
    actions.set(clip.name, mixer.clipAction(clip));
    const b = document.createElement('button');
    b.textContent = clip.name;
    b.addEventListener('click', () => play(clip.name));
    $('clips').append(b);
  }
  Object.assign(window.__watcher, { model, mixer, actions });
  play(actions.has('Idle') ? 'Idle' : gltf.animations[0]?.name);
  console.log('[watcher-preview] report', report);
}, undefined, (error) => {
  report.load = 'failed';
  report.error = String(error?.message || error);
  $('error').textContent = `Failed to load ${MODEL_URL}: ${report.error}`;
  console.error(error);
});

// --- Loop ------------------------------------------------------------------
const timer = new THREE.Timer();
let frames = 0, frameAccum = 0, renderAccum = 0, lastStats = 0;
function resize() {
  renderer.setSize(window.innerWidth, window.innerHeight);
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
}
window.addEventListener('resize', resize);
resize();

renderer.setAnimationLoop((time) => {
  timer.update(time);
  const dt = Math.min(timer.getDelta(), 0.1);
  if (mixer && !state.paused) {
    mixer.update(dt * state.speed);
    const action = actions.get(state.current);
    $('scrub').value = action.time;
    $('timeOut').textContent = action.time.toFixed(2);
  }
  controls.update();
  const r0 = performance.now();
  renderer.render(scene, camera);
  renderAccum += performance.now() - r0;
  if (state.timeFirstSight) {
    state.timeFirstSight = false;
    Object.assign(report.firstSight, { renderMs: +(performance.now() - r0).toFixed(1), programsAfter: renderer.info.programs.length });
  }
  frameAccum += dt;
  frames++;
  if (performance.now() - lastStats > 500 && model) {
    lastStats = performance.now();
    const live = measure(model);
    report.live = {
      clip: state.current, mode: state.mode,
      fps: +(frames / frameAccum).toFixed(1), cpuRenderMs: +(renderAccum / frames).toFixed(2),
      sceneDrawCalls: renderer.info.render.calls, sceneTriangles: renderer.info.render.triangles,
      programs: renderer.info.programs.length, height: +live.height.toFixed(3), minY: +live.minY.toFixed(3),
    };
    frames = frameAccum = renderAccum = 0;
    $('stats').textContent =
      `GLB: ${report.load} (${report.loadMs} ms)\n` +
      `Tris ${report.triangles} · meshes ${report.drawCallsForModel} · mats ${report.materials} · textures ${report.textures} · bones ${report.bones}\n` +
      `Facing ${report.facing} · bind height ${report.bindPose.height} m · eyes ${report.eyeHeight_m} m\n` +
      `Clips: ${Object.entries(report.clips).map(([n, c]) => `${n} ${c.duration}s`).join(', ')}\n` +
      `Live: ${report.live.clip} · height ${report.live.height} m · feet ${report.live.minY} m\n` +
      `${report.live.fps} fps · render CPU ${report.live.cpuRenderMs} ms · scene calls ${report.live.sceneDrawCalls} · tris ${report.live.sceneTriangles}`;
  }
});
