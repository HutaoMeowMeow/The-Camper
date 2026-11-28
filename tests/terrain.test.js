import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createCollider } from '../src/world/collision.js';
import { SITES, TRAILS, groundHeight, heightAt, trailDistance } from '../src/world/terrain.js';

test('clearings are flattened to their site height', () => {
  for (const s of Object.values(SITES)) assert.ok(Math.abs(heightAt(s.x, s.z) - s.y) < 1e-9);
});

test('a platform raises the ground only inside its footprint', () => {
  const platforms = [{ ...createCollider(0, 0, 2, 2, 0.5), top: 5 }];
  assert.equal(groundHeight(0.5, 0.5, platforms), 5);
  assert.equal(groundHeight(3, 3, platforms), heightAt(3, 3));
});

test('trail points are on the trail', () => {
  for (const trail of TRAILS) for (const [x, z] of trail) assert.equal(trailDistance(x, z), 0);
});
