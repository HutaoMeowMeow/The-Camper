"""Forest-floor deadwood kit for the night-forest horror game: logs, stumps, roots, branch piles, boulders.

Run headless from the project root:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets/models/blender/generate_forest_deadwood.py -- --force

Writes assets/models/blender/kit_forest_floor.blend and public/models/kit_forest_floor.glb.
One mesh object per piece (Log_A, Log_B, Stump_A, Stump_B, Roots_A, BranchPile_A/B, Rock_A..D) laid out in a row
along Blender Y. Each object's origin is at its footprint centre on the ground (lowest point z=0, glTF y=0); logs run
along local X. One white material 'Wood'; colour lives in the vertex colours (COLOR_0), weathered via bl_common.weather.
The script re-parses the exported GLB and asserts names, triangle budgets, bounds and base height.
"""
import json
import math
import os
import random
import struct
import sys

import bmesh
import bpy
from mathutils import Vector, noise

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_common as bc  # noqa: E402

pack = bc.pack
STEM = "kit_forest_floor"
BLEND = os.path.join(pack.HERE, STEM + ".blend")
GLB = os.path.join(pack.ROOT, "public", "models", STEM + ".glb")

# Linear colours, a bit bright: weather() multiplies AO and dirt in. Readable in blue moonlight, nothing near black.
BARK = Vector((0.19, 0.14, 0.10))
LICHEN = Vector((0.24, 0.24, 0.21))
CUT = Vector((0.50, 0.38, 0.24))
MOSS = Vector((0.10, 0.21, 0.06))
STONE = Vector((0.27, 0.28, 0.30))
TWIG = Vector((0.24, 0.19, 0.13))


def smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def n3(p, seed, f=1.0):
    return noise.noise(Vector((p[0] * f + seed * 7.1, p[1] * f + seed * 3.3, p[2] * f + seed * 1.9)))


class B:
    """bmesh builder; every vertex carries a 'cut' weight (1 = freshly broken/sawn wood) used for colouring."""

    def __init__(s):
        s.bm = bmesh.new()
        s.cut = s.bm.verts.layers.float.new("cut")

    def v(s, p, cut=0.0):
        x = s.bm.verts.new(p)
        x[s.cut] = cut
        return x

    def ring(s, pts, cut=0.0):
        return [s.v(p, cut) for p in pts]

    def bridge(s, a, b):  # a -> b runs along the ring axis: outward normals when the ring is CCW about it
        n = len(a)
        for j in range(n):
            s.bm.faces.new((a[j], a[(j + 1) % n], b[(j + 1) % n], b[j]))

    def cap(s, ring, centre, end=True):  # fan on copies of the ring so the cut colour stays sharp
        r = [s.v(x.co, 1.0) for x in ring]
        c = s.v(centre, 1.0)
        n = len(r)
        for j in range(n):
            s.bm.faces.new((r[j], r[(j + 1) % n], c) if end else (r[(j + 1) % n], r[j], c))

    def tube(s, pts, rads, n=6, cap_end=True, cap_start=False, jag=0.0, rnd=None, phase=0.0):
        pts = [Vector(p) for p in pts]
        rings = []
        for i, p in enumerate(pts):
            t = (pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]).normalized()
            ref = Vector((1, 0, 0)) if abs(t.z) > 0.9 else Vector((0, 0, 1))
            n1 = t.cross(ref).normalized()
            n2 = t.cross(n1)
            last = i == len(pts) - 1
            cut = 1.0 if last and cap_end else 0.0
            ps = []
            for j in range(n):
                th = 2 * math.pi * j / n + phase
                rr = rads[i] * (1 + (0.18 * rnd.uniform(-1, 1) if (last and rnd) else 0))
                q = p + (n1 * math.cos(th) + n2 * math.sin(th)) * rr
                if last and jag and j % 2:
                    q += t * jag * rnd.uniform(0.3, 1.0)
                ps.append(q)
            rings.append(s.ring(ps, cut))
        for a, b in zip(rings, rings[1:]):
            s.bridge(a, b)
        if cap_end:
            t = (pts[-1] - pts[-2]).normalized()
            s.cap(rings[-1], pts[-1] + t * (jag * 0.3 if jag else 0.0) - t * 0.0)
        if cap_start:
            t = (pts[1] - pts[0]).normalized()
            s.cap(rings[0], pts[0], end=False)
        return rings

    def finish(s, flat=False, fit=None, clamp_floor=False):
        bm = s.bm
        if clamp_floor:
            for v in bm.verts:
                v.co.z = max(v.co.z, 0.0)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
        zs = [v.co.z for v in bm.verts]
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        cx, cy, z0 = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, min(zs)
        for v in bm.verts:
            v.co -= Vector((cx, cy, z0))
        return s


def make_object(name, b, loc, flat, mat):
    me = bpy.data.meshes.new(name)
    cut = [v[b.cut] for v in b.bm.verts]
    b.bm.to_mesh(me)
    b.bm.free()
    for a in [a.name for a in me.attributes if a.name == "cut"]:
        me.attributes.remove(me.attributes[a])
    me.materials.append(mat)
    if flat:
        me.shade_flat()
    else:
        me.shade_smooth()
        me.set_sharp_from_angle(angle=math.radians(42))
    me.update()
    ob = bpy.data.objects.new(name, me)
    ob.location = loc
    bpy.context.scene.collection.objects.link(ob)
    ob["cut"] = cut  # consumed by colourise(), removed before export
    return ob


# --- pieces ---------------------------------------------------------------------------------------------------

def log(L, r, seed, stubs):
    rnd = random.Random(seed)
    b = B()
    N = 10

    def cy(x):
        return 0.03 * math.sin(x * 1.3 + seed)

    def pt(x, j, rad, dx=0.0):
        th = 2 * math.pi * j / N + 0.12 * math.sin(j * 2.3 + seed)
        return Vector((x + dx, rad * math.cos(th) + cy(x), rad * math.sin(th)))

    def rho(x, j):  # bark ridges alternate ring-wise, noise varies along the length
        return r * (1 + 0.05 * (j % 2) + 0.03 * noise.noise(Vector((x * 1.5 + seed, j * 0.9, seed))) + 0.04 * x / L)

    nb = int(L * 3.2)
    x0, x1 = -L / 2 + 0.3, L / 2 - 0.3
    rings = []
    spikes = [rnd.choice((0.1, 0.3, 0.55, 0.8, 1.0)) for _ in range(N)]
    spikes[rnd.randrange(N)] = 1.0
    rings.append(b.ring([pt(-L / 2 + 0.22 * (1 - spikes[j]) , j, rho(x0, j) * (0.92 - 0.1 * spikes[j])) for j in range(N)], 1.0))
    for i in range(nb):
        x = x0 + (x1 - x0) * i / (nb - 1)
        rings.append(b.ring([pt(x, j, rho(x, j)) for j in range(N)], 0.0))
    rings.append(b.ring([pt(L / 2, j, rho(L / 2, j) * 0.97, -0.04 * rnd.random()) for j in range(N)], 0.5))
    for a, c in zip(rings, rings[1:]):
        b.bridge(a, c)
    b.cap(rings[0], Vector((-L / 2 + 0.12, 0, 0)), end=False)  # splintered end
    rim = b.ring([pt(L / 2 - 0.03, j, r * 0.58) for j in range(N)], 1.0)  # hollowed end
    deep = b.ring([pt(L / 2 - 0.34 + 0.05 * rnd.random(), j, r * 0.5) for j in range(N)], 1.0)
    b.bridge(rings[-1], rim)
    b.bridge(rim, deep)
    b.cap(deep, Vector((L / 2 - 0.42, 0, 0)))
    for fx, phi, ln in stubs:  # snapped branch stubs, aimed up and out
        x = fx * L / 2
        phi = math.radians(phi)
        d = Vector((0.25 * (1 if fx > 0 else -1), math.cos(phi), math.sin(phi))).normalized()
        c = Vector((x, cy(x), 0))
        b.tube([c + d * r * 0.5, c + d * (r * 0.85), c + d * (r * 0.8 + ln)], [0.05, 0.043, 0.03], 6, True, False, 0.03, rnd)
    return b


def stump(r, h, seed, jagged):
    rnd = random.Random(seed)
    b = B()
    N = 16
    top_base = h - 0.18 if jagged else h
    zs = [0.0, 0.05, 0.14, 0.28, 0.42]
    zs = [z for z in zs if z < top_base - 0.05] + [top_base - 0.05]

    def pt(z, j, scale=1.0, dz=0.0):
        th = 2 * math.pi * j / N
        flare = max(0.0, 1 - z / 0.32) ** 1.5
        lobe = 0.5 + 0.5 * math.sin(5 * th + seed * 2)
        rad = r * scale * (1 + 0.33 * flare * (0.35 + 0.65 * lobe)) * (1 + 0.025 * (j % 2) + 0.03 * noise.noise(Vector((th, z * 3, seed))))
        return Vector((rad * math.cos(th), rad * math.sin(th), z + dz))

    rings = [b.ring([pt(z, j) for j in range(N)]) for z in zs]
    if jagged:
        spike = [rnd.choice((0.0, 0.25, 0.6, 1.0)) for _ in range(N)]
        spike[rnd.randrange(N)] = 1.0
        top = b.ring([pt(top_base, j, 0.78 + 0.12 * rnd.random(), 0.18 * spike[j]) for j in range(N)], 1.0)
        centre = Vector((0, 0, top_base - 0.03))
    else:
        top = b.ring([pt(h, j, 0.93, 0.015 * math.cos(2 * math.pi * j / N)) for j in range(N)], 1.0)
        centre = Vector((0, 0, h + 0.012))
    rings.append(top)
    for a, c in zip(rings, rings[1:]):
        b.bridge(a, c)
    b.cap(top, centre)
    return b


def roots(seed):
    rnd = random.Random(seed)
    b = B()
    N = 10
    # short trunk stub the roots come out of
    def tr(z, rad, jag=0.0):
        return b.ring([Vector((rad * math.cos(2 * math.pi * j / N), rad * math.sin(2 * math.pi * j / N),
                               z + jag * rnd.random() * (j % 2))) for j in range(N)], 1.0 if jag else 0.0)
    rings = [tr(0.0, 0.2), tr(0.14, 0.17), tr(0.3, 0.13, 0.06)]
    for a, c in zip(rings, rings[1:]):
        b.bridge(a, c)
    b.cap(rings[-1], Vector((0, 0, 0.3)))
    nroot = 5
    for i in range(nroot):
        a = i * 2 * math.pi / nroot + rnd.uniform(-0.25, 0.25)
        d = Vector((math.cos(a), math.sin(a), 0))
        side = Vector((-d.y, d.x, 0))
        reach = 0.52 + rnd.uniform(-0.05, 0.03)
        w = rnd.uniform(-1, 1)
        pts, rads = [], []
        for k in range(8):
            t = k / 7
            p = d * (0.08 + reach * t) + side * 0.05 * w * math.sin(t * 3.0)
            p.z = 0.03 + 0.27 * (1 - t) ** 1.3 + 0.13 * math.sin(math.pi * t)
            pts.append(p)
            rads.append(0.095 * (1 - t) + 0.028)
        b.tube(pts, rads, 6, True, False)
    return b


def branch_pile(seed, n):
    rnd = random.Random(seed)
    b = B()
    for i in range(n):
        layer = i % 4
        a = rnd.uniform(0, 2 * math.pi)
        d = Vector((math.cos(a), math.sin(a), 0))
        L = rnd.uniform(0.75, 1.1)
        tilt = rnd.uniform(0.05, 0.5)
        start = Vector((rnd.uniform(-0.25, 0.25), rnd.uniform(-0.25, 0.25), 0.03 + layer * 0.05)) - d * L * 0.5
        side = Vector((-d.y, d.x, 0))
        bend = rnd.uniform(-0.08, 0.08)
        pts = []
        for k in range(5):
            t = k / 4
            p = start + d * (L * t) + side * bend * math.sin(math.pi * t)
            p.z += tilt * L * t - 0.25 * tilt * L * t * t * 1.4 + 0.03 * math.sin(math.pi * t)
            pts.append(p)
        r0 = rnd.uniform(0.016, 0.026)
        b.tube(pts, [r0 * (1 - 0.65 * k / 4) for k in range(5)], 5, True, False, 0.02, rnd, rnd.uniform(0, 6))
    return b


def rock(w, seed):
    rnd = random.Random(seed)
    b = B()
    bmesh.ops.create_icosphere(b.bm, subdivisions=3, radius=1.0)
    sy, sz = rnd.uniform(0.75, 0.9), rnd.uniform(0.8, 0.95)
    planes = []
    for _ in range(4):
        n = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(-0.2, 0.7))).normalized()
        planes.append((n, rnd.uniform(0.62, 0.78)))
    planes.append((Vector((rnd.uniform(-0.15, 0.15), rnd.uniform(-0.15, 0.15), 1.0)).normalized(), 0.8 * sz))  # tilted bedding top
    for v in b.bm.verts:
        p = v.co.copy()
        disp = 1 + 0.26 * n3(p, seed, 1.5) + 0.07 * n3(p, seed + 5, 4.0)
        q = Vector((p.x * disp, p.y * sy * disp, p.z * sz * disp))
        for n, lim in planes:
            s = q.dot(n)
            if s > lim:
                q -= n * (s - lim)
        q.z = max(q.z, -0.42 * sz)  # flat bedding plane underneath
        v.co = q
    xs = [v.co.x for v in b.bm.verts]
    ys = [v.co.y for v in b.bm.verts]
    s = w / max(max(xs) - min(xs), max(ys) - min(ys))
    for v in b.bm.verts:
        v.co *= s
    return b


# --- colours --------------------------------------------------------------------------------------------------

def colourise(ob, kind, seed):
    me = ob.data
    cut = list(ob["cut"])
    del ob["cut"]
    layer = me.color_attributes["Weather"]
    for i, v in enumerate(me.vertices):
        p = ob.matrix_world @ v.co
        n = v.normal
        m = noise.fractal(p * 3.1 + Vector((seed * 5.3, seed * 2.1, 0)), 0.5, 2.0, 3)
        base = BARK.lerp(LICHEN, smooth(m * 2 + 0.4) * 0.5)
        if kind == "rock":
            base = STONE * (1 + 0.25 * m)
            mf = 0.85 * smooth((n.z - 0.4) / 0.4) * smooth(0.55 + 1.6 * m)
        elif kind == "twig":
            base = TWIG.lerp(LICHEN, smooth(m + 0.5) * 0.35)
            mf = 0.25 * smooth((n.z - 0.5) / 0.4) * smooth(0.5 + m * 2)
        elif kind == "roots":
            base = BARK * 0.92
            mf = 0.5 * smooth((n.z - 0.3) / 0.5) * smooth(0.55 + m * 2) + 0.2 * smooth(1 - v.co.z / 0.3)
        elif kind == "stump":
            mf = 0.7 * smooth((n.z - 0.2) / 0.5) * smooth(0.5 + m * 2) * smooth(1.2 - v.co.z / 0.5)
        else:  # log: moss-coloured top
            mf = 0.9 * smooth((n.z - 0.3) / 0.45) * smooth(0.6 + m * 2.2)
        col = base.lerp(MOSS, max(0.0, min(1.0, mf)))
        if cut[i] > 0:
            col = col.lerp(CUT * (1 + 0.3 * m), cut[i] * (0.4 if kind == "twig" else 1.0))
        c = layer.data[i].color
        layer.data[i].color = (min(1.0, c[0] * col.x), min(1.0, c[1] * col.y), min(1.0, c[2] * col.z), 1.0)


# --- verification ---------------------------------------------------------------------------------------------

LIMITS = {  # name: (max tris, max dx, max dy, max dz) in glTF axes (x, y up, z); logs/stumps from the stated colliders
    "Log_A": (900, 3.55, 0.62, 0.62), "Log_B": (900, 5.05, 0.62, 0.62),
    "Stump_A": (900, 0.92, 0.8, 0.92), "Stump_B": (900, 0.92, 0.8, 0.92),
    "Roots_A": (900, 1.3, 0.8, 1.3),
    "BranchPile_A": (900, 1.25, 0.36, 1.25), "BranchPile_B": (900, 1.25, 0.36, 1.25),
    "Rock_A": (500, 0.52, 0.9, 0.52), "Rock_B": (500, 0.82, 1.2, 0.82), "Rock_C": (500, 1.22, 1.8, 1.22),
    "Rock_D": (500, 2.02, 3.0, 2.02),
}


def parse_glb(path):
    data = open(path, "rb").read()
    ln = struct.unpack_from("<I", data, 12)[0]
    j = json.loads(data[20:20 + ln])
    out = {}
    for node in j["nodes"]:
        if "mesh" not in node:
            continue
        prim = j["meshes"][node["mesh"]]["primitives"]
        assert len(prim) == 1, f"{node['name']}: {len(prim)} primitives (want 1)"
        pr = prim[0]
        assert "COLOR_0" in pr["attributes"], f"{node['name']}: no COLOR_0"
        acc = j["accessors"][pr["attributes"]["POSITION"]]
        loc = node.get("translation", [0, 0, 0])
        lo = [acc["min"][i] + loc[i] for i in range(3)]
        hi = [acc["max"][i] + loc[i] for i in range(3)]
        out[node["name"]] = (j["accessors"][pr["indices"]]["count"] // 3, lo, hi, j["materials"][pr["material"]]["name"])
    return out


def verify():
    got = parse_glb(GLB)
    assert set(got) == set(LIMITS), f"pieces {sorted(got)} != {sorted(LIMITS)}"
    total = 0
    print("\n=== KIT FOREST FLOOR MANIFEST ===")
    for name, (tris, lo, hi, mat) in got.items():
        mt, mx, my, mz = LIMITS[name]
        d = [hi[i] - lo[i] for i in range(3)]
        assert mat == "Wood", f"{name}: material {mat}"
        assert tris <= mt, f"{name}: {tris} tris > {mt}"
        assert max(d[0] - mx, d[1] - my, d[2] - mz) <= 1e-4, f"{name}: size {d} over {(mx, my, mz)}"
        assert abs(lo[1]) < 1e-4, f"{name}: base y {lo[1]}"
        total += tris
        print(f"{name:13s} tris={tris:4d} size(x,y,z)={d[0]:.2f}x{d[1]:.2f}x{d[2]:.2f} base_y={lo[1]:.4f}")
    assert total <= 9000, f"total tris {total}"
    print(f"TOTAL tris={total}  glb={os.path.getsize(GLB)}B")


def main():
    if not pack.FORCE and (os.path.exists(BLEND) or os.path.exists(GLB)):
        raise FileExistsError("refusing to overwrite (pass -- --force)")
    pack.reset()
    mat = pack.material("Wood", (1.0, 1.0, 1.0), 0.95)
    pieces = [  # name, builder, flat, kind, y-clearance half-width
        ("Log_A", log(3.5, 0.205, 1.0, ((-0.35, 60, 0.1), (0.55, 115, 0.09))), False, "log", 0.3),
        ("Log_B", log(5.0, 0.235, 4.0, ((-0.6, 75, 0.1), (0.1, 40, 0.1), (0.7, 125, 0.09))), False, "log", 0.3),
        ("Stump_A", stump(0.30, 0.5, 2.0, False), False, "stump", 0.45),
        ("Stump_B", stump(0.32, 0.8, 5.0, True), False, "stump", 0.45),
        ("Roots_A", roots(3.0), False, "roots", 0.65),
        ("BranchPile_A", branch_pile(7.0, 9), False, "twig", 0.6),
        ("BranchPile_B", branch_pile(11.0, 12), False, "twig", 0.6),
        ("Rock_A", rock(0.5, 1.0), True, "rock", 0.25),
        ("Rock_B", rock(0.8, 2.0), True, "rock", 0.4),
        ("Rock_C", rock(1.2, 3.0), True, "rock", 0.6),
        ("Rock_D", rock(2.0, 4.0), True, "rock", 1.0),
    ]
    objs, y = [], 0.0
    for name, b, flat, kind, half in pieces:
        b.finish(clamp_floor=(kind == "roots"))
        if kind == "twig":  # fit the heap inside ~1.2 x 0.35 m
            vs = b.bm.verts
            ex = max(max(v.co.x for v in vs), max(v.co.y for v in vs))
            sx = min(1.0, 1.2 / (2 * ex)) if ex else 1.0
            hz = max(v.co.z for v in vs)
            sz = min(1.0, 0.35 / hz)
            for v in vs:
                v.co = Vector((v.co.x * sx, v.co.y * sx, v.co.z * sz))
        y += half + (0.0 if not objs else 0.8)
        objs.append((make_object(name, b, (0.0, y, 0.0), flat, mat), kind))
        y += half
    bpy.context.view_layer.update()
    bc.weather([o for o, _ in objs], ao=0.5, ao_dist=0.3, dirt=0.35, dirt_h=0.15, wear=0.2, mottle=0.15, moss=0.0, seed=6.0)
    for i, (o, kind) in enumerate(objs):
        colourise(o, kind, i + 1.0)
    os.makedirs(os.path.dirname(GLB), exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    bpy.ops.export_scene.gltf(filepath=GLB, export_format="GLB", export_apply=True, export_yup=True, **pack.EXPORT_OPTS)
    verify()


if __name__ == "__main__":
    main()
