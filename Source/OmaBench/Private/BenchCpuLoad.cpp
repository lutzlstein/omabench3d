// CPU load inside the existing tests (no extra test, same 60 s camera paths):
//  * MassEntity street traffic + pedestrian crowd over the whole City Night grid (seen in T1, the T2 canyon
//    shot and around the T3 market), fixed 60 Hz steps in path time -> identical every run (BenchCrowd).
//  * Chaos rigid-body debris on a seeded schedule: T2 crates on the roof scattered by the spinner's downwash,
//    T3 a cordoned collapse site north of the market (crates, bags and concrete chunks raining off a facade).
//    Physics runs async at a fixed 60 Hz (Config/DefaultEngine.ini), so the body count / schedule / step size
//    are identical every run (exact resting places can differ by contact ordering; the workload does not).
// Counts scale with the tier (FTierCfg Cars/Peds/DebrisT2/DebrisT3). -cpuload=0 turns it all off.
#include "BenchGameMode.h"
#include "BenchCommon.h"
#include "BenchCrowd.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/CollisionProfile.h"
#include "Engine/World.h"
#include "Camera/CameraActor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "RenderTimer.h"
#include "SysMon.h"
#include "DynamicRHI.h"
#include "Dom/JsonObject.h"

DEFINE_LOG_CATEGORY_STATIC(LogOmaCpu, Log, All);

namespace
{
	inline uint32 H32(uint32 X) { X ^= X >> 16; X *= 0x7feb352du; X ^= X >> 15; X *= 0x846ca68bu; X ^= X >> 16; return X; }
	inline float R01(uint32 A, uint32 B, uint32 C) { return float(H32(A * 73856093u ^ H32(B * 19349663u ^ H32(C + 83492791u))) >> 8) / 16777216.f; }
	inline float RR(uint32 A, uint32 B, uint32 C, float Lo, float Hi) { return Lo + (Hi - Lo) * R01(A, B, C); }
	const FVector Park(0, 0, -20000);
}
struct FDebrisKind { const TCHAR* Key; FVector2f Value; };

void ABenchGameMode::BuildCpuLoad()
{
	if (!bCpuLoad) { UE_LOG(LogOmaCpu, Display, TEXT("OmaBench CPU load off (-cpuload=0)")); return; }
	UWorld* W = GetWorld(); const FTierCfg& C = Cfg();
	FActorSpawnParameters SP; SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto MID = [&](UObject* Outer, UMaterialInterface* Base, TFunctionRef<void(UMaterialInstanceDynamic*)> F) { UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(Base ? Base : BaseMaterial.Get(), Outer); F(M); return M; };
	auto ChromeV = [&](UObject* O, FLinearColor B, float R, float Mt) { return MID(O, ChromeMaterial, [&](UMaterialInstanceDynamic* M){ M->SetVectorParameterValue(TEXT("Base"), B); M->SetScalarParameterValue(TEXT("Roughness"), R); M->SetScalarParameterValue(TEXT("Metallic"), Mt); }); };
	auto Emit = [&](UObject* O, FLinearColor Col, float I) { return MID(O, EmitMaterial, [&](UMaterialInstanceDynamic* M){ M->SetVectorParameterValue(TEXT("Color"), Col * I); }); };
	const FLinearColor Neon[] = { Pal(TEXT("bright_cyan"), FLinearColor(0, 0.9f, 1)), Pal(TEXT("bright_magenta"), FLinearColor(1, 0.1f, 0.6f)), Pal(TEXT("bright_yellow"), FLinearColor(1, 0.7f, 0.1f)),
		Pal(TEXT("bright_green"), FLinearColor(0.2f, 1, 0.4f)), Pal(TEXT("accent"), FLinearColor(0.5f, 0.5f, 0.9f)) };

	// ---- Street traffic + crowd (MassEntity).
	const int32 NCars = FMath::RoundToInt(C.Cars * CpuScale), NPeds = FMath::RoundToInt(C.Peds * CpuScale);
	if (NCars + NPeds > 0)
	{
		AActor* Host = W->SpawnActor<AActor>(AActor::StaticClass(), FTransform::Identity, SP);
		CrowdHost = Host;
		USceneComponent* Root = NewObject<USceneComponent>(Host, TEXT("CrowdRoot")); Root->SetMobility(EComponentMobility::Movable); Host->SetRootComponent(Root); Root->RegisterComponent();
		UStaticMesh* CarM[2] = { OmaBench::LoadMesh(TEXT("SM_CarA")), OmaBench::LoadMesh(TEXT("SM_CarB")) };
		UStaticMesh* PedM[3] = { OmaBench::LoadMesh(TEXT("SM_PedA")), OmaBench::LoadMesh(TEXT("SM_PedB")), OmaBench::LoadMesh(TEXT("SM_PedC")) };
		const FLinearColor Liv[] = { {0.5f,0.52f,0.55f}, {0.35f,0.05f,0.04f}, {0.04f,0.04f,0.05f}, {0.6f,0.45f,0.15f}, {0.08f,0.18f,0.25f}, {0.8f,0.8f,0.82f} };
		TMap<FName, UMaterialInterface*> Common = { {TEXT("Chrome"), ChromeV(Host, FLinearColor(0.85f, 0.86f, 0.9f), 0.08f, 1)}, {TEXT("Dark"), ChromeV(Host, FLinearColor(0.03f, 0.03f, 0.035f), 0.3f, 0.2f)},
			{TEXT("Glass"), GlassMaterial ? GlassMaterial.Get() : BaseMaterial.Get()}, {TEXT("EmitWhite"), Emit(Host, FLinearColor(1, 0.95f, 0.85f), 90)}, {TEXT("EmitRed"), Emit(Host, FLinearColor(1, 0.06f, 0.04f), 140)},
			{TEXT("EmitAmber"), Emit(Host, Neon[2], 15)}, {TEXT("EmitBlue"), Emit(Host, FLinearColor(0.12f, 0.3f, 1), 25)} };
		const bool bLight = Tier == TEXT("light");
		int32 NI = 0;
		auto MakeIsm = [&](int32 Kind, int32 Var) -> UInstancedStaticMeshComponent*
		{
			UStaticMesh* M = Kind < 2 ? CarM[Kind] : PedM[Kind - 2]; if (!M) return nullptr;
			UInstancedStaticMeshComponent* I = NewObject<UInstancedStaticMeshComponent>(Host, *FString::Printf(TEXT("CrowdIsm%d"), NI++));
			I->SetStaticMesh(M); I->SetMobility(EComponentMobility::Movable); I->SetupAttachment(Root); I->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			I->SetCanEverAffectNavigation(false); I->SetCastShadow(false); I->bAffectDistanceFieldLighting = false; I->bAffectDynamicIndirectLighting = false;
			I->SetVisibleInRayTracing(Kind < 2 && !bLight);    // cars show up in the wet-street RT reflections (Standard+)
			I->SetCullDistances(0, Kind < 2 ? 60000 : 16000);   // per-instance distance culling keeps the GPU side small
			I->InstancingRandomSeed = 1000 + NI;
			TMap<FName, UMaterialInterface*> S = Common;
			if (Kind < 2) S.Add(TEXT("Paint"), ChromeV(Host, Liv[Var % 6], 0.15f, 0.6f));
			else { S.Add(TEXT("Paint"), ChromeV(Host, FLinearColor(0.05f, 0.05f, 0.06f) + Neon[Var % 5] * 0.03f, 0.25f, 0.f)); S.Add(TEXT("EmitGlyph"), Emit(Host, Neon[Var % 5], 14)); }
			OmaBench::BindSlots(I, S); I->RegisterComponent(); return I;
		};
		FBenchCrowd::FConfig CC; CC.Cars = NCars; CC.Peds = NPeds; CC.Seed = 4711;
		Crowd = MakeShared<FBenchCrowd>(W, Host, CC, MakeIsm);
	}

	// ---- Chaos debris sites.
	auto Collider = [&](AActor* Owner, const FVector& Ctr, const FVector& Half) {
		UBoxComponent* B = NewObject<UBoxComponent>(Owner); B->SetupAttachment(Owner->GetRootComponent()); B->SetBoxExtent(Half);
		B->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName); B->SetMobility(EComponentMobility::Static); B->SetHiddenInGame(true);
		B->SetRelativeLocation(Ctr); B->RegisterComponent(); return B; };
	auto MakeSite = [&](const FString& Test, int32 N, const TArray<FDebrisKind>& Kinds, TFunctionRef<void(AActor*, FDebrisSite&)> Setup)
	{
		if (N <= 0 || !TestIds.Contains(Test)) return;
		AActor* A = W->SpawnActor<AActor>(AActor::StaticClass(), FTransform::Identity, SP);
		USceneComponent* R = NewObject<USceneComponent>(A, TEXT("DebrisRoot")); R->SetMobility(EComponentMobility::Static); A->SetRootComponent(R); R->RegisterComponent();
		FDebrisSite S; S.Test = Test; Setup(A, S);
		TArray<UStaticMesh*> Meshes; for (const auto& K : Kinds) Meshes.Add(OmaBench::LoadMesh(K.Key));
		for (int32 i = 0; i < N; ++i)
		{
			const int32 k = int32(R01(17, i, Test.Len()) * Kinds.Num()) % Kinds.Num(); UStaticMesh* M = Meshes[k]; if (!M) continue;
			const float Sc = RR(23, i, Test.Len(), Kinds[k].Value.X, Kinds[k].Value.Y);
			const FBoxSphereBounds Bd = M->GetBounds();
			UBoxComponent* B = NewObject<UBoxComponent>(A, *FString::Printf(TEXT("Debris%d"), i));
			B->SetBoxExtent(Bd.BoxExtent * Sc); B->SetCollisionProfileName(UCollisionProfile::PhysicsActor_ProfileName); B->SetMobility(EComponentMobility::Movable);
			B->SetHiddenInGame(true); B->SetCanEverAffectNavigation(false); B->SetGenerateOverlapEvents(false);
			B->SetLinearDamping(0.05f); B->SetAngularDamping(0.2f);
			B->RegisterComponent(); B->SetWorldLocation(Park + FVector(i * 200.f, 0, 0)); B->SetSimulatePhysics(false);
			B->SetMassOverrideInKg(NAME_None, FMath::Max(2.f, float(Bd.BoxExtent.X * Bd.BoxExtent.Y * Bd.BoxExtent.Z) * Sc * Sc * Sc * 8e-4f), true);
			UStaticMeshComponent* SM = NewObject<UStaticMeshComponent>(A, *FString::Printf(TEXT("DebrisMesh%d"), i));
			SM->SetStaticMesh(M); SM->SetupAttachment(B); SM->SetRelativeLocation(-Bd.Origin * Sc); SM->SetRelativeScale3D(FVector(Sc));
			SM->SetCollisionEnabled(ECollisionEnabled::NoCollision); SM->SetCastShadow(false); SM->SetMobility(EComponentMobility::Movable); SM->SetVisibility(false);
			SM->bAffectDistanceFieldLighting = false; SM->RegisterComponent();
			S.Bodies.Add(B); S.Meshes.Add(SM);
		}
		(Test == TEXT("T2") ? T2Actors : T3Actors).Add(A);
		UE_LOG(LogOmaCpu, Display, TEXT("OmaBench %s debris: %d Chaos bodies, burst %d every %.1fs"), *Test, S.Bodies.Num(), S.PerBurst, S.Every);
		Debris.Add(MoveTemp(S));
	};
	const FTierCfg& T = C;
	// T2: cargo stacked on the roof beside the helipad from the first frame. Nothing spawns in mid-air: the
	// stacks only move when the spinner's downwash reaches them (landing 19.5-24 s, lift-off 40.5-42 s; radial
	// impulse from the pad), which topples them toward the parapet.
	MakeSite(TEXT("T2"), FMath::RoundToInt(T.DebrisT2 * CpuScale), TArray<FDebrisKind>{ {TEXT("SM_DebrisCrate"), FVector2f(1.4f, 1.9f)}, {TEXT("SM_DebrisBox"), FVector2f(1.2f, 1.7f)}, {TEXT("SM_DebrisWood"), FVector2f(0.9f, 1.1f)}, {TEXT("SM_DebrisBag"), FVector2f(1.0f, 1.3f)} },
		[&](AActor* A, FDebrisSite& S)
		{
			const FVector O(RoofCentre.X, RoofCentre.Y, RoofTop); const FVector2D Half(1450, 2450);
			const int32 N = FMath::RoundToInt(T.DebrisT2 * CpuScale);
			// Free strip along the east parapet, between the water tank and the helipad.
			S.bStack = true; S.StackMin = O + FVector(760, -1050, 0); S.StackMax = O + FVector(1300, 150, 0);
			S.First = 0.f; S.PerBurst = FMath::Max(1, N); S.Every = 1e9f;   // one "burst": the whole stack, at t = 0
			S.BlastAt = O + FVector(300, 900, 0); S.BlastT = { 19.5f, 21.f, 22.5f, 24.f, 40.5f, 42.f }; S.BlastV = 420.f;
			Collider(A, O - FVector(0, 0, 50), FVector(Half.X, Half.Y, 50));                                   // roof slab top
			for (int32 s = -1; s <= 1; s += 2) { Collider(A, O + FVector(s * (Half.X - 20), 0, 80), FVector(20, Half.Y, 80)); Collider(A, O + FVector(0, s * (Half.Y - 20), 80), FVector(Half.X, 20, 80)); }   // parapet + railing
		});
	// T3: a cordoned rubble heap on the avenue north of the market (y 11.4-13.6 km, |x| < 7.6 m), kept churning
	// by seeded re-drops from just above the heap (2.5-7 m; it used to rain from 14-26 m, i.e. chunks hanging in
	// the sky between the towers). Concrete barriers (visible, collide) keep it off the kerb lines.
	MakeSite(TEXT("T3"), FMath::RoundToInt(T.DebrisT3 * CpuScale), TArray<FDebrisKind>{ {TEXT("SM_DebrisChunk"), FVector2f(1.0f, 2.6f)}, {TEXT("SM_DebrisChunk"), FVector2f(0.7f, 1.4f)}, {TEXT("SM_DebrisCrate"), FVector2f(1.4f, 1.9f)},
			{TEXT("SM_DebrisBox"), FVector2f(1.2f, 1.7f)}, {TEXT("SM_DebrisBag"), FVector2f(1.0f, 1.3f)}, {TEXT("SM_DebrisWood"), FVector2f(0.9f, 1.1f)} },
		[&](AActor* A, FDebrisSite& S)
		{
			const int32 N = FMath::RoundToInt(T.DebrisT3 * CpuScale);
			S.Center = FVector(0, 12500, 0); S.Extent = FVector(480, 850, 0); S.ZMin = 250; S.ZMax = 700; S.First = 0.3f;
			// Fill the pool inside a -quick run: ~8 bursts over 15 s (camera ends at y≈93 m; this site is at y=125 m).
			S.PerBurst = FMath::Max(8, FMath::DivideAndRoundUp(N, 8)); S.Every = 15.f / 7.f;
			S.Vel = FVector(0, 0, -100); S.Jitter = 120; S.Spin = 160;
			Collider(A, FVector(0, 12500, -50), FVector(1200, 1500, 50));
			UMaterialInterface* Conc = OmaBench::LoadCC0(TEXT("MIW_Concrete034"), BaseMaterial.Get());
			// Place with SetRelativeLocation before Register: SetWorldLocation after Register on a static
			// attached mesh was ignored, leaving the 22 m barriers at the origin (T3 cam path at y≈11 m).
			auto Barrier = [&](const FVector& Ctr, const FVector& Half) {
				UStaticMeshComponent* M = NewObject<UStaticMeshComponent>(A); M->SetStaticMesh(CubeMesh); M->SetupAttachment(A->GetRootComponent()); M->SetMobility(EComponentMobility::Static);
				M->SetMaterial(0, Conc); M->SetRelativeScale3D(Half / 50.f); M->SetRelativeLocation(Ctr);
				M->SetCollisionProfileName(UCollisionProfile::BlockAll_ProfileName); M->RegisterComponent(); };
			for (int32 s = -1; s <= 1; s += 2) { Barrier(FVector(s * 760, 12500, 60), FVector(25, 1100, 60)); Barrier(FVector(0, 12500 + s * 1100, 60), FVector(760, 25, 60)); }
			// keep fast fragments inside the cordon (invisible, above the barriers)
			for (int32 s = -1; s <= 1; s += 2) { Collider(A, FVector(s * 760, 12500, 400), FVector(25, 1100, 280)); Collider(A, FVector(0, 12500 + s * 1100, 400), FVector(760, 25, 280)); }
		});
	CpuTiming.SetNum(TestIds.Num());
}

void ABenchGameMode::ResetCpuLoad()
{
	if (Crowd) Crowd->Reset();
	for (FDebrisSite& S : Debris)
	{
		for (int32 i = 0; i < S.Bodies.Num(); ++i)
		{
			S.Bodies[i]->SetSimulatePhysics(false);
			S.Bodies[i]->SetWorldLocationAndRotation(Park + FVector(i * 200.f, 0, 0), FRotator::ZeroRotator, false, nullptr, ETeleportType::ResetPhysics);
			S.Meshes[i]->SetVisibility(false);
		}
		S.Next = 0; S.Burst = 0; S.Blasts = 0; S.NextT = S.First;
	}
}

void ABenchGameMode::UpdateCpuLoad(double T)
{
	if (Crowd) Crowd->Advance(T);
	const FString Id = GetTestId(); int32 Live = 0;
	for (FDebrisSite& S : Debris)
	{
		if (S.Test != Id) continue;
		// Seeded bursts on a fixed schedule; the oldest bodies are recycled once the pool is used up.
		while (T >= S.NextT && S.Bodies.Num())
		{
			// Stack packing cursor (bStack): rows along y, then x, then the next layer up; 12 cm gaps.
			FVector Cur = S.StackMin; float RowW = 0, LayerH = 0;
			for (int32 k = 0; k < S.PerBurst; ++k)
			{
				const int32 i = S.Next; S.Next = (S.Next + 1) % S.Bodies.Num();
				const uint32 a = uint32(S.Burst), b = uint32(k), c = uint32(Id.Len() * 7 + 1);
				UPrimitiveComponent* B = S.Bodies[i];
				FVector P; FRotator Rot = FRotator::ZeroRotator; FVector Vel = FVector::ZeroVector, Spin = FVector::ZeroVector;
				if (S.bStack)
				{
					const FVector E = Cast<UBoxComponent>(B)->GetScaledBoxExtent(); const float Wd = 2 * E.X + 12, Dp = 2 * E.Y + 12;
					if (Cur.Y + Dp > S.StackMax.Y) { Cur.Y = S.StackMin.Y; Cur.X += RowW; RowW = 0; }
					if (Cur.X + Wd > S.StackMax.X) { Cur.X = S.StackMin.X; Cur.Y = S.StackMin.Y; Cur.Z += LayerH + 2; LayerH = 0; RowW = 0; }
					P = FVector(Cur.X + Wd * 0.5f, Cur.Y + Dp * 0.5f, Cur.Z + E.Z + 3);
					Cur.Y += Dp; RowW = FMath::Max(RowW, Wd); LayerH = FMath::Max(LayerH, float(2 * E.Z));
				}
				else
				{
					P = S.Center + FVector(RR(a, b, c, -1, 1) * S.Extent.X, RR(a, b, c + 1, -1, 1) * S.Extent.Y, RR(a, b, c + 2, S.ZMin, S.ZMax));
					Rot = FRotator(RR(a, b, c + 3, -180, 180), RR(a, b, c + 4, -180, 180), RR(a, b, c + 5, -180, 180));
					Vel = S.Vel + FVector(RR(a, b, c + 6, -1, 1), RR(a, b, c + 7, -1, 1), RR(a, b, c + 8, -0.5f, 0.5f)) * S.Jitter;
					Spin = FVector(RR(a, b, c + 9, -1, 1), RR(a, b, c + 10, -1, 1), RR(a, b, c + 11, -1, 1)) * S.Spin;
				}
				B->SetSimulatePhysics(false);
				B->SetWorldLocationAndRotation(P, Rot, false, nullptr, ETeleportType::ResetPhysics);
				B->SetSimulatePhysics(true);
				B->SetPhysicsLinearVelocity(Vel);
				B->SetPhysicsAngularVelocityInDegrees(Spin);
				S.Meshes[i]->SetVisibility(true);
			}
			++S.Burst; S.NextT = S.First + double(S.Burst) * S.Every;
		}
		while (S.Blasts < S.BlastT.Num() && T >= S.BlastT[S.Blasts])
		{
			for (UPrimitiveComponent* B : S.Bodies) if (B->IsSimulatingPhysics()) { B->WakeRigidBody(); B->AddRadialImpulse(S.BlastAt, 2600.f, S.BlastV, RIF_Linear, true); }
			++S.Blasts;
		}
		Live += FMath::Min(S.Bodies.Num(), S.Burst * S.PerBurst);
	}
	if (bDynCheck && Phase == EBenchPhase::Running && Camera)
	{
		const FVector Cam = Camera->GetActorLocation();
		if (Crowd) { const float D = Crowd->NearestAgent(Cam); if (D < DynMin) { DynMin = D; DynMinT = T; DynWhat = TEXT("agent"); } }
		for (const FDebrisSite& S : Debris) if (S.Test == Id) for (int32 i = 0; i < S.Bodies.Num(); ++i) if (S.Meshes[i]->IsVisible())
		{ const float D = FVector::Dist(S.Bodies[i]->GetComponentLocation(), Cam) - float(Cast<UBoxComponent>(S.Bodies[i])->GetScaledBoxExtent().Size()); if (D < DynMin) { DynMin = D; DynMinT = T; DynWhat = TEXT("debris"); } }
	}
	AccBodies = Live;
}

void ABenchGameMode::SampleCpuTiming()
{
	AccGame += FPlatformTime::ToMilliseconds(GGameThreadTime); AccRender += FPlatformTime::ToMilliseconds(GRenderThreadTime);
	AccRhi += FPlatformTime::ToMilliseconds(GRHIThreadTime); AccGpu += FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles());
	if (Crowd) { AccSim += Crowd->LastMs; AccSteps += Crowd->LastSteps; }
	if (SysMon)
	{
		const FSysSnapshot S = SysMon->Get();
		if (S.PerCore.Num())
		{
			if (AccCoreSum.Num() != S.PerCore.Num()) { AccCoreSum.Init(0, S.PerCore.Num()); AccCoreN = 0; }
			for (int32 i = 0; i < S.PerCore.Num(); ++i) AccCoreSum[i] += S.PerCore[i];
			++AccCoreN;
		}
	}
	++AccN;
}

void ABenchGameMode::FlushCpuTiming(int32 TestIndex)
{
	const double N = FMath::Max(1, AccN);
	TSharedRef<FJsonObject> O = MakeShared<FJsonObject>();
	auto R2 = [](double v) { return FMath::RoundToDouble(v * 100) / 100; };
	O->SetNumberField(TEXT("gameThreadMs"), R2(AccGame / N)); O->SetNumberField(TEXT("renderThreadMs"), R2(AccRender / N));
	O->SetNumberField(TEXT("rhiThreadMs"), R2(AccRhi / N)); O->SetNumberField(TEXT("gpuMs"), R2(AccGpu / N));
	O->SetNumberField(TEXT("crowdSimMs"), R2(AccSim / N)); O->SetNumberField(TEXT("crowdSteps"), AccSteps);
	const int32 NAg = Crowd ? Crowd->NumAgents() : 0;
	O->SetNumberField(TEXT("agents"), NAg); O->SetNumberField(TEXT("debrisBodies"), AccBodies);
	O->SetBoolField(TEXT("cpuLoad"), bCpuLoad); O->SetBoolField(TEXT("cpuBound"), (AccGame / N) > (AccGpu / N) && (AccGame / N) > 0);
	if (AccCoreN && AccCoreSum.Num())
	{
		TArray<TSharedPtr<FJsonValue>> Cores; double All = 0, Busy = 0;
		for (double V : AccCoreSum) { const double A = V / AccCoreN; Cores.Add(MakeShared<FJsonValueNumber>(R2(A))); All += A; Busy = FMath::Max(Busy, A); }
		O->SetArrayField(TEXT("perCorePct"), Cores);
		O->SetNumberField(TEXT("cpuAllCorePct"), R2(All / AccCoreSum.Num()));
		O->SetNumberField(TEXT("cpuBusiestPct"), R2(Busy));
	}
	if (CpuTiming.Num() <= TestIndex) CpuTiming.SetNum(TestIndex + 1);
	CpuTiming[TestIndex] = O;
	UE_LOG(LogOmaCpu, Display, TEXT("OmaBench %s timing: game=%.2f render=%.2f rhi=%.2f gpu=%.2f ms/frame, sim=%.2f ms/frame (%d steps), agents=%d debris=%d cpuload=%d %s"),
		*GetTestId(), AccGame / N, AccRender / N, AccRhi / N, AccGpu / N, AccSim / N, AccSteps, NAg, AccBodies, bCpuLoad ? 1 : 0,
		(AccGame / N) > (AccGpu / N) ? TEXT("CPU-BOUND") : TEXT("gpu-bound"));
	if (bDynCheck) UE_LOG(LogOmaCpu, Display, TEXT("DYNCHECK %s %s min=%.0fcm at t=%.2fs (%s)"), *GetTestId(), DynMin >= 150.f ? TEXT("PASS") : TEXT("FAIL"), DynMin, DynMinT, *DynWhat);
	AccGame = AccRender = AccRhi = AccGpu = AccSim = 0; AccN = AccSteps = 0; AccCoreSum.Reset(); AccCoreN = 0; DynMin = FLT_MAX; DynWhat.Reset();
}
