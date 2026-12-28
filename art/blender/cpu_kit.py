"""CPU-load kit (crowd + physics debris). Original procedural pedestrians (made here, CC0 1.0) and single
CC0 Poly Haven props / a procedural concrete chunk for the Chaos debris. Exports only these meshes and
merges their CC0 slots into art/export/cc0_slots.json. Run: blender -b --python cpu_kit.py"""
import sys, os, json, math, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector, noise
from omab_lib import reset, mat, cyl, bake, export, obj_from_bm, EXPORT
from surf_lib import *
import cc0_kit
from cc0_kit import ph, ground, xf, bounds, join, acg, SLOTS

def limb(name, slot, pts, radii, seg=8):
    """Tapered tube along points (sleeves, trouser legs)."""
    o = pipe(name, slot, pts, 1.0, seg); n = len(pts)
    for v in o.data.vertices:          # pipe() writes ring after ring, seg vertices each
        k = min(v.index // seg, n - 1); c = Vector(pts[k]); v.co = c + (v.co - c) * radii[k]
    return o

def coat(name, h, wide, hem, seg=16, flare=.27, slot="Paint"):
    """Rain coat as stacked rings: shoulders, waist, a hem that swings with the stride and has soft folds."""
    rows = [(hem, flare, .20, .10), (hem + .22, flare * .93, .185, .07), (.98 * h, .195, .145, .02), (1.12 * h, .190, .145, .01), (1.30 * h, .215, .155, 0), (1.41 * h, .215, .140, 0), (1.47 * h, .165, .110, 0), (1.505 * h, .085, .085, 0)]
    bm = bmesh.new(); R = []
    for z, ry, rx, f in rows:
        R.append([bm.verts.new(((rx + f * .30 * math.sin(3 * a + 1)) * math.cos(a) + f * .35 * math.sin(a), (ry * wide) * math.sin(a), z - f * .12 * math.cos(2 * a))) for a in [2 * math.pi * k / seg for k in range(seg)]])
    for A, B in zip(R, R[1:]):
        for k in range(seg): bm.faces.new((A[k], A[(k + 1) % seg], B[(k + 1) % seg], B[k]))
    bm.faces.new(R[0][::-1]); bm.normal_update(); shade(bm, 50); return obj_from_bm(bm, name, slot)

def head(name, h, hood):
    """Face in shadow under a hood (or a cap and a lit visor)."""
    z = 1.62 * h; o = [cyl("neck", "Dark", .055, .12, loc=(.005, 0, 1.51 * h), seg=8)]
    if hood:
        o.append(lathe("skull", [(.05, -.11, "Dark"), (.08, -.05, "Dark"), (.085, .03, "Dark"), (.05, .09, "Dark"), (0, .10, "Dark")], 10, (.018, 0, z + .01)))
        hood = [(-.055, .118, .135, -.03), (.02, .116, .142, -.01), (.085, .100, .128, .0), (.112, .080, .105, -.004), (.090, .072, .096, -.004)]     # rings front-facing: x, half width, half height, z shift
        bm = bmesh.new(); R = [[bm.verts.new((x, a * math.cos(t), z + dz + b * math.sin(t))) for t in [2 * math.pi * k / 12 for k in range(12)]] for x, a, b, dz in [(-.125, .055, .07, -.045)] + hood]
        for A, B in zip(R, R[1:]):
            for k in range(12): bm.faces.new((A[k], A[(k + 1) % 12], B[(k + 1) % 12], B[k]))
        bm.faces.new(R[0][::-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.normal_update(); shade(bm, 55); o.append(obj_from_bm(bm, "hood", "Paint"))
    else:
        o.append(lathe("skull", [(.05, -.13, "Dark"), (.085, -.08, "Dark"), (.10, 0, "Dark"), (.098, .06, "Dark"), (.065, .12, "Dark"), (0, .14, "Dark")], 12, (.01, 0, z + .02)))
        o.append(rbox("visor", "EmitGlyph", (.03, .165, .035), (.095, 0, z + .045), (0, .1, 0), .010)); o.append(rbox("resp", "Chrome", (.05, .09, .06), (.095, 0, z - .045), b=.018))
        for s in (-1, 1): o.append(cyl(f"ear{s}", "Chrome", .035, .03, loc=(.005, s * .105, z + .02), rot=(math.pi / 2, 0, 0), seg=10))
    return o

def umbrella(cx, cy, top, r=.565):
    """Eight-panel canopy, scalloped between the ribs, lit rim, shaft and handle."""
    o = []; bm = bmesh.new(); n = 16; prof = ((.02, 0), (.42, -.045), (.78, -.135), (1.0, -.235)); R = []
    for q, dz in prof:
        R.append([bm.verts.new((cx + r * q * (1 if k % 2 == 0 else 1 - .045 * q) * math.cos(2 * math.pi * k / n), cy + r * q * (1 if k % 2 == 0 else 1 - .045 * q) * math.sin(2 * math.pi * k / n), top + dz + (0 if k % 2 == 0 else .018 * q))) for k in range(n)])
    for A, B in zip(R, R[1:]):
        for k in range(n): bm.faces.new((A[k], B[k], B[(k + 1) % n], A[(k + 1) % n]))
    rim = [v.co.copy() for v in R[-1]]
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=.006); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.normal_update(); shade(bm, 24); o.append(obj_from_bm(bm, "canopy", "Dark"))
    o.append(pipe("rim", "EmitGlyph", rim + [rim[0]], .009, 5)); o.append(pipe("shaft", "Chrome", [(cx, cy, top + .035), (cx, cy, top - .5), (cx - .02, cy, 1.16)], .009, 6))
    for k in range(0, n, 2): a = 2 * math.pi * k / n; o.append(rod(f"rib{k}", "Chrome", (cx, cy, top - .30), (cx + r * .6 * math.cos(a), cy + r * .6 * math.sin(a), top - .105), .004, 3, caps=False))
    return o

def ped(name, h=1.0, wide=1.0, brolly=True, pack=False, seed=1):
    """Pedestrian caught mid-stride, facing +X, lower foot at z=0 (~1.75 m, ~2.2 m with umbrella). Instanced by the thousand:
    keep under ~2k tris."""
    o = []; st = {1: .20, 2: .26, 3: .15}[seed]
    for s in (-1, 1):                  # legs: one forward on the heel, one pushing off behind
        x = s * st; y = s * .095 * wide; lift = .0 if s > 0 else .055
        o.append(limb(f"leg{s}", "Dark", [(0, y * .9, .86 * h), (x * .42 + .05, y, .47 * h), (x * .95, y, .12 + lift)], (.092, .068, .052)))
        o.append(prism(f"shoe{s}", "Dark", [(-.085, .0), (.165, .0), (.175, .035), (.07, .085), (.04, .15), (-.075, .15)], .095, (x, y, .012 + lift), (0, 0 if s > 0 else .30, 0), .014)); o.append(rbox(f"sole{s}", "Chrome" if seed == 2 else "Dark", (.265, .10, .022), (x + .04, y, .011 + lift * .82), (0, 0 if s > 0 else .30, 0), .005))
    hem = {1: .46, 2: .72, 3: .52}[seed] * h; o.append(coat("coat", h, wide, hem, flare={1: .27, 2: .235, 3: .29}[seed]))
    sh = (.0, .205 * wide, 1.385 * h); cap = (.0, .12 * wide, 1.455 * h)
    o.append(limb("armL", "Paint", [cap, sh, (-.07, .275 * wide, 1.17 * h), (.07, .275 * wide, .955 * h)], (.045, .070, .058, .046))); o.append(rbox("handL", "Dark", (.075, .045, .09), (.095, .272 * wide, .92 * h), (0, -.4, 0), .015))
    if brolly:
        cx, cy = .20, -.08; o.append(limb("armR", "Paint", [(0, -cap[1], cap[2]), (sh[0], -sh[1], sh[2]), (.06, -.275 * wide, 1.17 * h), (cx - .03, cy - .03, 1.27 * h)], (.045, .070, .058, .044))); o.append(rbox("handR", "Dark", (.065, .065, .085), (cx - .01, cy - .005, 1.30 * h), b=.018)); o += umbrella(cx, cy, 2.17 * h)
    else:
        o.append(limb("armR", "Paint", [(0, -cap[1], cap[2]), (sh[0], -sh[1], sh[2]), (.03, -.285 * wide, 1.17 * h), (.20, -.25 * wide, 1.05 * h)], (.045, .070, .058, .046))); o.append(rbox("handR", "Dark", (.08, .045, .07), (.245, -.245 * wide, 1.045 * h), b=.015)); o.append(rbox("phone", "EmitGlyph", (.008, .065, .12), (.262, -.21 * wide, 1.10 * h), (0, -.5, 0), .003))
    for z in (hem + .10, 1.24 * h): o.append(tape(h, wide, z, hem, seed))
    if seed == 3: o += [lathe("scarf", [(.07, -.03, "Paint"), (.105, -.02, "Paint"), (.11, .015, "Paint"), (.075, .035, "Paint")], 12, (.01, 0, 1.50 * h)), prism("bag", "Dark", [(-.17, -.15), (.17, -.15), (.15, .12), (-.15, .12)], .10, (-.02, .33 * wide, .86 * h), b=.02), pipe("strap", "Dark", [(-.10, .33 * wide, .97 * h), (-.12, .10, 1.40 * h), (-.02, -.16 * wide, 1.47 * h)], .012, 4, 2)]
    o += head("head", h, seed != 2)
    if pack:
        X = -.255 if seed == 2 else -.24; o += [rbox("pack", "Dark", (.19, .30, .43), (X, 0, 1.20 * h), (0, .06, 0), .045), rbox("pkt", "Dark", (.07, .22, .18), (X - .11, 0, 1.10 * h), (0, .06, 0), .025), rbox("pled", "EmitGlyph", (.012, .20, .018), (X - .10, 0, 1.33 * h), b=.004)]
        for s in (-1, 1): o.append(pipe(f"ps{s}", "Dark", [(X + .06, s * .11, 1.38 * h), (0, s * .125, 1.495 * h), (.15, s * .13, 1.34 * h), (.10, s * .17, 1.10 * h)], .014, 4, 1))
    return bake(o, name)

def tape(h, wide, z, hem, seed):
    """Reflective LED piping that follows the coat's outline at height z."""
    t = (z - hem); low = z < h; f = {1: .27, 2: .235, 3: .29}[seed]; ry, rx = (f * .97, .196) if low else (.21, .156)
    pts = [((rx + (.09 if low else 0) * .30 * math.sin(3 * a + 1)) * 1.03 * math.cos(a) + (.03 if low else 0) * math.sin(a), ry * wide * 1.03 * math.sin(a), z) for a in [2 * math.pi * k / 16 for k in range(17)]]
    return pipe(f"tape{z:.2f}", "EmitGlyph", pts, .009, 4)

def chunk(name, seed):
    """Broken concrete chunk with flat fracture faces and bent rebar. Same box as before (it sets the Chaos collider)."""
    rng = random.Random(seed); c = acg("Concrete034"); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=4, radius=.5)
    for _ in range(11):                # slice off facets
        n = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized(); k = rng.uniform(.30, .42)
        for v in bm.verts:
            d = v.co.dot(n) - k
            if d > 0: v.co -= n * d
    for v in bm.verts: v.co += v.co.normalized() * (noise.noise(v.co * 9) * .012 + noise.noise(v.co * 24) * .006)
    lo = [min(v.co[i] for v in bm.verts) for i in range(3)]; hi = [max(v.co[i] for v in bm.verts) for i in range(3)]; size = (.50, .372, .270)
    for v in bm.verts: v.co = Vector([(v.co[i] - (lo[i] + hi[i]) / 2) / (hi[i] - lo[i]) * size[i] for i in range(3)])
    bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(5), verts=bm.verts, edges=bm.edges); bmesh.ops.triangulate(bm, faces=bm.faces); bm.normal_update(); shade(bm, 28)
    o = [obj_from_bm(bm, name, c)]; r = "X_acg_Metal041B"; acg("Metal041B")
    o += [pipe("rb0", r, [(.10, .05, .02), (.22, .07, .045), (.262, .05, .09)], .008, 6, 2), pipe("rb1", r, [(.10, -.07, -.03), (.23, -.09, -.02), (.258, -.10, -.06)], .008, 6, 2), pipe("rb2", r, [(-.10, .0, .03), (-.23, -.02, .04), (-.263, .01, .085)], .008, 6, 2)]
    o = bake(o, name); ground([o]); return join([o], name)

def prop(aid, name, only=None, skip=(), dec=None):
    p = ph(aid, only=only, skip=skip); ground(p); mn, mx = bounds(p)
    print("OMAB_DIMS", name, [round(mx[i] - mn[i], 3) for i in range(3)])
    return join(p, name, decimate=dec)

if __name__ == "__main__":
    for nm, fn in (("SM_PedA", lambda: ped("SM_PedA", 1.0, 1.0, True, False, 1)), ("SM_PedB", lambda: ped("SM_PedB", 1.06, 1.08, False, True, 2)),
                   ("SM_PedC", lambda: ped("SM_PedC", .94, .95, True, True, 3)),
                   ("SM_DebrisCrate", lambda: prop("plastic_crate_01", "SM_DebrisCrate", dec=.16)), ("SM_DebrisBox", lambda: prop("cardboard_box_01", "SM_DebrisBox", dec=.13)),
                   ("SM_DebrisWood", lambda: prop("wooden_crate_02", "SM_DebrisWood", dec=.6)), ("SM_DebrisBag", lambda: prop("trashbag", "SM_DebrisBag", dec=.6)),
                   ("SM_DebrisChunk", lambda: chunk("SM_DebrisChunk", 7))):
        reset(); o = fn(); export(o, nm)
    p = os.path.join(EXPORT, "cc0_slots.json"); allslots = json.load(open(p)); new = [k for k in SLOTS if k not in allslots]
    allslots.update(SLOTS); json.dump(allslots, open(p, "w"), indent=1, sort_keys=True)
    print("OMAB_CPUKIT_DONE", sorted(SLOTS), "new:", new)
