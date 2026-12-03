"""Shared Blender pipeline for the environment assets (Phase 0).

Import from a generator run headless by Blender:
    sys.path.insert(0, HERE); import bl_common as bc

- weather(): bakes ambient occlusion, ground dirt, edge wear, mottling, moss, soot and rust into a vertex
  colour layer (COLOR_0 in the GLB). The glTF viewer multiplies it into the base colour, so it only
  darkens or tints: base colours are therefore authored a little brighter than the final look.
- merge(): joins static meshes (one GLB primitive per material) while keeping named pieces apart.
- flatten(): bakes each face's material base colour into the vertex colours (per corner) and swaps in one shared
  white material, so a piece exports as one GLB primitive (one draw call). Emissive, transparent and glass
  materials are kept.
- run(): the camping pack build/validate/export pipeline with vertex colours enabled.
"""
import math
import os
import sys

import bpy
import bmesh
from mathutils import Vector, noise
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import generate_camping_pack as pack  # noqa: E402  (importable: its main() is guarded)

pack.EXPORT_OPTS.update(export_vertex_color="ACTIVE")
MeshBuilder, Kit, material, rot, move, rrect, circle = (pack.MeshBuilder, pack.Kit, pack.material, pack.rot,
                                                         pack.move, pack.rrect, pack.circle)

KINDS = {  # material-name keyword -> weathering kind
    "metal": ("steel", "metal", "iron", "chrome", "nail", "bolt", "rust", "screw"),
    "rock": ("rock", "stone", "gravel"),
    "fabric": ("canvas", "fabric", "cloth", "nylon", "tarp", "towel", "shirt", "tent"),
    "wood": ("wood", "bark", "log", "plank", "timber", "post", "board", "oar", "hull", "rib", "keel", "seat", "ring"),
    "paint": ("paint", "body", "bumper"),
}


def kind_of(mat_name):
    n = mat_name.lower()
    for kind, words in KINDS.items():
        if any(w in n for w in words):
            return kind
    return "other"


def _smooth(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


def _bvh(objs):
    bm = bmesh.new()
    for o in objs:
        tmp = bmesh.new()
        tmp.from_mesh(o.data)
        tmp.transform(o.matrix_world)
        mesh = bpy.data.meshes.new("_tmp")
        tmp.to_mesh(mesh)
        tmp.free()
        bm.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)
    tree = BVHTree.FromBMesh(bm)
    bm.free()
    return tree


def _hemisphere(n):
    """Fixed spread of directions over the +Z hemisphere (golden spiral); rotated to the normal per vertex."""
    out = []
    for i in range(n):
        z = (i + 0.5) / n
        a = i * 2.399963
        r = math.sqrt(1 - z * z)
        out.append(Vector((r * math.cos(a), r * math.sin(a), z)))
    return out


def weather(objs, ao=0.55, ao_dist=0.3, dirt=0.4, dirt_h=0.25, wear=0.25, mottle=0.2, moss=0.0, soot=0.0,
            rust=0.0, stain_z=None, seed=1.0, extra=None, samples=10):
    """Writes the 'Weather' colour layer on every mesh in objs. All strengths are 0..1.

    ao: crevice darkening (ray-cast against the whole set), dirt: darkening and brown tint within
    dirt_h of the ground, wear: convex edges stay lighter than flats, mottle: low-frequency colour
    variation, moss: green on upward faces low down, soot: black on the lower faces (fires), rust: orange
    patches on metal, stain_z: (z0, z1) waterline band darkened. extra(p, n, kind) -> (r, g, b) multiplier.
    """
    objs = [o for o in objs if o.type == "MESH"]
    tree = _bvh(objs)
    dirs = _hemisphere(samples)
    for o in objs:
        me = o.data
        for name in [a.name for a in me.color_attributes]:
            me.color_attributes.remove(me.color_attributes[name])
        layer = me.color_attributes.new("Weather", "FLOAT_COLOR", "POINT")
        kinds = {}
        for poly in me.polygons:
            mat = me.materials[poly.material_index] if poly.material_index < len(me.materials) else None
            for v in poly.vertices:
                kinds.setdefault(v, kind_of(mat.name) if mat else "other")
        # Convexity: a vertex sitting outside the mean of its neighbours (along its normal) is a convex edge.
        nbr = {i: [] for i in range(len(me.vertices))}
        for e in me.edges:
            a, b = e.vertices
            nbr[a].append(b)
            nbr[b].append(a)
        W = o.matrix_world
        normals = [(W.to_3x3() @ v.normal).normalized() for v in me.vertices]
        P = [W @ v.co for v in me.vertices]
        for i in range(len(me.vertices)):
            p, n = P[i], normals[i]
            kind = kinds.get(i, "other")
            t1 = n.orthogonal().normalized()
            t2 = n.cross(t1)
            hits = 0
            for d in dirs:
                w = t1 * d.x + t2 * d.y + n * d.z
                if tree.ray_cast(p + n * 0.004, w, ao_dist)[0] is not None:
                    hits += 1
            occ = hits / len(dirs)
            conv = 0.0
            if nbr[i]:
                mean = sum((P[j] for j in nbr[i]), Vector()) / len(nbr[i])
                conv = max(-1.0, min(1.0, (p - mean).dot(n) / 0.04))
            g = _smooth(1 - p.z / dirt_h)  # 1 at the ground
            low = _smooth(1 - p.z / 0.5)
            m = noise.fractal(p * 2.7 + Vector((seed * 11.3, seed * 5.1, 0)), 0.5, 2.0, 3)
            v_ = 1.0 - ao * occ * 0.75
            v_ *= 1.0 - dirt * g * 0.55
            v_ *= 1.0 + wear * 0.3 * max(0.0, conv) - wear * 0.25 * max(0.0, -conv)
            v_ *= 1.0 + mottle * m * 1.2
            c = [v_, v_, v_]
            if dirt and g > 0:  # brown cast near the ground
                k = dirt * g * 0.5
                c = [c[0] * (1 - 0.1 * k), c[1] * (1 - 0.22 * k), c[2] * (1 - 0.4 * k)]
            if moss and n.z > 0.35 and low > 0:
                f = moss * low * _smooth((m + 0.15) / 0.3) * _smooth((n.z - 0.35) / 0.4)
                c = [c[0] * (1 - 0.35 * f), c[1] * (1 - 0.02 * f), c[2] * (1 - 0.5 * f)]
            if soot and kind in ("wood", "rock", "other", "metal"):
                f = soot * (0.4 + 0.6 * _smooth(1 - n.z)) * (0.6 + 0.4 * _smooth((m + 0.3) / 0.6))
                c = [x * (1 - 0.85 * f) for x in c]
            if rust and kind == "metal":
                f = rust * _smooth((m + 0.1) / 0.35 + 0.35 * occ)
                c = [c[0] * (1 + 0.1 * f), c[1] * (1 - 0.5 * f), c[2] * (1 - 0.8 * f)]
            if stain_z and stain_z[0] <= p.z <= stain_z[1]:
                f = _smooth(1 - abs(p.z - (stain_z[0] + stain_z[1]) / 2) / ((stain_z[1] - stain_z[0]) / 2))
                c = [x * (1 - 0.4 * f) for x in c]
            if extra:
                r = extra(p, n, kind)
                c = [c[k] * r[k] for k in range(3)]
            layer.data[i].color = (*(max(0.02, min(1.0, x)) for x in c), 1.0)
        me.color_attributes.active_color = layer
        me.color_attributes.render_color_index = me.color_attributes.find("Weather")


def merge(kit, keep=(), name="Body"):
    """Joins every mesh of the kit except those whose name contains a `keep` word, into one object."""
    meshes = [o for o in kit.meshes() if not any(k in o.name for k in keep)]
    if len(meshes) < 2:
        return
    for o in kit.coll.objects:
        o.select_set(o in meshes)
    bpy.context.view_layer.objects.active = meshes[0]
    bpy.ops.object.join()
    meshes[0].name = f"{kit.prefix}_{name}"
    meshes[0].data.name = meshes[0].name

def _bsdf(m):
    return next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")


def flatten(objs, keep_words=("glass", "lens", "screen", "flame", "glow")):
    """One material per mesh: base colours (linear) are multiplied into the 'Weather' colours per face corner, so faces
    sharing a vertex across a material border keep their own colour. Materials that are emissive, transparent or named
    like glass stay as separate slots. Run after weather()."""
    white = bpy.data.materials.get("VertexColour") or pack.material("VertexColour", (1.0, 1.0, 1.0), 0.9)

    def keeps(m):
        b = _bsdf(m)
        em = b.inputs["Emission Color"].default_value
        return ((b.inputs["Emission Strength"].default_value > 0 and max(em[:3]) > 0.01)
                or b.inputs["Alpha"].default_value < 1 or any(w in m.name.lower() for w in keep_words))

    for o in objs:
        me = o.data
        if not me.materials:
            continue
        old = me.color_attributes.get("Weather")
        pts = [tuple(d.color)[:3] for d in old.data] if old else [(1.0, 1.0, 1.0)] * len(me.vertices)
        mats = list(me.materials)
        kept = [m for m in mats if keeps(m)]
        slot_of = [1 + kept.index(m) if m in kept else 0 for m in mats]
        base = [(1.0, 1.0, 1.0) if m in kept else tuple(_bsdf(m).inputs["Base Color"].default_value)[:3] for m in mats]
        cols = [0.0] * (4 * len(me.loops))
        for poly in me.polygons:
            bc_ = base[poly.material_index]
            for li in poly.loop_indices:
                c = pts[me.loops[li].vertex_index]
                cols[4 * li:4 * li + 4] = (c[0] * bc_[0], c[1] * bc_[1], c[2] * bc_[2], 1.0)
        idx = [slot_of[p.material_index] for p in me.polygons]
        for name in [a.name for a in me.color_attributes]:
            me.color_attributes.remove(me.color_attributes[name])
        layer = me.color_attributes.new("Weather", "FLOAT_COLOR", "CORNER")
        layer.data.foreach_set("color", cols)
        me.color_attributes.active_color = layer
        me.color_attributes.render_color_index = me.color_attributes.find("Weather")
        me.materials.clear()
        for m in [white] + kept:
            me.materials.append(m)
        me.polygons.foreach_set("material_index", idx)
        me.update()



def run(stem, root_name, prefix, build, expect, weather_kw=None, join=True, keep=(), flat=True, flat_words=("glass", "lens", "screen", "flame", "glow")):
    """pack.run with joining, weathering and (flat=True) material flattening applied before the origin is centred."""
    def build_all(kit):
        build(kit)
        if join:
            merge(kit, keep)
        if weather_kw is not None:
            weather(kit.meshes(), **weather_kw)
        if flat:
            flatten(kit.meshes(), flat_words)
    return pack.run(stem, root_name, prefix, build_all, expect)
