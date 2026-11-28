export const LOCKED = 'locked';
export const ACTIVE = 'active';
export const COMPLETED = 'completed';

/**
 * Objective states driven by facts ("flags") the game records: places reached, things examined.
 * No DOM, no Three.js: definitions come in, events come out.
 *
 * Definition: { id, title, optional?, hint?, requires?: [ids], unlockedBy?: [flags], need?, event?, steps: [{ text, flags }] }
 * A step is done when any of its flags is known; the objective completes when `need` steps (default: all) are done.
 */
export class ObjectiveManager {
  constructor(definitions) {
    this.definitions = definitions;
    this.reset();
  }

  reset() {
    this.flags = new Set();
    this.states = new Map(this.definitions.map((d) => [d.id, LOCKED]));
    this.events = [];
  }

  state(id) {
    return this.states.get(id);
  }

  has(flag) {
    return this.flags.has(flag);
  }

  /** Records a fact. Returns false if it was already known, so nothing can count twice. */
  mark(flag) {
    if (this.flags.has(flag)) return false;
    this.flags.add(flag);
    this.evaluate();
    return true;
  }

  /** Unlocks and completes until nothing changes; an objective whose steps were already done completes at once. */
  evaluate() {
    for (let changed = true; changed;) {
      changed = false;
      for (const d of this.definitions) {
        const state = this.states.get(d.id);
        if (state === LOCKED && this.unlocked(d)) this.set(d, ACTIVE, 'activated');
        else if (state === ACTIVE && this.progress(d).done >= this.progress(d).need) this.set(d, COMPLETED, 'completed');
        else continue;
        changed = true;
      }
    }
  }

  set(d, state, type) {
    this.states.set(d.id, state);
    this.events.push({ type, objective: d });
  }

  unlocked(d) {
    return (d.requires ?? []).every((id) => this.states.get(id) === COMPLETED) && (!d.unlockedBy || d.unlockedBy.some((f) => this.flags.has(f)));
  }

  stepDone(step) {
    return step.flags.some((f) => this.flags.has(f));
  }

  progress(d) {
    return { done: d.steps.filter((s) => this.stepDone(s)).length, need: d.need ?? d.steps.length };
  }

  /** Activations and completions since the last call, in order. */
  takeEvents() {
    return this.events.splice(0);
  }

  /** The first active main objective, shaped for the HUD; null when there is none. */
  current() {
    const d = this.definitions.find((o) => !o.optional && this.states.get(o.id) === ACTIVE);
    return d ? this.view(d) : null;
  }

  view(d) {
    const { done, need } = this.progress(d);
    return {
      title: d.title,
      detail: d.hint ?? d.steps.find((s) => !this.stepDone(s))?.text ?? '',
      progress: need > 1 ? `${done} / ${need}` : '',
      // Pick-any objectives keep their list hidden so the journal doesn't read as a checklist of clues.
      steps: need === d.steps.length && need > 1 ? d.steps.map((s) => ({ text: s.text, done: this.stepDone(s) })) : [],
    };
  }

  journal() {
    const of = (optional, state) => this.definitions.filter((d) => !!d.optional === optional && this.states.get(d.id) === state);
    return {
      current: this.current(),
      optional: of(true, ACTIVE).map((d) => this.view(d)),
      completed: this.definitions.filter((d) => this.states.get(d.id) === COMPLETED).map((d) => d.title),
    };
  }
}
