import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { Forest } from '../src/world/Forest.js';
import { Watcher } from '../src/world/watcher.js';
import { policyFor } from '../src/world/watcherAI.js';
import { ObjectiveManager, ACTIVE, COMPLETED } from '../src/core/objectives.js';
import { OBJECTIVES } from '../src/core/chapterOne.js';
import { C2_OBJECTIVES, C2_POINTS, ChapterTwo } from '../src/core/chapterTwo.js';

globalThis.document ??= { addEventListener() {}, removeEventListener() {}, pointerLockElement: null }; // Hiding listens for mouse moves
const { Hiding } = await import('../src/player/Hiding.js');

const DT = 1 / 30;
const CHAPTER_ONE = ['camp.reached', 'tent.mine', 'fire', 'supplies', 'camera', 'phone', 'bag', 'boots', 'cairn', 'lake.trail', 'dock'];
const TO_HIDE = ['phone.call', 'camera.eli', 'footage', 'loop.fork', 'loop.west', 'loop.sign'];

test('chapter two objectives run in order after chapter one, ending on an open lake objective', () => {
  const o = new ObjectiveManager([...OBJECTIVES, ...C2_OBJECTIVES]);
  o.evaluate();
  for (const f of CHAPTER_ONE) o.mark(f);
  assert.equal(o.state('follow'), COMPLETED);
  const titles = [];
  for (const f of [...TO_HIDE, 'hide.boat', 'watcher.gone']) {
    titles.push(o.current().title);
    o.mark(f);
  }
  assert.deepEqual([...new Set(titles)], ['Investigate the phone', "Examine Eli's camera", 'Review the footage', 'Follow the trail toward the road', 'Investigate the strange return', 'Find somewhere to hide', 'Survive the encounter']);
  assert.equal(o.current().title, 'Continue investigating the lake area');
});

test('every chapter two point is gated on the objective it completes, so nothing completes early', () => {
  const ids = new Set(C2_OBJECTIVES.map((d) => d.id));
  for (const p of C2_POINTS) {
    assert.ok(ids.has(p.when), p.id);
    const owner = C2_OBJECTIVES.find((d) => d.steps.some((s) => s.flags.includes(p.id)));
    if (owner) assert.equal(owner.id, p.when, p.id);
  }
});

test('chapter two never allows pursuit', () => {
  assert.equal(policyFor(2).pursue, false);
});

// One world for the encounter tests: the real forest, colliders and terrain; the Watcher as a stand-in (no GLB needed).
const scene = new THREE.Scene();
const forest = new Forest(scene, new Map());
const ground = forest.groundHeight;
const colliders = forest.colliders;

function setup() {
  const camera = new THREE.PerspectiveCamera();
  camera.rotation.order = 'YXZ';
  const player = { position: new THREE.Vector3(), yaw: 0, pitch: 0, crouch: 0, sensitivity: 1, invertY: false, setEnabled() {} };
  const flashlight = { on: true, lastYaw: 0, lastPitch: 0, set(on) { return (this.on = on); } };
  const ui = { setCaption() {}, notify() {}, setFlashlight() {} };
  const hiding = new Hiding(camera, player, flashlight, ui, ground);
  const objectives = new ObjectiveManager([...OBJECTIVES, ...C2_OBJECTIVES]);
  objectives.evaluate();
  const figure = new Watcher(new THREE.Group(), { ground, colliders });
  const two = new ChapterTwo({ scene, ground, colliders, forest, ui, figure, hiding, objectives, mark: (f) => objectives.mark(f) });
  for (const f of [...CHAPTER_ONE, ...TO_HIDE]) objectives.mark(f);
  return { camera, player, hiding, objectives, two, figure };
}

test('the hidden camera under the boat is out of sight from all round it', () => {
  const { hiding, two } = setup();
  const cam = hiding.spots[0].cam;
  for (let a = 0; a < Math.PI * 2; a += Math.PI / 8) {
    for (const r of [2, 4, 8]) {
      const x = cam.x + Math.sin(a) * r;
      const z = cam.z + Math.cos(a) * r;
      assert.equal(two.ai.lineOfSight(x, ground(x, z) + 2.5, z, cam.x, cam.y, cam.z), false, `seen from ${x.toFixed(1)}, ${z.toFixed(1)}`);
    }
  }
});

test('encounter: staged across the water, follows the player to the boat, never sees them under it, then leaves', () => {
  const { camera, player, hiding, objectives, two, figure } = setup();
  assert.equal(objectives.state('c2.hide'), ACTIVE);
  const eye = camera.position;
  const forward = new THREE.Vector3();
  const at = (x, z) => eye.set(x, ground(x, z) + 1.65, z);
  // By the duplicate signpost, looking back up the trail, when the encounter starts.
  at(-73, -16);
  forward.set(-0.6, 0, 0.8); // back the way they came (from the north-west)
  two.event('encounter');
  const states = new Set();
  let t = 0;
  const step = () => {
    two.update(DT, eye, forward);
    states.add(two.ai.state);
    t += DT;
  };
  while (two.phase !== 'staged' && t < 5) step();
  assert.equal(two.phase, 'staged');
  assert.ok(figure.visible);
  // Turns round and stands still until it has noticed.
  forward.set(figure.position.x - eye.x, 0, figure.position.z - eye.z).normalize();
  for (let i = 0; i < 4 / DT; i++) step();
  assert.ok(two.ai.awareness > 0.2, `awareness ${two.ai.awareness}`);
  // Walks along the north shore to the boat at 2 m/s, looking ahead.
  const from = new THREE.Vector3(-73, 0, -16);
  const to = new THREE.Vector3(-33.2, 0, -11.4);
  const walk = from.distanceTo(to) / 2;
  forward.set(to.x - from.x, 0, to.z - from.z).normalize();
  for (let s = 0; s < walk; s += DT) {
    const k = s / walk;
    at(from.x + (to.x - from.x) * k, from.z + (to.z - from.z) * k);
    step();
  }
  // Crawls under.
  player.position.set(eye.x, eye.y - 1.65, eye.z);
  forward.set(-31 - eye.x, 0, -12 - eye.z).normalize();
  assert.equal(hiding.prompt(eye, forward), 'Hide under the boat');
  assert.ok(hiding.interact());
  for (let i = 0; !hiding.hidden && i < 300; i++) {
    hiding.update(DT);
    step();
  }
  assert.ok(hiding.hidden);
  objectives.mark('hide.boat');
  assert.equal(objectives.state('c2.survive'), ACTIVE);
  const after = [];
  const seenLabels = new Set();
  let seenHidden = false;
  t = 0;
  while (two.phase !== 'gone' && t < 240) {
    hiding.update(DT);
    camera.getWorldDirection(forward);
    step();
    const label = `${two.ai.state}/${two.phase}`;
    if (!seenLabels.has(label)) seenLabels.add(label) && after.push(`${label}@${t.toFixed(0)}s`);
    if (two.ai.seen) seenHidden = true;
  }
  assert.ok(!states.has('PURSUING'), [...states].join(' '));
  assert.equal(seenHidden, false);
  assert.ok(after.some((s) => s.startsWith('SEARCHING')), after.join(' '));
  assert.equal(two.phase, 'gone', `still ${two.phase} / ${two.ai.state} after ${t.toFixed(0)} s`);
  assert.equal(objectives.state('c2.survive'), COMPLETED);
  assert.equal(objectives.state('c2.lake'), ACTIVE);
  assert.equal(figure.visible, false);
  console.log(`  states: ${[...states].join(' ')}; after hiding: ${after.join(' ')}; gone ${t.toFixed(0)} s after hiding`);
});

test('reset leaves nothing behind: AI idle, dressing hidden, fog back to the forest density', () => {
  const { two } = setup();
  const base = scene.fog.density;
  two.event('loop');
  two.event('encounter');
  for (let i = 0; i < 60; i++) two.update(DT, new THREE.Vector3(-73, 1, -16), new THREE.Vector3(0, 0, -1));
  assert.notEqual(scene.fog.density, base);
  two.reset();
  assert.equal(scene.fog.density, base);
  assert.equal(two.dressing.visible, false);
  assert.equal(two.phase, null);
  assert.equal(two.ai.state, 'IDLE');
});

test('stared at from outside its view cone, it turns round and notices', () => {
  const { camera, two } = setup();
  const eye = camera.position;
  eye.set(-73, ground(-73, -16) + 1.65, -16);
  const forward = new THREE.Vector3(-0.6, 0, 0.8);
  two.event('encounter');
  for (let i = 0; two.phase !== 'staged' && i < 150; i++) two.update(DT, eye, forward);
  assert.equal(two.phase, 'staged');
  // Move to where the staged figure faces away from them, then stare.
  eye.set(eye.x + 12, ground(eye.x + 12, eye.z - 12) + 1.65, eye.z - 12);
  for (let i = 0; i < 6 / DT; i++) {
    forward.set(two.figure.position.x - eye.x, 0, two.figure.position.z - eye.z).normalize();
    two.update(DT, eye, forward);
  }
  assert.ok(two.ai.awareness > 0 || two.ai.state !== 'IDLE', `still ${two.ai.state}`);
});
