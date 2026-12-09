"""Lake shore dressing (Environment Phase 2): mud and pebble banks, wet rocks, reeds, dead branches, the shoe rock and abandoned
belongings. props.js lake() places the Lake_* pieces of public/models/kit_lake.glb from the LAKE_DRESSING table.
Run:  blender.exe -b --factory-startup --python-exit-code 1 --python assets/models/blender/generate_lake.py -- --force

Shapes are authored in game coordinates (y up); the helpers are generate_landmarks.py's.
"""
import math
import os
import random
import sys
import traceback

from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_common as bc  # noqa: E402
from generate_landmarks import P, TAU, disc, limb, mats, rock, streak, timber  # noqa: E402

MeshBuilder = bc.MeshBuilder


def finish(k, name, builder, slot):
    """Adds the piece and parks it in its own 3 m cell, so weathering never sees its neighbours."""
    o = k.add(name, builder, math.radians(40))
    lo = [min(v[i] for v in builder.verts) for i in range(2)]
    hi = [max(v[i] for v in builder.verts) for i in range(2)]
    o.data.transform(bc.move((slot % 5 - 2) * 3.0 - (lo[0] + hi[0]) / 2, (slot // 5 - 1) * 3.0 - (lo[1] + hi[1]) / 2, 0.0))
    o.data.update()


def bank(k, M, name, slot, seed, sx, sz, pebbles):
    """Low hump of wet mud with stones pressed into it; the lower part is buried."""
    rnd, b = random.Random(seed), MeshBuilder()
    n = 18
    wob = [1 + 0.3 * (rnd.random() - 0.5) for _ in range(n)]
    ring = lambda f, y: [P(math.cos(i * TAU / n) * sx / 2 * f * wob[i], y, math.sin(i * TAU / n) * sz / 2 * f * wob[i]) for i in range(n)]
    b.loft([ring(1.0, 0.0), ring(0.82, 0.085), ring(0.5, 0.11), ring(0.18, 0.12)], M["mud"], cap_mat=M["mud"])
    for _ in range(pebbles):
        a, r = rnd.random() * TAU, rnd.random() ** 0.5 * 0.42
        s = 0.04 + 0.09 * rnd.random() ** 2
        rock(b, (math.cos(a) * r * sx, 0.1 - r * 0.12, math.sin(a) * r * sz), s, s * 0.55, s * 0.8, M[rnd.choice(("stone", "wet", "wet"))], rnd, a, n=6, stations=3)
    finish(k, name, b, slot)


def rocks(k, M, name, slot, seed, stones):
    rnd, b = random.Random(seed), MeshBuilder()
    for x, z, sx, sy, sz in stones:
        yaw = rnd.random() * TAU
        rock(b, (x, 0.0, z), sx, sy, sz, M["wet"], rnd, yaw, top=0.55, n=10, stations=5, rough=0.2)
        if sx > 0.25:
            disc(b, (x, sy * 0.96, z), sx * 0.2, 0.012, M["moss"], rnd, 9, 0.5)
    finish(k, name, b, slot)


def reeds(k, M, name, slot, seed, spread, stalks):
    rnd, b = random.Random(seed), MeshBuilder()
    for i in range(stalks):
        a, r = rnd.random() * TAU, rnd.random() ** 0.5 * spread
        x, z, h = math.cos(a) * r, math.sin(a) * r, 0.75 + 0.65 * rnd.random()
        lx, lz = (rnd.random() - 0.5) * 0.4, (rnd.random() - 0.5) * 0.4
        mat = M["reed"] if rnd.random() < 0.7 else M["straw"]
        if i % 5 == 0:  # cattail: straight stem, brown head, a dry spike above it
            top = (x + lx * 0.4, h, z + lz * 0.4)
            limb(b, [(x, 0, z), top], [0.009, 0.006], mat, 5)
            limb(b, [top, (top[0] + lx * 0.04, h + 0.02, top[2]), (top[0] + lx * 0.1, h + 0.16, top[2] + lz * 0.1), (top[0] + lx * 0.11, h + 0.18, top[2] + lz * 0.11)], [0.006, 0.022, 0.022, 0.004], M["head"], 7)
            limb(b, [(top[0] + lx * 0.11, h + 0.17, top[2] + lz * 0.11), (top[0] + lx * 0.15, h + 0.28, top[2] + lz * 0.15)], [0.004, 0.0], mat, 4)
        else:  # blade, some bent over
            bent = rnd.random() < 0.18
            limb(b, [(x, 0, z), (x + lx * 0.3, h * 0.55, z + lz * 0.3), (x + lx, h * (0.72 if bent else 1.0), z + lz)], [0.012, 0.008, 0.0], mat, 4)
    finish(k, name, b, slot)


def branch(k, M, name, slot, seed, length, forks):
    rnd, b = random.Random(seed), MeshBuilder()
    pts = [(-length / 2, 0.06, 0), (-length / 6, 0.09, 0.07), (length / 6, 0.06, -0.05), (length / 2, 0.04, 0.04)]
    limb(b, pts, [0.06, 0.048, 0.034, 0.012], M["bark"], 8, rnd, 0.25)
    for i in range(forks):
        j = 1 + i % 2
        x, y, z = pts[j]
        side = 1 if i % 2 else -1
        limb(b, [(x, y, z), (x + 0.15, y + 0.07, z + side * 0.16), (x + 0.26 + 0.1 * rnd.random(), 0.02 + 0.2 * rnd.random(), z + side * (0.3 + 0.15 * rnd.random()))],
             [0.026, 0.017, 0.0], M["bark"], 6, rnd, 0.2)
    limb(b, [(-length / 2, 0.06, 0), (-length / 2 - 0.09, 0.08, 0.02)], [0.05, 0.0], M["pale"], 6, rnd, 0.7)  # torn end
    finish(k, name, b, slot)


def shoe_rock(k, M, slot):
    rnd, b = random.Random(5), MeshBuilder()
    rock(b, (0, 0, 0), 0.98, 1.0, 0.82, M["wet"], rnd, 0.4, top=0.52, n=11, stations=7, rough=0.2)
    for x, z, s in ((-0.38, 0.18, 0.55), (0.36, -0.2, 0.62), (0.1, 0.36, 0.42)):
        rock(b, (x, 0.05, z), s, 0.35 + s * 0.45, s * 0.85, M["wet"], rnd, x * 9, top=0.5, n=9)
    vs = b.verts
    top = max(v[2] for v in vs)
    b.verts[:] = [type(v)((v[0], v[1], min(v[2], top - 0.02))) for v in vs]  # flat enough for two shoes to stand level
    finish(k, "ShoeRock", b, slot)


def tackle_box(k, M, slot):
    b = MeshBuilder()
    with b.at(bc.move(0, 0, 0)):
        b.rbox(0.38, 0.2, 0.13, 0.025, 0.008, M["tin"], z0=0.0)
        b.rbox(0.39, 0.21, 0.05, 0.025, 0.012, M["tin"], z0=0.134)
    timber(b, (-0.08, 0.2, 0), (0.08, 0.2, 0), 0.018, 0.012, M["iron"])
    for x in (-0.08, 0.08):
        timber(b, (x, 0.18, 0), (x, 0.206, 0), 0.016, 0.012, M["iron"])
    timber(b, (0, 0.11, 0.108), (0, 0.15, 0.108), 0.035, 0.012, M["iron"])  # latch
    finish(k, "TackleBox", b, slot)


def bucket(k, M, slot):
    b = MeshBuilder()
    b.lathe((0, 0, 0), (0, 0, 0.25), [(0, 0.1), (0.25, 0.128), (0.25, 0.118), (0.015, 0.092)], 18, M["iron"])
    b.lathe((0, 0, 0.016), (0, 0, 0.05), [(0, 0.09), (0.034, 0.093)], 18, M["ash"])  # black water left in it
    wire = [(math.cos(i * math.pi / 8) * 0.126, 0.245 - math.sin(i * math.pi / 8) * 0.09, 0.128 + 0.004 * math.sin(i * math.pi / 8)) for i in range(9)]
    limb(b, wire, [0.005] * 9, M["iron"], 5)
    finish(k, "Bucket", b, slot)


def mug(k, M, slot):
    b = MeshBuilder()
    b.lathe((0, 0, 0), (0, 0, 0.095), [(0, 0.042), (0.095, 0.045), (0.095, 0.039), (0.012, 0.036)], 14, M["chalk"])
    limb(b, [(0.04, 0.075, 0), (0.075, 0.068, 0), (0.075, 0.035, 0), (0.04, 0.025, 0)], [0.007] * 4, M["chalk"], 6)
    finish(k, "Mug", b, slot)


def jacket(k, M, slot):
    """Dropped flat on its back, collar at -z, sleeves sprawled."""
    b = MeshBuilder()
    body = ((-0.09, -0.3), (0.09, -0.3), (0.24, -0.23), (0.19, -0.02), (0.23, 0.31), (0.08, 0.28), (-0.06, 0.33), (-0.22, 0.29), (-0.18, 0.0), (-0.24, -0.23))
    b.loft([[P(x, 0.0, z) for x, z in body], [P(x * 0.95, 0.035, z * 0.96) for x, z in body]], M["cloth_green"], cap_mat=M["cloth_green"])
    for pts in ([(-0.19, 0.03, -0.2), (-0.38, 0.03, -0.07), (-0.43, 0.025, 0.2)], [(0.19, 0.03, -0.2), (0.4, 0.03, -0.24), (0.47, 0.025, -0.46)]):
        limb(b, pts, [0.062, 0.048, 0.034], M["cloth_green"], 10)
        end = Vector(pts[2]) + (Vector(pts[2]) - Vector(pts[1])).normalized() * 0.045
        limb(b, [pts[2], tuple(end)], [0.037, 0.037], M["ash"], 10)  # cuff
    timber(b, (0.0, 0.036, -0.25), (0.012, 0.036, 0.3), 0.022, 0.008, M["iron"], (0, 1, 0))  # zip
    for side in (-1, 1):
        timber(b, (side * 0.02, 0.042, -0.19), (side * 0.13, 0.042, -0.29), 0.07, 0.016, M["ash"], (0, 1, 0))  # collar
        timber(b, (side * 0.06, 0.038, 0.12), (side * 0.17, 0.038, 0.11), 0.028, 0.01, M["ash"], (0, 1, 0))  # pocket flap
    finish(k, "Jacket", b, slot)


def rod(k, M, slot):
    b = MeshBuilder()
    limb(b, [(-0.85, 0.03, 0), (-0.6, 0.03, 0)], [0.018, 0.018], M["dark"], 10)  # grip
    limb(b, [(-0.6, 0.03, 0), (0.2, 0.027, 0.012), (0.9, 0.012, 0.045)], [0.009, 0.006, 0.0025], M["pale"], 7)
    limb(b, [(-0.52, 0.025, 0.012), (-0.52, 0.025, 0.055)], [0.025, 0.025], M["iron"], 12)  # reel
    for x, z in ((-0.1, 0.004), (0.35, 0.02), (0.88, 0.044)):
        limb(b, [(x, 0.016, z), (x, 0.045, z)], [0.003, 0.003], M["iron"], 5)
    finish(k, "Rod", b, slot)


def build_all(k):
    M = mats(k)

    def mat(name, rgb, rough, metal=0.0):
        return k.mat(name, tuple(c * 0.55 for c in rgb), rough, metal)
    M["mud"] = mat("MudWet", (0.2, 0.15, 0.1), 0.8)
    M["wet"] = mat("StoneWet", (0.11, 0.12, 0.11), 0.5)
    M["reed"] = mat("ReedGreen", (0.26, 0.3, 0.12), 0.95)
    M["straw"] = mat("ReedStraw", (0.55, 0.46, 0.24), 0.95)
    M["head"] = mat("ReedHead", (0.24, 0.12, 0.05), 1.0)
    M["tin"] = mat("TinPaint", (0.14, 0.26, 0.2), 0.6, 0.4)
    M["cloth_green"] = mat("JacketCloth", (0.2, 0.25, 0.15), 0.95)
    slot = iter(range(99)).__next__
    bank(k, M, "Bank_1", slot(), 11, 1.7, 1.2, 46)
    bank(k, M, "Bank_2", slot(), 12, 1.3, 0.9, 60)
    rocks(k, M, "Rocks_1", slot(), 21, ((0, 0, 0.5, 0.3, 0.4), (0.38, 0.15, 0.3, 0.2, 0.26), (-0.3, 0.22, 0.2, 0.11, 0.22), (0.1, -0.3, 0.16, 0.09, 0.14)))
    rocks(k, M, "Rocks_2", slot(), 22, ((0, 0, 0.3, 0.16, 0.26), (0.26, -0.1, 0.2, 0.12, 0.17), (-0.24, 0.12, 0.18, 0.1, 0.2), (-0.1, -0.24, 0.13, 0.08, 0.12), (0.18, 0.24, 0.11, 0.06, 0.1)))
    rocks(k, M, "Stone", slot(), 23, ((0, 0, 0.34, 0.15, 0.28),))
    reeds(k, M, "Reeds_1", slot(), 31, 0.55, 70)
    reeds(k, M, "Reeds_2", slot(), 32, 0.35, 40)
    branch(k, M, "Branch_1", slot(), 41, 1.7, 4)
    branch(k, M, "Branch_2", slot(), 42, 1.1, 3)
    shoe_rock(k, M, slot())
    tackle_box(k, M, slot())
    bucket(k, M, slot())
    mug(k, M, slot())
    jacket(k, M, slot())
    rod(k, M, slot())


def main():
    try:
        weather = dict(ao=0.5, dirt=0.35, dirt_h=0.15, wear=0.3, mottle=0.45, moss=0.2, seed=93.0, extra=streak)
        r = bc.run("kit_lake", "KitLake", "Lake", build_all, ((1.0, 1.0, 0.9), (400.0, 400.0, 60.0)), weather, join=False)
        print(f"OK   kit_lake: tris={r['tris']} materials={len(r['materials'])} objects={r['objects']} size={tuple(round(x, 2) for x in r['dims'])}")
    except Exception:
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
