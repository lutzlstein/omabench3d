"""CC0 kit: finishes the T2/T3 rooftop props and market stalls with public-domain (CC0 1.0) source assets
(Poly Haven models, ambientCG materials; see art/THIRD_PARTY.md) on top of the generated models, keeping
the mesh names/slots the game already binds. Sources are fetched by tools/fetch-cc0.sh into art/cc0/src.
Slots named X_<material> keep their own CC0 textures (assigned in UE by Scripts/make_cc0_materials.py,
listed in art/export/cc0_slots.json); classic slots (Paint/Glass/Emit*/...) are still bound at runtime.
Run: blender -b --python cc0_kit.py"""
import shutil
import sys, os, json, math, glob, random, subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy, bmesh
from mathutils import Matrix, Vector
from omab_lib import reset, mat, box, cyl, bake, export, EXPORT
from surf_lib import *
import rooftop, market

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "cc0", "src"))
SLOTS = {}   # X_slot -> texture set

def _ph_tex(aid, name, key):
    d = os.path.join(ROOT, "ph", aid, "textures")
    for pat in (f"{name}_{key}_1k.jpg", f"{aid}_{key}_1k.jpg"):
        p = os.path.join(d, pat)
        if os.path.exists(p): return p
    return None

def _register_ph(aid, gl, m):
    """Texture set for a Poly Haven glTF material (base/arm/normal, mask for alpha-blended ones)."""
    def uri(t): return os.path.join(ROOT, "ph", aid, gl["images"][gl["textures"][t["index"]]["source"]]["uri"]) if t else None
    pbr = m.get("pbrMetallicRoughness", {}); n = m["name"]
    s = {"base": _ph_tex(aid, n, "diff") or uri(pbr.get("baseColorTexture")), "arm": _ph_tex(aid, n, "arm") or uri(pbr.get("metallicRoughnessTexture")),
         "nor": _ph_tex(aid, n, "nor_gl") or uri(m.get("normalTexture")), "mask": None, "src": f"https://polyhaven.com/a/{aid}"}
    for k in ("opacity", "alpha"):          # fetched separately (tools/fetch-cc0.sh)
        c = os.path.join(ROOT, "ph", aid, "textures", f"{n}_{k}_1k.jpg")
        if os.path.exists(c):
            s["mask"] = c
            if s["base"] and "opacity" in os.path.basename(s["base"]): s["base"] = _ph_tex(aid, n, "diff")
            break
    SLOTS["X_" + n] = s

def ph(aid, only=None, skip=()):
    """Import a Poly Haven glTF; returns its mesh objects (node names filtered), materials renamed X_<name>."""
    gpath = os.path.join(ROOT, "ph", aid, aid + ".gltf"); gl = json.load(open(gpath))
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=gpath)
    new = [o for o in bpy.data.objects if o not in before]
    for m in gl.get("materials", []): _register_ph(aid, gl, m)
    keep = []
    for o in new:
        base = o.name.split(".")[0]
        if o.type != "MESH" or (only and not any(base == k or base.startswith(k) for k in only)) or any(k in base for k in skip):
            continue
        keep.append(o)
    bpy.context.view_layer.update()
    for o in keep:
        mw = o.matrix_world.copy(); o.parent = None; o.matrix_world = mw
        for i, ms in enumerate(o.material_slots):
            if ms.material: ms.material = xmat(ms.material.name.split(".")[0])
    for o in new:
        if o not in keep: bpy.data.objects.remove(o)
    return keep

def xmat(n):
    n = "X_" + n if not n.startswith("X_") else n
    return bpy.data.materials.get(n) or bpy.data.materials.new(n)

def acg(aid, tile=1.0):
    """ambientCG material -> slot X_acg_<id>; packs AO/Roughness/Metalness into one ARM jpg (like Poly Haven)."""
    d = os.path.join(ROOT, "acg", aid); f = lambda k: (glob.glob(os.path.join(d, f"*_{k}.jpg")) or [None])[0]
    arm = os.path.join(d, f"{aid}_ARM.jpg")
    if not os.path.exists(arm):
        ao, ro, me = f("AmbientOcclusion"), f("Roughness"), f("Metalness")
        size = subprocess.check_output(["magick", "identify", "-format", "%wx%h", ro]).decode()
        ch = lambda p, v: ["(", p, "-colorspace", "gray", ")"] if p else ["(", "-size", size, f"xc:gray({v}%)", ")"]
        subprocess.check_call(["magick", *ch(ao, 100), *ch(ro, 50), *ch(me, 0), "-combine", "-quality", "92", arm])
    def clean(k, out):   # ambientCG names contain '-', which UE asset names reject
        p = os.path.join(d, f"{aid}_{out}.jpg")
        if not os.path.exists(p): shutil.copyfile(f(k), p)
        return p
    SLOTS["X_acg_" + aid] = {"base": clean("Color", "Base"), "arm": arm, "nor": clean("NormalGL", "Nor"), "mask": None, "tile": tile, "src": f"https://ambientcg.com/a/{aid}"}
    return "X_acg_" + aid

def xf(objs, loc=(0, 0, 0), rz=0.0, s=1.0, sv=None):
    """Move a group of objects: scale (uniform s or per-axis sv), rotate about Z (degrees), translate."""
    S = Matrix.Diagonal((*(sv or (s, s, s)), 1.0))
    M = Matrix.Translation(Vector(loc)) @ Matrix.Rotation(math.radians(rz), 4, "Z") @ S
    for o in objs: o.matrix_world = M @ o.matrix_world
    return objs

def bounds(objs):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in objs for c in o.bound_box]
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])

def ground(objs, cx=True):
    """Centre on XY (optional) and drop to z=0."""
    mn, mx = bounds(objs); c = (mn + mx) / 2
    return xf(objs, (-c.x if cx else 0, -c.y if cx else 0, -mn.z))

def proc(o, slot):
    """Procedural helper part: box-projected UVs (metres) under the shared UV name, given a CC0 slot."""
    o.data.materials.clear(); o.data.materials.append(xmat(slot) if slot.startswith("X_") else mat(slot))
    bm = bmesh.new(); bm.from_mesh(o.data); uv = bm.loops.layers.uv.verify()
    for f_ in bm.faces:
        nx, ny, nz = (abs(c) for c in f_.normal)
        for l in f_.loops:
            co = o.matrix_world @ l.vert.co
            l[uv].uv = (co.y, co.z) if nx >= ny and nx >= nz else ((co.x, co.z) if ny >= nz else (co.x, co.y))
    bm.to_mesh(o.data); bm.free(); return o

def thin(o, ratio):
    """Collapse-decimate one object in place."""
    bpy.context.view_layer.objects.active = o; o.data = o.data.copy() if o.data.users > 1 else o.data
    md = o.modifiers.new("dec", "DECIMATE"); md.ratio = ratio; md.use_collapse_triangulate = True; bpy.ops.object.modifier_apply(modifier="dec")

def join(objs, name, decimate=None, smooth_deg=None):
    """Join keeping each part's UVs + materials; optional decimate ratio (LOD0 budget); origin stays at 0."""
    if isinstance(decimate, dict):      # {slot prefix: ratio}: thin out scanned props, leave the modelled parts alone
        for o in objs:
            k = next((v for p, v in decimate.items() if o.data.materials and o.data.materials[0].name.startswith(p)), None)
            if k: thin(o, k)
        decimate = None
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
        while len(o.data.uv_layers) > 1: o.data.uv_layers.remove(o.data.uv_layers[-1])
        if not o.data.uv_layers: o.data.uv_layers.new(name="UVMap")
        o.data.uv_layers[0].name = "UVMap"
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.make_single_user(object=True, obdata=True)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if len(objs) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active; o.name = name; o.data.name = name
    if decimate:
        md = o.modifiers.new("dec", "DECIMATE"); md.ratio = decimate; md.use_collapse_triangulate = True
        bpy.ops.object.modifier_apply(modifier="dec")
    if smooth_deg is not None:
        bpy.ops.object.shade_auto_smooth(angle=math.radians(smooth_deg)) if hasattr(bpy.ops.object, "shade_auto_smooth") else None
    # Merge duplicate material slots (same datablock imported twice).
    seen = {}
    for i, ms in enumerate(o.material_slots): seen.setdefault(ms.material.name if ms.material else "", i)
    return o

def remap(o, m):
    """Rename classic slots of a procedural (omab_lib) mesh to CC0 slots, e.g. {'Dark': X_acg_Concrete034}."""
    for i, ms in enumerate(o.material_slots):
        k = ms.material.name.split(".")[0] if ms.material else ""
        if k in m: o.data.materials[i] = xmat(m[k]) if m[k].startswith("X_") else mat(m[k])
    return o

# ---------------------------------------------------------------- rooftop (T2): modelled in rooftop.py, dressed here
def hvac():
    parts = [rooftop.hvac_base()]
    for i, (y, which) in enumerate(((-.46, None), (.46, "rusted"))):      # two condensers, bolted to the frame, fans facing -X
        u = ph("exterior_aircon_unit", only=["exterior_aircon_unit_rusted"] if which else ["exterior_aircon_unit"], skip=() if which else ("rusted",))
        cut_below(u, .0); ground(u); xf(u, (-1.32, y, .285), rz=-90, s=1.06); parts += u
    return join(parts, "SM_HVAC", decimate={"X_exterior": .4})

def cut_below(objs, z):
    """Drop everything under z (the wall-mount pipe tails that made the units look like they stood on sticks)."""
    bpy.context.view_layer.update()
    for o in objs:
        bm = bmesh.new(); bm.from_mesh(o.data); M = o.matrix_world
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if (M @ v.co).z < z], context="VERTS"); bm.to_mesh(o.data); bm.free()

def antenna():
    parts = [rooftop.antenna()]
    cam = ph("security_camera_01"); ground(cam); xf(cam, (0, -.34, 4.0), rz=200); parts += cam
    sl = ph("security_light"); ground(sl); xf(sl, (0, .38, 3.2)); parts += sl
    return join(parts, "SM_Antenna", decimate={"X_security": .4})

def tank():
    parts = [rooftop.tank()]
    for i, (x, y) in enumerate(((2.55, -1.35), (2.75, -.68), (2.55, 1.3))):
        b = ph("barrel_03" if i < 2 else "propane_tank"); ground(b); xf(b, (x, y, 0), rz=i * 37, s=1.0 if i < 2 else 2.0); parts += b
    return join(parts, "SM_WaterTank")

# ---------------------------------------------------------------- market (T3)
def stall(seed):
    """Three trades sharing one frame: 3 = noodle bar, 8 = salvage electronics, 15 = produce and drinks.
    ~20-25k tris LOD0 (34 stalls line the street)."""
    kind = {3: "food", 8: "tech", 15: "fruit"}[seed]; rng = random.Random(seed); w, d = {3: 2.6, 8: 2.5, 15: 2.6}[seed], 1.6; hw = w / 2
    o = market.stall_frame(w, d, kind) + {"food": market.food_dressing, "tech": market.tech_dressing, "fruit": market.produce_dressing}[kind](w, d, rng)
    o += market.rune_board(rng, {3: .55, 8: 0, 15: -.1}[seed], -d / 2 - .16, 2.02 if seed != 3 else 1.60)
    parts = [bake(o, "stall")]
    g = seed % 2; sh = ph("rollershutter_window_01", only=["rollershutter_window_01_graffiti" if g else "rollershutter_window_01"], skip=() if g else ("graffiti",))
    ground(sh); mn, mx = bounds(sh)
    if (mx.y - mn.y) > (mx.x - mn.x): xf(sh, rz=90); mn, mx = bounds(sh)
    xf(sh, sv=(w / (mx.x - mn.x), 1, 2.62 / (mx.z - mn.z))); ground(sh); mn, mx = bounds(sh); xf(sh, (0, d / 2 + (mx.y - mn.y) / 2, 0)); parts += sh
    def put(aid, x, y, z=0.0, rz=0.0, s=1.0, **k):
        p = ph(aid, **k); ground(p); xf(p, (x, y, z), rz=rz, s=s); parts.extend(p)
    if kind == "food":
        put("plastic_crate_01", hw + .02, .30, rz=8); put("plastic_crate_01", hw + .03, .29, .265, rz=-4); put("trashbag", -hw - .06, .42, rz=40, s=.9)
    elif kind == "tech":
        put("metal_trash_can", -hw - .38, .38, rz=90, s=.8, skip=("rust",)); put("cardboard_box_01", hw + .0, .34, rz=84); put("cardboard_box_01", hw - .01, .33, .34, rz=100, s=.85); put("plastic_crate_03", -hw + .1, -1.0, rz=12)
    else:
        put("utility_box_02", hw + .50, .30, rz=180); put("plastic_crate_03", -hw - .04, -.35, rz=85); put("plastic_crate_01", -hw - .03, -.34, .27, rz=95); put("wooden_crate_02", -hw + .75, -1.0, rz=2, s=.62); put("cardboard_box_01", hw - .25, -1.02, rz=10, s=.9)
    return join(parts, f"SM_Stall{seed}", decimate={"X_cardboard": .06, "X_plastic": .10, "X_metal": .30, "X_trash": .5, "X_utility": .4, "X_wooden": .5})

def world_surfaces():
    """Tiling CC0 surfaces the game puts on its procedural boxes (roof slab, parapets, pillars)."""
    for a in ("Concrete034", "Asphalt031", "MetalPlates006", "Metal041B", "PaintedMetal006", "CorrugatedSteel007A"): acg(a)

ALL = {"SM_HVAC": hvac, "SM_Antenna": antenna, "SM_WaterTank": tank, "SM_Helipad": rooftop.helipad, "SM_Railing": rooftop.railing,
       "SM_Vent": market.vent, "SM_Overpass": market.overpass, **{f"SM_Stall{sd}": (lambda sd=sd: stall(sd)) for sd in (3, 8, 15)}}

if __name__ == "__main__":
    pick = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []     # optional: rebuild only these meshes
    for nm, fn in ALL.items():
        if not pick or nm in pick: reset(); export(fn(), nm)
    if not pick:
        world_surfaces(); json.dump(SLOTS, open(os.path.join(EXPORT, "cc0_slots.json"), "w"), indent=1, sort_keys=True)
        print("OMAB_CC0_DONE", len(SLOTS), "slots")
