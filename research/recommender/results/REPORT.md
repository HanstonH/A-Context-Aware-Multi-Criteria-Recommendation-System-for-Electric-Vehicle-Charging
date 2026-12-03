# Report: Bayesian MNL vs Neural MNL (steps 5–7)

*2026-12-03. Five seeds (each one a new simulated population plus new model initializations). Values are mean ± sd over seeds. Full tables: `eval/tables.md`. Steps 1–4: `STEPS_1-4.md`.*

```
python -m src.run_eval    # steps 5-7, all seeds (~15 min) -> results/eval/*
python -m src.report      # -> results/eval/tables.md
```

## Answer

**On this simulator, Neural MNL does not beat Bayesian MNL, and neither beats the simple regularized MNL.** All three personal learners cut the preference error roughly in half within 25 sessions (0.41 → about 0.19–0.21). The differences between them are tiny.

| Test users | Regularized MNL | Bayesian MNL | Neural MNL |
|---|---:|---:|---:|
| w error, n = 0 → 10 → 25 | 0.414 → 0.236 → **0.185** | 0.414 → 0.247 → 0.193 | 0.416 → 0.258 → 0.209 |
| log-loss, n = 10 | 1.065 | **1.063** | 1.067 |
| Closed-loop regret, 20 sessions | 0.29 ± 0.04 | 0.28 ± 0.06 (Thompson **0.25 ± 0.01**) | 0.28 ± 0.05 |
| Parameters | 16 | 14 | 1,446 |
| Update per user | 0.24 ms | 0.51 ms | 0.34 ms |

Reference points: population MNL (one model for everyone) has regret 0.57 and w error 0.42 that never improves. The oracle has regret 0.

### Bayesian vs Neural, paired bootstrap (seed × user)
- **Offline:** Bayesian is slightly better on w error (−0.008, 95% CI [−0.010, −0.006]) and log-loss (−0.008 test, −0.013 OOD). Both differences are real but small. Hit@1 is equal.
- **Closed loop:** regret is equal (CI includes 0). Neural is about 1 point better on hit@1 (CI just excludes 0).
- **OOD users** (a different type mix, noisier choices): the ranking is the same and every model is equally worse.

By the decision rule (within the error bars → the simpler model), **keep Bayesian MNL** as the learner. Regularized MNL is as accurate, but Bayesian also gives uncertainty, which Thompson card selection needs.

## Other findings
1. **Thompson sampling gives the lowest and most stable regret** (0.25 ± 0.01 vs 0.28 ± 0.06 greedy). The gain is small and not significant on its own.
2. **Bayesian uncertainty is overconfident.** The 90% intervals cover the true w only 67–75% of the time on test and 62–68% on OOD, and coverage gets worse with more data.
   - Cause: the posterior narrows around a slightly biased population model (context effects come out about 25% too small) and the Gaussian (Laplace) approximation.
   - No code bug: a single-type population is recovered correctly.
   - Possible fixes: MCMC or variational posteriors, or Σ inflated after calibration on validation users.
3. **Robust to one-off trips.** One out-of-character choice after 10 sessions moves w by only 0.04 (Bayesian, Neural) to 0.06 (regularized). A genuine choice moves it about 0.035–0.05, so an outlier is not treated as a new identity.
4. **Neural tuning:** embedding size (2/4/8) made no difference. Weight decay mattered most: 1e-4 overfit (val log-loss 1.14–1.48), 1e-2 fixed it (1.06).

## Why Neural cannot win here, and what to do
The simulator generates preferences in exactly the MNL family: a linear shift in the weight logit per context, plus a fixed per-user offset. A neural network can at best match that model, and that is what happened. Neural has room to win only if the real data has structure MNL cannot express:
- context effects that differ by user type (e.g. only time-type users react to peak hours)
- interactions (urgent × low SoC)
- preferences that drift over time, which is also when the planned GRU/Transformer history encoder becomes meaningful

**Next options:**
- (a) Add such structure to the simulator, as a second scenario, and rerun.
- (b) Run the stated-choice survey (15–30 people) to see which scenario real drivers resemble.

Without (b), any DL "win" from (a) is only as real as the assumptions written into the simulator.
