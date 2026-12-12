import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { createCircleCollider, createCollider } from './collision.js';
import { WORLD_HALF, LAKE, canopy, heightAt, noise, siteDistance, smoothstep, trailDistance } from './terrain.js';

const TAU = Math.PI * 2;
const BARK = 0x3a2c22;

/** One vertex-coloured piece of a merged plant geometry. */
function part(geometry, color, { x = 0, y = 0, z = 0, sx = 1, sy = 1, sz = 1, rx = 0, ry = 0, rz = 0 } = {}) {
  const g = geometry.index ? geometry.toNonIndexed() : geometry;
  g.deleteAttribute('uv');
  g.scale(sx, sy, sz).rotateX(rx).rotateZ(rz).rotateY(ry).translate(x, y, z);
  const c = new THREE.Color(color);
  const colors = new Float32Array(g.attributes.position.count * 3);
  for (let i = 0; i < colors.length; i += 3) c.toArray(colors, i);
  g.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  return g;
}

const shade = (hex, k) => new THREE.Color(hex).multiplyScalar(k);

/** Conifer: a trunk plus stacked 7-sided cones, about 10-12 m tall at scale 1. */
function conifer(tiers, trunkHeight, spread, step, green) {
  const parts = [part(new THREE.CylinderGeometry(0.11, 0.2, trunkHeight, 6, 1, true), BARK, { y: trunkHeight / 2 })];
  for (let i = 0; i < tiers; i++) {
    const t = i / (tiers - 1);
    const height = 3.4 - t * 1.3;
    parts.push(part(new THREE.ConeGeometry(spread * (1 - t * 0.72), height, 7), shade(green, 0.7 + t * 0.45), {
      y: trunkHeight * 0.6 + i * step + height / 2,
      ry: i * 1.3,
    }));
  }
  return mergeGeometries(parts);
}

function broadleaf(trunkColor, leafColor, blobs) {
  const parts = [part(new THREE.CylinderGeometry(0.1, 0.18, 5.5, 6, 1, true), trunkColor, { y: 2.75 })];
  for (let i = 0; i < blobs; i++) {
    const a = (i / blobs) * TAU;
    parts.push(part(new THREE.IcosahedronGeometry(1.5 + (i % 2) * 0.5, 0), shade(leafColor, 0.8 + (i % 3) * 0.15), {
      x: Math.cos(a) * 0.9, y: 5.4 + (i % 3) * 0.8, z: Math.sin(a) * 0.9, sy: 0.85, ry: a,
    }));
  }
  return mergeGeometries(parts);
}

function deadTree() {
  const parts = [part(new THREE.CylinderGeometry(0.08, 0.24, 8, 6, 1, true), 0x4a4440, { y: 4 })];
  const branches = [[2.6, 0.9, 0.3, 2.4], [3.8, 1.0, 2.4, 2.0], [5.0, 0.8, 4.2, 1.8], [6.1, 0.7, 1.4, 1.4], [3.2, 1.2, 5.3, 1.6]];
  for (const [y, tilt, yaw, length] of branches) {
    const o = Math.sin(tilt) * length * 0.5;
    parts.push(part(new THREE.CylinderGeometry(0.025, 0.07, length, 4, 1, true), 0x4a4440, {
      x: -o * Math.cos(yaw), y: y + Math.cos(tilt) * length * 0.5, z: o * Math.sin(yaw), rz: tilt, ry: yaw,
    }));
  }
  return mergeGeometries(parts);
}

function bush() {
  return mergeGeometries([0, 1, 2].map((i) => part(new THREE.IcosahedronGeometry(0.55 + i * 0.1, 0), shade(0x24331f, 0.8 + i * 0.15), {
    x: Math.cos(i * 2.1) * 0.4, y: 0.4 + i * 0.12, z: Math.sin(i * 2.1) * 0.4, sy: 0.75,
  })));
}

function fern() {
  return mergeGeometries(Array.from({ length: 7 }, (_, i) => {
    const yaw = (i / 7) * TAU;
    return part(new THREE.IcosahedronGeometry(0.5, 0), shade(0x2e4a26, 0.8 + (i % 3) * 0.12), {
      sx: 0.16, sy: 0.04, sz: 0.75, rx: -0.45, ry: yaw, x: Math.sin(yaw) * 0.3, y: 0.18, z: Math.cos(yaw) * 0.3,
    });
  }));
}

function grass() {
  return mergeGeometries(Array.from({ length: 6 }, (_, i) => part(new THREE.ConeGeometry(0.035, 0.55, 3), shade(0x4a5532, 0.75 + (i % 3) * 0.18), {
    x: Math.cos(i * 2.4) * 0.12, y: 0.26, z: Math.sin(i * 2.4) * 0.12, rz: Math.cos(i * 1.7) * 0.25, ry: i,
  })));
}

/** Procedural geometry for each instanced plant kind; a GLB from models.js can replace any of them. */
export const PLANT_GEOMETRY = {
  pine: () => conifer(4, 3, 2.6, 2.0, 0x22341f),
  spruce: () => conifer(6, 2.4, 1.9, 1.55, 0x1c2c20),
  birch: () => broadleaf(0x9a968a, 0x3b4a28, 4),
  dead: deadTree,
  bush,
  fern,
  grass,
};
// Second variant of each tree type: same procedural stand-in, different GLB (models.js).
for (const kind of ['pine', 'spruce', 'birch', 'dead']) PLANT_GEOMETRY[`${kind}B`] = PLANT_GEOMETRY[kind];

/** Which plant kinds sway like tall trees vs. low ground cover. */
export const TALL_PLANTS = ['pine', 'spruce', 'birch', 'dead', 'pineB', 'spruceB', 'birchB', 'deadB'];

/** Picks variant A or B from the position alone, so the placement RNG sequence is untouched. */
const variant = (kind, x, z) => (Math.abs(Math.sin(x * 12.9898 + z * 78.233) * 43758.5453) % 1 < 0.5 ? kind : `${kind}B`);

const tint = (rand, base = 1) => {
  const v = base * (0.78 + rand() * 0.4);
  return new THREE.Color().setRGB(v * (0.94 + rand() * 0.12), v, v * (0.94 + rand() * 0.12));
};

/** Places a tree and its trunk collider. Also used for hand-placed trees. */
export function plantTree(batcher, colliders, kind, x, z, scale, ry, color, tilt = [0, 0]) {
  batcher.add(kind, x, heightAt(x, z) - 0.15, z, scale, scale, scale, ry, tilt[0], tilt[1], color);
  if (Math.abs(x) < WORLD_HALF + 1 && Math.abs(z) < WORLD_HALF + 1) colliders.push(createCircleCollider(x, z, 0.26 * scale));
}

/**
 * Jittered-grid scatter: dense forest everywhere except trails, clearings and the lake,
 * with density from canopy noise and a solid wall of trees past the walkable border.
 * `clear` holds { x, z, r } zones that props reserved.
 */
export function scatterVegetation(batcher, colliders, clear, rand) {
  const reserved = (x, z, pad) => clear.some((c) => (x - c.x) ** 2 + (z - c.z) ** 2 < (c.r + pad) ** 2);
  const extent = WORLD_HALF + 6;

  const CELL = 2.7;
  for (let gx = -extent; gx < extent; gx += CELL) {
    for (let gz = -extent; gz < extent; gz += CELL) {
      const x = gx + rand() * CELL;
      const z = gz + rand() * CELL;
      const site = siteDistance(x, z);
      const trail = trailDistance(x, z);
      if (site < 0 || trail < 2.4 || reserved(x, z, 1.2)) continue;

      const border = Math.max(Math.abs(x), Math.abs(z)) > WORLD_HALF - 10;
      let p = (0.3 + canopy(x, z) * 0.75) * smoothstep(0, 7, site) * (0.45 + 0.55 * smoothstep(2.4, 7, trail));
      if (border) p = 1;

      const r = rand();
      if (r < p) {
        const biome = noise(x / 40 + 9, z / 40 - 3);
        const eerie = Math.min(Math.hypot(x - 72, z - 50), Math.hypot(x + 88, z - 8)) < 32; // near the ritual site and the dead tree
        const north = z < -35 ? 0.35 : 0;
        const pick = rand();
        const kind = pick < (eerie ? 0.3 : 0.04) ? 'dead'
          : biome > 0.62 && pick < 0.75 ? 'birch'
          : pick < 0.4 + north ? 'spruce'
          : 'pine';
        const scale = (kind === 'birch' ? 0.85 : 0.8) + rand() * 0.55;
        plantTree(batcher, colliders, variant(kind, x, z), x, z, scale, rand() * TAU, tint(rand), [(rand() - 0.5) * 0.07, (rand() - 0.5) * 0.07]);
      } else if (r < p + 0.12) {
        batcher.add('bush', x, heightAt(x, z) - 0.05, z, 0.8 + rand() * 0.8, 0.7 + rand() * 0.7, 0.8 + rand() * 0.8, rand() * TAU, 0, 0, tint(rand));
      } else if (r < p + 0.16) {
        const s = 0.4 + rand() * 1.1;
        batcher.add('ico', x, heightAt(x, z) + s * 0.15, z, s * 1.3, s * 0.8, s, rand() * TAU, rand() * 0.4, 0, tint(rand, 0.42));
        if (s > 0.9) colliders.push({ ...createCircleCollider(x, z, s * 0.55), h: s }); // h: low enough to see over
      } else if (r < p + 0.175 && !border) {
        // Fallen tree: lies along its yaw; the collider matches the trunk.
        const length = 5 + rand() * 5;
        const yaw = rand() * TAU;
        const radius = 0.18 + rand() * 0.12;
        batcher.add('cyl', x, heightAt(x, z) + radius * 0.7, z, radius * 2, length, radius * 2, yaw, 0, Math.PI / 2, tint(rand, 0.3));
        colliders.push({ ...createCollider(x, z, length, radius * 2, yaw), h: radius * 2 });
      }
    }
  }

  // Ground cover on a finer grid: grass in clearings and along trail edges, ferns under the canopy.
  const COVER = 1.5;
  for (let gx = -extent; gx < extent; gx += COVER) {
    for (let gz = -extent; gz < extent; gz += COVER) {
      const x = gx + rand() * COVER;
      const z = gz + rand() * COVER;
      if (Math.hypot(x - LAKE.x, z - LAKE.z) < LAKE.r + 1.5) continue;
      const trail = trailDistance(x, z);
      if (trail < 1.1 || reserved(x, z, 0)) continue;
      const open = siteDistance(x, z) < 0 || trail < 2.6;
      const r = rand();
      const y = heightAt(x, z) - 0.04;
      if (open ? r < 0.55 : r < 0.12) {
        const s = 0.7 + rand() * 0.8;
        batcher.add('grass', x, y, z, s, s, s, rand() * TAU, 0, 0, tint(rand));
      } else if (!open && r < 0.32) {
        const s = 0.7 + rand() * 0.9;
        batcher.add('fern', x, y, z, s, s, s, rand() * TAU, 0, 0, tint(rand));
      }
    }
  }
}

/** Hiding views (boat, tent): low decor stays well clear so their sight cones are never blocked. */
const HIDE_SPOTS = [[-31, -12], [-58.5, 60.5]];

/**
 * Purely decorative ground detail on its own RNG stream (never touches scatterVegetation's), with no colliders.
 * Kinds that failed to load (not defined on the batcher) are skipped. Mushrooms and moss are under 0.15 m tall.
 */
export function scatterDecor(batcher, clear, rand) {
  const reserved = (x, z) => clear.some((c) => (x - c.x) ** 2 + (z - c.z) ** 2 < c.r ** 2);
  const CELL = 3.5;
  for (let gx = -WORLD_HALF; gx < WORLD_HALF; gx += CELL) {
    for (let gz = -WORLD_HALF; gz < WORLD_HALF; gz += CELL) {
      const x = gx + rand() * CELL;
      const z = gz + rand() * CELL;
      const r = rand();
      const rot = rand() * TAU;
      const s = 0.7 + rand() * 0.6;
      const shade = canopy(x, z);
      const y = heightAt(x, z);
      if (siteDistance(x, z) < 0 || trailDistance(x, z) < 1.1 || reserved(x, z)) continue;
      if (Math.hypot(x - LAKE.x, z - LAKE.z) < LAKE.r + 1.5 || y < -0.15) continue;
      const nearHide = HIDE_SPOTS.some(([hx, hz]) => Math.hypot(x - hx, z - hz) < 30);
      let kind = null;
      let size = s;
      if (r < 0.1) kind = 'decorMoss';
      else if (r < 0.16) kind = 'decorMushrooms';
      else if (nearHide) continue;
      else if (r < 0.16 + 0.1 * shade) { kind = 'decorBracken'; size = 0.5 + rand() * 0.3; }
      else if (r < 0.16 + 0.1 * shade + 0.015) kind = 'decorPile';
      else if (r < 0.16 + 0.1 * shade + 0.025) kind = 'decorRoots';
      if (!kind || !batcher.kinds.has(kind)) continue;
      batcher.add(kind, x, y - 0.03, z, size, size, size, rot, 0, 0, new THREE.Color().setScalar(0.78 + rand() * 0.4));
    }
  }
}
