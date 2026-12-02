import * as THREE from 'three';

const CRAWL_TIME = 1.1; // s to get under, or back out
const STAND_EYE = 1.65; // as PlayerController
const LOW_EYE = 0.17; // lying flat
const LOOK_SENSITIVITY = 0.0022; // as PlayerController
const MAX_MOUSE_DELTA = 300;
const FACING = 0.5; // looking roughly at it
const HEADROOM = 0.1; // camera stays this far below the underside, clear of the near plane

/**
 * Places to crawl under. x, z, ry: the prop's frame in props.js. r: prompt reach from its centre.
 * eye: [local x, local z] for the camera, inside the prop's collider so no sight line reaches it.
 * ceiling: the underside's height above the frame's ground. look: yaw (rad) relative to local -Z; turn: how far you can look round.
 */
export const HIDING_SPOTS = [
  { id: 'boat', x: -31, z: -12, ry: 0.6, r: 2.8, enter: 'Hide under the boat', leave: 'Crawl out', eye: [0, -0.9], ceiling: 0.3, look: 0, turn: 0.9 },
  // The collapsed tent at the old camp: only offered during the chapter four hunt (`off` is cleared by ChapterFour).
  { id: 'tent', x: -58.5, z: 60.5, ry: 2.4, r: 3, enter: 'Crawl under the fallen tent', leave: 'Crawl out', eye: [0, 0], ceiling: 0.3, look: 0, turn: 0.9, off: true },
];

const smooth = (a, b, v) => THREE.MathUtils.smoothstep(v, a, b);
const wrap = (a) => Math.atan2(Math.sin(a), Math.cos(a));

/**
 * The player's hiding state. The body never moves: only the camera crawls under and back out, so there is no teleport.
 * While active, Game skips PlayerController.update and this drives the camera instead.
 */
export class Hiding {
  constructor(camera, player, flashlight, ui, ground, spots = HIDING_SPOTS) {
    Object.assign(this, { camera, player, flashlight, ui, ground });
    this.spots = spots.map((s) => {
      const c = Math.cos(s.ry);
      const sn = Math.sin(s.ry);
      const [lx, lz] = s.eye;
      const x = s.x + lx * c + lz * sn;
      const z = s.z - lx * sn + lz * c;
      const y = Math.min(ground(x, z) + LOW_EYE, ground(s.x, s.z) + s.ceiling - HEADROOM);
      return { ...s, cam: new THREE.Vector3(x, y, z), yaw: s.ry + s.look };
    });
    this.stand = new THREE.Vector3();
    const signal = (this.abort = new AbortController()).signal;
    document.addEventListener('mousemove', (e) => this.onMouseMove(e), { signal });
    this.reset();
  }

  /** Nothing hidden, nothing moving. Leaves the camera and flashlight to whoever resets the player. */
  reset() {
    this.phase = null; // null | 'enter' | 'hidden' | 'leave'
    this.spot = this.near = null;
    this.t = this.lookYaw = this.lookPitch = 0;
    this.lightWasOn = false;
  }

  /** Anything under way: Game skips the player's own movement. */
  get active() {
    return this.phase !== null;
  }

  /** All the way under. */
  get hidden() {
    return this.phase === 'hidden';
  }

  /** The prompt for this frame ('' for none). `eye`, `forward`: the camera's position and unit view direction. */
  prompt(eye, forward) {
    this.near = null;
    if (this.phase === 'hidden') return this.spot.leave;
    if (this.phase) return '';
    for (const s of this.spots) {
      if (s.off) continue;
      const dx = s.x - eye.x;
      const dz = s.z - eye.z;
      const d = Math.hypot(dx, dz);
      if (d < s.r && (forward.x * dx + forward.z * dz) / (d * Math.hypot(forward.x, forward.z) || 1) > FACING) {
        this.near = s;
        return s.enter;
      }
    }
    return '';
  }

  /** E: crawl under the spot in front, or back out. Returns true if it did either. */
  interact() {
    if (this.phase === 'hidden') {
      this.phase = 'leave';
      this.t = 0;
      const p = this.player.position;
      this.stand.set(p.x, p.y + STAND_EYE, p.z);
      return true;
    }
    if (this.phase || !this.near) return false;
    this.spot = this.near;
    this.phase = 'enter';
    this.t = this.lookYaw = this.lookPitch = 0;
    this.stand.copy(this.camera.position);
    this.fromYaw = this.player.yaw;
    this.fromPitch = this.player.pitch;
    this.player.setEnabled(false);
    this.player.crouch = 0; // comes back out standing
    this.lightWasOn = this.flashlight.on;
    this.ui.setFlashlight(this.flashlight.set(false)); // a lit torch under a boat
    return true;
  }

  onMouseMove(e) {
    if (this.phase !== 'hidden' || !document.pointerLockElement) return;
    if (Math.abs(e.movementX) > MAX_MOUSE_DELTA || Math.abs(e.movementY) > MAX_MOUSE_DELTA) return;
    const look = LOOK_SENSITIVITY * this.player.sensitivity;
    const turn = this.spot.turn;
    this.lookYaw = THREE.MathUtils.clamp(this.lookYaw - e.movementX * look, -turn, turn);
    this.lookPitch = THREE.MathUtils.clamp(this.lookPitch - e.movementY * look * (this.player.invertY ? -1 : 1), -0.12, 0.2);
  }

  /** Drives the camera while active. Returns true on the frame the player is fully under. */
  update(dt) {
    if (!this.phase) return false;
    const s = this.spot;
    const yaw = s.yaw + this.lookYaw;
    if (this.phase === 'hidden') {
      this.camera.position.copy(s.cam);
      this.camera.rotation.set(this.lookPitch, yaw, 0);
      return false;
    }
    this.t = Math.min(1, this.t + dt / CRAWL_TIME);
    const entering = this.phase === 'enter';
    const k = entering ? this.t : 1 - this.t; // 0 standing, 1 under
    // Down first, then in under the edge: the camera never passes through the hull.
    const down = smooth(0, 0.55, k);
    const inward = smooth(0.4, 1, k);
    const x = this.stand.x + (s.cam.x - this.stand.x) * inward;
    const z = this.stand.z + (s.cam.z - this.stand.z) * inward;
    const g = this.ground(x, z);
    const y = this.stand.y + (g + LOW_EYE - this.stand.y) * down;
    this.camera.position.set(x, y + (s.cam.y - y) * inward, z);
    // Turns to look out from under it on the way in; on the way out, keeps the last look direction.
    const turn = smooth(0, 1, this.t);
    if (entering) this.camera.rotation.set(this.fromPitch * (1 - turn), this.fromYaw + wrap(yaw - this.fromYaw) * turn, 0);
    else this.camera.rotation.set(this.lookPitch * (1 - turn), yaw, 0);
    if (this.t < 1) return false;
    if (entering) {
      this.phase = 'hidden';
      return true;
    }
    // Out: the player stands where they knelt, facing the way they last looked from under it.
    this.player.yaw = yaw;
    this.player.pitch = 0;
    this.player.setEnabled(true);
    this.flashlight.lastYaw = yaw; // no beam swing from the yaw the body kept while under
    this.flashlight.lastPitch = 0;
    if (this.lightWasOn) this.ui.setFlashlight(this.flashlight.set(true));
    this.phase = null;
    this.spot = null;
    return false;
  }

  dispose() {
    this.abort.abort();
  }
}
