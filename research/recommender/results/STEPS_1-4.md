# Steps 1–4: data, simulator, baselines

Run from `research/recommender` with the flip venv (`../flip/.venv/Scripts/python`):

```
python -m src.run_build       # steps 1-2  (~3 min)   -> data/, results/build_stats.json
python -m src.run_simulate    # step 3, 5 seeds (~2 min) -> data/sim/<seed>/, results/simulate_stats.json
python -m src.run_baselines   # step 4 (seed 42, ~10 s) -> results/baselines_*.{csv,json}
python -m src.selfcheck       # unit checks (Pareto sorting, card policies)
```

Setup: 2 criteria (cost, time) and 2 charging modes (option C). Availability is not a preference; it enters as expected wait inside time, plus a hard filter (P(free) ≥ 0.5).

## Step 2: candidate sets
| | Value |
|---|---|
| Stations | 2,837 (price known 86.6%, has DC 16.7%) |
| Drivers × sessions | 1,050 × 30 = 31,500 requests; 30,943 (98.2%) have ≥ 2 candidates |
| Mode | 45% ask for quick top-up; 4% of those fall back to park & charge (< 2 DC nearby) → 43% top-up |
| Candidates per request | median 25 (p10 8) |
| Pareto front | median 3 (p10 1, p90 5); size 1 in 12% (cards then filled from the next layer) |
| Top-up medians | drive 13.5 min + charge 36 min → time 49 min; cost NT$288 |
| Park & charge medians | time 7.7 min (drive; charging happens while parked); cost NT$263 |

## Step 3: simulator (seed 42; 5 seeds generated)
- Users: train 600 / val 150 / test 150 / OOD 150; types: cost / time.
- 96.6% of sessions show 4 cards.
- Chosen slot share: 34% / 25% / 21% / 20% (chance 25%). Outlier trips: 5.1%.

## Step 4: baselines (test users; hit@1 among shown cards, chance ≈ 0.25)
| Model | hit@1, n=0 | n=10 | n=25 | w error (L1), n=0 | n=25 |
|---|---:|---:|---:|---:|---:|
| Oracle (true weights) | 0.576 | 0.579 | 0.568 | 0 | 0 |
| Fixed equal weights | 0.517 | 0.529 | 0.510 | 0.503 | 0.497 |
| Population MNL | 0.553 | 0.537 | 0.540 | 0.403 | 0.417 |
| Regularized MNL (λ = 1) | 0.553 | 0.575 | 0.571 | 0.403 | **0.184** |

**Sanity checks: 8/8 passed** (`baselines_summary.json`):
- Slot effects are recovered: 0.52 / 0.19 / 0.03 vs true 0.6 / 0.2 / 0.
- Context effects have the right sign. Low SoC (0.73 vs 0.8) is close; urgent (1.31 vs 2.0) and top-up (0.35 vs 0.8) come out smaller because one shared model averages over different users.
- A separate check on a single-type population recovers every effect closely (urgent 1.69 vs 2.0, the rarest context). That rules out a code bug.

## Findings
- On hit@1, the oracle is only 2–4 points above population MNL, while the standard error is about 1.8 points. Steps 5–6 therefore compare models on w error and log-loss first.
