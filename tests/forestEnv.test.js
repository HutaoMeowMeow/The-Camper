import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { HIDING_SPOTS } from '../src/player/Hiding.js';
import { heightAt } from '../src/world/terrain.js';
import { InstanceBatcher } from '../src/world/InstanceBatcher.js';
import { Forest } from '../src/world/Forest.js';

// Phase 3 (forest environment) is visual only: every instance the forest placed before it must still be placed,
// at the same spot, size, yaw and tint. Render-side variants (pineB, ...) count as their base kind.
const ALIAS = /^(pine|spruce|birch|dead)[B-C]$/;
const r3 = (v) => Math.round(v * 1000) / 1000;
const digest = (data) => createHash('sha1').update(typeof data === 'string' ? data : JSON.stringify(data)).digest('hex');

const { add, addMatrix } = InstanceBatcher.prototype;

/** Builds a Forest while recording every batcher placement. */
function build(models) {
  const placed = [];
  InstanceBatcher.prototype.add = function (name, x, y, z, sx, sy, sz, ry = 0, rx = 0, rz = 0, color = 0xffffff) {
    placed.push([name, x, y, z, sx, sy, sz, ry, rx, rz, new THREE.Color(color).getHex()]);
    return add.call(this, name, x, y, z, sx, sy, sz, ry, rx, rz, color);
  };
  InstanceBatcher.prototype.addMatrix = function (name, matrix, color = 0xffffff) {
    placed.push([name, ...matrix.elements, new THREE.Color(color).getHex()]);
    return addMatrix.call(this, name, matrix, color);
  };
  const scene = new THREE.Scene();
  const forest = new Forest(scene, models);
  InstanceBatcher.prototype.add = add;
  InstanceBatcher.prototype.addMatrix = addMatrix;
  const frozen = placed
    .filter(([name]) => !name.startsWith('decor')) // decor is new in Phase 3, on its own RNG stream
    .map(([name, ...rest]) => [name.replace(ALIAS, (_, k) => k), ...rest.map((v) => (typeof v === 'number' ? r3(v) : v))])
    .sort((a, b) => JSON.stringify(a).localeCompare(JSON.stringify(b)));
  const colliderJson = JSON.stringify([forest.colliders, forest.platforms], (k, v) => (typeof v === 'number' ? r3(v) : v));
  return { forest, scene, placed, frozen, colliderJson };
}

async function load(name) {
  const file = readFileSync(new URL(`../public/models/${name}.glb`, import.meta.url));
  const buffer = file.buffer.slice(file.byteOffset, file.byteOffset + file.length);
  return (await new Promise((resolve, reject) => new GLTFLoader().parse(buffer, '', resolve, reject))).scene;
}
const IDS = { pine: 'plant_pine_a', pineB: 'plant_pine_b', spruce: 'plant_spruce_a', spruceB: 'plant_spruce_b', birch: 'plant_birch_a', birchB: 'plant_birch_b', dead: 'plant_dead_a', deadB: 'plant_dead_b', bush: 'plant_bush', fern: 'plant_fern', grass: 'plant_grass', decorBracken: 'plant_bracken', decorMushrooms: 'plant_mushrooms', decorMoss: 'plant_moss', kitForestFloor: 'kit_forest_floor' };
const models = new Map(await Promise.all(Object.entries(IDS).map(async ([id, file]) => [id, await load(file)])));

const bare = build(new Map());
const real = build(models);
const { frozen, colliderJson } = bare;

// Run with PRINT_BASELINE=1 once, on the untouched forest, to (re)capture these values.
if (process.env.PRINT_BASELINE) {
  const counts = {};
  for (const [n] of frozen) counts[n] = (counts[n] ?? 0) + 1;
  console.log('BASELINE', JSON.stringify({ count: frozen.length, sha1: digest(frozen), colliderSha1: digest(colliderJson), counts }));
}

const BASELINE = { count: 14538, sha1: 'c0bb6cab7e7acb9a3e89eabdf898740a43841f75', colliderSha1: 'a4ae88779d9f2367719097d0e28f74cf6499134e' };

test('every pre-Phase-3 instance is still placed exactly as before (position, scale, yaw, tint)', () => {
  assert.equal(frozen.length, BASELINE.count);
  assert.equal(digest(frozen), BASELINE.sha1);
});

test('colliders and walkable platforms are exactly as before Phase 3', () => {
  assert.equal(digest(colliderJson), BASELINE.colliderSha1);
});

test('with the real Phase 3 GLBs the old placements and colliders are still identical', () => {
  assert.equal(digest(real.frozen), BASELINE.sha1);
  assert.equal(digest(real.colliderJson), BASELINE.colliderSha1);
});

test('each tree model is one mesh of at most 4000 triangles, rooted at the ground, with the wind-shader height', () => {
  const height = { pine: [10, 12.5], spruce: [10, 12.5], birch: [6.5, 8], dead: [7.5, 8.5] };
  for (const id of Object.keys(IDS).filter((k) => /^(pine|spruce|birch|dead)/.test(k))) {
    const meshes = [];
    models.get(id).traverse((o) => o.isMesh && meshes.push(o));
    assert.equal(meshes.length, 1, id);
    const g = meshes[0].geometry;
    assert.ok((g.index ? g.index.count : g.attributes.position.count) / 3 <= 4000, `${id} triangles`);
    g.computeBoundingBox();
    const [lo, hi] = height[id.replace(/B$/, '')];
    assert.ok(Math.abs(g.boundingBox.min.y) < 0.05, `${id} base ${g.boundingBox.min.y}`);
    assert.ok(g.boundingBox.max.y >= lo && g.boundingBox.max.y <= hi, `${id} height ${g.boundingBox.max.y}`);
  }
});

test('conifer and birch foliage is soft-shaded: vertex normals depart from the flat face normals', () => {
  const A = new THREE.Vector3(), B = new THREE.Vector3(), C = new THREE.Vector3(), N = new THREE.Vector3(), V = new THREE.Vector3();
  for (const id of Object.keys(IDS).filter((k) => /^(pine|spruce|birch)/.test(k))) {
    let mesh;
    models.get(id).traverse((o) => o.isMesh && (mesh = o));
    const g = mesh.geometry, p = g.attributes.position, n = g.attributes.normal, c = g.attributes.color;
    assert.ok(n && c, `${id} needs normals and COLOR_0`);
    const angles = [];
    for (let t = 0; t < (g.index ? g.index.count : p.count) / 3; t++) {
      const i = [0, 1, 2].map((k) => (g.index ? g.index.getX(3 * t + k) : 3 * t + k));
      if (!i.every((v) => c.getY(v) > c.getX(v) * 1.15 && c.getY(v) > c.getZ(v) * 1.15)) continue; // foliage only
      A.fromBufferAttribute(p, i[0]); B.fromBufferAttribute(p, i[1]); C.fromBufferAttribute(p, i[2]);
      N.crossVectors(B.sub(A), C.sub(A)).normalize();
      V.set(0, 0, 0);
      for (const v of i) V.x += n.getX(v), V.y += n.getY(v), V.z += n.getZ(v);
      angles.push(THREE.MathUtils.radToDeg(N.angleTo(V.normalize())));
    }
    angles.sort((a, b) => a - b);
    assert.ok(angles.length > 100, `${id} has foliage faces`);
    assert.ok(angles[angles.length >> 1] >= 18, `${id} median foliage normal tilt ${angles[angles.length >> 1].toFixed(1)}deg`);
  }
});

test('both variants of every tree type are actually planted', () => {
  const counts = {};
  for (const [name] of real.placed) counts[name] = (counts[name] ?? 0) + 1;
  for (const kind of ['pine', 'spruce', 'birch', 'dead']) assert.ok(counts[kind] > 50 && counts[`${kind}B`] > 50, `${kind} ${counts[kind]} / ${counts[`${kind}B`]}`);
});

test('tall decor never stands near a hiding spot, and nothing floats or sinks', () => {
  const decor = real.placed.filter(([n]) => n.startsWith('decor'));
  assert.ok(decor.length > 300, `decor ${decor.length}`);
  for (const [name, x, y, z] of decor) {
    assert.ok(Math.abs(y - heightAt(x, z) + 0.03) < 1e-6, name);
    if (name === 'decorMoss' || name === 'decorMushrooms') continue;
    for (const spot of HIDING_SPOTS) assert.ok(Math.hypot(x - spot.x, z - spot.z) >= 30, `${name} at ${x},${z}`);
  }
});
