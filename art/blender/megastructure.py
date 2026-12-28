"""Colossal Blade Runner-inspired stepped arcology pyramid for T2 Skyline & T1 horizon.
Exports SM_ArcologyPyramid.fbx (meters, origin at ground centre).
Slots: Dark, Chrome, EmitAmber, EmitWhite, EmitRed.
Run: blender -b --python art/blender/megastructure.py"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from omab_lib import *
from surf_lib import *

def frustum(name, slot, z0, z1, hx0, hy0, hx1, hy1, cx=0.0, cy=0.0):
    bm = bmesh.new()
    b = [
        bm.verts.new((cx - hx0, cy - hy0, z0)),
        bm.verts.new((cx + hx0, cy - hy0, z0)),
        bm.verts.new((cx + hx0, cy + hy0, z0)),
        bm.verts.new((cx - hx0, cy + hy0, z0)),
    ]
    t = [
        bm.verts.new((cx - hx1, cy - hy1, z1)),
        bm.verts.new((cx + hx1, cy - hy1, z1)),
        bm.verts.new((cx + hx1, cy + hy1, z1)),
        bm.verts.new((cx - hx1, cy + hy1, z1)),
    ]
    bm.faces.new(b[::-1])
    bm.faces.new(t)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new([b[i], b[j], t[j], t[i]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return obj_from_bm(bm, name, slot)

def arcology_pyramid():
    o = []
    # Four battered brutalist tiers (230 m base -> 44 m crown, 325 m main body).
    tiers = [
        (0.0,   85.0, 115.0, 92.0),
        (85.0, 175.0,  87.0, 65.0),
        (175.0, 260.0, 60.0, 40.0),
        (260.0, 325.0, 35.0, 22.0),
    ]
    for ti, (z0, z1, w0, w1) in enumerate(tiers):
        o.append(frustum(f"tier_{ti}", "Dark", z0, z1, w0, w0, w1, w1))
        # Structural stepped terrace rim + recessed horizontal amber light gallery on top of each tier
        o.append(frustum(f"rim_{ti}", "Chrome", z1 - 2.2, z1 + 0.6, w1 + 1.4, w1 + 1.4, w1 + 0.8, w1 + 0.8))
        o.append(frustum(f"gal_{ti}", "EmitAmber", z1 - 4.4, z1 - 2.6, w1 + 0.9, w1 + 0.9, w1 + 0.9, w1 + 0.9))

        # Horizontal floor-band ribs and recessed amber slit-windows along each battered face
        n_bands = 6 if ti < 3 else 4
        for bi in range(1, n_bands):
            f = bi / n_bands
            zb = z0 + (z1 - z0) * f
            wb = w0 + (w1 - w0) * f
            o.append(frustum(f"rib_{ti}_{bi}", "Chrome", zb - 0.8, zb + 0.8, wb + 0.7, wb + 0.7, wb + 0.5, wb + 0.5))
            # Every other band gets a warm recessed light slit broken into central bays
            if bi % 2 == 1:
                slit_w = wb * 0.62
                for side in (-1, 1):
                    # North/South faces (Y = +-wb)
                    o.append(box(f"sly_{ti}_{bi}_{side}", "EmitAmber", (slit_w * 1.4, 0.8, 1.3), loc=(0.0, side * (wb + 0.15), zb + 2.2)))
                    # East/West faces (X = +-wb)
                    o.append(box(f"slx_{ti}_{bi}_{side}", "EmitAmber", (0.8, slit_w * 1.4, 1.3), loc=(side * (wb + 0.15), 0.0, zb + 2.2)))

        # Angled corner buttress pylons gripping all 4 corners
        for sx in (-1, 1):
            for sy in (-1, 1):
                bw0 = max(6.0, w0 * 0.14)
                bw1 = max(4.5, w1 * 0.14)
                # Slight offset outward so buttresses step proud of the battered wall
                cx0, cy0 = sx * (w0 - bw0 * 0.25), sy * (w0 - bw0 * 0.25)
                cx1, cy1 = sx * (w1 - bw1 * 0.25), sy * (w1 - bw1 * 0.25)
                bm = bmesh.new()
                b = [
                    bm.verts.new((cx0 - bw0, cy0 - bw0, z0)),
                    bm.verts.new((cx0 + bw0, cy0 - bw0, z0)),
                    bm.verts.new((cx0 + bw0, cy0 + bw0, z0)),
                    bm.verts.new((cx0 - bw0, cy0 + bw0, z0)),
                ]
                t = [
                    bm.verts.new((cx1 - bw1, cy1 - bw1, z1 + 3.0)),
                    bm.verts.new((cx1 + bw1, cy1 - bw1, z1 + 3.0)),
                    bm.verts.new((cx1 + bw1, cy1 + bw1, z1 + 3.0)),
                    bm.verts.new((cx1 - bw1, cy1 + bw1, z1 + 3.0)),
                ]
                bm.faces.new(b[::-1]); bm.faces.new(t)
                for i in range(4):
                    j = (i + 1) % 4
                    bm.faces.new([b[i], b[j], t[j], t[i]])
                bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
                o.append(obj_from_bm(bm, f"but_{ti}_{sx}_{sy}", "Dark"))
                # Red warning beacon on each corner shoulder of tiers 1-3
                if ti >= 1:
                    o.append(box(f"bcn_{ti}_{sx}_{sy}", "EmitRed", (2.2, 2.2, 2.2), loc=(cx1, cy1, z1 + 4.4)))

        # Diagonal brutalist exoskeleton ribs on the 4 faces of tiers 0-2
        if ti <= 2:
            for side in (-1, 1):
                for d in (-1, 1):
                    # North/South faces
                    p0 = Vector((d * w0 * 0.55, side * (w0 + 1.2), z0 + 2.0))
                    p1 = Vector((d * w1 * 0.20, side * (w1 + 1.2), z1 - 2.0))
                    o.append(rod(f"exy_{ti}_{side}_{d}", "Chrome", p0, p1, 1.5, 6))
                    # East/West faces
                    q0 = Vector((side * (w0 + 1.2), d * w0 * 0.55, z0 + 2.0))
                    q1 = Vector((side * (w1 + 1.2), d * w1 * 0.20, z1 - 2.0))
                    o.append(rod(f"exx_{ti}_{side}_{d}", "Chrome", q0, q1, 1.5, 6))

    # Central vertical monolith Spine + recessed amber core channel on all 4 faces
    for side in (-1, 1):
        p0 = Vector((0.0, side * 96.0, 20.0)); p1 = Vector((0.0, side * 24.0, 322.0))
        o.append(rod(f"spy_{side}", "Chrome", p0, p1, 3.2, 6))
        o.append(rod(f"spyl_{side}", "EmitWhite", p0 + Vector((0, side * 2.0, 4.0)), p1 + Vector((0, side * 2.0, -4.0)), 0.85, 6))
        q0 = Vector((side * 96.0, 0.0, 20.0)); q1 = Vector((side * 24.0, 0.0, 322.0))
        o.append(rod(f"spx_{side}", "Chrome", q0, q1, 3.2, 6))
        o.append(rod(f"spxl_{side}", "EmitWhite", q0 + Vector((side * 2.0, 0, 4.0)), q1 + Vector((side * 2.0, 0, -4.0)), 0.85, 6))

    # Crown citadel & landing deck (z = 325..342 m)
    o.append(frustum("crown_base", "Dark", 325.0, 338.0, 20.0, 20.0, 15.0, 15.0))
    o.append(frustum("crown_glow", "EmitAmber", 334.0, 337.0, 16.4, 16.4, 15.6, 15.6))
    o.append(frustum("crown_cap", "Chrome", 338.0, 342.0, 15.5, 15.5, 12.0, 12.0))

    # Twin asymmetric communication spires piercing the storm deck (up to 405 m)
    spires = [(-6.5, -5.0, 340.0, 405.0, 2.2), (7.5, 6.0, 340.0, 382.0, 1.7)]
    for si, (sx, sy, sz0, sz1, r0) in enumerate(spires):
        o.append(lathe(f"spire_{si}", [
            (r0, sz0, "Dark"), (r0 * 0.72, sz0 + (sz1 - sz0) * 0.45, "Chrome"),
            (r0 * 0.35, sz0 + (sz1 - sz0) * 0.85, "Chrome"), (0.18, sz1, "Chrome"), (0.0, sz1 + 0.5, "Chrome")
        ], 8, (sx, sy, 0.0)))
        # Aviation red beacons at midpoint and tip
        o.append(box(f"sbcn_m_{si}", "EmitRed", (1.6, 1.6, 1.6), loc=(sx, sy, (sz0 + sz1) * 0.5 + 8.0)))
        o.append(box(f"sbcn_t_{si}", "EmitRed", (2.4, 2.4, 2.4), loc=(sx, sy, sz1 + 1.2)))

    return bake(o, "SM_ArcologyPyramid")

if __name__ == "__main__":
    reset()
    export(arcology_pyramid(), "SM_ArcologyPyramid")
