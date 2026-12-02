import * as THREE from 'three';
import { mergeGeometries } from 'three/addons/utils/BufferGeometryUtils.js';
import { createCollider } from '../world/collision.js';
import { SITES } from '../world/terrain.js';
import { AIM_HEIGHT, Watcher } from '../world/watcher.js';

// The road is the trail's southern leg, (12, 94) -> (14, 118); the fallen pine blocks it at z = 106.5.
// The camper's car stops just short of the pine, so the walk starts by climbing over it into the trailhead.
const ROAD_DIR = new THREE.Vector2(-2, -24).normalize(); // direction of travel, into the forest (north)
export const CAR_YAW = Math.atan2(-ROAD_DIR.x, -ROAD_DIR.y); // front is local -Z, like the camera
const CAR_STOP = new THREE.Vector2(12 + (2 * (110.8 - 94)) / 24, 110.8);
const DRIVE_DISTANCE = 45;
const CINEMATIC_FOG = 0.09; // thick enough to hide the world's edge behind the road
const CINEMATIC_FOV = 50;
const HEADLIGHT_INTENSITY = 55;

// Timeline in seconds. Every pose is a pure function of time, so skipping just jumps to the end.
const T = { drive: 10.5, cut1: 10.5, cut2: 14.5, doorOpen: 15.2, exit: 15.6, doorClose: 16.9, walk: 17.3, stand: 19.5, blend: 22.4, lightsOff: 23.6, end: 25.2 };

const smooth = (a, b, v) => {
  const t = Math.min(1, Math.max(0, (v - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

/** Car-local (lx, lz) at the parked spot to world (x, z). */
function parked(lx, lz) {
  const c = Math.cos(CAR_YAW), s = Math.sin(CAR_YAW);
  return [CAR_STOP.x + lx * c + lz * s, CAR_STOP.y - lx * s + lz * c];
}

/** Where control starts: beside the bonnet, facing the fallen pine and the trailhead beyond it. */
export const ROAD_SPAWN = parked(-0.75, -3.4); // in front of the left headlamp, where the camper stops

function tinted(geometry, color, matrix) {
  const g = geometry.toNonIndexed().applyMatrix4(matrix);
  geometry.dispose();
  g.deleteAttribute('uv');
  const c = new THREE.Color(color);
  const colors = new Float32Array(g.attributes.position.count * 3);
  for (let i = 0; i < colors.length; i += 3) c.toArray(colors, i);
  g.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  return g;
}

const at = (x, y, z, rz = 0) => new THREE.Matrix4().makeRotationZ(rz).setPosition(x, y, z);

/** A standing figure facing +Z: one merged mesh, plus optional fixed-size eye glints that ignore fog. No light, no collider. */
export function createFigure(color, { eyes = true, pack = false } = {}) {
  const parts = [
    tinted(new THREE.CapsuleGeometry(0.17, 1.25, 2, 6), color, at(0, 0.85, 0)),
    tinted(new THREE.SphereGeometry(0.13, 8, 6), color, at(0, 1.82, 0)),
    tinted(new THREE.CapsuleGeometry(0.045, 0.95, 2, 4), color, at(-0.24, 1.0, 0)),
    tinted(new THREE.CapsuleGeometry(0.045, 0.95, 2, 4), color, at(0.24, 1.0, 0)),
  ];
  if (pack) parts.push(tinted(new THREE.BoxGeometry(0.36, 0.5, 0.2), 0x3a3324, at(0, 1.2, -0.2)));
  const figure = new THREE.Group();
  figure.add(new THREE.Mesh(mergeGeometries(parts), new THREE.MeshLambertMaterial({ vertexColors: true })));
  if (eyes) {
    // Black on black is invisible at range: two glints give it away.
    const glints = new THREE.BufferGeometry().setAttribute('position', new THREE.Float32BufferAttribute([-0.05, 1.84, 0.12, 0.05, 1.84, 0.12], 3));
    figure.add(new THREE.Points(glints, new THREE.PointsMaterial({ color: 0xb8ab90, size: 1.6, sizeAttenuation: false, fog: false })));
  }
  return figure;
}

/** The camper's car: 5 draw calls and one spotlight standing in for both headlights. Front is local -Z. */
/** One piece of the shared Blender car (kit_car.glb, also the trailhead car), centred on x/z; `rest` sits it on y = 0, else centres y. */
function carPiece(models, name, rest, z = 0) {
  const source = models?.get('kitCar')?.getObjectByName(name);
  if (!source) return null;
  const piece = source.clone();
  piece.updateMatrixWorld(true);
  const box = new THREE.Box3().setFromObject(piece, true);
  const c = box.getCenter(new THREE.Vector3());
  piece.position.set(piece.position.x - c.x, piece.position.y - (rest ? box.min.y : c.y), piece.position.z - c.z + z);
  return piece;
}

function createCar(models) {
  const paint = 0x2b3238;
  const body = [
    tinted(new THREE.BoxGeometry(1.8, 0.75, 4.3), paint, at(0, 0.62, 0)),
    tinted(new THREE.BoxGeometry(1.6, 0.6, 2.2), 0x101316, at(0, 1.29, 0.25)),
    tinted(new THREE.BoxGeometry(1.84, 0.16, 0.12), 0x15171a, at(0, 0.4, -2.15)),
    tinted(new THREE.BoxGeometry(1.84, 0.16, 0.12), 0x15171a, at(0, 0.4, 2.15)),
  ];
  for (const [x, z] of [[-0.85, -1.35], [0.85, -1.35], [-0.85, 1.35], [0.85, 1.35]]) {
    body.push(tinted(new THREE.CylinderGeometry(0.33, 0.33, 0.25, 10), 0x0c0c0d, at(x, 0.33, z, Math.PI / 2)));
  }
  const car = new THREE.Group();
  car.rotation.order = 'YXZ'; // yaw, then pitch along the car's own axis
  const shell = carPiece(models, 'Car_Body', true) ?? new THREE.Mesh(mergeGeometries(body), new THREE.MeshLambertMaterial({ vertexColors: true }));
  car.add(shell);

  // Driver's door (left-hand drive) hinges at its front edge.
  const door = new THREE.Group();
  door.position.set(-0.92, 0.9, -0.85);
  const panel = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.62, 1.0), new THREE.MeshLambertMaterial({ color: paint }));
  panel.position.z = 0.5;
  door.add(carPiece(models, 'Car_Door', false, 0.5) ?? panel);
  car.add(door);

  const lamps = (z, w) => mergeGeometries([-0.6, 0.6].map((x) => new THREE.BoxGeometry(w, 0.13, 0.03).translate(x, 0.7, z)));
  const headlamps = new THREE.Mesh(lamps(-2.17, 0.34), new THREE.MeshBasicMaterial({ fog: false }));
  const taillamps = new THREE.Mesh(lamps(2.17, 0.3), new THREE.MeshBasicMaterial());

  // Faint additive cones: the beams catching the fog. Apex at the lamp, fading to nothing 16 m out.
  const beamGeometry = mergeGeometries([-0.6, 0.6].map((x) => new THREE.ConeGeometry(2.2, 16, 12, 1, true).rotateX(Math.PI / 2).translate(x, 0.7, -10.2)));
  const position = beamGeometry.attributes.position;
  const colors = new Float32Array(position.count * 3);
  for (let i = 0; i < position.count; i++) {
    const k = 0.035 * (1 + (position.getZ(i) + 2.2) / 16);
    colors.set([k, k * 0.95, k * 0.85], i * 3);
  }
  beamGeometry.setAttribute('color', new THREE.BufferAttribute(colors, 3));
  const beams = new THREE.Mesh(beamGeometry, new THREE.MeshBasicMaterial({
    vertexColors: true, blending: THREE.AdditiveBlending, depthWrite: false, transparent: true, side: THREE.DoubleSide, fog: false,
  }));

  // Stays in the scene at intensity 0 when off, so the light count (and every shader) never changes.
  const headlight = new THREE.SpotLight(0xfff0d8, 0, 34, 0.5, 0.55, 1.2);
  headlight.position.set(0, 0.75, -2.3);
  headlight.target.position.set(0, -0.6, -14);
  car.add(headlamps, taillamps, beams, headlight, headlight.target);
  return { car, door, headlamps, taillamps, beams, headlight };
}

/**
 * Opening cinematic: the car arrives through fog, stops at the fallen pine, the camper gets out and
 * looks at the forest, then the camera settles into the player's eyes. The car stays parked afterwards.
 */
export class Opening {
  constructor(scene, groundHeight, colliders, models) {
    this.scene = scene;
    this.ground = groundHeight;
    this.baseFog = scene.fog.density;
    Object.assign(this, createCar(models));
    this.camper = createFigure(0x2f3a2c, { eyes: false, pack: true });
    scene.add(this.car, this.camper);
    colliders.push(createCollider(CAR_STOP.x, CAR_STOP.y, 1.9, 4.4, CAR_YAW)); // the parked car is solid

    const v = (x, lift, z) => new THREE.Vector3(x, groundHeight(x, z) + lift, z);
    this.shots = {
      road: [v(12.0, 1.9, 99.2), v(12.3, 1.7, 100.0)],
      roadUp: v(13.0, 9, 114),
      roadDown: v(13.8, 0.6, 118),
      front: [v(17.6, 1.35, 104.6), v(17.2, 1.3, 104.9)],
      frontLook: v(13.2, 0.9, 110.2),
      // Raised, behind-right: looks down past the car's left flank, clear of the low pine at (10.6, 112.4).
      rear: [v(14.3, 3.4, 115.0), v(14.0, 3.0, 114.4)],
      rearLook: v(11.9, 1.1, 106.5),
    };
    this.look = new THREE.Vector3();
    this.rearQuaternion = new THREE.Quaternion();
    this.eye = { position: new THREE.Vector3(), quaternion: new THREE.Quaternion(), fov: 70 };
    this.reset();
  }

  get done() {
    return this.time >= T.end;
  }

  /** `camera` must already be at the player's first-person pose: that is where the last shot lands. */
  start(camera) {
    this.eye.position.copy(camera.position);
    this.eye.quaternion.copy(camera.quaternion);
    this.eye.fov = camera.fov;
    this.time = 0;
  }

  /** Resting state, used for the title screen, a skip and after the cinematic: parked, dark, camper gone, fog normal. */
  reset() {
    this.time = T.end;
    this.poseCar(T.end);
    this.camper.visible = false;
    this.scene.fog.density = this.baseFog;
  }

  /** Advances the cinematic; returns the black-fade opacity for the overlay. */
  update(dt, camera) {
    const t = (this.time = Math.min(T.end, this.time + dt));
    this.poseCar(t);
    this.poseCamper(t);
    this.poseCamera(t, camera);
    this.scene.fog.density = this.baseFog + (CINEMATIC_FOG - this.baseFog) * (1 - smooth(T.blend, T.end, t));
    const dip = (cut) => Math.max(0, 1 - Math.abs(t - cut) / 0.45);
    return Math.max(1 - smooth(0, 1.8, t), dip(T.cut1), dip(T.cut2));
  }

  poseCar(t) {
    const u = Math.min(1, t / T.drive);
    const back = DRIVE_DISTANCE * (1 - u) ** 2; // constant braking to a stop
    const x = CAR_STOP.x - ROAD_DIR.x * back;
    const z = CAR_STOP.y - ROAD_DIR.y * back;
    const front = this.ground(x + ROAD_DIR.x * 1.35, z + ROAD_DIR.y * 1.35);
    const rear = this.ground(x - ROAD_DIR.x * 1.35, z - ROAD_DIR.y * 1.35);
    const running = t < T.lightsOff;
    const idle = running && u >= 1 ? Math.sin(t * 70) * 0.004 : 0; // engine shudder once stopped
    this.car.position.set(x, (front + rear) / 2 + idle, z);
    this.car.rotation.set(Math.atan2(front - rear, 2.7), CAR_YAW, 0);

    const open = smooth(T.doorOpen, T.doorOpen + 0.7, t) * (1 - smooth(T.doorClose, T.doorClose + 0.4, t));
    this.door.rotation.y = -1.1 * open;

    this.headlight.intensity = running ? HEADLIGHT_INTENSITY : 0;
    this.beams.visible = running;
    this.headlamps.material.color.setHex(running ? 0xfff3d8 : 0x2a2822);
    this.taillamps.material.color.setHex(running ? 0x9a1810 : 0x2a0a08);
  }

  poseCamper(t) {
    const c = this.camper;
    c.visible = t >= T.exit && t < T.blend + (T.end - T.blend) * 0.45; // gone before the camera reaches its eyes
    if (!c.visible) return;
    // Out of the door facing away from the car, wait for it to shut, then walk up beside the bonnet and look at the trees.
    let lx, lz, yaw;
    if (t < T.walk) {
      [lx, lz, yaw] = [-0.7 - 0.65 * smooth(T.exit, T.exit + 0.7, t), 0.15, CAR_YAW - Math.PI / 2];
    } else {
      const k = Math.min(1, (t - T.walk) / (T.stand - T.walk));
      [lx, lz] = [-1.35 + 0.6 * k * k, 0.15 - 3.55 * k]; // swings in round the front corner into the beam
      yaw = CAR_YAW - Math.PI / 2 - (Math.PI / 2) * smooth(T.walk, T.walk + 0.6, t);
      yaw += 0.35 * Math.sin(Math.PI * smooth(T.stand + 0.6, T.blend, t)); // a slow look to the left, and back
    }
    const walking = t > T.walk && t < T.stand;
    const [x, z] = parked(lx, lz);
    c.position.set(x, this.ground(x, z) + (walking ? Math.abs(Math.sin(t * 7)) * 0.04 : 0), z);
    c.rotation.y = yaw;
  }

  poseCamera(t, camera) {
    const s = this.shots;
    let fov = CINEMATIC_FOV;
    if (t < T.cut1) {
      // From the trailhead: tilt down out of the trees as the headlights come through the fog.
      const u = t / T.cut1;
      camera.position.lerpVectors(s.road[0], s.road[1], u);
      this.look.lerpVectors(s.roadUp, s.roadDown, smooth(0.05, 0.55, u));
      this.look.lerp(this.car.position, smooth(0.6, 1, u) * 0.6);
      camera.lookAt(this.look);
    } else if (t < T.cut2) {
      camera.position.lerpVectors(s.front[0], s.front[1], (t - T.cut1) / (T.cut2 - T.cut1));
      camera.lookAt(s.frontLook);
    } else if (t < T.blend) {
      camera.position.lerpVectors(s.rear[0], s.rear[1], (t - T.cut2) / (T.blend - T.cut2));
      camera.lookAt(s.rearLook);
    } else {
      // Settle from the rear shot into the camper's eyes.
      const k = smooth(T.blend, T.end - 0.4, t);
      camera.position.copy(s.rear[1]);
      camera.lookAt(s.rearLook);
      this.rearQuaternion.copy(camera.quaternion);
      camera.position.lerp(this.eye.position, k);
      camera.quaternion.slerpQuaternions(this.rearQuaternion, this.eye.quaternion, k);
      fov += (this.eye.fov - fov) * k;
    }
    if (camera.fov !== fov) {
      camera.fov = fov;
      camera.updateProjectionMatrix();
    }
  }
}

// Optional sightings on the way to camp. Each happens once per session and never blocks arrival.
const ARRIVE_RADIUS = SITES.camp.r - 4;
const CROSSING = { trigger: [3, 73], from: [-13, 50.5], to: [2, 47.5], seconds: 2.6 };
const WATCHER = { trigger: [-2, 47], at: [13, 37], linger: 20, near: 10 };

/** The walk to camp: the arrival trigger, and something in the trees that is seen twice. */
export class Journey {
  /** `figure` is a Watcher; Game passes the GLB one, tests get the capsule stand-in. */
  constructor(scene, groundHeight, figure = new Watcher(createFigure(0x060606), { ground: groundHeight })) {
    this.ground = groundHeight;
    this.figure = figure;
    scene.add(this.figure);
    this.forward = new THREE.Vector3();
    this.toFigure = new THREE.Vector3();
    this.reset();
  }

  reset() {
    this.arrived = false;
    this.crossing = -1; // seconds since it started; -1 = not yet
    this.watching = -1;
    this.seen = 0;
    this.figure.visible = false;
  }

  /** Returns true on the frame the player first reaches the camp. */
  update(dt, player, camera) {
    const p = player.position;
    const near = ([x, z], r) => Math.hypot(p.x - x, p.z - z) < r;
    const crossingNow = this.crossing >= 0 && this.crossing < CROSSING.seconds;

    if (this.crossing < 0 && this.watching < 0 && near(CROSSING.trigger, 5)) {
      // Something runs across the trail far ahead: the straight path at the Run clip's own 5.9 m/s takes the ~2.6 s.
      this.crossing = 0;
      const [x, z] = CROSSING.from;
      this.figure.position.set(x, this.ground(x, z), z);
      this.figure.show('run', ...CROSSING.to);
    }
    if (this.crossing >= 0 && this.crossing < CROSSING.seconds) {
      this.crossing += dt;
      if (this.crossing >= CROSSING.seconds) this.figure.behave('hide');
    } else if (this.watching < 0 && !crossingNow && near(WATCHER.trigger, 6)) {
      this.watching = 0;
      const [x, z] = WATCHER.at;
      this.figure.position.set(x, this.ground(x, z), z);
      this.figure.show('watch', p.x, p.z);
    }

    if (this.watching >= 0 && this.figure.visible) {
      // It stands and stares; once seen, it is gone the moment the player looks away or comes close.
      this.watching += dt;
      this.figure.behave('watch', p.x, p.z);
      camera.getWorldDirection(this.forward);
      const f = this.figure.position;
      const e = camera.position;
      const inView = this.forward.dot(this.toFigure.set(f.x - e.x, f.y + AIM_HEIGHT - e.y, f.z - e.z).normalize()) > 0.8;
      if (inView) this.seen += dt;
      if ((this.seen > 1 && !inView) || near(WATCHER.at, WATCHER.near) || this.watching > WATCHER.linger) this.figure.behave('hide');
    }
    this.figure.update(dt);

    if (!this.arrived && near([SITES.camp.x, SITES.camp.z], ARRIVE_RADIUS)) return (this.arrived = true);
    return false;
  }
}
