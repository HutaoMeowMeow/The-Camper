// Chapter one: data only. Coordinates are the existing props' positions in src/world/props.js.
// Chapter two hooks in by adding objectives with requires: ['follow'].

/**
 * Points of interest. Each id is the flag it records.
 * examine: [E] prompt within r metres while looked at and not behind a tree or wall.
 * spot: noticed by being within r and looking toward it; a quiet caption, then listed in the journal.
 * zone: reached by being within r.
 * y: look-at height above the ground. title: listed under Discoveries once found.
 */
export const POINTS = [
  // Camp
  { id: 'tent.mine', kind: 'examine', x: -6.5, z: -5.5, y: 0.6, r: 3, label: 'your tent', text: 'Your tent. Everything just as you left it.' },
  { id: 'tent.orange', kind: 'examine', x: 6.2, z: -6.4, y: 0.6, r: 3, label: 'the tent', text: 'Their tent is open. The sleeping bag is gone.' },
  { id: 'tent.flat', kind: 'examine', x: -7.5, z: 5, y: 0.3, r: 3, label: 'the tent', text: 'Flattened. One pole snapped clean through, from above.' },
  { id: 'tent.lit', kind: 'examine', x: 7.5, z: 5.2, y: 0.6, r: 3, label: 'the tent', text: 'Zipped shut. The lamp inside is still on. Nobody answers.' },
  { id: 'fire', kind: 'examine', x: 0, z: 0, y: 0.4, r: 3, label: 'the fire', text: 'Someone fed it not long ago.' },
  { id: 'supplies', kind: 'examine', x: -0.9, z: -2, y: 0.15, r: 2.4, label: 'the supplies', text: "The stove's still out. Food for four, barely touched." },
  { id: 'cooler', kind: 'examine', x: 3.8, z: 2.6, y: 0.3, r: 2.4, label: 'the cooler', text: 'Knocked over. Something went through the food.' },
  { id: 'camera', kind: 'examine', x: -3, z: -9, y: 1.35, r: 2.4, label: 'the camera', title: 'The camera', text: 'Still recording, pointed north into the trees. Nobody set it up there.' },
  { id: 'phone', kind: 'examine', x: -6, z: -17, y: 0.03, r: 2.6, label: 'the phone', title: 'A phone in the leaves', text: 'Screen still lit. No signal. Two percent battery.' },
  { id: 'prints.bare', kind: 'examine', x: -12.5, z: 5.85, y: 0, r: 3.5, label: 'the footprints', title: 'Bare footprints', text: 'Bare feet, too far apart. They leave the flattened tent, then stop.' },
  { id: 'bag', kind: 'examine', x: 15, z: -19, y: 0.1, r: 3, label: 'the sleeping bag', title: 'The sleeping bag', text: 'Dragged out here by the hood. Torn open.' },
  { id: 'boots', kind: 'examine', x: -13.3, z: -15.9, y: 0, r: 3.5, label: 'the boot prints', title: 'Boot prints', text: 'Their boots. Heading for the lake.' },
  // Along the trail in
  { id: 'prints.long', kind: 'examine', x: 8, z: 85.5, y: 0, r: 4, label: 'the footprints', title: 'Prints across the trail', text: 'Long, narrow prints. Too far apart for anyone walking.' },
  { id: 'sapling', kind: 'examine', x: 2.6, z: 69, y: 1.4, r: 3, label: 'the sapling', title: 'A snapped sapling', text: 'Snapped at head height. The wood is still wet.' },
  { id: 'signpost.fork', kind: 'examine', x: -1.2, z: 61.4, y: 1.4, r: 3, label: 'the signpost', title: 'The signpost at the fork', text: 'Only the plank toward camp is painted. The burnt one points west: "OLD CAMP".' },
  { id: 'cairn', kind: 'examine', x: -1.1, z: 52.6, y: 1, r: 3, label: 'the cairn', title: 'The cairn', text: 'Stacked stones. On top, a little figure made of sticks.' },
  { id: 'signpost.south', kind: 'examine', x: 3.3, z: 30.8, y: 1.4, r: 3, label: 'the signpost', title: 'The burnt signpost', text: 'The plank pointing east is burnt black.' },
  // Further out
  { id: 'oldCamp.chair', kind: 'examine', x: -66.5, z: 51.8, y: 0.5, r: 2.6, label: 'the chair', title: 'The chair', text: "Set facing a tree, an arm's length away." },
  { id: 'dock', kind: 'examine', x: -32.5, z: -29.5, y: 0.2, r: 3, label: 'the lantern', title: 'The dock', text: 'Their lantern, still burning. The boards are wet.' },
  { id: 'oldCamp.reached', kind: 'zone', x: -62, z: 58, r: 9 },
  { id: 'lake.trail', kind: 'zone', x: -17.6, z: -21.6, r: 5 },
  { id: 'doorway', kind: 'spot', x: 28, z: 68, y: 1.2, r: 8, title: 'A doorway', text: 'A door frame, standing on its own. The door is ajar.' },
  { id: 'shoe', kind: 'spot', x: -20.4, z: 63.6, y: 0.05, r: 4, title: 'A single shoe', text: 'One shoe. Just the one.' },
  { id: 'shoes', kind: 'spot', x: -36.6, z: -12.4, y: 0.05, r: 4, title: 'Shoes by the water', text: 'Set side by side. The prints keep going, into the lake.' },
  { id: 'ritual', kind: 'spot', x: 72, z: 50, y: 1, r: 12, title: 'A scorched clearing', text: 'Candles, still burning. Someone was here tonight.' },
  { id: 'deadTree', kind: 'spot', x: -92, z: 7, y: 3, r: 10, title: 'The dead tree', text: 'Strips of cloth tied to every branch.' },
  { id: 'cabin', kind: 'spot', x: 58, z: -36, y: 1.5, r: 14, title: 'The cabin', text: 'The door hangs open. A lamp burns inside.' },
  { id: 'ranger', kind: 'spot', x: -62, z: -78, y: 1.5, r: 14, title: 'The ranger station', text: 'Missing-person posters. One is crossed out.' },
  { id: 'tower', kind: 'spot', x: 20, z: -86, y: 4, r: 12, title: 'The watchtower', text: 'The lower rungs of the ladder are gone.' },
  { id: 'flashlight', kind: 'spot', x: 41, z: -66, y: 0.05, r: 5, title: 'A dropped flashlight', text: 'Still on.' },
];

const CLUES = ['prints.bare', 'bag', 'boots', 'prints.long', 'sapling', 'signpost.fork', 'cairn', 'signpost.south'];

/** Main objectives run in order through `requires`; optional ones never gate them. `event` names a scripted moment in Chapter.js. */
export const OBJECTIVES = [
  { id: 'reach', title: 'Find your way to the campsite', steps: [{ text: 'Follow the trail through the trees', flags: ['camp.reached'] }] },
  {
    id: 'inspect', requires: ['reach'], title: 'Inspect your campsite', steps: [
      { text: 'Check the tents', flags: ['tent.mine', 'tent.orange', 'tent.flat', 'tent.lit'] },
      { text: 'Look at the fire', flags: ['fire'] },
      { text: 'Go through the supplies', flags: ['supplies', 'cooler'] },
    ],
  },
  {
    id: 'wrong', requires: ['inspect'], event: 'fireDies', title: 'Something feels wrong', steps: [
      { text: 'Check the camera by the tents', flags: ['camera'] },
      { text: 'Find what it was pointed at', flags: ['phone'] },
    ],
  },
  {
    id: 'investigate', requires: ['wrong'], event: 'watcher', title: 'Investigate the surroundings', need: 3,
    hint: 'Look for signs of what happened, around camp or back along the trail',
    steps: CLUES.map((id) => ({ text: POINTS.find((p) => p.id === id).title, flags: [id] })),
  },
  {
    id: 'follow', requires: ['investigate'], title: 'Follow their trail', steps: [
      { text: 'Their boot prints head for the lake', flags: ['lake.trail'] },
      { text: 'Search the dock', flags: ['dock'] },
    ],
  },
  {
    id: 'oldCamp', optional: true, requires: ['reach'], unlockedBy: ['signpost.fork', 'oldCamp.reached'], title: 'The old campsite', steps: [
      { text: 'Find the old campsite west of the fork', flags: ['oldCamp.reached'] },
      { text: 'Look around it', flags: ['oldCamp.chair'] },
    ],
  },
];
