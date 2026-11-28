"""THE WATCHER, the first monster for THE CAMPER: modelled, rigged, animated, exported and checked in one run.

Run headless from the project root:
  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets/models/blender/generate_watcher.py [-- --force] [--no-render]

Writes assets/models/blender/watcher.blend, public/models/watcher.glb and inspection renders in
assets/models/blender/renders/, refusing to overwrite any of them unless --force is passed. After export the GLB is
re-imported into an empty scene and checked; any failed check exits with code 1.

Conventions follow the camping pack: metres, origin on the ground between the feet, front facing glTF +Z
(Blender -Y), identity object transforms, plain PBR materials with no textures. Skin detail (dark sockets, joints,
hands, bark) is per-vertex colour (COLOR_0), which three.js GLTFLoader applies on its own.

Method: a skeleton graph of points and radii is skinned (Skin modifier) and subdivided into one closed body mesh,
shaped by code (skull, face, ribs, joints, bark ridges) and painted. It is modelled in an A-pose so the weights
stay clean; every action poses it into its hunched stance with the arms hanging below the knees.
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Quaternion, Vector, noise
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, "..", "..", ".."))
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
FORCE = "--force" in ARGS
RENDER = "--no-render" not in ARGS
BLEND = os.path.join(HERE, "watcher.blend")
GLB = os.path.join(ROOT, "public", "models", "watcher.glb")
RENDER_DIR = os.path.join(HERE, "renders")
SHOTS = ("front", "side", "back", "face", "forest")  # plus watcher_clip_<Name>.png for each clip in SHEETS

DECIMATE = 0.55
BRANCH_SMOOTHING = 1.0  # lower values fold faces into each other where fingers leave the palm
REST_HEIGHT = 2.76        # A-pose height; the hunched idle stands a little lower
POSED_HEIGHT = (2.6, 2.8)
TRI_BUDGET = (12000, 25000)
FPS = 24
FRONT = Vector((0, -1, 0))
CLIPS = {"Idle": 144, "Walk": 56, "Turn": 144,  # frames; each loop's last frame repeats its first
         "Stalk": 30, "Run": 16, "Search": 192, "Wade": 48,
         "Stoop": 96, "Reach": 108, "Rise": 120}  # one-shots: start (Rise: end) on Idle's first pose, end held still
LOOPS = {"Idle", "Walk", "Stalk", "Run", "Search", "Wade"}
STRIDE = 0.68             # how far a planted foot travels per stance, metres; sets the walk speed
STANCE = 0.62
# In-place gaits beyond Walk. speed: the ground speed the game must move the root at for planted feet not to slide;
# stance: fraction of the cycle a foot is down; peel: when its heel starts to lift; lift: swing height (m);
# heel/toe: foot pitch at push-off and landing (deg); front: share of the foot's travel spent ahead of the hip.
GAITS = {
    "Stalk": dict(speed=1.36, stance=0.58, peel=0.40, lift=0.11, heel=28.0, toe=12.0, front=0.5),
    "Run": dict(speed=5.9, stance=0.32, peel=0.14, lift=0.14, heel=34.0, toe=0.0, front=0.44),
    "Wade": dict(speed=0.6, stance=0.62, peel=0.42, lift=0.22, heel=22.0, toe=8.0, front=0.5),
}
SHEETS = {"Stalk": (0, 8, 15), "Run": (0, 4, 9), "Wade": (0, 12, 24), "Search": (24, 96, 136),  # frames rendered
          "Stoop": (0, 48, 96), "Reach": (0, 60, 108), "Rise": (0, 60, 120)}                    # front/side/back


# --- small maths ------------------------------------------------------------------------------------------------

def clamp(x, a=0.0, b=1.0):
    return a if x < a else b if x > b else x


def smooth(e0, e1, x):
    t = clamp((x - e0) / (e1 - e0))
    return t * t * (3 - 2 * t)


def bump(t, a, b, c, d):
    """0 before a, eases to 1 by b, holds, eases back to 0 between c and d."""
    return smooth(a, b, t) * (1 - smooth(c, d, t))


def gauss(d, s):
    return math.exp(-(d / s) ** 2)


def rot(axis, deg):
    return Quaternion(Vector(axis).normalized(), math.radians(deg))


def rx(deg):
    return rot((1, 0, 0), deg)


def ry(deg):
    return rot((0, 1, 0), deg)


def rz(deg):
    return rot((0, 0, 1), deg)


def mirror_q(q):
    """The same rotation reflected across the body's centre plane (x -> -x): left-side poses drive the right."""
    return Quaternion((q.w, q.x, -q.y, -q.z))


def mx(v, sx):
    return Vector((v[0] * sx, v[1], v[2]))


def keyed(keys, p):
    """(phase, value...) keys, eased in and out at each key, so the motion settles before it moves on."""
    for k0, k1 in zip(keys, keys[1:]):
        if p <= k1[0]:
            e = smooth(k0[0], k1[0], p)
            return [a + (b - a) * e for a, b in zip(k0[1:], k1[1:])]
    return list(keys[-1][1:])


def mix(a, b, w):
    """Pose a slerped toward pose b, per bone; w is a weight or a function of the bone name."""
    out = {}
    for name, (kind, q) in a.items():
        kind_b, q_b = b[name]
        assert kind == kind_b, f"{name}: cannot mix {kind} with {kind_b}"
        out[name] = (kind, q.slerp(q_b, w(name) if callable(w) else w))
    return out


def wr_at(profile, t):
    for (t0, r0), (t1, r1) in zip(profile, profile[1:]):
        if t <= t1:
            return r0 + (r1 - r0) * clamp((t - t0) / (t1 - t0))
    return profile[-1][1]


# --- skeleton: bones for the rig and a skin graph for the mesh, built side by side ------------------------------

A_POSE = math.radians(45)
D_L = Vector((math.cos(A_POSE), 0, -math.sin(A_POSE)))     # left arm direction in the A-pose
N_L = Vector((-math.sin(A_POSE), 0, -math.cos(A_POSE)))    # left palm normal: palm faces down and in, thumb forward
HANG_L = Vector((0.07, -0.035, -1)).normalized()           # where the left upper arm points when it hangs
FINGERS = (  # name, knuckle offset toward the thumb, reach from the wrist, fan (deg), phalanx lengths, thickness
    ("Index", 0.042, 0.122, 7, (0.075, 0.06, 0.045), 1.0),
    ("Middle", 0.014, 0.128, 1, (0.085, 0.068, 0.05), 1.0),
    ("Ring", -0.014, 0.124, -5, (0.08, 0.063, 0.047), 0.95),
    ("Pinky", -0.04, 0.112, -11, (0.062, 0.05, 0.038), 0.85),
)
FINGER_CURL = {"Thumb": (4, 10, 8), "Index": (10, 14, 10), "Middle": (12, 16, 12), "Ring": (14, 18, 12), "Pinky": (16, 20, 14)}


class Skeleton:
    def __init__(self):
        self.bones = {}                   # name -> head, tail, parent, wr (weight radius profile)
        self.pts, self.rad, self.edges = [], [], []
        self.node = {}                    # named skin points
        self.curl = {}                    # finger bone -> left-side curl axis (turns the finger toward the palm)
        self.mark = {}                    # landmarks used for shaping and animation

    def point(self, key, p, r):
        self.node[key] = len(self.pts)
        self.pts.append(Vector(p))
        self.rad.append(r)

    def chain(self, start, items):
        """Skin edges from named point `start` through (point, radius[, key]) items."""
        prev = self.node[start]
        for item in items:
            i = len(self.pts)
            self.pts.append(Vector(item[0]))
            self.rad.append(item[1])
            if len(item) > 2:
                self.node[item[2]] = i
            self.edges.append((prev, i))
            prev = i

    def bone(self, name, head, tail, parent, wr):
        if not isinstance(wr, list):
            wr = [(0.0, wr[0]), (1.0, wr[1])]
        self.bones[name] = dict(head=Vector(head), tail=Vector(tail), parent=parent, wr=wr)


def finger_items(m, pts, joint_r, mid_r):
    items = [(m(pts[0]), joint_r[0])]
    for j in range(3):
        items += [(m(pts[j].lerp(pts[j + 1], 0.5)), mid_r[j]), (m(pts[j + 1]), joint_r[j + 1])]
    return items


def build_skeleton():
    k = Skeleton()
    pelvis, waist, spine, chest = Vector((0, 0, 1.40)), Vector((0, 0.005, 1.57)), Vector((0, 0, 1.73)), Vector((0, -0.012, 1.88))
    neck_base, neck_top, head_top = Vector((0, -0.03, 2.03)), Vector((0, -0.095, 2.29)), Vector((0, -0.085, 2.60))
    k.point("pelvis", pelvis, 0.10)
    k.chain("pelvis", [(waist, 0.066), (spine, 0.086), (chest, 0.118), (neck_base, 0.072, "neck_base"),
                       (Vector((0, -0.066, 2.17)), 0.034), (neck_top, 0.038, "neck_top")])
    head_prof = [(0.2, 0.05), (0.42, 0.072), (0.65, 0.085), (0.85, 0.074), (1.0, 0.045)]
    k.chain("neck_top", [(neck_top.lerp(head_top, t), r) for t, r in head_prof])
    k.bone("Root", (0, 0, 0), (0, 0.3, 0), None, (0.01, 0.01))
    k.bone("Hips", pelvis, waist, "Root", (0.11, 0.07))
    k.bone("Spine", waist, spine, "Hips", (0.07, 0.09))
    k.bone("Chest", spine, neck_base, "Spine", [(0, 0.09), (0.5, 0.12), (1, 0.075)])
    k.bone("Neck", neck_base, neck_top, "Chest", (0.045, 0.04))
    k.bone("Head", neck_top, head_top, "Neck", [(0, 0.04)] + head_prof[:-1] + [(1.0, 0.06)])
    k.mark["head_c"] = neck_top.lerp(head_top, 0.55)

    for sfx, sx in (("L", 1), ("R", -1)):
        m = lambda v, sx=sx: mx(v, sx)  # noqa: E731 - geometry is laid out for the left side and mirrored
        shoulder = Vector((0.185, 0.0, 1.985))
        k.chain("neck_base", [(m((0.1, -0.02, 2.012)), 0.05), (m(shoulder), 0.044, "shoulder" + sfx)])
        k.bone(f"Clavicle_{sfx}", m((0.025, -0.03, 2.02)), m(shoulder), "Chest", (0.06, 0.045))
        elbow = shoulder + D_L * 0.62
        wrist = elbow + D_L * 0.66
        k.chain("shoulder" + sfx, [(m(shoulder.lerp(elbow, 0.3)), 0.035), (m(shoulder.lerp(elbow, 0.62)), 0.03),
                                   (m(elbow), 0.031), (m(elbow.lerp(wrist, 0.2)), 0.034), (m(elbow.lerp(wrist, 0.55)), 0.027),
                                   (m(elbow.lerp(wrist, 0.85)), 0.021), (m(wrist), 0.02, "wrist" + sfx)])
        k.bone(f"UpperArm_{sfx}", m(shoulder), m(elbow), f"Clavicle_{sfx}", (0.045, 0.034))
        k.bone(f"Forearm_{sfx}", m(elbow), m(wrist), f"UpperArm_{sfx}", [(0, 0.034), (0.2, 0.036), (1, 0.024)])
        k.bone(f"Hand_{sfx}", m(wrist), m(wrist + D_L * 0.125), f"Forearm_{sfx}", (0.035, 0.05))
        k.chain("wrist" + sfx, [(m(wrist + D_L * 0.03), 0.024, "palm_base" + sfx), (m(wrist + D_L * 0.075), 0.027, "palm_mid" + sfx)])
        k.mark["elbow" + sfx], k.mark["wrist" + sfx], k.mark["shoulder" + sfx] = m(elbow), m(wrist), m(shoulder)

        # Fingers leave the palm in pairs from two hubs: one skin node with five nearly parallel branches folds its hull.
        for hub, off in (("hub_a", 0.027), ("hub_b", -0.026)):
            k.chain("palm_mid" + sfx, [(m(wrist + D_L * 0.098 + FRONT * off), 0.019, hub + sfx)])
        for name, off, reach, fan, lengths, th in FINGERS:
            fd = rot(N_L, fan) @ D_L
            pts = [wrist + D_L * reach + FRONT * off]
            for ln in lengths:
                pts.append(pts[-1] + fd * ln)
            joint_r = [0.0115 * th, 0.0098 * th, 0.0084 * th, 0.0055 * th]
            k.chain(("hub_a" if off > 0 else "hub_b") + sfx, finger_items(m, pts, joint_r, [0.0088 * th, 0.0078 * th, 0.0068 * th]))
            parent = f"Hand_{sfx}"
            for j in range(3):
                bn = f"{name}{j + 1}_{sfx}"
                k.bone(bn, m(pts[j]), m(pts[j + 1]), parent, (joint_r[j] * 1.45, joint_r[j + 1] * 1.45))
                k.curl[bn] = fd.cross(N_L).normalized()
                k.mark["knuckle_" + bn] = m(pts[j])
                parent = bn

        td = (D_L * 0.85 + FRONT * 0.45 + N_L * 0.2).normalized()
        pts = [wrist + D_L * 0.036 + FRONT * 0.03 + N_L * 0.006]
        for ln in (0.055, 0.045, 0.036):
            pts.append(pts[-1] + td * ln)
        joint_r = [0.0135, 0.0118, 0.0102, 0.0065]
        k.chain("palm_base" + sfx, finger_items(m, pts, joint_r, [0.014, 0.0105, 0.0088]))
        parent = f"Hand_{sfx}"
        for j in range(3):
            bn = f"Thumb{j + 1}_{sfx}"
            k.bone(bn, m(pts[j]), m(pts[j + 1]), parent, (joint_r[j] * 1.4, joint_r[j + 1] * 1.4))
            k.curl[bn] = td.cross(N_L).normalized()
            if j:
                k.mark["knuckle_" + bn] = m(pts[j])
            parent = bn

        hip, knee, ankle = Vector((0.10, 0.0, 1.38)), Vector((0.105, -0.02, 0.77)), Vector((0.11, 0.03, 0.10))
        heel, midfoot, ball = Vector((0.11, 0.075, 0.035)), Vector((0.115, -0.08, 0.05)), Vector((0.118, -0.19, 0.03))
        k.chain("pelvis", [(m(hip), 0.068), (m(hip.lerp(knee, 0.25)), 0.063), (m(hip.lerp(knee, 0.55)), 0.053),
                           (m(hip.lerp(knee, 0.82)), 0.044), (m(knee), 0.047), (m(knee.lerp(ankle, 0.2)), 0.043),
                           (m(knee.lerp(ankle, 0.5)), 0.034), (m(knee.lerp(ankle, 0.8)), 0.027), (m(ankle), 0.028, "ankle" + sfx)])
        k.chain("ankle" + sfx, [(m(heel), 0.03)])
        k.chain("ankle" + sfx, [(m(midfoot), 0.031), (m(ball), 0.028, "ball" + sfx)])
        for hub, dx in (("toe_a", -0.026), ("toe_b", 0.026)):  # toes in pairs too, for the same reason
            k.chain("ball" + sfx, [(m(ball + Vector((dx, -0.03, -0.006))), 0.016, hub + sfx)])
        for dx, ln, r in ((-0.045, 0.078, 0.011), (-0.013, 0.07, 0.0085), (0.013, 0.06, 0.008), (0.042, 0.047, 0.007)):
            k.chain(("toe_a" if dx < 0 else "toe_b") + sfx,
                    [(m(ball + Vector((dx * 0.8, -0.03 - ln * 0.5, -0.009))), r), (m(ball + Vector((dx, -0.03 - ln, -0.014))), r * 0.7)])
        toe_tip = ball + Vector((0, -0.1, -0.012))
        k.bone(f"Thigh_{sfx}", m(hip), m(knee), "Hips", (0.07, 0.047))
        k.bone(f"Shin_{sfx}", m(knee), m(ankle), f"Thigh_{sfx}", (0.046, 0.03))
        k.bone(f"Foot_{sfx}", m(ankle), m(ball), f"Shin_{sfx}", (0.045, 0.035))
        k.bone(f"Toe_{sfx}", m(ball), m(toe_tip), f"Foot_{sfx}", (0.04, 0.03))
        k.mark["knee" + sfx], k.mark["ankle" + sfx], k.mark["heel" + sfx] = m(knee), m(ankle), m(heel)
    return k


# --- body mesh --------------------------------------------------------------------------------------------------

def skin_mesh(k, coll):
    """Skin modifier over the skeleton graph, subdivided twice, as one plain mesh."""
    me = bpy.data.meshes.new("WatcherSkinSource")
    me.from_pydata([tuple(p) for p in k.pts], k.edges, [])
    src = bpy.data.objects.new("WatcherSkinSource", me)
    coll.objects.link(src)
    skin = src.modifiers.new("Skin", "SKIN")
    skin.branch_smoothing = BRANCH_SMOOTHING
    skin.use_smooth_shade = True
    layer = me.skin_vertices[0].data
    for i, r in enumerate(k.rad):
        layer[i].radius = (r, r)
        layer[i].use_root = i == k.node["pelvis"]
    sub = src.modifiers.new("Subdivide", "SUBSURF")
    sub.levels = sub.render_levels = 2
    dec = src.modifiers.new("Budget", "DECIMATE")  # level 2 is ~40k triangles; collapse keeps the shape, mirrored
    dec.ratio = DECIMATE
    dec.use_symmetry = True
    dec.symmetry_axis = "X"
    out = bpy.data.meshes.new_from_object(src.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    bpy.data.objects.remove(src)
    bpy.data.meshes.remove(me)
    bm = bmesh.new()
    bm.from_mesh(out)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")  # skin leaves strays at branch hulls
    bm.to_mesh(out)
    bm.free()
    out.name = "Watcher_Body"
    return out


def fold_pairs(bm):
    bm.faces.ensure_lookup_table()
    tree = BVHTree.FromBMesh(bm)
    return [(i, j) for i, j in tree.overlap(tree)
            if i < j and not {v.index for v in bm.faces[i].verts} & {v.index for v in bm.faces[j].verts}]


def compute_weights(k, me):
    """Each vertex belongs to its nearest bone (distance over that bone's radius) and blends 50/50 with the
    neighbouring bone at each joint, fading out over about one radius; then two smoothing passes, max 4 influences."""
    names = [n for n in k.bones if n != "Root"]
    segs = {n: (k.bones[n]["head"], k.bones[n]["tail"] - k.bones[n]["head"]) for n in names}

    def score(n, p):
        a, ab = segs[n]
        t = clamp((p - a).dot(ab) / ab.length_squared)
        return (p - (a + ab * t)).length / wr_at(k.bones[n]["wr"], t), t

    head_nb, tail_nb = {}, {}
    for n in names:
        b = k.bones[n]
        kids = [c for c in names if k.bones[c]["parent"] == n]
        head_nb[n] = ([b["parent"]] if b["parent"] in names else []) + [
            c for c in kids if (k.bones[c]["head"] - b["head"]).length < (k.bones[c]["head"] - b["tail"]).length]
        tail_nb[n] = [c for c in kids if c not in head_nb[n]]

    owner, along, W = [], [], []
    for v in me.vertices:
        p = v.co
        best, n = min(((score(n, p), n) for n in names), key=lambda x: x[0][0])
        t = best[1]
        b = k.bones[n]
        length = segs[n][1].length
        w = {n: 1.0}
        for nbrs, gap, r_end in ((head_nb[n], t * length, wr_at(b["wr"], 0)), (tail_nb[n], (1 - t) * length, wr_at(b["wr"], 1))):
            zone = min(0.45 * length, 1.1 * r_end)
            if nbrs and gap < zone:
                other = min(nbrs, key=lambda c: score(c, p)[0])
                f = 0.5 * (1 - smooth(0, zone, gap))
                w[other] = w.get(other, 0) + f
                w[n] -= f
        owner.append(n)
        along.append(t)
        W.append(w)

    adj = [[] for _ in me.vertices]
    for e in me.edges:
        a, b = e.vertices
        adj[a].append(b)
        adj[b].append(a)
    for _ in range(2):
        new = []
        for i, w in enumerate(W):
            acc = {n: 0.5 * x for n, x in w.items()}
            share = 0.5 / max(1, len(adj[i]))  # loose vertices are caught by validate_source
            for j in adj[i]:
                for n, x in W[j].items():
                    acc[n] = acc.get(n, 0) + share * x
            new.append(acc)
        W = new
    for i, w in enumerate(W):
        top = [(n, x) for n, x in sorted(w.items(), key=lambda kv: -kv[1])[:4] if x >= 0.02]
        total = sum(x for _, x in top)
        W[i] = {n: x / total for n, x in top}
    return owner, along, W


FACE = (  # left-side direction from the head centre, sigma across, sigma up, tilt (deg), depth (+out / -in), tag
    ((0.40, -1, 0.10), 0.17, 0.13, -14, -0.04, "eye"),
    ((0.36, -1, 0.36), 0.24, 0.07, -8, 0.005, None),      # brow ridge
    ((0.62, -0.78, 0.02), 0.14, 0.06, 10, 0.004, None),   # cheekbone
    ((0.52, -0.80, -0.32), 0.20, 0.15, 0, -0.011, None),  # hollow cheek
    ((1.0, -0.25, 0.28), 0.32, 0.25, 0, -0.008, None),    # sunken temple
    ((0.10, -1, -0.20), 0.045, 0.04, 0, -0.005, "nose"),  # nostril
)


def face_mask(q, d, su, sv, tilt):
    """Anisotropic bump on the head around direction d; q is the unit direction from the head centre."""
    d = Vector(d).normalized()
    u = Vector((0, 0, 1)).cross(d).normalized()
    v = d.cross(u)
    facing = q.dot(d)
    if facing <= 0:
        return 0.0
    a, b = q.dot(u), q.dot(v)
    c, s = math.cos(math.radians(tilt)), math.sin(math.radians(tilt))
    a, b = a * c - b * s, a * s + b * c
    return math.exp(-(a / su) ** 2 - (b / sv) ** 2) * smooth(0.0, 0.35, facing)


def shape_and_paint(k, me, owner, along, W):
    """Code 'sculpting' (skull, face, ribs, joints, bark) plus vertex colours. Returns per-vertex bark weight."""
    n = len(me.vertices)
    co = [v.co.copy() for v in me.vertices]
    nrm = [v.normal.copy() for v in me.vertices]
    disp = [Vector() for _ in range(n)]
    out = [0.0] * n                      # displacement along the normal
    eye_m, mouth_m, nose_m, groove = [0.0] * n, [0.0] * n, [0.0] * n, [0.0] * n
    wt = lambda i, *names: sum(W[i].get(x, 0.0) for x in names)  # noqa: E731
    kd = KDTree(n)
    for i, p in enumerate(co):
        kd.insert(p, i)
    kd.balance()

    def bumps(p, sigma, amp, test=None):
        for _, i, d in kd.find_range(p, 3 * sigma):
            if test is None or test(i):
                out[i] += amp * gauss(d, sigma)

    def ridge(a, b, sigma, amp, test=None):
        a, b = Vector(a), Vector(b)
        ab = b - a
        for _, i, _ in kd.find_range((a + b) / 2, ab.length / 2 + 3 * sigma):
            t = clamp((co[i] - a).dot(ab) / ab.length_squared)
            if test is None or test(i):
                out[i] += amp * gauss((co[i] - (a + ab * t)).length, sigma) * math.sin(math.pi * clamp(t * 0.9 + 0.05))

    # Head: narrow, long skull pushed back, deep sockets, a slit mouth set off-centre, nothing cartoonish.
    c = k.mark["head_c"]
    for i in range(n):
        wh = wt(i, "Head")
        if wh < 0.05:
            continue
        rel = co[i] - c
        q = rel.normalized()
        inward = -q
        disp[i].x -= rel.x * 0.12 * wh
        disp[i] += q * 0.028 * wh * gauss(math.acos(clamp(q.dot(Vector((0, 0.75, 0.65)).normalized()), -1, 1)), 0.75)
        for sx in (1, -1):
            for d, su, sv, tilt, depth, tag in FACE:
                f = face_mask(q, mx(d, sx), su, sv, tilt * sx) * wh
                disp[i] += (q if depth > 0 else inward) * abs(depth) * f
                if tag == "eye":
                    eye_m[i] = max(eye_m[i], f)
                elif tag == "nose":
                    nose_m[i] = max(nose_m[i], f)
        # mouth: a long thin slit, tilted, running further to one side
        su = 0.44 if q.x > 0 else 0.30
        f = face_mask(q, Vector((0.03, -1, -0.62)), su, 0.042, 5) * wh
        disp[i] += inward * 0.013 * f
        mouth_m[i] = f
        disp[i] += q * 0.004 * face_mask(q, Vector((0, -1, -0.05)), 0.045, 0.22, 0) * wh   # faint nasal ridge
        chin = smooth(0.55, 0.92, q.dot(Vector((0, -0.55, -1)).normalized()))
        disp[i] += Vector((0, -0.25, -1)).normalized() * 0.016 * chin * wh

    # Torso: flattened front to back, ribs, sternum, hollow stomach, vertebrae, shoulder blades, hip bones.
    for i in range(n):
        p, nn = co[i], nrm[i]
        for name, keep in (("Chest", 0.72), ("Spine", 0.8), ("Hips", 0.88)):
            w = wt(i, name)
            if w:
                b = k.bones[name]
                ax = b["head"].lerp(b["tail"], clamp((p.z - b["head"].z) / (b["tail"].z - b["head"].z)))
                disp[i].y -= (p.y - ax.y) * (1 - keep) * w
        wc = wt(i, "Chest")
        if wc and nn.y < 0.35:
            fade = smooth(1.74, 1.79, p.z) * (1 - smooth(1.93, 1.99, p.z))
            z = p.z + 0.04 * clamp(-nn.y)
            f = math.sin(math.tau * z / 0.036)
            mid = gauss(p.x, 0.022)
            out[i] += (max(0.0, f) ** 2 * 0.0055 - max(0.0, -f) * 0.0018) * fade * wc * (1 - 0.8 * mid)
            groove[i] = max(0.0, -f) * fade * wc
            out[i] -= 0.003 * mid * smooth(0.3, 0.8, -nn.y) * fade
        if nn.y < -0.4:
            out[i] -= 0.011 * wt(i, "Spine", "Hips") * smooth(1.52, 1.6, p.z) * (1 - smooth(1.66, 1.73, p.z)) * gauss(p.x, 0.06)
        if nn.y > 0.5 and wt(i, "Hips", "Spine", "Chest", "Neck"):
            out[i] += gauss(p.x, 0.014) * (0.002 + 0.0045 * max(0.0, math.sin(math.tau * p.z / 0.042)) ** 2) * smooth(1.45, 1.5, p.z)

    front = lambda i: nrm[i].y < -0.2  # noqa: E731
    back = lambda i: nrm[i].y > 0.2  # noqa: E731
    top = lambda i: nrm[i].z > 0.4  # noqa: E731
    for sx in (1, -1):
        s = "L" if sx > 0 else "R"
        bumps(mx((0.075, 0.07, 1.92), sx), 0.045, 0.009, back)                          # shoulder blade
        bumps(mx((0.09, -0.06, 1.47), sx), 0.03, 0.008, front)                          # hip bone
        ridge(mx((0.02, -0.07, 2.01), sx), mx((0.17, -0.03, 1.995), sx), 0.011, 0.006, front)  # collarbone
        bumps(k.mark["shoulder" + s] + Vector((0, 0, 0.035)), 0.02, 0.006)              # acromion
        knee, ankle = k.mark["knee" + s], k.mark["ankle" + s]
        bumps(knee + Vector((0, -0.045, 0)), 0.03, 0.012, front)                         # kneecap
        ridge(knee + Vector((0, -0.035, -0.05)), ankle + Vector((0, -0.025, 0.05)), 0.012, 0.004, front)  # shin bone
        bumps(knee.lerp(ankle, 0.25) + Vector((0, 0.04, 0)), 0.05, 0.006, back)         # wiry calf
        for side in (1, -1):
            bumps(ankle + Vector((0.028 * side, 0, 0)), 0.012, 0.006)                    # ankle bones
        elbow, wrist = k.mark["elbow" + s], k.mark["wrist" + s]
        n_palm = mx(N_L, sx)
        bumps(elbow + Vector((0, 0.032, 0)), 0.02, 0.008)                               # elbow point
        bumps(wrist + Vector((0, 0.02, 0)) - n_palm * 0.01, 0.012, 0.004)               # wrist bone
        dorsal = lambda i, n_palm=n_palm: nrm[i].dot(n_palm) < -0.2  # noqa: E731
        for key, p in k.mark.items():
            if key.startswith("knuckle_") and key.endswith("_" + s):
                bumps(p - n_palm * 0.008, 0.008, 0.0035, dorsal)
                if key[8:].startswith(("Index1", "Middle1", "Ring1", "Pinky1")):
                    ridge(wrist - n_palm * 0.012, p - n_palm * 0.008, 0.006, 0.0025, dorsal)  # tendons
        for dx in (-0.025, 0.0, 0.025):
            ridge(ankle + Vector((dx * sx, -0.03, 0.0)), mx((0.118 + dx, -0.19, 0.045), sx), 0.007, 0.003, top)

    # Bark: weathered patches on the backs of forearms and hands, shins, outer thighs, shoulders and upper back.
    bark = [0.0] * n
    ridges = [0.0] * n
    for i in range(n):
        p, nn = co[i], nrm[i]
        side = owner[i][-1:]
        region = 0.0
        if side in ("L", "R"):
            n_palm = mx(N_L, 1 if side == "L" else -1)
            region += wt(i, "Forearm_" + side) * clamp(-nn.dot(n_palm) * 1.5)
            region += wt(i, "Hand_" + side) * clamp(-nn.dot(n_palm)) * 0.7
            region += wt(i, "Shin_" + side) * clamp(-nn.y * 0.6 + abs(nn.x) * 0.6)
            region += wt(i, "Thigh_" + side) * smooth(0.3, 0.8, nn.x * (1 if side == "L" else -1))
        region += wt(i, "Clavicle_L", "Clavicle_R") * smooth(0.3, 0.8, nn.z)
        region += wt(i, "Chest") * smooth(0.2, 0.6, nn.y) * smooth(1.82, 1.95, p.z)
        bark[i] = clamp(region) * smooth(-0.05, 0.3, noise.noise(p * 4.5))
        b = k.bones[owner[i]]
        axis = (b["tail"] - b["head"]).normalized()
        q = p - axis * axis.dot(p) * 0.85     # stretched along the limb, so ridges run lengthways like bark
        ridges[i] = 1 - abs(noise.noise(q * 60))
        out[i] += 0.0035 * bark[i] * (ridges[i] - 0.55)
        out[i] += 0.0011 * noise.noise(p * 30) + 0.0005 * noise.noise(p * 80 + Vector((7, 3, 1)))

    for i, v in enumerate(me.vertices):
        v.co = co[i] + disp[i] + nrm[i] * out[i]

    # Colour, linear RGB: pale desaturated grey, darker sockets, mouth, joints, hands and feet, bark.
    extremities = ("Hand", "Thumb", "Index", "Middle", "Ring", "Pinky", "Foot", "Toe")
    cols = []
    for i in range(n):
        p = co[i]
        g = 0.88 + 0.2 * (0.5 + 0.5 * noise.noise(p * 2.5))
        g *= 1 - 0.12 * max(0.0, noise.noise(p * 9 + Vector((3, 1, 2))))
        col = Vector((0.30, 0.30, 0.295)).lerp(Vector((0.31, 0.295, 0.27)), 0.5 + 0.5 * noise.noise(p * 1.7)) * g
        col *= 1 - 0.95 * eye_m[i] ** 0.35
        col *= 1 - 0.85 * mouth_m[i] ** 0.6
        col *= 1 - 0.6 * nose_m[i]
        col *= 1 - 0.28 * groove[i]
        ws = sorted(W[i].values(), reverse=True)
        col *= 1 - 0.22 * (4 * ws[0] * ws[1] if len(ws) > 1 else 0.0)        # joints
        col *= 1 - 0.3 * sum(x for b, x in W[i].items() if b.startswith(extremities))
        if owner[i].startswith(("Thumb3", "Index3", "Middle3", "Ring3", "Pinky3")):
            col *= 1 - 0.35 * smooth(0.55, 1.0, along[i])                    # darker fingertips
        if wt(i, "Head") > 0.05:
            q = (p - c).normalized()
            col *= 1 - 0.7 * max(face_mask(q, mx(FACE[0][0], sx), 0.3, 0.24, -14 * sx) for sx in (1, -1))  # shadowed sockets
        cols.append(col.lerp(Vector((0.085, 0.075, 0.06)) * (0.6 + 0.7 * ridges[i]), bark[i]))
    attr = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
    attr.data.foreach_set("color", [x for col in cols for x in (col.x, col.y, col.z, 1.0)])
    me.color_attributes.active_color = attr
    return bark


# --- validation helpers -----------------------------------------------------------------------------------------

def check_closed(me):
    """Every connected piece must be closed, consistently wound and enclose positive volume (normals out)."""
    bm = bmesh.new()
    bm.from_mesh(me)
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
        if not all(e.is_contiguous and e.is_manifold for g in island for e in g.edges):
            bad.append(f"island at face {f.index} is open or inconsistently wound")
            continue
        vol = sum(g.verts[0].co.dot(g.verts[i].co.cross(g.verts[i + 1].co)) for g in island for i in range(1, len(g.verts) - 1))
        if vol <= 0:
            bad.append(f"island at face {f.index} faces inward")
    bm.free()
    return islands, bad


def bvh(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    return bm, BVHTree.FromBMesh(bm)


def self_intersections(me):
    bm = bmesh.new()
    bm.from_mesh(me)
    count = len(fold_pairs(bm))
    bm.free()
    return count


def posed_intersections(ob):
    """Face pairs of the posed mesh that pass through each other."""
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    bm = bmesh.new()
    bm.from_mesh(ev.to_mesh())
    pairs = fold_pairs(bm)
    bm.free()
    ev.to_mesh_clear()
    return pairs


def pose_delta(a, b):
    """Largest bone rotation (deg) and head movement (m) between two armature-space poses."""
    ang = (a[n].to_quaternion().rotation_difference(b[n].to_quaternion()).angle for n in a)
    return (max(math.degrees(min(x, math.tau - x)) for x in ang),
            max((a[n].translation - b[n].translation).length for n in a))


def tris(me):
    me.calc_loop_triangles()
    return len(me.loop_triangles)


def bounds(points):
    lo = Vector(tuple(min(p[i] for p in points) for i in range(3)))
    hi = Vector(tuple(max(p[i] for p in points) for i in range(3)))
    return lo, hi


def evaluated_coords(ob):
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ev.to_mesh()
    pts = [ob.matrix_world @ v.co for v in me.vertices]
    ev.to_mesh_clear()
    return pts


def edge_ratios(ob, pts):
    rest = ob.data.vertices
    r = [(pts[a] - pts[b]).length / max(1e-9, (rest[a].co - rest[b].co).length) for a, b in (e.vertices for e in ob.data.edges)]
    return min(r), max(r)


def action_fcurves(act):
    out = []
    for layer in act.layers:
        for strip in layer.strips:
            for bag in strip.channelbags:
                out.extend(bag.fcurves)
    return out


def assign_action(ob, act):
    ob.animation_data.action = act
    if act.slots and ob.animation_data.action_slot is None:
        ob.animation_data.action_slot = act.slots[0]


# --- materials, eyes, rig ---------------------------------------------------------------------------------------

def material(name, roughness, rgb=None):
    """Principled BSDF only; skin colour comes from the 'Col' vertex colours (exported as glTF COLOR_0)."""
    m = bpy.data.materials.new(name)
    if m.node_tree is None:
        m.use_nodes = True
    bsdf = next(nd for nd in m.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
    if rgb is None:
        attr = m.node_tree.nodes.new("ShaderNodeVertexColor")
        attr.layer_name = "Col"
        m.node_tree.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])
        rgb = (0.3, 0.3, 0.3)
    else:
        bsdf.inputs["Base Color"].default_value = (*rgb, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    m.diffuse_color = (*rgb, 1.0)
    m.use_backface_culling = True
    return m


def make_eyes(k, body_me, coll, mat):
    """Two small dull eyes sitting at the bottom of the sockets, not touching the skin; slightly unequal."""
    bm_body, tree = bvh(body_me)
    c = k.mark["head_c"]
    bm = bmesh.new()
    for sx, r in ((1, 0.0072), (-1, 0.0065)):
        d = mx(FACE[0][0], sx).normalized()
        hit = tree.ray_cast(c + d * 0.3, -d)[0]
        assert hit is not None, "eye socket not found"
        centre = hit + d * (r + 0.0015)
        for _ in range(12):
            probe = bmesh.new()
            bmesh.ops.create_uvsphere(probe, u_segments=12, v_segments=8, radius=r)
            bmesh.ops.translate(probe, verts=probe.verts, vec=centre)
            if not BVHTree.FromBMesh(probe).overlap(tree):
                break
            probe.free()
            centre += d * 0.001
        else:
            raise AssertionError("eye intersects the socket")
        mesh = bpy.data.meshes.new("tmp")
        probe.to_mesh(mesh)
        probe.free()
        bm.from_mesh(mesh)
        bpy.data.meshes.remove(mesh)
    bm_body.free()
    me = bpy.data.meshes.new("Watcher_Eyes")
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    for poly in me.polygons:
        poly.use_smooth = True
    ob = bpy.data.objects.new("Watcher_Eyes", me)
    coll.objects.link(ob)
    return ob


def build_armature(k, coll):
    data = bpy.data.armatures.new("Watcher_Armature")
    arm = bpy.data.objects.new("Watcher_Armature", data)
    coll.objects.link(arm)
    arm.show_in_front = True
    bpy.context.view_layer.objects.active = arm
    arm.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    for name, b in k.bones.items():
        eb = data.edit_bones.new(name)
        eb.head, eb.tail = b["head"], b["tail"]
        axis = (eb.tail - eb.head).normalized()
        eb.align_roll(FRONT if abs(axis.dot(FRONT)) < 0.8 else Vector((0, 0, 1)))
        if b["parent"]:
            eb.parent = data.edit_bones[b["parent"]]
            eb.use_connect = (eb.head - eb.parent.tail).length < 1e-5
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def skin_to(ob, arm, weights):
    for name in arm.data.bones.keys():
        ob.vertex_groups.new(name=name)
    for i, w in enumerate(weights):
        for name, x in w.items():
            ob.vertex_groups[name].add([i], x, "REPLACE")
    ob.parent = arm
    mod = ob.modifiers.new("Armature", "ARMATURE")
    mod.object = arm


# --- animation --------------------------------------------------------------------------------------------------

class Poser:
    """Turns poses written in world-aligned terms into keyed bone-local rotations.

    A pose maps bone -> ('rel', q) (rotation relative to the parent, about rest-pose axes) or ('abs', q) (rotation
    from the rest pose in armature space). Left-side rotations are mirrored for the right side.
    """

    def __init__(self, arm, k):
        bones = arm.data.bones
        self.arm, self.k = arm, k
        self.order = sorted(bones.keys(), key=lambda n: len(bones[n].parent_recursive))
        self.rest = {b.name: b.matrix_local.to_quaternion() for b in bones}
        self.parent = {b.name: b.parent.name if b.parent else None for b in bones}
        self.head = {b.name: b.head_local.copy() for b in bones}
        self.hang = D_L.rotation_difference(HANG_L)
        self.clamped = 0

    def leg(self, s, hip, y, z, pitch, toe):
        """Two-bone IK in the leg's side plane: ankle to (y, z), knee forward. Thigh and shin turn about X only."""
        H0, K0, A0 = self.head["Thigh_" + s], self.head["Shin_" + s], self.head["Foot_" + s]
        l1 = math.hypot(K0.y - H0.y, K0.z - H0.z)
        l2 = math.hypot(A0.y - K0.y, A0.z - K0.z)
        dy, dz = y - hip.y, z - hip.z
        dist = math.hypot(dy, dz)
        if dist > (l1 + l2) * 0.999:
            self.clamped += 1
        dist = min(max(dist, abs(l1 - l2) + 1e-4), (l1 + l2) * 0.999)
        bend = math.acos(clamp((l1 * l1 + dist * dist - l2 * l2) / (2 * l1 * dist), -1, 1))
        phi_t = math.atan2(dz, dy) - bend
        ky, kz = hip.y + l1 * math.cos(phi_t), hip.z + l1 * math.sin(phi_t)
        phi_s = math.atan2(z - kz, y - ky)
        t0 = math.atan2(K0.z - H0.z, K0.y - H0.y)
        s0 = math.atan2(A0.z - K0.z, A0.y - K0.y)
        return {"Thigh_" + s: ("abs", Quaternion((1, 0, 0), phi_t - t0)), "Shin_" + s: ("abs", Quaternion((1, 0, 0), phi_s - s0)),
                "Foot_" + s: ("abs", rx(pitch)), "Toe_" + s: ("abs", rx(toe))}

    def solve(self, spec, hips_q, offset, feet):
        spec = dict(spec)
        spec["Hips"] = ("rel", hips_q)
        h = self.head["Hips"]
        for s, (y, z, pitch, toe) in feet.items():
            hip = h + offset + hips_q @ (self.head["Thigh_" + s] - h)
            spec.update(self.leg(s, hip, y, z, pitch, toe))
        ab, rel = {}, {}
        for name in self.order:
            pa = ab[self.parent[name]] if self.parent[name] else Quaternion()
            kind, q = spec.get(name, ("rel", Quaternion()))
            if kind == "rel":
                rel[name], ab[name] = q, pa @ q
            else:
                ab[name], rel[name] = q, pa.inverted() @ q
        return rel

    def apply(self, rel, offset, frame=None, prev=None):
        for name in self.order:
            r = self.rest[name]
            q = r.inverted() @ rel[name] @ r
            if prev is not None:
                if name in prev and prev[name].dot(q) < 0:
                    q.negate()
                prev[name] = q.copy()
            pb = self.arm.pose.bones[name]
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = q
            pb.location = (0, 0, 0)
            if frame is not None:
                pb.keyframe_insert("rotation_quaternion", frame=frame, group=name)
        hips = self.arm.pose.bones["Hips"]
        hips.location = self.rest["Hips"].inverted() @ offset
        if frame is not None:
            hips.keyframe_insert("location", frame=frame, group="Hips")

    # Shared stance: hunched, neck thrust forward, head tipped, shoulders rolled in, long arms hanging.
    def upper(self, breath=0.0, arm_swing=(0.0, 0.0), elbows=(12.0, 12.0), arm_turn=0.0, curl=(0.0, 0.0)):
        spec = {
            "Spine": ("rel", rx(5 + 0.3 * breath)),
            "Chest": ("rel", rx(9 - 1.1 * breath)),
            "Neck": ("rel", rx(12 + 0.4 * breath)),
            "Head": ("rel", rx(-6)),
        }
        for s, i in (("L", 0), ("R", 1)):
            mir = (lambda q: q) if s == "L" else mirror_q
            spec["Clavicle_" + s] = ("rel", mir(ry(4 - 1.2 * breath) @ rz(-8)))
            spec["UpperArm_" + s] = ("abs", rz(arm_turn) @ rx(arm_swing[i]) @ mir(self.hang))
            spec["Forearm_" + s] = ("rel", mir(rot(N_L, elbows[i]) @ rot(D_L, 20)))
            spec["Hand_" + s] = ("rel", mir(rot(D_L.cross(N_L), 8)))
            for name, base in FINGER_CURL.items():
                for j in range(3):
                    spec[f"{name}{j + 1}_{s}"] = ("rel", mir(rot(self.k.curl[f"{name}{j + 1}_L"], base[j] + curl[i] * (j + 1) / 2)))
        return spec

    def standing_feet(self):
        return {s: (self.head["Foot_" + s].y, self.head["Foot_" + s].z, 0.0, 0.0) for s in ("L", "R")}

    # --- clips; each returns (spec, hips rotation, hips offset, feet) for frame f ---

    def idle(self, f):
        t = f / FPS
        b = math.sin(math.tau * t / 3)                     # two slow breaths per loop
        look = bump(t, 1.6, 2.8, 3.8, 5.0)
        glance = bump(t, 1.9, 3.0, 3.6, 4.8)
        twitch = bump(t, 5.2, 5.27, 5.3, 5.38)            # one tiny jerk of the head, then stillness again
        finger = bump(t, 3.1, 3.5, 3.6, 4.2)
        sway = math.sin(math.tau * t / 6 + 0.5)
        spec = self.upper(breath=b, arm_swing=(1.2 * sway, -1.0 * sway))
        spec["Head"] = ("rel", spec["Head"][1] @ rz(-10 * glance + 2.5 * twitch) @ ry(8 * look) @ rx(2 * look))
        spec["Index1_R"] = ("rel", spec["Index1_R"][1] @ mirror_q(rot(self.k.curl["Index1_L"], 28 * finger)))
        spec["Index2_R"] = ("rel", spec["Index2_R"][1] @ mirror_q(rot(self.k.curl["Index2_L"], 22 * finger)))
        offset = Vector((0.004 * math.sin(math.tau * t / 6), 0.003 * math.sin(math.tau * t / 6 + 1), -0.03 + 0.002 * b))
        return spec, rx(3), offset, self.standing_feet()

    def turn(self, f):
        t = f / FPS
        b = math.sin(math.tau * t / 3)
        h = smooth(0.5, 2.4, t) * (1 - smooth(4.2, 5.8, t))    # head first...
        tor = smooth(1.5, 3.2, t) * (1 - smooth(4.0, 5.6, t))  # ...the body follows, late and only a little
        total, chest, spine, hips = -72 * h, -15 * tor, -7 * tor, -3 * tor
        rest = total - (chest + spine + hips)
        spec = self.upper(breath=b, arm_turn=0.7 * (chest + spine + hips))
        spec["Spine"] = ("rel", rz(spine) @ spec["Spine"][1])
        spec["Chest"] = ("rel", rz(chest) @ spec["Chest"][1])
        spec["Neck"] = ("rel", rz(0.4 * rest) @ spec["Neck"][1])
        spec["Head"] = ("rel", rz(0.6 * rest) @ spec["Head"][1] @ ry(6 * h) @ rx(-3 * h))
        return spec, rz(hips) @ rx(3), Vector((0, 0, -0.03 + 0.002 * b)), self.standing_feet()

    def foot_track(self, s, p, lift, stride=STRIDE, stance=STANCE, peel=0.42, heel_up=32.0, toe_up=10.0, front=0.5):
        """Ankle (y, z), foot pitch and toe pitch for leg phase p. Stance: the foot is planted and slides back at the
        walking speed (the clip walks in place), then the heel peels up about the ball; swing: an arc forward,
        landing heel first. The defaults are the Walk."""
        A0, B0 = self.head["Foot_" + s], self.head["Toe_" + s]
        heel = self.k.mark["heel" + s] - A0
        rel = (A0.y - B0.y, A0.z - B0.z)
        y_front = A0.y - stride * front

        def lifted(q, deg):
            a = math.radians(deg)
            by = y_front + stride * q / stance - rel[0]
            return by + rel[0] * math.cos(a) - rel[1] * math.sin(a), B0.z + rel[0] * math.sin(a) + rel[1] * math.cos(a)

        if p < stance:
            up = heel_up * smooth(peel, stance, p)
            pitch = up - toe_up * (1 - smooth(0.0, 0.1, p))
            y, z = lifted(p, up)
            toe = 0.0
        else:
            u = (p - stance) / (1 - stance)
            y0, z0 = lifted(stance, heel_up)
            e = 0.5 - 0.5 * math.cos(math.pi * u)
            y = y0 + (y_front - y0) * e
            z = z0 + (A0.z - z0) * e + lift * math.sin(math.pi * u)
            pitch = heel_up * (1 - smooth(0.0, 0.85, u)) - toe_up * smooth(0.3, 1.0, u)
            toe = pitch * 0.5
        if pitch < 0:  # toes up: lift the ankle so the heel stays on the ground
            a = math.radians(pitch)
            dz = heel.y * math.sin(a) + heel.z * math.cos(a) - heel.z
            z -= min(0.0, dz)
        return y, z, pitch, toe

    def walk(self, f):
        n = CLIPS["Walk"]
        p = (f % n) / n
        c, sn = math.cos(math.tau * p), math.sin(math.tau * p)
        arm_c = math.cos(math.tau * (p - 0.07))           # arms trail the legs slightly
        limp = bump(p, 0.62, 0.72, 0.78, 0.9)            # sags onto the right leg
        jerk = bump(p, 0.70, 0.72, 0.73, 0.78)            # a small hitch of the head each cycle
        breath = math.sin(2 * math.tau * p)
        spec = self.upper(breath=breath * 0.5, arm_swing=(16 * arm_c, -9 * arm_c - 2),
                          elbows=(14 + 9 * max(0.0, -math.cos(math.tau * (p - 0.12))), 19.0),
                          curl=(5 * math.sin(math.tau * (p - 0.2)), 3.0))
        spec["Spine"] = ("rel", rz(2 * c) @ ry(-2 * sn) @ rx(9))
        spec["Chest"] = ("rel", rz(7 * c) @ rx(13 + 1.5 * breath))
        spec["Neck"] = ("rel", rz(-2 * c) @ rx(12))
        spec["Head"] = ("rel", rx(-7 + 2 * math.sin(2 * math.tau * p + 0.6)) @ ry(5 * jerk - 2 * sn) @ rz(-1.5 * c))
        hips_q = rz(-5 * c) @ ry(3 * sn + 2.5 * limp) @ rx(4)
        offset = Vector((0.022 * sn, 0.0, -0.085 + 0.024 * (0.5 - 0.5 * math.cos(2 * math.tau * p)) - 0.012 * limp))
        feet = {"L": self.foot_track("L", p, 0.11), "R": self.foot_track("R", (p + 0.5) % 1, 0.065)}
        return spec, hips_q, offset, feet

    def gait(self, name, p):
        g = GAITS[name]
        kw = dict(stride=g["speed"] * g["stance"] * CLIPS[name] / FPS, stance=g["stance"], peel=g["peel"],
                  heel_up=g["heel"], toe_up=g["toe"], front=g["front"])
        return {"L": self.foot_track("L", p, g["lift"], **kw), "R": self.foot_track("R", (p + 0.5) % 1, g["lift"], **kw)}

    def stalk(self, f):
        """Low and level: long steps, almost no bob, the arms trailing heavily, the head locked on its prey."""
        p = (f % CLIPS["Stalk"]) / CLIPS["Stalk"]
        c, sn = math.cos(math.tau * p), math.sin(math.tau * p)
        arm_c = math.cos(math.tau * (p - 0.12))
        spec = self.upper(arm_swing=(7 * arm_c, -6 * arm_c), elbows=(24.0, 28.0), curl=(8.0, 10.0))
        spec["Spine"] = ("rel", rz(2 * c) @ rx(10))
        spec["Chest"] = ("rel", rz(4 * c) @ ry(-1.5 * sn) @ rx(16))
        spec["Neck"] = ("rel", rx(10))
        spec["Head"] = ("abs", rx(22 + math.sin(2 * math.tau * p)))  # armature space: the stride does not turn it
        hips_q = rz(-4 * c) @ ry(2 * sn) @ rx(12)
        offset = Vector((0.012 * sn, 0.0, -0.12 + 0.012 * (0.5 - 0.5 * math.cos(2 * math.tau * p))))
        return spec, hips_q, offset, self.gait("Stalk", p)

    def run(self, f):
        """Pitched far forward with a flight phase; the left arm pumps, the right trails back, open and stiff."""
        p = (f % CLIPS["Run"]) / CLIPS["Run"]
        c, sn = math.cos(math.tau * p), math.sin(math.tau * p)
        low = math.cos(2 * math.tau * (p - GAITS["Run"]["stance"] / 2))  # 1 at mid-stance, -1 in flight
        spec = self.upper(arm_swing=(8 + 30 * math.cos(math.tau * (p - 0.05)), 28 - 14 * math.cos(math.tau * (p - 0.2))),
                          elbows=(55 + 25 * max(0.0, -c), 10.0), curl=(22.0, -6.0))
        spec["Spine"] = ("rel", rz(4 * c) @ rx(16))
        spec["Chest"] = ("rel", rz(9 * c) @ ry(-3 * sn) @ rx(16))
        spec["UpperArm_L"] = ("abs", ry(-9) @ spec["UpperArm_L"][1])  # out from the body, so the backswing clears the leg
        spec["Neck"] = ("abs", rx(38))
        spec["Head"] = ("abs", rx(12 + 2 * low))
        hips_q = rz(-7 * c) @ ry(3 * sn) @ rx(18)
        offset = Vector((0.009 * sn, 0.0, -0.06 - 0.04 * low))
        return spec, hips_q, offset, self.gait("Run", p)

    def wade(self, f):
        """High, heavy steps; arms held out from the body for balance; chest turning against the hips."""
        p = (f % CLIPS["Wade"]) / CLIPS["Wade"]
        c, sn = math.cos(math.tau * p), math.sin(math.tau * p)
        heave = 0.5 - 0.5 * math.cos(2 * math.tau * p)
        spec = self.upper(breath=0.4 * math.sin(2 * math.tau * p), arm_swing=(-6 + 5 * c, -4 - 5 * c),
                          elbows=(38 + 6 * sn, 44 - 6 * sn), curl=(10.0, 12.0))
        spec["UpperArm_L"] = ("abs", ry(-(24 + 5 * sn)) @ spec["UpperArm_L"][1])
        spec["UpperArm_R"] = ("abs", mirror_q(ry(-(24 - 5 * sn))) @ spec["UpperArm_R"][1])
        spec["Spine"] = ("rel", rz(-3 * c) @ rx(7))
        spec["Chest"] = ("rel", rz(-6 * c) @ ry(-2 * sn) @ rx(11))
        spec["Neck"] = ("rel", rz(5 * c) @ rx(12))
        spec["Head"] = ("rel", rx(-6) @ rz(2 * c))
        hips_q = rz(6 * c) @ ry(4 * sn) @ rx(5)
        offset = Vector((0.02 * sn, 0.0, -0.06 + 0.03 * heave))
        return spec, hips_q, offset, self.gait("Wade", p)

    # phase, head yaw, head pitch (deg): look left, hold; right, hold; down at the ground; back
    SCAN = ((0, 0, 0), (0.1, 38, 0), (0.28, 38, 4), (0.4, -44, 0), (0.56, -44, 0), (0.64, -20, 26), (0.76, -20, 24),
            (0.86, 8, 0), (1.0, 0, 0))

    def search(self, f):
        p = (f % CLIPS["Search"]) / CLIPS["Search"]
        b = math.sin(math.tau * 4 * p)
        yaw, pitch = keyed(self.SCAN, p)
        shift = math.sin(math.tau * 2 * p)
        hips, spine, chest = 0.06 * yaw, 0.1 * yaw, 0.2 * yaw
        spec = self.upper(breath=b, arm_turn=0.7 * (hips + spine + chest), arm_swing=(1.5 * shift, -1.5 * shift))
        spec["Spine"] = ("rel", rz(spine) @ spec["Spine"][1])
        spec["Chest"] = ("rel", rz(chest) @ ry(-3 * shift) @ spec["Chest"][1])
        spec["Neck"] = ("rel", rz(0.25 * yaw) @ rx(0.4 * pitch) @ spec["Neck"][1])
        spec["Head"] = ("rel", rz(0.39 * yaw) @ rx(0.6 * pitch) @ spec["Head"][1])
        hips_q = rz(hips) @ ry(4 * shift) @ rx(3)
        offset = Vector((0.008 * shift, 0.0, -0.03 - 0.012 * abs(shift) + 0.002 * b))
        return spec, hips_q, offset, self.standing_feet()

    @staticmethod
    def arm_part(name):
        return name.startswith(("Clavicle", "UpperArm", "Forearm", "Hand")) or name.startswith(tuple(FINGER_CURL))

    def stoop(self, f):
        """From Idle's first pose, folds forward over planted feet until the hands hang near the ground, cocks the
        head at something there, and holds."""
        t = f / FPS
        spec0, hips0, off0, feet = self.idle(0)
        down = dict(spec0)
        down.update(self.upper(arm_swing=(6, 7), elbows=(38.0, 32.0), curl=(14.0, 10.0)))
        down["Spine"], down["Chest"], down["Neck"] = ("rel", rx(12)), ("rel", rx(10)), ("rel", rx(16))
        for s in ("L", "R"):  # shoulders shrug up with the arms, so the deltoid doesn't fold into the chest
            down["Clavicle_" + s] = ("rel", (lambda q: q if s == "L" else mirror_q(q))(ry(4) @ rz(-4)))
        down["Head"] = ("rel", rx(14) @ ry(14))
        e, arm, head = smooth(0.3, 2.1, t), smooth(0.5, 2.4, t), smooth(0.6, 2.5, t)
        spec = mix(spec0, down, lambda n: head if n in ("Neck", "Head") else arm if self.arm_part(n) else e)
        look = bump(t, 2.5, 2.9, 3.2, 3.6)
        spec["Head"] = ("rel", spec["Head"][1] @ rz(-9 * look) @ ry(-8 * look))
        return spec, hips0.slerp(rx(44), e), off0.lerp(Vector((0, 0.16, -0.21)), e), feet

    REACH_DIR = Vector((0.12, -0.97, -0.2)).normalized()  # left-side terms, mirrored onto the right arm
    SPREAD = {"Thumb": 12, "Index": 9, "Middle": 0, "Ring": 6, "Pinky": 12}

    def reach(self, f):
        """The right arm rises slowly to full length, with one pause halfway, the shoulder and chest turning in
        behind it; the fingers open last. Starts on Idle's first pose and holds the reach."""
        t = f / FPS
        spec0, hips0, off0, feet = self.idle(0)
        out = dict(spec0)
        out["Spine"] = ("rel", rz(4) @ rx(8))
        out["Chest"] = ("rel", rz(10) @ rx(12))
        out["Head"] = ("rel", rx(-4) @ rz(-12) @ ry(-8))
        out["Clavicle_R"] = ("rel", mirror_q(ry(-4) @ rz(-24)))
        out["UpperArm_L"] = ("abs", rz(10) @ spec0["UpperArm_L"][1])  # the idle arm turns with the chest
        out["UpperArm_R"] = ("abs", mirror_q(D_L.rotation_difference(self.REACH_DIR)))
        out["Forearm_R"] = ("rel", mirror_q(rot(N_L, 6) @ rot(D_L, 20)))
        out["Hand_R"] = ("rel", mirror_q(rot(D_L.cross(N_L), -10)))
        mid = self.head["Middle1_L"]
        for name, base in FINGER_CURL.items():
            b1 = self.k.bones[f"{name}1_L"]
            side = self.head[f"{name}1_L"] - mid  # turning the finger about d x side fans it away from the middle one
            fan = rot((b1["tail"] - b1["head"]).cross(side), self.SPREAD[name]) if side.length > 1e-6 else Quaternion()
            for j in range(3):
                q = rot(self.k.curl[f"{name}{j + 1}_L"], base[j] * 0.35)
                out[f"{name}{j + 1}_R"] = ("rel", mirror_q(fan @ q if j == 0 else q))
        body, head = smooth(0.3, 2.6, t), smooth(0.2, 1.6, t)
        arm = 0.6 * smooth(0.5, 1.9, t) + 0.4 * smooth(2.2, 3.5, t)
        fingers = smooth(2.4, 3.8, t)

        def w(n):
            if n.startswith(tuple(FINGER_CURL)):
                return fingers if n.endswith("_R") else 0.0
            if n in ("Neck", "Head"):
                return head
            return (arm if n.endswith("_R") else body if n == "UpperArm_L" else 0.0) if self.arm_part(n) else body

        return mix(spec0, out, w), hips0.slerp(rz(2) @ rx(5), body), off0.lerp(Vector((0, -0.02, -0.04)), body), feet

    def crouch(self):
        """Folded low over bent knees, forearms resting forward near the ground."""
        spec0, _, _, feet = self.idle(0)
        low = dict(spec0)
        low["Spine"], low["Chest"], low["Neck"], low["Head"] = ("rel", rx(22)), ("rel", rx(22)), ("rel", rx(18)), ("rel", rx(6))
        for s in ("L", "R"):
            mir = (lambda q: q) if s == "L" else mirror_q
            low["Clavicle_" + s] = ("rel", mir(ry(-10) @ rz(-14)))
            low["UpperArm_" + s] = ("abs", mir(ry(-14) @ self.hang))
            low["Forearm_" + s] = ("rel", mir(rot(N_L, 70) @ rot(D_L, 20)))
            low["Hand_" + s] = ("rel", mir(rot(D_L.cross(N_L), -25)))
        return low, rx(42), Vector((0, 0.2, -0.32)), feet

    def rise(self, f):
        """Unfolds from the crouch bottom-up: hips, then spine, chest, neck and head, the arms pushing off and
        swinging forward for balance; ends on Idle's first pose, held."""
        t = f / FPS
        spec0, hips0, off0, feet = self.idle(0)
        low, hips_low, off_low, _ = self.crouch()
        legs = smooth(0.5, 3.0, t)
        order = {"Spine": smooth(0.9, 3.3, t), "Chest": smooth(1.3, 3.6, t), "Neck": smooth(1.8, 3.9, t), "Head": smooth(2.2, 4.3, t)}
        arm = smooth(1.0, 3.6, t)
        spec = mix(low, spec0, lambda n: order.get(n, arm if self.arm_part(n) else legs))
        swing = bump(t, 1.2, 2.0, 2.6, 3.8) * 22
        for s in ("L", "R"):
            q = rx(-swing) if s == "L" else mirror_q(rx(-swing))
            spec["UpperArm_" + s] = ("abs", q @ spec["UpperArm_" + s][1])
        return spec, hips_low.slerp(hips0, legs), off_low.lerp(off0, legs), feet


def make_clip(arm, poser, name, fn):
    frames = CLIPS[name]
    act = bpy.data.actions.new(name)
    act.use_fake_user = True
    arm.animation_data.action = act
    prev = {}
    for f in range(frames + 1):
        spec, hips_q, offset, feet = fn(f)
        poser.apply(poser.solve(spec, hips_q, offset, feet), offset, frame=f, prev=prev)
    act.use_frame_range = True
    act.frame_start, act.frame_end = 0, frames
    act.use_cyclic = name in LOOPS
    return act


# --- the run ----------------------------------------------------------------------------------------------------

def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = FPS
    top = bpy.data.collections.new("Watcher")
    scene.collection.children.link(top)
    rig_coll, mesh_coll = bpy.data.collections.new("Watcher_Rig"), bpy.data.collections.new("Watcher_Mesh")
    top.children.link(rig_coll)
    top.children.link(mesh_coll)

    k = build_skeleton()
    me = skin_mesh(k, mesh_coll)
    owner, along, weights = compute_weights(k, me)
    bark = shape_and_paint(k, me, owner, along, weights)
    skin, bark_mat = material("Watcher_Skin", 0.78), material("Watcher_Bark", 0.95)
    eye_mat = material("Watcher_Eye", 0.62, (0.016, 0.015, 0.013))  # a dull wet sheen, not a glint
    me.materials.append(skin)
    me.materials.append(bark_mat)
    me.polygons.foreach_set("material_index", [int(sum(bark[v] for v in p.vertices) / len(p.vertices) > 0.45) for p in me.polygons])
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    me.update()
    body = bpy.data.objects.new("Watcher_Body", me)
    mesh_coll.objects.link(body)
    eyes = make_eyes(k, me, mesh_coll, eye_mat)

    # Ground the feet at z = 0 and scale to the intended height; bones and landmarks move with the mesh.
    lo, hi = bounds([v.co for v in me.vertices])
    scale = REST_HEIGHT / (hi.z - lo.z)
    fix = lambda p: (Vector(p) - Vector((0, 0, lo.z))) * scale  # noqa: E731
    for mesh in (me, eyes.data):
        for v in mesh.vertices:
            v.co = fix(v.co)
        mesh.update()
    for b in k.bones.values():
        if b["parent"]:
            b["head"], b["tail"] = fix(b["head"]), fix(b["tail"])
    for key in k.mark:
        k.mark[key] = fix(k.mark[key])

    arm = build_armature(k, rig_coll)
    skin_to(body, arm, weights)
    skin_to(eyes, arm, [{"Head": 1.0}] * len(eyes.data.vertices))
    arm.animation_data_create()
    poser = Poser(arm, k)
    report = {"scale": round(scale, 4)}

    # The IK must reproduce the modelled leg exactly when asked for the rest position.
    legs = poser.leg("L", poser.head["Thigh_L"], poser.head["Foot_L"].y, poser.head["Foot_L"].z, 0, 0)
    assert all(abs(q.angle) < 1e-4 for _, q in legs.values()), "leg IK does not reproduce the rest pose"

    # Deformation stress test: extreme shoulders, elbows, wrists, fingers, hips, knees and head, no animation.
    stress = {
        "UpperArm_L": ("rel", rot(FRONT, 70)), "UpperArm_R": ("rel", mirror_q(rz(60))),
        "Forearm_L": ("rel", rot(N_L, 120)), "Forearm_R": ("rel", mirror_q(rot(N_L, 90) @ rot(D_L, 60))),
        "Hand_L": ("rel", rot(D_L.cross(N_L), 60)), "Hand_R": ("rel", mirror_q(rot(D_L.cross(N_L), -50))),
        "Thigh_L": ("rel", rx(-80)), "Shin_L": ("rel", rx(110)), "Thigh_R": ("rel", ry(-30) @ rx(40)), "Shin_R": ("rel", rx(60)),
        "Foot_L": ("rel", rx(-30)), "Neck": ("rel", rz(40) @ rx(20)), "Head": ("rel", rz(30) @ rx(25)),
        "Spine": ("rel", ry(15)), "Chest": ("rel", rx(25)),
    }
    for name in poser.order:
        if name.startswith(tuple(FINGER_CURL)):
            q = rot(k.curl[name[:-1] + "L"], 70)
            stress[name] = ("rel", q if name.endswith("L") else mirror_q(q))
    poser.apply(poser.solve(stress, Quaternion(), Vector(), {}), Vector())
    bpy.context.view_layer.update()
    report["stress"] = edge_ratios(body, evaluated_coords(body))

    clamped = {}
    for name in CLIPS:
        before = poser.clamped
        make_clip(arm, poser, name, getattr(poser, name.lower()))
        clamped[name] = poser.clamped - before
    report["ik_clamped_legs"] = {n: c for n, c in clamped.items() if c}

    # Every clip, every other frame: no collapsing or tearing, feet on the ground.
    feet_v = {s: [i for i, w in enumerate(weights) if w.get("Foot_" + s, 0) + w.get("Toe_" + s, 0) > 0.5] for s in ("L", "R")}
    gaits = {"Walk": dict(speed=STRIDE / (STANCE * CLIPS["Walk"] / FPS), stance=STANCE, peel=0.42, toe=10.0), **GAITS}
    hand_bones = [n for n in arm.data.bones.keys() if n.startswith(("Hand",) + tuple(FINGER_CURL))]
    report["clips"] = {}
    for name, frames in CLIPS.items():
        assign_action(arm, bpy.data.actions[name])
        lo_r, hi_r, lowest, heights, contact = 9.0, 0.0, 9.0, [], []
        g = gaits.get(name)
        window = ((0.1 if g["toe"] > 0 else 0.02), g["peel"]) if g else None  # flat-foot part of the stance
        poses, ankles, hand_low, folds, fold_bones, worst = [], [], 9.0, [], set(), None
        for f in range(frames + 1):
            scene.frame_set(f)
            poses.append({pb.name: pb.matrix.copy() for pb in arm.pose.bones})
            ankles.append({s: arm.matrix_world @ arm.pose.bones["Foot_" + s].head for s in ("L", "R")})
            hand_low = min(hand_low, min((arm.matrix_world @ arm.pose.bones[n].tail).z for n in hand_bones))
            if f % 4 == 0:
                pairs = posed_intersections(body)
                folds.append((len(pairs), f))
                for i, j in pairs:
                    fold_bones.add(tuple(sorted(max(weights[body.data.polygons[x].vertices[0]].items(), key=lambda kv: kv[1])[0] for x in (i, j))))
            if f % 2:
                continue
            pts = evaluated_coords(body)
            a, b = edge_ratios(body, pts)
            if a < lo_r and a < 0.3:  # name the joint that pinches, for the report
                e = min(body.data.edges, key=lambda e: (pts[e.vertices[0]] - pts[e.vertices[1]]).length
                        / max(1e-9, (body.data.vertices[e.vertices[0]].co - body.data.vertices[e.vertices[1]].co).length))
                worst = (f, sorted(weights[e.vertices[0]].items(), key=lambda kv: -kv[1])[:2])
            lo_r, hi_r = min(lo_r, a), max(hi_r, b)
            lowest = min(lowest, min(p.z for p in pts))
            heights.append(max(p.z for p in pts))
            if g:
                ph = (f % frames) / frames
                for s, q in (("L", ph), ("R", (ph + 0.5) % 1)):
                    if window[0] <= q <= window[1]:
                        contact.append(min(pts[i].z for i in feet_v[s]))
        c = dict(ratio=(lo_r, hi_r), lowest=lowest, height=(min(heights), max(heights)), contact=contact,
                 hand_low=hand_low, folds=folds, fold_bones=sorted(fold_bones), worst=worst, poses=(poses[0], poses[-2], poses[-1]))
        if g:  # a planted ankle must move back at exactly the ground speed, and not sideways
            slip = [0.0, 0.0]
            for f in range(frames):
                for s, q in (("L", f / frames), ("R", (f / frames + 0.5) % 1)):
                    if window[0] <= q and q + 1 / frames <= window[1]:
                        d = (ankles[f + 1][s] - ankles[f][s]) * FPS
                        slip = [max(slip[0], abs(d.y - g["speed"])), max(slip[1], abs(d.x))]
            c["slip"], c["speed"] = slip, g["speed"]
        else:  # standing: the ankles stay put
            c["feet_drift"] = max((a[s] - ankles[0][s]).length for a in ankles for s in ("L", "R"))
        report["clips"][name] = c
    assign_action(arm, bpy.data.actions["Idle"])
    scene.frame_set(0)
    scene.frame_start, scene.frame_end = 0, CLIPS["Idle"]
    return arm, body, eyes, report


def validate_source(arm, body, eyes, report):
    problems = []
    islands, bad = check_closed(body.data)
    problems += [f"body: {b}" for b in bad[:3]]
    eye_islands, bad = check_closed(eyes.data)
    problems += [f"eyes: {b}" for b in bad[:3]]
    report["islands"] = (islands, eye_islands)
    for ob in (body, eyes):
        used = {i for f in ob.data.polygons for i in f.vertices}
        if len(used) != len(ob.data.vertices):
            problems.append(f"{ob.name}: {len(ob.data.vertices) - len(used)} loose vertices")
    report["self_intersections"] = self_intersections(body.data)
    bm_a, ta = bvh(body.data)
    bm_b, tb = bvh(eyes.data)
    report["eye_contacts"] = len(ta.overlap(tb))
    bm_a.free()
    bm_b.free()
    if report["self_intersections"]:
        problems.append(f"body has {report['self_intersections']} self-intersecting face pairs")
    if report["eye_contacts"]:
        problems.append("eyes touch the body")
    sums = [sum(g.weight for g in v.groups) for v in body.data.vertices]
    if min(sums) < 0.999 or max(sums) > 1.001 or max(len(v.groups) for v in body.data.vertices) > 4:
        problems.append("skin weights not normalised to <= 4 influences")
    lo, hi = report["stress"]
    if lo < 0.15 or hi > 3.0:
        problems.append(f"stress pose collapses or tears (edge ratio {lo:.2f}..{hi:.2f})")
    for name, c in report["clips"].items():
        if c["ratio"][0] < 0.3 or c["ratio"][1] > 2.5:
            problems.append(f"{name}: edge ratio {c['ratio'][0]:.2f}..{c['ratio'][1]:.2f}, pinch at {c['worst']}")
        c["folds"] = max(c["folds"])  # (face pairs, frame) at the worst sampled frame
        if c["folds"][0]:
            problems.append(f"{name}: mesh passes through itself {c['folds']} at {c['fold_bones']}")
        if c["lowest"] < -0.02:
            problems.append(f"{name}: sinks {-c['lowest']:.3f} m into the ground")
    idle0 = report["clips"]["Idle"]["poses"][0]
    for name, c in report["clips"].items():
        first, before_last, last = c["poses"]
        if "slip" in c:
            if not c["contact"] or max(c["contact"]) > 0.02:
                problems.append(f"{name}: planted foot leaves the ground")
            if name != "Walk" and (c["slip"][0] > 0.05 or c["slip"][1] > 0.1):
                problems.append(f"{name}: planted foot slides {c['slip'][0]:.3f} m/s along, {c['slip'][1]:.3f} m/s across")
        elif c["feet_drift"] > 0.01:
            problems.append(f"{name}: standing feet drift {c['feet_drift']:.3f} m")
        if name in LOOPS:
            c["seam"] = pose_delta(first, last)
            if c["seam"][0] > 0.01 or c["seam"][1] > 1e-4:
                problems.append(f"{name}: loop seam {c['seam'][0]:.3f} deg")
        elif name != "Turn":  # one-shots: Idle's first pose at one end, and still at the end
            c["vs_idle"] = pose_delta(idle0, last if name == "Rise" else first)
            c["end_motion"] = pose_delta(before_last, last)
            if c["vs_idle"][0] > 0.01 or c["end_motion"][0] > 0.01:
                problems.append(f"{name}: {c['vs_idle'][0]:.3f} deg from Idle, still moving {c['end_motion'][0]:.3f} deg/frame at the end")
    idle_h = report["clips"]["Idle"]["height"]
    if not POSED_HEIGHT[0] <= idle_h[1] <= POSED_HEIGHT[1]:
        problems.append(f"idle height {idle_h[1]:.2f} m outside {POSED_HEIGHT}")
    total = tris(body.data) + tris(eyes.data)
    if not TRI_BUDGET[0] <= total <= TRI_BUDGET[1]:
        problems.append(f"{total} triangles outside {TRI_BUDGET}")
    report["tris"] = total
    return problems


def export(arm, body, eyes):
    bpy.ops.object.select_all(action="DESELECT")
    for ob in (arm, body, eyes):
        ob.select_set(True)
    bpy.context.view_layer.objects.active = arm
    os.makedirs(os.path.dirname(GLB), exist_ok=True)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)
    bpy.ops.export_scene.gltf(filepath=GLB, export_format="GLB", use_selection=True, export_yup=True, export_apply=False,
                              export_animations=True, export_animation_mode="ACTIONS", export_skins=True,
                              export_force_sampling=True, export_frame_range=False, export_vertex_color="MATERIAL")


def find_action(name):
    """The importer may suffix action names with the object they were made for."""
    return next((a for a in bpy.data.actions if a.name == name or a.name.startswith(name + "_")), None)


def validate_glb(src):
    """Re-import the GLB into an empty scene and compare it with what was built."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = FPS
    bpy.ops.import_scene.gltf(filepath=GLB)
    # The importer adds its own bone-display Icosphere in "glTF_not_exported"; it is not in the file.
    objs = [o for o in bpy.context.scene.objects if "glTF_not_exported" not in {c.name for c in o.users_collection}]
    meshes = sorted((o for o in objs if o.type == "MESH"), key=lambda o: o.name)
    arms = [o for o in objs if o.type == "ARMATURE"]
    problems, info = [], {}
    if len(arms) != 1 or len(meshes) != 2:
        return [f"expected 1 armature + 2 meshes, got {len(arms)} + {len(meshes)}"], info
    arm = arms[0]
    info["meshes"] = [o.name for o in meshes]
    info["bones"] = len(arm.data.bones)
    info["tris"] = sum(tris(o.data) for o in meshes)
    info["materials"] = sorted({m.name for o in meshes for m in o.data.materials if m})
    if info["tris"] != src["tris"]:
        problems.append(f"triangles {src['tris']} -> {info['tris']}")
    if info["bones"] != src["bones"]:
        problems.append(f"bones {src['bones']} -> {info['bones']}")
    if info["materials"] != src["materials"]:
        problems.append(f"materials {src['materials']} -> {info['materials']}")
    for o in meshes:
        if not o.data.materials or any(m is None for m in o.data.materials):
            problems.append(f"{o.name}: missing material")
        if not [m for m in o.modifiers if m.type == "ARMATURE" and m.object == arm]:
            problems.append(f"{o.name}: not skinned to the armature")
        sums = [sum(g.weight for g in v.groups) for v in o.data.vertices]
        if min(sums) < 0.99 or max(sums) > 1.01:
            problems.append(f"{o.name}: weights sum {min(sums):.3f}..{max(sums):.3f}")
    body = next(o for o in meshes if o.name.startswith("Watcher_Body"))
    eyes = next(o for o in meshes if o.name.startswith("Watcher_Eyes"))
    if not body.data.color_attributes:
        problems.append("body lost its vertex colours")
    for m in bpy.data.materials:
        for nd in (m.node_tree.nodes if m.node_tree else []):
            if nd.type == "TEX_IMAGE" and (nd.image is None or not nd.image.has_data):
                problems.append(f"{m.name}: broken texture")
    info["images"] = len(bpy.data.images)
    lo, hi = bounds([o.matrix_world @ v.co for o in meshes for v in o.data.vertices])
    info["rest_dims"] = tuple(round(x, 3) for x in hi - lo)
    if abs(lo.z) > 0.005 or abs(hi.z - REST_HEIGHT) > 0.01:
        problems.append(f"rest height {lo.z:.3f}..{hi.z:.3f}")
    eye_y = sum((eyes.matrix_world @ v.co).y for v in eyes.data.vertices) / len(eyes.data.vertices)
    if eye_y > -0.05:
        problems.append("the face does not point to Blender -Y (glTF +Z)")
    info["actions"] = {}
    for name, frames in CLIPS.items():
        act = find_action(name)
        if act is None:
            problems.append(f"missing animation {name}")
            continue
        curves = action_fcurves(act)
        bones = {fc.data_path.split('"')[1] for fc in curves if fc.data_path.startswith("pose.bones")}
        start, end = act.frame_range
        info["actions"][name] = dict(action=act.name, frames=(round(start), round(end)), seconds=round((end - start) / FPS, 3), bones=len(bones))
        if round(end - start) != frames:
            problems.append(f"{name}: {end - start:.0f} frames, expected {frames}")
        # It must actually drive the skin: the mesh changes over the clip.
        assign_action(arm, act)
        shapes = []
        for f in (start, start + (end - start) / 3, start + 2 * (end - start) / 3):
            bpy.context.scene.frame_set(int(round(f)))
            shapes.append(sum(p.z + p.x for p in evaluated_coords(body)[::50]))
        if max(shapes) - min(shapes) < 1e-4:
            problems.append(f"{name}: does not move the mesh")
    info["walk_speed_mps"] = round(STRIDE / (STANCE * CLIPS["Walk"] / FPS), 3)
    return problems, info


def render_views(info):
    """Inspection renders from the re-imported GLB, posed by its own Idle and Walk clips."""
    scene = bpy.context.scene
    arm = next(o for o in scene.objects if o.type == "ARMATURE")
    for engine in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "CYCLES"):
        try:
            scene.render.engine = engine
            break
        except TypeError:
            continue
    if scene.render.engine == "CYCLES":
        scene.cycles.samples = 48
    else:
        scene.eevee.taa_render_samples = 48
    world = bpy.data.worlds.new("World")
    scene.world = world
    if world.node_tree is None:
        world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    os.makedirs(RENDER_DIR, exist_ok=True)
    # Blender's importer leaves COLOR_0 unwired; glTF (and three.js) multiply it into the base colour, so do the same here.
    for ob in scene.objects:
        if ob.type == "MESH" and ob.data.color_attributes:
            for m in ob.data.materials:
                bsdf = next(nd for nd in m.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
                if not bsdf.inputs["Base Color"].is_linked:
                    attr = m.node_tree.nodes.new("ShaderNodeVertexColor")
                    attr.layer_name = ob.data.color_attributes[0].name
                    m.node_tree.links.new(attr.outputs["Color"], bsdf.inputs["Base Color"])

    def light(kind, loc, energy, target=(0, 0, 1.4), color=(1, 1, 1), size=2.0, spot=None):
        data = bpy.data.lights.new(kind, kind)
        data.energy, data.color = energy, color
        if kind == "AREA":
            data.size = size
        if kind == "SPOT":
            data.spot_size, data.spot_blend = math.radians(spot), 0.45
        ob = bpy.data.objects.new(kind, data)
        scene.collection.objects.link(ob)
        ob.location = loc
        ob.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        return ob

    cam_data = bpy.data.cameras.new("Camera")
    cam = bpy.data.objects.new("Camera", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam

    def aim(loc, target):
        cam.location = loc
        cam.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()

    def shot(name, w, h):
        scene.render.resolution_x, scene.render.resolution_y = w, h
        scene.render.filepath = os.path.join(RENDER_DIR, f"watcher_{name}.png")
        bpy.ops.render.render(write_still=True)

    def plain(name, rgb, rough=1.0):
        m = bpy.data.materials.new(name)
        if m.node_tree is None:
            m.use_nodes = True
        bsdf = next(nd for nd in m.node_tree.nodes if nd.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (*rgb, 1)
        bsdf.inputs["Roughness"].default_value = rough
        return m

    # Neutral grey studio for front, side, back and face.
    bg.inputs["Color"].default_value = (0.035, 0.035, 0.038, 1)
    bg.inputs["Strength"].default_value = 1.0
    studio = [light("AREA", (-2.5, -4.0, 3.2), 300, size=3), light("AREA", (2.8, 3.2, 3.0), 160, size=3),
              light("AREA", (3.2, -2.6, 1.0), 70, size=3)]  # brighter blows the 0.14-0.31 albedo out to white
    assign_action(arm, find_action("Idle"))
    scene.frame_set(30)
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 3.0
    for name, loc in (("front", (0, -8, 1.38)), ("side", (8, 0, 1.38)), ("back", (0, 8, 1.38))):
        aim(loc, (0, 0, 1.38))
        shot(name, 900, 1200)
    # Contact sheets: a row per frame in SHEETS, columns front, side, back; low samples, it is for checking poses.
    import numpy as np
    scene.eevee.taa_render_samples = 16
    tw, th = 300, 400
    for clip, frames in SHEETS.items():
        assign_action(arm, find_action(clip))
        rows = []
        for f in frames:
            scene.frame_set(f)
            row = []
            for loc in ((0, -8, 1.38), (8, 0, 1.38), (0, 8, 1.38)):
                aim(loc, (0, 0, 1.38))
                shot("tile", tw, th)
                img = bpy.data.images.load(os.path.join(RENDER_DIR, "watcher_tile.png"), check_existing=False)
                row.append(np.array(img.pixels[:], dtype=np.float32).reshape(th, tw, 4))
                bpy.data.images.remove(img)
            rows.append(np.concatenate(row, axis=1))
        grid = np.concatenate(rows[::-1], axis=0)  # Blender images start at the bottom row
        out = bpy.data.images.new("sheet_" + clip, grid.shape[1], grid.shape[0], alpha=True)
        out.pixels.foreach_set(grid.ravel())
        out.filepath_raw = os.path.join(RENDER_DIR, f"watcher_clip_{clip}.png")
        out.file_format = "PNG"
        out.save()
        bpy.data.images.remove(out)
    os.remove(os.path.join(RENDER_DIR, "watcher_tile.png"))
    scene.eevee.taa_render_samples = 48
    assign_action(arm, find_action("Idle"))
    scene.frame_set(30)
    hb = arm.pose.bones["Head"]
    hc = arm.matrix_world @ hb.head.lerp(hb.tail, 0.5)
    cam_data.type, cam_data.lens = "PERSP", 85
    aim(hc + Vector((0.18, -0.95, 0.02)), hc)
    shot("face", 1000, 1000)

    # Dark forest: faint moonlight, a flashlight from the camera, trunks and leaf litter. Nothing on it glows.
    for ob in studio:
        bpy.data.objects.remove(ob)
    bg.inputs["Color"].default_value = (0.0025, 0.0035, 0.007, 1)
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, 0))
    bpy.context.object.data.materials.append(plain("Ground", (0.02, 0.022, 0.017)))
    trunk = plain("Trunk", (0.03, 0.025, 0.02))
    rnd = random.Random(7)
    for _ in range(40):
        x, y = rnd.uniform(-9, 9), rnd.uniform(-3, 14)
        if math.hypot(x, y) < 1.6 or (abs(x - 1.6) < 1.2 and y < -2):
            continue
        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=rnd.uniform(0.1, 0.32), depth=14, location=(x, y, 7))
        bpy.context.object.data.materials.append(trunk)
    assign_action(arm, find_action("Walk"))
    scene.frame_set(9)
    light("SUN", (-3, 6, 8), 0.12, color=(0.55, 0.65, 1.0))
    cam_loc = Vector((1.5, -5.2, 1.65))
    light("SPOT", cam_loc + Vector((0.15, 0, -0.1)), 260, target=(0, 0, 1.2), color=(1.0, 0.93, 0.82), spot=30)
    cam_data.lens = 32
    aim(cam_loc, (0, 0, 1.35))
    shot("forest", 1280, 800)
    info["renders"] = [os.path.relpath(os.path.join(RENDER_DIR, f"watcher_{s}.png"), ROOT)
                       for s in SHOTS + tuple("clip_" + c for c in SHEETS)]
    info["engine"] = scene.render.engine


def main():
    outputs = [BLEND, GLB] + ([os.path.join(RENDER_DIR, f"watcher_{s}.png") for s in SHOTS + tuple("clip_" + c for c in SHEETS)]
                              if RENDER else [])
    existing = [p for p in outputs if os.path.exists(p)]
    if existing and not FORCE:
        raise SystemExit("refusing to overwrite (pass -- --force): " + ", ".join(existing))

    arm, body, eyes, report = build()
    problems = validate_source(arm, body, eyes, report)
    report["bones"] = len(arm.data.bones)
    report["materials"] = sorted({m.name for o in (body, eyes) for m in o.data.materials})
    lo, hi = bounds([v.co for o in (body, eyes) for v in o.data.vertices])
    report["dims"] = tuple(round(x, 3) for x in hi - lo)
    print("SOURCE", {key: v for key, v in report.items() if key != "clips"})
    for name, c in report["clips"].items():
        extra = f" planted-foot height max {max(c['contact']):.4f}" if c["contact"] else ""
        if "slip" in c:
            step = c["speed"] * CLIPS[name] / FPS / 2
            extra += f" speed {c['speed']:.2f} m/s step {step:.2f} m slip {c['slip'][0]:.3f}/{c['slip'][1]:.3f} m/s"
        else:
            extra += f" feet drift {c['feet_drift']:.4f}"
        for key in ("seam", "vs_idle", "end_motion"):
            if key in c:
                extra += f" {key} {c[key][0]:.4f}deg"
        print(f"  {name} ({CLIPS[name] / FPS:.2f}s): edge ratio {c['ratio'][0]:.2f}..{c['ratio'][1]:.2f} lowest {c['lowest']:.4f} "
              f"height {c['height'][0]:.3f}..{c['height'][1]:.3f} hands >= {c['hand_low']:.3f} folds {c['folds']}{extra}")
    if problems:
        print("SOURCE PROBLEMS:\n  " + "\n  ".join(problems))
        sys.exit(1)
    export(arm, body, eyes)
    glb_problems, info = validate_glb(report)
    print("GLB", info)
    if glb_problems:
        print("GLB PROBLEMS:\n  " + "\n  ".join(glb_problems))
        sys.exit(1)
    if RENDER:
        render_views(info)
        print("RENDERS", info["renders"], info["engine"])
    print(f"FILES blend={os.path.getsize(BLEND)}B glb={os.path.getsize(GLB)}B")
    print("WATCHER OK")


main()
