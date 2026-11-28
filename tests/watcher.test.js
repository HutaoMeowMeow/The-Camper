import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { SPEEDS, Watcher } from '../src/world/watcher.js';
import { createCircleCollider } from '../src/world/collision.js';

const CLIPS = ['Idle', 'Walk', 'Turn', 'Stalk', 'Run', 'Wade', 'Search', 'Stoop', 'Reach', 'Rise'];

// The shipped GLB, parsed the way models.js keeps it: the scene root carrying the clips.
const bytes = await readFile(new URL('../public/models/watcher.glb', import.meta.url));
const gltf = await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), '');
const source = gltf.scene;
source.animations = gltf.animations;
const light = new THREE.SpotLight();

const run = (w, seconds, dt = 1 / 60) => { for (let t = 0; t < seconds; t += dt) w.update(dt); };

test('the GLB has all 10 clips, the 52-bone rig and the eye material', () => {
  assert.deepEqual(source.animations.map((c) => c.name).sort(), [...CLIPS].sort());
  let skeleton = null;
  const materials = new Set();
  source.traverse((o) => { if (o.isSkinnedMesh) skeleton = o.skeleton; if (o.isMesh) materials.add(o.material.name); });
  assert.equal(skeleton.bones.length, 52);
  assert.ok(materials.has('Watcher_Eye'));
});

test('clones share geometry, keep their own mixer, and patch only their own eye material', () => {
  const a = new Watcher(source, { light });
  const b = new Watcher(source, { light });
  const meshes = (w) => { const m = []; w.traverse((o) => o.isMesh && m.push(o)); return m; };
  const [ma, mb] = [meshes(a), meshes(b)];
  assert.ok(ma.every((m, i) => m.geometry === mb[i].geometry));
  assert.notEqual(a.mixer, b.mixer);
  const eye = (m) => m.find((o) => o.material.name === 'Watcher_Eye').material;
  assert.notEqual(eye(ma), eye(mb));
  assert.equal(eye(ma).customProgramCacheKey(), 'eyeshine');
  source.traverse((o) => { if (o.isMesh) assert.notEqual(o.material.customProgramCacheKey(), 'eyeshine'); });
  assert.equal(a.actions.size, 10);
});

test('loops loop; Turn hands back to Idle; Stoop holds its last pose', () => {
  const w = new Watcher(source);
  for (const name of ['Idle', 'Walk', 'Stalk', 'Run', 'Wade', 'Search']) assert.equal(w.actions.get(name).loop, THREE.LoopRepeat, name);
  w.play('Turn');
  run(w, 6.5);
  assert.equal(w.current.getClip().name, 'Idle');
  w.play('Stoop');
  run(w, 5);
  assert.equal(w.current.getClip().name, 'Stoop');
  assert.ok(w.current.paused && w.current.enabled);
  w.play('Rise');
  run(w, 5.5);
  assert.equal(w.current.getClip().name, 'Idle');
});

test('run covers ground at the Run clip speed, facing its way, then idles', () => {
  const ground = (x, z) => 0.01 * x + 0.02 * z;
  const w = new Watcher(source, { ground });
  w.position.set(-13, ground(-13, 50.5), 50.5);
  w.show('run', 2, 47.5); // the Chapter One crossing
  w.update(1 / 60);
  const moved = Math.hypot(w.position.x + 13, w.position.z - 50.5);
  assert.ok(Math.abs(moved - SPEEDS.Run / 60) < 1e-6, `moved ${moved}`);
  const facing = new THREE.Vector3(0, 0, 1).applyQuaternion(w.quaternion);
  assert.ok(facing.dot(new THREE.Vector3(15, 0, -3).normalize()) > 0.9999);
  let t = 1 / 60;
  while (w.state === 'run' && t < 5) { w.update(1 / 60); t += 1 / 60; }
  assert.ok(Math.abs(t - Math.hypot(15, 3) / SPEEDS.Run) < 0.05, `arrived after ${t}`);
  assert.equal(w.state, 'idle');
  assert.ok(Math.abs(w.position.y - ground(2, 47.5)) < 1e-9);
});

test('watch turns smoothly to face a target; show snaps', () => {
  const w = new Watcher(source);
  const yaw = () => 2 * Math.atan2(w.quaternion.y, w.quaternion.w);
  w.behave('watch', 10, 0); // +X, a quarter turn away
  w.update(1 / 60);
  assert.ok(yaw() > 0.01 && yaw() < 0.2, `yaw ${yaw()}`);
  run(w, 2);
  assert.ok(Math.abs(yaw() - Math.PI / 2) < 1e-3);
  w.show('watch', 0, -10);
  w.update(1 / 60);
  assert.ok(Math.abs(Math.cos(yaw()) + 1) < 1e-9);
});

test('stalking with colliders goes round a trunk, not through it', () => {
  const trunk = createCircleCollider(0, 5, 0.5);
  const w = new Watcher(source, { colliders: [trunk] });
  w.behave('stalk', 0.2, 10);
  let closest = Infinity;
  for (let i = 0; i < 60 * 20 && w.state === 'stalk'; i++) {
    w.update(1 / 60);
    closest = Math.min(closest, Math.hypot(w.position.x - trunk.x, w.position.z - trunk.z));
  }
  assert.ok(closest >= 0.85 - 1e-6, `closest ${closest}`);
  assert.equal(w.state, 'idle');
});

test('a stand-in without clips still moves and hides', () => {
  const w = new Watcher(new THREE.Group());
  w.show('walk', 0, 1);
  run(w, 1);
  assert.ok(Math.abs(w.position.z - SPEEDS.Walk) < 0.02, `z ${w.position.z}`);
  w.behave('hide');
  assert.equal(w.visible, false);
  w.dispose();
});
