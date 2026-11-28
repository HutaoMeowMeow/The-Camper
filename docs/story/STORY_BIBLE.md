# THE CAMPER — Story Bible

Status: narrative foundation, written 2026-11-28. **Design only.** Nothing in this folder is implemented unless it is marked **[EXISTING]**.

Canon order, highest first:
1. What is in the game now (`src/core/chapterOne.js`, `src/core/Opening.js`, `src/world/props.js`, `index.html`).
2. This bible.
3. The other documents in `docs/story/`.

When the game and a document disagree, the game wins and the document gets corrected. Conflicts found while writing this are listed in §12.

Working names, not yet used anywhere in the game, free to change: **Wren Hollow** (the forest), **Wren Lake**, **Wren Hollow Campground**.

---

## 1. Premise

**Logline.** A camper comes back from a supply run to find the campsite empty and their three friends gone. Over one long night they learn that something in this forest has been taking people for sixty years, and that it has learned their voice.

**Premise.** Four friends drive up a dead-end road to a campground that was closed decades ago. It is free and empty, and there is a lake. They pitch camp in the afternoon. At dusk the camper drives back out for supplies. When they return after dark, a fallen pine blocks the road and the camp is empty. The fire is still burning, a lamp glows in a zipped tent, a camera is recording the trees, and a phone lies lit in the leaves.

The forest looks ordinary at first. Then the details stop adding up: prints too far apart to be human, things left exactly as they were dropped, lights that never go out. Something is watching from the trees. Then it follows. Then it hunts.

The central question, never fully answered: **what happened to everyone who came into this forest, and why does it never let anyone leave?**

The whole game takes place in **one night**, and that night never ends.

---

## 2. The setting

- **Wren Hollow Campground.** A state recreation forest opened in 1958, with a fire lookout tower, a ranger station and a lakeside campground.
  - Closed to camping in 1996 and fully abandoned in 2009.
  - The road is no longer maintained. Visitors still come because it is empty and costs nothing.
- **Physical layout [EXISTING].** A walkable square about 224 m across, with north at −Z. Locations are mapped in `LOCATION_PROGRESSION.md`.
  - The road and trailhead are to the south and the camp is in the centre.
  - The lake and the ranger station are to the north-west, and the watchtower is to the north.
  - The cabin is to the east, the ritual clearing to the south-east, the old campsite to the south-west, and the dead tree to the west.
- **Night [EXISTING].** Moonlight from the north-west, fog, no wind. In later chapters the sky never starts to lighten. This is not commented on until Chapter Six.

---

## 3. World history and timeline

The "Evidence" column says where the player learns each fact. Ch = chapter.

| Year | Event | Evidence |
|---|---|---|
| Before 1958 | Logging country. A trapper's cabin is the only building. Nothing about the creature is recorded before the campground existed. | Ch4: cabin (built long before the campground) |
| 1958 | Wren Hollow opens as a recreation forest. The ranger station and lakeside campground are built. | Ch3: station records |
| 1964 | Fire lookout tower built north of the lake. | Ch3, Ch6 |
| 1966 | **Arthur Lisle**, fire lookout, vanishes from the tower. His log's last pages describe a tall figure that stood below the tower for days, "just watching". The lower ladder rungs are found broken off. Whoever broke them didn't know how tall it was. | Ch3: Lisle's logbook in the station archive. Ch1/Ch6: the broken ladder **[EXISTING]** |
| 1974 | **Dale Whitcomb**, deer hunter, missing. His rifle is found leaning on the dead tree west of the lake. Searchers paint the first red cross. | Ch3: file. Ch4–5: red crosses on the trail **[EXISTING]** |
| 1979–1986 | Relatives of the missing hold vigils in a clearing south-east of camp: candles, a stone ring, stick figures, an effigy of what they imagined. They gave it antlers. It has none. The vigils stop after 1986. | Ch2: the ritual clearing **[EXISTING]**, with a vigil note |
| 1981 | **June Harlan**, hiker, missing. Her shoes are found set side by side at the lake's edge, with bare prints going into the water. The lake is dragged and nothing is found. | Ch1: "Shoes by the water" **[EXISTING]**. Ch5: identified |
| 1989 | **Ruth Callan** becomes the resident ranger. She starts recording incident reports on cassette and collecting photographs. | Ch3 |
| 1994 | **The Marsh party**: four friends camp at the old campsite west of the fork. **Lena Marsh**, **Chris Dahl** and **Kate Morrow** disappear in one night. **Tom Avery** is found nineteen days later walking on the road, and doesn't speak about it. His poster at the station is crossed out: FOUND. | Ch1: old campsite, single shoe, crossed-out poster **[EXISTING]**. Ch3–4: identified |
| 1996 | The campground is closed to camping. The signs pointing to the old camp are burnt. The station stays manned by Callan alone. | Ch1: burnt signposts **[EXISTING]**. Ch3: closure notice |
| 2003 | Tom Avery comes back alone and moves into the old trapper cabin east of camp. He counts days on the back wall. After 105 marks, he is gone. | Ch1: cabin, tally marks **[EXISTING]**. Ch4: the buried tin. Ch6: his note in the cabin |
| 2006 | Callan puts motion-triggered trail cameras at the trailhead. Her reports say the cameras catch something at the tree line in "every arrival". | Ch3: her note. Ch6: the trail camera |
| 2009 | Ruth Callan vanishes. Her last log entry: "Lights out by the cabin again. Going to look." Her flashlight lies on the path between the cabin and the tower, still on. The station is abandoned with a light left on inside. | Ch1: dropped flashlight, the station's lit window **[EXISTING]**. Ch3–4: identified |
| 2017 | **Owen Pratt**, a solo hiker, goes missing. His backpack and spilled belongings lie north-east of camp. | Ch1 prop **[EXISTING]**; optional identification |
| Tonight | The camper's group of four. The camper's friends **Sam**, **Eli** and **Nora** disappear in the hour before the camper returns. | Chapters 1–6 |

**Official count:** nine people are listed missing from 1966 to 2017. Nine strips of cloth hang on the dead tree **[EXISTING: 9 strips]**. In Chapter Five there are twelve.

**The search-party record** (Ch3 archive) lists:
- abandoned tents, damaged equipment and belongings left near the lake;
- footprints that stop dead;
- photographs with a tall figure in the background.

**The ranger reports** (Ch3 tapes) describe:
- voices in the woods, and missing campers heard calling for help after they were gone;
- flashlights moving between trees where nobody was;
- footsteps that follow and stop when you stop.

---

## 4. Tonight

### 4.1 The last hour: what happened before the camper arrived

The player reconstructs this from Eli's camera (Ch2), the scene at camp (Ch1) and the radio (Ch3). They never see it all at once.

1. **Afternoon.** The four arrive in two cars. Sam's red car is parked at the trailhead **[EXISTING]**. The camper's dark-grey car is the one in the opening **[EXISTING]**. They pitch four tents round the fire **[EXISTING]**. Eli sets his camera on a tripod by the tents for a time-lapse of the trip.
2. **Dusk.** The camper drives out for supplies. The road is clear.
3. **Early night.** Knocking in the trees, and footsteps that circle camp. Something goes through the cooler **[EXISTING: "Something went through the food."]**. Nora goes to bed early in the orange tent.
4. **About an hour before the camper returns.** A voice calls from the trees north of camp. It is **the camper's voice**, saying they are back and asking for help. Sam takes a lantern and his boots and heads toward it, toward the lake. He leaves the lamp on in his zipped tent so the camper can find camp **[EXISTING: "Zipped shut. The lamp inside is still on."]**. Sam drops his phone on the way **[EXISTING]**.
5. **Shortly after.**
   - Something comes down onto Eli's tent from above **[EXISTING: "One pole snapped clean through, from above."]**.
   - Long bare prints leave the tent and stop **[EXISTING]**. Eli is gone.
   - Nora is dragged out of the orange tent in her sleeping bag, by the hood, into the trees east of camp **[EXISTING]**.
6. Eli's camera is picked up, carried at a height no person could hold it, and set down facing north toward Sam's lit phone **[EXISTING: "Nobody set it up there."]**. The camera's audio catches a long tearing crack in the distance: the pine coming down across the road.
7. Sam reaches the dock and sets the lantern down **[EXISTING: "Their lantern, still burning. The boards are wet."]**. What happened next is never shown.
8. Someone feeds the fire **[EXISTING: "Someone fed it not long ago."]**. Who did it is never answered (see §7).
9. **The camper arrives**, climbs over the pine and walks in. Something crosses the trail ahead, and something stands and stares **[EXISTING: Journey sightings]**.

The menu line **"The others left camp an hour ago. They haven't come back." [EXISTING]** is true to this timeline. The last frame of Sam leaving, on Eli's camera, is timestamped 58 minutes before the camper climbed the pine.

### 4.2 The night as played

| Chapter | Title | In one line |
|---|---|---|
| 1 | The Arrival **[EXISTING]** | The empty camp, the clues, a distant figure, the trail to the dock. |
| 2 | Something in the Woods | The footage shows the friends followed a voice. The trail back to the road leads somewhere else. The first real encounter. |
| 3 | The Forgotten Station | Sixty years of reports and photographs. The radio plays the camper's own arrival, and something knocks. |
| 4 | The Old Campsite | A signal light leads to the 1994 camp and Tom Avery's buried tapes. How it lures. The first real hunt. |
| 5 | The Lake | Three new ribbons. Its collection under the dock. A voice across the water, and then the camper's own voice. |
| 6 | No Way Out | From the tower every light in the forest is visible, and the camper's car headlights are on. The walk home through everything gone wrong. The ending. |

Full detail is in `CHAPTER_BREAKDOWN.md`.

---

## 5. Characters

### The camper (protagonist)
- Unnamed and unseen, with gender and age left open. In-game they are only "you".
- **Never speaks.** All captions are short, plain observations in second person, matching Chapter One's existing voice: "Snapped at head height. The wood is still wet."
- **Motivation, in order:**
  1. Find the friends.
  2. Get help.
  3. Get out.
  4. Survive.
- **Undercurrent:** guilt. Their voice was what drew Sam away (revealed in Ch5), and they were the one who was away.
- **The voice rule:** the only time the player hears the camper's voice, it is not the camper.

### Sam
- Calm and practical. Owns the red car at the trailhead.
- Followed "the camper's" voice toward the lake with a lantern, and left his lamp on for the camper.
- Evidence: the lit tent, the dropped phone, the boot prints, the lantern on the dock **[EXISTING]**.
- Fate: taken at the lake. His voice is used across the water in Ch5.

### Eli
- Photographer. The tripod camera is his.
- Taken from above in the flattened tent. His camera is how the camper sees the last hour.
- Evidence: the flattened tent, the prints that stop, the camera **[EXISTING]**.

### Nora
- Went to bed early in the orange tent. Taken first, dragged out in her sleeping bag.
- Evidence: the open orange tent, the torn sleeping bag east of camp **[EXISTING]**.

### The Watcher
The antagonist. Summary in §6; full behaviour in `WATCHER_DESIGN.md`.

### People from the past (heard or read, never met)

| Person | Role in the story | How the player meets them |
|---|---|---|
| Arthur Lisle (1966) | First recorded victim. Proves it is at least sixty years old and that it watches before it takes. | Logbook (Ch3), the tower (Ch6) |
| June Harlan (1981) | The shoes at the water. The lake as a place it takes people. | File (Ch3), shoes (Ch1/5) |
| The vigil families (1979–86) | Human grief, explaining the ritual clearing without a cult. | Ritual clearing (Ch2) |
| Ruth Callan, ranger (1989–2009) | The archivist. Her tapes and photographs are the game's main source of history. | Recordings (Ch3), flashlight (Ch4) |
| The Marsh party (1994): Lena Marsh, Chris Dahl, Kate Morrow, Tom Avery | A group of four friends, the mirror of the camper's group. Their tape shows how the lure works. | Old campsite (Ch4) |
| Tom Avery | The only one ever "found". He came back to the forest and was taken in the end. He shows that leaving doesn't end it. | Poster (Ch1/3), buried tin and tape (Ch4), cabin note (Ch6) |
| Owen Pratt (2017) | Recent proof that it never stopped. | Optional |

No other characters. No survivors to rescue, no companions, no human villains.

---

## 6. The Watcher (summary)

**What it is.** A supernatural predator that has hunted Wren Hollow for at least sixty years.
- About 2.6–2.7 m tall.
- Emaciated, pale grey and bark-skinned.
- Long arms, a forward-hanging head and deep-sunk eyes.
- **No glowing eyes, horns or exaggerated teeth.**

It is not a guardian. It is not misunderstood and it cannot be bargained with.

**What it does, in escalating order:**
1. **Observes** people who enter its territory.
2. **Stalks** them.
3. **Manipulates** them with sounds and voices.
4. **Isolates** them from light, shelter and each other.
5. **Hunts** them when escape becomes hard.

**Confirmed abilities:**
- Long strides (prints 1.75 m apart **[EXISTING]**).
- Moves through the trees and comes down from above (prints that stop, a tent crushed from above **[EXISTING]**).
- Imitates sounds it has heard: footsteps, knocks, ringtones, and the voices of people it has watched.
- Fast and silent when nobody is looking at it.

**Limits** (the fair rules the player can learn):
- It hunts mainly by **sound and light**.
- It is never seen moving while it is being watched, until it hunts.
- It doesn't fit easily through doors and stoops to reach inside.
- Its imitations always come from where it actually is.
- It can't imitate a voice it hasn't heard.
- Silence in the forest means it is close.

Tents are **not** safe, as Chapter One already shows.

**Never explained:**
- Its origin.
- Whether there is only one.
- What it does with the people it takes.

---

## 7. The forest's phenomena

These are confirmed effects. The player sees them; nobody explains them.

1. **Lights left behind keep burning.**
   - Already in the game: the lamp in Sam's tent, the dock lantern, the cabin lamp, the station's window and porch light, the candles in the clearing, Ruth's flashlight, Sam's phone on 2%, and the dim headlights of the red car **[EXISTING]**.
   - People read the lights as "someone is here". Chapter One's caption "Someone was here tonight" is exactly that mistake.
   - Ruth's theory (Ch3): the lights are bait.
2. **Things stay as they were left.** The mound at the old camp is still fresh after thirty years **[EXISTING: "fresh mound"]**. June's shoes are still side by side after forty.
3. **The trails turn you round.**
   - People who try to leave at night end up back where they started.
   - The game shows this twice (Ch2, Ch6) and never says whether the paths really move or whether you are being led.
4. **The ribbons.**
   - There is one strip of cloth on the dead tree for each missing person **[EXISTING: 9]**.
   - Ruth believed families tied them. The count always matches. In Ch5 three new strips match the friends' things, and nobody living could have tied them.

---

## 8. Themes

- **Being watched.** It watches before it acts, and the player spends the game looking into dark trees. Cameras, photographs and the trail camera turn watching back on the player.
- **The familiar made hostile.** A friend's voice, your own voice, the trail you walked in on, your car.
- **Light as safety and as bait.** The flashlight lets you see, and it is also how you are seen.
- **The cycle.** A group of four in 1994 and a group of four tonight. The game opens and ends on the same shot of headlights in the fog.
- **Guilt and absence.** You were away when it happened, and your voice was what it used.

---

## 9. Storytelling rules

1. **Show, don't tell.** History reaches the player through objects, recordings, photographs and short notes. There are no long readable documents. A note fits on a caption card: at most about 40 words.
2. **The camper never speaks.** There are no voiced reactions, monologue or "I should…" objectives. Objectives are plain imperatives in the existing style ("Follow their trail").
3. **Captions** are one or two short sentences, second person or bare description, past or present tense, with no exclamation marks.
4. **Voices are rare and short.** A recording runs 10–25 seconds. Every voice line has a caption, for accessibility.
5. **No exposition dumps.** Each chapter reveals one or two big things (see the reveal ladder in `CHAPTER_BREAKDOWN.md`).
6. **The creature stays unseen more than seen.** Up close and in full view happens only in the ending. Every earlier sighting is at a distance, partial, or through something.
7. **No gore and no bodies.** People are gone, not shown dead. What is left behind is enough.
8. **Every location earns its place** in at least one chapter beyond being a Chapter One spot.
9. **No fetch quests.** Things are used where they are found. The player carries no inventory.
10. **One ending.** Nothing implies the camper could have saved anyone or got away.

---

## 10. Known, suspected and deliberately unexplained

| Confirmed (shown in game) | Suspected (characters believe it; never confirmed) | Unexplained (never answered) |
|---|---|---|
| It has taken people since at least 1966 and looks the same in every photograph | Ruth: the lights are bait | Where it came from |
| It imitates voices of people it has watched, including people still alive | Tom: it learns voices from things people leave behind, so he buried his group's things | Whether it is one creature or several |
| It comes down from the trees, and its prints stop | The vigil families: offerings could satisfy it | What happens to the people it takes, and whether any are "still out there" |
| Lights left behind keep burning; things stay as they were left | Ruth: it wants people to see it at the road first, as an invitation | Who feeds the fire, lights the candles and ties the ribbons |
| Trails at night bring people back where they started | Lisle: it waits for people to come down | Whether the paths actually move |
| Tom Avery was found alive once, and came back | | Why it let Tom go |
| Its imitation always comes from where it is | | Why the night doesn't end |

---

## 11. Continuity rules

1. **Chapter One is fixed.**
   - Every caption, objective, flag ID, location and sighting in `chapterOne.js`, `Opening.js` and `props.js` stays as it is.
   - Later chapters may change the state of a place (a light goes out, a door closes), but only inside their own chapter, and never in a way that makes a Chapter One caption false at the moment the player read it.
2. **One night.** No daylight, no "next day", no time skips except the epilogue.
3. **Four friends.** Food for four, four tents **[EXISTING]**: the camper, Sam, Eli and Nora. Don't add a fifth.
4. **Nine before tonight, twelve after Chapter Five,** and the camper as the thirteenth in the epilogue.
5. **Tall means 2.6–2.7 m.** Any print, reach, doorway or photograph that shows scale has to fit that height.
6. **No glow on the creature.** If a sighting needs a visual cue, it is eyeshine: a reflection when a light hits its eyes, never emission. The current stand-in figure's glints are treated as eyeshine (see §12).
7. **Who owns what:**
   - The red car and the lit tent are Sam's. The camera is Eli's. The orange tent is Nora's.
   - The flashlight near the tower is Ruth's. The shoes at the lake are June's.
   - The old camp belonged to the Marsh party. The cabin was Tom's.
8. **The camper's voice** is only ever heard as the creature's imitation.
9. **The map doesn't grow.** Every chapter uses the existing 224 m map (`LOCATION_PROGRESSION.md`).

---

## 12. Conflicts between the brief and the game, and how they are resolved

| # | Conflict | Resolution |
|---|---|---|
| 1 | The brief says the camper arrives "expecting a peaceful camping trip". In the game the camp is already pitched ("Your tent. Everything just as you left it.") and "the others left camp an hour ago". | Keep the game's version. The trip was meant to be peaceful. The camper is returning from a supply run, not arriving for the first time. Nothing in Chapter One changes. |
| 2 | The brief says no glowing eyes. The current stand-in figure (`createFigure` in `Opening.js`) has two fixed-size eye glints that ignore fog. | Keep the existing code. In story terms the glints are eyeshine. When the model replaces the stand-in, the cue should be a reflection that appears only under light, never emission. That is decided in the integration phase, not here. |
| 3 | The stand-in is about 1.95 m tall; the model stands 2.62–2.64 m in Idle. | Chapter One sightings are all 9–10 m or more away and in fog, so either height reads. If the model replaces the stand-in, all four uses should switch together (title screen, both trail sightings, the lake path). Some gaze checks assume figure height and need re-tuning. |
| 4 | "Candles, still burning. Someone was here tonight." suggests a living human group; the brief asks for no unrelated subplots. | Read it as the lights phenomenon (§7.1). The vigils ended in 1986. The caption is the camper's wrong assumption. |
| 5 | The antlered effigy in the clearing, against "no horns". | In the story, the effigy is what the vigil families imagined. The creature has no antlers. |
| 6 | The whole map is open in Chapter One, so later chapters' places are already visible as "spots". | Later chapters treat these as places seen from outside and now entered. Spot captions stay true: the cabin lamp is still burning in Ch4, and the station's light is on in Ch3. |
| 7 | The ranger station has no interior: one solid collider. | Chapter Three needs an interior. Listed in `ENVIRONMENT_REQUIREMENTS.md`. |
| 8 | The walkable world ends at z = 112, about 1 m south of the camper's car. The brief's ending has the camper "attempt to escape". | The creature comes from the road side, so the final run goes back north into the forest, which is the theme anyway. No map expansion is needed. |
| 9 | Nothing in the game says who the red car at the trailhead belongs to. | It is Sam's. |
| 10 | The model's Walk travels about 0.47 m/s. The player walks at 2.6, crouches at 1.3 and sprints at 4.6 m/s. | Stalking can use Walk, but hunting needs new movement clips (Run, a grab, a stoop). See `WATCHER_DESIGN.md` §11. |
| 11 | The design depends on sound, and the game has no audio at all. | Bring a minimal positional-audio foundation forward, before Chapter Two (see the roadmap). Until then, captions can stand in for sounds. |
| 12 | Hunts can kill the player, but there is no save or checkpoint system (the Continue button is disabled). | Checkpoints are a dependency of Chapter Four and later. |
| 13 | The project rules mention README.md, but the file does not exist. | Left alone: not created, not modified. |
