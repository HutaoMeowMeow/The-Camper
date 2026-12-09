import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import * as THREE from 'three';
import { Forest } from '../src/world/Forest.js';
import { LAKE, WATER_Y } from '../src/world/terrain.js';
import { POINTS } from '../src/core/chapterOne.js';

const scene = new THREE.Scene();
const forest = new Forest(scene, new Map());
const water = scene.getObjectByName('water');
const RADIUS = LAKE.r + 2.5;

// Taken before the lake pass: the dressing is visual only, so no collider or walkable surface may move.
test('colliders and walkable platforms are exactly as before the lake pass', () => {
  const json = JSON.stringify([forest.colliders, forest.platforms], (k, v) => (typeof v === 'number' ? Math.round(v * 1000) / 1000 : v));
  assert.equal(createHash('sha1').update(json).digest('hex'), 'a4ae88779d9f2367719097d0e28f74cf6499134e');
});

function waterVertices() {
  const { position, color } = water.geometry.attributes;
  return Array.from({ length: position.count }, (_, i) => ({
    r: Math.hypot(position.getX(i), position.getZ(i)),
    alpha: color.getW(i),
  }));
}

test('the water keeps its centre, level and radius', () => {
  assert.deepEqual(water.position.toArray(), [LAKE.x, WATER_Y, LAKE.z]);
  assert.ok(Math.abs(Math.max(...waterVertices().map((v) => v.r)) - RADIUS) < 1e-3);
});

test('the water is clear in the shallows, dense over the deep, and gone at its rim', () => {
  assert.equal(water.material.transparent, true);
  assert.equal(water.geometry.attributes.color.itemSize, 4);
  const vertices = waterVertices();
  for (const v of vertices) if (v.r > RADIUS - 0.01) assert.ok(v.alpha < 0.01, `rim alpha ${v.alpha}`);
  for (const v of vertices) if (v.r < 6) assert.ok(v.alpha > 0.9, `deep alpha ${v.alpha}`);
  const shallows = vertices.filter((v) => v.r > 15 && v.r < 17);
  assert.ok(shallows.reduce((sum, v) => sum + v.alpha, 0) / shallows.length < 0.8);
});

test('the shoes stand clear of the water, where they always were', () => {
  const matrix = new THREE.Matrix4();
  const color = new THREE.Color();
  const shoe = new THREE.Color(0x3a3230);
  const found = [];
  for (const mesh of forest.batcher.meshes) {
    for (let i = 0; i < mesh.count; i++) {
      mesh.getColorAt(i, color);
      mesh.getMatrixAt(i, matrix);
      const p = new THREE.Vector3().setFromMatrixPosition(matrix);
      if (Math.hypot(p.x + 36.6, p.z + 12.4) < 0.3 && Math.abs(color.r - shoe.r) + Math.abs(color.g - shoe.g) < 1e-3) found.push(p);
    }
  }
  assert.equal(found.length, 2);
  for (const p of found) assert.ok(p.y - 0.05 >= WATER_Y, `shoe sole at ${p.y - 0.05}`);
});

test('looking at the shoes still triggers their caption: the story spot is at their height', () => {
  const spot = POINTS.find((p) => p.id === 'shoes');
  assert.deepEqual([spot.x, spot.z], [-36.6, -12.4]);
  assert.ok(Math.abs(forest.groundHeight(spot.x, spot.z) + spot.y - (WATER_Y + 0.12)) < 0.1);
});

test('there is visibly water just beyond the shoes, so the prints lead into the lake', () => {
  const [sx, sz] = [-36.6, -12.4];
  const d = Math.hypot(LAKE.x - sx, LAKE.z - sz);
  const x = sx + ((LAKE.x - sx) / d) * 1.5 - LAKE.x;
  const z = sz + ((LAKE.z - sz) / d) * 1.5 - LAKE.z;
  const at = water.geometry.attributes.position;
  let best = 0;
  for (let i = 1; i < at.count; i++) {
    if (Math.hypot(at.getX(i) - x, at.getZ(i) - z) < Math.hypot(at.getX(best) - x, at.getZ(best) - z)) best = i;
  }
  const alpha = water.geometry.attributes.color.getW(best);
  assert.ok(alpha > 0.45, `alpha ${alpha}`);
});
