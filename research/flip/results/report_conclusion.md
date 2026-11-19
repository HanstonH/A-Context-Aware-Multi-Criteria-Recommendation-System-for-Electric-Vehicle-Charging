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
