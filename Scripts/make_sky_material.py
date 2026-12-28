# M_NightSky: procedural sky dome for every test (one unlit pass, no textures, no volumetrics).
# Supports deep noir overcast (T1/T3) and storm-break twilight horizon (T2) via TwilightAmt / BreakAz.
import unreal
L = unreal.MaterialEditingLibrary; EAL = unreal.EditorAssetLibrary
AT = unreal.AssetToolsHelpers.get_asset_tools(); MP = unreal.MaterialProperty
DIR, NAME = "/Game/OmaBench/Materials", "M_NightSky"
if EAL.does_asset_exist(f"{DIR}/{NAME}"): EAL.delete_asset(f"{DIR}/{NAME}")
m = AT.create_asset(NAME, DIR, unreal.Material, unreal.MaterialFactoryNew())
m.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_UNLIT)
m.set_editor_property("two_sided", True); m.set_editor_property("is_sky", True)
def ex(cls, x, y): return L.create_material_expression(m, cls, x, y)
def sp(n, d, y):
    e = ex(unreal.MaterialExpressionScalarParameter, -900, y); e.set_editor_property("parameter_name", n); e.set_editor_property("default_value", d); return e
def vp(n, c, y):
    e = ex(unreal.MaterialExpressionVectorParameter, -900, y); e.set_editor_property("parameter_name", n); e.set_editor_property("default_value", unreal.LinearColor(*c, 1)); return e
CODE = r"""
float3 d = normalize(-CamVec);
float h = d.z;
float az = atan2(d.y, d.x);

// Horizon glow: warm sodium city light, drifting to magenta / cyan neon by azimuth
float m1 = 0.5 + 0.5 * sin(az * 2.0 + 0.7), m2 = 0.5 + 0.5 * sin(az * 3.0 - 1.9);
float3 glow = lerp(Warm, lerp(Mag, Cya, m2), 0.55 * m1);
float hz = exp(-max(h, 0.0) * 5.0);

// Storm-break twilight (T2): steel-blue upper break + faint amber dusk band near BreakAz (south arcology)
float db = az - BrkAz; db -= 6.2831853 * round(db / 6.2831853);
float brkDir = 0.35 + 0.65 * exp(-db * db * 1.4);
float3 twSky = TwCol * exp(-max(h, 0.0) * 2.2) * (0.55 + 0.45 * brkDir) + float3(0.45, 0.22, 0.12) * exp(-max(h, 0.0) * 11.0) * brkDir * 0.75;
float3 sky = Zen + glow * hz * Glow + twSky * TwAmt;

// Cloud deck: projected onto a plane, fbm value noise, scrolled by wind
float2 uv = d.xy / (max(h, 0.0) + 0.06) * Scale + Tm * Wind;
float n = 0.0, a = 0.5, nrm = 0.0;
for (int i = 0; i < (int)Oct; i++) {
  float2 ip = floor(uv), fp = frac(uv); fp = fp * fp * (3.0 - 2.0 * fp);
  float2 o = float2(1.0, 0.0);
  float h00 = frac(sin(dot(ip,          float2(127.1, 311.7))) * 43758.5453);
  float h10 = frac(sin(dot(ip + o.xy,   float2(127.1, 311.7))) * 43758.5453);
  float h01 = frac(sin(dot(ip + o.yx,   float2(127.1, 311.7))) * 43758.5453);
  float h11 = frac(sin(dot(ip + 1.0,    float2(127.1, 311.7))) * 43758.5453);
  n += a * lerp(lerp(h00, h10, fp.x), lerp(h01, h11, fp.x), fp.y); nrm += a;
  uv = mul(float2x2(1.6, 1.2, -1.2, 1.6), uv); a *= 0.5;
}
n /= max(nrm, 0.001);
// Part clouds slightly in the storm-break direction during twilight so the arcology silhouettes dramatically
float effCover = Cover + TwAmt * brkDir * 0.12 * saturate(1.0 - h * 3.0);
float c = smoothstep(effCover, effCover + 0.30, n) * saturate(h * 10.0);

// Cloud bellies: dark silhouette tops with underlit city glow & silver-blue twilight rim along thin edges
float under = 0.35 + 0.65 * hz;
float rim = (1.0 - c) * c * 4.0 * TwAmt * brkDir;
float3 cloud = Zen * 1.2 + glow * Glow * (0.22 + 0.78 * n) * under * CloudLit + TwCol * (0.28 * TwAmt + 0.85 * rim);
sky = lerp(sky, cloud, c);

// Distant lightning: cloud flicker around strike azimuth + jagged bolt
float da = az - BAz; da -= 6.2831853 * round(da / 6.2831853);
float flick = Flash * exp(-da * da * 5.0);
sky += float3(0.55, 0.62, 0.92) * flick * (0.04 + 0.5 * c * n) * (0.3 + 0.7 * hz);
float bt = h * 45.0 + BSeed, j0 = frac(sin(floor(bt) * 12.9898 + BSeed) * 43758.5), j1 = frac(sin((floor(bt) + 1.0) * 12.9898 + BSeed) * 43758.5);
float jag = (lerp(j0, j1, frac(bt)) - 0.5) * 0.022 + (frac(sin(floor(h * 160.0 + BSeed) * 78.233) * 43758.5) - 0.5) * 0.004;
float bolt = Bolt * (1.0 - smoothstep(0.0008, 0.0035, abs(da - jag))) * step(0.0, h) * (1.0 - smoothstep(0.08, 0.11, h));
sky += float3(0.75, 0.82, 1.0) * bolt * 0.9;

// Below the horizon: smooth atmospheric fade with no hard sea-line cutoff
float below = smoothstep(-0.10, 0.03, h);
float3 hazeCol = Zen + glow * Glow * 0.65 + twSky * TwAmt * 0.22;
sky = lerp(hazeCol * saturate(1.0 + h * 2.5), sky, below);
return sky * Intensity;
"""
cu = ex(unreal.MaterialExpressionCustom, -400, 0)
cu.set_editor_property("code", CODE); cu.set_editor_property("output_type", unreal.CustomMaterialOutputType.CMOT_FLOAT3)
names = ["CamVec", "Tm", "Zen", "Warm", "Mag", "Cya", "Glow", "Scale", "Wind", "Oct", "Cover", "CloudLit", "Intensity", "Flash", "Bolt", "BAz", "BSeed", "TwCol", "TwAmt", "BrkAz"]
ins = []
for n in names:
    ci = unreal.CustomInput(); ci.set_editor_property("input_name", n); ins.append(ci)
cu.set_editor_property("inputs", ins)
cv = ex(unreal.MaterialExpressionCameraVectorWS, -900, -400)
tm = ex(unreal.MaterialExpressionTime, -900, -200)
srcs = {"CamVec": cv, "Tm": tm,
        "Zen": vp("Zenith", (0.005, 0.006, 0.012), 0), "Warm": vp("GlowWarm", (1.0, 0.44, 0.18), 100),
        "Mag": vp("GlowMagenta", (0.85, 0.16, 0.58), 200), "Cya": vp("GlowCyan", (0.14, 0.62, 0.92), 300),
        "Glow": sp("Glow", 0.055, 400), "Scale": sp("CloudScale", 0.9, 500), "Wind": vp("Wind", (0.012, 0.004, 0), 600),
        "Oct": sp("Octaves", 4.0, 700), "Cover": sp("CloudCover", 0.38, 800), "CloudLit": sp("CloudLit", 1.5, 900),
        "Intensity": sp("Intensity", 1.0, 1000), "Flash": sp("Flash", 0.0, 1100), "Bolt": sp("Bolt", 0.0, 1200),
        "BAz": sp("BoltAz", 0.0, 1300), "BSeed": sp("BoltSeed", 0.0, 1400),
        "TwCol": vp("TwilightColor", (0.12, 0.22, 0.38), 1500), "TwAmt": sp("TwilightAmt", 0.0, 1600),
        "BrkAz": sp("BreakAz", -1.5708, 1700)}
for n in names: L.connect_material_expressions(srcs[n], "", cu, n)
L.connect_material_property(cu, "", MP.MP_EMISSIVE_COLOR)
L.recompile_material(m); EAL.save_loaded_asset(m)
unreal.log("OMABENCH_SKY_DONE")
