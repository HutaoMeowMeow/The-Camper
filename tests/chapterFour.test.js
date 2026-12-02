import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { Forest } from '../src/world/Forest.js';
import { Watcher } from '../src/world/watcher.js';
import { TRAILS, LAKE } from '../src/world/terrain.js';
import { resolveCollisions } from '../src/world/collision.js';
import { policyFor } from '../src/world/watcherAI.js';
import { ObjectiveManager, ACTIVE, LOCKED } from '../src/core/objectives.js';
import { OBJECTIVES } from '../src/core/chapterOne.js';
import { C2_OBJECTIVES } from '../src/core/chapterTwo.js';
import { C3_OBJECTIVES } from '../src/core/chapterThree.js';
import { C4_OBJECTIVES, C4_POINTS, C4_EVENTS, ChapterFour } from '../src/core/chapterFour.js';

globalThis.document ??= { addEventListener() {}, removeEventListener() {}, pointerLockElement: null };
const { Hiding } = await import('../src/player/Hiding.js');

const DT = 1 / 30;
const UPTO_C3 = ['camp.reached', 'tent.mine', 'fire', 'supplies', 'camera', 'phone', 'bag', 'boots', 'cairn', 'lake.trail', 'dock', 'phone.call', 'camera.eli', 'footage', 'loop.fork', 'loop.west', 'loop.sign', 'hide.boat', 'watcher.gone', 'c3.lake', 'c3.porch', 'c3.door', 'c3.in', 'doc.logbook', 'doc.whitcomb', 'doc.harlan', 'c3.radio', 'c3.gen', 'c3.breaker', 'c3.tune', 'c3.heard', 'c3.out'];
const UPTO_TAPE = ['c4.cross', 'c4.tree', 'c4.camp', 'c4.lantern', 'c4.camcorder', 'c4.dig'];
const allObjectives = () => new ObjectiveManager([...OBJECTIVES, ...C2_OBJECTIVES, ...C3_OBJECTIVES, ...C4_OBJECTIVES]);

test('chapter four runs in order after chapter three, ending on the lake shore', () => {
  const o = allObjectives();
  o.evaluate();
  for (const f of UPTO_C3) o.mark(f);
  const titles = [];
  for (const f of [...UPTO_TAPE, 'c4.tape', 'c4.safe']) {
    titles.push(o.current().title);
    o.mark(f);
  }
  assert.deepEqual([...new Set(titles)], ['Follow the light', 'Find the light', 'Search the old campsite', 'Play the tape', 'Get back to the lake']);
  assert.equal(o.current(), null);
});

test('the camcorder and the dig are both needed before the tape, in either order', () => {
  const o = allObjectives();
  o.evaluate();
  for (const f of [...UPTO_C3, 'c4.cross', 'c4.tree', 'c4.camp', 'c4.lantern', 'c4.dig']) o.mark(f);
  assert.equal(o.state('c4.search'), ACTIVE);
  assert.equal(o.state('c4.play'), LOCKED);
  o.mark('c4.camcorder');
  assert.equal(o.state('c4.play'), ACTIVE);
});

test('every chapter four point is gated, and gated on the objective it completes; events are all handled', () => {
  const ids = new Set(C4_OBJECTIVES.map((d) => d.id));
  for (const p of C4_POINTS) {
    assert.ok(p.when || p.after, `${p.id} has no gate`);
    if (p.when) assert.ok(ids.has(p.when), p.id);
    const owner = C4_OBJECTIVES.find((d) => d.steps.some((s) => s.flags.includes(p.id)));
    if (owner && p.when) assert.equal(owner.id, p.when, p.id);
    if (p.view === 'document') assert.ok(p.doc.length > 2 && p.title && p.text, p.id);
  }
  for (const d of C4_OBJECTIVES) if (d.event) assert.ok(C4_EVENTS.has(d.event), d.event);
});

test('chapter four is the first chapter that may pursue', () => {
  assert.equal(policyFor(3).pursue, false);
  assert.equal(policyFor(4).pursue, true);
});

// The real forest and terrain; the Watcher as a stand-in (no GLB needed).
const scene = new THREE.Scene();
const forest = new Forest(scene, new Map());
const ground = forest.groundHeight;
const colliders = forest.colliders;

function setup() {
  const camera = new THREE.PerspectiveCamera();
  const calls = { enabled: [], reset: [], fade: [], seen: [] };
  const player = { position: new THREE.Vector3(), yaw: 0, pitch: 0, crouch: 0, sensitivity: 1, invertY: false, setEnabled: (v) => calls.enabled.push(v), reset: (p, yaw) => calls.reset.push([p.clone(), yaw]) };
  const flashlight = { on: false, set(on) { return (this.on = on); } };
  const ui = { setCaption: (t) => calls.seen.push(t), notify: (t) => calls.seen.push(t), setFlashlight() {}, setScare: (on) => calls.fade.push(on) };
  const hiding = new Hiding(camera, player, flashlight, ui, ground);
  const objectives = allObjectives();
  objectives.evaluate();
  for (const f of [...UPTO_C3, ...UPTO_TAPE]) objectives.mark(f);
  const figure = new Watcher(new THREE.Group(), { ground, colliders });
  const four = new ChapterFour({ scene, ground, colliders, forest, ui, figure, hiding, objectives, mark: (f) => objectives.mark(f) });
  return { four, objectives, hiding, figure, calls };
}

const RESPAWN = [-60.4, 58.6];
const ROUTE = TRAILS[8]; // the red-cross trail: camp first, lake shore last

/** Plays the hunt. The player stands for `react` s, then runs the trail at `speed` (0 = never moves), colliding with trunks. */
function hunt({ react = 1, speed = 4.6, seconds = 60, hidden = false } = {}) {
  const ctx = setup();
  const { four, objectives, hiding } = ctx;
  objectives.mark('c4.tape');
  four.event('hunt');
  const pos = new THREE.Vector3(RESPAWN[0], 0, RESPAWN[1]);
  const eye = new THREE.Vector3();
  const forward = new THREE.Vector3(-0.64, 0, -0.77);
  let leg = 1;
  let result = 'timeout';
  let reachedAt = -1;
  if (hidden) {
    hiding.phase = 'hidden';
    hiding.spot = hiding.spots.find((s) => s.id === 'tent');
  }
  for (let t = 0; t < seconds; t += DT) {
    if (hidden) eye.copy(hiding.spot.cam);
    else {
      if (t >= react && speed > 0 && leg < ROUTE.length) {
        const [tx, tz] = ROUTE[leg];
        const dx = tx - pos.x;
        const dz = tz - pos.z;
        const d = Math.hypot(dx, dz);
        if (d < 2) leg++;
        else {
          pos.x += (dx / d) * speed * DT;
          pos.z += (dz / d) * speed * DT;
          resolveCollisions(pos, 0.4, colliders);
          forward.set(dx / d, 0, dz / d);
        }
      }
      eye.set(pos.x, ground(pos.x, pos.z) + 1.6, pos.z);
    }
    four.update(DT, eye, forward);
    if (four.captures > 0) {
      result = 'caught';
      break;
    }
    if (objectives.has('c4.safe')) {
      result = 'safe';
      reachedAt = t;
      break;
    }
  }
  return { ...ctx, result, reachedAt };
}

test('the tent only offers cover during the hunt, and the light blinks while it is the objective', () => {
  const { four, objectives, hiding } = setup();
  const tent = hiding.spots.find((s) => s.id === 'tent');
  const at = new THREE.Vector3(-66, 1.6, 54);
  const fwd = new THREE.Vector3(0, 0, 1);
  four.update(DT, at, fwd);
  assert.equal(tent.off, true);
  assert.equal(four.glow.visible, true, 'the lantern blinks until the tape is played');
  objectives.mark('c4.tape');
  four.update(DT, at, fwd);
  assert.equal(tent.off, false);
  const levels = new Set();
  const o2 = allObjectives();
  o2.evaluate();
  for (const f of UPTO_C3) o2.mark(f);
  const f2 = new ChapterFour({ ...four, forest, objectives: o2, mark() {} });
  for (let t = 0; t < 8; t += 0.1) {
    f2.update(0.1, at, fwd);
    levels.add(f2.glow.material.opacity > 0);
  }
  assert.equal(levels.size, 2, 'on and off');
});

test('a player who stands still is caught, and the checkpoint puts them back by the camcorder to try again', () => {
  const r = hunt({ speed: 0, seconds: 40 });
  assert.equal(r.result, 'caught');
  assert.equal(r.four.phase, 'caught');
  for (let i = 0; i < 3 / DT; i++) r.four.update(DT, new THREE.Vector3(RESPAWN[0], 1.6, RESPAWN[1]), new THREE.Vector3(0, 0, 1));
  assert.equal(r.calls.reset.length, 1);
  assert.ok(Math.hypot(r.calls.reset[0][0].x - RESPAWN[0], r.calls.reset[0][0].z - RESPAWN[1]) < 0.01);
  assert.ok(r.four.phase === 'beat' || r.four.phase === 'hunt', 'the hunt starts again');
  assert.equal(r.objectives.has('c4.tape'), true, 'the tape stays watched');
  assert.equal(r.calls.enabled.at(-1), true);
});

test('it is a fair hunt: a player who reacts within two seconds and sprints the trail reaches the shore uncaught', () => {
  const results = [0.5, 1, 2].map((react) => {
    const r = hunt({ react, seconds: 90 });
    return `${react}s:${r.result}@${r.reachedAt.toFixed(1)}`;
  });
  console.log('sprint with a delay', results.join('  '));
  for (const r of results) assert.ok(r.includes(':safe'), r);
});

test('walking is not enough, and hiding is', () => {
  const walk = hunt({ speed: 2.6, seconds: 90 });
  console.log('walking:', walk.result);
  assert.equal(walk.result, 'caught');
  const hid = hunt({ hidden: true, seconds: 60 });
  assert.equal(hid.four.captures, 0, 'a player under the tent is never caught');
  assert.notEqual(hid.four.ai.state, 'PURSUING', 'it loses them and stops chasing');
});

test('reaching the shore ends the hunt: it stops, Sam calls, the chapter closes and it is gone', () => {
  const r = hunt({ seconds: 90 });
  assert.equal(r.result, 'safe');
  assert.equal(r.four.phase, 'safe');
  const shore = new THREE.Vector3(-63, 1.6, -24);
  for (let i = 0; i < 12 / DT; i++) r.four.update(DT, shore, new THREE.Vector3(0, 0, 1));
  assert.equal(r.four.phase, 'done');
  assert.ok(r.calls.seen.some((t) => t.includes('Sam')));
  assert.ok(r.calls.seen.includes('End of Chapter Four'));
  assert.equal(r.figure.visible, false);
  assert.equal(r.figure.speedScale, 1);
});

test('reset clears the hunt', () => {
  const r = hunt({ speed: 0, seconds: 40 });
  r.four.reset();
  assert.equal(r.four.phase, null);
  assert.equal(r.figure.speedScale, 1);
  assert.equal(r.four.glow.visible, false);
  assert.equal(r.four.captures, 0);
});

test('a capture is a jumpscare: it lunges to the lens, faces the player, holds, then respawns with no fade; it cannot retrigger', () => {
  const r = hunt({ speed: 0, seconds: 40 });
  const { four, figure, calls } = r;
  const player = four.hiding.player;
  const eye = four.eye.clone();
  assert.equal(four.phase, 'caught');
  assert.deepEqual(calls.fade.filter(Boolean), [true], 'the scare overlay switches on once');
  assert.equal(calls.fade.at(-1), true);
  assert.equal(calls.enabled.at(-1), false, 'movement is interrupted');
  const dist = () => Math.hypot(figure.position.x - eye.x, figure.position.z - eye.z);
  assert.ok(dist() > 2.5, 'it starts back');
  for (let i = 0; i < 0.3 / DT; i++) four.update(DT, eye, new THREE.Vector3(0, 0, 1));
  assert.ok(Math.abs(dist() - 0.85) < 0.05, 'then is right at the lens');
  assert.equal(figure.visible, true);
  const toPlayer = Math.atan2(eye.x - figure.position.x, eye.z - figure.position.z);
  assert.ok(Math.abs(Math.atan2(Math.sin(figure.rotation.y - toPlayer), Math.cos(figure.rotation.y - toPlayer))) < 0.01, 'facing the player');
  assert.ok(player.pitch > 0.2, 'the camera is turned up to its face');
  const captures = four.captures;
  four.capture();
  assert.equal(four.captures, captures, 'no second capture during the same one');
  assert.equal(calls.reset.length, 0, 'still held, not yet respawned');
  for (let i = 0; i < 1.5 / DT; i++) four.update(DT, eye, new THREE.Vector3(0, 0, 1));
  assert.equal(calls.reset.length, 1);
  assert.equal(calls.fade.at(-1), false, 'overlay cleared at the respawn');
  assert.equal(calls.enabled.at(-1), true);
});
