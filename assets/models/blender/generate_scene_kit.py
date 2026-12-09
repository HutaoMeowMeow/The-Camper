"""Phase 1 scene assets: shared car, camcorder + tripod, upturned rowboat + oar, dock.

Run headless from the project root:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets/models/blender/generate_scene_kit.py -- --force [--only=a,b]

Each asset is a multi-piece kit (one mesh per named piece) exported to public/models/<asset>.glb:
  kit_car      Car_Body, Car_Door       front is +Y in Blender = -Z in three.js (Opening.js convention)
  kit_camera   Cam_Rig, Cam_Body    camcorder front is -Y in Blender = +Z in three.js
  kit_boat     Boat_Hull, Boat_Oar, Boat_OarBroken   hull is upturned, long axis along Y, bow +Y
  kit_dock     Dock_Deck, Dock_Piles    boards run across X, piles reach 2.4 m below the waterline (z = 0)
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

MeshBuilder, move, rrect = bc.MeshBuilder, bc.move, bc.rrect
V = Vector


def tube(b, a, c, r, mat, sides=10, r2=None):
    b.tube(a, c, r, sides, mat, r2)


# ----------------------------------------------------------------------------------------------- car
def build_car(k):
    paint = k.mat("Paint", (0.05, 0.065, 0.08), 0.45, 0.1)
    glass = k.mat("Glass", (0.012, 0.015, 0.02), 0.15)
    trim = k.mat("Trim", (0.02, 0.022, 0.025), 0.7)
    tyre = k.mat("Tyre", (0.012, 0.012, 0.013), 0.95)
    steel = k.mat("SteelHub", (0.3, 0.3, 0.31), 0.5, 0.5)
    b = MeshBuilder()
    b.rbox(1.8, 4.3, 0.75, 0.14, 0.05, paint, z0=0.245)
    with b.at(move(0, -0.25, 0)):
        b.rbox(1.6, 2.2, 0.6, 0.12, 0.04, glass, z0=0.99, top=0.9)
        b.rbox(1.5, 2.0, 0.045, 0.1, 0.02, paint, z0=1.585, top=0.95)
        for sx in (-1, 1):
            for sy in (-1, 1):  # pillars
                b.box((sx * 0.76, sy * 1.02, 1.0), (sx * 0.7, sy * 1.0, 1.6), (0, 0, 1), 0.07, 0.03, paint)
    for y in (-2.15, 2.15):
        with b.at(move(0, y, 0)):
            b.rbox(1.84, 0.12, 0.16, 0.05, 0.02, trim, z0=0.32)  # bumpers
    with b.at(move(0, 2.13, 0)):
        b.rbox(0.62, 0.05, 0.16, 0.03, 0.01, trim, z0=0.58)  # grille between the lamps
    for x in (-1, 1):
        tube(b, (x * 0.9, 0.55, 1.12), (x * 1.04, 0.55, 1.14), 0.015, trim, 8)  # mirrors
        with b.at(move(x * 1.08, 0.55, 1.16)):
            b.rbox(0.1, 0.06, 0.08, 0.02, 0.008, paint)
    for x, y in ((-0.85, 1.35), (0.85, 1.35), (-0.85, -1.35), (0.85, -1.35)):
        s = -1 if x < 0 else 1
        tube(b, (x - 0.125, y, 0.33), (x + 0.125, y, 0.33), 0.33, tyre, 16)
        tube(b, (x + s * 0.12, y, 0.33), (x + s * 0.135, y, 0.33), 0.17, steel, 12)
    k.add("Body", b, math.radians(35))
    d = MeshBuilder()  # driver's door panel; Opening.js hinges it at its front edge
    with d.at(move(-0.92, 0.35, 0.9)):
        d.rbox(0.06, 1.0, 0.62, 0.05, 0.015, paint, z0=-0.31)
        d.rbox(0.07, 0.82, 0.22, 0.03, 0.01, glass, z0=0.05)
        d.box((-0.04, -0.1, -0.02), (-0.04, 0.1, -0.02), (-1, 0, 0), 0.02, 0.012, trim)  # handle
    k.add("Door", d, math.radians(35))


# ---------------------------------------------------------------------------------------- camcorder
def build_camera(k):
    plastic = k.mat("BodyPlastic", (0.04, 0.04, 0.045), 0.55)
    glassm = k.mat("LensGlass", (0.015, 0.02, 0.03), 0.1)
    screen = k.mat("ScreenGlass", (0.02, 0.03, 0.035), 0.15)
    steel = k.mat("SteelLeg", (0.3, 0.3, 0.31), 0.5, 0.5)
    rubber = k.mat("RubberFoot", (0.012, 0.012, 0.013), 0.9)
    red = k.mat("RecPaint", (0.25, 0.02, 0.015), 0.6)
    t = MeshBuilder()  # tripod: hub at z=1.28, two-section legs, clamps at the joints, rubber feet
    hub = V((0, 0, 1.28))
    for i in range(3):
        a = math.radians(90 + 120 * i)
        d = V((math.cos(a), math.sin(a), 0))
        mid, foot = hub + d * 0.2 + V((0, 0, -0.64)), hub + d * 0.5 + V((0, 0, -1.28))
        tube(t, hub + d * 0.03, mid, 0.016, steel)
        tube(t, mid, foot + V((0, 0, 0.04)), 0.012, steel)
        tube(t, mid - (mid - hub).normalized() * 0.04, mid + (foot - mid).normalized() * 0.05, 0.022, rubber)
        tube(t, foot + V((0, 0, 0.05)), foot, 0.016, rubber)
    tube(t, hub + V((0, 0, -0.04)), hub + V((0, 0, 0.03)), 0.05, steel, 14)
    tube(t, hub + V((0, 0, 0.03)), hub + V((0, 0, 0.045)), 0.03, plastic, 12)
    tube(t, hub + V((0.03, 0, 0.04)), hub + V((0.3, 0, 0)), 0.009, plastic, 8)  # pan handle
    with t.at(move(0, 0, 1.285)):
        t.rbox(0.07, 0.09, 0.012, 0.01, 0.004, plastic)  # camera plate
    tri = k.add("Tripod", t, math.radians(40))
    c = MeshBuilder()  # camcorder standing on z=0, lens toward -Y
    c.rbox(0.085, 0.2, 0.11, 0.02, 0.008, plastic)
    tube(c, (0, -0.095, 0.062), (0, -0.19, 0.062), 0.034, plastic, 14)
    tube(c, (0, -0.19, 0.062), (0, -0.205, 0.062), 0.038, steel, 14)
    tube(c, (0, -0.205, 0.062), (0, -0.212, 0.062), 0.027, glassm, 14)
    tube(c, (0, -0.205, 0.062), (0, -0.235, 0.062), 0.047, plastic, 14, 0.052)  # hood
    with c.at(move(0.052, -0.01, 0.035)):
        c.rbox(0.012, 0.095, 0.072, 0.008, 0.003, screen)  # flip-out screen
    with c.at(move(-0.012, 0.115, 0.03)):
        c.rbox(0.07, 0.045, 0.08, 0.012, 0.005, plastic)  # battery compartment
        c.rbox(0.05, 0.012, 0.02, 0.005, 0.002, steel, z0=0.06)  # latch
    tube(c, (-0.012, 0.06, 0.11), (-0.012, 0.165, 0.125), 0.018, plastic)  # viewfinder
    tube(c, (-0.012, 0.165, 0.125), (-0.012, 0.18, 0.125), 0.024, plastic)  # eyecup
    for i, (x, y) in enumerate(((-0.02, -0.05), (0.0, -0.03), (0.02, -0.01), (-0.02, 0.03))):
        tube(c, (x, y, 0.108), (x, y, 0.118), 0.007, red if i == 2 else steel, 8)  # buttons
    c.box((-0.03, -0.07, 0.11), (-0.03, 0.04, 0.11), (0, 0, 1), 0.012, 0.012, plastic)  # carry handle
    tube(c, (0, -0.1, 0.11), (0, -0.15, 0.118), 0.01, steel, 8)  # mic
    o = k.add("Body", c, math.radians(40))
    # Cam_Rig = tripod + camcorder on its plate, one mesh for the camp; Cam_Body stays alone for the old camp (Chapter Four).
    # The camcorder's footprint centre sits 3 cm behind the tripod's footprint centre (the old two-piece placement), resting on the plate top.
    tv = [v.co for v in tri.data.vertices]
    bv = [v.co for v in o.data.vertices]
    tc = V(((min(p.x for p in tv) + max(p.x for p in tv)) / 2, (min(p.y for p in tv) + max(p.y for p in tv)) / 2, 0))
    bcn = V(((min(p.x for p in bv) + max(p.x for p in bv)) / 2, (min(p.y for p in bv) + max(p.y for p in bv)) / 2, min(p.z for p in bv)))
    rig_t, rig_b = tri.copy(), o.copy()
    rig_t.data, rig_b.data = tri.data.copy(), o.data.copy()
    for ob in (rig_t, rig_b):
        k.coll.objects.link(ob)
    rig_b.data.transform(move(*(tc + V((0, 0.03, min(p.z for p in tv) + 1.297)) - bcn)))
    for ob in (rig_t, rig_b):
        ob.select_set(True)
    bpy.context.view_layer.objects.active = rig_t
    bpy.ops.object.join()
    rig_t.name = rig_t.data.name = "Cam_Rig"
    bpy.data.objects.remove(tri)  # the standalone tripod is not used in-game
    o.data.transform(move(1.2, 0, 0))  # beside the rig so the pieces don't overlap in the file
    o.data.update()


# ---------------------------------------------------------------------------------------- rowboat
def arch(hw, H, n, lift):
    """Left rim over the keel to the right rim, as (x, z) points."""
    return [(-hw * math.cos(math.pi * i / n), lift + H * math.sin(math.pi * i / n) ** 0.85) for i in range(n + 1)]


def build_boat(k):
    paint = k.mat("BoatPaint", (0.06, 0.1, 0.11), 0.7)
    trim = k.mat("TrimPaint", (0.16, 0.07, 0.05), 0.7)
    wood = k.mat("BareTimber", (0.25, 0.17, 0.1), 0.9)
    inner = k.mat("InnerTimber", (0.2, 0.14, 0.08), 0.95)
    leather = k.mat("OarLeather", (0.09, 0.05, 0.03), 0.9)
    iron = k.mat("LockIron", (0.09, 0.06, 0.045), 0.7, 0.5)
    L, th, N = 1.6, 0.035, 12  # N is even: six lapped planks a side

    def prof(s):  # beam, height, rim lift; bow (+1) is pointed, stern (-1) ends in a flat transom
        beam = 0.65 * (1 - 0.5 * s ** 4) * (1 - 0.92 * max(0.0, (s - 0.4) / 0.6) ** 1.6) if s > 0 else 0.65 * (1 - 0.45 * s ** 4) * (1 - 0.2 * s * s)
        return max(beam, 0.04), 0.5 * (1 - 0.3 * s * s), 0.07 * s * s

    def lapped(hw, H, lift):
        """The outer arch with every plank's lower edge standing proud of the one below the keel side of it."""
        base = arch(hw, H, N, lift)

        def proud(i):
            x, z = base[i]
            n = V((x / hw ** 2, (z - lift) / H ** 2)).normalized()
            return (x + n.x * 0.014, z + n.y * 0.014)
        left = [q for i in range(N // 2) for q in (proud(i), base[i + 1])]
        return left + [(-x, z) for x, z in left[::-1]]

    hull = MeshBuilder()
    rings = []
    for i in range(17):
        s = -1.0 + 0.125 * i
        hw, H, lift = prof(s)
        outer = lapped(hw, H, lift)
        innr = arch(max(hw - th, 0.01), max(H - th, 0.01), N, lift)
        rings.append([(x, s * L, z) for x, z in outer] + [(x, s * L, z) for x, z in innr[::-1]])
    cols = len(rings[0]) - N - 1  # columns of the outer skin
    hull.loft(rings, paint, mats=lambda i, c: inner if c >= cols else wood if (i, c) in ((5, 6), (6, 6), (7, 6), (10, 15)) else paint)
    for s in (-0.8, -0.55, -0.3, -0.05, 0.2, 0.42, 0.62):  # ribs on the inside of the shell
        hw, H, lift = prof(s)
        a = arch(max(hw - th, 0.01), max(H - th, 0.01), N, lift)
        c = arch(max(hw - th - 0.03, 0.01), max(H - th - 0.03, 0.01), N, lift)
        hull.loft([[(x, s * L + dy, z) for x, z in a] + [(x, s * L + dy, z) for x, z in c[::-1]] for dy in (-0.018, 0.018)], wood)
    for x in (-0.2, -0.067, 0.067, 0.2):  # floorboards, up against the bottom now the boat is over
        pts = [(x, s * L, prof(s)[1] - th - 0.045 - 0.09 * (x / 0.2) ** 2) for s in (-0.8, -0.55, -0.3, -0.05, 0.2, 0.42)]
        hull.sweep(pts, [(-0.008, -0.058), (0.008, -0.058), (0.008, 0.058), (-0.008, 0.058)], inner)
    for y, w, z in ((-0.55, 1.02, 0.25), (0.4, 0.94, 0.23)):  # thwarts, let into the sides
        with hull.at(move(0, y, 0)):
            hull.rbox(w, 0.2, 0.035, 0.01, 0.005, inner, z0=z)
    half = lambda r: [(-r, -r), (r, -r), (r, r), (-r, r)]
    for side in (-1, 1):  # gunwale: never below the rim, so the view out from under stays as it was
        rim = [(side * (prof(s)[0] + 0.012), s * L, prof(s)[2] + 0.022) for s in (-1 + i / 8 for i in range(17))]
        hull.sweep(rim, half(0.022), trim)
        for s in (-0.2,):  # oarlock sockets, one pin still in
            hw, H, lift = prof(s)
            hull.box((side * (hw + 0.025), s * L - 0.06, lift + 0.03), (side * (hw + 0.025), s * L + 0.06, lift + 0.03), (side, 0, 0), 0.05, 0.022, iron)
            if side < 0:
                hull.sweep([(side * (hw + 0.055), s * L + dy, lift + z) for dy, z in ((-0.035, 0.13), (-0.03, 0.075), (0, 0.055), (0.03, 0.075), (0.035, 0.13))], half(0.007), iron)
                tube(hull, (side * (hw + 0.055), s * L, lift + 0.02), (side * (hw + 0.055), s * L, lift + 0.055), 0.009, iron, 8)
    hw, H, lift = prof(-1.0)  # transom
    plate = arch(hw + 0.02, H + 0.02, N, lift)
    hull.loft([[(x, y, z) for x, z in plate] for y in (-L - 0.045, -L + 0.012)], paint)
    top = lambda s: prof(s)[1] + 0.018
    keel = [(0, s * L, top(s)) for s in (-1 + i / 8 for i in range(17))]
    hull.sweep(keel, half(0.02), wood)
    hull.sweep([(0, L - 0.02, top(1.0)), (0, L + 0.04, top(1.0) - 0.03), (0, L + 0.065, 0.3), (0, L + 0.07, 0.2)], half(0.024), wood)  # stem, broken short
    k.add("Hull", hull, math.radians(35))

    def shaft(o, x0, x1):
        o.lathe((x0, 0, 0.026), (x1, 0, 0.026), [(0, 0.019), (x1 - x0, 0.021)], 10, wood)

    def blade(o, x0):
        o.loft([[(x0 + 0.55 * u, w, 0.026 + z) for w, z in rrect(0.045 + 0.11 * math.sin(math.pi * min(u * 0.62 + 0.04, 1)), 0.022 - 0.012 * u, 0.005, 2)]
                for u in (0, 0.15, 0.35, 0.6, 0.85, 1.0)], wood)

    def grip(o):
        o.lathe((-1.0, 0, 0.026), (-0.84, 0, 0.026), [(0, 0.012), (0.012, 0.024), (0.05, 0.016), (0.16, 0.019)], 10, wood)
        o.lathe((-0.3, 0, 0.026), (-0.08, 0, 0.026), [(0, 0.021), (0.01, 0.027), (0.2, 0.027), (0.22, 0.021)], 10, leather)
        o.lathe((-0.1, 0, 0.026), (-0.06, 0, 0.026), [(0, 0.026), (0.01, 0.036), (0.03, 0.036), (0.04, 0.022)], 10, leather)

    o = MeshBuilder()
    grip(o)
    shaft(o, -0.86, 0.5)
    blade(o, 0.47)
    for x in (0.78, 0.99):
        o.box((x, -0.075, 0.034), (x, 0.075, 0.034), (0, 0, 1), 0.02, 0.006, iron)  # blade bands
    ob = k.add("Oar", o, math.radians(35))
    ob.data.transform(move(0, 2.0, 0))
    ob.data.update()
    o = MeshBuilder()  # the other one: snapped below the collar, the blade end thrown a little way off
    grip(o)
    shaft(o, -0.86, 0.08)
    for dy, dz, n in ((0.008, 0.004, 0.13), (-0.009, 0.0, 0.1), (0.0, -0.008, 0.07)):
        o.lathe((0.07, dy, 0.026 + dz), (0.07 + n, dy * 1.8, 0.026 + dz), [(0, 0.01), (n, 0.0)], 5, inner)
    with o.at(move(0.34, 0.14, 0)):
        o.lathe((0.0, 0, 0.026), (0.1, 0, 0.026), [(0, 0.0), (0.1, 0.019)], 7, inner)
        shaft(o, 0.1, 0.24)
        blade(o, 0.21)
    ob = k.add("OarBroken", o, math.radians(35))
    ob.data.transform(move(0, 2.28, 0))
    ob.data.update()


# ------------------------------------------------------------------------------------------- dock
def build_dock(k):
    board = k.mat("DeckWood", (0.3, 0.21, 0.13), 0.95)
    patch = k.mat("PatchWood", (0.38, 0.28, 0.17), 0.9)
    beam = k.mat("BeamWood", (0.22, 0.15, 0.09), 0.95)
    pile = k.mat("PileWood", (0.22, 0.16, 0.1), 0.95)
    algae = k.mat("AlgaeWood", (0.07, 0.11, 0.05), 0.8)
    rope = k.mat("DockRope", (0.4, 0.34, 0.24), 0.95)
    iron = k.mat("StrapIron", (0.09, 0.06, 0.045), 0.7, 0.5)
    rnd = random.Random(7)
    d = MeshBuilder()

    def nail(x, y, z):
        d.loft([[(x - 0.01, y - 0.006, z), (x + 0.01, y - 0.006, z), (x, y + 0.012, z)], [(x, y, z + 0.004)]], iron)

    def plank(c, w, y0, y1, z, split=0.0):
        """One warped deck board; `split` opens a crack toward the y1 end."""
        for side in (-1, 1) if split else (0,):
            twist, cup, rings = rnd.uniform(-0.006, 0.006), rnd.uniform(-0.004, 0.004), []
            for i in range(5):
                t = i / 4
                y = y0 + (y1 - y0) * t
                half = w / 2 if side == 0 else w / 4
                mid = c + side * (w / 4 + split * t * t)
                dz = z + twist * (t - 0.5) + cup * math.sin(math.pi * t)
                lean = rnd.uniform(-0.002, 0.002)
                rings.append([(mid - half, y, dz), (mid + half, y, dz), (mid + half, y, dz + 0.05 + lean), (mid - half, y, dz + 0.05 - lean)])
            d.loft(rings, board)

    x, n = -4.4, 0
    while x < 4.22:
        w = rnd.uniform(0.16, 0.19)
        c = x + w / 2
        z = 0.30 + rnd.uniform(-0.004, 0.004)
        y0, y1 = -0.8 + rnd.uniform(-0.03, 0.03), 0.8 + rnd.uniform(-0.03, 0.03)
        if n in (13, 37):  # snapped off short at one edge
            y1 = rnd.uniform(0.42, 0.55)
        plank(c, w, y0, y1, z, split=0.016 if n in (6, 22, 31, 44) else 0.0)
        for yy in (-0.55, 0.0, 0.55):  # nailed into each stringer; a few have worked loose and gone
            if yy < y1 and rnd.random() > 0.08:
                nail(c + rnd.uniform(-0.02, 0.02), yy, z + 0.049)
        x += w + rnd.uniform(0.012, 0.025)
        n += 1
    for px, py, ang in ((-2.05, 0.18, 0.12), (2.5, -0.3, -0.2)):  # repair planks nailed over bad boards
        dx, dy = math.cos(ang) * 0.3, math.sin(ang) * 0.3
        d.box((px - dx, py - dy, 0.351), (px + dx, py + dy, 0.351), (0, 0, 1), 0.17, 0.012, patch)
        for t in (-0.85, 0.85):
            for o in (-0.05, 0.05):
                nail(px + dx * t - dy / 0.3 * o, py + dy * t + dx / 0.3 * o, 0.362)
    for y in (-0.55, 0.0, 0.55):  # stringers under the boards
        d.box((-4.4, y, 0.18), (4.4, y, 0.18), (0, 0, 1), 0.12, 0.12, beam)
    k.add("Deck", d, math.radians(40))

    p = MeshBuilder()

    def bolt(at, axis):
        a = V(at)
        tube(p, a, a + V(axis) * 0.018, 0.022, iron, 6)

    ring = lambda r: [(r * math.cos(a), r * math.sin(a)) for a in (i * math.tau / 8 for i in range(8))]
    for x in (-4.2, -1.4, 1.4, 4.2):
        for y in (-0.8, 0.8):
            top = 0.64 if y > 0 and x < 4 else 0.4 + rnd.uniform(-0.03, 0.0)  # north posts carry the rail
            p.lathe((x, y, -2.4), (x, y, top + 0.02), [(0, 0.095), (1.7, 0.09), (2.47, 0.085), (top + 2.4, 0.075), (top + 2.42, 0.052)], 14,
                    pile, mats=lambda i, c: algae if i == 1 else pile, wobble=lambda i, j: 1 + 0.06 * math.sin(j * 2.3 + i * 1.7 + x * 3 + y))
            tube(p, (x, y, top - 0.07), (x, y, top - 0.04), 0.084, iron, 14)
        # header beam under the stringers, X bracing below it (cross-wise only: the underside stays open lengthwise)
        p.box((x, -0.86, 0.075), (x, 0.86, 0.075), (0, 0, 1), 0.11, 0.105, beam)
        for side, y0 in ((-0.095, -0.76), (0.095, 0.76)):
            p.box((x + side, y0, -0.72), (x + side, -y0, 0.06), (1, 0, 0), 0.09, 0.016, beam, below=0.016)
            for by, bz in ((y0, -0.72), (-y0, 0.06)):
                bolt((x + side + math.copysign(0.014, side), by * 0.95, bz + (0.04 if bz < 0 else -0.04)), (math.copysign(1, side), 0, 0))
        for y in (-0.55, 0.55):  # iron strap under each outer stringer, bolted through the header
            p.box((x - 0.09, y, 0.16), (x + 0.09, y, 0.16), (0, 0, 1), 0.15, 0.019, iron)
        for y in (-1, 1):
            bolt((x, y * 0.86, 0.125), (0, y, 0))

    for a, c in ((-4.2, -1.4), (-1.4, 1.4)):  # sagging, frayed rope rail on the north side
        p.sweep([(a + (c - a) * i / 10, 0.8 + 0.082 * (i in (0, 10)) * -1, 0.575 - 0.085 * (1 - (i / 5 - 1) ** 2)) for i in range(11)], ring(0.014), rope)
    for x in (-4.2, -1.4, 1.4):
        for z in (0.55, 0.575, 0.6):
            p.lathe((x, 0.8, z), (x, 0.8, z + 0.02), [(0, 0.08), (0.01, 0.094), (0.02, 0.08)], 12, rope)
    p.sweep([(1.46, 0.87, 0.55), (1.62, 0.9, 0.42), (1.66, 0.91, 0.24), (1.64, 0.92, 0.07)], ring(0.012), rope)  # parted span
    for x in (-3.9, 0.15):  # horn cleats on the south edge, where the boat used to tie up
        for dx in (-0.045, 0.045):
            tube(p, (x + dx, -0.72, 0.348), (x + dx, -0.72, 0.4), 0.017, iron, 8)
        p.sweep([(x - 0.11, -0.72, 0.425), (x - 0.05, -0.72, 0.405), (x + 0.05, -0.72, 0.405), (x + 0.11, -0.72, 0.425)], ring(0.016), iron)
    p.sweep([(-3.9, -0.72, 0.425), (-3.92, -0.84, 0.38), (-3.97, -0.91, 0.2), (-4.0, -0.93, -0.02), (-3.9, -0.98, -0.3)], ring(0.016), rope)  # parted mooring line
    p.sweep([(-3.9 + 0.018 * i, -0.72 + 0.03 * math.sin(i), 0.42 - 0.002 * i) for i in range(8)], ring(0.014), rope)
    coil = [(-3.0 + (0.19 - 0.0022 * i) * math.cos(i * 0.52), 0.36 + (0.19 - 0.0022 * i) * math.sin(i * 0.52), 0.368 + 0.00025 * i) for i in range(44)]
    p.sweep(coil, ring(0.016), rope)
    k.add("Piles", p, math.radians(40))


def peel(p, n, kind):
    """Peeling paint on the hull: patches of bare, dark timber show through the blue-green."""
    m = noise.fractal(p * 4.0 + V((9.1, 3.3, 1.7)), 0.5, 2.0, 3)
    f = max(0.0, min(1.0, (m - 0.05) / 0.25))
    return (1 - 0.35 * f, 1 - 0.6 * f, 1 - 0.7 * f) if kind == "paint" else (1, 1, 1)


ASSETS = [
    ("kit_car", "KitCar", "Car", build_car, ((1.8, 4.2, 1.5), (2.4, 4.6, 1.9)),
     dict(ao=0.5, dirt=0.5, dirt_h=0.25, wear=0.3, mottle=0.35, rust=0.1, seed=11.0)),
    ("kit_camera", "KitCamera", "Cam", build_camera, ((1.0, 0.4, 1.0), (2.6, 1.1, 1.6)),
     dict(ao=0.5, dirt=0.3, dirt_h=0.2, wear=0.35, mottle=0.25, seed=12.0)),
    ("kit_boat", "KitBoat", "Boat", build_boat, ((1.0, 3.0, 0.4), (4.4, 4.2, 0.9)),
     dict(ao=0.6, dirt=0.5, dirt_h=0.25, wear=0.4, mottle=0.4, moss=0.35, seed=14.0, extra=peel)),
    ("kit_dock", "KitDock", "Dock", build_dock, ((8.5, 1.5, 2.7), (9.6, 2.2, 3.5)),
     dict(ao=0.35, dirt=0.0, wear=0.3, mottle=0.4, moss=0.3, stain_z=(-0.2, 0.15), seed=13.0)),
]


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only = next((a.split("=", 1)[1].split(",") for a in args if a.startswith("--only=")), None)
    results = []
    for stem, root, prefix, build, expect, wkw in ASSETS:
        if only and stem not in only:
            continue
        try:
            results.append((stem, bc.run(stem, root, prefix, build, expect, wkw, join=False, flat=stem != "kit_car", flat_words=()), None))
        except Exception as e:
            traceback.print_exc()
            results.append((stem, None, f"{type(e).__name__}: {e}"))
    print("\n=== SCENE KIT REPORT ===")
    for stem, r, err in results:
        print(f"FAIL {stem}: {err}" if err else
              f"OK   {stem}: tris={r['tris']} materials={len(r['materials'])} objects={r['objects']} "
              f"size={r['dims'].x:.2f}x{r['dims'].y:.2f}x{r['dims'].z:.2f}m glb={r['bytes']}B")
    if any(err for _, _, err in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
