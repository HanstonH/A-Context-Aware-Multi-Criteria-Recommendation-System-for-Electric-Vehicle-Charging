# Decision-Focused Learning / Predict-then-Optimize / Differentiable Optimization Layers — catalogue and transplant to EV charging recommendation

Scope note: Searched 2026-11-19. Sources are mostly arXiv versions of peer-reviewed papers (venue noted). A few method links (OptNet, cvxpylayers, perturbed optimizers, blackbox differentiation, LTR-DFL, SPO Trees, Liu & Grigas) are cited to their canonical arXiv pages. I know these papers but did not re-fetch them in this session. Their descriptions below are limited to well-established content. Numbers are only given where I read them in a fetched source.

Notation used for the transplant: for request r with candidate stations i = 1..N, the decision is a choice (top-1) or a slate (top-k) maximising a utility such as
U_i = w_p * p_i - w_t * travel_time_i - w_c * price_i + w_k * power_i,
where p_i = predicted P(at least one free charger at arrival). In historical replay the realised outcome y_i (free / not free at arrival, and optionally wait time) is observed for every candidate i. The "true" utility of every candidate, and so the regret of any ranking, is therefore computable. This is a full-information setting, not a bandit one.

---

## Q1. Main methods: what each requires, limitations, benchmarks

### Takeaway
DFL methods fall into four families. (1) Analytic differentiation through convex solvers: OptNet, cvxpylayers. (2) Smoothing/perturbation: Berthet perturbed optimizers / Fenchel-Young, Vlastelica blackbox (DBB), I-MLE. (3) Surrogate losses: SPO+, learning-to-rank, NCE. (4) Learned or gradient-free losses: LODL, SPO Trees. For a linear objective over a discrete choice set (exactly the EV top-1/top-k case), SPO+, perturbed Fenchel-Young and LTR losses need only a solver oracle; here that is a sort. The JAIR 2024 benchmark found that no method wins everywhere. Two-stage (prediction-focused, PF) is competitive when the model is well specified. SPO+ is the most consistently robust.

### Cited Findings
**Method-by-method**
- **SPO / SPO+ (Elmachtoub & Grigas, Management Science 68(1):9–26, 2022; arXiv 2017).** Uses the objective and constraints of the downstream problem when training the predictor. A convex surrogate (SPO+) is derived via duality and proven statistically consistent with respect to the SPO (regret) loss under mild conditions. Reported to give significant improvements "in particular, when the prediction model being trained is misspecified". Linear models trained with SPO+ tend to dominate random forests even when the ground truth is highly nonlinear. Requires a linear objective in the predicted parameters, plus an oracle that solves the problem (any solver). — [arXiv 1710.08005](https://arxiv.org/pdf/1710.08005); [Berkeley IEOR page](https://ieor.berkeley.edu/publication/smart-predict-then-optimize/)
- **SPO+ theory follow-up:** "Risk Bounds and Calibration for a Smart Predict-then-Optimize Method" (Liu & Grigas, NeurIPS 2021). — [NeurIPS 2021](https://papers.nips.cc/paper_files/paper/2021/hash/b943325cc7b7422d2871b345bf9b067f-Abstract.html)
- **SPO Trees (Elmachtoub, Liang & McNellis, ICML 2020).** Decision trees whose splits are chosen by decision regret (SPO loss) instead of MSE. This is the tree-model counterpart to SPO+ and is directly relevant to an XGBoost-based pipeline. — [arXiv 2003.00360](https://arxiv.org/abs/2003.00360)
- **Melding the data-decisions pipeline (Wilder, Dilkina & Tambe, AAAI 2019).** Trains the predictor end-to-end on decision quality. Gradients pass through a *continuous relaxation* of the discrete problem (a quadratically regularised LP, or the multilinear relaxation for submodular maximisation). — [AAAI 2019](https://ojs.aaai.org/index.php/AAAI/article/view/3982); [arXiv 1809.05504](https://arxiv.org/html/1809.05504)
  - Budget allocation: decision-focused nets got ≥37% higher objective than two-stage nets. At k=5, NN1-Decision scored 49.18 vs 32.13 for NN1-2Stage. A two-stage random forest (48.81) matched NN1-Decision. — [arXiv 1809.05504](https://arxiv.org/html/1809.05504)
  - Bipartite matching (Cora): NN2-Decision made 6.15 matches vs 3.66 for the best two-stage (RF). The authors claim ">70%"; the table ratio is about 68%. — [arXiv 1809.05504](https://arxiv.org/html/1809.05504)
  - Diverse recommendation (MovieLens, coverage of top actors): at k=20, NN1-Decision scored 52.43 vs 19.16 for NN1-2Stage (about 2.7x). — [arXiv 1809.05504](https://arxiv.org/html/1809.05504)
  - Two-stage models were "in almost all cases" more accurate (MSE / CE / AUC) yet produced worse decisions. The authors conclude that no accuracy measure is well correlated with solution quality. — [arXiv 1809.05504](https://arxiv.org/html/1809.05504)
- **Task-based end-to-end model learning (Donti, Amos & Kolter, NeurIPS 2017).** Trains probabilistic models on the task loss inside a stochastic program. Evaluated on inventory stocking, real-world PJM grid generation scheduling, and battery storage arbitrage. Outperforms both traditional MLE modelling and black-box policy optimisation. The abstract gives no headline percentage, and I did not verify one. — [arXiv 1703.04529](https://arxiv.org/abs/1703.04529); [code](https://www.github.com/locuslab/e2e-model-learning)
- **OptNet (Amos & Kolter, ICML 2017).** A QP as a network layer, differentiated through its KKT conditions. **cvxpylayers (Agrawal et al., NeurIPS 2019)** generalises this to disciplined convex programs via cone programs. Both need a *convex* (continuous) problem. Discrete choice must be relaxed. — [OptNet arXiv 1703.00443](https://arxiv.org/abs/1703.00443); [cvxpylayers arXiv 1910.12430](https://arxiv.org/abs/1910.12430); taxonomy per [Mandi et al. JAIR 2024](https://arxiv.org/html/2307.13565v4)
- **Differentiable perturbed optimizers / Perturbed Fenchel-Young loss (Berthet et al., NeurIPS 2020)** and **Differentiation of blackbox combinatorial solvers, DBB (Vlastelica et al., ICLR 2020).** Both treat the solver as a black box. They obtain gradients by random perturbation of inputs (Berthet) or by interpolating the piecewise-constant solver map (DBB). They require only a solver for a linear objective. — [Berthet arXiv 2002.08676](https://arxiv.org/abs/2002.08676); [Vlastelica arXiv 1912.02175](https://arxiv.org/abs/1912.02175); classified as "smoothing by random perturbations" in [Mandi et al. JAIR 2024](https://arxiv.org/html/2307.13565v4)
- **Smart predict-and-optimize for hard combinatorial problems (Mandi et al., AAAI 2020).** Applies SPO+ to NP-hard problems (knapsack, energy-cost-aware scheduling) using LP relaxations and warm starts. — [arXiv 1911.10092](https://arxiv.org/pdf/1911.10092)
- **DFL through the lens of learning to rank (Mandi et al., ICML 2022).** Recasts DFL as ranking feasible solutions and uses pointwise, pairwise and listwise LTR surrogate losses over a cached pool of solutions. This avoids calling the solver at every step. — [arXiv 2112.03609](https://ar5iv.labs.arxiv.org/html/2112.03609)
- **LODL (Shah, Wang, Wilder, Perrault & Tambe, NeurIPS 2022).** Learns a convex-by-construction surrogate loss locally around each training example, using only a black-box solver oracle. Beats learning without task structure in all three resource-allocation domains. Beats hand-crafted surrogates in all three according to the paper; a later summary says two of three. — [arXiv 2203.16067](https://arxiv.org/pdf/2203.16067); [NeurIPS poster](https://neurips.cc/virtual/2022/poster/54962)
- **Decision-Focused Fine-tuning, DFF (AAAI 2025).** Adds a bias-correction layer on top of a pre-trained backbone predictor and fine-tunes it for decisions. Tested on network flow, portfolio, and two real-world ride-sourcing subsidy allocation problems. Motivation: with limited real-world data, full DFL "may fail to converge or converge to a sub-optimum". — [arXiv 2501.01874](https://arxiv.org/pdf/2501.01874v2.pdf)
- **Recent extensions (2025–2026):** Recursive DFL, which feeds decision outcomes back into prediction (newsvendor and bipartite matching; ride-hailing matching is the motivating case) — [AAAI](https://ojs.aaai.org/index.php/AAAI/article/download/39866/43827), [arXiv 2511.08035](https://arxiv.org/html/2511.08035v1). Diffusion-DFL (ICLR 2026, OpenReview) — [OpenReview](https://openreview.net/pdf/55f29bb7fd5c1443b2518ac18578aed6484232ee.pdf).

**Survey and benchmark evidence**
- **Mandi et al., "Decision-Focused Learning: Foundations, State of the Art, Benchmark and Future Opportunities", JAIR 80:1623–1701 (2024).** Benchmarks 11 methods on 7 problems: 5x5 shortest path with polynomial degree of misspecification, portfolio, Warcraft shortest path, energy-cost-aware scheduling, knapsack, diverse bipartite matching, and subset selection. Taxonomy: analytical differentiation (OptNet, cvxpylayers, log-barrier), analytical smoothing, random perturbations (DBB, DPO, Perturb-and-MAP, I-MLE), surrogate losses (SPO, NCE, solution cache, LTR, learned surrogates), and gradient-free methods. — [arXiv 2307.13565v4](https://arxiv.org/html/2307.13565v4); [mlanthology](https://mlanthology.org/jair/2024/mandi2024jair-decisionfocused)
  - Shortest path: PF (two-stage MSE) is **best at degree 1–2** (well-specified), with SPO close. As degree rises PF degrades. At degree 8 every DFL method except Pairwise(diff) beats PF. — [JAIR 2024 / arXiv](https://arxiv.org/html/2307.13565v4)
  - Portfolio (quadratic constraint): PF performs strongly. SPO only slightly beats it. DBB, I-MLE, FY and QPTL are *worse* than PF. — [JAIR 2024 / arXiv](https://arxiv.org/html/2307.13565v4)
  - Warcraft (image to shortest path): PF significantly worse than every DFL method. Listwise LTR best at most sizes. — [JAIR 2024 / arXiv](https://arxiv.org/html/2307.13565v4)
  - Energy-cost-aware scheduling (ILP): FY, SPO, I-MLE, Pairwise(diff) and MAP perform best. QPTL and HSD perform poorly because the LP relaxation misses the ILP structure. Listwise and Pairwise are worse than PF. — [JAIR 2024 / arXiv](https://arxiv.org/html/2307.13565v4)
  - Overall: no single method wins everywhere. SPO is consistently robust. MAP and Pairwise(diff) are consistent. Per-epoch cost of SPO, DBB, I-MLE and FY is roughly **100x PF**. The cached LTR/MAP losses are much cheaper, and MAP is recommended for large-scale problems. — [JAIR 2024 / arXiv](https://arxiv.org/html/2307.13565v4)
- **PyEPO (Tang & Khalil, Mathematical Programming Computation, 2024).** Finds that SPO+ and PFYL often beat two-stage baselines. A tuned two-stage Auto-Sklearn stays competitive but is time-consuming. — [arXiv 2206.14234](https://arxiv.org/pdf/2206.14234); [GitHub](https://github.com/khalil-research/PyEPO)
- **Benchmarking PtO and PnO in predictive combinatorial optimisation (arXiv 2311.07633).** End-to-end beats two-stage on 7 of 8 problems, and no single design choice is best across scenarios. — [arXiv 2311.07633](https://arxiv.org/html/2311.07633v5)
- **SPO+ overfitting caveat:** SPO+ beat two-stage in its best case but overfit quickly, so early stopping mattered. — [arXiv 2111.11358](https://arxiv.org/pdf/2111.11358)
- **Unifying survey:** Sadana et al., "A survey of contextual optimization methods for decision making under uncertainty", EJOR 320(2):271–289 (2025). Frames the field as decision rules vs sequential learn-then-optimise (SLO) vs integrated learning and optimisation (ILO). — [arXiv 2306.10374](https://arxiv.org/pdf/2306.10374); [RePEc](https://econpapers.repec.org/RePEc:eee:ejores:v:320:y:2025:i:2:p:271-289)

### Inferences
- The EV recommendation decision (argmax or top-k of a utility that is *linear in p_i*, over a small candidate set) is a nearly ideal DFL target. The "solver" is a sort, so the ~100x cost of solver-in-the-loop methods becomes negligible. SPO+, perturbed Fenchel-Young (top-k via perturbed sorting) and listwise LTR are all directly applicable. OptNet and cvxpylayers are overkill unless the problem gains continuous capacity or allocation constraints, for example spreading many drivers across stations under capacity limits.
- If the objective becomes nonlinear in p_i (for example expected wait = f(p_i, queue)), linear-objective methods (SPO+, DBB) no longer apply directly. Perturbation, LODL or cvxpylayers would then be needed.

### Gaps
- No exact SPO+ improvement percentages from Elmachtoub & Grigas were retrieved (the PDF was not parsed). Donti et al.'s grid-scheduling percentage was not verified.
- Full numeric regret tables from the JAIR benchmark and PyEPO were not extracted. Only the qualitative rankings above were.

---

## Q2. Concrete applications in other fields (with gains vs two-stage)

### Takeaway
Reported DFL gains are largest in combinatorial selection or allocation with misspecified predictors, and with high-dimensional inputs such as images. Examples: budget allocation +37–53%, matching about +68%, diverse recommendation about 2.7x (Wilder 2019); Warcraft paths (Mandi 2024). Gains are small or negative on well-specified or smooth problems such as portfolio (Mandi 2024). The closest analogue to "pick the best K stations" is top-K site selection from spatiotemporal forecasts (Heuton et al.), where gains were modest (about +0.01 to +0.05 BPR).

### Cited Findings
- **Resource/budget allocation, matching, recommendation coverage (Wilder et al., AAAI 2019):** see the numbers in Q1. Decision-focused training was ≥37% better on budget allocation, about 68–70% better on matching, and about 2.7x better on diverse recommendation at k=20. — [arXiv 1809.05504](https://arxiv.org/html/1809.05504)
- **Energy and power scheduling:**
  - Grid generation scheduling and battery arbitrage (Donti et al., NeurIPS 2017): task-based training outperforms MLE and black-box policies. — [arXiv 1703.04529](https://arxiv.org/abs/1703.04529)
  - Energy-cost-aware job scheduling with day-ahead price forecasts (Mandi et al. AAAI 2020; JAIR 2024 benchmark): SPO, FY, I-MLE and MAP are best, ahead of PF. — [arXiv 1911.10092](https://arxiv.org/pdf/1911.10092); [JAIR 2024](https://arxiv.org/html/2307.13565v4)
  - Microgrid battery scheduling under load and PV uncertainty (2026 preprint). — [arXiv 2610.14782](https://arxiv.org/pdf/2610.14782)
- **Portfolio optimisation:** PF is strong. SPO gives only slight gains, and several DFL methods underperform PF (JAIR 2024). — [arXiv 2307.13565v4](https://arxiv.org/html/2307.13565v4)
- **Shortest path / routing with predicted costs:** synthetic grid (DFL helps only under misspecification) and Warcraft (DFL clearly better) in the JAIR 2024 benchmark. Route-optimisation applications cited there include the Amazon last-mile routing challenge, data-driven VRP learning of hidden preferences (Mandi et al. 2021), and wildlife-trafficking route prediction with differentiable shortest paths (Ferber et al. 2023). — [arXiv 2307.13565v4](https://arxiv.org/html/2307.13565v4)
- **Inventory / newsvendor:** Donti et al. 2017 inventory stocking — [arXiv 1703.04529](https://arxiv.org/abs/1703.04529). Recursive DFL on newsvendor — [arXiv 2511.08035](https://arxiv.org/html/2511.08035v1). Effect sizes were not retrieved.
- **Ride-hailing / mobility:**
  - DFF (AAAI 2025) on two real-world ride-sourcing subsidy allocation problems — [arXiv 2501.01874](https://arxiv.org/pdf/2501.01874v2.pdf).
  - Recursive DFL uses driver–rider matching with accept/reject feedback as its motivating case — [arXiv 2511.08035](https://arxiv.org/html/2511.08035v1).
  - A decision-focused end-to-end demand-prediction plus vehicle-to-region dispatch model on Chengdu, Xi'an and Haikou data. This is a non-peer-reviewed preprint dated Oct 2026; treat with caution. — [preprints.org 202610.0045](https://www.preprints.org/manuscript/202610.0045)
- **Top-K site selection from spatiotemporal forecasts (closest structural analogue):** Heuton et al. (Tufts; arXiv 2503.05622v3, ICML-formatted, Nov 2025). Choose the K of S sites for intervention, scored by "fraction of best possible reach" (BPR) against a hindsight oracle. Top-K selection gives zero gradients, so they use perturbed (Gaussian-smoothed) top-K plus score-function estimators. They maximise likelihood subject to a BPR lower bound (DAML). Data: MA and Cook County opioid overdoses (1,620 and 1,328 tracts) and whooping-crane sightings. Results: DAML improves BPR by up to 0.05 on cranes with modest likelihood loss. On opioid data it improves decisions with no visible likelihood decay. Direct BPR optimisation gave about +0.04 (Cook) and <+0.01 (MA). — [arXiv 2503.05622](https://arxiv.org/html/2503.05622v3)
- **Multi-objective decision-focused losses:** reported gains over two-stage and most DFL methods. — [arXiv 2406.00779](https://arxiv.org/html/2406.00779v1)
- **Fair multi-stakeholder recommendation via DFL (HEC Montréal MSc thesis, 2023):** better control of the accuracy–fairness trade-off than other end-to-end fair ranking methods. — [thesis PDF](https://biblos.hec.ca/biblio/memoires/guindon_audrey_anne_m2023.pdf)
- **Healthcare scheduling:** I found no DFL healthcare deployment with quantified gains over two-stage in this search. One 2025 paper only cites healthcare arrival-rate estimation as motivation. — [arXiv 2512.15726](https://arxiv.org/pdf/2512.15726)

### Inferences
- The Heuton et al. setup maps almost one-to-one onto EV historical replay. Their "BPR vs hindsight oracle" is exactly "fraction of best achievable utility vs the station that turned out best". Their DAML idea (keep likelihood, add a decision-quality constraint) is a template for keeping XGBoost calibration while adding a decision objective.
- The large Wilder-style gains came from settings where two-stage models were badly misspecified neural nets. A strong calibrated GBDT (like the user's XGBoost) is closer to the "RF-2Stage matches decision-focused" row, so expect modest gains.

### Gaps
- No verified effect sizes for inventory, healthcare or the 2025–2026 ride-hailing DFL papers.
- I did not check the Sadana et al. survey's applications section (5.6).

---

## Q3. Applications to EV charging, parking, mobility recommendation

### Takeaway
DFL in EV charging exists only for **operator-side scheduling and pricing**: price-based demand response (ACC 2024) and DF-RL charging control (E-Energy 2026). I found **no paper applying DFL / predict-then-optimize to driver-facing charging-station or parking recommendation**. Existing station-recommendation work uses staged forecast-then-RL pipelines. This looks like an open niche for the thesis, though the absence of evidence is based on a limited search.

### Cited Findings
- **Gu, Pan, Liu & Chen, "Learning and Optimization for Price-based Demand Response of EV Charging" (ACC 2024).** A decision-focused framework that combines demand-prediction error with downstream station operating-cost error. Reports lower operating cost than two-step, especially with few training samples. Evaluated on a simulated station with synthetic price response. — [arXiv 2404.10311](https://arxiv.org/abs/2404.10311v1)
- **Gabriele, Pavirani, Karimi Madahi & Develder (Ghent/imec), "Forecasting what Matters: Decision-Focused RL for Controlled EV Charging with Unknown Departure Times" (E-Energy '26).** A neural departure-time forecaster is trained jointly with a SAC charging agent using loss = β·MSE + (1−β)·policy-objective term. Data: real hospital-parking sessions (20 users; 350 train / 120 test). Results: up to 14% higher reward and 55% less unsupplied energy vs RL without a forecast. Versus a conventionally (MSE) trained forecaster: about 5% higher reward and 14% less unmet energy. At β=0.2, unmet demand was 6.3% vs 7.3% (MSE forecaster) and 14.7% (no forecast). Pure decision loss (β=0) performed poorly (24.9% unmet). The authors say prior DFL in EV charging only predicted prices or demand inside optimisation frameworks (Gu et al. 2024; Hao et al. 2025). — [arXiv 2606.19199](https://arxiv.org/html/2606.19199v1)
- **Staged (non-DFL) station recommendation:**
  - Online prediction-assisted safe RL (Lagrangian PPO) for EV station recommendation in coupled transport–power systems — [arXiv 2407.20679](https://arxiv.org/html/2407.20679v1).
  - Arrival-rate forecasting (MDR) under a hybrid DRL pricing plus recommendation controller (2025) — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S2352467725004321).
  - Both train the predictor separately from the decision.
- **Parking:** only predict-then-schedule work was found (parking-duration prediction used to delay charging), with no end-to-end training reported. — [CEUR BMDA 2023](https://ceur-ws.org/Vol-3379/BMDA_2023_paper_4257.pdf)

### Inferences
- The finding that a mixed loss (β around 0.2) beat both pure-MSE and pure-decision training in the E-Energy '26 paper is directly reusable. Train the P(free) model with λ·calibration loss (log-loss / Brier) plus (1−λ)·decision regret, so calibration stays usable for explanations while ranking improves.
- Proposed transplant (concrete): for each replayed request r, compute candidate features and true utilities u_ri using realised y_ri. Train a DL "decision head" g(features_i, XGBoost p_i, context, w) -> score s_ri with one of the following:
  - (a) SPO+ on the linear utility (top-1 choice: the feasible set is the simplex vertices, so the oracle is argmax);
  - (b) listwise LTR (softmax cross-entropy against the oracle ranking) or perturbed Fenchel-Young top-k;
  - (c) a DFF-style residual correction on top of frozen XGBoost.
  
  Evaluate regret vs the hindsight-best station and hit-rate of "free on arrival" against the two-stage baseline (rank by XGBoost p_i inside U).

### Gaps
- Hao et al. (2025), cited by the E-Energy paper as EV DFL, was not located.
- No DFL work on parking-spot or charging-station *recommendation to drivers* was found. A more exhaustive Scholar search would be needed to claim novelty firmly.

---

## Q4. When does end-to-end help most, and when is two-stage just as good?

### Takeaway
Theory and benchmarks agree. DFL helps under **model misspecification / limited capacity**, decision-sensitive asymmetry, and high-dimensional inputs. With a **well-specified model and enough data, estimate-then-optimize is provably as good or better** (fast rates; stochastic dominance). A strong, calibrated XGBoost on 2,837 stations x many timesteps is closer to the well-specified regime, so expect small gains. That makes a careful two-stage baseline essential.

### Cited Findings
- **Hu, Kallus & Mao, "Fast Rates for Contextual Linear Optimization" (Management Science 68(6):4236–4245, 2022).** The naive plug-in (estimate-then-optimize) achieves regret rates *significantly faster* than methods that directly optimise decision performance. This is because real instances are not arbitrarily close to dual degeneracy. — [arXiv 2011.03030](https://arxiv.org/pdf/2011.03030); [RePEc](https://econpapers.repec.org/RePEc:inm:ormnsc:v:68:y:2022:i:6:p:4236-4245)
- **Elmachtoub, Lam, Zhang & Zhao, "Estimate-Then-Optimize vs Integrated-Estimation-Optimization vs SAA: A Stochastic Dominance Perspective" (arXiv 2304.06833, v2023–2025).** When the model class is well specified and data are sufficient, ETO asymptotically *stochastically dominates* IEO over the entire regret distribution. IEO wins under misspecification. — [arXiv 2304.06833](https://arxiv.org/pdf/2304.06833)
- **Hu, Kallus, Mao & Wu (2024)** extend to *bandit feedback* (only the chosen decision's cost is observed). — [arXiv 2405.16564](https://arxiv.org/pdf/2405.16564v1)
- Benchmarks: PF best on the well-specified shortest path (degree 1–2) and strong on portfolio, while DFL wins on high-degree, image-based and combinatorial problems — [JAIR 2024](https://arxiv.org/html/2307.13565v4). SPO+ helps most "when the prediction model is misspecified" — [Elmachtoub & Grigas](https://arxiv.org/pdf/1710.08005). Tuned Auto-Sklearn two-stage is competitive — [PyEPO](https://arxiv.org/pdf/2206.14234). A two-stage RF matched DF nets on budget allocation — [Wilder 2019](https://arxiv.org/html/1809.05504).
- DFL predictions can have much worse MSE / calibration while giving better decisions — [Wilder 2019](https://arxiv.org/html/1809.05504). Pure decision loss can be unstable: β=0 was worst in [Gabriele et al. 2026](https://arxiv.org/html/2606.19199v1). With limited data, DFL may fail to converge — [DFF, AAAI 2025](https://arxiv.org/pdf/2501.01874v2.pdf). SPO+ overfits quickly without early stopping — [arXiv 2111.11358](https://arxiv.org/pdf/2111.11358).

### Inferences
- Situations in the EV setting where DFL is most likely to help:
  - **Asymmetric costs:** recommending an occupied station costs a detour plus a wait, far more than a slightly longer drive. A regret-based loss encodes this; log-loss on p_i does not.
  - **Errors near the decision boundary:** only mis-orderings among the top few candidates matter, while errors on far-away stations are irrelevant. DFL and LTR focus capacity there.
  - **Interaction with travel time and price:** the value of p_i accuracy depends on w and on travel time, which a context-blind classifier ignores.
  - **The 60-min horizon and rare-event stations,** where XGBoost is likely misspecified.
- Because the user has *full counterfactual outcomes* (not bandit feedback), the problem is supervised. Regret, ranking losses and oracle top-k are exactly computable, which avoids the harder bandit setting of Hu–Kallus–Mao–Wu. This is the key feasibility point without user logs.
- Recommended experimental protocol, based on the theory above:
  1. A strong two-stage baseline (calibrated XGBoost p_i plugged into U).
  2. DFL variants on the same features.
  3. Report regret, hit-rate and top-k BPR, *plus* calibration (ECE / Brier), across horizons and across randomly sampled preference weights w.
  4. If DFL does not help, that is itself consistent with Hu–Kallus–Mao and Elmachtoub et al., and is a publishable negative result.

### Gaps
- No empirical study was found that quantifies DFL gains as a function of predictor quality for *calibrated GBDTs* specifically.
- The INFORMS TutORials 2026 chapter "Decision-Focused Learning: When and Why Traditional Prediction Models Fail" (doi 10.1287/educ.2026.0303) was found, but access was blocked (HTTP 403), so its content is unverified — [INFORMS](https://pubsonline.informs.org/doi/references/10.1287/educ.2026.0303)

---

## Q5. Open-source libraries usable by a student

### Takeaway
**PyEPO** (PyTorch; SPO+, DBB, DPO, PFYL, I-MLE, NCE, LTR, CaVE; pip-installable; works with free OR-Tools or Pyomo) is the best starting point. **cvxpylayers** and **OptNet** cover convex layers. Since the EV decision is a sort, the simplest route is to implement SPO+, softmax-listwise or perturbed top-k losses directly in PyTorch.

### Cited Findings
- **PyEPO** (Tang & Khalil, Mathematical Programming Computation 2024, DOI 10.1007/s12532-024-00255-x).
  - Methods: SPO+, PG, DPO, PFYL, I-MLE, AI-MLE, RFWO/RFYL, DBB, NID, CaVE, NCE, CMAP, and pointwise/pairwise/listwise LTR, plus solution caching.
  - Backends: Gurobi (default), COPT, Pyomo, OR-Tools, and MPAX (JAX GPU).
  - Built-in problems: shortest path, knapsack, TSP, CVRP, Warcraft, and a real energy-scheduling dataset.
  - Install with `pip install pyepo` plus a solver extra, e.g. `pyepo[ortools]` or `pyepo[pyomo]` for license-free use. CaVE needs Gurobi.
  
  — [GitHub](https://github.com/khalil-research/PyEPO); [arXiv 2206.14234](https://arxiv.org/pdf/2206.14234)
- **PredOpt benchmark code** accompanying the JAIR 2024 survey (11 methods x 7 problems). — [arXiv 2307.13565](https://arxiv.org/html/2307.13565v4)
- **cvxpylayers** (Agrawal et al., NeurIPS 2019) and **OptNet** (Amos & Kolter, ICML 2017) for differentiable convex optimisation layers. — [arXiv 1910.12430](https://arxiv.org/abs/1910.12430); [arXiv 1703.00443](https://arxiv.org/abs/1703.00443)
- **locuslab/e2e-model-learning** (Donti et al. 2017 code). — [GitHub](https://www.github.com/locuslab/e2e-model-learning)

### Inferences
- For a top-1 choice among N candidate stations, the SPO+ loss in closed form is simple to write directly.
  - Let c be the vector of true costs and ĉ the vector of predicted costs, with cost = −U.
  - The oracle z*(c) is the one-hot vector of argmin_i c_i.
  - SPO+(ĉ, c) = max_i (c_i − 2ĉ_i) + 2ĉ·z*(c) − c·z*(c).
  - This needs about 10 lines of PyTorch and no solver.
- PyEPO is useful mainly for sanity-checking against its reference implementations or if capacity constraints are added. One example would be assigning many simultaneous replayed drivers to stations with limited free chargers, which becomes an assignment LP.
- XGBoost itself can take a custom gradient. SPO+-style or listwise gradients could be fed as a custom objective, or SPO Trees used, to make the existing tree model decision-focused without switching to DL. A DL decision head is the option that satisfies the "DL in the decision layer" goal.

### Gaps
- I did not verify whether cvxpylayers or OptNet are still actively maintained in 2026.
- I did not survey JAX- or TensorFlow-based DFL libraries beyond PyEPO's MPAX backend.
