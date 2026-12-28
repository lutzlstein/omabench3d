#pragma once
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "BenchGameMode.generated.h"

class UStaticMesh; class UMaterialInterface; class ACameraActor; class UFont;

UENUM()
enum class EBenchPhase : uint8 { Init, Warmup, Running, Done };

UCLASS()
class OMABENCH_API ABenchGameMode : public AGameModeBase
{
	GENERATED_BODY()
public:
	ABenchGameMode();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	void AbortRun();

	UPROPERTY() TObjectPtr<UStaticMesh> CubeMesh;
	UPROPERTY() TObjectPtr<UMaterialInterface> BaseMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> TowerMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> SignMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> StreetMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> RainMaterial;
	UPROPERTY() TArray<TObjectPtr<AActor>> Cars;
	UPROPERTY() TObjectPtr<UMaterialInterface> CrtMaterial;
	UPROPERTY() TObjectPtr<ACameraActor> Camera;
	UPROPERTY() TObjectPtr<UMaterialInterface> ChromeMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> GlassMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> EmitMaterial;
	UPROPERTY() TObjectPtr<UMaterialInterface> HoloMaterial;
	UPROPERTY() TArray<TObjectPtr<AActor>> T1Actors;
	UPROPERTY() TArray<TObjectPtr<AActor>> T2Actors;
	UPROPERTY() TArray<TObjectPtr<AActor>> T3Actors;
	UPROPERTY() TObjectPtr<AActor> CrowdHost;

	// Read-only state for the HUD.
	EBenchPhase GetPhase() const { return Phase; }
	double GetElapsed() const { return TotalElapsed; }
	double GetTotal() const { return (WarmupS + DurationS * Passes) * FMath::Max(1, TestIds.Num()); }
	FString GetTestId() const { return TestIds.IsValidIndex(CurrentTest) ? TestIds[CurrentTest] : FString(TEXT("T1")); }
	FString GetTestName() const { return TestName(GetTestId()); }
	int32 GetTestIndex() const { return CurrentTest; }
	int32 GetTestCount() const { return TestIds.Num(); }
	static FString TestName(const FString& Id) { return Id == TEXT("T2") ? FString(TEXT("Skyline")) : Id == TEXT("T3") ? FString(TEXT("Downpour")) : FString(TEXT("City Night")); }
	int32 GetPass() const { return FMath::Min(CurrentPass + 1, Passes); }
	int32 GetPasses() const { return Passes; }
	double GetLiveFps() const { return LiveFps; }
	const TArray<FString>& GetResultLines() const { return ResultLines; }
	FLinearColor Pal(const TCHAR* Key, FLinearColor Fallback) const { const FLinearColor* C = Palette.Find(Key); return C ? *C : Fallback; }
	FString GetThemeName() const { return ThemeName; }
	int32 GetPixelSize() const { return bNoPostFx ? 0 : PixelSize; }
	bool HudEnabled() const { return !bNoHud; }
	bool IsAborted() const { return bAborted; }
	const class FSysMon* GetSysMon() const { return SysMon.Get(); }
	FString GetRunId() const { return RunId; }
	FString GetMonitorTag() const { return (MonitorName.IsEmpty() ? FString(TEXT("AUTO")) : MonitorName + TEXT(" ") + MonitorHz + TEXT("HZ")) + TEXT(" // ") + Tier.ToUpper(); }
	FString GetTier() const { return Tier; }
	bool ShowSlowHint() const { return bSlowHint; }

	// Quality tier (3DMark-style): fixed internal render resolution + content/feature budgets.
	// Scores are only comparable within one tier.
	struct FTierCfg { const TCHAR* Name; int32 W, H; float Rain, Splash, Steam, Smoke, SearchScatter, TranslucencyPct; bool bHwrt; int32 Fog, FogGrid, FogZ, Shadow;
		int32 Cars, Peds, DebrisT2, DebrisT3; };   // T1-T3 embedded CPU load budgets
	static const FTierCfg& TierCfg(const FString& Name);
	const FTierCfg& Cfg() const { return TierCfg(Tier); }

private:
	void ParseArgs();
	void LoadPalette();
	void ApplyVideoSettings();
	void BuildScene();
	struct FCarLane { FVector Origin; FVector Dir; float Speed; float Len; float Phase; };
	void BuildSkyline();
	void UpdateSkyline(double T);
	void BuildDownpour();
	void UpdateDownpour(double T);
	void SetDownpourActive(bool bOn);
	UPROPERTY() TArray<TObjectPtr<class UNiagaraComponent>> DownpourFx;
	UPROPERTY() TObjectPtr<AActor> RainHost;
	UPROPERTY() TObjectPtr<class UExponentialHeightFogComponent> CityFog;
	UPROPERTY() TObjectPtr<AActor> FogBank;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> FogBankMID;
	UPROPERTY() TObjectPtr<class ADirectionalLight> MainSun;
	UPROPERTY() TObjectPtr<class ASkyLight> MainSkyLight;
	UPROPERTY() TObjectPtr<class APostProcessVolume> MainPPV;
	UPROPERTY() TArray<TObjectPtr<class USpotLightComponent>> Searchlights;
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> SkyMID;   // night sky dome (per-test cloud/glow params)
	void UpdateLightning(double T); int32 BoltEv = -1; float BoltAz = 0;
	void ApplySky(const FString& Id);
	struct FDrone { TObjectPtr<AActor> Actor; TObjectPtr<class USpotLightComponent> Search; TObjectPtr<class UPointLightComponent> NavL, NavR; int32 Index; };
	TArray<FDrone> Drones;   // actors are also held (GC-safe) via T3Actors
	UPROPERTY() TObjectPtr<class UMaterialInstanceDynamic> FailSign;
	UPROPERTY() TObjectPtr<class UPointLightComponent> FailLight;
	FLinearColor FailColor = FLinearColor::White; float FailBase = 0; FVector SparkPos = FVector::ZeroVector;
	TMap<FIntPoint, float> CellTop;            // top Z of each city tower cell (recorded by BuildScene, no RNG use)
	FVector RoofCentre = FVector::ZeroVector; float RoofTop = 0;
	UPROPERTY() TObjectPtr<AActor> Hero;
	UPROPERTY() TArray<TObjectPtr<class UMaterialInstanceDynamic>> HeroFlash;   // [red, blue]
	UPROPERTY() TArray<TObjectPtr<class UPointLightComponent>> HeroLights;      // [red, blue]
	UPROPERTY() TArray<TObjectPtr<AActor>> Traffic;
	// CPU load (BenchCpuLoad.cpp): MassEntity street traffic + crowd in the city, seeded Chaos debris in T2/T3.
	void BuildCpuLoad(); void ResetCpuLoad(); void UpdateCpuLoad(double T); void SampleCpuTiming(); void FlushCpuTiming(int32 TestIndex);
	struct FDebrisSite { FString Test; FVector Center, Extent; float ZMin, ZMax, Every, First; int32 PerBurst; FVector Vel; float Jitter, Spin;
		FVector BlastAt; TArray<float> BlastT; float BlastV; TArray<class UPrimitiveComponent*> Bodies; TArray<class UStaticMeshComponent*> Meshes;
		int32 Next = 0, Burst = 0, Blasts = 0; double NextT = 0;
		bool bStack = false; FVector StackMin = FVector::ZeroVector, StackMax = FVector::ZeroVector; };   // bStack: all bodies start as stacked cargo inside StackMin..StackMax
	TArray<FDebrisSite> Debris;                       // components are owned by the site actors (held in T2Actors / T3Actors)
	TSharedPtr<class FBenchCrowd> Crowd;
	TArray<double> AccCoreSum; int32 AccCoreN = 0;
	bool bCpuLoad = true, bDynCheck = false; float CpuScale = 1.f;
	double AccGame = 0, AccRender = 0, AccRhi = 0, AccGpu = 0, AccSim = 0; int32 AccN = 0, AccSteps = 0, AccBodies = 0;
	float DynMin = FLT_MAX; double DynMinT = 0; FString DynWhat;
	TArray<TSharedPtr<class FJsonObject>> CpuTiming;
	TArray<FCarLane> TrafficLanes;
	void ActivateTest(int32 Index);
	void SetFade(float Alpha);
	int32 RunCamPathCheck(float Clearance);
	TSharedRef<class FJsonObject> ApplyRtConfig(const FString& Id);
	TArray<FString> TestIds; int32 CurrentTest = 0;
	TArray<TArray<TArray<float>>> TestPassFrames;
	TArray<TSharedPtr<class FJsonObject>> RtConfigs;
	void UpdateCamera(double T);
	void UpdateCars(double T);
	TArray<FCarLane> Lanes;
	void WriteProgress(const TCHAR* State);
	void FinishRun();
	void FillCommon(const TSharedRef<class FJsonObject>& Root) const;
	TSharedPtr<class FSysMon> SysMon; TSharedPtr<class IInputProcessor> EscProc;
	bool bAborted = false, bNoSysmon = false;
	static bool WriteJsonAtomic(const FString& Path, const TSharedRef<class FJsonObject>& Obj);

	EBenchPhase Phase = EBenchPhase::Init;
	double PhaseTime = 0.0, PathTime = 0.0, LastProgress = -10.0, TotalElapsed = 0.0;
	int32 InitFrames = 0;
	int32 Passes = 3, CurrentPass = 0;
	double WarmupS = 10.0, DurationS = 60.0;
	bool bQuick = false;
	int32 ResX = 2560, ResY = 1440;
	bool bFullscreen = false;
	FString Tier = TEXT("standard"); bool bSlowHint = false, bProfileGpu = false; FString DevShotDir; int32 DevShotN = 0; double DevShotNext = 0; double SlowAccum = 0; int32 ProfiledTest = -1; float RenderPct = 100;
	FString MonitorName, MonitorHz, ResultsPath, ProgressPath, RunId, StartedAt;
	bool bExitRequested = false, bNoHud = false, bNoPostFx = false;
	double LiveFps = 0.0, FpsAccumT = 0.0, DoneHold = 0.0; int32 FpsAccumN = 0; int32 ExitCode = 0; int32 PixelSize = 4;
	TMap<FString, FLinearColor> Palette; FString ThemeName = TEXT("fallback-phosphor");
	TArray<FString> ResultLines;
	TArray<float> CurrentFrames;           // ms, bounded by reserve
	TArray<TArray<float>> PassFrames;
};
