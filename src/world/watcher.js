import * as THREE from 'three';
import { clone as cloneSkinned } from 'three/addons/utils/SkeletonUtils.js';
import { resolveCollisions, segmentHit } from './collision.js';

// The in-game Watcher, plus the eyeshine and warm-up helpers tools/watcher-preview shares.

/** Height above its feet that "looking at it" checks aim for: its chest, not the ground. */
export const AIM_HEIGHT = 1.6;

// The moving loops walk in place; code moves the root at the speed their feet were authored for (m/s).
export const SPEEDS = { Walk: 0.47, Stalk: 1.36, Run: 5.9, Wade: 0.6 };
const ONE_SHOTS = new Set(['Turn', 'Stoop', 'Reach', 'Rise']);
// One-shots that hand back to Idle when done. Stoop and Reach hold their last pose on purpose (Rise gets up from it).
const AFTER = { Turn: 'Idle', Rise: 'Idle' };
const FADE = 0.4;
// Behaviours and their clips. hide just vanishes; watch turns to face the goal; moving ones go there, then idle.
const BEHAVIOURS = { idle: 'Idle', watch: 'Idle', search: 'Search', walk: 'Walk', stalk: 'Stalk', wade: 'Wade', run: 'Run' };
const TURN_RATE = 5; // 1/s, exponential
const RADIUS = 0.35;
const ARRIVE = 0.05;
// Free movement only (with colliders): steering round obstacles, and noticing when it gets nowhere.
const NEAR = 8; // m: colliders gathered round it for push-out and feelers
const GATHER_EVERY = 0.5; // s: at Run speed it covers 3 m of the 8 in that time
const FEELER = 1.5;
// Headings tried when the straight one is blocked (radians off the goal), all on the side it last went before the other,
// so it doesn't dither in front of something wide.
const STEER = [0.4, 0.8, 1.2, 1.6, 2.1];
const STUCK_TIME = 2; // s without covering 0.3 m: blocked, so it tries round the other side
const DETOUR = 12; // m walked without getting 0.3 m closer: a detour that isn't working (pacing in a dead end)

const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));

/**
 * The Watcher in the world: a Group the caller positions and hides like any object, facing +Z.
 * `source` is the loaded watcher GLB root (with .animations), cloned per instance so geometry is shared,
 * or any stand-in Object3D, used as is (it moves and turns but doesn't animate).
 * Pass `colliders` only for free movement; scripted paths (the Chapter One crossing) go through trees as before.
 */
export class Watcher extends THREE.Group {
  constructor(source, { light = null, ground = () => 0, colliders = null } = {}) {
    super();
    this.ground = ground;
    this.colliders = colliders;
    this.state = 'idle';
    this.goal = new THREE.Vector3();
    this.snap = false;
    this.actions = new Map();
    this.current = null;
    this.mixer = null;
    this.near = [];
    this.speedScale = 1; // chapters may slow the whole gait set (chapter four: the first hunt is winnable)
    this.gatherIn = 0;
    this.side = 1;
    this.anchor = new THREE.Vector3();
    this.last = new THREE.Vector3();
    this.best = Infinity; // closest it has got to the goal since it last made progress
    this.travel = 0; // walked since then
    this.stuckFor = 0;
    this.stuck = false; // set when blocked (STUCK_TIME) or a detour fails (DETOUR); cleared on progress or a change of behaviour
    if (!source.animations?.length) {
      this.add(source);
      return;
    }
    const model = cloneSkinned(source);
    model.traverse((o) => { if (light && o.isMesh && o.material.name === 'Watcher_Eye') addEyeshine(o, light); });
    this.add(model);
    this.mixer = new THREE.AnimationMixer(model);
    for (const clip of source.animations) {
      const action = this.mixer.clipAction(clip);
      if (ONE_SHOTS.has(clip.name)) {
        action.setLoop(THREE.LoopOnce, 1);
        action.clampWhenFinished = true;
      }
      this.actions.set(clip.name, action);
    }
    this.mixer.addEventListener('finished', ({ action }) => {
      const next = AFTER[action.getClip().name];
      if (next && action === this.current) this.play(next);
    });
    this.play('Idle', 0);
  }

  /** Cross-fades to clip `name`; fade 0 cuts. Returns its action (undefined for a stand-in). */
  play(name, fade = FADE) {
    const next = this.actions.get(name);
    if (!next || next === this.current) return next;
    if (fade <= 0) this.mixer.stopAllAction();
    next.reset().setEffectiveTimeScale(1).setEffectiveWeight(1).play();
    if (fade > 0 && this.current) this.current.crossFadeTo(next, fade, false);
    this.current = next;
    return next;
  }

  /** Appears already doing `state` (no fade), snapped to face (x, z) on its next update. */
  show(state, x, z) {
    this.visible = true;
    this.snap = true;
    this.gatherIn = 0;
    this.state = null;
    this.behave(state, x, z, 0);
  }

  /** What it does, toward (x, z): see BEHAVIOURS, plus 'hide'. Cheap to call every frame with a moving goal. */
  behave(state, x = this.goal.x, z = this.goal.z, fade = FADE) {
    this.goal.set(x, 0, z);
    if (state === 'hide') this.visible = false;
    if (state === this.state) return;
    this.state = state;
    this.stuck = false;
    this.stuckFor = this.travel = 0;
    this.best = Infinity;
    this.anchor.copy(this.position);
    this.last.copy(this.position);
    if (state !== 'hide') this.play(BEHAVIOURS[state], fade);
  }

  update(dt) {
    if (!this.visible) return;
    const base = SPEEDS[BEHAVIOURS[this.state]];
    const speed = base && base * this.speedScale;
    const p = this.position;
    const dx = this.goal.x - p.x;
    const dz = this.goal.z - p.z;
    const d = Math.hypot(dx, dz);
    if (speed && d <= ARRIVE) this.behave('idle');
    else if ((speed || this.state === 'watch') && d > ARRIVE) {
      const yaw = 2 * Math.atan2(this.quaternion.y, this.quaternion.w); // only ever turned about Y (lookAt included)
      const want = speed && this.colliders ? this.steer(dt, dx, dz, d) : Math.atan2(dx, dz);
      const error = wrap(want - yaw);
      const turn = this.snap ? error : error * (1 - Math.exp(-TURN_RATE * dt));
      this.rotation.set(0, yaw + turn, 0);
      if (speed) {
        // Slows while still turning, and the clip with it, so the feet don't skate sideways.
        const k = Math.max(0, Math.cos(error - turn));
        const step = Math.min(d, speed * k * dt);
        if (this.colliders) {
          // shortcut: feelers and push-out, no pathfinding; a deep dead end can still trap it (stuck tells the AI).
          p.x += Math.sin(want) * step;
          p.z += Math.cos(want) * step;
          resolveCollisions(p, RADIUS, this.near);
          this.track(dt, d);
        } else {
          p.x += (dx / d) * step;
          p.z += (dz / d) * step;
        }
        p.y = this.ground(p.x, p.z);
        if (this.current) this.current.timeScale = k * this.speedScale;
      }
    }
    this.snap = false;
    this.mixer?.update(dt);
  }

  /** The heading to walk: toward the goal, or the first one off it whose feeler is clear. */
  steer(dt, dx, dz, d) {
    if ((this.gatherIn -= dt) <= 0) {
      this.gatherIn = GATHER_EVERY;
      this.gatherNear();
    }
    const p = this.position;
    const goal = Math.atan2(dx, dz);
    const reach = Math.min(FEELER, d);
    if (!this.blocked(p.x, p.z, p.x + Math.sin(goal) * reach, p.z + Math.cos(goal) * reach)) return goal;
    for (let flip = 0; flip < 2; flip++) {
      const side = flip ? -this.side : this.side;
      for (const offset of STEER) {
        const h = goal + offset * side;
        if (this.blocked(p.x, p.z, p.x + Math.sin(h) * reach, p.z + Math.cos(h) * reach)) continue;
        this.side = side;
        return h;
      }
    }
    return goal; // boxed in: push-out and the stuck check take over
  }

  blocked(ax, az, bx, bz) {
    for (const c of this.near) if (segmentHit(c, ax, az, bx, bz, RADIUS * 0.9) >= 0) return true;
    return false;
  }

  gatherNear() {
    const p = this.position;
    let n = 0;
    for (const c of this.colliders) {
      const reach = NEAR + c.bound;
      if (Math.abs(c.x - p.x) < reach && Math.abs(c.z - p.z) < reach) this.near[n++] = c;
    }
    this.near.length = n;
  }

  track(dt, d) {
    const p = this.position;
    this.travel += Math.hypot(p.x - this.last.x, p.z - this.last.z);
    this.last.copy(p);
    if (d < this.best - 0.3) {
      this.best = d;
      this.travel = 0;
      this.stuck = false;
    } else if (this.travel > DETOUR) {
      this.stuck = true;
      this.best = d;
      this.travel = 0;
    }
    const mx = p.x - this.anchor.x;
    const mz = p.z - this.anchor.z;
    if (mx * mx + mz * mz > 0.09) {
      this.anchor.copy(p);
      this.stuckFor = 0;
    } else if ((this.stuckFor += dt) > STUCK_TIME) {
      this.stuck = true;
      this.stuckFor = 0;
      this.side = -this.side; // try round the other way
    }
  }

  /** Called by Game.dispose's scene traversal. */
  dispose() {
    if (!this.mixer) return;
    this.mixer.stopAllAction();
    this.mixer.uncacheRoot(this.mixer.getRoot());
    this.traverse((o) => o.skeleton?.dispose());
  }
}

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
