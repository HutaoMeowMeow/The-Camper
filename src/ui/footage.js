// Eli's camera: five short clips drawn on a 2D canvas, no video files. Grainy green night-vision, timestamped.
// Each clip's draw(ctx, t) gets the seconds into the clip.

const W = 480;
const H = 270;
const HORIZON = 150;

// Fixed tree line: [x, width, top] for the far trunks and the nearer ones that can hide things.
const FAR = Array.from({ length: 22 }, (_, i) => [i * 23 + ((i * 37) % 13), 4 + ((i * 7) % 5), 40 + ((i * 29) % 50)]);
const NEAR = [[30, 16, 0], [118, 11, 10], [205, 9, 25], [262, 12, 5], [338, 10, 18], [402, 14, 0], [455, 12, 8]];

const CLIPS = [
  { at: [23, 41, 7], len: 5, text: 'All three of them at the fire: Sam, Eli, Nora. Nothing wrong yet.', draw: (c, t) => camp(c, t, { seated: 3 }) },
  { at: [0, 12, 40], len: 5, text: 'Sam stands and stares north, into the trees. Something pale is standing between them.', draw: (c, t) => camp(c, t, { seated: 2, standing: true, pale: true }) },
  { at: [0, 26, 3], len: 6, text: 'Sam walks out with the lantern. Behind the trunks, something tall keeps pace with him.', draw: (c, t) => camp(c, t, { seated: 2, walker: t / 6 }) },
  { at: [0, 39, 51], len: 5, text: 'Nobody at the fire. Something crosses right past the lens, taller than the tents.', draw: (c, t) => camp(c, t, { seated: 0, fire: 0.5, crosser: t / 5 }) },
  { at: [0, 51, 18], len: 7, hold: true, text: 'The camera is lifted higher than anyone could hold it, carried, and set down facing north.', draw: carried },
];

/** Tom Avery's tape, 1994: how it lures. Same camcorder look as Eli's camera; the voices are the captions (no audio). */
export const TAPE = [
  { at: [21, 4, 10], len: 5, text: 'Four of them at this fire: Lena, Chris, Kate and Tom, who holds the camera. Someone is laughing.', draw: (c, t) => camp(c, t, { seated: 3 }) },
  { at: [21, 9, 40], len: 5, text: 'A woman’s voice, out in the trees: "Lena! Over here!" Lena turns toward it. She is already sitting beside Tom.', draw: (c, t) => camp(c, t, { seated: 3, pale: true }) },
  { at: [21, 10, 2], len: 5, text: 'Tom, very quiet: "That’s you. That’s your voice." The camera swings to Kate, staring at the dark between the trunks.', draw: (c, t) => camp(c, t, { seated: 2, standing: true, pale: true }) },
  { at: [21, 10, 31], len: 7, hold: true, text: 'Kate, almost silent: "Is that my voice?" Out in the trees, something tall is standing very still. The tape runs on, and the camp has gone quiet.', draw: carried },
];

export class Footage {
  constructor(canvas, meta, next) {
    Object.assign(this, { canvas, meta, nextButton: next }); // not `next`: that would hide the next() method
    this.ctx = canvas.getContext('2d');
    canvas.width = W;
    canvas.height = H;
    // Scanlines and vignette drawn once, laid over every frame.
    this.overlay = document.createElement('canvas');
    this.overlay.width = W;
    this.overlay.height = H;
    const o = this.overlay.getContext('2d');
    o.fillStyle = 'rgba(0,0,0,0.22)';
    for (let y = 0; y < H; y += 3) o.fillRect(0, y, W, 1);
    const v = o.createRadialGradient(W / 2, H / 2, H * 0.35, W / 2, H / 2, W * 0.62);
    v.addColorStop(0, 'rgba(0,0,0,0)');
    v.addColorStop(1, 'rgba(0,0,0,0.75)');
    o.fillStyle = v;
    o.fillRect(0, 0, W, H);
    this.frame = (now) => this.draw(now);
    this.raf = 0;
    this.index = 0;
    this.finished = false;
    this.load('eli');
  }

  /** Which reel the viewer plays: Eli's camera (default) or Tom's tape. */
  load(kind) {
    const tape = kind === 'tape';
    this.clips = tape ? TAPE : CLIPS;
    this.label = tape ? 'TAPE  1994' : 'CAM  ELI';
    const heading = tape ? "Tom's tape" : "Eli's camera";
    const view = this.canvas.closest('section');
    view.setAttribute('aria-label', heading);
    view.querySelector('h2').textContent = heading;
  }

  /** From the first clip. `finished` stays false until the last clip has been reached. */
  start() {
    this.stop();
    this.finished = false;
    this.show(0);
    this.raf = requestAnimationFrame(this.frame);
  }

  stop() {
    cancelAnimationFrame(this.raf);
    this.raf = 0;
  }

  next() {
    if (this.index < this.clips.length - 1) this.show(this.index + 1);
  }

  show(index) {
    this.index = index;
    this.began = performance.now();
    const last = index === this.clips.length - 1;
    if (last) this.finished = true;
    this.meta.textContent = `Clip ${index + 1} of ${this.clips.length}. ${this.clips[index].text}`;
    const hadFocus = document.activeElement === this.nextButton;
    this.nextButton.disabled = last;
    if (last && hadFocus) this.nextButton.nextElementSibling?.focus(); // Close, so the keyboard isn't left on a dead button
  }

  draw(now) {
    this.raf = requestAnimationFrame(this.frame);
    const clip = this.clips[this.index];
    const elapsed = (now - this.began) / 1000;
    const t = clip.hold ? Math.min(elapsed, clip.len) : elapsed % clip.len;
    const c = this.ctx;
    c.save();
    c.fillStyle = '#000';
    c.fillRect(0, 0, W, H);
    // Tripod wobble on every clip; the clips add their own on top.
    c.translate(Math.sin(now * 0.0021) * 1.2 + (Math.random() - 0.5) * 0.8, Math.cos(now * 0.0017) * 0.8);
    clip.draw(c, t);
    c.restore();
    // Night-vision tint, grain, lines, then the camera's own readout.
    c.globalCompositeOperation = 'multiply';
    c.fillStyle = '#7dff9a';
    c.fillRect(0, 0, W, H);
    c.globalCompositeOperation = 'source-over';
    c.fillStyle = 'rgba(190,255,200,0.12)';
    for (let i = 0; i < 160; i++) c.fillRect(Math.random() * W, Math.random() * H, 1 + Math.random(), 1);
    if (Math.random() < 0.04) c.fillRect(0, Math.random() * H, W, 1 + Math.random() * 2); // tracking glitch
    c.drawImage(this.overlay, 0, 0);
    c.font = '13px ui-monospace, Consolas, monospace';
    c.fillStyle = '#cfe8cf';
    c.fillText(stamp(clip.at, elapsed), 14, H - 14);
    c.fillText(this.label, W - 82, H - 14);
    c.fillText('REC', 32, 25);
    if (Math.floor(now / 600) % 2) {
      c.fillStyle = '#ff3b2a';
      c.beginPath();
      c.arc(20, 20, 5, 0, Math.PI * 2);
      c.fill();
    }
  }
}

function stamp([h, m, s], elapsed) {
  const total = h * 3600 + m * 60 + s + Math.floor(elapsed);
  const pad = (n) => String(n).padStart(2, '0');
  return `${pad(Math.floor(total / 3600) % 24)}:${pad(Math.floor(total / 60) % 60)}:${pad(total % 60)}`;
}

function ground(c) {
  const g = c.createLinearGradient(0, HORIZON - 30, 0, H);
  g.addColorStop(0, '#101010');
  g.addColorStop(1, '#2a2a2a');
  c.fillStyle = g;
  c.fillRect(-60, HORIZON - 30, W + 120, H);
  c.fillStyle = '#060606';
  c.fillRect(-60, -60, W + 120, HORIZON + 50);
}

function trunks(c, list, shade, offset = 0) {
  c.fillStyle = shade;
  const span = W + 40;
  for (const [x, w, top] of list) c.fillRect((((x + offset) % span) + span) % span - 20, top, w, HORIZON + 10 - top);
}

/** A person seen from behind: head and body. */
function person(c, x, y, h, shade) {
  c.fillStyle = shade;
  c.beginPath();
  c.ellipse(x, y - h * 0.86, h * 0.11, h * 0.12, 0, 0, Math.PI * 2);
  c.fill();
  c.fillRect(x - h * 0.15, y - h * 0.74, h * 0.3, h * 0.74);
}

/** It: too tall, too thin, arms past its knees. */
function tall(c, x, y, h, shade, alpha = 1) {
  c.globalAlpha = alpha;
  c.fillStyle = shade;
  c.beginPath();
  c.ellipse(x, y - h * 0.93, h * 0.035, h * 0.06, 0, 0, Math.PI * 2);
  c.fill();
  c.fillRect(x - h * 0.04, y - h * 0.86, h * 0.08, h * 0.5);
  c.fillRect(x - h * 0.07, y - h * 0.84, h * 0.02, h * 0.6);
  c.fillRect(x + h * 0.05, y - h * 0.84, h * 0.02, h * 0.6);
  c.fillRect(x - h * 0.035, y - h * 0.36, h * 0.025, h * 0.36);
  c.fillRect(x + h * 0.01, y - h * 0.36, h * 0.025, h * 0.36);
  c.globalAlpha = 1;
}

function tent(c, x, y, w, h, shade) {
  c.fillStyle = shade;
  c.beginPath();
  c.moveTo(x - w / 2, y);
  c.lineTo(x, y - h);
  c.lineTo(x + w / 2, y);
  c.fill();
}

/** The camp from Eli's tripod: tree line behind, fire in the middle, tents either side. */
function camp(c, t, { seated, standing = false, pale = false, walker = -1, crosser = -1, fire = 1 }) {
  ground(c);
  trunks(c, FAR, '#1a1a1a');
  if (pale) tall(c, 330, HORIZON + 4, 70, '#bdbdbd', 0.32 + Math.sin(t * 1.3) * 0.04);
  // What keeps pace with Sam walks behind the nearer trunks, so it is only glimpsed between them.
  if (walker >= 0) tall(c, 470 - walker * 150, HORIZON + 6, 92, '#030303');
  trunks(c, NEAR, '#0b0b0b');
  tent(c, 92, 205, 110, 62, '#3c3c3c');
  tent(c, 392, 198, 96, 56, '#333333');
  const flicker = fire * (0.75 + Math.sin(t * 17) * 0.1 + Math.random() * 0.15);
  const glow = c.createRadialGradient(240, 205, 2, 240, 205, 90 * fire);
  glow.addColorStop(0, `rgba(255,255,255,${0.85 * flicker})`);
  glow.addColorStop(1, 'rgba(255,255,255,0)');
  c.fillStyle = glow;
  c.fillRect(120, 110, 240, 160);
  const spots = [[190, 214, 34], [292, 214, 34], [240, 186, 26]];
  for (let i = 0; i < seated; i++) person(c, spots[i][0], spots[i][1], spots[i][2], '#141414');
  if (standing) person(c, 300, 216, 62, '#121212');
  if (walker >= 0) {
    // Sam, smaller as the lantern goes into the trees.
    const k = Math.min(1, walker * 1.2);
    const x = 300 + k * 80;
    const y = 214 - k * 60;
    person(c, x, y, 60 - k * 36, '#151515');
    c.fillStyle = `rgba(255,255,255,${0.9 - k * 0.3})`;
    c.beginPath();
    c.arc(x + 10 - k * 4, y - 18 + k * 8, 3.5 - k * 1.5, 0, Math.PI * 2);
    c.fill();
  }
  if (crosser > 0.3 && crosser < 0.5) {
    // Right past the lens, smeared by the slow shutter.
    const x = 560 - ((crosser - 0.3) / 0.2) * 680;
    for (let i = 0; i < 4; i++) tall(c, x + i * 14, H + 30, 330, '#000', 0.35);
  }
}

/** Picked up, carried with the lens swinging, then set down facing the trees. Ends on a far figure. */
function carried(c, t) {
  if (t < 3.2) {
    const sway = Math.sin(t * 5.1) * 0.35 + Math.sin(t * 2.3) * 0.2;
    c.translate(W / 2, H / 2);
    c.rotate(sway);
    c.translate(-W / 2 + Math.sin(t * 7) * 30, -H / 2 + Math.abs(Math.sin(t * 4.2)) * 40 - 20);
    ground(c);
    trunks(c, FAR, '#1b1b1b', -t * 160);
    trunks(c, NEAR, '#0c0c0c', -t * 320);
    if (Math.sin(t * 3) > 0.6) {
      // Something across the lens: whatever is carrying it.
      c.fillStyle = 'rgba(0,0,0,0.8)';
      c.fillRect(-40, -40, 220, H + 80);
    }
    return;
  }
  // The thump of being set down, then nothing moves but the far shape coming clear.
  const settle = Math.max(0, 1 - (t - 3.2) * 4);
  c.translate(0, settle * 18 * Math.sin(t * 40));
  ground(c);
  trunks(c, FAR, '#1a1a1a', 140);
  tall(c, 251, HORIZON - 2, 46, '#050505', Math.min(1, Math.max(0, (t - 3.6) * 0.8)));
  trunks(c, NEAR, '#0b0b0b', 90);
}
