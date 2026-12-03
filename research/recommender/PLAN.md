# PLAN — Bayesian MNL and Neural MNL

Goal: build both learners on the same data and simulator, then compare them. Design reasons are in `DECISIONS.md`. Steps 1–4 done: `results/STEPS_1-4.md`. Steps 5–8 done: `results/REPORT.md`.

## 1. Setup ✅
- `research/recommender/{src,data,results}` and `config.yaml` (seeds, user counts, criteria list).
- Reuse the `flip/.venv` (torch is already installed).

## 2. Candidate sets from real data ✅
- Sample requests: origin (weighted by population or station density), SoC, time of day, urgent flag.
- Hard filter: plug fits, station reachable → M candidates.
- Criteria per station, oriented so higher = better (2026-12-03: cost and time only, two modes):
  - cost (from charging rates)
  - time = drive (OSM road graph from `flip/osm.py`) + expected wait (+ charge time in quick top-up mode)
  - P(free): not a preference; used for the expected wait and a hard filter (historical rate; XGBoost later)
- Normalize the criteria, compute the Pareto frontier, save as `choice_sets.parquet`.

## 3. Simulator (synthetic users) ✅
- 2 preference types (cost, time). True weights per user:
  `w_true(c) = type base + type context term + user noise`.
- Choice: MNL with a temperature (choice noise), plus a slot bias β_slot and ~5% outlier trips.
- Split users into train / val / test, plus an **out-of-distribution (OOD) test**: a different type mix and more noise.
- Log per session: context, shown cards, slot, chosen card.

## 4. Shared code ✅
- `utility.py`: U = wᵀx + β_slot.
- `mnl.py`: choice log-likelihood.
- `metrics.py`: hit@1, NDCG@k, log-loss, `w` recovery (cosine, L1), regret.
- `cards.py`: card selection policies (greedy, random well-separated, Thompson sampling).
- Quick baselines: fixed weights, population MNL, regularized MNL. If these misbehave, the simulator is wrong.

## 5. Bayesian MNL ✅
1. Parameterize w = softmax(z) with a scale term. Empirical Bayes on train users: fit the population prior N(μ, Σ) on z, the context matrix W_ctx and β_slot.
2. Per user: MAP estimate via Newton steps → Laplace posterior (the Hessian gives the covariance).
3. Update after each choice; for Thompson sampling, sample `w` from the posterior.
4. Checks: `w` recovery improves with more sessions; 90% posterior intervals contain the true `w` about 90% of the time.

## 6. Neural MNL ✅
1. `w = softmax(MLP(context, user embedding))`, then the same MNL loss and β_slot.
2. Train on train users (one embedding per user); tune on val users.
3. New user: start from the mean embedding; after each choice, take a few gradient steps on the embedding only, with an L2 pull toward the mean.
4. Exploration for now: greedy or random cards. Neural-Linear Thompson sampling comes later.

## 7. Evaluation ✅
- **Offline, rolling:** fit on the first n choices, predict choice n+1, for n = 0…20.
- **Closed loop:** 20 sessions per test user. Report regret, the hit@1 curve, and sessions to 80% hit@1.
- **Robustness:** OOD test users; one injected outlier trip (how far `w` jumps).
- 5 seeds, mean ± sd, paired bootstrap over users. Also report parameter count and inference time.

## 8. Write-up ✅
- Results in `results/REPORT.md`; new decisions go in `DECISIONS.md`.

## Open questions
- None. Resolved: POI not scored; `w ≥ 0` in both models (Bayesian: Laplace on z, w = softmax(z)); drive time from OSM.
