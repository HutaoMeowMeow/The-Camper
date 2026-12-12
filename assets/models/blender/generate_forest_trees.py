"""Forest trees for the night-forest horror game: pine, spruce, birch and dead trees, two variants each.

Run headless from the project root:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets/models/blender/generate_forest_trees.py -- --force [--only=plant_pine_a,...]

Writes assets/models/blender/forest_trees.blend (all eight trees side by side, for inspection) and
public/models/plant_<kind>_<a|b>.glb. Each GLB is ONE mesh with ONE material ("Foliage", plain white) and the
colour in COLOR_0. Origin is the trunk base on the ground (y = 0 in the GLB), +Y up, metres, <= 4000 triangles.
Colours are authored as sRGB hex and converted to linear for the vertex colours.

Shading (finish_colours / soft_normals): faces carry only a few flat base colours; the light-to-dark gradients,
bark ageing, moss and lichen are per-vertex ("Weather" layer, multiplied in by bl_common.flatten). Foliage vertices get
custom normals pointing out of the crown / clump so a crown shades as one soft mass, not as a heap of facets.
Blender 5.3's glTF exporter keeps those custom normals (checked by reading NORMAL back from the GLB).
"""
import math
import os
import random
import sys
import traceback

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_common as bc  # noqa: E402

pack = bc.pack
MeshBuilder = bc.MeshBuilder
TAU = math.tau
MAX_TRIS = 4000

FOL = [0x1d3a26, 0x21402a, 0x26452c, 0x2c4a30, 0x1f3b2c]
PINE_BARK = [0x4a3626, 0x3b2b20, 0x5a4130]
SPRUCE_BARK = [0x3a2d24, 0x2e231c, 0x463729]
BIRCH_WHITE = [0x9c9c94, 0x8a8a84, 0xaaa8a0]
BIRCH_BASE = [0x3a342e, 0x2e2a26]
BIRCH_MARK = 0x1a1816
BIRCH_TWIG = [0x4a4238, 0x3c352d]
BIRCH_LEAF = [0x2c4a30, 0x35542e, 0x294830, 0x3a5a30]
DEAD = [0x4b4238, 0x3a332c, 0x5a5248]
BROKEN = 0x7b6f5e
FOLIAGE = set(FOL) | set(BIRCH_LEAF)  # materials that count as leaves/needles when shading

_MATS = {}
CLUSTERS = []  # (centre, radius) of every foliage mass, recorded while building; shading groups leaves by these


def lin(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def col(hexv, mult=1.0):
    """Cached flat-colour material (flatten() later bakes it into COLOR_0)."""
    m = max(1, round(mult * 16))
    key = (hexv, m)
    if key not in _MATS:
        rgb = [min(1.0, lin((hexv >> s) & 255) * m / 16) for s in (16, 8, 0)]
        _MATS[key] = pack.material(f"c{hexv:06x}_{m}", rgb, 0.95)
    return _MATS[key]


def hr(a, b=0, c=0):
    x = math.sin(a * 12.9898 + b * 78.233 + c * 37.719) * 43758.5453
    return x - math.floor(x)


def limb(b, pts, radii, sides, mats, cap_mat, wob=None, phase=0.0, tip=True, flat0=False):
    """Tapered closed tube along a polyline (parallel-transport frames); tip=True ends in a point, else a cap."""
    P = [Vector(p) for p in pts]
    n = len(P)
    rings, N = [], None
    for i in range(n):
        T = Vector((0, 0, 1)) if (flat0 and i == 0) else (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
        ref = N if N is not None else (Vector((1, 0, 0)) if abs(T.z) > 0.9 else Vector((0, 0, 1)))
        N = (ref - T * ref.dot(T)).normalized()
        B = T.cross(N)
        if tip and i == n - 1:
            rings.append([P[i]])
            continue
        rings.append([P[i] + (N * math.cos(phase + k * TAU / sides) + B * math.sin(phase + k * TAU / sides))
                      * radii[i] * (wob(i, k) if wob else 1.0) for k in range(sides)])
    b.loft(rings, cap_mat, mats=mats, cap_mat=cap_mat)


def trunk(b, H, r13, path, bark, seed, sides=10, tipf=0.06, flare=0.9, zs=None, bands=(), tip=True, lobes=3, furrow=0.0):
    """Flared, tapering trunk whose radius at 1.3 m is r13. path(z) -> (x, y) centre line, path(0) == (0, 0).
    `furrow` alternates ridge/groove columns (needs even `sides`). Returns (ring radii, radius-at-height function)."""
    zs = zs or [0, 0.12, 0.35, 0.7, 1.3] + [1.3 + (H - 1.3) * j / 9 for j in range(1, 10)]
    fl = lambda z: 1 + flare * math.exp(-z / 0.4)  # noqa: E731
    rf = lambda z: r13 * (1.0 if z <= 1.3 else 1 - (1 - tipf) * ((min(z, H) - 1.3) / (H - 1.3)) ** 0.9) * fl(z) / fl(1.3)  # noqa: E731
    radii = [rf(z) for z in zs]
    pts = [(*path(z), z) for z in zs]

    def wob(i, k):
        a = k * TAU / sides + seed
        swell = 0.05 * math.sin(zs[i] * 2.3 + seed)  # slow bulges up the stem
        ridge = furrow * (1 if k % 2 else -1) * math.exp(-zs[i] / 5.0)
        return (1 + swell + ridge + 0.3 * math.exp(-zs[i] / 0.55) * max(0.0, math.cos(lobes * a)) ** 2
                + 0.08 * (hr(i, k, seed) - 0.5))

    def mats(i, c):
        z = zs[i]
        if bands:
            return bands(i, c, z)
        base = bark[int(hr(i // 2, c // 2, seed) * len(bark))]  # bark plates, two faces across
        return col(base, (0.8 if hr(c, seed, 7) < 0.18 else 1.0) * (0.95 + 0.1 * hr(i, c, seed + 3)))
    limb(b, pts, radii, sides, mats, col(bark[0], 0.8), wob, tip=tip, flat0=True)
    return radii, rf


def roots(b, rng, rbase, count, bark, seed):
    """Low buttress roots: start inside the trunk flare, run out and into the ground; never higher than ~0.2 m
    where they leave the trunk, and the tip pole sits exactly at z = 0."""
    for j in range(count):
        az = (j + rng.uniform(-0.3, 0.3)) * TAU / count
        L = rbase + rng.uniform(0.5, 0.85)
        r0 = rng.uniform(0.09, 0.13)
        pts, radii = [], []
        for f, h in ((0.0, 0.32), (0.4, 0.17), (0.72, 0.07), (1.0, 0.0)):
            rad = r0 * (1 - 0.75 * f)
            pts.append((math.cos(az) * f * L, math.sin(az) * f * L, max(h, rad) if f < 1 else 0.0))
            radii.append(rad)
        limb(b, pts, radii, 5, lambda i, c: col(bark[1], 0.7 + 0.25 * hr(i, c, seed + j)), col(bark[1], 0.7), tip=True)


# --- the eight trees -------------------------------------------------------------------------------------------

def dirv(az, el):
    return Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))


def branch(b, path, rf, z, az, el0, el1, L, r0, r1, bark, seed, n=4, sides=5, tip=True, cap=None, swing=0.0, wood=None):
    """Branch grown out of the stem: rooted inside the trunk, a swollen collar just outside the bark, then a curve whose
    elevation bends from el0 (at the trunk) to el1 (at the end, radians) while drifting sideways by `swing`.
    `wood` colours the collar and first segment (birch: white near the stem, dark twig beyond). Returns the centre
    points from the collar on."""
    c = Vector((*path(z), z))
    rt = rf(z)
    pts = [c + dirv(az, el0) * rt * 0.3, c + dirv(az, el0) * (rt + r0 * 0.6)]
    radii = [r0 * 1.6, r0 * 1.9]
    p = pts[-1]
    for j in range(1, n + 1):
        t = j / n
        p = p + dirv(az + swing * t * t, el0 + (el1 - el0) * t) * (L / n)
        pts.append(p)
        radii.append(r0 + (r1 - r0) * t ** 0.8)

    def mats(i, k):
        return col(wood if (wood is not None and i < 2) else bark, 0.9 + 0.15 * hr(i, k, seed))
    limb(b, pts, radii, sides, mats, col(cap if cap is not None else bark, 0.75), tip=tip)
    return pts[1:]


def blob(b, c, r, seed, base, sq=(1.0, 1.0, 0.75), lat=4, lon=7, lump=0.22, under=0.5, yaw=0.0):
    """Lumpy foliage mass: a low-poly sphere scaled by `sq`, every vertex pushed in/out by hash noise plus a slow
    two-lobe swell, the underside flattened by `under`. One flat colour; light and normals are added per vertex."""
    cx, cy, cz = c
    ph, rz = hr(seed, 1) * TAU, r * sq[2]
    ca, sa = math.cos(yaw), math.sin(yaw)
    rings = [[(cx, cy, cz + rz * (0.9 + 0.2 * hr(seed, 2)))]]
    for i in range(1, lat + 1):
        th = math.pi * i / (lat + 1)
        s, zc = math.sin(th), math.cos(th)
        ring = []
        for k in range(lon):
            a = ph + (k + 0.3 * (hr(i, k, seed) - 0.5)) * TAU / lon
            w = 1 + lump * (2 * hr(k, i, seed + 3) - 1) + 0.1 * math.sin(2 * a + seed)
            lx, ly = math.cos(a) * s * r * sq[0] * w, math.sin(a) * s * r * sq[1] * w
            ring.append((cx + lx * ca - ly * sa, cy + lx * sa + ly * ca,
                         cz + zc * (1.0 if zc > 0 else under) * rz * (1 + 0.5 * lump * (2 * hr(i, k, seed + 5) - 1))))
        rings.append(ring)
    rings.append([(cx, cy, cz - rz * under)])
    b.loft(rings, col(base), mats=lambda i, k: col(base, 0.95 + 0.1 * hr(k, seed, i)))


def needle_cloud(b, rng, c, az, size, seed, flat=0.55, count=3):
    """Pine needles at a branch end: a main lumpy cloud with smaller ones merged into it, spread across and along the
    branch, flat-bottomed and domed - one connected mass, shaded as a unit."""
    c = Vector(c)
    fwd, side = Vector((math.cos(az), math.sin(az), 0)), Vector((-math.sin(az), math.cos(az), 0))
    blob(b, c, size, seed, FOL[int(hr(seed) * len(FOL))], sq=(1.2, 1.0, flat * 1.3), lump=0.26, under=0.7, yaw=az)
    for s in range(count - 1):
        off = fwd * rng.uniform(-0.6, 0.3) * size + side * rng.uniform(-0.8, 0.8) * size + Vector((0, 0, rng.uniform(-0.35, 0.4) * size))
        blob(b, c + off, size * rng.uniform(0.6, 0.8), seed + 1 + s, FOL[int(hr(seed, s) * len(FOL))],
             sq=(1.15, 1.0, flat * 1.35), lat=3, lump=0.28, under=0.75, yaw=az + rng.uniform(-1, 1))
    CLUSTERS.append((c, size * 1.3))


def stubs(b, rng, path, rf, zlo, zhi, count, bark, seed, sides=5):
    """Dead lower branches: short, tapering, angled down, ending in a dark weathered break."""
    for j in range(count):
        z = zlo + (zhi - zlo) * (j + rng.random() * 0.6) / count
        branch(b, path, rf, z, j * 2.4 + rng.random(), math.radians(rng.uniform(-25, -10)), math.radians(rng.uniform(-50, -30)),
               rng.uniform(0.15, 0.35), 0.04, 0.022, bark[0], seed + j, n=2, sides=sides, tip=False, cap=bark[1])


def pine_crown(b, rng, path, rf, specs, bark, seed, flat, count, r0=0.07):
    """specs: (z, azimuth, start elevation, end elevation (deg), length). Each limb curves up out of the stem and
    levels off; its end carries a needle cloud, long limbs a second smaller one partway along."""
    for j, (z, az, e0, e1, L) in enumerate(specs):
        pts = branch(b, path, rf, z, az, math.radians(e0), math.radians(e1), L, r0 * (0.8 + 0.25 * L / 3), 0.025, bark,
                     seed + j, n=4, sides=5, swing=rng.uniform(-0.4, 0.4))
        sz = 0.55 + 0.2 * L
        needle_cloud(b, rng, pts[-1] + Vector((0, 0, 0.12 * sz)), az, sz, seed + j * 7 + 1, flat, count)
        if L > 2.6:
            needle_cloud(b, rng, pts[2] + Vector((0, 0, 0.1)), az + 0.6, sz * 0.62, seed + j * 7 + 4, flat, 2)


def pine_a(b):
    """Young Scots pine: straight stem, whorls of 2-4 limbs that curve up and level out, each carrying a domed needle
    cloud; one side of the crown heavier, whorls thinning toward a rounded top, dead stubs on the bare lower stem."""
    rng = random.Random(11)
    H = 11.0
    path = lambda z: (0.12 * (1 - math.cos(0.5 * z)), 0.1 * math.sin(0.35 * z))  # noqa: E731
    radii, rf = trunk(b, H, 0.25, path, PINE_BARK, 1.0, sides=12, tipf=0.06, furrow=0.05)
    specs, z, lop = [], 5.0, rng.uniform(0, TAU)
    while z < 9.9:
        t = (z - 5.0) / 4.9
        n, a0 = (3 if t < 0.6 else 2), rng.uniform(0, TAU)
        for k in range(n):
            if rng.random() < 0.15:
                continue
            az = a0 + k * TAU / n + rng.uniform(-0.4, 0.4)
            L = (2.6 * (1 - t) ** 0.8 + 0.9) * (1 + 0.3 * math.cos(az - lop)) * rng.uniform(0.85, 1.1)
            specs.append((z + rng.uniform(0, 0.25), az, 40 + 15 * t, rng.uniform(-6, 10) + 20 * t, L))
        z += rng.uniform(0.75, 1.05)
    pine_crown(b, rng, path, rf, specs, PINE_BARK[1], 100, 0.55, 3)
    needle_cloud(b, rng, (*path(10.5), 10.45), lop, 0.85, 7, flat=0.7, count=3)
    stubs(b, rng, path, rf, 2.3, 4.8, 4, PINE_BARK, 40)
    roots(b, rng, radii[0], 5, PINE_BARK, 61)


def pine_b(b):
    """Old wind-bent pine: leaning stem, a few long heavy limbs high up that bear broad flat cloud layers, the crown
    swept to the lee side; bare lower trunk."""
    rng = random.Random(23)
    H = 11.6
    path = lambda z: (1.3 * (z / H) ** 2 + 0.25 * math.sin(0.6 * z), -0.7 * (z / H) ** 2 + 0.12 * (1 - math.cos(0.45 * z)))  # noqa: E731
    radii, rf = trunk(b, H, 0.27, path, PINE_BARK, 5.0, sides=12, tipf=0.07, furrow=0.06)
    lee = math.atan2(-0.7, 1.3)
    specs = []
    for z, a0, L in ((6.3, 0.3, 3.4), (7.7, 2.5, 3.1), (8.9, 4.6, 2.7), (9.9, 1.4, 2.0)):
        for k in range(2 if z < 9.5 else 1):
            az = a0 + k * 2.6 + rng.uniform(-0.3, 0.3)
            specs.append((z + k * 0.3, az, rng.uniform(20, 35), rng.uniform(-8, 4), L * rng.uniform(0.8, 1.0) * (1 + 0.25 * math.cos(az - lee))))
    pine_crown(b, rng, path, rf, specs, PINE_BARK[2], 200, 0.42, 4, r0=0.1)
    needle_cloud(b, rng, (*path(11.2), 11.0), lee, 1.0, 17, flat=0.5, count=3)
    stubs(b, rng, path, rf, 2.0, 5.6, 5, PINE_BARK, 240)
    roots(b, rng, radii[0], 5, PINE_BARK, 62)


def tier(b, c, z, R, h, m, rng, seed, base, droop, ragged, flag=0.0, flag_az=0.0, tilt=0.0, tilt_az=0.0):
    """One drooping spruce whorl: a low cone whose rim (2m points) scallops softly - long sprays and shallow notches -
    with spray lengths varying smoothly around the tree plus noise, an optional wind-flagged short side, sagging toward
    the tips, and a thin underside so the tier has body."""
    pts = 2 * m
    ph, p2, p3 = (rng.random() * TAU for _ in range(3))
    ang = [ph + (k + rng.uniform(-0.2, 0.2)) * TAU / pts for k in range(pts)]
    s, d = [], []
    for k, a in enumerate(ang):
        v = (1 + 0.1 * math.sin(2 * a + p2) + 0.08 * math.sin(3 * a + p3) - flag * max(0.0, math.cos(a - flag_az))) \
            * (1 - 0.4 * ragged * rng.random())
        if k % 2:
            v *= 0.9
        if math.cos(a - p3) > 0.85 and p2 < 2.5:  # about a third of the whorls miss a branch on one side
            v *= 0.55
        elif rng.random() < 0.12 * ragged:
            v *= 0.65
        s.append(v)
        d.append(droop * (0.7 + 0.6 * rng.random()) * (0.85 if k % 2 else 1.0))
    cx, cy = c

    def ring(f, zf):
        return [(cx + math.cos(ang[k]) * R * f * s[k], cy + math.sin(ang[k]) * R * f * s[k],
                 zf(k) + tilt * R * f * s[k] * math.cos(ang[k] - tilt_az)) for k in range(pts)]
    rings = [[(cx, cy, z + h)],
             ring(0.55, lambda k: z + 0.2 * h - 0.45 * d[k]),
             ring(1.0, lambda k: z - 1.3 * d[k]),
             ring(0.85, lambda k: z - 1.3 * d[k] - 0.12),
             [(cx, cy, z - 0.35 * h)]]
    b.loft(rings, col(base), mats=lambda i, k: col(base, 0.95 + 0.1 * hr(k, seed, i)))
    CLUSTERS.append((Vector((cx, cy, z)), R))


def spruce(b, seed, tiers, z0, ztop, Rmax, m, shape, droop, ragged, lean, bark_seed, stub_zs=None, flag=0.0):
    """Spruce: a dark inner foliage cone (no sky between whorls) wrapped in overlapping drooping tiers."""
    rng = random.Random(seed)
    H = ztop + 0.4
    path = lambda z: (lean * (z / H) ** 2, -0.4 * lean * (z / H) ** 2 + 0.05 * math.sin(z))  # noqa: E731
    radii, rf = trunk(b, H, 0.26, path, SPRUCE_BARK, bark_seed, tipf=0.05)
    Rz = lambda t: Rmax * (1 - 0.9 * t) ** shape  # noqa: E731
    flag_az = rng.uniform(0, TAU)
    gaps = [rng.uniform(0.6, 1.4) for _ in range(tiers - 1)]
    ts = [sum(gaps[:j]) / sum(gaps) for j in range(tiers)]  # uneven whorl spacing
    for j in range(tiers):
        t = ts[j]
        z = z0 + (ztop - 0.7 - z0) * t
        R = Rz(t) * rng.uniform(0.88, 1.1)
        tier(b, path(z), z, R, 0.7 + 0.35 * R, max(7, m + rng.choice((-1, 0, 0, 1)) - round(4 * t)), rng, seed * 10 + j,
             FOL[int(hr(j, seed) * len(FOL))], droop * (0.45 + 0.55 * (1 - t)), ragged, flag, flag_az,
             tilt=rng.uniform(0.02, 0.1), tilt_az=rng.uniform(0, TAU))
    cz = [z0 - 0.3 + (ztop - 1.4 - z0) * j / 5 for j in range(6)]  # inner cone, ending under the top tiers
    limb(b, [(*path(z), z) for z in cz], [0.5 * Rz(max(0.0, (z - z0) / (ztop - 0.7 - z0))) for z in cz], 8,
         lambda i, c: col(FOL[0], 0.75), col(FOL[0], 0.75), tip=True)
    x, y = path(ztop - 0.3)  # thin leader instead of a knob
    limb(b, [(x, y, ztop - 0.3), (x, y, ztop + 0.35), (x, y, ztop + 0.95)], [0.07, 0.04, 0.0], 5,
         lambda i, c: col(FOL[0], 0.9 + 0.1 * hr(i, c, seed)), col(FOL[0]), tip=True)
    if stub_zs:
        stubs(b, rng, path, rf, stub_zs[0], stub_zs[1], 5, SPRUCE_BARK, seed * 3)
    roots(b, rng, radii[0], 5, SPRUCE_BARK, seed + 5)


def spruce_a(b):
    spruce(b, 31, 18, 1.7, 11.4, 2.4, 10, 0.95, 0.85, 0.3, 0.1, 2.0, stub_zs=(0.9, 1.6))


def spruce_b(b):
    spruce(b, 47, 14, 2.6, 11.3, 3.0, 10, 0.75, 1.15, 0.75, 1.4, 6.0, stub_zs=(0.9, 2.3), flag=0.35)


def birch_zs(rng, H):
    """Trunk ring heights: wide white rows, each followed by a thin row that may carry dark lenticel dashes; the
    spacing and dash thickness vary, so no two marks line up."""
    zs = [0, 0.1, 0.3, 0.65, 0.9, 1.15, 1.4]  # finer rows at the foot give the dark base a ragged edge
    bands = set()
    while zs[-1] < H - 0.5:
        zs.append(zs[-1] + 0.16 + 0.42 * rng.random())
        bands.add(len(zs) - 1)  # the face row above this ring is thin: a mark row
        zs.append(zs[-1] + 0.02 + 0.06 * rng.random() ** 2)
    zs = [z for z in zs if z < H - 0.05] + [H]  # a last pair that overshoots must not fold the tip back
    return zs, bands


def birch_trunk(b, rng, H, r13, path, seed, sides=10):
    zs, bands = birch_zs(rng, H)
    marks = {}  # (row, column) -> dark; dashes run 1-3 columns, denser and longer low on the stem
    for i in sorted(bands):
        dens = 0.18 + 0.3 * smooth(4.0, 1.2, zs[i])
        c = 0
        while c < sides:
            if rng.random() < dens:
                run = rng.choice((1, 1, 2, 2, 3))
                for q in range(run):
                    marks[(i, (c + q) % sides)] = True
                c += run + 1
            else:
                c += 1

    def mats(i, c, z):
        if z < 0.65 or (z < 1.2 and hr(c, seed, 3) < (1.2 - z) * 1.6):  # ragged top edge of the dark foot
            return col(BIRCH_BASE[int(hr(i, c, seed) * 2)], 0.9 + 0.2 * hr(c, i, seed))
        if (i, c) in marks:
            return col(BIRCH_MARK, 0.9 + 0.3 * hr(c, i))
        if z > 1.5 and hr(i, c, seed + 9) < 0.02:  # odd scar
            return col(BIRCH_MARK, 1.2)
        g = hr(i // 3, c // 2, seed + 2)  # grey only in sparse, larger patches
        return col(BIRCH_WHITE[0 if g < 0.8 else (2 if g < 0.92 else 1)], 0.96 + 0.08 * hr(i, c, seed + 5))
    return trunk(b, H, r13, path, BIRCH_WHITE, seed, sides=sides, tipf=0.2, flare=0.5, zs=zs, bands=mats, lobes=2)


def birch_crown(b, rng, path, rf, ctr, rx, rz, masses, edges, seed, weep=0.0, zlo=None, top=None):
    """Connected birch crown: `masses` big lumpy leaf masses on the inner shell of the crown ellipsoid (they overlap
    into one body), `edges` smaller masses set on the surface of the big ones break the outline without floating free,
    and a branch grows from the stem into every big mass, so the wood vanishes into the leaves. `top` (a point, the stem
    tip) gets its own mass so the leader never pokes out. `weep` drops the lower masses and hangs their edges."""
    ctr = Vector(ctr)
    zlo = ctr.z - rz * 0.9 if zlo is None else zlo
    big = []
    for m in range(masses):
        az = m * 2.39996 + rng.uniform(-0.4, 0.4) + seed
        el = rng.uniform(-0.5, 0.7)
        p = ctr + Vector((math.cos(az) * math.cos(el) * rx * 0.5, math.sin(az) * math.cos(el) * rx * 0.5,
                          math.sin(el) * rz * 0.5 - weep * 0.25 * (1 - el)))
        big.append((p, rx * 0.55 * rng.uniform(0.7, 1.12), az))
    if top is not None:
        big.append((Vector(top) + Vector((0, 0, 0.05)), rx * 0.42, rng.uniform(0, TAU)))
    for m, (p, r, az) in enumerate(big):
        blob(b, p, r, seed * 7 + m, BIRCH_LEAF[m % 4], sq=(1.0, 0.95, 0.82), lat=4, lon=8, lump=0.26,
             under=0.6 + 0.3 * weep, yaw=az)
        CLUSTERS.append((p, r))
    for j, (p, r, az) in enumerate(big[:masses]):  # limbs from the stem, curving up into each mass
        z = zlo + (ctr.z - zlo) * (0.15 + 0.7 * j / max(1, masses - 1)) + rng.uniform(-0.2, 0.2)
        s = Vector((*path(z), z))
        v = p - s
        el = math.atan2(v.z, math.hypot(v.x, v.y))
        branch(b, path, rf, z, math.atan2(v.y, v.x), el + 0.35, el - 0.2, v.length * 0.85, 0.05, 0.015, BIRCH_TWIG[j % 2],
               seed + j, n=3, sides=5, wood=BIRCH_WHITE[1])
    for e in range(edges):  # sit on a big mass's outer side, slightly sunk in
        p0, r0, _ = big[e % len(big)]
        d = (p0 - ctr) + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.6, 0.9))) * rx * 0.5
        d.z -= weep * 0.4 * rx
        d.normalize()
        r = r0 * rng.uniform(0.42, 0.6)
        p = p0 + d * (r0 * 0.95)
        blob(b, p, r, seed * 13 + e, BIRCH_LEAF[(e + 1) % 4], sq=(1.0, 0.9, 0.85 + 0.35 * weep * max(0.0, -d.z)), lat=3,
             lon=7, lump=0.28, under=0.7 + 0.3 * weep, yaw=rng.uniform(0, TAU))
        CLUSTERS.append((p, r))
    return big


def birch_a(b):
    """Upright birch: tall ovoid crown lifted to one side, a forked leader carrying a lower side lobe, bare lower stem."""
    rng = random.Random(3)
    H = 6.3
    path = lambda z: (0.16 * math.sin(0.55 * z), 0.12 * (1 - math.cos(0.5 * z)))  # noqa: E731
    radii, rf = birch_trunk(b, rng, H, 0.22, path, 4.0)
    cx, cy = path(5.4)
    birch_crown(b, rng, path, rf, (cx + 0.2, cy - 0.1, 5.3), 1.6, 2.5, 6, 9, 4, weep=0.6, top=(*path(H), H))
    pts = branch(b, path, rf, 3.4, 1.1, math.radians(55), math.radians(35), 1.9, 0.085, 0.025, BIRCH_WHITE[1], 450, n=3,
                 sides=6)
    birch_crown(b, rng, lambda z: (pts[-1].x, pts[-1].y), lambda z: 0.03, pts[-1] + Vector((0.1, 0.05, 0.15)), 1.0, 0.8, 2, 3,
                9, zlo=pts[-1].z - 0.2, top=pts[-1])
    stubs(b, rng, path, rf, 1.8, 3.0, 3, [BIRCH_TWIG[0], BIRCH_MARK], 480)
    roots(b, rng, radii[0], 4, BIRCH_BASE, 63)


def birch_b(b):
    """Weeping two-stem birch: a broad crown whose lower masses hang down past the branch bases, and a smaller crown
    on the second stem merging into it."""
    rng = random.Random(9)
    H = 6.1
    path = lambda z: (0.1 * math.sin(0.8 * z), 0.2 * (1 - math.cos(0.45 * z)) * 0.5)  # noqa: E731
    path2 = lambda z: (0.34 + 0.2 * z, -0.12 - 0.08 * z)  # noqa: E731
    radii, rf = birch_trunk(b, rng, H, 0.22, path, 8.0)
    _, rf2 = birch_trunk(b, rng, 4.8, 0.12, path2, 12.0)
    cx, cy = path(5.15)
    birch_crown(b, rng, path, rf, (cx - 0.2, cy + 0.15, 5.15), 1.9, 1.4, 5, 9, 5, weep=1.0, top=(*path(H), H))
    x2, y2 = path2(4.2)
    birch_crown(b, rng, path2, rf2, (x2 + 0.35, y2 - 0.2, 4.2), 1.2, 0.95, 3, 4, 6, weep=0.8, top=(*path2(4.8), 4.8))
    roots(b, rng, radii[0], 4, BIRCH_BASE, 64)


def gnarl(b, rng, start, d, length, r0, rtip, seg, depth, kink=0.35, up=0.25, end="tip", kids=2, zmin=0.2, up_end=None,
          fing=False, rt=0.0):
    """Gnarled bare limb: jittery polyline with a thick base tapering fast toward the end; forks recursively; may end
    in a pale broken cap or a few twig fingers. `up_end` blends the upward drift from `up` (start) to `up_end` (tip):
    sag, then reach. `rt` > 0 (trunk radius) adds a swollen collar where the limb leaves the bark."""
    P = [Vector(start)]
    d = Vector(d).normalized()
    radii = [r0 * 1.1]
    if rt:
        P.append(P[0] + d * (rt + r0 * 0.4))
        radii.append(r0 * 1.4)
    k0 = len(P)
    for s in range(seg):
        u = up if up_end is None else up + (up_end - up) * s / max(1, seg - 1)
        d = (d + Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))) * kink + Vector((0, 0, u))).normalized()
        p = P[-1] + d * length / seg
        p.z = max(p.z, zmin)
        P.append(p)
        radii.append(r0 + (rtip - r0) * ((s + 1) / seg) ** 0.7)
    sides = 6 if r0 > 0.09 else 5
    limb(b, P, radii, sides, lambda i, c: col(DEAD[int(hr(i, c, depth + length) * 3)], 0.9 + 0.2 * hr(c, i, length)),
         col(BROKEN, 1.0), tip=(end == "tip"))
    if fing and end == "tip":
        nf = int(hr(length, depth, r0) * 3)  # 0-2 fingers; rng draws stay fixed so the limb layout does not shift
        for f in range(3):
            dd = ((P[-1] - P[-2]).normalized() + Vector((rng.uniform(-.6, .6), rng.uniform(-.6, .6), rng.uniform(-.2, .5)))).normalized()
            q = P[-1] + dd * rng.uniform(0.3, 0.5) * (0.6 + 0.8 * hr(f, length))
            if f >= nf:
                continue
            limb(b, [P[-1], (P[-1] + q) / 2 + Vector((0, 0, 0.03)), q], [0.03, 0.02, 0.0], 3,
                 lambda i, c: col(DEAD[1], 1.0), col(BROKEN), tip=True)
    if depth > 0 and length > 0.7:
        for j in rng.sample(range(k0 + 1, k0 + seg - 1), min(kids, seg - 2)):
            axis = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.3, 0.6))).cross(d).normalized()
            nd = (d * math.cos(math.radians(50)) + axis * math.sin(math.radians(50)))
            gnarl(b, rng, P[j], nd, length * rng.uniform(0.4, 0.6), max(radii[j] * 0.65, 0.03), 0.015, 3, depth - 1, kink,
                  up, "tip", 1, zmin, fing=fing)


def dead_trunk(b, H, path, seed, tipf):
    return trunk(b, H, 0.34, path, DEAD, seed, sides=10, tipf=tipf, flare=0.9, tip=False, furrow=0.06)


def splinter(b, top, specs):
    """Broken-off crown: pale jagged spikes standing out of the open stem top."""
    for d, L, r0 in specs:
        d = Vector(d).normalized()
        limb(b, [top, top + d * L * 0.45 + Vector((0.04, -0.03, 0)), top + d * L], [r0, r0 * 0.5, 0], 5,
             lambda i, c: col(DEAD[1] if i == 0 else BROKEN, 0.75 + 0.3 * hr(i, c, L)), col(BROKEN))


def dead_a(b):
    """Tall stout snag: thick stem snapped at the top into splinters; a few heavy crooked arms that sag out and hook
    upward, one torn off short; dark broken stubs."""
    rng = random.Random(61)
    H = 6.3
    path = lambda z: (0.35 * math.sin(0.8 * z) * z / H, 0.15 * (1 - math.cos(0.7 * z)))  # noqa: E731
    radii, rf = dead_trunk(b, H, path, 2.0, 0.5)
    top = Vector((*path(H), H))
    splinter(b, top, (((0.15, 0.1, 1), 1.75, 0.13), ((-0.5, 0.25, 1), 1.1, 0.1), ((0.5, -0.4, 1), 0.7, 0.08)))
    for z, d, L, r0, end, fing in ((2.5, (1, 0.3, 0.3), 2.7, 0.17, "tip", True), (3.4, (-1, 0.6, 0.15), 1.6, 0.15, "break", False),
                                   (4.3, (0.1, -1, 0.45), 2.4, 0.13, "tip", True), (5.2, (-0.7, -0.6, 0.8), 1.5, 0.1, "tip", True)):
        gnarl(b, rng, (*path(z), z), d, L, r0, 0.03, 5, 2, kink=0.4, up=-0.12, up_end=0.35, end=end, kids=2, fing=fing, rt=rf(z))
    for z, d in ((1.7, (0.8, 0.4, -0.1)), (3.9, (0.3, 1, 0.1))):
        gnarl(b, rng, (*path(z), z), d, 0.6, 0.07, 0.045, 2, 0, kink=0.2, up=0.0, end="break", rt=rf(z))
    roots(b, rng, radii[0], 5, DEAD, 65)


def dead_b(b):
    """Leaning snag with grasping arms: one long limb reaching out over the path, others sagging out and then reaching
    up into twig fingers or ending in breaks."""
    rng = random.Random(77)
    H = 6.6
    path = lambda z: (1.0 * (z / H) ** 2 + 0.12 * math.sin(1.2 * z), 0.12 * (1 - math.cos(0.9 * z)))  # noqa: E731
    radii, rf = dead_trunk(b, H, path, 6.0, 0.42)
    top = Vector((*path(H), H))
    splinter(b, top, (((0.35, 0.1, 1), 1.4, 0.11), ((-0.5, 0.3, 1), 0.95, 0.08), ((0.1, -0.6, 1), 0.6, 0.06)))
    for z, d, L, r0, end in ((3.5, (1, 0.2, 0.05), 3.3, 0.16, "tip"), (2.6, (-1, -0.3, 0.2), 1.8, 0.12, "break"),
                             (4.7, (-0.3, 0.9, 0.3), 2.4, 0.12, "tip"), (3.1, (-0.6, 0.8, 0.0), 2.0, 0.1, "tip")):
        gnarl(b, rng, (*path(z), z), d, L, r0, 0.03, 6, 2, kink=0.35, up=-0.2, up_end=0.4, end=end, kids=2, fing=True, rt=rf(z))
    for z, d in ((1.7, (0.6, 1, 0)), (5.4, (-0.9, -0.2, 0.2))):
        gnarl(b, rng, (*path(z), z), d, 0.6, 0.07, 0.04, 2, 0, kink=0.2, up=0.0, end="break", rt=rf(z))
    roots(b, rng, radii[0], 5, DEAD, 66)


# --- shading ---------------------------------------------------------------------------------------------------

def smooth(a, b, x):
    t = max(0.0, min(1.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


def finish_colours(ob, kind, seed):
    """Writes the per-vertex 'Weather' layer that flatten() multiplies into the flat face colours, and returns the
    custom normals for foliage vertices ({vertex: normal}).
    Foliage is grouped by the foliage mass (CLUSTERS) it is nearest to, not by mesh island, so overlapping blobs shade
    as one mass: dark underneath and deep inside, light on top of each mass and of the whole crown. Normals point out of
    the crown and out of the mass (pine: mostly per mass, layered clouds; spruce: out of the cone; birch: mostly per
    crown). Bark: darker at the foot, kind-specific ageing, moss on one side of the lower trunk, pale lichen on dead wood."""
    me = ob.data
    P = [v.co.copy() for v in me.vertices]
    fol_mat = [int(m.name[1:7], 16) in FOLIAGE for m in me.materials]
    fol = [False] * len(P)
    for p in me.polygons:
        if fol_mat[p.material_index]:
            for v in p.vertices:
                fol[v] = True
    fi = [i for i in range(len(P)) if fol[i]]
    H = max(p.z for p in P)
    if fi:
        assert CLUSTERS, "foliage without recorded clusters"
        zs = [P[i].z for i in fi]
        flo, fhi = min(zs), max(zs)
        crown = Vector((sum(P[i].x for i in fi) / len(fi), sum(P[i].y for i in fi) / len(fi), flo + 0.45 * (fhi - flo)))
        crown_r = max((P[i] - crown).length for i in fi)
    w_out, w_loc = {"pine": (0.35, 0.5), "spruce": (0.6, 0.25)}.get(kind, (0.55, 0.3))
    moss_az = hr(seed) * TAU
    cols, normals = [], {}
    for i, p in enumerate(P):
        if fol[i]:
            c, r = min(CLUSTERS, key=lambda q: (p - q[0]).length / q[1])
            hc = max(0.0, min(1.0, (p.z - c.z + 0.6 * r) / (1.3 * r)))
            hk = (p.z - flo) / max(fhi - flo, 1e-3)
            m = (0.58 + 0.32 * hc + 0.3 * hk) * (0.8 + 0.3 * min(1.0, (p - crown).length / crown_r)) \
                * (0.95 + 0.1 * hr(p.x * 5, p.y * 5, p.z * 5))
            cols.extend((m * 0.98, m, m * 0.94, 1.0))
            if kind == "spruce":  # out of the cone: horizontal from the tier's stem point, tipped up
                out = (Vector((p.x - c.x, p.y - c.y, 0)).normalized() + Vector((0, 0, 0.45))).normalized()
            else:
                out = (p - crown).normalized()
            normals[i] = (out * w_out + (p - c).normalized() * w_loc + me.vertices[i].normal * 0.15).normalized()
            continue
        z, rad = p.z, math.hypot(p.x, p.y)
        f = z / H
        r = g = b_ = 0.8 + 0.25 * smooth(0.0, 0.5, f)
        if kind == "pine":  # grey-brown foot, orange-red upper stem and limbs
            u = smooth(0.45, 0.85, f)
            r, b_ = r * (1 + 0.4 * u), b_ * (1 - 0.3 * u)
        elif kind == "birch":
            r = g = b_ = 0.9 + 0.15 * f
        elif kind == "dead":  # weathered silver on the outer wood, darker bark near the foot
            s_ = max(0.0, min(1.0, 0.35 * f + 0.2 * rad))
            r = g = b_ = (0.8 + 0.6 * s_) * (0.92 + 0.16 * hr(p.x * 4, p.y * 4, z * 4))
            b_ *= 1.05
            if z > 1.0 and hr(round(p.x * 2.5) * 7 + round(p.y * 2.5), round(z * 2.5), 9) > 0.9:  # pale lichen patches
                r, g, b_ = r * 1.5, g * 1.55, b_ * 1.3
        if z < 0.3 and rad > 0.2:
            r, g, b_ = r * 0.85, g * 0.85, b_ * 0.85
        side = 0.5 + 0.5 * math.cos(math.atan2(p.y, p.x) - moss_az)  # moss grows on one side of the lower trunk
        mm = 0.8 * smooth(1.0, 0.15, z) * (0.35 + 0.65 * smooth(0.1, 0.9, side))
        r, g, b_ = r * (1 - mm * 0.25), g * (1 + mm * 0.7), b_ * (1 - mm * 0.15)
        cols.extend((r, g, b_, 1.0))
    layer = me.color_attributes.new("Weather", "FLOAT_COLOR", "POINT")
    layer.data.foreach_set("color", cols)
    return normals


def soft_normals(ob, normals):
    """Custom per-corner normals: foliage vertices get the given normal, everything else keeps its own."""
    me = ob.data
    corner = [n.vector.copy() for n in me.corner_normals]
    me.normals_split_custom_set([normals.get(l.vertex_index, corner[i]) for i, l in enumerate(me.loops)])


ASSETS = [
    ("plant_pine_a", pine_a, (10, 12.5)), ("plant_pine_b", pine_b, (10, 12.5)),
    ("plant_spruce_a", spruce_a, (10, 12.5)), ("plant_spruce_b", spruce_b, (10, 12.5)),
    ("plant_birch_a", birch_a, (6.5, 7.6)), ("plant_birch_b", birch_b, (6.5, 7.6)),
    ("plant_dead_a", dead_a, (7.5, 8.5)), ("plant_dead_b", dead_b, (7.5, 8.5)),
]


def build_asset(stem, build, hrange, x):
    """Builds one tree into the scene (at x for the preview .blend), returns (object, tris)."""
    _MATS.clear()
    CLUSTERS.clear()
    b = MeshBuilder()
    build(b)
    ob = b.build(stem, None, bpy.context.scene.collection, smooth_angle=math.radians(42))
    ob.select_set(False)
    normals = finish_colours(ob, stem.split("_")[1], sum(map(ord, stem)))
    bc.flatten([ob])
    soft_normals(ob, normals)
    vc, shared = bpy.data.materials["VertexColour"], bpy.data.materials.get("Foliage")
    if shared is None:
        vc.name = "Foliage"
    else:  # every tree shares the one white material
        ob.data.materials[0] = shared
        bpy.data.materials.remove(vc)
    n, bad = pack.check_islands(ob)
    assert not bad, f"{stem}: " + "; ".join(bad[:3])
    tris, _, lo, hi = pack.stats([ob])
    assert tris <= MAX_TRIS, f"{stem}: {tris} triangles > {MAX_TRIS}"
    assert abs(lo.z) < 1e-5, f"{stem}: base at z={lo.z}"
    assert hrange[0] <= hi.z <= hrange[1], f"{stem}: height {hi.z:.2f} outside {hrange}"
    return ob, tris, lo, hi, n


def main():
    only = next((a.split("=", 1)[1].split(",") for a in pack.ARGS if a.startswith("--only=")), None)
    here = os.path.dirname(os.path.abspath(__file__))
    blend = os.path.join(here, "forest_trees.blend")
    outs = {stem: os.path.join(pack.ROOT, "public", "models", stem + ".glb") for stem, _, _ in ASSETS}
    existing = [p for p in [blend] + list(outs.values()) if os.path.exists(p)]
    if existing and not pack.FORCE:
        raise FileExistsError("refusing to overwrite (pass -- --force): " + ", ".join(existing))
    results = []
    pack.reset()
    for i, (stem, build, hrange) in enumerate(ASSETS):
        if only and stem not in only:
            continue
        try:
            ob, tris, lo, hi, n = build_asset(stem, build, hrange, i)
            results.append((stem, ob, tris, lo, hi, n, None))
        except Exception as e:
            traceback.print_exc()
            results.append((stem, None, 0, None, None, 0, f"{type(e).__name__}: {e}"))
    if all(r[6] is None for r in results):
        os.makedirs(os.path.dirname(next(iter(outs.values()))), exist_ok=True)
        for stem, ob, *_ in results:  # export one tree at a time, each at the origin
            for o in bpy.context.scene.objects:
                o.select_set(o is ob)
            bpy.context.view_layer.objects.active = ob
            bpy.ops.export_scene.gltf(filepath=outs[stem], export_format="GLB", export_apply=True, export_yup=True,
                                      use_selection=True, **pack.EXPORT_OPTS)
        for i, (stem, ob, *_) in enumerate(results):  # preview layout for the .blend only (after export)
            ob.location.x = (i - 3.5) * 8
        if not only:  # a partial run must not replace the 8-tree preview
            bpy.context.preferences.filepaths.save_version = 0
            bpy.ops.wm.save_as_mainfile(filepath=blend)
    print("\n=== FOREST TREES REPORT ===")
    for stem, ob, tris, lo, hi, n, err in results:
        print(f"FAIL {stem}: {err}" if err else
              f"OK   {stem}: tris={tris} islands={n} bbox=({lo.x:.2f},{lo.y:.2f},{lo.z:.2f})..({hi.x:.2f},{hi.y:.2f},{hi.z:.2f})")
    if any(r[6] for r in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
