"""Surface-modelling helpers on top of omab_lib: smooth lofted grids whose faces can be turned into windows,
lamps and seams, lathed parts, pipes and lattice trusses. Same conventions: metres, +X forward, +Z up."""
import sys, os, math; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Vector, Matrix
from omab_lib import mat, obj_from_bm, box, cyl, bake, export, reset

# ---------------------------------------------------------------- curves
def pchip(keys, x):
    """Monotone cubic through sorted (x, v) keys: smooth, but never overshoots between them (no wavy panels)."""
    n = len(keys)
    if x <= keys[0][0]: return keys[0][1]
    if x >= keys[-1][0]: return keys[-1][1]
    h = [keys[i + 1][0] - keys[i][0] for i in range(n - 1)]
    d = [(keys[i + 1][1] - keys[i][1]) / h[i] for i in range(n - 1)]
    m = [d[0]] + [0 if d[i - 1] * d[i] <= 0 else 2 * d[i - 1] * d[i] / (d[i - 1] + d[i]) for i in range(1, n - 1)] + [d[-1]]
    i = next(k for k in range(n - 1) if x <= keys[k + 1][0])
    t = (x - keys[i][0]) / h[i]; a, b = keys[i][1], keys[i + 1][1]
    return (2*t**3 - 3*t*t + 1) * a + (t**3 - 2*t*t + t) * h[i] * m[i] + (-2*t**3 + 3*t*t) * b + (t**3 - t*t) * h[i] * m[i + 1]

# ---------------------------------------------------------------- lofted grid
class Grid:
    """Quad grid from half cross-sections, mirrored about Y=0. sections[i] = [(x, y, z), ...] ordered outer/bottom
    -> centre/top (last point has y == 0). Columns i run along the body, rows j up and over it."""
    def __init__(self, name, sections, slot="Paint", cap=(True, True), cap_slot="Paint"):
        self.name, self.bm, self.slots, self.f = name, bmesh.new(), [slot], {}
        self.cuts = []
        nj = len(sections[0]); self.nj, self.ni = nj, len(sections)
        L = [[self.bm.verts.new(p) for p in s] for s in sections]
        R = [[l[j] if j == nj - 1 else self.bm.verts.new((s[j][0], -s[j][1], s[j][2])) for j in range(nj)] for l, s in zip(L, sections)]
        for i in range(self.ni - 1):
            for j in range(nj - 1):
                self.f[i, j, 1] = self.bm.faces.new((L[i][j], L[i + 1][j], L[i + 1][j + 1], L[i][j + 1]))
                self.f[i, j, -1] = self.bm.faces.new((R[i][j], R[i][j + 1], R[i + 1][j + 1], R[i + 1][j]))
        for k, i in ((0, 0), (1, self.ni - 1)):
            if cap[k]:
                for j in range(nj - 1):    # quads across the end, so the cap can carry a grille or lamps too
                    ring = (L[i][j], L[i][j + 1], R[i][j + 1], R[i][j]) if j < nj - 2 else (L[i][j], L[i][j + 1], R[i][j])
                    fc = self.bm.faces.new(ring); fc.material_index = self._s(cap_slot); self.f["cap", k, j] = fc
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)

    def _s(self, slot):
        if slot not in self.slots: self.slots.append(slot)
        return self.slots.index(slot)

    def faces(self, cols, rows, sides=(1, -1)):
        return [self.f[i, j, s] for i in cols for j in rows for s in sides if (i, j, s) in self.f and self.f[i, j, s].is_valid]

    def paint(self, faces, slot):
        for f in faces: f.material_index = self._s(slot)

    def panel(self, faces, slot, gap=.012, depth=-.008, seal="Dark"):
        """Turn a patch of faces into one set-in part (window, lamp, hatch): a `seal` frame `gap` wide around it."""
        faces = [f for f in faces if f.is_valid]
        r = bmesh.ops.inset_region(self.bm, faces=faces, thickness=gap, depth=depth, use_even_offset=True, use_boundary=True)
        self.paint(r["faces"], seal); self.paint(faces, slot)

    def seam(self, edges, width=.007):
        """Shut line: a narrow dark groove along the edges. Cut in done(), because bevelling replaces the faces."""
        self.cuts.append((edges, width))

    def _cut(self, edges, width):
        edges = [e for e in set(edges) if e.is_valid]
        if not edges: return
        r = bmesh.ops.bevel(self.bm, geom=edges, offset=width / 2, segments=1, affect="EDGES", profile=.5, clamp_overlap=True)
        self.paint(r["faces"], "Dark")

    def col_edges(self, i, rows, sides=(1, -1)):
        """Edges running up the body between column i-1 and i."""
        out = []
        for j in rows:
            for s in sides:
                a, b = self.f.get((i - 1, j, s)), self.f.get((i, j, s))
                if a and b and a.is_valid and b.is_valid: out += [e for e in a.edges if e in b.edges[:]]
        return out

    def row_edges(self, j, cols, sides=(1, -1)):
        """Edges running along the body between row j-1 and j."""
        out = []
        for i in cols:
            for s in sides:
                a, b = self.f.get((i, j - 1, s)), self.f.get((i, j, s))
                if a and b and a.is_valid and b.is_valid: out += [e for e in a.edges if e in b.edges[:]]
        return out

    def done(self, sharp=38):
        for c in self.cuts: self._cut(*c)
        me = bpy.data.meshes.new(self.name); self.bm.normal_update(); shade(self.bm, sharp); self.bm.to_mesh(me); self.bm.free()
        for s in self.slots: me.materials.append(mat(s))
        o = bpy.data.objects.new(self.name, me); bpy.context.scene.collection.objects.link(o); return o

def shade(bm, sharp=38):
    """Smooth shading with hard edges above `sharp` degrees and at material borders."""
    for f in bm.faces: f.smooth = True
    for e in bm.edges:
        fs = e.link_faces
        e.smooth = len(fs) == 2 and fs[0].normal.angle(fs[1].normal, 0) < math.radians(sharp) and fs[0].material_index == fs[1].material_index

# ---------------------------------------------------------------- parts
def lathe(name, prof, seg=24, loc=(0, 0, 0), rot=(0, 0, 0), sharp=35, closed=False):
    """Revolve prof = [(radius, height, slot), ...] about local Z; slot colours the band up to the next point."""
    bm = bmesh.new(); slots = []; rings = []
    for r, h, *_ in prof:
        rings.append([bm.verts.new((0, 0, h))] if r < 1e-5 else
                     [bm.verts.new((r * math.cos(2 * math.pi * k / seg), r * math.sin(2 * math.pi * k / seg), h)) for k in range(seg)])
    pairs = list(zip(range(len(prof) - 1), range(1, len(prof)))) + ([(len(prof) - 1, 0)] if closed else [])
    for a, b in pairs:
        s = prof[a][2]
        if s not in slots: slots.append(s)
        A, B = rings[a], rings[b]
        for k in range(seg):
            l = (k + 1) % seg; vs = [A[k % len(A)], A[l % len(A)], B[l % len(B)], B[k % len(B)]]; u = []
            for v in vs:
                if v not in u: u.append(v)
            if len(u) > 2: bm.faces.new(u).material_index = slots.index(s)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.normal_update(); shade(bm, sharp)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for s in slots: me.materials.append(mat(s))
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.location = loc; o.rotation_euler = rot; return o

def rod(name, slot, a, b, r=.02, seg=8, r2=None, caps=True):
    """Straight bar between two points."""
    a, b = Vector(a), Vector(b); d = b - a; bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=caps, segments=seg, radius1=r, radius2=r if r2 is None else r2, depth=d.length)
    bm.normal_update(); shade(bm, 50 if seg > 5 else 30); o = obj_from_bm(bm, name, slot)
    o.location = (a + b) / 2; o.rotation_euler = d.to_track_quat("Z", "Y").to_euler(); return o

def pipe(name, slot, pts, r=.02, seg=8, smooth=0):
    """Tube through points; smooth = extra points per span (cables and bent tubing)."""
    P = [Vector(p) for p in pts]
    if smooth:
        Q = []
        for i in range(len(P) - 1):
            p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, len(P) - 1)]
            for k in range(smooth + 1):
                t = k / (smooth + 1); Q.append(.5 * (2*p1 + (p2 - p0)*t + (2*p0 - 5*p1 + 4*p2 - p3)*t*t + (3*p1 - p0 - 3*p2 + p3)*t**3))
        P = Q + [P[-1]]
    bm = bmesh.new(); rings = []; up = None
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        if up is None: up = d.orthogonal().normalized()
        up = (up - d * up.dot(d)).normalized(); s = d.cross(up)
        rings.append([bm.verts.new(p + r * (math.cos(2 * math.pi * k / seg) * up + math.sin(2 * math.pi * k / seg) * s)) for k in range(seg)])
    for A, B in zip(rings, rings[1:]):
        for k in range(seg): bm.faces.new((A[k], A[(k + 1) % seg], B[(k + 1) % seg], B[k]))
    bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.normal_update(); shade(bm, 60); return obj_from_bm(bm, name, slot)

def rbox(name, slot, size, loc=(0, 0, 0), rot=(0, 0, 0), b=.01):
    """Box with one-segment chamfers: catches a highlight on every edge for 44 triangles."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0); bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    b = min(b, min(size) * .45)
    bmesh.ops.bevel(bm, geom=bm.edges[:], offset=b, segments=1, affect="EDGES", profile=.5)
    o = obj_from_bm(bm, name, slot); o.location = loc; o.rotation_euler = rot; return o

def prism(name, slot, poly, width, loc=(0, 0, 0), rot=(0, 0, 0), b=0.0):
    """Side-view outline [(x, z), ...] extruded symmetrically along Y (brackets, fins, seats, girders)."""
    bm = bmesh.new(); A = [bm.verts.new((x, -width / 2, z)) for x, z in poly]; B = [bm.verts.new((x, width / 2, z)) for x, z in poly]
    n = len(poly); bm.faces.new(A); bm.faces.new(B[::-1])
    for k in range(n): bm.faces.new((A[k], B[k], B[(k + 1) % n], A[(k + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if b: bmesh.ops.bevel(bm, geom=bm.edges[:], offset=b, segments=1, affect="EDGES", profile=.5)
    o = obj_from_bm(bm, name, slot); o.location = loc; o.rotation_euler = rot; return o

def truss(name, slot, h0, h1, w0, w1, bays, r=.03, n=4, brace=.6):
    """Tapered lattice mast (n legs) from height h0 to h1, half-width w0 -> w1, with ring and diagonal bracing."""
    out = []; p = lambda k, t: ((w0 + (w1 - w0) * t) * math.cos(2 * math.pi * (k + .5) / n), (w0 + (w1 - w0) * t) * math.sin(2 * math.pi * (k + .5) / n), h0 + (h1 - h0) * t)
    for k in range(n): out.append(rod(f"{name}_leg{k}", slot, p(k, 0), p(k, 1), r, 8))
    for i in range(bays):
        for k in range(n):
            out.append(rod(f"{name}_r{i}{k}", slot, p(k, i / bays), p(k + 1, i / bays), r * brace, 5, caps=False))
            a, b = (k, k + 1) if i % 2 else (k + 1, k)
            out.append(rod(f"{name}_d{i}{k}", slot, p(a, i / bays), p(b, (i + 1) / bays), r * brace, 5, caps=False))
    return out

def sag(a, b, drop, n=6):
    """Points of a cable hanging between a and b."""
    a, b = Vector(a), Vector(b); return [a.lerp(b, t / n) - Vector((0, 0, drop * 4 * (t / n) * (1 - t / n))) for t in range(n + 1)]

# ---------------------------------------------------------------- surfaces shared by the rooftop and the market
# CC0 texture slots (registered by cc0_kit.acg). UVs are in metres, so 1 texture tile = 1 m unless uv_scale() is used.
CONC, PLATE, RUST, GREEN, CORR = ("X_acg_" + a for a in ("Concrete034", "MetalPlates006", "Metal041B", "PaintedMetal006", "CorrugatedSteel007A"))

def uv_scale(o, slot, k):
    """Stretch one slot's texture (k < 1 = larger pattern) so big slabs do not show 1 m tiling."""
    idx = [i for i, m in enumerate(o.data.materials) if m.name.split(".")[0] == slot]; uv = o.data.uv_layers[0].data
    for p in o.data.polygons:
        if p.material_index in idx:
            for l in p.loop_indices: uv[l].uv = uv[l].uv * k
    return o

def ibeam(name, slot, L, h, w, loc=(0, 0, 0), rz=0.0, t=.016):
    """Steel I-beam along X, centred."""
    a, b = w / 2, h / 2
    pts = [(-a, -b), (a, -b), (a, -b + t), (t / 2, -b + t), (t / 2, b - t), (a, b - t), (a, b), (-a, b), (-a, b - t), (-t / 2, b - t), (-t / 2, -b + t), (-a, -b + t)]
    return prism(name, slot, pts, L, loc, (0, 0, rz + math.pi / 2))

def ladder(name, slot, x, y, z0, z1, w=.42, rz=0.0, cage=False, step=.3):
    """Vertical ladder facing local +X at (x, y); optional safety cage."""
    c, s = math.cos(rz), math.sin(rz); P = lambda lx, ly, z: (x + c * lx - s * ly, y + s * lx + c * ly, z); o = []
    for k in (-1, 1): o.append(rod(f"{name}s{k}", slot, P(0, k * w / 2, z0), P(0, k * w / 2, z1), .02, 6))
    for i in range(int((z1 - z0) / step)): o.append(rod(f"{name}r{i}", slot, P(0, -w / 2, z0 + .15 + i * step), P(0, w / 2, z0 + .15 + i * step), .013, 5, caps=False))
    if cage:
        hoops = [z for z in [z0 + 1.9 + i * .75 for i in range(20)] if z < z1]; arc = [(math.sin(a) * .62, math.cos(a) * .36) for a in [math.pi * k / 7 for k in range(8)]]
        for i, z in enumerate(hoops): o.append(pipe(f"{name}h{i}", slot, [P(lx, ly, z) for lx, ly in arc], .012, 5))
        if len(hoops) > 1:
            for k in (1, 3, 4, 6): o.append(rod(f"{name}v{k}", slot, P(*arc[k], hoops[0]), P(*arc[k], hoops[-1]), .01, 5, caps=False))
    return o
