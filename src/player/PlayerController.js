import { resolveCollisions } from '../world/collision.js';

const WALK_SPEED = 2.6;
const SPRINT_SPEED = 4.6;
const CROUCH_SPEED = 1.3;
const EYE_HEIGHT = 1.65;
const CROUCH_EYE_HEIGHT = 1.0;
const RADIUS = 0.3;
const GRAVITY = 9.81;
const JUMP_SPEED = 3.5; // about 0.6 m: over a log, not onto a roof
// Walking downhill or off a porch step keeps the player glued to the ground instead of hopping.
const STEP_DOWN = 0.3;
const LOOK_SENSITIVITY = 0.0022;
const MAX_PITCH = 1.45;
// Some browsers report a huge spike right after pointer lock engages.
const MAX_MOUSE_DELTA = 300;
const SPRINT_FOV_BOOST = 5;

const damp = (current, target, rate, dt) => current + (target - current) * (1 - Math.exp(-rate * dt));

/** First-person movement, mouse look, collision and camera motion. */
export class PlayerController {
  constructor(camera, colliders, spawn, groundHeight = () => 0) {
    this.camera = camera;
    this.colliders = colliders;
    this.groundHeight = groundHeight;
    this.position = spawn.clone();
    this.velocity = spawn.clone().set(0, 0, 0);
    this.yaw = 0;
    this.pitch = 0;
    this.crouch = 0;
    this.bobPhase = 0;
    this.bobAmount = 0;
    this.time = 0;
    this.onGround = true;
    this.jumpQueued = false;
    this.enabled = false;
    this.keys = new Set();
    this.sensitivity = 1; // settings multiplier on LOOK_SENSITIVITY
    this.invertY = false;
    this.baseFov = camera.fov;

    camera.rotation.order = 'YXZ';

    const signal = (this.abort = new AbortController()).signal;
    document.addEventListener('keydown', (e) => {
      this.keys.add(e.code);
      // One press, one jump: held Space and a Space that skipped the cinematic or closed a menu can't count.
      if (e.code === 'Space' && this.enabled && !e.repeat) this.jumpQueued = true;
    }, { signal });
    document.addEventListener('keyup', (e) => this.keys.delete(e.code), { signal });
    window.addEventListener('blur', () => this.keys.clear(), { signal });
    document.addEventListener('mousemove', (e) => this.onMouseMove(e), { signal });

    this.syncCamera(0, 0);
  }

  setEnabled(enabled) {
    this.enabled = enabled;
    this.jumpQueued = false;
    this.keys.clear(); // avoid keys "stuck" down across pause/resume
  }

  /** New session: back at the spawn point, standing still, facing the start direction. */
  reset(spawn, yaw = 0) {
    this.position.copy(spawn);
    this.velocity.set(0, 0, 0);
    this.pitch = this.crouch = this.bobPhase = this.bobAmount = this.time = 0;
    this.yaw = yaw;
    this.onGround = true;
    this.jumpQueued = false;
    this.camera.fov = this.baseFov;
    this.camera.updateProjectionMatrix();
    this.syncCamera(0, 0);
  }

  onMouseMove(e) {
    if (!this.enabled) return;
    if (Math.abs(e.movementX) > MAX_MOUSE_DELTA || Math.abs(e.movementY) > MAX_MOUSE_DELTA) return;
    const look = LOOK_SENSITIVITY * this.sensitivity;
    this.yaw -= e.movementX * look;
    this.pitch = Math.max(-MAX_PITCH, Math.min(MAX_PITCH, this.pitch - e.movementY * look * (this.invertY ? -1 : 1)));
  }

  update(dt) {
    const k = this.keys;
    const forward = (k.has('KeyW') ? 1 : 0) - (k.has('KeyS') ? 1 : 0);
    const strafe = (k.has('KeyD') ? 1 : 0) - (k.has('KeyA') ? 1 : 0);
    const crouching = k.has('ControlLeft') || k.has('ControlRight') || k.has('KeyC');
    const sprinting = !crouching && forward > 0 && (k.has('ShiftLeft') || k.has('ShiftRight'));
    const speed = crouching ? CROUCH_SPEED : sprinting ? SPRINT_SPEED : WALK_SPEED;

    // Camera looks down -Z at yaw 0.
    const sin = Math.sin(this.yaw);
    const cos = Math.cos(this.yaw);
    let wishX = -sin * forward + cos * strafe;
    let wishZ = -cos * forward - sin * strafe;
    const wishLength = Math.hypot(wishX, wishZ);
    if (wishLength > 0) {
      wishX = (wishX / wishLength) * speed;
      wishZ = (wishZ / wishLength) * speed;
    }

    // Short acceleration / deceleration so movement has a little weight.
    const accel = wishLength > 0 ? 10 : 8;
    this.velocity.x = damp(this.velocity.x, wishX, accel, dt);
    this.velocity.z = damp(this.velocity.z, wishZ, accel, dt);
    if (this.jumpQueued && this.onGround) this.velocity.y = JUMP_SPEED;
    this.jumpQueued = false;
    this.velocity.y -= GRAVITY * dt;

    const prevX = this.position.x;
    const prevZ = this.position.z;
    this.position.addScaledVector(this.velocity, dt);

    // Two passes settle corners where two colliders overlap.
    resolveCollisions(this.position, RADIUS, this.colliders);
    resolveCollisions(this.position, RADIUS, this.colliders);

    const ground = this.groundHeight(this.position.x, this.position.z);
    this.onGround = this.position.y <= ground || (this.onGround && this.velocity.y <= 0 && this.position.y - ground < STEP_DOWN);
    if (this.onGround) {
      this.position.y = ground;
      this.velocity.y = 0;
    }

    // Keep only the velocity that survived collision, so walking into a wall doesn't bob the camera.
    this.velocity.x = (this.position.x - prevX) / dt;
    this.velocity.z = (this.position.z - prevZ) / dt;
    const groundSpeed = Math.hypot(this.velocity.x, this.velocity.z);

    this.crouch = damp(this.crouch, crouching ? 1 : 0, 10, dt);
    this.time += dt;
    this.syncCamera(this.onGround ? groundSpeed : 0, dt);

    const targetFov = this.baseFov + (sprinting && groundSpeed > WALK_SPEED ? SPRINT_FOV_BOOST : 0);
    if (Math.abs(this.camera.fov - targetFov) > 0.01) {
      this.camera.fov = damp(this.camera.fov, targetFov, 6, dt);
      this.camera.updateProjectionMatrix();
    }
  }

  /** Place the camera at eye height with subtle head bob and breathing. */
  syncCamera(groundSpeed, dt) {
    this.bobAmount = damp(this.bobAmount, Math.min(groundSpeed / SPRINT_SPEED, 1), 6, dt);
    this.bobPhase += dt * groundSpeed * 2.2;

    const bobY = Math.sin(this.bobPhase * 2) * 0.03 * this.bobAmount;
    const bobX = Math.cos(this.bobPhase) * 0.02 * this.bobAmount;
    const breathe = Math.sin(this.time * 1.6) * 0.006;
    const eye = EYE_HEIGHT + (CROUCH_EYE_HEIGHT - EYE_HEIGHT) * this.crouch;

    const sin = Math.sin(this.yaw);
    const cos = Math.cos(this.yaw);
    this.camera.position.set(
      this.position.x + cos * bobX,
      this.position.y + eye + bobY + breathe,
      this.position.z - sin * bobX,
    );
    this.camera.rotation.set(this.pitch, this.yaw, -bobX * 0.6);
  }

  dispose() {
    this.abort.abort();
  }
}
