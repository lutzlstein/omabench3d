# Builds OmaBench core materials headlessly. Run via UnrealEditor-Cmd -run=pythonscript.
import unreal
L = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
DIR = "/Game/OmaBench/Materials"
MP = unreal.MaterialProperty

def fresh(name):
    path = f"{DIR}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(path):
        unreal.EditorAssetLibrary.delete_asset(path)
    return AT.create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())

def ex(m, cls, x, y):
    return L.create_material_expression(m, cls, x, y)

def vparam(m, name, val, x, y):
    e = ex(m, unreal.MaterialExpressionVectorParameter, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", unreal.LinearColor(*val))
    return e

def sparam(m, name, val, x, y):
    e = ex(m, unreal.MaterialExpressionScalarParameter, x, y)
    e.set_editor_property("parameter_name", name)
    e.set_editor_property("default_value", val)
    return e

def custom(m, code, inputs, x, y, out=unreal.CustomMaterialOutputType.CMOT_FLOAT3):
    e = ex(m, unreal.MaterialExpressionCustom, x, y)
    e.set_editor_property("code", code)
    e.set_editor_property("output_type", out)
    ins = []
    for n in inputs:
        ci = unreal.CustomInput()
        ci.set_editor_property("input_name", n)
        ins.append(ci)
    e.set_editor_property("inputs", ins)
    return e

def wire(m, code, srcs, x, y, out=unreal.CustomMaterialOutputType.CMOT_FLOAT3):
    c = custom(m, code, list(srcs.keys()), x, y, out)
    for n, s in srcs.items():
        e, pin = s if isinstance(s, tuple) else (s, "")
        L.connect_material_expressions(e, pin, c, n)
    return c

# ---------------------------------------------------------------------------
# M_Tower: architectural curtain-wall / concrete megablock with structural piers,
# mechanical floors, street plinth suppression, clustered ~20% office lighting,
# single-pass ray-cast parallax interiors, PBR frame/glass contrast, and relief normals.
# ---------------------------------------------------------------------------
m = fresh("M_Tower")
m.set_editor_property("used_with_instanced_static_meshes", True)
m.set_editor_property("tangent_space_normal", False)

wp = ex(m, unreal.MaterialExpressionWorldPosition, -1200, 0)
nrm = ex(m, unreal.MaterialExpressionVertexNormalWS, -1200, 120)
cam = ex(m, unreal.MaterialExpressionCameraPositionWS, -1200, 240)
rnd = ex(m, unreal.MaterialExpressionPerInstanceRandom, -1200, 360)
win = vparam(m, "WindowColor", (1.0, 0.74, 0.44, 1.0), -1200, 480)
body = vparam(m, "BodyColor", (0.022, 0.024, 0.030, 1.0), -1200, 620)
glow = sparam(m, "Glow", 3.2, -1200, 760)
dens = sparam(m, "LitFraction", 0.21, -1200, 860)
curtain = sparam(m, "CurtainWall", 0.0, -1200, 960)  # 1.0 = sleek dark glass T2 neighbour tower

# Helper computes mask & cell coordinates; returns float4(winMask, isMech, isPlinth, isRoof)
TOWER_MASK = r"""
float isRoof = step(0.5, abs(N.z));
float uW = (abs(N.x) > 0.5 ? WP.y : WP.x) / 280.0;
float vW = WP.z / 340.0;
float2 f = frac(float2(uW, vW));
float2 id = floor(float2(uW, vW));
float isPlinth = 1.0 - step(1100.0, WP.z);
float mPhase = floor(R * 5.0);
float isMech = step(4.0, id.y) * (1.0 - step(0.12, frac((id.y + mPhase) / 9.0)));
float pier = step(0.67, frac(id.x / 3.0));
float mx = lerp(0.085, 0.14, pier * (1.0 - CW * 0.5));
float spB = lerp(0.22, 0.12, CW);
float spT = lerp(0.92, 0.96, CW);
float openX = step(mx, f.x) * step(f.x, 1.0 - mx);
float openY = step(spB, f.y) * step(f.y, spT);
float midMullion = 1.0 - step(abs(f.x - 0.5), 0.018);
float winMask = openX * openY * midMullion * (1.0 - isRoof) * (1.0 - isMech) * (1.0 - isPlinth);
// Subtle ground-floor lobby transom windows at 3.8..6.2 m
float lobby = isPlinth * (1.0 - isRoof) * step(380.0, WP.z) * step(WP.z, 640.0) * openX * midMullion;
return float4(saturate(winMask + lobby * 0.7), isMech, isPlinth, isRoof);
"""
tmask = wire(m, TOWER_MASK, {"WP": wp, "N": nrm, "R": rnd, "CW": curtain}, -850, 0, unreal.CustomMaterialOutputType.CMOT_FLOAT4)

# Emissive: clustered suite lighting + single-pass ray-cast parallax interior rooms
TOWER_EMIT = r"""
float winMask = M.x;
float isMech = M.y;
float isPlinth = M.z;
float isRoof = M.w;
if (isRoof > 0.5) return float3(0, 0, 0);
float useY = abs(N.x) > 0.5 ? 1.0 : 0.0;
float uW = (useY > 0.5 ? WP.y : WP.x) / 280.0;
float vW = WP.z / 340.0;
float2 f = frac(float2(uW, vW));
float2 id = floor(float2(uW, vW));

// Sky-lobby ribbon on mechanical/sky floors of curtain-wall towers
if (isMech > 0.5 && CW > 0.5) {
  float band = step(0.32, f.y) * step(f.y, 0.68) * step(0.06, f.x) * step(f.x, 0.94);
  return Win * (Glow * 0.42) * band;
}
if (winMask < 0.05) return float3(0, 0, 0);

// Correlated suite & floor occupancy (realistic clusters of lit offices instead of random static)
float2 suiteId = float2(floor(id.x / 3.0), id.y);
float hSuite = frac(sin(dot(suiteId + R * 97.3, float2(127.1, 311.7))) * 43758.5453);
float hFloor = frac(sin((id.y + R * 53.1) * 91.7) * 43758.5453);
float hWin   = frac(sin(dot(id + R * 137.0, float2(12.9898, 78.233))) * 43758.5453);
float occ = 0.45 * hSuite + 0.25 * hFloor + 0.30 * hWin;
float lit = step(1.0 - Lit, occ);
if (isPlinth > 0.5) lit = step(0.55, hSuite);
if (lit < 0.5) return float3(0, 0, 0);

// Single-pass ray-cast parallax interior room
float3 T = useY > 0.5 ? float3(0, 1, 0) : float3(1, 0, 0);
float3 B = float3(0, 0, 1);
float3 V = normalize(WP - Cam);
float vx = dot(V, T);
float vy = dot(V, B);
float vz = max(dot(V, -N), 0.14);

float2 luv = saturate(float2((f.x - 0.09) / 0.82, (f.y - 0.20) / 0.72));
float tBack = 1.25 / vz;
float tX = vx > 0.0001 ? (1.0 - luv.x) / vx : (vx < -0.0001 ? -luv.x / vx : 99.0);
float tY = vy > 0.0001 ? (1.0 - luv.y) / vy : (vy < -0.0001 ? -luv.y / vy : 99.0);
float tHit = min(tBack, min(tX, tY));
float3 hp = float3(luv.x + vx * tHit, luv.y + vy * tHit, vz * tHit);

// Room lighting: recessed ceiling luminaire + shaded back/side walls + occasional roller blinds
float ceilLamp = step(0.95, hp.y) * step(abs(hp.x - 0.5), 0.34) * step(0.20, hp.z) * step(hp.z, 1.05);
float wallShade = (0.34 + 0.42 * saturate(hp.y)) * lerp(1.0, 0.72, step(0.96, abs(hp.x * 2.0 - 1.0)));
float roomLum = lerp(wallShade, 1.75, ceilLamp);
// Pull-down blinds on ~35% of lit windows
float blindDrop = lerp(1.0, 0.58 + 0.28 * hWin, step(0.65, hWin));
float blindMask = step(blindDrop, luv.y);
roomLum = lerp(roomLum, 0.18, blindMask);

// Subtle office Kelvin temperature variety (warm tungsten -> neutral -> cool office)
float3 warmK = float3(1.0, 0.72, 0.42);
float3 neutK = float3(0.94, 0.90, 0.84);
float3 coolK = float3(0.58, 0.80, 1.0);
float3 kelv = hSuite < 0.55 ? lerp(warmK, neutK, hWin) : lerp(neutK, coolK, hWin);
float3 col = lerp(kelv, Win, 0.45);
float bright = (0.55 + 0.55 * frac(hSuite * 5.7)) * (isPlinth > 0.5 ? 0.22 : 1.0);
return col * Glow * winMask * roomLum * bright;
"""
temit = wire(m, TOWER_EMIT, {"WP": wp, "N": nrm, "Cam": cam, "R": rnd, "Win": win, "Glow": glow, "Lit": dens, "CW": curtain, "M": tmask}, -450, 0)
L.connect_material_property(temit, "", MP.MP_EMISSIVE_COLOR)

# BaseColor, Roughness, Metallic, Specular & Bevel Normal
TOWER_BASE = r"""
float winMask = M.x; float isMech = M.y; float isRoof = M.w;
float3 conc = Body * lerp(1.0, 0.65, isMech);
float3 glass = float3(0.007, 0.011, 0.018) * lerp(1.0, 1.35, CW);
return lerp(lerp(conc, glass, winMask), Body * 0.7, isRoof);
"""
L.connect_material_property(wire(m, TOWER_BASE, {"Body": body, "CW": curtain, "M": tmask}, -450, 260), "", MP.MP_BASE_COLOR)

TOWER_ROUGH = r"""
float winMask = M.x; float isMech = M.y; float isRoof = M.w;
float frameR = lerp(0.54, 0.26, CW);
float glassR = lerp(0.075, 0.04, CW);
return lerp(lerp(frameR, glassR, winMask), 0.68, isRoof) + isMech * 0.12;
"""
L.connect_material_property(wire(m, TOWER_ROUGH, {"CW": curtain, "M": tmask}, -450, 400, unreal.CustomMaterialOutputType.CMOT_FLOAT1), "", MP.MP_ROUGHNESS)

TOWER_MET = r"""
float winMask = M.x; float isRoof = M.w;
return lerp(lerp(lerp(0.18, 0.55, CW), 0.06, winMask), 0.05, isRoof);
"""
L.connect_material_property(wire(m, TOWER_MET, {"CW": curtain, "M": tmask}, -450, 520, unreal.CustomMaterialOutputType.CMOT_FLOAT1), "", MP.MP_METALLIC)

TOWER_NRM = r"""
if (abs(N.z) > 0.5) return N;
float useY = abs(N.x) > 0.5 ? 1.0 : 0.0;
float uW = (useY > 0.5 ? WP.y : WP.x) / 280.0;
float vW = WP.z / 340.0;
float2 f = frac(float2(uW, vW));
float3 T = useY > 0.5 ? float3(0, 1, 0) : float3(1, 0, 0);
float3 B = float3(0, 0, 1);
// Recessed mullion/spandrel bevel edges catch grazing streetlight & twilight rim
float gx = (smoothstep(0.06, 0.10, f.x) - smoothstep(0.90, 0.94, f.x)) * 0.0 + (exp(-pow((f.x - 0.09) * 40.0, 2.0)) - exp(-pow((f.x - 0.91) * 40.0, 2.0)));
float gy = exp(-pow((f.y - 0.22) * 35.0, 2.0)) - exp(-pow((f.y - 0.92) * 35.0, 2.0));
// Mechanical louver ridges
float louver = M.y * sin(f.y * 50.265) * 0.25;
return normalize(N + T * (gx * 0.22) + B * ((gy * 0.25) + louver));
"""
L.connect_material_property(wire(m, TOWER_NRM, {"WP": wp, "N": nrm, "M": tmask}, -450, 640), "", MP.MP_NORMAL)
L.recompile_material(m)

# ---------------------------------------------------------------------------
# M_Sign: procedural graphic neon lightboxes (4 distinct cyber-graphic layouts
# selected by PerInstanceRandom, dark metallic bezel, glass specular, subtle scanline).
# ---------------------------------------------------------------------------
m = fresh("M_Sign")
m.set_editor_property("used_with_instanced_static_meshes", True)
uv = ex(m, unreal.MaterialExpressionTextureCoordinate, -950, 0)
srnd = ex(m, unreal.MaterialExpressionPerInstanceRandom, -950, 120)
stm = ex(m, unreal.MaterialExpressionTime, -950, 240)
scol = vparam(m, "Color", (1.0, 0.2, 0.6, 1.0), -950, 360)
sglow = sparam(m, "Glow", 9.5, -950, 500)

SIGN_CODE = r"""
float2 p = UV;
float edge = min(min(p.x, 1.0 - p.x), min(p.y, 1.0 - p.y));
float inBox = step(0.055, edge);
float innerBorder = step(0.055, edge) * (1.0 - step(0.085, edge));
float2 q = saturate((p - 0.085) / 0.83);
float v = floor(frac(R * 13.37) * 4.0);
float g = 0.0;

if (v < 0.5) {
  // Variant 0: Vertical stacked cyber-glyph cells inside hairline frame
  float2 grid = float2(2.0, 5.0);
  float2 c = floor(q * grid), cf = frac(q * grid);
  float h = frac(sin(dot(c + R * 41.0, float2(127.1, 311.7))) * 43758.5453);
  float h2 = frac(h * 17.3);
  float barH = step(0.18, cf.x) * step(cf.x, 0.82) * step(abs(cf.y - (0.3 + 0.4 * h2)), 0.09);
  float barV = step(0.16, cf.y) * step(cf.y, 0.84) * step(abs(cf.x - (0.28 + 0.44 * h)), 0.11);
  float barT = step(0.18, cf.x) * step(cf.x, 0.82) * step(abs(cf.y - 0.78), 0.08) * step(0.35, h);
  g = saturate(max(max(barH, barV), barT)) * step(0.18, h) + innerBorder * 0.75;
} else if (v < 1.5) {
  // Variant 1: Corporate split-ring emblem + horizontal bar
  float2 d = q - float2(0.5, 0.58);
  float r = length(d * float2(1.0, 1.15));
  float ring = smoothstep(0.04, 0.015, abs(r - 0.28)) * step(0.05, abs(d.x - d.y * 0.6));
  float core = smoothstep(0.13, 0.10, r);
  float bar = step(0.14, q.x) * step(q.x, 0.86) * step(0.10, q.y) * step(q.y, 0.19);
  float sub = step(0.24, q.x) * step(q.x, 0.76) * step(0.22, q.y) * step(q.y, 0.26);
  g = saturate(ring + core * 0.6 + bar + sub * 0.7) + innerBorder * 0.55;
} else if (v < 2.5) {
  // Variant 2: Segmented neon data bars with dark mounting gaps
  float row = floor(q.y * 7.0), rf = frac(q.y * 7.0);
  float hr = frac(sin((row + R * 73.0) * 19.19) * 43758.5453);
  float seg = step(0.18, rf) * step(rf, 0.72) * step(0.05, q.x) * step(q.x, 0.35 + 0.62 * hr);
  float tick = step(0.12, frac(q.x * 8.0));
  g = seg * tick + innerBorder * 0.45;
} else {
  // Variant 3: Industrial diagonal chevrons + corner brackets
  float ch = step(0.52, frac((q.x * 3.0 + q.y * 3.0)));
  float stripe = step(0.08, q.x) * step(q.x, 0.22) * step(0.08, q.y) * step(q.y, 0.92);
  float panel = step(0.30, q.x) * step(q.x, 0.92) * step(0.14, q.y) * step(q.y, 0.86) * ch * 0.75;
  float corner = innerBorder * step(0.65, max(abs(p.x - 0.5) * 2.0, abs(p.y - 0.5) * 2.0));
  g = saturate(stripe + panel + corner);
}

// Subtle LED scanline + deterministic gentle ballast hum on ~15% of signs
float scan = 0.86 + 0.14 * sin(p.y * 140.0);
float hum = lerp(1.0, 0.82 + 0.18 * sin(Tm * 19.0 + R * 50.0), step(0.85, frac(R * 7.9)));
float bgGlow = inBox * 0.06;
// Keep neon graphics deeply saturated under ACES; tint border toward complementary neon hue
float3 sec = float3(Col.b * 0.9, Col.r * 0.7, Col.g * 0.95);
float3 col = lerp(Col, sec, innerBorder * 0.45);
return col * Glow * (g * scan + bgGlow) * inBox * hum;
"""
L.connect_material_property(wire(m, SIGN_CODE, {"UV": uv, "R": srnd, "Tm": stm, "Col": scol, "Glow": sglow}, -450, 0), "", MP.MP_EMISSIVE_COLOR)
L.connect_material_property(wire(m, "float e = min(min(UV.x, 1.0 - UV.x), min(UV.y, 1.0 - UV.y)); return lerp(float3(0.035, 0.038, 0.044), float3(0.01, 0.012, 0.016), step(0.055, e));", {"UV": uv}, -450, 260), "", MP.MP_BASE_COLOR)
L.connect_material_property(wire(m, "float e = min(min(UV.x, 1.0 - UV.x), min(UV.y, 1.0 - UV.y)); return lerp(0.38, 0.08, step(0.055, e));", {"UV": uv}, -450, 380, unreal.CustomMaterialOutputType.CMOT_FLOAT1), "", MP.MP_ROUGHNESS)
L.connect_material_property(wire(m, "float e = min(min(UV.x, 1.0 - UV.x), min(UV.y, 1.0 - UV.y)); return lerp(0.80, 0.05, step(0.055, e));", {"UV": uv}, -450, 500, unreal.CustomMaterialOutputType.CMOT_FLOAT1), "", MP.MP_METALLIC)
L.recompile_material(m)

# ---------------------------------------------------------------------------
# M_Street: CC0 Asphalt031 textured wet asphalt + macro puddles + tire-track sheen +
# 3-layer expanding rain ripples + weathered painted road markings (albedo, not neon).
# ---------------------------------------------------------------------------
m = fresh("M_Street")
m.set_editor_property("used_with_instanced_static_meshes", True)
m.set_editor_property("tangent_space_normal", False)

wp = ex(m, unreal.MaterialExpressionWorldPosition, -1100, 0)
wn = ex(m, unreal.MaterialExpressionVertexNormalWS, -1100, 120)
wcam = ex(m, unreal.MaterialExpressionCameraPositionWS, -1100, 240)
wtm = ex(m, unreal.MaterialExpressionTime, -1100, 360)
wstr = sparam(m, "RippleStrength", 0.24, -1100, 480)

# World-aligned UVs for Asphalt031 textures (3.6 m tiling)
wuv = wire(m, "return WP.xy / 360.0;", {"WP": wp}, -880, -240, unreal.CustomMaterialOutputType.CMOT_FLOAT2)
tex_base = unreal.EditorAssetLibrary.load_asset("/Game/OmaBench/CC0/Tex/Asphalt031_Base")
tex_arm  = unreal.EditorAssetLibrary.load_asset("/Game/OmaBench/CC0/Tex/Asphalt031_ARM")
tex_nor  = unreal.EditorAssetLibrary.load_asset("/Game/OmaBench/CC0/Tex/Asphalt031_Nor")

def sample_tex(tex, x, y, stype=None):
    ts = ex(m, unreal.MaterialExpressionTextureSample, x, y)
    ts.set_editor_property("texture", tex)
    if stype is not None:
        ts.set_editor_property("sampler_type", stype)
    L.connect_material_expressions(wuv, "", ts, "UVs")
    return ts

has_cc0 = bool(tex_base and tex_arm and tex_nor)
if has_cc0:
    ts_base = sample_tex(tex_base, -650, -340)
    ts_arm  = sample_tex(tex_arm,  -650, -140, unreal.MaterialSamplerType.SAMPLERTYPE_MASKS)
    ts_nor  = sample_tex(tex_nor,  -650,   60, unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL)

# Puddle mask (0 = damp asphalt, 1 = standing mirror puddle) + longitudinal tire wear
PUDDLE_CODE = r"""
float2 p = WP.xy / 620.0; float2 i = floor(p); float2 f = frac(p); f = f * f * (3.0 - 2.0 * f);
float a = frac(sin(dot(i, float2(127.1, 311.7))) * 43758.5);
float b = frac(sin(dot(i + float2(1,0), float2(127.1, 311.7))) * 43758.5);
float c = frac(sin(dot(i + float2(0,1), float2(127.1, 311.7))) * 43758.5);
float d = frac(sin(dot(i + float2(1,1), float2(127.1, 311.7))) * 43758.5);
float n = lerp(lerp(a, b, f.x), lerp(c, d, f.x), f.y);
// Second finer octave for organic puddle shoreline
float2 p2 = WP.xy / 190.0 + 7.3; float2 i2 = floor(p2); float2 f2 = frac(p2); f2 = f2 * f2 * (3.0 - 2.0 * f2);
float n2 = lerp(lerp(frac(sin(dot(i2, float2(127.1, 311.7))) * 43758.5), frac(sin(dot(i2 + float2(1,0), float2(127.1, 311.7))) * 43758.5), f2.x),
                lerp(frac(sin(dot(i2 + float2(0,1), float2(127.1, 311.7))) * 43758.5), frac(sin(dot(i2 + float2(1,1), float2(127.1, 311.7))) * 43758.5), f2.x), f2.y);
float combined = n * 0.72 + n2 * 0.28;
// Deeper puddles along road gutters (abs(X) near 1150..1450 cm)
float gutter = smoothstep(950.0, 1380.0, abs(WP.x)) * (1.0 - smoothstep(1450.0, 1600.0, abs(WP.x)));
return smoothstep(0.36, 0.62, combined + gutter * 0.22);
"""
puddle = wire(m, PUDDLE_CODE, {"WP": wp}, -620, 260, unreal.CustomMaterialOutputType.CMOT_FLOAT1)

# Painted road markings: weathered yellow double center line, white dashed lanes, intersection crosswalks
MARK_CODE = r"""
float ax = abs(WP.x);
float wear = 0.65 + 0.35 * sin(WP.y * 0.037) * cos(WP.x * 0.051);
// Double yellow center line along main avenue (x = +-22 cm)
float dblY = (1.0 - smoothstep(4.0, 7.0, abs(ax - 22.0))) * step(abs(WP.x), 80.0);
// White dashed lane dividers at x = +-480 and +-960 cm
float dash = step(0.42, frac(WP.y / 650.0));
float laneW = ((1.0 - smoothstep(4.5, 7.5, abs(ax - 480.0))) + (1.0 - smoothstep(4.5, 7.5, abs(ax - 960.0)))) * dash;
// Subtle curb line at x = +-1380 cm
float curbL = 1.0 - smoothstep(5.0, 8.0, abs(ax - 1380.0));
// Crosswalk zebra stripes every 60 m along Y
float cy = abs(frac(WP.y / 6000.0 + 0.5) - 0.5) * 6000.0;
float xwalk = step(cy, 170.0) * step(0.45, frac(WP.x / 110.0)) * step(ax, 1280.0);
float yMask = saturate(dblY) * wear;
float wMask = saturate(max(laneW, max(curbL * 0.6, xwalk * 0.75))) * wear;
return float3(yMask, wMask, 0.0);
"""
marks = wire(m, MARK_CODE, {"WP": wp}, -620, 380)

if has_cc0:
    STREET_BASE = r"""
    float3 asph = TexB.rgb * 0.28;  // wet dark asphalt
    asph *= lerp(1.0, 0.58, Pud);   // standing water darkens porous asphalt
    float3 yel = float3(0.42, 0.28, 0.05);
    float3 wht = float3(0.36, 0.37, 0.38);
    float3 c = lerp(asph, yel, saturate(Mk.x * 0.85));
    c = lerp(c, wht, saturate(Mk.y * 0.75));
    return c;
    """
    L.connect_material_property(wire(m, STREET_BASE, {"TexB": ts_base, "Pud": puddle, "Mk": marks}, -260, -160), "", MP.MP_BASE_COLOR)

    STREET_ROUGH = r"""
    // Tire-track sheen along driving lanes (X ~ +-250, +-720)
    float ax = abs(WP.x);
    float track = exp(-pow((ax - 250.0) / 140.0, 2.0)) + exp(-pow((ax - 720.0) / 140.0, 2.0));
    float dampR = clamp(ARM.g * 0.55 - track * 0.10, 0.16, 0.48);
    float paintR = lerp(dampR, 0.24, saturate(Mk.x + Mk.y) * 0.5);
    return lerp(paintR, 0.018, Pud);
    """
    srough = wire(m, STREET_ROUGH, {"WP": wp, "ARM": ts_arm, "Pud": puddle, "Mk": marks}, -260, 40, unreal.CustomMaterialOutputType.CMOT_FLOAT1)
    L.connect_material_property(srough, "", MP.MP_ROUGHNESS)

    STREET_NRM = r"""
    if (N.z < 0.5) return N;
    // CC0 asphalt grain normal (flat in standing puddles)
    float3 baseN = normalize(float3(TexN.x * (1.0 - Pud * 0.92) * 0.65, TexN.y * (1.0 - Pud * 0.92) * 0.65, 1.0));
    float fade = saturate(1.0 - (length(WP - Cam) - 500.0) / 2600.0);
    if (fade <= 0.0) return baseN;
    float2 g = 0;
    for (int i = 0; i < 3; i++) {
      float2 p = WP.xy / (38.0 + i * 15.0) + i * float2(3.7, 8.1), c = floor(p);
      float3 h = frac(sin(float3(dot(c, float2(127.1, 311.7)), dot(c, float2(269.5, 183.3)), dot(c, float2(419.2, 371.9)))) * 43758.5453);
      float t = frac(Tm * (1.15 - i * 0.2) + h.x); float2 d = frac(p) - 0.32 - 0.36 * h.yz; float r = length(d);
      float x = (r - t * 0.3) * 42.0;
      g += d / max(r, 0.001) * sin(x) * exp(-x * x * 0.10) * (1.0 - t) * (1.0 - t);
    }
    float ripScale = Str * fade * lerp(0.25, 1.0, Pud);
    return normalize(float3(baseN.xy - g * ripScale, 1.0));
    """
    L.connect_material_property(wire(m, STREET_NRM, {"WP": wp, "N": wn, "Cam": wcam, "Tm": wtm, "Str": wstr, "Pud": puddle, "TexN": ts_nor}, -260, 260), "", MP.MP_NORMAL)
else:
    # Fallback if CC0 textures aren't imported yet
    L.connect_material_property(wire(m, "return lerp(float3(0.025, 0.026, 0.03), float3(0.4, 0.28, 0.06), Mk.x * 0.8);", {"Mk": marks}, -260, -160), "", MP.MP_BASE_COLOR)
    L.connect_material_property(wire(m, "return lerp(0.32, 0.018, Pud);", {"Pud": puddle}, -260, 40, unreal.CustomMaterialOutputType.CMOT_FLOAT1), "", MP.MP_ROUGHNESS)

L.recompile_material(m)

# ---------------------------------------------------------------------------
# M_Rain: additive unlit streaks; world-space wrapped box around camera.
# Tuned for crisp native-res rendering (sharper streak core, smooth near-lens fade).
# ---------------------------------------------------------------------------
m = fresh("M_Rain")
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE)
for k, v in (("translucency_pass", unreal.MaterialTranslucencyPass.MTP_AFTER_MOTION_BLUR), ("enable_responsive_aa", True),
             ("max_world_position_offset_displacement", 5200.0)):
    try: m.set_editor_property(k, v)
    except Exception as e: unreal.log_warning(f"M_Rain {k}: {e}")
m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
m.set_editor_property("used_with_instanced_static_meshes", True)
t = ex(m, unreal.MaterialExpressionTime, -900, 0)
rnd = ex(m, unreal.MaterialExpressionPerInstanceRandom, -900, 100)
sp = sparam(m, "Speed", 1600.0, -900, 200)
hh = sparam(m, "BoxHeight", 4000.0, -900, 300)
bx = sparam(m, "BoxWidth", 3000.0, -900, 400)
cam = ex(m, unreal.MaterialExpressionCameraPositionWS, -900, 500)
pos = ex(m, unreal.MaterialExpressionWorldPosition, -900, 600)
pos.set_editor_property("world_position_shader_offset", unreal.WorldPositionIncludedOffsets.WPT_EXCLUDE_ALL_SHADER_OFFSETS)
wpo = wire(m, r"""
float3 h = frac(R * float3(917.13, 1571.71, 367.57));
float v = S * (0.75 + 0.5 * h.z);
float fall = frac((T * v + Cam.z) / H + frac(R * 53.3)) * H;
float3 l = WP - Cam - float3(0, 0, 2000);
float2 lean = float2(0.10, 0.04) + float2(0.05, 0.03) * sin(T * 0.55);
float2 c = frac(h.xy + (float2(0.10, 0.04) * v * T - float2(0.05, 0.03) * v / 0.55 * cos(T * 0.55) - Cam.xy) / W) * W - 0.5 * W;
float len = 0.45 + 0.75 * h.z;
return float3(c - lean * l.z * len, l.z * (len - 1.0) - fall);
""", {"T": t, "R": rnd, "S": sp, "H": hh, "W": bx, "Cam": cam, "WP": pos}, -500, 0)
L.connect_material_property(wpo, "", MP.MP_WORLD_POSITION_OFFSET)
uv = ex(m, unreal.MaterialExpressionTextureCoordinate, -900, 700)
zd = ex(m, unreal.MaterialExpressionPixelDepth, -900, 800)
rain_c = wire(m, r"""
float2 p = UV * 2.0 - 1.0;
float core = exp(-p.x * p.x * 7.0) * saturate(1.0 - p.x * p.x);
float ends = 1.0 - p.y * p.y; ends = ends * ends;
return Col * core * ends * 1.4 * saturate((Z - 140.0) / 380.0) * exp(-Z / 3600.0);
""", {"UV": uv, "Col": vparam(m, "Color", (0.35, 0.42, 0.58, 1.0), -900, 900), "Z": zd}, -500, 300)
L.connect_material_property(rain_c, "", MP.MP_EMISSIVE_COLOR)
L.recompile_material(m)

# ---------------------------------------------------------------------------
# PP_CRT: optional retro post-process (off by default in v0.5.0; enabled with -pixel=2|4|8).
# ---------------------------------------------------------------------------
m = fresh("PP_CRT")
m.set_editor_property("material_domain", unreal.MaterialDomain.MD_POST_PROCESS)
m.set_editor_property("blendable_location", unreal.BlendableLocation.BL_SCENE_COLOR_AFTER_TONEMAPPING)
sp = ex(m, unreal.MaterialExpressionScreenPosition, -1200, 0)
vs = ex(m, unreal.MaterialExpressionViewSize, -1200, 150)
px = sparam(m, "PixelSize", 4.0, -1200, 250)
q = custom(m, "float p = max(P, 1.0); float2 cell = floor(UV * VS / p); return (cell + 0.5) * p / VS;", ["UV","VS","P"], -900, 0, unreal.CustomMaterialOutputType.CMOT_FLOAT2)
L.connect_material_expressions(sp, "ViewportUV", q, "UV"); L.connect_material_expressions(vs, "", q, "VS"); L.connect_material_expressions(px, "", q, "P")
st = ex(m, unreal.MaterialExpressionSceneTexture, -600, 0)
st.set_editor_property("scene_texture_id", unreal.SceneTextureId.PPI_POST_PROCESS_INPUT0)
st.set_editor_property("filtered", False)
L.connect_material_expressions(q, "", st, "UVs")
s_ = sparam(m, "Scanline", 0.25, -600, 200)
lv = sparam(m, "Levels", 12.0, -600, 300)
tint = vparam(m, "Tint", (1.0, 0.95, 0.9, 1.0), -600, 400)
code = r"""
float p = max(P, 1.0);
float2 pix = floor(Parameters.SvPosition.xy / p);
float3 c = Scene.rgb * Tint;
if (Levels > 1.0) {
  int2 b = int2(pix) & 3;
  const float bayer[16] = {0,8,2,10,12,4,14,6,3,11,1,9,15,7,13,5};
  float d = (bayer[b.y*4+b.x] + 0.5) / 16.0 - 0.5;
  c = floor(saturate(c) * (Levels - 1.0) + 0.5 + d) / (Levels - 1.0);
}
float row = frac(Parameters.SvPosition.y / p);
float l = 1.0 - Strength * smoothstep(0.55, 1.0, row);
return c * l;
"""
c = wire(m, code, {"Scene": (st, "Color"), "Strength": s_, "Tint": tint, "Levels": lv, "P": px}, -300, 0)
L.connect_material_property(c, "", MP.MP_EMISSIVE_COLOR)
L.recompile_material(m)

unreal.EditorAssetLibrary.save_directory(DIR)
unreal.log("OMABENCH_MATERIALS_OK")
