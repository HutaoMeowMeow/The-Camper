import * as THREE from 'three';
import { resolveCollisions, segmentHit } from './collision.js';
import { LAKE, WATER_Y } from './terrain.js';
import { AIM_HEIGHT } from './watcher.js';

/** Every tuning number for the Watcher's AI in one place. Metres, seconds, degrees (full cone). */
export const AI_CONFIG = {
  perceiveEvery: 0.1, // sight checks at 10 Hz; awareness integrates every frame
  eyeHeight: 2.5, // its eyes above its feet
  detectRange: 30, // to pick the player up...
  loseRange: 40, // ...and, once it has them, to keep them
  detectFov: 120,
  loseFov: 160,
  watchedFov: 74, // the player "looking at it": the same 0.8 dot the Chapter One sightings use
  terrainStep: 4, // ground samples along a sight line
  riseNear: 1.5, // seconds of clear sight for awareness 0 -> 1 up close...
  riseFar: 3, // ...and at the edge of detectRange
  loseTime: 4, // out of sight this long = lost; awareness holds until then
  forget: 8, // then awareness drains 1 -> 0 over this long
  notice: 0.2, // awareness to turn and look
  investigate: 0.5, // awareness to go and look where it last saw them (1 = detected)
  minStateTime: 0.8, // no state change sooner, so clips don't flicker
  arrive: 0.6,
  coverArrive: 0.1, // cover needs precision: a trunk is narrower than arrive
  resume: 1.5, // a held target must move this much further before it walks again
  stalkDistance: 15, // stalking holds this far back from where it last saw the player
  exposeTime: 2.5, // watched this long while watching or stalking: it slips into cover
  unfreezeDelay: 1, // it stays frozen this long after the player looks away
  hideRange: 8, // how far it goes for cover
  hideHold: 3, // unwatched this long in cover before it comes back out
  searchRadius: 4,
  searchLook: 3, // Search clip at each point
  searchTime: 60,
  pursueRange: 20,
  pursueMax: 90, // no endless chases (WATCHER_DESIGN.md §6)
  pursueRest: 30, // no new chase this soon after one
};

// What it may do in an encounter. Nothing here can catch the player: there is no capture yet.
export const POLICIES = {
  observe: { approach: false, stalk: false, pursue: false, hide: false, minDistance: Infinity }, // it stands and watches
  stalk: { approach: true, stalk: true, pursue: false, hide: true, minDistance: 12 },
  hunt: { approach: true, stalk: true, pursue: true, hide: true, minDistance: 2 },
};
// WATCHER_DESIGN.md §9: observation in Chapter One, hunts from Chapter Four. Unknown chapters get the safest policy.
export const CHAPTER_POLICY = { 1: 'observe', 2: 'stalk', 3: 'stalk', 4: 'hunt', 5: 'hunt', 6: 'hunt' };
export const policyFor = (chapter) => POLICIES[CHAPTER_POLICY[chapter]] ?? POLICIES.observe;

const RADIUS = 0.35; // its footprint, as in watcher.js
// Search points round the last known position, relative to the way the player was heading: ahead first, then the sides, then back.
const SEARCH_ANGLES = [0, Math.PI / 2, -Math.PI / 2, Math.PI];
const DEG = Math.PI / 180;
const WATER_R = LAKE.r + 2.5; // the lake's water disc (Forest.js); low ground elsewhere is dry
const inWater = (x, z, ground) => Math.hypot(x - LAKE.x, z - LAKE.z) < WATER_R && ground(x, z) < WATER_Y;

/**
 * The Watcher's brain: perception, awareness and a state machine that drives a Watcher through behave().
 * States: IDLE, WATCHING, INVESTIGATING, STALKING, SEARCHING, PURSUING, HIDING. Deterministic: no randomness,
 * the same frames give the same result. It only knows where the player is while it can see them.
 * Call update() every frame it is visible; it updates the Watcher too.
 */
export class WatcherAI {
  constructor(watcher, { colliders = [], ground = () => 0, policy = POLICIES.observe, config = AI_CONFIG } = {}) {
    Object.assign(this, { watcher, colliders, ground, policy, config });
    this.detectCos = Math.cos((config.detectFov / 2) * DEG);
    this.loseCos = Math.cos((config.loseFov / 2) * DEG);
    this.watchedCos = Math.cos((config.watchedFov / 2) * DEG);
    this.lastKnown = new THREE.Vector3(); // where it last saw the player (feet)
    this.heading = new THREE.Vector3(0, 0, 1); // which way they were going
    this.target = new THREE.Vector3(); // search point or cover
    this.origin = new THREE.Vector3(); // centre of the current search
    this.reset();
  }

  reset() {
    this.state = 'IDLE';
    this.time = 0; // in this state
    this.transitions = 0;
    this.awareness = 0;
    this.known = false;
    this.seen = this.watched = this.frozen = this.holding = this.arrived = false;
    this.inRange = this.inFov = this.clear = false;
    this.distance = Infinity;
    this.sinceSeen = this.sinceWatched = Infinity;
    this.exposed = 0;
    this.perceiveIn = 0;
    this.rest = 0;
    this.searchIndex = 0;
    this.looking = 0;
  }

  /** Switching to a stricter policy drops it straight out of anything that policy forbids. */
  setPolicy(policy) {
    this.policy = policy;
    if (!this.allowed(this.state)) this.go('WATCHING', true);
  }

  allowed(state) {
    const p = this.policy;
    if (state === 'STALKING') return p.stalk;
    if (state === 'PURSUING') return p.pursue;
    if (state === 'HIDING') return p.hide;
    if (state === 'INVESTIGATING' || state === 'SEARCHING') return p.approach;
    return true; // IDLE, WATCHING
  }

  /** The only way state changes: policy and minimum dwell checked, then exit and entry behaviour. */
  go(next, force = false) {
    if (next === this.state || !this.allowed(next) || (!force && this.time < this.config.minStateTime)) return false;
    if (this.state === 'PURSUING') this.rest = this.config.pursueRest;
    this.state = next;
    this.time = this.exposed = 0;
    this.holding = this.arrived = false;
    this.transitions++;
    if (next === 'IDLE') this.awareness = 0; // it has given up
    else if (next === 'SEARCHING') {
      this.searchIndex = this.looking = 0;
      this.origin.copy(this.lastKnown);
      this.searchPoint();
    } else if (next === 'HIDING') this.findCover();
    return true;
  }

  /** `eye`: the camera position; `forward`: its unit view direction. No allocations. */
  update(dt, eye, forward) {
    const c = this.config;
    this.time += dt;
    this.rest = Math.max(0, this.rest - dt);
    if ((this.perceiveIn -= dt) <= 0) {
      this.perceiveIn = c.perceiveEvery;
      this.perceive(eye, forward);
    }
    if (this.seen) {
      this.sinceSeen = 0;
      const edge = Math.min(1, this.distance / c.detectRange);
      this.awareness = Math.min(1, this.awareness + dt / (c.riseNear + (c.riseFar - c.riseNear) * edge));
    } else {
      this.sinceSeen += dt;
      if (this.sinceSeen > c.loseTime) this.awareness = Math.max(0, this.awareness - dt / c.forget);
    }
    if (this.watched) {
      this.sinceWatched = 0;
      this.exposed += dt;
    } else this.sinceWatched += dt;
    this.frozen = this.sinceWatched < c.unfreezeDelay;
    this.think();
    this.act(dt);
    this.watcher.update(dt);
  }

  perceive(eye, forward) {
    const c = this.config;
    const f = this.watcher.position;
    const q = this.watcher.quaternion;
    const dx = eye.x - f.x;
    const dz = eye.z - f.z;
    const d = Math.hypot(dx, dz);
    // Separate thresholds: once it has the player it keeps them further out and wider round.
    const keep = this.seen || this.state === 'STALKING' || this.state === 'PURSUING';
    this.distance = d;
    this.inRange = d <= (keep ? c.loseRange : c.detectRange);
    const yaw = 2 * Math.atan2(q.y, q.w);
    this.inFov = d < 0.01 || (Math.sin(yaw) * dx + Math.cos(yaw) * dz) / d >= (keep ? this.loseCos : this.detectCos);
    const ax = f.x - eye.x;
    const ay = f.y + AIM_HEIGHT - eye.y;
    const az = f.z - eye.z;
    const looking = d <= c.loseRange && (forward.x * ax + forward.y * ay + forward.z * az) / Math.hypot(ax, ay, az) > this.watchedCos;
    // One sight line serves both ways: its eyes to the player's.
    this.clear = (this.inRange || looking) && this.lineOfSight(f.x, f.y + c.eyeHeight, f.z, eye.x, eye.y, eye.z);
    this.seen = this.inRange && this.inFov && this.clear;
    this.watched = looking && this.clear;
    if (!this.seen) return;
    const mx = eye.x - this.lastKnown.x;
    const mz = eye.z - this.lastKnown.z;
    if (this.known && mx * mx + mz * mz > 0.01) this.heading.set(mx, 0, mz).normalize();
    else if (!this.known && d > 0.01) this.heading.set(dx, 0, dz).normalize();
    this.lastKnown.set(eye.x, this.ground(eye.x, eye.z), eye.z);
    this.known = true;
  }

  /**
   * Terrain and colliders between two points. Colliders block at full height unless they carry `h`
   * (height above ground: rocks, fallen logs, the lake), which the line must pass over.
   * shortcut: walks every collider with a box reject (10 Hz); add a grid if the collider count grows a lot.
   */
  lineOfSight(ax, ay, az, bx, by, bz) {
    const n = Math.ceil(Math.hypot(bx - ax, bz - az) / this.config.terrainStep);
    for (let i = 1; i < n; i++) {
      const t = i / n;
      if (this.ground(ax + (bx - ax) * t, az + (bz - az) * t) > ay + (by - ay) * t) return false;
    }
    const minX = Math.min(ax, bx);
    const maxX = Math.max(ax, bx);
    const minZ = Math.min(az, bz);
    const maxZ = Math.max(az, bz);
    for (const c of this.colliders) {
      if (c.x + c.bound < minX || c.x - c.bound > maxX || c.z + c.bound < minZ || c.z - c.bound > maxZ) continue;
      const t = segmentHit(c, ax, az, bx, bz);
      if (t < 0) continue;
      if (c.h === undefined) return false;
      if (ay + (by - ay) * t < this.ground(ax + (bx - ax) * t, az + (bz - az) * t) + c.h) return false;
    }
    return true;
  }

  /** Transitions. Each state lists what it leaves for; go() enforces policy and dwell. */
  think() {
    const c = this.config;
    const a = this.awareness;
    const w = this.watcher;
    const lost = this.sinceSeen > c.loseTime;
    const exposed = this.exposed > c.exposeTime;
    switch (this.state) {
      case 'IDLE':
        if (a >= c.notice) this.go('WATCHING');
        break;
      case 'WATCHING':
        if (exposed && this.go('HIDING')) break;
        if (a >= 1 && this.engage()) break;
        if (lost && a >= c.investigate) this.go('INVESTIGATING');
        else if (a <= 0) this.go('IDLE');
        break;
      case 'INVESTIGATING':
        if (this.seen && a >= 1 && this.engage()) break;
        if (this.arrived || w.stuck) this.go('SEARCHING');
        break;
      case 'SEARCHING':
        if (this.seen && a >= 1 && this.engage()) break;
        if (this.searchIndex >= SEARCH_ANGLES.length || this.time > c.searchTime) this.go('IDLE');
        break;
      case 'STALKING':
        if (exposed && this.go('HIDING')) break;
        if (lost) this.go('INVESTIGATING');
        else if (this.seen && a >= 1) this.engage(); // may escalate to a chase
        break;
      case 'PURSUING':
        if (lost) this.go('INVESTIGATING');
        else if (this.time > c.pursueMax) this.go('SEARCHING');
        break;
      case 'HIDING':
        if ((this.arrived || w.stuck) && this.sinceWatched > c.hideHold) this.go(a >= 1 ? 'STALKING' : 'WATCHING');
        break;
    }
  }

  /** Detected: chase if the policy allows and it is close and rested, otherwise stalk. */
  engage() {
    return (this.rest <= 0 && this.distance < this.config.pursueRange && this.go('PURSUING')) || this.go('STALKING');
  }

  /** What the current state does this frame, through the Watcher's behaviours. */
  act(dt) {
    const w = this.watcher;
    const k = this.lastKnown;
    const p = this.policy;
    switch (this.state) {
      case 'IDLE':
        w.behave('idle');
        break;
      case 'WATCHING':
        if (this.known) w.behave('watch', k.x, k.z);
        else w.behave('idle');
        break;
      case 'INVESTIGATING':
        if ((this.arrived = this.move('stalk', k.x, k.z, p.minDistance))) w.behave('watch', k.x, k.z);
        break;
      case 'STALKING':
        // It is never seen moving toward the player while being watched.
        if (this.frozen || this.move('stalk', k.x, k.z, Math.max(p.minDistance, this.config.stalkDistance))) w.behave('watch', k.x, k.z);
        break;
      case 'PURSUING':
        if (this.move('run', k.x, k.z, p.minDistance)) w.behave('watch', k.x, k.z);
        break;
      case 'HIDING':
        if ((this.arrived = this.move('stalk', this.target.x, this.target.z, 0, this.config.coverArrive))) w.behave('watch', k.x, k.z); // peers out
        break;
      case 'SEARCHING':
        if (this.looking > 0) {
          w.behave('search');
          if ((this.looking -= dt) <= 0) {
            this.searchIndex++;
            this.searchPoint();
          }
        } else if (this.move('walk', this.target.x, this.target.z, 0) || w.stuck) this.looking = this.config.searchLook;
        break;
    }
  }

  /** Heads for (x, z) and stops `stopAt` short; true while it is there. Moves again only once the target is `resume` further. */
  move(gait, x, z, stopAt, arrive = this.config.arrive) {
    const w = this.watcher;
    const c = this.config;
    const d = Math.hypot(x - w.position.x, z - w.position.z);
    const stop = Math.max(stopAt, arrive);
    if (d <= stop || (this.holding && d <= stop + c.resume)) return (this.holding = true);
    this.holding = false;
    w.behave(inWater(w.position.x, w.position.z, this.ground) ? 'wade' : gait, x, z);
    return false;
  }

  searchPoint() {
    this.holding = false;
    if (this.searchIndex >= SEARCH_ANGLES.length) return;
    const a = SEARCH_ANGLES[this.searchIndex];
    const h = this.heading;
    const r = this.config.searchRadius;
    const cos = Math.cos(a);
    const sin = Math.sin(a);
    this.target.set(this.origin.x + (h.x * cos + h.z * sin) * r, 0, this.origin.z + (h.z * cos - h.x * sin) * r);
    resolveCollisions(this.target, RADIUS + 0.2, this.colliders);
  }

  /** The nearest trunk within hideRange, the far side of it from where the player was; else straight back away. */
  findCover() {
    const c = this.config;
    const f = this.watcher.position;
    const k = this.lastKnown;
    let best = Infinity;
    for (const o of this.colliders) {
      if (o.r === undefined || o.h !== undefined || o.r > 1) continue; // trunks only
      const ox = o.x - k.x;
      const oz = o.z - k.z;
      const od = Math.hypot(ox, oz);
      if (od < this.policy.minDistance || Math.abs(o.x - f.x) > c.hideRange + 1 || Math.abs(o.z - f.z) > c.hideRange + 1) continue;
      const s = (o.r + RADIUS + 0.3) / od;
      const x = o.x + ox * s;
      const z = o.z + oz * s;
      const d = Math.hypot(x - f.x, z - f.z);
      if (d < best && d <= c.hideRange) {
        best = d;
        this.target.set(x, 0, z);
      }
    }
    if (best === Infinity) {
      const ax = f.x - k.x;
      const az = f.z - k.z;
      const ad = Math.hypot(ax, az) || 1;
      this.target.set(f.x + (ax / ad) * c.hideRange, 0, f.z + (az / ad) * c.hideRange);
    }
    resolveCollisions(this.target, RADIUS, this.colliders);
  }
}
