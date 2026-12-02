"""Phase 0 kits and the campfire for the forest horror game: rocks, logs and stumps, fire pit.

Run headless from the project root:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets/models/blender/generate_environment_kit.py [-- --force] [--only=a,b]

Writes <asset>.blend next to this script and public/models/<asset>.glb (see bl_common.run). Multi-piece kits
(kit_rocks, kit_wood) keep each piece as its own named mesh so props.js can place one by name.
Conventions: metres, origin at the footprint centre on the ground, logs run along X, stumps stand on Z.
Base colours are a little brighter than the final look because bl_common.weather() multiplies vertex colours in.
"""
import math
import os
import sys
import traceback

import bpy
from mathutils import Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_common as bc  # noqa: E402

pack = bc.pack
MeshBuilder, move, rot = bc.MeshBuilder, bc.move, bc.rot

BARK = (0.13, 0.085, 0.05)
CUT = (0.42, 0.31, 0.18)
RING = (0.24, 0.15, 0.075)
CRACK = (0.03, 0.02, 0.012)
STONE = (0.3, 0.29, 0.27)
CHAR = (0.05, 0.04, 0.035)


def n3(p, seed, f=1.0):
    return noise.noise(Vector((p[0] * f + seed * 7.1, p[1] * f + seed * 3.3, p[2] * f + seed * 1.9)))


def rock(b, w, d, h, seed, mat, sides=9, sink=0.0):
    """Faceted rock w x d x h on z = -sink: flat-ish base, noisy shoulders, flattened crown."""
    prof = [(0.0, 0.0), (0.0, 0.62), (0.16, 0.96), (0.42, 1.0), (0.7, 0.82), (0.9, 0.5), (1.0, 0.18), (1.0, 0.0)]
    prof = [(z * h - sink, r * 0.5) for z, r in prof]

    def wob(i, k):
        return 1.0 + 0.34 * n3((math.cos(k * 6.28 / sides), math.sin(k * 6.28 / sides), i * 0.45), seed, 1.3)
    with b.at(pack.Matrix.Diagonal((w, d, 1.0, 1.0))):
        b.lathe((0, 0, 0), (0, 0, 1), [(z, r) for z, r in prof], sides, mat, wobble=wob, phase=seed)


def stump(b, r, h, seed, bark, cut, ring):
    """Standing stump: flared root base, ridged bark, cut top with growth rings and two cracks."""
    bands = [0.96, 0.8, 0.78, 0.6, 0.58, 0.4, 0.38, 0.2, 0.18, 0.0]
    prof = [(0.0, 0.0), (0.0, r * 1.12), (0.07, r * 1.0), (h * 0.5, r * 0.97), (h - 0.03, r * 0.95), (h - 0.012, r * 0.93)]
    n0 = len(prof)
    for i, f in enumerate(bands):
        prof.append((h - 0.004 * (i % 2 == 0) - 0.012 * (i % 2), r * 0.93 * f if f else 0.0))
    kinds = ["b"] * (n0 - 1) + ["c"] + ["r" if i % 2 else "c" for i in range(len(bands))]
    lookup = {"b": bark, "c": cut, "r": ring}

    def wob(i, k):
        root = 1 + 0.16 * max(0.0, math.sin(k * 3 * 2 * math.pi / 12 + seed)) ** 2 * max(0.0, 1 - i * 1.6) if i < 3 else 1
        return root * (1 + 0.05 * math.sin(k * 2.7 + seed) + 0.035 * math.sin(k * 6.1 + seed * 2))
    b.lathe((0, 0, 0), (0, 0, 1), prof, 12, bark, mats=lambda i, c: lookup[kinds[min(i, len(kinds) - 1)]], wobble=wob, phase=seed)
    return h


def cracks(b, centre, r, seed, mat, count=2, z_dir=Vector((0, 0, 1))):
    """Thin dark radial cracks on a cut face."""
    for k in range(count):
        a = seed * 1.7 + k * 2.4
        d = Vector((math.cos(a), math.sin(a), 0))
        b.box(centre + d * r * 0.12 + Vector((0, 0, 0.001)), centre + d * r * 0.88 + Vector((0, 0, 0.001)), z_dir,
              0.014, 0.003, mat)


def build_kit_rocks(k):
    stone = k.mat("Stone", STONE, 0.95)
    for name, (w, d, h, seed, sides), x in (("1", (0.72, 0.56, 0.42, 1.0, 9), -0.8), ("2", (0.5, 0.46, 0.55, 4.0, 8), 0.0),
                                            ("3", (0.9, 0.6, 0.3, 7.0, 10), 0.9)):
        b = MeshBuilder()
        with b.at(move(x, 0, 0)):
            rock(b, w, d, h, seed, stone, sides, sink=0.02)
        k.add(name, b, smooth_angle=math.radians(35))


def build_kit_wood(k):
    bark = k.mat("Bark", BARK, 0.95)
    cut = k.mat("CutWood", CUT, 0.9)
    ring = k.mat("GrowthRing", RING, 0.9)
    crack = k.mat("Crack", CRACK, 1.0)
    for name, length, radius, seed, y in (("LogSeatLong", 2.2, 0.22, 2.0, -2.0), ("LogSeatShort", 1.8, 0.22, 5.0, -3.0)):
        b = MeshBuilder()
        with b.at(move(0, y, radius * 0.97)):
            pack.round_log(b, length, radius, seed, bark, cut, ring)
            for end in (-1, 1):  # splits running in from the cut ends
                for j in range(2):
                    a = seed + j * 2.6 + end
                    c = Vector((end * (length / 2 + 0.002), 0, 0))
                    d = Vector((0, math.cos(a), math.sin(a)))
                    b.box(c + d * radius * 0.1, c + d * radius * 0.85, Vector((end, 0, 0)), 0.014, 0.003, crack)
        k.add(name, b, smooth_angle=math.radians(40))
    for name, r, seed, x in (("StumpLantern", 0.3, 3.0, 0.0), ("StumpChop", 0.275, 6.0, 1.0)):
        b = MeshBuilder()
        with b.at(move(x, 0, 0)):
            h = stump(b, r, 0.5, seed, bark, cut, ring)
            cracks(b, Vector((0, 0, h)), r * 0.93, seed, crack, 3)
        k.add(name, b, smooth_angle=math.radians(40))


def build_firepit(k):
    stone = k.mat("Stone", STONE, 0.95)
    ash = k.mat("Ash", (0.035, 0.034, 0.033), 1.0)
    char = k.mat("CharredWood", CHAR, 0.9)
    ember = k.mat("CharredCut", (0.09, 0.07, 0.06), 0.9)
    grain = k.mat("CharredGrain", (0.07, 0.05, 0.04), 0.9)
    b = MeshBuilder()
    # Ash bed: flat, irregular, slightly dished, lying 1.5 cm proud of the ground.
    prof = [(0.0, 0.0), (0.012, 0.4), (0.02, 0.8), (0.026, 1.0), (0.0, 1.0)]
    b.lathe((0, 0, 0), (0, 0, 1), [(z, r * 0.78) for z, r in prof], 16, ash,
            wobble=lambda i, kk: 1 + 0.16 * math.sin(kk * 1.9 + 0.5) + 0.08 * math.sin(kk * 4.3))
    # Ring of 10 irregular stones, bottoms sunk at different depths so the ground contact is uneven.
    for i in range(10):
        a = i / 10 * math.tau + 0.1 * math.sin(i * 2.3)
        rr = 0.8 + 0.07 * math.sin(i * 1.7)
        w, d, h = 0.42 + 0.1 * math.sin(i * 2.1), 0.3 + 0.07 * math.cos(i * 1.3), 0.22 + 0.08 * math.sin(i * 3.7) ** 2
        with b.at(move(math.cos(a) * rr, math.sin(a) * rr, 0) @ rot("Z", math.degrees(a) + 90 + 12 * math.sin(i * 3.1))):
            rock(b, w, d, h, 1 + i * 1.9, stone, 8, sink=0.015 + 0.03 * (i % 3))
    # Split, charred firewood leaning across the ash and a round log end.
    for i, (a, off, tilt, ln, r) in enumerate(((0.4, 0.0, 6, 0.95, 0.075), (2.1, 0.05, 11, 0.85, 0.07), (4.0, -0.04, 4, 0.7, 0.06))):
        with b.at(move(off * math.cos(a), off * math.sin(a), 0.05 + 0.02 * i) @ rot("Z", math.degrees(a)) @ rot("Y", -tilt)):
            pack.split_piece(b, ln, r, 220, 2.0 + i, char, ember, grain)
    with b.at(move(0.15, -0.1, 0.1) @ rot("Z", 70)):
        pack.round_log(b, 0.8, 0.085, 9.0, char, grain, ember)
    k.add("Body", b, smooth_angle=math.radians(38))


ASSETS = [
    ("kit_rocks", "KitRocks", "Rock", build_kit_rocks, ((2.0, 0.5, 0.25), (3.0, 0.8, 0.7)),
     dict(ao=0.6, dirt=0.5, dirt_h=0.2, wear=0.35, mottle=0.3, moss=0.6, seed=2.0), False),
    ("kit_wood", "KitWood", "Wood", build_kit_wood, ((1.0, 3.0, 0.25), (4.5, 4.5, 0.6)),
     dict(ao=0.5, dirt=0.5, dirt_h=0.18, wear=0.3, mottle=0.35, moss=0.55, seed=4.0), False),
    ("env_firepit", "FirePit", "FirePit", build_firepit, ((1.7, 1.7, 0.15), (2.3, 2.3, 0.4)), None, True),
]


def firepit_soot(p, n, kind):
    """Inner faces of the stones and every log are blackened; the outer faces pick up a little soot."""
    r = math.hypot(p.x, p.y)
    inward = -(n.x * p.x + n.y * p.y) / max(r, 1e-3) if r > 0.2 else 0.0
    if kind == "rock":
        f = max(0.0, min(1.0, 0.25 + 0.9 * inward + 0.6 * (0.9 - r)))
        return (1 - 0.8 * f,) * 3
    return (1.0, 1.0, 1.0)


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only = next((a.split("=", 1)[1].split(",") for a in args if a.startswith("--only=")), None)
    results = []
    for stem, root, prefix, build, expect, wkw, join in ASSETS:
        if only and stem not in only:
            continue
        try:
            if stem == "env_firepit":
                wkw = dict(ao=0.55, dirt=0.3, dirt_h=0.12, wear=0.3, mottle=0.3, soot=0.55, seed=3.0, extra=firepit_soot)
            results.append((stem, bc.run(stem, root, prefix, build, expect, wkw, join=join), None))
        except Exception as e:
            traceback.print_exc()
            results.append((stem, None, f"{type(e).__name__}: {e}"))
    print("\n=== ENVIRONMENT KIT REPORT ===")
    for stem, r, err in results:
        print(f"FAIL {stem}: {err}" if err else
              f"OK   {stem}: tris={r['tris']} materials={len(r['materials'])} objects={r['objects']} "
              f"size={r['dims'].x:.2f}x{r['dims'].y:.2f}x{r['dims'].z:.2f}m glb={r['bytes']}B")
    if any(err for _, _, err in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
