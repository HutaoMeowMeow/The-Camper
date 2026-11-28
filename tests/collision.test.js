import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createCircleCollider, createCollider, resolveCollisions, segmentCrossesBox } from '../src/world/collision.js';

const near = (a, b) => assert.ok(Math.abs(a - b) < 1e-9, `${a} != ${b}`);

test('pushes a circle out of a wall face', () => {
  const p = resolveCollisions({ x: 0.2, z: 0 }, 0.3, [createCollider(0, 0, 0.2, 4)]);
  near(p.x, 0.4);
  near(p.z, 0);
});

test('centre inside a box exits through the nearest face', () => {
  const p = resolveCollisions({ x: 0.05, z: 0 }, 0.3, [createCollider(0, 0, 0.2, 4)]);
  near(p.x, 0.4);
});

test('respects box rotation', () => {
  // 2 m long along X, rotated 90 degrees so it runs along Z.
  const p = resolveCollisions({ x: 0.2, z: 0 }, 0.3, [createCollider(0, 0, 2, 0.2, Math.PI / 2)]);
  near(p.x, 0.4);
  near(p.z, 0);
});

test('leaves distant circles untouched', () => {
  const p = resolveCollisions({ x: 1, z: 1 }, 0.3, [createCollider(0, 0, 0.2, 0.2)]);
  near(p.x, 1);
  near(p.z, 1);
});

test('pushes a circle out of a tree trunk', () => {
  const p = resolveCollisions({ x: 0.3, z: 0 }, 0.3, [createCircleCollider(0, 0, 0.25)]);
  near(p.x, 0.55);
  near(p.z, 0);
});

test('segment test sees a rotated wall between two points, and nothing beside it', () => {
  const wall = createCollider(0, 0, 4, 0.2, Math.PI / 2); // runs along Z
  assert.ok(segmentCrossesBox(wall, -1, 0, 1, 0.5));
  assert.ok(!segmentCrossesBox(wall, -1, 3, 1, 3)); // past its end
  assert.ok(!segmentCrossesBox(wall, -1, 0, -0.2, 0)); // stops short
});
