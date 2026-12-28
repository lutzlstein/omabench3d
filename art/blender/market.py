"""Street-market dressing + drone for T3 'Downpour'. Original designs; sign text is invented runes.
The drone is exported from here; stalls, vent and overpass are finished by cc0_kit.py, which adds the Poly Haven props.
Run: blender -b --python market.py"""
import sys, os, math, random; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from omab_lib import *
from surf_lib import *
from rooftop import neon_line

def drone():
    """Patrol quad (placed at 2.5x): faired body, carbon arms, ducted rotors, gimbal camera, nav lights."""
    S = []
    for x, w, h, z in ((.21, .030, .012, .004), (.18, .060, .026, .004), (.10, .084, .038, .006), (0, .090, .042, .006), (-.10, .078, .036, .008), (-.18, .052, .024, .012), (-.21, .028, .012, .014)):
        S.append([(x, w * .55, z - h), (x, w, z - h * .35), (x, w * .96, z + h * .2), (x, w * .62, z + h * .85), (x, w * .3, z + h), (x, 0, z + h * 1.04)])
    g = Grid("body", S); g.panel(g.faces((1, 2), (3, 4)), "Glass", .004, -.002); g.panel(g.faces((3, 4), (4,)), "Dark", .004, -.003); g.paint(g.faces(range(6), (0,)), "Dark"); g.seam(g.col_edges(3, (1, 2, 3)), .003)
    o = [g.done(), rbox("belly", "Dark", (.30, .10, .02), (0, 0, -.036), b=.006)]
    for i in range(4):
        a = math.pi / 4 + i * math.pi / 2; c, s = math.cos(a), math.sin(a); x, y = .262 * c, .262 * s
        o.append(prism(f"arm{i}", "Dark", [(.04, -.012), (.05, .012), (.24, .008), (.24, -.006)], .034, (0, 0, .002), (0, 0, a), .003)); o.append(rod(f"ln{i}", "Chrome", (.07 * c, .07 * s, .016), (.23 * c, .23 * s, .012), .004, 5))
        o.append(lathe(f"duct{i}", [(.108, -.020, "Dark"), (.113, -.016, "Paint"), (.113, .016, "Paint"), (.108, .024, "Chrome"), (.101, .020, "Dark"), (.099, -.016, "Dark")], 28, (x, y, .004), closed=True))
        o.append(lathe(f"mot{i}", [(.020, -.020, "Dark"), (.022, .012, "Chrome"), (.014, .022, "Chrome"), (0, .026, "Chrome")], 12, (x, y, .002)))
        for k in range(3): b = a + 2 * math.pi * k / 3; o.append(rod(f"sp{i}{k}", "Dark", (x, y, -.012), (x + .1 * math.cos(b), y + .1 * math.sin(b), -.012), .004, 4, caps=False))
        for k in range(3): b = a * 1.7 + 2 * math.pi * k / 3; o.append(rbox(f"bl{i}{k}", "Dark", (.078, .017, .0025), (x + .054 * math.cos(b), y + .054 * math.sin(b), .016), (.28, 0, b), .001))
        o.append(rbox(f"nav{i}", "EmitWhite" if c > 0 else "EmitRed", (.006, .026, .008), (x + .114 * c, y + .114 * s, .002), (0, 0, a), .001))
    for s in (-1, 1): o += [pipe(f"leg{s}", "Dark", [(.07, s * .05, -.03), (.08, s * .10, -.092), (-.08, s * .10, -.092), (-.07, s * .05, -.03)], .0055, 6), rod(f"ant{s}", "Dark", (-.15, s * .03, .03), (-.21, s * .05, .049), .0025, 5)]
    o += [rod("gim", "Chrome", (.135, 0, -.03), (.135, 0, -.05), .010, 8), rbox("yoke", "Dark", (.026, .070, .014), (.135, 0, -.048), b=.004), lathe("cam", [(0, -.030, "Dark"), (.022, -.026, "Dark"), (.026, .010, "Dark"), (.024, .024, "Chrome"), (.019, .026, "EmitBlue"), (0, .031, "EmitBlue")], 16, (.142, 0, -.072), (0, 1.75, 0))]
    o += [rbox("slit", "EmitBlue", (.004, .068, .006), (.206, 0, .006), b=.001), rod("tail", "EmitRed", (-.205, 0, .014), (-.214, 0, .014), .010, 8)]
    return bake(o, "SM_Drone")

def vent():
    """Cast street grate in a steel frame with a concrete collar: steam rises through the bars."""
    o = [lathe("shaft", [(.58, .012, "Dark"), (0, .008, "Dark")], 4, rot=(0, 0, math.pi / 4))]
    for k in range(4):
        a = k * math.pi / 2; c, s = math.cos(a), math.sin(a)
        o += [rbox(f"col{k}", CONC, (.13, 1.10 if k % 2 else .838, .05), (.485 * c, .485 * s, .022), (0, 0, a), .014), rbox(f"fr{k}", PLATE, (.045, .855 if k % 2 else .764, .058), (.405 * c, .405 * s, .030), (0, 0, a), .006)]
        o.append(lathe(f"bt{k}", [(.020, 0, PLATE), (.018, .010, PLATE), (0, .012, PLATE)], 6, (.485 * (c - s), .485 * (s + c), .045)))
    for i in range(17): o.append(rbox(f"bar{i}", RUST, (.016, .78, .05), (-.36 + i * .045, 0, .030), b=.003))
    for y in (-.26, 0, .26): o.append(rod(f"tie{y}", RUST, (-.38, y, .036), (.38, y, .036), .009, 6))
    for s in (-1, 1): o.append(rbox(f"lift{s}", "Dark", (.10, .03, .012), (0, s * .33, .058), b=.003))
    return bake(o, "SM_Vent")

def overpass():
    """32 m elevated span: haunched slab on steel girders with stiffeners, profiled parapets with rail, soffit lights, services."""
    L = 32.0; o = []
    o.append(prism("slab", CONC, [(-3.5, .02), (-3.5, .34), (0, .40), (3.5, .34), (3.5, .02), (3.1, -.14), (-3.1, -.14)], L, (0, 0, 0), (0, 0, math.pi / 2), .03))
    for y in (-2.45, 0, 2.45):
        o.append(ibeam(f"gird{y}", RUST, L, 1.10, .46, (0, y, -.70), t=.05))
        for i in range(17):
            for s in (-1, 1): o.append(rbox(f"stf{y}{i}{s}", RUST, (.03, .19, 1.0), (-15.6 + i * 1.95, y + s * .12, -.70), b=.004))
    for i in range(9):
        x = -15.6 + i * 3.9
        for y in (-1.225, 1.225): o += [rod(f"dx{i}{y}", RUST, (x, y - 1.0, -.32), (x, y + 1.0, -1.08), .035, 6), rod(f"dy{i}{y}", RUST, (x, y - 1.0, -1.08), (x, y + 1.0, -.32), .035, 6), rbox(f"db{i}{y}", RUST, (.09, 2.0, .09), (x, y, -1.12), b=.01)]
    for s in (-1, 1):          # parapet: sloped inner face, coping, tube rail, joints and scuppers
        for i in range(8):
            o.append(prism(f"par{s}{i}", CONC, [(s * 3.50, .02), (s * 3.50, .98), (s * 3.28, .98), (s * 3.20, .52), (s * 2.98, .36)], 3.97, (-14 + i * 4, 0, 0), (0, 0, math.pi / 2), .02))
            o.append(rod(f"scp{s}{i}", RUST, (-14 + i * 4, s * 3.30, .16), (-14 + i * 4, s * 3.5, .10), .05, 8))
        for i in range(17): o.append(rbox(f"rpst{s}{i}", PLATE, (.05, .09, .24), (-15.8 + i * 1.975, s * 3.39, 1.08), b=.01))
        o += [rod(f"rail{s}", "Chrome", (-16, s * 3.39, 1.21), (16, s * 3.39, 1.21), .04, 10), rod(f"cond{s}", "Dark", (-16, s * 2.95, -.22), (16, s * 2.95, -.22), .055, 8), rod(f"cond2{s}", RUST, (-16, s * 2.80, -.24), (16, s * 2.80, -.24), .035, 8)]
        for i in range(9): o.append(rbox(f"clip{s}{i}", PLATE, (.05, .34, .03), (-15 + i * 3.75, s * 2.88, -.16), b=.005))
        for i in range(16):    # batten lights under the soffit, white one side and amber the other
            x = -15 + i * 2; o += [rbox(f"lh{s}{i}", "Dark", (1.36, .20, .09), (x, s * 1.22, -.24), b=.02), rbox(f"ls{s}{i}", "EmitWhite" if s > 0 else "EmitAmber", (1.22, .11, .04), (x, s * 1.22, -.295), b=.01)]
    for s in (-1, 1): o += [rbox(f"exp{s}", PLATE, (.14, 6.0, .03), (s * 15.9, 0, .40), b=.006), rbox(f"brg{s}", CONC, (.5, 6.6, .30), (s * 13.5, 0, -1.24), b=.03)]
    for i in range(10): o.append(box(f"dash{i}", "Marking", (1.4, .12, .006), loc=(-14.4 + i * 3.2, 0, .404)))
    return uv_scale(uv_scale(bake(o, "SM_Overpass"), CONC, .4), RUST, .5)

def bulbs(p, a, b, drop, n, slot="EmitAmber"):
    """Festoon: sagging cable with small lit bulbs."""
    o = [pipe(p + "w", "Dark", sag(a, b, drop, 8), .007, 4)]; P = sag(a, b, drop, n + 1)
    for i, q in enumerate(P[1:-1]): o.append(lathe(f"{p}b{i}", [(.012, .0, "Dark"), (.013, -.03, slot), (.028, -.055, slot), (.024, -.078, slot), (0, -.088, slot)], 8, q))
    return o

def lantern(p, x, y, z, r, slot="EmitAmber"):
    """Ribbed paper lantern on a cord."""
    prof = [(r * .45, r * 1.05, "Dark"), (r * .5, r * .95, slot)] + [(r * (math.cos(t) * .55 + .47) * (1 if i % 2 else .965), r * .95 * math.sin(t), slot) for i, t in enumerate([1.05 - i * .30 for i in range(8)])] + [(r * .5, -r * .95, "Dark"), (r * .42, -r * 1.06, "Dark"), (0, -r * 1.06, "Dark")]
    return [lathe(p, prof, 14, (x, y, z)), rod(p + "c", "Dark", (x, y, z + r), (x, y, z + r + .28), .006, 4, caps=False), rod(p + "t", "Paint", (x, y, z - r * 1.06), (x, y, z - r * 1.9), .010, 5, .018)]

def stall_frame(w, d, kind):
    """Frame, counter, shelves, fabric awning and lighting shared by the three stalls; `kind` changes trade and dressing."""
    yf, yb = -d / 2, d / 2; o = []; hw = w / 2
    for s in (-1, 1):
        for y, h in ((yf, 2.42), (yb - .08, 2.80)): o += [rbox(f"ps{s}{y}", RUST, (.06, .06, h), (s * (hw - .03), y, h / 2), b=.008), rbox(f"pb{s}{y}", PLATE, (.15, .15, .02), (s * (hw - .03), y, .01), b=.004)]
        o += [rod(f"sr{s}", RUST, (s * (hw - .03), yf, 2.38), (s * (hw - .03), yb - .08, 2.76), .022, 6), rod(f"kb{s}", RUST, (s * (hw - .03), yf + .02, 1.95), (s * (hw - .03), yf + .45, 2.46), .016, 6), rod(f"tr{s}", RUST, (s * (hw - .03), yf, 1.62), (s * (hw - .03), yb - .08, 1.62), .014, 5)]
    # Awning: striped fabric that sags between ribs, scalloped valance, front bar.
    nx = max(6, int(w / .30)); ny = 4; X0, X1 = -hw - .15, hw + .15; Y0, Y1 = -1.12, yb - .02; zf = lambda x, t: 2.36 + .46 * t + .035 * abs(math.sin(math.pi * (x - X0) / .6)) * math.sin(math.pi * min(t + .1, 1)) * -1
    for i in range(nx):
        xa, xb = X0 + (X1 - X0) * i / nx, X0 + (X1 - X0) * (i + 1) / nx; bm = bmesh.new(); slot = "Paint" if i % 2 == 0 else ("Dark" if kind != "food" else CORR)
        top = [[bm.verts.new((x, Y0 + (Y1 - Y0) * t / ny, zf(x, t / ny))) for x in (xa, (xa + xb) / 2, xb)] for t in range(ny + 1)]
        val = [bm.verts.new((x, Y0 - .012, zf(x, 0) - dz)) for x, dz in ((xa, .15), ((xa + xb) / 2, .22), (xb, .15))]
        for t in range(ny):
            for k in (0, 1): bm.faces.new((top[t][k], top[t][k + 1], top[t + 1][k + 1], top[t + 1][k]))
        for k in (0, 1): bm.faces.new((val[k], val[k + 1], top[0][k + 1], top[0][k]))
        bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=.012); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.normal_update(); shade(bm, 40); o.append(obj_from_bm(bm, f"awn{i}", slot))
    o += [rod("fb", "Chrome", (X0, Y0 + .01, 2.345), (X1, Y0 + .01, 2.345), .018, 8), rod("bb", RUST, (X0, Y1, 2.80), (X1, Y1, 2.80), .02, 6)]
    # Counter with ribbed front, worktop, plinth and an under-lit edge.
    cy = yf + .32
    o += [rbox("ctr", "Dark", (w - .16, .52, .86), (0, cy, .47), b=.015), rbox("ctop", "Chrome", (w - .04, .68, .045), (0, cy, .925), b=.012), rbox("plth", "Dark", (w - .24, .46, .06), (0, cy, .03), b=.006), rbox("led", "EmitGlyph", (w - .2, .014, .018), (0, yf + .035, .885), b=.003)]
    n = int((w - .2) / .085)
    for i in range(n): o.append(rbox(f"sl{i}", "Paint" if kind != "tech" else CORR, (.062, .022, .74), (-(w - .2) / 2 + .042 + i * .085, yf + .052, .48), b=.006))
    # Back shelves on brackets.
    for j, z in enumerate((1.02, 1.50, 1.98)):
        o.append(rbox(f"sh{j}", "Dark", (w - .22, .30, .028), (0, yb - .20, z), b=.005))
        for x in (-hw + .3, 0, hw - .3): o.append(prism(f"bk{j}{x}", RUST, [(-.13, 0), (.13, 0), (.13, -.16)], .02, (x, yb - .20, z - .014), (0, 0, math.pi / 2)))
    o += bulbs("fest", (-hw + .02, yf + .02, 2.33), (hw - .02, yf + .02, 2.33), .10, int(w / .34))
    o += [rod("lampw", "Dark", (0, -.2, 2.52), (0, -.2, 2.14), .006, 4), lathe("lamp", [(.03, .16, "Dark"), (.05, .13, "Dark"), (.17, .02, "Chrome"), (.175, .0, "Chrome"), (.15, .012, "EmitAmber"), (.06, -.02, "EmitAmber"), (0, -.03, "EmitAmber")], 18, (0, -.2, 2.04))]
    return o

def rune_board(rng, x, y, z, n=3, cell=.28):
    """Small hanging neon sign box."""
    W = n * cell * .9 + .16; o = [rbox("rb", "Dark", (W, .05, cell + .16), (x, y + .055, z), b=.012), rbox("rbf", "Chrome", (W + .03, .02, cell + .19), (x, y + .08, z), b=.006)]
    o += neon_line("pl", "EmitGlyph", n, cell, rng, (x - W / 2 + .11, z - cell / 2), y, vertical=False, r=.011, back=False)
    for s in (-1, 1): o.append(rod(f"rbh{s}", "Chrome", (x + s * W * .4, y + .06, z + cell / 2 + .07), (x + s * W * .4, y + .06, z + cell / 2 + .16), .005, 4))
    return o

def food_dressing(w, d, rng):
    """Noodle bar: steaming stock pots, bowls, bottles, stools, lanterns, extractor."""
    yf = -d / 2; o = []; hw = w / 2
    for i, x in enumerate((-hw + .42, -hw + .92)):
        o += [lathe(f"pot{i}", [(.0, .0, "Chrome"), (.18, .0, "Chrome"), (.19, .02, "Chrome"), (.19, .27, "Chrome"), (.205, .28, "Chrome"), (.205, .295, "Chrome"), (.18, .295, "Dark"), (.175, .23, "Dark"), (0, .23, "Dark")], 20, (x, yf + .36, .948)), rod(f"lad{i}", "Chrome", (x + .06, yf + .36, 1.17), (x + .17, yf + .46, 1.46), .008, 5)]
        for s in (-1, 1): o.append(pipe(f"ph{i}{s}", "Chrome", [(x + s * .19, yf + .30, 1.17), (x + s * .24, yf + .32, 1.18), (x + s * .24, yf + .40, 1.18), (x + s * .19, yf + .42, 1.17)], .008, 5))
    for i in range(4): 
        x = -.05 + i * .30
        for j in range(1 + (i * 7) % 4): o.append(lathe(f"bw{i}{j}", [(.035, 0, "Paint"), (.04, .012, "Paint"), (.082, .062, "Paint"), (.078, .062, "Dark"), (.03, .018, "Dark"), (0, .018, "Dark")], 14, (x, yf + .22, .948 + j * .026)))
    for i in range(3):         # stools
        x = -hw + .55 + i * (w - 1.1) / 2; y = yf - .30
        o += [lathe(f"st{i}", [(.15, .58, "Dark"), (.17, .60, "Paint"), (.17, .635, "Paint"), (.14, .655, "Paint"), (0, .66, "Paint")], 16, (x, y, 0)), rod(f"sp{i}", "Chrome", (x, y, .03), (x, y, .59), .025, 8), lathe(f"sb{i}", [(.18, 0, "Chrome"), (.17, .02, "Chrome"), (.03, .04, "Chrome")], 16, (x, y, 0)), pipe(f"sf{i}", "Chrome", [(x + .12 * math.cos(t), y + .12 * math.sin(t), .22) for t in [2 * math.pi * k / 12 for k in range(13)]], .008, 5)]
    for j, z in enumerate((1.034, 1.514)):
        x = -hw + .25
        while x < hw - .2:
            h = rng.uniform(.16, .30); r = rng.uniform(.03, .05); o.append(lathe(f"bt{j}{x:.2f}", [(r, 0, rng.choice(("Glass", "Paint", "Dark", "Chrome"))), (r, h * .6, "Glass"), (r * .4, h * .8, "Dark"), (r * .42, h, "Dark"), (0, h, "Dark")], 8, (x, d / 2 - .20 + rng.uniform(-.05, .05), z))); x += r * 2 + rng.uniform(.03, .10)
    for i in range(3): o += lantern(f"ln{i}", -hw + .35 + i * (w - .7) / 2, -.98, 1.93, .13)
    o += [rbox("hood", "Chrome", (1.2, .5, .22), (-hw + .70, .05, 1.92), b=.05), rod("flue", "Chrome", (-hw + .70, .05, 2.0), (-hw + .70, .05, 2.86), .09, 12), rbox("hl", "EmitWhite", (.9, .05, .015), (-hw + .70, -.1, 1.805), b=.003)]
    return o

def tech_dressing(w, d, rng):
    """Salvage electronics: monitors, racks of parts, coils of cable, work lamp."""
    yf, yb = -d / 2, d / 2; hw = w / 2; o = []
    for i, (x, sw, sh, rz) in enumerate(((-hw + .45, .52, .34, .25), (-hw + 1.05, .40, .28, -.1), (hw - .50, .56, .36, -.3))):
        z = .948 + .09 + sh / 2; o += [rbox(f"mo{i}", "Dark", (sw, .05, sh), (x, yf + .36, z), (.10, 0, rz), .015), rbox(f"ms{i}", ("EmitGlyph", "EmitAmber", "EmitGlyph")[i], (sw - .06, .004, sh - .06), (x + .027 * math.sin(rz), yf + .36 - .028 * math.cos(rz), z - .003), (.10, 0, rz), .001), rbox(f"mf{i}", "Dark", (.2, .15, .02), (x, yf + .38, .958), (0, 0, rz), .005), rod(f"mn{i}", "Chrome", (x, yf + .39, .96), (x, yf + .38, z), .016, 6)]
        for k in range(5): o.append(box(f"scan{i}{k}", "Dark", (sw * rng.uniform(.3, .8), .003, .008), loc=(x + .031 * math.sin(rz), yf + .36 - .0325 * math.cos(rz), z - sh * .3 + k * sh * .15), rot=(.10, 0, rz)))
    for j, z in enumerate((1.034, 1.514, 1.994)):
        x = -hw + .2
        while x < hw - .35:
            bw, bh = rng.uniform(.14, .34), rng.uniform(.10, .30); y = yb - .21; sl = rng.choice(("Dark", "Chrome", PLATE, "Paint")); o.append(rbox(f"bx{j}{x:.2f}", sl, (bw, .22, bh), (x + bw / 2, y, z + bh / 2), b=.01))
            for k in range(rng.randint(1, 3)): o.append(rbox(f"bl{j}{x:.2f}{k}", rng.choice(("EmitAmber", "EmitGlyph", "EmitRed")), (.012, .006, .012), (x + .03 + k * .03, y - .112, z + bh * .75), b=.002))
            for k in range(3): o.append(rbox(f"bv{j}{x:.2f}{k}", "Dark", (bw * .6, .006, .008), (x + bw * .5, y - .112, z + bh * (.2 + k * .14)), b=.002))
            x += bw + rng.uniform(.02, .10)
    for i in range(4): x = hw - .25 - i * .19; o.append(pipe(f"coil{i}", ("Dark", "Paint", "Dark", RUST)[i], [(x + .075 * math.cos(t) , -.30 + t * .004, 2.10 + .09 * math.sin(t)) for t in [2 * math.pi * k / 10 for k in range(26)]], .010, 5))
    o += [pipe("arm", "Chrome", [(.25, yf + .5, .95), (.22, yf + .52, 1.32), (.08, yf + .22, 1.52)], .010, 6), lathe("wl", [(.02, .05, "Dark"), (.07, 0, "Paint"), (.062, .004, "EmitWhite"), (0, .012, "EmitWhite")], 14, (.08, yf + .2, 1.50), (.5, 0, 0)), rbox("mat", "Dark", (.55, .36, .008), (.22, yf + .3, .952), b=.002)]
    for i in range(7): o.append(rbox(f"prt{i}", rng.choice(("Chrome", "Paint", PLATE)), (rng.uniform(.03, .09), rng.uniform(.03, .08), rng.uniform(.015, .04)), (.22 + rng.uniform(-.24, .24), yf + .3 + rng.uniform(-.14, .14), .97), (0, 0, rng.uniform(0, 3)), .004))
    return o

def produce_dressing(w, d, rng):
    """Produce and drinks: tilted trays of fruit, scale, lit cooler."""
    yf = -d / 2; hw = w / 2; o = []; n = int((w - 1.1) / .46)
    for i in range(n):
        x = -hw + .36 + i * .46; o += [rbox(f"tr{i}", "Dark", (.43, .46, .03), (x, yf + .30, 1.02), (.30, 0, 0), .006)] + [rbox(f"ts{i}{s}", "Dark", (.02, .46, .10), (x + s * .21, yf + .295, 1.055), (.30, 0, 0), .005) for s in (-1, 1)] + [rbox(f"te{i}", "Dark", (.43, .02, .10), (x, yf + .08, .985), (.30, 0, 0), .005)]
        sl = ("Marking", "Paint", RUST, GREEN, "Marking")[i % 5]; r = (.045, .05, .04, .052, .038)[i % 5]
        for a in range(int(.38 / (2 * r))):
            for b in range(int(.36 / (2 * r))):
                yy = -.17 + b * 2 * r + r * .5; q = (x - .18 + r + a * 2 * r + rng.uniform(-.006, .006), yf + .30 + yy * .955, 1.045 + yy * .295 + r * .7 + rng.uniform(0, .015)); o.append(lathe(f"fr{i}{a}{b}", [(0, r, sl), (r * .75, r * .66, sl), (r, 0, sl), (r * .75, -r * .66, sl)], 7, q, (rng.uniform(-.3, .3), rng.uniform(-.3, .3), rng.uniform(0, 6)), 80))
        o += [rbox(f"tag{i}", "Paint", (.09, .004, .06), (x, yf + .055, 1.10), (-.15, 0, 0), .001), rod(f"tgs{i}", "Chrome", (x, yf + .06, 1.0), (x, yf + .057, 1.08), .003, 4)]
    X = hw - .42               # cooler with lit shelves
    o += [rbox("cool", "Dark", (.70, .50, 1.86), (X, .38, .95), b=.03), rbox("cgl", "Glass", (.58, .012, 1.52), (X, .118, 1.02), b=.004), rbox("cin", "EmitWhite", (.56, .008, .06), (X, .124, 1.74), b=.002), rbox("chd", "EmitGlyph", (.60, .012, .10), (X, .122, 1.83), b=.004), rod("chn", "Chrome", (X - .25, .10, .8), (X - .25, .10, 1.25), .010, 6)]
    for j in range(4):
        for k in range(6): o.append(lathe(f"can{j}{k}", [(.034, 0, ("Paint", "Chrome", "Marking")[(j + k) % 3]), (.034, .13, "Chrome"), (0, .135, "Chrome")], 8, (X - .22 + k * .088, .10, .32 + j * .34)))
        o.append(rbox(f"cs{j}", "Chrome", (.58, .03, .012), (X, .108, .31 + j * .34), b=.002))
    o += [lathe("scale", [(.11, 0, "Chrome"), (.10, .02, "Chrome"), (.02, .03, "Chrome"), (.02, .12, "Chrome"), (.13, .13, "Chrome"), (.12, .15, "Chrome"), (0, .135, "Chrome")], 16, (hw - 1.0, yf + .34, .948))]
    for i in range(2): o += lantern(f"ln{i}", -hw + .5 + i * (w - 1.0), -.98, 1.95, .12)
    return o

if __name__ == "__main__":
    reset(); export(drone(), "SM_Drone")
