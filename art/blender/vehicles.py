"""Vehicles: SM_Spinner (police flyer), SM_CarA (civilian coupe), SM_CarB (delivery van). Original designs made here.
Bodies are lofted grids: the lower edge follows the wheel arches, and glass, lamps and shut lines are cut from the
grid itself so everything sits flush. SM_CarA/B and SM_Spinner are instanced by the thousand: keep each under ~9k tris.
Run: blender -b --python vehicles.py"""
import sys, os, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from omab_lib import *
from surf_lib import *

def wheel(p, x, y, z, r, w, glow, spokes=7):
    """Road wheel with a glowing lift ring behind the spokes (these cars drive and fly). Outer face points to ±Y."""
    s = 1 if y > 0 else -1; rot = (-s * math.pi / 2, 0, 0); h = w / 2
    o = [lathe(p + "tyre", [(r * .70, h * .96, "Dark"), (r * .93, h, "Dark"), (r, h * .72, "Dark"), (r, -h * .72, "Dark"), (r * .93, -h, "Dark"), (r * .6, -h, "Dark"), (0, -h * .9, "Dark")], 28, (x, y, z), rot),
         lathe(p + "rim", [(r * .72, h * .98, "Chrome"), (r * .68, h * .98, "Chrome"), (r * .65, h * .35, "Dark"), (r * .60, h * .30, glow), (r * .50, h * .30, "Dark"), (0, h * .30, "Dark")], 28, (x, y, z), rot),
         lathe(p + "hub", [(r * .17, h * .3, "Chrome"), (r * .15, h * .92, "Chrome"), (r * .08, h * 1.0, "Chrome"), (0, h * 1.0, "Chrome")], 10, (x, y, z), rot)]
    for k in range(spokes):
        a = 2 * math.pi * k / spokes; c, sn = math.cos(a), math.sin(a); m = r * .41
        o.append(rbox(f"{p}sp{k}", "Chrome", (r * .56, w * .12, r * .115), (x + m * c, y + s * h * .76, z + m * sn), (0, -a, 0), .008))
    return o

def car_body(name, K, wheels, R, slot_side="Paint", rows=(0, .28, .60, .92), arch_flare=.03, extra=()):
    """K: dict of key curves over x -> w (half width), lo (sill height), sh (shoulder height), dk (deck height), dw (deck half width).
    Columns are placed on the arches, so the sill line cuts clean wheel openings."""
    xs = set(round(x, 4) for x in extra); x0, x1 = K["w"][0][0], K["w"][-1][0]
    for wx in wheels: xs |= {round(wx + R * math.cos(math.pi * k / 10), 4) for k in range(11)}
    n = 26
    for k in range(n + 1):
        x = x0 + (x1 - x0) * (.5 - .5 * math.cos(math.pi * k / n)) * .5 + (x1 - x0) * k / n * .5
        if all(abs(x - q) > .055 for q in xs): xs.add(round(x, 4))
    xs = sorted(xs, reverse=True); S = []
    for x in xs:
        w, lo, sh, dk, dw = (pchip(K[k], x) for k in ("w", "lo", "sh", "dk", "dw")); a = 0
        for wx in wheels:
            d = abs(x - wx)
            if d <= R: lo = max(lo, K["wz"] + math.sqrt(max(R * R - d * d, 0)))
            a = max(a, max(0, 1 - (d / (R * 1.25)) ** 4))
        prof = K.get("prof", (.955, .985, 1.0, .975)); f = arch_flare * a
        s = [(x, w * q + f * (1 - t), lo + (sh - lo) * t) for q, t in zip(prof, rows)]
        s += [(x, w * .90, sh + (dk - sh) * .55 + .01), (x, dw, dk), (x, dw * .5, dk + K.get("crown", .02)), (x, 0, dk + K.get("crown", .02) * 1.35)]
        S.append(s)
    g = Grid(name, S, cap_slot="Dark"); g.xs = xs
    g.span = lambda a, b: [i for i in range(len(xs) - 1) if (xs[i] + xs[i + 1]) / 2 < max(a, b) and (xs[i] + xs[i + 1]) / 2 > min(a, b)]
    g.at = lambda x: min(range(len(xs)), key=lambda i: abs(xs[i] - x))
    return g

def cabin(name, C, pillars, zf, glass_roof=False, sub=3, closed_from=None):
    """Greenhouse. C = [(x, half width at base, base z, half width at roof, roof z)], nose -> tail; first/last have roof == base.
    pillars: x positions of the B/C posts. closed_from: panels behind this x stay solid (vans)."""
    keys = lambda k: sorted((c[0], c[k]) for c in C); xs = set()
    for a, b in zip(C, C[1:]):
        for t in range(sub): xs.add(round(a[0] + (b[0] - a[0]) * t / sub, 4))
    xs.add(C[-1][0]); pw = .045
    for p in pillars: xs = {x for x in xs if abs(x - p) > .09} | {p - pw, p + pw}
    xs = sorted(xs, reverse=True); S = []
    for x in xs:
        wb, zb, wt, zt = (pchip(keys(k), x) for k in (1, 2, 3, 4)); h = max(zt - zb, .004)
        S.append([(x, wb, zb - .03), (x, wb * .995, zb + h * .10), (x, wb + (wt - wb) * .55, zb + h * .52), (x, wt, zb + h * .90), (x, wt * .87, zb + h * .99), (x, wt * .45, zb + h * 1.025), (x, 0, zb + h * 1.035)])
    g = Grid(name, S, cap=(False, closed_from is not None)); mid = lambda i: (xs[i] + xs[i + 1]) / 2
    hd, rr = C[1][0], C[-2][0]; ws = [i for i in range(len(xs) - 1) if mid(i) > hd]; bl = [i for i in range(len(xs) - 1) if mid(i) < rr]
    solid = closed_from if closed_from is not None else -99
    g.panel(g.faces(ws, (4, 5)), "Glass", .016)
    if closed_from is None: g.panel(g.faces(bl, (4, 5)), "Glass", .018)
    stops = [hd + (C[0][0] - hd) * .72] + sorted(pillars, reverse=True) + [rr + (C[-1][0] - rr) * .55]
    for a, b in zip(stops, stops[1:]):
        cols = [i for i in range(len(xs) - 1) if b + pw < mid(i) < a - (pw if a in pillars else 0)]
        if cols and (a + b) / 2 > solid: 
            for s in (1, -1): g.panel(g.faces(cols, (1, 2), (s,)), "Glass", .014)
    if glass_roof:
        cols = [i for i in range(len(xs) - 1) if rr + .1 < mid(i) < hd - .12]; g.panel(g.faces(cols, (4, 5)), "Glass", .02)
    return g.done()

def interior(p, x, z, w, rows=1, wheel_y=.36):
    """Seats, dash and steering wheel: what you see through the glass."""
    o = [rbox(p + "dash", "Dark", (.32, w * 1.7, .16), (x + .86, 0, z + .12), (0, .25, 0), .03), rbox(p + "scr", "EmitBlue", (.012, .34, .09), (x + .70, 0, z + .24), (0, -.35, 0), .002)]
    for r in range(rows):
        for sy in (-1, 1):
            xx = x - r * .82
            o.append(prism(f"{p}seat{r}{sy}", "Dark", [(.28, -.1), (.30, .06), (-.10, .02), (-.30, .52), (-.40, .50), (-.26, -.1)], w * .62, (xx, sy * w * .47, z), b=.03))
            o.append(rbox(f"{p}hr{r}{sy}", "Dark", (.08, w * .34, .15), (xx - .37, sy * w * .47, z + .60), (0, -.15, 0), .025))
    o.append(lathe(p + "sw", [(.15, -.012, "Dark"), (.17, 0, "Dark"), (.15, .012, "Dark")], 14, (x + .58, wheel_y, z + .20), (0, -1.1, 0), closed=True)); return o

def underbody(p, x0, x1, w, z, glow, R, wheels):
    """Flat floor, lift strips and arch liners."""
    o = [rbox(p + "pan", "Dark", (x1 - x0, w * 2, .12), ((x0 + x1) / 2, 0, z + .06), b=.03)]
    for sy in (-1, 1): o.append(rbox(f"{p}lift{sy}", glow, (abs(wheels[0] - wheels[1]) * .52, .06, .02), ((wheels[0] + wheels[1]) / 2, sy * w * .62, z - .002), b=.004))
    return o

def arch_liner(p, x, y0, y1, z, R):
    """Half-tube inside the wheel opening so you never see through the body."""
    bm = bmesh.new(); A, B = [], []
    for k in range(13):
        a = math.pi * k / 12 * 1.16 - math.pi * .08; A.append(bm.verts.new((x + R * math.cos(a), y0, z + R * math.sin(a)))); B.append(bm.verts.new((x + R * math.cos(a), y1, z + R * math.sin(a))))
    for k in range(12): bm.faces.new((A[k], B[k], B[k + 1], A[k + 1]))
    bm.faces.new(B if y1 < 0 else B[::-1]); f = bm.faces[:]
    bmesh.ops.recalc_face_normals(bm, faces=f); bmesh.ops.reverse_faces(bm, faces=f)
    bm.normal_update(); 
    return obj_from_bm(bm, p, "Dark")

def car_a():
    """SM_CarA: low fastback coupe, 4.8 m."""
    n = "SM_CarA"; W, R, wz = (1.42, -1.42), .375, .365
    K = dict(wz=wz, crown=.03, prof=(.94, .985, 1.0, .972),
             w=[(-2.38, .80), (-2.2, .90), (-1.4, .975), (0, .95), (1.4, .965), (2.0, .88), (2.28, .74), (2.40, .60)],
             lo=[(-2.38, .42), (-2.1, .30), (-1.8, .23), (1.8, .21), (2.15, .24), (2.40, .30)],
             sh=[(-2.38, .86), (-1.6, .87), (-.2, .79), (.9, .80), (1.42, .805), (2.1, .66), (2.40, .50)],
             dk=[(-2.38, .95), (-1.7, 1.00), (-.6, .90), (.9, .88), (1.5, .845), (2.15, .70), (2.40, .54)],
             dw=[(-2.38, .62), (-1.4, .70), (.9, .70), (2.0, .60), (2.40, .42)])
    g = car_body(n + "_b", K, W, R, extra=(.93, -.42))
    g.panel(g.faces(g.span(2.20, 1.86), (3, 4)), "EmitWhite", .01, -.012)                          # headlamps wrap the shoulder
    g.panel(g.faces(g.span(-2.14, -2.40), (2, 3)), "EmitRed", .01, -.01)                           # tail lamps
    for f in (("cap", 0, 0), ("cap", 0, 1)): g.paint([g.f[f]], "Dark")
    g.paint([g.f["cap", 1, 2]], "EmitRed")
    g.paint(g.faces(g.span(1.0, -1.0), (0,)), "Dark")                                              # sill
    g.seam(g.col_edges(g.at(.93), (1, 2, 3)) + g.col_edges(g.at(-.42), (1, 2, 3)))                 # doors
    g.seam(g.row_edges(5, g.span(2.1, .95)))                                                       # bonnet
    o = [g.done()]
    o.append(cabin(n + "_c", [(1.02, .80, .86, .56, .86), (.18, .84, .87, .60, 1.33), (-.45, .85, .89, .60, 1.39), (-1.10, .82, .93, .55, 1.28), (-1.98, .68, .985, .46, .985)], (-.42,), 0, glass_roof=True))
    o += interior(n, -.15, .50, .72); o += underbody(n, -2.15, 2.15, .62, .17, "EmitAmber", R, W)
    for x in W:
        for s in (-1, 1): o.append(arch_liner(f"{n}al{x}{s}", x, s * .93, s * .55, wz, R)); o += wheel(f"{n}w{x}{s}", x, s * .84, wz - .02, .335, .23, "EmitAmber")
    o.append(rbox(n + "split", "Dark", (.34, 1.44, .035), (2.22, 0, .215), b=.012)); o.append(rbox(n + "grl", "Chrome", (.03, .86, .025), (2.405, 0, .40), b=.006))
    o.append(prism(n + "duck", "Paint", [(.12, 0), (-.16, .07), (-.18, .05), (.1, -.03)], 1.30, (-2.20, 0, .985), b=.006))
    for k in range(5): o.append(rbox(f"{n}dif{k}", "Dark", (.26, .02, .13), (-2.26, -.4 + k * .2, .30), b=.004))
    for s in (-1, 1):
        o.append(rbox(f"{n}mir{s}", "Paint", (.13, .20, .10), (.74, s * 1.0, .985), (0, 0, s * .15), .03)); o.append(rod(f"{n}mirp{s}", "Dark", (.74, s * .80, .90), (.74, s * .95, .97), .018, 6))
        o.append(rbox(f"{n}hnd{s}", "Chrome", (.16, .02, .022), (-.22, s * .958, .735), b=.006)); o.append(rod(f"{n}ex{s}", "Chrome", (-2.44, s * .48, .33), (-2.2, s * .48, .33), .045, 12))
        o.append(rbox(f"{n}drl{s}", "EmitWhite", (.03, .24, .016), (2.37, s * .50, .315), (0, 0, -s * .35), .004))
    return bake(o, n)

def car_b():
    """SM_CarB: one-box delivery van, 6.0 m."""
    n = "SM_CarB"; W, R, wz = (1.95, -1.75), .47, .46
    K = dict(wz=wz, crown=.03, prof=(.965, .99, 1.0, .995),
             w=[(-2.98, 1.08), (-2.8, 1.13), (0, 1.15), (1.9, 1.12), (2.55, 1.02), (2.88, .86), (2.98, .74)],
             lo=[(-2.98, .42), (-2.7, .32), (2.4, .29), (2.8, .33), (2.98, .40)],
             sh=[(-2.98, 1.16), (1.6, 1.14), (2.4, 1.04), (2.8, .92), (2.98, .80)],
             dk=[(-2.98, 1.22), (1.5, 1.22), (2.3, 1.16), (2.75, 1.02), (2.98, .85)],
             dw=[(-2.98, .95), (1.5, .95), (2.5, .86), (2.98, .60)])
    g = car_body(n + "_b", K, W, R, extra=(1.36, .30, -.95))
    g.panel(g.faces(g.span(2.96, 2.52), (2,)), "EmitWhite", .012, -.012)
    g.paint([g.f["cap", 0, j] for j in (0, 1, 2)], "Dark"); g.paint(g.faces(g.span(1.45, -1.25), (0,)), "Dark"); g.paint(g.faces(g.span(2.5, 3), (0, 1)), "Dark")
    g.seam(g.col_edges(g.at(1.36), (1, 2, 3)) + g.col_edges(g.at(.30), (1, 2, 3)) + g.col_edges(g.at(-.95), (1, 2, 3)))
    o = [g.done()]
    # Tall box body: solid behind the doors, with ribbed cargo sides.
    o.append(cabin(n + "_c", [(2.42, .98, 1.15, .84, 1.15), (1.30, 1.10, 1.21, .92, 2.36), (.6, 1.12, 1.21, .97, 2.52), (-2.80, 1.12, 1.21, .99, 2.52), (-2.97, 1.11, 1.21, .985, 2.49)], (.42,), 0, closed_from=.45))
    o.append(rbox(n + "rear", "Paint", (.05, 2.06, 1.96), (-2.950, 0, 1.50), b=.02))
    for s in (-1, 1): o.append(rbox(f"{n}rd{s}", "Paint", (.03, .98, 1.72), (-2.985, s * .51, 1.46), b=.012)); o.append(rbox(f"{n}rw{s}", "Glass", (.012, .62, .42), (-3.0, s * .50, 1.98), b=.004)); o.append(rbox(f"{n}rh{s}", "Chrome", (.03, .03, .30), (-3.005, s * .07, 1.32), b=.008))
    o.append(rbox(n + "bmp", "Dark", (.16, 2.16, .20), (-2.96, 0, .42), b=.03))
    for s in (-1, 1):
        o.append(rbox(f"{n}tl{s}", "EmitRed", (.03, .09, .52), (-2.985, s * 1.045, 1.35), b=.008))
        for k in range(9): o.append(rbox(f"{n}rib{s}{k}", "Paint", (.05, .035, 1.02), (.02 - k * .335, s * 1.075, 1.80), (-s * -.115, 0, 0), .012))
        o.append(rbox(f"{n}rail{s}", "Chrome", (3.1, .03, .03), (-1.2, s * 1.165, 1.10), b=.008))                            # sliding-door rail
        o.append(rbox(f"{n}mk{s}", "EmitAmber", (2.2, .02, .025), (.10, s * 1.155, .80), b=.004))
        o.append(rbox(f"{n}mir{s}", "Dark", (.12, .13, .32), (1.86, s * 1.28, 1.52), (0, 0, s * .12), .03)); o.append(rod(f"{n}mp{s}", "Dark", (1.80, s * 1.02, 1.40), (1.85, s * 1.24, 1.45), .02, 6)); o.append(rod(f"{n}mq{s}", "Dark", (1.70, s * 1.0, 1.62), (1.85, s * 1.24, 1.60), .02, 6))
        o.append(rbox(f"{n}hd{s}", "Chrome", (.18, .025, .03), (.52, s * 1.155, 1.02), b=.008)); o.append(rbox(f"{n}rk{s}", "Dark", (2.9, .04, .05), (-1.2, s * .80, 2.60), b=.012))
        for k in range(4): o.append(rbox(f"{n}rf{s}{k}", "Dark", (.06, .05, .08), (.1 - k * .88, s * .80, 2.56), b=.01))
    for k in range(5): o.append(rbox(f"{n}rb{k}", "Dark", (.05, 1.6, .035), (.1 - k * .66, 0, 2.625), b=.01))
    o.append(rbox(n + "ac", "Paint", (.95, 1.0, .16), (.72, 0, 2.60), b=.05))
    for k in range(5): o.append(rbox(f"{n}gr{k}", "Chrome", (.03, 1.12 - k * .03, .022), (2.985 - k * .006, 0, .50 + k * .065), b=.005))
    for k in range(3): o.append(rbox(f"{n}cl{k}", "EmitAmber", (.05, .11, .03), (1.22, -.4 + k * .4, 2.425), b=.008))
    o += interior(n, 1.02, 1.0, .86, wheel_y=.42); o.append(rbox(n + "bulk", "Dark", (.04, 2.0, 1.3), (.40, 0, 1.75), b=.005))
    o += underbody(n, -2.8, 2.7, .80, .25, "EmitAmber", R, W)
    for x in W:
        for s in (-1, 1): o.append(arch_liner(f"{n}al{x}{s}", x, s * 1.10, s * .68, wz, R)); o += wheel(f"{n}w{x}{s}", x, s * 1.0, wz - .03, .40, .26, "EmitAmber", 6)
    return bake(o, n)

def pod(p, x, y, z, r, L, side):
    """Lift nacelle: ducted intake, glowing vectored nozzle and a caged side fan."""
    H = math.pi / 2
    o = [lathe(p + "shell", [(r * .50, L * .40, "Dark"), (r * .72, L * .50, "Chrome"), (r * .80, L * .49, "Paint"), (r * .97, L * .30, "Paint"), (r, L * .02, "Paint"), (r * .93, -L * .27, "Dark"), (r * .91, -L * .29, "Paint"), (r * .72, -L * .46, "Chrome"), (r * .62, -L * .50, "Dark"), (r * .54, -L * .40, "EmitBlue"), (r * .44, -L * .36, "Dark"), (r * .26, -L * .36, "Chrome"), (r * .16, -L * .47, "Chrome"), (0, -L * .50, "Chrome")], 24, (x, y, z), (0, H, 0)),
         lathe(p + "in", [(r * .50, L * .40, "Dark"), (r * .48, L * .22, "Dark"), (r * .14, L * .22, "Chrome"), (.0, L * .40, "Chrome")], 16, (x, y, z), (0, H, 0))]
    for k in range(9):
        a = 2 * math.pi * k / 9; o.append(rbox(f"{p}v{k}", "Chrome", (.012, r * .36, r * .13), (x + L * .27, y + r * .31 * math.cos(a), z + r * .31 * math.sin(a)), (a, .5, 0), .003))
    o.append(lathe(p + "belly", [(r * .60, 0, "Chrome"), (r * .56, -.045, "Chrome"), (r * .48, -.045, "Dark"), (r * .46, -.012, "EmitBlue"), (0, -.012, "EmitBlue")], 20, (x - L * .02, y, z - r * .93)))
    o.append(lathe(p + "disc", [(r * .72, -.02, "Dark"), (r * .72, .05, "Chrome"), (r * .62, .06, "Dark"), (r * .58, .03, "Dark"), (r * .20, .03, "Chrome"), (r * .16, .06, "Chrome"), (0, .06, "Chrome")], 20, (x - L * .02, y + side * r * .90, z), (-side * H, 0, 0)))
    for k in range(6):
        a = math.pi * k / 3; o.append(rbox(f"{p}cg{k}", "Chrome", (r * .46, .02, .022), (x - L * .02 + r * .39 * math.cos(a), y + side * (r * .90 + .045), z + r * .39 * math.sin(a)), (0, -a, 0), .004))
    return o

def spinner():
    """SM_Spinner: cab-forward police flyer, 5.6 m, four lift nacelles, twin thrusters, light bar at x = -1.75."""
    n = "SM_Spinner"
    K = dict(wz=0, crown=.035, prof=(.80, .95, 1.0, .965),
             w=[(-2.55, .74), (-2.2, .84), (-1.2, .90), (.2, .84), (1.4, .74), (2.2, .62), (2.6, .46), (2.78, .30)],
             lo=[(-2.55, .62), (-2.1, .42), (-1.4, .32), (1.5, .27), (2.3, .31), (2.78, .42)],
             sh=[(-2.55, .98), (-1.2, .98), (.2, .82), (1.5, .68), (2.3, .58), (2.78, .49)],
             dk=[(-2.55, 1.16), (-1.6, 1.20), (-.9, 1.10), (.6, .93), (1.6, .80), (2.3, .66), (2.78, .53)],
             dw=[(-2.55, .56), (-1.2, .66), (.6, .60), (1.6, .52), (2.3, .42), (2.78, .20)])
    g = car_body(n + "_b", K, (), .4, extra=(1.02, -.55, 1.72))
    g.panel(g.faces(g.span(2.72, 2.16), (3, 4)), "EmitWhite", .012, -.012)
    for s in (1, -1): g.panel(g.faces(g.span(1.55, 1.15), (1,), (s,)), "Dark", .014, -.03, "Chrome")       # brake-cooling scoop
    for s in (1, -1): g.panel(g.faces(g.span(-1.0, -1.5), (1, 2), (s,)), "Dark", .016, -.05, "Chrome")      # side intakes
    g.seam(g.col_edges(g.at(1.02), (1, 2, 3)) + g.col_edges(g.at(-.55), (1, 2, 3))); g.seam(g.row_edges(5, g.span(2.1, 1.05)) + g.row_edges(6, g.span(-1.3, -2.4)))
    g.paint(g.faces(range(200), (0,)), "Dark")
    o = [g.done()]
    o.append(cabin(n + "_c", [(1.78, .54, .775, .36, .775), (.55, .70, .93, .47, 1.40), (-.25, .74, 1.02, .50, 1.49), (-.95, .70, 1.11, .46, 1.41), (-1.62, .56, 1.20, .38, 1.21)], (.02,), 0, glass_roof=True, sub=4))
    o += interior(n, .12, .58, .60, wheel_y=.30); o.append(rbox(n + "pan", "Dark", (4.4, 1.16, .12), (-.05, 0, .30), b=.04))
    for s in (-1, 1):
        for k, (x, y, z, r, L) in enumerate(((1.62, .985, .50, .27, 1.15), (-1.62, 1.00, .60, .285, 1.45))):
            o += pod(f"{n}p{k}{s}", x, s * y, z, r, L, s)
            o.append(prism(f"{n}st{k}{s}", "Paint", [(.30, -.05), (.34, .02), (-.30, .06), (-.38, -.03)], .42, (x, s * (y - r - .04), z + .02), b=.02))
        o.append(rbox(f"{n}ln{s}", "EmitWhite", (1.5, .012, .018), (.25, s * .845, .735), (0, .11, s * .045), .003))
        o.append(prism(f"{n}fin{s}", "Paint", [(.42, 0), (-.18, .50), (-.44, .50), (-.36, 0)], .05, (-2.12, s * .66, 1.05), (-s * .20, 0, 0), .012)); o.append(rbox(f"{n}fl{s}", "EmitRed", (.02, .055, .26), (-2.505, s * .725, 1.36), (s * -.2, -.12, 0), .004))
        o.append(lathe(f"{n}th{s}", [(.12, 0, "Dark"), (.17, .02, "Chrome"), (.185, .22, "Chrome"), (.165, .24, "Dark"), (.135, .15, "EmitAmber"), (.115, .08, "Dark"), (.07, .08, "Chrome"), (.045, .19, "Chrome"), (0, .22, "Chrome")], 20, (-2.52, s * .33, .82), (0, -math.pi / 2, 0)))
        o.append(rbox(f"{n}ant{s}", "Dark", (.012, .012, .42), (-1.98, s * .30, 1.42), (0, -.35, 0), .003))
        o.append(rbox(f"{n}cam{s}", "Dark", (.16, .09, .08), (.60, s * .60, 1.02), (0, 0, s * .1), .02)); o.append(rbox(f"{n}hn{s}", "Chrome", (.15, .018, .02), (-.36, s * .872, .80), b=.005))
    o.append(prism(n + "wing", "Paint", [(.16, 0), (.10, .035), (-.22, .055), (-.24, .035)], 1.46, (-2.36, 0, 1.52), b=.008)); o.append(rbox(n + "tb", "EmitRed", (.02, .92, .035), (-2.565, 0, 1.08), b=.005))
    for k in range(5): o.append(rbox(f"{n}lv{k}", "Dark", (.05, .72, .03), (-1.98 - k * .095, 0, 1.245 - k * .006), (0, .5, 0), .006))                     # engine louvres
    # Light bar: base, two lenses with a lamp grid, centre spot.
    o.append(rbox(n + "lb0", "Dark", (.30, 1.12, .05), (-1.72, 0, 1.385), b=.015))
    for s in (-1, 1):
        o.append(rbox(f"{n}lbp{s}", "Dark", (.12, .05, .18), (-1.72, s * .40, 1.29), b=.01))
        for k in range(3): o.append(rbox(f"{n}lb{s}{k}", "EmitRed" if s < 0 else "EmitBlue", (.24, .145, .085), (-1.72, s * (.175 + k * .158), 1.45), b=.02))
    o.append(rbox(n + "lbc", "EmitWhite", (.20, .14, .05), (-1.72, 0, 1.435), b=.012))
    o.append(rbox(n + "chin", "Dark", (.36, .86, .05), (2.50, 0, .36), (0, -.14, 0), .015)); o.append(lathe(n + "spot", [(.10, 0, "Chrome"), (.10, .10, "Chrome"), (.08, .11, "EmitWhite"), (0, .10, "EmitWhite")], 14, (2.36, 0, .33), (0, 2.6, 0)))
    return bake(o, n)

if __name__ == "__main__":
    for f in (spinner, car_a, car_b):
        reset(); o = f(); export(o, o.name)
