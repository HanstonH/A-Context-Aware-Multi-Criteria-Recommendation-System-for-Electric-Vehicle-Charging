# Paris Belib' replication: does road traffic help predict "becomes full"?

Data: Zenodo 10.5281/zenodo.8280566 (V1), 91 Belib' stations x 3 plugs, 15-min status,
2020-07-03 → 2021-02-18; City of Paris permanent loop counters (3,307 arcs, hourly flow q and occupancy k);
Le Bourget METAR weather. Code: `research/paris/pflip/` (reuses `research/flip/src` labels, features,
historical baseline, XGBoost and metrics unchanged). Run: `python -m pflip.run` with the flip `.venv`.

Split: train 2020-07-03 → 12-31, val 2021-01-01 → 01-24, test 2021-01-25 → 02-18 (V1's own test file has no labels).
Label: station with ≥1 free plug at t becomes FULL (0 free, ≥1 car connected) within h minutes; outages
("Other" = 3) and FULL runs > 24 h excluded, as in Taiwan.

Traffic is causal: at t only counting hours that ended by t (t_1h ≤ t); arcs within r km (≤ 8 nearest) averaged;
level, 1-h change, anomaly vs train-period arc×daytype×hour profile, max occupancy, saturated share.
`xgb_traffic_leaky` reproduces the original release's join (nearest arc, interpolated → up to 45 min of future traffic).

## Results (test period; BSS vs historical rate, 95% day-block CI; `metrics.csv`)

| h | historical PR-AUC | XGB no traffic: PR-AUC / BSS | best traffic variant vs no traffic (paired BSS) |
|---|---:|---|---|
| 15 | 0.027 | 0.091 / +4.1% [+3.4, +4.7] | 0.5 km: +0.05% [−0.14, +0.25] |
| 30 | 0.050 | 0.138 / +5.9% [+5.0, +6.8] | 1.0 km: −0.07% [−0.34, +0.20] |
| 60 | 0.090 | 0.203 / +8.0% [+6.7, +9.3] | 0.5 km: −0.30% [−0.71, +0.12] |

- Validation chose the **no-traffic model at every horizon** (all radii had higher val log-loss).
- No traffic variant differs reliably from no-traffic at any horizon, on all stations or the busiest 20%
  (`pairwise_vs_base.csv`); point estimates are mostly slightly negative and drift further below 0 at 60 min.
- Traffic features take ~2.5–3% of XGBoost gain (`context_importance.csv`) – used, but not useful out of sample.
- Weather: +0.01% / +0.15% / +0.05% (all CIs include 0).
- The leaky join did not inflate scores here (−0.07% / −0.14% / −0.21%); with hourly data and a 1-h-smooth signal the
  45-min leak carries little information about 15-min plug changes.

Conclusion: same as the Taiwan freeway experiment – recent station state + calendar explain what is predictable;
road traffic near the station adds nothing measurable for 15–60 min "becomes full" prediction.

Caveats: single seed (42); 25 test days, 925 test flips at 15 min; COVID lockdown (30 Oct – 15 Dec 2020) and curfew in
train; Paris counts are published daily (not real-time), so this is an upper bound on what live traffic could add.
