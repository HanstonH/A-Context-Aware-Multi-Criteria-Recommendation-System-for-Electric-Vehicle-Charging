# DECISIONS — personalised recommender

Design decisions for the recommender stage, made 2026-12-03. Nothing is implemented yet.

## Pipeline
```
Request (vehicle, GPS, destination, SoC, time, urgent toggle)
 → 1 Hard filter: plug fits, station reachable, corridor/radius → M candidates
 → 2 Enrich: cost, time (drive + expected wait [+ charge in top-up]) → criteria x_i
 → 3 Pareto frontier → utility U_i = wᵀx_i → 3–4 trade-off cards
 → 4 UI: template explanation; log chosen vs. rejected cards, slot, context
 → 5 Preference learner updates w for the next request
```

## Decisions
| Decision | Reason |
|---|---|
| Prediction is an optional input to the decision model, not the core | `flip/` result: Brier skill only +3–5% over the historical rate. |
| Use the XGBoost P(full) model, with the horizon (15/30/60) matched to travel time | XGBoost beat SDGNN at every horizon; arrival time is when availability matters. |
| ~~Criteria: cost, total time, P(free)~~ → **cost and time only** (2026-12-03) | User decision: availability is not a preference. It enters as expected wait inside time, and as a hard filter. |
| Two charging modes (option C): quick top-up = DC only, time = drive + wait + charge; park & charge = AC + DC, time = drive + wait | With charge time counted for slow chargers (≈ 4 h vs 7 min of driving), "time" only meant "pick DC". People leave slow chargers while they shop or work. |
| POI not scored (display only) | User decision. |
| Both learners constrain `w ≥ 0`, sum 1 (softmax), plus a separate scale/temperature | A negative weight ("prefers more expensive") is meaningless and breaks explanations; constraining only one model would make the comparison unfair. |
| Drive time from the OSM road graph (no live traffic) | Free; the paid Google Routes API would add live traffic. Paris study: traffic added nothing measurable. |
| Pareto frontier, then a learned weighted sum (replaces TOPSIS) | An MNL choice model needs a linear utility; the weights stay readable. |
| Show 3–4 cards: slot 1 = best pick, slots 2–4 = well-separated Pareto trade-offs | Picks among the trade-offs show what the user prefers (active elicitation); also gives fallbacks. |
| Drop the battery-based weight formula | Cold start comes from the population prior and active elicitation instead. |
| ML outputs the weights `w`, not station scores | Explanations come straight from `w`; hard filters keep it safe. |
| Slot term `β_slot` in the choice likelihood | Slot 1 gets picked partly because it is first (position bias). |
| One-tap urgent toggle as a context input | The model can't see why a trip is urgent; letting the user flag it is simpler than regularizing it away. |
| Explanations are templates; an LLM may rephrase them but is not required | Avoids made-up reasons; Gemini free tier is 20 req/day. |
| Say "based on your choices" only once the user has a choice history | Keeps the explanation true. |

## Preference learner — candidates
DL is preferred, but it must beat the Bayesian MNL baseline.

| # | Model | Role |
|---|---|---|
| 0 | Fixed weights | Floor |
| 1 | Population MNL (shared `w` + context) | Is personalising worth it? |
| 2 | Regularized MNL per user | Simple personal baseline |
| 3 | Bayesian MNL (Laplace approximation) | **Main baseline** |
| 4 | Latent-class / archetype-mixture MNL | Do users form preference types? |
| 5 | Neural MNL: MLP(context, user embedding) → `w` | Simplest DL model |
| 6 | GRU history encoder → `w` | Main DL candidate |
| 7 | Transformer history encoder → `w` | Main DL candidate |
| 8 | Black-box neural utility f(c, x) | Ablation: what readable weights cost |

Exploration policies (tested separately): greedy · Thompson sampling · UCB · max-information cards · Neural-Linear Thompson sampling · NeuralUCB.

## Evaluation
| Decision | Reason |
|---|---|
| Synthetic users: real Taiwan candidate sets; hidden context-dependent `w` from a few preference types + individual noise; choice noise, slot bias, outlier trips | No real interaction logs exist. |
| Test on simulator settings unseen in training (different preference-type mix, more noise) | The prior and the DL models are trained on the simulator, so testing on the same settings would be circular. |
| Offline test: next-choice hit@1, NDCG@k, log-loss, `w` recovery error | Compares preference models alone. |
| Closed loop: cumulative regret, hit@1 over sessions 1→20, sessions to 80% hit@1 | Compares model + exploration; measures how fast cold start is solved. |
| Robustness: one injected outlier trip; shifted simulator settings | Checks over-reaction to noise and sim-to-real fragility. |
| Real check: stated-choice survey, 15–30 people × ~10 card sets | Real choices to test against, so the result doesn't rest only on the simulator. |
| 5 seeds, mean ± sd, paired bootstrap over users; report parameter count and inference time | Single-seed results were the main weakness flagged in `DL_AUDIT.md`. |
| Selection: lowest regret and fastest cold start; within the error bars → the simpler model | Same rule as the flip study. |

## Implementation, steps 1–4 (2026-12-03)
Results: `results/STEPS_1-4.md`.

| Decision | Reason |
|---|---|
| Station universe = the 2,837 flip stations | They have coordinates and availability history. |
| P(free) = historical free rate per station × weekday/weekend × hour, fit on the flip train window, shrunk to the station mean (m = 20); used at the arrival hour | Simple and causal; XGBoost can be swapped in later. |
| Charger power: TDX `Power` 1 = AC 7 kW, 2 = DC 60 kW, capped by the vehicle's maximum | TDX gives a power class, not kW. |
| Plug types: 1 CCS1, 2 CCS2, 3 CHAdeMO, 4 Tesla, 5 J1772, 6 Type 2; 3 vehicle profiles (CCS1 60%, CCS2 25%, Tesla 15%) | Matches the AC/DC split observed per code. Assumed shares. |
| Price = median of per-kWh and free rates; time-based rates are not converted; unknown (13.4%) → median of AC-only or DC stations | Same rule as `AI/Algorithm/logic.py`; TDX time-rate units are unclear. |
| Parking > NT$100 treated as not hourly → median; cost = energy × price + parking × charge hours | Parking values above that are monthly or daily fees. |
| Drive time = OSM road distance / 30 km/h | The flip road graph has no road types or speeds. |
| Search: 15 km road radius around the current position, nearest 25 reachable stations; no destination corridor | A corridor needs a route per trip; left for later. |
| Driver = vehicle + 3 habitual places (sessions start at one of them) | Realistic, and it caches the road searches (3,150 instead of 31,500). |
| Criteria x = z-scores of [−cost, −total time, P(free)] using train-request statistics | Puts the weights on a shared scale. |
| Logging policy: well-separated Pareto cards (next Pareto layer added when the front has < 4), in random slot order | Random order makes the slot bias estimable from the logs. |
| Main metrics for steps 5–6: w error and log-loss; hit@1 is secondary | The oracle is only 2–6 points above population MNL on hit@1 (standard error ~1.8 points). |
| Mode: P(top-up) = 0.30 (+0.40 if SoC < 20%); urgent → always top-up; top-up with < 2 DC options falls back to park & charge (4%) | Low battery and urgency push drivers toward fast charging; the fallback reflects areas with no DC. |
| Hard filter P(free on arrival) ≥ 0.5 | Availability is a filter, not a preference. |
| Criteria normalized once over both modes (global z-score) | A fixed NT$-per-minute trade-off, so one user's weights mean the same in both modes. |
| Mode is a context input (`topup`) | Lets the model learn "time matters more when topping up". |
| Simulator: 2 types (cost 0.75/0.25, time 0.25/0.75); mix 55/45 in-dist, 25/75 OOD; context logit shifts low_soc +0.8, urgent +2.0, peak +0.3, top-up +0.8 (time vs cost) | Matches the 2 criteria. |
| 5 seeds = 5 independent simulated datasets (step 3) + model seeds; the step-2 candidate sets are built once | Candidate sets are real-data geometry; preferences and choices are what is random. |

## Results, steps 5–7 (2026-12-03)
Report: `results/REPORT.md`.

| Decision | Reason |
|---|---|
| Neural MNL: bounded per-user scale (exp ±1.5), weight decay 1e-2, 300 epochs, emb 4, λ 30 | Unbounded scale gave log-loss 13–16; weight decay 1e-4 overfit (val log-loss 1.14–1.48 → 1.06). |
| Bayesian MNL: Laplace-EM prior, Monte-Carlo posterior predictive (64 samples) | Standard and cheap: 0.5 ms per user update. |
| **Keep Bayesian MNL (+ Thompson cards) as the learner** | Neural is not better (offline slightly worse, closed loop equal); within the error bars → the simpler model, and Thompson needs uncertainty. |
| Bayesian uncertainty is overconfident (coverage 0.62–0.75 vs 0.90) and is reported, not hidden | Laplace approximation + slightly biased population effects; a single-type check rules out a bug. |
| DL can only win with structure MNL cannot express; next: a nonlinear/drifting simulator scenario and/or the stated-choice survey | The current simulator is MNL-shaped by construction. |
