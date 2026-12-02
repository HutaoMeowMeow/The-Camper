import { Footage } from './footage.js';

const SETTINGS_KEY = 'the-camper.settings';
// Defaults keep the game's original tuning: "High" quality is the old 1.5 pixel-ratio cap.
const DEFAULT_SETTINGS = { quality: 1.5, brightness: 1, sensitivity: 1, invertY: false };
const QUALITIES = [0.75, 1, 1.5];
const RANGES = { brightness: [0.6, 1.6], sensitivity: [0.25, 3] };

const SUBTITLES = {
  title: "The others left camp an hour ago. They haven't come back.",
  pause: 'Something is still breathing in the dark.',
};

/** Saved settings are untrusted (old versions, hand edits): unknown or out-of-range values fall back to defaults. */
function loadSettings() {
  const settings = { ...DEFAULT_SETTINGS };
  try {
    const saved = JSON.parse(localStorage.getItem(SETTINGS_KEY)) ?? {};
    for (const [key, [min, max]] of Object.entries(RANGES)) {
      const value = saved[key];
      if (Number.isFinite(value)) settings[key] = Math.min(max, Math.max(min, value)); // Number.isFinite rejects null, strings
    }
    if (QUALITIES.includes(saved.quality)) settings.quality = saved.quality;
    settings.invertY = saved.invertY === true;
  } catch {
    // Storage blocked (private mode) or corrupt: play with defaults.
  }
  return settings;
}

function saveSettings(settings) {
  try {
    localStorage.setItem(SETTINGS_KEY, JSON.stringify(settings));
  } catch {
    // Storage blocked: settings still apply for this session.
  }
}

/** Thin wrapper over the DOM overlays declared in index.html: loading screen, menus and HUD. */
export class UI {
  constructor() {
    const byId = (id) => {
      const el = document.getElementById(id);
      if (!el) throw new Error(`UI element #${id} is missing from index.html`);
      return el;
    };
    this.loading = byId('loading');
    this.loadingBar = byId('loading-bar');
    this.loadingStatus = byId('loading-status');
    this.loadingPercent = byId('loading-percent');
    this.menu = byId('menu');
    this.title = byId('menu-title');
    this.subtitle = byId('menu-subtitle');
    this.hint = byId('menu-hint');
    this.hud = byId('hud');
    this.flashlightStatus = byId('flashlight-status');
    this.flashlightState = byId('flashlight-state');
    this.caption = byId('caption');
    this.prompt = byId('prompt');
    this.promptText = byId('prompt-text');
    this.tracker = byId('tracker');
    this.trackerTitle = byId('tracker-title');
    this.trackerDetail = byId('tracker-detail');
    this.trackerProgress = byId('tracker-progress');
    this.notice = byId('notice');
    this.noticeLabel = byId('notice-label');
    this.noticeText = byId('notice-text');
    this.journalBody = byId('journal-body');
    this.notices = [];
    this.trackerKey = '';
    this.cinematic = byId('cinematic');
    this.fade = byId('fade');
    this.views = Object.fromEntries(['title', 'pause', 'settings', 'credits', 'journal', 'phone', 'footage', 'document'].map((name) => [name, byId(`view-${name}`)]));
    this.docTitle = byId('document-title');
    this.docBody = byId('document-body');
    this.footage = new Footage(byId('footage-canvas'), byId('footage-meta'), byId('footage-next'));
    this.form = this.views.settings;

    this.handlers = {};
    this.view = null;
    this.mode = 'title'; // the screen Back returns to: title or pause
    this.progress = 0;
    this.settings = loadSettings();
    this.writeSettings();

    // A page reload or hot reload starts from a fresh loading screen.
    this.loading.hidden = false;
    this.loading.classList.remove('is-done');
    this.menu.hidden = true;

    const signal = (this.abort = new AbortController()).signal;
    // Only real buttons act; clicks on the title, fog or background do nothing.
    this.menu.addEventListener('click', (e) => {
      const button = e.target.closest('button[data-action]');
      if (!button || button.disabled) return;
      const action = button.dataset.action;
      if (action === 'settings' || action === 'credits' || action === 'journal') this.show(action);
      else if (action === 'back') this.show(this.mode);
      else if (action === 'footageNext') this.footage.next();
      else this.handlers[action]?.();
    }, { signal });
    this.form.addEventListener('input', () => this.readSettings(), { signal });
    this.form.addEventListener('submit', (e) => e.preventDefault(), { signal });
    document.addEventListener('keydown', (e) => {
      if (e.code === 'Escape' && !this.menu.hidden && ['settings', 'credits', 'journal', 'phone', 'footage', 'document'].includes(this.view)) this.show(this.mode);
    }, { signal });
  }

  /** Menu buttons by data-action: new, resume, quit. */
  on(action, callback) {
    this.handlers[action] = callback;
  }

  onSettingsChange(callback) {
    this.handlers.settingsChange = callback;
  }

  /** Supplies the journal's contents each time it opens. */
  onJournal(callback) {
    this.handlers.journal = callback;
  }

  /** Progress never moves backwards, so parallel loaders can report out of order. */
  setLoading(fraction, status) {
    this.progress = Math.max(this.progress, Math.min(fraction, 1));
    const percent = `${Math.floor(this.progress * 100)}%`;
    this.loadingBar.style.width = percent;
    this.loadingPercent.textContent = percent;
    this.loadingStatus.textContent = status;
  }

  finishLoading() {
    this.setLoading(1, 'Ready');
    this.loading.classList.add('is-done');
    clearTimeout(this.loadingTimer);
    this.loadingTimer = setTimeout(() => { this.loading.hidden = true; }, 900); // after the CSS fade
  }

  /** A found page, shown by the 'document' view: a title and its lines. */
  setDocument({ title, lines }) {
    this.docTitle.textContent = title;
    this.docBody.replaceChildren(...lines.map((line) => Object.assign(document.createElement('p'), { textContent: line })));
  }

  /** title | pause | settings | credits | journal | phone | footage | document */
  show(view) {
    if (view === 'journal') this.renderJournal(this.handlers.journal());
    if (view === 'footage') this.footage.start();
    else this.footage.stop();
    if (view === 'title' || view === 'pause') {
      this.mode = view;
      this.subtitle.textContent = SUBTITLES[view];
      this.menu.classList.toggle('is-paused', view === 'pause');
    }
    this.view = view;
    // A page, the camera or the phone fills the panel on its own: no game title over it. Settings and journal also drop the subtitle for room on 720p.
    this.title.hidden = view === 'document' || view === 'footage' || view === 'phone';
    this.subtitle.hidden = this.title.hidden || view === 'settings' || view === 'journal';
    for (const [name, el] of Object.entries(this.views)) el.hidden = name !== view;
    clearTimeout(this.menuTimer);
    this.menu.classList.remove('is-leaving');
    this.menu.hidden = false;
    this.hud.hidden = true;
    this.setHint('');
    this.views[view].querySelector('button:not(:disabled), select')?.focus();
  }

  hideMenu() {
    this.footage.stop();
    this.menu.classList.add('is-leaving');
    this.hud.hidden = false;
    clearTimeout(this.menuTimer);
    this.menuTimer = setTimeout(() => { this.menu.hidden = true; }, 600); // after the CSS fade
  }

  setHint(message) {
    this.hint.textContent = message;
  }

  setFlashlight(on) {
    this.flashlightState.textContent = on ? 'ON' : 'OFF';
    this.flashlightStatus.classList.toggle('off', !on);
  }

  /** What the player sees or reads, low on screen; fades out on its own. '' clears it. */
  setCaption(text) {
    clearTimeout(this.captionTimer);
    this.caption.textContent = text;
    this.caption.classList.toggle('is-shown', text !== '');
    if (text) this.captionTimer = setTimeout(() => this.caption.classList.remove('is-shown'), 6000);
  }

  /** Contextual "E Examine ..." under the crosshair. '' hides it. */
  setPrompt(text) {
    this.promptText.textContent = text;
    this.prompt.hidden = !text;
  }

  /** Current objective, top left: bright when it changes, then it settles to a dim line. null hides it. */
  setTracker(view) {
    const key = view ? `${view.title}|${view.detail}|${view.progress}` : '';
    if (key === this.trackerKey) return;
    this.trackerKey = key;
    this.tracker.hidden = !view;
    clearTimeout(this.trackerTimer);
    if (!view) return;
    this.trackerTitle.textContent = view.title;
    this.trackerDetail.textContent = view.detail;
    this.trackerProgress.textContent = view.progress;
    this.tracker.classList.remove('is-fresh');
    void this.tracker.offsetWidth; // restart the CSS animation
    this.tracker.classList.add('is-fresh');
    this.trackerTimer = setTimeout(() => this.tracker.classList.remove('is-fresh'), 8000);
  }

  /** Brief "Objective completed" style line, top centre; queued so two in a row don't overwrite each other. */
  notify(label, text) {
    this.notices.push([label, text]);
    if (this.notices.length === 1) this.showNotice();
  }

  showNotice() {
    const [label, text] = this.notices[0];
    this.noticeLabel.textContent = label;
    this.noticeText.textContent = text;
    this.notice.classList.add('is-shown');
    this.noticeTimer = setTimeout(() => {
      this.notice.classList.remove('is-shown');
      this.noticeTimer = setTimeout(() => {
        this.notices.shift();
        if (this.notices.length) this.showNotice();
      }, 900); // after the CSS fade
    }, 3600);
  }

  /** Clears every objective line, prompt and caption (new game, back to title). */
  resetHud() {
    clearTimeout(this.noticeTimer);
    this.notices = [];
    this.notice.classList.remove('is-shown');
    this.setPrompt('');
    this.setTracker(null);
    this.setCaption('');
  }

  renderJournal({ current, optional, completed, discoveries }) {
    const body = this.journalBody;
    body.replaceChildren();
    const add = (tag, text, className) => {
      const el = document.createElement(tag);
      el.textContent = text;
      if (className) el.className = className;
      return body.appendChild(el);
    };
    const objective = (o) => {
      add('p', o.title, 'journal-title');
      if (!o.steps.length) return add('p', [o.detail, o.progress].filter(Boolean).join(' · '), 'journal-detail');
      const list = add('ul', '');
      for (const step of o.steps) {
        const item = list.appendChild(document.createElement('li'));
        item.textContent = step.text;
        item.classList.toggle('done', step.done);
      }
    };
    add('h3', 'Current');
    if (current) objective(current);
    else add('p', 'Nothing more to do here. For now.', 'journal-detail');
    if (optional.length) add('h3', 'Optional');
    optional.forEach(objective);
    if (discoveries.length) add('h3', 'Discoveries');
    for (const d of discoveries) {
      add('p', d.title, 'journal-title');
      add('p', d.text, 'journal-detail');
    }
    if (completed.length) add('h3', 'Completed');
    for (const title of completed) add('p', title, 'journal-done');
  }

  /** Letterbox bars and the skip hint; the HUD stays hidden while they're up. */
  setCinematic(on) {
    this.cinematic.hidden = !on;
    this.hud.hidden = on;
  }

  /** Capture jumpscare: a hard white-to-red flash that settles into a red vignette. Cut, not faded. */
  setScare(on) {
    this.fade.classList.toggle("scare", on);
    this.hud.classList.toggle("scared", on); // prompt, tracker, notice, caption and crosshair all go for the scare
  }

  /** Black overlay between cuts, 0 (clear) to 1 (black). */
  setFade(opacity) {
    this.fade.style.opacity = String(opacity);
  }

  showError(message) {
    this.loading.classList.add('is-done');
    for (const el of Object.values(this.views)) el.hidden = true;
    this.subtitle.textContent = message;
    this.title.hidden = this.subtitle.hidden = false;
    this.menu.classList.remove('is-leaving');
    this.menu.hidden = false;
    this.hud.hidden = true;
  }

  writeSettings() {
    const { elements } = this.form;
    elements.quality.value = String(this.settings.quality);
    elements.brightness.value = String(this.settings.brightness);
    elements.sensitivity.value = String(this.settings.sensitivity);
    elements.invertY.checked = this.settings.invertY;
    elements.brightnessOut.value = `${Math.round(this.settings.brightness * 100)}%`;
    elements.sensitivityOut.value = `${this.settings.sensitivity.toFixed(2)}×`;
  }

  readSettings() {
    const { elements } = this.form;
    this.settings = {
      quality: Number(elements.quality.value),
      brightness: Number(elements.brightness.value),
      sensitivity: Number(elements.sensitivity.value),
      invertY: elements.invertY.checked,
    };
    this.writeSettings();
    saveSettings(this.settings);
    this.handlers.settingsChange?.(this.settings);
  }

  dispose() {
    this.abort.abort();
    this.footage.stop();
    clearTimeout(this.loadingTimer);
    clearTimeout(this.menuTimer);
    clearTimeout(this.captionTimer);
    clearTimeout(this.trackerTimer);
    clearTimeout(this.noticeTimer);
  }
}
