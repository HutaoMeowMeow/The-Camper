"""Regenerates the eight camping-pack assets with bl_common weathering (vertex-colour AO, ground dirt, wear,
mottling, rust, moss) and merges the static ones into a single mesh per asset.

  "C:\\Program Files\\Blender Foundation\\Blender 5.3\\blender.exe" -b --factory-startup \
      --python-exit-code 1 --python assets/models/blender/generate_pack_weathered.py -- --force [--only=a,b]

Geometry, names and sizes come unchanged from generate_camping_pack.py (same builders, same size checks).
Materials are flattened into vertex colours (bl_common.flatten) except the lantern, which keeps its PBR glass and flame.
Named pieces stay separate meshes: Lantern_Flame (lantern), Supplies_* (supplies) and the firewood pieces.
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bl_common as bc  # noqa: E402

pack = bc.pack
# stem -> (weather kwargs, join). Strengths: heavier dirt on things that lie on the ground.
PLAN = {
    "camping_backpack": (dict(ao=0.5, dirt=0.55, dirt_h=0.3, wear=0.4, mottle=0.3, seed=1.0, rust=0.3), True),
    "sleeping_bag": (dict(ao=0.45, dirt=0.6, dirt_h=0.2, wear=0.2, mottle=0.3, seed=2.0), True),
    "camping_lantern": (dict(ao=0.5, dirt=0.3, dirt_h=0.15, wear=0.4, mottle=0.25, rust=0.45, soot=0.15, seed=3.0), False),
    "camping_chair": (dict(ao=0.4, dirt=0.5, dirt_h=0.3, wear=0.4, mottle=0.3, rust=0.5, seed=4.0), True),
    "camping_cooler": (dict(ao=0.5, dirt=0.55, dirt_h=0.25, wear=0.4, mottle=0.3, seed=5.0), True),
    "camping_axe": (dict(ao=0.5, dirt=0.3, dirt_h=0.2, wear=0.45, mottle=0.3, rust=0.6, seed=6.0), True),
    "firewood": (dict(ao=0.6, dirt=0.45, dirt_h=0.25, wear=0.3, mottle=0.35, moss=0.35, seed=7.0), False),
    "camping_supplies": (dict(ao=0.5, dirt=0.35, dirt_h=0.12, wear=0.4, mottle=0.3, rust=0.5, seed=8.0), False),
}


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    only = next((a.split("=", 1)[1].split(",") for a in args if a.startswith("--only=")), None)
    results = []
    for stem, root, prefix, build, expect in pack.ASSETS:
        if only and stem not in only:
            continue
        wkw, join = PLAN[stem]
        try:
            results.append((stem, bc.run(stem, root, prefix, build, expect, wkw, join=join, flat=stem != "camping_lantern"), None))
        except Exception as e:
            traceback.print_exc()
            results.append((stem, None, f"{type(e).__name__}: {e}"))
    print("\n=== WEATHERED PACK REPORT ===")
    for stem, r, err in results:
        print(f"FAIL {stem}: {err}" if err else
              f"OK   {stem}: tris={r['tris']} materials={len(r['materials'])} objects={r['objects']} glb={r['bytes']}B")
    if any(err for _, _, err in results):
        sys.exit(1)


if __name__ == "__main__":
    main()
