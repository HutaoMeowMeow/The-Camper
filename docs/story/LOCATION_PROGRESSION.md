# THE CAMPER — Location Progression

**Rule: no map expansion.**
- All six chapters fit inside the existing walkable area: `WORLD_HALF = 112`, about 224 × 224 m.
- They use the existing SITES, TRAILS and LAKE in `src/world/terrain.js`.
- Nothing in this document is implemented. **[EXISTING]** marks what is in the build now.

## 1. Map

North is up, which is −Z. Coordinates are `(x, z)` in metres.

```
                    N (−Z)
   Ranger Station (−62,−78) ·········· Watchtower (20,−86)
          :  (old ranger trail)               :
          :                          Ruth's flashlight (41,−66)
     LAKE (−44,−30) r17 ── dock (−32.5,−29.5)  :
   (−63,−24)  shoes (−36.6,−12.4)    Cabin (58,−36)
     :   rowboat (−31,−12)               :
 Dead Tree                  CAMP (0,0) ··┘
 (−88,8)                       |
     :  (red-cross trail)   fork/signpost S (6,30) ── Ritual (72,50)
     :                         |   (red crosses)
 Old Camp (−62,58) ····· fork/signpost (−4,60)
   (red crosses)               |  cairn (−1,52.6)   Doorway (28,68)
                               |
                         Trailhead (12,94): red car (16.5,97)
                               |  fallen pine (14,106.5)
                         Your car ≈ (13.4,110.8)  ← world edge z=112
                    S (+Z)  road out (14,118)
```

`──` and `|` are white-blazed trails **[EXISTING]**. `:` and `····` are trails with red crosses and claw scratches **[EXISTING]**: ritual, and old camp → dead tree → lake. The tower → station and cabin → tower links are white trails **[EXISTING]**.

## 2. Location catalogue

| Location | Status today | Story role | Chapters | Category |
|---|---|---|---|---|
| Road and the camper's car | Opening stop, car parked with lights off, has a collider **[EXISTING]** | Arrival; the final lure | 1, 6 | Reuse + **modify**: headlights on, engine sound, seat, photos (Ch6 only) |
| Trailhead: red car, map board, fallen pine | **[EXISTING]** | Threshold; Sam's car | 1, 2 (attempted), 6 | Reuse + **modify**: headlights die (Ch6) |
| South trail: signposts, cairn, sapling | **[EXISTING]** | The way in, and the loop | 1, 2, 6 | Reuse + **modify**: cairn figures 2 → 4, signposts turned (Ch2/6) |
| Doorway | **[EXISTING]** | Wrongness marker | 1, 2, 6 | Reuse + **modify**: door open wide (Ch2), shut (Ch6) |
| Campsite | **[EXISTING]** | Hub; scene of the crime | 1, 2, 6 | Reuse + **modify**: all tents lit, fire roaring, camera turned (Ch6) |
| Lake shore and shoes | **[EXISTING]** | June Harlan; where it takes people | 1, 2, 4, 5 | Reuse |
| Dock | **[EXISTING]** dock with lantern | Sam; its collection | 1, 2, 5 | **Modify**: underside view, hung objects, post ribbons |
| Rowboat | **[EXISTING]** upturned at (−31, −12) | Hiding spot (Ch2), boat (Ch5) | 2, 5 | **Modify**: hide interaction, flip and row |
| Lake water | **[EXISTING]** deep-water collider r 12 | The major encounter | 5 | **Modify**: collider disabled while boating (Ch5 only) |
| Old ranger trail (lake → station) | **[EXISTING]** white-blazed trail | First encounter | 2, 3 | **Modify (dressing only)**: deadfall, faded orange paint. No path change |
| Ranger station | **[EXISTING]** solid box, lit window, porch light, mast with beacon, barrels, notice board | Archive; radio | 2 (beacon), 3 | **New interior** + generator prop |
| Watchtower | **[EXISTING]** 10 m platform, rungs missing | Vantage; refuge from Ch5 | 1, 6 | **Modify**: leaning snag to climb, Lisle's page |
| Tower → cabin path, Ruth's flashlight | **[EXISTING]** | Ruth Callan's last walk | 1, 6 | **Modify**: flashlight re-aimed (Ch6) |
| Cabin | **[EXISTING]** modelled interior, tally wall, lamp | Tom Avery | 1, 6 | Reuse interior + **modify**: lamp out, chair upright, extra tallies, note |
| Ritual clearing | **[EXISTING]** | The vigil families | 1, 2 (optional) | Reuse + small **new** prop: vigil note |
| Red-cross trail and dead tree | **[EXISTING]** 9 strips | The count | 1, 4, 5 (optional), epilogue | **Modify**: strip count 9 → 12 → 13 |
| Old campsite | **[EXISTING]** collapsed tent, mound and shovel, chair, grill | 1994 group; the lure | 1, 4 | **Modify**: signal lantern, dig interaction, carved face, camcorder |
| Owen Pratt's backpack (24, −46) | **[EXISTING]** | Recent victim | 2 (optional) | Reuse + permit prop |

### Locations that need a new interior
- **Ranger station only.**
  - Rooms: front office, radio room, archive/back room.
  - The footprint and outer walls stay as built. The solid collider is replaced by walls.
  - The door opening must be visibly too small for a 2.6 m figure.

### New locations
- **None.**
- The generator, the leaning snag and the vigil note are props placed at existing sites.
- The epilogue's second car reuses the road and cinematic path.

### Deliberately unused
- **The road beyond the world edge.** It stays unreachable, in fog. The ending's escape goes north, back into the forest (`STORY_BIBLE.md` §12 #8).

## 3. Movement between chapters

Every chapter starts where the previous one ended. There are no fades-to-elsewhere except the epilogue.

| Transition | From → to | Path | Approx. length |
|---|---|---|---|
| Ch1 → Ch2 | Dock | (starts in place) | — |
| Ch2 | Dock → camp → south trail → loop back to the south signpost → camp → lake → old ranger trail → (chase) → rowboat → station | Existing trails | ~420 m |
| Ch2 → Ch3 | Station porch | (in place) | — |
| Ch3 → Ch4 | Station back window → lake west shore → red-cross trail → dead tree → old camp | Existing trails | ~200 m |
| Ch4 hunt | Old camp → dead tree → lake west shore (−63, −24) | Red-cross trail | ~95 m |
| Ch5 | West shore → south shore → dock → by boat → north shore → watchtower | Shore and water, then off-trail | ~180 m |
| Ch6 | Tower → cabin → camp → south trail → fork chase → trailhead → pine → car | Existing trails | ~330 m |

### Location reuse

Every major location appears in at least two chapters. The ritual clearing is used twice, though only optionally in Chapter Two.

### Locking
- Proposed: the chapter's objective marker is the soft guide.
- Areas are not walled off. The fog, the radio beacon, lights and sound do the steering.
- Rule: if a player wanders, nothing breaks. Only chapter-critical triggers are gated by the chapter's current objective.
