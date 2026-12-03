# Audit — the deep-learning (SDGNN) prediction code

*Audited 2026-12-02. Read-only: nothing under `research/` was modified. Temporary verification
scripts were created outside `research/flip` and deleted afterwards.*

**Question asked:** is the deep-learning model valid, or was it sabotaged?

**Verdict: no evidence of sabotage.** The implementation is mathematically correct, the data
path is causal, and the whole chain reproduces bit-for-bit from the saved checkpoint. The
research *conclusion* (XGBoost ≥ SDGNN) survives independent recomputation. There are real
methodological weaknesses, but they are the ordinary kind that a reviewer would push on —
not planted errors.

---

## 1. Where the deep-learning code lives

There is exactly **one** DL implementation in the repository. Everything is under
`research/flip/src/`. Nothing in `AI/Algorithm/` (the product recommender), `research/paris/`
(the Belib' replication), or the two Jupyter notebooks uses a neural network — the notebooks
are XGBoost/sklearn, and Paris reuses only the XGBoost path.

### Core model and training

| File | Lines | Role |
|---|---:|---|
| `research/flip/src/sdgnn.py` | 129 | **The model itself.** `GraphLayer` (static kernel branch + dynamic attention branch + gate), `SDGNN` (A2Unit projection → L graph layers → GRU → K-hazard head), `normalized_adjacency`, `survival_nll`, `flip_prob`. Plain PyTorch, no graph library. |
| `research/flip/src/sdgnn_data.py` | 114 | Tensorisation: `[T, N, F]` dynamic features, static row, POI index, survival targets, per-split loss masks, train-only normalisation, neighbour list. |
| `research/flip/src/train_sdgnn.py` | 216 | Training loop, rare-event bias init, AdamW, early stopping, temperature scaling, prediction export to parquet. |
| `research/flip/src/run_phase4.py` | 190 | Coordinate-search tuning, the four ablations (`full`/`static`/`dynamic`/`nograph`), POI-9 variant, class-weighted variant, attention figure. |
| `research/flip/src/run_horizons.py` | 85 | Multi-horizon (K = 4) retraining of SDGNN-POI9 at 15/30/60 min. |

### Inputs and evaluation

| File | Role |
|---|---|
| `research/flip/src/panel.py` (133) | Raw TDX LiveStatus JSON → `panel_long.parquet`, one row per (slot, station), keeping every connector status count. |
| `research/flip/src/grid.py` (107) | Regular 15-min `[T, N]` grid + flags: `oos`, `stale`, `stuck_full`, `full`. |
| `research/flip/src/features.py` (131) | Causal feature arrays (lags, time-since-change, time-since-full, calendar) and the XGBoost tabular builder. |
| `research/flip/src/labels.py` (104) | Flip labels, eligibility, purged split assignment. |
| `research/flip/src/osm.py` (209) | POI extraction and Dijkstra road-distance matrix from the Geofabrik extract. |
| `research/flip/src/weather.py` (246) | CODiS hourly weather aligned to the grid with a publication-lag guard. |
| `research/flip/src/evaluate.py` (75) | Uniform evaluation from saved prediction parquet. |
| `research/flip/src/metrics.py` (62) | Brier, BSS with day-block bootstrap, PR/ROC-AUC, ECE. |
| `research/flip/src/report.py`, `report_horizons.py` | Report assembly from saved outputs only. |
| `research/flip/src/run_phase1.py`, `run_phase2.py`, `run_phase3.py` | Audit/grid/labels, baselines, weather+POI+graph. |

### Presentation only (no model logic)

- `research/flip/scripts/anim/sdgnn_architecture.py` — Manim schematic.
- `research/flip/scripts/anim/sdgnn_map.py` — loads the trained checkpoint for a Kaohsiung animation.
- `research/flip/scripts/make_notebooks.py`, `scripts/deck/*.py`, `scripts/deck/*.js` — notebooks and pptx deck builders.

### Artefacts

- Checkpoints: `research/flip/results/checkpoints/<run>/epoch_XXX.pt` (588 files, 0.2 GB).
- Predictions: `research/flip/results/preds/*.parquet` and `research/flip/results/mh/preds/*.parquet`.
- Logs/metrics: `results/sdgnn_log.csv`, `results/sdgnn_tuning.csv`, `results/final_metrics.csv`,
  `results/mh/multi_horizon_metrics.csv`, `results/attention_stats.json`.
- Rebuilt inputs (gitignored): `data/grid.npz`, `data/labels*.parquet`, `data/graph.npz`, `data/weather_grid.npz`.

---

## 2. Verdict, and how it was reached

Four independent tests were run. All passed.

### Test 1 — Rebuild the model from its checkpoint and reproduce the predictions

Loaded `results/checkpoints/sdgnn_full_poi9/epoch_024.pt` into a freshly constructed
`SDGNN`, rebuilt the input bundle from the parquet/npz artefacts, and predicted 24 random
test timestamps.

| Check | Result |
|---|---|
| Model parameters | **24,649** (POI-9) vs 24,641 stated for POI-8 in `DECISIONS.md` — the difference is exactly one extra 8-dim POI embedding row ✔ |
| Recorded val NLL | 0.015782 |
| Recomputed val NLL | 0.015816 (0.2% — float32 determinism) ✔ |
| Rows compared | 52,160 over 24 test timestamps |
| **max \|saved − recomputed\|** | **1.97 × 10⁻⁶** |
| Saved vs recomputed std of p₁₅ | 0.013467 vs 0.013467 ✔ |

**The model in the checkpoint is the model that produced the published predictions.**

### Test 2 — Recompute every reported metric from the saved predictions

`results/final_metrics.csv` vs independent recomputation, 15-min, all stations:

| model | PR-AUC (reported) | PR-AUC (mine) | BSS (reported) | BSS (mine) |
|---|---:|---:|---:|---:|
| historical | 0.0672 | 0.0672 | 0.00% | 0.00% |
| xgb_base | 0.1138 | 0.1138 | 2.94% | 2.94% |
| sdgnn_nograph | 0.0838 | 0.0838 | 1.18% | 1.18% |
| sdgnn_static | 0.0923 | 0.0923 | 1.71% | 1.71% |
| sdgnn_dynamic | 0.0904 | 0.0904 | 1.64% | 1.64% |
| sdgnn_full | 0.0952 | 0.0952 | 1.92% | 1.92% |
| sdgnn_full_poi9 | 0.0994 | 0.0994 | 2.16% | 2.16% |
| sdgnn_full_pw | 0.0953 | 0.0953 | −190.06% | −190.06% |

Paired comparisons also reproduce: graph vs no-graph **+0.747%** (report: +0.75%),
XGBoost vs SDGNN-POI9 **+0.795%** (report: +0.80%).

Multi-horizon reproduces too: 15 min XGBoost 0.1256 / +3.20% vs SDGNN 0.0910 / +1.23%;
60 min XGBoost 0.2542 / +5.05% vs SDGNN 0.2162 / +2.38%.

### Test 3 — Check the learning is real, not a plateau or a dead network

`sdgnn_full` over 29 epochs: train NLL 0.01880 → 0.01611, val NLL 0.01751 → 0.01583,
val PR-AUC 0.0431 → 0.1075. Monotone with normal noise. Base-rate entropy is 0.0225, so the
model removes ~30% of it. No sign of a broken or frozen network.

### Test 4 — Check the raw data path and the baseline

- Panel vs raw JSON: 8,129 station-slots across 3 slots (2026-07-15, 08-20, 08-25),
  **0 mismatches**; no duplicate (ts, StationID) rows; 0 unknown connector statuses.
- The `historical` baseline beats a naive constant train-rate predictor by **+3.45%**, so it
  is a genuinely strong baseline rather than a straw man — which makes all BSS values conservative.
- It is *also* refit on train+val while XGBoost and SDGNN train on train only, so the baseline
  has strictly more data than the models it is compared against.

---

## 3. What is verifiably correct

| Area | Finding |
|---|---|
| Attention algebra | `q_i · k_j` is rewritten as `(q_i W_k) · h_j`, and `Σ a_ij V_j W_o` as `V_o(Σ a_ij h_j)` — I checked both identities; they are exact, and the softmax is over the k neighbours. |
| Neighbour lists | `nbr_order` excludes self: the diagonal is set to `inf` before `argsort`, and `N = 2,837 ≫ 64`. No self-loop inflating the attention. |
| Graph kernel | Undirected Dijkstra road distance, Gaussian `exp(-(d/σ)²)` with a data-chosen 1,300 m cutoff, symmetric normalised `D^-½(W+I)D^-½`. |
| Survival loss | `before = (k < event) | (event == 0)`, `at = (k == event)`, masked mean. Reduces exactly to masked BCE when K = 1. `pos_weight` multiplies only the event term. |
| Temporal order | GRU reads the L steps in order and takes the last hidden state → step t only. |
| Feature causality | Every feature at t uses data ≤ t: lags, forward-filled time-since-change, time-since-full, LUT age. Nothing is back-filled. |
| Split discipline | Labels require `t + K·15 min ≤ split end`; `assert tr.max() < va.min() < te.min()`; assertion that normalisation saw only train timestamps; assertion that temperature scaling never saw test. |
| Normalisation | Dynamic features and `tot_med` standardised on train timestamps only. |
| Reporting | `evaluate_all` asserts every model covers exactly the same rows as the baseline. |

---

## 4. Real weaknesses (ranked by threat to the paper)

These are not sabotage. They are the things a reviewer will attack.

### 4.1 Single seed — the biggest exposure
One seed per model, no seed variance anywhere. The headline gaps are ~0.8% BSS. Reporting a
single number with no seed error bar invites "is that just initialisation noise?". **This is
the first thing to fix**: 3–5 seeds for XGBoost and for SDGNN-POI9, then report mean ± sd.

### 4.2 The multi-horizon table is not like-for-like
XGBoost is re-tuned per horizon; SDGNN-POI9 keeps the 15-min config and is not re-tuned
(`run_horizons.py` loads `sdgnn_best_config.json`). `DECISIONS.md` and the report admit this
("This setup favours XGBoost"), and my recomputation confirms the mechanism: the SDGNN's
15-min PR-AUC is 0.0994 on the K = 1 row set but 0.0910 on the K = 4 row set, i.e. the shared
4-step survival head gives up ~8% of 15-min precision. Any claim along the lines of
"SDGNN degrades faster with horizon" must be qualified by this.

### 4.3 Tuning regime differs from final training regime
Tuning: a **fixed** random 33% of train timestamps, ≤ 15 epochs, patience 3.
Final: 100% of timestamps (fresh random third per epoch), ≤ 40 epochs, patience 5.
So the config was selected in a ~5-effective-epoch, one-third-data regime. Mitigating: the
tuning spread was tiny (val loss 0.01608–0.01620, a 0.7% band), so the choice probably does
not matter much — but that is an argument you have to make, not one the code makes for you.

### 4.4 Missing XGBoost +weather / +POI ablations
`xgb_poi`, `xgb_weather`, `xgb_both` are declared in `report.py`'s `PAIRS` but were never run
(only `xgb_base` and `xgb_traffic` exist). So you cannot yet claim "context features add
nothing to the best model". The report is honest about this ("no claim is made about weather"),
but it leaves the strongest version of your argument unfinished.

### 4.5 The test window is 8 days
All 95% CIs are day-block bootstraps over 8 test days. That is few blocks; the intervals are
wider in reality than they look.

### 4.6 Three input features are dead
On every row the loss sees, `full` = 0, `oos` = 0 and `holiday` = 0 exactly (eligibility
requires `free > 0` and `¬oos`; no Taiwan public holiday falls in the window). Their input
weights therefore receive zero gradient and never leave initialisation. `observed` is
constant 1 and acts as a redundant bias. So 3 of the 21 "dynamic inputs" listed in
`DECISIONS.md` are decoration. Performance impact is negligible, but it is the kind of detail
a sharp examiner notices.

### 4.7 `stuck_full` is a hindsight label-cleaning flag
It marks FULL runs longer than 24 h, which can only be known after the fact, and it is used to
invalidate label rows. Only rows are removed, no label is fabricated, and `DECISIONS.md`
discloses it — but say so in the paper's limitations.

### 4.8 Cosmetic
`eval_split(..., pos_weight=...)` is a dead parameter (always 1.0). Static station features are
standardised over all stations rather than train only (station attributes, not outcomes —
transductive but harmless). Checkpoints load with `weights_only=False`.

---

## 5. What this audit did not verify

- I did not retrain anything from scratch, so I confirm the code reproduces its outputs, not
  that a from-scratch rerun lands on identical numbers (GPU nondeterminism is switched off via
  `seed_everything`, but cuDNN determinism is only guaranteed per-version).
- I did not independently rebuild `weather_grid.npz` or `graph.npz` from the CODiS / OSM
  sources; I verified them as consumed, not as derived.
- I did not verify the Paris (`research/paris/pflip`) pipeline beyond confirming it contains no DL.

---

## 6. Recommended actions before submission

1. **Add seed variance** for `xgb_base` and `sdgnn_full_poi9` (3–5 seeds). Highest value per hour.
2. **Run the missing `xgb_poi` / `xgb_weather` / `xgb_both` ablations** (`python -m src.run_xgb_variants`).
3. **Re-tune SDGNN per horizon** at least once, or state explicitly in the results table that
   the SDGNN column is a single shared 4-hazard model and is therefore conservative.
4. **Add a limitations sentence** covering: single seed, 8-day test block, hindsight
   `stuck_full`, tuning-regime mismatch, dead inputs.
5. **Drop `full`, `oos`, `holiday` from `DYN`** (or keep them and note why) so the reported
   input count matches what the model can actually learn from.
6. If space allows, report the **K = 1 SDGNN on the K = 1 row set** (0.0994 / +2.16%) next to
   the K = 4 number, so the horizon-coupling effect is visible rather than argued.
