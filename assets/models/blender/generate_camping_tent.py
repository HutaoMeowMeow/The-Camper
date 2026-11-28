"""Procedural camping tent for the forest horror game.

Run headless from the project root:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets/models/blender/generate_camping_tent.py [-- --force]

Writes assets/models/blender/camping_tent.blend and public/models/camping_tent.glb,
refusing to overwrite either unless --force is passed, then re-imports the GLB to verify it.

Conventions (match src/world/models.js): metres, origin at the centre of the footprint on the
ground, entrance facing glTF +Z (Blender -Y). Geometry is built straight in world space, so every
object transform is identity.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
BLEND_PATH = os.path.join(HERE, "camping_tent.blend")
GLB_PATH = os.path.join(ROOT, "public", "models", "camping_tent.glb")
FORCE = "--force" in (sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])

TAU = math.tau
W = 0.85        # half-width at the ground
L = 1.1         # half-length (entrance at -L)
H = 1.2         # ridge height
SAG = 0.06      # how far the side panels slump inward between pegs
HEM_LIFT = 0.035  # the hem scallops up between pegs
LINER_GAP = 0.012
POLE_Y = L - 0.07  # inside the rear wall's inward sag
V_ROWS = [0.0, 0.3, 0.6, 0.86, 0.93, 1.0]  # ridge -> ground; the last band is the muddy hem
U_COLS = [i / 6 for i in range(7)]          # front -> back; pegs/seams at 0, 1/3, 2/3, 1


def newell(points):
    n = Vector()
    for i, a in enumerate(points):
        b = points[(i + 1) % len(points)]
        n.x += (a.y - b.y) * (a.z + b.z)
        n.y += (a.z - b.z) * (a.x + b.x)
        n.z += (a.x - b.x) * (a.y + b.y)
    return n


class MeshBuilder:
    """Collects faces in world space; each face is wound to agree with a hint direction."""

    def __init__(self):
        self.verts, self.faces, self.mats, self.smooth = [], [], [], []

    def v(self, p):
        self.verts.append(Vector(p))
        return len(self.verts) - 1

    def face(self, idx, hint, mat, smooth=False):
        if newell([self.verts[i] for i in idx]).dot(Vector(hint)) < 0:
            idx = idx[::-1]
        self.faces.append(tuple(idx))
        self.mats.append(mat)
        self.smooth.append(smooth)

    def surface(self, rows, hint, mat_for_band):
        """Quad grid over rows of points; a single-point first row becomes a triangle fan."""
        ids = [[self.v(p) for p in row] for row in rows]
        for r in range(len(rows) - 1):
            mat = mat_for_band(r)
            if len(ids[r]) == 1:
                for c in range(len(ids[r + 1]) - 1):
                    self.face([ids[r][0], ids[r + 1][c], ids[r + 1][c + 1]], hint, mat, True)
                continue
            for c in range(len(ids[r]) - 1):
                self.face([ids[r][c], ids[r][c + 1], ids[r + 1][c + 1], ids[r + 1][c]], hint, mat, True)

    def box(self, a, b, up, width, thick, mat, below=0.0):
        """Flat strip from a to b lying on a surface whose normal is `up`."""
        a, b, up = Vector(a), Vector(b), Vector(up)
        d = (b - a).normalized()
        n = (up - d * up.dot(d)).normalized()
        s = d.cross(n)
        c = {(i, j, k): self.v(p + s * sj * width / 2 + n * nk)
             for i, p in enumerate((a, b)) for j, sj in enumerate((-1, 1)) for k, nk in enumerate((-below, thick))}
        self.face([c[0, 0, 0], c[0, 1, 0], c[0, 1, 1], c[0, 0, 1]], -d, mat)
        self.face([c[1, 0, 0], c[1, 1, 0], c[1, 1, 1], c[1, 0, 1]], d, mat)
        self.face([c[0, 0, 0], c[1, 0, 0], c[1, 0, 1], c[0, 0, 1]], -s, mat)
        self.face([c[0, 1, 0], c[1, 1, 0], c[1, 1, 1], c[0, 1, 1]], s, mat)
        self.face([c[0, 0, 0], c[1, 0, 0], c[1, 1, 0], c[0, 1, 0]], -n, mat)
        self.face([c[0, 0, 1], c[1, 0, 1], c[1, 1, 1], c[0, 1, 1]], n, mat)

    def strip_path(self, points, up, width, thick, mat):
        for a, b in zip(points, points[1:]):
            self.box(a, b, up, width, thick, mat, below=0.003)

    def tube(self, a, b, r1, r2, sides, mat, caps=True):
        """Cylinder or (r2 == 0) cone from a to b."""
        a, b = Vector(a), Vector(b)
        d = (b - a).normalized()
        s = d.cross(Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))).normalized()
        t = d.cross(s)
        radial = [s * math.cos(k * TAU / sides) + t * math.sin(k * TAU / sides) for k in range(sides)]
        ring_a = [self.v(a + r * r1) for r in radial]
        ring_b = [self.v(b + r * r2) for r in radial] if r2 > 0 else None
        tip = self.v(b) if r2 == 0 else None
        for k in range(sides):
            k2 = (k + 1) % sides
            hint = radial[k] + radial[k2]
            if tip is not None:
                self.face([ring_a[k], ring_a[k2], tip], hint, mat, True)
            else:
                self.face([ring_a[k], ring_a[k2], ring_b[k2], ring_b[k]], hint, mat, True)
        if caps:
            self.face(ring_a, -d, mat)
            if ring_b:
                self.face(ring_b, d, mat)

    def build(self, name, materials, parent):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata([tuple(v) for v in self.verts], [], self.faces)
        mesh.validate()
        assert len(mesh.polygons) == len(self.faces), f"{name}: validate() dropped faces"
        for m in materials:
            mesh.materials.append(m)
        mesh.polygons.foreach_set("material_index", self.mats)
        mesh.polygons.foreach_set("use_smooth", self.smooth)
        mesh.update()
        ob = bpy.data.objects.new(name, mesh)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent = parent
        return ob


def material(name, rgb, roughness, metallic=0.0):
    """Principled BSDF with plain values only, so it exports cleanly as glTF PBR."""
    m = bpy.data.materials.new(name)
    if m.node_tree is None:  # Blender < 5 needs nodes switched on explicitly
        m.use_nodes = True
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    m.diffuse_color = (*rgb, 1.0)
    m.use_backface_culling = True  # exported as single-sided; the inner liner covers the inside
    return m


# --- shape functions ---------------------------------------------------------------------------

def panel_point(side, u, v):
    """Point on a side panel: u runs front->back, v ridge->ground, side is -1 or +1."""
    y = -L + 2 * L * u
    ridge = Vector((0, y, H))
    ground = Vector((side * W, y, HEM_LIFT * abs(math.sin(math.pi * u * 3))))
    out = Vector((side * H, 0, W)).normalized()
    return ridge.lerp(ground, v) - out * SAG * math.sin(math.pi * u) * math.sin(math.pi * v)


def panel_out(side):
    return Vector((side * H, 0, W)).normalized()


def triangle_rows(apex, base_left, base_right, cols, offset):
    """Rows for a triangular wall: the apex, then one row per V_ROWS step, shaped by offset(s, v)."""
    rows = [[apex]]
    for v in V_ROWS[1:]:
        left, right = apex.lerp(base_left, v), apex.lerp(base_right, v)
        rows.append([left.lerp(right, c / (cols - 1)) + offset(c / (cols - 1), v) for c in range(cols)])
    return rows


def fabric_surface(builder, rows, out, hem=True):
    """Outer skin (fabric, muddy hem) plus a dark inner liner just inside it."""
    hem_band = len(V_ROWS) - 2
    builder.surface(rows, out, lambda r: 2 if hem and r == hem_band else 0)
    inner = [[p - out * LINER_GAP for p in row] for row in rows]
    builder.surface(inner, -out, lambda r: 1)


def stake(builder, x, y, away, mat):
    """Steel peg leaning away from the tent with a hooked head; mostly buried."""
    top = Vector((x, y, 0.07))
    bottom = top + Vector((-away.x * 0.06, -away.y * 0.06, -0.24))
    builder.tube(top, bottom, 0.008, 0.004, 4, mat)
    builder.box(top, top + away * 0.05, Vector((0, 0, 1)), 0.014, 0.008, mat)
    return top


def main():
    existing = [p for p in (BLEND_PATH, GLB_PATH) if os.path.exists(p)]
    if existing and not FORCE:
        print("REFUSING to overwrite (pass -- --force):", *existing, sep="\n  ")
        sys.exit(1)

    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)

    # Linear-space colours chosen for low moonlight: the fabric is a faded rust that reads warm in a
    # flashlight beam without glowing, the inside is near-black, and the ropes are pale on purpose so
    # the beam catches them before the player trips.
    fabric = material("Tent_Fabric", (0.28, 0.075, 0.032), 0.88)
    liner = material("Tent_Liner", (0.022, 0.019, 0.017), 0.95)
    mud = material("Tent_MudHem", (0.055, 0.042, 0.028), 0.97)
    seam = material("Tent_SeamTape", (0.11, 0.032, 0.018), 0.8)
    zipper = material("Tent_Zipper", (0.018, 0.018, 0.02), 0.45, 0.3)
    pole = material("Tent_PoleAluminium", (0.34, 0.35, 0.37), 0.4, 0.4)  # low metallic: no env map in game
    rope = material("Tent_GuyRope", (0.42, 0.37, 0.27), 0.95)
    steel = material("Tent_StakeSteel", (0.09, 0.09, 0.1), 0.55, 0.5)
    ground = material("Tent_Groundsheet", (0.028, 0.034, 0.04), 0.9)

    root = bpy.data.objects.new("CampingTent", None)
    bpy.context.scene.collection.objects.link(root)
    root.empty_display_size = 0.5

    # Fabric: two sagging side panels, the rear wall, the closed left door flap and the right flap
    # rolled up and tied back, leaving a dark opening into the tent.
    fab = MeshBuilder()
    for side in (-1, 1):
        rows = [[panel_point(side, u, v) for u in U_COLS] for v in V_ROWS]
        fabric_surface(fab, rows, panel_out(side))
    apex_back, apex_front = Vector((0, L, H)), Vector((0, -L, H))
    fabric_surface(fab, triangle_rows(apex_back, Vector((-W, L, 0)), Vector((W, L, 0)), 5,
                                      lambda s, v: Vector((0, -0.035 * math.sin(math.pi * s) * math.sin(math.pi * v), 0))),
                   Vector((0, 1, 0)))

    def flap_offset(s, v):  # bellies outward and hangs loose at the unzipped corner
        return Vector((0.04 * v * v * s, -0.045 * math.sin(math.pi * s) * math.sin(math.pi * v) - 0.1 * v * v * s, 0))
    flap_rows = triangle_rows(apex_front, Vector((-W, -L, 0)), Vector((0, -L, 0)), 4, flap_offset)
    fabric_surface(fab, flap_rows, Vector((0, -1, 0)))

    edge_a, edge_b = apex_front, Vector((W, -L, 0))
    roll_a = edge_a.lerp(edge_b, 0.12) + Vector((0.03, -0.045, 0))
    roll_b = edge_a.lerp(edge_b, 0.82) + Vector((0.03, -0.045, 0))
    fab.tube(roll_a, roll_b, 0.045, 0.045, 8, 0)
    fab.build("Tent_Fabric", [fabric, liner, mud], root)

    # Seams: ridge tape, panel edge tape, vertical panel joins, the zipper and its pull, tie-backs.
    sm = MeshBuilder()
    sm.box((0, -L - 0.01, H - 0.004), (0, L + 0.01, H - 0.004), (0, 0, 1), 0.06, 0.012, 0)
    for side in (-1, 1):
        out = panel_out(side)
        for y in (-L, L):
            sm.box((0, y, H), (side * W, y, 0), out, 0.035, 0.008, 0, below=0.003)
        for u in (1 / 3, 2 / 3):
            sm.strip_path([panel_point(side, u, v) for v in V_ROWS], out, 0.025, 0.007, 0)
    sm.strip_path([row[-1] for row in flap_rows[1:]], Vector((0, -1, 0)), 0.03, 0.009, 1)
    pull = flap_rows[3][-1]
    sm.box(pull, pull + Vector((0, -0.005, -0.06)), Vector((0, -1, 0)), 0.015, 0.006, 1)
    for k in (0.3, 0.7):
        c = roll_a.lerp(roll_b, k)
        d = (roll_b - roll_a).normalized()
        sm.tube(c - d * 0.015, c + d * 0.015, 0.05, 0.05, 8, 0)
    sm.build("Tent_Seams", [seam, zipper], root)

    # Poles: front and rear uprights just inside the walls, the ridge pole, spiked tips.
    pl = MeshBuilder()
    for y in (-POLE_Y, POLE_Y):
        pl.tube((0, y, 0), (0, y, H + 0.09), 0.016, 0.016, 8, 0)
        pl.tube((0, y, H + 0.09), (0, y, H + 0.15), 0.009, 0, 6, 0)
    pl.tube((0, -POLE_Y, H - 0.035), (0, POLE_Y, H - 0.035), 0.014, 0.014, 6, 0)
    pl.build("Tent_Poles", [pole], root)

    # Guylines: one off each pole tip, two per side panel off the seam joins, plus short peg loops at
    # every hem peg. Each line ends at a stake; long lines carry a tensioner.
    gl = MeshBuilder()
    lines = []
    for sy in (-1, 1):
        lines.append((Vector((0, sy * POLE_Y, H + 0.11)), Vector((0, sy * (L + 1.15), 0)), Vector((0, sy, 0)), True))
    for side in (-1, 1):
        for u in (1 / 3, 2 / 3):
            anchor = panel_point(side, u, 0.6)
            gl.box(anchor, anchor + Vector((0, 0, -0.05)), panel_out(side), 0.03, 0.012, 0)  # sewn loop
            lines.append((anchor, Vector((side * (W + 0.85), anchor.y, 0)), Vector((side, 0, 0)), True))
        for u in (0, 1 / 3, 2 / 3, 1):
            hem = panel_point(side, u, 1.0)
            lines.append((hem + Vector((0, 0, 0.01)), Vector((side * (W + 0.16), hem.y, 0)), Vector((side, 0, 0)), False))
    for start, peg_at, away, tensioner in lines:
        top = stake(gl, peg_at.x, peg_at.y, away, 1)
        gl.tube(start, top, 0.006, 0.006, 4, 0, caps=False)
        if tensioner:
            p = start.lerp(top, 0.78)
            gl.box(p - (top - start).normalized() * 0.025, p + (top - start).normalized() * 0.025,
                   Vector((0, 0, 1)), 0.018, 0.006, 1)
    gl.build("Tent_Guylines", [rope, steel], root)

    # Groundsheet: visible through the open flap and as a lip at the entrance.
    gs = MeshBuilder()
    corners = [gs.v(p) for p in ((-W + 0.03, -L - 0.06, 0.012), (W - 0.03, -L - 0.06, 0.012),
                                 (W - 0.03, L - 0.02, 0.012), (-W + 0.03, L - 0.02, 0.012))]
    gs.face(corners, (0, 0, 1), 0)
    gs.build("Tent_Groundsheet", [ground], root)

    # Everything was built in world space, but apply transforms anyway so the file stays clean if the
    # script is edited to place parts with object transforms.
    meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    for o in bpy.context.scene.objects:
        o.select_set(o in meshes)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)

    def tri_count(objs):
        total = 0
        for o in objs:
            o.data.calc_loop_triangles()
            total += len(o.data.loop_triangles)
        return total

    built_tris = tri_count(meshes)
    built_mats = sorted({m.name for o in meshes for m in o.data.materials if m})
    print(f"BUILT objects={len(meshes)} tris={built_tris} materials={built_mats}")

    os.makedirs(os.path.dirname(GLB_PATH), exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0  # no .blend1 backup next to the asset
    bpy.ops.wm.save_as_mainfile(filepath=BLEND_PATH)
    bpy.ops.export_scene.gltf(filepath=GLB_PATH, export_format="GLB", export_apply=True, export_yup=True)

    # Verify: wipe the scene, import the GLB back and compare against what was built.
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob)
    for me in list(bpy.data.meshes):
        bpy.data.meshes.remove(me)
    for m in list(bpy.data.materials):
        bpy.data.materials.remove(m)
    bpy.ops.import_scene.gltf(filepath=GLB_PATH)
    imported = [o for o in bpy.context.scene.objects if o.type == "MESH"]
    points = [o.matrix_world @ v.co for o in imported for v in o.data.vertices]
    lo = Vector(tuple(min(c[i] for c in points) for i in range(3)))
    hi = Vector(tuple(max(c[i] for c in points) for i in range(3)))
    got_tris = tri_count(imported)
    got_mats = sorted({m.name for o in imported for m in o.data.materials if m})
    print(f"VERIFY objects={len(imported)} tris={got_tris} materials={got_mats}")
    print(f"VERIFY bounds min={tuple(round(x, 3) for x in lo)} max={tuple(round(x, 3) for x in hi)}")
    assert len(imported) == len(meshes), "mesh count changed through export"
    assert got_tris == built_tris, f"triangle count changed: {built_tris} -> {got_tris}"
    assert got_mats == built_mats, f"materials changed: {built_mats} -> {got_mats}"
    assert abs(lo.z) < 0.25 and abs(hi.z - (H + 0.15)) < 0.01, "origin/height not as expected"
    print("VERIFY OK", BLEND_PATH, GLB_PATH, sep="\n  ")


main()
