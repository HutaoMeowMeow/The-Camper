# THE CAMPER — Chapter Breakdown

**Status key:**
- **[EXISTING]** is implemented in the game now. Do not change it.
- **[PROPOSED]** is design only and nothing of it is built.
- **[NEEDS]** names a system or asset that does not exist yet. All of them are collected in `ENVIRONMENT_REQUIREMENTS.md`.

**Conventions:**
- Coordinates are `(x, z)` in world metres, with north at −Z (`src/world/terrain.js`).
- Captions follow the rules in `STORY_BIBLE.md` §9.
- Every proposed caption is a draft.

---

## Reveal ladder

Each chapter gives one or two big answers and raises the next question.

| Ch | What the player learns | The question it raises |
|---|---|---|
| 1 | The friends are gone. Something tall and fast is out here. **[EXISTING]** | Where did they go? |
| 2 | They walked out toward a voice, and something carried the camera. The forest won't let you leave. | What is it? Who else has seen it? |
| 3 | It has been here for 60 years and looks the same in every photograph. It imitates sounds. It heard you arrive. | How does it choose people? |
| 4 | The 1994 group was lured by a voice of someone sitting beside them. It hunts. | Whose voice did Sam follow? |
| 5 | Sam followed **your** voice. It keeps what it takes. Three new ribbons. | Can you still get out? |
| 6 | Everyone who came here was photographed arriving, and so were you. No. | (Ending.) What it does with people, and where it came from, are never answered. |

---

## Chapter One — The Arrival **[EXISTING, preserved as built]**

Everything in this section describes the current build (`Opening.js`, `Game.js` Journey, `chapterOne.js`). It is recorded here for continuity only. **Nothing changes.**

**Premise.** The camper drives back to camp after dark, finds it empty, and follows the clues to the lake.

**Opening scene [EXISTING].**
- The title screen has a figure at the tree line (15, −9).
- The camera follows the camper's grey car through fog to a stop just short of the fallen pine, at about (13.4, 110.8).
- The camper (green jacket, pack) gets out, looks into the trees, and the camera blends into first person.
- The car stays parked with its lights off.

**The walk in [EXISTING].**
- The player climbs the pine and passes Sam's red car, door open and headlights dim.
- They pass the map board and follow the trail north.
- Points on the way: long prints at (8, 85.5); a sapling snapped at head height; the fork signpost and its burnt "OLD CAMP" plank; the cairn with its stick figure; the south signpost with its burnt east plank.
- **Sightings:**
  - Something crosses the trail ahead: triggered at (3, 73), crossing from (−13, 50.5) to (2, 47.5).
  - A figure stands watching at (13, 37), triggered at (−2, 47).
  - Both vanish when looked at too long, when approached, or after a timeout.

**Objectives [EXISTING]:**
1. `reach` — "Find your way to the campsite".
2. `inspect` — "Inspect your campsite": tents, fire, supplies.
3. `wrong` — "Something feels wrong" (event `fireDies`): the camera, then the phone.
4. `investigate` — 3 of 8 clues (event `watcher`). The figure appears on the lake path at (−20, −24).
5. `follow` — "Follow their trail": the lake trail, then the dock.
6. *Optional* `oldCamp`, unlocked by the fork signpost or by reaching the old camp.

**Optional discoveries [EXISTING]:**
- the old campsite chair;
- the one shoe on the trail;
- the doorway;
- the shoes by the water;
- the ritual clearing;
- the dead tree;
- the cabin lamp;
- the station posters;
- the tower's missing rungs;
- Ruth's flashlight, still on;
- the spilled backpack.

**Ending transition [EXISTING].** Reaching the dock completes `follow`. The journal reads "Nothing more to do here. For now."

**What Chapter One already sets up for later chapters:**
- the lit tent → lights as lures (Ch3);
- the camera → Eli's footage (Ch2);
- the phone → the ringtone it imitates (Ch2);
- the posters → the station archive (Ch3);
- the burnt OLD CAMP sign → Ch4;
- the shoes by the water → June Harlan (Ch3, Ch5);
- the dock lantern → Sam (Ch5);
- the tower's missing rungs → Ch6;
- the cabin's tally marks → Tom Avery (Ch6).

---

## Chapter Two — Something in the Woods **[PROPOSED]**

**Premise.** The camper learns that the friends walked out toward a voice. Then they try to leave and can't. For the first time it comes close.

**Starts.** At the dock, right after `follow` completes. Hook: the new objectives use `requires: ['follow']`.

**Opening scene.**
- The dock lantern burns, the water is still and there is no wind.
- Behind the player, from the direction of camp, comes faint ringing: a phone ringtone.
- Caption: "A phone, ringing. Back at camp."

**Objectives:**
1. **"Go back to camp."**
   - The ringing stops when the player is about 15 m from the phone.
   - Sam's phone is where it was. Caption: "No signal. It didn't ring. It couldn't have."
   - The sound came from the trees north of the phone, not from the phone. This is the first imitation, and the first rule the player can learn: the sound comes from where *it* is.
2. **"Check Eli's camera."**
   - Footage plays as 4–5 still frames with timestamps. **[NEEDS]** a footage viewer.
   - The frames:
     1. All three at the fire.
     2. Sam stands and looks north. Caption: "Someone calling from the trees. You can't make out the words."
     3. Sam leaves with a lantern.
     4. A blurred tall shape crosses the frame at the height of the tent poles.
     5. The view lurches upward, sways, and is set down facing north. Distant crack of a falling tree. The last frame is timestamped **58 minutes** before the player crossed the pine.
   - Reveal: they followed a voice, and the camera was carried.
3. **"Get back to the car."**
   - The player heads south toward the trailhead to get help.
   - Footsteps follow just off the trail. They stop when the player stops and start when the player walks, one beat late.
   - At the cairn there are **two** stick figures now (Chapter One had one).
   - Past the cairn the fog thickens.
4. **The loop.**
   - The trail delivers the player back to the south signpost at (3.3, 30.8), walking south.
   - Caption: "The burnt plank. You've passed this already."
   - **[NEEDS]** a hidden position swap inside dense fog. No terrain change is needed.
   - Objective changes to **"Find another way out."**
5. **"Head for the radio mast."**
   - From camp the red beacon on the station's mast (12 m) shows above the trees to the north-west. **[NEEDS]** a check that the beacon is visible from camp through fog.
   - Proposed motivation: a camera frame shows the beacon, and the caption reads "The ranger station. They'll have a radio."
   - Do not add the radio to the Chapter One map board. That would change Chapter One.
   - Route: camp → lake → **the old ranger trail** (the existing lake → ranger station trail), dressed as abandoned: fallen branches, faded orange paint over the white blazes.

**Optional discoveries:**
- **The ritual clearing:** a vigil note pinned under a stone. "For June. For Dale. For Arthur. Take the candles, not us. — the families, 1983." This places the vigil years and explains the clearing without a living cult.
- **The doorway:** the door is now **open wide** (Chapter One: ajar). No caption change is needed. If examined: "Wider than before."
- **Owen Pratt's backpack:** a hiking permit, "O. PRATT — 2017".

**Locations.** Dock, camp, the trail south (cairn, signposts), the lake shore, the ranger trail.

**Environmental storytelling.**
- Fresh prints of long bare feet beside the player's own route.
- The fire is lower when the player returns (`fireLevel` already exists).
- On the ranger trail, orange-painted blazes are scratched through at 2.6 m.

**Scripted events:**
- phone ringtone (imitation);
- following footsteps;
- the fog loop;
- the encounter.

**Watcher appearances:**
1. Heard only: the ringtone, the footsteps.
2. **The first unmistakable encounter.**
   - On the ranger trail, about midway, at about (−52, −55), the flashlight lands on it, standing in the trail.
   - It is fully lit for one second, about 14 m away.
   - Then it **walks** toward the player.

**Climax: escape and hide.**
- The player runs back toward the lake.
- The upturned rowboat on the shore at (−31, −12) is the hiding place.
  - Prompt: "Hide under the boat." **[NEEDS]** a hiding interaction.
  - The scene teaches the rules: flashlight off, stay crouched, stay still.
- It walks along the shore, stops at the boat, stoops over it for a long breath, and walks into the lake until it is gone.
- This encounter is **scripted**. The player cannot die in Chapter Two.

**Ending transition.**
- The player takes the ranger trail again, without the flashlight if they choose, and reaches the station's porch light.
- Chapter title card.

**Revelations.**
- It imitates sounds.
- The trails can't be trusted.
- It is real and close.
- Hiding works, once.

---

## Chapter Three — The Forgotten Station **[PROPOSED]**

**Premise.** The ranger station holds sixty years of reports nobody acted on. The radio is the way to call for help, and it is also how it lets the player know it was listening.

**Opening scene.**
- The porch light and lit window **[EXISTING]**.
- The notice board, with five posters and one crossed out **[EXISTING]**.
- The door is closed but not locked. Inside, a desk lamp burns.

**Objectives:**
1. **"Get inside."** **[NEEDS]** a station interior.
2. **"Find the radio."**
   - The radio room has a transceiver with no power. Caption: "Dead. The lamp's on, but the radio's dead."
   - The lamp is the lights phenomenon. It doesn't run on anything.
3. **"Restore power."**
   - The breaker panel is inside. Then the player pulls the generator start, outside behind the station beside the existing rusted barrels.
   - That is two actions in two places with no fetching. Going outside is the tension beat.
4. **"Call for help."**
   - The player uses the radio and gets static, then scanning.
   - The archive pieces below are found in rooms the player passes through on the way. Searching is not required.

**Discoveries.** Three are required: the photo wall, the Lisle log and the third tape. The rest are optional.

| Item | Content (draft) | Reveal |
|---|---|---|
| **Photo wall** | Photographs 1966–2009, from search parties and trail cameras. The same tall shape at the tree line in each, the same size, never blurred. | It's old and it doesn't change |
| **Lisle's logbook (1966)** | "Day 4. It stands below the tower at dusk. It doesn't climb. It waits." Last entry: "I broke the bottom rungs. It's still waiting." | It watches first. Ties to the tower **[EXISTING]** |
| **Callan's tape 1 (1991)** | Search report: tents intact, footprints that stop, belongings neatly left by the lake. | The search-party pattern |
| **Callan's tape 2 (1994)** | "Avery says Kate called them from the trees. Kate was sitting next to him." | It imitates people still alive (detail comes in Ch4) |
| **Callan's tape 3 (2008)** | "Lights. Every place someone's gone missing, there's a light left on. I think the lights are for us." | Lights are bait |
| **Closure notice (1996)** | The campground is closed "pending review". Stamped and never reopened. | Why it's abandoned |
| **Callan's map** | Red crosses at each disappearance. The old campsite is circled: "AVERY — BURIED EVERYTHING". | Points to Ch4 |
| *Optional:* trail-camera note (2006) | "Every arrival. Every one. It's at the tree line when they get out of the car." | Sets up the ending |
| *Optional:* missing file, June Harlan | "Shoes left side by side. Lake dragged twice." | Ties to the shoes **[EXISTING]** |

**Environmental storytelling.**
- The station was left mid-shift: a cold mug, a jacket on the chair.
- Scratches on the outside of the door frame **above** the frame, at about 2.7 m.

**Watcher appearances.**
- None seen until the climax. Long silences outside, and one knock on the back wall while the player is at the generator.

**Climax.**
- The radio, scanning, locks onto a clear signal.
  - It plays the camper's arrival: an engine slowing on gravel, the car door, footsteps on leaves, someone climbing over bark.
  - These are the same sounds as the opening cinematic. **[NEEDS]** audio for both.
- Then three knocks on the radio. Then the same three knocks on the station's front door.
- The generator dies. The desk lamp stays on, because it was never on the circuit.
- Something stoops at the window: an arm and part of the head, never the whole figure.
- The player hides in the archive room, using a cupboard or under the desk. **[NEEDS]** hide spots.
- It reaches in at the door but **doesn't fit**. This teaches the doorway rule.
- Then it is gone. Scripted; still no death.

**Ending transition.**
- The player leaves by the back window.
- To the south-west, far off, a light is blinking: three short, three long, three short.
- Chapter title card.

**Revelations.**
- 60 years of it.
- The campground was closed because of it.
- It imitates sounds, and it heard the player arrive.
- Lights are bait.

---

## Chapter Four — The Old Campsite **[PROPOSED]**

**Premise.** The player follows the signal light and finds the camp of the 1994 group. Their buried tape shows exactly how it lures people. The light was a lure too, and this time it hunts.

**Opening scene.**
- The blinking light leads the player down the lake's west shore to the **red-cross trail** **[EXISTING: red crosses, claw scratches]**.
- Caption on the first red cross: "Painted over and over. Some of them are old."

**Objectives:**
1. **"Follow the light."**
   - Route: lake (−63, −24) → dead tree (−88, 8) → old camp (−62, 58).
   - The dead tree: nine strips **[EXISTING]**. An optional caption counts them: "Nine."
2. **"Find the light."**
   - It is the Marsh party's lantern, hung on the collapsed tent's ridge pole, flickering in the signal pattern by itself.
   - Nobody is there.
   - The chair still faces the tree **[EXISTING]**. Carved into the bark at head height, for something 2.6 m tall, is a face.
3. **"Search the old campsite."**
   - Inside the collapsed tent is a damaged camcorder: "Water in the lens. The tape's gone."
   - The fresh mound has the shovel still in it **[EXISTING]**.
   - **"Dig."** A single interaction. Under it is a biscuit tin holding Tom Avery's tapes and the group's four IDs.
4. **"Play the tape."** A 1994 camcorder clip on Tom's tape player, about 20 s.
   - The four at this fire. A woman's voice from the trees: "Lena! Over here!"
   - The camera swings to Kate, who is sitting by the fire, staring at the trees.
   - Tom's voice: "That's you. That's your voice."
   - Then: "Is that my voice?" Kate, very quietly.
   - That is the full reveal of how it lures.

**Optional discoveries:**
- **The one shoe** on the trail **[EXISTING]**. Identified from the tin as Chris Dahl's.
- **Tom's note** in the tin: "It keeps what we leave. So I buried all of it. Not enough."
- **Owen Pratt's** permit, if it was skipped in Ch2.

**Locations.** The lake's west shore, the red-cross trail, the dead tree, the old campsite.

**Environmental storytelling.**
- Cloth strips, crosses and claw scratches increase toward the camp.
- The ash in the stone ring is warm.
- The mound is fresh, after 30 years (§7.2 in the bible).

**Watcher appearances.**
- The lantern is its lure.
- While the player digs, their own footsteps repeat in the trees, starting the moment they stop.
- Then: **the first real hunt.**

**Climax: the hunt.**
- The tape ends. The camp is silent: ambient sound drops out, which is the warning.
- It comes out of the trees on the old camp's far side, about 25 m away, and runs.
- The player must get back down the red-cross trail to the lake, about 95 m, breaking line of sight and hiding when it loses them.
- **This is the first point where the player can be caught.** **[NEEDS]** a checkpoint at "Play the tape".
- Hunt rules are in `WATCHER_DESIGN.md` §6.

**Ending transition.**
- The player reaches the lake shore. It stops at the tree line and does not follow onto the open shore.
- From across the water, in **Sam's** voice: "Help! I'm out here — please —"
- Chapter title card.

**Revelations.**
- It imitates the voices of the living.
- It hunts.
- Lights are lures, and the player just followed one.

---

## Chapter Five — The Lake **[PROPOSED]**

**Premise.** The lake is where it takes people. Under the dock is what it keeps. Rowing toward Sam's voice, the player hears the voice that lured Sam: their own.

**Opening scene.**
- The west shore is quiet.
- The dock lantern burns on the far side **[EXISTING]**.
- Sam's voice comes from the water itself, somewhere toward the middle.

**Objectives:**
1. **"Get to the dock."**
   - The walk round the south shore passes June's shoes **[EXISTING]**.
   - Optional caption: "A name inked inside the tongue. HARLAN."
2. **"Search the dock."**
   - Lie on the boards and shine the light down between them. **[NEEDS]** a look-down view.
   - Hung from the cross-beams underneath, on wire and cord, is its collection:
     - a lookout's badge (1966);
     - a hunting licence (1974);
     - a ranger's name tag, CALLAN;
     - a hair tie, a lens cap, a watch;
     - and Sam's car keys.
   - Tied to the dock posts are **three new strips**, in the colours of the friends' clothes.
3. **"Turn the boat over."**
   - The same upturned rowboat the player hid under in Ch2 **[EXISTING]**.
   - Push it in and row toward the voice. **[NEEDS]** rowing, and a change to the deep-water collider.

**The middle of the lake: the reveal.**
- Sam's voice stops.
- A lantern lies floating, still lit.
- Then from the shore the player just left comes **the camper's own voice**, calm and close: "Sam? Sam, I'm back. Come help me with this."
- That is what Sam heard. It is the first time the player hears their own voice, and the voice rule holds (bible §5).

**Optional discoveries:**
- **The dead tree** is 40 m from the west shore. If the player goes back before the boat, there are **twelve** strips.
- **Shore prints:** bare prints coming *out* of the water at the north shore.

**Locations.** The lake shores, the dock and its underside, the water, the north shore.

**Environmental storytelling.**
- The dock boards are wet in a trail from the far end (Ch1 caption: "The boards are wet").
- The collection is arranged by age, with the oldest deepest.

**Watcher appearances: the major encounter.**
- It is standing at the end of the dock, where the player just was, watching.
- Then it walks into the water toward the boat, wading where it should be too deep.
- The player rows for the north shore.
- About 8 m out, the boat is struck from below and capsizes. The player wades the last stretch.
- It is never seen in the water. Its arm is seen at most.

**Climax.**
- A run from the north shore to the watchtower, about 70 m, with it behind.
- This is a short scripted chase with one fail state: hesitating too long.
- **[NEEDS]** a checkpoint at "Turn the boat over".

**Ending transition.**
- The player reaches the tower's base. It stops and stands at the tree line, watching. It doesn't climb (Lisle's log).
- Chapter title card.

**Revelations.**
- Sam followed the camper's voice.
- It keeps things.
- The friends are counted.
- The lake is its place.

---

## Chapter Six — No Way Out **[PROPOSED]**

**Premise.** From the tower the player can see every light in the forest, including their own car's headlights, which are now on. They walk back through everything they have seen, all of it changed, to the car. The car is the last lure.

**Opening scene.**
- The tower's lower rungs are missing **[EXISTING]**.
- A dead pine has come down tonight against the tower's lower struts, and it can be climbed.
- Caption: "The bark is torn where something held it."
- The player climbs up.

**Objectives:**
1. **"Climb the tower."**
   - At the top, the torn cloth on the rail **[EXISTING]**.
   - A slow look round shows all the lights:
     - the station window, the dock lantern, the cabin lamp, four lit tents at camp, the ritual candles, Ruth's flashlight, the red car's dim headlights;
     - and, at the far south end of the road, **two full headlights**: the camper's car, which was parked with its lights off **[EXISTING]**.
   - Caption: "Your car. You left the lights off."
   - *Optional:* Lisle's last page is wedged in the floorboards: "It doesn't climb. It waits for you to come down. Everyone comes down."
2. **"Get to your car."** The route home goes through every landmark, each one wrong:
   - **Ruth's flashlight** at (41, −66) **[EXISTING]** is now pointed at the player.
   - **The cabin**: the lamp is out. The fallen chair is upright, facing the door. The tally marks continue past the last row in fresh scratches.
     - *Optional:* Tom's note on the table: "It let me go so someone would come looking. Nobody did. So I came back."
   - **Camp**: all four tents are zipped with a lamp on in each. The fire is roaring. Eli's camera has been turned to face south, toward the player.
     - The player's own tent, when examined: "Your tent. Everything just as you left it." This repeats Chapter One's caption on purpose; it is the only reused caption.
   - **The trail**:
     - the cairn holds four stick figures;
     - both signposts' planks have been turned to point back north;
     - the doorway's door is **shut**.
   - **Watcher sightings** are frequent now:
     - it stands at a landmark ahead, then is gone;
     - it is seen in every third or fourth view across the trees;
     - and it copies the friends' voices from different directions, often two at once.
3. **"Get over the pine."**
   - Sam's red car: the headlights are dead now.
   - The final chase starts at the fork (−4, 60) and runs about 50 m to the trailhead.

**Climax and ending.** Scripted, with no fail state; the chase always ends here.
1. The player reaches their car.
2. **Something is wrong with it.**
   - The engine is running and nobody is in it.
   - The driver's seat is pushed all the way back.
   - The radio plays a recording of the camper's voice, the line from Ch5: "Sam? Sam, I'm back."
3. **The evidence.**
   - On the passenger seat is a stack of photographs, Callan's trail-camera stills.
   - Each one is an arrival at this spot: 2006, 2011, 2017 (Owen Pratt).
   - This afternoon: four friends getting out of two cars.
   - The last is from tonight: the camper getting out of this car **[EXISTING: opening cinematic shot]**.
   - The same tall shape is at the tree line in every one.
   - Caption: "It was there when you got out."
4. The Watcher stands up from the road behind the car. It has been crouched in the fog the whole time. This is the first full, close, lit view of it, in the headlights.
5. **The escape attempt.**
   - There is nowhere south: the world ends past the car.
   - The player runs north, back over the pine, toward the trailhead.
6. **Caught.**
   - At the pine, the camera is lifted, which is Eli's camera footage repeated in first person.
   - The headlights swing away. Fade to black.
   - No death screen, no "game over".

**Epilogue.** About 30 s, non-interactive.
- **[NEEDS]** a cinematic built from the existing opening camera path.
- Black. Then the same opening shot: headlights in the fog on the same road. A different car slows short of the pine.
- A new camper gets out and looks at the trees.
- From the forest, faint, the voice of the camper we played: "Over here. I'm over here."
- Cut to the dead tree: **thirteen** strips.
- Title card: **THE CAMPER**.

**Locations.** Watchtower top, the tower → cabin trail, cabin, camp, the south trail, trailhead, the road.

**Watcher appearances.**
- It is everywhere now: the most frequent sightings, the most voices, two chases and the reveal.
- The player still never sees it *moving* until the final chase.

**Revelations.**
- Every arrival was watched.
- The cycle, and the player is part of it.
- The central question is answered as far as it ever will be: no one leaves, and the next one is already arriving.
