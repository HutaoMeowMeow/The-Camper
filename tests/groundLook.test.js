import { test } from 'node:test';
import assert from 'node:assert/strict';
import * as THREE from 'three';
import { applyGroundLook } from '../src/world/groundLook.js';

test('applyGroundLook patches shader and keeps includes', () => {
  const m = new THREE.MeshLambertMaterial({ vertexColors: true });
  let prevCalled = false;
  m.onBeforeCompile = () => { prevCalled = true; };
  applyGroundLook(m, {});
  assert.equal(typeof m.onBeforeCompile, 'function');
  const s = {
    uniforms: {},
    vertexShader: '#include <common>\nvoid main(){\n#include <begin_vertex>\n}',
    fragmentShader: '#include <common>\nvoid main(){\n#include <color_fragment>\n}',
  };
  m.onBeforeCompile(s, null);
  assert.ok(prevCalled);
  for (const inc of ['<common>', '<begin_vertex>']) assert.ok(s.vertexShader.includes(inc));
  for (const inc of ['<common>', '<color_fragment>']) assert.ok(s.fragmentShader.includes(inc));
  assert.ok(s.vertexShader.includes('vGLWorld') && s.fragmentShader.includes('diffuseColor.rgb *='));
  assert.ok(m.customProgramCacheKey().includes('groundLook'));
});
