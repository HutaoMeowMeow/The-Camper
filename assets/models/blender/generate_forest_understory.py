"""Understory plants for the night-forest horror game: bush, fern, grass, bracken, sapling, mushrooms, moss.

Run headless from the project root:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets/models/blender/generate_forest_understory.py -- --force [--only=a,b]

Writes public/models/plant_*.glb (one mesh, one material 'Foliage', colour in COLOR_0, no textures) and a
combined preview assets/models/blender/forest_understory.blend. Origin = base centre on the ground, +Y up, metres.
Plants are thin open surfaces (single-sided triangles, material double-sided), so this script does not use
bl_common.run()/MeshBuilder (those demand closed solids); it reuses bl_common's glTF export options and material helper.
Colours are authored in sRGB hex (moderately dark greens for moonlight) and written as linear vertex colours.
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
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FORCE = "--force" in ARGS
ONLY = next((a.split("=", 1)[1].split(",") for a in ARGS if a.startswith("--only=")), None)
BLEND = os.path.join(pack.HERE, "forest_understory.blend")


def col(h):
    """sRGB hex -> linear RGB."""
    c = [((h >> s) & 255) / 255 for s in (16, 8, 0)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def shade(c, f):
    return tuple(max(0.02, min(1.0, x * f)) for x in c)


class Plant:
    """Plain triangle soup with a colour per vertex."""

    def __init__(self):
        self.v, self.t, self.c = [], [], []

    def vert(self, p, c):
        self.v.append(Vector(p))
        self.c.append(c)
        return len(self.v) - 1

    def strip(self, pts, hw, side, cols):
        """Ribbon along pts; hw[i] is the half width at ring i (0 = single vertex, used at tips and leaf bases)."""
        side = Vector(side).normalized()
        rings = []
        for p, w, c in zip(pts, hw, cols):
            p = Vector(p)
            rings.append([self.vert(p, c)] if w <= 0 else [self.vert(p - side * w, c), self.vert(p + side * w, c)])
        for a, b in zip(rings, rings[1:]):
            if len(a) == 2 and len(b) == 2:
                self.t += [(a[0], a[1], b[1]), (a[0], b[1], b[0])]
            elif len(a) == 1 and len(b) == 2:
                self.t.append((a[0], b[0], b[1]))
            elif len(a) == 2 and len(b) == 1:
                self.t.append((a[0], a[1], b[0]))

    def loft(self, rings, cols):
        """Closed rings (equal point counts) skinned together; a final 1-point ring is a pole. Open at the start."""
        idx = [[self.vert(p, c) for p in r] for r, c in zip(rings, cols)]
        for a, b in zip(idx, idx[1:]):
            n = len(a)
            for j in range(n):
                k = (j + 1) % n
                if len(b) == 1:
                    self.t.append((a[j], a[k], b[0]))
                else:
                    self.t += [(a[j], a[k], b[k]), (a[j], b[k], b[j])]

    def fit(self, height=None, width=None):
        """Scale z to `height` and xy (uniformly) so the widest extent equals `width`; then drop the base onto z=0."""
        zs = [p.z for p in self.v]
        if height:
            s = height / (max(zs) - min(zs))
            for p in self.v:
                p.z *= s
        if width:
            ext = max(max(abs(p.x) for p in self.v) * 2, max(abs(p.y) for p in self.v) * 2)
            s = width / ext
            for p in self.v:
                p.x *= s
                p.y *= s
        lo = min(p.z for p in self.v)
        for p in self.v:
            p.z -= lo


def ring(n, r, z, phase=0.0, ex=0.0, ey=0.0):
    return [Vector((ex + r * math.cos(phase + math.tau * j / n), ey + r * math.sin(phase + math.tau * j / n), z))
            for j in range(n)]


# --- plants ---------------------------------------------------------------------------------------------------

def leaf(pl, rng, base, d, length, hw, c0, c1, droop=0.25):
    d = Vector(d).normalized()
    s = d.cross(Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-0.3, 1.0))))
    if s.length < 1e-3:
        s = Vector((1, 0, 0))
    down = Vector((0, 0, -1))
    pts = [base, base + d * length * 0.5, base + d * length + down * droop * length]
    pl.strip(pts, [0, hw, 0], s, [c0, mix(c0, c1, 0.5), c1])


def build_bush(rng):
    pl, centre = Plant(), Vector((0, 0, 0.5))
    lo, hi = col(0x1f3b22), col(0x3a5a2e)
    for _ in range(540):
        a, e = rng.uniform(0, math.tau), math.asin(rng.uniform(-0.1, 1.0))
        r = 0.2 + 0.8 * rng.random() ** 0.5
        p = Vector((0.6 * r * math.cos(e) * math.cos(a), 0.6 * r * math.cos(e) * math.sin(a), 0.55 + 0.6 * r * math.sin(e)))
        out = (p - centre).normalized() * 0.8 + Vector((0, 0, 0.4)) + Vector((rng.gauss(0, 0.3) for _ in range(3)))
        k = rng.uniform(0.85, 1.15)
        c0 = shade(mix(lo, hi, 0.1 + 0.5 * r * rng.random()), 0.7 + 0.3 * r)
        leaf(pl, rng, p, out, rng.uniform(0.15, 0.22), rng.uniform(0.045, 0.065) * k, c0, shade(mix(lo, hi, 0.5 + 0.5 * rng.random()), 1.05))
    wood = col(0x2d2a1c)
    for i in range(7):
        a = i * 0.9 + rng.random()
        tip = Vector((0.3 * math.cos(a), 0.3 * math.sin(a), rng.uniform(0.7, 1.0)))
        pl.strip([Vector((0, 0, 0)), tip * 0.5 + Vector((0, 0, 0.1)), tip], [0.014, 0.01, 0.004], (-math.sin(a), math.cos(a), 0), [wood] * 3)
    pl.fit(height=1.25, width=1.2)
    return pl


def blade(pl, rng, base, az, height, lean, curve, hw, c0, c1, segs=6):
    """Tapered curved blade: heading angle from vertical grows from `lean` by `curve` along its length."""
    u = Vector((math.cos(az), math.sin(az), 0))
    pts, p = [Vector(base)], Vector(base)
    for i in range(segs):
        t = (i + 0.5) / segs
        a = lean + curve * t * t
        p = p + (u * math.sin(a) + Vector((0, 0, math.cos(a)))) / segs
        pts.append(p.copy())
    zmax = pts[-1].z - base[2]
    pts = [Vector(base) + (q - Vector(base)) * (height / zmax) for q in pts]
    ts = [i / segs for i in range(segs + 1)]
    pl.strip(pts, [hw * (1 - t) ** 0.8 * (1 if t > 0.03 else 0.8) for t in ts[:-1]] + [0],
             (-math.sin(az), math.cos(az), 0.0), [mix(c0, c1, t ** 0.8) for t in ts])


def build_grass(rng):
    pl = Plant()
    lo, hi = col(0x1f3b22), col(0x3a5a2e)
    for i in range(26):
        a = rng.uniform(0, math.tau)
        r = 0.07 * rng.random() ** 0.6
        h = rng.choice((0.6, 0.7, 0.8, 0.9, 1.0)) * rng.uniform(0.92, 1.0) if i < 22 else rng.uniform(0.6, 0.75)
        k = rng.random()
        blade(pl, rng, (r * math.cos(a), r * math.sin(a), 0), a + rng.uniform(-0.5, 0.5), h, rng.uniform(0.03, 0.22),
              rng.uniform(0.2, 0.8), rng.uniform(0.012, 0.02), shade(lo, rng.uniform(0.8, 1.1)), shade(mix(lo, hi, 0.55 + 0.45 * k), 1.1))
    pl.fit(height=1.0)
    return pl


def frond(pl, rng, az, length, pitch0, pitch1, pairs, pin_len, pin_hw, c0, c1, rachis_hw=0.012, droop=0.35, sweep=1.0):
    """Arching rachis with opposite pinnae (2-triangle leaflets); pitch is the angle above horizontal."""
    u = Vector((math.cos(az), math.sin(az), 0))
    side = Vector((-math.sin(az), math.cos(az), 0))
    segs = 6
    pts, tans, p = [Vector((0, 0, 0))], [], Vector((0, 0, 0))
    for i in range(segs):
        t = (i + 0.5) / segs
        pitch = math.radians(pitch0 + (pitch1 - pitch0) * t ** 1.3)
        tan = u * math.cos(pitch) + Vector((0, 0, math.sin(pitch)))
        p = p + tan * length / segs
        pts.append(p.copy())
        tans.append(tan)
    ts = [i / segs for i in range(segs + 1)]
    pl.strip(pts, [rachis_hw * (1 - 0.8 * t) for t in ts[:-1]] + [0], side, [mix(c0, c1, 0.2 + 0.6 * t) for t in ts])
    for i in range(pairs):
        t = 0.22 + 0.76 * i / (pairs - 1)
        f = t * segs
        j = min(int(f), segs - 1)
        base = pts[j].lerp(pts[j + 1], f - j)
        ll = pin_len * math.sin(math.pi * (0.25 + 0.75 * (1 - t) ** 0.9)) * (0.4 + 0.6 * (1 - t * 0.6))
        for sgn in (-1, 1):
            d = (side * sgn * 1.0 + tans[j] * 0.8 * sweep + Vector((0, 0, droop))).normalized()
            q = base + d * ll
            mid = base + d * ll * 0.5 + Vector((0, 0, 0.01))
            tail = q + Vector((0, 0, -droop * 0.3 * ll)) + tans[j] * 0.0
            pl.strip([base, mid, tail], [0, pin_hw * (1 - 0.3 * t), 0], tans[j].cross(d),
                     [mix(c0, c1, 0.25 + 0.5 * t), mix(c0, c1, 0.5 + 0.4 * t), c1])


def build_fern(rng):
    pl = Plant()
    lo, hi = col(0x1f3b22), col(0x3a5a2e)
    for i in range(9):
        az = i * math.tau / 9 + rng.uniform(-0.2, 0.2)
        frond(pl, rng, az, rng.uniform(0.8, 1.05), rng.uniform(50, 68), rng.uniform(-45, -20), 12, 0.2, 0.034,
              shade(lo, rng.uniform(0.9, 1.1)), shade(hi, rng.uniform(0.95, 1.15)))
    pl.fit(height=0.9)
    return pl


def build_bracken(rng):
    pl = Plant()
    lo, hi = col(0x24402a), col(0x3a5a2e)
    for i in range(8):
        az = i * math.tau / 8 + rng.uniform(-0.2, 0.2)
        frond(pl, rng, az, rng.uniform(1.4, 1.7), rng.uniform(72, 84), rng.uniform(-12, 5), 14, 0.34, 0.045,
              shade(lo, rng.uniform(0.9, 1.1)), shade(hi, rng.uniform(0.95, 1.1)), rachis_hw=0.014, droop=0.15, sweep=0.5)
    pl.fit(height=1.2)
    return pl


def build_sapling(rng):
    pl = Plant()
    bark, lo, hi = col(0x3a2c1e), col(0x1f3b22), col(0x30562f)
    H, n = 1.5, 5
    rings = [ring(n, r, z) for z, r in ((0, 0.024), (0.3, 0.019), (0.7, 0.014), (1.1, 0.009), (1.4, 0.005))]
    rings.append([Vector((0, 0, H))])
    pl.loft(rings, [bark] * 6)
    whorls = 11
    for k in range(whorls):
        z0 = 0.22 + 1.18 * k / (whorls - 1)
        R = 0.06 + 0.5 * (1 - (z0 - 0.15) / 1.4) ** 0.9
        off = rng.random() * math.tau
        for j in range(8):
            az = off + (j + 0.5 * (k % 2)) * math.tau / 8 + rng.uniform(-0.15, 0.15)
            u, s = Vector((math.cos(az), math.sin(az), 0)), Vector((-math.sin(az), math.cos(az), 0))
            Rj = R * rng.uniform(0.85, 1.1)
            pts = [Vector((0, 0, z0)) + u * Rj * t + Vector((0, 0, -0.16 * t * t * Rj / 0.5 + 0.03 * t)) for t in (0, 0.25, 0.55, 0.8, 1.0)]
            w = 0.03 + 0.07 * Rj
            hw = [0.006, w * 0.9, w, w * 0.6, 0]
            cs = [shade(lo, 0.85), lo, mix(lo, hi, 0.5), mix(lo, hi, 0.8), hi]
            pl.strip(pts, hw, s, cs)
            pl.strip(pts, [x * 0.8 for x in hw], s * 0.5 + Vector((0, 0, 1)) * 0.85, [shade(c, 0.9) for c in cs])
    top = Vector((0, 0, H))
    pl.strip([top - Vector((0, 0, 0.18)), top - Vector((0, 0, 0.05)), top + Vector((0, 0, 0.04))], [0.025, 0.03, 0], (1, 0, 0), [lo, mix(lo, hi, 0.6), hi])
    pl.fit(height=1.5)
    return pl


def build_mushrooms(rng):
    pl = Plant()
    stem_c, gill_c, cap_c, cap_t = col(0xcfc8b4), col(0x8f8872), col(0xb8b4a2), col(0xd6d2c0)
    n = 6
    for x, y, h, R, tilt in ((0, 0, 0.15, 0.05, 0.0), (0.075, 0.015, 0.1, 0.036, 0.15), (-0.06, 0.045, 0.07, 0.03, -0.2), (0.0, -0.07, 0.05, 0.024, 0.1)):
        sr, hs = R * 0.28, h * 0.78
        hc = h - hs
        c = Vector((x, y, 0))
        t = Vector((math.sin(tilt) * hs, 0, 0))
        rings = [ring(n, sr * 1.25, 0, ex=x, ey=y), ring(n, sr, hs * 0.5, ex=x + t.x * 0.4, ey=y), ring(n, sr * 0.85, hs, ex=x + t.x, ey=y)]
        pl.loft(rings, [shade(stem_c, 0.75), stem_c, stem_c])
        cx = x + t.x
        cap = [ring(n, sr * 0.9, hs, ex=cx, ey=y), ring(n, R, hs + 0.002, ex=cx, ey=y), ring(n, R * 0.93, hs + hc * 0.4, ex=cx, ey=y),
               ring(n, R * 0.6, hs + hc * 0.85, ex=cx, ey=y), [Vector((cx, y, hs + hc))]]
        pl.loft(cap, [gill_c, shade(gill_c, 1.1), cap_c, mix(cap_c, cap_t, 0.7), cap_t])
    pl.fit()
    return pl


def build_moss(rng):
    pl = Plant()
    lo, hi = col(0x1f3b22), col(0x3a5a2e)
    n = 12
    phase = [rng.random() for _ in range(n)]

    def dome(cx, cy, R, H, rings_def, cl):
        rs = []
        for r, z in rings_def:
            pts = []
            for j in range(n if R > 0.1 else 8):
                a = math.tau * j / (n if R > 0.1 else 8)
                w = 1 + 0.12 * math.sin(3 * a + phase[0] * 6) + 0.08 * rng.uniform(-1, 1)
                pts.append(Vector((cx + R * r * w * math.cos(a), cy + R * r * w * math.sin(a), H * z * (1 + 0.1 * rng.uniform(-1, 1)))))
            rs.append(pts)
        rs.append([Vector((cx, cy, H))])
        pl.loft(rs, [shade(cl[0], 0.7), cl[0], mix(*cl[:2], 0.5), cl[1], cl[2]][:len(rs)])
    dome(0, 0, 0.2, 0.12, [(1.0, 0.0), (0.97, 0.3), (0.82, 0.62), (0.5, 0.9)], (lo, mix(lo, hi, 0.6), hi))
    for cx, cy, R, H in ((0.1, 0.05, 0.07, 0.1), (-0.08, 0.09, 0.06, 0.09), (-0.04, -0.12, 0.07, 0.08), (0.11, -0.08, 0.05, 0.075)):
        dome(cx, cy, R, H, [(1.0, 0.0), (0.85, 0.5)], (lo, hi, shade(hi, 1.1)))
    pl.fit(height=0.12, width=0.4)
    return pl


ASSETS = [  # stem, builder, seed, max tris, expected (height lo..hi, width lo..hi)
    ("plant_bush", build_bush, 11, 1200, (1.0, 1.4), (1.0, 1.4)),
    ("plant_fern", build_fern, 12, 600, (0.8, 1.0), (0.7, 1.9)),
    ("plant_grass", build_grass, 13, 400, (0.6, 1.0), (0.1, 1.0)),
    ("plant_bracken", build_bracken, 14, 700, (1.1, 1.3), (0.8, 2.6)),
    ("plant_sapling", build_sapling, 15, 1500, (1.4, 1.6), (0.5, 1.3)),
    ("plant_mushrooms", build_mushrooms, 16, 300, (0.08, 0.16), (0.05, 0.25)),
    ("plant_moss", build_moss, 17, 300, (0.1, 0.14), (0.35, 0.45)),
]


def make_object(name, pl, dx=0.0):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(p.x + dx, p.y, p.z) for p in pl.v], [], pl.t)
    me.validate()
    assert len(me.polygons) == len(pl.t), f"{name}: validate() dropped faces"
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    layer = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    flat = []
    for c in pl.c:
        flat += [*c, 1.0]
    layer.data.foreach_set("color", flat)
    me.color_attributes.active_color = layer
    me.color_attributes.render_color_index = 0
    m = pack.material("Foliage", (1.0, 1.0, 1.0), 0.9)
    m.use_backface_culling = False
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    return ob


def main():
    pack.reset()
    built, failed = [], []
    for stem, fn, seed, budget, hr, wr in ASSETS:
        if ONLY and stem not in ONLY:
            continue
        glb = os.path.join(pack.ROOT, "public", "models", stem + ".glb")
        try:
            if os.path.exists(glb) and not FORCE:
                raise FileExistsError("refusing to overwrite (pass -- --force): " + glb)
            pl = fn(random.Random(seed))
            tris = len(pl.t)
            lo = Vector((min(p.x for p in pl.v), min(p.y for p in pl.v), min(p.z for p in pl.v)))
            hi = Vector((max(p.x for p in pl.v), max(p.y for p in pl.v), max(p.z for p in pl.v)))
            w = max(hi.x - lo.x, hi.y - lo.y)
            assert tris <= budget, f"{tris} tris > budget {budget}"
            assert abs(lo.z) < 1e-6 and hr[0] <= hi.z <= hr[1] and wr[0] <= w <= wr[1], f"size out of range: h={hi.z:.3f} w={w:.3f}"
            assert min(min(c) for c in pl.c) >= 0.01, "pure black vertex colour"
            pack.reset()
            make_object(stem, pl)
            os.makedirs(os.path.dirname(glb), exist_ok=True)
            bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_apply=True, export_yup=True, **pack.EXPORT_OPTS)
            built.append((stem, pl, tris, lo, hi))
        except Exception as e:
            traceback.print_exc()
            failed.append((stem, f"{type(e).__name__}: {e}"))
    pack.reset()
    x = 0.0
    for stem, pl, *_ in built:
        ob = make_object(stem, pl, x)
        x += 2.2
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    print("\n=== FOREST UNDERSTORY REPORT ===")
    for stem, _, tris, lo, hi in built:
        print(f"OK   {stem}: tris={tris} bbox=({lo.x:.2f},{lo.y:.2f},{lo.z:.2f})..({hi.x:.2f},{hi.y:.2f},{hi.z:.2f})")
    for stem, err in failed:
        print(f"FAIL {stem}: {err}")
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
