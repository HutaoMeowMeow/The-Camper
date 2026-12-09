import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { Forest } from '../src/world/Forest.js';
import { WATER_Y, heightAt } from '../src/world/terrain.js';
import { HIDING_SPOTS } from '../src/player/Hiding.js';

/** The real lake GLBs, placed by the real world builder. */
async function load(name) {
  const file = readFileSync(new URL(`../public/models/${name}.glb`, import.meta.url));
  const buffer = file.buffer.slice(file.byteOffset, file.byteOffset + file.length);
  return (await new Promise((resolve, reject) => new GLTFLoader().parse(buffer, '', resolve, reject))).scene;
}
const scene = new THREE.Scene();
const forest = new Forest(scene, new Map([['kitDock', await load('kit_dock')], ['kitBoat', await load('kit_boat')]]));
scene.updateMatrixWorld(true);
const bounds = (name) => new THREE.Box3().setFromObject(scene.getObjectByName(name), true);
const DECK_TOP = WATER_Y + 0.35; // the walkable platform in props.js lake()

test('the deck boards sit on the walkable platform', () => {
  const box = bounds('Dock_Deck');
  assert.ok(box.max.y > DECK_TOP - 0.005 && box.max.y < DECK_TOP + 0.025, `top ${box.max.y}`);
  assert.ok(box.min.x > -33.1 && box.min.x < -32.8, `lake end ${box.min.x}`);
  assert.ok(box.max.x > -24.2 && box.max.x < -23.9, `shore end ${box.max.x}`);
  assert.ok(box.min.z > -30.9 && box.max.z < -29.1, `width ${box.min.z} ${box.max.z}`);
});

test('the piles reach the lake bed and carry the rope rail above the deck, on the north side', () => {
  const mesh = scene.getObjectByName('Dock_Piles');
  const box = bounds('Dock_Piles');
  assert.ok(Math.abs(box.min.y - (WATER_Y - 2.4)) < 0.02, `foot ${box.min.y}`);
  assert.ok(box.max.y > WATER_Y + 0.58 && box.max.y < WATER_Y + 0.75, `post top ${box.max.y}`);
  const at = mesh.geometry.attributes.position;
  const v = new THREE.Vector3();
  for (let i = 0; i < at.count; i++) {
    v.fromBufferAttribute(at, i).applyMatrix4(mesh.matrixWorld);
    if (v.y > DECK_TOP + 0.15) assert.ok(v.z < -30.6, `something tall on the south side or mid-deck at z ${v.z}`);
  }
});

test('the piles stand where they were authored, not wherever the hanging ropes pull the bounds', () => {
  const mesh = scene.getObjectByName('Dock_Piles');
  const at = mesh.geometry.attributes.position;
  const feet = new THREE.Box3();
  const v = new THREE.Vector3();
  for (let i = 0; i < at.count; i++) {
    v.fromBufferAttribute(at, i).applyMatrix4(mesh.matrixWorld);
    if (v.y < WATER_Y - 2.35) feet.expandByPoint(v);
  }
  const centre = feet.getCenter(new THREE.Vector3());
  assert.ok(Math.abs(centre.x + 28.5) < 0.02 && Math.abs(centre.z + 30) < 0.02, `${centre.x} ${centre.z}`);
});

const boat = HIDING_SPOTS.find((s) => s.id === 'boat');
const boatGround = heightAt(boat.x, boat.z);
/** A point in the boat's frame (props.js lake()). */
const inFrame = (v) => v.clone().sub(new THREE.Vector3(boat.x, boatGround, boat.z)).applyAxisAngle(THREE.Object3D.DEFAULT_UP, -boat.ry);

test('the upturned hull rests on its stones, over its collider', () => {
  const mesh = scene.getObjectByName('Boat_Hull');
  const at = mesh.geometry.attributes.position;
  const box = new THREE.Box3();
  for (let i = 0; i < at.count; i++) box.expandByPoint(inFrame(new THREE.Vector3().fromBufferAttribute(at, i).applyMatrix4(mesh.matrixWorld)));
  assert.ok(Math.abs(box.min.y - 0.1) < 0.02, `gunwale ${box.min.y}`);
  assert.ok(box.min.x > -0.78 && box.max.x < 0.78, `beam ${box.min.x} ${box.max.x}`);
  assert.ok(box.min.z > -1.8 && box.max.z < 1.8, `length ${box.min.z} ${box.max.z}`);
});

test('the view out from under the boat stays open', () => {
  const [lx, lz] = boat.eye;
  const eye = new THREE.Vector3(lx, 0, lz).applyAxisAngle(THREE.Object3D.DEFAULT_UP, boat.ry).add(new THREE.Vector3(boat.x, 0, boat.z));
  eye.y = Math.min(forest.groundHeight(eye.x, eye.z) + 0.17, boatGround + boat.ceiling - 0.1);
  const hull = scene.getObjectByName('Boat_Hull');
  const ray = new THREE.Raycaster();
  const blocked = [];
  for (let yaw = -0.9; yaw <= 0.901; yaw += 0.1) {
    for (const pitch of [-0.06, -0.03, 0]) {
      const dir = new THREE.Vector3(0, Math.tan(pitch), -1).normalize().applyAxisAngle(THREE.Object3D.DEFAULT_UP, boat.ry + yaw);
      ray.set(eye, dir);
      if (ray.intersectObject(hull, false).length) blocked.push(`${yaw.toFixed(1)}/${pitch}`);
    }
  }
  assert.ok(blocked.length <= 0, `${blocked.length} of 57 rays blocked: ${blocked.join(' ')}`);
});

test('two oars lie by the boat, one of them broken', () => {
  assert.ok(scene.getObjectByName('Boat_Oar'), 'oar');
  assert.ok(scene.getObjectByName('Boat_OarBroken'), 'broken oar');
});
