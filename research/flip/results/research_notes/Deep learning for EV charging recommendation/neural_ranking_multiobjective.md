# Neural Ranking, Preference-Conditioned Multi-Objective Learning, and Neural Combinatorial Optimization for Multi-Criteria EV Charging Recommendation

Scope note: these notes list deep-learning (DL) architectures and training schemes for ranking or selecting among candidates under several criteria, and map each one to the project's setting: choosing among the top-K candidate stations out of 2,837 Taiwanese stations; criteria are travel time, P(free), price, power, and POI; there are no click logs, but historical replay gives realized outcome labels for every candidate. Sources marked "(verified this session)" were opened or seen in search results during this research. The other canonical citations (arXiv IDs and DOIs of well-known papers) come from the researcher's background knowledge, and their URLs were not re-opened this session. The report writer should treat those as standard references whose links should be spot-checked.

Data-requirement legend used throughout:
- **[REPLAY-OK]**: can be trained only on labels derived from historical-replay outcomes (success/fail, total time, cost per candidate).
- **[NEEDS-LOGS]**: needs user interaction data (clicks, choices, ratings) or an online environment with real users.
- **[SIM-OK]**: needs a simulator or environment (RL). Replay can act as that simulator.

---

## Q1. Listwise learning-to-rank and set-based / context-aware rankers that look at the whole candidate list

### Takeaway
Listwise LTR (ListNet, ListMLE, LambdaMART, NeuralNDCG) and set-aware re-rankers (DLCM, GSF, SetRank, PRM, allRank, which use self-attention without positional encoding) are mature and well supported by libraries (TF-Ranking, allRank, LibRerank). Because they only need a graded relevance label per candidate in each query list, they fit the project well: replay can turn realized outcomes into graded labels or utilities for the K candidates of each request. Set-aware rankers also capture cross-candidate effects, such as "all nearby stations are busy, so a farther, reliable one gains value." Choice logs are not required.

### Cited Findings
**Classical and neural listwise LTR**
- ListNet (Cao et al., ICML 2007) defines a listwise loss as cross-entropy between top-1 permutation probability distributions derived from scores and labels. — [Microsoft Research](https://www.microsoft.com/en-us/research/publication/learning-to-rank-from-pairwise-approach-to-listwise-approach/)
- ListMLE (Xia et al., ICML 2008) maximizes the Plackett–Luce likelihood of the ground-truth permutation. — [ACM DL](https://dl.acm.org/doi/10.1145/1390156.1390306)
- RankNet → LambdaRank → LambdaMART (Burges, MSR-TR-2010-82): LambdaMART combines gradient-boosted trees with "lambda" gradients that directly target NDCG. It remains a very strong baseline. — [Microsoft Research](https://www.microsoft.com/en-us/research/publication/from-ranknet-to-lambdarank-to-lambdamart-an-overview/)
- TF-Ranking (Pasumarthi et al., KDD 2019) is a TensorFlow library for neural LTR with pointwise, pairwise, and listwise losses (softmax, ApproxNDCG, and others) and multi-item scoring. — [arXiv 1812.00073](https://arxiv.org/abs/1812.00073)
- allRank / "Context-Aware Learning to Rank with Self-Attention" (Pobrotyn et al., 2020, Allegro e-commerce) scores every item in the context of the whole list using a Transformer encoder, and reports gains on MSLR-WEB30K and e-commerce search. — [arXiv 2005.10084](https://arxiv.org/abs/2005.10084)
- NeuralNDCG (Pobrotyn & Białobrzeski, 2021) is a differentiable approximation of NDCG built on NeuralSort and implemented in allRank. — [arXiv 2102.07831](https://arxiv.org/abs/2102.07831)
- A 2026 EV-adjacent example is EVNextTrade (Rahman et al., arXiv 2603.26688, Mar 2026). It frames charging-node recommendation for EV-to-EV energy trading as LTR: each decision event has a candidate set of charging nodes, graded labels come from "probabilistic relevance refinement" to handle mobility uncertainty and multiple viable nodes, and features include battery state, distance, charging speed, and temporal station popularity. LightGBM LambdaRank reported NDCG@1 = 0.9795 and outperformed XGBoost and CatBoost rankers. (verified this session) — [arXiv 2603.26688](https://arxiv.org/abs/2603.26688)

**Set-based / context-aware (re-)rankers**
- DLCM (Ai et al., SIGIR 2018) uses a GRU to encode the top-K list returned by a first-stage ranker into a "local context" and then re-ranks. — [arXiv 1804.05936](https://arxiv.org/abs/1804.05936)
- Groupwise Scoring Functions, GSF (Ai et al., ICTIR 2019), score groups of documents jointly with a DNN, so each item's score depends on the other items. — [arXiv 1811.04415](https://arxiv.org/abs/1811.04415)
- SetRank (Pang et al., SIGIR 2020) is a permutation-invariant ranking model that uses stacked multi-head self-attention blocks without positional encoding, which removes dependence on the initial order. (Secondary description verified this session.) — [arXiv 1912.05891](https://arxiv.org/abs/1912.05891); [arXiv 2504.04188 describing SetRank](https://arxiv.org/pdf/2504.04188)
- Set Transformer (Lee et al., ICML 2019) is the generic permutation-invariant/equivariant attention architecture (ISAB, PMA) that underlies set-aware rankers. — [arXiv 1810.00825](https://arxiv.org/abs/1810.00825)
- PRM, Personalized Re-ranking for Recommendation (Pei et al., Alibaba, RecSys 2019), re-ranks the initial list with a Transformer that models item-item relations, plus a pre-trained personalized user vector. It was evaluated on a public benchmark and a released Taobao e-commerce dataset, with online gains. (verified this session) — [arXiv 1904.06813](https://arxiv.org/abs/1904.06813)
- LibRerank is an open-source toolkit that implements PRM, SetRank, DLCM, GSF, and other re-rankers for side-by-side benchmarking. (verified this session) — [GitHub LibRerank](https://github.com/WangXuan2401/LibRerank)

### Inferences
- **Mapping to the project [REPLAY-OK]:** each request (origin, time, SoC, weight vector w) is a query and its K candidate stations are the documents. Replay yields outcome vectors y_k = (success, total_time, cost, ...). A graded label can be built as utility u_k = -w·normalize(time, cost, fail_penalty) and then bucketed into grades, or used directly as soft relevance in a ListNet/softmax loss. LambdaMART on the current XGBoost features (with P(free) as a feature) is the natural first model, and XGBoost already supports `rank:ndcg`/`rank:pairwise`.
- Set-aware rankers (SetRank, PRM, allRank) suit the project because availability is relative and competitive. A station's value depends on the alternatives, for example when all near stations show low P(free). Self-attention over the K candidates lets the model learn this from replay outcomes without hand-crafted features.
- Replay labels avoid the position and exposure bias problem that dominates click-based LTR. Because outcomes are counterfactually available for every candidate, no inverse-propensity correction is needed. This is a methodological advantage over e-commerce LTR, and should be stated as such in the report.
- **Caveat:** replay labels assume the driver's choice does not change availability, which is the single-agent, no-congestion-feedback assumption. Multi-driver competition (see Q4 and MASTER in Q5) breaks this.

### Gaps
- No published EV-charging paper was found that trains a listwise neural ranker on replay or simulation-generated outcome labels for availability-uncertain stations. EVNextTrade is the closest, but it ranks energy-trading nodes and models mobility uncertainty, not charger occupancy.
- POI-recommendation applications of PRM- and SetRank-style rankers were not specifically verified this session.

---

## Q2. Preference-conditioned / multi-objective networks: one network for any user weight vector, tracing a Pareto front

### Takeaway
There is a well-established family of methods that condition a single network on a preference vector w, either through a hypernetwork that outputs the weights or by feeding w as an input. These approaches include Pareto Hypernetworks, COSMOS, Controllable Pareto MTL, envelope MORL, and Alibaba's CMR re-ranker. They can sweep w at inference to trace an approximate Pareto front. For this project, w = (time, price, reliability) can be sampled (for example from a Dirichlet distribution) during training, and labels computed from replay outcomes under that w. No user logs are needed. Industrial multi-objective recommenders (MMoE, PLE, YouTube) instead learn several task heads and fuse them with tunable weights, which is a simpler alternative.

### Cited Findings
**Pareto multi-task learning and hypernetworks**
- Pareto MTL (Lin et al., NeurIPS 2019) decomposes multi-task learning into constrained subproblems along preference vectors, producing a set of distinct Pareto-optimal models, one per preference. — [arXiv 1912.12854](https://arxiv.org/abs/1912.12854)
- Pareto HyperNetworks, PHN (Navon et al., ICLR 2021), learn the whole Pareto front with one hypernetwork. It takes a preference vector and returns a model whose loss vector lies on the desired ray, so trade-offs can be chosen at inference time. (verified this session) — [OpenReview](https://openreview.net/pdf?id=NjF772F4ZZR)
- Controllable Pareto MTL (Lin et al., 2020, arXiv 2010.06313) uses a hypernetwork to generate all parameters of the main multi-task network conditioned on a preference, giving real-time trade-off control. (verified this session) — [arXiv 2010.06313](https://arxiv.org/abs/2010.06313)
- COSMOS, "Scalable Pareto Front Approximation for Deep Multi-Objective Learning" (Ruchte & Grabocka, ICDM 2021), is a conditioned one-shot method. It feeds the preference vector as an extra input (no hypernetwork) and adds a cosine-similarity penalty, which makes it cheaper than PHN. — [arXiv 2103.13392](https://arxiv.org/abs/2103.13392)
- Pareto Set Learning for MORL (arXiv 2501.06773, 2025) uses a hypernetwork that maps a preference ω to policy-network parameters. (verified this session) — [arXiv 2501.06773](https://arxiv.org/html/2501.06773v1)

**Preference-conditioned RL**
- Abels et al. (ICML 2019), "Dynamic Weights in Multi-Objective Deep RL," condition a Q-network on the weight vector and use "diverse experience replay" so one network handles changing weights. — [arXiv 1809.07803](https://arxiv.org/abs/1809.07803)
- Envelope MORL (Yang, Sun & Narasimhan, NeurIPS 2019) learns a single preference-conditioned Q-network over the whole preference space with an envelope Bellman update. It can then adapt to unknown preferences from few samples. — [arXiv 1908.08342](https://arxiv.org/abs/1908.08342)

**Multi-objective recommendation (industry)**
- CMR, "Controllable Multi-Objective Re-ranking with Policy Hypernetworks" (Chen et al., Alibaba / Renmin Univ., KDD 2023, pp. 3855–3864), uses a hypernetwork to generate re-ranker parameters from preference weights, so the objective trade-off can change at serving time without retraining. It uses an Actor-Evaluator re-ranker, with Taobao data and online A/B tests. (verified this session) — [arXiv 2306.05118](https://arxiv.org/abs/2306.05118); [DBLP](https://dblp1.uni-trier.de/rec/conf/kdd/ChenWWLZZLZ023.html)
- PreferRec (Zhou et al., arXiv 2603.22073, Mar 2026) learns intent-level Pareto preference representations from re-ranking populations and transfers them across users with similar trade-off structures. It criticizes static or handcrafted objective weights in multi-objective re-ranking. (Abstract verified; datasets and results not checked.) — [arXiv 2603.22073](https://arxiv.org/abs/2603.22073)
- Deep Pareto Reinforcement Learning for Multi-Objective Recommender Systems (DeepPRL) uses a hypernetwork to generate solutions from diverse trade-off preferences to improve the Pareto front. (Snippet only; venue not verified.) — [ResearchGate](https://www.researchgate.net/publication/382065130_Deep_Pareto_Reinforcement_Learning_for_Multi-Objective_Recommender_System)
- MMoE (Ma et al., Google, KDD 2018) uses multi-gate mixture-of-experts for multi-task learning with shared experts and per-task gates. — [ACM DL](https://dl.acm.org/doi/10.1145/3219819.3220007)
- PLE, Progressive Layered Extraction (Tang et al., Tencent, RecSys 2020 best paper), separates shared and task-specific experts to reduce negative transfer and the "seesaw" effect. — [ACM DL](https://dl.acm.org/doi/10.1145/3383313.3412236)
- YouTube "Recommending What Video to Watch Next" (Zhao et al., RecSys 2019) uses an MMoE ranker for engagement and satisfaction objectives combined by a weighted fusion with manually tuned weights, plus a shallow tower for position bias. — [ACM DL](https://dl.acm.org/doi/10.1145/3298689.3346997)

### Inferences
- **Recommended design [REPLAY-OK]:** build a preference-conditioned set ranker f(candidates, context, w) → scores. In each training step, sample w ~ Dirichlet(α) and compute each candidate's replay utility under w, U_k(w) = -(w_t·T̃_k + w_p·C̃_k + w_r·FailPenalty_k). Then apply a listwise loss (softmax CE against U_k/τ, or NeuralNDCG). Conditioning can be FiLM / input concatenation (COSMOS-style, cheap) or a hypernetwork (PHN/CMR-style). At serving time the user's slider sets w. Sweeping w for a fixed request gives the Pareto set of recommended stations, which can be shown as a "time vs. price vs. reliability" frontier.
- If utilities are linear in known outcomes, a preference-conditioned network adds value over "predict each criterion, then compute w·criteria" only when (a) outcomes interact non-linearly (for example, failure means rerouting, so total time explodes), or (b) set effects matter. A strong, honest baseline is MMoE/PLE multi-head prediction of (P(success), E[time], E[cost]) followed by explicit weighted scalarization, the YouTube approach. The thesis should compare against it.
- Linear scalarization only reaches the convex part of the Pareto front. Chebyshev scalarization (as used in Pareto MTL and MOEA/D-style decomposition) should be used if non-convex trade-offs matter.
- Learning each user's w from their choices (as in PreferRec) is [NEEDS-LOGS]. Without logs, w must be elicited explicitly (sliders, AHP-style pairwise questions) or defaulted per persona.

### Gaps
- No found paper applies a preference-conditioned hypernetwork or COSMOS-style ranker to EV charging station choice. This appears to be an open niche.
- The specific "Kuaishou multi-objective ranking" papers were not searched individually this session.

---

## Q3. Deep learning combined with MCDM (neural AHP/TOPSIS, learned criteria weights, deep preference learning)

### Takeaway
The "deep MCDM" literature is mostly shallow hybrids. An ANN predicts alternative performance scores or criteria weights, and classical AHP/TOPSIS then ranks. Work appears mainly in engineering and energy journals rather than top ML venues. Multi-criteria recommender systems that use deep nets (for example, deep multi-criteria collaborative filtering) need multi-criteria user ratings [NEEDS-LOGS]. For this project, MCDM is most defensible as the explicit scoring and explanation layer on top of DL-predicted criteria, with TOPSIS or weighted sum as a non-learned baseline.

### Cited Findings
- An ESANN 2018 review of neural networks combined with MCDM reports that, combined with TOPSIS, ANNs most often predict a performance score, and that AHP is used either to decompose the problem or to set criteria weights. (verified this session) — [ESANN 2018](https://www.esann.org/sites/default/files/proceedings/legacy/es2018-118.pdf)
- A 2024 thermal-cracking study uses an MLP surrogate for input-output relationships, MOPSO for the Pareto front, CRITIC for objective weights, and five MCDM methods including TOPSIS to pick a solution. This is the "DL surrogate → Pareto front → MCDM selection" pattern. (verified this session) — [arXiv 2412.11035](https://arxiv.org/abs/2412.11035)
- A 2025 energy paper on ML model selection notes that AHP pairwise comparisons cause scaling problems and that TOPSIS suffers rank reversal when criteria weights change, which motivates learned or data-driven weights. (Snippet verified this session.) — [AIMS Energy 2025](https://www.aimspress.com/aimspress-data/aimse/2025/6/PDF/energy-13-06-057.pdf)
- Nassar, Jafar & Rahhal (Knowledge-Based Systems, 2020) propose a deep multi-criteria collaborative filtering model. It predicts per-criterion ratings with a DNN and then aggregates them into an overall rating with a second DNN, using multi-criteria rating data (for example, TripAdvisor hotels). — [DOI 10.1016/j.knosys.2019.06.019](https://doi.org/10.1016/j.knosys.2019.06.019)
- An older fuzzy and probabilistic-linguistic MCDM approach to EV charging location choice in Istanbul (J. Intelligent & Fuzzy Systems) handles uncertainty with linguistic term sets. It is not learning-based. (Search result only.) — [IOS Press](https://content.iospress.com/articles/journal-of-intelligent-and-fuzzy-systems/ifs189105)
- Predict-then-optimize / decision-focused learning: SPO+ (Elmachtoub & Grigas, Management Science 2022) trains predictors with a loss measuring the regret of the downstream decision instead of prediction error. — [arXiv 1710.08005](https://arxiv.org/abs/1710.08005); survey: Mandi et al., JAIR 2024 — [arXiv 2307.13565](https://arxiv.org/abs/2307.13565)

### Inferences
- **Practical decomposition for the thesis:** (1) DL/XGBoost predicts criteria, namely P(free) (already done), ETA, and expected cost. (2) An MCDM aggregator (weighted sum / TOPSIS with user w) ranks. (3) Optionally, a learned ranker (Q1/Q2) is trained end-to-end on replay regret. Comparing (2) with (3) shows directly whether "DL in the decision layer" helps beyond "DL in the prediction layer."
- Decision-focused learning [REPLAY-OK] fits naturally. Replay gives realized outcomes for all candidates, so the regret of the chosen station against the replay-best station is computable and can be used as the training loss for the P(free) predictor or the ranker.
- Learning criteria weights from data ("deep preference learning") requires observed choices [NEEDS-LOGS]. Without logs, weights must be user-supplied, which fits the user-weight design.

### Gaps
- No rigorous peer-reviewed "neural TOPSIS" in a top ML venue was found. Much of the neural-AHP/TOPSIS literature is in lower-tier venues and should be cited cautiously.
- Choquet-integral / neural utility-model preference learning (e.g., from the preference-learning community) was not searched this session.

---

## Q4. Neural combinatorial optimization (NCO): attention model, POMO, pointer networks, EV routing with charging. Relevance to multi-stop and multi-driver assignment

### Takeaway
NCO (Ptr-Net → Nazari et al. → Kool et al.'s Attention Model → POMO → preference-conditioned PMOCO) learns construction policies for routing problems. Recent work extends it to EV routing with charging or battery-swap decisions (for example GREAT 2024 and dual-attention decoders in Applied Energy). For single-driver top-K station choice, NCO is overkill: the decision is a one-shot selection among K at most about 20 items, which a ranker solves exactly. NCO becomes relevant only for (a) multi-stop long trips (sequence of charging stops) or (b) fleet or multi-driver assignment where drivers compete for chargers. Those are extensions, and they are trainable with RL in a replay-based simulator [SIM-OK].

### Cited Findings
- Pointer Networks (Vinyals et al., NeurIPS 2015) use attention as a pointer to output permutations of the input, applied to TSP and convex hull. — [arXiv 1506.03134](https://arxiv.org/abs/1506.03134)
- Nazari et al. (NeurIPS 2018) apply RL with an attention-based decoder to VRP with dynamic demands. — [arXiv 1802.04240](https://arxiv.org/abs/1802.04240)
- Attention Model (Kool, van Hoof & Welling, ICLR 2019) is a Transformer encoder with an autoregressive pointer decoder trained with REINFORCE and a greedy rollout baseline for TSP, CVRP, OP, and PCTSP. — [arXiv 1803.08475](https://arxiv.org/abs/1803.08475)
- POMO (Kwon et al., NeurIPS 2020) exploits multiple optimal starting points and symmetric rollouts as a shared baseline, improving AM results on TSP, CVRP, and knapsack. — [arXiv 2010.16011](https://arxiv.org/abs/2010.16011)
- PMOCO (Lin, Yang & Zhang, ICLR 2022) uses a single preference-conditioned model, built as a learning-based extension of MOEA/D, that generates approximate Pareto solutions for any trade-off on multi-objective TSP, VRP, and knapsack. Follow-ups include NHDE (arXiv 2310.15195) and GAPL (arXiv 2405.08604). (verified this session) — [arXiv 2203.15386](https://arxiv.org/abs/2203.15386); [ICLR 2022 poster](https://iclr.cc/virtual/2022/poster/7076)
- GREAT (2024) is a graph edge attention network trained with RL for the EV routing problem with asymmetric costs. It works in edge space and jointly decides routing and charging, benchmarked against ALNS. (verified this session) — [arXiv 2408.16717](https://arxiv.org/abs/2408.16717)
- Token-specific deep RL for energy-efficient capacitated EV routing (Applied Energy, 2025) uses a dual-attention decoder, one for routing and one for charging/battery-swap choices, and encodes customers and charging stations separately. (verified this session) — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S030626192501044X)
- Energy-optimal EV routing with DRL and a Transformer (Applied Energy, 2023) builds on Kool et al.'s attention model for encoder and decoder. (verified this session) — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0306261923010759)
- Explainable, context-aware GNN for dynamic EV route optimization to an optimal charging station (Expert Systems with Applications, 2025) uses graph attention with live traffic and station-load data, plus SHAP and LIME explanations. (verified this session) — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0957417425009534)
- A 2025 guided review of learning-for-routing developments is available. — [arXiv 2507.00218](https://arxiv.org/abs/2507.00218)

### Inferences
- **Single request, top-K selection:** use rankers (Q1/Q2), not NCO. Enumerating K candidates with a learned scorer is exact, and NCO's autoregressive decoding brings no benefit.
- **Multi-stop trips:** an AM/POMO-style decoder could choose a sequence of charging stops, with a state of (SoC, position, time) and an action of the next station or the destination. Replay can score each stop's realized wait. Classical labeled shortest path or dynamic programming over a sparse charging graph is probably competitive at Taiwan's scale.
- **Multi-driver assignment:** this is where learned coordination has the strongest published EV evidence (MASTER, CoordiQ in Q5). A matching or assignment layer, for example attention-based or a Hungarian assignment over predicted per-driver utilities, is the natural extension if the thesis models competition.
- PMOCO is the conceptual bridge between Q2 and Q4: preference-conditioned decoders give a Pareto set of routes for any w.

### Gaps
- Whether NCO beats exact or heuristic search for EV charging-stop planning on real road networks at country scale was not established by sources found here.

---

## Q5. Spatio-temporal POI recommendation DL models and EV-charging-specific neural recommenders (2019–2026)

### Takeaway
Next-POI models (Flashback, STAN, GETNext) are sequential models trained on users' check-in histories [NEEDS-LOGS], so they do not transfer directly. Their useful ideas are spatio-temporal interval-aware attention and global transition graphs. EV-specific neural recommenders split into (a) RL / multi-agent RL trained in simulators built from real charging data (MASTER at WWW 2021, RLCharge in TKDE 2022, CoordiQ, graph-RL in coupled power-transport networks), which is [SIM-OK] and closest to the replay approach, and (b) GNN collaborative-filtering recommenders that need user–station interaction data, which one 2026 paper generates with a driver simulator.

### Cited Findings
**POI / location recommendation**
- GETNext (Yang, Liu & Zhao, SIGIR 2022) builds a global trajectory flow map (POI graph embedded with a GCN) and fuses it in a Transformer with user, spatio-temporal, and category embeddings. On NYC it reaches top-1 accuracy of 24.35% vs 22.31% for the best baseline, STAN. Removing the flow map drops it to 21.63%. (verified this session) — [arXiv 2303.04741](https://arxiv.org/abs/2303.04741)
- STAN (Luo, Liu & Liu, WWW 2021) uses spatio-temporal attention with explicit time and distance interval matrices between non-consecutive check-ins. — [arXiv 2102.04095](https://arxiv.org/abs/2102.04095)
- Flashback (Yang et al., IJCAI 2020) is an RNN that "flashes back" to hidden states from similar spatio-temporal contexts to handle sparse traces. (URL not re-verified this session.) — [IJCAI 2020](https://www.ijcai.org/proceedings/2020/302)

**EV charging recommendation with DL / RL / GNN**
- MASTER (Zhang, Liu, Wang, Xu, Xin, Dou & Xiong; Baidu / USTC / Rutgers; WWW 2021, DOI 10.1145/3442381.3449934) treats each charging station as an agent. It frames recommendation as multi-objective multi-agent RL with a centralized attentive critic, a delayed-access strategy that accounts for future charging competition, and multi-critics with dynamic gradient re-weighting to balance objectives. It was evaluated on two real-world datasets against nine baselines. (Abstract verified this session; the objectives are not named on the abstract page.) — [arXiv 2102.07359](https://arxiv.org/abs/2102.07359)
- RLCharge, the TKDE 2022 extension of MASTER ("Imitative multi-agent spatiotemporal RL for EV charging station recommendation"), is cited in search results. Full text not checked. — [cited via search, arXiv 2102.07359 lineage](https://arxiv.org/pdf/2102.07359)
- CoordiQ (2021) is coordinated Q-learning for EV charging recommendation that compares graph-convolution (GraphSAGE-like), CNN, and classical DQN variants. (verified this session) — [arXiv 2102.00847](https://arxiv.org/abs/2102.00847)
- Real-time fast-charging station recommendation in coupled power-transportation networks (Int. J. Electrical Power & Energy Systems, 2022) uses graph attention for system features and DQN(λ) with double-prioritized training, evaluated on a joint simulation platform. (verified this session) — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0142061522000746)
- A graph-RL charging guidance strategy for faulty electricity–transportation networks (Symmetry, 2026) uses fault topology as input to a DQN, compared with a GCN+DQN baseline. (Snippet verified.) — [DOI 10.3390/sym18040591](https://doi.org/10.3390/sym18040591)
- A generative-model-enhanced MARL for EV charging navigation was posted in 2025. (Snippet only.) — [arXiv 2502.20068](https://arxiv.org/abs/2502.20068)
- "EV charging station recommendation system based on graph neural network and context-aware refinement" (Scientific Reports, 2026) uses graph CF recommenders (NGCF, LightGCN, DGCF), refined with location proximity and charging-type preference. It uses a simulator-based driver data generation method plus clustering. (Snippet only; the full text was paywall-redirected or 403 this session.) — [Nature Sci. Rep.](https://www.nature.com/articles/s41598-026-41271-2); [ResearchGate](https://www.researchgate.net/publication/401320624_Electric_vehicle_charging_station_recommendation_system_based_on_graph_neural_network_and_context-aware_refinement)
- On the forecasting side (inputs to recommenders): AST-GIN (2023) is an attribute-augmented spatio-temporal graph Informer for station availability forecasting — [PMC](https://pmc.ncbi.nlm.nih.gov/articles/PMC9966234/); ASTGRN (Applied Energy, 2025) is an adaptive spatio-temporal graph recurrent network for station-level demand — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0306261925000509).

### Inferences
- The project's replay framework works like MASTER's simulator. MASTER is therefore the most relevant prior art, and the thesis should position against it: MASTER optimizes with RL and coordination, whereas the project uses calibrated P(free) plus supervised ranking with explicit user weights and interpretability.
- The Scientific Reports 2026 paper shows a precedent for simulating driver interactions to train GNN-CF when logs are absent. Replay-derived "virtual interactions" could likewise train LightGCN-style station embeddings, though collaborative filtering adds little without real user identities.
- GETNext's global flow-graph idea can be repurposed as a station-transition or co-occupancy graph (stations whose occupancy co-moves) to produce GNN station embeddings as ranker features. This is [REPLAY-OK] because it comes from occupancy data, not users.

### Gaps
- No EV-charging recommender using Transformer set-ranking with explicit user-preference conditioning was found.
- MASTER's exact objective definitions and numerical results were not extracted this session. The arXiv abstract page does not state them.

---

## Q6. Uncertainty-aware decision DL: deep ensembles, MC dropout, conformal prediction for risk-aware recommendation

### Takeaway
Uncertainty quantification (UQ) on P(free) can enter decisions in three ways: (1) as features (mean and variance into the ranker), (2) as risk-averse scores (use a lower confidence bound of P(free), or a CVaR of total time), or (3) as distribution-free guarantees through conformal prediction or conformal risk control, which recently entered recommender systems at RecSys 2025. Everything here is [REPLAY-OK]: calibration sets come from held-out replay windows.

### Cited Findings
- Deep Ensembles (Lakshminarayanan, Pritzel & Blundell, NeurIPS 2017) are a simple, scalable predictive-uncertainty method that often beats Bayesian approximations. — [arXiv 1612.01474](https://arxiv.org/abs/1612.01474)
- MC Dropout (Gal & Ghahramani, ICML 2016) treats dropout at test time as approximate Bayesian inference. — [arXiv 1506.02142](https://arxiv.org/abs/1506.02142)
- Conformal prediction tutorial (Angelopoulos & Bates, 2021) explains distribution-free prediction sets with finite-sample coverage. — [arXiv 2107.07511](https://arxiv.org/abs/2107.07511); conformal risk control (Angelopoulos et al., ICLR 2024) extends this to bounding the expected value of any monotone loss — [arXiv 2208.02814](https://arxiv.org/abs/2208.02814)
- "You Don't Bring Me Flowers" (RecSys 2025; IJCAI 2026 extended abstract; later in ACM TORS) is a post-hoc, model-agnostic conformal-risk-control wrapper that bounds users' exposure to unwanted items. Because CRC tends to shrink recommendation sets, the authors refill them using implicit feedback. (verified this session) — [ACM DL RecSys'25](https://dl.acm.org/doi/10.1145/3705328.3748054); [arXiv 2507.16829](https://arxiv.org/abs/2507.16829); [IJCAI 2026](https://ijcai.org/proceedings/2026/923)
- Decision-theoretic conformal prediction for risk-averse agents (arXiv 2502.02561, 2025) uses a risk-averse recommend/abstain policy on MovieLens. It reportedly cut "critical mistakes" (recommending movies rated 1–2) by 75% at α=0.05 for roughly 15% average-utility cost. (Snippet-level verification.) — [arXiv 2502.02561](https://arxiv.org/abs/2502.02561)
- "The Confidence Gate Theorem: When Should Ranked Decision Systems Abstain?" (arXiv 2603.09947, 2026) studies abstention in ranked decision systems. (Title only seen.) — [arXiv 2603.09947](https://arxiv.org/abs/2603.09947)
- CPFT (2024) adds conformal-prediction-based losses to fine-tune sequential recommenders for confidence-aware prediction sets. — [arXiv 2402.08976](https://arxiv.org/abs/2402.08976)
- Inductive Conformal Recommender System (Knowledge-Based Systems, 2022) attaches confidence values to recommendations. — [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0950705122005469)

### Inferences
- **Concrete design for the project:**
  - (a) Train 5–10 XGBoost/NN members (or quantile models) to get a P(free) mean and spread.
  - (b) The reliability criterion becomes LCB = μ − κσ, with κ tied to the user's reliability weight.
  - (c) Apply Mondrian (per-station-cluster or per-horizon) conformal calibration on replay hold-out data. It guarantees, for example, that among recommendations labeled "≥80% chance free," the realized free rate is at least 80% with 1−δ confidence.
  - (d) Use conformal risk control to choose the smallest top-k list size such that the probability that every recommended station is occupied stays below α. This is a direct analog of the CRC set-size control in the RecSys 2025 paper.
- Because the existing predictor is already calibrated (well-calibrated probability), conformal adds the finite-sample, distribution-free guarantee and explicit abstention ("no reliable station; consider waiting"), which can be evaluated in replay.
- Under distribution shift (July–August data only), exchangeability may fail. Rolling or weighted conformal (time-series variants) should be noted as a limitation.

### Gaps
- No EV-charging paper applying conformal prediction or deep ensembles to station-availability-based recommendation was found. This is likely a novel contribution niche.
- The 75% / 15% figures for arXiv 2502.02561 come from a search snippet and were not verified in the full text.

---

## Cross-cutting summary table (method → data requirement → role in the EV top-K pipeline)

| Method family | Representative work (venue, year) | Data need | Suggested use in project |
|---|---|---|---|
| GBDT listwise LTR | LambdaMART (MSR 2010); EVNextTrade (arXiv 2026) | REPLAY-OK | Baseline ranker on current XGBoost features with replay-graded labels |
| Neural listwise LTR | ListNet (ICML'07), ListMLE (ICML'08), TF-Ranking (KDD'19), NeuralNDCG (2021) | REPLAY-OK | MLP scorer with softmax/NDCG loss on replay utility |
| Set-aware re-rankers | DLCM (SIGIR'18), GSF (ICTIR'19), SetRank (SIGIR'20), PRM (RecSys'19), allRank (2020) | REPLAY-OK (user-embedding part of PRM needs logs) | Self-attention over K candidates to capture relative availability |
| Preference-conditioned nets | Pareto MTL (NeurIPS'19), PHN (ICLR'21), COSMOS (ICDM'21), CMR (KDD'23) | REPLAY-OK with sampled w | One ranker for any (time, price, reliability) w; Pareto-front visualization |
| Multi-task multi-objective | MMoE (KDD'18), PLE (RecSys'20), YouTube (RecSys'19) | REPLAY-OK (outcome heads) | Predict P(success), E[time], E[cost] jointly, then scalarize |
| Preference-conditioned RL | Abels (ICML'19), Envelope MORL (NeurIPS'19) | SIM-OK | Sequential or multi-stop decisions in a replay simulator |
| User-preference learning | PreferRec (2026), deep MC-CF (KBS 2020) | NEEDS-LOGS | Future work after deployment logs exist |
| NCO | Ptr-Net (NeurIPS'15), AM (ICLR'19), POMO (NeurIPS'20), PMOCO (ICLR'22), GREAT (2024) | SIM-OK | Only for multi-stop trips or fleet assignment |
| EV MARL recommenders | MASTER (WWW'21), RLCharge (TKDE'22), CoordiQ (2021) | SIM-OK (real data → simulator) | Main prior art; multi-driver competition |
| GNN-CF EV recommender | Sci. Rep. 2026 | NEEDS-LOGS (or simulated drivers) | Contrast: project avoids fake user logs |
| UQ and conformal | Deep Ensembles (NeurIPS'17), MC Dropout (ICML'16), CRC (ICLR'24), RecSys'25 CRC recsys | REPLAY-OK | LCB-based reliability, guaranteed-coverage labels, abstention |
| Decision-focused learning | SPO+ (Mgmt Sci 2022), DFL survey (JAIR 2024) | REPLAY-OK | Train predictor or ranker on replay regret rather than log-loss |

(Table entries summarize the cited findings above; see each section for sources.)
