import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Forest } from '../src/world/Forest.js';
import { LAKE_DRESSING } from '../src/world/props.js';
import { STAGES } from '../src/core/chapterTwo.js';
import { HIDING_SPOTS } from '../src/player/Hiding.js';
import { WATER_Y, heightAt, trailDistance } from '../src/world/terrain.js';

async function load(name) {
  const file = readFileSync(new URL(`../public/models/${name}.glb`, import.meta.url));
  const buffer = file.buffer.slice(file.byteOffset, file.byteOffset + file.length);
  return (await new Promise((resolve, reject) => new GLTFLoader().parse(buffer, '', resolve, reject))).scene;
}
const kit = await load('kit_lake');
const size = (name) => new THREE.Box3().setFromObject(kit.getObjectByName(name), true).getSize(new THREE.Vector3());
/** [piece, x, z, ry, lift] with the half-width and the height above ground of each placement. */
const placed = LAKE_DRESSING.map(([piece, x, z, , lift]) => {
  const s = size(piece);
  return { piece, x, z, r: Math.max(s.x, s.z) / 2, top: s.y + lift };
});
const at = (p) => `${p.piece} at ${p.x},${p.z}`;

test('every kind of lake dressing is placed', () => {
  const used = new Set(LAKE_DRESSING.map(([piece]) => piece));
  for (const kind of ['Bank', 'Rocks', 'Reeds', 'Branch']) assert.ok([...used].some((p) => p.startsWith(`Lake_${kind}`)), kind);
});

test('dressing keeps off the places the Watcher stands, the shoes and (unless flat) the trails', () => {
  for (const p of placed) {
    for (const [x, z] of STAGES) assert.ok(Math.hypot(p.x - x, p.z - z) > p.r + 0.4, `${at(p)} on stand point ${x},${z}`);
    assert.ok(Math.hypot(p.x + 36.6, p.z + 12.4) > p.r + 0.6, `${at(p)} on the shoes`);
    if (!p.piece.startsWith('Lake_Bank')) assert.ok(trailDistance(p.x, p.z) > p.r + 0.8, `${at(p)} on a trail`);
  }
});

test('anything without a collider that can be walked into stays low', () => {
  for (const p of placed) if (!p.piece.startsWith('Lake_Reeds')) assert.ok(p.top <= 0.36, `${at(p)} stands ${p.top.toFixed(2)} m`);
});

test('no reeds in the view out from under the boat', () => {
  const boat = HIDING_SPOTS.find((s) => s.id === 'boat');
  for (const p of placed.filter((q) => q.piece.startsWith('Lake_Reeds'))) {
    const dx = p.x - boat.x, dz = p.z - boat.z, d = Math.hypot(dx, dz);
    const angle = Math.acos((-Math.sin(boat.ry) * dx - Math.cos(boat.ry) * dz) / d);
    assert.ok(angle > 1.2 || d > 28, `${at(p)}: ${angle.toFixed(2)} rad, ${d.toFixed(0)} m`);
  }
});

test('the shoes rest on a rock that reaches the lake bed, and the dressing adds no collision', () => {
  const scene = new THREE.Scene();
  const forest = new Forest(scene, new Map([['kitLake', kit]]));
  scene.updateMatrixWorld(true);
  const rock = new THREE.Box3().setFromObject(scene.getObjectByName('Lake_ShoeRock'), true);
  assert.ok(Math.abs(rock.max.y - (WATER_Y + 0.07)) < 0.02, `top ${rock.max.y}`);
  assert.ok(rock.min.y < heightAt(-36.6, -12.4), `foot ${rock.min.y}`);
  const plain = new Forest(new THREE.Scene(), new Map());
  assert.deepEqual(forest.colliders, plain.colliders);
  assert.deepEqual(forest.platforms, plain.platforms);
});
