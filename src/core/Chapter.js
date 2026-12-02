import * as THREE from 'three';
import { ObjectiveManager, ACTIVE } from './objectives.js';
import { OBJECTIVES, POINTS } from './chapterOne.js';
import { C2_OBJECTIVES, C2_POINTS, ChapterTwo } from './chapterTwo.js';
import { C3_OBJECTIVES, C3_POINTS, C3_EVENTS, ChapterThree } from './chapterThree.js';
import { C4_OBJECTIVES, C4_POINTS, C4_EVENTS, ChapterFour } from './chapterFour.js';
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

/** Chapters one and two at runtime: notices what the player reaches, sees and examines, feeds the objectives, runs their scripted moments. */
export class Chapter {
  /** `figure` is the Watcher: on the lake path in chapter one, the encounter in chapter two. `hiding`: the player's Hiding. */
  constructor(scene, groundHeight, colliders, forest, ui, figure, hiding) {
    this.forest = forest;
    this.ui = ui;
    this.hiding = hiding;
    this.ground = groundHeight;
    this.objectives = new ObjectiveManager([...OBJECTIVES, ...C2_OBJECTIVES, ...C3_OBJECTIVES, ...C4_OBJECTIVES]);
    // Chapter two's first: where both have something at the same spot (phone, camera), the live one wins the prompt.
    this.points = [...C4_POINTS, ...C3_POINTS, ...C2_POINTS, ...POINTS].map((p) => ({ ...p, height: groundHeight(p.x, p.z) + (p.y ?? 0), blockers: p.kind === 'examine' ? blockersFor(p, colliders) : null }));
    this.byId = new Map(this.points.map((p) => [p.id, p]));

    this.figure = figure;
    scene.add(this.figure);
    this.two = new ChapterTwo({ scene, ground: groundHeight, colliders, forest, ui, figure, hiding, objectives: this.objectives, mark: (flag) => this.mark(flag) });
    this.three = new ChapterThree({ scene, ground: groundHeight, colliders, ui, objectives: this.objectives, mark: (flag) => this.mark(flag), points: this.byId });
    this.four = new ChapterFour({ scene, ground: groundHeight, colliders, forest, ui, figure, hiding, objectives: this.objectives, mark: (flag) => this.mark(flag) });
    this.openView = () => {}; // Game sets this: pauses and shows a menu view (phone, footage)

    this.forward = new THREE.Vector3();
    this.to = new THREE.Vector3();
    this.reset();
  }

  reset() {
    this.objectives.reset();
    this.forest.fireLevel = 1;
    this.fireTime = -1;
    this.figure.visible = false;
    this.watching = false;
    this.focus = this.viewing = null;
    this.promptText = '';
    this.two.reset();
    this.three.reset();
    this.four.reset();
    this.hiding.reset();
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
      if (type !== 'activated' || !objective.event) continue;
      if (objective.event === 'fireDies') this.fireTime = 0;
      else if (objective.event === 'watcher') this.showWatcher();
      else {
        if (objective.event === 'encounter') this.watching = false; // chapter two's AI takes the figure from here
        (C4_EVENTS.has(objective.event) ? this.four : C3_EVENTS.has(objective.event) ? this.three : this.two).event(objective.event);
      }
    }
    this.ui.setTracker(this.objectives.current());
  }

  update(dt, camera) {
    const eye = camera.position;
    camera.getWorldDirection(this.forward);
    let focus = null;
    let prompt;
    if (this.hiding.active) prompt = this.hiding.prompt(eye, this.forward);
    else {
      let best = EXAMINE_FACING;
      for (const p of this.points) {
        if (p.when && this.objectives.state(p.when) !== ACTIVE) continue;
        if (p.after && !this.objectives.has(p.after)) continue;
        const dx = p.x - eye.x;
        const dz = p.z - eye.z;
        if (dx * dx + dz * dz > p.r * p.r) continue;
        if (p.kind === 'zone') {
          if (p.text && !this.objectives.has(p.id)) this.ui.setCaption(p.text);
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
      prompt = focus ? `${focus.verb ?? 'Examine'} ${focus.label}` : this.hiding.prompt(eye, this.forward);
    }
    this.focus = focus;
    if (prompt !== this.promptText) {
      this.promptText = prompt;
      this.ui.setPrompt(prompt);
    }
    // Only counts while it is the objective, so hiding earlier can't complete it in advance.
    if (this.hiding.hidden && this.objectives.state('c2.hide') === ACTIVE) this.mark('hide.boat');
    this.two.update(dt, eye, this.forward);
    this.three.update(dt, eye);
    this.four.update(dt, eye, this.forward);
    this.updateEvents(dt, eye);
  }

  /** E: read what the focused thing shows and record it, open its view, or crawl under / out of a hiding spot. */
  interact() {
    const p = this.focus;
    if (this.hiding.active || !p) return this.hiding.interact();
    if (p.view) {
      this.viewing = p;
      if (p.view === 'document') this.ui.setDocument({ title: p.title, lines: p.doc });
      if (p.view === 'footage') this.ui.footage.load(p.tape ? 'tape' : 'eli');
      this.openView(p.view);
      return;
    }
    if (this.three.use(p)) return; // a multi-step device: only its last step marks the flag
    this.ui.setCaption(p.text);
    this.mark(p.id);
  }

  /** Back from the phone or the footage. The footage only counts once it was watched to the last clip. */
  closeView() {
    const p = this.viewing;
    this.viewing = null;
    if (!p) return;
    if (p.view === 'footage' && !this.ui.footage.finished) return this.ui.setCaption('You stop it before the end.');
    this.ui.setCaption(p.text);
    this.mark(p.id);
  }

  showWatcher() {
    const [x, z] = WATCHER.at;
    this.figure.position.set(x, this.ground(x, z), z);
    this.watching = true;
    this.watchTime = this.seen = 0;
    this.figure.show('watch'); // faces the player on its first update
  }

  updateEvents(dt, eye) {
    if (this.fireTime >= 0 && this.fireTime < FIRE.delay + FIRE.fade) {
      this.fireTime += dt;
      const k = THREE.MathUtils.smoothstep(this.fireTime, FIRE.delay, FIRE.delay + FIRE.fade);
      this.forest.fireLevel = 1 - (1 - FIRE.low) * k;
    }
    if (!this.watching) return;
    this.watchTime += dt;
    const f = this.figure.position;
    this.figure.behave('watch', eye.x, eye.z);
    const inView = this.forward.dot(this.to.set(f.x - eye.x, f.y + AIM_HEIGHT - eye.y, f.z - eye.z).normalize()) > 0.8;
    if (inView) this.seen += dt;
    if ((this.seen > 1 && !inView) || Math.hypot(f.x - eye.x, f.z - eye.z) < WATCHER.near || this.watchTime > WATCHER.linger) {
      this.figure.behave('hide');
      this.watching = false;
    }
    this.figure.update(dt);
  }

  /** Objectives plus what has been found, in the order it was found. */
  journal() {
    const found = [...this.objectives.flags].map((id) => this.byId.get(id)).filter((p) => p?.title);
    return { ...this.objectives.journal(), discoveries: found.map(({ title, text }) => ({ title, text })) };
  }
}
