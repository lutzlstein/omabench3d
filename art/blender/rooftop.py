"""Rooftop dressing for T2 'Skyline'. Signs carry invented rune glyphs (no words, no fonts).
Signs and the billboard are exported from here; helipad, HVAC, antenna, railing and water tank are finished by
cc0_kit.py, which adds the Poly Haven props. Run: blender -b --python rooftop.py"""
import sys, os, math, random; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from omab_lib import *
from surf_lib import *

def neon_line(prefix, slot, n, cell, rng, origin, y, vertical=True, r=.035, back=True):
    """Rune glyphs bent from neon tube: lit tube on stand-offs in front of a dark channel."""
    o = []; sc = cell / 4
    for g in range(n):
        ox, oz = (origin[0], origin[1] - g * cell * 1.5) if vertical else (origin[0] + g * cell * .9, origin[1])
        for s, (a, b) in enumerate(glyph_strokes(rng)):
            p, q = Vector((ox + a[0] * sc, y, oz + a[1] * sc)), Vector((ox + b[0] * sc, y, oz + b[1] * sc)); d = (q - p).normalized() * r
            o.append(rod(f"{prefix}{g}_{s}", slot, p - d, q + d, r, 8))
            if back:
                c = rbox(f"{prefix}b{g}_{s}", "Chrome", ((q - p).length + r * 5, .035, r * 4.2), (p + q) / 2 + Vector((0, r + .035, 0)), (0, -math.atan2(q.z - p.z, q.x - p.x), 0), .008); o.append(c)
            for t in (.2, .8): o.append(rod(f"{prefix}s{g}{s}{t}", "Dark", p.lerp(q, t), p.lerp(q, t) + Vector((0, r + .05, 0)), r * .45, 5, caps=False))
    return o

def helipad():
    seg = 8; H = math.pi / 8
    o = [lathe("deck", [(7.45, 0, PLATE), (7.62, 0, PLATE), (7.62, .20, PLATE), (7.50, .25, CONC), (0, .25, CONC)], seg, rot=(0, 0, H))]
    for i in range(seg):       # edge angle + folded-out safety net on outriggers
        a0, a1 = H + 2 * math.pi * i / seg, H + 2 * math.pi * (i + 1) / seg; P = lambda r, a, z: (r * math.cos(a), r * math.sin(a), z)
        o.append(rod(f"edge{i}", PLATE, P(7.60, a0, .24), P(7.60, a1, .24), .035, 6)); o.append(rod(f"net{i}", RUST, P(8.12, a0, .17), P(8.12, a1, .17), .022, 6))
        A, B = [Vector(P(7.6, a, .17)) for a in (a0, a1)]; C, D = [Vector(P(8.12, a, .17)) for a in (a0, a1)]
        for k in range(7): t = k / 7; o.append(rod(f"out{i}{k}", RUST, A.lerp(B, t), C.lerp(D, t), .018, 5, caps=False))
        for k in (1, 2): o.append(rod(f"wire{i}{k}", RUST, A.lerp(C, k / 3), B.lerp(D, k / 3), .007, 4, caps=False))
        m = (a0 + a1) / 2; o.append(rbox(f"drain{i}", "Dark", (.10, 2.2, .012), P(6.72, m, .252), (0, 0, m), .003))
    def ring(n, r, w, z, slot, gap=0.0, m=48):
        bm = bmesh.new()
        for i in range(m):
            a, b = 2 * math.pi * i / m, 2 * math.pi * (i + 1 - gap) / m
            bm.faces.new([bm.verts.new((q * math.cos(t), q * math.sin(t), z)) for q, t in ((r - w / 2, a), (r + w / 2, a), (r + w / 2, b), (r - w / 2, b))])
        return obj_from_bm(bm, n, slot)
    o += [ring("tlof", 6.2, .28, .256, "Marking", .35, 36), ring("aim", 3.6, .34, .256, "Marking"), ring("aim2", 3.22, .06, .256, "Marking")]
    rng = random.Random(77)    # centre emblem: a flat rune (invented)
    for s, (a, b) in enumerate(glyph_strokes(rng)):
        p0, p1 = Vector(((a[0] - 1) * 1.05, (a[1] - 2) * 1.05, .257)), Vector(((b[0] - 1) * 1.05, (b[1] - 2) * 1.05, .257)); d = p1 - p0
        o.append(box(f"emb{s}", "Marking", (d.length + .34, .34, .006), loc=tuple((p0 + p1) / 2), rot=(0, 0, math.atan2(d.y, d.x))))
    for k in range(4):         # approach chevrons + slab joints + tie-downs
        a = k * math.pi / 2
        for j in range(3):
            for s in (-1, 1): r = 4.35 + j * .42; o.append(box(f"chev{k}{j}{s}", "Marking", (.62, .13, .006), loc=(r * math.cos(a) - s * .2 * math.sin(a), r * math.sin(a) + s * .2 * math.cos(a), .257), rot=(0, 0, a + s * 2.3)))
        o.append(box(f"joint{k}", "Dark", (7.0, .025, .004), loc=(3.7 * math.cos(a + H), 3.7 * math.sin(a + H), .2535), rot=(0, 0, a + H)))
        for r in (2.4, 5.3): b = a + math.pi / 4; o.append(lathe(f"tie{k}{r}", [(.12, 0, PLATE), (.11, .012, PLATE), (.06, .012, "Dark"), (0, .004, "Dark")], 12, (r * math.cos(b), r * math.sin(b), .25)))
    for i in range(16):        # caged perimeter lights
        a = 2 * math.pi * (i + .5) / 16; q = (7.22 * math.cos(a), 7.22 * math.sin(a), .25)
        o.append(lathe(f"lt{i}", [(.15, 0, "Chrome"), (.13, .03, "Chrome"), (.09, .035, "EmitAmber"), (.085, .085, "EmitAmber"), (.05, .115, "EmitAmber"), (0, .12, "EmitAmber")], 12, q))
    o.append(rbox("ramp", PLATE, (1.3, .55, .04), (0, -7.84, .19), (.12, 0, 0), .01))
    return uv_scale(bake(o, "SM_Helipad"), CONC, .3)

def fan_stack(p, x, y, z, r, h):
    """Condenser fan: shroud, blades, motor and a wire guard."""
    o = [lathe(p + "sh", [(r * 1.08, 0, PLATE), (r * 1.0, h * .35, PLATE), (r * 1.04, h, PLATE), (r * .97, h, "Dark"), (r * .93, h * .3, "Dark"), (0, h * .15, "Dark")], 28, (x, y, z)), lathe(p + "mo", [(r * .2, h * .3, "Dark"), (r * .2, h * .8, "Dark"), (r * .15, h * .86, "Chrome"), (0, h * .86, "Chrome")], 14, (x, y, z))]
    for k in range(5): a = 2 * math.pi * k / 5; o.append(rbox(f"{p}bl{k}", "Chrome", (r * .72, r * .30, .012), (x + r * .55 * math.cos(a), y + r * .55 * math.sin(a), z + h * .6), (.42, 0, a), .004))
    for k, q in enumerate((.3, .52, .74, .96)): o.append(pipe(f"{p}g{k}", "Chrome", [(x + r * q * math.cos(t), y + r * q * math.sin(t), z + h + .015) for t in [2 * math.pi * i / 24 for i in range(25)]], .006, 4))
    for k in range(4): a = math.pi * k / 4; o.append(rod(f"{p}s{k}", "Chrome", (x - r * math.cos(a), y - r * math.sin(a), z + h + .02), (x + r * math.cos(a), y + r * math.sin(a), z + h + .02), .007, 4, caps=False))
    return o

def hvac_base():
    """Packaged rooftop unit on a steel dunnage frame. cc0_kit bolts two Poly Haven condensers next to it. Top stays under
    1.5 m: the T2 camera flies right over one of these."""
    o = []
    for y in (-.85, .85): o.append(ibeam(f"bm{y}", RUST, 3.5, .16, .12, (0, y, .20)))
    for x in (-1.6, -.55, .55, 1.6):
        o.append(ibeam(f"cr{x}", RUST, 1.6, .10, .08, (x, 0, .23), math.pi / 2))
        for y in (-.85, .85): o.append(rbox(f"ft{x}{y}", CONC, (.34, .30, .12), (x, y, .06), b=.02))
    X, Z = .62, .30            # cabinet: x -.48 .. 1.72
    o += [rbox("cab", "Paint", (2.2, 1.5, .88), (X, 0, Z + .44), b=.025), rbox("lid", PLATE, (2.28, 1.58, .045), (X, 0, Z + .90), b=.012), rbox("plinth", "Dark", (2.24, 1.54, .07), (X, 0, Z + .035), b=.01)]
    for s in (-1, 1):
        for k in range(3): o.append(rbox(f"fr{s}{k}", "Dark", (.62, .02, .60), (X - .70 + k * .70, s * .752, Z + .46), b=.006))
        for k in range(3):
            if s < 0 or k < 2:
                for j in range(9): o.append(rbox(f"lv{s}{k}{j}", "Paint", (.58, .05, .012), (X - .70 + k * .70, s * .770, Z + .20 + j * .064), (s * -.6, 0, 0), .003))
    o += [rbox("door", "Paint", (.60, .03, .64), (X + .70, .765, Z + .46), b=.01), rbox("dh", "Chrome", (.03, .04, .14), (X + .48, .79, Z + .46), b=.006), rbox("lab", "Marking", (.16, .006, .11), (X + .78, .783, Z + .66), b=.002)]
    for x in (-.52, .52): o += fan_stack(f"f{x}", X + x, 0, Z + .92, .46, .20)
    # Conduits and refrigerant lines from the condensers into the cabinet, disconnect box.
    for k in range(3): o.append(pipe(f"ln{k}", ("Chrome", "Dark", RUST)[k], [(-1.05, -.30 + k * .10, .36), (-.75, -.30 + k * .10, .34), (-.62, -.30 + k * .10, .42), (-.48, -.30 + k * .10, .50)], .022 - k * .004, 8, 4))
    o += [rbox("disc", "Paint", (.10, .26, .36), (-.53, .48, .80), b=.012), rod("dcon", "Chrome", (-.53, .48, .30), (-.53, .48, .62), .018, 8), rbox("dled", "EmitAmber", (.01, .03, .03), (-.584, .40, .90), b=.003)]
    return bake(o, "hvac_base")

def antenna():
    """14 m lattice mast: sector panels, dishes, whips, cable tray, ladder, beacons."""
    o = [rbox("pad", CONC, (1.5, 1.5, .22), (0, 0, .11), b=.03), rbox("bp", PLATE, (1.1, 1.1, .04), (0, 0, .24), b=.008)]
    o += truss("t0", RUST, .24, 7.0, .46, .30, 9, .04, 3); o += truss("t1", RUST, 7.0, 11.6, .30, .17, 8, .032, 3)
    o += [rod("top", "Chrome", (0, 0, 11.5), (0, 0, 13.7), .045, 10), lathe("fl", [(.36, -.03, PLATE), (.36, .03, PLATE), (0, .03, PLATE)], 12, (0, 0, 7.0)), lathe("fl2", [(.22, -.03, PLATE), (.22, .03, PLATE), (0, .03, PLATE)], 12, (0, 0, 11.6))]
    for k in range(3):         # sector ring at 10.6 m
        a = 2 * math.pi * k / 3 + .3; c, s = math.cos(a), math.sin(a); P = lambda r, t, z: (r * c - t * s, r * s + t * c, z)
        for z in (10.2, 11.0): o.append(rod(f"arm{k}{z}", RUST, P(.1, 0, z), P(.62, 0, z), .025, 6)); o.append(rod(f"bar{k}{z}", RUST, P(.62, -.48, z), P(.62, .48, z), .022, 6))
        for t in (-.36, .06, .40):
            w = .22 if t != .06 else .14; o.append(rbox(f"pan{k}{t}", "Paint", (.10, w, 1.45), P(.72, t, 10.6), (0, .05, a), .03)); o.append(rod(f"pp{k}{t}", "Chrome", P(.64, t, 9.85), P(.64, t, 11.35), .018, 6))
            o.append(pipe(f"jmp{k}{t}", "Dark", [P(.70, t, 9.88), P(.60, t * .8, 9.6), P(.3, t * .3, 9.5), P(.14, 0, 9.3)], .012, 5, 2))
        o.append(rbox(f"rru{k}", PLATE, (.14, .24, .36), P(.36, .0, 9.75), (0, 0, a), .02))
    for i, (z, a, r) in enumerate(((8.4, -.4, .46), (6.2, 2.2, .40), (5.0, .9, .30))):    # microwave drums / dish
        c, s = math.cos(a), math.sin(a); q = (c * (.42 + i * .03), s * (.42 + i * .03), z)
        o.append(lathe(f"dish{i}", [(0, -.10, PLATE), (r * .55, -.07, PLATE), (r, .02, "Paint"), (r, .16, "Paint"), (r * .96, .18, "Paint"), (0, .22 if i else .05, "Paint")], 24, q, (0, math.pi / 2, a)))
        o.append(rod(f"dm{i}", RUST, (0, 0, z), (c * .36, s * .36, z), .035, 8))
    for i, (x, y, z0, z1) in enumerate(((.26, 0, 11.7, 13.4), (-.15, .22, 11.7, 13.0), (-.15, -.22, 11.7, 12.6))): o += [rod(f"wh{i}", "Paint", (x, y, z0), (x, y, z1), .02, 8, .012), rod(f"wa{i}", RUST, (0, 0, z0 + .05), (x, y, z0 + .05), .015, 5)]
    for i in range(6): z = 12.5 + i * .13; o.append(rod(f"yg{i}", "Chrome", (0, -.34 + i * .025, z), (0, .34 - i * .025, z), .008, 5))
    for z in (14.05, 7.35): o.append(lathe(f"bk{z}", [(.11, -.28, "Chrome"), (.12, -.10, "Chrome"), (.10, -.09, "EmitRed"), (.10, .08, "EmitRed"), (.06, .13, "EmitRed"), (0, .14, "EmitRed")], 14, (0, 0, z) if z > 10 else (.44, .0, z)))
    o.append(rod("bk2a", RUST, (.1, 0, 7.05), (.44, 0, 7.05), .02, 6)); o.append(rod("mast2", "Chrome", (0, 0, 13.6), (0, 0, 13.8), .05, 8))
    o += ladder("ld", RUST, -.36, 0, .3, 9.2, .34, math.pi, step=.32)
    for k in range(4): o.append(pipe(f"cb{k}", "Dark", [(.12 + k * .035, -.16, 9.4), (.12 + k * .035, -.17, 5), (.13 + k * .035, -.19, 1.2), (.34 + k * .035, -.42, .55), (.52, -.58 + k * .03, .42)], .014, 5, 2))
    o += [rbox("cabn", "Paint", (.5, .36, .95), (.52, -.56, .74), b=.02), rbox("cabt", PLATE, (.56, .42, .04), (.52, -.56, 1.23), b=.01), rbox("cled", "EmitAmber", (.05, .012, .02), (.40, -.745, 1.08), b=.003)]
    for j in range(5): o.append(rbox(f"cl{j}", "Dark", (.36, .012, .014), (.52, -.742, .42 + j * .045), b=.002))
    return bake(o, "antenna")

def railing():
    """4 m guard rail: welded posts, handrail, picket infill, kick plate. Segments butt together at x = ±2."""
    o = []
    for x in (-1.98, -.66, .66):
        o += [rod(f"p{x}", "Dark", (x, 0, 0), (x, 0, 1.12), .028, 8), rbox(f"bp{x}", PLATE, (.16, .12, .016), (x, 0, .008), b=.004), pipe(f"br{x}", "Dark", [(x, 0, 1.06), (x, -.045, 1.09), (x, -.045, 1.17)], .012, 5)]
        for s in (-1, 1): o.append(rod(f"bt{x}{s}", "Chrome", (x + s * .06, 0, .01), (x + s * .06, 0, .035), .012, 6))
    o += [rod("top", "Chrome", (-2, -.045, 1.20), (2, -.045, 1.20), .032, 10), rod("r1", "Dark", (-2, 0, 1.06), (2, 0, 1.06), .018, 6), rod("r0", "Dark", (-2, 0, .20), (2, 0, .20), .018, 6), rbox("kick", PLATE, (4.0, .012, .13), (0, .03, .09), b=.003)]
    for i in range(35):
        x = -1.89 + i * .1101
        if min(abs(x - q) for q in (-1.98, -.66, .66)) > .05: o.append(rod(f"k{i}", "Dark", (x, 0, .20), (x, 0, 1.06), .009, 5, caps=False))
    return bake(o, "SM_Railing")

def tank():
    """Stave water tank on a braced steel stand, with hoops, hatch, riser pipe and caged ladder."""
    o = []; R, z0, z1 = 1.92, 2.22, 5.35; n = 44
    bm = bmesh.new()           # staves: each plank slightly proud of the joint next to it
    for i in range(n):
        a, b = 2 * math.pi * i / n, 2 * math.pi * (i + 1) / n; g = .07 / R / 6
        pts = [(R - .022, a), (R, a + g), (R, b - g), (R - .022, b)]
        lo = [bm.verts.new((r * math.cos(t), r * math.sin(t), z0)) for r, t in pts]; hi = [bm.verts.new((r * math.cos(t), r * math.sin(t), z1)) for r, t in pts]
        for k in range(3): bm.faces.new((lo[k], lo[k + 1], hi[k + 1], hi[k]))
    o.append(obj_from_bm(bm, "staves", GREEN)); o.append(lathe("floor", [(R - .03, z0, GREEN), (0, z0, GREEN)], n))
    for i, z in enumerate((2.32, 2.52, 2.76, 3.04, 3.38, 3.78, 4.24, 4.74, 5.22)):     # hoops crowd toward the base, where pressure is highest
        o.append(lathe(f"hp{i}", [(R - .005, z - .016, RUST), (R + .022, z - .01, RUST), (R + .022, z + .01, RUST), (R - .005, z + .016, RUST)], n)); a = .5 + i * .7
        o.append(rbox(f"lg{i}", RUST, (.06, .20, .07), ((R + .04) * math.cos(a), (R + .04) * math.sin(a), z), (0, 0, a), .012))
    o.append(lathe("roof", [(R - .1, z1 - .02, "Dark"), (R + .16, z1 - .06, GREEN), (R + .17, z1 - .02, GREEN), (R * .5, z1 + .62, GREEN), (.16, z1 + 1.02, GREEN), (.14, z1 + 1.12, RUST), (.22, z1 + 1.14, RUST), (.12, z1 + 1.22, RUST), (0, z1 + 1.24, RUST)], 24))
    for k in range(12): a = 2 * math.pi * k / 12; c, s = math.cos(a), math.sin(a); o.append(pipe(f"rb{k}", RUST, [((R + .15) * c, (R + .15) * s, z1 - .01), (R * .5 * c, R * .5 * s, z1 + .635), (.17 * c, .17 * s, z1 + 1.03)], .016, 5))
    o.append(rbox("hatch", RUST, (.62, .56, .06), (1.18, .0, z1 + .47), (0, .62, 0), .012)); o.append(rbox("hh", "Chrome", (.03, .2, .03), (1.42, 0, z1 + .36), (0, .62, 0), .006))
    legs = [(sx * 1.42, sy * 1.42) for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    for k, (x, y) in enumerate(legs):
        o += [rbox(f"ft{k}", CONC, (.62, .62, .22), (x, y, .11), b=.03), rbox(f"bp{k}", PLATE, (.36, .36, .03), (x, y, .235), b=.006)]
        o += [rbox(f"lw{k}", RUST, (.014, .18, 1.70), (x, y, 1.08), b=.002)] + [rbox(f"lf{k}{s}", RUST, (.18, .016, 1.70), (x, y + s * .09, 1.08), b=.002) for s in (-1, 1)]
        x2, y2 = legs[(k + 1) % 4]; o += [rod(f"xa{k}", RUST, (x, y, .40), (x2, y2, 1.75), .022, 6), rod(f"xb{k}", RUST, (x, y, 1.75), (x2, y2, .40), .022, 6), lathe(f"xc{k}", [(.07, -.02, PLATE), (.07, .02, PLATE), (0, .02, PLATE)], 8, ((x + x2) / 2, (y + y2) / 2, 1.075), (math.pi / 2, 0, math.pi / 2 if abs(x - x2) < .1 else 0))]
    for s in (-1, 1): o += [ibeam(f"gx{s}", RUST, 3.7, .20, .14, (0, s * 1.42, 1.98)), ibeam(f"gy{s}", RUST, 2.8, .16, .12, (s * 1.42, 0, 1.97), math.pi / 2)]
    for i in range(9): o.append(rbox(f"jo{i}", GREEN, (.10, 3.9 if 1 < i < 7 else 3.1, .12), (-1.72 + i * .43, 0, 2.14), b=.01))
    o += [pipe("riser", RUST, [(0, 0, 2.2), (0, 0, .75), (0, 0, .42), (.35, 0, .32), (1.2, .2, .30), (2.0, .4, .30)], .075, 10, 2), lathe("valve", [(.16, -.02, "Marking"), (.18, 0, "Marking"), (.16, .02, "Marking"), (.03, .02, "Marking"), (.03, -.10, "Chrome")], 14, (.62, .06, .52)), rod("vst", "Chrome", (.62, .06, .30), (.62, .06, .52), .02, 6)]
    o += ladder("ld", RUST, 0, 2.03, .15, 5.5, .42, math.pi / 2)
    for z in (2.6, 4.2, 5.3): o.append(rod(f"ls{z}", RUST, (0, 1.88, z), (0, 2.03, z), .015, 5))
    return uv_scale(bake(o, "tank"), GREEN, .5)

def sign_vertical(name, seed, n=5):
    """Projecting blade sign: folded steel cabinet, border tubes, neon runes, wall brackets, transformer."""
    rng = random.Random(seed); H = n * 1.5 + .6
    o = [rbox("back", "Dark", (1.56, .24, H - .1), (0, .02, H / 2), b=.05), rbox("face", "Dark", (1.30, .02, H - .4), (0, -.105, H / 2), b=.006)]
    for s in (-1, 1):
        o += [rbox(f"ed{s}", "Chrome", (.07, .30, H), (s * .80, .02, H / 2), b=.02), rod(f"bt{s}", "EmitGlyph", (s * .70, -.135, .30), (s * .70, -.135, H - .30), .016, 8)]
        o.append(rbox(f"cp{s}", "Chrome", (1.74, .34, .12), (0, .02, H / 2 + s * (H / 2)), b=.03)); o.append(rod(f"bh{s}", "EmitGlyph", (-.70, -.135, H / 2 + s * (H / 2 - .30)), (.70, -.135, H / 2 + s * (H / 2 - .30)), .016, 8))
    for i in range(1, n): o.append(rbox(f"rib{i}", "Chrome", (1.52, .03, .025), (0, -.105, H - i * 1.5 - .20), b=.006))
    for i, z in enumerate((.9, H / 2, H - .9)): o += [rbox(f"brk{i}", "Dark", (.30, .10, .34), (0, .15, z), b=.015)] + [rod(f"bl{i}{k}", "Chrome", (k * .1, .09, z + .1), (k * .1, .20, z + .1), .018, 6) for k in (-1, 1)]
    for i in range(int(H / .55)): 
        for s in (-1, 1): o.append(rod(f"rv{i}{s}", "Chrome", (s * .80, -.14, .3 + i * .55), (s * .80, -.125, .3 + i * .55), .014, 6))
    o += [rbox("trf", "Dark", (.34, .12, .26), (.42, -.12, .16), b=.015), pipe("cab", "Dark", [(.42, -.12, .28), (.55, -.13, .5), (.62, -.10, .9)], .012, 5, 2)]
    o += neon_line("r", "EmitGlyph", n, 1.0, rng, (-.25, H - 1.35), -.165)
    return bake(o, name)

def sign_horizontal(name, seed, n=7):
    rng = random.Random(seed); W = n * .9 * 1.2 + .6; cx = W / 2 - .4
    o = [rbox("back", "Dark", (W - .1, .22, 1.84), (cx, .03, 1.0), b=.05), rbox("face", "Dark", (W - .36, .02, 1.56), (cx, -.085, 1.0), b=.006)]
    for s in (-1, 1):
        o += [rbox(f"ed{s}", "Chrome", (.08, .32, 1.96), (cx + s * (W / 2), .03, 1.0), b=.02), rbox(f"tp{s}", "Chrome", (W + .1, .32, .08), (cx, .03, 1.0 + s * .95), b=.02)]
        o += [rod(f"bh{s}", "EmitGlyph", (cx - W / 2 + .2, -.12, 1 + s * .78), (cx + W / 2 - .2, -.12, 1 + s * .78), .016, 8), rod(f"bv{s}", "EmitGlyph", (cx + s * (W / 2 - .2), -.12, .22), (cx + s * (W / 2 - .2), -.12, 1.78), .016, 8)]
    for x in (.4, W / 2 - .4, W - 1.2):       # braced posts
        o += [rbox(f"leg{x}", "Dark", (.12, .12, 2.0), (x, .18, -1.0), b=.015), rbox(f"bp{x}", "Chrome", (.34, .20, .03), (x, .17, -1.985), b=.006), rbox(f"cl{x}", "Chrome", (.20, .05, .14), (x, .12, -.04), b=.01)]
    for a, b in ((.4, W / 2 - .4), (W / 2 - .4, W - 1.2)): o += [rod(f"xa{a}", "Chrome", (a, .18, -1.8), (b, .18, -.2), .018, 6), rod(f"xb{a}", "Chrome", (a, .20, -.2), (b, .20, -1.8), .018, 6)]
    o += neon_line("r", "EmitGlyph", n, 1.2, rng, (.05, .40), -.15, vertical=False)
    return bake(o, name)

def billboard():
    """12 x 6 m LED wall: module grid, trussed back, catwalk with rail, ladder and gooseneck lamps."""
    rng = random.Random(9); z0, z1 = 3.0, 9.0
    o = [box("screen", "Screen", (12, .04, 6), loc=(0, .0, 6)), rbox("cab", "Dark", (12.1, .22, 6.1), (0, .135, 6), b=.02)]
    for s in (-1, 1): o += [rbox(f"fv{s}", "Chrome", (.14, .34, 6.36), (s * 6.1, .09, 6), b=.03), rbox(f"fh{s}", "Chrome", (12.34, .34, .14), (0, .09, 6 + s * 3.11), b=.03)]
    for i in range(1, 12): o.append(box(f"mv{i}", "Dark", (.014, .008, 6), loc=(-6 + i, -.023, 6)))
    for i in range(1, 6): o.append(box(f"mh{i}", "Dark", (12, .008, .014), loc=(0, -.023, z0 + i)))
    for i in range(7): x = -5.7 + i * 1.9; o.append(rbox(f"st{i}", "Dark", (.08, .12, 6.0), (x, .32, 6), b=.01))
    for z in (3.4, 6, 8.6): o.append(rbox(f"wl{z}", "Dark", (11.8, .10, .12), (0, .42, z), b=.01))
    for i in range(6): a, b = -5.7 + i * 1.9, -3.8 + i * 1.9; o.append(rod(f"bx{i}", "Dark", (a, .44, 3.4 if i % 2 else 8.6), (b, .44, 8.6 if i % 2 else 3.4), .025, 6))
    for x in (-4, 0, 4): o += [rbox(f"lg{x}", "Dark", (.30, .30, 3.2), (x, .50, 1.6), b=.02), rbox(f"bp{x}", "Chrome", (.62, .40, .05), (x, .48, .025), b=.01), rod(f"kn{x}", "Dark", (x + .9, .5, 3.0), (x + .12, .5, 1.5), .045, 8), rod(f"kp{x}", "Dark", (x - .9, .5, 3.0), (x - .12, .5, 1.5), .045, 8)]
    for i in range(2): a, b = (-4, 0) if i == 0 else (0, 4); o += [rod(f"xb{i}", "Dark", (a, .5, .3), (b, .5, 2.7), .03, 6), rod(f"xc{i}", "Dark", (a, .5, 2.7), (b, .5, .3), .03, 6)]
    o += [rbox("walk", "Dark", (12.5, .66, .05), (0, -.58, 2.84), b=.01), rbox("wk", "Chrome", (12.5, .02, .12), (0, -.90, 2.89), b=.004)]
    for i in range(13): x = -6.1 + i * 1.0167; o += [rod(f"rp{i}", "Chrome", (x, -.90, 2.86), (x, -.90, 3.62), .018, 6), rbox(f"wb{i}", "Dark", (.05, 1.0, .06), (x, -.40, 2.79), b=.006)]
    for z in (3.25, 3.62): o.append(rod(f"rl{z}", "Chrome", (-6.15, -.90, z), (6.15, -.90, z), .02, 8))
    for i in range(8):          # goosenecks lighting the face from the catwalk
        x = -5.25 + i * 1.5; o += [pipe(f"gn{i}", "Dark", [(x, -.88, 2.9), (x, -.93, 3.3), (x, -.93, 3.75), (x, -.84, 3.92)], .018, 6, 2), lathe(f"gl{i}", [(.03, .0, "Dark"), (.12, .10, "Chrome"), (.115, .12, "EmitWhite"), (0, .10, "EmitWhite")], 14, (x, -.85, 3.90), (-.95, 0, 0))]
    o += ladder("ld", "Dark", -5.3, .62, .05, 3.0, .4, math.pi / 2)
    for i in range(3): o.append(rbox(f"psu{i}", "Dark", (.7, .16, .5), (-3 + i * 3, .54, 5.2), b=.02)); o.append(pipe(f"pc{i}", "Dark", [(-3 + i * 3, .56, 4.95), (-3.1 + i * 3, .60, 4.2), (-3.6 + i * 3, .60, 3.4), (-4 + i * 4, .52, 2.9)], .02, 6, 2))
    o += neon_line("r", "EmitAmber", 8, .7, rng, (-2.6, 3.30), -.07, vertical=False, r=.026, back=False)
    return bake(o, "SM_Billboard")

if __name__ == "__main__":
    reset(); export(billboard(), "SM_Billboard")
    for nm, sd, fn in (("SM_SignV1", 11, sign_vertical), ("SM_SignV2", 23, sign_vertical), ("SM_SignH1", 37, sign_horizontal)):
        reset(); export(fn(nm, sd), nm)
