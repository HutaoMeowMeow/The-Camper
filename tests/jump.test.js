import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';

// PlayerController only registers input listeners; keep them so the test can press Space.
const handlers = {};
globalThis.document ??= { addEventListener(type, fn) { handlers[type] = fn; } };
globalThis.window ??= { addEventListener() {} };
const { PlayerController } = await import('../src/player/PlayerController.js');

const DT = 1 / 60;
const flat = () => 0;
const make = () => {
  const player = new PlayerController(new THREE.PerspectiveCamera(), [], new THREE.Vector3(), flat);
  player.setEnabled(true);
  player.update(DT);
  return player;
};
const press = (repeat = false) => handlers.keydown({ code: 'Space', repeat });

test('Space jumps about half a metre and lands back on the ground', () => {
  const p = make();
  press();
  let peak = 0;
  let airborne = 0;
  for (let i = 0; i < 120; i++) {
    p.update(DT);
    peak = Math.max(peak, p.position.y);
    if (!p.onGround) airborne++;
  }
  assert.ok(peak > 0.5 && peak < 0.75, `peak ${peak}`);
  assert.ok(airborne > 20, `airborne ${airborne} frames`);
  assert.equal(p.position.y, 0);
  assert.equal(p.onGround, true);
});

test('no double jump, and holding Space does not bounce', () => {
  const p = make();
  press();
  for (let i = 0; i < 10; i++) p.update(DT);
  const vy = p.velocity.y;
  press(); // mid-air
  p.update(DT);
  assert.ok(p.velocity.y < vy, 'still falling under gravity');
  for (let i = 0; i < 120; i++) {
    press(true); // auto-repeat while held
    p.update(DT);
  }
  assert.equal(p.position.y, 0);
  assert.ok(p.velocity.y === 0);
});

test('a jump pressed while disabled (menus, cinematic, hiding) is dropped', () => {
  const p = make();
  p.setEnabled(false);
  press();
  p.setEnabled(true);
  for (let i = 0; i < 10; i++) p.update(DT);
  assert.equal(p.position.y, 0);
});

test('walking downhill still sticks to the ground', () => {
  const slope = (x) => -0.1 * x;
  const p = new PlayerController(new THREE.PerspectiveCamera(), [], new THREE.Vector3(), slope);
  p.setEnabled(true);
  p.keys.add('KeyD');
  for (let i = 0; i < 120; i++) {
    p.update(DT);
    assert.ok(p.position.y - slope(p.position.x) < 1e-6, 'lifted off');
  }
});
