#include "BenchCrowd.h"
#include "MassEntityManager.h"
#include "MassEntityManagerStorage.h"
#include "MassEntityQuery.h"
#include "MassExecutionContext.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Async/ParallelFor.h"
#include "HAL/PlatformTime.h"

DEFINE_LOG_CATEGORY_STATIC(LogOmaCrowd, Log, All);

namespace
{
	inline uint32 Hash(uint32 X) { X ^= X >> 16; X *= 0x7feb352du; X ^= X >> 15; X *= 0x846ca68bu; X ^= X >> 16; return X; }
	inline float Hash01(uint32 A, uint32 B) { return float(Hash(A * 0x9E3779B9u ^ Hash(B + 0x632BE5ABu)) >> 8) / 16777216.f; }
	// Signal plan per intersection (26 s): x-street traffic green 0-10, amber 10-12, all red 12-13,
	// y-street green 13-23, amber 23-25, all red 25-26. Offsets are hashed per intersection.
	constexpr double Cycle = 26.0;
	inline int32 SignalState(uint8 Axis, int32 IX, int32 IY, double T, uint32 Seed)
	{
		const double C = FMath::Fmod(T + Hash01(uint32(IX * 131 + IY * 7919), Seed) * Cycle, Cycle);
		if (Axis == 0) return C < 10 ? 0 : C < 12 ? 1 : 2;
		return (C >= 13 && C < 23) ? 0 : (C >= 23 && C < 25) ? 1 : 2;
	}
	inline float AngleLerp(float A, float B, float T) { return A + FMath::FindDeltaAngleDegrees(A, B) * T; }
}

FBenchCrowd::FBenchCrowd(UWorld* World, AActor* Host, const FConfig& Cfg, TFunctionRef<UInstancedStaticMeshComponent*(int32 Kind, int32 Variant)> MakeIsm)
{
	// Street grid (matches BuildScene): x-streets every 5 km of x (avenue x=0 and boulevards x=+-10 km are
	// 30 m wide), y-streets every 6 km of y (boulevards y=-12, 12, 30 km). Lanes / kerb lines in cm.
	for (int32 k = -11; k <= 11; ++k) { const bool W = k == 0 || FMath::Abs(k) == 2; XS.Add({ k * 5000.f, W ? 1500.f : 500.f, W ? 900.f : 300.f }); if (k == 0) AvenueIdx = XS.Num() - 1; }
	for (int32 k = -9; k <= 9; ++k) { const bool W = k == -2 || k == 2 || k == 5; YS.Add({ k * 6000.f, W ? 1500.f : 500.f, W ? 900.f : 300.f }); }
	auto AddLanes = [&](uint8 Axis, int32 Si, const FStreet& S, TArray<TPair<float, float>> Ranges)
	{
		const TArray<float> Offs = S.H > 1000 ? TArray<float>{ 250.f, 600.f } : TArray<float>{ 150.f };
		for (const auto& R : Ranges) for (int8 D : { int8(1), int8(-1) }) for (float O : Offs)
			Lanes.Add({ Axis, Si, D, (Axis == 0 ? -D : D) * O, R.Key, R.Value });   // right-hand traffic
	};
	// The T3 market block (avenue y 0..10 km) and the cordoned collapse site at the avenue x y=12 km are closed to traffic.
	for (int32 i = 0; i < XS.Num(); ++i) AddLanes(0, i, XS[i], i == AvenueIdx ? TArray<TPair<float, float>>{ { -55000.f, -700.f }, { 14000.f, 55000.f } } : TArray<TPair<float, float>>{ { -55000.f, 55000.f } });
	for (int32 j = 0; j < YS.Num(); ++j) { const bool bClosed = YS[j].C >= 0 && YS[j].C <= 12000; AddLanes(1, j, YS[j], bClosed ? TArray<TPair<float, float>>{ { -55000.f, -2000.f }, { 2000.f, 55000.f } } : TArray<TPair<float, float>>{ { -55000.f, 55000.f } }); }

	AvoidRing = FMath::Clamp(Cfg.AvoidRing, 1, 4); LookAheadN = FMath::Clamp(Cfg.LookAheadN, 4, 24); bLookAhead = Cfg.bLookAhead; MinCarGap = Cfg.MinCarGap; MaxLat = Cfg.MaxLat;
	FRandomStream Rng(int32(Cfg.Seed));
	// Cars: share of each lane by length, wide streets weighted x2 (most of what the cameras see).
	TArray<int32> Pick;   // ISM per agent (cars first, then pedestrians)
	{
		auto Wt = [&](const FLane& L) { return double(L.B - L.A) * ((L.Axis == 0 ? XS[L.Street].H : YS[L.Street].H) > 1000 ? 2.0 : 1.0); };
		double Sum = 0; for (const FLane& L : Lanes) Sum += Wt(L);
		double Acc = 0; int32 Made = 0;
		for (int32 li = 0; li < Lanes.Num(); ++li)
		{
			const FLane& L = Lanes[li]; const float Len = L.B - L.A; Acc += Wt(L);
			const int32 N = FMath::Clamp(int32(FMath::RoundToDouble(Cfg.Cars * Acc / Sum)) - Made, 0, int32(Len / FMath::Max(400.f, Cfg.MinCarGap)));
			const int32 First = Init.Cars.Num();
			for (int32 k = 0; k < N; ++k)
			{
				FBenchCarFragment C; C.Id = Init.Cars.Num(); C.Lane = li;
				C.S = (k + 0.35f * Rng.FRand()) * Len / N; C.V0 = Rng.FRandRange(1000.f, 1600.f); C.V = C.V0 * 0.8f;
				const int32 Kind = Rng.FRand() < 0.7f ? 0 : 1; C.Len = Kind ? 600.f : 480.f;
				C.Leader = k + 1 < N ? C.Id + 1 : First;
				Pick.Add(Kind * 6 + Rng.RandRange(0, 5));
				Init.Cars.Add(C); CarLen.Add(C.Len); CarS.Add(C.S); CarV.Add(C.V);
			}
			Made += N;
		}
	}
	NCars = Init.Cars.Num();
	// Pedestrians: kerb lines of every street; the T3 market (avenue y 0..10.5 km) and the avenue get a
	// larger share; positions avoid crossings; each walks at 1.1-1.65 m/s, deciding at every corner.
	struct FLine { uint8 Axis; int32 Street; int8 Side; double W; };
	TArray<FLine> Lines; double LSum = 0;
	for (int32 i = 0; i < XS.Num(); ++i) for (int8 s : { int8(1), int8(-1) }) { const double W = (i == AvenueIdx ? 5.0 : XS[i].H > 1000 ? 2.0 : 1.0); Lines.Add({ 0, i, s, W }); LSum += W; }
	for (int32 j = 0; j < YS.Num(); ++j) for (int8 s : { int8(1), int8(-1) }) { const double W = YS[j].H > 1000 ? 2.0 : 1.0; Lines.Add({ 1, j, s, W }); LSum += W; }
	const FLine Market[2] = { { 0, AvenueIdx, 1, 0 }, { 0, AvenueIdx, -1, 0 } };
	// Market kerb is ~102 m x 2 sides; 12% of a Standard crowd was 1 ped / 34 cm — a solid wall.
	// Cap at ~5% and enforce 1.4 m spacing along U, spread laterally toward the stalls (away from the camera).
	TArray<float> MarketU[2];
	const float MarketSep = 140.f;
	TArray<float> CorrU[2];
	const float CorrSep = 100.f;
	auto TooClose = [&](const TArray<float>& A, float U, float Sep) { for (float V : A) if (FMath::Abs(V - U) < Sep) return true; return false; };
	for (int32 p = 0; p < Cfg.Peds; ++p)
	{
		FBenchPedFragment P; P.Id = p; P.Seed = Hash(uint32(p) * 2654435761u + Cfg.Seed);
		bool bMarket = Cfg.MarketFrac > 0.f && Rng.FRand() < Cfg.MarketFrac;
		bool bCorr = false;
		const FLine* L = nullptr;
		int32 MSide = 0;
		if (bMarket)
		{
			MSide = Rng.RandRange(0, 1); float U = 0; int32 Tries = 16; bool bOk = false;
			while (Tries-- && !bOk) { U = Rng.FRandRange(200.f, 10400.f); bOk = !TooClose(MarketU[MSide], U, MarketSep); }
			if (bOk) { L = &Market[MSide]; P.U = U; MarketU[MSide].Add(U); }
			else bMarket = false;
		}
		if (!bMarket && Cfg.bPackCorridor && Rng.FRand() < 0.22f)
		{
			MSide = Rng.RandRange(0, 1); float U = 0; int32 Tries = 12; bool bOk = false;
			while (Tries-- && !bOk) { U = Rng.FRandRange(-38000.f, -1500.f); bOk = !TooClose(CorrU[MSide], U, CorrSep); }
			if (bOk) { L = &Market[MSide]; P.U = U; CorrU[MSide].Add(U); bCorr = true; }
		}
		if (!bMarket && !bCorr) { double R = Rng.FRand() * LSum; for (const FLine& X : Lines) { R -= X.W; if (R <= 0) { L = &X; break; } } if (!L) L = &Lines.Last(); }
		P.Axis = L->Axis; P.Street = L->Street; P.Side = L->Side; P.Dir = Rng.FRand() < 0.5f ? 1 : -1;
		if (!bMarket && !bCorr)
		{
			// Keep general avenue walkers off the market stretch (they already have the rest of the 108 km).
			if (L->Axis == 0 && L->Street == AvenueIdx)
			{
				P.U = Rng.FRand() < 0.5f ? Rng.FRandRange(-54000.f, -800.f) : Rng.FRandRange(11000.f, 54000.f);
			}
			else P.U = Rng.FRandRange(-54000.f, 54000.f);
		}
		const TArray<FStreet>& Perp = P.Axis == 0 ? YS : XS;
		for (const FStreet& S : Perp) if (FMath::Abs(P.U - S.C) < S.Sw + 30.f) P.U = S.C + (P.U >= S.C ? 1.f : -1.f) * (S.Sw + 30.f);
		P.V0 = Rng.FRandRange(110.f, 165.f); P.V = P.V0;
		P.Lat = bMarket ? Rng.FRandRange(40.f, 200.f) : bCorr ? Rng.FRandRange(30.f, 160.f) : Rng.FRandRange(-30.f, 30.f);
		P.Phase = Rng.FRandRange(0.f, 6.28f);
		const float KR = Rng.FRand(); const int32 Kind = KR < 0.45f ? 0 : KR < 0.75f ? 1 : 2;
		Pick.Add(12 + Kind * 5 + Rng.RandRange(0, 4));
		PedNextCorner(P); Init.Peds.Add(P);
	}
	NPeds = Init.Peds.Num();
	PedP.SetNum(NPeds); PedD.SetNum(NPeds);

	// Instanced meshes: 0..11 cars (2 meshes x 6 liveries), 12..26 pedestrians (3 meshes x 5 neon accents).
	TArray<int32> Count; Count.SetNumZeroed(27);
	for (int32 K : Pick) Count[K]++;
	Isms.SetNum(27); Xf.SetNum(27);
	TArray<int32> InstIdx; InstIdx.SetNum(Pick.Num());
	TArray<int32> Next; Next.SetNumZeroed(27);
	for (int32 i = 0; i < Pick.Num(); ++i) InstIdx[i] = Next[Pick[i]]++;
	for (int32 k = 0; k < 27; ++k)
	{
		if (!Count[k]) continue;
		UInstancedStaticMeshComponent* C = MakeIsm(k < 12 ? k / 6 : 2 + (k - 12) / 5, k < 12 ? k % 6 : (k - 12) % 5);
		if (!C) continue;
		Xf[k].Init(FTransform(FVector(0, 0, -100000)), Count[k]);
		C->AddInstances(Xf[k], false, true, false);
		Isms[k] = C;
	}

	EM = MakeShareable(new FMassEntityManager(Host));
	FMassEntityManagerStorageInitParams IP; IP.Emplace<FMassEntityManager_InitParams_Concurrent>();
	EM->Initialize(IP); EM->PostInitialize();
	const FMassArchetypeHandle CarA = EM->CreateArchetype(TArray<const UScriptStruct*>{ FBenchCarFragment::StaticStruct(), FBenchRenderFragment::StaticStruct() });
	const FMassArchetypeHandle PedA = EM->CreateArchetype(TArray<const UScriptStruct*>{ FBenchPedFragment::StaticStruct(), FBenchRenderFragment::StaticStruct() });
	{ auto Ctx = EM->BatchCreateEntities(CarA, NCars, CarE); }
	{ auto Ctx = EM->BatchCreateEntities(PedA, NPeds, PedE); }
	for (int32 i = 0; i < NCars; ++i) { FBenchRenderFragment& R = EM->GetFragmentDataChecked<FBenchRenderFragment>(CarE[i]); R.Ism = Pick[i]; R.Inst = InstIdx[i]; }
	for (int32 i = 0; i < NPeds; ++i) { FBenchRenderFragment& R = EM->GetFragmentDataChecked<FBenchRenderFragment>(PedE[i]); R.Ism = Pick[NCars + i]; R.Inst = InstIdx[NCars + i]; }
	CarQ = MakeUnique<FMassEntityQuery>(EM); CarQ->AddRequirement<FBenchCarFragment>(EMassFragmentAccess::ReadWrite); CarQ->AddRequirement<FBenchRenderFragment>(EMassFragmentAccess::ReadWrite);
	PedQ = MakeUnique<FMassEntityQuery>(EM); PedQ->AddRequirement<FBenchPedFragment>(EMassFragmentAccess::ReadWrite); PedQ->AddRequirement<FBenchRenderFragment>(EMassFragmentAccess::ReadWrite);
	RenderQ = MakeUnique<FMassEntityQuery>(EM); RenderQ->AddRequirement<FBenchRenderFragment>(EMassFragmentAccess::ReadOnly);
	GridN = FMath::CeilToInt(-2 * GridMin / GridCell); CellStart.SetNum(GridN * GridN + 1); CellItems.SetNum(NPeds);
	Reset();
	UE_LOG(LogOmaCrowd, Display, TEXT("OmaBench crowd: %d cars on %d lanes, %d pedestrians (MassEntity, %.0f Hz fixed step)"), NCars, Lanes.Num(), NPeds, 1.0 / Dt);
}

FBenchCrowd::~FBenchCrowd() { CarQ.Reset(); PedQ.Reset(); RenderQ.Reset(); if (EM) EM->Deinitialize(); EM.Reset(); }

FVector2f FBenchCrowd::PedPos(const FBenchPedFragment& P) const
{
	if (P.Axis == 0) { const FStreet& S = XS[P.Street]; return FVector2f(S.C + P.Side * S.Sw + P.Lat, P.U); }
	const FStreet& S = YS[P.Street]; return FVector2f(P.U, S.C + P.Side * S.Sw + P.Lat);
}

int32 FBenchCrowd::NextCross(uint8 Axis, float U, int8 Dir) const
{
	const TArray<FStreet>& P = Axis == 0 ? YS : XS;
	if (Dir > 0) { for (int32 j = 0; j < P.Num(); ++j) if (P[j].C - P[j].Sw > U) return j; }
	else { for (int32 j = P.Num() - 1; j >= 0; --j) if (P[j].C + P[j].Sw < U) return j; }
	return -1;
}

void FBenchCrowd::PedNextCorner(FBenchPedFragment& P) const
{
	P.Mode = 0; P.Cross = NextCross(P.Axis, P.U, P.Dir);
	const TArray<FStreet>& Perp = P.Axis == 0 ? YS : XS;
	P.Corner = P.Cross >= 0 ? Perp[P.Cross].C - P.Dir * Perp[P.Cross].Sw : P.Dir * 54500.f;
}

bool FBenchCrowd::NoCross(uint8 Axis, int32 Street, int32 Cross) const
{
	// Nobody walks across the avenue through the T3 market / collapse site (the camera walks there).
	return Axis == 1 && Cross == AvenueIdx && YS[Street].C >= -1000.f && YS[Street].C <= 13000.f;
}

bool FBenchCrowd::Green(uint8 Axis, int32 Street, int32 Cross, double T, bool bWalk) const
{
	const int32 IX = Axis == 0 ? Street : Cross, IY = Axis == 0 ? Cross : Street;
	const int32 S = SignalState(Axis, IX, IY, T, 77u);
	return bWalk ? S == 0 : S != 2;
}

void FBenchCrowd::Reset()
{
	ParallelFor(TEXT("OmaCrowdReset"), NCars + NPeds, 256, [&](int32 i)
	{
		if (i < NCars) { EM->GetFragmentDataChecked<FBenchCarFragment>(CarE[i]) = Init.Cars[i]; }
		else { EM->GetFragmentDataChecked<FBenchPedFragment>(PedE[i - NCars]) = Init.Peds[i - NCars]; }
	});
	SimT = 0; StepN = 0; bFresh = true;
	Step(0.0);           // fills P1 from the initial state
	bFresh = true;
}

void FBenchCrowd::Step(double T)
{
	const float dt = bFresh ? 0.f : float(Dt);
	FMassExecutionContext Ctx = EM->CreateExecutionContext(dt);
	// 1. Snapshots of the previous step (per id), so every agent reads a consistent state in parallel.
	CarQ->ForEachEntityChunk(Ctx, [&](FMassExecutionContext& C) { for (const FBenchCarFragment& F : C.GetFragmentView<FBenchCarFragment>()) { CarS[F.Id] = F.S; CarV[F.Id] = F.V; } });
	PedQ->ForEachEntityChunk(Ctx, [&](FMassExecutionContext& C) { for (const FBenchPedFragment& F : C.GetFragmentView<FBenchPedFragment>()) { PedP[F.Id] = PedPos(F); PedD[F.Id] = F.Axis == 0 ? FVector2f(0, F.Dir) : FVector2f(F.Dir, 0); } });
	// 2. Spatial hash of pedestrians (counting sort by cell; id order inside a cell -> deterministic).
	FMemory::Memzero(CellStart.GetData(), CellStart.Num() * sizeof(int32));
	auto CellOf = [&](const FVector2f& P) { const int32 X = FMath::Clamp(int32((P.X - GridMin) / GridCell), 0, GridN - 1), Y = FMath::Clamp(int32((P.Y - GridMin) / GridCell), 0, GridN - 1); return Y * GridN + X; };
	for (int32 i = 0; i < NPeds; ++i) CellStart[CellOf(PedP[i]) + 1]++;
	for (int32 c = 1; c < CellStart.Num(); ++c) CellStart[c] += CellStart[c - 1];
	{ TArray<int32> Fill; Fill.SetNumUninitialized(CellStart.Num()); FMemory::Memcpy(Fill.GetData(), CellStart.GetData(), CellStart.Num() * sizeof(int32)); for (int32 i = 0; i < NPeds; ++i) CellItems[Fill[CellOf(PedP[i])]++] = i; }

	// 3. Cars: IDM car-following on the ring of their lane + stop lines at red / amber signals.
	CarQ->ForEachEntityChunk(Ctx, [&](FMassExecutionContext& C)
	{
		TArrayView<FBenchCarFragment> Cars = C.GetMutableFragmentView<FBenchCarFragment>(); TArrayView<FBenchRenderFragment> Rs = C.GetMutableFragmentView<FBenchRenderFragment>();
		ParallelFor(TEXT("OmaCars"), Cars.Num(), 64, [&](int32 i)
		{
			FBenchCarFragment& Car = Cars[i]; FBenchRenderFragment& R = Rs[i]; const FLane& L = Lanes[Car.Lane]; const float Len = L.B - L.A;
			const float S0 = 250, Th = 1.2f, A = 250, B = 400;
			auto Idm = [&](float Gap, float Dv) { const float Ss = S0 + FMath::Max(0.f, Car.V * Th + Car.V * Dv / (2 * FMath::Sqrt(A * B))); return A * (1 - FMath::Square(FMath::Square(Car.V / Car.V0)) - FMath::Square(Ss / FMath::Max(Gap, 1.f))); };
			const bool bSelf = Car.Leader == Car.Id;
			const float Gap = bSelf ? Len - Car.Len : FMath::Fmod(CarS[Car.Leader] - Car.S + Len, Len) - 0.5f * (CarLen[Car.Leader] + Car.Len);
			float Acc = Idm(Gap, Car.V - (bSelf ? Car.V : CarV[Car.Leader]));
			const float W = L.Dir > 0 ? L.A + Car.S : L.B - Car.S, Front = W + L.Dir * Car.Len * 0.5f;
			const TArray<FStreet>& P = L.Axis == 0 ? YS : XS;
			for (int32 k = 0; k < P.Num(); ++k)
			{
				const int32 j = L.Dir > 0 ? k : P.Num() - 1 - k;
				const float Stop = P[j].C - L.Dir * (P[j].H + 150.f), D = L.Dir * (Stop - Front);
				if (D <= 0 || (L.Dir > 0 ? Stop > L.B : Stop < L.A)) continue;
				if (D < 6000.f)
				{
					const int32 Sig = SignalState(L.Axis, L.Axis == 0 ? L.Street : j, L.Axis == 0 ? j : L.Street, T, 77u);
					if (Sig == 2 || (Sig == 1 && D > Car.V * Car.V / (2 * B))) Acc = FMath::Min(Acc, Idm(D, Car.V));
				}
				break;
			}
			Car.V = FMath::Clamp(Car.V + Acc * dt, 0.f, Car.V0 * 1.1f); Car.S += Car.V * dt;
			bool bWrap = false; if (Car.S >= Len) { Car.S -= Len; bWrap = true; }
			const float W2 = L.Dir > 0 ? L.A + Car.S : L.B - Car.S;
			const FStreet& St = L.Axis == 0 ? XS[L.Street] : YS[L.Street];
			R.P0 = R.P1; R.Yaw0 = R.Yaw1;
			R.P1 = L.Axis == 0 ? FVector3f(St.C + L.Off, W2, 0) : FVector3f(W2, St.C + L.Off, 0);
			R.Yaw1 = L.Axis == 0 ? (L.Dir > 0 ? 90.f : -90.f) : (L.Dir > 0 ? 0.f : 180.f);
			if (bWrap || bFresh) { R.P0 = R.P1; R.Yaw0 = R.Yaw1; }
		});
	});
	// 4. Pedestrians: follow / sidestep neighbours (3x3 cells of 2 m), wait for the walk phase, choose at corners.
	PedQ->ForEachEntityChunk(Ctx, [&](FMassExecutionContext& C)
	{
		TArrayView<FBenchPedFragment> Peds = C.GetMutableFragmentView<FBenchPedFragment>(); TArrayView<FBenchRenderFragment> Rs = C.GetMutableFragmentView<FBenchRenderFragment>();
		ParallelFor(TEXT("OmaPeds"), Peds.Num(), 64, [&](int32 i)
		{
			FBenchPedFragment& P = Peds[i]; FBenchRenderFragment& R = Rs[i];
			const FVector2f Me = PedP[P.Id], D = PedD[P.Id], N = P.Axis == 0 ? FVector2f(1, 0) : FVector2f(0, 1);
			float VMax = P.V0, Push = 0;
			const int32 CX = FMath::Clamp(int32((Me.X - GridMin) / GridCell), 0, GridN - 1), CY = FMath::Clamp(int32((Me.Y - GridMin) / GridCell), 0, GridN - 1);
			const int32 Ring = AvoidRing; const float MaxD = 150.f * float(Ring);
			for (int32 y = FMath::Max(0, CY - Ring); y <= FMath::Min(GridN - 1, CY + Ring); ++y) for (int32 x = FMath::Max(0, CX - Ring); x <= FMath::Min(GridN - 1, CX + Ring); ++x)
			{
				const int32 Cell = y * GridN + x;
				for (int32 n = CellStart[Cell]; n < CellStart[Cell + 1]; ++n)
				{
					const int32 O = CellItems[n]; if (O == P.Id) continue;
					const FVector2f Rel = PedP[O] - Me; const float D2 = Rel.SizeSquared(); if (D2 > MaxD * MaxD) continue;
					const float A = FVector2f::DotProduct(Rel, D), Lr = FVector2f::DotProduct(Rel, N);
					const float Sg = Lr != 0 ? FMath::Sign(Lr) : (O < P.Id ? 1.f : -1.f);
					if (A > 0 && FMath::Abs(Lr) < 45.f)
					{
						if (FVector2f::DotProduct(PedD[O], D) > 0.5f) VMax = FMath::Min(VMax, FMath::Max(0.f, (A - 60.f) * 1.5f));
						else Push -= Sg * (45.f - FMath::Abs(Lr)) * 2.f;   // oncoming: step aside
					}
					if (D2 < 55.f * 55.f) Push -= Sg * (55.f - FMath::Sqrt(D2)) * 2.f;
				}
			}
			if (bLookAhead)
			{
				FVector2f Ahead = Me;
				for (int32 s = 1; s <= LookAheadN; ++s)
				{
					Ahead += D * 70.f;
					const int32 AX = FMath::Clamp(int32((Ahead.X - GridMin) / GridCell), 0, GridN - 1);
					const int32 AY = FMath::Clamp(int32((Ahead.Y - GridMin) / GridCell), 0, GridN - 1);
					const int32 Cell = AY * GridN + AX; int32 NFwd = 0;
					for (int32 n = CellStart[Cell]; n < CellStart[Cell + 1]; ++n)
					{ const int32 O = CellItems[n]; if (FVector2f::DotProduct(PedD[O], D) > 0.3f) ++NFwd; }
					if (NFwd > 3) VMax = FMath::Min(VMax, P.V0 * FMath::Max(0.15f, 1.f - 0.09f * float(s) - 0.04f * float(NFwd)));
				}
			}
			P.Lat = FMath::Clamp(P.Lat + (FMath::Clamp(Push, -80.f, 80.f) - 0.3f * P.Lat) * dt, -MaxLat, MaxLat);
			const TArray<FStreet>& Perp = P.Axis == 0 ? YS : XS;
			if (P.Mode == 2)   // waiting at the kerb for the walk phase
			{
				P.V = 0;
				if (Green(P.Axis, P.Street, P.Cross, T, true)) { P.Mode = 1; P.Corner = Perp[P.Cross].C + P.Dir * Perp[P.Cross].Sw; }
			}
			else
			{
				P.V = FMath::FInterpConstantTo(P.V, VMax, dt, 150.f); P.U += P.Dir * P.V * dt;
				if (P.Dir * (P.U - P.Corner) >= 0)
				{
					P.U = P.Corner;
					if (P.Mode == 1) PedNextCorner(P);                                   // reached the far kerb
					else if (P.Cross < 0) { P.Dir = -P.Dir; PedNextCorner(P); }         // city edge: turn back
					else if (Hash01(P.Seed, uint32(P.Corners++)) < 0.4f || NoCross(P.Axis, P.Street, P.Cross))
					{   // turn the block corner onto the cross street's near kerb, walking away from this street
						const TArray<FStreet>& Own = P.Axis == 0 ? XS : YS;
						const float NewU = Own[P.Street].C + P.Side * Own[P.Street].Sw + P.Lat;
						const int8 NewDir = P.Side; P.Side = -P.Dir; P.Dir = NewDir; P.Street = P.Cross; P.Axis = 1 - P.Axis; P.U = NewU; P.Lat = 0;
						PedNextCorner(P);
					}
					else if (Green(P.Axis, P.Street, P.Cross, T, true)) { P.Mode = 1; P.Corner = Perp[P.Cross].C + P.Dir * Perp[P.Cross].Sw; }
					else P.Mode = 2;
				}
			}
			P.Phase += P.V * dt * 0.055f;
			const FVector2f Pos = PedPos(P);
			R.P0 = R.P1; R.Yaw0 = R.Yaw1;
			R.P1 = FVector3f(Pos.X, Pos.Y, 2.5f * FMath::Abs(FMath::Sin(P.Phase)));
			R.Yaw1 = (P.Axis == 0 ? (P.Dir > 0 ? 90.f : -90.f) : (P.Dir > 0 ? 0.f : 180.f)) + 4.f * FMath::Sin(P.Phase * 0.5f);
			if (bFresh) { R.P0 = R.P1; R.Yaw0 = R.Yaw1; }
		});
	});
	bFresh = false; ++StepN;
}

void FBenchCrowd::Render(double Alpha)
{
	const float A = float(FMath::Clamp(Alpha, 0.0, 1.0));
	FMassExecutionContext Ctx = EM->CreateExecutionContext(0.f);
	RenderQ->ForEachEntityChunk(Ctx, [&](FMassExecutionContext& C)
	{
		TConstArrayView<FBenchRenderFragment> Rs = C.GetFragmentView<FBenchRenderFragment>();
		ParallelFor(TEXT("OmaCrowdXf"), Rs.Num(), 256, [&](int32 i)
		{
			const FBenchRenderFragment& R = Rs[i];
			if (Xf.IsValidIndex(R.Ism) && Xf[R.Ism].IsValidIndex(R.Inst))
				Xf[R.Ism][R.Inst] = FTransform(FRotator(0, AngleLerp(R.Yaw0, R.Yaw1, A), 0), FVector(FMath::Lerp(R.P0, R.P1, A)));
		});
	});
	for (int32 k = 0; k < Isms.Num(); ++k) if (UInstancedStaticMeshComponent* C = Isms[k].Get()) if (Xf[k].Num())
		C->BatchUpdateInstancesTransforms(0, Xf[k], /*bWorldSpace*/ true, /*bMarkRenderStateDirty*/ true, /*bTeleport*/ true);
}

void FBenchCrowd::Advance(double PathTime)
{
	const double T0 = FPlatformTime::Seconds(); LastSteps = 0;
	// Catch up in fixed steps; at most 30 per frame, so a hitch lags (and later catches up) instead of
	// dropping steps: the agent state stays a pure function of the step count.
	while (SimT + Dt <= PathTime && LastSteps < MaxCatchUp) { SimT += Dt; Step(SimT); ++LastSteps; }
	LastStepMs = (FPlatformTime::Seconds() - T0) * 1000.0;
	// Shown one step behind: P0 = SimT - Dt, P1 = SimT, so PathTime - Dt lies between them.
	Render((PathTime - SimT) / Dt);
	LastMs = (FPlatformTime::Seconds() - T0) * 1000.0;
}

float FBenchCrowd::NearestAgent(const FVector& P) const
{
	float Best = FLT_MAX;
	for (const TArray<FTransform>& A : Xf) for (const FTransform& X : A) Best = FMath::Min(Best, float(FVector::Dist(X.GetLocation(), P)));
	return Best;
}
