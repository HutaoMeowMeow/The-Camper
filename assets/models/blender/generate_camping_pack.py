"""Camping equipment pack for the forest horror game: eight stylized low-poly props, one file each.

Run headless from the project root:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets/models/blender/generate_camping_pack.py [-- --force] [--only=a,b]

For every asset this writes assets/models/blender/<asset>.blend and public/models/<asset>.glb, refusing to
overwrite either unless --force is passed, then re-imports the GLB and checks it. A failing asset is
reported and the batch carries on; the exit code is 1 if any asset failed.

Conventions (match src/world/models.js and camping_tent.glb): metres, origin at the centre of the
footprint on the ground, front facing glTF +Z (Blender -Y). Geometry is built in world space, so every
object transform is identity. No UVs: every material is a flat PBR colour.
"""
import math
import os
import sys
import traceback
from contextlib import contextmanager

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FORCE = "--force" in ARGS
ONLY = next((a.split("=", 1)[1].split(",") for a in ARGS if a.startswith("--only=")), None)
TAU = math.tau
EXPORT_OPTS = {}  # extra glTF exporter options (bl_common sets export_vertex_color)
SMOOTH = math.radians(48)  # edges sharper than this get split normals; 6+-sided tubes stay smooth


# --- small geometry helpers ---------------------------------------------------------------------------

def rot(axis, deg):
    return Matrix.Rotation(math.radians(deg), 4, axis)


def move(x, y, z):
    return Matrix.Translation((x, y, z))


def rrect(w, h, r, seg=3):
    """Rounded rectangle centred on the origin, as 2D points."""
    r = max(0.0005, min(r, w / 2 - 1e-4, h / 2 - 1e-4))
    pts = []
    for qx, qy, a0 in ((1, 1, 0), (-1, 1, 90), (-1, -1, 180), (1, -1, 270)):
        for j in range(seg + 1):
            a = math.radians(a0 + 90 * j / seg)
            pts.append((qx * (w / 2 - r) + r * math.cos(a), qy * (h / 2 - r) + r * math.sin(a)))
    return pts


def circle(r, n, phase=0.0):
    return [(r * math.cos(phase + k * TAU / n), r * math.sin(phase + k * TAU / n)) for k in range(n)]


def rect(u0, u1, w):
    """Strap cross-section: u0..u1 along the sweep normal, width w across it."""
    return [(u0, -w / 2), (u1, -w / 2), (u1, w / 2), (u0, w / 2)]


class MeshBuilder:
    """Collects closed surfaces for one mesh object. Points go through the current `at()` transform."""

    def __init__(self):
        self.verts, self.faces, self.mats = [], [], []
        self.xf = Matrix.Identity(4)

    @contextmanager
    def at(self, matrix):
        old = self.xf
        self.xf = old @ matrix
        try:
            yield
        finally:
            self.xf = old

    def loft(self, rings, mat, mats=None, cap_mat=None, wrap=False, caps=True):
        """Skin consecutive rings (closed loops of equal length; a one-point ring is a pole).

        `wrap` joins the last ring back to the first (a torus). Faces are wound consistently from the grid
        and the whole surface is flipped once if its signed volume comes out negative, so normals face out.
        `mats(i, c)` picks the material of the face between rings i, i+1 starting at column c.
        """
        rings = [[Vector(p) for p in r] for r in rings]
        n = max(len(r) for r in rings)
        ids = []
        for r in rings:
            ids.append(list(range(len(self.verts), len(self.verts) + len(r))))
            self.verts.extend(self.xf @ p for p in r)
        out = []  # (local points, vertex ids, material)
        for i in range(len(rings) if wrap else len(rings) - 1):
            j = (i + 1) % len(rings)
            for c in range(n):
                corners = []
                for r, k in ((i, c), (i, (c + 1) % n), (j, (c + 1) % n), (j, c)):
                    k = 0 if len(rings[r]) == 1 else k
                    if not corners or corners[-1][1] != ids[r][k]:
                        corners.append((rings[r][k], ids[r][k]))
                if len(corners) > 1 and corners[0][1] == corners[-1][1]:
                    corners.pop()
                if len(corners) >= 3:
                    out.append(([p for p, _ in corners], [q for _, q in corners], mats(i, c) if mats else mat))
        if not wrap and caps:
            for e, reverse in ((0, True), (len(rings) - 1, False)):
                if len(rings[e]) > 2:
                    pts, q = (rings[e][::-1], ids[e][::-1]) if reverse else (rings[e], ids[e])
                    out.append((pts, q, cap_mat if cap_mat is not None else mat))
        assert wrap or all(caps or len(rings[e]) == 1 for e in (0, -1)), "loft would be open"
        volume = sum(p[0].dot(p[k].cross(p[k + 1])) for p, _, _ in out for k in range(1, len(p) - 1))
        flip = (volume < 0) != (self.xf.to_3x3().determinant() < 0)
        for _, q, m in out:
            self.faces.append(tuple(q[::-1]) if flip else tuple(q))
            self.mats.append(m)

    def lathe(self, a, b, profile, sides, mat, mats=None, cap_mat=None, wobble=None, wrap=False, phase=0.0):
        """Revolve (distance from a along a->b, radius) points around the a->b axis; radius 0 is a pole."""
        a, d = Vector(a), (Vector(b) - Vector(a)).normalized()
        s = d.cross(Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))).normalized()
        t = d.cross(s)
        rings = []
        for i, (z, r) in enumerate(profile):
            c = a + d * z
            if r <= 1e-9:
                rings.append([c])
                continue
            rings.append([c + (s * math.cos(phase + k * TAU / sides) + t * math.sin(phase + k * TAU / sides))
                          * r * (wobble(i, k) if wobble else 1.0) for k in range(sides)])
        self.loft(rings, mat, mats=mats, cap_mat=cap_mat, wrap=wrap)

    def tube(self, a, b, r, sides, mat, r2=None):
        length = (Vector(b) - Vector(a)).length
        self.lathe(a, b, [(0, r), (length, r if r2 is None else r2)], sides, mat)

    def sweep(self, points, profile, mat, up=(0, 0, 1), closed=False, transport=True, cap_mat=None):
        """Extrude a 2D profile [(u, w)] along a polyline: u runs along the frame normal (seeded from `up`),
        w along the binormal. With transport=False the normal follows `up` (a vector or f(i)) at every point."""
        P = [Vector(p) for p in points]
        n = len(P)
        rings, N = [], None
        for i in range(n):
            if closed:
                T = (P[(i + 1) % n] - P[i - 1]).normalized()
            else:
                T = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized()
            ref = Vector(up(i) if callable(up) else up) if (N is None or not transport) else N
            N = ref - T * ref.dot(T)
            N = N.normalized() if N.length > 1e-6 else T.orthogonal().normalized()
            B = T.cross(N)
            rings.append([P[i] + N * u + B * w for u, w in profile])
        self.loft(rings, mat, wrap=closed, cap_mat=cap_mat)

    def rbox(self, w, d, h, r, bevel, mat, z0=0.0, top=1.0, mats=None, seg=3):
        """Rounded, bevelled box standing on z0 (local frame); `top` scales the upper outline."""
        def ring(ww, dd, rr, z):
            return [(x, y, z) for x, y in rrect(ww, dd, rr, seg)]
        b = bevel
        self.loft([ring(w - 2 * b, d - 2 * b, r - b, z0), ring(w, d, r, z0 + b),
                   ring(w * top, d * top, r, z0 + h - b), ring(w * top - 2 * b, d * top - 2 * b, r - b, z0 + h)],
                  mat, mats=mats)

    def box(self, a, b, up, width, thick, mat, below=0.0):
        """Flat strip from a to b, `thick` above and `below` beneath a surface whose normal is `up`."""
        a, b, up = Vector(a), Vector(b), Vector(up)
        d = (b - a).normalized()
        n = (up - d * up.dot(d)).normalized()
        s = d.cross(n)
        self.loft([[p + s * x + n * y for x, y in ((-width / 2, -below), (width / 2, -below), (width / 2, thick),
                                                   (-width / 2, thick))] for p in (a, b)], mat)

    def sheet(self, grid, thick, up, mat):
        """Fabric panel of real thickness over a grid of points (rows x cols); `up` picks the top side."""
        G = [[Vector(p) for p in row] for row in grid]
        R, C, up = len(G), len(G[0]), Vector(up)

        def normal(i, j):
            nn = (G[i][min(j + 1, C - 1)] - G[i][max(j - 1, 0)]).cross(G[min(i + 1, R - 1)][j] - G[max(i - 1, 0)][j])
            nn.normalize()
            return nn if nn.dot(up) >= 0 else -nn
        rings = []
        for i in range(R):
            top = [G[i][j] + normal(i, j) * thick / 2 for j in range(C)]
            bottom = [G[i][j] - normal(i, j) * thick / 2 for j in range(C)]
            rings.append(top + bottom[::-1])
        self.loft(rings, mat)

    def build(self, name, parent, collection, smooth_angle=SMOOTH):
        slots = list(dict.fromkeys(self.mats))
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        mesh.validate()
        assert len(mesh.polygons) == len(self.faces), f"{name}: validate() dropped faces"
        for m in slots:
            mesh.materials.append(m)
        mesh.polygons.foreach_set("material_index", [slots.index(m) for m in self.mats])
        mesh.polygons.foreach_set("use_smooth", [True] * len(self.faces))
        if hasattr(mesh, "set_sharp_from_angle"):
            mesh.set_sharp_from_angle(angle=smooth_angle)
        mesh.update()
        ob = bpy.data.objects.new(name, mesh)
        collection.objects.link(ob)
        ob.parent = parent
        return ob


def material(name, rgb, roughness, metallic=0.0, alpha=1.0, emit=None, strength=1.0):
    """Principled BSDF with plain values only, so it exports cleanly as glTF PBR."""
    m = bpy.data.materials.new(name)
    if m.node_tree is None:  # Blender < 5 needs nodes switched on explicitly
        m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if alpha < 1:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1.0)
        bsdf.inputs["Emission Strength"].default_value = strength
    m.diffuse_color = (*rgb, alpha)
    m.use_backface_culling = True  # exported single-sided: every part is a closed solid
    return m


class Kit:
    """One asset: its collection, root empty, prefixed materials and mesh objects."""

    def __init__(self, root_name, prefix):
        self.prefix = prefix
        self.coll = bpy.data.collections.new(root_name)
        bpy.context.scene.collection.children.link(self.coll)
        self.root = bpy.data.objects.new(root_name, None)
        self.root.empty_display_size = 0.3
        self.coll.objects.link(self.root)

    def mat(self, part, rgb, roughness, metallic=0.0, **kw):
        return material(f"{self.prefix}_{part}", rgb, roughness, metallic, **kw)

    def add(self, part, builder, smooth_angle=SMOOTH):
        return builder.build(f"{self.prefix}_{part}", self.root, self.coll, smooth_angle)

    def meshes(self):
        return [o for o in self.coll.objects if o.type == "MESH"]


# Shared palette, in linear RGB, tuned like the tent for low moonlight: darks stay readable, light
# colours stay below ~0.5 so a flashlight does not blow them out, metals are only half metallic because
# the game has no environment map.
ROPE = (0.42, 0.37, 0.27)
BLACK = (0.012, 0.012, 0.013)
STEEL = (0.3, 0.3, 0.31)


# --- 1. backpack --------------------------------------------------------------------------------------

def build_backpack(k):
    fabric = k.mat("Fabric", (0.045, 0.085, 0.06), 0.85)
    accent = k.mat("Accent", (0.028, 0.028, 0.03), 0.9)
    webbing = k.mat("Webbing", BLACK, 0.75)
    padding = k.mat("Padding", (0.035, 0.037, 0.04), 0.95)
    foam = k.mat("FoamPad", (0.32, 0.2, 0.04), 0.9)
    metal = k.mat("Metal", STEEL, 0.45, 0.5)

    BACK, BELLY = 0.10, 0.014  # back panel plane (+Y side); the front bellies out toward -Y
    LEVELS = [(0.10, 0.26, 0.15, 0.05), (0.12, 0.31, 0.2, 0.06), (0.25, 0.34, 0.23, 0.07),
              (0.40, 0.33, 0.22, 0.07), (0.52, 0.31, 0.19, 0.065), (0.575, 0.27, 0.15, 0.05),
              (0.59, 0.22, 0.10, 0.04)]

    def pack_ring(z, w, d, r, shift=0.0):
        pts = []
        for x, y in rrect(w, d, r):
            if y < 0:
                y -= BELLY * max(0.0, 1 - (2 * x / w) ** 2) * (-y / (d / 2))
            pts.append((x, BACK - d / 2 + y + shift, z))
        return pts

    def size_at(z):
        for (z0, w0, d0, _), (z1, w1, d1, _) in zip(LEVELS, LEVELS[1:]):
            if z0 <= z <= z1:
                t = (z - z0) / (z1 - z0)
                return w0 + (w1 - w0) * t, d0 + (d1 - d0) * t
        raise ValueError(z)

    def front_y(z, x):
        w, d = size_at(z)
        return BACK - d - BELLY * max(0.0, 1 - (2 * x / w) ** 2)

    body = MeshBuilder()
    body.loft([pack_ring(*lv) for lv in LEVELS], fabric, mats=lambda i, c: accent if i == 0 else fabric, cap_mat=accent)
    # Top lid, overhanging the front.
    body.loft([pack_ring(z, w, d, r, shift=-0.008) for z, w, d, r in
               ((0.55, 0.29, 0.18, 0.05), (0.57, 0.335, 0.235, 0.07), (0.625, 0.325, 0.225, 0.07),
                (0.66, 0.26, 0.15, 0.05))], accent)
    # Front pocket, sewn onto the belly.
    with body.at(move(0, -0.13, 0.25) @ rot("X", 90)):
        body.rbox(0.24, 0.2, 0.055, 0.05, 0.018, fabric, top=0.9)
    # Side bottle pockets.
    for side in (-1, 1):
        w, d = size_at(0.27)
        with body.at(move(side * (w / 2 - 0.005), BACK - d / 2, 0.27) @ rot("Y", side * 90)):
            body.rbox(0.14, 0.14, 0.04, 0.04, 0.012, fabric, top=0.92)
    k.add("Body", body)

    st = MeshBuilder()
    # Lid straps down the front, with buckles.
    for sx in (-0.08, 0.08):
        path = [(sx, -0.156, 0.6)] + [(sx, front_y(z, sx) - 0.003, z) for z in (0.52, 0.47, 0.42)]
        st.sweep(path, rect(-0.001, 0.003, 0.022), webbing, up=(0, -1, 0), transport=False)
        fy = front_y(0.5, sx)
        st.box((sx, fy - 0.006, 0.485), (sx, fy - 0.006, 0.515), (0, -1, 0), 0.032, 0.01, webbing, below=0.003)
    # Side compression straps.
    for side in (-1, 1):
        for z in (0.38, 0.48):
            w, d = size_at(z)
            x = side * (w / 2 + 0.002)
            st.sweep([(x, BACK - 0.012, z), (x, BACK - d / 2, z), (x, BACK - d + 0.075, z)],
                     rect(-0.001, 0.003, 0.02), webbing, up=(side, 0, 0), transport=False)
            st.box((x, BACK - d + 0.07, z), (x, BACK - d + 0.1, z), (side, 0, 0), 0.03, 0.009, webbing, below=0.002)
    # Padded shoulder straps bowing off the back panel, adjuster tails, sternum strap.
    for sx in (-1, 1):
        path = [(sx * 0.055, BACK + 0.004, 0.565), (sx * 0.07, BACK + 0.03, 0.53), (sx * 0.085, BACK + 0.045, 0.44),
                (sx * 0.09, BACK + 0.045, 0.33), (sx * 0.095, BACK + 0.035, 0.24), (sx * 0.11, BACK + 0.012, 0.17),
                (sx * 0.13, BACK + 0.002, 0.14)]
        st.sweep(path, rrect(0.018, 0.058, 0.008, 2), padding, up=(0, 1, 0))
        st.box((sx * 0.13, BACK + 0.02, 0.16), (sx * 0.142, BACK + 0.032, 0.08), (0, 1, 0), 0.022, 0.003, webbing)
    st.box((-0.088, BACK + 0.056, 0.42), (0.088, BACK + 0.056, 0.42), (0, 1, 0), 0.016, 0.003, webbing)
    st.box((-0.018, BACK + 0.058, 0.42), (0.018, BACK + 0.058, 0.42), (0, 1, 0), 0.026, 0.008, webbing)
    # Hip belt wrapping round the bottom of the back.
    belt = [(-0.2, -0.02, 0.17), (-0.18, 0.07, 0.17), (-0.1, BACK + 0.03, 0.17), (0.1, BACK + 0.03, 0.17),
            (0.18, 0.07, 0.17), (0.2, -0.02, 0.17)]
    st.sweep(belt, rrect(0.02, 0.07, 0.008, 2), padding,
             up=lambda i: (belt[i][0], belt[i][1] + 0.01, 0), transport=False)
    # Haul loop.
    st.sweep([(-0.03, BACK - 0.005, 0.585), (-0.02, BACK + 0.012, 0.62), (0.02, BACK + 0.012, 0.62),
              (0.03, BACK - 0.005, 0.585)], circle(0.005, 5), webbing)
    k.add("Straps", st)

    pad = MeshBuilder()
    # Rolled foam sleeping pad strapped under the pack; the ends show the roll's layers.
    rings = [0.0, 0.014, 0.018, 0.03, 0.034, 0.046, 0.05]
    end = [(0.0, r) for r in rings]
    prof = end + [(0.006, 0.058), (0.394, 0.058)] + [(0.4, r) for r in rings[::-1]]
    layered = lambda i, c: accent if (i < 6 and i % 2 == 1) or (i >= 8 and (len(prof) - 2 - i) % 2 == 1) else foam
    pad.lathe((-0.2, 0.0, 0.06), (0.2, 0.0, 0.06), prof, 14, foam, mats=layered)
    for d in (0.08, 0.32):
        pad.lathe((-0.2, 0.0, 0.06), (0.2, 0.0, 0.06),
                  [(d - 0.011, 0.057), (d - 0.011, 0.063), (d + 0.011, 0.063), (d + 0.011, 0.057)], 14, webbing, wrap=True)
    k.add("SleepingPad", pad)

    det = MeshBuilder()
    # Bottle in the left side pocket, zipper and pull on the front pocket.
    w, d = size_at(0.27)
    det.lathe((-(w / 2 + 0.022), BACK - d / 2, 0.21), (-(w / 2 + 0.022), BACK - d / 2, 1.0),
              [(0, 0), (0, 0.03), (0.17, 0.03), (0.19, 0.02), (0.205, 0.02), (0.207, 0.022), (0.228, 0.022), (0.23, 0)],
              12, metal, mats=lambda i, c: webbing if i >= 4 else metal)
    zip_pts = [(x, -0.183, 0.335 - 0.012 * (1 - (x / 0.09) ** 2)) for x in [-0.09 + 0.03 * j for j in range(7)]]
    det.sweep(zip_pts, rect(-0.001, 0.003, 0.008), webbing, up=(0, -1, 0), transport=False)
    det.box((0.092, -0.185, 0.333), (0.097, -0.19, 0.3), (0, -1, 0), 0.01, 0.004, metal)
    k.add("Details", det)


# --- 2. sleeping bag ----------------------------------------------------------------------------------

def build_sleeping_bag(k):
    shell = k.mat("Shell", (0.03, 0.05, 0.11), 0.7)
    base = k.mat("ShellBottom", (0.018, 0.026, 0.05), 0.85)
    lining = k.mat("Lining", (0.11, 0.028, 0.022), 0.95)
    trim = k.mat("Trim", BLACK, 0.7)

    # The bag is one quilted ribbon: flat on the ground from the head (+Y) to the roll, then wound into an
    # Archimedean spiral. Rolling from the foot puts the bag's top inside the roll, so the top normal turns
    # into the spiral's inward normal and the charcoal underside ends up outermost.
    HB, HT, PITCH = 0.012, 0.032, 0.05  # underside depth, top puff, spiral pitch (> HB + HT)
    R, YC, HEAD_Y = 0.14, -0.55, 0.45
    ZC = R + HB
    stations = []  # (point (y, z), top normal (y, z), arc length)
    flat_len = HEAD_Y - YC
    steps = round(flat_len / 0.04)
    for j in range(steps + 1):
        stations.append((Vector((HEAD_Y - j * 0.04, HB)), Vector((0, 1)), j * 0.04))
    s, prev = flat_len, stations[-1][0]
    for j in range(1, round(2.0 * 18) + 1):
        th = j * TAU / 18
        phi = -math.pi / 2 - th
        p = Vector((YC + (R - PITCH * th / TAU) * math.cos(phi), ZC + (R - PITCH * th / TAU) * math.sin(phi)))
        s += (p - prev).length
        prev = p
        stations.append((p, -Vector((math.cos(phi), math.sin(phi))), s))
    total = s

    def width(s):
        if s < 0.3:
            return 0.64 + 0.14 * s / 0.3
        return 0.78 - 0.14 * min(1.0, (s - 0.3) / (flat_len - 0.3))  # constant across the roll: flush spiral ends

    def quilt(s):  # baffle seams every 16 cm pinch the top
        return 1 - 0.45 * math.exp(-((abs(s % 0.16 - 0.08)) / 0.02) ** 2)

    TOP, BOT = (0.8, 0.45, 0.0, -0.45, -0.8), (-0.6, 0.0, 0.6)
    rings = []
    for p, n, s in stations:
        w, q = width(s) / 2, quilt(s)
        c, nn, X = Vector((0, p.x, p.y)), Vector((0, n.x, n.y)), Vector((1, 0, 0))
        ring = [c + X * w + nn * 0.002]
        ring += [c + X * f * w + nn * (HT * q * (1 - f * f) ** 0.5 + 0.002) for f in TOP]
        ring += [c - X * w + nn * 0.002]
        ring += [c + X * f * w - nn * HB * (1 - f * f) ** 0.3 for f in BOT]
        rings.append(ring)
    bag = MeshBuilder()
    bag.loft(rings, shell, mats=lambda i, c: shell if c < 6 else base, cap_mat=base)

    # Mummy hood, flattened where it rests on the ground, with the dark face opening and a puffy collar.
    hood = [[(a * math.cos(t), y, max(0.0, cz + bz * math.sin(t))) for t in (j * TAU / 14 for j in range(14))]
            for y, a, bz, cz in ((0.40, 0.31, 0.04, 0.035), (0.48, 0.32, 0.07, 0.065), (0.6, 0.28, 0.085, 0.08),
                                 (0.7, 0.2, 0.075, 0.07), (0.76, 0.1, 0.045, 0.045))]
    bag.loft(hood + [[(0, 0.79, 0.04)]], shell)
    C, nO, X = Vector((0, 0.53, 0.146)), Vector((0, -0.45, 0.89)).normalized(), Vector((1, 0, 0))
    e2 = nO.cross(X).normalized()
    oval = lambda off, a, b: [C + nO * off + X * (a * math.cos(t)) + e2 * (b * math.sin(t)) for t in (j * TAU / 14 for j in range(14))]
    bag.loft([oval(-0.03, 0.15, 0.085), oval(0.004, 0.15, 0.085)], lining)
    bag.sweep(oval(0.004, 0.155, 0.09), circle(0.02, 6), shell, up=nO, closed=True)
    k.add("Bag", bag)

    st = MeshBuilder()
    # Side zipper along the top of the flat part, with its pull at the shoulder.
    zips = [(p, n, s) for p, n, s in stations if 0.06 <= s <= 0.95]
    zp = [Vector((0.88 * width(s) / 2, p.x, p.y)) + Vector((0, n.x, n.y)) * (HT * quilt(s) * 0.475 + 0.004) for p, n, s in zips]
    st.sweep(zp, rect(-0.002, 0.002, 0.012), trim, up=(0, 0, 1), transport=False)
    st.box(zp[0], zp[0] + Vector((0.004, 0.035, 0)), (0, 0, 1), 0.012, 0.005, trim)
    # Drawcord toggle hanging off the collar.
    tog = C - e2 * 0.11 + X * 0.05 + nO * 0.01
    st.sweep([C - e2 * 0.09 + X * 0.04 + nO * 0.01, tog], circle(0.002, 4), trim)
    st.lathe(tog - X * 0.008, tog + X * 0.008, [(0, 0), (0, 0.006), (0.016, 0.006), (0.016, 0)], 6, trim)
    # Compression straps following the roll's spiral outline, each with a buckle on top.
    for xb in (-0.14, 0.14):
        path = []
        for j in range(24):
            th = j * TAU / 24
            r = R - PITCH * th / TAU + HB + 0.005
            phi = -math.pi / 2 - th
            path.append((xb, YC + r * math.cos(phi), ZC + r * math.sin(phi)))
        st.sweep(path, rect(-0.0125, 0.0125, 0.004), trim, up=(1, 0, 0), closed=True)
        top = R - PITCH * 0.5 + HB + 0.009
        st.box((xb, YC - 0.02, ZC + top), (xb, YC + 0.02, ZC + top), (0, 0, 1), 0.035, 0.008, trim, below=0.002)
    k.add("Straps", st)


# --- 3. lantern ---------------------------------------------------------------------------------------

def build_lantern(k):
    paint = k.mat("Paint", (0.025, 0.06, 0.035), 0.5, 0.2)
    metal = k.mat("Metal", STEEL, 0.45, 0.5)
    glass = k.mat("Glass", (0.6, 0.55, 0.45), 0.08, alpha=0.25)
    soot = k.mat("GlassSoot", (0.04, 0.035, 0.03), 0.6, alpha=0.75)
    flame = k.mat("Flame", (0.9, 0.45, 0.12), 0.9, emit=(1.0, 0.45, 0.12), strength=4.0)
    UP = ((0, 0, 0), (0, 0, 1))

    b = MeshBuilder()
    # Fuel tank, burner collar, chimney cap (hurricane-lantern layout).
    b.lathe(*UP, [(0, 0), (0, 0.064), (0.006, 0.073), (0.022, 0.078), (0.042, 0.076), (0.056, 0.066),
                  (0.064, 0.05), (0.068, 0)], 18, paint, mats=lambda i, c: metal if i < 2 else paint)
    b.lathe(*UP, [(0.062, 0), (0.062, 0.05), (0.072, 0.054), (0.08, 0.05), (0.082, 0.043), (0.082, 0)], 18, metal)
    b.lathe(*UP, [(0.212, 0), (0.212, 0.042), (0.222, 0.052), (0.232, 0.055), (0.242, 0.048), (0.256, 0.03),
                  (0.264, 0.022), (0.272, 0.023), (0.278, 0.027), (0.284, 0.02), (0.287, 0)], 18, paint,
            mats=lambda i, c: metal if i < 2 else paint)
    b.box((0, 0, 0.098), (0, 0, 0.113), (0, -1, 0), 0.018, 0.002, metal, below=0.002)  # wick
    # Side air tubes from the tank to the cap.
    for sx in (-1, 1):
        b.sweep([(sx * 0.06, 0, 0.058), (sx * 0.08, 0, 0.066), (sx * 0.092, 0, 0.085), (sx * 0.092, 0, 0.2),
                 (sx * 0.085, 0, 0.222), (sx * 0.06, 0, 0.236)], circle(0.0065, 6), paint, up=(0, 1, 0))
        b.lathe((sx * 0.088, 0, 0.226), (sx * 0.104, 0, 0.226), [(0, 0.008), (0.016, 0.008)], 8, metal)  # bail pivot
    # Wire guards bowing round the globe, and the guard ring.
    for ang in (45, 135, 225, 315):
        dx, dy = math.cos(math.radians(ang)), math.sin(math.radians(ang))
        b.sweep([(dx * r, dy * r, z) for r, z in ((0.075, 0.07), (0.085, 0.085), (0.098, 0.12), (0.1, 0.15),
                                                  (0.096, 0.18), (0.08, 0.205), (0.062, 0.22))],
                circle(0.0028, 4), metal)
    b.sweep([(0.1 * math.cos(t), 0.1 * math.sin(t), 0.15) for t in (j * TAU / 20 for j in range(20))],
            circle(0.0028, 4), metal, closed=True)
    # Carry bail, raised, with a grip.
    b.sweep([(0.098 * math.cos(math.radians(a)), 0, 0.226 + 0.098 * math.sin(math.radians(a))) for a in range(0, 181, 15)],
            circle(0.003, 5), metal, up=(0, 1, 0))
    b.lathe((-0.024, 0, 0.324), (0.024, 0, 0.324), [(0, 0), (0, 0.006), (0.004, 0.008), (0.044, 0.008), (0.048, 0.006), (0.048, 0)], 8, paint)
    # Knurled wick knob at the front, fuel cap on the tank.
    b.lathe((0, -0.07, 0.07), (0, -0.2, 0.07), [(0, 0), (0, 0.004), (0.016, 0.004), (0.016, 0.013), (0.022, 0.013), (0.022, 0)],
            12, metal, wobble=lambda i, kk: 1.1 if i >= 3 and kk % 2 else 1.0)
    b.lathe((0.03, 0.045, 0.055), (0.03, 0.045, 1), [(0, 0), (0, 0.012), (0.014, 0.012), (0.017, 0.009), (0.017, 0)], 10, metal)
    k.add("Body", b)

    g = MeshBuilder()
    g.lathe(*UP, [(0.08, 0), (0.08, 0.038), (0.092, 0.05), (0.12, 0.061), (0.15, 0.064), (0.178, 0.058),
                  (0.2, 0.046), (0.216, 0.035), (0.216, 0)], 18, glass, mats=lambda i, c: soot if i >= 5 else glass)
    k.add("Glass", g)
    f = MeshBuilder()
    f.lathe(*UP, [(0.112, 0), (0.113, 0.007), (0.12, 0.011), (0.132, 0.009), (0.146, 0.004), (0.156, 0)], 8, flame)
    k.add("Flame", f)


# --- 4. folding chair ---------------------------------------------------------------------------------

def build_chair(k):
    fabric = k.mat("Fabric", (0.075, 0.07, 0.04), 0.9)
    frame = k.mat("Frame", (0.03, 0.03, 0.032), 0.45, 0.3)
    plastic = k.mat("Plastic", BLACK, 0.55)
    mesh = k.mat("Mesh", (0.02, 0.022, 0.024), 0.95)
    T = 0.011
    fr = MeshBuilder()

    def tube(a, b):
        fr.tube(a, b, T, 6, frame)

    def hub(p):
        with fr.at(move(*p)):
            fr.rbox(0.036, 0.036, 0.036, 0.01, 0.006, plastic, z0=-0.018)

    for sx in (-1, 1):
        foot_f, foot_b = Vector((sx * 0.26, -0.24, 0)), Vector((sx * 0.26, 0.26, 0))
        arm_f = Vector((sx * 0.27, -0.22, 0.62))
        seat_f = foot_f.lerp(arm_f, 0.44 / 0.62)
        seat_b = Vector((sx * 0.25, 0.2, 0.42))
        top = Vector((sx * 0.235, 0.31, 0.92))
        arm_b = seat_b.lerp(top, 0.4)
        tube(foot_f, arm_f)                        # front leg up to the armrest
        tube(foot_b, seat_b)                       # rear leg
        tube(seat_b, top)                          # back upright
        tube(seat_f, seat_b)                       # seat rail
        # Side X-brace: two tubes offset sideways so they pass each other at the rivet.
        a1, b1 = Vector((sx * 0.247, -0.235, 0.03)), Vector((sx * 0.247, 0.2, 0.42))
        a2, b2 = Vector((sx * 0.273, 0.255, 0.03)), Vector((sx * 0.273, -0.22, 0.43))
        tube(a1, b1)
        tube(a2, b2)
        mid = (a1 + b1 + a2 + b2) / 4
        fr.tube(mid - Vector((0.02, 0, 0)), mid + Vector((0.02, 0, 0)), 0.007, 6, frame)
        for p in (seat_f, seat_b, arm_f, arm_b):
            hub(p)
        for p in (foot_f, foot_b):
            fr.lathe(p, p + Vector((0, 0, 1)), [(0, 0), (0, 0.017), (0.022, 0.014), (0.022, 0)], 8, plastic)
    # Front and back X-braces, offset front-to-back.
    for y0, z1 in ((-0.226, 0.43), (0.23, 0.41)):
        a1, b1 = Vector((-0.25, y0 - 0.012, 0.04)), Vector((0.25, y0 - 0.012, z1))
        a2, b2 = Vector((0.25, y0 + 0.012, 0.04)), Vector((-0.25, y0 + 0.012, z1))
        tube(a1, b1)
        tube(a2, b2)
        mid = (a1 + b1 + a2 + b2) / 4
        fr.tube(mid - Vector((0, 0.02, 0)), mid + Vector((0, 0.02, 0)), 0.007, 6, frame)
    # Mesh cup holder on the right armrest, with a wire rim.
    cup = Vector((0.335, -0.12, 0.53))
    fr.lathe(cup, cup + Vector((0, 0, 1)), [(0, 0), (0, 0.03), (0.095, 0.042), (0.095, 0.038), (0.012, 0.027), (0.012, 0)], 12, mesh)
    fr.sweep([cup + Vector((0.043 * math.cos(t), 0.043 * math.sin(t), 0.095)) for t in (j * TAU / 14 for j in range(14))],
             circle(0.004, 4), frame, closed=True)
    k.add("Frame", fr)

    fa = MeshBuilder()
    seat = lambda sx, t: Vector((sx * 0.267, -0.226, 0.44)).lerp(Vector((sx * 0.25, 0.2, 0.42)), t)
    grid = []
    for i in range(6):
        t = i / 5
        row = []
        for j in range(7):
            u = j / 6
            p = seat(-1, t).lerp(seat(1, t), u)
            p.z += T * 0.8 - 0.055 * math.sin(math.pi * u) - 0.015 * math.sin(math.pi * t)
            row.append(p)
        grid.append(row)
    fa.sheet(grid, 0.006, (0, 0, 1), fabric)
    upright = lambda sx, t: Vector((sx * 0.25, 0.2, 0.42)).lerp(Vector((sx * 0.235, 0.31, 0.92)), t)
    grid = []
    for i in range(6):
        t = 0.18 + 0.79 * i / 5
        grid.append([upright(-1, t).lerp(upright(1, t), j / 6) + Vector((0, 0.035 * math.sin(math.pi * j / 6), 0))
                     for j in range(7)])
    fa.sheet(grid, 0.006, (0, -1, 0.2), fabric)
    fa.sweep([upright(-1, 0.975).lerp(upright(1, 0.975), j / 6) + Vector((0, 0.035 * math.sin(math.pi * j / 6), 0))
              for j in range(7)], circle(0.02, 8), fabric, up=(0, -1, 0))  # top sleeve over the frame
    for sx in (-1, 1):
        fa.box((sx * 0.27, -0.25, 0.632), Vector((sx * 0.25, 0.2, 0.42)).lerp(Vector((sx * 0.235, 0.31, 0.92)), 0.4) + Vector((0, 0, 0.012)),
               (0, 0, 1), 0.065, 0.014, fabric, below=0.004)
    k.add("Fabric", fa)


# --- 5. cooler ----------------------------------------------------------------------------------------

def build_cooler(k):
    shell = k.mat("Shell", (0.035, 0.075, 0.13), 0.55)
    lid_m = k.mat("Lid", (0.42, 0.41, 0.37), 0.6)
    rubber = k.mat("Rubber", BLACK, 0.85)
    plastic = k.mat("Plastic", (0.07, 0.07, 0.075), 0.6)
    rope = k.mat("Rope", ROPE, 0.95)

    def rr(z, w, d, r):
        return [(x, y, z) for x, y in rrect(w, d, r)]

    body = MeshBuilder()
    body.loft([rr(0.015, 0.56, 0.34, 0.05), rr(0.035, 0.6, 0.38, 0.065), rr(0.3, 0.612, 0.392, 0.068),
               rr(0.322, 0.6, 0.38, 0.065), rr(0.33, 0.58, 0.36, 0.055)], shell)
    body.loft([rr(0.06, 0.606, 0.386, 0.066), rr(0.065, 0.62, 0.4, 0.07), rr(0.075, 0.62, 0.4, 0.07),
               rr(0.08, 0.606, 0.386, 0.066)], shell)  # moulded base rib
    body.loft([rr(0.326, 0.604, 0.384, 0.066), rr(0.334, 0.604, 0.384, 0.066)], rubber)  # lid gasket
    for x in (-0.22, 0.22):
        for y in (-0.12, 0.12):
            with body.at(move(x, y, 0)):
                body.rbox(0.08, 0.06, 0.02, 0.015, 0.005, rubber)
    for x in (-0.18, 0.18):
        body.lathe((x - 0.04, 0.2, 0.335), (x + 0.04, 0.2, 0.335), [(0, 0), (0, 0.011), (0.08, 0.011), (0.08, 0)], 8, plastic)
        # Rubber T-latch hooked over the lid onto a keeper on the body.
        body.sweep([(x, -0.205, 0.395), (x, -0.207, 0.34), (x, -0.2, 0.285)], rect(-0.005, 0.005, 0.032), rubber,
                   up=(0, -1, 0), transport=False)
        body.box((x - 0.03, -0.211, 0.4), (x + 0.03, -0.211, 0.4), (0, -1, 0), 0.018, 0.006, rubber, below=0.004)
        with body.at(move(x, -0.192, 0.27) @ rot("X", 90)):
            body.rbox(0.045, 0.025, 0.014, 0.006, 0.003, plastic)
    body.lathe((-0.22, -0.188, 0.05), (-0.22, -0.3, 0.05), [(0, 0), (0, 0.018), (0.012, 0.018), (0.014, 0.014), (0.022, 0.014),
                                                            (0.024, 0.009), (0.024, 0)], 10, plastic)  # drain plug
    k.add("Body", body)

    lid = MeshBuilder()
    lid.loft([rr(0.332, 0.596, 0.376, 0.06), rr(0.338, 0.62, 0.4, 0.07), rr(0.385, 0.62, 0.4, 0.07),
              rr(0.402, 0.6, 0.38, 0.062), rr(0.404, 0.52, 0.3, 0.05), rr(0.397, 0.5, 0.28, 0.045)], lid_m)
    k.add("Lid", lid)  # separate object so the game can hinge it open about y=0.2, z=0.335

    h = MeshBuilder()
    for sx in (-1, 1):
        ys = [-0.1 + 0.025 * j for j in range(9)]
        h.sweep([(sx * (0.31 + 0.012 * (1 - (y / 0.1) ** 2)), y, 0.27 - 0.075 * (1 - (y / 0.1) ** 2)) for y in ys],
                circle(0.0065, 6), rope, up=(sx, 0, 0))
        for y in (-0.1, 0.1):
            with h.at(move(sx * 0.302, y, 0.27) @ rot("Y", sx * 90)):
                h.rbox(0.045, 0.04, 0.018, 0.008, 0.004, plastic, z0=-0.004)
        h.lathe((sx * 0.322, -0.05, 0.195), (sx * 0.322, 0.05, 0.195),
                [(0, 0), (0, 0.01), (0.008, 0.015), (0.092, 0.015), (0.1, 0.01), (0.1, 0)], 8, plastic)
    k.add("Handles", h)


# --- 6. axe -------------------------------------------------------------------------------------------

def build_axe(k):
    wood = k.mat("Wood", (0.24, 0.13, 0.055), 0.7)
    paint = k.mat("HeadPaint", (0.16, 0.02, 0.012), 0.55, 0.2)
    steel = k.mat("Steel", (0.12, 0.12, 0.13), 0.5, 0.6)
    edge = k.mat("Edge", (0.5, 0.5, 0.52), 0.25, 0.8)
    cord = k.mat("Cord", (0.25, 0.07, 0.02), 0.9)

    b = MeshBuilder()
    with b.at(rot("Y", 90)):  # modelled upright (handle +Z, edge -Y), then laid on its cheek
        rings = []
        for z, s in ((0.0, 1.15), (0.01, 1.4), (0.025, 1.42), (0.05, 1.1), (0.09, 0.95), (0.15, 0.95), (0.25, 0.88),
                     (0.35, 0.86), (0.45, 0.9), (0.53, 1.0), (0.58, 1.1), (0.62, 1.05), (0.645, 1.05), (0.666, 1.0)):
            yc = -0.01 * math.sin(math.pi * z / 0.7) - 0.012 * max(0.0, 1 - z / 0.06)  # gentle curve, flared knob
            rings.append([(0.0115 * s * math.cos(t), yc + 0.017 * s * math.sin(t), z) for t in (j * TAU / 12 for j in range(12))])
        b.loft(rings, wood)
        b.box((0, -0.014, 0.666), (0, 0.014, 0.666), (0, 0, 1), 0.004, 0.002, steel, below=0.004)  # wedge in the eye

        def head_ring(y, tx, lo, hi):
            ch = min(0.006, (hi - lo) / 4)
            return [(tx, y, hi - ch), (tx * 0.55, y, hi), (-tx * 0.55, y, hi), (-tx, y, hi - ch),
                    (-tx, y, lo + ch), (-tx * 0.55, y, lo), (tx * 0.55, y, lo), (tx, y, lo + ch)]
        head = [(0.04, 0.013, 0.607, 0.655), (0.033, 0.017, 0.602, 0.66), (0.018, 0.019, 0.6, 0.662),
                (-0.018, 0.019, 0.6, 0.662), (-0.035, 0.015, 0.603, 0.661), (-0.062, 0.0085, 0.594, 0.668),
                (-0.088, 0.0048, 0.576, 0.676), (-0.104, 0.0026, 0.562, 0.681), (-0.115, 0.0008, 0.556, 0.684)]
        b.loft([head_ring(*h) for h in head], paint,
               mats=lambda i, c: steel if i in (0, 5) else edge if i >= 6 else paint, cap_mat=steel)
        # Paracord lanyard through the knob, drooping flat onto the ground (local +X is down once laid).
        loop = []
        for j in range(16):
            t = j * TAU / 16
            z = -0.025 + 0.05 * math.sin(t)
            loop.append((0.0155 * min(1.0, max(0.0, -z / 0.06)), -0.012 + 0.022 * math.cos(t), z))
        b.sweep(loop, circle(0.0035, 5), cord, up=(1, 0, 0), closed=True)
    k.add("Axe", b)


# --- 7. firewood --------------------------------------------------------------------------------------

def round_log(b, length, radius, seed, bark, grain, ring, birch_dark=None):
    """Round log along local X with tapered, ridged bark and end grain rings on both cut faces."""
    L, R = length, radius
    ends = [(0.0, "g"), (0.22, "r"), (0.27, "g"), (0.55, "r"), (0.6, "g"), (0.86, "r"), (0.9, "g"), (0.96, "b")]
    side = [(0.012, 1.0), (L * 0.2, 0.99), (L * 0.4, 0.985), (L * 0.6, 0.975), (L * 0.8, 0.96), (L - 0.012, 0.95)]
    prof, seg = [], []
    for f, m in ends:
        prof.append((0.0, R * f))
        seg.append(m)
    for d, f in side:
        prof.append((d, R * f))
        seg.append("b")
    rev = ends[::-1]
    for idx, (f, _) in enumerate(rev):
        prof.append((L, R * 0.94 * f))
        seg.append(rev[idx + 1][1] if idx + 1 < len(rev) else "g")
    lookup = {"g": grain, "r": ring, "b": bark}
    first_side, last_side = len(ends) - 1, len(ends) + len(side) - 2

    def mats(i, c):
        if birch_dark and first_side < i < last_side and (c * 7 + i * 3) % 5 == 0:
            return birch_dark
        return lookup[seg[i]]
    wob = lambda i, kk: 1 + 0.06 * math.sin(kk * 2.1 + seed) + 0.04 * math.sin(kk * 5.3 + seed * 1.7)
    b.lathe((-L / 2, 0, 0), (L / 2, 0, 0), prof, 9, bark, mats=mats, wobble=wob, phase=seed)
    # A sawn-off branch stub.
    a = seed * 2.0
    radial = Vector((0, math.cos(a), math.sin(a)))
    base = Vector((L * 0.1, 0, 0)) + radial * R * 0.88
    b.lathe(base, base + radial * 0.035 + Vector((0.01, 0, 0)),
            [(0, 0), (0, 0.016), (0.036, 0.009), (0.036, 0)], 6, bark, mats=lambda i, c: grain if i == 2 else bark)


def split_piece(b, length, radius, sector, seed, bark, split, grain):
    """Quarter-split firewood along local X: bark on the arc (pointing -Z), pale split faces, rough ends."""
    rings = []
    for si, x0 in enumerate((-length / 2, -length / 6, length / 6, length / 2)):
        rough = lambda j: 0.008 * math.sin(seed * 3.1 + j * 1.7 + si) if si in (0, 3) else 0.0
        ring = [Vector((x0 + rough(0), 0.006 * math.sin(seed + si * 2.3), 0.004 * math.cos(seed * 1.3 + si)))]
        for j in range(6):
            a = math.radians(-90 - sector / 2 + sector * j / 5)
            rr = radius * (1 + 0.05 * math.sin(j * 2.3 + seed))
            ring.append(Vector((x0 + rough(j + 1), rr * math.cos(a), rr * math.sin(a))))
        rings.append(ring)
    b.loft(rings, split, mats=lambda i, c: bark if 1 <= c <= 5 else split, cap_mat=grain)


def build_firewood(k):
    bark = k.mat("Bark", (0.055, 0.04, 0.028), 0.95)
    split = k.mat("SplitWood", (0.34, 0.22, 0.11), 0.85)
    grain = k.mat("EndGrain", (0.42, 0.31, 0.17), 0.9)
    ring = k.mat("GrainRing", (0.2, 0.12, 0.055), 0.9)
    birch = k.mat("BirchBark", (0.5, 0.48, 0.43), 0.8)

    def piece(name, xf, make):
        b = MeshBuilder()
        with b.at(xf):
            make(b)
        k.add(name, b)

    # Two base logs, three splits laid across them bark-down, one split and a birch round on the ground,
    # and a few kindling sticks. Each piece is its own object so the game can reuse them singly.
    piece("Log_1", move(0, -0.09, 0.075) @ rot("Z", 4), lambda b: round_log(b, 0.52, 0.075, 1.0, bark, grain, ring))
    piece("Log_2", move(0.01, 0.075, 0.068) @ rot("Z", -3), lambda b: round_log(b, 0.48, 0.068, 2.0, bark, grain, ring))
    for name, x, ln, r, sec, seed, roll, yaw in (("Split_1", -0.14, 0.40, 0.09, 100, 3.0, 12, 90),
                                                 ("Split_2", 0.0, 0.38, 0.085, 110, 4.0, -15, 84),
                                                 ("Split_3", 0.15, 0.42, 0.09, 95, 5.0, 8, 95)):
        piece(name, move(x, 0, 0.15 + r) @ rot("Z", yaw) @ rot("X", roll),
              lambda b, ln=ln, r=r, sec=sec, seed=seed: split_piece(b, ln, r, sec, seed, bark, split, grain))
    piece("Split_4", move(-0.02, -0.27, 0.08) @ rot("Z", 8), lambda b: split_piece(b, 0.36, 0.08, 120, 6.0, bark, split, grain))
    piece("Birch_1", move(0.36, 0.2, 0.055) @ rot("Z", 70),
          lambda b: round_log(b, 0.4, 0.055, 7.0, birch, grain, ring, birch_dark=bark))

    def kindling(b):
        for a, c, r in (((-0.42, 0.12, 0.012), (-0.2, 0.3, 0.012), 0.012), ((-0.4, 0.3, 0.012), (-0.18, 0.18, 0.04), 0.01),
                        ((-0.36, 0.05, 0.01), (-0.22, 0.08, 0.01), 0.009)):
            ln = (Vector(c) - Vector(a)).length
            b.lathe(a, c, [(0, 0), (0, r * 0.9), (0.004, r), (ln - 0.004, r * 0.85), (ln, r * 0.75), (ln, 0)], 6, bark,
                    mats=lambda i, cc: grain if i in (0, 4) else bark)
    piece("Kindling", Matrix.Identity(4), kindling)


# --- 8. camping supplies ------------------------------------------------------------------------------

def build_supplies(k):
    blue = k.mat("PlasticBlue", (0.03, 0.1, 0.2), 0.45)
    black = k.mat("BlackPlastic", BLACK, 0.55)
    alu = k.mat("Aluminium", (0.34, 0.35, 0.37), 0.4, 0.4)
    enamel = k.mat("Enamel", (0.5, 0.49, 0.45), 0.35)
    rim = k.mat("EnamelRim", (0.02, 0.03, 0.08), 0.35)
    label = k.mat("Label", (0.2, 0.04, 0.02), 0.7)
    card = k.mat("Cardboard", (0.33, 0.26, 0.15), 0.9)
    box_m = k.mat("FoodBox", (0.34, 0.35, 0.32), 0.5)
    UP = ((0, 0, 0), (0, 0, 1))

    def item(name, xf, make):
        b = MeshBuilder()
        with b.at(xf):
            make(b)
        k.add(name, b)

    def water_bottle(b):  # wide-mouth bottle with a looped cap
        b.lathe(*UP, [(0, 0), (0, 0.036), (0.004, 0.042), (0.19, 0.042), (0.196, 0.039), (0.2, 0.032), (0.2, 0)], 16, blue)
        b.lathe(*UP, [(0.198, 0), (0.198, 0.035), (0.226, 0.035), (0.23, 0.031), (0.23, 0)], 20, black,
                wobble=lambda i, kk: 1.05 if i in (1, 2) and kk % 2 else 1.0)
        b.sweep([(0.047 + 0.014 * math.cos(t), 0, 0.214 + 0.014 * math.sin(t)) for t in (j * TAU / 12 for j in range(12))],
                circle(0.003, 4), black, up=(0, 1, 0), closed=True)

    def steel_bottle(b):  # aluminium flask lying on its side
        a, d = (-0.105, 0, 0.035), (1, 0, 0.035)
        b.lathe(a, d, [(0, 0), (0, 0.03), (0.005, 0.035), (0.16, 0.035), (0.185, 0.024), (0.195, 0.014), (0.2, 0.014), (0.2, 0)], 16, alu)
        b.lathe(a, d, [(0.198, 0), (0.198, 0.016), (0.225, 0.016), (0.228, 0.012), (0.228, 0)], 12, black)
        b.sweep([(0.135 + 0.012 * math.cos(t), 0.012 * math.sin(t), 0.035) for t in (j * TAU / 12 for j in range(12))],
                circle(0.003, 4), black, closed=True)

    def mug(b):  # enamel mug with a rolled rim
        b.lathe(*UP, [(0, 0), (0, 0.036), (0.004, 0.04), (0.078, 0.042), (0.083, 0.0435), (0.086, 0.041),
                      (0.083, 0.0385), (0.012, 0.038), (0.01, 0)], 16, enamel,
                mats=lambda i, c: rim if i in (0, 1, 3, 4, 5) else enamel)
        b.sweep([(0.04, 0, 0.072), (0.06, 0, 0.073), (0.072, 0, 0.062), (0.074, 0, 0.045), (0.066, 0, 0.028), (0.04, 0, 0.024)],
                rrect(0.014, 0.004, 0.0015, 1), rim, up=(0, 1, 0))

    def tin(b):  # food tin: ribbed rims, paper label
        b.lathe(*UP, [(0, 0), (0, 0.034), (0.003, 0.038), (0.007, 0.0375), (0.01, 0.038), (0.1, 0.038), (0.103, 0.0375),
                      (0.107, 0.038), (0.11, 0.0385), (0.112, 0.0385), (0.112, 0.035), (0.108, 0.034), (0.108, 0)], 16, alu,
                mats=lambda i, c: label if i == 4 else alu)

    def food_box(b):  # clip-lid food container
        b.rbox(0.16, 0.11, 0.055, 0.022, 0.006, box_m)
        with b.at(move(0, 0, 0.05)):
            b.rbox(0.168, 0.118, 0.016, 0.025, 0.005, blue)
        for x in (-0.04, 0.04):
            for sy in (-1, 1):
                b.box((x, sy * 0.06, 0.068), (x, sy * 0.061, 0.042), (0, sy, 0), 0.022, 0.004, blue, below=0.001)

    def cook_pot(b):  # sooty pot with a lid and its bail folded down
        b.lathe(*UP, [(0, 0), (0, 0.06), (0.005, 0.065), (0.07, 0.065), (0.072, 0.067), (0.074, 0.065), (0.072, 0.062),
                      (0.008, 0.062), (0.006, 0)], 16, alu, mats=lambda i, c: black if i < 2 else alu)
        b.lathe(*UP, [(0.072, 0), (0.072, 0.068), (0.076, 0.064), (0.082, 0.03), (0.084, 0.012), (0.094, 0.012),
                      (0.097, 0.01), (0.097, 0)], 16, alu, mats=lambda i, c: black if i >= 4 else alu)
        for sx in (-1, 1):
            b.lathe((sx * 0.064, 0, 0.058), (sx * 0.075, 0, 0.058), [(0, 0.006), (0.011, 0.006)], 6, alu)
        b.sweep([(-0.07, 0, 0.058), (-0.066, -0.035, 0.04), (-0.04, -0.074, 0.025), (0, -0.084, 0.02),
                 (0.04, -0.074, 0.025), (0.066, -0.035, 0.04), (0.07, 0, 0.058)], circle(0.0025, 4), alu)

    def stove(b):  # gas canister with a screw-on burner and three pot supports
        b.lathe(*UP, [(0, 0), (0, 0.045), (0.004, 0.05), (0.055, 0.05), (0.07, 0.04), (0.078, 0.022), (0.082, 0.012),
                      (0.082, 0)], 18, label, mats=lambda i, c: alu if i < 2 else label)
        b.lathe(*UP, [(0.08, 0), (0.08, 0.012), (0.098, 0.012), (0.1, 0.009), (0.1, 0)], 10, alu)
        b.lathe(*UP, [(0.098, 0), (0.098, 0.008), (0.112, 0.018), (0.118, 0.024), (0.122, 0.024), (0.122, 0)], 12, alu)
        for a in (90, 210, 330):
            dx, dy = math.cos(math.radians(a)), math.sin(math.radians(a))
            b.sweep([(dx * r, dy * r, z) for r, z in ((0.012, 0.102), (0.05, 0.112), (0.065, 0.118), (0.066, 0.127))],
                    circle(0.0035, 4), black)
        b.sweep([(0.012, 0, 0.09), (0.035, -0.02, 0.088), (0.05, -0.04, 0.078)], circle(0.002, 4), black)
        b.lathe((0.05, -0.04, 0.078), (0.06, -0.053, 0.072), [(0, 0), (0, 0.008), (0.01, 0.008), (0.01, 0)], 8, black)

    def matchbox(b):  # half-open matchbox with striker strips and a few spilled matches
        b.rbox(0.055, 0.036, 0.016, 0.002, 0.0015, card)
        with b.at(move(0.024, 0, 0.0015)):
            b.rbox(0.05, 0.032, 0.012, 0.002, 0.0012, card)
        for sy in (-1, 1):
            b.box((-0.025, sy * 0.0181, 0.008), (0.025, sy * 0.0181, 0.008), (0, sy, 0), 0.011, 0.0006, black, below=0.0004)
        for x0, y0, a in ((0.0, -0.045, 10), (0.015, -0.055, -25), (-0.02, -0.06, 40), (0.03, -0.04, 75)):
            d = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0))
            p0 = Vector((x0, y0, 0.00125))
            b.box(p0, p0 + d * 0.045, (0, 0, 1), 0.0025, 0.00125, card, below=0.00125)
            b.lathe(p0 + d * 0.044, p0 + d, [(0, 0), (0, 0.0022), (0.004, 0.0027), (0.007, 0.0019), (0.008, 0)], 6, label)

    item("WaterBottle", move(-0.2, 0.08, 0), water_bottle)
    item("SteelBottle", move(0.06, 0.18, 0), steel_bottle)
    item("Mug_1", move(0.02, -0.02, 0), mug)
    item("Mug_2", move(0.14, 0.04, 0.0435) @ rot("Y", -90) @ rot("X", -90), mug)  # knocked over, handle up
    item("TinCan", move(-0.09, -0.12, 0), tin)
    item("FoodBox", move(0.24, -0.14, 0), food_box)
    item("CookPot", move(-0.3, -0.12, 0), cook_pot)
    item("Stove", move(0.33, 0.13, 0), stove)
    item("Matchbox", move(0.08, -0.2, 0), matchbox)


# --- pipeline -----------------------------------------------------------------------------------------

# (file stem, root/collection name, object prefix, builder, (min dims, max dims) in metres X, Y, Z)
ASSETS = [
    ("camping_backpack", "CampingBackpack", "Backpack", build_backpack, ((0.35, 0.25, 0.6), (0.55, 0.4, 0.75))),
    ("sleeping_bag", "SleepingBag", "SleepingBag", build_sleeping_bag, ((0.7, 1.3, 0.25), (0.9, 1.7, 0.45))),
    ("camping_lantern", "CampingLantern", "Lantern", build_lantern, ((0.18, 0.18, 0.3), (0.26, 0.26, 0.4))),
    ("camping_chair", "CampingChair", "Chair", build_chair, ((0.55, 0.5, 0.85), (0.75, 0.75, 1.0))),
    ("camping_cooler", "CampingCooler", "Cooler", build_cooler, ((0.6, 0.38, 0.38), (0.75, 0.5, 0.45))),
    ("camping_axe", "CampingAxe", "Axe", build_axe, ((0.65, 0.12, 0.02), (0.85, 0.2, 0.06))),
    ("firewood", "Firewood", "Firewood", build_firewood, ((0.6, 0.5, 0.15), (1.0, 0.9, 0.35))),
    ("camping_supplies", "CampingSupplies", "Supplies", build_supplies, ((0.5, 0.3, 0.15), (1.0, 0.7, 0.3))),
]


def reset():
    for data in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.collections, bpy.data.images):
        for item in list(data):
            data.remove(item)


def stats(meshes):
    tris, points = 0, []
    for o in meshes:
        o.data.calc_loop_triangles()
        tris += len(o.data.loop_triangles)
        points += [o.matrix_world @ v.co for v in o.data.vertices]
    lo = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    hi = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    mats = sorted({m.name for o in meshes for m in o.data.materials if m})
    return tris, mats, lo, hi


def check_islands(ob):
    """Every connected piece must be closed, consistently wound and enclose positive volume (normals out)."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    seen, bad, islands = set(), [], 0
    for f in bm.faces:
        if f.index in seen:
            continue
        islands += 1
        stack, island = [f], []
        seen.add(f.index)
        while stack:
            g = stack.pop()
            island.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen:
                        seen.add(h.index)
                        stack.append(h)
        if not all(e.is_contiguous for g in island for e in g.edges):
            bad.append(f"island at face {f.index} is open or inconsistently wound")
            continue
        o = island[0].verts[0].co.copy()  # measured from the island itself: tiny parts far from the origin lose their sign to float32
        vol = sum((g.verts[0].co - o).dot((g.verts[i].co - o).cross(g.verts[i + 1].co - o)) for g in island for i in range(1, len(g.verts) - 1))
        if vol <= 0:
            bad.append(f"island at face {f.index} faces inward")
    bm.free()
    return islands, bad


def run(stem, root_name, prefix, build, expect):
    assert not stem.startswith("camping_tent"), "never touch the tent"
    blend = os.path.join(HERE, stem + ".blend")
    glb = os.path.join(ROOT, "public", "models", stem + ".glb")
    existing = [p for p in (blend, glb) if os.path.exists(p)]
    if existing and not FORCE:
        raise FileExistsError("refusing to overwrite (pass -- --force): " + ", ".join(existing))

    reset()
    kit = Kit(root_name, prefix)
    build(kit)
    meshes = kit.meshes()
    # Origin: centre of the footprint on the ground.
    _, _, lo, hi = stats(meshes)
    offset = Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))
    for o in meshes:
        o.data.transform(Matrix.Translation(-offset))
        o.data.update()
    bpy.context.view_layer.update()
    for o in kit.coll.objects:
        o.select_set(o in meshes)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    islands = 0
    for o in meshes:
        if o.get("lettered"):  # raised text from a font curve has open letter walls; the rest of the mesh is not checked then
            continue
        n, bad = check_islands(o)
        islands += n
        assert not bad, f"{o.name}: " + "; ".join(bad[:3])
    tris, mats, lo, hi = stats(meshes)
    dims = hi - lo
    lo_d, hi_d = expect
    assert all(lo_d[i] <= dims[i] <= hi_d[i] for i in range(3)), f"size {tuple(round(x, 3) for x in dims)} outside {lo_d}..{hi_d}"
    assert abs(lo.z) < 1e-6 and abs(lo.x + hi.x) < 1e-6 and abs(lo.y + hi.y) < 1e-6, "origin not at footprint centre"
    alpha_mats = sorted(m.name for o in meshes for m in o.data.materials if m and m.diffuse_color[3] < 1)
    print(f"BUILT {stem}: objects={len(meshes)} islands={islands} tris={tris} materials={len(mats)} dims={tuple(round(x, 3) for x in dims)}")

    os.makedirs(os.path.dirname(glb), exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0  # no .blend1 backup next to the asset
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_apply=True, export_yup=True, **EXPORT_OPTS)

    reset()
    bpy.ops.import_scene.gltf(filepath=glb)
    imported = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    assert imported and all(len(o.data.vertices) and len(o.data.polygons) for o in imported), "GLB has empty meshes"
    got_tris, got_mats, glo, ghi = stats(imported)
    assert len(imported) == len(meshes), f"mesh count {len(meshes)} -> {len(imported)}"
    assert got_tris == tris, f"triangles {tris} -> {got_tris}"
    assert got_mats == mats, f"materials {mats} -> {got_mats}"
    assert (glo - lo).length < 1e-3 and (ghi - hi).length < 1e-3, "bounds changed through export"
    for name in alpha_mats:
        bsdf = next(n for n in bpy.data.materials[name].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        assert bsdf.inputs["Alpha"].is_linked or bsdf.inputs["Alpha"].default_value < 1, f"{name} lost its transparency"
    return dict(objects=len(meshes), tris=tris, materials=mats, dims=dims, bytes=os.path.getsize(glb), blend=blend, glb=glb)


def main():
    results = []
    for stem, root_name, prefix, build, expect in ASSETS:
        if ONLY and stem not in ONLY:
            continue
        try:
            results.append((stem, run(stem, root_name, prefix, build, expect), None))
        except Exception as e:  # report and carry on with the rest of the batch
            traceback.print_exc()
            results.append((stem, None, f"{type(e).__name__}: {e}"))
    print("\n=== CAMPING PACK REPORT ===")
    for stem, r, err in results:
        if err:
            print(f"FAIL {stem}: {err}")
        else:
            d = r["dims"]
            print(f"OK   {stem}: tris={r['tris']} materials={len(r['materials'])} objects={r['objects']} "
                  f"size={d.x:.2f}x{d.y:.2f}x{d.z:.2f}m glb={r['bytes']}B  [{', '.join(r['materials'])}]")
    if any(err for _, _, err in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
