import * as THREE from 'three';
import { createCircleCollider, createCollider } from './collision.js';
import { LAKE, SITES, TRAILS, WATER_Y, heightAt, siteDistance, trailDistance } from './terrain.js';
import { plantTree } from './vegetation.js';

const TAU = Math.PI * 2;
const PI = Math.PI;

export const C = {
  wood: 0x6b5038, darkWood: 0x3d2c1f, logWall: 0x584232, roof: 0x2e2a26, stone: 0x77756e, ash: 0x1b1a19,
  charred: 0x1a1410, ember: 0xff6a1a, metal: 0x5c6066, rust: 0x6e3b22, red: 0x9a1d16, white: 0xd9d4c4,
  pale: 0xbfb29a, black: 0x0c0c0d, mud: 0x2a2017, dirt: 0x3b2c1f, cloth: 0x9c927c, boat: 0x4f3a2a,
  station: 0x56604a, concrete: 0x5a5852, warm: 0xffc070, screen: 0x7fa6e8, recording: 0xff2a1a,
};

/** Unit triangular prism (tents, roofs): 1 wide on X, apex at y = 1, 1 long on Z, base at y = 0. */
export function prismGeometry() {
  const a = [-0.5, 0, -0.5], b = [0.5, 0, -0.5], c = [0, 1, -0.5], d = [-0.5, 0, 0.5], e = [0.5, 0, 0.5], f = [0, 1, 0.5];
  const tris = [d, e, f, b, a, c, a, d, f, a, f, c, e, b, c, e, c, f, a, b, e, a, e, d];
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute('position', new THREE.Float32BufferAttribute(tris.flat(), 3));
  geometry.computeVertexNormals();
  return geometry;
}

/** Unit shapes every prop is built from; each becomes one solid and one self-lit ("glow") instanced kind. */
export const SHAPES = {
  box: () => new THREE.BoxGeometry(1, 1, 1),
  cyl: () => new THREE.CylinderGeometry(0.5, 0.5, 1, 8),
  cone: () => new THREE.ConeGeometry(0.5, 1, 8),
  ico: () => new THREE.IcosahedronGeometry(0.5, 0),
  prism: prismGeometry,
};

/**
 * Places instanced parts, colliders and walkable platforms in a local frame (x, z, yaw, base height).
 * Local +Z is a prop's "front".
 */
export class Builder {
  constructor({ batcher, colliders, platforms, clear, lights, models, scene }) {
    Object.assign(this, { batcher, colliders, platforms, clear, lights, models, scene });
    this.frame(0, 0);
  }

  frame(x, z, ry = 0, baseY = heightAt(x, z)) {
    this.f = { x, z, ry, y: baseY, c: Math.cos(ry), s: Math.sin(ry), follow: false };
    return this;
  }

  /** Parts then sit on the terrain at their own position (footprints, things strewn over uneven ground). */
  follow() {
    this.f.follow = true;
    return this;
  }

  /** Runs fn in a child frame at local (lx, lz), rotated by ry, then restores this frame. */
  within(lx, lz, ry, fn) {
    const parent = this.f;
    const [x, z] = this.world(lx, lz);
    this.frame(x, z, parent.ry + ry, parent.follow ? heightAt(x, z) : parent.y);
    fn();
    this.f = parent;
  }

  world(lx, lz) {
    const f = this.f;
    return [f.x + lx * f.c + lz * f.s, f.z - lx * f.s + lz * f.c];
  }

  put(shape, color, lx, ly, lz, sx, sy, sz, ry = 0, rx = 0, rz = 0) {
    const [x, z] = this.world(lx, lz);
    const y = (this.f.follow ? heightAt(x, z) : this.f.y) + ly;
    this.batcher.add(shape, x, y, z, sx, sy, sz, this.f.ry + ry, rx, rz, color);
  }

  /** Parts [shape, color, x, y, z, sx, sy, sz, rx?, rz?] tipped over by `tilt` about local X, then yawed by ry. */
  group(parts, lx, ly, lz, ry = 0, tilt = 0) {
    const ct = Math.cos(tilt), st = Math.sin(tilt), c = Math.cos(ry), s = Math.sin(ry);
    for (const [shape, color, px, py, pz, sx, sy, sz, rx = 0, rz = 0] of parts) {
      const y = py * ct - pz * st;
      const z = py * st + pz * ct;
      this.put(shape, color, lx + px * c + z * s, ly + y, lz - px * s + z * c, sx, sy, sz, ry, rx + tilt, rz);
    }
  }

  box(lx, lz, sx, sz, ry = 0) {
    const [x, z] = this.world(lx, lz);
    this.colliders.push(createCollider(x, z, sx, sz, this.f.ry + ry));
  }

  post(lx, lz, r) {
    const [x, z] = this.world(lx, lz);
    this.colliders.push(createCircleCollider(x, z, r));
  }

  platform(lx, lz, sx, sz, top, ry = 0) {
    const [x, z] = this.world(lx, lz);
    this.platforms.push({ ...createCollider(x, z, sx, sz, this.f.ry + ry), top: this.f.y + top });
  }

  /** Keeps scattered trees and ground cover out of a radius. */
  reserve(lx, lz, r) {
    const [x, z] = this.world(lx, lz);
    this.clear.push({ x, z, r });
  }

  light(name, lx, ly, lz, color, intensity, distance, decay = 1.7) {
    const [x, z] = this.world(lx, lz);
    this.lights.push({ name, x, y: this.f.y + ly, z, color, intensity, distance, decay });
  }

  tree(kind, lx, lz, scale = 1, ry = 0) {
    const [x, z] = this.world(lx, lz);
    plantTree(this.batcher, this.colliders, kind, x, z, scale, ry, 0xe0e0e0);
    this.clear.push({ x, z, r: 1.4 });
  }

  /** A Blender model replaces the procedural parts when models.js provides one; colliders stay procedural. */
  model(id, build) {
    const source = this.models.get(id);
    if (!source) {
      build();
      return false;
    }
    const object = source.clone(); // shares geometry and materials with the one loaded GLB
    object.position.set(this.f.x, this.f.y, this.f.z);
    object.rotation.y = this.f.ry;
    this.scene.add(object);
    return true;
  }

  /**
   * Clones a Blender model, or one named piece of it, resting `ly` above the base with its footprint
   * centred on local (lx, lz). Rotation: `tilt` about X, then `roll` about Z, then yaw `ry`.
   * Runs `build` (the procedural stand-in) and returns null when the model did not load.
   * `inst`: a single-mesh static piece joins the batcher (one InstancedMesh per kind and chunk, tinted by `color`; `basic` makes
   * the kind an unlit vertex-colour material) instead of being cloned; the returned object is then not in the scene.
   * Other clones are static (matrixAutoUpdate off) unless `dynamic`.
   */
  place(id, build, lx, ly, lz, { ry = 0, tilt = 0, roll = 0, piece = null, inst = false, color = 0xffffff, basic = false, dynamic = false } = {}) {
    const model = this.models.get(id);
    const source = piece ? model?.getObjectByName(piece) : model;
    if (!source) {
      build?.();
      return null;
    }
    const object = source.clone(); // shares geometry and materials with the one loaded GLB
    object.rotation.set(tilt, this.f.ry + ry, roll, 'YZX');
    object.updateMatrixWorld(true);
    const box = new THREE.Box3().setFromObject(object, true);
    const [x, z] = this.world(lx, lz);
    const y = (this.f.follow ? heightAt(x, z) : this.f.y) + ly;
    object.position.set(x - (box.min.x + box.max.x) / 2, y - box.min.y, z - (box.min.z + box.max.z) / 2);
    object.updateMatrixWorld(true);
    const meshes = [];
    object.traverse((o) => { if (o.isMesh) meshes.push(o); });
    if (inst && meshes.length === 1 && !meshes[0].isSkinnedMesh) {
      const mesh = meshes[0];
      const kind = `${id}:${piece ?? ''}${basic ? ':basic' : ''}`;
      if (!this.batcher.kinds.has(kind)) {
        const material = basic ? new THREE.MeshBasicMaterial({ vertexColors: true, fog: true }) : mesh.material;
        this.batcher.define(kind, mesh.geometry, material);
      }
      this.batcher.addMatrix(kind, mesh.matrixWorld, color);
      return object;
    }
    if (!dynamic) object.traverse((o) => { o.matrixAutoUpdate = false; });
    this.scene.add(object);
    return object;
  }
}

const face = (x, z, tx, tz) => Math.atan2(tx - x, tz - z);

// kit_landmarks.glb pieces (generate_landmarks.py prints these as CENTRE lines): footprint centre x, z and lowest y in the piece's design frame.
// They recover each piece's design origin, which lands exactly on the frame origin, so colliders and cloth attach points keep their coordinates.
const LAND = {
  Tower: [0.003, 0, -0.05], Tower_Ladder: [0.128, 2.628, 0], Cabin: [0.561, 0.911, -0.04], Dead_Tree: [0.363, -0.545, -0.08],
  Ritual_Stones: [-0.045, -0.195, -0.12], Ritual_Effigy: [0.001, -0.012, -0.02], Ritual_Ground: [-0.408, -0.123, -0.02],
  Trail_Board: [0.08, 0.051, -0.1], Fallen_Pine: [-0.53, 0, -0.642],
  Dock_Deck: [0, 0.001, 0.18], Dock_Piles: [0, 0.032, -2.4],
  Boat_Hull: [-0.008, -0.025, 0.1],
};
/** Places one landmark piece in the current frame; runs `build` (the procedural stand-in) and returns null when the model is missing. */
function land(b, name, build, kit = 'kitLandmarks', piece = `Land_${name}`) {
  const source = b.models.get(kit)?.getObjectByName(piece);
  if (!source) {
    build?.();
    return null;
  }
  const [x, z, y] = LAND[name];
  const object = source.clone();
  // Not b.place: it centres on the rotated bounds, which shifts lopsided pieces on turned frames off their colliders.
  const box = new THREE.Box3().setFromObject(object, true);
  object.position.x -= (box.min.x + box.max.x) / 2 - x;
  object.position.y -= box.min.y - y;
  object.position.z -= (box.min.z + box.max.z) / 2 - z;
  object.position.applyAxisAngle(THREE.Object3D.DEFAULT_UP, b.f.ry).add(new THREE.Vector3(b.f.x, b.f.y, b.f.z));
  object.rotation.y = b.f.ry;
  object.updateMatrixWorld(true);
  object.traverse((o) => { o.matrixAutoUpdate = false; });
  b.scene.add(object);
  return object;
}

// Small reusable part lists (see Builder.group); all face +Z.
const CHAIR = (color) => [
  ['box', color, 0, 0.45, 0, 0.5, 0.05, 0.45],
  ['box', color, 0, 0.75, -0.22, 0.5, 0.55, 0.04],
  ...[[-0.22, 0.18], [0.22, 0.18], [-0.22, -0.2], [0.22, -0.2]].map(([x, z]) => ['cyl', C.metal, x, 0.22, z, 0.03, 0.45, 0.03]),
];
const BACKPACK = (color) => [
  ['box', color, 0, 0.27, 0, 0.36, 0.52, 0.24],
  ['box', color, 0, 0.2, 0.15, 0.28, 0.24, 0.08],
  ['box', C.black, 0, 0.56, -0.02, 0.3, 0.07, 0.2],
];
const LANTERN = (lit) => [
  ['cyl', C.metal, 0, 0.03, 0, 0.16, 0.06, 0.16],
  [lit ? 'glowIco' : 'ico', lit ? C.warm : 0x3a3a30, 0, 0.15, 0, 0.13, 0.17, 0.13],
  ['cyl', C.metal, 0, 0.27, 0, 0.12, 0.05, 0.12],
];
export const STICK_FIGURE = (s) => [
  ['cyl', C.darkWood, 0, 0.5 * s, 0, 0.04 * s, 0.7 * s, 0.04 * s],
  ['cyl', C.darkWood, 0, 0.7 * s, 0, 0.03 * s, 0.6 * s, 0.03 * s, 0, PI / 2],
  ['cyl', C.darkWood, -0.1 * s, 0.05 * s, 0, 0.03 * s, 0.4 * s, 0.03 * s, 0, 0.35],
  ['cyl', C.darkWood, 0.1 * s, 0.05 * s, 0, 0.03 * s, 0.4 * s, 0.03 * s, 0, -0.35],
  ['ico', C.cloth, 0, 0.95 * s, 0, 0.16 * s, 0.2 * s, 0.16 * s],
];

function logSeat(b, lx, lz, ry, length = 2.2) {
  b.place('kitWood', () => b.put('cyl', C.wood, lx, 0.22, lz, 0.44, length, 0.44, ry, 0, PI / 2), lx, 0, lz,
    { ry, inst: true, piece: length > 2 ? 'Wood_LogSeatLong' : 'Wood_LogSeatShort' });
  b.box(lx, lz, length, 0.44, ry);
}

/** Stump from the Blender wood kit (`piece`), or a plain cylinder. */
function stump(b, lx, lz, d, piece) {
  b.place('kitWood', () => b.put('cyl', C.wood, lx, 0.25, lz, d, 0.5, d), lx, 0, lz, { piece, inst: true });
}

// Footprint of public/models/camping_tent.glb (see assets/models/blender/generate_camping_tent.py):
// fabric 1.7 x 2.2 m with hem pegs just outside it, side guylines staked at x = ±1.7, end guylines
// at z = ±2.25. Thin boxes along each guyline block the rope and its stake without walling off the
// whole 3.5 x 4.6 m spread.
const TENT_GLB_COLLIDERS = [
  [0, 0, 2.1, 2.3],
  ...[-0.37, 0.37].flatMap((z) => [[-1.3, z, 0.9, 0.08], [1.3, z, 0.9, 0.08]]),
  [0, -1.7, 0.08, 1.2],
  [0, 1.7, 0.08, 1.2],
];

/** `blender` uses the Blender tent model when it loaded; otherwise (and for every other tent) the procedural one. */
function tent(b, lx, lz, ry, color, { collapsed = false, glowing = false, blender = false, piece = collapsed ? 'Tent_Collapsed' : 'Tent_Closed' } = {}) {
  b.within(lx, lz, ry, () => {
    const build = () => {
      if (collapsed) {
        b.put('prism', color, 0, 0, 0, 2.5, 0.45, 2.6, 0, 0, 0.18);
        b.put('cyl', C.metal, 0.6, 0.45, 0.9, 0.03, 1.4, 0.03, 0, 0.7, 0.9); // snapped pole
        return;
      }
      b.put(glowing ? 'glowPrism' : 'prism', color, 0, 0, 0, 2.2, 1.4, 2.6);
      b.put('prism', C.black, 0, 0, 1.31, 0.9, 1.0, 0.03); // door
    };
    if (blender && b.model('tent', build)) {
      for (const [x, z, sx, sz] of TENT_GLB_COLLIDERS) b.box(x, z, sx, sz);
      b.reserve(0, 0, 1.3); // the open door shows the groundsheet; keep grass from growing through it
    } else {
      if (!blender) b.place('kitTents', build, 0, 0, 0, { piece, inst: true, color, basic: glowing }); // one neutral mesh per shape, tinted by `color`; the lit tent is unlit (glow baked into its vertex colours)
      b.box(0, 0, 2.3, 2.7);
    }
  });
}

/** Prints alternate left/right along a polyline of world points, following the terrain. */
function footprints(b, points, { stride, length, width = 0.11, color = C.mud, gap = 0.13 }) {
  b.frame(0, 0, 0, 0).follow();
  let carry = 0;
  let side = 1;
  for (let i = 1; i < points.length; i++) {
    const [ax, az] = points[i - 1];
    const dx = points[i][0] - ax;
    const dz = points[i][1] - az;
    const len = Math.hypot(dx, dz);
    let t = carry;
    for (; t < len; t += stride) {
      const px = ax + (dx * t) / len + (-dz / len) * gap * side;
      const pz = az + (dz * t) / len + (dx / len) * gap * side;
      b.put('ico', color, px, 0.012, pz, width, 0.03, length, Math.atan2(dx, dz));
      side = -side;
    }
    carry = t - len;
  }
}

/** Two dark furrows, as if something heavy was pulled along the points. */
function dragMarks(b, points) {
  b.frame(0, 0, 0, 0).follow();
  for (let i = 1; i < points.length; i++) {
    const [ax, az] = points[i - 1];
    const dx = points[i][0] - ax;
    const dz = points[i][1] - az;
    const len = Math.hypot(dx, dz);
    const steps = Math.ceil(len / 1.5);
    for (let k = 0; k < steps; k++) {
      const t = (k + 0.5) / steps;
      for (const side of [-0.22, 0.22]) {
        b.put('box', C.mud, ax + dx * t + (-dz / len) * side, 0.01, az + dz * t + (dx / len) * side, 0.12, 0.03, len / steps + 0.05, Math.atan2(dx, dz));
      }
    }
  }
}

function camp(b) {
  const s = SITES.camp;
  b.frame(s.x, s.z);

  // Fire pit (the light and flames are added by Forest).
  b.place('firepit', () => {
    for (let i = 0; i < 10; i++) {
      const a = (i / 10) * TAU;
      b.put('ico', C.stone, Math.cos(a) * 0.8, 0.06, Math.sin(a) * 0.8, 0.34, 0.24, 0.3, a);
    }
    b.put('cyl', C.ash, 0, 0.01, 0, 1.4, 0.03, 1.4);
    b.put('cyl', C.charred, 0, 0.12, 0, 0.16, 1.0, 0.16, 0.4, 0, PI / 2);
    b.put('cyl', C.charred, 0, 0.15, 0, 0.14, 0.9, 0.14, 2.1, 0, PI / 2);
  }, 0, 0, 0, { inst: true });
  b.put('glowIco', C.ember, 0, 0.06, 0, 0.7, 0.1, 0.7);
  b.post(0, 0, 0.95);
  b.light('campfire', 0, 0.9, 0, 0xff8a3c, 30, 26, 1.6);

  logSeat(b, 0, -2.7, 0);
  logSeat(b, -2.6, 0.5, PI / 2 - 0.3);
  logSeat(b, 2.5, 1.2, PI / 2 + 0.35, 1.8);
  const chairRy = face(1.6, -1.6, 0, 0);
  b.place('chair', () => b.group(CHAIR(0x2d4b5e), 1.6, 0, -1.6, chairRy), 1.6, 0, -1.6, { ry: chairRy, inst: true });
  b.box(1.6, -1.6, 0.62, 0.56, chairRy);
  // Knocked onto its back.
  b.place('chair', () => b.group(CHAIR(0x5e2d2d), -1.7, 0.25, 2.4, 2.2, -PI / 2), -1.7, 0, 2.4, { ry: 2.2, tilt: -PI / 2, inst: true });
  b.box(-1.7, 2.4, 0.66, 0.9, 2.2);

  // Stump with a dead lantern.
  stump(b, -2.9, -2.4, 0.6, 'Wood_StumpLantern');
  b.post(-2.9, -2.4, 0.32);
  b.place('lantern', () => b.group(LANTERN(false), -2.9, 0.5, -2.4), -2.9, 0.5, -2.4, { ry: 0.7 })
    ?.getObjectByName('Lantern_Flame').removeFromParent(); // burnt out

  // Cooking gear left by the fire.
  for (const [piece, x, z, ry] of [
    ['Supplies_Stove', -0.95, -1.8, 0.3], ['Supplies_CookPot', -0.55, -1.95, 1.1], ['Supplies_Mug_1', -0.25, -2.2, 2.0],
    ['Supplies_WaterBottle', -1.35, -2.15, 0], ['Supplies_SteelBottle', -1.0, -2.25, 0.4],
  ]) b.place('supplies', null, x, 0, z, { ry, piece, inst: true });

  // Tents around the fire: one zipped shut with a light still on inside, one flattened.
  tent(b, -6.5, -5.5, face(-6.5, -5.5, 0, 0), 0x3e5a3a);
  tent(b, 6.2, -6.4, face(6.2, -6.4, 0, 0), 0xb0562a, { blender: true });
  tent(b, -7.5, 5, face(-7.5, 5, 0, 0), 0x2f4a6e, { collapsed: true });
  tent(b, 7.5, 5.2, face(7.5, 5.2, 0, 0), 0x6a2618, { glowing: true });

  for (const [color, x, ly, z, ry, tilt] of [[0x3f5d3a, -4.6, 0, -3.4, 0.8, 0], [0x8a3022, 3.4, 0.16, -4.2, 2.4, PI / 2], [0x34445e, -9.2, 0.16, 3.2, -0.6, PI / 2]]) {
    b.place('backpack', () => b.group(BACKPACK(color), x, ly, z, ry, tilt), x, 0, z, { ry, tilt, inst: true });
  }

  // Cooler on its side with the lid facing the spilled food.
  b.place('cooler', () => b.group([['box', 0xd8d8d0, 0, 0.21, 0, 0.7, 0.42, 0.42], ['box', 0x2a5a8a, 0, 0.44, 0, 0.72, 0.06, 0.44]], 3.8, 0.21, 2.6, 1.2, PI / 2),
    3.8, 0, 2.6, { ry: 1.2, tilt: PI / 2 });
  b.box(3.8, 2.6, 0.7, 0.44, 1.2);
  for (const [x, z, piece, tilt] of [[4.4, 3.1, 'Supplies_TinCan', PI / 2], [4.9, 2.4, 'Supplies_FoodBox', 0], [4.2, 3.7, 'Supplies_TinCan', PI / 2], [5.3, 3.3, 'Supplies_Mug_2', PI / 2]]) {
    b.place('supplies', () => b.put('cyl', 0x9a3a2a, x, 0.04, z, 0.07, 0.12, 0.07, x, 0, PI / 2), x, 0, z, { ry: x, tilt, piece, inst: true });
  }

  // Firewood pile and an axe left in the chopping stump.
  b.place('firewood', () => {
    for (let i = 0; i < 6; i++) b.put('cyl', C.wood, 10.5, 0.12 + Math.floor(i / 3) * 0.22, -1.3 + (i % 3) * 0.24 + Math.floor(i / 3) * 0.12, 0.22, 1.0, 0.22, 0, 0, PI / 2);
  }, 10.5, 0, -1);
  b.box(10.5, -1, 1.0, 0.85);
  stump(b, 10.2, 1.3, 0.55, 'Wood_StumpChop');
  // Blade sunk 3 cm into the stump top, handle rising toward camp; 0.29 m: blade centre to the footprint centre.
  b.place('axe', () => {
    b.put('box', C.wood, 10.2, 0.75, 1.3, 0.05, 0.7, 0.04, 0, 0, 0.5);
    b.put('box', C.metal, 10.05, 0.48, 1.3, 0.18, 0.12, 0.03, 0, 0, 0.5);
  }, 10.2 - 0.29 * Math.cos(0.3), 0.47, 1.3 + 0.29 * Math.sin(0.3), { ry: 0.3, tilt: PI / 2, roll: -0.4 });
  b.post(10.2, 1.3, 0.3);

  // Clothesline between two posts.
  for (const z of [-3, -9]) { b.put('cyl', C.wood, -11, 1.0, z, 0.08, 2.0, 0.08); b.post(-11, z, 0.1); }
  // Line_Set: sagging rope with the shirt and towel hanging from it (hem 1.19 m, so the rope's lowest point is at 1.8 m).
  if (!b.place('kitLine', null, -11, 1.19, -6, { piece: 'Line_Set' })) {
    b.put('box', C.pale, -11, 1.9, -6, 0.015, 0.015, 6);
    b.put('box', 0x6a6a72, -11, 1.6, -5.2, 0.04, 0.6, 0.5);
    b.put('box', 0x8a2a24, -11, 1.65, -7.3, 0.04, 0.5, 0.45);
  }

  // A camera on a tripod pointed at the trees, still recording.
  b.within(-3, -9, PI, () => {
    // Cam_Rig: tripod and camcorder in one mesh (the camcorder sits 1.297 m up, 3 cm behind the footprint centre).
    if (!b.place('kitCamera', null, 0, 0, 0, { piece: 'Cam_Rig' })) {
      for (let i = 0; i < 3; i++) {
        const a = (i / 3) * TAU;
        b.put('cyl', C.metal, Math.sin(a) * 0.22, 0.65, Math.cos(a) * 0.22, 0.025, 1.35, 0.025, a, 0.33);
      }
      b.put('box', C.black, 0, 1.35, 0, 0.16, 0.12, 0.24);
      b.put('cyl', C.black, 0, 1.36, 0.16, 0.08, 0.1, 0.08, 0, PI / 2);
    }
    b.put('glowBox', C.recording, 0.06, 1.43, -0.12, 0.025, 0.025, 0.01);
    b.post(0, 0, 0.3);
  });

  // A phone face-up in the leaves north of camp, screen still lit.
  b.frame(-6, -17).put('glowBox', C.screen, 0, 0.02, 0, 0.075, 0.012, 0.15, 0.4);
  b.frame(-6, -17).put('box', C.black, 0, 0.012, 0, 0.085, 0.012, 0.16, 0.4);

  // Bare footprints with a stride no person has leave the flattened tent, then stop dead.
  footprints(b, [[-9, 5.5], [-16, 6.2], [-23, 8.5], [-30, 10]], { stride: 1.75, length: 0.38, width: 0.14, gap: 0.16 });
  // Ordinary boot prints heading for the lake.
  footprints(b, [[-2.5, -3.2], [-9, -10.2], [-17.6, -21.6]], { stride: 0.72, length: 0.29, color: 0x2e2419 });
  // Something dragged a sleeping bag out of the orange tent into the forest.
  dragMarks(b, [[6.9, -7.6], [10, -12], [14.3, -18.2]]);
  b.frame(15, -19);
  b.place('sleepingBag', () => b.put('cyl', 0x2f5f8a, 0, 0.12, 0, 0.5, 1.8, 0.26, 0.6, 0, PI / 2), 0, 0, 0, { ry: Math.atan2(4.3, -6.2) + PI }); // hood first, the way it was pulled
  b.reserve(0, 0, 2);
}

function cabin(b) {
  const s = SITES.cabin;
  b.frame(s.x, s.z, Math.atan2(-13, 8)); // front door faces the trail from camp
  const W = 6, D = 5, H = 2.6, F = 0.3;
  const shell = () => { // procedural stand-in, used only if kit_landmarks.glb is missing
    b.put('box', C.darkWood, 0, F / 2, 0, W, F, D);
    b.put('box', C.logWall, 0, F + H / 2, -D / 2, W, H, 0.22);
    b.put('box', C.logWall, -W / 2, F + H / 2, 0, 0.22, H, D);
    b.put('box', C.logWall, W / 2, F + H / 2, 0, 0.22, H, D);
    b.put('box', C.logWall, -1.75, F + H / 2, D / 2, 2.5, H, 0.22);
    b.put('box', C.logWall, 1.75, F + H / 2, D / 2, 2.5, H, 0.22);
    b.put('box', C.logWall, 0, F + 2.3, D / 2, 1, 0.6, 0.22);
    // Log courses on the outside of the back and side walls, plus corner posts.
    for (let i = 0; i < 8; i++) {
      const y = F + 0.16 + i * 0.32;
      b.put('cyl', C.logWall, 0, y, -D / 2 - 0.1, 0.26, W + 0.3, 0.26, 0, 0, PI / 2);
      b.put('cyl', C.logWall, -W / 2 - 0.1, y, 0, 0.26, D + 0.3, 0.26, 0, PI / 2);
      b.put('cyl', C.logWall, W / 2 + 0.1, y, 0, 0.26, D + 0.3, 0.26, 0, PI / 2);
    }
    for (const [x, z] of [[-W / 2, D / 2], [W / 2, D / 2]]) b.put('cyl', C.logWall, x, F + H / 2, z, 0.3, H, 0.3);
    b.put('box', C.black, W / 2 + 0.24, F + 1.5, 0.5, 0.02, 0.7, 0.9);
    b.put('box', C.black, -W / 2 - 0.24, F + 1.5, -0.6, 0.02, 0.7, 0.9);
    b.put('prism', C.roof, 0, F + H, 0, D + 0.9, 1.5, W + 0.8, PI / 2);
    b.put('box', C.stone, W / 2 + 0.45, 2.4, -1, 0.7, 4.8, 0.7);

    // Door hanging open outward from its right-hand hinge.
    const open = 1.1;
    b.put('box', C.darkWood, 0.5 - 0.45 * Math.cos(open), F + 1, D / 2 + 0.11 + 0.45 * Math.sin(open), 0.9, 2, 0.05, open);

    // Porch with a roof, two posts and a chair.
    b.put('box', C.wood, 0, 0.2, D / 2 + 0.9, W, 0.12, 1.8);
    b.put('box', C.wood, 0, 0.06, D / 2 + 2, 1.2, 0.1, 0.4);
    b.put('box', C.roof, 0, F + H - 0.1, D / 2 + 0.95, W + 0.4, 0.08, 1.9, 0, 0.12);
    for (const x of [-2.9, 2.9]) b.put('cyl', C.wood, x, 1.4, D / 2 + 1.7, 0.14, 2.6, 0.14);

    // Inside: table, a stained bed.
    b.put('box', C.wood, -1.6, F + 0.75, -1.4, 1.2, 0.05, 0.7);
    for (const [x, z] of [[-2.1, -1.65], [-1.1, -1.65], [-2.1, -1.15], [-1.1, -1.15]]) b.put('box', C.wood, x, F + 0.37, z, 0.05, 0.74, 0.05);
    b.put('box', C.darkWood, 2.2, F + 0.18, -1.3, 0.9, 0.35, 1.9);
    b.put('box', 0x8a8472, 2.2, F + 0.42, -1.3, 0.85, 0.14, 1.85);
    b.put('box', 0x3a1210, 2.25, F + 0.5, -1.0, 0.5, 0.01, 0.6);
    // The back wall is covered in tally marks.
    for (let row = 0; row < 3; row++) {
      for (let g = 0; g < 7; g++) {
        const x0 = -2.5 + g * 0.72;
        const y = F + 1.2 + row * 0.42;
        for (let m = 0; m < 4; m++) b.put('box', C.pale, x0 + m * 0.07, y, -D / 2 + 0.12, 0.018, 0.24, 0.01);
        b.put('box', C.pale, x0 + 0.1, y, -D / 2 + 0.125, 0.018, 0.3, 0.01, 0, 0, 1.0);
      }
    }
  };
  land(b, 'Cabin', shell);
  // Loose furniture stays procedural (the lamp is still burning): porch chair, lantern on the table, a chair on its back.
  b.group(CHAIR(C.wood), -2, 0.26, D / 2 + 0.9, 0.4);
  b.group(LANTERN(true), -1.4, F + 0.78, -1.3);
  b.group(CHAIR(C.wood), -0.5, F + 0.25, -0.4, 1.9, -PI / 2);

  for (const [x, z, sx, sz] of [[0, -D / 2, W, 0.22], [-W / 2, 0, 0.22, D], [W / 2, 0, 0.22, D], [-1.75, D / 2, 2.5, 0.22], [1.75, D / 2, 2.5, 0.22]]) b.box(x, z, sx, sz);
  b.box(W / 2 + 0.45, -1, 0.7, 0.7);
  b.box(-1.6, -1.4, 1.2, 0.7);
  b.box(2.2, -1.3, 0.9, 1.9);
  for (const x of [-2.9, 2.9]) b.post(x, D / 2 + 1.7, 0.1);
  b.platform(0, 0, W, D, F);
  b.platform(0, D / 2 + 0.9, W, 1.8, 0.26);
  b.reserve(0, 0.8, 6.5);
}

function rangerStation(b) {
  const s = SITES.ranger;
  b.frame(s.x, s.z, PI / 4);
  const W = 5, D = 4, H = 2.8, F = 0.35, T = 0.22;
  b.model('rangerStation', () => {
    b.put('box', C.concrete, 0, F / 2, 0, W + 0.3, F, D + 0.3);
    // Hollow shell round a door gap (x 0.325..1.275). The door itself is Chapter Three's, so it can open.
    b.put('box', C.station, 0, F + H / 2, -D / 2 + T / 2, W, H, T);
    for (const x of [-1, 1]) b.put('box', C.station, x * (W / 2 - T / 2), F + H / 2, 0, T, H, D);
    b.put('box', C.station, -1.0875, F + H / 2, D / 2 - T / 2, 2.825, H, T);
    b.put('box', C.station, 1.8875, F + H / 2, D / 2 - T / 2, 1.225, H, T);
    b.put('box', C.station, 0.8, F + 2.4, D / 2 - T / 2, 0.95, 0.8, T);
    b.put('box', 0x3a3128, 0, F + 0.02, 0, W - 0.4, 0.04, D - 0.4);
    b.put('box', 0x46463f, 0, F + H - 0.05, 0, W - 0.2, 0.1, D - 0.2);
    b.put('box', 0x2b2f2a, 0, F + H + 0.25, 0, W + 0.8, 0.12, D + 1.2, 0, 0.12);
    b.put('glowBox', 0x5a4628, -1.3, F + 1.5, D / 2 + 0.03, 1.1, 0.75, 0.03); // a light left on inside
    b.put('box', C.black, W / 2 + 0.03, F + 1.5, 0, 0.03, 0.75, 1.2);
    b.put('box', 0x4a3420, 0, F + H - 0.2, D / 2 + 0.06, 2.4, 0.38, 0.05);
    b.put('glowBox', C.warm, 0.8, F + 2.25, D / 2 + 0.1, 0.26, 0.14, 0.12);
    b.put('box', C.wood, 0, F - 0.05, D / 2 + 0.8, W, 0.1, 1.6);
    for (const x of [-2.45, 2.45]) {
      b.put('box', C.wood, x, F + 0.9, D / 2 + 0.8, 0.06, 0.08, 1.6);
      b.put('box', C.wood, x, F + 0.45, D / 2 + 1.55, 0.08, 0.9, 0.08);
    }
    // Radio mast with a red beacon.
    b.put('cyl', C.metal, -W / 2 + 0.4, 6, -D / 2 - 0.4, 0.08, 12, 0.08);
    b.put('glowIco', C.recording, -W / 2 + 0.4, 12.1, -D / 2 - 0.4, 0.2, 0.2, 0.2);
    for (const [x, z] of [[W / 2 + 0.8, -1], [W / 2 + 0.8, -0.3]]) b.put('cyl', C.rust, x, 0.45, z, 0.6, 0.9, 0.6);
    b.put('cyl', C.rust, W / 2 + 1.5, 0.3, -0.6, 0.6, 0.9, 0.6, 0.3, 0, PI / 2);
  });
  // Notice board of missing-person posters, one of them crossed out.
  b.within(-3.8, 3.4, 0.3, () => {
    for (const x of [-0.75, 0.75]) b.put('cyl', C.wood, x, 1, 0, 0.1, 2, 0.1);
    b.put('box', C.wood, 0, 1.5, 0, 1.7, 1.0, 0.06);
    for (const [x, y] of [[-0.5, 1.7], [-0.1, 1.65], [0.35, 1.72], [-0.3, 1.3], [0.4, 1.3]]) b.put('box', 0xc8c0a8, x, y, 0.04, 0.3, 0.38, 0.01);
    b.put('box', C.red, 0.4, 1.3, 0.05, 0.04, 0.42, 0.01, 0, 0, 0.7);
    b.put('box', C.red, 0.4, 1.3, 0.05, 0.04, 0.42, 0.01, 0, 0, -0.7);
    b.box(0, 0, 1.8, 0.2);
  });
  b.box(0, -D / 2 + T / 2, W, T);
  for (const x of [-1, 1]) b.box(x * (W / 2 - T / 2), 0, T, D);
  b.box(-1.0875, D / 2 - T / 2, 2.825, T);
  b.box(1.8875, D / 2 - T / 2, 1.225, T);
  b.post(-W / 2 + 0.4, -D / 2 - 0.4, 0.12);
  b.box(W / 2 + 1.1, -0.6, 1.6, 1.6);
  b.platform(0, 0, W, D, F);
  b.platform(0, D / 2 + 0.8, W, 1.6, F);
  stationInterior(b, F, D);
  b.light('porch', 0.8, F + 2.1, D / 2 + 0.7, 0xffd49a, 6, 16);
  b.reserve(0, 0.5, 6.5);
}

/** The ranger station's single room: archive shelves, photo wall, desks, the radio, breaker panel and generator. Chapter Three runs it. */
function stationInterior(b, F, D) {
  const folders = [0x8a7a55, 0x6a3a2a, 0x4a5a45, 0x9a8f78, 0x5a4a38];
  // Back wall, left to right: shelves, filing cabinet, photograph wall, map.
  const P = (piece, fallback, lx, ly, lz, o = {}) => b.place('rangerProps', fallback, lx, ly, lz, { piece, dynamic: true, ...o }); // gen_*, brk_*, radio_* parts are animated by chapterThree.js
  P('shelves', () => {
    for (const y of [0.05, 0.6, 1.1, 1.6, 2.05]) b.put('box', C.wood, -1.55, F + y, -1.72, 1.6, 0.04, 0.4);
    for (const x of [-2.33, -0.77]) b.put('box', C.wood, x, F + 1.05, -1.72, 0.04, 2.05, 0.4);
    for (let i = 0; i < 16; i++) b.put('box', folders[i % 5], -2.25 + (i % 8) * 0.19, F + (i < 8 ? 0.78 : 1.28), -1.72, 0.14, 0.34, 0.28);
  }, -1.55, F, -1.58);
  b.box(-1.55, -1.58, 1.6, 0.4);
  P('cabinet', () => {
    b.put('box', C.metal, -0.3, F + 0.7, -1.66, 0.8, 1.4, 0.5);
    for (const y of [0.35, 0.75, 1.15]) b.put('box', C.black, -0.3, F + y, -1.4, 0.7, 0.02, 0.01);
  }, -0.3, F, -1.53);
  b.box(-0.3, -1.53, 0.8, 0.5);
  b.put('box', 0x6b4f33, 1.0, F + 1.5, -1.87, 1.2, 1.0, 0.03);
  for (let i = 0; i < 8; i++) b.put('box', C.pale, 0.62 + (i % 4) * 0.25, F + 1.72 - Math.floor(i / 4) * 0.35, -1.84, 0.2, 0.15, 0.01, 0, 0, (i % 3 - 1) * 0.06);
  for (const [x, y, rz] of [[0.75, 1.55, 0.35], [1.05, 1.5, -0.3], [1.25, 1.35, 0.15]]) b.put('box', C.red, x, F + y, -1.83, 0.5, 0.008, 0.005, 0, 0, rz);
  b.put('box', 0xa89c7a, 2.0, F + 1.5, -1.87, 0.7, 0.55, 0.02);
  for (const [x, y] of [[1.8, 1.65], [2.15, 1.7], [1.95, 1.45], [2.2, 1.4], [1.75, 1.4]]) for (const rz of [0.8, -0.8]) b.put('box', C.red, x, F + y, -1.85, 0.1, 0.015, 0.005, 0, 0, rz);
  // Radio desk along the east wall; the breaker panel on the west wall.
  P('desk_radio', () => b.put('box', C.darkWood, 2.05, F + 0.4, -0.2, 0.7, 0.8, 1.5), 2.0, F, -0.2);
  P('radio', () => {
    b.put('box', C.metal, 2.1, F + 0.97, -0.2, 0.4, 0.34, 0.7);
    for (const z of [-0.45, 0.05]) b.put('cyl', C.black, 1.9, F + 0.97, z, 0.08, 0.04, 0.08, 0, 0, PI / 2);
    b.put('cyl', C.metal, 2.25, F + 1.5, -0.45, 0.02, 0.8, 0.02);
  }, 2.05, F + 0.8, -0.2);
  b.box(2.0, -0.2, 0.6, 1.5);
  P('breaker', () => {
    b.put('box', C.metal, -2.33, F + 1.4, -0.5, 0.06, 0.7, 0.5);
    b.put('box', C.black, -2.29, F + 1.4, -0.5, 0.03, 0.2, 0.06);
  }, -2.2, F + 1.05, -0.5);
  // Centre table with the recorder and papers; the desk under the window with the lantern, logbook and a cold mug.
  P('table', () => b.put('box', C.wood, -0.3, F + 0.4, 0.2, 1.2, 0.8, 0.8), -0.3, F, 0.2);
  P('recorder', () => b.put('box', C.metal, -0.65, F + 0.86, 0.2, 0.3, 0.12, 0.22), -0.65, F + 0.8, 0.2);
  b.put('box', C.pale, -0.05, F + 0.83, 0.2, 0.3, 0.04, 0.22);
  b.box(-0.3, 0.2, 1.2, 0.8);
  P('desk_window', () => b.put('box', C.darkWood, -1.5, F + 0.4, 1.55, 1.4, 0.8, 0.55), -1.5, F, 1.55, { ry: PI });
  if (b.place('lantern', () => b.group(LANTERN(true), -1.9, F + 0.8, 1.55), -1.9, F + 0.8, 1.55, { ry: 0.4 })) b.put('glowIco', C.warm, -1.9, F + 0.93, 1.55, 0.075, 0.085, 0.075);
  b.put('cyl', C.white, -1.15, F + 0.85, 1.5, 0.09, 0.1, 0.09);
  b.put('box', 0x5a2a1a, -1.5, F + 0.83, 1.55, 0.3, 0.05, 0.22);
  b.box(-1.5, 1.55, 1.4, 0.55);
  P('chair', () => {
    b.put('box', C.wood, -1.5, F + 0.45, 0.75, 0.45, 0.05, 0.45);
    b.put('box', C.wood, -1.5, F + 0.75, 0.55, 0.45, 0.55, 0.05);
  }, -1.5, F, 0.68);
  P('jacket', () => b.put('box', 0x3d4a2e, -1.5, F + 0.78, 0.5, 0.5, 0.6, 0.1), -1.5, F + 0.47, 0.49); // the ranger's jacket, left on the chair
  b.post(-1.5, 0.75, 0.25);
  // Pinned notices by the door and on the east wall.
  b.put('box', C.pale, -0.2, F + 1.5, D / 2 - 0.22 - 0.01, 0.3, 0.4, 0.01);
  b.put('box', C.pale, 2.37, F + 1.5, 1.3, 0.01, 0.3, 0.25);
  // Outside: the generator beside the rusted barrels, and scratches high on the door frame.
  P('generator', () => {
    b.put('box', 0x4a5a3a, 3.2, 0.3, 1.0, 0.9, 0.8, 0.55);
    b.put('cyl', C.metal, 3.0, 0.78, 1.0, 0.3, 0.3, 0.3);
    b.put('cyl', C.black, 3.55, 0.7, 1.15, 0.08, 0.3, 0.08);
  }, 3.2, 0, 1.0);
  b.box(3.2, 1.0, 0.95, 0.6);
  for (let i = 0; i < 4; i++) b.put('box', C.pale, 0.55 + i * 0.12, F + 2.2, D / 2 + 0.01, 0.015, 0.36, 0.005, 0, 0, 0.12);
}

function watchtower(b) {
  const s = SITES.tower;
  b.frame(s.x, s.z, 0.3);
  const L = 1.7; // half spacing of the legs
  const stand = () => { // procedural stand-in, used only if kit_landmarks.glb is missing
    for (const [x, z] of [[-L, -L], [L, -L], [-L, L], [L, L]]) b.put('box', C.darkWood, x, 5.1, z, 0.24, 10.2, 0.24);
    const brace = Math.atan2(2 * L, 3.3);
    const length = Math.hypot(2 * L, 3.3);
    for (let level = 0; level < 3; level++) {
      const y = level * 3.3 + 1.65;
      for (const side of [-L, L]) {
        b.put('box', C.darkWood, 0, y, side, 0.08, length, 0.08, 0, 0, brace);
        b.put('box', C.darkWood, 0, y, side, 0.08, length, 0.08, 0, 0, -brace);
        b.put('box', C.darkWood, side, y, 0, 0.08, length, 0.08, 0, brace);
        b.put('box', C.darkWood, side, y, 0, 0.08, length, 0.08, 0, -brace);
      }
    }
    b.put('box', C.wood, 0, 10.1, 0, 4.2, 0.2, 4.2);
    for (const [x, z, sx, sz] of [[0, -2.06, 4.2, 0.08], [0, 2.06, 4.2, 0.08], [-2.06, 0, 0.08, 4.2], [2.06, 0, 0.08, 4.2]]) b.put('box', C.wood, x, 10.7, z, sx, 1.0, sz);
    for (const [x, z] of [[-2, -2], [2, -2], [-2, 2], [2, 2]]) b.put('box', C.darkWood, x, 11.35, z, 0.12, 2.3, 0.12);
    b.put('prism', C.roof, 0, 12.5, 0, 4.8, 1.4, 4.8);
    // Ladder with its lower rungs broken off, so nobody is climbing it.
    for (const x of [-0.25, 0.25]) b.put('box', C.wood, x, 5, L + 0.25, 0.06, 10, 0.06);
    for (let y = 2.6; y < 10; y += 0.35) b.put('box', C.wood, 0, y, L + 0.25, 0.5, 0.04, 0.04);
    b.put('box', C.wood, 0.4, 0.03, L + 1.0, 0.5, 0.04, 0.04, 0.6);
    b.put('box', C.wood, -0.3, 0.03, L + 1.3, 0.5, 0.04, 0.04, 2.1);
  };
  if (land(b, 'Tower', stand)) land(b, 'Tower_Ladder'); // the ladder is its own piece: the game's world ladder position stays at z = L + 0.25
  b.put('box', C.cloth, 1.2, 9.85, 2.12, 0.5, 0.9, 0.02); // torn cloth hanging off the rail
  for (const [x, z] of [[-L, -L], [L, -L], [-L, L], [L, L]]) b.post(x, z, 0.25);
  b.box(0, L + 0.25, 0.7, 0.2);
  b.reserve(0, 0, 4.5);
}

// Shore dressing from kit_lake.glb: [piece, x, z, yaw, lift above the ground (or the deck), on the deck]. No colliders, so
// everything walkable stays low; reeds keep out of the view from under the boat and everything keeps off the Watcher's stand points.
export const LAKE_DRESSING = [
  ...[[1, -26.8, -24.1, 1.9], [2, -27.6, -35.3, 1.4], [2, -28.0, -19.5, 2.4], [1, -31.8, -43.1, 0.5], [2, -55.1, -43.3, 2.6], [1, -45.0, -47.3, 0.1]]
    .map(([n, x, z, ry]) => [`Lake_Bank_${n}`, x, z, ry, -0.07]),
  ...[[1, -26.7, -27.4, 0.4], [2, -27.2, -33.4, 2.0], [2, -28.8, -18.1, 4.1], [1, -34.4, -44.6, 1.2], [1, -62.6, -34.1, 5.0], [2, -51.1, -45.6, 0.7]]
    .map(([n, x, z, ry]) => [`Lake_Rocks_${n}`, x, z, ry, -0.04]),
  ...[[1, -56.8, -40.4, 0.3], [2, -62.4, -27.2, 1.1], [1, -61.8, -20.2, 2.2], [1, -52.0, -46.0, 4.0], [2, -39.0, -46.4, 0.9], [1, -59.4, -17.4, 5.2],
    [2, -37.8, -9.0, 1.8], [1, -61.4, -42.6, 3.0], [2, -55.6, -42.8, 2.7]]
    .map(([n, x, z, ry]) => [`Lake_Reeds_${n}`, x, z, ry, -0.03]),
  ...[[1, -29.1, -39.9, 0.9], [2, -27.4, -21.6, 2.3], [1, -43.6, -47.2, 0.2], [2, -63.2, -30.4, 1.5]]
    .map(([n, x, z, ry]) => [`Lake_Branch_${n}`, x, z, ry, -0.02]),
  ['Lake_Jacket', -23.9, -31.4, 2.1, 0],
  ['Lake_TackleBox', -31.0, -29.42, 0.25, 0, true],
  ['Lake_Mug', -31.45, -29.55, 2.4, 0, true],
  ['Lake_Bucket', -30.4, -29.45, 0, 0, true],
  ['Lake_Rod', -28.9, -29.35, 0.06, 0, true],
];

function lake(b) {
  // Dock reaching west from the east shore.
  b.frame(-28.5, -30, 0, WATER_Y);
  land(b, 'Dock_Deck', () => b.put('box', C.wood, 0, 0.3, 0, 9, 0.1, 1.6), 'kitDock', 'Dock_Deck');
  land(b, 'Dock_Piles', () => {
    for (const x of [-4.2, -1.4, 1.4, 4.2]) for (const z of [-0.8, 0.8]) b.put('cyl', C.darkWood, x, -1, z, 0.16, 2.8, 0.16);
  }, 'kitDock', 'Dock_Piles');
  // The GLB flame alone is a 2 cm speck from shore; a mantle glow inside the glass keeps the old beacon.
  if (b.place('lantern', () => b.group(LANTERN(true), -4, 0.35, 0.5), -4, 0.35, 0.5)) b.put('glowIco', C.warm, -4, 0.48, 0.5, 0.075, 0.085, 0.075);
  b.platform(0, 0, 9, 1.6, 0.35);
  b.colliders.push({ ...createCircleCollider(LAKE.x, LAKE.z, 12), h: 0 }); // deep water: blocks walking, not sight

  // An upturned rowboat on the shore.
  b.frame(-31, -12, 0.6); // propped on stones: room to crawl under (src/player/Hiding.js)
  land(b, 'Boat_Hull', () => b.put('prism', C.boat, 0, 0.3, 0, 1.3, 0.5, 3.2), 'kitBoat', 'Boat_Hull');
  for (const [x, z] of [[-0.6, -1.1], [0.6, -1.1], [-0.6, 1.1], [0.6, 1.1]]) {
    b.place('kitLake', () => b.put('ico', C.stone, x, 0.15, z, 0.3, 0.32, 0.3, x * z), x, -0.03, z, { ry: x * z * 3, piece: 'Lake_Stone', inst: true });
  }
  b.box(0, 0, 1.3, 3.2);
  b.reserve(0, 0, 2);
  b.follow();
  b.place('kitBoat', null, 1.7, 0, 0.3, { ry: 1.35, piece: 'Boat_Oar' });
  b.place('kitBoat', null, -1.5, 0, 0.7, { ry: -1.2, piece: 'Boat_OarBroken' });

  // A pair of shoes set neatly at the water's edge, and bare prints walking into the lake.
  const shoes = [-36.6, -12.4];
  const toLake = face(shoes[0], shoes[1], LAKE.x, LAKE.z);
  // The ground here is 0.6 m under the surface, so they stand on a flat rock that just breaks the water. No collider.
  b.frame(shoes[0], shoes[1], toLake, WATER_Y);
  b.place('kitLake', () => {
    b.put('cyl', 0x34352f, 0, -0.38, 0, 0.58, 0.9, 0.46, 0.4);
    for (const [x, z, s] of [[-0.3, 0.12, 0.55], [0.28, -0.14, 0.62], [0.05, 0.27, 0.4]]) b.put('ico', 0x2c2d28, x, -0.5, z, s, s * 0.7, s, x * 9);
  }, 0, -0.92, 0, { piece: 'Lake_ShoeRock' });
  for (const x of [-0.12, 0.12]) b.put('box', 0x3a3230, x, 0.12, 0, 0.1, 0.1, 0.27);
  footprints(b, [[-34.6, -6.5], [-36.5, -12], [-39.3, -18.2]], { stride: 0.7, length: 0.25, width: 0.1 });

  for (const [piece, x, z, ry, lift, deck] of LAKE_DRESSING) {
    b.frame(0, 0, 0, deck ? WATER_Y + 0.35 : 0);
    if (!deck) b.follow();
    b.place('kitLake', null, x, lift, z, { ry, piece, inst: true });
  }
}

function ritual(b) {
  const s = SITES.ritual;
  b.frame(s.x, s.z);
  // Stone ring, scorched ground and effigy come from kit_landmarks.glb; the procedural versions are the stand-in.
  const ring = () => {
    for (let i = 0; i < 9; i++) {
      const a = (i / 9) * TAU;
      const x = Math.cos(a) * 6.2;
      const z = Math.sin(a) * 6.2;
      const h = 1.4 + ((i * 7) % 5) * 0.2;
      b.put('box', C.stone, x, h / 2 - 0.1, z, 0.7, h, 0.45, face(x, z, 0, 0), (i % 3 - 1) * 0.07);
    }
  };
  const ground = () => b.put('cyl', C.black, 0, 0.01, 0, 4, 0.02, 4); // scorched ground
  const effigy = () => { // antlered stick effigy in the centre
    b.put('cyl', C.darkWood, 0, 1.3, 0, 0.08, 2.6, 0.08);
    b.put('cyl', C.darkWood, 0, 1.9, 0, 0.05, 1.6, 0.05, 0, 0, PI / 2);
    b.put('ico', C.cloth, 0, 2.55, 0, 0.38, 0.45, 0.32);
    for (const side of [-1, 1]) {
      b.put('cyl', C.darkWood, side * 0.22, 3.0, 0, 0.03, 0.8, 0.03, 0, 0, -side * 0.6);
      b.put('cyl', C.darkWood, side * 0.45, 3.35, 0.05, 0.02, 0.45, 0.02, 0, 0.3, side * 0.2);
      b.put('cyl', C.darkWood, side * 0.2, 0.4, 0, 0.04, 0.9, 0.04, 0, 0, side * 0.35);
    }
  };
  land(b, 'Ritual_Stones', ring);
  land(b, 'Ritual_Ground', ground);
  land(b, 'Ritual_Effigy', effigy);
  for (let i = 0; i < 9; i++) {
    const a = (i / 9) * TAU;
    b.post(Math.cos(a) * 6.2, Math.sin(a) * 6.2, 0.45);
  }
  b.post(0, 0, 0.3);
  // Candles still burning around the scorch mark: someone was here tonight.
  for (let i = 0; i < 7; i++) {
    const a = (i / 7) * TAU + 0.2;
    b.put('glowBox', C.warm, Math.cos(a) * 2.2, 0.07, Math.sin(a) * 2.2, 0.05, 0.13, 0.05);
  }
  for (const [x, z, ry] of [[1.5, 3, 0.4], [-2.4, -1.4, 1.9], [3.1, -2.2, 2.7], [-0.6, 4.1, 0.1]]) b.put('cyl', C.pale, x, 0.04, z, 0.06, 0.45, 0.06, ry, 0, PI / 2);
  // Small figures hanging from the trees around the clearing.
  for (let i = 0; i < 6; i++) {
    const a = (i / 6) * TAU + 0.5;
    const x = Math.cos(a) * 11.5;
    const z = Math.sin(a) * 11.5;
    b.tree(i % 2 ? 'dead' : 'pine', x * 1.08, z * 1.08, 1.1, a);
    b.group(STICK_FIGURE(0.9), x, 2.2, z, face(x, z, 0, 0));
    b.put('box', C.pale, x, 3.6, z, 0.01, 1.3, 0.01);
  }
  b.reserve(0, 0, 9);
}

function trailhead(b) {
  const s = SITES.trailhead;
  b.frame(s.x + 4.5, s.z + 3, 0.12);
  const lamps = () => {
    for (const x of [-0.6, 0.6]) {
      b.put('glowBox', 0x8a8058, x, 0.68, 2.16, 0.3, 0.12, 0.03); // headlights, battery nearly flat
      b.put('box', 0x5a0f0c, x, 0.7, -2.16, 0.3, 0.1, 0.03);
    }
  };
  const open = 1.0; // driver's door ajar
  // The same Blender car as the opening cinematic (kit_car.glb, front is -Z there, +Z here), turned to face the road.
  if (b.place('kitCar', null, 0, 0, 0, { ry: PI, piece: 'Car_Body' })) {
    lamps();
    b.place('kitCar', null, 0.92 + 0.5 * Math.sin(open), 0.59, 0.85 - 0.5 * Math.cos(open), { ry: PI - open, piece: 'Car_Door' });
  } else {
    b.put('box', 0x4a1c1a, 0, 0.6, 0, 1.8, 0.75, 4.3);
    b.put('box', 0x15181b, 0, 1.28, -0.2, 1.6, 0.62, 2.2);
    for (const [x, z] of [[-0.85, 1.35], [0.85, 1.35], [-0.85, -1.35], [0.85, -1.35]]) b.put('cyl', C.black, x, 0.33, z, 0.66, 0.25, 0.66, 0, 0, PI / 2);
    lamps();
    b.put('box', 0x4a1c1a, -0.9 - 0.5 * Math.sin(open), 0.9, 0.4 - 0.5 * Math.cos(open), 0.06, 0.7, 1.0, open);
  }
  b.box(0, 0, 1.9, 4.4);
  b.reserve(0, 0, 3);

  // Trailhead map board covered in posters.
  b.frame(s.x - 3.5, s.z - 2, face(s.x - 3.5, s.z - 2, s.x, s.z));
  land(b, 'Trail_Board', () => {
    for (const x of [-0.9, 0.9]) b.put('cyl', C.wood, x, 1.1, 0, 0.12, 2.2, 0.12);
    b.put('box', C.wood, 0, 1.55, 0, 2.0, 1.2, 0.08);
    b.put('box', 0x8a8a6a, -0.3, 1.6, 0.05, 1.1, 0.8, 0.01);
    for (const [x, y] of [[0.55, 1.8], [0.6, 1.35], [-0.75, 1.25]]) b.put('box', 0xc8c0a8, x, y, 0.06, 0.3, 0.38, 0.01);
  });
  b.box(0, 0, 2.1, 0.3);
  b.reserve(0, 0, 1.5);

  // The road out is blocked by a fallen pine.
  b.frame(14, 106.5, 0.1);
  land(b, 'Fallen_Pine', () => {
    b.put('cyl', C.darkWood, 0, 0.45, 0, 0.8, 12, 0.8, 0, 0, PI / 2);
    b.put('ico', C.dirt, -6.2, 0.9, 0, 1.2, 2.2, 2.2);
  });
  b.platform(0, 0, 12.5, 0.9, 0.85); // climbable: the walk in from the road starts by stepping over it
}

/** Subtle story beats along the road-to-camp trail: no lights, no markers, nothing that glows. */
// The Blender plank (kit_signs.glb) for each plank colour: painted CAMP, old and faded, or burnt black.
const SIGN_PLANK = new Map([[C.wood, 'Sign_Plank_Camp'], [C.darkWood, 'Sign_Plank_Faded'], [C.charred, 'Sign_Plank_Burnt']]);

/**
 * A trail signpost at (x, z); planks: [[target x, z], height, color, droop?, blaze?, piece?]. post = false adds planks only.
 * `piece` overrides the kit plank chosen by colour (e.g. 'Sign_Plank_OldCamp').
 */
export function signpost(b, x, z, planks, post = true) {
  b.frame(x, z);
  if (post) {
    b.place('kitSigns', () => b.put('cyl', C.darkWood, 0, 0.85, 0, 0.1, 1.7, 0.1), 0, 0, 0, { piece: 'Sign_Post', inst: true });
    b.post(0, 0, 0.08);
  }
  for (const [[tx, tz], y, color, droop = 0, blaze = false, piece] of planks) {
    const len = Math.hypot(tx - x, tz - z);
    const dx = (tx - x) / len, dz = (tz - z) / len;
    const ry = Math.atan2(-dz, dx); // plank's long side points at the target
    b.place('kitSigns', () => b.put('box', color, dx * 0.45, y, dz * 0.45, 0.85, 0.14, 0.03, ry, 0, droop),
      dx * 0.5, y - 0.075, dz * 0.5, { ry, roll: droop, piece: piece ?? SIGN_PLANK.get(color) ?? 'Sign_Plank_Faded', inst: true });
    if (blaze) b.put('box', C.white, dx * 0.7, y, dz * 0.7, 0.12, 0.08, 0.035, ry); // same paint as the trail blazes
  }
}

function roadToCamp(b) {
  // Forks: the plank that points toward camp carries a white blaze; the others are old or broken.
  signpost(b, -1.2, 61.4, [[[-2, 46], 1.5, C.wood, 0, true], [[-20, 65], 1.32, C.darkWood, -0.5, false, 'Sign_Plank_OldCamp'], [[4, 77], 1.2, C.darkWood]]);
  signpost(b, 3.3, 30.8, [[[3, 16], 1.5, C.wood, 0, true], [[22, 33], 1.25, C.charred, 0.9]]);

  // Long, narrow bare prints crossing the trail, too far apart for a person walking.
  b.frame(8, 85.5, -1.13).follow();
  for (let i = 0; i < 9; i++) b.put('box', 0x1c1610, i % 2 ? 0.14 : -0.14, 0.006, -7 + i * 1.75, 0.13, 0.012, 0.38, (i % 2 ? 0.1 : -0.1));

  // A sapling snapped at head height, its top hanging, fresh pale wood showing; twigs across the trail.
  b.frame(2.6, 69, 0.6);
  b.put('cyl', C.darkWood, 0, 0.8, 0, 0.09, 1.6, 0.09);
  b.put('cone', C.pale, 0, 1.64, 0, 0.1, 0.12, 0.1);
  b.put('cyl', C.darkWood, 0.45, 1.25, 0.1, 0.07, 1.3, 0.07, 0, 0.3, 2.4);
  b.post(0, 0, 0.1);
  b.follow();
  for (let i = 0; i < 7; i++) b.put('box', i % 3 ? C.darkWood : C.pale, -0.8 - i * 0.35, 0.02, (i % 2) * 0.5 - 0.3, 0.03, 0.03, 0.4 + (i % 3) * 0.15, i * 1.7);

  // A cairn beside the trail with something small and wrong on top.
  b.frame(-1.1, 52.6);
  [[0.7, 0.28], [0.5, 0.62], [0.36, 0.88], [0.24, 1.06]].forEach(([size, y], i) => b.put('ico', C.stone, 0, y - size * 0.3, 0, size, size * 0.6, size, i));
  b.group(STICK_FIGURE(0.35), 0, 1.12, 0, 2.4);
  b.post(0, 0, 0.38);
}

function oldCamp(b) {
  const s = SITES.oldCamp;
  b.frame(s.x, s.z);
  for (let i = 0; i < 8; i++) {
    const a = (i / 8) * TAU;
    b.put('ico', 0x5f5d58, Math.cos(a) * 0.7, 0.05, Math.sin(a) * 0.7, 0.3, 0.2, 0.26, a);
  }
  b.put('cyl', C.ash, 0, 0.01, 0, 1.2, 0.02, 1.2);
  tent(b, 3.5, 2.5, 2.4, 0x5f5a48, { collapsed: true });
  b.place('kitCamera', null, 2.5, 0, 1.3, { ry: 0.6, roll: 1.45, piece: 'Cam_Body' }); // the Chapter Four camcorder, dropped beside the canvas
  // Rusted grill.
  b.put('box', C.rust, -2.5, 0.75, 1.5, 0.8, 0.05, 0.5);
  for (const [x, z] of [[-2.85, 1.3], [-2.15, 1.3], [-2.85, 1.7], [-2.15, 1.7]]) b.put('box', C.rust, x, 0.37, z, 0.04, 0.75, 0.04);
  b.box(-2.5, 1.5, 0.8, 0.5);
  // A fresh mound of dirt with the shovel still in it.
  b.put('ico', 0x2e2015, 3, 0.05, -3.2, 1.1, 0.45, 2.1, 0.3);
  b.put('cyl', C.wood, 3.3, 0.75, -2.3, 0.05, 1.3, 0.05, 0.3, 0.35);
  b.put('box', C.metal, 3.3, 0.14, -2.55, 0.22, 0.3, 0.03, 0.3, 0.35);
  b.box(3, -3.2, 1.1, 2.1, 0.3);
  // A chair placed facing a tree, an arm's length away.
  b.tree('pine', -4.5, -7.5, 1.15, 0.7);
  b.group(CHAIR(0x2d4b5e), -4.5, 0, -6.2, PI);
  b.post(-4.5, -6.2, 0.3);
  b.group(BACKPACK(0x4a4a3a), 1.2, 0.16, 3.6, 1.1, PI / 2);
  b.reserve(0, 0, 6);
}

function deadTreeLandmark(b) {
  const s = SITES.deadTree;
  b.frame(s.x - 4, s.z - 1);
  // The Blender tree carries the cloth attach points below; the instanced dead tree stays as the stand-in (and its collider radius, 0.26 * 2.1).
  if (land(b, 'Dead_Tree', () => b.tree('dead', 0, 0, 2.1, 0.4))) b.post(0, 0, 0.55);
  b.put('box', C.red, 0.22, 1.7, 0.47, 0.06, 0.7, 0.02, 0.4, 0, 0.7);
  b.put('box', C.red, 0.22, 1.7, 0.47, 0.06, 0.7, 0.02, 0.4, 0, -0.7);
  for (let i = 0; i < 12; i++) {
    const a = (i / 12) * TAU;
    b.put('ico', C.stone, Math.cos(a) * 3, 0.08, Math.sin(a) * 3, 0.4, 0.3, 0.36, a);
  }
  // Strips of cloth tied to the branches.
  for (let i = 0; i < 9; i++) {
    const a = i * 2.4;
    const r = 1.6 + (i % 3) * 0.8;
    const y = 4.2 + (i % 4) * 0.9;
    b.put('box', i % 3 ? C.cloth : 0x7a2a22, Math.cos(a) * r, y, Math.sin(a) * r, 0.12, 0.8, 0.02, a);
    b.put('box', C.pale, Math.cos(a) * r, y + 1, Math.sin(a) * r, 0.01, 1.2, 0.01);
  }
  b.reserve(0, 0, 4);
}

function doorway(b) {
  const s = SITES.doorway;
  b.frame(s.x, s.z, face(s.x, s.z, 4, 77));
  for (const x of [-0.55, 0.55]) { b.put('box', C.darkWood, x, 1.15, 0, 0.15, 2.3, 0.15); b.post(x, 0, 0.12); }
  b.put('box', C.darkWood, 0, 2.35, 0, 1.3, 0.15, 0.15);
  b.put('box', C.darkWood, 0, 0.03, 0, 1.1, 0.06, 0.2);
  const ajar = 0.5;
  b.put('box', 0x4a3a2c, 0.48 - 0.47 * Math.cos(ajar), 1.08, 0.47 * Math.sin(ajar), 0.94, 2.1, 0.05, ajar);
  b.reserve(0, 0, 2);
}

/** Trees beside the trails carry marks: white trail blazes, then red crosses and claw scratches on the trails to the eerie sites. */
function trailMarkers(b) {
  TRAILS.forEach((trail, index) => {
    const eerie = index === 6 || index === 8;
    let carry = 9;
    let side = 1;
    let count = 0;
    for (let i = 1; i < trail.length; i++) {
      const [ax, az] = trail[i - 1];
      const dx = trail[i][0] - ax;
      const dz = trail[i][1] - az;
      const len = Math.hypot(dx, dz);
      const nx = -dz / len;
      const nz = dx / len;
      let t = carry;
      for (; t < len; t += 21) {
        side = -side;
        const x = ax + (dx * t) / len + nx * 2.9 * side;
        const z = az + (dz * t) / len + nz * 2.9 * side;
        if (siteDistance(x, z) < 1 || trailDistance(x, z) < 2.4) continue;
        b.frame(x, z, Math.atan2(-nx * side, -nz * side)); // local +Z faces the trail
        b.tree('pine', 0, 0, 1, count);
        const mark = eerie ? (count % 2 ? 'cross' : 'claws') : 'blaze';
        if (mark === 'blaze') b.put('box', C.white, 0, 1.6, 0.16, 0.12, 0.22, 0.03);
        if (mark === 'cross') for (const rz of [0.7, -0.7]) b.put('box', C.red, 0, 1.7, 0.16, 0.05, 0.4, 0.03, 0, 0, rz);
        if (mark === 'claws') for (const x0 of [-0.055, 0, 0.055]) b.put('box', 0xb8a27a, x0, 2.4, 0.15, 0.022, 0.55, 0.03, 0, 0, 0.15);
        count++;
      }
      carry = t - len;
    }
  });
}

/** Belongings dropped far from camp. */
function strewnBelongings(b) {
  b.frame(24, -46).follow();
  b.group(BACKPACK(0x8a6a22), 0, 0.16, 0, 0.7, PI / 2);
  for (const [x, z, c] of [[0.8, 0.5, 0xd8d0b8], [-0.6, 1.1, 0x2a5a8a], [1.4, -0.4, 0x9a3a2a]]) b.put('box', c, x, 0.03, z, 0.25, 0.05, 0.18, x * 2);
  b.reserve(0, 0, 1.5);
  b.frame(-20.4, 63.6).follow().put('box', 0x3a3230, 0, 0.05, 0, 0.1, 0.1, 0.27, 1.2); // one shoe on the trail
  // A dropped flashlight, still on.
  b.frame(41, -66).follow();
  b.put('cyl', C.black, 0, 0.05, 0, 0.06, 0.26, 0.06, 0.8, 0, PI / 2);
  b.put('glowCyl', 0xfff1c8, 0.12, 0.05, -0.1, 0.07, 0.02, 0.07, 0.8, 0, PI / 2);
}

/** Builds every hand-placed prop. Call before scattering vegetation so reserved zones stay clear. */
export function buildProps(builder) {
  camp(builder);
  cabin(builder);
  rangerStation(builder);
  watchtower(builder);
  lake(builder);
  ritual(builder);
  trailhead(builder);
  roadToCamp(builder);
  oldCamp(builder);
  deadTreeLandmark(builder);
  doorway(builder);
  trailMarkers(builder);
  strewnBelongings(builder);
}
