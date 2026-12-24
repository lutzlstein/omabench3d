// CPU load, part 1: street traffic + pedestrian crowd on the City Night grid, simulated with MassEntity.
// Fixed 60 Hz steps driven by the test's path time (state is a pure function of the seed and the step
// count, independent of frame rate); rendered through instanced static meshes, interpolated between steps.
#pragma once
#include "CoreMinimal.h"
#include "Mass/EntityElementTypes.h"
#include "Mass/EntityHandle.h"
#include "BenchCrowd.generated.h"

USTRUCT() struct FBenchCarFragment : public FMassFragment
{
	GENERATED_BODY()
	int32 Id = 0, Lane = 0, Leader = 0; float S = 0, V = 0, V0 = 0, Len = 450;
};
USTRUCT() struct FBenchPedFragment : public FMassFragment
{
	GENERATED_BODY()
	// Walks a sidewalk line: Axis 0 = along an x-street (moves in Y), 1 = along a y-street (moves in X).
	int32 Id = 0, Street = 0, Cross = -1, Corners = 0; uint8 Axis = 0, Mode = 0; int8 Dir = 1, Side = 1;
	float U = 0, Lat = 0, V = 0, V0 = 0, Corner = 0, Phase = 0; uint32 Seed = 0;
};
USTRUCT() struct FBenchRenderFragment : public FMassFragment
{
	GENERATED_BODY()
	int32 Ism = 0, Inst = 0; FVector3f P0 = FVector3f::ZeroVector, P1 = FVector3f::ZeroVector; float Yaw0 = 0, Yaw1 = 0;
};

class UInstancedStaticMeshComponent; class UStaticMesh; class UMaterialInterface;
struct FMassEntityManager;

class FBenchCrowd
{
public:
	struct FConfig { int32 Cars = 0, Peds = 0; uint32 Seed = 1;
			float MinCarGap = 1200.f; int32 AvoidRing = 1; int32 LookAheadN = 8; bool bLookAhead = false;
			bool bPackCorridor = false; float MarketFrac = 0.05f; float MaxLat = 50.f; };
	struct FStreet { float C, H, Sw; };
	struct FLane { uint8 Axis; int32 Street; int8 Dir; float Off, A, B; };
	FBenchCrowd(UWorld* World, AActor* Host, const FConfig& Cfg, TFunctionRef<UInstancedStaticMeshComponent*(int32 Kind, int32 Variant)> MakeIsm);
	~FBenchCrowd();
	void Reset();                    // back to the seeded initial state (test start / every pass)
	void Advance(double PathTime);   // fixed steps up to PathTime, then interpolated instance transforms
	int32 NumAgents() const { return NCars + NPeds; }
	// Per-frame cost of the last Advance (ms, game thread wall time) and steps taken.
	double LastMs = 0; int32 LastSteps = 0;
	double LastStepMs = 0;               // the fixed steps alone (no instance-transform upload)
	int32 MaxCatchUp = 30;
	// Distance from P to the nearest agent (dev clearance check).
	float NearestAgent(const FVector& P) const;
	static constexpr double Dt = 1.0 / 60.0;
private:
	void Step(double T);
	void Render(double Alpha);
	int32 NextCross(uint8 Axis, float U, int8 Dir) const;   // index of next perpendicular street ahead
	bool Green(uint8 Axis, int32 Street, int32 Cross, double T, bool bWalk) const;
	bool NoCross(uint8 Axis, int32 Street, int32 Cross) const;
	void PedNextCorner(FBenchPedFragment& P) const;
	FVector2f PedPos(const FBenchPedFragment& P) const;
	TSharedPtr<FMassEntityManager> EM;
	TUniquePtr<struct FMassEntityQuery> CarQ, PedQ, RenderQ;
	TArray<FStreet> XS, YS; TArray<FLane> Lanes;
	TArray<float> CarS, CarV, CarLen; TArray<FVector2f> PedP, PedD;   // per-id snapshots from the previous step
	TArray<int32> CellStart, CellItems; int32 GridN = 0; float GridMin = -56000, GridCell = 200;
	TArray<TWeakObjectPtr<UInstancedStaticMeshComponent>> Isms; TArray<TArray<FTransform>> Xf;
	struct FInit { TArray<FBenchCarFragment> Cars; TArray<FBenchPedFragment> Peds; } Init;
	TArray<FMassEntityHandle> CarE, PedE;
	int32 NCars = 0, NPeds = 0, AvenueIdx = -1, AvoidRing = 1; uint64 StepN = 0; double SimT = 0;
		float MinCarGap = 1200.f, MaxLat = 50.f; int32 LookAheadN = 8; bool bLookAhead = false, bFresh = true;
};
