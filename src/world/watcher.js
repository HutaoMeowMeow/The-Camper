import * as THREE from 'three';

// Watcher helpers shared by tools/watcher-preview and, later, gameplay. Nothing in the game imports this yet.

// Pale, slightly green return, like a tapetum. Scaled by the light's intensity, so a dead or flickering torch dims it too.
const SHINE_COLOR = new THREE.Color(0xc8d29a);
const SHINE_GAIN = 0.12;

/**
 * Eyeshine: `mesh` reflects `light` (a SpotLight) back only inside that light's cone and range.
 * It is emissive radiance added inside the normal lit shader, not a sprite: the depth test hides it
 * behind trunks, scene fog fades it with distance, and with the light off it adds exactly nothing.
 * Replaces mesh.material with a patched clone; call before precompile() so the warm-up covers it.
 */
export function addEyeshine(mesh, light) {
  const uniforms = {
    uShinePos: { value: new THREE.Vector3() },
    uShineDir: { value: new THREE.Vector3(0, 0, -1) },
    uShineCone: { value: new THREE.Vector2() }, // cos(outer angle), cos(inner angle)
    uShineRange: { value: 1 },
    uShineColor: { value: new THREE.Color(0) },
  };
  const material = mesh.material.clone();
  material.onBeforeCompile = (shader) => {
    Object.assign(shader.uniforms, uniforms);
    shader.vertexShader = 'varying vec3 vShineWorld;\n' + shader.vertexShader.replace(
      '#include <fog_vertex>',
      '#include <fog_vertex>\n  vShineWorld = ( modelMatrix * vec4( transformed, 1.0 ) ).xyz;', // after skinning
    );
    shader.fragmentShader = /* glsl */ `
uniform vec3 uShinePos;
uniform vec3 uShineDir;
uniform vec2 uShineCone;
uniform float uShineRange;
uniform vec3 uShineColor;
varying vec3 vShineWorld;
` + shader.fragmentShader.replace('#include <emissivemap_fragment>', /* glsl */ `#include <emissivemap_fragment>
  {
    vec3 fromLight = vShineWorld - uShinePos;
    float d = length( fromLight );
    float cone = smoothstep( uShineCone.x, uShineCone.y, dot( fromLight / d, uShineDir ) );
    float reach = pow2( saturate( 1.0 - pow4( d / uShineRange ) ) ); // three's spotlight cutoff curve
    // The torch is beside the camera, so "facing the viewer" stands in for "facing the light".
    float facing = saturate( dot( normal, normalize( vViewPosition ) ) );
    // The eyes are 1.5 cm wide, under a pixel past ~10 m; brighten with d^2 (capped) so fog, not pixel coverage, fades them.
    float coverage = pow2( clamp( d / 8.0, 1.0, 3.0 ) );
    totalEmissiveRadiance += uShineColor * cone * reach * facing * coverage;
  }`);
  };
  material.customProgramCacheKey = () => 'eyeshine';
  mesh.material = material;

  const target = new THREE.Vector3();
  // Read the light every frame it is drawn: world matrices are already updated by then.
  mesh.onBeforeRender = () => {
    light.getWorldPosition(uniforms.uShinePos.value);
    uniforms.uShineDir.value.subVectors(light.target.getWorldPosition(target), uniforms.uShinePos.value).normalize();
    uniforms.uShineCone.value.set(Math.cos(light.angle), Math.cos(light.angle * (1 - light.penumbra)));
    uniforms.uShineRange.value = light.distance || Infinity;
    uniforms.uShineColor.value.copy(SHINE_COLOR).multiplyScalar(light.intensity * SHINE_GAIN);
  };
  return material;
}

/**
 * Readies `object` so its first appearance doesn't hitch: compiles its shaders against `scene`'s lights and fog,
 * then draws it once clipped to a single pixel. The draw is needed because compile() skips the geometry and
 * bone uploads and ANGLE's draw-time shader work (about 12 ms on first sight in the preview after compile alone).
 * Await it during level loading, after addEyeshine(). Leaves `object` where it was (parent, visibility, culling).
 * Stays valid while the scene's light count and fog type don't change (the torch toggles intensity only).
 */
export async function precompile(renderer, object, camera, scene) {
  await renderer.compileAsync(object, camera, scene);
  const { parent, visible } = object;
  const culled = [];
  object.traverse((o) => { if (o.frustumCulled) { culled.push(o); o.frustumCulled = false; } });
  object.visible = true;
  scene.add(object);
  const scissorTest = renderer.getScissorTest();
  const scissor = renderer.getScissor(new THREE.Vector4());
  renderer.setScissorTest(true);
  renderer.setScissor(0, 0, 1, 1);
  renderer.render(scene, camera);
  renderer.setScissor(scissor);
  renderer.setScissorTest(scissorTest);
  if (parent) parent.add(object);
  else scene.remove(object);
  object.visible = visible;
  for (const o of culled) o.frustumCulled = true;
}
