"""Ranger station for the forest horror game: the building shell and its props, each as one .blend + .glb.

Run headless from the project root:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets/models/blender/generate_ranger_station.py [-- --force]

Writes assets/models/blender/ranger_station.blend + public/models/ranger_station.glb (the hollow shell, door
and window openings, floor, ceiling, porch, mast, barrels) and ranger_props.blend + ranger_props.glb (named
pieces: shelves, cabinet, desk_radio, desk_window, table, chair, radio, breaker, generator). Refuses to overwrite
unless --force is passed.

Conventions: metres. Everything is modelled in three.js axes (x right, y up, +z toward the door of the station)
and converted on creation (Blender = x, -z, y), so the glTF export lands on the same axes. The shell origin is
the ground at the centre of the station with the floor top at F=0.35, exactly the frame in src/world/props.js
and src/core/chapterThree.js. Props are centred on their footprint with their base at y=0 and are all at the
origin (Builder.place moves the clone). Animated parts keep fixed names: gen_engine (vibrates), gen_fan (spins
about x), brk_lever (flips about x), brk_door, radio_power, radio_tune, gen_fuel, gen_choke, gen_cord. No UVs: every material is a flat PBR colour, shared by the whole file.
"""
import math
import os
import random
import sys
import traceback

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
FORCE = "--force" in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
W, D, H, F, T = 5.0, 4.0, 2.8, 0.35, 0.22  # same numbers as src/world/props.js rangerStation()
TO_BLENDER = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))  # three (x, y, z) -> Blender (x, -z, y); a proper rotation


def lin(hexcolor):
    out = []
    for shift in (16, 8, 0):
        c = ((hexcolor >> shift) & 255) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def material(name, hexcolor, rough=0.8, metal=0.0, alpha=1.0, emit=None, strength=1.0):
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*lin(hexcolor), 1.0)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if alpha < 1:
        bsdf.inputs["Alpha"].default_value = alpha
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
    if emit is not None:
        bsdf.inputs["Emission Color"].default_value = (*lin(emit), 1.0)
        bsdf.inputs["Emission Strength"].default_value = strength
    m.diffuse_color = (*lin(hexcolor), alpha)
    m.use_backface_culling = True
    return m


def make_materials():
    return {k: material(f"rs_{k}", *a, **kw) for k, a, kw in (
        ("siding", (0x56604A, 0.95), {}), ("concrete", (0x5A5852, 0.95), {}), ("wood", (0x6B5038, 0.85), {}),
        ("dwood", (0x3D2C1F, 0.85), {}), ("roof", (0x2E2A26, 0.9), {}), ("floor", (0x3A3128, 0.9), {}),
        ("ceil", (0x46463F, 0.95), {}), ("rust", (0x6E3B22, 0.85), {"metal": 0.2}),
        ("metal", (0x5C6066, 0.5), {"metal": 0.6}), ("steel", (0x8A8D90, 0.35), {"metal": 0.8}),
        ("black", (0x0C0C0D, 0.55), {}), ("paper", (0xBFB29A, 0.9), {}), ("red", (0x9A1D16, 0.6), {}),
        ("olive", (0x4A5A3A, 0.55), {"metal": 0.25}), ("radio", (0x3B4238, 0.5), {"metal": 0.3}),
        ("cardboard", (0x8A6D46, 0.95), {}), ("fold1", (0x8A7A55, 0.9), {}), ("fold2", (0x6A3A2A, 0.9), {}),
        ("fold3", (0x4A5A45, 0.9), {}), ("book", (0x2B3A4A, 0.85), {}),
        ("glass", (0x14202A, 0.1), {"alpha": 0.3}),
        ("glass_lit", (0xFFC070, 0.2), {"alpha": 0.6, "emit": 0xFFC070, "strength": 1.2}),
        ("lamp", (0xFFC070, 0.4), {"emit": 0xFFC070, "strength": 2.0}),
        ("jacket", (0x3D4A2E, 0.95), {}),
        ("beacon", (0xFF2A1A, 0.4), {"emit": 0xFF2A1A, "strength": 2.5}),
        ("led", (0xFF7A22, 0.4), {"emit": 0xFF7A22, "strength": 1.5}),
    )}


class Piece:
    """One exported node tree: an empty named `name` holding one mesh per material (so draw calls stay low).
    `pivot` shifts the piece's own coordinates, `yaw` turns everything built while it is set."""

    def __init__(self, name, parent=None, pivot=(0, 0, 0)):
        self.name, self.parent, self.pivot = name, parent, Vector(pivot)
        self.yaw = parent.yaw if parent else 0.0
        self.bms, self.kids = {}, []
        self.empty = bpy.data.objects.new(name, None)
        bpy.context.scene.collection.objects.link(self.empty)
        self.empty.location = Vector(TO_BLENDER @ Vector(pivot))
        if parent:
            self.empty.parent = parent.empty
            parent.kids.append(self)
            self.empty.location = Vector(TO_BLENDER @ (Matrix.Rotation(parent.yaw, 3, "Y") @ (Vector(pivot) - parent.pivot)))
        self.empty.empty_display_size = 0.15

    def _bm(self, mat):
        return self.bms.setdefault(mat, bmesh.new())

    def _xf(self, c, rot):
        """Translation and rotation (three's frame) of a part centred at c, as a Blender-space 4x4."""
        r = Matrix.Rotation(rot[2], 3, "Z") @ Matrix.Rotation(rot[1], 3, "Y") @ Matrix.Rotation(rot[0], 3, "X")
        ry = Matrix.Rotation(self.yaw, 3, "Y")
        centre = TO_BLENDER @ (ry @ (Vector(c) - self.pivot))
        return Matrix.Translation(centre) @ (TO_BLENDER @ ry @ r @ TO_BLENDER.inverted()).to_4x4()

    def box(self, mat, c, s, rot=(0, 0, 0)):
        bm = self._bm(mat)
        verts = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        # Scale in Blender axes (x, depth = three z, height = three y), then rotate and place.
        bmesh.ops.transform(bm, matrix=self._xf(c, rot) @ Matrix.Diagonal((s[0], s[2], s[1], 1)), verts=verts)

    def bb(self, mat, x0, x1, y0, y1, z0, z1):
        self.box(mat, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (x1 - x0, y1 - y0, z1 - z0))

    def cyl(self, mat, c, r, length, axis="y", seg=10, rot=(0, 0, 0)):
        bm = self._bm(mat)
        verts = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=seg, radius1=r, radius2=r, depth=length)["verts"]
        # The cone axis is Blender Z (= three Y); turn it onto the wanted axis first.
        turn = {"y": Matrix.Identity(4), "x": Matrix.Rotation(math.pi / 2, 4, "Y"), "z": Matrix.Rotation(math.pi / 2, 4, "X")}[axis]
        bmesh.ops.transform(bm, matrix=self._xf(c, rot) @ turn, verts=verts)

    def build(self, mats):
        for m, bm in self.bms.items():
            mesh = bpy.data.meshes.new(f"{self.name}.{m}")
            bm.to_mesh(mesh)
            bm.free()
            mesh.materials.append(mats[m])
            ob = bpy.data.objects.new(f"{self.name}.{m}", mesh)
            bpy.context.scene.collection.objects.link(ob)
            ob.parent = self.empty
        for k in self.kids:
            k.build(mats)


# --- the shell -----------------------------------------------------------------------------------------

def window(p, orient, a0, a1, y0, y1, t0, t1, glass):
    """A window cut into a wall of thickness t0..t1 running along `orient` ('z' = a front wall, 'x' = a side wall):
    casings proud of both faces, an outer sill, an inner shelf, glass and mullions."""
    def B(mat, u0, u1, v0, v1, w0, w1):
        if orient == "z":
            p.bb(mat, u0, u1, v0, v1, w0, w1)
        else:
            p.bb(mat, w0, w1, v0, v1, u0, u1)
    c, k = (a0 + a1) / 2, 0.06
    for lo, hi in ((t0 - 0.04, t0), (t1, t1 + 0.04)):
        B("dwood", a0 - k, a0, y0 - k, y1 + k, lo, hi)
        B("dwood", a1, a1 + k, y0 - k, y1 + k, lo, hi)
        B("dwood", a0 - k, a1 + k, y1, y1 + k, lo, hi)
        B("dwood", a0 - k, a1 + k, y0 - k, y0, lo, hi)
    B("wood", a0 - 0.08, a1 + 0.08, y0 - 0.04, y0, t1, t1 + 0.1)
    B("wood", a0, a1, y0, y0 + 0.03, t0 - 0.08, t0)
    mid = (t0 + t1) / 2
    B(glass, a0, a1, y0, y1, mid - 0.005, mid + 0.005)
    B("dwood", c - 0.015, c + 0.015, y0, y1, mid - 0.02, mid + 0.02)
    B("dwood", a0, a1, (y0 + y1) / 2 - 0.015, (y0 + y1) / 2 + 0.015, mid - 0.02, mid + 0.02)


def barrel(p, x, z, lying=False):
    if lying:  # on its side, axis along x, yawed a little
        p.cyl("rust", (x, 0.3, z), 0.3, 0.9, "x", 10, rot=(0, 0.3, 0))
        for d in (-0.28, 0.28):
            p.cyl("metal", (x + d * math.cos(0.3), 0.3, z - d * math.sin(0.3)), 0.315, 0.04, "x", 10, rot=(0, 0.3, 0))
        return
    p.cyl("rust", (x, 0.45, z), 0.3, 0.9, "y", 10)
    for y in (0.2, 0.7):
        p.cyl("metal", (x, y, z), 0.315, 0.04, "y", 10)
    p.cyl("metal", (x, 0.905, z), 0.27, 0.02, "y", 10)


def build_shell(mats):
    p = Piece("RangerStation")
    H0 = F + H  # top of the walls
    p.bb("concrete", -W / 2 - 0.15, W / 2 + 0.15, 0, F - 0.01, -D / 2 - 0.15, D / 2 + 0.15)
    p.bb("floor", -2.3, 2.3, F - 0.01, F, -1.8, 1.8)
    for i in range(1, 7):  # board seams
        x = -2.3 + i * 4.6 / 7
        p.bb("black", x - 0.004, x + 0.004, F - 0.002, F + 0.002, -1.8, 1.8)
    wall = (-W / 2 + T, W / 2 - T)
    p.bb("siding", -W / 2, W / 2, F, H0, -D / 2, -D / 2 + T)  # back
    p.bb("siding", -W / 2, -W / 2 + T, F, H0, -D / 2 + T, D / 2)  # west
    # East wall, with a window over the radio desk (z -0.6..0.6, 1.35..2.0 above the floor).
    e0, e1 = W / 2 - T, W / 2
    p.bb("siding", e0, e1, F, H0, -D / 2 + T, -0.6)
    p.bb("siding", e0, e1, F, H0, 0.6, D / 2)
    p.bb("siding", e0, e1, F, F + 1.35, -0.6, 0.6)
    p.bb("siding", e0, e1, F + 2.0, H0, -0.6, 0.6)
    window(p, "x", -0.6, 0.6, F + 1.35, F + 2.0, e0, e1, "glass")
    # Front wall: window left of the door (x -1.85..-0.75), door gap x 0.325..1.275 up to 2.0.
    z0, z1 = D / 2 - T, D / 2
    p.bb("siding", -W / 2, -1.85, F, H0, z0, z1)
    p.bb("siding", -1.85, -0.75, F, F + 1.1, z0, z1)
    p.bb("siding", -1.85, -0.75, F + 1.9, H0, z0, z1)
    p.bb("siding", -0.75, 0.325, F, H0, z0, z1)
    p.bb("siding", 0.325, 1.275, F + 2.0, H0, z0, z1)
    p.bb("siding", 1.275, W / 2, F, H0, z0, z1)
    window(p, "z", -1.85, -0.75, F + 1.1, F + 1.9, z0, z1, "glass_lit")  # a light left on inside
    # Door casing (outside all round, inside on the latch side so the leaf can swing clear), sign, porch light.
    p.bb("dwood", 0.225, 0.325, F, F + 2.04, z1, z1 + 0.04)
    p.bb("dwood", 1.275, 1.375, F, F + 2.04, z1, z1 + 0.04)
    p.bb("dwood", 0.225, 1.375, F + 2.0, F + 2.1, z1, z1 + 0.04)
    p.bb("dwood", 0.225, 0.325, F, F + 2.04, z0 - 0.04, z0)
    p.bb("dwood", 0.225, 1.275, F + 2.0, F + 2.1, z0 - 0.04, z0)
    p.bb("dwood", -1.2, 1.2, F + 2.41, F + 2.79, z1 + 0.035, z1 + 0.085)
    p.bb("black", 0.66, 0.94, F + 2.18, F + 2.32, z1, z1 + 0.1)
    p.bb("lamp", 0.7, 0.9, F + 2.2, F + 2.3, z1 + 0.1, z1 + 0.12)
    for sx in (-1, 1):  # corner boards
        for sz in (-1, 1):
            cx, cz = sx * 2.5 + 0.04 * sx, sz * 2.0 + 0.04 * sz
            p.bb("dwood", cx - 0.07, cx + 0.07, F, H0, cz - 0.07, cz + 0.07)
    # Inside: skirting, ceiling and its beams.
    p.bb("dwood", wall[0], wall[1], F, F + 0.1, -D / 2 + T, -D / 2 + T + 0.02)
    p.bb("dwood", wall[0], wall[0] + 0.02, F, F + 0.1, -D / 2 + T, z0)
    p.bb("dwood", wall[1] - 0.02, wall[1], F, F + 0.1, -D / 2 + T, z0)
    p.bb("dwood", wall[0], 0.225, F, F + 0.1, z0 - 0.02, z0)
    p.bb("dwood", 1.375, wall[1], F, F + 0.1, z0 - 0.02, z0)
    p.bb("ceil", -2.4, 2.4, H0 - 0.1, H0, -1.9, 1.9)
    for x in (-2.0, 0.0, 2.0):
        p.bb("dwood", x - 0.07, x + 0.07, H0 - 0.24, H0 - 0.1, -1.78, 1.78)
    # Roof (tilted a little toward the porch) and the porch.
    p.box("roof", (0, H0 + 0.25, 0), (W + 0.8, 0.12, D + 1.2), rot=(0.12, 0, 0))
    p.bb("wood", -W / 2, W / 2, F - 0.1, F, D / 2, D / 2 + 1.6)
    for sx in (-1, 1):
        x = sx * 2.45
        p.bb("wood", x - 0.04, x + 0.04, F + 0.86, F + 0.94, D / 2, D / 2 + 1.6)
        p.bb("wood", x - 0.04, x + 0.04, F, F + 0.9, D / 2 + 1.52, D / 2 + 1.6)
        for z in (2.5, 2.9, 3.3):
            p.bb("wood", x - 0.015, x + 0.015, F, F + 0.88, z - 0.015, z + 0.015)
    # Radio mast with a red beacon, and the barrels east of the station.
    p.bb("concrete", -2.25, -1.95, 0, 0.12, -2.55, -2.25)
    p.cyl("metal", (-2.1, 6.0, -2.4), 0.07, 12, "y", 8)
    for y, ln in ((10.0, 1.4), (11.0, 0.9)):
        p.cyl("metal", (-2.1, y, -2.4), 0.025, ln, "x", 6)
    p.cyl("beacon", (-2.1, 12.1, -2.4), 0.1, 0.2, "y", 8)
    barrel(p, W / 2 + 0.8, -1.0)
    barrel(p, W / 2 + 0.8, -0.3)
    barrel(p, W / 2 + 1.5, -0.6, lying=True)
    p.build(mats)


# --- props ---------------------------------------------------------------------------------------------

def build_shelves(mats, rnd):
    p = Piece("shelves")
    for x in (-0.78, 0.78):
        p.bb("wood", x - 0.02, x + 0.02, 0, 2.1, -0.2, 0.2)
    p.bb("dwood", -0.78, 0.78, 0.05, 2.08, -0.2, -0.185)
    for y in (0.05, 0.6, 1.1, 1.6, 2.05):
        p.bb("wood", -0.8, 0.8, y - 0.02, y + 0.02, -0.2, 0.2)
    folders = ("fold1", "fold2", "fold3", "paper")
    for band, (base, top) in enumerate(((0.07, 0.58), (0.62, 1.08), (1.12, 1.58), (1.62, 2.03))):
        x, room = -0.74, top - base
        while x < 0.62:
            kind = rnd.choice(("box", "box", "book")) if band == 0 else rnd.choice(("folder", "folder", "folder", "book", "box"))
            if kind == "box":
                w, h = rnd.uniform(0.22, 0.34), rnd.uniform(0.22, min(0.32, room - 0.02))
                p.bb("cardboard", x, x + w, base, base + h, -0.15, 0.15)
                p.bb("paper", x + w * 0.25, x + w * 0.75, base + h * 0.4, base + h * 0.7, 0.15, 0.151)
                x += w + 0.02
            else:
                w = rnd.uniform(0.03, 0.055)
                h = rnd.uniform(0.28, min(0.4, room - 0.02)) if kind == "folder" else rnd.uniform(0.2, 0.3)
                lean = rnd.uniform(-0.05, 0.05) if rnd.random() < 0.15 else 0.0
                mat = rnd.choice(folders) if kind == "folder" else rnd.choice(("book", "fold2", "black", "fold3"))
                p.box(mat, (x + w / 2, base + h / 2, -0.02), (w, h, 0.27 if kind == "folder" else 0.22), rot=(0, 0, lean))
                x += w + 0.005
            if rnd.random() < 0.12:
                x += rnd.uniform(0.06, 0.16)  # a gap
    p.build(mats)


def build_cabinet(mats):
    p = Piece("cabinet")
    p.bb("metal", -0.4, 0.4, 0, 1.4, -0.25, 0.25)
    p.bb("steel", -0.41, 0.41, 1.4, 1.42, -0.26, 0.26)
    for col in (-1, 1):
        xc = col * 0.2
        for i in range(4):
            y0 = 0.04 + i * 0.335
            p.bb("metal", xc - 0.18, xc + 0.18, y0, y0 + 0.31, 0.25, 0.265)
            p.bb("steel", xc - 0.07, xc + 0.07, y0 + 0.2, y0 + 0.225, 0.265, 0.29)
            p.bb("paper", xc - 0.06, xc + 0.06, y0 + 0.08, y0 + 0.14, 0.265, 0.268)
    p.bb("black", -0.4, 0.4, 0, 0.03, -0.25, 0.25)
    p.build(mats)


def build_desk(mats, name, length, depth, yaw):
    """Top, legs and a drawer pedestal in a frame where the long side is x and the front +z, then turned by yaw."""
    p = Piece(name)
    p.yaw = yaw
    p.bb("wood", -length / 2, length / 2, 0.75, 0.80, -depth / 2, depth / 2)
    p.bb("dwood", -length / 2 + 0.02, length / 2 - 0.02, 0.69, 0.75, -depth / 2 + 0.02, depth / 2 - 0.02)
    for sx in (-1, 1):
        for sz in (-1, 1):
            cx, cz = sx * (length / 2 - 0.05), sz * (depth / 2 - 0.04)
            p.bb("dwood", cx - 0.025, cx + 0.025, 0, 0.69, cz - 0.025, cz + 0.025)
    x0 = length / 2 - 0.45
    p.bb("dwood", x0, length / 2 - 0.03, 0.06, 0.69, -depth / 2 + 0.03, depth / 2 - 0.03)
    for i in range(3):
        y0 = 0.09 + i * 0.2
        p.bb("wood", x0 + 0.02, length / 2 - 0.05, y0, y0 + 0.18, depth / 2 - 0.03, depth / 2 - 0.015)
        p.bb("steel", x0 + 0.17, x0 + 0.29, y0 + 0.12, y0 + 0.14, depth / 2 - 0.015, depth / 2 + 0.01)
    p.bb("dwood", -length / 2 + 0.05, x0 - 0.02, 0.15, 0.17, -depth / 2 + 0.04, -depth / 2 + 0.07)
    p.build(mats)


def build_table(mats):
    p = Piece("table")
    p.bb("wood", -0.6, 0.6, 0.75, 0.80, -0.4, 0.4)
    p.bb("dwood", -0.56, 0.56, 0.69, 0.75, -0.36, 0.36)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.bb("dwood", sx * 0.54 - 0.03, sx * 0.54 + 0.03, 0, 0.69, sz * 0.34 - 0.03, sz * 0.34 + 0.03)
    p.bb("dwood", -0.54, 0.54, 0.16, 0.19, -0.02, 0.02)
    p.build(mats)


def build_chair(mats):
    p = Piece("chair")
    p.bb("wood", -0.225, 0.225, 0.42, 0.46, -0.22, 0.22)
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.bb("dwood", sx * 0.19 - 0.02, sx * 0.19 + 0.02, 0, 0.42, sz * 0.19 - 0.02, sz * 0.19 + 0.02)
        p.bb("dwood", sx * 0.19 - 0.02, sx * 0.19 + 0.02, 0.46, 0.92, -0.21, -0.17)
    for y in (0.58, 0.7, 0.82):
        p.bb("wood", -0.19, 0.19, y, y + 0.08, -0.2, -0.18)
    p.bb("dwood", -0.19, 0.19, 0.14, 0.16, 0.17, 0.2)
    p.bb("dwood", -0.19, 0.19, 0.14, 0.16, -0.2, -0.17)
    p.build(mats)


def build_jacket(mats):
    """Draped over the chair back (centred on it): body, shoulders, hanging sleeves, collar and the CALLAN name tape on the +z face."""
    p = Piece("jacket")
    p.bb("jacket", -0.22, 0.22, 0.04, 0.54, -0.045, 0.045)
    p.bb("jacket", -0.24, 0.24, 0.50, 0.58, -0.05, 0.05)
    for sx in (-1, 1):
        p.bb("jacket", min(sx * 0.22, sx * 0.29), max(sx * 0.22, sx * 0.29), 0.14, 0.52, -0.04, 0.04)
    p.bb("dwood", -0.1, 0.1, 0.57, 0.62, -0.05, 0.05)
    p.bb("steel", -0.008, 0.008, 0.06, 0.5, 0.045, 0.052)
    p.bb("paper", 0.05, 0.15, 0.38, 0.42, 0.045, 0.05)
    p.build(mats)


def build_recorder(mats):
    """Reel-to-reel tape deck, 0.30 x 0.11 x 0.22, front +z, base at 0."""
    p = Piece("recorder")
    p.bb("radio", -0.15, 0.15, 0, 0.09, -0.11, 0.11)
    p.bb("metal", -0.14, 0.14, 0.09, 0.105, -0.10, 0.10)
    for x in (-0.06, 0.06):
        p.cyl("steel", (x, 0.112, 0.0), 0.045, 0.014, "y", 12)
        p.cyl("black", (x, 0.12, 0.0), 0.012, 0.012, "y", 8)
    for x in (-0.1, -0.055, -0.01, 0.035):
        p.bb("steel", x - 0.017, x + 0.017, 0.02, 0.05, 0.11, 0.118)
    p.bb("red", 0.075, 0.105, 0.02, 0.05, 0.11, 0.118)
    p.bb("led", 0.125, 0.14, 0.06, 0.07, 0.11, 0.115)
    p.build(mats)


def build_radio(mats):
    """Front +z (turned to face -x by yaw): display bezel sized for the 0.34 x 0.14 screen at x=+0.10, y=0.19."""
    p = Piece("radio")
    p.yaw = -math.pi / 2
    p.bb("black", -0.33, 0.33, 0, 0.02, -0.16, 0.16)
    p.bb("radio", -0.35, 0.35, 0.02, 0.34, -0.18, 0.17)
    p.bb("metal", -0.34, 0.34, 0.03, 0.33, 0.17, 0.18)
    cx, cy = 0.10, 0.19
    for x0, x1, y0, y1 in ((cx - 0.2, cx + 0.2, cy + 0.075, cy + 0.1), (cx - 0.2, cx + 0.2, cy - 0.1, cy - 0.075),
                           (cx - 0.2, cx - 0.175, cy - 0.075, cy + 0.075), (cx + 0.175, cx + 0.2, cy - 0.075, cy + 0.075)):
        p.bb("black", x0, x1, y0, y1, 0.17, 0.19)
    p.bb("black", cx - 0.175, cx + 0.175, cy - 0.075, cy + 0.075, 0.17, 0.172)
    for y in (0.12,):  # volume knob
        p.cyl("black", (-0.255, y, 0.195), 0.03, 0.03, "z", 10)
        p.cyl("steel", (-0.255, y, 0.212), 0.02, 0.008, "z", 8)
        p.bb("steel", -0.258, -0.252, y, y + 0.028, 0.208, 0.215)
    tune = Piece("radio_tune", parent=p, pivot=(-0.255, 0.25, 0.195))  # tuning knob: turns about its axle
    tune.cyl("black", (-0.255, 0.25, 0.195), 0.03, 0.03, "z", 10)
    tune.cyl("steel", (-0.255, 0.25, 0.212), 0.02, 0.008, "z", 8)
    tune.bb("steel", -0.258, -0.252, 0.25, 0.278, 0.208, 0.215)
    power = Piece("radio_power", parent=p, pivot=(-0.31, 0.1, 0.185))  # power toggle: tilts about its base
    power.cyl("steel", (-0.31, 0.1, 0.185), 0.012, 0.012, "z", 6)
    power.bb("steel", -0.314, -0.306, 0.1, 0.13, 0.18, 0.195)
    for i, x in enumerate((-0.19, -0.1, 0.0, 0.1, 0.2, 0.29)):  # push buttons
        p.bb("red" if i == 5 else "black", x - 0.022, x + 0.022, 0.035, 0.07, 0.18, 0.196)
    for x in (-0.22,):  # toggle switch
        p.cyl("steel", (x, 0.1, 0.185), 0.012, 0.012, "z", 6)
        p.bb("steel", x - 0.004, x + 0.004, 0.1, 0.13, 0.18, 0.195)
    p.bb("led", 0.3, 0.315, 0.3, 0.315, 0.18, 0.186)
    for i in range(6):  # speaker slots on top
        p.bb("black", -0.31 + i * 0.045, -0.285 + i * 0.045, 0.335, 0.34, -0.12, 0.1)
    for x in (-0.28, 0.28):  # carry handle
        p.bb("steel", x - 0.01, x + 0.01, 0.34, 0.4, -0.04, -0.02)
    p.bb("steel", -0.29, 0.29, 0.4, 0.42, -0.04, -0.02)
    p.box("steel", (0.3, 0.55, -0.12), (0.016, 0.42, 0.016), rot=(0, 0, -0.08))  # whip antenna
    for x in (-0.2, 0.2):  # rear sockets (they also keep the footprint centred)
        p.cyl("steel", (x, 0.17, -0.195), 0.02, 0.03, "z", 8)
    p.build(mats)


def build_breaker(mats):
    """Wall panel, front +z (turned to face +x by yaw). Lever pivot at y=0.42; indicator bezel at y=0.62, x=0."""
    p = Piece("breaker")
    p.yaw = math.pi / 2
    p.bb("metal", -0.25, 0.25, 0, 0.7, -0.05, 0.05)
    p.bb("radio", -0.23, 0.23, 0.03, 0.67, 0.05, 0.055)
    p.bb("paper", -0.12, 0.12, 0.5, 0.55, 0.055, 0.057)
    p.bb("red", -0.12, 0.12, 0.52, 0.535, 0.057, 0.058)
    p.cyl("black", (0, 0.62, 0.06), 0.03, 0.01, "z", 12)
    p.cyl("black", (0.14, 0.6, 0.06), 0.032, 0.012, "z", 12)
    p.cyl("paper", (0.14, 0.6, 0.067), 0.026, 0.002, "z", 12)
    p.bb("black", 0.125, 0.155, 0.598, 0.602, 0.0675, 0.0695)
    p.bb("black", -0.08, 0.08, 0.34, 0.5, 0.055, 0.065)
    for row, y in enumerate((0.12, 0.2)):
        for i in range(5):
            x = -0.16 + i * 0.08
            p.bb("black", x - 0.026, x + 0.026, y - 0.035, y + 0.035, 0.055, 0.07)
            up = (i + row) % 3 != 0
            p.bb("steel", x - 0.01, x + 0.01, y + (0.0 if up else -0.03), y + (0.03 if up else 0.0), 0.07, 0.08)
    for x in (-0.18, 0.18):  # conduit stubs out the back (they also keep the footprint centred)
        p.cyl("steel", (x, 0.1, -0.065), 0.02, 0.03, "z", 8)
    lever = Piece("brk_lever", parent=p, pivot=(0, 0.42, 0.065))
    lever.yaw = p.yaw
    lever.bb("red", -0.012, 0.012, 0.42 - 0.06, 0.42 + 0.06, 0.065, 0.075)
    lever.cyl("black", (0, 0.42 + 0.075, 0.07), 0.02, 0.02, "z", 8)
    lever.cyl("steel", (0, 0.42, 0.065), 0.016, 0.004, "z", 8)
    door = Piece("brk_door", parent=p, pivot=(-0.2, 0.05, 0.095))  # cover plate hinged on its left edge
    door.bb("metal", -0.2, 0.2, 0.05, 0.5, 0.092, 0.1)
    door.bb("steel", -0.206, -0.19, 0.05, 0.5, 0.09, 0.102)
    door.bb("black", 0.13, 0.17, 0.25, 0.3, 0.1, 0.115)
    p.build(mats)


def build_generator(mats):
    """Portable industrial generator: tubular cradle, recoil-start engine, alternator with a cooling fan,
    tank, muffler and a control panel on +z (where the player approaches). Footprint about 0.9 x 0.6."""
    p = Piece("generator")
    for sx in (-1, 1):
        for sz in (-1, 1):
            p.cyl("black", (sx * 0.4, 0.035, sz * 0.27), 0.04, 0.07, "y", 8)
            p.cyl("steel", (sx * 0.43, 0.4, sz * 0.3), 0.016, 0.66, "y", 6)
        p.cyl("steel", (0, 0.72, sx * 0.3), 0.016, 0.9, "x", 6)
        p.cyl("steel", (sx * 0.43, 0.72, 0), 0.016, 0.6, "z", 6)
        p.cyl("steel", (0, 0.1, sx * 0.3), 0.016, 0.9, "x", 6)
        p.cyl("steel", (sx * 0.38, 0.1, 0), 0.016, 0.6, "z", 6)
    for sz in (-1, 1):  # two wheels on the fan side
        p.cyl("black", (0.4, 0.075, sz * 0.27), 0.075, 0.04, "z", 10)
    p.bb("metal", -0.3, 0.3, 0.07, 0.11, -0.2, 0.2)
    eng = Piece("gen_engine", parent=p)
    eng.bb("olive", -0.4, 0.0, 0.12, 0.5, -0.19, 0.19)  # engine shroud
    for i in range(6):  # cooling vents, front and back
        for z in (0.19, -0.19):
            eng.bb("black", -0.38 + i * 0.06, -0.345 + i * 0.06, 0.4, 0.47, z - 0.004, z + 0.004)
    eng.cyl("steel", (-0.42, 0.31, 0), 0.1, 0.05, "x", 12)  # recoil starter and its pull handle
    eng.cyl("black", (-0.42, 0.31, 0), 0.075, 0.056, "x", 12)
    eng.cyl("olive", (0.18, 0.31, 0), 0.19, 0.36, "x", 14)  # alternator barrel with ribs
    for x in (0.08, 0.14, 0.2, 0.26):
        eng.cyl("metal", (x, 0.31, 0), 0.195, 0.015, "x", 14)
    eng.bb("olive", -0.26, 0.1, 0.5, 0.64, -0.14, 0.14)  # fuel tank, gauge window and filler cap
    eng.bb("led", -0.2, -0.14, 0.52, 0.6, 0.14, 0.145)
    eng.cyl("black", (-0.1, 0.65, 0), 0.04, 0.025, "y", 10)
    eng.cyl("metal", (0.2, 0.585, 0), 0.055, 0.3, "x", 10)  # muffler, tailpipe, heat shield
    eng.cyl("metal", (0.38, 0.585, 0), 0.025, 0.1, "x", 8)
    eng.bb("steel", 0.06, 0.34, 0.65, 0.655, -0.07, 0.07)
    eng.bb("black", -0.30, 0.12, 0.2, 0.52, 0.19, 0.27)  # control box on +z, items on its face
    eng.bb("radio", -0.28, 0.1, 0.22, 0.5, 0.27, 0.272)
    eng.cyl("black", (-0.2, 0.43, 0.276), 0.03, 0.012, "z", 12)  # indicator bezel (ChapterThree's lamp sits in it)
    eng.cyl("black", (-0.06, 0.43, 0.276), 0.034, 0.012, "z", 12)  # voltmeter
    eng.cyl("paper", (-0.06, 0.43, 0.283), 0.027, 0.002, "z", 12)
    eng.bb("black", -0.075, -0.045, 0.428, 0.432, 0.2845, 0.2865)
    eng.bb("black", -0.1, 0.1, 0.226, 0.244, 0.271, 0.274)  # choke slot: RUN on the left, START on the right
    for x in (-0.2, -0.12):  # outlets
        eng.bb("black", x - 0.03, x + 0.03, 0.26, 0.33, 0.272, 0.284)
        for dx in (-0.01, 0.01):
            eng.bb("steel", x + dx - 0.003, x + dx + 0.003, 0.285, 0.31, 0.284, 0.286)
    for x in (-0.03, 0.05):  # breaker rockers
        eng.bb("black", x - 0.018, x + 0.018, 0.27, 0.32, 0.272, 0.282)
        eng.bb("steel", x - 0.012, x + 0.012, 0.29, 0.305, 0.282, 0.292)
    for r in (0.19, 0.11):  # fan guard rings
        eng.cyl("steel", (0.425, 0.31, 0), r, 0.01, "x", 14)
    fan = Piece("gen_fan", parent=eng, pivot=(0.4, 0.31, 0))
    for i in range(6):  # blades
        a = i * math.tau / 6
        fan.box("black", (0.4, 0.31 + 0.07 * math.cos(a), 0.07 * math.sin(a)), (0.012, 0.14, 0.04), rot=(a, 0, 0))
    fan.cyl("steel", (0.4, 0.31, 0), 0.03, 0.03, "x", 8)
    fuel = Piece("gen_fuel", parent=eng, pivot=(0.04, 0.43, 0.276))  # fuel valve: a pointer knob, turned a quarter
    fuel.cyl("steel", (0.04, 0.43, 0.276), 0.022, 0.012, "z", 10)
    fuel.bb("red", 0.036, 0.044, 0.43, 0.46, 0.283, 0.29)
    choke = Piece("gen_choke", parent=eng, pivot=(-0.06, 0.235, 0.28))  # slides +0.12 in x to START
    choke.bb("red", -0.078, -0.042, 0.22, 0.25, 0.272, 0.29)
    cord = Piece("gen_cord", parent=eng, pivot=(-0.47, 0.31, 0))  # recoil handle: the rope runs back inside the housing
    cord.bb("red", -0.485, -0.455, 0.29, 0.33, -0.06, 0.06)
    cord.cyl("black", (-0.34, 0.31, 0), 0.006, 0.25, "x", 4)
    p.build(mats)


def build_props(mats):
    rnd = random.Random(7)
    build_shelves(mats, rnd)
    build_cabinet(mats)
    build_desk(mats, "desk_radio", 1.5, 0.56, -math.pi / 2)
    build_desk(mats, "desk_window", 1.4, 0.55, math.pi)
    build_table(mats)
    build_chair(mats)
    build_jacket(mats)
    build_recorder(mats)
    build_radio(mats)
    build_breaker(mats)
    build_generator(mats)


# --- running -------------------------------------------------------------------------------------------

def reset():
    for data in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.collections, bpy.data.images):
        for item in list(data):
            data.remove(item)


def bounds(objects):
    pts, tris = [], 0
    for o in objects:
        if o.type != "MESH":
            continue
        o.data.calc_loop_triangles()
        tris += len(o.data.loop_triangles)
        pts += [o.matrix_world @ v.co for v in o.data.vertices]
    lo = Vector(tuple(min(p[i] for p in pts) for i in range(3)))
    hi = Vector(tuple(max(p[i] for p in pts) for i in range(3)))
    return tris, lo, hi


def run(stem, build, names):
    blend = os.path.join(HERE, stem + ".blend")
    glb = os.path.join(ROOT, "public", "models", stem + ".glb")
    existing = [x for x in (blend, glb) if os.path.exists(x)]
    if existing and not FORCE:
        raise FileExistsError("refusing to overwrite (pass -- --force): " + ", ".join(existing))
    reset()
    build(make_materials())
    bpy.context.view_layer.update()
    tris, lo, hi = bounds(list(bpy.context.scene.objects))
    print(f"BUILT {stem}: tris={tris} size={tuple(round(v, 3) for v in (hi - lo))} min={tuple(round(v, 3) for v in lo)}")
    os.makedirs(os.path.dirname(glb), exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=blend)
    bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", export_apply=True, export_yup=True)
    reset()
    bpy.ops.import_scene.gltf(filepath=glb)
    got = {o.name for o in bpy.context.scene.objects}
    missing = [n for n in names if n not in got]
    assert not missing, f"missing nodes after export: {missing}"
    t2, glo, ghi = bounds(list(bpy.context.scene.objects))
    assert t2 == tris, f"triangles {tris} -> {t2}"
    print(f"  re-import ok: bytes={os.path.getsize(glb)} size={tuple(round(v, 3) for v in (ghi - glo))}")
    return stem, tris, os.path.getsize(glb)


def main():
    out, failed = [], False
    jobs = (("ranger_station", build_shell, ["RangerStation"]),
            ("ranger_props", build_props, ["shelves", "cabinet", "desk_radio", "desk_window", "table", "chair", "radio",
                                           "breaker", "brk_lever", "brk_door", "radio_tune", "radio_power", "generator", "gen_engine",
                                           "gen_fan", "gen_fuel", "gen_choke", "gen_cord"]))
    for stem, build, names in jobs:
        try:
            out.append(run(stem, build, names))
        except Exception:
            traceback.print_exc()
            failed = True
    print("\n=== RANGER STATION REPORT ===")
    for stem, tris, size in out:
        print(f"OK {stem}: tris={tris} glb={size}B")
    if failed:
        sys.exit(1)


main()
