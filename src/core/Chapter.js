import * as THREE from 'three';
import { ObjectiveManager } from './objectives.js';
import { OBJECTIVES, POINTS } from './chapterOne.js';
import { segmentCrossesBox } from '../world/collision.js';
import { AIM_HEIGHT } from '../world/watcher.js';

const EXAMINE_FACING = 0.9; // within ~25 degrees of the crosshair
const SPOT_FACING = 0.7;
// "Something feels wrong": a couple of seconds in, the fire sinks to embers with no wind to explain it.
const FIRE = { delay: 2, fade: 4, low: 0.3 };
// Once the phone is found, something stands on the lake path. It goes once seen, when approached, or after a while.
const WATCHER = { at: [-20, -24], linger: 20, near: 9 };

// Thin, long boxes (walls, fallen trunks) block examining; bulky low things (a flattened tent) and the thing's own collider don't.
const blockersFor = (p, colliders) => colliders.filter((c) => {
  const d = Math.hypot(c.x - p.x, c.z - p.z);
  return c.r === undefined && Math.min(c.hx, c.hz) < 0.4 && Math.max(c.hx, c.hz) > 1.2 && d < p.r + c.bound && d > c.bound + 0.5;
});

/** Chapter one at runtime: notices what the player reaches, sees and examines, feeds the objectives, runs their scripted moments. */
export class Chapter {
  /** `figure` is the Watcher that stands on the lake path. */
  constructor(scene, groundHeight, colliders, forest, ui, figure) {
    this.forest = forest;
    this.ui = ui;
    this.objectives = new ObjectiveManager(OBJECTIVES);
    this.points = POINTS.map((p) => ({ ...p, height: groundHeight(p.x, p.z) + (p.y ?? 0), blockers: p.kind === 'examine' ? blockersFor(p, colliders) : null }));
    this.byId = new Map(this.points.map((p) => [p.id, p]));

    const [x, z] = WATCHER.at;
    this.figure = figure;
    this.figure.position.set(x, groundHeight(x, z), z);
    scene.add(this.figure);

    this.forward = new THREE.Vector3();
    this.to = new THREE.Vector3();
    this.reset();
  }

  reset() {
    this.objectives.reset();
    this.forest.fireLevel = 1;
    this.fireTime = -1;
    this.figure.visible = false;
    this.focus = null;
    this.ui.resetHud();
  }

  /** New walk from the road: only "Find your way to the campsite" is active. */
  start() {
    this.reset();
    this.objectives.evaluate();
    this.objectives.takeEvents();
    this.ui.setTracker(this.objectives.current());
  }

  mark(flag) {
    if (!this.objectives.mark(flag)) return;
    for (const { type, objective } of this.objectives.takeEvents()) {
      if (type === 'completed') this.ui.notify('Objective completed', objective.title);
      else if (objective.optional) this.ui.notify('Optional objective', objective.title);
      if (type === 'activated' && objective.event === 'fireDies') this.fireTime = 0;
      if (type === 'activated' && objective.event === 'watcher') this.showWatcher();
    }
    this.ui.setTracker(this.objectives.current());
  }

  update(dt, camera) {
    const eye = camera.position;
    camera.getWorldDirection(this.forward);
    let focus = null;
    let best = EXAMINE_FACING;
    for (const p of this.points) {
      const dx = p.x - eye.x;
      const dz = p.z - eye.z;
      if (dx * dx + dz * dz > p.r * p.r) continue;
      if (p.kind === 'zone') {
        this.mark(p.id);
        continue;
      }
      const facing = this.forward.dot(this.to.set(dx, p.height - eye.y, dz).normalize());
      if (p.kind === 'spot') {
        if (facing > SPOT_FACING && !this.objectives.has(p.id)) {
          this.ui.setCaption(p.text);
          this.mark(p.id);
        }
      } else if (facing > best && !p.blockers.some((c) => segmentCrossesBox(c, eye.x, eye.z, p.x, p.z))) {
        best = facing;
        focus = p;
      }
    }
    if (focus !== this.focus) {
      this.focus = focus;
      this.ui.setPrompt(focus ? `Examine ${focus.label}` : '');
    }
    this.updateEvents(dt, eye);
  }

  /** E: read what the focused thing shows, and record it. */
  interact() {
    if (!this.focus) return;
    this.ui.setCaption(this.focus.text);
    this.mark(this.focus.id);
  }

  showWatcher() {
    this.watchTime = this.seen = 0;
    this.figure.show('watch'); // faces the player on its first update
  }

  updateEvents(dt, eye) {
    if (this.fireTime >= 0 && this.fireTime < FIRE.delay + FIRE.fade) {
      this.fireTime += dt;
      const k = THREE.MathUtils.smoothstep(this.fireTime, FIRE.delay, FIRE.delay + FIRE.fade);
      this.forest.fireLevel = 1 - (1 - FIRE.low) * k;
    }
    if (this.figure.visible) {
      this.watchTime += dt;
      const f = this.figure.position;
      this.figure.behave('watch', eye.x, eye.z);
      const inView = this.forward.dot(this.to.set(f.x - eye.x, f.y + AIM_HEIGHT - eye.y, f.z - eye.z).normalize()) > 0.8;
      if (inView) this.seen += dt;
      if ((this.seen > 1 && !inView) || Math.hypot(f.x - eye.x, f.z - eye.z) < WATCHER.near || this.watchTime > WATCHER.linger) this.figure.behave('hide');
    }
    this.figure.update(dt);
  }

  /** Objectives plus what has been found, in the order it was found. */
  journal() {
    const found = [...this.objectives.flags].map((id) => this.byId.get(id)).filter((p) => p?.title);
    return { ...this.objectives.journal(), discoveries: found.map(({ title, text }) => ({ title, text })) };
  }
}
