# Project overview — current structure and projected future structure

*Surveyed 2026-12-02 on branch `prediction_model` (HEAD `6c3f1a0`).*

---

## 1. What this project is

A **context-aware, multi-criteria recommender for EV charging stations**, built as a university final project and focused on **Taiwan**.

The problem it solves: an EV driver with a given battery level, location and urgency needs to pick a charging station. The right choice is not simply "the nearest one" — it depends on how much range is left, whether a connector is free *now*, what charging costs, and what is within walking distance while the car charges. The system turns that into a ranked list.

**Identity**

| Item | Value |
|---|---|
| Repository | `HanstonH/A-Context-Aware-Multi-Criteria-Recommendation-System-for-Electric-Vehicle-Charging` |
| Domain | EV charging station recommendation |
| Geography | Taiwan (city-scoped), with a Paris replication study |
| Decision method | **TOPSIS** over 4 criteria, with battery-aware exponential weights |
| Criteria | distance · POI (points of interest) count · cost · available connectors |
| Context states | URGENT · LOW battery (<20%) · MID (20–50%) · HIGH (≥50%) |
| Scaling | 2,837 stations on a 15-minute grid, 2026-07-12 → 2026-08-25 |
| Tracked size | **414 files / 0.18 GB** — the `.gitignore` is disciplined |
| On-disk size | 15.7 GB / 154,506 files (venvs, `node_modules`, downloaded data) |
| State | Research complete; product stack built but on a diverged branch |

It is really **three things in one repo**: a deployed mobile product, a decision engine, and a substantial research programme that tests whether availability can be *predicted* rather than just observed.

---

## 2. The three layers

### Layer A — Decision engine (TOPSIS ranking)
`AI/Algorithm/logic.py` (839 lines) is the reference implementation.

1. Battery % → reachable distance (range × safety factor, default 0.8).
2. Exponential weights from battery fraction `B`:
   - `w_dist = 0.10 + 0.60·e^(−7B)`
   - `w_pots = 0.15 + 0.30·e^(−7B)`
   - `w_cost = 0.40·(1 − e^(−4B))`
   - `w_poi  = 0.35·(1 − e^(−4B))`
   - Urgency overrides with the fixed vector `[0.55, 0.05, 0.05, 0.35]`.
3. Fetch TDX stations, live connector status, charging rates.
4. Filter to reachable + at-least-one-free, shortlist the 10–25 closest (bounds paid API calls).
5. Enrich: Google Routes road distance, Google Places nearby POIs, cost.
6. Rank by TOPSIS closeness coefficient; also emit a weighted-sum `total_score` for explainability.

### Layer B — Research programme (`research/`)
Four-then-five phases, all documented with a decision log:

| Phase | Question | Outcome |
|---|---|---|
| 1 | Build a clean 15-min panel + labels | 2,837 stations, flags for outage / stale feed / stuck-full |
| 2 | Baselines | XGBoost beats a hierarchical beta-binomial historical rate |
| 3 | Weather + POI + road graph | CODiS weather, OSM POIs (203k), Dijkstra road distances |
| 4 | Does a spatio-temporal GNN help? | SDGNN built; **graph helps inside the neural family, but SDGNN still loses to XGBoost** |
| 5 | Multi-horizon 15/30/60 min | XGBoost improves with horizon (BSS +3.2% → +5.05%) |
| 6 | Paris Belib' replication | **Road traffic adds nothing measurable** (CIs all include 0) |

**Headline result:** 15-min "becomes full" flips are only partly predictable. Test PR-AUC 0.126, ROC-AUC 0.950, Brier skill only **+3.2%** over the historical rate. The conclusion the project reached on its own — *"prediction is not the core of this system; it is one context factor among several"* — is the intellectual spine of the work.

### Layer C — Product stack (on `main`, not on this branch)
- **Expo / React Native app** (`app/`) — the actual product: map, battery slider, chat panel, voice assistant.
- **Flask API** (`backend/`) — deployed on Railway as project `mapexplore-backend`. Endpoints: `/api/recommend`, `/api/chat`, `/api/explain`, `/api/voice`, `/api/speech/<id>`, `/api/stations/<id>`, `/api/health`.
- **SQLite + schema** (`database/`) — users, vehicles, stations, prices, charging rates.
- **Next.js web client** (`frontend/`) — map-centric web UI with its own `/api/*` proxy routes.
- **Node/Express backend** (`ev-charging-backend/`) — an earlier, now largely superseded API.
- **SUMO simulation** (`Simulation/`) — Palo Alto network + TraCI algorithm for evaluating recommendations against simulated traffic.

---

## 3. Current structure (what is on disk)

```
.                          15.7 GB on disk, 0.18 GB tracked; no root README
├── AI/                    0.74 GB — Taiwan recommender + TDX data extraction
│   ├── Algorithm/         logic.py (TOPSIS), API.py (TDX OAuth), get_Distance_EV.py,
│   │                      get_POI.py, llm.py (Gemini), models/, tests/, 2 notebooks
│   ├── extraction/        python -m extraction {init,static,live,traffic,status}
│   │                      → archives full TDX JSON to Synology Drive + parquet
│   ├── scripts/           .bat / .ps1 for Windows Task Scheduler (hourly live job)
│   └── README.md          288-line spec of the algorithm, weights, APIs, limits
│
├── research/             12.4 GB on disk / 70 MB tracked — 79% of the disk
│   ├── flip/              8.9 GB on disk (the main study)
│   │   ├── config.yaml    horizons, grid window, split, flags, tuning grids
│   │   ├── DECISIONS.md   91-row decision log — every data-driven choice + reason
│   │   ├── src/           27 modules: audit, grid, labels, features, historical,
│   │   │                  xgb_model, sdgnn, sdgnn_data, train_sdgnn, traffic,
│   │   │                  weather, osm, panel, metrics, report{,_horizons}, run_phase1..4
│   │   ├── results/       REPORT.md, report_conclusion.md, mh/multi_horizon.md,
│   │   │                  checkpoints/ (588 .pt, 0.2 GB, gitignored), preds/ (gitignored),
│   │   │                  archive_phase4_adam_coupled_l2/, audit/, figures, tuning CSVs
│   │   ├── data/          OSM pbf (313 MB) + rebuilt panels — gitignored, regenerable
│   │   ├── .venv/         torch/CUDA environment — gitignored, several GB
│   │   └── scripts/       run_phase.ps1, deck builders (pptxgenjs)
│   ├── paris/             3.5 GB on disk — pflip/{context,prep,run}.py,
│   │                      data/ 3.1 GB Zenodo zip + parquet cache (gitignored), results/
│   ├── presentations/     flip_horizons_traffic.pptx
│   └── research_papers/   4 PDFs (AST-GIN, availability prediction, GNN, recommendation)
│
├── backend/               Flask API — PRESENT ONLY ON main; locally just .venv + test .pyc
├── frontend/               Next.js 16 + Tailwind 4 + shadcn/ui; Supabase client
├── app/                   Expo SDK 58 app — PRESENT ONLY ON main; locally just .env
├── database/              SQLite schema — PRESENT ONLY ON main
├── static/                TDX static snapshot (21 cities) — PRESENT ONLY ON main
├── ev-charging-backend/   Node/Express — only node_modules locally, index.js on main
├── Simulation/            SUMO Palo Alto: net/rou XML, TraCI algorithm, ChargePoint CSV
├── ev_station_location/   stations_master.parquet + raw rate JSON trees
└── env/                   Python 3.13 virtualenv at repo root (0.7 GB, gitignored)
```

**Note on size.** The 15.7 GB is almost entirely local and untracked: two virtualenvs
(`env/`, `research/flip/.venv` — torch CUDA DLLs alone), `node_modules`, the 3.1 GB
Zenodo download, and gitignored checkpoints/preds. Only 414 files are in version control.
`research/flip/.gitignore` documents each exclusion and states which artefacts are *kept
on purpose* — this is a well-managed ignore policy, not neglect.

### Repo state

- **Current branch `prediction_model`** (last commit 2026-12-02 "added extraction") is a **research branch**: 6 commits ahead, **31 behind `main`**. It has the research and `AI/` but has lost the `backend/`, `database/`, `static/`, `app/` *code* that `main` carries.
- **`main`** (2026-11-12) is the integration/deployment branch: `AI · Simulation · app · backend · database · ev-charging-backend · frontend · static`.
- **`voice-app`** is 1 commit ahead of `main` with real voice-pipeline fixes (`backend/assistant.py +167`, `voice.py`, `app/voice.ts`, `test_voice.py +80`). **Unmerged.**
- Older branches: `supabase-taiwan` (Aug, pre-SQLite), `MCDM` (Apr), `ui-backend-integration`, `research/availability-prediction`, plus agent-generated `claude/*` branches (test suites, landing-page mock, "POIs display-only").
- Total: 7 local + 11 remote branches, 6 months of divergence.

---

## 4. Projected future structure

These are inferences from the decision logs, the placeholder code, and the branch topology — not existing plans.

### 4.1 The prediction model gets promoted into the product
`backend/wait_model.py` is explicitly a stub: *"`predict_wait_seconds` gives every station the same value, so it doesn't change the ranking… replace it and set `placeholder` to False."* `report_conclusion.md` names the replacement: *"XGBoost is the model to deploy."*

**Projected:** `research/flip/src/xgb_model.py` becomes a served artefact — a versioned model file plus a small inference module in `backend/`, exposing per-station `P(full within h)` for h ∈ {15, 30, 60}, consumed as a **soft risk penalty term in `algorithm.py`**, not as a binary alert. `WAIT_PLACEHOLDER_MIN` disappears.

### 4.2 `research/flip` splits into a reusable package
The Paris study imports flip's `labels`, `features`, `historical`, `xgb_model`, `metrics` **unchanged** — only `context.py` and `prep.py` are Paris-specific. That is already a library hiding inside a script tree.

**Projected:**

```
flip/  →  evflip/            (installable package)
          ├── core/          labels, features, historical, metrics, evaluate
          ├── models/        xgb, sdgnn (survival, K-hazard)
          ├── data/          panel, grid, osm, weather, traffic
          ├── datasets/      taiwan.py, paris.py   ← adapters
          └── reports/       report, report_horizons
```

### 4.3 Two clients collapse into one
`frontend/` (Next.js web map demo) and `app/` (Expo mobile product with voice + chat) are parallel clients over the same Flask API. The Expo app holds the differentiating features (voice assistant, background TTS playback, phone location); `frontend/` duplicates the map.

**Projected:** the Expo app survives as the single client; `frontend/` is either retired or reduced to a shareable web link. `ev-charging-backend/` (Express) is dropped — its job is already done by `backend/`.

### 4.4 `AI/` atrophies into `backend/` + `research/`
The recommendation logic already exists twice: `AI/Algorithm/logic.py` (839 lines, TOPSIS, 4 criteria) and `backend/algorithm.py` (weighted sum, 3 criteria, no POI). Conceptually `main` has already chosen: the backend is the deployable unit.

**Projected:** `AI/Algorithm/` is frozen as the reference/notebook artefact while `backend/algorithm.py` is upgraded toward TOPSIS parity; `AI/extraction/` is promoted out of `AI/` into a standalone collector (it is infrastructure, not algorithm).

### 4.5 Data layer moves back off SQLite
`database/schema.sql` says *"Replaces the old Supabase `users` table. No cloud host required"* — a simplification made to unblock local dev. But `frontend/lib/supabase/server.ts` and `@supabase/ssr` are still wired, and multi-user accounts, history and station caching will outgrow a single file on a Railway container.

**Projected:** SQLite → managed Postgres once accounts and per-user state become real; the schema (`users`, `user_vehicles`, `stations`, `station_prices`, `charging_rates`) ports almost directly.

### 4.6 The data collector becomes a service, not a scheduled script
Today: Windows Task Scheduler → `.bat` → `python -m extraction` → Synology Drive, plus a 15-minute gz traffic collector.

**Projected:** a containerised collector with the same `manifest.db` + `checkpoint.json` contract, because the repo's own research depends on that raw archive being complete (the 2026-08-15…08-17 outage is a documented gap in the study).

### 4.7 Traffic extraction is retired or demoted
`AI/extraction/traffic_extract.py` collects 15-minute detector speed/volume/occupancy, but the Paris replication tested exactly this and found **no measurable benefit at 15/30/60 min**, with validation preferring the no-traffic model at every horizon.

**Projected:** traffic stays as a research feature, not a production dependency. Either deleted from the scheduled job or kept dormant behind a flag.

### 4.8 Git history gets pruned
The working tree is already clean (414 tracked files). The **history** is not: `.git`
carries ~2,215 loose objects totalling **571 MB**, with individual blobs up to **257 MB**
— early commits that tracked `data.zip`, checkpoints and large CSVs which the current
`.gitignore` deliberately excludes. `git count-objects` also reports 3 garbage temp objects.

**Projected:** a `git gc --prune` pass now, and eventually a history rewrite
(`filter-repo` on the large blobs) if clone size becomes a problem — the ignore rules
that caused this are already fixed.

### 4.9 `Simulation/` stays a side-car
The SUMO Palo Alto network is a separate evaluation world (US data, `paloalto.net.xml`, ChargePoint CSV) with no live link to the Taiwan stack. It is the only place recommendations can be tested counterfactually.

**Projected:** retained as a research harness, never wired into the product.

### 4.10 A root README finally appears
The repo has no top-level README; `AI/README.md` is 288 lines describing only one folder, and `research/flip/results/REPORT.md` + `DECISIONS.md` describe another. A reader landing at the root has no entry point.

**Projected:** a root README that states the three-layer split, links the per-layer docs, and warns which directories are product vs research.

---

## 5. Consolidated projection

```
A-Context-Aware-...-EV-Charging/
├── README.md                 ← missing today; the obvious first fix
├── apps/
│   ├── mobile/               ← app/ (Expo) — the surviving client
│   └── web/                  ← frontend/ (Next.js) — may be retired
├── services/
│   ├── api/                  ← backend/ (Flask, Railway): recommendation + Gemini + voice
│   ├── collector/            ← AI/extraction/ (TDX static/live, optionally traffic)
│   └── simulator/            ← Simulation/ (SUMO + TraCI)
├── packages/
│   ├── evflip/               ← research/flip/src + paris/pflip, as a library
│   └── ranking/              ← TOPSIS core shared by api/ and notebooks
├── data/                     ← schema + migrations (SQLite → Postgres)
│   └── snapshots/            ← static/ TDX snapshot
├── research/
│   ├── flip/                 ← config, DECISIONS, reports, figures (no checkpoints)
│   ├── paris/                ← replication study
│   └── papers/               ← research_papers/
└── store/                    ← served model artefacts (results/xgb_base_*.json today)
```

---

## 6. Risks and consolidation debt

| Risk | Evidence | Impact |
|---|---|---|
| **Two recommendation engines drifting apart** | `AI/Algorithm/logic.py` (TOPSIS, 4 criteria) vs `backend/algorithm.py` (weighted sum, 3 criteria) | Product and paper describe different systems |
| **Wait/waiting-time criterion is a constant** | `backend/wait_model.py` returns the same value for every station | One of three ranking criteria currently does nothing |
| **Price coverage is 9%** | 270 of 3,008 stations have a charging price (mostly Taipei); the rest get the candidate median | Cost criterion is mostly imputed outside Taipei |
| **12.4 GB local tree vs 0.18 GB tracked** | Two venvs, `node_modules`, the 3.1 GB Zenodo zip, gitignored checkpoints | Fine for git; awkward for onboarding and CI — needs a setup script |
| **571 MB of loose git objects, blobs to 257 MB** | Earlier commits tracked `data.zip` and checkpoints | Slow clones; needs `gc` and probably a history rewrite |
| **Branch sprawl** | 7 local + 11 remote; this branch 31 commits behind `main`; `voice-app` fixes unmerged | Integration risk and duplicated fixes |
| **POI role is contested** | Branch `determined-bell-u7ztpb` is literally "Make POIs display-only instead of a ranking criterion", while `main` weights distance/wait/cost ⅓ each and drops POI | The 4-criterion TOPSIS of the paper is not what the product ships |
| **Secrets on disk** | `.env` present in root, `AI/`, `app/`, `backend/` | Gitignored, but one mis-add from exposure |
| **Prediction skill is genuinely small** | BSS +3.2% at 15 min; PR-AUC 0.126 | Correctly framed as a soft signal — do not let it become a hard gate |

---

## 7. Reading order

1. `AI/README.md` — the algorithm, weights, and its known limitations.
2. `research/flip/results/report_conclusion.md` — the research answer in 52 lines.
3. `research/flip/DECISIONS.md` — why every data-driven choice was made.
4. `research/flip/results/mh/multi_horizon.md` — the 15/30/60-min results table.
5. `research/paris/results/README.md` — the negative result on road traffic.
6. `backend/README.md` (on `main`) — the deployed API surface.
