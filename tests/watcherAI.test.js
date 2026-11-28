import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Watcher, SPEEDS } from '../src/world/watcher.js';
import { WatcherAI, POLICIES, AI_CONFIG, policyFor } from '../src/world/watcherAI.js';
import { createCollider, createCircleCollider, segmentHit } from '../src/world/collision.js';

const bytes = await readFile(new URL('../public/models/watcher.glb', import.meta.url));
const gltf = await new GLTFLoader().parseAsync(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength), '');
const source = gltf.scene;
source.animations = gltf.animations;

const DT = 1 / 60;
const EYE = 1.65;
// The player: an eye position and a unit view direction, as Game passes the camera's.
const player = (x, z, lookX = 0, lookZ = 1) => ({ eye: new THREE.Vector3(x, EYE, z), forward: new THREE.Vector3(lookX, 0, lookZ).normalize() });
const lookAt = (p, w) => p.forward.set(w.position.x - p.eye.x, w.position.y + 1.6 - p.eye.y, w.position.z - p.eye.z).normalize();

// A Watcher at the origin facing +Z, its brain on top.
function make({ policy = POLICIES.hunt, colliders = [], ground = () => 0, model = new THREE.Group() } = {}) {
  const w = new Watcher(model, { colliders, ground });
  w.show('idle', 0, 1);
  return new WatcherAI(w, { colliders, ground, policy });
}

/** Steps the AI; `each(t)` may move the player. Returns the states it went through, with entry times. */
function run(ai, p, seconds, each = () => {}) {
  const states = [{ state: ai.state, at: 0 }];
  for (let t = 0; t < seconds; t += DT) {
    each(t);
    ai.update(DT, p.eye, p.forward);
    if (ai.state !== states.at(-1).state) states.push({ state: ai.state, at: t });
  }
  return states;
}
const names = (states) => states.map((s) => s.state);

test('segmentHit: entry fraction for circles and rotated boxes, -1 on a miss, 0 from inside', () => {
  const c = createCircleCollider(0, 5, 1);
  assert.ok(Math.abs(segmentHit(c, 0, 0, 0, 10) - 0.4) < 1e-9);
  assert.equal(segmentHit(c, 2, 0, 2, 10), -1);
  assert.equal(segmentHit(c, 0, 5, 0, 10), 0);
  assert.equal(segmentHit(c, 0, 0, 0, 3), -1); // stops short
  const box = createCollider(0, 5, 4, 1, Math.PI / 4);
  assert.ok(segmentHit(box, 0, 0, 0, 10) > 0.3 && segmentHit(box, 0, 0, 0, 10) < 0.5);
  assert.equal(segmentHit(box, 5, 0, 5, 10), -1);
  assert.ok(segmentHit(createCircleCollider(1.2, 5, 1), 0, 0, 0, 10, 0.3) > 0); // padding widens it
});

test('detection: distance, field of view, trunks block, low rocks and logs do not, terrain does', () => {
  const sees = (p, opts) => { const ai = make(opts); ai.update(DT, p.eye, p.forward); return ai; };
  assert.equal(sees(player(0, 20)).seen, true);
  const far = sees(player(0, 35));
  assert.equal(far.inRange, false);
  assert.equal(far.seen, false);
  const behind = sees(player(0, -10));
  assert.equal(behind.inFov, false);
  assert.equal(behind.seen, false);
  assert.equal(sees(player(0, 20), { colliders: [createCircleCollider(0, 10, 0.4)] }).clear, false);
  assert.equal(sees(player(0, 20), { colliders: [{ ...createCircleCollider(0, 10, 0.6), h: 1 }] }).seen, true);
  assert.equal(sees(player(0, 20), { colliders: [{ ...createCollider(0, 10, 8, 0.6), h: 0.6 }] }).seen, true);
  assert.equal(sees(player(0, 20), { ground: (x, z) => (z > 6 && z < 14 ? 4 : 0) }).clear, false);
});

test('detection is not instant, and slower at long range', () => {
  const near = make();
  const far = make();
  const pn = player(0, 5);
  const pf = player(0, 28);
  run(near, pn, 1);
  run(far, pf, 1);
  assert.ok(near.awareness > far.awareness, `${near.awareness} vs ${far.awareness}`);
  assert.ok(far.awareness < 0.4 && near.awareness < 1, `${near.awareness}, ${far.awareness}`);
  assert.ok(far.state !== 'STALKING' && far.state !== 'PURSUING');
});

test('stalk -> lose -> investigate the last known position -> search -> idle, with the real clips and speeds', () => {
  const ai = make({ policy: POLICIES.stalk, model: source });
  const w = ai.watcher;
  const p = player(0, 25); // looking away, so it is not frozen
  const clips = new Map();
  let last = w.position.clone();
  let fastest = 0;
  const states = run(ai, p, 150, (t) => {
    if (t > 12 && p.eye.x === 0) p.eye.set(70, EYE, 70); // gone: far out of sight
    clips.set(ai.state + ':' + w.state, w.current.getClip().name);
    fastest = Math.max(fastest, w.position.distanceTo(last) / DT);
    last.copy(w.position);
  });
  assert.deepEqual(names(states), ['IDLE', 'WATCHING', 'STALKING', 'INVESTIGATING', 'SEARCHING', 'IDLE']);
  // It only knew where the player was while it saw them.
  assert.ok(Math.hypot(ai.lastKnown.x, ai.lastKnown.z - 25) < 1e-9, `${ai.lastKnown.x}, ${ai.lastKnown.z}`);
  assert.equal(clips.get('STALKING:stalk'), 'Stalk');
  assert.equal(clips.get('SEARCHING:walk'), 'Walk');
  assert.equal(clips.get('SEARCHING:search'), 'Search');
  assert.ok(fastest <= SPEEDS.Stalk + 1e-6, `fastest ${fastest}`); // a stalker never sprints
  // No flicker: every state lasted at least the minimum dwell.
  for (let i = 1; i < states.length; i++) assert.ok(states[i].at - states[i - 1].at >= AI_CONFIG.minStateTime - DT, names(states).join());
  assert.equal(ai.awareness, 0);
});

test('stalking holds back at stalkDistance and freezes while watched, then slips away', () => {
  const ai = make({ policy: POLICIES.stalk });
  const w = ai.watcher;
  const p = player(0, 25);
  run(ai, p, 15);
  assert.equal(ai.state, 'STALKING');
  assert.ok(Math.abs(Math.hypot(w.position.x, w.position.z - 25) - AI_CONFIG.stalkDistance) < 0.2, `${w.position.z}`);
  // Walk off so it follows, then turn round and look.
  p.eye.z = 35;
  run(ai, p, 1.2);
  assert.equal(w.state, 'stalk');
  lookAt(p, w);
  run(ai, p, 0.15);
  assert.equal(ai.frozen, true);
  const at = w.position.clone();
  const states = run(ai, p, 6, () => { if (ai.state === 'STALKING') assert.ok(w.position.distanceTo(at) < 1e-9, 'moved while watched'); lookAt(p, w); });
  assert.ok(names(states).includes('HIDING'), names(states).join());
});

test('observe policy (Chapter One) never leaves its spot, however long it sees the player', () => {
  assert.equal(policyFor(1), POLICIES.observe);
  assert.equal(policyFor(99), POLICIES.observe);
  assert.equal(policyFor(2).pursue, false);
  const ai = make({ policy: POLICIES.observe });
  const p = player(0, 8);
  const states = run(ai, p, 30, (t) => { if (t > 10) p.eye.set(80, EYE, 80); lookAt(p, ai.watcher); });
  assert.ok(names(states).every((s) => s === 'IDLE' || s === 'WATCHING'), names(states).join());
  assert.equal(ai.watcher.position.length(), 0);
});

test('stalk policy never pursues; hunt policy runs and stops at minDistance', () => {
  const stalk = make({ policy: POLICIES.stalk });
  assert.ok(!names(run(stalk, player(0, 15), 20)).includes('PURSUING'));
  const hunt = make({ policy: POLICIES.hunt });
  const p = player(0, 15);
  let closest = Infinity;
  const states = run(hunt, p, 20, () => { closest = Math.min(closest, Math.hypot(hunt.watcher.position.x, hunt.watcher.position.z - 15)); });
  assert.ok(names(states).includes('PURSUING'), names(states).join());
  assert.ok(closest >= POLICIES.hunt.minDistance - 0.15 && closest < POLICIES.hunt.minDistance + 0.5, `closest ${closest}`);
});

test('a stricter policy takes effect at once', () => {
  const ai = make({ policy: POLICIES.hunt });
  const p = player(0, 15);
  run(ai, p, 5);
  assert.equal(ai.state, 'PURSUING');
  ai.setPolicy(POLICIES.observe);
  assert.equal(ai.state, 'WATCHING');
  const at = ai.watcher.position.clone();
  const states = run(ai, p, 10, (t) => { if (t > 2) p.eye.set(80, EYE, 80); });
  assert.ok(names(states).every((s) => s === 'IDLE' || s === 'WATCHING'));
  assert.ok(ai.watcher.position.distanceTo(at) < 0.2); // only the last frame of its run
});

test('steers round a long log instead of stalling on it', () => {
  const log = createCollider(0, 5, 10, 0.6);
  const w = new Watcher(new THREE.Group(), { colliders: [log] });
  w.behave('stalk', 0, 10);
  for (let i = 0; i < 60 * 30 && w.state === 'stalk'; i++) {
    w.update(DT);
    assert.ok(segmentHit(log, w.position.x, w.position.z, w.position.x, w.position.z) < 0, 'inside the log');
  }
  assert.equal(w.state, 'idle');
  assert.ok(Math.hypot(w.position.x, w.position.z - 10) < 0.1);
});

test('a dead end does not trap it: stuck hands investigation on to search, and it gives up', () => {
  // A walled pocket between it and where it last saw the player.
  const walls = [createCollider(0, 6, 8, 0.4), createCollider(-4, 3, 0.4, 6), createCollider(4, 3, 0.4, 6)];
  const ai = make({ policy: POLICIES.hunt, colliders: walls });
  const p = player(0, 12);
  ai.update(DT, p.eye, p.forward);
  assert.equal(ai.clear, false); // the wall hides the player
  ai.lastKnown.set(0, 0, 12); // as if it had glimpsed them there
  ai.known = true;
  ai.awareness = 0.9;
  ai.sinceSeen = AI_CONFIG.loseTime + 1;
  ai.state = 'WATCHING';
  ai.time = 1;
  const states = run(ai, p, 200);
  assert.deepEqual(names(states).slice(1, 3), ['INVESTIGATING', 'SEARCHING'], names(states).join());
  assert.equal(ai.state, 'IDLE');
});

test('deterministic, and reset clears everything it knew', () => {
  const trial = () => {
    const ai = make({ policy: POLICIES.hunt, colliders: [createCircleCollider(1, 8, 0.4), createCircleCollider(-2, 12, 0.5)] });
    const p = player(0, 18);
    run(ai, p, 40, (t) => { p.eye.x = Math.sin(t) * 6; p.eye.z = 18 + t * 0.5; });
    return ai;
  };
  const a = trial();
  const b = trial();
  assert.equal(a.state, b.state);
  assert.equal(a.transitions, b.transitions);
  assert.equal(a.watcher.position.x, b.watcher.position.x);
  assert.equal(a.watcher.position.z, b.watcher.position.z);
  a.reset();
  assert.equal(a.state, 'IDLE');
  assert.equal(a.awareness, 0);
  assert.equal(a.known, false);
  assert.equal(a.seen, false);
});

test('wades only in the lake, walks on low ground elsewhere', async () => {
  const { LAKE } = await import('../src/world/terrain.js');
  const ai = make({ ground: () => -1 });
  ai.watcher.position.set(LAKE.x + 15, -1, LAKE.z);
  ai.move('stalk', LAKE.x + 15, LAKE.z + 5, 0);
  assert.equal(ai.watcher.state, 'wade');
  ai.watcher.position.set(12, -1, 85); // the dip by the road
  ai.move('stalk', 12, 95, 0);
  assert.equal(ai.watcher.state, 'stalk');
});
