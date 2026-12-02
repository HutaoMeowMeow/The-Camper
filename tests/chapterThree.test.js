import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { Forest } from '../src/world/Forest.js';
import { policyFor } from '../src/world/watcherAI.js';
import { ObjectiveManager, ACTIVE, COMPLETED } from '../src/core/objectives.js';
import { OBJECTIVES } from '../src/core/chapterOne.js';
import { C2_OBJECTIVES } from '../src/core/chapterTwo.js';
import { C3_OBJECTIVES, C3_POINTS, C3_EVENTS, ChapterThree, station } from '../src/core/chapterThree.js';

const DT = 1 / 30;
const UPTO_LAKE = ['camp.reached', 'tent.mine', 'fire', 'supplies', 'camera', 'phone', 'bag', 'boots', 'cairn', 'lake.trail', 'dock', 'phone.call', 'camera.eli', 'footage', 'loop.fork', 'loop.west', 'loop.sign', 'hide.boat', 'watcher.gone'];
const DOCS = C3_POINTS.filter((p) => p.id.startsWith('doc.')).map((p) => p.id);
const allObjectives = () => new ObjectiveManager([...OBJECTIVES, ...C2_OBJECTIVES, ...C3_OBJECTIVES]);

test('chapter three runs in order after chapter two, ending on the porch', () => {
  const o = allObjectives();
  o.evaluate();
  for (const f of UPTO_LAKE) o.mark(f);
  assert.equal(o.state('c2.lake'), ACTIVE);
  const titles = [];
  for (const f of ['c3.lake', 'c3.porch', 'c3.door', 'c3.in', ...DOCS.slice(0, 3), 'c3.radio', 'c3.gen', 'c3.breaker', 'c3.tune', 'c3.heard']) {
    titles.push(o.current().title);
    o.mark(f);
  }
  assert.deepEqual([...new Set(titles)], ['Continue investigating the lake area', 'Reach the ranger station', 'Get inside', 'Search the archive', 'Find the radio', 'Restore power', 'Call for help', 'Listen']);
  assert.equal(o.current().title, 'Who knocked?');
  assert.equal(o.state('c3.knock'), ACTIVE);
  o.mark('c3.out');
  assert.equal(o.state('c3.knock'), COMPLETED);
  assert.equal(o.current(), null);
});

test('the archive needs three of its documents, and the power needs both the generator and the breaker', () => {
  const o = allObjectives();
  o.evaluate();
  for (const f of [...UPTO_LAKE, 'c3.lake', 'c3.porch', 'c3.door', 'c3.in', DOCS[0], DOCS[1]]) o.mark(f);
  assert.equal(o.state('c3.search'), ACTIVE);
  o.mark(DOCS[2]);
  assert.equal(o.state('c3.search'), COMPLETED);
  for (const f of ['c3.radio', 'c3.gen']) o.mark(f);
  assert.equal(o.state('c3.power'), ACTIVE);
  o.mark('c3.breaker');
  assert.equal(o.state('c3.power'), COMPLETED);
});

test('every chapter three point is gated, and gated on the objective it completes', () => {
  const ids = new Set(C3_OBJECTIVES.map((d) => d.id).concat('c2.lake'));
  for (const p of C3_POINTS) {
    assert.ok(p.when || p.after, `${p.id} has no gate`);
    if (p.when) assert.ok(ids.has(p.when), p.id);
    const owner = [...C3_OBJECTIVES].find((d) => d.steps.some((s) => s.flags.includes(p.id)));
    if (owner && p.when) assert.equal(owner.id, p.when, p.id);
    if (p.view === 'document') assert.ok(p.doc.length > 2 && p.title && p.text, p.id);
  }
});

test('the archive spans the 1958-1994 timeline and the objective events are all handled', () => {
  const text = C3_POINTS.flatMap((p) => p.doc ?? []).join(' ');
  for (const year of ['1958', '1966', '1974', '1981', '1994']) assert.ok(text.includes(year), year);
  for (const d of C3_OBJECTIVES) if (d.event) assert.ok(C3_EVENTS.has(d.event), d.event);
});

test('chapter three never allows pursuit', () => {
  assert.equal(policyFor(3).pursue, false);
});

// The real forest, so the door sits in the real station's colliders.
const scene = new THREE.Scene();
const forest = new Forest(scene, new Map());
const setup = () => {
  const seen = [];
  const ui = { setCaption: (t) => seen.push(t), notify: (t) => seen.push(t) };
  const objectives = allObjectives();
  objectives.evaluate();
  const marked = [];
  const points = new Map(C3_POINTS.map((p) => [p.id, { ...p }]));
  const three = new ChapterThree({ scene, ground: forest.groundHeight, colliders: forest.colliders, ui, objectives, points, mark: (f) => { marked.push(f); objectives.mark(f); } });
  return { three, objectives, seen, marked, points };
};
const [ox, oz] = station(0.8, 6);
const outside = new THREE.Vector3(ox, 1.6, oz);

test('the door blocks until opened, the transmission shuts it, and it ends with knocks then an open door', () => {
  const { three, objectives, seen, marked } = setup();
  assert.ok(forest.colliders.includes(three.doorBox));
  three.update(DT, outside);
  assert.ok(forest.colliders.includes(three.doorBox));
  objectives.mark('c3.door');
  three.update(DT, outside);
  assert.equal(forest.colliders.includes(three.doorBox), false);
  for (let i = 0; i < 60; i++) three.update(DT, outside);
  assert.ok(three.hinge.rotation.y < -1.5, 'door swings open');

  objectives.mark('c3.gen');
  for (let i = 0; i < 4 / DT; i++) three.update(DT, outside);
  assert.ok(seen.some((t) => t.includes('back wall')), 'generator knock');

  three.event('power');
  assert.equal(three.powered, true);
  three.event('transmission');
  let shutAt = -1;
  for (let t = 0, i = 0; t < 60; t += DT, i++) {
    three.update(DT, outside);
    if (shutAt < 0 && forest.colliders.includes(three.doorBox)) shutAt = t;
  }
  assert.ok(shutAt > 25 && shutAt < 40, `door shut at ${shutAt}`);
  assert.ok(seen.some((t) => t.includes('Three knocks. On the front door')));
  assert.ok(seen.some((t) => t.includes('before you got here')));
  assert.deepEqual(marked, ['c3.heard']);
  assert.equal(forest.colliders.includes(three.doorBox), false, 'the door is left open: nobody is locked in');
  objectives.mark('c3.out');
  three.update(DT, outside);
  assert.ok(seen.includes('End of Chapter Three'));
});

test('the door never shuts on a player standing in the doorway', () => {
  const { three, objectives } = setup();
  objectives.mark('c3.door');
  three.event('power');
  three.event('transmission');
  const [dx, dz] = station(0.8, 1.89);
  const inDoor = new THREE.Vector3(dx, 1.6, dz);
  for (let t = 0; t < 40; t += DT) {
    three.update(DT, inDoor);
    assert.equal(forest.colliders.includes(three.doorBox), false);
  }
});

test('reset closes the door, restores its collider and blanks the radio and lamps', () => {
  const { three, objectives } = setup();
  objectives.mark('c3.door');
  objectives.mark('c3.gen');
  three.event('power');
  three.event('transmission');
  for (let i = 0; i < 90; i++) three.update(DT, outside);
  three.reset();
  assert.ok(forest.colliders.includes(three.doorBox));
  assert.equal(three.hinge.rotation.y, 0);
  assert.equal(three.powered, false);
  assert.equal(three.script, -1);
  assert.equal(three.tubes[0].color.getHex(), 0x201c18);
  assert.equal(forest.colliders.filter((c) => c === three.doorBox).length, 1);
});

test('once the door has latched, walking up to it does not open it', () => {
  const { three, objectives } = setup();
  objectives.mark('c3.door');
  three.event('power');
  three.event('transmission');
  for (let t = 0; t < 32; t += DT) three.update(DT, outside);
  assert.ok(forest.colliders.includes(three.doorBox), 'latched');
  const [dx, dz] = station(0.8, 2.3);
  const atDoor = new THREE.Vector3(dx, 1.6, dz);
  for (let t = 0; t < 5; t += DT) three.update(DT, atDoor);
  assert.ok(forest.colliders.includes(three.doorBox));
  assert.ok(three.hinge.rotation.y > -0.2, 'still shut');
});

test('the modelled generator spins up and shudders once started, and reset puts it back', () => {
  const engine = Object.assign(new THREE.Object3D(), { name: 'gen_engine' });
  const fan = Object.assign(new THREE.Object3D(), { name: 'gen_fan' });
  scene.add(engine, fan);
  const { three, objectives } = setup();
  for (let i = 0; i < 10; i++) three.update(DT, outside);
  assert.equal(fan.rotation.x, 0, 'still while off');
  objectives.mark('c3.gen');
  for (let i = 0; i < 60; i++) three.update(DT, outside);
  assert.ok(fan.rotation.x > 10, 'fan spins');
  assert.ok(engine.position.length() > 0, 'engine shudders');
  three.reset();
  assert.equal(fan.rotation.x, 0);
  assert.equal(engine.position.length(), 0);
  scene.remove(engine, fan);
});

test("the generator takes four presses, and only the last marks the flag", () => {
  const { three, objectives, points, marked } = setup();
  const p = points.get("c3.gen");
  assert.equal(`${p.verb} ${p.label}`, "Open the fuel valve");
  const prompts = [];
  for (let i = 0; i < 3; i++) {
    assert.equal(three.use(p), true);
    prompts.push(`${p.verb} ${p.label}`);
    three.update(DT, outside);
  }
  assert.deepEqual(prompts, ["Set the choke", "Pull the starter cord", "Push in the choke"]);
  assert.equal(three.genRunning, true, "the engine caught on the pull");
  assert.equal(three.genOn, false);
  assert.equal(objectives.has("c3.gen"), false);
  assert.equal(three.use(p), false, "the fourth press is the normal path, which marks the flag");
  assert.deepEqual(marked, []);
});

test("the radio only locks inside the clear part of the sweep, and a miss changes nothing", () => {
  const { three, points, seen } = setup();
  const p = points.get("c3.tune");
  assert.equal(three.use(p), true); // switch on: the sweep starts at its far end
  assert.equal(three.stage["c3.tune"], 1);
  three.update(DT, outside);
  assert.equal(three.use(p), true);
  assert.equal(three.stage["c3.tune"], 1, "a miss does not advance");
  assert.equal(seen.at(-1), "Only static.");
  assert.equal(p.verb, "Lock");
  for (let t = 0; t < 4; t += DT) three.update(DT, outside); // the dial keeps sweeping until it is locked
  assert.ok(three.sweepT > 3.5, "still sweeping");
  three.sweepT = 3 * 0.6; // dead centre of the clear signal
  assert.equal(three.use(p), true);
  assert.equal(three.stage["c3.tune"], 2);
  assert.equal(p.verb, "Transmit");
  assert.equal(three.use(p), false, "transmit is the normal path");
});

test("reset and a restored flag put every device back on the right step", () => {
  const { three, objectives, points } = setup();
  const gen = points.get("c3.gen");
  three.use(gen);
  three.use(gen);
  three.use(points.get("c3.breaker"));
  three.reset();
  assert.deepEqual(three.stage, {});
  assert.equal(`${gen.verb} ${gen.label}`, "Open the fuel valve");
  assert.equal(`${points.get("c3.breaker").verb} ${points.get("c3.breaker").label}`, "Open the breaker panel");
  assert.equal(points.get("c3.tune").verb, "Switch on");
  assert.equal(three.genRunning, false);
  objectives.mark("c3.gen"); // Continue: the flag is back before any press
  three.update(DT, outside);
  assert.equal(gen.verb, "Push in");
});
