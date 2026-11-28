import { test } from 'node:test';
import assert from 'node:assert/strict';
import { ObjectiveManager, LOCKED, ACTIVE, COMPLETED } from '../src/core/objectives.js';
import { OBJECTIVES, POINTS } from '../src/core/chapterOne.js';

const completions = (m) => m.takeEvents().filter((e) => e.type === 'completed').map((e) => e.objective.id);

test('chapter one runs in order, each objective completes once', () => {
  const m = new ObjectiveManager(OBJECTIVES);
  m.evaluate();
  assert.equal(m.state('reach'), ACTIVE);
  assert.equal(m.state('inspect'), LOCKED);
  m.takeEvents();

  m.mark('fire'); // examined early: counts once 'inspect' unlocks, but nothing completes yet
  assert.deepEqual(completions(m), []);
  m.mark('camp.reached');
  assert.deepEqual(completions(m), ['reach']);
  assert.equal(m.current().title, 'Inspect your campsite');
  assert.equal(m.current().progress, '1 / 3');

  m.mark('tent.lit');
  assert.equal(m.mark('tent.lit'), false, 'a repeat examine is ignored');
  m.mark('tent.mine'); // second tent: same step, no extra progress
  assert.equal(m.current().progress, '2 / 3');
  m.mark('cooler');
  assert.deepEqual(completions(m), ['inspect']);
  assert.equal(m.state('wrong'), ACTIVE);
  m.mark('supplies');
  assert.deepEqual(completions(m), [], 'no double completion');

  m.mark('camera');
  m.mark('phone');
  assert.deepEqual(completions(m), ['wrong']);
  ['prints.bare', 'sapling'].forEach((f) => m.mark(f));
  assert.equal(m.state('investigate'), ACTIVE);
  m.mark('cairn');
  assert.deepEqual(completions(m), ['investigate'], 'any three clues of eight');
  m.mark('lake.trail');
  m.mark('dock');
  assert.deepEqual(completions(m), ['follow']);
  assert.equal(m.current(), null);
});

test('the optional old camp never gates the main line', () => {
  const m = new ObjectiveManager(OBJECTIVES);
  m.mark('camp.reached');
  assert.equal(m.state('oldCamp'), LOCKED, 'hidden until hinted at or stumbled on');
  m.mark('signpost.fork');
  assert.equal(m.state('oldCamp'), ACTIVE);
  assert.equal(m.current().title, 'Inspect your campsite');
  assert.equal(m.journal().optional[0].title, 'The old campsite');
  ['tent.flat', 'fire', 'supplies', 'camera', 'phone', 'bag', 'boots', 'lake.trail', 'dock'].forEach((f) => m.mark(f));
  assert.equal(m.state('follow'), COMPLETED);
  assert.equal(m.state('oldCamp'), ACTIVE);
});

test('every step flag is a point of interest (or camp arrival)', () => {
  const ids = new Set(POINTS.map((p) => p.id));
  assert.equal(ids.size, POINTS.length, 'duplicate point id');
  for (const o of OBJECTIVES) for (const s of o.steps) for (const f of s.flags) assert.ok(f === 'camp.reached' || ids.has(f), `${o.id}: ${f}`);
});
