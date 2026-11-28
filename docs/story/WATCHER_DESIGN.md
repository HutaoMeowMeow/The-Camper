# THE CAMPER — Watcher Design

**Design only. No AI is implemented.** The numbers below are starting values for playtesting, not measured results.

## 1. What exists today

| Item | State |
|---|---|
| Stand-in figure | `createFigure()` in `src/core/Opening.js`: procedural capsules, about 1.95 m, two eye glints that ignore fog. Used on the title screen, in two Journey sightings and on the Chapter One lake path. It vanishes when stared at for more than 1 s and then looked away from, when approached, or after a timeout. **[EXISTING]** |
| Model | `public/models/watcher.glb`: 23,944 tris, 52 bones, clips Idle (6 s), Walk (2.33 s), Turn (6 s), about 2.62 m. Validated in the dev-only `tools/watcher-preview/`. **Not loaded by the game**; not in `MODEL_URLS`. Eyeshine and shader warm-up helpers are ready in `src/world/watcher.js` (§12). |
| Audio | None. There is no audio system in the project. |
| Animation playback | None. No `AnimationMixer` is used anywhere. |
| Save/checkpoint | None. The Continue button is disabled. |

Everything below depends on the Watcher validation and audio foundation phases (`DEVELOPMENT_ROADMAP.md`).

## 2. Identity, in gameplay terms

- **A predator that plays with its food.** It watches, it tests, and it lures. It only commits to a hunt when the player has stopped being easy.
- **It is never a jump-scare machine.** Most of its time is spent unseen. The player should feel watched far more often than they see it.
- **It is consistent.** The same rules hold in every chapter. Only how often it acts and how willing it is to hunt change.

## 3. Behaviour states

| State | What it does | What the player perceives | Leaves the state when |
|---|---|---|---|
| **Absent** | Not simulated near the player | Normal ambience: insects, distant birds, creaks | A chapter script or pacing timer allows it |
| **Observe** | Stands still at 25–60 m, at the edge of the flashlight or in the fog, often half behind a trunk | A shape that might be a tree. Eyeshine only if the beam hits it | It is looked at for about 1 s and then looked away from (the existing rule), the player comes within 15 m, or a 20–40 s timeout. It vanishes **unseen** |
| **Stalk** | Follows out of sight at 15–35 m, matching the player's pace | Footsteps one beat behind; snapping twigs; ambience quietens | The script advances it, or its tension budget runs out |
| **Manipulate** | Plays a sound from **its own position** (§5) | A knock, a ringtone, footsteps, a voice | After one imitation. At most one per 90 s outside scripted beats |
| **Isolate** | Herds the player: blocks a route by appearing on it, puts out a light nearby | A trail it is standing on; the flashlight flickers; a light ahead goes out | The player takes another route |
| **Search** | Moves to the last place it heard or saw the player, then sweeps nearby hiding places | Heavy steps; breathing; it stoops to look | Finds the player (Hunt), or 25–40 s pass (back to Stalk or Absent) |
| **Hunt / pursue** | Runs at the player on a route along open ground and trails | Loud running, branches breaking; ambience cuts out entirely | Loses sight for 6 s and doesn't hear the player (Search); the player reaches a scripted safe edge (Ch4 shore, Ch5 tower); or the player is caught |
| **Attack** | A grab | Screen lifts, camera pulled up (echoes Eli's camera) | Ch4–5: back to a checkpoint. Ch6: the ending |

## 4. Detection

**Senses:** hearing (primary), the player's light, and sight (short range only).

| Player action | Noise radius (proposal) | Notes |
|---|---|---|
| Crouch-walk (1.3 m/s) | 4 m | Practically silent |
| Walk (2.6 m/s) | 12 m | |
| Sprint (4.6 m/s) | 28 m | The most common way to give yourself away |
| Climbing over the pine or a fence, or knocking something over | 18 m | |
| Flashlight **on** | Seen from up to 45 m when its line of sight to the beam is clear; up to 70 m when the beam points at it | The beam is how you see and how you are seen |
| Flashlight **off** | Sight only, up to 8 m (it can't see well in the dark either) | Fair counterplay |

**Rules:**
- **Fog reduces all sight ranges.** It never reduces hearing.
- **Hiding spots** (§7) block sight completely. They cut noise only when the player is still.
- **Detection builds over time:** suspicion 0 → 1 over about 1.5 s, up to 3 s at the edge of range. Above 0.5 it moves to look (Search). At 1 it hunts, from Ch4 on.
- **Warnings before any hunt** (always all three):
  1. ambient sound drops out;
  2. a single step close by, or a breath;
  3. the flashlight flickers if it is on.

## 5. Sound imitation (Manipulation)

- **Absolute rule:** every imitation plays from the Watcher's actual position. Players who learn this can use it: the voice is where it is.
- **It can only imitate what it has heard in the story.** The library grows by chapter:

| Unlocked | Sound |
|---|---|
| Ch2 | Ringtone (Sam's phone); footsteps (the player's own, offset by one beat); single knocks |
| Ch3 | Three knocks; the radio carries the player's arrival (engine, door, steps) |
| Ch4 | The player's footsteps in their rhythm; the 1994 group's voices (on tape only) |
| Ch5 | Sam's voice; **the camper's voice** (one line, once, at the reveal) |
| Ch6 | Sam, Eli and Nora; two voices from different places at once; the camper's voice on the car radio and in the epilogue |

- **Voice lines are short:** 1–4 words or one short sentence. Every one has a caption.
- **The imitation is almost right.** Slightly too even and too flat, with a pause where a breath should be.

## 6. Hunting and pursuit

- **Speeds (proposal):**
  - Stalk walk: 1.2–1.8 m/s. That is faster than the model's Walk clip travels at its natural pace (about 0.47 m/s), so the clip plays faster or a new stalk clip is needed.
  - Hunt run: **4.2 m/s**, a little below the player's sprint of 4.6 m/s. The player can outrun it in the open, but only just, and not if they make bad turns.
  - Hunt burst: 5.4 m/s for 1.5 s, at most once every 10 s, only when it has a clear straight line and is within 12 m. This makes standing still or running into a dead end deadly.
- **No stamina system exists.** Sprint is unlimited today. Proposal: keep it that way, and make obstacles and line of sight the challenge.
- **Breaking contact:** out of its sight for 6 s with no noise above walking for 3 s puts it into Search.
- **Hunt length:** 90 s at most, then it breaks off whatever the outcome. No endless chases.

## 7. Searching and hiding

- **Hiding spots** are authored. The game has none now.
  - Planned: under the rowboat (Ch2, Ch4 shore), under the station desk and the archive cupboard (Ch3), the collapsed tent at the old camp (Ch4), under the cabin bed (Ch6, optional).
- **While hiding:**
  - the flashlight is forced off, or the player must switch it off;
  - mouse look is limited;
  - holding still is required. Movement makes noise at the crouch radius.
- **Searching:**
  - It checks one or two hiding spots near the last known position.
  - It **never** picks the player's hiding spot first unless the player made noise from there in the last 3 s.
- **Doorways:** it stoops to look inside but does not come through standard doors. It reaches in up to about 1.2 m. This is the station rule from Ch3.
- **Tents give no protection.**

## 8. Attack

- **Chapters 2–3: no deaths.** Encounters are scripted so the player learns the rules safely.
- **Chapters 4–5:**
  - A catch is a grab followed by a fade.
  - The player restarts at the chapter checkpoint with 5 s of grace.
  - No gore.
- **Chapter 6:** the final grab is the scripted ending. It can't be avoided, and the player can't die before it on the last run.

## 9. Per-chapter progression

| Ch | Phase | Sightings | Imitations | Hunts | Can catch the player |
|---|---|---|---|---|---|
| 1 **[EXISTING]** | Observe | 3 stand-in sightings + title | — | — | No |
| 2 | Observe → Stalk → **first encounter** | 1–2 + the shore encounter | Ringtone, footsteps | Scripted chase only | No |
| 3 | Manipulate | 1 partial (window, arm) | Knocks, the arrival on the radio | — | No |
| 4 | Isolate → **Hunt** | 2–3 | Footsteps; the lure lantern | 1 (old camp → shore) | Yes, with a checkpoint |
| 5 | Hunt | 2 + the major encounter | Sam's voice, the camper's voice | 1 (shore → tower) | Yes, with a checkpoint |
| 6 | Everything | Frequent: about one every 30–60 s | All voices, two at once | Final chase | Only the ending |

## 10. Encounter pacing and fairness

**Pacing:**
- **Quiet periods are mandatory.** At least 2–3 minutes of no Watcher sound or sighting after every encounter.
- **Chapter Six cuts the quiet periods to about 45 s.** That is its escalation.
- **One big beat per chapter.** Smaller beats never run back to back.

**Fairness rules:**
1. Never spawns or teleports inside the player's view. It appears and vanishes only off-screen or in dense fog.
2. Never catches the player without the three warnings in §4.
3. Never blocks the only route forward for more than 20 s.
4. Never hunts in an area with no way out. A hunt is only allowed where the route ahead is at least 30 m of open trail.
5. The rules never change between chapters. Only how aggressive it is changes.
6. It cannot open doors or climb the tower. Every scripted safe place follows these limits.
7. No random deaths. Every catch traces back to noise, light, or being seen.

## 11. Assets and animation it needs (not to be built now)

**Existing clips:** Idle, Walk and Turn.

**Required later:**
- **Run.** Needed from Ch2.
- **Stoop/peer:** looking into the station, under the boat, into the tent. Ch2.
- **Reach/grab.** Needed from Ch3.
- **Search/look-round.** Ch4.
- **Wade.** Ch5 (or reuse Walk while partly hidden in water).
- **Rise from crouch.** The Ch6 reveal.
- **Climb-down.** Optional: the "comes down from the trees" idea is told through evidence. Only add it if a scene needs it.

Before any of this, the Three.js validation phase must:
- confirm the model loads and plays;
- confirm the clips loop;
- confirm the eyes read as eyeshine under the flashlight, not as a glow.

## 12. Pre-integration findings

Measured in `tools/watcher-preview/` (Chrome, ANGLE / D3D11, Intel UHD).

**Shader warm-up.** Call `precompile(renderer.webgl, watcher, camera, scene)` from `src/world/watcher.js` during loading, after `addEyeshine()`.
- Cost: 33–54 ms, once.
- First-sight frame: 36–63 ms cold, 1.5–2.1 ms warm.
- `compileAsync` alone left about 12 ms on the first draw (buffer and bone uploads, ANGLE draw-time work). That's why the helper also draws once, clipped to one pixel.

**Eyeshine.** `addEyeshine(eyeMesh, flashlight.light)` patches the `Watcher_Eye` material.
- Shows only inside the torch's cone and its 32 m range. Zero with the torch off.
- Fogged: −40 to −50 % at 25–30 m.
- Hidden by anything in front of it.
- No sprite, bloom or halo.
- The eyes are 1.5 cm wide, so brightness is boosted ∝ d² up to 24 m. Past about 12 m they are a pixel or less.
- At dpr 1 with MSAA they fade out at about 18–25 m. At dpr ≥ 1.5 with no MSAA they read to about 30 m but may shimmer as single pixels.

**Walk played faster (no GLB change).**

| Playback | Ground speed | Steps/s | Step length |
|---|---|---|---|
| 1× | 0.45 m/s | 0.86 | 0.52 m |
| 2.5× | 1.11 m/s | 2.14 | 0.52 m |
| 3× | 1.33 m/s | 2.57 | 0.52 m |
| 4× | 1.78 m/s | 3.43 | 0.52 m |

- The step stays at 0.52 m on a 1.28 m leg, which is 0.41 leg lengths. A normal walk is about 0.8.
- A walker this size at 1.3 m/s takes about 1.6 steps/s with steps of about 0.8 m. At 3× the clip takes 2.57 steps/s, a hurried shuffle, and peak hand speed reaches 4 m/s.
- Faster playback reads as scurrying, not stalking. **A dedicated Stalk clip is preferable:** about 0.8–0.9 m steps, a cycle of about 1.2–1.3 s, and 1.2–1.8 m/s.
- Up to 2× is usable for brief, partly hidden movement.
- The Ch1 Journey crossing (15.3 m in 2.6 s = 5.9 m/s) needs the Run clip. Walk would need about 13×.

**Height-dependent checks (Chapter One, unchanged until the GLB replaces the stand-in).**

| Where | Today (1.95 m stand-in) | With the 2.63 m Watcher | Change at integration |
|---|---|---|---|
| `src/core/Chapter.js:120` gaze aim | `f.y + 1.2` (62 % of height) | Eyes at about 2.5–2.6 m sit about 8° above the aim point at the 9 m `near` edge. That is still inside the 0.8 dot (36.9°) cone, so it still fires | `f.y + 1.6`, the same 62 % of height |
| `src/core/Opening.js:302` gaze aim (Journey) | The figure's feet (`figure.position`) | The eyes are about 14° above the feet at the 10 m `near` edge. Still inside the cone | Aim at `figure.position.y + 1.6` too, so both sightings use one rule |
| The 0.8 cone, `near` 9 / 10 m, `linger` 20 s | Horizontal distance and time | Not height-dependent | None |
| Eye cue | `createFigure` glints at 1.84 m that ignore fog | Eyeshine at about 2.6 m, fogged | Replace the glints; don't add them to the GLB |
| `src/core/Game.js` `TITLE_SHOT` | Figure at about 30 m | The head is about 4° above the frame centre at 70° vertical FOV. It stays in frame | Check by screenshot only |

None of the sighting checks tests line of sight through trunks. That is unchanged, and the extra height doesn't affect it.

