import * as THREE from 'three';

// Ground fog: patch the built-in fog chunks once, before any material compiles, so every
// material (instanced or not) gets mist pooling in low ground on top of the exp2 distance fog.
// Relies on `transformed` existing in the vertex shader: true for meshes and points. Sprites lack it (none are used).
THREE.ShaderChunk.fog_pars_vertex = /* glsl */ `
#ifdef USE_FOG
  varying float vFogDepth;
  varying float vFogHeight;
#endif`;

THREE.ShaderChunk.fog_vertex = /* glsl */ `
#ifdef USE_FOG
  vFogDepth = - mvPosition.z;
  vec4 fogWorld = vec4( transformed, 1.0 );
  #ifdef USE_INSTANCING
    fogWorld = instanceMatrix * fogWorld;
  #endif
  vFogHeight = ( modelMatrix * fogWorld ).y;
#endif`;

THREE.ShaderChunk.fog_pars_fragment = /* glsl */ `
#ifdef USE_FOG
  uniform vec3 fogColor;
  varying float vFogDepth;
  varying float vFogHeight;
  #ifdef FOG_EXP2
    uniform float fogDensity;
  #else
    uniform float fogNear;
    uniform float fogFar;
  #endif
#endif`;

THREE.ShaderChunk.fog_fragment = /* glsl */ `
#ifdef USE_FOG
  #ifdef FOG_EXP2
    float fogFactor = 1.0 - exp( - fogDensity * fogDensity * vFogDepth * vFogDepth );
  #else
    float fogFactor = smoothstep( fogNear, fogFar, vFogDepth );
  #endif
  // Pale mist below ~1.5 m world height, clear at the player's feet and thickening with distance.
  float mist = ( 1.0 - smoothstep( -1.2, 1.6, vFogHeight ) ) * smoothstep( 1.5, 18.0, vFogDepth ) * 0.6;
  gl_FragColor.rgb = mix( gl_FragColor.rgb, fogColor * 2.2, mist );
  gl_FragColor.rgb = mix( gl_FragColor.rgb, fogColor, fogFactor );
#endif`;

/** Shared clock for every wind material; Forest.update() advances it. */
export const windTime = { value: 0 };

/**
 * Sways vertices sideways in proportion to (height / referenceHeight)^2, so trunks stay planted
 * and canopies move. The phase comes from the instance position, so neighbours don't move in lockstep.
 */
export function addWind(material, sway, referenceHeight) {
  const wind = { value: new THREE.Vector2(sway, 1 / (referenceHeight * referenceHeight)) };
  material.onBeforeCompile = (shader) => {
    shader.uniforms.uWindTime = windTime;
    shader.uniforms.uWind = wind;
    shader.vertexShader = 'uniform float uWindTime;\nuniform vec2 uWind;\n' + shader.vertexShader.replace(
      '#include <begin_vertex>',
      /* glsl */ `#include <begin_vertex>
      #ifdef USE_INSTANCING
        float windPhase = dot( instanceMatrix[3].xz, vec2( 0.21, 0.17 ) );
      #else
        float windPhase = 0.0;
      #endif
      float windBend = uWind.x * transformed.y * transformed.y * uWind.y;
      transformed.x += windBend * ( sin( uWindTime * 1.3 + windPhase ) + 0.35 * sin( uWindTime * 3.1 + windPhase * 1.7 ) );
      transformed.z += windBend * 0.6 * cos( uWindTime * 1.1 + windPhase );`,
    );
  };
  return material;
}
