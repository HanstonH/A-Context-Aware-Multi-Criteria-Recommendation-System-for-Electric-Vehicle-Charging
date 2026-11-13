## Findings (each traced to `final_metrics.csv`, `pairwise_bss.csv`, `sdgnn_runs/*.json`, `attention_stats.json`)

1. **The best model is XGBoost.** BSS vs historical on all stations is **+0.0294 [+0.0236, +0.0345]**, with PR-AUC 0.1138 against a 0.0035 base rate. On the busiest 20% it reaches **+0.0391 [+0.0309, +0.0462]** with PR-AUC 0.1651. Head to head, XGBoost also beats the best SDGNN (POI-9): BSS +0.0080 [+0.0055, +0.0115] using SDGNN as the reference.
2. **Every SDGNN variant beats the historical flip rate** (all CIs > 0). The best is POI-9 at +0.0216 [+0.0168, +0.0259] on all stations and +0.0274 [+0.0217, +0.0337] on the busiest 20%.
3. **The graph helps.** Paired against the no-graph model (A2Unit + GRU):
   - full: +0.0075 [+0.0042, +0.0112]
   - static only: +0.0054 [+0.0028, +0.0085]
   - dynamic only: +0.0047 [+0.0030, +0.0067]

   The gains are larger on the busiest 20% (full +0.0108 [+0.0064, +0.0157]).
4. **Combining both branches adds little over either alone.** Full vs static is +0.0021 [+0.0000, +0.0040], which just reaches 0 on all stations, and +0.0035 [+0.0006, +0.0062] on the busiest 20%. Full vs dynamic is +0.0028 [−0.0008, +0.0065], which includes 0.
5. **POI-9 (adds office/business) vs POI-8:** +0.0024 [−0.0001, +0.0049] on all stations, which is not significant. On the busiest 20% it is +0.0032 [+0.0003, +0.0062], a small gain. PR-AUC rises 0.0952 → 0.0994.
6. **Calibration.** The unweighted models are already well calibrated:
   - ECE on all stations: SDGNN full 0.00024, XGBoost 0.00027, historical 0.00098.
   - Temperature scaling on validation fitted T = 1.000 for the full model, so `sdgnn_full_ts` is identical to `sdgnn_full`.
7. **Class weighting (pos_weight = √(neg/pos) = 16.75) did not help ranking.** PR-AUC was 0.0953 vs 0.0952 unweighted, and probabilities were badly over-confident: BSS −1.90 vs historical, ECE 0.027.
   - Temperature scaling (T = 0.476) recovers part of this (BSS +0.19 vs the uncalibrated weighted model) but is still far worse than the unweighted model (−1.39 vs `sdgnn_full`). A single temperature rescales logits; it cannot undo the intercept shift that weighting introduces.
   - The weighted run's best epoch was its last (40 = max_epochs), so it had not fully converged. Unweighted training is the recommended default.
8. **Attention is learned and sparse, but almost the same at both peaks.** Peak hours come from training flip rates: 11:00 (morning) and 18:00 (evening). For the busiest stations in Kaohsiung:
   - mean attention entropy is 1.764 (morning) and 1.781 (evening), against ln 8 = 2.079 for uniform;
   - mean top-1 weight is 0.334 / 0.326, against 0.125 for uniform;
   - mean |evening − morning| edge weight is only 0.028.

   So the dynamic branch concentrates on about 2–3 of the 8 road-nearest neighbours, but that choice barely changes between the two peaks.
9. **Absolute difficulty.** Even the best model's Brier skill over the historical rate is only about 3–4%. Ranking is useful: PR-AUC 0.11 is about 33× the 0.0035 base rate. Most 15-minute flips remain unpredictable from occupancy history, weather and POI alone.

**Caveats:**
- Single seed (42) per model.
- SDGNN hyper-parameters were tuned on a fixed 33% sample of training timestamps (≤ 15 epochs). The final models used all timestamps (DECISIONS.md).
- The test period is 8 days (2026-08-18 → 08-25), so the day-block CIs rest on 8 blocks.
- XGBoost +POI / +weather variants are deferred (below). The XGBoost-vs-SDGNN comparison is therefore between XGBoost *without* weather/POI and SDGNN *with* them.
