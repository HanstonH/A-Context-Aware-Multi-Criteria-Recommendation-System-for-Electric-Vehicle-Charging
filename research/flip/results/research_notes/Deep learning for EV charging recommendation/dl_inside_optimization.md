# DL inside optimization and decision pipelines: cross-field patterns for EV charging recommendation

Scope note: this covers ways a learned model sits inside an optimizer or decision procedure. Two areas are excluded because other researchers cover them: end-to-end decision-focused losses (SPO, DFL) and RL dispatch. Project frame: we have a calibrated XGBoost model of P(free charger at arrival) for 15, 30 and 60-minute horizons at 2,837 Taiwanese stations, on a 15-minute occupancy grid. There are no user logs. Evaluation is a historical replay that gives the realized outcome for every candidate station on every request.

Citation reliability: most citations below were verified in this session through search results or fetched pages. Items marked **[prior knowledge; URL not re-fetched]** are canonical papers cited from memory. Their bibliographic details are believed correct but were not re-checked in this session.

---

## Q1. Learning to optimize / ML-augmented solvers (learned branching, neural diving, learned heuristics, warm-starts): relevant for station-assignment or scheduling MILPs?

### Takeaway
These methods make repeated MILP solves faster by learning branching, diving, primal heuristics or warm-starts from a distribution of similar instances. They pay off only when a hard MILP is solved many times under tight time limits. Single-user station recommendation is a small ranking or enumeration problem that needs no MILP solver. This pattern only becomes relevant if the project adds a *coordinated, multi-request* assignment MILP (assigning many concurrent EV requests to capacity-limited stations). Even then, at Taiwan scale an off-the-shelf solver will probably be fast enough.

### Cited Findings
- **Neural Diving and Neural Branching** (Nair et al., DeepMind/Google Research, arXiv:2012.13349, Dec 2020, revised July 2021). Neural Diving trains a deep network to produce several *partial assignments* of integer variables, and SCIP then solves the smaller residual MIPs. Neural Branching imitates a GPU-scalable variant of Full Strong Branching to choose branching variables. Learning-augmented SCIP was reported 2x to 10x better at large time limits on most of six datasets (including two Google production datasets and MIPLIB) and 10^5x better on one. A separate network was trained per dataset. — [arXiv 2012.13349](https://arxiv.org/abs/2012.13349)
- **Learned branching with GNNs** (Gasse, Chételat, Ferroni, Charlin, Lodi, NeurIPS 2019, "Exact Combinatorial Optimization with Graph Convolutional Neural Networks"). The MILP is encoded as a bipartite variable-constraint graph, and a GCNN is trained by imitation learning of strong branching inside SCIP. **[prior knowledge; URL not re-fetched]** — [arXiv 1906.01629](https://arxiv.org/abs/1906.01629)
- **Survey framing** (Bengio, Lodi, Prouvost, "Machine learning for combinatorial optimization: a methodological tour d'horizon", European Journal of Operational Research 290(2), 2021). It separates (a) end-to-end learned solvers, (b) ML that configures or parameterizes a solver beforehand, and (c) ML called repeatedly inside the solver (e.g., branching). It stresses that learned components exploit an *instance distribution*. **[prior knowledge; URL not re-fetched]** — [arXiv 1811.06128](https://arxiv.org/abs/1811.06128)
- **Survey** (Kotary, Fioretto, Van Hentenryck, Wilder, "End-to-End Constrained Optimization Learning: A Survey", IJCAI 2021). It covers ML-augmented CO solvers and "predict-the-solution" proxies. **[prior knowledge; URL not re-fetched]** — [arXiv 2103.16378](https://arxiv.org/abs/2103.16378)
- **Learning warm-start points** for AC-OPF (Baker, 2019). A neural network predicts a starting point for an iterative OPF solver, so the solver still guarantees feasibility while running faster. **[prior knowledge; URL not re-fetched]** — [arXiv 1905.08860](https://arxiv.org/abs/1905.08860)
- **EV-specific learned scheduling solver: DClEVerNet** (arXiv:2305.11195, 2023). A deep network approximates solutions of a time-coupled *binary* EV charging scheduling problem in large networked facilities. Its input/output encoding lets a model trained on small instances scale to much larger ones, and it is combined with approximation-algorithm techniques to keep solution quality. — [arXiv 2305.11195](https://arxiv.org/pdf/2305.11195); [summary](https://bohrium.dp.tech/paper/arxiv/2305.11195)

### Inferences
- Single-request recommendation scores N candidate stations (e.g., N <= 50 within range) on a few criteria. Enumeration takes microseconds, so learned branching or diving adds nothing.
- The pattern fits a **batch/coordinated assignment** formulation. Given all requests arriving in a 15-minute slot, assign them to stations to maximize sum of P(success) minus detour, subject to expected free connectors. That is a generalized assignment / b-matching MILP, and the replay data could produce thousands of such instances (one per time slot). That instance distribution is exactly what Gasse- or Nair-style methods need. But it is likely small enough (hundreds of requests x tens of nearby stations) that Gurobi/HiGHS solves it in well under a second, so learned acceleration would be a methodological demo, not a necessity.
- A cheap, feasible variant is "predict-and-fix" or neural diving-lite. A small network or GNN predicts which (request, station) pairs will be 1 in the optimal batch assignment, those are fixed, and the remainder is solved exactly. This mirrors Nair et al. at graduate-student scale and can be trained on solver outputs from replay. Unlike DFL it does not need user logs.

### Gaps
- No paper was found that applies learned branching, diving or warm-start specifically to *EV charging station assignment / recommendation* MILPs. DClEVerNet targets charging *power scheduling* inside facilities, not station choice.
- No benchmark sizes were found for real-time city-scale EV-to-station assignment MILPs, so whether a solver alone is fast enough at Taiwan scale is an inference, not a finding.

---

## Q2. Surrogate / proxy models: DL replacing expensive simulators or objective evaluations (OPF proxies such as DC3, building energy, process optimization, traffic). How would a neural surrogate of "expected outcome of recommending station s" be used?

### Takeaway
There are two distinct surrogate patterns. **(A) Optimization proxies** learn the map from problem parameters to optimal decisions (DC3 for ACOPF). **(B) Embedded / constraint-learning surrogates** learn the map from decision to outcome and are embedded inside a MILP or used by a search algorithm (OMLT, Gurobi-ML, Mišić's tree-ensemble optimization, and the EV-specific NEO and ANN-surrogate station design). Pattern B fits the project better. The XGBoost P(free) model already *is* a learned outcome surrogate. The natural extension is a surrogate of the *realized replay outcome* (wait time, success, total time-to-charge) as a function of (request context, station, horizon). The decision layer then optimizes over it, possibly by embedding it in a MILP for coordinated assignment.

### Cited Findings
- **DC3** (Donti, Rolnick, Kolter, ICLR 2021). A network predicts a subset of variables, "completion" solves the equality constraints for the rest, and "correction" steps handle inequalities, so outputs satisfy hard constraints. It is demonstrated on synthetic problems and AC optimal power flow. A secondary summary reports about 10x speed-up over IPOPT on a non-convex task, which is unverified against the paper. — [ICLR 2021 poster](https://iclr.cc/virtual/2021/poster/2868); [arXiv 2104.12225](https://arxiv.org/abs/2104.12225v1); [mlanthology](https://mlanthology.org/iclr/2021/donti2021iclr-dc3/)
- **OPF proxy line continues**: Sobolev training of end-to-end optimization proxies (2025) reports up to 56% lower MSE and up to 400% lower median worst-case constraint violation on three large ACOPF benchmarks, with optimality gap < 0.22%. — [arXiv 2505.11342](https://arxiv.org/html/2505.11342v1). A 2025 paper notes that real-time time limits are "fueling a plethora of research on ML-based optimization proxies" and studies data-poisoning attacks on DC-OPF proxies. — [arXiv 2502.05727](https://www.arxiv.org/pdf/2502.05727)
- **Lagrangian-dual deep learning for OPF** (Fioretto, Mak, Van Hentenryck, AAAI 2020). Constraint violations are penalized with learned Lagrangian multipliers during proxy training. **[prior knowledge; URL not re-fetched]** — [arXiv 1909.10461](https://arxiv.org/abs/1909.10461)
- **Embedding trained models in MILPs**:
  - OMLT is a Python package that represents neural networks and gradient-boosted trees inside Pyomo, with full-space, reduced-space and MILP formulations and ONNX/Keras import. In OMLT's big-M MILP reformulation, each ReLU neuron becomes four linear constraints plus one binary. — [PyPI OMLT](https://pypi.org/project/omlt/0.2.0); [bilevel scheduling with embedded NNs, arXiv 2304.11244](https://arxiv.org/pdf/2304.11244)
  - Gurobi ships an open-source package (gurobi-machinelearning) that embeds ReLU ANNs into Gurobi models automatically. — [arXiv 2307.07457](https://arxiv.org/pdf/2307.07457)
  - A 2025 survey describes "constraint learning" as using a NN as a surrogate for part of the constraints or objective of an optimization model. — [arXiv 2505.01985](https://arxiv.org/html/2505.01985v3)
  - Fajemisin et al., "Optimization with constraint learning: a framework and survey", EJOR 2024. **[prior knowledge; URL not re-fetched]** — [arXiv 2110.02121](https://arxiv.org/abs/2110.02121)
  - **Tree ensembles inside MILP**: Mišić, "Optimization of Tree Ensembles", Operations Research 2020. It is a MILP formulation for optimizing decisions whose objective is a trained random forest or gradient-boosted tree model, which applies directly to an XGBoost predictor. **[prior knowledge; URL not re-fetched]** — [arXiv 1705.10883](https://arxiv.org/abs/1705.10883)
- **EV-specific surrogates in optimization**:
  - NEO (FAIA / ECAI 2023). A neural demand-prediction model feeds a CMA-ES evolutionary optimizer for EV charging station placement and allocation, with a demand-uncertainty vector at each demand point. — [IOS Press](https://ebooks.iospress.nl/DOI/10.3233/FAIA231004); [ResearchGate](https://www.researchgate.net/publication/376547738_NEO_Neural_Demand_Prediction_and_Evolutionary_Optimization_of_EV_Network_Charging_Infrastructure)
  - "Surrogate-Assisted Combinatorial Optimization of EV Fast Charging Stations" (IEEE). An ANN surrogate trained on outputs of an adjustable charging-station simulation model replaces the simulator during combinatorial design optimization of modular DC fast-charging stations. — [IEEE Xplore 10100959](https://ieeexplore.ieee.org/document/10100959/)
  - Input-convex neural networks (ICNNs) model battery degradation and are embedded in a multi-objective V2G optimization (Mallick et al., 2025). Convexity keeps the embedded optimization tractable. — [search summary; source list](https://repository.tudelft.nl/file/File_31a119cd-2678-4b5e-b9f0-7bef12116c64) (attribution to this exact URL is uncertain; see Gaps)
- **Prescriptive analytics without decision logs** (Bertsimas & Kallus, "From Predictive to Prescriptive Analytics", Management Science 2020). ML models (kNN, CART, random forests) produce sample weights over historical outcomes, and the decision minimizes weighted empirical cost. It needs only covariate-outcome histories, not logs of past decisions. **[prior knowledge; URL not re-fetched]** — [arXiv 1402.5481](https://arxiv.org/abs/1402.5481)

### Inferences
- **Concrete use of an outcome surrogate for this project.** Replay produces, for every request r and every candidate station s, the realized outcome y(r,s), e.g., found free connector (0/1), wait minutes, total time-to-charge. That is a full-information (counterfactual-complete) dataset, so a surrogate f_theta(x_r, s) ≈ E[y | r, s] can be trained by plain supervised learning with no off-policy or bandit correction. That is the key advantage of having no user logs but full replay. The optimizer then (i) ranks stations by a multi-criteria utility U = w1·P_success − w2·detour − w3·E[wait] computed from surrogate outputs, or (ii) embeds f_theta in a coordinated assignment MILP via OMLT/Gurobi-ML (NN) or Mišić-style constraints (XGBoost).
- The DL contribution can be framed as a **multi-output neural outcome surrogate**: a shared encoder over station embedding, time, weather and POI, with heads for P(free at 15/30/60), E[wait] and P(fallback needed). It feeds the decision layer and can be compared against an XGBoost-per-target baseline. Even if it does not beat XGBoost on AUC, it may give smoother, *differentiable* outputs that are easier to optimize over and to embed (ReLU MLP to MILP, or ICNN for convex utility).
- DC3-style "parameters to decision" proxies are less natural here, because the exact decision problem is cheap. They become relevant only for coordinated multi-request assignment under real-time limits.
- Bertsimas–Kallus prescriptive weighting is a strong, cheap baseline. Find historical (time-of-day, weather, station-neighborhood) contexts similar to the current one, then pick the station minimizing average realized cost over those neighbors' replay outcomes. It also directly uses the replay data.

### Gaps
- I did not verify the ICNN-V2G paper's venue or its URL attribution. The search summary named "Mallick et al., 2025" without a definitive link.
- No study was found that trains a surrogate of *recommendation outcome per station* from historical occupancy replay. This appears to be an open niche, which is a contribution opportunity but also means no precedent numbers.

---

## Q3. Learned value functions in approximate dynamic programming (Powell's ADP, fleet/truckload, ride-hailing value-function + matching, neural ADP)

### Takeaway
In fleet management and ride-pooling, the standard pattern is "solve a one-step assignment ILP whose objective adds a learned value V(post-decision state)". It started with linear/piecewise-linear VFAs (Powell) and moved to neural VFAs (NeurADP, AAAI 2020: +16% requests served). For EV charging recommendation, the analogue is to add a learned "cost-to-go if this station turns out busy" term. That converts a myopic P(free) ranking into a sequential search policy. This is exactly what Guillet et al. (Transportation Science 2022) do with dynamic programming, reporting up to 44% less search time than myopic approaches.

### Cited Findings
- **NeurADP** (Shah, Lowalekar, Varakantham, AAAI 2020, pp. 507–515). Ride-pool matching is cast as ADP. A neural value function is learned from ILP-based assignments, and the per-step matching ILP scores candidate actions using that learned value. It serves up to 16% more requests than leading approaches on real data (about 40% relative improvement over baseline). Earlier taxi ADP used linear VFAs tied to LP duals, which do not extend to integer ride-pool assignment. — [AAAI OJS](https://ojs.aaai.org/index.php/AAAI/article/view/5388/5244); [arXiv 1911.08842](https://ar5iv.arxiv.org/html/1911.08842); [SMU record](https://ink.library.smu.edu.sg/sis_research/5992); [mlanthology](https://mlanthology.org/aaai/2020/shah2020aaai-neural)
- **Powell-school ADP for fleet management** (Simão, Day, George, Gifford, Nienow, Powell, "An Approximate Dynamic Programming Algorithm for Large-Scale Fleet Management: A Case Application", Transportation Science 43(2), 2009). Truckload driver assignment uses an assignment LP plus piecewise-linear value functions of post-decision driver states, learned from simulation. **[prior knowledge; URL not re-fetched]** — [DOI 10.1287/trsc.1080.0238](https://doi.org/10.1287/trsc.1080.0238)
- **EV charging station search as an MDP** (Guillet, Hiermann, Kröller (TomTom), Schiffer, Transportation Science 56(2):483–500, 2022; arXiv:2012.00883):
  - The problem is a finite-horizon MDP. The driver visits a sequence of stations, each available with probability p_c. If a station is found blocked, its availability "recovers" over time via a function r_c(Δ). Variants allow waiting and heterogeneous charging speeds, and an energy/SoC-aware variant exists. — [arXiv PDF 2012.00883](https://arxiv.org/pdf/2012.00883)
  - Solution methods are an exact labeling algorithm with dominance rules, a heuristic labeling algorithm for real time, and a one-step decision rollout (Goodson et al. 2017). — [arXiv abs](https://arxiv.org/abs/2012.00883)
  - Instances come from real-world data for Berlin and San Francisco (SF-1, BER-1, SF-2). Compared with myopic approaches, the algorithms "decrease the average time spent finding an available station by up to 44%" and improve robustness and the probability of search success. — [arXiv PDF](https://arxiv.org/pdf/2012.00883); [EconPapers](https://econpapers.repec.org/RePEc:inm:ortrsc:v:56:y:2022:i:2:p:483-500)
  - Availability probabilities are *given inputs*, motivated by an internal TomTom Berlin study (2019). In that study, availability was 94% where ≥2 legal parking spots were nearby but only 56% where there were none, and 34% of points were "ICEd" (blocked by non-charging vehicles) where no parking was available. — [arXiv PDF](https://arxiv.org/pdf/2012.00883)
- **Multi-agent follow-up** (Guillet & Schiffer, "Coordinated Charging Station Search in Stochastic Environments: A Multi-Agent Approach", arXiv:2204.14219). It addresses several drivers searching at once and targeting the same station. — [arXiv 2204.14219](https://www.arxiv.org/abs/2204.14219)
- **Parking analogue: Probability-Aware Parking Selection** (Hickert, Li, He, Wu, IEEE T-ITS 27(3), 2026; arXiv:2601.00521). A DP routes drivers through lots using lot-level availability probabilities to minimize expected time-to-arrive, with a closed-form condition for waiting at a lot versus trying others. On Seattle data, availability-estimate MAE fell from 7% to below 2% as observation frequency rose. Probability-aware strategies cut time by up to 66% versus probability-unaware baselines, but still took up to 123% longer than direct-to-destination estimates. — [arXiv 2601.00521](https://arxiv.org/html/2601.00521v2)

### Inferences
- **This is the most directly transferable pattern.** Guillet et al. assume static or exogenous p_c. The project's XGBoost already gives *time-dependent, context-aware* P(free at arrival) for 15/30/60-minute horizons, which is a strict upgrade of the input to their DP. The pipeline would be predictor → availability probabilities at each station's arrival time → labeling/rollout DP over station visit sequences → recommend the first station (plus a fallback plan).
- **Where DL enters (NeurADP-style).** The exact DP cost grows with candidate-set size and horizon. A neural value function V_phi(current location, time, SoC, set of visited/blocked stations, context) can be trained by fitted value iteration on the replay simulator to approximate the DP cost-to-go, then used as a one-step lookahead: score(s) = travel(s) + P_free(s)·charge_cost(s) + (1 − P_free(s))·V_phi(post-state after failing at s). This is an "ADP with neural VFA", not end-to-end RL, and it is trainable offline from occupancy replay alone.
- The recovery function r_c(Δ) in Guillet et al. corresponds directly to the project's conditional transition "P(free at t+Δ | busy at t)", which can be estimated from the 15-minute occupancy grid. This adds correlation-in-time, which their base model only handles parametrically.
- The replay design also allows *exact* evaluation of any search policy, because the realized occupancy of every station at every timestamp is known. It can therefore measure success rate and time-to-charge for myopic top-1, myopic plus fallback, DP, and neural-VFA policies.

### Gaps
- I could not confirm in-session whether Guillet et al.'s experiments used time-varying p_c learned from data or synthetic distributions. The extracted text indicates p_c values were set per instance with an "expected availability" parameter, informed by the TomTom study.
- No paper was found that combines a *learned* occupancy predictor with a *neural* VFA for EV station search. This combination appears novel.

---

## Q4. MPC with learned (neural) dynamics models (EV smart charging, HVAC, robotics): does MPC with a learned occupancy model fit a re-routing decision?

### Takeaway
Learned-dynamics MPC is mature in buildings (Drgoňa's differentiable predictive control, BOPTEST benchmarks) and is emerging for EV charging scheduling (OOD-aware MPC/learning hybrids, LSTM-forecast MPC). For a recommendation and re-routing decision, the "MPC" reading is a **receding-horizon re-plan**. At each 15-minute tick or on approach, re-query the learned occupancy model with the latest observed state, re-solve the station choice (or Q3's DP), commit only to the next leg, and repeat. That fits naturally and is cheap. Full differentiable MPC with neural dynamics is overkill because the driver's "control" is discrete and low-dimensional.

### Cited Findings
- **Differentiable Predictive Control (DPC)** (Drgoňa et al., PNNL). A dynamics model is learned from data, and a neural control policy is trained offline by backpropagating the MPC loss through the learned model, removing the online optimization. It is applied to multi-zone building thermal control in "Deep Learning Explicit Differentiable Predictive Control Laws for Buildings" (2021). — [arXiv 2107.11843](https://arxiv.org/abs/2107.11843v1); [OSTI 1831144](https://www.osti.gov/biblio/1831144)
- **BOPTEST MPC benchmarking** (arXiv:2301.13447). Differentiable surrogate models of nonlinear building dynamics are trained offline, and nonlinear MPC with box constraints is then solved by automatic differentiation on the five-zone BOPTEST model. — [arXiv 2301.13447](https://arxiv.org/pdf/2301.13447)
- **End-to-end DPC with probabilistic constraint guarantees for building demand response** (arXiv:2603.22104, 2026). A transformer dynamics model is trained with the control objective in mind, because sequential identify-then-control is decoupled. — [arXiv 2603.22104](https://arxiv.org/pdf/2603.22104)
- A DPC paper notes neural policies "often struggle with maintaining feasibility" and adds projection layers and barrier functions. — [NSF PAR 10647782](https://par.nsf.gov/servlets/purl/10647782)
- **EV charging, MPC and learning**: "Out-of-Distribution-Aware Electric Vehicle Charging" (arXiv:2311.05941) argues MPC is often too conservative and data-independent while RL is overly aggressive, and combines them. It is evaluated on Caltech ACN-Data, including COVID-19 behavior shifts. — [arXiv 2311.05941](https://arxiv.org/html/2311.05941v3)
- LSTM forecasts of EV arrivals and demand feeding MPC for mobile charging robots (Preprints 2025) report that combining MPC with predictive models improves charging strategies. This is a preprint, not peer reviewed. — [Preprints 202507.0506](https://www.preprints.org/manuscript/202507.0506/v1)
- GNN-DT (Orfanoudakis et al., *Energy and AI*, 2026) combines GNN embeddings with a decision transformer learned from offline trajectories for EV charging and reportedly beats RL/MPC baselines with fewer trajectories. This is from the search summary, not verified in full text. — [search result list](https://repository.tudelft.nl/file/File_a2f5d3cd-3f55-40a5-9ca0-257509c02b21?preview=1)

### Inferences
- In this project the "dynamics" are the station-occupancy evolution, which is exogenous to a single driver's action (one EV barely changes occupancy). So MPC reduces to *re-planning with refreshed forecasts*. The learned model is the 15/30/60-minute P(free) predictor conditioned on the current observed status, which the user already has.
- A concrete replay experiment is to compare (a) recommend once at request time, (b) re-plan at T−15 and T−5 minutes before arrival using updated occupancy, and (c) re-plan plus the Q3 DP fallback. The metric is realized success and time-to-charge. This is a clean "closed-loop" contribution that needs no user logs.
- DPC-style training (learning a policy network by differentiating through a learned dynamics model) does not transfer well. The action space is discrete (which station), and occupancy dynamics are not controlled by the agent.
- If the project adds a coordinated mode (many EVs influencing occupancy), occupancy becomes endogenous. Then MPC with a learned demand-response model of occupancy becomes meaningful, but it would need assumptions about compliance rates because there are no user logs.

### Gaps
- No paper was found that applies learned-dynamics MPC specifically to *driver re-routing between charging stations*. The EV MPC literature found concerns power scheduling at sites.

---

## Q5. Robust / stochastic optimization with DL-generated scenarios or learned uncertainty sets (conformal sets, deep generative scenarios): risk-aware station selection under P(free) uncertainty

### Takeaway
Two mature patterns transfer. **(i) Conformal uncertainty sets.** Calibrated prediction regions feed robust optimization (Johnstone & Cox 2021; Patel, Rayan, Tewari "Conformal Contextual Robust Optimization" 2023/24). **(ii) Deep generative scenario generation** (GANs for spatio-temporal renewable scenarios, Chen et al. 2018) feeds stochastic programs. For station selection, (i) gives a cheap, assumption-light "worst-case-within-coverage" score per station. (ii) gives *joint* occupancy scenarios across nearby stations, which matters because neighbouring stations' busy states are correlated. A myopic independent-P(free) ranking ignores that correlation when choosing a fallback.

### Cited Findings
- **Conformal uncertainty sets for robust optimization** (Johnstone & Cox, PMLR v152, 2021). Conformal prediction regions are linked to RO, giving finite-sample-valid, conservative ellipsoidal uncertainty sets using a Mahalanobis conformity score. — [PMLR](https://proceedings.mlr.press/v152/johnstone21a.html); [arXiv 2105.14957](https://arxiv.org/abs/2105.14957v2)
- A follow-up applying conformal sets to robust min-cost flow (Johnson, Cox, Johnstone, PMLR v329, 2026) reports that full-conformal models showed inconsistencies in coverage. — [PMLR v329](https://proceedings.mlr.press/v329/johnson26a.html)
- **Conformal-Predict-Then-Optimize (CPO)** (Patel, Rayan, Tewari, "Conformal Contextual Robust Optimization"). It uses informative, possibly nonconvex conformal regions from generative models over high-dimensional spaces as uncertainty sets for contextual robust decisions. — [arXiv 2310.10003](https://arxiv.org/pdf/2310.10003v1.pdf)
- **GAN scenario generation** (Chen, Wang, Kirschen, Zhang, "Model-Free Renewable Scenario Generation Using Generative Adversarial Networks", arXiv 1707.09676, 2017/2018). Two interconnected deep networks generate scenarios capturing temporal and spatial patterns across many renewable sites, avoiding hard-to-scale probabilistic models. The search did not confirm the IEEE Trans. Power Systems venue. A follow-up ("An Unsupervised Deep Learning Approach for Scenario Forecasts") generates scenario forecasts by optimizing in the latent space. — [arXiv 1707.09676](https://arxiv.org/abs/1707.09676); [arXiv 1711.02247](https://arxiv.org/pdf/1711.02247v2.pdf); [spatio-temporal scenarios, arXiv 1903.05274](https://arxiv.org/abs/1903.05274v1)
- **EV-specific learned uncertainty sets**: a 2025 robust EV-charging-station scheduling paper builds a data-driven uncertainty set using a neural network trained on large historical data. — [ResearchGate, Robust Optimization Scheduling of an EV Charging Station](https://www.researchgate.net/publication/396092102_Robust_Optimization_Scheduling_of_an_Electric_Vehicle_Charging_Station_Based_on_Interval-Valued_Intuitionistic_Fuzzy_Information). A 2025 review notes that scenario-reduction and surrogate-assisted optimization improve efficiency under uncertainty in EV infrastructure planning. — [Energies 19(5):1131 review](https://www.mdpi.com/1996-1073/19/5/1131)
- An LSTM plus Bayesian probability approach to capture forecasting uncertainty in EV occupancy was mentioned in search results, but its source was not pinned down (see Gaps).

### Inferences
- **Risk-aware selection rules usable with the existing model**:
  1. *Conformal lower bound.* Calibrate per-horizon conformal intervals on P(free) (or on predicted free-connector count). Rank by the lower bound, or a utility of the form max_s [ L_s(α) − λ·detour_s ]. This is the robust counterpart of ranking by mean.
  2. *Chance-constrained top-k.* Choose a recommendation set (primary plus fallback) such that P(at least one free) ≥ 1−ε. Computing that probability needs a *joint* model.
  3. *Scenario-based selection.* Generate S joint occupancy scenarios for nearby stations for the next 60 minutes, then choose the station or plan minimizing CVaR of time-to-charge across scenarios. In historical replay, *real historical days with similar context* can serve as scenarios (an empirical, Bertsimas–Kallus-style scenario set), with a deep generative model (conditional VAE/GAN/diffusion over the 15-minute occupancy grid) as the DL contribution that produces more scenarios than history provides.
- A conditional generative model of joint occupancy is a realistic place for DL to add value even though graph DL did not beat XGBoost on *marginal* prediction. Its value is in capturing *cross-station correlation*, which per-station XGBoost marginals cannot. It can be evaluated on decision metrics (CVaR, fallback success) in replay, not just on AUC.
- Conformal methods need only a calibration split of the replay data, so they are very feasible for a graduate student.

### Gaps
- No paper was found that applies conformal or GAN-scenario methods specifically to *driver-facing charging station recommendation*. The EV examples found are station-side scheduling and planning.
- I did not verify the journal venue of Chen et al. (believed to be IEEE Trans. Power Systems 2018, unconfirmed in search).
- The "LSTM + Bayesian probability" EV-occupancy uncertainty result appeared only in a search-engine summary without a clear source, so it is excluded as a finding.

---

## Q6. Analogous problems (parking guidance, hospital/ED routing, queue recommendation, overbooking, congestion-aware routing): what DL-in-the-loop methods are used?

### Takeaway
Across analogues the dominant architecture is the same two-stage pattern: **learned availability/crowding probability → probabilistic or DP-based choice**, occasionally followed by RL. Parking has the most developed theory (probability-aware DP, threshold rules, commercial Bayesian availability models). ED/ambulance destination selection is moving from distance-only to capacity-forecast-aware but is mostly retrospective or simulation-based. Coordination effects (many users sent to the same resource) are a recurring known failure mode.

### Cited Findings
- **Parking: probability-aware DP** (Hickert et al., IEEE T-ITS 2026). Up to 66% time reduction versus probability-unaware baselines on Seattle data (details in Q3). — [arXiv 2601.00521](https://arxiv.org/html/2601.00521v2)
- **Parking: threshold rule.** "Where Should You Park Your Car? The 1/2 Rule" (arXiv 2003.10603). In an idealized lot, a threshold strategy's success probability τ(1−τ) peaks at τ = 1/2. — [arXiv 2003.10603](https://arxiv.org/pdf/2003.10603)
- **Parking: industry.** EasyPark estimates the probability of finding a spot by time and city block with a Bayesian model and uses Gurobi optimization. It notes the probability drops when a driver passes the same block a second time, a "recovery"-type effect like Guillet et al.'s r_c(Δ). — [Gurobi case study](https://gurobi.com/case_studies/easy-park-urban-parking-optimization)
- **Parking: patents.** Probabilistic parking routes score candidate routes by combined probability of success from historical vacancy data. Google-family street-parking patents note that optimal search-route computation can grow exponentially with segments, so heuristics are required. — [US 11231280](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11231280); [US 8779941](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/8779941)
- **Parking: stochastic assignment policies** (Schlote et al., Univ. Pisa). Randomized assignment of spaces to arriving cars trades certainty for lower information needs, with robustness checked in simulation. This is relevant to avoiding herding when many users get the same recommendation. — [UniPi repository PDF](https://arpi.unipi.it/bitstream/11568/369667/1/ITS_DUBLIN20140121%20(1).pdf)
- **EV coordination:** Guillet & Schiffer's multi-agent extension targets multiple drivers converging on the same station. — [arXiv 2204.14219](https://www.arxiv.org/abs/2204.14219)
- **ED/ambulance routing**:
  - IEOM 2026 (Bangkok) conference paper. A hybrid ARIMA-LSTM forecast produces a hospital crowdedness index, which a DQN combines with accident location to route ambulances. It argues prior routing ignored destination capacity. — [IEOM 2026 PDF](https://ieomsociety.org/proceedings/bangkok2026/224.pdf)
  - Duke/Durham County EMS (MLHC 2022 abstract). A real-time ED capacity tool guides transport, motivated by 295 ED diversions in the study period. — [MLHC abstract](https://machinelearning-forhealthcare-b5l4.squarespace.com/s/78-ED_Camera_Abstract.pdf)
  - A PLoS One 2023 study found the closest ED is not always optimal for certain stable high-acuity patients, with ML admission prediction AUC 0.77–0.78. — [search record](https://bvbvf1.bib-bvb.de/vufind/PrimoRecord/cdi_plos_journals_2856784435)
  - An Oxford MSOM-style ED paper is in the same results. — [ED MSOM PDF](https://users.ox.ac.uk/~mast0315/ED_MSOM.pdf). A WSC 2021 paper notes hospital-selection rules get less attention than ambulance dispatch. — [WSC 2021 PDF](https://www.informs-sim.org/wsc21papers/091.pdf)
- **Ride-hailing value function plus matching** (also Q3). Learned spatio-temporal values combined with a bipartite matching solver are the industrial pattern (e.g., DiDi; Xu et al., KDD 2018, "Large-Scale Order Dispatch in On-Demand Ride-Hailing Platforms: A Learning and Planning Approach"). This overlaps with RL dispatch covered by others. **[prior knowledge; URL not re-fetched]** — [DOI 10.1145/3219819.3219824](https://doi.org/10.1145/3219819.3219824)

### Inferences
- The closest analogue is parking search. The EV problem differs in longer dwell times (charging sessions of 30–90 minutes, so occupancy changes more slowly and is more predictable at 15–60-minute horizons), charger heterogeneity (kW, connector), SoC constraints, and ICEing. The Hickert et al. DP and the Guillet et al. MDP are the two most directly reusable formal models.
- ED routing shows that the "forecast capacity → destination choice" pipeline is valued even with modest predictive accuracy. The decision layer (fallbacks, waiting options) carries much of the benefit. This supports evaluating on *decision* metrics rather than predictor AUC, consistent with graph DL not beating XGBoost on prediction.
- Herding/coordination risk (from parking and Guillet & Schiffer) is relevant if the system is deployed at scale. A replay can simulate it by injecting synthetic recommended EVs and propagating their effect on occupancy. That needs assumptions, because there are no user logs.

### Gaps
- **Airline/hotel overbooking with DL in the loop**: not researched in this session for lack of tool budget. I found no sources, so no claims are made.
- **Restaurant/queue recommendation with learned wait times inside an optimizer**: no sources found in this session.
- **Network routing with learned congestion** (e.g., learned travel-time models inside shortest-path): not specifically searched.

---

## Q7. EV-specific DL-in-optimization (smart charging scheduling, E-VRP with charging stops, charging station pricing/recommendation), 2019–2026

### Takeaway
EV-side DL-in-optimization is concentrated in **site-level charging scheduling** (DClEVerNet proxies, MPC+learning hybrids, ICNN-embedded V2G, GNN decision transformers) and **infrastructure planning** (NEO neural demand + CMA-ES, ANN surrogate for station design, NN-learned uncertainty sets). **Driver-facing station recommendation** is dominated by MDP/DP search (Guillet et al.) and by RL (out of scope here). The specific combination of learned availability, surrogate/VFA/conformal decision layer, and replay evaluation appears under-explored.

### Cited Findings
- **Scheduling proxies:** DClEVerNet (2023), a deep combinatorial learning approach for time-coupled binary EV scheduling that generalizes from small to large instances. — [arXiv 2305.11195](https://arxiv.org/pdf/2305.11195)
- **MPC + learning:** OOD-aware EV charging (Caltech ACN-Data). — [arXiv 2311.05941](https://arxiv.org/html/2311.05941v3)
- **Planning with neural demand + evolutionary optimization:** NEO (FAIA 2023). — [IOS Press](https://ebooks.iospress.nl/DOI/10.3233/FAIA231004)
- **ANN surrogate for station design:** IEEE 10100959. — [IEEE Xplore](https://ieeexplore.ieee.org/document/10100959/)
- **Driver station search:** Guillet et al., TS 2022 (up to 44% less search time than myopic). — [arXiv 2012.00883](https://arxiv.org/pdf/2012.00883). Multi-agent extension. — [arXiv 2204.14219](https://www.arxiv.org/abs/2204.14219)
- **Recommendation literature framing:** recommendation for m charging events can be a Pareto optimization over idle time = travel + queue time (2025 survey). — [arXiv 2509.04533](https://arxiv.org/html/2509.04533v1). Few studies examine how recommendation strategies affect overall traffic flow (2024). — [arXiv 2407.20679](https://arxiv.org/pdf/2407.20679)
- **Queueing instead of learned waits:** several planning papers estimate waiting with M/M/c queueing models rather than learned predictors (e.g., 2025 WEVJ siting and capacity paper). — [WEVJ 16(11):600](https://doi.org/10.3390/wevj16110600)
- **Survey of charging scheduling and fleet management** (arXiv 2112.04221). — [arXiv 2112.04221](https://arxiv.org/pdf/2112.04221)

### Inferences
- A defensible thesis contribution is to bring the *ops-research decision layer* (DP/rollout search, neural VFA, conformal/scenario risk) to *driver-facing* recommendation, with DL in the *decision-support* models: outcome surrogate, value function, and joint-occupancy scenario generator. The evaluation uses full-information replay rather than logs.
- E-VRP with learned heuristics (attention-model and RL constructive heuristics) exists but targets fleets with known customers. It is a poor fit for a single driver's ad-hoc charging stop and largely overlaps with RL, which others cover.

### Gaps
- Charging-station *pricing* with DL-in-optimization was not specifically searched within budget, so no findings.
- I did not find a 2024–2026 Transportation Research Part C paper that embeds a learned waiting-time model inside a combinatorial recommendation optimizer. The search returned only planning and queueing papers.

---

## Q8 (synthesis). Which patterns are a realistic fit for this project (graduate student, occupancy + weather + POI, calibrated XGBoost P(free), no user logs, full-information historical replay)?

### Takeaway
Ranked by fit-to-effort. **(1)** Sequential search DP/rollout using XGBoost P(free) plus a learned *neural value function* (NeurADP/Guillet hybrid). **(2)** A *neural multi-output outcome surrogate* trained on replay counterfactuals, optimized by multi-criteria ranking or embedded via OMLT/Gurobi-ML. **(3)** *Risk-aware selection* with conformal bounds and/or a *deep generative joint-occupancy scenario model* plus CVaR. **(4)** *Receding-horizon re-planning* (MPC reading). Learned MILP acceleration (Gasse/Nair/DC3) only makes sense if a coordinated multi-request assignment MILP is added, and even then mainly as a demonstration.

### Cited Findings
- The full-information property is what makes supervised outcome surrogates and offline VFA training possible without logs. This mirrors Bertsimas–Kallus prescriptive analytics, which needs only covariate-outcome histories. **[prior knowledge; URL not re-fetched]** — [arXiv 1402.5481](https://arxiv.org/abs/1402.5481)
- Myopic versus DP search gap evidence: up to 44% (EV, Guillet et al.) — [arXiv 2012.00883](https://arxiv.org/pdf/2012.00883). Up to 66% (parking, Hickert et al.) — [arXiv 2601.00521](https://arxiv.org/html/2601.00521v2)
- Neural VFA over ILP matching: +16% served requests (NeurADP). — [AAAI 2020](https://ojs.aaai.org/index.php/AAAI/article/view/5388/5244)
- Tools exist to embed both XGBoost and NNs in MILPs: OMLT (NN + GBT, ONNX) — [PyPI](https://pypi.org/project/omlt/0.2.0); Gurobi-ML — [arXiv 2307.07457](https://arxiv.org/pdf/2307.07457); Mišić tree-ensemble MILP **[prior knowledge]** — [arXiv 1705.10883](https://arxiv.org/abs/1705.10883)
- Conformal uncertainty sets need only calibration data. — [PMLR v152](https://proceedings.mlr.press/v152/johnstone21a.html); [arXiv 2310.10003](https://arxiv.org/pdf/2310.10003v1.pdf)

### Inferences
- **Fit matrix (pattern | where DL lives | data needed | effort | fit)**:
  - Neural VFA + DP/rollout search | V_phi(post-failure state) | replay simulator only | medium | **High**. It directly extends Guillet et al. and is evaluable exactly in replay.
  - Neural outcome surrogate (multi-head: P_free@h, E[wait], success) + multi-criteria optimizer | f_theta(context, station) | replay counterfactual outcomes | low–medium | **High**. It reuses existing features, and a fair comparison to XGBoost is possible.
  - Conformal robust ranking | wraps XGBoost or NN | calibration split | low | **High** as a risk-aware variant.
  - Deep generative joint-occupancy scenarios + CVaR / chance-constrained fallback sets | conditional VAE/GAN/diffusion over the station-neighborhood grid | 2 months of 15-minute grid (limited, so overfitting risk) | medium–high | **Medium**. It is valuable because it captures cross-station correlation that XGBoost marginals miss. Two months is little training data, and historical-analog scenarios are the baseline to beat.
  - Receding-horizon re-planning (MPC view) | existing predictor re-queried | replay | low | **High** as an evaluation protocol. As a "DL" contribution it is low, since no new network is needed.
  - Coordinated batch assignment MILP + learned diving/branching or DC3 proxy | GNN over request-station bipartite graph | solver-labelled replay batches | high | **Low–Medium**. It is a demonstration unless the solve time is actually binding, and it needs assumptions about compliance and herding.
  - Differentiable MPC / DPC policy | policy network through learned dynamics | — | high | **Low**. The action is discrete and occupancy is exogenous to a single driver.
- **Suggested evaluation in replay for any pattern**: realized P(success at first stop), expected and 90th-percentile time-to-charge, detour km, fallback usage, compared against (a) nearest station, (b) myopic argmax P(free), (c) myopic multi-criteria utility. This separates "decision-layer gain" from "predictor gain".
- **Main threat to validity**: without logs, user acceptance, compliance and preference weights are assumed. Multi-criteria weights should be swept (Pareto front), not fixed, and the coordinated or herding results labelled as scenario analysis.

### Gaps
- No direct precedent was found for any of the High-fit combinations applied to driver-facing EV recommendation. Expected gains for this dataset are therefore unknown and must be measured.
- The Taiwan-specific behaviour (ICEing rates, queueing at fast chargers) that would set penalty and recovery parameters r_c(Δ) was not found in this session.
