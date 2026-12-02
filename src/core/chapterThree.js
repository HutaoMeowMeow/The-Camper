import * as THREE from 'three';
import { SITES } from '../world/terrain.js';
import { createCollider } from '../world/collision.js';

// Chapter three: the ranger station. Data first (merged into Chapter.js's lists), then the runtime that owns the door, the power and the radio.
// Everything is read, seen or captioned: no audio. The Watcher never appears here (policyFor(3) is stalk-only); it only knocks.

const RY = Math.PI / 4;
const COS = Math.cos(RY);
const SIN = Math.sin(RY);
/** Station-local (lx, lz) to world x, z: the same mapping as Builder.frame in props.js. Local +z is the front. */
export const station = (lx, lz) => [SITES.ranger.x + lx * COS + lz * SIN, SITES.ranger.z - lx * SIN + lz * COS];

const pt = (id, lx, lz, y, rest) => {
  const [x, z] = station(lx, lz);
  return { id, kind: 'examine', x, z, y, r: 2, ...rest };
};
const zone = (id, lx, lz, r, rest) => {
  const [x, z] = station(lx, lz);
  return { id, kind: 'zone', x, z, r, ...rest };
};
// A page in the archive, readable once the player has been inside. `text` is the caption and journal line, `doc` the page itself.
const page = (id, lx, lz, y, label, title, text, doc) => pt(id, lx, lz, y, { after: 'c3.in', r: 1.7, verb: 'Read', label, view: 'document', title, text, doc });

export const C3_POINTS = [
  { id: 'c3.lake', kind: 'zone', when: 'c2.lake', x: -28, z: -50, r: 6, text: 'The old ranger trail. Someone has scratched through the trail markers, high up, higher than a person reaches.' },
  zone('c3.porch', 0.8, 2.9, 2.6, { when: 'c3.reach', text: 'The porch light is on. The door is shut, not locked.' }),
  { ...pt('c3.scratches', 0.8, 3, 2.2, { when: 'c3.inside', r: 4, title: 'Scratches above the door', text: 'Four long gouges in the wood above the frame, higher than anyone could reach.' }), kind: 'spot' },
  pt('c3.door', 0.8, 1.9, 1.5, { when: 'c3.inside', r: 2.4, verb: 'Open', label: 'the door', text: 'It gives with a long creak. A lantern burns inside, and the room smells of cold paper.' }),
  zone('c3.in', 0, 0, 1.6, { when: 'c3.inside', text: 'Dust, paper, a lantern on the desk. Somebody left in the middle of a shift.' }),

  page('doc.logbook', -1.5, 1.55, 0.9, "Lisle's logbook", "Lisle's logbook, 1966", "Arthur Lisle, fire lookout, 1966: a tall figure stood below the tower for days. 'It is just watching.'", [
    'ARTHUR LISLE: FIRE LOOKOUT: WREN HOLLOW TOWER',
    "Sept 11. A tall figure at the edge of the clearing below the tower. It stands past the last tree. It doesn't move when I light the lamp.",
    'Sept 13. Still there at dawn. Third day. It is just watching.',
    "Sept 14. It stands where I can see it from every window. I broke the bottom rungs off the ladder. It's still waiting.",
    'In pencil, another hand: Found on the tower floor, 22 Sept 1966. Lisle not found. R. Hayes, District Ranger.',
  ]),
  page('doc.whitcomb', -0.5, -1.4, 1.15, 'a missing-person file', 'Missing person: Dale Whitcomb, 1974', "Dale Whitcomb, deer hunter, 1974. His rifle was leaning on the dead tree west of the lake. Searchers painted the first red cross.", [
    'MISSING PERSON: D. WHITCOMB: DEER HUNTER: NOV 1974',
    'Last seen heading for the west shore, alone, light fading.',
    'Rifle found leaning on the dead tree west of the lake, loaded, safety on. His lantern was still lit beside it.',
    'Tracks followed to the bend in the trail, where they stop. A second set beside them: bare, long-striding, matching his step for step.',
    'First red cross painted where the tracks end. Search suspended after nine days.',
  ]),
  page('doc.harlan', -0.1, -1.4, 0.75, 'a missing-person file', 'Missing person: June Harlan, 1981', "June Harlan, hiker, 1981. Her shoes were set side by side at the lake's edge. The lake was dragged twice.", [
    'MISSING PERSON: J. HARLAN: HIKER: JULY 1981',
    'Shoes found at the lake edge, side by side, laces tucked in. Bare prints lead into the water.',
    'Lake dragged twice. Nothing recovered.',
    "Margin, Hayes's hand: Same shore as Whitcomb. Seven years. Same bare prints.",
    'Her flashlight was on the dock rail. It was still on.',
  ]),
  page('doc.photos', 1.0, -1.65, 1.5, 'the photograph wall', 'The photograph wall, 1966 to 2006', 'Photographs from search parties and trail cameras, 1966 to 2006. The same tall shape at the tree line in each.', [
    "Pinned photographs, labelled in Callan's hand, joined by red string:",
    '1966: the tower, from the search party. A tall shape at the tree line.',
    '1974: the dead tree, the rifle still leaning. A tall shape at the tree line.',
    '1981: the lake, the shoes on the shore. A tall shape at the tree line.',
    '1994: four friends at the old campsite, smiling. A tall shape behind them. Three faces scratched out. One marked FOUND.',
    '2006: trail camera, trailhead. The same height every time. Never blurred.',
    "Under the last one, in Callan's hand: It doesn't age. We do.",
  ]),
  page('doc.map', 2.0, -1.65, 1.5, "Callan's map", "Callan's map", "Red crosses at every disappearance, each further from the road. The old campsite is circled twice: 'AVERY, BURIED EVERYTHING'.", [
    'A park map, pinned flat. Red crosses, a year in pencil beside each:',
    '1966: the tower.   1974: the dead tree west of the lake.   1981: the lake shore.',
    '1994: the old campsite west of the fork, circled twice.',
    'Each one further from the road than the last.',
    'Beside the circle, underlined: AVERY, BURIED EVERYTHING.',
  ]),
  page('doc.tape91', -0.65, 0.2, 0.9, "Callan's tapes", "Callan's tape, 1991", 'Ruth Callan, 1991: tents intact, footprints that stop, belongings left neatly by the lake. The same pattern every time.', [
    'R. CALLAN: PERSONAL LOG: TAPE 1: OCT 1991',
    'Compared every search report since 1966. Different decades, different people, one pattern.',
    'Tents intact. Footprints that stop in the open. Belongings left neatly by the lake, as if put down by someone who expected to come back.',
    "Whitcomb's rifle. Harlan's shoes. Lisle's lamp.",
    "I don't think they got lost. I think they were walked.",
  ]),
  page('doc.tape94', -1.55, -1.5, 1.3, 'the report shelf', "Callan's tape, 1994", "The 1994 Marsh party: three gone in a night, Tom Avery found nineteen days later. 'Kate called them from the trees. Kate was sitting next to him.'", [
    'R. CALLAN: TAPE 2: AUG 1994',
    'The Marsh party. Four friends at the old campsite, west of the fork. Lena Marsh, Chris Dahl and Kate Morrow gone in one night. The tent was zipped from the outside.',
    'Tom Avery walked out onto the road nineteen days later. He will not say where he has been. His poster is crossed out: FOUND.',
    'He says Kate called them out of the tent from the trees. Kate was sitting next to him at the time.',
    "It was her voice. It wasn't her.",
  ]),
  page('doc.tape08', -0.05, 0.2, 0.85, "Callan's tapes", "Callan's tape, 2008", "Ruth Callan, 2008: a light left on wherever someone has vanished. 'I think the lights are for us.'", [
    'R. CALLAN: TAPE 3: NOV 2008',
    "Lights. Every place someone has gone missing, there is a light left on: Lisle's lamp, Whitcomb's lantern, the flashlight on the dock rail.",
    "The porch light on this station. I don't remember turning it on.",
    'Fog by evening. A light where no camp should be. People walk toward it.',
    'I think the lights are for us. I think they are bait.',
  ]),
  page('doc.closure', -0.2, 1.65, 1.5, 'the notice', 'Closure notice, 1996', "The campground closed in 1996 'pending review'. It was never reopened.", [
    'STATE FOREST SERVICE: NOTICE: 1 NOV 1996',
    'Wren Hollow Recreation Forest, opened 1958, is closed to overnight camping pending review.',
    'Signs to the western campsite are to be removed. The station will remain staffed by one resident ranger.',
    "Stamped: CLOSED. Below, in pencil: Review never held. Nobody wanted to hear what we'd found.",
  ]),
  page('doc.cameras', 2.2, 1.3, 1.5, 'a pinned note', "Callan's note, 2006", 'Ruth Callan, 2006: the trail cameras catch something at the tree line in every arrival.', [
    'R. CALLAN: NOTE: 2006',
    'Trail cameras at the trailhead, motion-triggered.',
    "Every arrival. Every one. It's at the tree line when they get out of the car.",
    'The radio, on the empty channel, a minute before they pull in: an engine, doors, voices. It announces them.',
    'I stopped answering.',
  ]),
  pt('c3.jacket', -1.5, 0.55, 0.8, { after: 'c3.in', r: 1.6, label: 'the jacket', title: "The ranger's jacket", text: "A ranger's jacket on the chair, CALLAN on the name tape. It has hung there for years. The mug beside it is cold." }),

  pt('c3.radio', 1.9, -0.2, 1, { when: 'c3.radio', label: 'the radio', title: 'The radio', text: "Dead. The lantern burns, but the radio won't wake." }),
  pt('c3.breaker', -2.05, -0.5, 1.4, { when: 'c3.power', verb: 'Throw', label: 'the main breaker', text: 'The switch slams over. Something in the walls hums, waiting for the other half.' }),
  pt('c3.gen', 3.2, 1, 0.6, { when: 'c3.power', verb: 'Start', label: 'the generator', r: 2.4, text: 'The choke goes home. The engine settles into a steady, ragged run.' }),
  zone('c3.out', 0.8, 3.7, 1.1, { when: 'c3.knock', text: 'The porch is empty. The porch light hums, and the trees lean in just past its edge.' }),
  pt('c3.tune', 1.9, -0.2, 1, { when: 'c3.use', verb: 'Switch on', label: 'the radio', text: 'You key the transmitter. Static, and then something answers.' }),
];

const DOCS = C3_POINTS.filter((p) => p.id.startsWith('doc.'));

export const C3_OBJECTIVES = [
  { id: 'c3.reach', requires: ['c2.lake'], title: 'Reach the ranger station', hint: 'Follow the old ranger trail northwest from the lake', steps: [{ text: 'The station porch', flags: ['c3.porch'] }] },
  { id: 'c3.inside', requires: ['c3.reach'], title: 'Get inside', hint: 'The front door', steps: [{ text: 'Open the door', flags: ['c3.door'] }, { text: 'Go in', flags: ['c3.in'] }] },
  { id: 'c3.search', requires: ['c3.inside'], need: 3, title: 'Search the archive', hint: 'Reports, files and photographs: read three', steps: DOCS.map((d) => ({ text: d.title, flags: [d.id] })) },
  { id: 'c3.radio', requires: ['c3.search'], title: 'Find the radio', hint: 'There has to be a radio in here', steps: [{ text: 'Check the radio', flags: ['c3.radio'] }] },
  { id: 'c3.power', requires: ['c3.radio'], title: 'Restore power', hint: 'The generator outside and the main breaker inside', steps: [{ text: 'Start the generator', flags: ['c3.gen'] }, { text: 'Throw the main breaker', flags: ['c3.breaker'] }] },
  { id: 'c3.use', requires: ['c3.power'], event: 'power', title: 'Call for help', hint: 'The radio', steps: [{ text: 'Switch it on', flags: ['c3.tune'] }] },
  { id: 'c3.listen', requires: ['c3.use'], event: 'transmission', title: 'Listen', hint: 'Someone is on the channel', steps: [{ text: 'Hear it out', flags: ['c3.heard'] }] },
  // The chapter's last beat. Chapter four (chapterFour.js) picks up from c3.knock.
  { id: 'c3.knock', requires: ['c3.listen'], title: 'Who knocked?', hint: 'Step out onto the porch', steps: [{ text: 'Look outside', flags: ['c3.out'] }] },
];

export const C3_EVENTS = new Set(['power', 'transmission']);

const DOOR = { w: 0.95, h: 2, hinge: 1.275, z: 1.89, open: -1.75, rate: 3 };
// Multi-step devices: each E does the next physical action; the flag is only marked on the last step (the normal path).
// [verb, label, caption for pressing it]; the last row has no caption of its own (the point's text is used).
const STEPS = {
  'c3.gen': [['Open', 'the fuel valve', 'The valve turns. Fuel ticks into the line.'], ['Set', 'the choke', 'The choke slides to START.'], ['Pull', 'the starter cord', 'The engine coughs, then catches.'], ['Push in', 'the choke']],
  'c3.breaker': [['Open', 'the breaker panel', 'The panel door swings open on its hinge.'], ['Throw', 'the main breaker']],
  'c3.tune': [['Switch on', 'the radio', 'The dial lights. Static, and the dial begins to sweep on its own.'], ['Lock', 'the signal', 'The signal firms up and holds.'], ['Transmit', 'the message']],
};
const SWEEP = { period: 3, at: 0.6, half: 0.125 }; // the dial sweeps the band every 3 s; the clear signal is 25% of it
const FUEL_ON = -Math.PI / 2;
const CHOKE_RUN = 0.12; // metres the choke slides to START
const DOOR_OPEN = -1.75;
const LEVER = 0.55;
const POWER = 0.5;
const GEN_AMP = { rough: 0.008, steady: 0.003 };
const ease = (v, to, dt) => v + (to - v) * Math.min(1, dt * 12);
const GEN_KNOCK = 3; // seconds after the generator starts
// The impossible transmission: [seconds, caption, radio display lines, action]. The same sounds as the arrival, a few minutes before it.
const SCRIPT = [
  [0, 'Static fills the room. The dial sweeps on its own, band after band.', ['SCANNING', '~~~~~~~~']],
  [6, 'The sweep slows and stops on a clear channel. Nobody is speaking.', ['SIGNAL', 'LOCKED']],
  [10, '"...engine slowing. Gravel under the tires. Headlights off."', ['RX', 'ENGINE']],
  [15, '"...four doors, one after another. Four sets of steps on wet leaves."', ['RX', 'DOORS x4']],
  [20, '"...someone climbs over a fallen trunk. Breathing. A zipper. A phone, face down."', ['RX', 'CLIMBING']],
  [26, 'That was tonight. That was you, arriving. It was recorded before you got here.', ['RX', 'YOU']],
  [30, 'Behind you, the door swings shut.', ['RX', '...'], 'shut'],
  [33, 'Three knocks, from inside the radio.', ['KNOCK', 'KNOCK'], 'radio'],
  [39, 'Three knocks. On the front door.', ['', ''], 'door'],
  [45, 'The knocking stops. The door drifts open. The porch light is on, and nobody is there.', ['SIGNAL', 'LOST'], 'open'],
];
const KNOCK_GAP = 1.1;

const LAMP_OFF = new THREE.Color(0x201c18);
const LAMP_ON = new THREE.Color(1, 0.96, 0.82);

/** The station's door, power and radio, run from the objectives' flags (so a restart can't leave a stale state). */
export class ChapterThree {
  constructor({ scene, ground, colliders, ui, objectives, mark, points = new Map() }) {
    Object.assign(this, { colliders, ui, objectives, mark, points });
    const [x, z] = station(0, 0);
    // Local y is height above the room's floor (the platform top); x/z the station's own axes.
    this.root = new THREE.Group();
    this.root.position.set(x, ground(x, z), z);
    this.root.rotation.y = RY;
    scene.add(this.root);

    this.hinge = new THREE.Group();
    this.hinge.position.set(DOOR.hinge, 0, DOOR.z);
    const leaf = new THREE.Mesh(new THREE.BoxGeometry(DOOR.w, DOOR.h, 0.06), new THREE.MeshLambertMaterial({ color: 0x24301f }));
    leaf.position.set(-DOOR.w / 2, DOOR.h / 2, 0);
    this.hinge.add(leaf);
    this.root.add(this.hinge);
    const [dx, dz] = station(0.8, DOOR.z);
    this.doorBox = createCollider(dx, dz, DOOR.w, 0.2, RY);

    const glow = (color, w, h, d, px, py, pz) => {
      const mesh = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), new THREE.MeshBasicMaterial({ color }));
      mesh.position.set(px, py, pz);
      this.root.add(mesh);
      return mesh.material;
    };
    this.tubes = [glow(LAMP_OFF, 0.1, 0.04, 1.8, -0.8, 2.66, 0), glow(LAMP_OFF, 0.1, 0.04, 1.8, 0.8, 2.66, 0)];
    this.breakerLamp = glow(0x7a1a14, 0.05, 0.05, 0.05, -2.13, 1.67, -0.5); // in the modelled panel's indicator bezel
    this.genLamp = glow(0x7a1a14, 0.045, 0.045, 0.045, 2.995, 0.08, 1.29); // in the generator's panel bezel (ground is F below the floor)
    // Named nodes of the modelled generator (ranger_props.glb); absent when the model did not load.
    this.genEngine = scene.getObjectByName('gen_engine') ?? null;
    this.genFan = scene.getObjectByName('gen_fan') ?? null;
    // Moving parts of the three devices (null when the model did not load: the steps then run without visuals).
    const names = { fuel: 'gen_fuel', choke: 'gen_choke', cord: 'gen_cord', door: 'brk_door', lever: 'brk_lever', power: 'radio_power', knob: 'radio_tune' };
    this.parts = Object.fromEntries(Object.entries(names).map(([k, n]) => [k, scene.getObjectByName(n) ?? null]));
    this.base = Object.fromEntries(Object.entries(this.parts).map(([k, n]) => [k, n?.position.clone() ?? null]));

    // The radio's display: a small canvas redrawn only when its text changes. Tests (no DOM) get a plain panel.
    const canvas = globalThis.document?.createElement?.('canvas');
    if (canvas) Object.assign(canvas, { width: 192, height: 80 });
    this.ctx = canvas?.getContext?.('2d') ?? null;
    this.screenMaterial = new THREE.MeshBasicMaterial(this.ctx ? { map: new THREE.CanvasTexture(canvas) } : { color: 0x050805 });
    const screen = new THREE.Mesh(new THREE.PlaneGeometry(0.34, 0.14), this.screenMaterial);
    screen.position.set(1.85, 0.99, -0.1);
    screen.rotation.y = -Math.PI / 2;
    this.root.add(screen);
    this.reset();
  }

  reset() {
    this.doorState = 'closed'; // closed -> open (by the flag) -> shut (by the transmission) -> open
    this.angle = 0;
    this.addDoorCollider();
    this.genKnock = -1;
    this.genOn = this.breakerOn = this.powered = this.ended = false;
    this.powerTime = 0;
    this.script = -1;
    this.time = 0;
    this.pulses = [];
    this.lines = ['', ''];
    this.screenKey = null;
    this.hinge.rotation.y = 0;
    for (const m of this.tubes) m.color.copy(LAMP_OFF);
    this.breakerLamp.color.set(0x7a1a14);
    this.genLamp.color.set(0x7a1a14);
    this.genClock = 0;
    this.stage = {};
    this.genRunning = false;
    this.genAmp = 0;
    this.cordT = -1;
    this.sweepT = 0;
    this.pose = { fuel: 0, choke: 0, door: 0, lever: 0, power: 0 };
    for (const [id, [[verb, label]]] of Object.entries(STEPS)) Object.assign(this.points.get(id) ?? {}, { verb, label });
    this.applyPose(0);
    if (this.parts.cord) this.parts.cord.position.copy(this.base.cord);
    this.genEngine?.position.set(0, 0, 0);
    if (this.genFan) this.genFan.rotation.x = 0;
    this.drawScreen(false);
  }

  addDoorCollider() {
    if (!this.colliders.includes(this.doorBox)) this.colliders.push(this.doorBox);
  }

  removeDoorCollider() {
    const i = this.colliders.indexOf(this.doorBox);
    if (i >= 0) this.colliders.splice(i, 1);
  }

  event(name) {
    if (name === 'power') {
      this.powered = true;
      this.lines = ['STANDBY', 'CH 3'];
    } else if (name === 'transmission') {
      this.script = 0;
      this.time = 0;
    }
  }

  drawScreen(flash) {
    const key = `${this.powered}|${flash}|${this.lines}`;
    if (key === this.screenKey) return;
    this.screenKey = key;
    if (!this.ctx) return;
    const { ctx } = this;
    ctx.fillStyle = !this.powered ? '#050805' : flash ? '#9ab88a' : '#0c1a0c';
    ctx.fillRect(0, 0, 192, 80);
    if (this.powered) {
      ctx.fillStyle = flash ? '#050805' : '#8fdc8a';
      ctx.font = 'bold 26px monospace';
      ctx.fillText(this.lines[0], 10, 32);
      ctx.fillText(this.lines[1], 10, 66);
    }
    this.screenMaterial.map.needsUpdate = true;
  }

  update(dt, eye) {
    const has = (flag) => this.objectives.has(flag);
    if (has('c3.door') && this.doorState === 'closed') {
      this.doorState = 'open';
      this.removeDoorCollider();
    }
    if (has('c3.gen') && !this.genOn) {
      this.genOn = true;
      this.genKnock = GEN_KNOCK;
      this.genLamp.color.set(0x4aff6a);
    }
    if (has('c3.breaker') && !this.breakerOn) {
      this.breakerOn = true;
      this.breakerLamp.color.set(0x4aff6a);
    }
    this.syncFlags(has);
    if ((this.genOn || this.genRunning) && this.genEngine && this.genFan) {
      // Spins up and shudders over the first second and a half, then idles.
      const k = Math.min(1, (this.genClock += dt) / 1.5);
      this.genFan.rotation.x += dt * 40 * k;
      // Rough while the choke is still out, steadier once it is pushed in.
      this.genAmp += ((this.genOn ? GEN_AMP.steady : GEN_AMP.rough) - this.genAmp) * Math.min(1, dt * 4);
      this.genEngine.position.set(this.genAmp * k * Math.sin(this.genClock * 61), this.genAmp * 1.2 * k * Math.sin(this.genClock * 83), 0);
    }
    if (this.genKnock >= 0 && (this.genKnock -= dt) < 0) {
      this.genKnock = -1;
      this.ui.setCaption('One slow knock, on the back wall of the station. From the other side.');
    }

    if (has('c3.out') && !this.ended) {
      this.ended = true;
      this.ui.notify('End of Chapter Three', 'The Ranger Station');
    }
    if (this.script >= 0) this.runScript(dt, eye);
    const target = this.doorState === 'open' ? DOOR.open : 0;
    this.angle += (target - this.angle) * Math.min(1, DOOR.rate * dt);
    let jolt = 0;
    let flash = false;
    for (const p of this.pulses) {
      const k = this.time - p.at;
      if (k < 0 || k > 0.18) continue;
      if (p.kind === 'door') jolt = Math.sin(k * 70) * 0.012 * (1 - k / 0.18);
      else flash = true;
    }
    this.hinge.rotation.y = this.angle + jolt;

    if (this.powered) {
      this.powerTime += dt;
      const k = THREE.MathUtils.smoothstep(this.powerTime, 0.3, 1.6);
      const flicker = this.powerTime < 1.6 ? 0.5 + 0.5 * Math.sin(this.powerTime * 40) : 1;
      for (const m of this.tubes) m.color.copy(LAMP_OFF).lerp(LAMP_ON, k * flicker);
    }
    this.updateSweep(dt);
    this.applyPose(dt);
    this.drawScreen(flash);
  }

  /** A device whose flag is already set (Continue, or marked directly) sits on its last step. */
  syncFlags(has) {
    for (const [id, steps] of Object.entries(STEPS)) {
      if (!has(id) || (this.stage[id] ?? 0) >= steps.length - 1) continue;
      this.stage[id] = steps.length - 1;
      this.setPrompt(id);
    }
  }

  setPrompt(id) {
    const [verb, label] = STEPS[id][this.stage[id] ?? 0];
    Object.assign(this.points.get(id) ?? {}, { verb, label });
  }

  /** The dial's position in the sweep, 0..1; the signal is clear when it is within SWEEP.half of SWEEP.at. */
  dial() {
    return (this.sweepT / SWEEP.period) % 1;
  }

  /** E on a device point: does its next step and returns true, or false on the last step so the caller marks the flag. */
  use(p) {
    const steps = STEPS[p.id];
    const i = this.stage[p.id] ?? 0;
    if (!steps || i >= steps.length - 1) return false;
    if (p.id === 'c3.tune' && i === 1 && Math.abs(this.dial() - SWEEP.at) > SWEEP.half) {
      this.ui.setCaption('Only static.');
      return true;
    }
    this.stage[p.id] = i + 1;
    this.ui.setCaption(steps[i][2]);
    this.setPrompt(p.id);
    if (p.id === 'c3.gen') {
      if (i === 0) this.genLamp.color.set(0xffaa33);
      if (i === 2) {
        this.cordT = 0;
        this.genRunning = true;
      }
    }
    if (p.id === 'c3.tune' && i === 0) this.sweepT = 0;
    return true;
  }

  /** The radio's display while the dial sweeps: frequency and a signal bar, redrawn about 13 times a second. */
  updateSweep(dt) {
    const s = this.stage['c3.tune'] ?? 0;
    if (s !== 1 || this.script >= 0) return;
    this.sweepT += dt;
    const u = Math.floor(this.dial() * 40) / 40;
    const near = Math.max(0, 1 - Math.abs(u - SWEEP.at) / 0.4);
    this.lines = [(88 + 20 * u).toFixed(1), '#'.repeat(Math.round(near * 10)) || '-'];
  }

  /** Eases every moving part towards the pose the devices' state calls for. */
  applyPose(dt) {
    const { parts, base, pose } = this;
    const g = this.stage['c3.gen'] ?? 0;
    const tune = this.stage['c3.tune'] ?? 0;
    const choke = g === 2 || (g === 3 && !this.genOn);
    pose.fuel = ease(pose.fuel, g >= 1 ? 1 : 0, dt);
    pose.choke = ease(pose.choke, choke ? 1 : 0, dt);
    pose.door = ease(pose.door, (this.stage['c3.breaker'] ?? 0) >= 1 ? 1 : 0, dt);
    pose.lever = ease(pose.lever, this.breakerOn ? 1 : 0, dt);
    pose.power = ease(pose.power, tune >= 1 ? 1 : 0, dt);
    if (parts.fuel) parts.fuel.rotation.z = FUEL_ON * pose.fuel;
    if (parts.choke) parts.choke.position.x = base.choke.x + CHOKE_RUN * pose.choke;
    if (parts.door) parts.door.rotation.y = DOOR_OPEN * pose.door;
    if (parts.lever) parts.lever.rotation.x = (pose.lever * 2 - 1) * LEVER;
    if (parts.power) parts.power.rotation.z = (pose.power * 2 - 1) * POWER;
    if (parts.knob) parts.knob.rotation.x = (tune === 1 ? this.dial() : tune >= 2 ? SWEEP.at : 0) * 4;
    if (this.cordT >= 0) {
      // The handle comes out in 0.3 s and snaps back in 0.2 s.
      this.cordT += dt;
      const t = this.cordT;
      const pull = t < 0.3 ? t / 0.3 : Math.max(0, 1 - (t - 0.3) / 0.2);
      if (parts.cord) parts.cord.position.x = base.cord.x - 0.22 * pull;
      if (t > 0.5) this.cordT = -1;
    }
  }

  runScript(dt, eye) {
    this.time += dt;
    while (this.script < SCRIPT.length && this.time >= SCRIPT[this.script][0]) {
      const [, caption, lines, what] = SCRIPT[this.script++];
      this.ui.setCaption(caption);
      this.lines = lines;
      if (what === 'shut') this.doorState = 'shut';
      if (what === 'open') {
        this.doorState = 'open';
        this.removeDoorCollider();
      }
      if (what === 'radio' || what === 'door') for (let i = 0; i < 3; i++) this.pulses.push({ at: this.time + i * KNOCK_GAP, kind: what });
    }
    if (this.doorState === 'shut' && this.angle > DOOR.open * 0.05 && !this.colliders.includes(this.doorBox)) {
      // Slams into place only once the player is not standing in the doorway.
      const [dx, dz] = station(0.8, DOOR.z);
      if (Math.hypot(eye.x - dx, eye.z - dz) > 0.8) this.addDoorCollider();
      else this.doorState = 'open';
    }
    if (this.script >= SCRIPT.length && this.time > SCRIPT.at(-1)[0] + 2) {
      this.script = -1;
      this.mark('c3.heard');
    }
  }
}
