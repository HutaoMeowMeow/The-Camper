# THE CAMPER — Development Roadmap

The order and dependencies of the remaining work. **Nothing here has started**, except phase 1, which is these documents.

Each phase begins only when the user asks for it.

## Phase overview

```
1 Story foundation ──► 2 Watcher Three.js validation ──► 3 Environment preparation ──► 4 Chapter Two
                              │                                                      │
                              └──► 2b Audio foundation ──────────────────────────────┘
                                                                                     ▼
                                     5 Chapters Three–Five ──► 6 Chapter Six + ending ──► 7 Audio, atmosphere, optimisation, polish
```

## Phase 1 — Story foundation ✅ (this phase)

- **Deliverables:** the six documents in `docs/story/`.
- **Dependencies:** none.
- **Exit criteria:** the user approves the story direction, or asks for changes.

## Phase 2 — Watcher Three.js validation

- **Goal:** prove the existing `watcher.glb` works in the game's renderer before anything is designed around it.
- **Depends on:** phase 1.

**Scope:** an isolated test scene, or a debug flag. Gameplay files are not touched.
- Load the GLB with the existing GLTFLoader setup in `src/world/models.js`.
- Play Idle, Walk and Turn through an `AnimationMixer`.
- Check:
  - scale: about 2.6 m against the player's 1.65 m eye height;
  - materials under moonlight, fog and the flashlight;
  - eyeshine only, no glow;
  - draw-call and frame-time cost.

**Decision to make at the end:** whether and when the GLB replaces the procedural stand-in in Chapter One's four sightings (`STORY_BIBLE.md` §12 #2–3).

**Exit criteria:** measured results, with screenshots. Claims are not results.

## Phase 2b — Audio foundation

Runs in parallel with phase 2 or right after it.

- **Goal:** the minimum positional audio the design depends on.
- **Depends on:** phase 1.

**Scope:**
- a listener on the camera, positional sources, an ambience bed that can drop out;
- one test imitation played from a world position;
- captions for voices.

**Why it comes early:** Chapter Two's core beats are a ringtone, footsteps and silence. They don't work without sound.

## Phase 3 — Environment preparation

- **Goal:** the chapter-state mechanism, plus the Chapter Two environment changes.
- **Depends on:** phases 2 and 2b.

**Scope:**
- per-chapter prop variants: cairn figures, the doorway door, the fog loop;
- the rowboat hide volume;
- the ranger trail dressing;
- the beacon visibility check.

**Constraint:** Chapter One content must stay identical. The existing tests (`tests/`) must still pass, and Chapter One must be played through to confirm.

## Phase 4 — Chapter Two

- **Goal:** first playable new chapter.
- **Depends on:** phase 3.

**Scope:**
- objectives using `requires: ['follow']`;
- the footage viewer;
- the following footsteps and the loop;
- the scripted shore encounter;
- the hiding interaction;
- the first Watcher Run and Stoop clips. These need a Blender phase first, if the user approves it.

**Exit criteria:** the full Ch1 → Ch2 playthrough works without a break.

## Phase 5 — Chapters Three to Five

Done in order. Each is its own phase.

| Sub-phase | Depends on | Main new work |
|---|---|---|
| 5a Chapter Three | 4 | **Station interior**; radio, generator and breaker; archive items; the arrival recording; Reach clip; doorway rule |
| 5b Checkpoints | 4 | **Required before the first hunt.** Save chapter progress; restore at a chapter checkpoint |
| 5c Watcher systemic behaviour | 4, 5b | The detection, search and hunt states from `WATCHER_DESIGN.md`, used first in Ch4 |
| 5d Chapter Four | 5a, 5b, 5c | Old camp changes, dig, the 1994 tape, the first hunt |
| 5e Chapter Five | 5d | Dock underside, rowing, water collider changes, capsize, Wade clip, the lake chase |

## Phase 6 — Chapter Six and the ending

- **Depends on:** 5e.

**Scope:**
- the tower climb and the light panorama;
- all landmark changes;
- the final chase;
- the car scene and photo stack;
- the scripted catch;
- the epilogue cinematic, reusing the opening camera path.

**Exit criteria:** a full playthrough from the title screen through the epilogue.

## Phase 7 — Audio, atmosphere, optimisation, polish

- **Depends on:** phase 6. Optimisation checks can start earlier.

**Scope:**
- final sound design and voice recording;
- ambience layers;
- fog and lighting tuning per chapter;
- performance passes: draw calls, shadow cost, Watcher LOD;
- accessibility: captions, sensitivity settings;
- enabling the Continue button;
- credits.

## Risks to plan for

| Risk | Phase it hits | Mitigation |
|---|---|---|
| The GLB looks or performs badly in Three.js | 2 | Find out before any chapter work, which is why phase 2 comes first |
| No audio means the design loses most of its tension | 2b–4 | Audio comes forward to 2b |
| New Watcher clips need Blender work | 4+ | A separate, user-approved modelling phase. Walk can stand in for Run in early tests |
| Chapter state breaks Chapter One continuity | 3 | Variants apply only from Ch2 on; the Ch1 playthrough is the regression check |
| Hunts feel unfair | 5c–5e | The fairness rules in `WATCHER_DESIGN.md` §10; playtest numbers before tuning |
| Rowing and water physics are expensive | 5e | Fall back to a short on-rails boat ride if needed |
