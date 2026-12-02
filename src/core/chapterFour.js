import * as THREE from 'three';
import { ACTIVE } from './objectives.js';
import { WatcherAI, POLICIES, policyFor } from '../world/watcherAI.js';
import { InstanceBatcher } from '../world/InstanceBatcher.js';
import { resolveCollisions } from '../world/collision.js';
import { Builder, C } from '../world/props.js';
import { LAKE } from '../world/terrain.js';

// Chapter four: "The Old Campsite". Data first (merged into Chapter.js's lists), then the runtime that owns the light and the hunt.
// Points carry `when` (that objective is active) or `after` (that flag is set), so nothing completes early.
// Old camp is at (-62, 58); the collapsed tent at (-58.5, 60.5), the fresh mound at (-59, 54.8), the chair's pine at (-66.5, 50.5).

const doc = (id, after, x, z, y, label, title, text, lines, extra = {}) => ({ id, kind: 'examine', after, x, z, y, r: 2.8, label, view: 'document', title, text, doc: lines, ...extra });

export const C4_POINTS = [
  { id: 'c4.cross', kind: 'zone', when: 'c4.follow', x: -74, z: -12, r: 6, text: 'A red cross on the trunk, painted over and over. Some of them are old.' },
  { id: 'c4.tree', kind: 'zone', when: 'c4.follow', x: -90, z: 6, r: 8, text: 'Strips of cloth hang from the dead branches. You count them without meaning to. Nine.' },
  { id: 'c4.camp', kind: 'zone', when: 'c4.follow', x: -66, z: 54, r: 7, text: 'A stone ring, a rusted grill, a flattened tent. Nobody is here.' },
  { id: 'c4.lantern', kind: 'examine', when: 'c4.light', x: -58.5, z: 60.5, y: 0.7, r: 4.5, verb: 'Look at', label: 'the lantern', title: 'The lantern', text: 'It hangs from the broken ridge pole and blinks by itself, the same pattern as the light in the trees. The glass is cold. There is no fuel in it.' },
  { id: 'c4.camcorder', kind: 'examine', when: 'c4.search', x: -58.9, z: 60, y: 0.35, r: 3, verb: 'Search', label: 'the collapsed tent', title: 'The camcorder', text: 'A damaged camcorder under the canvas. Water in the lens. The tape is gone.' },
  { id: 'c4.dig', kind: 'examine', when: 'c4.search', x: -59, z: 54.8, y: 0.3, r: 3.2, verb: 'Dig into', label: 'the fresh mound', title: 'The mound', text: 'The dirt is fresh after thirty years. Under the shovel: a biscuit tin. When you stop, something in the trees stops a moment later.' },
  { id: 'c4.tape', kind: 'examine', when: 'c4.play', x: -58.9, z: 60, y: 0.35, r: 3, verb: "Play Tom's tape in", label: 'the camcorder', view: 'footage', tape: true, title: "Tom's tape", text: 'The camp has gone silent. Not a sound.' },
  // Optional: the rest of the camp, and what is in the tin.
  { id: 'c4.ash', kind: 'examine', after: 'c4.camp', x: -62, z: 58, y: 0.1, r: 3, verb: 'Touch', label: 'the ash', title: 'The ash', text: 'The ash in the stone ring is warm. Nobody has lit a fire here in thirty years.' },
  { id: 'c4.face', kind: 'examine', after: 'c4.camp', x: -66.5, z: 50.5, y: 2.3, r: 6, label: 'the tree', title: 'The face in the bark', text: 'A face cut into the bark, higher than anyone could reach. The chair still looks right at it.' },
  doc('c4.photo', 'c4.camp', -60.8, 61.6, 0.3, 'the backpack', 'A water-stained photograph', 'Four friends on a log by a lake.', [
    'Four friends on a log by a lake, squinting into the sun. One of them is holding up a fish.',
    'On the back, in pencil: "Lena, Chris, Kate, Tom. Day 1."',
    'Another print, stuck to it, is all black except one pale shape in the corner. Someone has circled it.',
  ]),
  doc('c4.tin', 'c4.dig', -59.85, 55, 0.25, "Tom's tin", "Tom Avery's tin", 'Four IDs, three tapes, and a note.', [
    'Four IDs pressed flat in a plastic bag: Lena Marsh. Chris Dahl. Kate Morrow. Thomas Avery.',
    'A note on the bag: "Chris, left shoe, on the trail. I could not carry it back."',
    'A second note, folded round the tapes: "It keeps what we leave. So I buried all of it. Not enough."',
  ], { verb: 'Open' }),
];

export const C4_OBJECTIVES = [
  { id: 'c4.follow', requires: ['c3.knock'], event: 'light', title: 'Follow the light', hint: "A pale light is blinking past the lake's west shore", steps: [
    { text: 'The red-cross trail', flags: ['c4.cross'] },
    { text: 'The dead tree', flags: ['c4.tree'] },
    { text: 'The old campsite', flags: ['c4.camp'] },
  ] },
  { id: 'c4.light', requires: ['c4.follow'], title: 'Find the light', hint: 'It is hanging on the collapsed tent', steps: [{ text: 'The lantern on the collapsed tent', flags: ['c4.lantern'] }] },
  { id: 'c4.search', requires: ['c4.light'], title: 'Search the old campsite', hint: 'The tent, and the fresh mound with the shovel in it', steps: [
    { text: 'The collapsed tent', flags: ['c4.camcorder'] },
    { text: 'The fresh mound', flags: ['c4.dig'] },
  ] },
  { id: 'c4.play', requires: ['c4.search'], title: 'Play the tape', hint: 'The camcorder in the collapsed tent', steps: [{ text: 'Watch to the last clip', flags: ['c4.tape'] }] },
  { id: 'c4.run', requires: ['c4.play'], event: 'hunt', title: 'Get back to the lake', hint: 'Down the red-cross trail. Break its line of sight. Hide if it loses you.', steps: [{ text: 'The lake shore', flags: ['c4.safe'] }] },
];

export const C4_EVENTS = new Set(['light', 'hunt']);

const WAYPOINTS = [[-68, -18], [-80, -6], [-88, 8], [-85, 24], [-77, 40]]; // the red-cross trail, lake to camp; the light hops on as you near it
const HOP = 14; // m
const LANTERN = [-58.5, 60.5];
const BLINK = [0.9, 0.5, 0.25, 0.25, 0.25, 0.25, 0.25, 1.1]; // s, on then off alternately: slow, then fast, then slow
const CYCLE = BLINK.reduce((a, b) => a + b);
const RESPAWN = [-60.4, 58.6]; // the checkpoint: standing by the camcorder when the tape ends
// The hunt. It comes out on the far side of the camp; the trail back is the other way. Run is scaled to just over a sprint (4.6 m/s):
// a clean run to the lake is never caught, but standing still, walking or fumbling the trees is.
// Capture jumpscare: it lunges from `from` to `to` m in `lunge` s, face at `face` m above its feet; held `hold` s.
const SCARE = { from: 3.2, to: 0.85, lunge: 0.18, hold: 1.1, face: 2.5 };
const HUNT = { from: [[-38, 61], [-40, 67], [-36, 55], [-42, 46], [-46, 71]], ideal: 23, beat: 4.5, catch: 2.3, track: 14, speed: 0.82, safe: LAKE.r + 6, hold: 5, end: 9 };

/** Owns Chapter Four's light, dressing and hunt; WatcherAI owns perception, Hiding owns hiding, ObjectiveManager owns progress. */
export class ChapterFour {
  constructor({ scene, ground, colliders, forest, ui, figure, hiding, objectives, mark }) {
    Object.assign(this, { scene, ground, colliders, ui, figure, hiding, objectives, mark });
    this.ai = new WatcherAI(figure, { colliders, ground, policy: policyFor(4) });

    // Built from the forest's own shapes and material, like chapter two's dressing. No colliders, no lights.
    const build = (fn) => {
      const batcher = new InstanceBatcher();
      for (const name of ['box', 'cyl', 'ico']) {
        const { geometry, material } = forest.batcher.kinds.get(name);
        batcher.define(name, geometry, material);
      }
      const b = new Builder({ batcher, colliders: [], platforms: [], clear: [], lights: [], models: new Map(), scene });
      fn(b);
      const group = new THREE.Group();
      batcher.flush(group);
      scene.add(group);
      return group;
    };
    this.dressing = build((b) => {
      b.frame(-62, 58);
      b.put('cyl', C.metal, 3.5, 0.62, 2.5, 0.14, 0.24, 0.14); // the lantern on the ridge pole
      b.put('box', C.black, 3.5, 0.77, 2.5, 0.18, 0.03, 0.18);
      // A face in the bark of the chair's pine, 2.4 m up: for something taller than anyone.
      for (const [x, y, w, h] of [[-0.14, 2.5, 0.11, 0.05], [0.14, 2.5, 0.11, 0.05], [0, 2.15, 0.09, 0.3]]) b.put('box', 0x0d0a08, -4.5 + x, y, -7.2, w, h, 0.12);
    });
    this.tin = build((b) => {
      b.frame(-62, 58);
      b.put('box', C.rust, 2.15, 0.07, -3, 0.34, 0.13, 0.22, 0.4);
      b.put('box', C.metal, 2.15, 0.14, -3, 0.36, 0.03, 0.24, 0.4);
      b.put('ico', 0x2e2015, 2.5, 0.03, -2.7, 0.5, 0.2, 0.5);
    });

    // The signal light: one additive disc turned to face the player, bright centre fading to black at the rim; no light, ignores fog.
    const disc = new THREE.CircleGeometry(1.1, 20);
    const shade = new Float32Array(disc.attributes.position.count * 3);
    shade.fill(1, 0, 3); // vertex 0 is the centre
    disc.setAttribute('color', new THREE.BufferAttribute(shade, 3));
    this.glow = new THREE.Mesh(disc, new THREE.MeshBasicMaterial({ color: 0xfff0c8, vertexColors: true, transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, fog: false }));
    scene.add(this.glow);

    this.eye = new THREE.Vector3(RESPAWN[0], 1.6, RESPAWN[1]);
    this.dir = new THREE.Vector3(0, 0, 1);
    this.reset();
  }

  reset() {
    this.ai.reset();
    this.ai.setPolicy(policyFor(4));
    this.figure.speedScale = 1;
    this.phase = null; // null | 'beat' | 'hunt' | 'caught' | 'safe' | 'done'
    this.time = this.t = 0;
    this.beacon = 0;
    this.lit = true;
    this.captures = 0;
    this.glow.visible = this.tin.visible = false;
    for (const s of this.hiding.spots) if (s.id === 'tent') s.off = true;
    this.ui.setScare?.(false);
  }

  /** Scripted moments, named by the objectives' `event`. */
  event(name) {
    if (name === 'light') this.ui.setCaption('Past the lake, in the trees on the west shore, a light is blinking. Slow. Then fast.');
    else if (name === 'hunt') this.beginBeat();
  }

  active(id) {
    return this.objectives.state(id) === ACTIVE;
  }

  update(dt, eye, forward) {
    this.eye.copy(eye);
    this.time += dt;
    this.tin.visible = this.objectives.has('c4.dig');
    this.updateLight(eye);
    for (const s of this.hiding.spots) if (s.id === 'tent') s.off = !this.active('c4.run');
    if (this.phase === 'beat') this.updateBeat(dt, eye);
    else if (this.phase === 'hunt') this.updateHunt(dt, eye, forward);
    else if (this.phase === 'caught') this.updateCaught(dt);
    else if (this.phase === 'safe') this.updateSafe(dt, eye, forward);
  }

  /** Blinks while it is the objective: hops down the trail as you near it, then settles on the lantern. */
  updateLight(eye) {
    const live = this.lit && (this.active('c4.follow') || this.active('c4.light') || this.active('c4.search') || this.active('c4.play'));
    this.glow.visible = live;
    if (!live) return;
    if (this.beacon < WAYPOINTS.length && Math.hypot(WAYPOINTS[this.beacon][0] - eye.x, WAYPOINTS[this.beacon][1] - eye.z) < HOP) this.beacon++;
    const [x, z] = this.objectives.has('c4.camp') || this.beacon >= WAYPOINTS.length ? LANTERN : WAYPOINTS[this.beacon];
    const lantern = x === LANTERN[0] && z === LANTERN[1];
    this.glow.position.set(x, this.ground(x, z) + (lantern ? 0.75 : 2.6), z);
    this.glow.scale.setScalar(lantern ? 0.7 : 1.3);
    this.glow.lookAt(eye);
    let t = this.time % CYCLE;
    let on = true;
    for (const len of BLINK) {
      if (t < len) break;
      t -= len;
      on = !on;
    }
    this.glow.material.opacity = on ? 0.85 : 0;
  }

  /** The tape has ended: silence, the lantern dies, and something shows at the edge of the clearing. A few seconds to react. */
  beginBeat() {
    this.lit = false;
    this.phase = 'beat';
    this.t = 0;
    this.say = 0;
    this.ui.setCaption('The lantern goes out. The camp is completely silent.');
    this.place();
  }

  /** At the far side of the camp from the lake trail: a spot with a clear sight line to the player (so the chase starts for real), then as near the ideal distance as the candidates allow. */
  place() {
    const eye = this.eye;
    let best = null;
    let score = Infinity;
    for (const [x, z] of HUNT.from) {
      const s = Math.abs(Math.hypot(x - eye.x, z - eye.z) - HUNT.ideal) + (this.ai.lineOfSight(x, this.ground(x, z) + 2, z, eye.x, eye.y, eye.z) ? 0 : 100);
      if (s < score) {
        score = s;
        best = [x, z];
      }
    }
    const f = this.figure;
    f.position.set(best[0], 0, best[1]);
    resolveCollisions(f.position, 0.5, this.colliders);
    f.position.y = this.ground(f.position.x, f.position.z);
    this.ai.reset();
    this.ai.setPolicy(policyFor(4));
    f.speedScale = HUNT.speed;
    f.show('watch', eye.x, eye.z);
  }

  updateBeat(dt, eye) {
    this.t += dt;
    if (this.say === 0 && this.t > 1.8) {
      this.say = 1;
      this.ui.setCaption('At the edge of the clearing, between the trunks, something tall is standing very still.');
    }
    this.figure.behave('watch', eye.x, eye.z);
    this.figure.update(dt);
    if (this.t < HUNT.beat) return;
    this.chase(eye); // it has seen them: straight into the chase, whatever the sight lines say
    this.phase = 'hunt';
    this.ui.setCaption('It runs.');
  }

  /** Points the chase at the player. */
  chase(eye) {
    const ai = this.ai;
    ai.awareness = 1;
    ai.known = true;
    ai.sinceSeen = 0;
    ai.lastKnown.set(eye.x, this.ground(eye.x, eye.z), eye.z);
    ai.heading.set(eye.x - this.figure.position.x, 0, eye.z - this.figure.position.z).normalize();
    if (ai.state !== 'PURSUING') ai.go('PURSUING', true);
  }

  updateHunt(dt, eye, forward) {
    // Anyone in the open near it is tracked by sound, so a chase can't stall behind a trunk; hiding and distance are what shake it.
    if (!this.hiding.active && Math.hypot(this.figure.position.x - eye.x, this.figure.position.z - eye.z) < HUNT.track) this.chase(eye);
    this.ai.update(dt, eye, forward);
    const f = this.figure.position;
    if (Math.hypot(eye.x - LAKE.x, eye.z - LAKE.z) < HUNT.safe) return this.reachShore();
    // Only a chase catches, and never someone under the tent.
    if (this.ai.state === 'PURSUING' && !this.hiding.active && Math.hypot(f.x - eye.x, f.z - eye.z) < HUNT.catch) this.capture();
  }

  /** Jumpscare: movement stops, it lunges to arm's length and stares into the lens, then the checkpoint. No fade. */
  capture() {
    if (this.phase === 'caught') return;
    const f = this.figure.position;
    this.phase = 'caught';
    this.t = 0;
    this.captures++;
    this.hiding.player.setEnabled(false);
    this.dir.set(f.x - this.eye.x, 0, f.z - this.eye.z).normalize();
    this.figure.visible = true;
    this.ui.setScare?.(true);
    this.ui.setCaption('');
    this.scare(0);
  }

  /** Puts it SCARE.from -> SCARE.to m in front of the eye, facing it, and turns the camera up to its face. */
  scare(dt) {
    const k = Math.min(1, this.t / SCARE.lunge);
    const d = SCARE.from + (SCARE.to - SCARE.from) * (1 - (1 - k) ** 3);
    const f = this.figure.position;
    f.set(this.eye.x + this.dir.x * d, 0, this.eye.z + this.dir.z * d);
    f.y = this.ground(f.x, f.z);
    this.figure.behave('watch', this.eye.x, this.eye.z);
    this.figure.update(dt);
    this.figure.rotation.set(0, Math.atan2(-this.dir.x, -this.dir.z), 0);
    const p = this.hiding.player;
    p.yaw = Math.atan2(-this.dir.x, -this.dir.z);
    p.pitch = Math.min(0.95, Math.atan2(f.y + SCARE.face - this.eye.y, d));
  }

  updateCaught(dt) {
    this.t += dt;
    this.scare(dt);
    if (this.t < SCARE.lunge + SCARE.hold) return;
    this.ui.setScare?.(false);
    // Back at the camcorder as the tape ends; the tape itself stays watched.
    const [x, z] = RESPAWN;
    const [sx, sz] = HUNT.from[0];
    this.hiding.reset();
    this.hiding.player.reset(new THREE.Vector3(x, this.ground(x, z), z), Math.atan2(x - sx, z - sz)); // facing where it comes from
    this.hiding.player.setEnabled(true);
    this.eye.set(x, this.ground(x, z) + 1.6, z);
    this.figure.behave('hide');
    this.beginBeat();
    this.ui.setCaption('You are standing by the camcorder again. The camp is silent.');
  }

  /** The shore: it stops at the tree line and does not follow onto the open ground. */
  reachShore() {
    this.phase = 'safe';
    this.t = 0;
    this.say = 0;
    this.ai.setPolicy(POLICIES.observe);
    this.mark('c4.safe');
    this.ui.setCaption('It stops at the tree line. It does not come out onto the open shore.');
  }

  updateSafe(dt, eye, forward) {
    this.t += dt;
    this.ai.update(dt, eye, forward);
    if (this.say === 0 && this.t > HUNT.hold) {
      this.say = 1;
      this.ui.setCaption('From across the water, a voice you know: "Help! I\'m out here, please..." It is Sam.');
    }
    if (this.t < HUNT.end) return;
    this.figure.behave('hide');
    this.figure.speedScale = 1;
    this.phase = 'done';
    this.ui.notify('End of Chapter Four', 'The Old Campsite');
  }

}
