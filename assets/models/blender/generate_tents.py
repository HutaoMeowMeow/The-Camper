"""Camp tents (closed, lit from inside, two collapsed) and the clothesline, for props.js tent() and camp().

Facts for the GateGuard hook: called by hand through the Blender CLI only; props.js loads public/models/kit_tents.glb and
kit_line.glb through models.js; no other script builds these shapes (generate_camping_tent.py is the single detailed tent).
Run:  blender.exe -b --factory-startup --python-exit-code 1 --python assets/models/blender/generate_tents.py -- --force

Tents: ridge along Blender Y, door on the -Y end (= +Z in three.js), 2.2 m wide x 1.4 m tall x 2.6 m long.
Lit tent: orange fabric with emissive material plus bright vertex colours, no transparency.
Clothesline: Line_Rope (sagging, 6 m along Y), Line_Shirt and Line_Towel hang from it; model origin is the rope's lowest ends.
"""
import math
import os
import sys
import traceback

import bpy
from mathutils import Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_common as bc  # noqa: E402

MeshBuilder, move = bc.MeshBuilder, bc.move
V = Vector


def cross_section(n=14, hw=1.1, h=1.4, sag=0.0, billow=0.04):
    """Closed ring (x, z): floor line then up the left wall over the ridge and down the right wall."""
    pts = []
    for i in range(n):
        t = i / (n - 1)  # 0 left floor edge .. 1 right floor edge
        a = math.pi * t
        x = -hw * math.cos(a)
        z = h * max(0.0, math.sin(a)) ** 0.75 * (1 - sag) + billow * math.sin(a * 3)
        pts.append((x, z))
    return pts


def tent_body(b, fabric, floor, dark, pole, rope, door_lit=None):
    """Closed tent shell, groundsheet, door flap, poles, seams and guy ropes."""
    L = 1.3
    rings = []
    ys = [-L, -L + 0.12, -0.7, 0.0, 0.7, L - 0.12, L]
    for i, y in enumerate(ys):
        end = 1 - 0.18 * (abs(y) / L) ** 3
        sec = cross_section(14, 1.1 * end, 1.4 * end, 0.0, 0.05 * math.sin(i * 1.7))
        rings.append([(x, y, z + 0.02) for x, z in sec])
    b.loft(rings, fabric, cap_mat=fabric)
    with b.at(move(0, 0, 0)):
        b.rbox(2.3, 2.7, 0.03, 0.05, 0.01, floor, z0=0.0)  # groundsheet lip sticking out
    # door: dark panel, zip seam and a tie-back on the -Y end
    b.box((0, -L - 0.005, 0.05), (0, -L - 0.005, 1.0), (0, -1, 0), 0.8, 0.03, dark)
    b.box((0, -L - 0.03, 0.05), (0, -L - 0.03, 1.02), (0, -1, 0), 0.025, 0.02, pole)
    # arched poles, one at each end: straight legs rising into the ridge
    for y in (-0.8, 0.8):
        for sx in (-1, 1):
            b.tube((sx * 1.12, y, 0.0), (sx * 0.02, y, 1.45), 0.014, 6, pole)
    b.tube((0, -L, 1.38), (0, L, 1.38), 0.012, 6, pole)  # ridge pole
    # seams along the shell and guy ropes to pegs
    for sx in (-1, 1):
        for y0 in (-0.7, 0.7):
            b.box((sx * 0.55, y0 - 0.2, 1.2), (sx * 0.55, y0 + 0.2, 1.2), (0, 0, 1), 0.012, 0.01, pole)
        b.tube((sx * 1.0, -L + 0.1, 0.5), (sx * 1.7, -L - 0.7, 0.0), 0.006, 5, rope)
        b.tube((sx * 1.0, L - 0.1, 0.5), (sx * 1.7, L + 0.7, 0.0), 0.006, 5, rope)
        b.tube((sx * 1.7, -L - 0.7, 0.0), (sx * 1.7, -L - 0.7, 0.07), 0.012, 5, pole)
        b.tube((sx * 1.7, L + 0.7, 0.0), (sx * 1.7, L + 0.7, 0.07), 0.012, 5, pole)


def collapsed(b, fabric, pole, seed):
    """A flattened heap of canvas: lumpy rings, one broken pole stub and a trailing strap."""
    rings = []
    ys = [-1.3 + 0.26 * i for i in range(11)]
    for i, y in enumerate(ys):
        e = max(0.0, math.sin(math.pi * i / (len(ys) - 1))) ** 0.5 if 0 < i < len(ys) - 1 else 0.12
        ring = []
        for k in range(14):
            a = math.pi * k / 13
            x = -1.25 * e * math.cos(a)
            n = noise.noise(V((x * 1.3 + seed, y * 1.3, 0.7)))
            z = 0.42 * e * max(0.0, math.sin(a)) ** 0.9 * (1 + 0.55 * n) + 0.02
            ring.append((x, y, z))
        rings.append(ring)
    b.loft(rings, fabric, cap_mat=fabric)
    b.tube((0.6, -0.4, 0.38), (1.3, 0.6, 0.62), 0.016, 6, pole)  # snapped pole poking out
    b.tube((-0.2, 0.2, 0.3), (-0.9, 1.2, 0.05), 0.012, 6, pole)  # fallen half
    b.box((0.9, -1.2, 0.03), (1.6, -1.8, 0.02), (0, 0, 1), 0.035, 0.012, fabric)  # loose strap


def build_tents(k):
    green = k.mat("TentGreen", (0.08, 0.15, 0.06), 0.9)
    lit = k.mat("TentLit", (1.0, 0.58, 0.22), 0.9)
    blue = k.mat("TentBlue", (0.06, 0.1, 0.2), 0.92)
    olive = k.mat("TentOlive", (0.17, 0.15, 0.1), 0.92)
    floor = k.mat("TentFloor", (0.05, 0.05, 0.045), 0.95)
    dark = k.mat("TentDoor", (0.02, 0.02, 0.025), 0.95)
    pole = k.mat("TentPole", (0.2, 0.2, 0.2), 0.5, 0.6)
    rope = k.mat("TentRope", (0.3, 0.27, 0.2), 0.95)
    glow = lit
    bsdf = glow.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Emission Color"].default_value = (1.0, 0.45, 0.12, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 1.2
    for name, mat, off in (("Closed", green, 0.0), ("Lit", lit, 5.0)):
        b = MeshBuilder()
        tent_body(b, mat, floor, dark, pole, rope)
        o = k.add(name, b, math.radians(40))
        o.data.transform(move(off, 0, 0))
        o.data.update()
    for name, mat, off, seed in (("CollapsedBlue", blue, 10.0, 3.1), ("CollapsedOlive", olive, 15.0, 7.7)):
        b = MeshBuilder()
        collapsed(b, mat, pole, seed)
        o = k.add(name, b, math.radians(40))
        o.data.transform(move(off, 0, 0))
        o.data.update()


def cloth(b, mat, w, h, y0, x0, wave, seed, thick=0.012, nx=6, nz=6):
    """A hanging cloth panel in the XZ plane at depth y0 with vertical folds; top edge at z=0, hangs down to -h."""
    rings = []
    for j in range(nz + 1):
        v = j / nz
        ring = []
        for i in range(nx + 1):
            u = i / nx
            fold = wave * math.sin(u * math.pi * 3 + seed) * (0.4 + 0.6 * v)
            ring.append((x0 + w * (u - 0.5), y0 + fold, -h * v))
        rings.append(ring + [(x, y + thick, z) for x, y, z in ring[::-1]])
    b.loft(rings, mat, cap_mat=mat)


def build_line(k):
    rope = k.mat("LineRope", (0.35, 0.3, 0.2), 0.95)
    shirt = k.mat("LineShirt", (0.2, 0.2, 0.24), 0.95)
    towel = k.mat("LineTowel", (0.45, 0.07, 0.05), 0.95)
    H = 0.72  # rope height above the shirt and towel hems
    r = MeshBuilder()
    pts = [(0, -3.0 + 6.0 * i / 16, H + 0.16 - 0.16 * (1 - ((i - 8) / 8) ** 2)) for i in range(17)]
    ring = [(0.012 * math.cos(a), 0.012 * math.sin(a)) for a in (i * math.tau / 6 for i in range(6))]
    r.sweep(pts, ring, rope)
    k.add("Rope", r, math.radians(40))
    s = MeshBuilder()  # shirt: body with two sleeves, hung by the shoulders at y -0.8
    yc = -0.8
    cloth(s, shirt, 0.5, 0.62, 0, 0, 0.025, 1.0)
    for sx in (-1, 1):
        s.box((sx * 0.25, 0, -0.04), (sx * 0.4, 0.02, -0.28), (0, 1, 0), 0.09, 0.016, shirt)
    so = k.add("Shirt", s, math.radians(40))
    so.data.transform(move(0, yc, H + 0.0))  # shoulders just under the rope
    t = MeshBuilder()  # towel hung over the line
    cloth(t, towel, 0.45, 0.5, 0, 0, 0.03, 2.2)
    to = k.add("Towel", t, math.radians(40))
    to.data.transform(move(0, 1.1, H + 0.02))


def main():
    out = []
    for stem, root, prefix, build, expect, wkw in (
        ("kit_tents", "KitTents", "Tent", build_tents, ((2.0, 2.4, 0.3), (20.0, 5.0, 1.6)),
         dict(ao=0.5, dirt=0.4, dirt_h=0.2, wear=0.3, mottle=0.35, seed=21.0)),
        ("kit_line", "KitLine", "Line", build_line, ((0.4, 5.0, 0.6), (1.3, 6.4, 1.2)),
         dict(ao=0.3, dirt=0.2, wear=0.3, mottle=0.3, seed=22.0)),
    ):
        try:
            r = bc.run(stem, root, prefix, build, expect, wkw, join=False)
            out.append(f"OK   {stem}: tris={r['tris']} mats={len(r['materials'])} objects={r['objects']} size={tuple(round(x, 2) for x in r['dims'])}")
        except Exception as e:
            traceback.print_exc()
            out.append(f"FAIL {stem}: {e}")
    print("\n=== TENT REPORT ===")
    print("\n".join(out))
    if any(o.startswith("FAIL") for o in out):
        sys.exit(1)


if __name__ == "__main__":
    main()
