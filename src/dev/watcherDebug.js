import * as THREE from 'three';
import { WatcherAI, POLICIES } from '../world/watcherAI.js';

const f1 = (n) => (Number.isFinite(n) ? n.toFixed(1) : '-');

/**
 * Dev builds only (Game imports it behind import.meta.env.DEV, so production never bundles it).
 * From the console: __watcherAI.spawn('hunt' | 'stalk' | 'observe', x?, z?), __watcherAI.despawn().
 * Backquote (`) toggles the readout.
 */
export class WatcherDebug {
  constructor(scene, makeWatcher, colliders, ground) {
    Object.assign(this, { scene, makeWatcher, colliders, ground });
    this.ai = null;
    this.camera = null;
    this.forward = new THREE.Vector3();
    this.refreshIn = 0;
    this.panel = document.createElement('pre');
    Object.assign(this.panel.style, {
      position: 'fixed', top: '8px', left: '8px', margin: '0', padding: '6px 8px', zIndex: '9999', pointerEvents: 'none',
      font: '11px/1.4 monospace', color: '#9f9', background: 'rgba(0,0,0,0.65)', display: 'none',
    });
    document.body.append(this.panel);
    this.onKey = (e) => {
      if (e.code === 'Backquote' && !e.repeat) this.panel.style.display = this.panel.style.display === 'none' ? '' : 'none';
    };
    window.addEventListener('keydown', this.onKey);
    window.__watcherAI = this;
  }

  /** One AI Watcher at a time: a new spawn replaces the old one. Default: 25 m ahead of the player, facing them. */
  spawn(policy = 'hunt', x, z) {
    this.despawn();
    const eye = this.camera?.position ?? new THREE.Vector3();
    if (x === undefined) {
      this.camera?.getWorldDirection(this.forward);
      x = eye.x + this.forward.x * 25;
      z = eye.z + this.forward.z * 25;
    }
    const watcher = this.makeWatcher();
    watcher.position.set(x, this.ground(x, z), z);
    watcher.show('watch', eye.x, eye.z);
    this.scene.add(watcher);
    this.ai = new WatcherAI(watcher, { colliders: this.colliders, ground: this.ground, policy: POLICIES[policy] ?? POLICIES.hunt });
    this.policyName = POLICIES[policy] ? policy : 'hunt';
    return this.ai;
  }

  despawn() {
    if (!this.ai) return;
    this.scene.remove(this.ai.watcher);
    this.ai.watcher.dispose();
    this.ai = null;
    this.panel.textContent = '';
  }

  update(dt, camera) {
    this.camera = camera;
    if (!this.ai) return;
    camera.getWorldDirection(this.forward);
    this.ai.update(dt, camera.position, this.forward);
    if ((this.refreshIn -= dt) > 0 || this.panel.style.display === 'none') return;
    this.refreshIn = 0.2;
    const a = this.ai;
    const w = a.watcher;
    const k = a.lastKnown;
    this.panel.textContent = [
      `Watcher AI [${this.policyName}]  ${a.state}  ${f1(a.time)} s`,
      `awareness ${a.awareness.toFixed(2)}  distance ${f1(a.distance)} m`,
      `inRange ${a.inRange}  inFov ${a.inFov}  clear ${a.clear}`,
      `seen ${a.seen} (${f1(a.sinceSeen)} s ago)  watched ${a.watched}  frozen ${a.frozen}`,
      `lastKnown ${a.known ? `${f1(k.x)}, ${f1(k.z)}` : '-'}  target ${f1(a.target.x)}, ${f1(a.target.z)}`,
      `behaviour ${w.state}  stuck ${w.stuck}  at ${f1(w.position.x)}, ${f1(w.position.z)}`,
    ].join('\n');
  }

  reset() {
    this.despawn();
  }

  dispose() {
    this.despawn();
    this.panel.remove();
    window.removeEventListener('keydown', this.onKey);
    if (window.__watcherAI === this) delete window.__watcherAI;
  }
}
