import * as THREE from 'three';

const ON_INTENSITY = 13;
// Sub-physical decay (2 is physical) keeps a wall at arm's length from washing out to white while the far corridor stays lit.
const DECAY = 1.2;
const AIM_DISTANCE = 6;
const SWAY_SCALE = 0.06;
const MAX_SWAY = 0.5;

/** Camera-mounted spotlight. No shadows: one unshadowed spotlight is cheap on any GPU. */
export class Flashlight {
  constructor(camera) {
    this.light = new THREE.SpotLight(0xfff1dc, ON_INTENSITY, 32, 0.44, 0.55, DECAY);
    // Held low and to the right; set back behind the eye so 1/d² can't blow out to white against a wall.
    this.light.position.set(0.18, -0.16, 0.45);
    this.light.target.position.set(0, 0, -AIM_DISTANCE);
    camera.add(this.light, this.light.target);

    this.on = true;
    this.swayX = 0;
    this.swayY = 0;
    this.lastYaw = 0;
    this.lastPitch = 0;
  }

  /** Toggling intensity (not visibility) keeps the light count constant, so no shader recompiles. */
  set(on) {
    this.on = on;
    this.light.intensity = on ? ON_INTENSITY : 0;
    return on;
  }

  toggle() {
    return this.set(!this.on);
  }

  /** New session: light on, no leftover sway from the previous one. */
  reset(yaw = 0) {
    this.set(true);
    this.swayX = this.swayY = this.lastPitch = 0;
    this.lastYaw = yaw; // the player's start yaw, so the first frame doesn't read as a fast turn
  }

  /** The beam trails slightly behind fast turns, then settles. */
  update(dt, yaw, pitch) {
    const clamp = (v) => Math.max(-MAX_SWAY, Math.min(MAX_SWAY, v));
    const targetX = clamp(((yaw - this.lastYaw) / dt) * SWAY_SCALE);
    const targetY = clamp((-(pitch - this.lastPitch) / dt) * SWAY_SCALE);
    const k = 1 - Math.exp(-10 * dt);
    this.swayX += (targetX - this.swayX) * k;
    this.swayY += (targetY - this.swayY) * k;
    this.lastYaw = yaw;
    this.lastPitch = pitch;
    this.light.target.position.set(this.swayX, this.swayY, -AIM_DISTANCE);
  }
}
