"""Forest landmarks (Environment Phase 1): watchtower, cabin, dead-tree landmark, ritual site, trailhead board, fallen pine.

Facts for the GateGuard hook: run by hand through the Blender CLI only; props.js loads public/models/kit_landmarks.glb through
models.js (id kitLandmarks) and places named pieces with Builder.place(); no other script builds these shapes (the procedural
stand-ins in props.js remain as the fallback).
Run:  blender.exe -b --factory-startup --python-exit-code 1 --python assets/models/blender/generate_landmarks.py -- --force

All shapes are authored in the game's own coordinates (x right, y up, z toward the front/door) and converted by P().
Every piece is laid out in its own slot along Blender X so weathering ambient occlusion never sees its neighbours; the exporter
recentres the whole file, and Builder.place() recentres each clone by its own bounding box. The footprint centre of each piece in
its design frame is printed as "CENTRE name x z": props.js passes it to place() so the design coordinates (cloth attach points,
platform edges, door hinge) land exactly where the procedural version stood.

Pieces (node names Land_*): Tower, Tower_Ladder, Cabin, Dead_Tree, Ritual_Stones, Ritual_Effigy, Ritual_Ground, Trail_Board,
Fallen_Pine.
"""
import math
import os
import random
import sys
import traceback

import bpy
from mathutils import Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_common as bc  # noqa: E402

MeshBuilder, move = bc.MeshBuilder, bc.move
TAU = math.tau
CENTRES = {}


def P(x, y, z):
    """Game coordinates (x, y up, z toward the front) -> Blender (x, -z, y up)."""
    return Vector((x, -z, y))


def limb(b, pts, radii, mat, sides=8, rnd=None, jag=0.0, ridge=0.0):
    """Tapering, slightly irregular round timber along game-coordinate points; radius 0 closes it to a point."""
    pts = [P(*p) for p in pts]
    n = len(pts)
    rings, N = [], None
    for i, p in enumerate(pts):
        T = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
        ref = N if N is not None else (Vector((0, 0, 1)) if abs(T.z) < 0.9 else Vector((1, 0, 0)))
        N = ref - T * ref.dot(T)
        N = N.normalized() if N.length > 1e-6 else T.orthogonal().normalized()
        B = T.cross(N)
        r = radii[i]
        if r <= 1e-6:
            rings.append([p])
            continue
        ring = []
        for k in range(sides):
            a = k * TAU / sides
            f = 1 + ridge * (0.5 if k % 2 else -0.5) + (jag * (rnd.random() - 0.5) if rnd else 0.0)
            ring.append(p + (N * math.cos(a) + B * math.sin(a)) * r * f)
        rings.append(ring)
    b.loft(rings, mat, cap_mat=mat)


def bark(b, pts, radii, mat, rnd, count, thick=0.035):
    """Broken ridges of bark lying along a trunk given as limb() points and radii."""
    for _ in range(count):
        i = rnd.randrange(len(pts) - 1)
        a = rnd.random() * TAU
        axis = (Vector(pts[i + 1]) - Vector(pts[i])).normalized()
        u = axis.orthogonal().normalized()
        out = u * math.cos(a) + axis.cross(u) * math.sin(a)
        t0 = rnd.random() * 0.4
        t1 = t0 + 0.3 + 0.3 * rnd.random()
        run = [Vector(pts[i]).lerp(Vector(pts[i + 1]), t) + out * (radii[i] + (radii[i + 1] - radii[i]) * t) * 1.04 for t in (t0, (t0 + t1) / 2, t1)]
        limb(b, [tuple(v) for v in run], [thick * 0.5, thick, 0.0], mat, 5)


def timber(b, a, c, w, t, mat, hint=None):
    """Square-section strip from a to c (game coordinates), w wide and t thick, centred on the a-c line."""
    a, c = P(*a), P(*c)
    d = (c - a).normalized()
    up = P(*hint) if hint else (Vector((0, 0, 1)) if abs(d.z) < 0.85 else Vector((1, 0, 0)))
    b.box(a, c, up, w, t / 2, mat, below=t / 2)


def rock(b, c, sx, sy, sz, mat, rnd, yaw=0.0, top=0.75, tilt=(0.0, 0.0), n=8, stations=4, rough=0.16):
    """Rough stone block standing on c (base centre, game coordinates)."""
    rings = []
    for j in range(stations):
        t = j / (stations - 1)
        prof = (0.88 + 0.12 * math.sin(math.pi * min(1.0, t * 1.3))) * (1 - (1 - top) * t ** 1.6)
        ring = []
        for k in range(n):
            a = k * TAU / n + 0.3
            f = 1 + rough * (rnd.random() - 0.5) * 2
            x = math.cos(a) * sx / 2 * prof * f
            z = math.sin(a) * sz / 2 * prof * f
            xr = x * math.cos(yaw) + z * math.sin(yaw) + tilt[0] * t * sy
            zr = -x * math.sin(yaw) + z * math.cos(yaw) + tilt[1] * t * sy
            ring.append(P(c[0] + xr, c[1] + t * sy * (0.97 + 0.06 * rnd.random()), c[2] + zr))
        rings.append(ring)
    b.loft(rings, mat, cap_mat=mat)


def disc(b, c, r, h, mat, rnd=None, n=16, jag=0.1):
    """Flat irregular pad lying on y = c[1]."""
    def ring(y):
        return [P(c[0] + math.cos(q * TAU / n) * r * (1 + (jag * (rnd.random() - 0.5) if rnd else 0)),
                  y, c[2] + math.sin(q * TAU / n) * r * (1 + (jag * (rnd.random() - 0.5) if rnd else 0))) for q in range(n)]
    b.loft([ring(c[1]), ring(c[1] + h)], mat, cap_mat=mat)


def finish(k, name, builder, slot):
    """Adds the piece, records its design-frame footprint centre and parks it in its own slot along X."""
    vs = [Vector(v) for v in builder.verts]
    lo = Vector(tuple(min(v[i] for v in vs) for i in range(3)))
    hi = Vector(tuple(max(v[i] for v in vs) for i in range(3)))
    cx, cy = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
    CENTRES[name] = (round(cx, 3), round(-cy, 3), round(lo.z, 3), round(hi.z, 3))
    o = k.add(name, builder, math.radians(40))
    o.data.transform(move((slot % 3 - 1) * 20.0 - cx, (slot // 3 - 1) * 20.0 - cy, 0.0))  # 3x3 grid keeps coordinates small for the island volume check
    o.data.update()
    return o


def streak(p, n, kind):
    """Long vertical rain streaks on wood and stone."""
    m = noise.noise(Vector((p.x * 5.0, p.y * 5.0, p.z * 0.6)))
    f = 1.0 - 0.32 * max(0.0, m - 0.05) / 0.5
    return (f, f, f * 1.02)


def mats(k):
    M = {}
    def mat(name, rgb, *args):  # 0.55: matches the baked value of the older wood kits, so the landmarks sit in the night palette
        return k.mat(name, tuple(c * 0.55 for c in rgb), *args)
    M["wood"] = mat("PlankWood", (0.44, 0.33, 0.22), 0.95)
    M["dark"] = mat("TimberDark", (0.3, 0.22, 0.15), 0.95)
    M["grey"] = mat("BoardGrey", (0.5, 0.46, 0.4), 0.95)
    M["paint"] = mat("PaintFaded", (0.46, 0.22, 0.17), 0.9)
    M["log"] = mat("LogBark", (0.4, 0.3, 0.2), 0.97)
    M["bark"] = mat("BarkDead", (0.36, 0.32, 0.28), 0.97)
    M["pale"] = mat("WoodExposed", (0.62, 0.5, 0.36), 0.9)
    M["shingle"] = mat("ShingleWood", (0.34, 0.27, 0.21), 0.95)
    M["stone"] = mat("StoneGrey", (0.27, 0.28, 0.25), 0.95)
    M["moss"] = mat("MossDark", (0.18, 0.24, 0.08), 1.0)
    M["iron"] = mat("IronRust", (0.3, 0.24, 0.2), 0.7, 0.5)
    M["cloth"] = mat("ClothRag", (0.55, 0.5, 0.42), 0.95)
    M["red"] = mat("ClothRed", (0.5, 0.14, 0.1), 0.95)
    M["rope"] = mat("RopeTwine", (0.5, 0.42, 0.3), 0.95)
    M["chalk"] = mat("ChalkPale", (0.78, 0.76, 0.68), 0.9)
    M["soil"] = mat("SoilDirt", (0.28, 0.2, 0.14), 1.0)
    M["ash"] = mat("AshBlack", (0.07, 0.06, 0.05), 1.0)
    M["wax"] = mat("WaxCream", (0.8, 0.74, 0.58), 0.8)
    M["paper"] = mat("PaperMap", (0.66, 0.62, 0.5), 0.95)
    return M


# --- watchtower -------------------------------------------------------------------------------------------------------

def LEG(y):
    return 1.80 - 0.17 * y / 10.2  # the legs lean in towards the top


def face_pt(face, u, y):
    lc = LEG(y)
    return (u * lc, y, (1 if face == 0 else -1) * lc) if face < 2 else ((1 if face == 2 else -1) * lc, y, u * lc)


def build_tower(k, M, slot):
    rnd = random.Random(31)
    b = MeshBuilder()
    for sx in (-1, 1):
        for sz in (-1, 1):
            timber(b, (sx * 1.80, 0.0, sz * 1.80), (sx * 1.63, 10.2, sz * 1.63), 0.26, 0.26, M["dark"], (1, 0, 0))
            rock(b, (sx * 1.80, -0.05, sz * 1.80), 0.62, 0.26, 0.62, M["stone"], rnd)  # footing stone
    levels = [0.55, 3.6, 6.9, 9.75]
    for y in levels:  # horizontal ties on all four faces
        for face in range(4):
            timber(b, face_pt(face, -1, y), face_pt(face, 1, y), 0.15, 0.1, M["dark"])
    for bay in range(3):
        y0, y1 = levels[bay], levels[bay + 1]
        for face in range(4):
            for diag, (ua, ub) in enumerate(((-1, 1), (1, -1))):
                a, c = face_pt(face, ua, y0), face_pt(face, ub, y1)
                if (bay, face, diag) in ((0, 0, 1), (1, 3, 0)):
                    continue  # a missing brace
                if (bay, face, diag) == (2, 1, 0):  # snapped brace: the lower stub and a piece dangling from the upper leg
                    mid = tuple(a[i] + (c[i] - a[i]) * 0.52 for i in range(3))
                    timber(b, a, mid, 0.12, 0.07, M["dark"])
                    hang = tuple(c[i] + (a[i] - c[i]) * 0.3 for i in range(3))
                    timber(b, c, (hang[0] + 0.1, hang[1] - 0.05, hang[2]), 0.12, 0.07, M["dark"])
                    continue
                timber(b, a, c, 0.12, 0.07, M["wood"])
    for y in levels:  # bolt heads where the ties meet the legs
        for sx in (-1, 1):
            for sz in (-1, 1):
                lc = LEG(y)
                b.tube(P(sx * lc, y, sz * lc + sz * 0.13), P(sx * lc, y, sz * lc + sz * 0.17), 0.028, 6, M["iron"])
    # Platform: joists, rim joists and individual floorboards (some broken, one missing), a hatch at the ladder.
    for z in (-2.0, -1.0, 0.0, 1.0, 2.0):
        timber(b, (-2.1, 9.93, z), (2.1, 9.93, z), 0.16, 0.2, M["dark"])
    for x in (-2.0, 2.0):
        timber(b, (x, 9.93, -2.1), (x, 9.93, 2.1), 0.16, 0.2, M["dark"])
    for i in range(20):
        z = -2.0 + i * 0.211
        w = 0.2 + 0.01 * rnd.random()
        edge = 0 if i in (0, 19) else 1
        a, c = -2.1 + 0.04 * rnd.random() * edge, 2.1 - 0.04 * rnd.random() * edge
        y = 10.05 + 0.006 * rnd.random()
        if i == 15:
            continue
        if i in (6, 13):
            c = 0.1 + rnd.random() * 0.3
        if i >= 17:  # ladder hatch
            timber(b, (a, y, z), (-0.45, y, z), w, 0.05, M["wood"])
            timber(b, (0.45, y, z), (c, y, z), w, 0.05, M["wood"])
            continue
        timber(b, (a, y, z), (c, y, z), w, 0.05, M["wood"])
    # Cabin: corner posts, a half wall of faded-paint boards, a closed back wall and the open front.
    for sx in (-1, 1):
        for sz in (-1, 1):
            timber(b, (sx * 2.0, 10.15, sz * 2.0), (sx * 2.0, 12.5, sz * 2.0), 0.14, 0.14, M["dark"], (1, 0, 0))
    for side in range(4):
        n_b = 26 if side < 2 else 25
        for i in range(n_b):
            u = -2.04 + i * (4.08 / (n_b - 1))
            top = 11.25 - (0.1 + 0.35 * rnd.random() if rnd.random() < 0.16 else 0.0)
            if side == 1:  # north: closed up to the eaves
                top = 12.3 - (0.3 + 0.6 * rnd.random() if rnd.random() < 0.22 else 0.0)
            if side == 0 and abs(u) < 0.55:  # entry gap at the ladder
                continue
            if side == 3 and 0.2 < u < 1.2 and (i % 2 or u >= 0.7):
                continue  # missing boards
            pos = (u, 10.2, (1 if side == 0 else -1) * 2.06) if side < 2 else ((1 if side == 2 else -1) * 2.06, 10.2, u)
            top_p = (pos[0], top, pos[2])
            timber(b, pos, top_p, 0.155, 0.04, M["paint"], (0, 0, 1) if side < 2 else (1, 0, 0))
    # Top rails; the east one is snapped and hangs, the front one stops at the ladder gap.
    timber(b, (2.0, 11.3, -2.0), (2.0, 11.3, 0.3), 0.1, 0.08, M["dark"])
    timber(b, (2.0, 11.3, 0.3), (2.0, 10.85, 1.05), 0.1, 0.08, M["dark"])
    timber(b, (-2.0, 11.3, 2.06), (-0.55, 11.3, 2.06), 0.1, 0.08, M["dark"])
    timber(b, (0.55, 11.3, 2.06), (2.0, 11.3, 2.06), 0.1, 0.08, M["dark"])
    timber(b, (-2.0, 11.3, -2.06), (2.0, 11.3, -2.06), 0.1, 0.08, M["dark"])
    timber(b, (-2.06, 11.3, -2.0), (-2.06, 11.3, 2.0), 0.1, 0.08, M["dark"])
    for sx in (-1, 1):  # knee braces between posts and rails
        for sz in (-1, 1):
            timber(b, (sx * 2.0, 11.55, sz * 2.0), (sx * 2.0, 11.3, sz * 1.45), 0.07, 0.06, M["wood"])
            timber(b, (sx * 2.0, 11.55, sz * 2.0), (sx * 1.45, 11.3, sz * 2.0), 0.07, 0.06, M["wood"])
    # Roof: ridge, rafters, deck boards running down the slope and shingle rows on top, with a storm-torn patch.
    ey, ridge, ez = 12.45, 13.4, 2.5
    sl = math.hypot(ez, ridge - ey)

    def nrm(sz):
        return (0, ez / sl, sz * (ridge - ey) / sl)
    timber(b, (-2.6, ridge, 0), (2.6, ridge, 0), 0.2, 0.14, M["dark"])
    for sz in (-1, 1):
        for i in range(9):
            x = -2.3 + i * 0.575
            timber(b, (x, ey, sz * ez), (x, ridge, 0), 0.09, 0.11, M["dark"], nrm(sz))
    timber(b, (-2.2, ey, -2.0), (2.2, ey, -2.0), 0.12, 0.12, M["dark"])
    timber(b, (-2.2, ey, 2.0), (2.2, ey, 2.0), 0.12, 0.12, M["dark"])
    for sz in (-1, 1):
        for i in range(26):  # deck boards
            x = -2.55 + i * 0.204
            if sz == 1 and i in (13, 14):
                continue
            timber(b, (x, ey + 0.02, sz * ez), (x, ridge + 0.02, 0), 0.2, 0.03, M["wood"], nrm(sz))
        for row in range(5):
            for col in range(14):
                x = -2.5 + col * 0.385 + (0.19 if row % 2 else 0.0)
                if x > 2.55 or x < -2.6:
                    continue
                if sz == 1 and 3 <= col <= 8 and row in (1, 2, 3) and rnd.random() < 0.85:
                    continue
                if rnd.random() < 0.07:
                    continue
                s0, s1 = row * 0.5, row * 0.5 + 0.62
                if rnd.random() < 0.1:
                    s1 -= 0.2
                low = (x, ey + (ridge - ey) * (s0 / sl) + 0.075, sz * (ez - ez * s0 / sl))  # above the deck boards; the lower end lifts over the row below
                hi = (x, ey + (ridge - ey) * (min(s1, sl) / sl) + 0.052, sz * (ez - ez * min(s1, sl) / sl))
                timber(b, low, hi, 0.36, 0.022, M["dark" if (row * 7 + col) % 5 == 0 else "shingle"], nrm(sz))
    timber(b, (-2.6, ridge + 0.13, 0), (2.6, ridge + 0.13, 0), 0.34, 0.05, M["shingle"], (0, 1, 0))  # ridge cap
    return finish(k, "Tower", b, slot)


def build_ladder(k, M, slot):
    b = MeshBuilder()
    zl = 1.95
    for sx in (-1, 1):
        timber(b, (sx * 0.25, 0.0, zl), (sx * 0.25 + sx * 0.01, 10.95, zl), 0.075, 0.055, M["wood"], (0, 0, 1))
    for i in range(22):
        y = 2.6 + 0.35 * i
        if y > 10.4 or i in (9, 14):
            continue  # missing rungs
        x1 = 0.22 if i != 7 else 0.05  # a snapped rung stub
        timber(b, (-0.22, y, zl), (x1, y, zl), 0.045, 0.045, M["pale"], (0, 1, 0))
        if i == 7:
            timber(b, (0.2, y, zl), (0.24, y - 0.04, zl), 0.045, 0.045, M["pale"], (0, 1, 0))
    for y in (3.6, 6.9, 9.75):  # standoff blocks from the ladder to the tower tie
        for sx in (-1, 1):
            timber(b, (sx * 0.25, y, 1.78), (sx * 0.25, y, 1.93), 0.07, 0.1, M["dark"], (0, 1, 0))
    timber(b, (-0.3, 0.04, 2.95), (0.15, 0.04, 2.8), 0.06, 0.05, M["pale"], (0, 1, 0))  # the broken lower rungs on the ground
    timber(b, (0.1, 0.04, 3.2), (0.55, 0.04, 3.45), 0.06, 0.05, M["pale"], (0, 1, 0))
    return finish(k, "Tower_Ladder", b, slot)


# --- cabin ------------------------------------------------------------------------------------------------------------

def build_cabin(k, M, slot):
    rnd = random.Random(41)
    D, F = 5.0, 0.3
    b = MeshBuilder()
    # Foundation, joists and individual floorboards.
    for x in (-2.7, 0.0, 2.7):
        for z in (-2.2, 0.0, 2.2):
            rock(b, (x, -0.02, z), 0.5, 0.2, 0.5, M["stone"], rnd)
    for x in (-2.6, 0.0, 2.6):
        timber(b, (x, 0.14, -2.6), (x, 0.14, 2.6), 0.18, 0.16, M["dark"])
    for i in range(30):
        x = -2.9 + i * 0.2
        if i in (11, 12):  # two boards broken through: a ragged hole, not a missing strip
            for z0, z1 in ((-2.43, 0.25 + 0.2 * (i - 11)), (1.25 - 0.25 * (i - 11), 2.42)):
                timber(b, (x, F - 0.03, z0), (x, F - 0.03, z1), 0.19, 0.06, M["wood"])
            continue
        timber(b, (x, F - 0.03, -2.45 + 0.05 * rnd.random()), (x, F - 0.03 + 0.01 * (i == 21), 2.45 - 0.05 * rnd.random()), 0.19, 0.06, M["wood"])
    # Log walls: every course sticks out past the corner; the door and two windows are cut out of them.
    for i in range(8):
        y = F + 0.17 + 0.32 * i
        yo = y + 0.16
        for zs in (-1, 1):  # front and back walls, logs along x
            z = zs * D / 2
            segs = [(-3.32, 3.32)]
            if zs == 1 and i < 6:
                segs = [(-3.32, -0.53), (0.53, 3.32)]
            for x0, x1 in segs:
                n = 6
                pts = [(x0 + (x1 - x0) * j / (n - 1), y + 0.012 * math.sin(j * 1.3 + i), z + 0.012 * math.sin(j * 0.9 + i * 2)) for j in range(n)]
                limb(b, pts, [0.17 - 0.008 * j / n for j in range(n)], M["log"], 9, rnd, 0.07)
        for xs in (-1, 1):  # side walls, logs along z, half a course higher
            x = xs * 3.0
            segs = [(-2.82, 2.82)]
            cz = 0.5 if xs == 1 else -0.6
            if i in (3, 4):
                segs = [(-2.82, cz - 0.46), (cz + 0.46, 2.82)]
            for z0, z1 in segs:
                n = 6
                pts = [(x + 0.012 * math.sin(j + i), yo + 0.012 * math.sin(j * 1.1 + i), z0 + (z1 - z0) * j / (n - 1)) for j in range(n)]
                limb(b, pts, [0.17 - 0.006 * j / n for j in range(n)], M["log"], 9, rnd, 0.07)
    # Gable ends above the side walls: vertical boards following the roof line.
    rise = 1.45
    for xs in (-1, 1):
        for i in range(32):
            z = -2.48 + i * 0.1575
            top = 3.0 + rise * (1 - abs(z) / 2.95) - 0.05 - (0.12 if rnd.random() < 0.1 else 0.0)
            timber(b, (xs * 3.0, 2.86, z), (xs * 3.0, top, z), 0.155, 0.05, M["paint"], (1, 0, 0))
    # Door frame and lintel.
    for sx in (-1, 1):
        timber(b, (sx * 0.545, F, D / 2), (sx * 0.545, F + 2.05, D / 2), 0.09, 0.4, M["dark"], (0, 0, 1))
    timber(b, (-0.62, F + 2.07, D / 2), (0.62, F + 2.07, D / 2), 0.1, 0.4, M["dark"], (0, 1, 0))
    timber(b, (-0.5, F + 0.02, D / 2), (0.5, F + 0.02, D / 2), 0.36, 0.05, M["wood"], (0, 1, 0))
    # The door hangs open on its right hinge; boards, Z-brace, strap hinges and a handle.
    o = 1.1
    h0 = (0.5, 0.0, D / 2 + 0.11)
    u = (-math.cos(o), 0.0, math.sin(o))
    nm = (math.sin(o), 0.0, math.cos(o))

    def pos(s, y, off=0.0):
        return (h0[0] + u[0] * s + nm[0] * off, F + y, h0[2] + u[2] * s + nm[2] * off)
    for j in range(6):
        s = 0.075 + 0.15 * j
        top = 2.0 - (0.18 if j == 5 else 0.0)
        timber(b, pos(s, 0.0), pos(s, top), 0.148, 0.045, M["wood"], nm)
    timber(b, pos(0.05, 0.25, 0.03), pos(0.85, 1.75, 0.03), 0.09, 0.025, M["dark"], nm)
    for y in (0.3, 1.0, 1.7):
        timber(b, pos(0.0, y, 0.03), pos(0.45, y, 0.03), 0.07, 0.015, M["iron"], nm)
        b.tube(P(*pos(0.0, y, 0.0)), P(*pos(0.0, y + 0.09, 0.0)), 0.022, 8, M["iron"])
    timber(b, pos(0.72, 0.95, 0.04), pos(0.8, 0.95, 0.04), 0.1, 0.012, M["iron"], nm)  # latch plate and handle
    b.tube(P(*pos(0.74, 0.97, 0.04)), P(*pos(0.74, 0.97, 0.12)), 0.012, 6, M["iron"])
    b.tube(P(*pos(0.74, 0.97, 0.12)), P(*pos(0.62, 0.97, 0.12)), 0.012, 6, M["iron"])
    # Window frames. East: boarded up, one board dangling. West: the shutter hangs from one hinge, the opening is bare.
    for xs, cz in ((1, 0.5), (-1, -0.6)):
        x = xs * 3.0
        for zz in (cz - 0.5, cz + 0.5):
            timber(b, (x, F + 1.1, zz), (x, F + 1.85, zz), 0.08, 0.4, M["dark"], (1, 0, 0))
        timber(b, (x, F + 1.1, cz - 0.5), (x, F + 1.1, cz + 0.5), 0.4, 0.06, M["dark"], (0, 1, 0))
        timber(b, (x, F + 1.87, cz - 0.5), (x, F + 1.87, cz + 0.5), 0.4, 0.06, M["dark"], (0, 1, 0))
    for j, (yy, tilt) in enumerate(((1.3, 0.0), (1.52, 0.04), (1.74, -0.05))):
        z0, z1 = 0.5 - 0.62, 0.5 + 0.62
        if j == 1:
            timber(b, (3.22, F + yy, z0), (3.22, F + yy - 0.08, z1 - 0.28), 0.15, 0.035, M["grey"], (1, 0, 0))
        else:
            timber(b, (3.22, F + yy, z0), (3.22, F + yy + tilt, z1), 0.15, 0.035, M["grey"], (1, 0, 0))
        for zz in (z0 + 0.08, z1 - 0.08):
            b.tube(P(3.2, F + yy, zz), P(3.25, F + yy, zz), 0.018, 6, M["iron"])
    dirv, hz = (-0.8, 0.6), -0.6 - 0.5
    for j in range(3):
        s = 0.08 + 0.16 * j
        timber(b, (-3.2 + dirv[0] * s, F + 1.1, hz + dirv[1] * s), (-3.2 + dirv[0] * s, F + 1.82, hz + dirv[1] * s), 0.155, 0.035, M["paint"], (0.6, 0, 0.8))
    # Chimney of rough stone courses, leaning a little, the top courses crumbled.
    for c in range(12):
        n = 2 if c < 11 else 1
        for j in range(n):
            if c >= 10 and rnd.random() < 0.4:
                continue
            ox = (j - 0.5 * (n - 1)) * 0.34
            rock(b, (3.45 + ox + c * 0.006, c * 0.4 - 0.04, -1.0 + (rnd.random() - 0.5) * 0.05), 0.4 if n == 2 else 0.68, 0.42, 0.7, M["stone"], rnd, 0.0, 0.9)
    # Roof: wall plates, ridge, rafters, deck boards and shingle rows (a damaged patch, scattered missing shingles).
    ey, ridge, ez = 3.0, 4.45, 2.95
    sl = math.hypot(ez, ridge - ey)

    def nr(sz):
        return (0, ez / sl, sz * (ridge - ey) / sl)
    timber(b, (-3.55, ridge, 0), (3.55, ridge, 0), 0.22, 0.16, M["dark"])
    for sz in (-1, 1):
        timber(b, (-3.3, ey - 0.02, sz * 2.7), (3.3, ey - 0.02, sz * 2.7), 0.18, 0.16, M["dark"])
        for i in range(9):
            x = -3.3 + i * 0.825
            timber(b, (x, ey, sz * ez), (x, ridge, 0), 0.1, 0.12, M["dark"], nr(sz))
        for i in range(27):
            x = -3.4 + i * 0.262
            if sz == -1 and i in (4, 5):
                continue
            timber(b, (x, ey + 0.03, sz * ez), (x, ridge + 0.03, 0), 0.26, 0.03, M["wood"], nr(sz))
        for row in range(7):
            for col in range(19):
                x = -3.4 + col * 0.385 + (0.19 if row % 2 else 0.0)
                if x > 3.45:
                    continue
                if sz == -1 and 3 <= col <= 6 and row in (1, 2, 3) and rnd.random() < 0.9:
                    continue
                if rnd.random() < 0.06:
                    continue
                s0 = row * 0.5
                s1 = min(s0 + 0.64 - (0.22 if rnd.random() < 0.1 else 0.0), sl)
                low = (x, ey + (ridge - ey) * (s0 / sl) + 0.095, sz * (ez - ez * s0 / sl))  # above the deck boards; the lower end lifts over the row below
                hi = (x, ey + (ridge - ey) * (s1 / sl) + 0.068, sz * (ez - ez * s1 / sl))
                timber(b, low, hi, 0.37, 0.022, M["dark" if (row * 7 + col) % 5 == 0 else "shingle"], nr(sz))
    timber(b, (-3.55, ridge + 0.15, 0), (3.55, ridge + 0.15, 0), 0.36, 0.05, M["shingle"], (0, 1, 0))
    # Porch: boards, joists, two posts, a lean-to roof and a sagging step.
    for i in range(9):
        z = 2.62 + i * 0.2
        timber(b, (-3.0 + 0.04 * rnd.random(), 0.23, z), (3.0 - 0.04 * rnd.random(), 0.23, z), 0.19, 0.06, M["wood"], (0, 1, 0))
    for x in (-2.8, 0.0, 2.8):
        timber(b, (x, 0.15, 2.5), (x, 0.15, 4.3), 0.14, 0.14, M["dark"])
    timber(b, (-3.0, 0.15, 4.3), (3.0, 0.15, 4.3), 0.14, 0.14, M["dark"], (0, 1, 0))
    for x in (-2.9, 2.9):
        timber(b, (x, 0.0, 4.2), (x, 2.7, 4.2), 0.15, 0.15, M["dark"], (1, 0, 0))
        timber(b, (x, 2.2, 4.2), (x * 0.8, 2.7, 3.55), 0.08, 0.07, M["wood"])
    timber(b, (-3.1, 2.7, 4.25), (3.1, 2.7, 4.25), 0.16, 0.14, M["dark"], (0, 1, 0))
    for i in range(14):
        x = -3.0 + i * 0.46
        timber(b, (x, 2.95, 2.5), (x, 2.7, 4.35), 0.45, 0.035, M["shingle"], (0, 1, 0.12))
    timber(b, (-0.6, 0.06, 4.5), (0.6, 0.02, 4.6), 0.4, 0.08, M["wood"], (0, 1, 0))
    # Small leftovers: a rusted bucket on the porch, a stack of split firewood by the west wall, fallen shingles.
    b.lathe(P(-2.2, 0.26, 3.9), P(-2.2, 0.52, 3.9), [(0, 0.13), (0.26, 0.17)], 12, M["iron"])
    for layer in range(3):
        for j in range(5 - layer % 2):
            zz = 1.0 + j * 0.2 + layer % 2 * 0.1
            limb(b, [(-3.55, 0.08 + layer * 0.15, zz), (-3.3, 0.08 + layer * 0.15, zz), (-3.12, 0.08 + layer * 0.15, zz)],
                 [0.075, 0.075, 0.07], M["pale"], 7, rnd, 0.1)
    for i in range(7):
        x, z = 3.6 + rnd.random() * 0.8, 0.6 + rnd.random() * 2.2
        a = rnd.random() * math.pi
        timber(b, (x, 0.02, z), (x + math.cos(a) * 0.4, 0.03, z + math.sin(a) * 0.4), 0.18, 0.02, M["shingle"], (0, 1, 0))
    # Inside: table with four legs, the stained bed, the tally marks on the back wall (the chair and lantern stay in props.js).
    timber(b, (-2.2, F + 0.75, -1.4), (-1.0, F + 0.75, -1.4), 0.7, 0.05, M["wood"], (0, 1, 0))
    for x, z in ((-2.1, -1.65), (-1.1, -1.65), (-2.1, -1.15), (-1.1, -1.15)):
        timber(b, (x, F, z), (x, F + 0.74, z), 0.055, 0.055, M["dark"], (1, 0, 0))
    timber(b, (2.2, F + 0.18, -2.25), (2.2, F + 0.18, -0.35), 0.9, 0.35, M["dark"], (0, 1, 0))
    timber(b, (2.2, F + 0.42, -2.2), (2.2, F + 0.42, -0.4), 0.85, 0.14, M["cloth"], (0, 1, 0))
    timber(b, (2.25, F + 0.505, -1.3), (2.25, F + 0.505, -0.7), 0.5, 0.012, M["red"], (0, 1, 0))
    for row in range(3):
        for g in range(7):
            x0 = -2.5 + g * 0.72
            y = F + 1.2 + row * 0.42
            for m in range(4):
                timber(b, (x0 + m * 0.07, y - 0.12, -2.3), (x0 + m * 0.07, y + 0.12, -2.3), 0.018, 0.02, M["chalk"], (0, 0, 1))
            timber(b, (x0 - 0.03, y - 0.13, -2.3), (x0 + 0.23, y + 0.13, -2.3), 0.016, 0.02, M["chalk"], (0, 0, 1))
    return finish(k, "Cabin", b, slot)


# --- dead tree landmark -----------------------------------------------------------------------------------------------

def build_dead_tree(k, M, slot):
    rnd = random.Random(51)
    b = MeshBuilder()

    def centre(y):
        return (0.34 * math.sin(y * 0.4) * (y / 15.0), y, 0.26 * math.sin(y * 0.3 + 1.0) * (y / 15.0))
    ys = [0, 0.4, 1.0, 1.7, 2.6, 3.8, 5.0, 6.4, 8.0, 9.6, 11.2, 12.8, 14.0, 15.0]
    pts = [centre(y) for y in ys]
    rad = [max(0.16, 0.42 + 0.36 * math.exp(-y / 1.2) - 0.016 * y) for y in ys]
    rad[-1] = 0.14
    limb(b, pts, rad, M["bark"], 12, rnd, 0.1, 0.1)
    bark(b, pts, rad, M["dark"], rnd, 90, 0.04)
    top = centre(15.0)
    for i in range(7):  # splintered broken top: jagged spikes of bare wood
        a = i * TAU / 7
        limb(b, [(top[0] + math.cos(a) * 0.09, 14.8, top[2] + math.sin(a) * 0.09),
                 (top[0] + math.cos(a) * 0.1, 15.4 + 0.45 * rnd.random(), top[2] + math.sin(a) * 0.1),
                 (top[0] + math.cos(a) * 0.05, 15.9 + 0.7 * rnd.random(), top[2] + math.sin(a) * 0.05)],
             [0.08, 0.055, 0.0], M["pale"], 5)
    for i in range(6):  # exposed roots arching out of the ground
        a = i * TAU / 6 + 0.3
        rp = [(math.cos(a) * 0.3, 1.0, math.sin(a) * 0.3), (math.cos(a) * 0.9, 0.55, math.sin(a) * 0.9), (math.cos(a) * 1.6, 0.18, math.sin(a) * 1.6),
              (math.cos(a + 0.1) * 2.3, 0.0, math.sin(a + 0.1) * 2.3), (math.cos(a + 0.1) * 2.7, -0.08, math.sin(a + 0.1) * 2.7)]
        limb(b, rp, [0.2, 0.16, 0.11, 0.06, 0.0], M["bark"], 7, rnd, 0.12)
    for y, yaw in ((2.4, 1.2), (4.4, 4.0), (7.2, 5.2), (8.6, 2.8), (10.4, 0.7), (11.8, 3.9), (13.1, 5.6)):  # old limb stubs
        c = centre(y)
        limb(b, [(c[0], y, c[2]), (c[0] + math.cos(yaw) * 0.5, y + 0.25, c[2] + math.sin(yaw) * 0.5),
                 (c[0] + math.cos(yaw) * 0.9, y + 0.4, c[2] + math.sin(yaw) * 0.9)], [0.12, 0.09, 0.06], M["pale"], 6, rnd, 0.1)
    for y, yaw in ((10.4, 0.7), (12.2, 3.9), (13.4, 2.0)):  # long bare upper limbs for the silhouette
        c = centre(y)
        limb(b, [(c[0], y, c[2]), (c[0] + math.cos(yaw) * 0.9, y + 0.5, c[2] + math.sin(yaw) * 0.9), (c[0] + math.cos(yaw) * 1.9, y + 1.3, c[2] + math.sin(yaw) * 1.9),
                 (c[0] + math.cos(yaw) * 2.6, y + 2.3, c[2] + math.sin(yaw) * 2.6)], [0.14, 0.1, 0.065, 0.0], M["bark"], 7, rnd, 0.14)
    # One branch for every strip of cloth props.js ties on: it reaches the point where the cloth's cord is knotted.
    for i in range(9):
        a = i * 2.4
        r = 1.6 + (i % 3) * 0.8
        y = 4.2 + (i % 4) * 0.9
        tx, ty, tz = math.cos(a) * r, y + 1.6, math.sin(a) * r
        h = ty - (0.35 + 0.1 * (i % 3)) * r - 0.5
        c = centre(h)
        d = (tx - c[0], ty - h, tz - c[2])
        n = 6
        bp = []
        for j in range(n):
            t = j / (n - 1)
            w = math.sin(math.pi * t)  # no wobble at the tip, so the branch passes exactly through the cord's knot
            bp.append((c[0] + d[0] * t + 0.14 * w * math.sin(j * 2 + i), h + d[1] * (t ** 0.8) + 0.12 * w * math.sin(j * 3 + i), c[2] + d[2] * t + 0.14 * w * math.cos(j * 2 + i)))
        bp.append((tx + d[0] * 0.18, ty + 0.2, tz + d[2] * 0.18))
        limb(b, bp, [0.17, 0.14, 0.11, 0.085, 0.065, 0.05, 0.0], M["bark"], 7, rnd, 0.14)
        for q in (0.45, 0.72):  # twig forks
            f = bp[int(q * (n - 1))]
            ang = a + (1.0 if q < 0.6 else -1.0)
            limb(b, [f, (f[0] + math.cos(ang) * 0.35, f[1] + 0.3, f[2] + math.sin(ang) * 0.35),
                     (f[0] + math.cos(ang) * 0.7, f[1] + 0.65, f[2] + math.sin(ang) * 0.7)], [0.045, 0.03, 0.0], M["bark"], 5, rnd)
    return finish(k, "Dead_Tree", b, slot)


# --- ritual site ------------------------------------------------------------------------------------------------------

def build_ritual_stones(k, M, slot):
    rnd = random.Random(61)
    b = MeshBuilder()
    for i in range(9):
        a = i / 9 * TAU
        x, z = math.cos(a) * 6.2, math.sin(a) * 6.2
        h = 1.4 + ((i * 7) % 5) * 0.2
        yaw = -a + math.pi / 2  # broad face towards the centre
        rock(b, (x, -0.12, z), 0.82, h + 0.12, 0.55, M["stone"], rnd, yaw, 0.55 + 0.2 * rnd.random(), ((i % 3 - 1) * 0.04, 0.0), 11, 8, 0.3)
        for j in range(5):  # moss cushions creeping up the weather side and round the foot
            q = rnd.random() * TAU
            lx, lz = math.cos(q) * 0.37, math.sin(q) * 0.25  # on the block's own faces
            rock(b, (x + lx * math.cos(yaw) + lz * math.sin(yaw), -0.04 + (0.0 if j < 3 else rnd.random() * h * 0.45), z - lx * math.sin(yaw) + lz * math.cos(yaw)),
                 0.28, 0.12 + 0.12 * rnd.random(), 0.22, M["moss"], rnd, q, 0.4, rough=0.35)
        for j in range(3):  # tumbled chips around each foot
            q = rnd.random() * TAU
            rock(b, (x + math.cos(q) * 0.65, -0.03, z + math.sin(q) * 0.65), 0.28 + 0.12 * rnd.random(), 0.18, 0.24, M["stone"], rnd, q, 0.8)
    return finish(k, "Ritual_Stones", b, slot)


def build_effigy(k, M, slot):
    rnd = random.Random(62)
    b = MeshBuilder()
    for j in range(8):  # cairn
        a = j * TAU / 8
        rock(b, (math.cos(a) * 0.3, -0.02, math.sin(a) * 0.3), 0.34, 0.26 + 0.1 * rnd.random(), 0.3, M["stone"], rnd, a)
    for j in range(3):  # three lashed poles make the post
        a = j * TAU / 3 + 0.4
        o = (math.cos(a) * 0.045, math.sin(a) * 0.045)
        limb(b, [(o[0], 0.1, o[1]), (o[0] * 0.8, 1.2, o[1] * 0.8), (o[0] * 0.4, 2.55 + 0.1 * j, o[1] * 0.4), (0.0, 2.8 + 0.08 * j, 0.0)],
             [0.055, 0.05, 0.04, 0.0], M["dark"], 7, rnd, 0.12)
    for y in (0.55, 1.15, 1.7, 2.35):
        b.tube(P(0, y, 0), P(0, y + 0.07, 0), 0.085 - 0.004 * y, 10, M["rope"])
    limb(b, [(-0.9, 1.88, 0.0), (-0.4, 1.93, 0.0), (0.4, 1.93, 0.0), (0.9, 1.84, 0.0)], [0.025, 0.045, 0.045, 0.025], M["dark"], 7, rnd, 0.1)
    for x in (-0.1, 0.1):
        b.tube(P(x, 1.9, -0.06), P(x, 1.96, 0.06), 0.045, 8, M["rope"])
    b.lathe(P(0, 2.2, 0), P(0, 2.95, 0), [(0, 0.04), (0.18, 0.24), (0.38, 0.27), (0.55, 0.19), (0.75, 0.0)], 12, M["cloth"],
            wobble=lambda i, kk: 1 + 0.09 * math.sin(kk * 2.4 + i))
    for side in (-1, 1):  # antlers, branching
        base = (side * 0.07, 2.74, 0.0)  # rooted inside the head
        main = [base, (side * 0.3, 3.2, 0.03), (side * 0.52, 3.55, 0.0), (side * 0.55, 3.95, 0.06)]
        limb(b, main, [0.03, 0.026, 0.02, 0.0], M["pale"], 6, rnd, 0.1)
        for t, ln in ((1, 0.35), (2, 0.28)):
            p = main[t]
            limb(b, [p, (p[0] + side * ln * 0.5, p[1] + ln * 0.5, p[2] - 0.07), (p[0] + side * ln, p[1] + ln * 0.9, p[2] - 0.12)], [0.02, 0.014, 0.0], M["pale"], 5)
        limb(b, [(side * 0.2, 0.05, 0.1), (side * 0.12, 0.5, 0.06), (side * 0.03, 1.05, 0.02)], [0.04, 0.035, 0.03], M["dark"], 6, rnd, 0.1)  # leaning stake
    for i, (x, ln) in enumerate(((-0.7, 0.55), (-0.3, 0.4), (0.35, 0.62), (0.75, 0.35))):  # rags knotted on the crossbar
        timber(b, (x, 1.88, 0.0), (x + 0.02 * (i % 2), 1.88 - ln, 0.0), 0.08 + 0.03 * (i % 2), 0.012, M["red"] if i % 2 else M["cloth"], (0, 0, 1))
        b.tube(P(x, 1.86, 0), P(x, 1.92, 0), 0.03, 6, M["rope"])
    return finish(k, "Ritual_Effigy", b, slot)


def build_ritual_ground(k, M, slot):
    rnd = random.Random(63)
    b = MeshBuilder()
    disc(b, (0, 0.0, 0), 2.0, 0.025, M["ash"], rnd, 24, 0.22)
    disc(b, (0.3, 0.0, -0.2), 0.9, 0.03, M["ash"], rnd, 16, 0.3)
    for i in range(6):  # disturbed earth: low mounds around the scorch
        a = i * TAU / 6 + 0.4
        rr = 2.8 + 0.5 * rnd.random()
        rock(b, (math.cos(a) * rr, -0.02, math.sin(a) * rr), 1.0 + 0.5 * rnd.random(), 0.2, 0.7 + 0.3 * rnd.random(), M["soil"], rnd, a, 0.5, n=10)
    for i in range(7):  # wax pooled under each candle
        a = i / 7 * TAU + 0.2
        disc(b, (math.cos(a) * 2.2, 0.0, math.sin(a) * 2.2), 0.075 + 0.02 * rnd.random(), 0.014, M["wax"], rnd, 10, 0.2)
    for i in range(7):  # charred sticks
        a = rnd.random() * TAU
        c = (math.cos(a) * (0.8 + rnd.random() * 1.0), 0.03, math.sin(a) * (0.8 + rnd.random() * 1.0))
        q = rnd.random() * TAU
        ln = 0.35 + 0.4 * rnd.random()
        limb(b, [c, (c[0] + math.cos(q) * ln * 0.5, 0.035, c[2] + math.sin(q) * ln * 0.5), (c[0] + math.cos(q) * ln, 0.03, c[2] + math.sin(q) * ln)],
             [0.022, 0.02, 0.012], M["ash"], 6, rnd, 0.2)
    for i in range(9):  # flat stones and chips
        a = rnd.random() * TAU
        r = 1.0 + rnd.random() * 3.6
        rock(b, (math.cos(a) * r, -0.02, math.sin(a) * r), 0.3 + 0.3 * rnd.random(), 0.12 + 0.08 * rnd.random(), 0.25 + 0.2 * rnd.random(), M["stone"], rnd, a, 0.7)
    b.sweep([P(-2.6 + 0.18 * math.cos(j * TAU / 16), 0.03 + 0.03 * (j % 3 == 0), 1.6 + 0.18 * math.sin(j * TAU / 16)) for j in range(16)],
            [(0.016 * math.cos(a), 0.016 * math.sin(a)) for a in (i * TAU / 6 for i in range(6))], M["rope"], closed=True)  # a coil of rope
    timber(b, (-1.2, 0.03, -3.1), (-0.75, 0.025, -3.4), 0.22, 0.012, M["red"], (0, 1, 0))  # a torn rag lying in the dirt
    timber(b, (1.9, 0.03, -2.0), (2.3, 0.025, -1.75), 0.17, 0.012, M["cloth"], (0, 1, 0))
    return finish(k, "Ritual_Ground", b, slot)


# --- trailhead board and fallen pine ----------------------------------------------------------------------------------

def build_board(k, M, slot):
    rnd = random.Random(71)
    b = MeshBuilder()
    for x in (-0.95, 0.95):
        timber(b, (x, -0.1, 0), (x, 2.45, 0), 0.15, 0.15, M["dark"], (1, 0, 0))
        rock(b, (x, -0.05, 0), 0.5, 0.22, 0.5, M["stone"], rnd)
        for q in (0.3, 2.2, 4.1):
            rock(b, (x + math.cos(q) * 0.42, -0.04, math.sin(q) * 0.42), 0.18, 0.1, 0.16, M["stone"], rnd, q)
    for i in range(6):  # backing boards with small gaps
        x = -0.93 + i * 0.372
        timber(b, (x, 0.95, 0.0), (x, 2.15, 0.0), 0.36, 0.08, M["wood"], (0, 0, 1))
    for y in (0.95, 2.15):  # frame rails
        timber(b, (-1.05, y, 0.05), (1.05, y, 0.05), 0.1, 0.05, M["dark"], (0, 0, 1))
    for x in (-1.0, 1.0):
        timber(b, (x, 0.95, 0.05), (x, 2.15, 0.05), 0.1, 0.05, M["dark"], (0, 0, 1))
    timber(b, (-0.85, 1.6, 0.047), (0.25, 1.6, 0.047), 0.8, 0.007, M["paper"], (0, 0, 1))  # the map sheet
    route = [(-0.74, 1.3), (-0.62, 1.42), (-0.64, 1.55), (-0.48, 1.62), (-0.3, 1.58), (-0.2, 1.72), (-0.02, 1.76), (0.1, 1.9)]
    for p, q in zip(route, route[1:]):
        timber(b, (p[0], p[1], 0.056), (q[0], q[1], 0.056), 0.022, 0.004, M["red"], (0, 0, 1))
    for j in range(14):  # the lake outline
        q0, q1 = j * TAU / 14, (j + 1) * TAU / 14
        timber(b, (-0.2 + math.cos(q0) * 0.2, 1.38 + math.sin(q0) * 0.1, 0.055), (-0.2 + math.cos(q1) * 0.2, 1.38 + math.sin(q1) * 0.1, 0.055), 0.012, 0.004, M["ash"], (0, 0, 1))
    for x, y, tip in ((0.55, 1.8, 0.07), (0.62, 1.35, -0.12), (0.44, 1.22, 0.2), (-0.72, 1.18, -0.06)):  # weathered posters, some hanging crooked
        dx, dy = math.sin(tip) * 0.19, math.cos(tip) * 0.19
        z = 0.062 if x < 0 else 0.05
        timber(b, (x - dx, y - dy, z), (x + dx, y + dy, z), 0.27, 0.006, M["paper"], (0, 0, 1))
        for line in range(4):
            ly = y + 0.1 - line * 0.065
            timber(b, (x - 0.09, ly - tip * 0.09, z + 0.008), (x + 0.04 + 0.05 * rnd.random(), ly + tip * 0.07, z + 0.008), 0.016, 0.003, M["ash"], (0, 0, 1))
        b.tube(P(x + dx * 0.85, y + dy * 0.85, z), P(x + dx * 0.85, y + dy * 0.85, z + 0.022), 0.012, 6, M["iron"])
    for x, y in ((-0.83, 1.97), (0.23, 1.97), (-0.83, 1.23), (0.23, 1.23)):  # rusty tacks
        b.tube(P(x, y, 0.05), P(x, y, 0.07), 0.012, 6, M["iron"])
    for i in range(7):  # small shingled hood
        x = -1.1 + i * 0.367
        timber(b, (x, 2.28, -0.1), (x, 2.5, 0.52), 0.37, 0.025, M["shingle"], (0, 1, -0.4))
    timber(b, (-1.1, 2.2, 0.5), (1.1, 2.2, 0.5), 0.07, 0.05, M["dark"], (0, 1, 0))
    timber(b, (-0.9, 1.0, 0.08), (0.9, 1.0, 0.08), 0.12, 0.05, M["dark"], (0, 1, 0))  # ledge for flyers
    return finish(k, "Trail_Board", b, slot)


def build_fallen_pine(k, M, slot):
    rnd = random.Random(81)
    b = MeshBuilder()
    pts = [(-6.0 + j, 0.44 + 0.012 * math.sin((-6.0 + j) * 0.7), 0.04 * math.sin((-6.0 + j) * 0.5 + 1)) for j in range(13)]
    rad = [0.42 - 0.003 * j + 0.008 * math.sin(j * 1.9) for j in range(13)]
    limb(b, pts, rad, M["dark"], 14, rnd, 0.1, 0.12)
    bark(b, pts, rad, M["bark"], rnd, 150, 0.065)
    for _ in range(26):  # moss pads along the weather side
        i, q = rnd.randrange(12), rnd.uniform(-0.7, 0.7)
        rock(b, (pts[i][0] + rnd.random(), pts[i][1] + math.cos(q) * rad[i] * 0.9, pts[i][2] + math.sin(q) * rad[i] * 0.95), 0.3 + 0.25 * rnd.random(), 0.07, 0.16 + 0.1 * rnd.random(),
             M["moss"], rnd, 0.0, 0.5, rough=0.4)
    for i in range(9):  # broken end: jagged splinters of pale wood
        a = i * TAU / 9
        y, z = 0.44 + 0.2 * math.cos(a), 0.2 * math.sin(a)
        limb(b, [(5.8, y, z), (6.1 + 0.25 * rnd.random(), y + 0.04 * rnd.random(), z), (6.45 + 0.5 * rnd.random(), y + 0.08, z)], [0.1, 0.06, 0.0], M["pale"], 5)
    timber(b, (5.9, 0.44, 0), (6.05, 0.44, 0), 0.3, 0.3, M["pale"], (0, 1, 0))
    torn = [0.78 + 0.3 * rnd.random() for _ in range(14)]  # ragged root plate, not a wheel
    b.loft([[P(x + 0.12 * rnd.random(), 0.8 + 0.9 * f * math.sin(q * TAU / 14), f * math.cos(q * TAU / 14)) for q, f in enumerate(torn)]
            for x in (-6.08, -6.55)], M["soil"], cap_mat=M["soil"])
    for _ in range(16):  # clods and stones caught in the roots
        a, d = rnd.random() * TAU, 0.2 + 0.65 * rnd.random()
        rock(b, (-6.62, 0.72 + math.sin(a) * d, math.cos(a) * d), 0.26, 0.2, 0.26, M["soil" if rnd.random() < 0.75 else "stone"], rnd, a, 0.6, rough=0.35)
    for i in range(10):  # torn roots fanning out of the root plate
        a = i * TAU / 10 + 0.2
        y0, z0 = 0.8 + 0.7 * math.sin(a), 0.8 * math.cos(a)
        limb(b, [(-6.3, y0, z0), (-6.9, y0 + 0.35 * math.sin(a), z0 + 0.45 * math.cos(a)), (-7.5, y0 + 0.55 * math.sin(a) - 0.1, z0 + 0.85 * math.cos(a)),
                 (-7.9, y0 + 0.5 * math.sin(a) - 0.25, z0 + 1.0 * math.cos(a))], [0.12, 0.09, 0.055, 0.0], M["bark"], 7, rnd, 0.14)
    for i in range(8):  # branch stubs along the trunk
        x = -4.6 + i * 1.3
        a = 0.5 + i * 1.9
        y0, z0 = 0.44 + 0.38 * math.sin(a), 0.38 * math.cos(a)
        ln = 0.3 + 0.35 * rnd.random()
        limb(b, [(x, y0, z0), (x + 0.1, y0 + math.sin(a) * ln * 0.6, z0 + math.cos(a) * ln * 0.6), (x + 0.15, y0 + math.sin(a) * ln, z0 + math.cos(a) * ln)],
             [0.07, 0.055, 0.04], M["pale"], 6, rnd, 0.1)
    for x, side in ((-1.2, 1), (2.8, -1)):  # two long broken limbs
        limb(b, [(x, 0.7, side * 0.3), (x + 0.5, 0.75, side * 0.9), (x + 1.1, 0.4, side * 1.6), (x + 1.7, 0.1, side * 2.3)], [0.1, 0.08, 0.05, 0.0], M["bark"], 7, rnd, 0.14)
    return finish(k, "Fallen_Pine", b, slot)


def build_all(k):
    M = mats(k)
    for slot, fn in enumerate((build_tower, build_ladder, build_cabin, build_dead_tree, build_ritual_stones, build_effigy,
                               build_ritual_ground, build_board, build_fallen_pine)):
        fn(k, M, slot)
    for name, v in CENTRES.items():
        print(f"CENTRE {name} x={v[0]} z={v[1]} ymin={v[2]} ymax={v[3]}")


def main():
    try:
        weather = dict(ao=0.5, dirt=0.5, dirt_h=0.45, wear=0.35, mottle=0.45, moss=0.38, seed=71.0, extra=streak)
        r = bc.run("kit_landmarks", "KitLandmarks", "Land", build_all, ((1.0, 1.0, 1.0), (400.0, 400.0, 60.0)), weather, join=False)
        print(f"OK   kit_landmarks: tris={r['tris']} materials={len(r['materials'])} objects={r['objects']} size={tuple(round(x, 2) for x in r['dims'])}")
    except Exception:
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
