// Builds the T3 "Downpour" Niagara systems entirely from code via Niagara's external-edit API
// (UE 5.8, experimental). Every system: GPU compute sim, fixed seed + determinism, fixed tick delta,
// fixed bounds. Run: UnrealEditor-Cmd omabench.uproject -run=OmaFx  (art/build.sh does this).
#include "OmaFxCommandlet.h"
#include "NiagaraExternalSystemEditorUtilities.h"
#include "NiagaraSystem.h"
#include "NiagaraEmitter.h"
#include "NiagaraScript.h"
#include "NiagaraTypes.h"
#include "NiagaraSpriteRendererProperties.h"
#include "NiagaraMeshRendererProperties.h"
#include "EditorAssetLibrary.h"
#include "JsonObjectConverter.h"
#include "Dom/JsonObject.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Misc/FileHelper.h"
#include "ViewModels/NiagaraSystemViewModel.h"

DEFINE_LOG_CATEGORY_STATIC(LogOmaFx, Log, All);
using U = UNiagaraExternalEditUtilities;

namespace
{
const TCHAR* ModPath(const FString& Short)
{
	static TMap<FString, FString> M = {
		{TEXT("SpawnRate"), TEXT("/Niagara/Modules/Emitter/SpawnRate.SpawnRate")},
		{TEXT("SpawnBurst"), TEXT("/Niagara/Modules/Emitter/SpawnBurst_Instantaneous.SpawnBurst_Instantaneous")},
		{TEXT("Shape"), TEXT("/Niagara/Modules/Spawn/Location/V2/ShapeLocation.ShapeLocation")},
		{TEXT("AddVelocity"), TEXT("/Niagara/Modules/Spawn/Velocity/AddVelocity.AddVelocity")},
		{TEXT("Cone"), TEXT("/Niagara/Modules/Spawn/Velocity/AddVelocityInCone.AddVelocityInCone")},
		{TEXT("Gravity"), TEXT("/Niagara/Modules/Update/Forces/GravityForce.GravityForce")},
		{TEXT("Drag"), TEXT("/Niagara/Modules/Update/Forces/Drag.Drag")},
		{TEXT("Curl"), TEXT("/Niagara/Modules/Update/Forces/V2/CurlNoiseForce.CurlNoiseForce")},
		{TEXT("Solve"), TEXT("/Niagara/Modules/Solvers/SolveForcesAndVelocity.SolveForcesAndVelocity")},
		{TEXT("Collision"), TEXT("/Niagara/Modules/Collision/Collision.Collision")},
		{TEXT("ScaleColor"), TEXT("/Niagara/Modules/Update/Color/ScaleColor.ScaleColor")},
		{TEXT("ScaleSize"), TEXT("/Niagara/Modules/Update/Size/ScaleSpriteSize.ScaleSpriteSize")},
	};
	return *M.FindChecked(Short);
}

struct FSysBuilder
{
	UNiagaraSystem* Sys = nullptr;
	FNiagaraExternalEditContext* C = nullptr;
	TOptional<FNiagaraExternalEditContext> Own;
	void Refresh() { Flush(TEXT("pre-refresh")); Own.Reset(); Own.Emplace(Sys); C = &Own.GetValue(); }
	FName E;
	int32 Errors = 0;
	FString Log;

	void Flush(const FString& What)
	{
		for (const FText& T : C->Errors) { UE_LOG(LogOmaFx, Warning, TEXT("[%s] %s: %s"), *Sys->GetName(), *What, *T.ToString()); ++Errors; }
		C->Errors.Reset();
	}
	static FName ScriptOf(const TCHAR* S)
	{
		const FString X(S);
		if (X == TEXT("EU")) return TEXT("EmitterUpdateScript");
		if (X == TEXT("PS")) return TEXT("ParticleSpawnScript");
		return TEXT("ParticleUpdateScript");
	}
	FName Add(const TCHAR* Script, const TCHAR* Mod)
	{
		UNiagaraScript* S = LoadObject<UNiagaraScript>(nullptr, ModPath(Mod));
		FNiagaraExt_ModuleTopology T;
		U::AddModule(FNiagaraExt_StackItemReference(Sys, E, ScriptOf(Script)), S, T, *C);
		Flush(FString::Printf(TEXT("add %s"), Mod));
		FString Names; for (const FNiagaraExt_StackInputTopology& I : T.Inputs) Names += I.Name.ToString() + (I.bIsStaticSwitch ? TEXT("(s)") : TEXT("")) + TEXT("; ");
		Log += FString::Printf(TEXT("%s/%s -> %s: %s\n"), Script, Mod, *T.ModuleName.ToString(), *Names);
		return T.ModuleName;
	}
	// Value spec: "=hlsl", enum display/name fragment, bool, number, or comma list (vec2/3/color).
	void Set(const TCHAR* Script, FName Mod, const TCHAR* Input, const FString& V)
	{
		FNiagaraExt_StackItemReference R(Sys, E, ScriptOf(Script), Mod); R.InputNameStack = { FName(Input) };
		FNiagaraExt_StackInputSchema Sc; U::GetStackInputSchema(R, Sc, *C);
		if (C->HasErrors()) { Flush(FString::Printf(TEXT("schema %s.%s"), *Mod.ToString(), Input)); return; }
		const FNiagaraTypeDefinition& Ty = Sc.Type;
		FNiagaraExt_StackInputValue Val;
		TArray<FString> P; V.ParseIntoArray(P, TEXT(","));
		auto F = [&](int32 i) { return P.IsValidIndex(i) ? FCString::Atof(*P[i]) : 0.f; };
		if (V.StartsWith(TEXT("@")))
		{
			Val.InitializeAs<FNiagaraExt_StackInputData_Linked>(); auto& L = Val.GetMutable<FNiagaraExt_StackInputData_Linked>().LinkedVariable; L.Name = FName(V.Mid(1)); L.Type = Ty;
		}
		else if (V.StartsWith(TEXT("=")))
		{
			Val.InitializeAs<FNiagaraExt_StackInputData_HlslExpression>(); Val.GetMutable<FNiagaraExt_StackInputData_HlslExpression>().HlslExpression = V.Mid(1);
		}
		else if (Ty.IsEnum())
		{
			UEnum* En = Ty.GetEnum(); int64 Found = INDEX_NONE;
			for (int32 i = 0; i < En->NumEnums() - 1 && Found == INDEX_NONE; ++i)
				if (En->GetDisplayNameTextByIndex(i).ToString().Equals(V, ESearchCase::IgnoreCase) || En->GetNameStringByIndex(i).Equals(V, ESearchCase::IgnoreCase)) Found = i;
			for (int32 i = 0; i < En->NumEnums() - 1 && Found == INDEX_NONE; ++i)
				if (En->GetDisplayNameTextByIndex(i).ToString().Contains(V)) Found = i;
			if (Found == INDEX_NONE)
			{
				FString All; for (int32 i = 0; i < En->NumEnums() - 1; ++i) All += En->GetDisplayNameTextByIndex(i).ToString() + TEXT("|");
				UE_LOG(LogOmaFx, Warning, TEXT("[%s] enum %s.%s: '%s' not in %s"), *Sys->GetName(), *Mod.ToString(), Input, *V, *All); ++Errors; return;
			}
			{ FString All; for (int32 i = 0; i < En->NumEnums() - 1; ++i) All += En->GetDisplayNameTextByIndex(i).ToString() + TEXT("|"); Log += FString::Printf(TEXT("  enum %s.%s = %s of [%s]\n"), *Mod.ToString(), Input, *En->GetDisplayNameTextByIndex(Found).ToString(), *All); }
			Val.InitializeAs<FNiagaraExt_StackInputData_Enum>(); auto& D = Val.GetMutable<FNiagaraExt_StackInputData_Enum>(); D.Enum = En; D.EnumName = FName(*En->GetNameByIndex(Found).ToString());
		}
		else if (Ty == FNiagaraTypeDefinition::GetBoolDef()) { FNiagaraBool B; B.SetValue(V.ToBool()); Val.InitializeAs<FNiagaraBool>(B); }
		else if (Ty == FNiagaraTypeDefinition::GetFloatDef()) { FNiagaraFloat X; X.Value = F(0); Val.InitializeAs<FNiagaraFloat>(X); }
		else if (Ty == FNiagaraTypeDefinition::GetIntDef()) { FNiagaraInt32 X; X.Value = FCString::Atoi(*V); Val.InitializeAs<FNiagaraInt32>(X); }
		else if (Ty == FNiagaraTypeDefinition::GetVec2Def()) { FVector2f X(F(0), F(1)); Val.InitializeAs(Ty.GetScriptStruct(), (const uint8*)&X); }
		else if (Ty == FNiagaraTypeDefinition::GetVec3Def()) { FVector3f X(F(0), F(1), F(2)); Val.InitializeAs(Ty.GetScriptStruct(), (const uint8*)&X); }
		else if (Ty == FNiagaraTypeDefinition::GetPositionDef()) { FNiagaraPosition X(FVector3f(F(0), F(1), F(2))); Val.InitializeAs<FNiagaraPosition>(X); }
		else if (Ty == FNiagaraTypeDefinition::GetColorDef()) Val.InitializeAs<FLinearColor>(FLinearColor(F(0), F(1), F(2), P.Num() > 3 ? F(3) : 1.f));
		else { UE_LOG(LogOmaFx, Warning, TEXT("[%s] %s.%s: unsupported type %s"), *Sys->GetName(), *Mod.ToString(), Input, *Ty.GetName()); ++Errors; return; }
		U::SetStackInputData(R, Val, *C);
		if (!V.StartsWith(TEXT("=")) && (Ty.IsEnum() || Ty == FNiagaraTypeDefinition::GetBoolDef())) Refresh();
		Flush(FString::Printf(TEXT("set %s.%s=%s"), *Mod.ToString(), Input, *V));
	}
	// Merge a JSON object fragment into a property blob.
	static FString Merge(const FString& Blob, const FString& Frag)
	{
		TSharedPtr<FJsonObject> A, B;
		FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Blob), A); FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Frag), B);
		if (!A.IsValid()) A = MakeShared<FJsonObject>();
		if (B.IsValid()) for (const auto& KV : B->Values) A->SetField(KV.Key, KV.Value);
		FString O; FJsonSerializer::Serialize(A.ToSharedRef(), TJsonWriterFactory<>::Create(&O)); return O;
	}
	void Emitter(const FString& Frag)
	{
		FNiagaraExt_StackItemReference R(Sys, E); FNiagaraExt_EmitterData D; U::GetEmitterData(R, D, *C);
		D.PropertyValues = Merge(D.PropertyValues, Frag); U::SetEmitterData(R, D, *C); Flush(TEXT("emitter data"));
	}
	// Further calls go to a new emitter of the same system (layered effects). Seeds differ per emitter.
	void Next(UNiagaraEmitter* Tpl, const TCHAR* Name, int32 Seed)
	{
		FNiagaraExt_EmitterTopology Topo; U::AddEmitter(Tpl, FName(Name), Topo, *C); E = FName(Name); Flush(FString::Printf(TEXT("add emitter %s"), Name));
		Emitter(FString::Printf(TEXT("{\"RandomSeed\":%d}"), Seed)); Log += FString::Printf(TEXT("-- %s\n"), Name);
	}
	void Renderer(TSubclassOf<UNiagaraRendererProperties> Cls, const FString& Frag)
	{
		FNiagaraExt_StackItemReference R0(Sys, E); R0.RendererIndex = 0;
		FNiagaraExt_RendererData D0; U::GetRendererData(R0, D0, *C);
		if (!C->HasErrors()) { U::RemoveRenderer(R0, *C); Flush(TEXT("remove default renderer")); } else C->Errors.Reset();
		FNiagaraExt_RendererRef RR; U::AddRenderer(FNiagaraExt_StackItemReference(Sys, E), Cls, RR, *C); Flush(TEXT("add renderer"));
		FNiagaraExt_StackItemReference R(Sys, E); R.RendererIndex = RR.RendererIndex;
		FNiagaraExt_RendererData D; U::GetRendererData(R, D, *C); D.PropertyValues = Merge(D.PropertyValues, Frag); U::SetRendererData(R, D, *C); Flush(TEXT("renderer data"));
	}
};

UNiagaraSystem* NewSystem(const FString& Name, FNiagaraExternalEditContext& Ctx)
{
	const FString Dir = TEXT("/Game/OmaBench/Fx"), Path = Dir / Name;
	if (UEditorAssetLibrary::DoesAssetExist(Path)) UEditorAssetLibrary::DeleteAsset(Path);
	return U::CreateNiagaraSystem(Name, Dir, nullptr, Ctx);
}

FString Bounds(float X, float Y, float Z0, float Z1)
{
	return FString::Printf(TEXT("{\"SimTarget\":\"GPUComputeSim\",\"bDeterminism\":true,\"bLocalSpace\":false,\"CalculateBoundsMode\":\"Fixed\",\"FixedBounds\":{\"Min\":{\"X\":%f,\"Y\":%f,\"Z\":%f},\"Max\":{\"X\":%f,\"Y\":%f,\"Z\":%f},\"IsValid\":1},\"AllocationMode\":\"AutomaticEstimate\"}"), -X, -Y, Z0, X, Y, Z1);
}
// MinCam > 0: cull sprites whose centre is closer than MinCam to the camera (a big lit puff right at the lens is a
// full-screen quad of translucent overdraw for almost no visual gain).
const TCHAR* Sprite(const TCHAR* Mat, bool bVel, bool bSort = false, float MinCam = 0.f)
{
	static FString S; S = FString::Printf(TEXT("{\"Material\":\"%s\",\"Alignment\":\"%s\",\"SortMode\":\"%s\"%s}"), Mat, bVel ? TEXT("VelocityAligned") : TEXT("Unaligned"), bSort ? TEXT("ViewDistance") : TEXT("None"),
		MinCam > 0.f ? *FString::Printf(TEXT(",\"bEnableCameraDistanceCulling\":true,\"MinCameraDistance\":%f,\"MaxCameraDistance\":100000.0"), MinCam) : TEXT(""));
	return *S;
}
}

int32 UOmaFxCommandlet::Main(const FString& Params)
{
	U::ResetPropertyProvider();
	UNiagaraEmitter* Tpl = LoadObject<UNiagaraEmitter>(nullptr, TEXT("/Niagara/DefaultAssets/Templates/Emitters/Minimal.Minimal"));
	if (!Tpl) { UE_LOG(LogOmaFx, Error, TEXT("Minimal emitter template missing")); return 1; }
	int32 TotalErr = 0; FString Report;

	auto Build = [&](const FString& Name, int32 Seed, TFunctionRef<void(FSysBuilder&)> Fn)
	{
		FNiagaraExternalEditContext Ctx; UNiagaraSystem* Sys = NewSystem(Name, Ctx);
		if (!Sys) { UE_LOG(LogOmaFx, Error, TEXT("create %s failed"), *Name); ++TotalErr; return; }
		FSysBuilder B; B.Sys = Sys; B.Own.Emplace(Sys); B.C = &B.Own.GetValue();
		FNiagaraExt_EmitterTopology Topo; U::AddEmitter(Tpl, TEXT("E"), Topo, *B.C); B.E = TEXT("E"); B.Flush(TEXT("add emitter"));
		// System: deterministic seed, fixed 90 Hz sim step (frame-rate independent particle work), warm start.
		FNiagaraExt_SystemData SD; U::GetSystemData(Sys, SD, *B.C);
		SD.PropertyValues = FSysBuilder::Merge(SD.PropertyValues, FString::Printf(TEXT("{\"bDeterminism\":true,\"RandomSeed\":%d,\"bFixedTickDelta\":true,\"FixedTickDeltaTime\":0.0111111,\"WarmupTime\":3.0,\"WarmupTickDelta\":0.0333333}"), Seed));
		U::SetSystemData(Sys, SD, *B.C); B.Flush(TEXT("system data"));
		B.Emitter(FString::Printf(TEXT("{\"RandomSeed\":%d}"), Seed));
		// Runtime-tunable user parameters (BenchDownpour sets them; defaults = benchmark load).
		auto UF = [&](const TCHAR* N, float D) { FNiagaraExt_UserVariable UV; UV.Name = FName(FString(TEXT("User.")) + N); UV.Type = FNiagaraTypeDefinition::GetFloatDef(); UV.DefaultValue.Set(UV.Type, FNiagaraVariant(&D, sizeof(D))); U::AddUserVariable(Sys, UV, *B.C); };
		auto UI = [&](const TCHAR* N, int32 D) { FNiagaraExt_UserVariable UV; UV.Name = FName(FString(TEXT("User.")) + N); UV.Type = FNiagaraTypeDefinition::GetIntDef(); UV.DefaultValue.Set(UV.Type, FNiagaraVariant(&D, sizeof(D))); U::AddUserVariable(Sys, UV, *B.C); };
		if (Name == TEXT("NS_Rain")) UF(TEXT("RainRate"), 400000.f);
		if (Name == TEXT("NS_Splash")) UF(TEXT("SplashRate"), 120000.f);
		if (Name == TEXT("NS_Steam")) UF(TEXT("SteamRate"), 600.f);
		if (Name == TEXT("NS_Smoke")) UF(TEXT("SmokeRate"), 300.f);
		if (Name == TEXT("NS_Drips")) { UF(TEXT("DripRate"), 240.f); UF(TEXT("SpanX"), 3200.f); UF(TEXT("SpanY"), 4.f); UF(TEXT("Fall"), 800.f); }
		B.Flush(TEXT("user vars"));
		Fn(B);
		Sys->RequestCompile(false); Sys->WaitForCompilationComplete();
		const bool bSaved = UEditorAssetLibrary::SaveLoadedAsset(Sys, false);
		UE_LOG(LogOmaFx, Display, TEXT("OMAFX %s built: %d errors, saved=%d"), *Name, B.Errors, bSaved ? 1 : 0);
		TotalErr += B.Errors; Report += TEXT("== ") + Name + TEXT("\n") + B.Log;
	};

	// Shared pieces. Wind is one slow gust curve, so rain, steam and fog lean together; it is a function of
	// Engine.Time only, so every run sees the same gusts.
	const FString Gust = TEXT("(sin(Engine.Time * 0.55) + 0.5 * sin(Engine.Time * 1.37 + 1.3))");
	auto Rate = [](FSysBuilder& B, const FString& V) { FName M = B.Add(TEXT("EU"), TEXT("SpawnRate")); B.Set(TEXT("EU"), M, TEXT("SpawnRate"), V); };
	auto Init = [](FSysBuilder& B, const TCHAR* Life0, const TCHAR* Life1, const TCHAR* Color)
	{
		const FName In = TEXT("InitializeParticle");
		B.Set(TEXT("PS"), In, TEXT("Lifetime Mode"), TEXT("Random")); B.Set(TEXT("PS"), In, TEXT("Lifetime Min"), Life0); B.Set(TEXT("PS"), In, TEXT("Lifetime Max"), Life1);
		B.Set(TEXT("PS"), In, TEXT("Color Mode"), TEXT("Direct Set")); B.Set(TEXT("PS"), In, TEXT("Color"), Color);
	};
	auto Size = [](FSysBuilder& B, const TCHAR* Min, const TCHAR* Max)   // one number = square sprites, "w,h" = stretched
	{
		const FName In = TEXT("InitializeParticle"); const bool b2 = FString(Min).Contains(TEXT(","));
		B.Set(TEXT("PS"), In, TEXT("Sprite Size Mode"), b2 ? TEXT("Random Non-Uniform") : TEXT("Random Uniform"));
		B.Set(TEXT("PS"), In, b2 ? TEXT("Sprite Size Min") : TEXT("Uniform Sprite Size Min"), Min); B.Set(TEXT("PS"), In, b2 ? TEXT("Sprite Size Max") : TEXT("Uniform Sprite Size Max"), Max);
	};
	auto Spin = [](FSysBuilder& B) { B.Set(TEXT("PS"), TEXT("InitializeParticle"), TEXT("Sprite Rotation Mode"), TEXT("Random")); };
	auto Box = [](FSysBuilder& B, const TCHAR* Dim, const TCHAR* Offset)
	{
		FName M = B.Add(TEXT("PS"), TEXT("Shape")); B.Set(TEXT("PS"), M, TEXT("Shape Primitive"), TEXT("Box")); B.Set(TEXT("PS"), M, TEXT("Box Size"), Dim);
		B.Set(TEXT("PS"), M, TEXT("Offset Mode"), TEXT("Default")); B.Set(TEXT("PS"), M, TEXT("Offset"), Offset);
	};
	auto Ball = [](FSysBuilder& B, const TCHAR* R) { FName M = B.Add(TEXT("PS"), TEXT("Shape")); B.Set(TEXT("PS"), M, TEXT("Shape Primitive"), TEXT("Sphere")); B.Set(TEXT("PS"), M, TEXT("Sphere Radius"), R); };
	auto Cone = [](FSysBuilder& B, const TCHAR* Angle, const TCHAR* Speed, const TCHAR* Axis = nullptr)
	{
		FName M = B.Add(TEXT("PS"), TEXT("Cone")); B.Set(TEXT("PS"), M, TEXT("Cone Angle"), Angle); B.Set(TEXT("PS"), M, TEXT("Velocity Strength"), Speed);
		if (Axis) B.Set(TEXT("PS"), M, TEXT("Cone Axis"), Axis);
	};
	auto Force = [](FSysBuilder& B, const FString& Acc) { FName M = B.Add(TEXT("PU"), TEXT("Gravity")); B.Set(TEXT("PU"), M, TEXT("Gravity"), Acc); };
	auto Drag = [](FSysBuilder& B, const TCHAR* D) { FName M = B.Add(TEXT("PU"), TEXT("Drag")); B.Set(TEXT("PU"), M, TEXT("Drag"), D); };
	auto Curl = [](FSysBuilder& B, const TCHAR* S, const TCHAR* F) { FName M = B.Add(TEXT("PU"), TEXT("Curl")); B.Set(TEXT("PU"), M, TEXT("Noise Strength"), S); B.Set(TEXT("PU"), M, TEXT("Noise Frequency"), F); };
	auto Alpha = [](FSysBuilder& B, const FString& X) { FName M = B.Add(TEXT("PU"), TEXT("ScaleColor")); B.Set(TEXT("PU"), M, TEXT("Scale Alpha"), X); };
	auto Grow = [](FSysBuilder& B, const TCHAR* X) { FName M = B.Add(TEXT("PU"), TEXT("ScaleSize")); B.Set(TEXT("PU"), M, TEXT("Scale Sprite Size Mode"), TEXT("Uniform")); B.Set(TEXT("PU"), M, TEXT("Uniform Scale Factor"), X); };
	auto Draw = [](FSysBuilder& B, const TCHAR* Mat, bool bVel, bool bSort = false, float MinCam = 0.f)
	{ B.Renderer(UNiagaraSpriteRendererProperties::StaticClass(), Sprite(*FString::Printf(TEXT("/Game/OmaBench/Materials/%s.%s"), Mat, Mat), bVel, bSort, MinCam)); };
	// Dry street: under the two overpass decks and the stall awnings along both kerbs. Masked particles still
	// simulate, so the compute load does not depend on it.
	const FString Dry = TEXT("((abs(Particles.Position.x) < 1600 && (abs(Particles.Position.y - 2500) < 380 || abs(Particles.Position.y - 5600) < 380)) || (abs(Particles.Position.x) > 1040 && abs(Particles.Position.x) < 1320 && Particles.Position.y > 650 && Particles.Position.y < 8450 && abs(Particles.Position.y - 6000) > 300))");

	// Rain: ~500k live streaks of mixed size and speed in a 60 x 60 x 30 m box ahead of the camera, killed by depth-buffer
	// collision, plus faint falling sheets that give the shower depth. Both lean with the gusts.
	Build(TEXT("NS_Rain"), 101, [&](FSysBuilder& B) {
		B.Emitter(Bounds(4500, 4500, -1500, 3500));
		Rate(B, TEXT("=User.RainRate * 0.9985")); Init(B, TEXT("1.1"), TEXT("1.5"), TEXT("0.80,0.87,1.0,0.75")); Size(B, TEXT("0.8,34"), TEXT("2.0,92"));
		Box(B, TEXT("6000,6000,3000"), TEXT("0,0,1500"));
		FName Av = B.Add(TEXT("PS"), TEXT("AddVelocity"));   // the spawn position picks each drop's speed (repeatable, no extra random draw)
		B.Set(TEXT("PS"), Av, TEXT("Velocity"), TEXT("=float3(190 + 130 * ") + Gust + TEXT(", 80 + 60 * ") + Gust + TEXT(", -2200 - 900 * frac(Particles.Position.x * 0.0137 + Particles.Position.y * 0.0071))"));
		B.Add(TEXT("PU"), TEXT("Gravity")); B.Add(TEXT("PU"), TEXT("Solve"));
		FName Co = B.Add(TEXT("PU"), TEXT("Collision")); B.Set(TEXT("PU"), Co, TEXT("KillOnCollision"), TEXT("true"));
		Draw(B, TEXT("M_FxRain"), true);
		B.Next(Tpl, TEXT("Sheets"), 111); B.Emitter(Bounds(4500, 4500, -1500, 3500));
		Rate(B, TEXT("=User.RainRate * 0.0015")); Init(B, TEXT("0.9"), TEXT("1.3"), TEXT("0.62,0.70,0.85,0.035")); Size(B, TEXT("45,420"), TEXT("130,900"));
		Box(B, TEXT("5200,5200,1400"), TEXT("0,900,1500"));
		Av = B.Add(TEXT("PS"), TEXT("AddVelocity")); B.Set(TEXT("PS"), Av, TEXT("Velocity"), TEXT("=float3(170 + 120 * ") + Gust + TEXT(", 70 + 55 * ") + Gust + TEXT(", -1500)"));
		B.Add(TEXT("PU"), TEXT("Solve")); Alpha(B, TEXT("=sin(Particles.NormalizedAge * 3.14159)")); Draw(B, TEXT("M_FxRain"), true, false, 900.f);
	});
	// Splashes: fine droplets thrown up by each impact (bounce off the depth buffer) and, on a quarter of them, a crown.
	Build(TEXT("NS_Splash"), 202, [&](FSysBuilder& B) {
		B.Emitter(Bounds(4000, 4000, -400, 400));
		Rate(B, TEXT("=User.SplashRate * 0.75")); Init(B, TEXT("0.16"), TEXT("0.38"), TEXT("0.72,0.80,0.92,0.45")); Size(B, TEXT("0.5,1.6"), TEXT("1.1,4.5"));
		Box(B, TEXT("5000,5000,2"), TEXT("=float3(0, 0, 4 - Engine.Owner.Position.z)")); Cone(B, TEXT("50"), TEXT("190"));
		B.Add(TEXT("PU"), TEXT("Gravity")); B.Add(TEXT("PU"), TEXT("Solve"));
		FName Co = B.Add(TEXT("PU"), TEXT("Collision")); B.Set(TEXT("PU"), Co, TEXT("Restitution"), TEXT("0.2"));
		Alpha(B, TEXT("=") + Dry + TEXT(" ? 0.0 : 1.0 - Particles.NormalizedAge")); Draw(B, TEXT("M_FxRain"), true);
		B.Next(Tpl, TEXT("Crowns"), 212); B.Emitter(Bounds(4000, 4000, -400, 400));
		Rate(B, TEXT("=User.SplashRate * 0.25")); Init(B, TEXT("0.18"), TEXT("0.30"), TEXT("0.72,0.80,0.92,0.55")); Size(B, TEXT("5,4"), TEXT("13,10"));
		Box(B, TEXT("5000,5000,1"), TEXT("=float3(0, 0, 4.5 - Engine.Owner.Position.z)"));
		Alpha(B, TEXT("=") + Dry + TEXT(" ? 0.0 : 1.0")); Draw(B, TEXT("M_FxSplash"), false);
	});
	// Run-off: heavy drips in a line along an edge above the street (overpass decks, awnings), each breaking up on impact.
	// BenchDownpour places one per edge; User.SpanX/SpanY is the length of the edge, User.Fall the height of the drop.
	Build(TEXT("NS_Drips"), 606, [&](FSysBuilder& B) {
		B.Emitter(Bounds(4200, 4200, -1100, 100));
		Rate(B, TEXT("@User.DripRate")); Init(B, TEXT("2.0"), TEXT("2.0"), TEXT("0.80,0.87,1.0,0.9")); Size(B, TEXT("1.0,9"), TEXT("2.2,26"));
		Box(B, TEXT("=float3(User.SpanX, User.SpanY, 2)"), TEXT("0,0,0")); Cone(B, TEXT("8"), TEXT("40"), TEXT("0,0,-1"));
		B.Add(TEXT("PU"), TEXT("Gravity")); B.Add(TEXT("PU"), TEXT("Solve"));
		FName Co = B.Add(TEXT("PU"), TEXT("Collision")); B.Set(TEXT("PU"), Co, TEXT("KillOnCollision"), TEXT("true"));
		Draw(B, TEXT("M_FxRain"), true);
		B.Next(Tpl, TEXT("Crowns"), 616); B.Emitter(Bounds(4200, 4200, -1100, 100));
		Rate(B, TEXT("@User.DripRate")); Init(B, TEXT("0.24"), TEXT("0.36"), TEXT("0.72,0.80,0.92,0.7")); Size(B, TEXT("10,8"), TEXT("20,16"));
		Box(B, TEXT("=float3(User.SpanX, User.SpanY + 10, 1)"), TEXT("=float3(0, 0, 5 - User.Fall)")); Draw(B, TEXT("M_FxSplash"), false);
	});
	// Failing neon sign: a spray of fast fine sparks in stuttering bursts, slower molten beads that bounce and roll on the
	// street, and a curl of electrical smoke. Bursts follow the sign's flicker (same phase as BenchDownpour).
	Build(TEXT("NS_Sparks"), 303, [&](FSysBuilder& B) {
		const FString On = TEXT("(frac(Engine.Time * 0.43 + 0.37) < 0.14)");
		B.Emitter(Bounds(1500, 1500, -1200, 400));
		Rate(B, TEXT("=") + On + TEXT(" ? (frac(Engine.Time * 17.0) < 0.5 ? 6400.0 : 400.0) : 0.0")); Init(B, TEXT("0.35"), TEXT("1.1"), TEXT("14,14,14,1")); Size(B, TEXT("0.6,7"), TEXT("1.3,24"));
		Ball(B, TEXT("10")); Cone(B, TEXT("95"), TEXT("=260 + 520 * frac(Particles.Position.x * 1.37 + Particles.Position.z * 2.11)"), TEXT("0,-0.35,-0.8"));
		B.Add(TEXT("PU"), TEXT("Gravity")); Drag(B, TEXT("1.4")); B.Add(TEXT("PU"), TEXT("Solve"));
		FName Co = B.Add(TEXT("PU"), TEXT("Collision")); B.Set(TEXT("PU"), Co, TEXT("Restitution"), TEXT("0.45")); B.Set(TEXT("PU"), Co, TEXT("Friction"), TEXT("0.2"));
		Draw(B, TEXT("M_FxSpark"), true);
		B.Next(Tpl, TEXT("Beads"), 313); B.Emitter(Bounds(1500, 1500, -1200, 400));
		Rate(B, TEXT("=") + On + TEXT(" ? 600.0 : 0.0")); Init(B, TEXT("1.4"), TEXT("2.6"), TEXT("20,20,20,1")); Size(B, TEXT("1.4,2.0"), TEXT("2.6,4.5"));
		Ball(B, TEXT("8")); Cone(B, TEXT("60"), TEXT("170"), TEXT("0,-0.2,-1"));
		B.Add(TEXT("PU"), TEXT("Gravity")); Drag(B, TEXT("0.25")); B.Add(TEXT("PU"), TEXT("Solve"));
		Co = B.Add(TEXT("PU"), TEXT("Collision")); B.Set(TEXT("PU"), Co, TEXT("Restitution"), TEXT("0.5")); B.Set(TEXT("PU"), Co, TEXT("Friction"), TEXT("0.35"));
		Draw(B, TEXT("M_FxSpark"), true);
		B.Next(Tpl, TEXT("Fumes"), 323); B.Emitter(Bounds(1500, 1500, -1200, 900));
		Rate(B, TEXT("=") + On + TEXT(" ? 26.0 : 5.0")); Init(B, TEXT("2.2"), TEXT("3.6"), TEXT("0.34,0.36,0.42,0.13")); Size(B, TEXT("16"), TEXT("30")); Spin(B);
		Ball(B, TEXT("9")); Cone(B, TEXT("20"), TEXT("55")); Force(B, TEXT("=float3(22 + 26 * ") + Gust + TEXT(", 10, 26)")); Curl(B, TEXT("70"), TEXT("0.008")); Drag(B, TEXT("0.7")); B.Add(TEXT("PU"), TEXT("Solve"));
		Grow(B, TEXT("=1.0 + 4.5 * sqrt(Particles.NormalizedAge)")); Alpha(B, TEXT("=saturate(Particles.NormalizedAge * 8.0) * pow(1.0 - Particles.NormalizedAge, 1.5)"));
		Draw(B, TEXT("M_FxSmoke"), false, true, 180.f);
	});
	// Vent steam: a fast narrow jet at the grate that slows, spreads and tears into wisps blown over by the gusts, ~6 m up.
	// Low alpha and a darker albedo: 45 cm puffs at 0.05 stacked up into solid white domes next to the lamps.
	Build(TEXT("NS_Steam"), 404, [&](FSysBuilder& B) {
		B.Emitter(Bounds(2500, 2500, -100, 2500));
		Rate(B, TEXT("@User.SteamRate")); Init(B, TEXT("3.2"), TEXT("5.4"), TEXT("0.40,0.43,0.49,0.05")); Size(B, TEXT("26"), TEXT("52")); Spin(B);
		Box(B, TEXT("62,62,4"), TEXT("0,0,2")); Cone(B, TEXT("9"), TEXT("=230 + 150 * frac(Particles.Position.x * 0.37 + Particles.Position.y * 0.73)"));
		Force(B, TEXT("=float3(16 + 30 * ") + Gust + TEXT(", 8 + 12 * ") + Gust + TEXT(", 34)")); Curl(B, TEXT("170"), TEXT("0.0045")); Drag(B, TEXT("0.55")); B.Add(TEXT("PU"), TEXT("Solve"));
		Grow(B, TEXT("=1.0 + 6.0 * pow(Particles.NormalizedAge, 0.7)")); Alpha(B, TEXT("=saturate(Particles.NormalizedAge * 9.0) * pow(1.0 - Particles.NormalizedAge, 1.6)"));
		Draw(B, TEXT("M_FxSmoke"), false, true, 220.f);
	});
	// Street fog: wide flat banks creeping along the street and a thinner, taller haze between the buildings. Same budget and
	// coverage as the single layer of 6.5 m discs it replaces.
	Build(TEXT("NS_Smoke"), 505, [&](FSysBuilder& B) {
		B.Emitter(Bounds(5000, 5500, -600, 2500));
		Rate(B, TEXT("=User.SmokeRate * 0.6")); Init(B, TEXT("7"), TEXT("11"), TEXT("0.30,0.33,0.40,0.030")); Size(B, TEXT("700,240"), TEXT("1300,420"));
		Box(B, TEXT("3000,7600,150"), TEXT("=float3(0, 1500, 110 - Engine.Owner.Position.z)"));
		Force(B, TEXT("=float3(14 + 22 * ") + Gust + TEXT(", 18, 0)")); Curl(B, TEXT("40"), TEXT("0.0012")); Drag(B, TEXT("0.8")); B.Add(TEXT("PU"), TEXT("Solve"));
		Alpha(B, TEXT("=sin(Particles.NormalizedAge * 3.14159)")); Draw(B, TEXT("M_FxSmoke"), false, true, 500.f);
		B.Next(Tpl, TEXT("Haze"), 515); B.Emitter(Bounds(5000, 5500, -600, 2500));
		Rate(B, TEXT("=User.SmokeRate * 0.4")); Init(B, TEXT("8"), TEXT("12"), TEXT("0.28,0.31,0.40,0.014")); Size(B, TEXT("600"), TEXT("950")); Spin(B);
		Box(B, TEXT("3000,7600,900"), TEXT("=float3(0, 1500, 650 - Engine.Owner.Position.z)"));
		Force(B, TEXT("=float3(18 + 30 * ") + Gust + TEXT(", 14, 4)")); Curl(B, TEXT("60"), TEXT("0.001")); Drag(B, TEXT("0.8")); B.Add(TEXT("PU"), TEXT("Solve"));
		Alpha(B, TEXT("=sin(Particles.NormalizedAge * 3.14159)")); Draw(B, TEXT("M_FxSmoke"), false, true, 500.f);
	});
	FFileHelper::SaveStringToFile(Report, *(FPaths::ProjectSavedDir() / TEXT("omafx_report.txt")));
	UE_LOG(LogOmaFx, Display, TEXT("OMAFX done, %d errors"), TotalErr);
	return TotalErr ? 1 : 0;
}
