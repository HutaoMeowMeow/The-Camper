"""Trail sign kit: thick signpost and arrow-shaped planks (props.js signpost()).

Run headless from the project root:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets/models/blender/generate_signs.py [-- --force]

Writes kit_signs.blend and public/models/kit_signs.glb with named pieces:
  Sign_Post          1.8 m square-ish post, chamfered top, cracks, ground dirt
  Plank_Camp         arrow plank, faded paint, CAMP lettering (the plank toward camp; carries the blaze in-game)
  Plank_OldCamp      scorched plank with half-burnt lettering (points west to the old camp)
  Plank_Faded        old plank, paint gone, no lettering
  Plank_Burnt        black scorched plank with a broken end (Chapter One south post, Chapter Two lake post)
Planks run along X with the arrow at +X, 0.85 m long, 0.15 m tall, 3.2 cm thick, centred on the origin.
"""
import math
import os
import sys
import traceback

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_common as bc  # noqa: E402

pack = bc.pack
MeshBuilder, move, rot = bc.MeshBuilder, bc.move, bc.rot

PL, PH, PT = 0.85, 0.15, 0.032  # plank length, height, thickness


def plank(b, mat, seed, burnt=False, droop_end=0.0):
    """Arrow plank: loft of rounded-rectangle rings along X, tapering to the tip, slightly uneven by hand."""
    stations = [(-PL / 2, 0.94), (-PL / 2 + 0.012, 1.0), (0.12, 1.0), (PL / 2 - 0.13, 1.0), (PL / 2 - 0.07, 0.6), (PL / 2 - 0.012, 0.16)]
    if burnt:  # jagged, partly burnt-away end instead of a clean point
        stations = [(-PL / 2, 0.85), (-PL / 2 + 0.012, 0.95), (0.1, 0.9), (0.24, 0.62), (0.31, 0.78), (0.36, 0.38), (0.39, 0.5)]
    rings = []
    for i, (x, h) in enumerate(stations):
        hh = PH * h * (1 + 0.03 * math.sin(seed + i * 2.1))
        tt = PT * (1 - 0.05 * (i == 0))
        rings.append([(x, pz, py) for py, pz in bc.rrect(hh, tt, 0.006, 2)])
        if droop_end and x > 0:
            rings[-1] = [(x, py, pz - droop_end * (x / (PL / 2)) ** 2) for _, py, pz in rings[-1]]
    b.loft(rings, mat)


def nail(b, x, y, z, side, mat):
    b.tube((x, y, z), (x, y + side * 0.006, z), 0.009, 6, mat)


def add_text(host, body, size, x, y, z, mat, flip=False, extrude=0.0035):
    """Raised block lettering (Blender text -> mesh) joined into `host`; flip=True mirrors it onto the back face."""
    curve = bpy.data.curves.new("txt", "FONT")
    curve.body = body
    curve.size = size
    curve.extrude = extrude
    curve.resolution_u = 2  # coarse font curves: about a quarter of the default triangles
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    ob = bpy.data.objects.new("txt", curve)
    bpy.context.scene.collection.objects.link(ob)
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    bpy.ops.object.convert(target="MESH")
    ob = bpy.context.view_layer.objects.active
    ob.rotation_euler = (math.pi / 2, 0, math.pi if flip else 0)  # text lies in XY: stand it up on the plank face
    if flip:
        ob.rotation_euler = (math.pi / 2, 0, math.pi)
    ob.location = (x, z, y)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    ob.data.materials.clear()
    ob.data.materials.append(mat)
    # Extruded letters need a consistent outward winding for the island check; fix normals per island.
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    host.select_set(True)
    ob.select_set(True)
    bpy.context.view_layer.objects.active = host
    bpy.ops.object.join()
    host["lettered"] = True


def build_signs(k):
    wood = k.mat("Wood", (0.36, 0.25, 0.14), 0.92)
    dark = k.mat("WoodDark", (0.2, 0.135, 0.075), 0.95)
    paint = k.mat("Paint", (0.62, 0.6, 0.52), 0.85)
    char = k.mat("Charred", (0.07, 0.055, 0.045), 0.95)
    steel = k.mat("NailSteel", (0.25, 0.24, 0.23), 0.6, 0.5)
    crack = k.mat("Crack", (0.03, 0.02, 0.012), 1.0)

    b = MeshBuilder()  # post: 16 cm, bevelled, top sawn at a slope and capped
    b.rbox(0.16, 0.15, 1.78, 0.03, 0.012, dark, top=0.96)
    b.rbox(0.19, 0.18, 0.05, 0.035, 0.012, dark, z0=1.78)  # cap
    for j, (a, z0) in enumerate(((0.3, 0.2), (2.1, 0.9), (4.2, 1.3))):  # weathering splits
        d = Vector((math.cos(a), math.sin(a), 0))
        b.box(d * 0.081 + Vector((0, 0, z0)), d * 0.081 + Vector((0, 0, z0 + 0.36)), d, 0.012, 0.003, crack)
    k.add("Post", b, math.radians(40))

    def plank_piece(name, mat, seed, burnt=False, droop=0.0, text=None, text_mat=None):
        b = MeshBuilder()
        plank(b, mat, seed, burnt, droop)
        for x in (-PL / 2 + 0.05, -PL / 2 + 0.13):  # nails through the plank into the post
            for side in (1, -1):
                nail(b, x, side * PT / 2, 0.03 * (1 if x > -PL / 2 + 0.1 else -1), side, steel)
        for s in (1, -1):  # cracks along the grain
            b.box((-0.3 + seed * 0.02, s * PT / 2, 0.02 * s), (0.1 + seed * 0.02, s * PT / 2, 0.03 * s), (0, s, 0), 0.006, 0.002, crack)
        host = k.add(name, b, math.radians(40))
        if text:
            for flip, z in ((False, -PT / 2 + 0.001),):  # front face only: the back is never read
                add_text(host, text[0], text[1], text[2], 0.0, z, text_mat, flip)
        return host

    plank_piece("Plank_Camp", wood, 1.0, text=("CAMP", 0.07, -0.05), text_mat=paint)
    plank_piece("Plank_OldCamp", char, 2.0, burnt=True, text=("OLD CA", 0.052, -0.1), text_mat=paint)
    plank_piece("Plank_Faded", dark, 3.0)
    plank_piece("Plank_Burnt", char, 4.0, burnt=True)
    # Lay the pieces out side by side so they do not overlap in the file.
    for i, o in enumerate(k.meshes()):
        o.location = (0.0, 0.0, 0.0)
    offsets = {"Sign_Post": (0, 0, 0), "Sign_Plank_Camp": (1.0, 0, 0.1), "Sign_Plank_OldCamp": (1.0, 0.5, 0.1),
               "Sign_Plank_Faded": (1.0, 1.0, 0.1), "Sign_Plank_Burnt": (1.0, 1.5, 0.1)}
    for o in k.meshes():
        o.data.transform(move(*offsets[o.name]))
        o.data.update()


def main():
    try:
        weather = dict(ao=0.5, dirt=0.55, dirt_h=0.3, wear=0.45, mottle=0.4, seed=5.0)
        r = bc.run("kit_signs", "KitSigns", "Sign", build_signs, ((1.0, 1.4, 0.1), (1.6, 2.2, 2.2)), weather, join=False)
        print(f"OK   kit_signs: tris={r['tris']} materials={len(r['materials'])} objects={r['objects']} size={tuple(round(x, 2) for x in r['dims'])}")
    except Exception:
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
