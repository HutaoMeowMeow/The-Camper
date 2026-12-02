import * as THREE from 'three';
import { Renderer } from './Renderer.js';
import { Forest } from '../world/Forest.js';
import { PlayerController } from '../player/PlayerController.js';
import { Flashlight } from '../player/Flashlight.js';
import { Opening, Journey, createFigure, ROAD_SPAWN, CAR_YAW } from './Opening.js';
import { Chapter } from './Chapter.js';
import { Watcher, precompile } from '../world/watcher.js';
import { Hiding } from '../player/Hiding.js';

// Caps a single step after hitches so the player can't tunnel through 0.2 m walls.
const MAX_FRAME_DELTA = 0.05;

// Title screen: a slow drifting shot across the camp (x, z; eye height above ground), and where the figure stands.
const TITLE_SHOT = { from: [-9, 9], eye: 1.5, to: [3, 0.9, -4], drift: [0.6, 0.45], watcher: [15, -9] };

/** Owns the scene, the game state (title / cinematic / playing / paused) and the animation loop. */
export class Game {
  constructor(container, ui, models) {
    this.ui = ui;
    this.state = 'title';
    this.resumeState = 'playing'; // what Resume returns to: the cinematic or the walk

    this.renderer = new Renderer(container);
    this.scene = new THREE.Scene();
    this.environment = new Forest(this.scene, models);

    const camera = this.renderer.camera;
    this.scene.add(camera); // needed so the camera-mounted flashlight renders
    this.player = new PlayerController(camera, this.environment.colliders, this.environment.spawn, this.environment.groundHeight);
    this.flashlight = new Flashlight(camera);
    this.flashlight.set(false); // the title shot is lit by the fire alone

    const ground = this.environment.groundHeight;
    const [fx, fz] = TITLE_SHOT.from;
    this.titleFrom = new THREE.Vector3(fx, ground(fx, fz) + TITLE_SHOT.eye, fz);
    this.titleTo = new THREE.Vector3(...TITLE_SHOT.to);
    // One GLB load; each appearance gets its own skinned clone and mixer. The capsule stands in if the GLB failed.
    const watcherModel = models.get('watcher');
    const watcher = (colliders) => new Watcher(watcherModel ?? createFigure(0x060606), { light: this.flashlight.light, ground, colliders });
    const [wx, wz] = TITLE_SHOT.watcher;
    // Menu-only figure at the tree line, hidden during play.
    this.watcher = watcher();
    this.watcher.position.set(wx, ground(wx, wz), wz);
    this.watcher.lookAt(fx, this.watcher.position.y, fz);
    this.scene.add(this.watcher);

    // New Game starts on the road: the opening cinematic, then the walk to camp.
    this.opening = new Opening(this.scene, ground, this.environment.colliders, models);
    this.journey = new Journey(this.scene, ground, watcher());
    this.roadSpawn = new THREE.Vector3(ROAD_SPAWN[0], ground(...ROAD_SPAWN), ROAD_SPAWN[1]);
    this.hiding = new Hiding(camera, this.player, this.flashlight, ui, ground);
    // After Opening adds the car's collider. The figure gets colliders: in chapter two it moves on its own.
    this.chapter = new Chapter(this.scene, ground, this.environment.colliders, this.environment, ui, watcher(this.environment.colliders), this.hiding);
    // The phone and the footage open over the pause menu, so the world stops while they are looked at.
    this.chapter.openView = (name) => {
      this.requestedView = name;
      document.exitPointerLock();
    };

    this.timer = new THREE.Timer();
    this.timer.connect(document); // ignores time spent in a hidden tab

    const signal = (this.abort = new AbortController()).signal;
    // Dev builds only: an AI-driven Watcher on demand and its state readout (src/dev/watcherDebug.js). Vite drops this in production.
    if (import.meta.env?.DEV) {
      import('../dev/watcherDebug.js').then(({ WatcherDebug }) => {
        if (!signal.aborted) this.debug = new WatcherDebug(this.scene, () => watcher(this.environment.colliders), this.environment.colliders, ground);
      });
    }
    // New Game and Resume both need a click to capture the mouse; the lock change decides which one it was.
    ui.on('new', () => this.requestPointerLock());
    ui.on('resume', () => this.requestPointerLock());
    ui.on('quit', () => this.quitToTitle());
    ui.onJournal(() => this.chapter.journal());
    ui.onSettingsChange((settings) => this.applySettings(settings));
    this.applySettings(ui.settings);
    document.addEventListener('pointerlockchange', () => this.onPointerLockChange(), { signal });
    document.addEventListener('pointerlockerror', () => this.ui.setHint('The browser blocked mouse capture. Wait a moment and try again.'), { signal });
    document.addEventListener('keydown', (e) => this.onKeyDown(e), { signal });
    // Ctrl+W closes the tab and can't be blocked, so crouch-walking could quit the game.
    window.addEventListener('beforeunload', (e) => { if (this.state !== 'title') e.preventDefault(); }, { signal });

    this.renderer.webgl.compile(this.scene, camera); // compile shaders up front, not on first sight
    this.renderer.webgl.setAnimationLoop((time) => this.frame(time));
  }

  /** Main.js awaits this while loading: the Watchers' shaders, geometry and bones, so the first sighting doesn't hitch. */
  async warmUp() {
    try {
      for (const w of [this.watcher, this.journey.figure, this.chapter.figure]) await precompile(this.renderer.webgl, w, this.renderer.camera, this.scene);
    } catch (error) {
      console.warn('Watcher warm-up failed; its first sighting may hitch.', error);
    }
  }

  requestPointerLock() {
    this.ui.setHint('');
    // Chrome returns a promise that rejects on failure; 'pointerlockerror' reports it to the player.
    Promise.resolve(this.renderer.canvas.requestPointerLock()).catch(() => {});
  }

  applySettings(settings) {
    this.renderer.configure(settings);
    this.player.sensitivity = settings.sensitivity;
    this.player.invertY = settings.invertY;
  }

  /** Fresh session: the opening cinematic. The world itself is built once and kept. */
  startCinematic() {
    this.watcher.visible = false;
    this.journey.reset();
    this.flashlight.set(false);
    this.player.reset(this.roadSpawn, CAR_YAW); // puts the camera at the eye pose the cinematic ends on
    this.opening.start(this.renderer.camera);
    this.state = 'cinematic';
    this.chapter.reset();
    this.debug?.reset();
    this.ui.setCinematic(true);
  }

  /** Control starts beside the car, whether the cinematic finished or was skipped. Never moves the player on. */
  beginJourney() {
    this.opening.reset();
    this.player.reset(this.roadSpawn, CAR_YAW);
    this.flashlight.reset(CAR_YAW);
    this.ui.setFlashlight(true);
    this.ui.setFade(0);
    this.ui.setCinematic(false);
    this.state = 'playing';
    this.player.setEnabled(true);
    this.chapter.start();
  }

  quitToTitle() {
    this.state = 'title';
    this.opening.reset();
    this.journey.reset();
    this.chapter.reset();
    this.debug?.reset();
    this.flashlight.set(false);
    this.watcher.visible = true;
    const camera = this.renderer.camera;
    camera.fov = this.player.baseFov; // quitting mid-cinematic or mid-sprint leaves a different one
    camera.updateProjectionMatrix();
    this.ui.setFade(0);
    this.ui.setCinematic(false);
    this.ui.show('title');
  }

  /** Slow sideways drift and a faint breathing bob, recomputed from time so it never accumulates. */
  updateTitleCamera(time) {
    const camera = this.renderer.camera;
    const [side, bob] = TITLE_SHOT.drift;
    camera.position.copy(this.titleFrom);
    camera.position.x += Math.sin(time * 0.06) * side;
    camera.position.z += Math.sin(time * 0.06) * side * 0.5;
    camera.position.y += Math.sin(time * 0.37) * 0.02 * bob;
    camera.lookAt(this.titleTo);
  }

  onPointerLockChange() {
    if (document.pointerLockElement === this.renderer.canvas) {
      if (this.state !== 'title' && this.state !== 'paused') return; // already running
      this.ui.hideMenu();
      if (this.state === 'title') return this.startCinematic();
      this.state = this.resumeState;
      this.player.setEnabled(this.state === 'playing' && !this.hiding.active);
      this.ui.setCinematic(this.state === 'cinematic');
      if (this.chapter.viewing) this.chapter.closeView();
    } else if (this.state === 'playing' || this.state === 'cinematic') {
      // Esc (or alt-tab) released the mouse; the cinematic clock stops with it.
      this.resumeState = this.state;
      this.state = 'paused';
      this.player.setEnabled(false);
      this.ui.setCinematic(false);
      this.ui.show('pause');
      if (this.requestedView) this.ui.show(this.requestedView);
    }
    this.requestedView = null;
  }

  onKeyDown(e) {
    if (this.state === 'cinematic' && (e.code === 'Space' || e.code === 'Enter')) {
      e.preventDefault();
      if (!e.repeat) this.beginJourney();
      return;
    }
    if (this.state === 'paused' && e.code === 'KeyJ' && !e.repeat) {
      // J closes the journal straight back into the game (a key press counts as the gesture pointer lock needs).
      if (this.ui.view === 'journal') this.requestPointerLock();
      else if (this.ui.mode === 'pause') this.ui.show('journal');
      return;
    }
    if (this.state === 'paused' && e.code === 'KeyE' && !e.repeat && ['phone', 'footage', 'document'].includes(this.ui.view)) {
      this.requestPointerLock(); // E puts the phone or camera down, straight back into the game
      return;
    }
    if (this.state !== 'playing') return;
    if (e.code === 'KeyF' && !e.repeat && !this.hiding.active) this.ui.setFlashlight(this.flashlight.toggle());
    if (e.code === 'KeyE' && !e.repeat) this.chapter.interact();
    if (e.code === 'KeyJ' && !e.repeat) {
      // The journal opens over the pause menu, so the world stops while it is read.
      this.requestedView = 'journal';
      document.exitPointerLock();
    }
    // Swallow browser shortcuts (Ctrl+S, Ctrl+D, ...) triggered while crouching.
    if (e.ctrlKey || e.code === 'Space') e.preventDefault();
  }

  frame(timestamp) {
    this.timer.update(timestamp);
    const dt = Math.min(this.timer.getDelta(), MAX_FRAME_DELTA);
    if (this.state === 'title') {
      this.updateTitleCamera(this.timer.getElapsed());
      this.watcher.update(dt);
    }
    this.environment.update(this.timer.getElapsed(), this.renderer.camera);

    if (this.state === 'cinematic' && dt > 0) {
      this.ui.setFade(this.opening.update(dt, this.renderer.camera));
      if (this.opening.done) this.beginJourney();
    }
    if (this.state === 'playing' && dt > 0) {
      if (this.hiding.active) this.hiding.update(dt); // drives the camera; the body stays put
      else this.player.update(dt);
      this.flashlight.update(dt, this.player.yaw, this.player.pitch);
      if (this.journey.update(dt, this.player, this.renderer.camera)) this.chapter.mark('camp.reached');
      this.chapter.update(dt, this.renderer.camera);
      this.debug?.update(dt, this.renderer.camera);
    }
    this.renderer.render(this.scene);
  }

  dispose() {
    this.abort.abort();
    this.renderer.webgl.setAnimationLoop(null);
    if (document.pointerLockElement) document.exitPointerLock();
    this.player.dispose();
    this.hiding.dispose();
    this.timer.dispose();
    this.debug?.dispose();

    this.scene.traverse((object) => {
      object.geometry?.dispose();
      for (const material of [].concat(object.material ?? [])) {
        material.map?.dispose();
        material.dispose();
      }
      if (object !== this.scene) object.dispose?.(); // InstancedMesh attributes, light shadow maps
    });
    this.renderer.dispose();
  }
}
