// Fragment-only ground detail (no geometry/normal/attribute changes). Path wear is derived from the existing
// vertex colour's brightness (terrain already tints trails), so trailDistance/siteDistance/noise/canopy are accepted but unused.
const VERT_DECL = 'varying vec3 vGLWorld;\n';
const VERT_BODY = '\nvGLWorld = (modelMatrix * vec4(transformed, 1.0)).xyz;';
const FRAG_DECL = `varying vec3 vGLWorld;
float glH(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float glN(vec2 p){
  vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(glH(i), glH(i + vec2(1.0, 0.0)), f.x), mix(glH(i + vec2(0.0, 1.0)), glH(i + vec2(1.0, 1.0)), f.x), f.y);
}
`;
const FRAG_BODY = `
{
  vec2 gp = vGLWorld.xz;
  float wear = 0.0;
  #ifdef USE_COLOR
  wear = smoothstep(0.03, 0.05, dot(vColor.rgb, vec3(0.3, 0.55, 0.15)));
  #endif
  float fine = glN(gp * 9.0) * 0.6 + glN(gp * 23.0 + 7.0) * 0.4;      // needle/leaf speckle
  float speck = (fine - 0.5) * mix(0.34, 0.10, wear);                  // path is smoother
  float wet = smoothstep(0.55, 0.8, glN(gp * 0.07 + 3.0));             // wet dark patches
  float root = smoothstep(0.62, 0.9, glN(gp * 0.9 + 11.0)) * (1.0 - wear); // root mottling
  float dapple = smoothstep(0.72, 0.9, glN(gp * 0.35 + 19.0)) * 0.05;  // faint moon dapples
  float k = 1.0 + speck - wet * 0.22 - root * 0.16 + dapple + wear * 0.08;
  diffuseColor.rgb *= clamp(k, 0.55, 1.12);
}`;

export function applyGroundLook(material, _terrainHelpers = {}) {
  const prev = material.onBeforeCompile;
  material.onBeforeCompile = (shader, renderer) => {
    if (prev) prev.call(material, shader, renderer);
    shader.vertexShader = shader.vertexShader
      .replace('#include <common>', (m) => m + '\n' + VERT_DECL)
      .replace('#include <begin_vertex>', (m) => m + VERT_BODY);
    shader.fragmentShader = shader.fragmentShader
      .replace('#include <common>', (m) => m + '\n' + FRAG_DECL)
      .replace('#include <color_fragment>', (m) => m + FRAG_BODY);
  };
  const prevKey = material.customProgramCacheKey;
  material.customProgramCacheKey = () => (prevKey ? prevKey.call(material) : '') + '|groundLook1';
  return material;
}
