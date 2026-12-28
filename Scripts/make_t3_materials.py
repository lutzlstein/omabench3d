# T3 "Downpour" particle materials (Niagara sprites/meshes). Run via UnrealEditor-Cmd -run=pythonscript.
import re
import unreal
L = unreal.MaterialEditingLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools()
DIR = "/Game/OmaBench/Materials"
MP = unreal.MaterialProperty

def fresh(name):
    p = f"{DIR}/{name}"
    if unreal.EditorAssetLibrary.does_asset_exist(p): unreal.EditorAssetLibrary.delete_asset(p)
    return AT.create_asset(name, DIR, unreal.Material, unreal.MaterialFactoryNew())
def ex(m, cls, x, y): return L.create_material_expression(m, cls, x, y)
def custom(m, code, inputs, x, y, out=unreal.CustomMaterialOutputType.CMOT_FLOAT1):
    e = ex(m, unreal.MaterialExpressionCustom, x, y); e.set_editor_property("code", code); e.set_editor_property("output_type", out)
    ins = []
    for n in inputs:
        ci = unreal.CustomInput(); ci.set_editor_property("input_name", n); ins.append(ci)
    e.set_editor_property("inputs", ins); return e
def base(name, blend, unlit=True):
    m = fresh(name)
    m.set_editor_property("blend_mode", blend)
    if unlit: m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
    for f in ("used_with_niagara_sprites", "used_with_niagara_mesh_particles", "used_with_niagara_ribbons"): m.set_editor_property(f, True)
    return m

def scalar(m, code, srcs, x, y, out=unreal.CustomMaterialOutputType.CMOT_FLOAT1):
    """Custom node with its inputs connected: srcs = {name: expression or (expression, pin)}."""
    c = custom(m, code, list(srcs), x, y, out)
    for n, s in srcs.items():
        e, pin = s if isinstance(s, tuple) else (s, "")
        L.connect_material_expressions(e, pin, c, n)
    return c
def particle_inputs(m):
    return (ex(m, unreal.MaterialExpressionParticleColor, -1100, 0), ex(m, unreal.MaterialExpressionTextureCoordinate, -1100, 200), ex(m, unreal.MaterialExpressionParticleRandom, -1100, 300),
            ex(m, unreal.MaterialExpressionParticleRelativeTime, -1100, 400), ex(m, unreal.MaterialExpressionPixelDepth, -1100, 500))

# Rain streak: thin core, tapered ends, uneven brightness along its length. Fades out near the lens (a streak 30 cm away is a
# solid column across the frame).
RAIN = r"""
float2 p = UV * 2.0 - 1.0;
float core = exp(-p.x * p.x * 5.0) * saturate(1.0 - p.x * p.x);
float ends = 1.0 - p.y * p.y; ends = ends * ends;
float bead = 0.84 + 0.16 * sin(p.y * 5.0 + R * 40.0) * sin(p.y * 13.0 + R * 91.0);
return core * ends * bead * A * saturate((Z - 50.0) / 170.0);
"""
# Drop impact, side view: seven jets on an opening ring, each with a bead at its tip.
SPLASH = r"""
float2 p = float2(UV.x * 2.0 - 1.0, 1.0 - UV.y);
float rad = 0.16 + 0.62 * sqrt(T), up = 0.62 * sin(3.14159 * saturate(T * 0.88 + 0.12)), s = 0.0;
for (int i = 0; i < 7; i++) {
  float a = 0.8976 * i + R * 6.283, h = frac(sin(i * 12.99 + R * 78.2) * 437.5);
  float2 b = float2(cos(a) * rad * 0.62, 0.13 + sin(a) * rad * 0.13), e = float2(cos(a) * rad, b.y + up * (0.45 + 0.55 * h));
  float2 d = e - b; float k = saturate(dot(p - b, d) / max(dot(d, d), 0.0001));
  float2 q = p - b - d * k, t = p - e;
  s += exp(-dot(q, q) * 900.0) * (0.35 + 0.4 * k) + exp(-dot(t, t) * 700.0) * 0.8;
}
float2 g = float2(p.x, (p.y - 0.13) * 4.5); float ring = (length(g) - rad * 0.8) * 9.0;
s += exp(-ring * ring) * 0.35 * (1.0 - T);
return saturate(s) * (1.0 - T * T) * A * saturate((Z - 60.0) / 150.0);
"""
# Water and sparks move several pixels a frame and write no velocity, so TSR rejects them as history mismatch and they
# vanish. Draw them after TSR and motion blur, as M_Rain already does. Water is lit from the translucency
# volume (per vertex): it picks up the colour of the signs and lamps around it and stays dark elsewhere.
def after_tsr(m):
    for k, v in (("translucency_pass", unreal.MaterialTranslucencyPass.MTP_AFTER_MOTION_BLUR), ("enable_responsive_aa", True)):
        try: m.set_editor_property(k, v)
        except Exception as e: unreal.log_warning(f"{m.get_name()} {k}: {e}")
def water(name, code, ambient):
    m = base(name, unreal.BlendMode.BLEND_ADDITIVE, unlit=False); after_tsr(m)
    m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_PER_VERTEX_NON_DIRECTIONAL)
    pc, uv, rnd, age, z = particle_inputs(m)
    src = {"UV": uv, "R": rnd, "A": (pc, "A"), "Z": z}
    if "T" in re.findall(r"\bT\b", code): src["T"] = age
    op = scalar(m, code, src, -500, 250)
    # BLEND_ADDITIVE ignores MP_OPACITY in UE, so attenuate BaseColor & EmissiveColor by Op and zero Specular.
    L.connect_material_property(scalar(m, "return C.rgb * Op;", {"C": pc, "Op": op}, -250, 150, unreal.CustomMaterialOutputType.CMOT_FLOAT3), "", MP.MP_BASE_COLOR)
    L.connect_material_property(scalar(m, f"return C.rgb * ({ambient} * Op);", {"C": pc, "Op": op}, -250, 0, unreal.CustomMaterialOutputType.CMOT_FLOAT3), "", MP.MP_EMISSIVE_COLOR)
    L.connect_material_property(scalar(m, "return 0.0;", {}, -500, 500), "", MP.MP_SPECULAR)
    L.connect_material_property(scalar(m, "return 0.2;", {}, -500, 600), "", MP.MP_ROUGHNESS)
    L.recompile_material(m)
water("M_FxRain", RAIN, 0.08)
water("M_FxSplash", SPLASH, 0.08)

# Spark: white-hot core in an orange sheath, cooling to dull red with age, with an ember flicker in its last third.
SPARK = r"""
float2 p = UV * 2.0 - 1.0; float r = saturate(1.0 - dot(p, p)), core = r * r * r * r;
float heat = saturate(1.0 - T * 1.05), fl = lerp(1.0, 0.45 + 0.55 * step(0.4, frac(T * 23.0 + R * 7.0)), step(0.66, T));
float3 hot = lerp(float3(1.0, 0.10, 0.015), float3(1.0, 0.62, 0.26), heat * heat);
return (hot * r * r + float3(1.0, 0.92, 0.75) * core * heat) * C.r * A * (0.12 + 0.88 * heat * heat) * fl;
"""
m = base("M_FxSpark", unreal.BlendMode.BLEND_ADDITIVE); after_tsr(m)
pc, uv, rnd, age, z = particle_inputs(m)
L.connect_material_property(scalar(m, SPARK, {"UV": uv, "R": rnd, "T": age, "C": pc, "A": (pc, "A")}, -500, 0, unreal.CustomMaterialOutputType.CMOT_FLOAT3), "", MP.MP_EMISSIVE_COLOR)
L.recompile_material(m)

# Steam/fog puff: lit per vertex; 2D domain-warped fbm in the sprite's own space (moves with the puff). The noise eats into the
# puff from the edge as it ages, so it tears into wisps; the old smooth discs piled up into white domes.
# Fades against geometry (DepthFade) and near the lens.
WISP = r"""
float2 p = UV * 2.0 - 1.0; float e = saturate(1.0 - dot(p, p));
if (e <= 0.0) return 0.0;
float2 q = UV * 2.3 + R * float2(37.2, 91.7) + float2(0.15, 0.5) * T; float n = 0.0, a = 0.55;
for (int i = 0; i < 4; i++) {
  float2 c = floor(q), f = frac(q); f = f * f * (3.0 - 2.0 * f);
  float4 h = frac(sin(float4(dot(c, float2(127.1, 311.7)), dot(c + float2(1, 0), float2(127.1, 311.7)), dot(c + float2(0, 1), float2(127.1, 311.7)), dot(c + float2(1, 1), float2(127.1, 311.7)))) * 43758.5453);
  float v = lerp(lerp(h.x, h.y, f.x), lerp(h.z, h.w, f.x), f.y);
  if (i == 0) q += (v - 0.5) * float2(1.9, 1.3); else { n += a * v; a *= 0.5; }
  q = float2(q.x * 1.62 + q.y * 1.18, q.y * 1.62 - q.x * 1.18);
}
n /= 0.9625;
float body = e * e * (3.0 - 2.0 * e), d = saturate(body * 1.1 - (1.0 - n) * (0.9 + 0.7 * T));
return saturate(d * (0.6 + 1.6 * n * n) * 2.6 * A) * F * saturate((Z - 160.0) / 420.0);
"""
m = base("M_FxSmoke", unreal.BlendMode.BLEND_TRANSLUCENT, unlit=False)
m.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_PER_VERTEX_NON_DIRECTIONAL)
pc, uv, rnd, age, z = particle_inputs(m)
df = ex(m, unreal.MaterialExpressionDepthFade, -800, 650); df.set_editor_property("fade_distance_default", 160.0)
L.connect_material_property(scalar(m, WISP, {"UV": uv, "R": rnd, "T": age, "A": (pc, "A"), "F": df, "Z": z}, -500, 250), "", MP.MP_OPACITY)
L.connect_material_property(pc, "", MP.MP_BASE_COLOR)
L.connect_material_property(scalar(m, "return 0.95;", {}, -500, 600), "", MP.MP_ROUGHNESS)
L.recompile_material(m)

# Fog banks: a volume-domain material on a camera-following box, injected into the volumetric fog grid. Rolling noise that
# thins with height and drifts with the wind, so the haze has banks and gaps to light up.
FOG = r"""
float3 q = float3(WP.xy - float2(95.0, 40.0) * Tm, WP.z * 1.8 - Tm * 14.0) / Size; float n = 0.0, a = 0.6;
for (int i = 0; i < 3; i++) {
  float3 c = floor(q), f = frac(q); f = f * f * (3.0 - 2.0 * f); float4 k = float4(0, 157.0, 113.0, 270.0) + dot(c, float3(1.0, 157.0, 113.0));
  float4 g = lerp(frac(sin(k) * 43758.5453), frac(sin(k + 1.0) * 43758.5453), f.x);
  n += a * lerp(lerp(g.x, g.y, f.y), lerp(g.z, g.w, f.y), f.z); a *= 0.5; q = q * 2.03 + 17.3;
}
return smoothstep(0.38, 0.78, n / 1.05) * exp(-max(WP.z - Base, 0.0) / Height) * Density;
"""
m = fresh("M_FogBank")
m.set_editor_property("blend_mode", unreal.BlendMode.BLEND_ADDITIVE); m.set_editor_property("material_domain", unreal.MaterialDomain.MD_VOLUME)
def sparam(name, val, y):
    e = ex(m, unreal.MaterialExpressionScalarParameter, -900, y); e.set_editor_property("parameter_name", name); e.set_editor_property("default_value", val); return e
den = scalar(m, FOG, {"WP": ex(m, unreal.MaterialExpressionWorldPosition, -900, 0), "Tm": ex(m, unreal.MaterialExpressionTime, -900, 100), "Size": sparam("Size", 900.0, 200),
                      "Height": sparam("Height", 320.0, 300), "Base": sparam("Base", 0.0, 400), "Density": sparam("Density", 0.025, 500)}, -500, 0)
alb = ex(m, unreal.MaterialExpressionConstant3Vector, -500, 300); alb.set_editor_property("constant", unreal.LinearColor(0.86, 0.84, 0.92, 1))
L.connect_material_property(alb, "", MP.MP_BASE_COLOR)
L.connect_material_property(den, "", MP.MP_SUBSURFACE_COLOR)   # Extinction pin of the volume domain (1/m; UnitScale=1/100 in VolumetricFogVoxelization.usf)
L.recompile_material(m)

for n in ("M_FxRain", "M_FxSplash", "M_FxSpark", "M_FxSmoke", "M_FogBank"): unreal.EditorAssetLibrary.save_asset(f"{DIR}/{n}")
unreal.log("OMABENCH_T3_MATERIALS_DONE")
