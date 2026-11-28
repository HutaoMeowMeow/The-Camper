# THE CAMPER — Environment Requirements

**Design only. No assets are generated in this phase.**

The tables use four categories:
- **Available**: exists now and can be reused unchanged.
- **Modify**: an existing asset, prop or system that needs a change. Each change is chapter-scoped, so Chapter One stays as built.
- **New**: does not exist and is required.
- **Optional**: nice to have.

Props in this game are hand-built in `src/world/props.js` with the Builder (`b.model`, `b.put`, `b.box`), so most "new props" are a few primitives, not 3D-modelled assets.

## Systems needed across chapters

These are not environment assets, but environment work depends on them.

| System | Status | First needed |
|---|---|---|
| Positional audio: ambience, imitation, voice lines, ambience drop-out | **New**. No audio system exists | Ch2 |
| Watcher GLB loading and `AnimationMixer` playback | **New**. Model exists, not loaded | Ch2 |
| Caption and subtitle support for voices | **Modify**: the existing caption UI | Ch2 |
| Chapter state: per-chapter prop variants (doors, lights, counts) | **New**, built on the existing `Chapter`/`ObjectiveManager` | Ch2 |
| Hiding interaction | **New** | Ch2 |
| Footage / photo viewer (still frames + caption) | **New** | Ch2 |
| Checkpoints / save | **New**. Continue button is disabled today | Ch4 |
| Watcher behaviour states (`WATCHER_DESIGN.md`) | **New** | Ch2 (scripted), Ch4 (systemic) |

## Chapter One — The Arrival

Everything is **available** and must not change.

| Category | Items |
|---|---|
| Available | Everything. The whole current build. |
| Modify | None |
| New | None |
| Optional | Replacing the stand-in figure with the GLB is a separate, later decision. If done, all four uses change together and the gaze-check heights are re-tuned. |

## Chapter Two — Something in the Woods

| Category | Items |
|---|---|
| Available | Dock + lantern; camp; Sam's phone; Eli's camera; south trail, signposts, cairn; lake shore; lake → station trail; upturned rowboat; station porch light; radio mast and beacon; doorway; ritual clearing; Owen's backpack; campfire `fireLevel` |
| Modify | Cairn: a second stick figure (Ch2+). Doorway: door swung wide (Ch2). Old ranger trail: deadfall, faded orange paint over blazes, scratches at 2.6 m (dressing only, path unchanged). Rowboat: hide volume + interaction. Fog: local density ramp for the loop. Beacon: confirm it reads from camp |
| New | Ringtone and footstep sounds; Eli's footage frames (4–5 stills: can be in-engine captures of the existing camp); a hidden swap point for the loop; Watcher Run and Stoop clips |
| Optional | Vigil note (ritual clearing); Owen Pratt's permit; long bare prints along the route |

## Chapter Three — The Forgotten Station

| Category | Items |
|---|---|
| Available | Station exterior, lit window, porch light, notice board + posters, barrels, mast |
| Modify | Station: the solid collider replaced by walls with a usable door and a back window. The door opening is visibly too small for 2.6 m. Scratches above the door frame |
| New | **Station interior**: front office, radio room, archive room. Props: desk + desk lamp, radio transceiver, breaker panel, generator (outside, by the barrels), photo wall, filing cabinet, cassette player, Callan's map, a mug, a jacket. Hiding spots: under the desk, archive cupboard. Sounds: static, radio scan, the arrival recording (engine, door, steps, bark), knocks, the generator. Watcher Reach clip; arm/head view at the window |
| Optional | Trail-camera note; June Harlan's file; the closure notice as a framed sheet |

## Chapter Four — The Old Campsite

| Category | Items |
|---|---|
| Available | Red-cross trail with claw scratches; dead tree (9 strips, red X); old camp (collapsed tent, mound + shovel, chair facing a tree, grill, stone ring); one shoe |
| Modify | Collapsed tent: hang a lantern on it, with a flicker pattern. Mound: dig interaction, then an open hole. The tree the chair faces: carved face at about 2.6 m. Stone ring: warm ash (a faint glow) |
| New | 1994 camcorder; biscuit tin + four IDs + tapes; tape player; the 1994 tape clip (audio, plus optional stills); Tom's note; hiding spot in the collapsed tent; a hunt route check along the red-cross trail (≥ 30 m open ahead, `WATCHER_DESIGN.md` §10); Watcher Search clip; checkpoint at "Play the tape" |
| Optional | More cloth strips and crosses toward camp |

## Chapter Five — The Lake

| Category | Items |
|---|---|
| Available | Lake, dock + lantern, shoes + prints into the water, rowboat, north shore, watchtower base |
| Modify | Dock: underside view (a lie-down camera); objects hung on wire under the boards; three strips on the posts. Rowboat: flip, launch and row. Deep-water collider: disabled while in the boat, restored after. Dead tree: 12 strips (Ch5+) |
| New | Rowing controls; a floating lit lantern; the capsize event; wading; Sam's voice and the camper's voice lines; the boat strike; prints coming out of the water on the north shore; checkpoint at "Turn the boat over"; Watcher Wade clip (or a hidden-in-water arm) |
| Optional | June Harlan's name in the shoe |

## Chapter Six — No Way Out

| Category | Items |
|---|---|
| Available | Watchtower top + torn cloth; tower → cabin path; Ruth's flashlight; cabin interior and tally wall; camp; south trail; doorway; trailhead; red car; fallen pine; the camper's car; the opening cinematic camera path |
| Modify | Tower: a leaning dead pine to climb up. The camper's car: headlights on, engine sound, seat back, photos on the passenger seat, radio audio. Red car: headlights off. Ruth's flashlight: re-aimed. Cabin: lamp out, chair upright, extra tallies, note. Camp: all four tents lit, the fire high, camera turned south. Cairn: four figures. Signposts: planks turned north. Doorway: shut. Dead tree: 13 strips (epilogue) |
| New | Trail-camera photo stack (still images: can be captures of the existing opening shot); final-chase route; the grab-and-lift camera move; fade to black; **epilogue cinematic**: a second car on the existing road path, a new camper figure, the camper's voice line; Watcher Rise-from-crouch clip |
| Optional | Lisle's last page at the tower top |

## Summary: new content by type

| Type | Count | Notes |
|---|---|---|
| New interior | 1 | Ranger station |
| New locations | 0 | — |
| New hand-built props | about 30 | Mostly small Builder primitives |
| New Watcher clips | 6 | Run, Stoop, Reach, Search, Wade, Rise. Climb-down is optional |
| New sound sets | Ambience bed + about 25 effects + about 10 voice lines | All voice lines need captions |
| Still images | About 15 | Footage frames, photo wall, trail-camera photos. In-engine captures are preferred |
