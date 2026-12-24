"""CPU-load kit (crowd + physics debris). Original procedural pedestrians (made here, CC0 1.0) and single
CC0 Poly Haven props / a procedural concrete chunk for the Chaos debris. Exports only these meshes and
merges their CC0 slots into art/export/cc0_slots.json. Run: blender -b --python cpu_kit.py"""
import sys, os, json, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from omab_lib import reset, mat, box, cyl, bake, export, obj_from_bm, EXPORT
import cc0_kit
from cc0_kit import ph, ground, xf, bounds, proc, join, acg, SLOTS

def band(name, slot, r, depth, z, seg=24):
    """Open tube (no caps): a glowing LED band, e.g. an umbrella rim."""
    bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=False, segments=seg, radius1=r, radius2=r, depth=depth)
    o = obj_from_bm(bm, name, slot, smooth=True); o.location = (0, 0, z); return o

def ped(name, h=1.0, wide=1.0, umbrella=True, pack=False, seed=1):
    """Low-poly rain-coated pedestrian, facing +X, feet at z=0 (~1.75 m, ~2.2 m with umbrella)."""
    rng = random.Random(seed); o = []
    for sy in (-1, 1):
        o.append(box(f"leg{sy}", "Dark", (.13, .12, .8 * h), loc=(0, sy * .09 * wide, .4 * h)))
        o.append(box(f"shoe{sy}", "Dark", (.24, .11, .07), loc=(.04, sy * .09 * wide, .035)))
    o.append(cyl("coat", "Paint", .25 * wide, .95 * h, loc=(0, 0, 1.0 * h), r2=.19 * wide, seg=12))
    o.append(cyl("shoulder", "Paint", .2 * wide, .1, loc=(0, 0, 1.5 * h), r2=.12 * wide, seg=12))
    o.append(cyl("neck", "Dark", .06, .08, loc=(0, 0, 1.58 * h), seg=8))
    o.append(cyl("head", "Dark", .1, .24, loc=(0, 0, 1.7 * h), r2=.085, seg=12))          # hood
    o.append(box("visor", "EmitGlyph" if not umbrella else "Dark", (.03, .14, .03), loc=(.095, 0, 1.72 * h)))
    arm_r = (.05, -.24 * wide, 1.18 * h)
    o.append(box("armL", "Paint", (.1, .09, .6 * h), loc=(0, .26 * wide, 1.15 * h), rot=(.08, 0, 0)))
    if umbrella:
        o.append(box("armR", "Paint", (.09, .09, .45 * h), loc=(.12, -.2 * wide, 1.32 * h), rot=(-.25, -.5, 0)))
        top = 2.18 * h
        o.append(cyl("pole", "Chrome", .012, top - 1.2 * h, loc=(.2, -.08, (top + 1.2 * h) / 2), seg=6))
        o.append(cyl("canopy", "Dark", .58, .26, loc=(.2, -.08, top - .1), r2=.03, seg=16))
        rim = band("rim", "EmitGlyph", .585, .035, top - .23, seg=16); rim.location.x, rim.location.y = .2, -.08; o.append(rim)
    else:
        o.append(box("armR", "Paint", (.1, .09, .6 * h), loc=(0, -.26 * wide, 1.15 * h), rot=(-.08, 0, 0)))
        o.append(box("strip", "EmitGlyph", (.02, .3 * wide, .025), loc=(.24 * wide, 0, 1.3 * h)))   # LED trim on the coat
    if pack:
        o.append(box("pack", "Dark", (.2, .32, .42), loc=(-.27 * wide, 0, 1.22 * h), bevel=.03))
        o.append(box("packled", "EmitGlyph", (.01, .2, .02), loc=(-.375 * wide, 0, 1.3 * h)))
    return bake(o, name)

def chunk(name, seed):
    """Broken concrete chunk (~0.5 m), CC0 ambientCG Concrete034 via the existing slot."""
    rng = random.Random(seed); c = acg("Concrete034")
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=.5)
    for v in bm.verts: v.co *= rng.uniform(.75, 1.15)
    bmesh.ops.scale(bm, vec=(.55, .42, .3), verts=bm.verts)
    o = obj_from_bm(bm, name, "Dark"); proc(o, c); ground(o and [o]); return join([o], name)

def prop(aid, name, only=None, skip=(), dec=None):
    p = ph(aid, only=only, skip=skip); ground(p); mn, mx = bounds(p)
    print("OMAB_DIMS", name, [round(mx[i] - mn[i], 3) for i in range(3)])
    return join(p, name, decimate=dec)

if __name__ == "__main__":
    for nm, fn in (("SM_PedA", lambda: ped("SM_PedA", 1.0, 1.0, True, False, 1)), ("SM_PedB", lambda: ped("SM_PedB", 1.06, 1.08, False, True, 2)),
                   ("SM_PedC", lambda: ped("SM_PedC", .94, .95, True, True, 3)),
                   ("SM_DebrisCrate", lambda: prop("plastic_crate_01", "SM_DebrisCrate", dec=.08)), ("SM_DebrisBox", lambda: prop("cardboard_box_01", "SM_DebrisBox", dec=.08)),
                   ("SM_DebrisWood", lambda: prop("wooden_crate_02", "SM_DebrisWood", dec=.3)), ("SM_DebrisBag", lambda: prop("trashbag", "SM_DebrisBag", dec=.3)),
                   ("SM_DebrisChunk", lambda: chunk("SM_DebrisChunk", 7))):
        reset(); o = fn(); export(o, nm)
    p = os.path.join(EXPORT, "cc0_slots.json"); allslots = json.load(open(p)); new = [k for k in SLOTS if k not in allslots]
    allslots.update(SLOTS); json.dump(allslots, open(p, "w"), indent=1, sort_keys=True)
    print("OMAB_CPUKIT_DONE", sorted(SLOTS), "new:", new)
