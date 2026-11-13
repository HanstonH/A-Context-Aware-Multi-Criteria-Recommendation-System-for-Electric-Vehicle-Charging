# DECISIONS

Every data-driven choice, with a one-line reason. Evidence files are under `results/`.

## Data and scope
| Decision | Reason |
|---|---|
| Availability data = raw TDX LiveStatus JSON in `C:/Users/mcu/SynologyDrive/ev-data/live/raw` (read-only), 89,204 files / 12.3 GB | Only source with per-connector `ConnectorStatus` and `LastUpdateTime`; processed parquet drops both. User approved the rebuild. |
| Rebuilt panel (`src/panel.py`) keeps counts of status 0/1/2/3 per station per slot | Processed parquet's `available_points` counts status 1 only, so all-fault stations look "full" (60% of zero-free station-times are all fault/offline). |
| Status semantics: 1 free, 2 charging, 3 fault, 0 offline/unknown | `AI/Algorithm/logic.py` documents 1/2/3; 0 appears rarely (20 of 10,896 connectors in a sample) and never with charging fields. No other codes observed (`n_sx` = 0). |
| Prior notebook = `AI/Algorithm/prediction_model.ipynb` (read-only) | Its outputs show the naive F1 0.9963 vs XGBoost 0.9965 at 15 min that motivated this study. |
| Station universe = 2,837 live stations that have coordinates in `stations_master.parquet` | 503 of 3,340 live IDs have no coordinates (static master fetched once on 2026-07-02); graph/neighbour/POI/weather features need coordinates, and TDX calls are out of scope. |
| Timestamps = slot-folder time, Asia/Taipei naive | Folder names are the scheduler's 15-min slot; Taiwan has no DST. |

## Grid, flags, labels (phase 1)
| Decision | Reason |
|---|---|
| Interval 15 min | 4,027 of 4,251 consecutive slot gaps are 15 min; slot folders are `hour-HH-MM`. |
| Grid 2026-07-12 00:00 → 2026-08-25 23:45 (T = 4,320) | 2026-07-02…07-11 is hourly/partial (6–48 slots/day, one day missing); 07-12 is the first of an unbroken run of 96-slot days. Last snapshot 08-25 21:00. |
| Missing steps marked `obs = False`, never filled for labels | Prompt rule; observed fraction 0.864 overall, median station 0.921. |
| OOS flag = observed & free == 0 & charging == 0 | Status column exists, so the rule is status-based, not a run-length heuristic: 9.7% of observed station-times. |
| Stale-feed flag = `LastUpdateTime` older than 168 h | LUT changes at 99.9% of state changes (so a frozen LUT = frozen state). The largest operator (90807408, 503 stations) refreshes LUT at only 34% of steps (median age 7 h) while changing state normally, so short thresholds would flag healthy feeds; >7 days = no update for a week. Flags 7.1% of station-times. |
| Stuck-full flag = FULL run longer than 24 h | FULL runs: median 0.5 h, p95 8 h, p99 26.75 h, yet 46% of FULL time sits in runs >24 h; no charging session is that long (75 kWh at 7 kW ≈ 11 h). Flags 2.8% of station-times. Used only to clean labels (hindsight). |
| Eligible rows: observed, free > 0, not OOS, not stale at t | Task definition; OOS/stale states have no meaningful "free". |
| Flip = first step with FULL (free == 0 & charging ≥ 1), not stuck | "Full" means occupied, not broken. |
| Label valid only if every step up to the event (or all K steps) exists and is clean (not OOS / stale / stuck) | A label is never built from a missing or unknowable future step; such rows are excluded, not set to 0. |
| Naive (unflagged) labels kept for comparison | Prompt asks for stats with and without flags: positive rate 0.00374 vs 0.00355 (train). |
| Horizons from `config.yaml: horizons_minutes`; K = max steps; labels store `event_step` | Adding 30/60 min only adds `flip_30`/`flip_60` columns and K = 4 for the hazard head. No code change needed. |

## Split
| Decision | Reason |
|---|---|
| Train 2026-07-12 → 08-07 (27 d), val 08-08 → 08-14 (7 d), test 08-18 → 08-25 (8 d) | 44 usable days. About 64/17/19% gives a full week each for val and test (weekly cycle). The 08-15…08-17 collection outage is a natural buffer before test. |
| Prediction time t must satisfy t + K·15 min ≤ split end | Purge gap: no train label window reaches into validation, no validation window reaches into test. |
| Printed split ranges (labels): train 07-12 00:00 → 08-07 23:30, val 08-08 00:00 → 08-14 23:30, test 08-18 00:00 → 08-25 20:45 | From `results/phase2_log.txt`. |

## Baselines (phase 2)
| Decision | Reason |
|---|---|
| Historical rate = station × day-type × time-of-day with hierarchical beta-binomial shrinkage (global-by-tod → station → station×tod → station×daytype×tod) | Fallback for sparse cells: 27 training days give ~4 observations per station×weekday×15-min cell. |
| Granularity and prior strength chosen on validation Brier: **weekday/weekend × hour, m = 50** | Best of {dow7, wkday2} × {hour, 15-min} × m ∈ {0,1,5,20,50,200} (`results/historical_tuning_15.csv`); 7-day split was within 1e-6. |
| Historical baseline for test refit on train+val with the chosen settings (asserted fit_end < test start) | Strongest honest baseline (most recent data), so BSS is conservative. |
| Busiest 20% = top quintile of training-period occupancy (charging/total on observed non-OOS steps): 521 stations, occupancy ≥ 0.216 | Defined from training data only. |
| XGBoost lookback L ∈ {4, 8, 16} and neighbour count k ∈ {0, 3, 5, 10} chosen on validation log-loss, tuning on a 25% row sample (lr 0.1); final fit on all training rows (lr 0.05, early stopping on val) | Prompt: choose window and neighbour count from data. |
| XGBoost neighbours by haversine distance | Phase 2 runs before the road graph exists; road distances are used by SDGNN. |
| XGBoost chosen: **lookback L = 4, k = 5 neighbours** (val log-loss 0.015871; k=0 → 0.015986; L=16 never better) | `results/xgb_base_tuning_15.csv`; final model stopped at 1,031 trees. Short windows suffice because time-since-change carries the longer history. |
| XGBoost on CPU | XGBoost's CUDA build did not initialise on the Quadro P2200; CPU hist takes about 1 min per tuning fit. |
| No class reweighting for XGBoost | Probabilities are the target; reweighting distorts calibration. |
| Holiday feature built with `holidays.TW` but constant 0 in 2026-07-12…08-25 | No Taiwan public holiday in the window; kept so 30/60-min or longer-window reruns need no change. |

## Weather and POI (phase 3)
| Decision | Reason |
|---|---|
| Historical weather from CODiS (`codis.cwa.gov.tw/api/station`, `type=report_date`), not the CWA Open Data API | O-A0001-001 / O-A0002-001 only return current observations; CODiS serves hourly history without a key. Field paths confirmed from saved responses (`data/weather/raw/probe_*.json`). |
| Requests in 30-day chunks | CODiS rejects a 45-day range ("Invalid time range"); 31 days accepted. |
| `Precipitation.Accumulation` used as-is as hourly rain | In CODiS it is per-hour (values go 0, −9.8, 0 within a day), not since midnight; no differencing needed. |
| −9.8 → 0 mm (trace); other negative codes (−999.1 etc.) → missing | CWA special values. |
| Temperature from nearest active cwb / C0 station; rain from nearest active cwb / C0 / C1 gauge; up to 3 candidates, first with ≥ 80% hourly coverage | C1 = rain gauges (the O-A0002 network); C1 has no temperature. Agricultural stations skipped (separate network). Median distance 1.96 km (temp), 1.95 km (rain). |
| Alignment: value at t = latest hourly obs with obs_time ≤ t − 15 min, max age 3 h | No future values; 15 min guards publication latency of the hourly record. Coverage 99.5% / 99.4%. |
| CWA live-endpoint field check pending | `CWA_API_KEY` not set in this session; `weather.live_check()` runs it once the key is provided. |
| POI source = Geofabrik `taiwan-latest.osm.pbf` (md5 verified) | Overpass is impractical for 2,837 stations; user approved Geofabrik. 203,312 mapped POIs. |
| POI radius 300 m | Median station nearest-neighbour distance 275 m (`phase3_station_nn_distance.csv`), rounded to 50 m and kept within a walkable 200–1000 m. |
| Dominant category = argmax of raw counts in the radius; "other" when none | AST-GIN style. Catering 1,027, shopping 629, living 611, transportation 466 (POI-8). Office dominates 39 stations in POI-9. |
| bus_stop and charging_station tags excluded from POIs | Bus stops are everywhere and would swamp the counts; charging stations are the target itself. |
| Road distance = Dijkstra on the OSM drivable network (undirected, oneway ignored), limit 10 km | Computable from OSM, so no haversine fallback for the kernel; undirected gives a symmetric kernel. Stations snap to the network at a median of 18 m (p95 59 m). |
| Kernel cutoff κ = 1,300 m, σ = std of within-cutoff distances = 332 m, W = exp(−(d/σ)²) | κ = median over stations of road distance to the 8th-nearest reachable station; gives median degree 7. 297 stations have no neighbour within κ (self-loop only). |
| Dynamic-attention neighbours = top-k by road distance; straight-line distance only for stations with no road-reachable neighbour within 10 km | Every station gets k candidates. |
| Station static features: log connectors (train median), spaces, charging/parking cost, connector-type mix (top 6 TDX ConnectorType codes) | No charger power field in TDX static or live data, so the connector-type mix is the closest proxy for power (deviation from the prompt). |

## SDGNN (phase 4)
| Decision | Reason |
|---|---|
| One sample = one timestamp, all 2,837 stations; loss mask = flagged label rows only; full/OOS/stale stations remain graph nodes | Prompt architecture. |
| Dynamic inputs (21): free/charging/broken ratios, free count, observed, full, OOS, log time-since-change, log time-since-full, log LUT age, Δfree, tod/dow sin-cos, weekend, holiday, temperature, log rain, 2 weather-missing indicators | Same information as XGBoost plus weather; missing steps → 0 after standardisation with an `observed` indicator. |
| Standardisation statistics from training timestamps only (asserted) | No leakage. |
| Hazard-head bias initialised to logit(train per-slot hazard) | First attempt with bias 0 (p = 0.5 start) stayed at constant-prediction loss after 2 epochs (val 0.0223 ≈ base-rate entropy 0.0225); with the rare-event init, val 0.0171 at epoch 2. The aborted run was deleted. |
| Batch = 8 timestamps | 16 needs about 7.9 GB, more than the 5 GB P2200, and spills to shared memory (6× slower). |
| Dynamic attention computed as (W_kᵀq_i)·h_j and W_v(Σ a_ij h_j) | Mathematically identical to standard key/value attention; gathers neighbours once (−13% memory). |
| Tuning: coordinate search lookback {4,8,16} → hidden {32,64} → layers {1,2} → top-k {4,8,16} on validation loss, on a fixed random 33% of training timestamps, ≤ 15 epochs, patience 3 | A full-data run at L=16 / d=64 is estimated at 3–4 h (> 60-min rule), so tuning used subsampled timestamps. |
| Tie rule: among configs within 0.1% of the best validation loss, keep the cheapest | Adopted during the (archived) first pass, where lookback 4/8/16 differed by only 0.07% while L=16 costs 4× more; the rule was fixed before the AdamW rerun and applied unchanged to it. |
| **Selected (AdamW rerun): lookback 4, hidden 32, 2 layers, top-k 8** (24,641 parameters) | `results/sdgnn_tuning.csv` val loss: lookback 4 / 8 / 16 (d64) = 0.016132 / 0.016199 / 0.016165 → 4; hidden 32 = 0.016090 < 64 → 32; 1 layer = 0.016132 (0.26% worse) → 2; top-k 4 = 0.016151, 8 = 0.016090, 16 = 0.016080 — k = 16 is only 0.07% better (inside the tie tolerance) and costs 1.7× more, so k = 8 is kept. |
| Final models: all training timestamps; each epoch = a fresh random third of them; ≤ 40 epochs, patience 5, early stopping on validation loss; checkpoint every epoch | Uses the full data with the same step budget per epoch as tuning, and checks validation 3× as often. |
| Loss = masked discrete-time survival NLL (= masked BCE at K = 1), no class weights by default | Prompt. A class-weighted variant (pos_weight = √(neg/pos)) and temperature scaling on validation are also reported. |
| Temperature scaling fitted on validation logits only (asserted max val t < test start) | Calibration must not see test data. |
| Informer temporal variant: **skipped** | Time budget spent on the required ablations; marked as skipped in REPORT.md. |
| **Optimizer = AdamW (decoupled weight decay 1e-4); first Phase-4 pass discarded** | The first pass used Adam with coupled L2 decay. Because Adam normalises the step, decay dominated wherever task gradients were tiny: attention q/k weights fell 3.3 → 0.9 → 0.09 → 0.004 → exactly 0, so the learned attention was uniform (entropy = ln 8). All Phase-4 outputs from that pass are archived in `results/archive_phase4_adam_coupled_l2/` and not reported. With AdamW the q/k norms grow (4.8 → 5.2 over 3 epochs) and val loss at epoch 3 fell from about 0.01684 to 0.01652. Tuning and all final runs were redone. |
| Class-weighted variant early-stops on the **weighted** validation NLL (its training objective) | In the first pass it stopped on unweighted loss and selected epoch 1, an artefact of the mismatch. |
| Peak hours for the attention figure: 11:00 (morning, argmax over 05–11) and 18:00 (evening, argmax over 16–22) of the **training** flip rate | `results/flip_rate_by_hour_train.csv`; data-chosen, not assumed. The city shown is the one with the most stations (Kaohsiung). |
| Attention check after the AdamW fix | Mean entropy 1.76 / 1.78 (morning / evening) vs ln 8 = 2.08 for uniform; top-1 weight 0.33 vs 0.125. `results/attention_stats.json`. |
| Class-weighted run reached max_epochs (best epoch = 40) | Not extended. Its PR-AUC already equals the unweighted model's and its Brier is far worse, so more epochs would not change the conclusion. Reported as a caveat. |
| Model differences tested pairwise (BSS of A with B as reference, same day-block bootstrap) | Separate CIs against the historical rate overlap and cannot show whether two models differ. `results/pairwise_bss.csv`, produced by `src/report.py`. |
