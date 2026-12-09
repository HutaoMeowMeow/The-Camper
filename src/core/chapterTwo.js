import * as THREE from 'three';
import { ACTIVE } from './objectives.js';
import { WatcherAI, policyFor } from '../world/watcherAI.js';
import { InstanceBatcher } from '../world/InstanceBatcher.js';
import { Builder, C, STICK_FIGURE, signpost } from '../world/props.js';
import { AIM_HEIGHT } from '../world/watcher.js';

// Chapter two: "First real encounter". Data first (merged into Chapter.js's lists), then the runtime that owns its moments.
// Points carry `when`: they only exist while that objective is active, so a flag can't complete a later objective early.

export const C2_POINTS = [
  { id: 'phone.call', kind: 'examine', when: 'c2.phone', x: -6, z: -17, y: 0.03, r: 2.6, verb: 'Pick up', label: 'the phone', view: 'phone', title: "Sam's phone", text: "No signal. It didn't ring. It couldn't have." },
  { id: 'camera.eli', kind: 'examine', when: 'c2.camera', x: -3, z: -9, y: 1.35, r: 2.4, label: "Eli's camera", title: "Eli's camera", text: 'The tape kept running after they left. The last clips are still on it.' },
  { id: 'footage', kind: 'examine', when: 'c2.footage', x: -3, z: -9, y: 1.35, r: 2.4, verb: 'Review', label: 'the footage', view: 'footage', title: 'The footage', text: 'Something carried the camera back. It wanted you to see.' },
  { id: 'loop.cairn', kind: 'spot', when: 'c2.road', x: -1.1, z: 52.6, y: 1, r: 5, title: 'The cairn, again', text: 'Two stick figures on the cairn now. The new one is taller.' },
  { id: 'loop.fork', kind: 'spot', when: 'c2.road', x: -1.2, z: 61.4, y: 1.6, r: 6, title: 'A new plank', text: 'A new plank at the fork, the paint still wet. It points west.' },
  { id: 'loop.west', kind: 'zone', when: 'c2.return', x: -38, z: 61, r: 6, text: 'The new plank pointed this way. The trail bends further than you remember.' },
  { id: 'loop.lake', kind: 'zone', when: 'c2.return', x: -76, z: -10, r: 8, text: 'Water through the trees. The lake. You were walking away from it.' },
  { id: 'loop.sign', kind: 'examine', when: 'c2.return', x: -65.3, z: -25.9, y: 1.4, r: 3, label: 'the signpost', title: 'The signpost by the lake', text: 'The burnt signpost from the road trail. Same plank, same scorch.' },
];

export const C2_OBJECTIVES = [
  { id: 'c2.phone', requires: ['follow'], event: 'phoneRings', title: 'Investigate the phone', hint: 'Something is glowing back toward camp', steps: [{ text: "Sam's phone", flags: ['phone.call'] }] },
  { id: 'c2.camera', requires: ['c2.phone'], title: "Examine Eli's camera", steps: [{ text: 'The camera by the tents', flags: ['camera.eli'] }] },
  { id: 'c2.footage', requires: ['c2.camera'], title: 'Review the footage', steps: [{ text: 'Watch to the last clip', flags: ['footage'] }] },
  { id: 'c2.road', requires: ['c2.footage'], event: 'loop', title: 'Follow the trail toward the road', steps: [{ text: 'Back past the cairn to the fork', flags: ['loop.fork'] }] },
  {
    id: 'c2.return', requires: ['c2.road'], title: 'Investigate the strange return', steps: [
      { text: 'Follow the new plank west', flags: ['loop.west', 'loop.lake'] },
      { text: 'The signpost by the lake', flags: ['loop.sign'] },
    ],
  },
  { id: 'c2.hide', requires: ['c2.return'], event: 'encounter', title: 'Find somewhere to hide', hint: 'The upturned boat on the north shore', steps: [{ text: 'Get under the boat', flags: ['hide.boat'] }] },
  { id: 'c2.survive', requires: ['c2.hide'], title: 'Survive the encounter', hint: 'Stay under the boat until it is gone', steps: [{ text: 'Wait it out', flags: ['watcher.gone'] }] },
  // Chapter three hooks in here: its c3.lake zone, on the old ranger trail, completes this and starts c3.reach.
  { id: 'c2.lake', requires: ['c2.survive'], event: 'end', title: 'Continue investigating the lake area', hint: 'The old ranger trail leads northwest from the lake', steps: [{ text: 'The lake shore', flags: ['c3.lake'] }] },
];

// Dry, clear ground round the lake (probed: above the water line, nothing within 1 m). Where it is first seen and where it leaves.
export const STAGES = [[-27.1, -15.9], [-23.6, -18.3], [-25.2, -23.2], [-25.3, -26.7], [-25, -30], [-25.3, -33.3], [-26.1, -36.5], [-27.5, -39.5], [-29.1, -42.5], [-31.8, -44.6], [-34.5, -46.5], [-37.5, -47.9], [-40.7, -48.7], [-47.3, -48.7], [-50.5, -47.9], [-53.5, -46.5], [-56.2, -44.6], [-58.6, -42.2], [-60.5, -39.5], [-62.8, -36.8], [-64.2, -33.6], [-66, -30]];
const STAGE = { min: 14, max: 28, ideal: 22, every: 0.5, unseen: 0.5 }; // m; s between tries; dot below which it is out of view
const IDLE_RESTAGE = 15; // s given up while the player is still out in the open: it is put back where it can find them
const IDLE_LEAVE = 6; // s given up after the player hid: it goes
// Leaving: gone once out of sight and far, or out of sight a while; by max it fades even if watched (40 m+ out, deep in the fog).
const LEAVE = { far: 22, slow: 20, max: 30 };
const FOG = { loop: 1.6, encounter: 1.2, rate: 0.5 }; // multipliers of the forest's own density; 1/s
const SIGN = [-65.3, -25.9]; // beside the lake trail's end, clear of the trees (it was at -71,-21, buried in unreserved forest 8 m off the trail); the duplicate of the burnt signpost at (3.3, 30.8), planks pointing the same ways

/** Owns Chapter Two's triggers and set dressing; WatcherAI owns perception, Hiding owns hiding, ObjectiveManager owns progress. */
export class ChapterTwo {
  constructor({ scene, ground, colliders, forest, ui, figure, hiding, objectives, mark }) {
    Object.assign(this, { scene, ground, ui, figure, hiding, objectives, mark });
    this.ai = new WatcherAI(figure, { colliders, ground, policy: policyFor(2) }); // stalk: never pursues
    this.stages = STAGES.map(([x, z]) => ({ x, z, y: ground(x, z) }));
    this.baseFog = scene.fog.density;

    // What changed while you were away, built from the forest's own shapes and material. No colliders: it is all small.
    const batcher = new InstanceBatcher();
    for (const name of ['box', 'cyl', 'ico']) {
      const { geometry, material } = forest.batcher.kinds.get(name);
      batcher.define(name, geometry, material);
    }
    const b = new Builder({ batcher, colliders: [], platforms: [], clear: [], lights: [], models: new Map(), scene });
    signpost(b, -1.2, 61.4, [[[-20, 65], 1.68, C.wood, 0, true]], false);
    const [sx, sz] = SIGN;
    signpost(b, sx, sz, [[[sx - 0.3, sz - 14.8], 1.5, C.wood, 0, true], [[sx + 18.7, sz + 2.2], 1.25, C.charred, 0.9]]);
    b.frame(-1.1, 52.6);
    b.group(STICK_FIGURE(0.5), 0.18, 1.0, 0.05, 2.4);
    this.dressing = new THREE.Group();
    batcher.flush(this.dressing);
    scene.add(this.dressing);

    // The phone lighting up the leaves: one additive disc, bright centre fading to black (adds nothing) at the rim; no light.
    const disc = new THREE.CircleGeometry(0.7, 24);
    const shade = new Float32Array(disc.attributes.position.count * 3);
    shade.fill(1, 0, 3); // vertex 0 is the centre
    disc.setAttribute('color', new THREE.BufferAttribute(shade, 3));
    this.glow = new THREE.Mesh(disc, new THREE.MeshBasicMaterial({ color: 0x9fc8ff, vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false }));
    this.glow.rotation.x = -Math.PI / 2;
    this.glow.position.set(-6, ground(-6, -17) + 0.12, -17);
    scene.add(this.glow);

    this.to = new THREE.Vector3();
    this.reset();
  }

  reset() {
    this.ai.reset();
    this.phase = null; // null | 'wait' | 'staged' | 'leaving' | 'gone'
    this.stageIn = this.idle = this.leaveTime = this.time = 0;
    this.exit = null;
    this.dressing.visible = false;
    this.glow.visible = false;
    this.fogTarget = 1;
    // Opening owns the fog during the cinematic; only undo what this chapter changed.
    if (this.touched) this.scene.fog.density = this.baseFog;
    this.touched = false;
  }

  /** Scripted moments, named by the objectives' `event`. */
  event(name) {
    if (name === 'phoneRings') this.ui.setCaption('Behind you, back toward camp, something is glowing.');
    else if (name === 'loop') {
      this.dressing.visible = true;
      this.fogTarget = FOG.loop;
    } else if (name === 'encounter') {
      this.fogTarget = FOG.encounter;
      this.phase = 'wait';
      this.stageIn = 0;
    } else if (name === 'end') {
      this.fogTarget = 1;
      this.ui.notify('End of Chapter Two', 'First real encounter');
    }
  }

  active(id) {
    return this.objectives.state(id) === ACTIVE;
  }

  inView(x, y, z, eye, forward, cos) {
    return forward.dot(this.to.set(x - eye.x, y - eye.y, z - eye.z).normalize()) > cos;
  }

  update(dt, eye, forward) {
    this.time += dt;
    this.glow.visible = this.active('c2.phone');
    if (this.glow.visible) this.glow.material.opacity = 0.35 + 0.3 * Math.max(0, Math.sin(this.time * 6)); // buzzing, silently
    this.updateFog(dt);
    if (this.phase === 'wait' && (this.stageIn -= dt) <= 0) {
      this.stageIn = STAGE.every;
      if (this.stage(eye, forward)) this.phase = 'staged';
    } else if (this.phase === 'staged') this.updateEncounter(dt, eye, forward);
    else if (this.phase === 'leaving') this.updateLeaving(dt, eye, forward);
  }

  updateFog(dt) {
    if (!this.touched && this.fogTarget === 1) return;
    const fog = this.scene.fog;
    const want = this.baseFog * this.fogTarget;
    this.touched = true;
    fog.density += (want - fog.density) * (1 - Math.exp(-FOG.rate * dt));
    if (this.fogTarget === 1 && Math.abs(fog.density - want) < 1e-5) {
      fog.density = want;
      this.touched = false;
    }
  }

  /** Puts it somewhere across the water: out of view, in range, with a clear line to the player. It has to notice them itself. */
  stage(eye, forward) {
    let best = null;
    let score = Infinity;
    for (const s of this.stages) {
      const d = Math.hypot(s.x - eye.x, s.z - eye.z);
      if (d < STAGE.min || d > STAGE.max || Math.abs(d - STAGE.ideal) >= score) continue;
      if (this.inView(s.x, s.y + AIM_HEIGHT, s.z, eye, forward, STAGE.unseen)) continue;
      if (!this.ai.lineOfSight(s.x, s.y + this.ai.config.eyeHeight, s.z, eye.x, eye.y, eye.z)) continue;
      best = s;
      score = Math.abs(d - STAGE.ideal);
    }
    if (!best) return false;
    this.ai.reset();
    this.idle = 0;
    this.figure.position.set(best.x, best.y, best.z);
    this.figure.show('idle', eye.x, eye.z);
    this.ui.setCaption('Across the water, something is standing on the shore.');
    return true;
  }

  updateEncounter(dt, eye, forward) {
    const ai = this.ai;
    const before = ai.state;
    ai.update(dt, eye, forward);
    if (before === 'IDLE' && ai.state === 'WATCHING') this.figure.play('Turn'); // it has noticed something
    this.idle = ai.state === 'IDLE' ? this.idle + dt : 0;
    const f = this.figure.position;
    // Stared at from outside its view cone (the player moved after it was placed): it turns to face them, so it can notice.
    if (ai.state === 'IDLE' && ai.watched && !ai.inFov) this.figure.lookAt(eye.x, f.y, eye.z);
    if (this.active('c2.hide') && !this.hiding.hidden && this.idle > IDLE_RESTAGE && !this.inView(f.x, f.y + AIM_HEIGHT, f.z, eye, forward, STAGE.unseen)) {
      this.phase = 'wait'; // lost them in the open: set it up again
    } else if (this.active('c2.survive') && this.idle > IDLE_LEAVE) {
      // Gave up: it walks off to the far side of the lake from the player.
      let far = 0;
      for (const s of this.stages) {
        const d = Math.hypot(s.x - eye.x, s.z - eye.z);
        if (d > far) {
          far = d;
          this.exit = s;
        }
      }
      this.phase = 'leaving';
      this.leaveTime = 0;
      this.figure.behave('stalk', this.exit.x, this.exit.z); // arrives, then idles out there until it is out of sight
    }
  }

  updateLeaving(dt, eye, forward) {
    const f = this.figure.position;
    this.figure.update(dt);
    this.leaveTime += dt;
    const seen = this.inView(f.x, f.y + AIM_HEIGHT, f.z, eye, forward, STAGE.unseen);
    const far = Math.hypot(f.x - eye.x, f.z - eye.z) > LEAVE.far;
    if ((!seen && (far || this.leaveTime > LEAVE.slow)) || this.leaveTime > LEAVE.max) {
      this.figure.behave('hide');
      this.phase = 'gone';
      this.ui.setCaption("It's gone. For now.");
      this.mark('watcher.gone');
    }
  }
}
