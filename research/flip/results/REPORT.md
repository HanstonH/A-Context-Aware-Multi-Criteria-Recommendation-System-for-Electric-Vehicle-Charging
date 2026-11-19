# Flip prediction: will a station with free chargers become full within 15 minutes?

All numbers below are produced by the scripts in `src/` in this session (`final_metrics.csv`).
Metrics are pooled across every station-time in the test period (never averaged per station).
BSS = 1 − Brier_model / Brier_historical; 95% CI from a 1,000-draw day-block bootstrap over test days.
"Busiest 20%" = stations in the top quintile of **training-period** occupancy.

## Split (chronological, printed from the label file)
| split | first t | last t | label rows |
|---|---|---|---:|
| train | 2026-07-12 00:00:00 | 2026-08-07 23:30:00 | 5,226,236 |
| val | 2026-08-08 00:00:00 | 2026-08-14 23:30:00 | 1,272,035 |
| test | 2026-08-18 00:00:00 | 2026-08-25 20:45:00 | 1,609,631 |

## Labels (positive rate)
| version         | split   |   horizon_min |    rows |   positives |   pos_rate |
|:----------------|:--------|--------------:|--------:|------------:|-----------:|
| flagged         | train   |            15 | 5226236 |       18559 | 0.00355112 |
| flagged         | val     |            15 | 1272035 |        4271 | 0.00335761 |
| flagged         | test    |            15 | 1609631 |        5624 | 0.00349397 |
| naive_unflagged | train   |            15 | 5670691 |       21194 | 0.00373746 |
| naive_unflagged | val     |            15 | 1317593 |        4713 | 0.00357698 |
| naive_unflagged | test    |            15 | 1660229 |        6242 | 0.00375972 |

## Results — test period, 15-minute horizon
| model | subset | n | positives | PR-AUC | ROC-AUC | Brier | BSS vs historical [95% CI] | ECE |
|---|---|---:|---:|---:|---:|---:|---|---:|
| Historical flip rate (station × day-type × hour, shrunk) | all | 1,609,631 | 5,624 | 0.0672 | 0.8979 | 0.003362 | +0.0000 [+0.0000, +0.0000] | 0.00098 |
| XGBoost (lags, time-since-change, calendar, neighbours) | all | 1,609,631 | 5,624 | 0.1138 | 0.9500 | 0.003263 | +0.0294 [+0.0236, +0.0345] | 0.00027 |
| No graph (A2Unit + GRU) | all | 1,609,631 | 5,624 | 0.0838 | 0.9389 | 0.003322 | +0.0118 [+0.0058, +0.0177] | 0.00059 |
| SDGNN static graph only | all | 1,609,631 | 5,624 | 0.0923 | 0.9419 | 0.003304 | +0.0171 [+0.0125, +0.0220] | 0.00032 |
| SDGNN dynamic graph only | all | 1,609,631 | 5,624 | 0.0904 | 0.9408 | 0.003306 | +0.0164 [+0.0109, +0.0214] | 0.00017 |
| SDGNN full (POI-8) | all | 1,609,631 | 5,624 | 0.0952 | 0.9430 | 0.003297 | +0.0192 [+0.0156, +0.0243] | 0.00024 |
| SDGNN full (POI-8) + temperature scaling | all | 1,609,631 | 5,624 | 0.0952 | 0.9430 | 0.003297 | +0.0192 [+0.0156, +0.0243] | 0.00025 |
| SDGNN full (POI-9, +office) | all | 1,609,631 | 5,624 | 0.0994 | 0.9416 | 0.003289 | +0.0216 [+0.0168, +0.0259] | 0.00032 |
| SDGNN full, class-weighted | all | 1,609,631 | 5,624 | 0.0953 | 0.9431 | 0.009751 | -1.9006 [-2.0505, -1.7845] | 0.02724 |
| SDGNN full, class-weighted + temperature scaling | all | 1,609,631 | 5,624 | 0.0953 | 0.9431 | 0.007884 | -1.3452 [-1.4181, -1.2688] | 0.01160 |
| Historical flip rate (station × day-type × hour, shrunk) | busiest20 | 245,196 | 3,235 | 0.1029 | 0.8373 | 0.012385 | +0.0000 [+0.0000, +0.0000] | 0.00262 |
| XGBoost (lags, time-since-change, calendar, neighbours) | busiest20 | 245,196 | 3,235 | 0.1651 | 0.9139 | 0.011902 | +0.0391 [+0.0309, +0.0462] | 0.00199 |
| No graph (A2Unit + GRU) | busiest20 | 245,196 | 3,235 | 0.1246 | 0.8942 | 0.012218 | +0.0135 [+0.0070, +0.0212] | 0.00379 |
| SDGNN static graph only | busiest20 | 245,196 | 3,235 | 0.1354 | 0.8997 | 0.012128 | +0.0208 [+0.0139, +0.0283] | 0.00293 |
| SDGNN dynamic graph only | busiest20 | 245,196 | 3,235 | 0.1311 | 0.8992 | 0.012150 | +0.0190 [+0.0119, +0.0261] | 0.00255 |
| SDGNN full (POI-8) | busiest20 | 245,196 | 3,235 | 0.1394 | 0.8996 | 0.012086 | +0.0242 [+0.0179, +0.0323] | 0.00265 |
| SDGNN full (POI-8) + temperature scaling | busiest20 | 245,196 | 3,235 | 0.1394 | 0.8996 | 0.012086 | +0.0242 [+0.0179, +0.0323] | 0.00266 |
| SDGNN full (POI-9, +office) | busiest20 | 245,196 | 3,235 | 0.1455 | 0.9015 | 0.012047 | +0.0274 [+0.0217, +0.0337] | 0.00276 |
| SDGNN full, class-weighted | busiest20 | 245,196 | 3,235 | 0.1386 | 0.9006 | 0.034861 | -1.8147 [-1.9730, -1.6814] | 0.07365 |
| SDGNN full, class-weighted + temperature scaling | busiest20 | 245,196 | 3,235 | 0.1386 | 0.9006 | 0.032695 | -1.6398 [-1.7475, -1.5343] | 0.04541 |

## Paired comparisons — test period (`pairwise_bss.csv`)
BSS of each model using another model as the reference (same day-block bootstrap); a CI excluding 0 is a reliable difference.

| model | reference | subset | BSS vs reference [95% CI] | ΔPR-AUC |
|---|---|---|---|---:|
| sdgnn_full | sdgnn_nograph | all | +0.0075 [+0.0042, +0.0112] | +0.0114 |
| sdgnn_full | sdgnn_nograph | busiest20 | +0.0108 [+0.0064, +0.0157] | +0.0148 |
| sdgnn_static | sdgnn_nograph | all | +0.0054 [+0.0028, +0.0085] | +0.0085 |
| sdgnn_static | sdgnn_nograph | busiest20 | +0.0073 [+0.0030, +0.0122] | +0.0108 |
| sdgnn_dynamic | sdgnn_nograph | all | +0.0047 [+0.0030, +0.0067] | +0.0066 |
| sdgnn_dynamic | sdgnn_nograph | busiest20 | +0.0055 [+0.0029, +0.0086] | +0.0065 |
| sdgnn_full | sdgnn_static | all | +0.0021 [+0.0000, +0.0040] | +0.0029 |
| sdgnn_full | sdgnn_static | busiest20 | +0.0035 [+0.0006, +0.0062] | +0.0040 |
| sdgnn_full | sdgnn_dynamic | all | +0.0028 [-0.0008, +0.0065] | +0.0048 |
| sdgnn_full | sdgnn_dynamic | busiest20 | +0.0053 [-0.0003, +0.0114] | +0.0083 |
| sdgnn_full_poi9 | sdgnn_full | all | +0.0024 [-0.0001, +0.0049] | +0.0043 |
| sdgnn_full_poi9 | sdgnn_full | busiest20 | +0.0032 [+0.0003, +0.0062] | +0.0061 |
| sdgnn_full_ts | sdgnn_full | all | -0.0000 [-0.0000, +0.0000] | +0.0000 |
| sdgnn_full_ts | sdgnn_full | busiest20 | -0.0000 [-0.0000, -0.0000] | +0.0000 |
| sdgnn_full_pw_ts | sdgnn_full_pw | all | +0.1915 [+0.1742, +0.2125] | -0.0000 |
| sdgnn_full_pw_ts | sdgnn_full_pw | busiest20 | +0.0621 [+0.0464, +0.0816] | +0.0000 |
| sdgnn_full_pw_ts | sdgnn_full | all | -1.3911 [-1.4689, -1.3093] | +0.0001 |
| sdgnn_full_pw_ts | sdgnn_full | busiest20 | -1.7053 [-1.8179, -1.5933] | -0.0008 |
| xgb_base | sdgnn_full | all | +0.0104 [+0.0058, +0.0158] | +0.0186 |
| xgb_base | sdgnn_full | busiest20 | +0.0152 [+0.0085, +0.0233] | +0.0257 |
| xgb_base | sdgnn_full_poi9 | all | +0.0080 [+0.0055, +0.0115] | +0.0143 |
| xgb_base | sdgnn_full_poi9 | busiest20 | +0.0120 [+0.0077, +0.0178] | +0.0196 |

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


## Calibration
![calibration](calibration_test.png)

## Learned dynamic attention (morning vs evening peak)
![attention](attention_morning_vs_evening.png)

`attention_stats.json`: {"city": "Kaohsiung", "morning_hour": 11, "evening_hour": 18, "mean_entropy": {"morning": 1.7641019821166992, "evening": 1.7812074422836304}, "mean_top1_weight": {"morning": 0.3338020443916321, "evening": 0.3259317874908447}, "mean_abs_diff_busiest": 0.027573494240641594}

## Conclusion

**Question.** For a station that has at least one free charger now, can we estimate the probability that it becomes full within the next 15 minutes? Does a spatio-temporal graph model (SDGNN) with weather and place-of-interest (POI) context do better than simpler models?

**Data.** 2,837 Taiwanese stations on a 15-minute grid from 2026-07-12 to 2026-08-25. Tested on the last 8 days (1.61M station-times). Flips are rare: 0.35% of test cases.

### Answers

1. **Short-term flips can be ranked, but only partly predicted.** The best model (XGBoost on recent occupancy history) has:
   - ROC-AUC 0.950 and PR-AUC 0.114: 1.7× the historical-rate baseline (0.067) and about 33× the base rate.
   - Brier skill over the historical rate of only **+2.9% [+2.4%, +3.4%]**.

   Most 15-minute flips are not foreseeable from occupancy history, calendar, weather and POI alone. Arrivals at a station are close to random at this time scale.
2. **The signal is concentrated at busy stations.** The busiest 20% of stations produce 15% of the evaluated cases but 58% of all flips (3,235 of 5,624). Skill there is higher: XGBoost PR-AUC 0.165, BSS **+3.9% [+3.1%, +4.6%]**.
3. **Spatial structure helps the neural model, but SDGNN does not beat XGBoost.**
   - Inside the neural family, adding the road-distance graph reliably helps: full vs no graph +0.75% BSS [+0.42%, +1.12%], and +1.08% at busy stations.
   - The static and dynamic branches each capture most of that gain. Combining them adds little (full vs dynamic-only: CI includes 0).
   - The best SDGNN (POI-9) still trails XGBoost by **0.80% BSS [+0.55%, +1.15%]**. That XGBoost uses no weather or POI, while the SDGNN uses both.

   On this data, the extra complexity of SDGNN is not justified for prediction quality.
4. **The learned dynamic attention is real but does not change with time of day.** It focuses on about 2–3 of each station's 8 road-nearest neighbours: entropy 1.76 vs 2.08 for uniform, top-1 weight 0.33 vs 0.125. Between the morning (11:00) and evening (18:00) peaks, weights differ by only 0.028 on average. The "dynamic" graph acts mostly as a second, learned static graph. This explains why the two branches are redundant.
5. **Context features add little.**
   - The 9-category POI scheme (adds office/business) beats 8 categories only at the busiest stations: +0.32% [+0.03%, +0.62%]. On all stations the gain is not significant.
   - Weather's separate contribution is **not yet measured**: the XGBoost +weather/+POI ablations are deferred. No claim is made about weather.
6. **Probabilities are trustworthy without re-weighting.**
   - Unweighted models are well calibrated (ECE 0.00024–0.00027 vs 0.00098 for the historical rate), and temperature scaling changed nothing.
   - Class weighting did not improve ranking (PR-AUC 0.0953 vs 0.0952). It made the probabilities badly over-confident (BSS −190%), and temperature scaling could not repair this.

   For a rare event where probabilities are what matter, plain likelihood training is the right choice.
7. **Cleaning the labels matters.** Some zero-free readings come from offline/faulty stations, stale feeds or stuck "full" states, which are not real congestion. Without flagging them, the test set would contain **11.0% more "flip" events** (6,242 vs 5,624), and 14.2% more in training. Unflagged labels would teach a model to predict outages, not demand.

### Implications for the recommendation system

- **Use the predicted P(full within 15 min) as a soft risk penalty**, one criterion in the multi-criteria score. Do not use it as a hard "will be full" warning. Average precision is only 11% (17% at busy stations), so binary alerts would mostly be false alarms. Because the probabilities are calibrated, they can be combined directly with distance, price and the other criteria.
- **XGBoost is the model to deploy.** It is the most accurate, well calibrated, CPU-only, and needs only the live feed plus neighbour features. SDGNN is not worth the GPU and complexity cost for this task.
- **Most value is at the busy stations**, which is where users most often meet a full station. For quiet stations, the historical rate is nearly as good.
- **This supports the project's earlier finding that prediction alone is not the core of the system.** It is a useful but modest signal, best treated as one context factor among several.

### Limitations

- About 6.5 weeks of summer data. The test window is 8 days, so the confidence intervals rest on 8 day-blocks.
- No holidays fall in the window, and seasonal effects are untested.
- One seed per model. SDGNN was tuned on a 33% timestamp sample.
- Only the 15-minute horizon was evaluated.
- 503 stations without coordinates were excluded, and charger power was not available.

### Next steps

1. Run the XGBoost +POI / +weather / +both ablations (`scripts\run_phase.ps1 xgb_variants`) to measure weather and POI effects in the strongest model.
2. Evaluate the 30- and 60-minute horizons, which better match real driving times. This needs only a config change.
3. Re-test with a longer and more varied period (holidays, rainy season), using several seeds.
4. Run the CWA live check once `CWA_API_KEY` is available, to confirm the live weather feed for deployment.


## Blocked / skipped / deferred items
| item | status | why | how to unblock / run |
|---|---|---|---|
| CWA Open Data live field check (O-A0001-001, O-A0002-001) | **blocked** | `CWA_API_KEY` was not set in this session's environment (`results/phase3_cwa_live_check.json`). Historical weather does not depend on it: it came from CODiS (no key needed) and is already in all weather features. | Set `CWA_API_KEY` in the shell, then run `.venv\Scripts\python.exe -c "from src.config import load_config; from src.weather import live_check; print(live_check(load_config()))"`. This prints the confirmed field paths and saves both raw responses to `data/weather/raw/live_*.json`. Rerunning Phase 3 (`scripts\run_phase.ps1 3`) also writes them to `results/phase3_cwa_live_check.json`. |
| XGBoost +POI / +weather / +both | **deferred (user request)** | The user asked to focus on SDGNN first and rerun these later. Features are already built (`data/station_static.parquet`, `data/weather_grid.npz`), and the base lookback and neighbour count are frozen in `results/xgb_base_choice.json`. | `powershell -File scripts\run_phase.ps1 xgb_variants`, then `powershell -File scripts\run_phase.ps1 report`. The report picks up `xgb_poi`, `xgb_weather` and `xgb_both` automatically. |
| Informer temporal encoder (SDGNN variant) | **skipped** | Time was spent on the required ablations and on rerunning Phase 4 after the optimizer bug (see DECISIONS.md). | Add an Informer encoder as a drop-in replacement for the GRU in `src/sdgnn.py`, then run it through `src/train_sdgnn.py` with the selected config. |
| Charger power (kW) as a feature | **not available** | The live and static feeds have no power field. The connector-type mix (`data/connector_types.parquet`) is used as a proxy. | Join a power field into `stations_master.parquet` if a source becomes available. |
| 503 live stations without coordinates | **excluded** | No lat/lon in the static master, so they cannot be placed in the road graph, the weather join or POI. 2,837 of 3,340 stations remain. | Geocode them in the static master and rerun Phases 1–4. |
| First Phase-4 pass (Adam with coupled L2) | **discarded and archived** | The attention q/k weights decayed to exactly 0, so the learned attention was uniform (DECISIONS.md). Kept in `results/archive_phase4_adam_coupled_l2/` for audit; none of its numbers appear in this report. | — |
| Horizons 30 / 60 min | **not run (config-ready)** | The spec asks for 15 min. Labels, models and evaluation read `horizons_minutes` from `config.yaml`. | Set `horizons_minutes: [15, 30, 60]` and rerun phases 1, 2 and 4 (and xgb_variants). |

