// Pure layout and height queries shared by rendering, scattering and the player.
// No three.js import, so node tests can use it directly. North is -Z.

export const WORLD_HALF = 112; // walkable half-size; the forest continues a few metres past it
export const WATER_Y = -0.45;
export const LAKE = { x: -44, z: -30, r: 17 };
const LAKE_BED = -2.4;

/** Clearings: flattened ground, kept free of scattered trees. */
export const SITES = {
  camp: { x: 0, z: 0, r: 16 },
  cabin: { x: 58, z: -36, r: 12 },
  ranger: { x: -62, z: -78, r: 12 },
  tower: { x: 20, z: -86, r: 9 },
  ritual: { x: 72, z: 50, r: 11 },
  trailhead: { x: 12, z: 94, r: 12 },
  oldCamp: { x: -62, z: 58, r: 9 },
  deadTree: { x: -88, z: 8, r: 8 },
  doorway: { x: 28, z: 68, r: 4 },
};

/** Dirt trails as polylines of [x, z] points. */
export const TRAILS = [
  [[0, 0], [-9, -10], [-18, -22], [-25, -29]], // camp -> lake dock
  [[-25, -33], [-28, -50], [-46, -64], [-62, -78]], // lake -> ranger station
  [[0, 0], [14, -7], [30, -17], [45, -28], [58, -36]], // camp -> cabin
  [[58, -36], [54, -56], [38, -74], [20, -86]], // cabin -> watchtower
  [[-62, -78], [-40, -92], [-12, -96], [20, -86]], // ranger -> watchtower
  [[0, 0], [3, 16], [6, 30], [-2, 46], [-4, 60], [4, 77], [12, 94], [14, 118]], // camp -> trailhead -> road out
  [[6, 30], [22, 33], [40, 41], [56, 46], [72, 50]], // fork -> ritual clearing
  [[-4, 60], [-20, 65], [-38, 61], [-62, 58]], // fork -> old campsite
  [[-62, 58], [-77, 40], [-85, 24], [-88, 8], [-80, -6], [-68, -18], [-63, -24]], // old camp -> dead tree -> lake
];

const SEGMENTS = TRAILS.flatMap((t) => t.slice(1).map((b, i) => [t[i][0], t[i][1], b[0], b[1]]));

export const smoothstep = (a, b, v) => {
  const t = Math.max(0, Math.min(1, (v - a) / (b - a)));
  return t * t * (3 - 2 * t);
};

/** Small seeded PRNG so the forest is identical on every load. */
export function mulberry32(seed) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

function hash(ix, iz) {
  let h = Math.imul(ix, 374761393) + Math.imul(iz, 668265263);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967296;
}

/** Smooth value noise in [0, 1). */
export function noise(x, z) {
  const ix = Math.floor(x);
  const iz = Math.floor(z);
  const fx = x - ix;
  const fz = z - iz;
  const u = fx * fx * (3 - 2 * fx);
  const v = fz * fz * (3 - 2 * fz);
  const a = hash(ix, iz) + (hash(ix + 1, iz) - hash(ix, iz)) * u;
  const b = hash(ix, iz + 1) + (hash(ix + 1, iz + 1) - hash(ix, iz + 1)) * u;
  return a + (b - a) * v;
}

/** Canopy density in [0, 1): drives tree density and how dark the forest floor is. */
export const canopy = (x, z) => 0.65 * noise(x / 23, z / 23) + 0.35 * noise(x / 8 + 50, z / 8 + 50);

function rawHeight(x, z) {
  return (
    1.1 * Math.sin(x * 0.045 + 0.4) * Math.cos(z * 0.038 - 0.3) +
    0.55 * Math.sin(x * 0.11 + 1.3) * Math.sin(z * 0.09 + 0.7) +
    0.2 * Math.sin(x * 0.31 + z * 0.27) +
    6 * Math.exp(-((x - 20) ** 2 + (z + 86) ** 2) / (2 * 18 * 18)) // the watchtower hill
  );
}

for (const site of Object.values(SITES)) site.y = rawHeight(site.x, site.z);

/** Terrain height at (x, z). */
export function heightAt(x, z) {
  let h = rawHeight(x, z);
  for (const s of Object.values(SITES)) {
    const d = Math.hypot(x - s.x, z - s.z);
    if (d < s.r + 8) h = s.y + (h - s.y) * smoothstep(s.r * 0.6, s.r + 8, d);
  }
  const dl = Math.hypot(x - LAKE.x, z - LAKE.z);
  if (dl < LAKE.r + 5) h = LAKE_BED + (h - LAKE_BED) * smoothstep(LAKE.r - 7, LAKE.r + 5, dl);
  return h;
}

/** Distance to the nearest trail centreline. */
export function trailDistance(x, z) {
  let best = Infinity;
  for (const [ax, az, bx, bz] of SEGMENTS) {
    const dx = bx - ax;
    const dz = bz - az;
    const t = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz)));
    const d = Math.hypot(x - ax - dx * t, z - az - dz * t);
    if (d < best) best = d;
  }
  return best;
}

/** Signed distance to the nearest clearing edge (negative inside a clearing or the lake). */
export function siteDistance(x, z) {
  let best = Math.hypot(x - LAKE.x, z - LAKE.z) - (LAKE.r + 3);
  for (const s of Object.values(SITES)) best = Math.min(best, Math.hypot(x - s.x, z - s.z) - s.r);
  return best;
}

/**
 * Height the player stands on: terrain, raised by walkable platforms (porches, docks).
 * Platforms are oriented boxes from createCollider() plus a `top` height.
 */
export function groundHeight(x, z, platforms) {
  let h = heightAt(x, z);
  // Wade waist-deep at most; the deep middle of the lake is blocked by a collider.
  if (Math.hypot(x - LAKE.x, z - LAKE.z) < LAKE.r + 2) h = Math.max(h, WATER_Y - 0.9);
  for (const p of platforms) {
    const dx = x - p.x;
    const dz = z - p.z;
    if (Math.abs(dx * p.cos - dz * p.sin) <= p.hx && Math.abs(dx * p.sin + dz * p.cos) <= p.hz) h = Math.max(h, p.top);
  }
  return h;
}
