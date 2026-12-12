// Blender hand-off. Export an optimized GLB (Y-up, metres, origin at the object's base,
// facing +Z), drop it in public/models/ and set its URL here, e.g. pine: `${BASE}models/pine.glb`.
// - Instanced kinds (trees, bushes, ferns, grass) use the GLB's first mesh: geometry + material.
// - Landmarks (tent, cabin, ...) are cloned whole at each placement; colliders stay procedural.
// null keeps the procedural stand-in, so the game always runs with no assets at all.
// Vite's base ('/The-Camper/' on GitHub Pages, set in vite.config.js); '/' when imported outside Vite (node tests).
const BASE = import.meta.env?.BASE_URL ?? '/';

export const MODEL_URLS = {
  pine: `${BASE}models/plant_pine_a.glb`, // Phase 3 forest set (generate_forest_trees.py / _understory.py / _deadwood.py)
  pineB: `${BASE}models/plant_pine_b.glb`,
  spruceB: `${BASE}models/plant_spruce_b.glb`,
  birchB: `${BASE}models/plant_birch_b.glb`,
  deadB: `${BASE}models/plant_dead_b.glb`,
  decorBracken: `${BASE}models/plant_bracken.glb`, // decor kinds are scattered by scatterDecor on its own RNG stream
  decorMushrooms: `${BASE}models/plant_mushrooms.glb`,
  decorMoss: `${BASE}models/plant_moss.glb`,
  kitForestFloor: `${BASE}models/kit_forest_floor.glb`, // branch piles and roots (decor); logs, stumps, rocks are in the kit but unused
  spruce: `${BASE}models/plant_spruce_a.glb`,
  birch: `${BASE}models/plant_birch_a.glb`,
  dead: `${BASE}models/plant_dead_a.glb`,
  bush: `${BASE}models/plant_bush.glb`,
  fern: `${BASE}models/plant_fern.glb`,
  grass: `${BASE}models/plant_grass.glb`,
  tent: `${BASE}models/camping_tent.glb`, // used by one camp tent only (props.js camp())
  cabin: null,
  rangerStation: `${BASE}models/ranger_station.glb`, // hollow shell with door and window openings; colliders stay procedural
  rangerProps: `${BASE}models/ranger_props.glb`, // station interior pieces, placed by name (props.js stationInterior)
  watchtower: null,
  car: null,
  // Camping pack (props.js Builder.place): cloned whole, or one named piece (firewood, supplies).
  backpack: `${BASE}models/camping_backpack.glb`,
  sleepingBag: `${BASE}models/sleeping_bag.glb`,
  lantern: `${BASE}models/camping_lantern.glb`,
  chair: `${BASE}models/camping_chair.glb`,
  cooler: `${BASE}models/camping_cooler.glb`,
  axe: `${BASE}models/camping_axe.glb`,
  firewood: `${BASE}models/firewood.glb`,
  supplies: `${BASE}models/camping_supplies.glb`,
  // Phase 0/1 environment kits (generate_environment_kit.py): pieces are placed by name.
  kitWood: `${BASE}models/kit_wood.glb`,
  firepit: `${BASE}models/env_firepit.glb`,
  kitSigns: `${BASE}models/kit_signs.glb`,
  kitTents: `${BASE}models/kit_tents.glb`,
  kitLine: `${BASE}models/kit_line.glb`,
  kitCar: `${BASE}models/kit_car.glb`,
  kitCamera: `${BASE}models/kit_camera.glb`,
  kitBoat: `${BASE}models/kit_boat.glb`,
  kitDock: `${BASE}models/kit_dock.glb`,
  kitLake: `${BASE}models/kit_lake.glb`, // shore banks, rocks, reeds, branches, belongings
  kitLandmarks: `${BASE}models/kit_landmarks.glb`, // watchtower, cabin, dead tree, ritual site, trailhead board, fallen pine (generate_landmarks.py)
  // Skinned, 10 clips (kept on the root's .animations); watcher.js clones it per appearance.
  watcher: `${BASE}models/watcher.glb`,
};

// Ordinary props are matte and mostly vertex-coloured: Lambert shades them cheaper than Standard on integrated GPUs.
// The car, camcorder and lantern keep their PBR materials (glass, metal, emissive flame), as do the station, tent and watcher.
const LAMBERT_MODELS = new Set(['backpack', 'sleepingBag', 'chair', 'cooler', 'axe', 'firewood', 'supplies', 'kitWood', 'firepit', 'kitSigns', 'kitTents', 'kitLine', 'kitBoat', 'kitDock', 'kitLandmarks', 'kitLake', 'pine', 'pineB', 'spruce', 'spruceB', 'birch', 'birchB', 'dead', 'deadB', 'bush', 'fern', 'grass', 'decorBracken', 'decorMushrooms', 'decorMoss', 'kitForestFloor']);

function toLambert(root, Lambert) {
  const converted = new Map();
  const swap = (m) => {
    if (!m.isMeshStandardMaterial) return m;
    if (!converted.has(m)) {
      converted.set(m, new Lambert({ name: m.name, color: m.color, vertexColors: m.vertexColors, emissive: m.emissive, emissiveIntensity: m.emissiveIntensity, map: m.map, transparent: m.transparent, opacity: m.opacity, side: m.side }));
    }
    return converted.get(m);
  };
  root.traverse((o) => { if (o.isMesh) o.material = Array.isArray(o.material) ? o.material.map(swap) : swap(o.material); });
}

// shortcut: one fixed timeout for every model, so a stalled request can't hang the loading screen; raise it if GLBs grow large.
const MODEL_TIMEOUT_MS = 20000;

/**
 * Loads every configured model; failures fall back to procedural geometry instead of stopping the game.
 * onProgress(fraction 0..1) reports bytes downloaded per model, averaged; a model counts as done once loaded or failed.
 */
export async function loadModels(urls = MODEL_URLS, onProgress = () => {}) {
  const models = new Map();
  const entries = Object.entries(urls).filter(([, url]) => url);
  if (entries.length === 0) {
    onProgress(1);
    return models;
  }

  const { GLTFLoader } = await import('three/addons/loaders/GLTFLoader.js');
  const { MeshLambertMaterial } = await import('three');
  const loader = new GLTFLoader();
  const done = entries.map(() => 0);
  const report = (i, fraction) => {
    done[i] = fraction;
    onProgress(done.reduce((sum, f) => sum + f, 0) / done.length);
  };
  await Promise.all(entries.map(async ([id, url], i) => {
    let timer;
    try {
      const timeout = new Promise((_, reject) => {
        timer = setTimeout(() => reject(new Error(`timed out after ${MODEL_TIMEOUT_MS / 1000} s`)), MODEL_TIMEOUT_MS);
      });
      // Download is 95% of a model's share; parsing finishes it.
      const progress = (e) => { if (e.lengthComputable) report(i, 0.95 * (e.loaded / e.total)); };
      const gltf = await Promise.race([loader.loadAsync(url, progress), timeout]);
      gltf.scene.animations = gltf.animations;
      if (LAMBERT_MODELS.has(id)) toLambert(gltf.scene, MeshLambertMaterial);
      models.set(id, gltf.scene);
    } catch (error) {
      console.warn(`Model "${id}" failed to load from ${url}; using the procedural version.`, error);
    } finally {
      clearTimeout(timer);
    }
    report(i, 1);
  }));
  return models;
}

/** The first mesh of a loaded model with its node transform baked in, for InstancedMesh kinds. */
export function instancedModel(models, id) {
  const root = models.get(id);
  if (!root) return null;
  root.updateMatrixWorld(true);
  let mesh = null;
  root.traverse((o) => { if (!mesh && o.isMesh) mesh = o; });
  if (!mesh) return null;
  return { geometry: mesh.geometry.clone().applyMatrix4(mesh.matrixWorld), material: mesh.material };
}
