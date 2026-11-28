import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';

// PlayerController only registers input listeners; Node has no DOM.
globalThis.document ??= { addEventListener() {} };
globalThis.window ??= { addEventListener() {} };

const { Forest } = await import('../src/world/Forest.js');
const { PlayerController } = await import('../src/player/PlayerController.js');
const { Opening, Journey, ROAD_SPAWN, CAR_YAW } = await import('../src/core/Opening.js');
const { resolveCollisions } = await import('../src/world/collision.js');
const { TRAILS, heightAt } = await import('../src/world/terrain.js');

test('the walk from the parked car to camp is possible and triggers arrival', () => {
  const scene = new THREE.Scene();
  const forest = new Forest(scene, new Map());
  new Opening(scene, forest.groundHeight, forest.colliders); // adds the parked car's collider
  const journey = new Journey(scene, forest.groundHeight);
  const camera = new THREE.PerspectiveCamera(70, 1, 0.05, 80);
  const spawn = new THREE.Vector3(ROAD_SPAWN[0], forest.groundHeight(...ROAD_SPAWN), ROAD_SPAWN[1]);

  const probe = { x: spawn.x, z: spawn.z };
  resolveCollisions(probe, 0.3, forest.colliders);
  assert.ok(Math.hypot(probe.x - spawn.x, probe.z - spawn.z) < 1e-6, 'spawn overlaps a collider');

  const player = new PlayerController(camera, forest.colliders, spawn, forest.groundHeight);
  player.reset(spawn, CAR_YAW);
  player.setEnabled(true);
  player.keys.add('KeyW');

  // Over the fallen pine, through the trailhead, then the blazed trail's own points back to camp.
  // [0, 73.5] steps round the end of a scattered fallen tree that lies across the trail near z 72.
  const trail = TRAILS[5].slice(0, 7).reverse().slice(1);
  const waypoints = [[12.7, 104.5], trail[0], [0, 73.5], ...trail.slice(1)];
  const dt = 1 / 60;
  let arrived = false, climb = 0, time = 0;
  for (const [x, z] of waypoints) {
    let budget = 40;
    while (Math.hypot(player.position.x - x, player.position.z - z) > 1.2) {
      player.yaw = Math.atan2(-(x - player.position.x), -(z - player.position.z));
      player.update(dt);
      camera.updateMatrixWorld();
      if (journey.update(dt, player, camera)) { arrived = true; break; }
      climb = Math.max(climb, player.position.y - heightAt(player.position.x, player.position.z));
      time += dt;
      budget -= dt;
      assert.ok(budget > 0, `stuck near (${player.position.x.toFixed(2)}, ${player.position.z.toFixed(2)}) heading for (${x}, ${z})`);
    }
    if (arrived) break;
  }
  assert.ok(climb > 0.5, 'never stood on the fallen pine');
  assert.ok(arrived, 'arrival trigger never fired');
  assert.ok(time < 120, `walk took ${time.toFixed(0)} s`);
});
