/**
 * Box collider: an oriented box on the XZ plane.
 * { x, z } centre, { hx, hz } half-extents, { cos, sin } of its Y rotation.
 */
export function createCollider(x, z, sizeX, sizeZ, rotationY = 0) {
  const hx = sizeX / 2;
  const hz = sizeZ / 2;
  return { x, z, hx, hz, cos: Math.cos(rotationY), sin: Math.sin(rotationY), bound: Math.hypot(hx, hz) };
}

/** Circle collider: a vertical cylinder footprint (tree trunk, rock, post). */
export function createCircleCollider(x, z, radius) {
  return { x, z, r: radius, bound: radius };
}

const clamp = (v, min, max) => Math.max(min, Math.min(max, v));

/** Pushes a circle (the player's footprint) out of every overlapping collider. Mutates pos.x / pos.z. */
export function resolveCollisions(pos, radius, colliders) {
  for (const b of colliders) {
    const dx = pos.x - b.x;
    const dz = pos.z - b.z;
    // Cheap reject first: almost every tree in the forest is far away.
    const reach = b.bound + radius;
    if (dx > reach || dx < -reach || dz > reach || dz < -reach) continue;

    if (b.r !== undefined) {
      const min = b.r + radius;
      const d2 = dx * dx + dz * dz;
      if (d2 >= min * min) continue;
      const d = Math.sqrt(d2);
      if (d > 1e-9) {
        pos.x = b.x + (dx / d) * min;
        pos.z = b.z + (dz / d) * min;
      } else {
        pos.x = b.x + min;
      }
      continue;
    }

    // World -> box-local (inverse of the box's Y rotation).
    const lx = dx * b.cos - dz * b.sin;
    const lz = dx * b.sin + dz * b.cos;

    const cx = clamp(lx, -b.hx, b.hx);
    const cz = clamp(lz, -b.hz, b.hz);
    const ox = lx - cx;
    const oz = lz - cz;
    const d2 = ox * ox + oz * oz;
    if (d2 >= radius * radius) continue;

    let nx = lx;
    let nz = lz;
    if (d2 > 1e-10) {
      const k = radius / Math.sqrt(d2);
      nx = cx + ox * k;
      nz = cz + oz * k;
    } else if (b.hx - Math.abs(lx) < b.hz - Math.abs(lz)) {
      // Centre is inside the box: leave through the nearest face.
      nx = Math.sign(lx || 1) * (b.hx + radius);
    } else {
      nz = Math.sign(lz || 1) * (b.hz + radius);
    }

    // Box-local -> world.
    pos.x = b.x + nx * b.cos + nz * b.sin;
    pos.z = b.z - nx * b.sin + nz * b.cos;
  }
  return pos;
}

/** True if the segment a -> b on the XZ plane passes through box collider c (slab test in the box's frame). */
export function segmentCrossesBox(c, ax, az, bx, bz) {
  const toLocal = (x, z) => [(x - c.x) * c.cos - (z - c.z) * c.sin, (x - c.x) * c.sin + (z - c.z) * c.cos];
  const [x0, z0] = toLocal(ax, az);
  const [x1, z1] = toLocal(bx, bz);
  let enter = 0;
  let exit = 1;
  for (const [p, d, h] of [[x0, x1 - x0, c.hx], [z0, z1 - z0, c.hz]]) {
    if (Math.abs(d) < 1e-9) {
      if (Math.abs(p) > h) return false;
      continue;
    }
    const a = (-h - p) / d;
    const b = (h - p) / d;
    enter = Math.max(enter, Math.min(a, b));
    exit = Math.min(exit, Math.max(a, b));
    if (enter > exit) return false;
  }
  return true;
}
