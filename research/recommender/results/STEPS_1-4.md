# Steps 1–4: data, simulator, baselines

Run from `research/recommender` with the flip venv (`../flip/.venv/Scripts/python`):

```
python -m src.run_build       # steps 1-2  (~2 min)   -> data/, results/build_stats.json
python -m src.run_simulate    # step 3     (~20 s)    -> data/, results/simulate_stats.json
python -m src.run_baselines   # step 4     (~10 s)    -> results/baselines_*.{csv,json}
python -m src.selfcheck       # unit checks (Pareto sorting, card policies)
```

## Step 2: candidate sets
| | Value |
|---|---|
| Stations | 2,837 (price known 86.6%, has DC 16.7%) |
| Drivers × sessions | 1,050 × 30 = 31,500 requests; 30,943 (98.2%) have ≥ 2 candidates |
| Candidates per request | median 25 (p10 17) |
| Pareto front per request | median 5 (p10 2, p90 7); 22% of candidates; size 1 in 2.2% |
| Median criteria | drive 6.7 min, charge 217 min, wait 0.03 min, cost NT$289, P(free) 0.999 |

## Step 3: simulator
- Users: train 600 / val 150 / test 150 / OOD 150; types cost / time / reliability.
- 98.6% of sessions show 4 cards.
- Chosen slot share: 32% / 25% / 22% / 21% (slot bias works; chance is 25%).
- Outlier trips: 5.0%.

## Step 4: baselines (test users; hit@1 among the shown cards, chance ≈ 0.25)
| Model | hit@1, n=0 | n=10 | n=25 | w error (L1), n=0 | n=25 |
|---|---:|---:|---:|---:|---:|
| Oracle (true weights) | 0.612 | 0.629 | 0.604 | 0 | 0 |
| Fixed equal weights | 0.538 | 0.568 | 0.553 | 0.656 | 0.649 |
| Population MNL | 0.553 | 0.590 | 0.553 | 0.532 | 0.531 |
| Regularized MNL (λ = 1) | 0.553 | 0.618 | 0.596 | 0.532 | **0.321** |

OOD users: regularized hit@1 0.497 → 0.538 (oracle 0.543); w error 0.659 → 0.392.

**Sanity checks: 8/8 passed** (`baselines_summary.json`). Oracle > population > fixed. The personal model improves with history and stays below the oracle. Slot effects are recovered (0.52 / 0.16 / −0.02 vs true 0.6 / 0.2 / 0). Context effects have the right sign, but are smaller than true (expected when one shared model averages over different users). OOD is harder than test.

## Findings to act on
1. **The time criterion is mostly charger speed.** Median charge time is 217 min against 7 min of driving, so "time" mostly means "is it DC?"
2. **P(free) barely varies** (median 0.999), so reliability-type users are hard to tell apart.
3. **There is little room above population MNL.** On hit@1 the oracle is only 4–6 points above it, and one evaluation point has about 750 sessions, so its standard error is about 1.8 points. Differences under about 4 points are noise. Use w error and log-loss as the main metrics for steps 5–6, not hit@1.
