# Deep RL and Contextual Bandits for Sequential Dispatch/Recommendation: Analogues and EV Charging

Scope note: Primary full texts read were MASTER (Zhang et al., WWW 2021, arXiv 2102.07359) and the Qin, Zhu & Ye survey "Reinforcement Learning for Ridesharing: An Extended Survey" (Transportation Research Part C 144, 2022, arXiv 2105.01099). Both PDFs were text-extracted and read directly. Other items come from abstracts, publisher pages or search snippets and are marked as such. About 25 tool calls were used, so some classic papers (Li et al. KDD 2018 bike repositioning, Tang et al. KDD 2019 numbers, Meituan internals) are only partly verified; see the Gaps sections.

---

## Q1. Ride-hailing dispatch, repositioning, bike rebalancing, parking, food delivery, e-fleet charging: formulation, algorithm, environment, gains

### Takeaway
The production-proven pattern from DiDi and Lyft is not end-to-end deep RL. It has two parts: (1) learn a spatiotemporal state-value function V(location, time, context) offline from historical trajectories with TD learning; (2) at decision time, plug V into a myopic optimizer (bipartite matching or argmax) as "immediate reward + discounted V(next state)". Deep MARL (cDQN/cA2C, mean-field, MASTER) is mostly evaluated in simulators built from historical logs. Production systems use offline-trained values plus planning because no simulator has been trusted enough to deploy from.

### Cited Findings

**Ride-hailing order dispatch (DiDi)**
- Xu et al. (KDD 2018), "Large-Scale Order Dispatch in On-Demand Ride-Hailing Platforms: A Learning and Planning Approach" (DiDi). It learns a **tabular driver state-value function with TD(0)** offline over (location, time) states. Action: assign the driver to a specific order or leave the driver idle. Reward: trip price. Online, it generates the assignment with the **Hungarian method**, with learned values as edge weights. It was deployed in production and evaluated in an agent-level multi-agent simulation. — [Qin, Zhu & Ye survey, Table 2](https://arxiv.org/abs/2105.01099); [ACM DL](https://dl.acm.org/doi/pdf/10.1145/3219819.3219824)
- A secondary slide summary reports that Xu et al. 2018 raised global GMV by roughly **0.5%–5% across Chinese cities** over existing algorithms. The A/B tests split by **time slices rather than by users**, because dispatch interventions interfere across users. This is not verified against the original PDF. — [SlideShare summary of KDD 2018 paper](https://www.slideshare.net/slideshow/kdd2018-didi-largescale-order-dispatch-in-ondemand-ridehailing-platforms-a-learning-and-planning-approach/160184818)
- Tang et al. (KDD 2019, CVNet) and Qin et al. (INFORMS J. Applied Analytics / Interfaces 2020, "Ride-Hailing Order Dispatching at DiDi via Reinforcement Learning") use the same driver-agent formulation: state is location, time and supply-demand features; reward is trip price. They learn a **deep state-value network offline (CVNet, "deep TD-like")** with hierarchical sparse coarse coding, cerebellar embeddings and Lipschitz regularization, then apply the Hungarian method online. Deployed in production. — [survey Table 2](https://arxiv.org/abs/2105.01099); [ACM DL Tang 2019](https://dl.acm.org/doi/pdf/10.1145/3292500.3330724); [Qin 2020 Interfaces](https://dl.acm.org/doi/abs/10.1287/inte.2020.1047)
- Tang et al. 2019 report offline simulations on real dispatch data and large-scale online A/B tests on DiDi. The snippets did not give numeric gains. — [ACM DL](https://dl.acm.org/doi/pdf/10.1145/3292500.3330724)
- The survey explains why this works. Crowdsourcing all drivers' trajectories into **one shared single-agent value function** is valid when the system reward is the sum of driver rewards: the system value decomposes into driver values, and the only approximation is sharing one function. This setup "easily handle[s] a dynamic set of agents (and hence, a changing action space)". Coordination (one-to-one constraints) is restored by the bipartite-matching layer, giving a "collective-greedy policy". — [Qin, Zhu & Ye 2022](https://arxiv.org/abs/2105.01099)
- MARL variants on the same problem: Li et al. (WWW 2019) use **mean-field MARL** (actor-critic), where the neighbors' average action approximates the joint action. Zhou et al. (CIKM 2019) use independent Q-learning with a centralized KL-divergence regularizer on the supply-demand distribution. Jin et al. (2019) treat hex cells as worker agents and regions as managers in hierarchical MARL. All use centralized training with decentralized execution (CTDE) and are evaluated in simulation. — [survey §4.2](https://arxiv.org/abs/2105.01099); [Li et al. mean field arXiv](https://arxiv.org/pdf/1901.11454); [Zhou et al. arXiv](https://arxiv.org/pdf/1910.02591)
- A DiDi follow-up, "Reinforcement Learning in the Wild: Scalable RL Dispatching" (KDD 2022), was tested offline with real data and then A/B-deployed in several cities. A search snippet says it reports **over 1.3% completion-rate improvement** (unverified against the full text). — [arXiv 2202.05118](https://arxiv.org/pdf/2202.05118)
- Simulator fidelity check used in this literature: a 2021 pattern-transfer paper reports that its DiDi-data simulator matched the official simulator **within 5% on answer rate and GMV** (search snippet). — [arXiv 2105.13218](https://arxiv.org/pdf/2105.13218)

**Lyft**
- Azagirre et al., "A Better Match for Drivers and Riders: Reinforcement Learning at Lyft" (INFORMS J. Applied Analytics, 2024; arXiv 2023). This is **online RL** that estimates drivers' future earnings in real time and feeds those estimates into matching. It was evaluated with **multi-week switchback experiments** in most Lyft markets. Reported results are millions of extra riders served per year and **>$30M/yr incremental revenue**, with global rollout in 2021. The authors call it the first documented ridesharing matcher that learns and improves in real time. — [arXiv 2310.13810](https://arxiv.org/pdf/2310.13810); [INFORMS](https://pubsonline.informs.org/doi/fpi/10.1287/inte.2023.0083)

**Vehicle repositioning / fleet management**
- Lin, Zhao, Xu & Zhou (KDD 2018), "Efficient Large-Scale Fleet Management via Multi-Agent Deep RL" (MSU + DiDi). They propose **contextual DQN (cDQN)** and **contextual multi-agent actor-critic (cA2C)**. Each vehicle is an agent and parameters are shared across agents. The simulator is **calibrated on DiDi historical data**, and the simulated GMV tracks the real platform after calibration. The method outperforms MARL baselines while needing far fewer repositions. The simulator code is public (github.com/illidanlab/Simulator). — [arXiv 1802.06444](https://arxiv.org/pdf/1802.06444); [Acolyer summary](https://blog.acolyer.org/2019/03/04/efficient-large-scale-fleet-management-via-multi-agent-deep-reinforcement-learning/)
- Jiao et al. (TR-C 2021), "Real-world ride-hailing vehicle repositioning using deep RL" (DiDi). The survey groups it with Qin et al. 2020 as deployed work that adopted **offline RL to learn state values plus online planning**. — [survey §5.4](https://arxiv.org/abs/2105.01099); [PapersWithCode](https://www.paperswithcode.com/paper/real-world-ride-hailing-vehicle-repositioning)
- Single-driver taxi repositioning is the closest analogue to a "single EV driver over replayed occupancy" setup. Wen et al. (2017) use a DQN with greedy action. The **reward is idle time saved compared with a counterfactual simulation without repositioning**, with a penalty if no match follows a reposition. Other single-driver works use trip fare, net profit or idle cruising distance as reward, and some are trained on taxi logs alone (e.g., Monte Carlo learning on Singapore taxi data). — [survey §4.3, Table 3](https://arxiv.org/abs/2105.01099)

**Bike-sharing rebalancing**
- Li, Zheng & Yang (KDD 2018), "Dynamic Bike Reposition: A Spatio-Temporal Reinforcement Learning Approach", pp. 1724–1733. Only the bibliographic record was verified (via a citing IJCAI 2021 paper); the method and results were not retrieved. — [IJCAI 2021 citing paper](https://ijcai.org/proceedings/2021/569)
- A newer RL rebalancing paper (arXiv 2402.03589, 2024) exists for bike-sharing. — [arXiv 2402.03589](https://arxiv.org/html/2402.03589v1)

**Food delivery (Meituan)**
- "Data-Driven Optimization for Meal Delivery: An RL Approach for Order-Courier Assignment and Routing at Meituan" (Transportation Science, 2025; INFORMS TSL Data-Driven Research Challenge). It combines **n-step SARSA with value-function approximation** and a **multi-armed-bandit hyper-heuristic** over seven low-level heuristics. It reports **12% cost reduction** via strategic order postponement, in a simulation built on Meituan operational data rather than a live deployment. — [Optimization Online](https://optimization-online.org/2025/10/data-driven-optimization-for-meal-delivery-a-reinforcement-learning-approach-for-order-courier-assignment-and-routing-at-meituan/); [Transportation Science](https://pubsonline.informs.org/doi/10.1287/trsc.2025.0129)
- Meituan rider-side order recommendation with online deep RL (IEEE T-ITS 2023) ranks orders shown to riders and reports offline and online experiments on the platform. Tsinghua/Meituan (Tsinghua Sci. & Tech. 2024) fuse RL with a seq2seq order-priority generator and a greedy dispatcher. — [search result listing](https://bohrium.dp.tech/paper/arxiv/645bfa9fd68f896efafcdd83); [SciOpen](https://www.sciopen.com/article/10.26599/TST.2023.9010069)
- A related matching-style example: courier dispatch for pick-up services learns a decentralized value function with **PPO and a shaped cooperative reward** (Chen et al. 2019). — [survey §4.2](https://arxiv.org/abs/2105.01099)

**Parking guidance**
- RL for parking is thin and mostly patents and preprints. A GM patent (US 12,293,663 B2, 2025) runs RL over a **belief matrix of per-spot occupancy probabilities** plus user preferences to select a spot, which is structurally the same as using P(free at arrival) for chargers. A 2025 MDPI Sensors study uses **multi-agent RL with GNNs on Melbourne on-street parking data** and reports beating FIFO/SIRO allocation baselines. TIPP (arXiv 2411.17014) uses entropy-based occupancy prediction plus **dynamic programming** for garage floor choice, not deep RL. — [USPTO patent](https://patentsgazette.uspto.gov/week18/OG/html/1534-1/US12293663-20250506.html); [MDPI Sensors 25(8) 2389](https://mdpi.com/1424-8220/25/8/2389); [arXiv 2411.17014](https://www.arxiv.org/pdf/2411.17014)
- A non-RL contrast is "Beyond Prediction: On-street Parking Recommendation using Heterogeneous Graph-based List-wise Ranking" (arXiv 2305.00162). It does supervised list-wise ranking instead of predict-then-pick. — [arXiv 2305.00162](https://arxiv.deeppaper.ai/papers/2305.00162v2)

**Electric taxi / e-fleet charging scheduling with RL**
- Shi, Gao, Wang, Yu & Ioannou (IEEE T-ITS 2020), "Operating Electric Vehicle Fleet for Ride-Hailing Services With Reinforcement Learning". State: remaining battery, next available time and location, global time. Actions: matching or charging. Reward: trip price minus pick-up cost minus charging cost. It uses a CVNet-like shared value network (vehicles pool experience) and assumes system value decomposes into vehicle values. Evaluated on **synthetic data**. — [survey Table 2](https://arxiv.org/abs/2105.01099); [eScholarship PDF](https://escholarship.org/uc/item/96f7z9sc)
- Kullman, Cousineau, Goodson & Mendoza (Transportation Science 56(3), 2022), "Dynamic Ride-Hailing with Electric Vehicles". A system agent jointly decides matching, repositioning and charging per vehicle. It uses **DQN with attention over vehicle embeddings**, and decision epochs occur when a request arrives or a vehicle becomes idle. Reward: revenue minus travel cost. Data: NYC taxi data on taxi zones. — [survey Table 2](https://arxiv.org/abs/2105.01099); [IDEAS](https://ideas.repec.org/a/inm/ortrsc/v56y2022i3p775-794.html)
- Al-Kanj et al. (2020) use ADP with value-function approximation on post-decision states (hierarchical aggregation) for joint matching, repositioning and EV charging, simulated on New Jersey trip data. Turan, Pedarsani & Alizadeh (TR-C 121, 2020) use **PPO** in a simulator for joint OD pricing plus reposition/charging of an electric autonomous fleet; the state includes zonal electricity prices and vehicle energy levels. — [survey §4.1–4.2](https://arxiv.org/abs/2105.01099)

### Inferences
- The DiDi "learn V offline with TD from logs, then plan myopically with V" recipe maps directly onto the single-driver EV setting. One could learn V(station, time, SoC, context) from replayed episodes and act by argmax over candidate stations of [−travel cost − expected wait + γ·V]. That is far simpler than actor-critic MARL and is the one approach shown to survive production.
- Single-driver taxi repositioning (Wen et al. 2017, counterfactual-baseline reward) is the closest structural analogue to "go to A, if full wait or redirect to B": one agent, exogenous environment, reward measured against a do-nothing counterfactual.
- Parking work suggests a "P(free) belief + preferences → choose" architecture, which matches the user's calibrated XGBoost predictor, rather than raw-state deep RL.

### Gaps
- Exact reported gains for Tang et al. KDD 2019 and Qin et al. 2020 were not retrieved; the 0.5–5% GMV figure for Xu et al. 2018 is from a secondary slide deck.
- The formulation and results of Li et al. KDD 2018 (bike repositioning) were not retrieved.
- No Uber-specific RL dispatch publication was found in the searches. Lyft is the documented US case.
- Peer-reviewed, deployed parking RL with reported field gains was not found; the evidence is patents and preprints.

---

## Q2. EV charging recommendation/routing with RL beyond MASTER: formulations, datasets, simulators, baselines

### Takeaway
MASTER's simulator is the template most EV papers follow: replay recorded per-station availability, inject simulated EV requests, and let recommended EVs consume spots. It depends on a **charging-request log** (from Baidu Maps) and an **acceptance probability**, which the user does not have. Other EV-RL work (Qian et al. TSG 2019/2020 DQN navigation; Liao et al. TR-C 2025 safe PPO; MADDPG variants; EVRPTW with DRL) mostly uses synthetic networks (Nguyen-Dupuis, IEEE bus systems) rather than real occupancy replay.

### Cited Findings

**MASTER in detail (primary source read)**
- **Agents:** each charging station is an agent. **Observation** for request q_t: station index, real-world time, current available spots (supply), number of requests nearby in the next 15 minutes (future demand, aggregated over the station's 1×1 km grid cell and its 8 neighbors), charging power, ETA from the request location, and charging price at the ETA. **Action:** each active agent outputs a scalar "bid", and the request goes to the highest bidder. — [Zhang et al., WWW 2021](https://arxiv.org/abs/2102.07359)
- **Reward:** a "lazy reward settlement" returns rewards only when the request finishes. Successful requests get −CWT and −CP; a failure (CWT above a threshold) gets much smaller penalty rewards. CWT is travel time plus queueing time. The discount is time-dependent, γ^(T_{t+j}−T_t), because transitions are asynchronous between successive requests (semi-MDP style). — [Zhang et al. 2021](https://arxiv.org/abs/2102.07359)
- **Action-space reduction:** only the **top-k nearest stations** are active per request, and a permutation-invariant **attention critic** handles the changing set. RL methods were trained on the **top-50 nearest stations**. In the k-sensitivity test, k=20 vs. all stations gave (MCWT, MCP) of (9.56 min, 1.603) vs. (11.73, 1.437). Relaxing k trades wait time for price, but both settings stay acceptable. — [Zhang et al. 2021](https://arxiv.org/abs/2102.07359)
- **Hindsight information in training only:** a "delayed access strategy" lets the centralized critic see the true future available-spot counts every d=30 min after T_t, with the effect of q_t erased. Execution stays decentralized and uses no future information. — [Zhang et al. 2021](https://arxiv.org/abs/2102.07359)
- **Multi-objective handling:** multiple critics (CWT, CP) with dynamic gradient re-weighting. — [Zhang et al. 2021](https://arxiv.org/abs/2102.07359)
- **Data:** Beijing has 596 stations, 38.6M supply records and 152,889 requests. Shanghai has 367 stations, 23.8M supply records and 87,142 requests. Both span May 18 – Jul 1, 2019. Real-time availability, prices and power were crawled from a public charging app with sensor-based occupancy. Requests came via Baidu Maps API. **Split:** first 28 days train, 3 days validation, 14 days test (chronological). — [Zhang et al. 2021](https://arxiv.org/abs/2102.07359)
- **Simulator (Appendix A):** it loads historical supply, price, power and requests by minute and steps once per minute.
  - Departures free spots. An arriving EV charges if a spot is free; otherwise it queues and **fails if CWT > 45 min** (failure penalties −60 and −2.8).
  - Charge duration is **Gaussian conditioned on station power**.
  - Available spots **can go negative**, representing queue length.
  - An MLP predicts future demand in evaluation.
  - ETA comes from the Baidu API.
  - The EV drives to the recommended station **according to a "real recommendation acceptance probability"**; otherwise it goes to its ground-truth station.

  Code is released. — [Zhang et al. 2021, Appendix A](https://arxiv.org/abs/2102.07359)
- **Baselines (9):** Real (ground truth), Random, Greedy-N (nearest), Greedy-P-5 / Greedy-P-10 (cheapest among the 5/10 nearest), CDQN (centralized DQN), CPPO (centralized PPO), IDDPG, MADDPG (shared actor/critic), plus variants. — [Zhang et al. 2021](https://arxiv.org/abs/2102.07359)
- **Results:**
  - Versus ground-truth driver behavior, MASTER reduces (MCWT, MCP, CFR) by (51.4%, 13.6%, 96.5%) in Beijing and (38.9%, 16.2%, 91.0%) in Shanghai, and saves 16,219 / 12,497 CNY/day.
  - Versus the best baselines it improves (MCWT, MCP, TSF, CFR) by (21.1%, 4.5%, 42.9%, 59.1%) and (25.3%, 3.7%, 34.8%, 80.9%).
  - Versus IDDPG/MADDPG the gains are (15.8%, 4.2%, 28.6%, 42.3%) in Beijing and (13.4%, 3.6%, 22.4%, 46.4%) in Shanghai.

  — [Zhang et al. 2021](https://arxiv.org/abs/2102.07359)

**Other EV charging RL papers**
- Qian, Shao, Wang & Shahidehpour, "Deep Reinforcement Learning for EV Charging Navigation by Coordinating Smart Grid and Intelligent Transportation System", IEEE Trans. Smart Grid 11(2):1714–1723 (online 2019; DOI 10.1109/TSG.2019.2942593). It minimizes total travel time plus charging cost. A **deterministic shortest-charging-route model extracts feature states**, and navigation is an MDP with unknown transitions, solved with DQN. Randomness comes from traffic, prices and waiting times. — [peeref](https://peeref.com/works/19963778); [bohrium abstract](https://bohrium.dp.tech/paper/arxiv/5e4e79bc93d709897cafb2a2); [Frontiers 2022 describing it as DQN](https://www.frontiersin.org/articles/10.3389/fenrg.2022.944313/full)
- Liao, Li, Yu, Gu & Ma, "Online Prediction-Assisted Safe RL for EV Charging Station Recommendation in Dynamically Coupled Transportation-Power Systems" (TR-C 176, 2025; arXiv 2407.20679).
  - Formulated as a **constrained MDP** and solved with **PPO plus a Lagrangian**.
  - An **online seq2seq predictor augments the state** to handle the uncertain delay between recommendation and charging start. This is architecturally similar to feeding the user's P(free at arrival) predictions into the RL state.
  - Tested on the Nguyen-Dupuis network plus the IEEE 33-bus system, and on a large real road network plus the IEEE 69-bus system.
  - The abstract gives no quantitative gains.

  — [arXiv 2407.20679](https://arxiv.org/abs/2407.20679)
- Other EV-RL work:
  - Bachiri et al. (2024): **MADDPG** for station recommendation under real-time traffic.
  - Erüst & Taşcıkaraoğlu (IET ITS 18, 2024, pp. 2520–2531): spatio-temporal DRL navigation.
  - An ICWS 2024 paper on personalized recommendation with DRL and spatio-temporal preference analysis.
  - A generative-model-enhanced MARL navigation paper (arXiv 2502.20068, 2025).

  These were not read in full. — [search summary listing](https://www.researchgate.net/publication/383070558_Dynamic_Selection_of_Electric_Vehicle_Charging_Stations_Using_Deep_Reinforcement_Learning); [arXiv 2502.20068](https://arxiv.org/pdf/2502.20068)
- **EV routing with charging stops via DRL:** Lin, Ghaddar & Nathwani, "Deep Reinforcement Learning for the Electric Vehicle Routing Problem with Time Windows", IEEE T-ITS (2021). In the RL-for-VRP framing, the EV **state adds battery level**, and the system state includes charging-station locations and number of available vehicles. The **action is the next stop (customer or charging station)**, and routes are built autoregressively (attention/pointer-style policies after Nazari 2018 and Kool 2018). — [survey §4.6 and references](https://arxiv.org/abs/2105.01099)
- **Surveys:** Singh et al. (IET Energy Systems Integration, 2026) survey EV charging-station recommender systems, grouping them into optimization, DL, **MARL**, federated learning and blockchain. "Reinforcement Learning for EV Charging Management: Theory and Applications" (Energies 18(19):5225, 2025) is a further survey. Neither was read in full. — [IET 2026](https://ietresearch.onlinelibrary.wiley.com/doi/10.1049/esi2.70055); [MDPI Energies 2025](https://www.mdpi.com/1996-1073/18/19/5225)
- **LLM direction:** "LLM-Enabled EV Charging Stations Recommendation" (arXiv 2505.01447, 2025). — [arXiv 2505.01447](https://arxiv.org/pdf/2505.01447)
- **Driver-behavior simulation:** "Replicating the behaviour of electric vehicle drivers using an agent-based RL model" (arXiv 2507.21341, 2025) uses RL to model drivers rather than to recommend to them. It is relevant to building behavior models when choice logs are missing. — [arXiv 2507.21341](https://arxiv.org/pdf/2507.21341)

### Inferences
- The user's data closely matches MASTER's supply side: per-station availability from sensors, about 6–8 weeks, roughly 2.8k stations vs. MASTER's 367–596. What the user lacks is MASTER's demand side (request locations/times and ground-truth chosen stations). The user therefore cannot reproduce the "Real" baseline, TSF, or the acceptance-probability mechanism. Synthetic request generation (e.g., sampling origins from POI/population density and SoC from a prior) would have to replace it and should be disclosed as an assumption.
- MASTER's overlay trick (simulated EVs consume spots on top of recorded availability, allowing negative values as queues) is a practical bridge from the single-driver replay to a multi-driver simulator. It double-counts demand, though, because the recorded occupancy already contains real drivers. A user study should state this caveat.
- MASTER's chronological 28/3/14 split on about 45 days is a direct precedent for splitting Jul–Aug 2026 by date.
- MASTER's "privileged future availability for the critic only" (delayed access) maps onto replay: the critic, or a hindsight oracle, can use true future occupancy during training while the actor sees only predictor outputs. Liao et al.'s "predictor-in-state" is the published precedent for feeding a forecasting model's outputs into the RL state.

### Gaps
- Exact Qian et al. TSG results (datasets, gains vs. baselines) were not retrieved; the full text was not accessed.
- No EV charging RL paper was found that uses **only historical occupancy replay without request logs** for a single driver. This seems to be an open niche, but absence of evidence from a limited search is not conclusive.
- No Zhang/Liu group journal extension of MASTER (e.g., TKDE) was confirmed in this search.

---

## Q3. Offline / replay-based evaluation without live deployment; known pitfalls

### Takeaway
Three evaluation modes recur:
1. **Simulators calibrated on logs**, validated by matching simulated aggregate KPIs to real ones (GMV, answer rate within about 5%).
2. **Replay / off-policy estimators**, which are unbiased only under random logging and match-filtering.
3. **Online switchback or time-slice A/B tests** when deployment is possible.

Deployed systems avoided training purely in simulation. The survey states that no public ridesharing simulator has enough fidelity to deploy an agent trained only in it.

### Cited Findings
- "No publicly known ridesharing simulation environment has sufficiently high fidelity to the real world to allow an agent trained entirely in it to deploy directly to production." Deployed works (Qin et al. 2020, Jiao et al. 2021) instead used **offline RL to learn state values plus online planning**. — [Qin, Zhu & Ye 2022, §5.4](https://arxiv.org/abs/2105.01099)
- The **non-stationarity pitfall**: value functions trained offline on large historical data "are only able to capture recurring patterns resulted from day-on-day SD changes". One-off events (concerts, accidents) break them, which motivates real-time on-policy value updates. — [survey §5.6](https://arxiv.org/abs/2105.01099)
- The **human-behavior pitfall**: behavior such as cancellations, elasticities and sign-in/sign-off is stochastic and hard to model with limited data, "which introduces errors to optimization and simulation". Pricing simulators rely on "strong assumptions" about elasticities, and learning behavior from data via GAIL or inverse RL is suggested. — [survey §5.4–5.5](https://arxiv.org/abs/2105.01099)
- DiDi's simulators initialize driver states and orders from historical records, then let the policy drive assignments. — [Li 2019 RL Applications overview, arXiv 1908.06973](https://arxiv.org/pdf/1908.06973)
- Lin et al. (KDD 2018) calibrated their fleet simulator so simulated GMV tracks real data. — [Acolyer](https://blog.acolyer.org/2019/03/04/efficient-large-scale-fleet-management-via-multi-agent-deep-reinforcement-learning/)
- A DiDi-data simulator was validated to within 5% of the official simulator on answer rate and GMV. — [arXiv 2105.13218](https://arxiv.org/pdf/2105.13218)
- **Experimental design under interference:** DiDi A/B tests split by time slices, not users. Lyft used multi-week **switchback** experiments. — [SlideShare (secondary)](https://www.slideshare.net/slideshow/kdd2018-didi-largescale-order-dispatch-in-ondemand-ridehailing-platforms-a-learning-and-planning-approach/160184818); [Lyft arXiv 2310.13810](https://arxiv.org/pdf/2310.13810)
- **Replay method for bandits** (Li, Chu, Langford & Wang, WSDM 2011, Yahoo! front page):
  - The estimator keeps only logged events where the evaluated policy's choice equals the logged action.
  - It is **provably unbiased when logging is uniformly random**, and offline estimates tracked online bucket tests.
  - It discards most data, so it becomes inefficient with large arm sets. It is also not applicable without logged actions and rewards, which the user lacks.

  — [arXiv 1003.5956](https://arxiv.org/pdf/1003.5956)
- **Counterfactual reward baselines:** Wen et al. (2017) reward repositioning by idle time saved relative to a counterfactual simulation without repositioning. — [survey Table 3](https://arxiv.org/abs/2105.01099)
- **Leaked hindsight as a training device:** MASTER feeds true future occupancy to the critic in training only (delayed access). Evaluation runs on held-out chronological test days. — [Zhang et al. 2021](https://arxiv.org/abs/2102.07359)

### Inferences
- **Where the user's setting is unusually clean:** for a single, non-market-moving driver, recorded occupancy is an exact environment for station state. The usual sim-to-real gap on supply-demand dynamics largely disappears.
- **Remaining modeling assumptions to state explicitly:**
  - travel time/ETA and its variance;
  - within-slot timing on a 15-min grid (arriving at 10:07 when the 10:00 and 10:15 snapshots disagree);
  - whether a charger observed "free" can be claimed by others first (unobserved queues/reservations);
  - charging duration after plugging in;
  - battery consumption on detours.
- **Replay leakage pitfall:** if the policy's observation includes the actual future occupancy at arrival, it is clairvoyant. The policy must observe only information available at decision time (current snapshot plus calibrated predictions). The true future may be used only for reward computation, a hindsight-oracle upper bound, or a privileged critic.
- **Overfitting to replay days:** about 60 days of data, with weekday/weekend and weather regimes, is few episodes in terms of day-level variety. Use a chronological train/validation/test split (as MASTER did) and report variance across test days. Also randomize episode start times, origins and SoC so the agent cannot memorize day-specific station patterns.
- A **hindsight-optimal (clairvoyant) policy** computed per episode on the replay gives a natural regret upper bound, and "nearest station" and "highest P(free)" give lower bounds. This framing is standard in online/OR work. No EV paper was found reporting it, so treat it as a suggestion.

### Gaps
- No paper was found that quantitatively measures "overfitting to replay days" for EV charging RL.
- Doubly-robust or importance-sampling OPE methods for sequential decisions (Thomas & Brunskill 2016, Jiang & Li 2016, Dudík et al.) were not retrieved in this session. They are mostly inapplicable without a logging policy anyway.

---

## Q4. When is RL overkill vs. a one-step contextual bandit or supervised ranking?

### Takeaway
If a decision does not change future states, the problem is a (contextual) bandit and full RL adds variance without benefit. The survey says this explicitly for stateless route choice. A single driver's station choice does not change occupancy either, but the "full on arrival, then wait or redirect" decision with a battery constraint is genuinely sequential within an episode. That calls for short-horizon lookahead or a small value function, not large-scale deep RL. Industrial practice often hybridizes bandits for the immediate choice with a learned long-term value inside the bandit reward.

### Cited Findings
- On RL route choice: "This MDP is stateless, so strictly speaking, it is a multi-arm bandits or contextual bandits problem (Li et al. 2010) if considering time as a contextual feature." — [Qin, Zhu & Ye 2022, §4.4](https://arxiv.org/abs/2105.01099)
- **Hybrid design at DiDi:** Chen, Jiao, Qin, Tang et al. (2019) select pricing actions (discretized % changes) with a **contextual bandit** and **incorporate long-term values from the CVNet value network into the bandit rewards**. — [survey §4.1](https://arxiv.org/abs/2105.01099)
- **Meituan hybrid:** n-step SARSA value approximation combined with a **multi-armed-bandit hyper-heuristic** choosing among seven low-level heuristics. — [Optimization Online 2025](https://optimization-online.org/2025/10/data-driven-optimization-for-meal-delivery-a-reinforcement-learning-approach-for-order-courier-assignment-and-routing-at-meituan/)
- **Direct EV comparison:** "Benchmarking Adaptive EV Charging Recommendation Under Feasibility Constraints and Non-Stationary Infrastructure" / COBRA-EV (SSRN and ResearchGate, about 2025–2026). It compares **LinUCB, Thompson sampling, a neural bandit, DQN and PPO** in stationary and non-stationary infrastructure environments. The abstract's conclusion is that **feasibility-aware reward design and adaptive learning matter most** for robustness. The full text was inaccessible (HTTP 403), so which family won is unverified. — [SSRN 7170022](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=7170022); [ResearchGate](https://www.researchgate.net/publication/403840693_Benchmarking_Adaptive_EV_Charging_Recommendation_Under_Feasibility_Constraints_and_Non-Stationary_Infrastructure)
- **Bandits in EV adoption:** "Leveraging Language Models and Bandit Algorithms to Drive Adoption of Battery-Electric Vehicles" (arXiv 2410.23371). — [arXiv 2410.23371](https://arxiv.org/pdf/2410.23371)
- **MASTER's own baselines:** simple Greedy-P-10 exceeded MASTER on TSF in Beijing because it greedily picks the cheapest station without considering wait. Heuristics stay competitive on single objectives, and RL's advantage comes from multi-objective trade-offs and from competition among many EVs (multi-driver). — [Zhang et al. 2021](https://arxiv.org/abs/2102.07359)
- **Supervised ranking alternatives:** graph-based list-wise ranking for parking (arXiv 2305.00162). A GNN with context-aware refinement for EV station recommendation (Scientific Reports 2026). A deployed multi-stage EV recommender retrieves candidates by location and re-ranks with rules enforcing hard constraints such as availability and power caps. — [arXiv 2305.00162](https://arxiv.deeppaper.ai/papers/2305.00162v2); [Sci. Rep. 2026](https://www.nature.com/articles/s41598-026-41271-2); [ResearchGate multi-stage](https://www.researchgate.net/publication/401989426_A_Multi-Stage_Recommendation_System_for_Electric_Vehicle_Charging_Networks)
- **Off-policy learning requires logs:** the Li et al. replay estimator and contextual-bandit learning both need logged (context, action, reward) triples. — [arXiv 1003.5956](https://arxiv.org/pdf/1003.5956)

### Inferences
- **Decision hierarchy for the user's single-driver replay setting:**
  1. **One-shot ranking** (score = f(distance, price, power, P(free at ETA), POI)) is a contextual-bandit-like scoring problem. With no user logs, there is nothing to learn a preference reward from online, so it reduces to multi-criteria scoring with the calibrated predictor. No RL is needed.
  2. **"Go to A; if full, wait k minutes or redirect to B"** is a finite-horizon stochastic shortest-path problem. The environment is exogenous, so the agent's actions do not affect occupancy, and the value of a plan can be computed by **expectimax/DP over a depth-2–3 tree of candidate stations** using predicted P(free at ETA) at each node, or estimated exactly on replay. This is cheap, interpretable and probably near-optimal for short horizons.
  3. **Deep RL (DQN/PPO with masking)** pays off only if the horizon is long (many redirects, en-route trip with several charging stops), the state is rich (SoC, time, weather), and lookahead is too expensive. Even then it should be benchmarked against (2).
  4. **Multi-driver coordination** (recommendations change occupancy) is where MASTER-style MARL is justified, but it needs a demand model and a simulator.
- A strong, publishable student design: a calibrated-predictor-plus-DP policy versus a DQN/PPO policy versus greedy baselines on held-out replay days, plus a clairvoyant upper bound. This directly answers whether RL is overkill here.
- With no user logs, "multi-criteria" weights cannot be learned from behavior. Report Pareto fronts or sensitivity to weights, as MASTER's k-sensitivity analysis did for the wait-vs-price trade-off.

### Gaps
- No peer-reviewed paper was found (in this session) that compares contextual bandits against deep RL for EV charging recommendation with verified numbers. The COBRA-EV results could not be read.
- No paper was found that formally characterizes "exogenous MDP" EV charging as reducible to lookahead planning. This is an inference from the structure.

---

## Q5. Action masking, large/variable action spaces (top-K stations), battery/feasibility constraints in DRL

### Takeaway
The standard tools are:
- restrict to top-K nearest/feasible candidates (MASTER: top-50; k=20 performed comparably);
- use permutation-invariant set encoders (attention) or a shared per-candidate scoring network, so the candidate set can vary;
- apply invalid-action masking at the logits, which is theoretically a valid policy gradient and scales far better than penalty rewards;
- encode hard constraints (battery reachability, grid limits) either as masks or as CMDP Lagrangian penalties.

### Cited Findings
- MASTER activates only the **top-k nearest stations** per request and integrates the variable active set with a **permutation-invariant attention critic**. The action is a per-station scalar bid with argmax selection, i.e., per-candidate scoring rather than a fixed-size softmax over all 596 stations. — [Zhang et al. 2021](https://arxiv.org/abs/2102.07359)
- Huang & Ontañón, "A Closer Look at Invalid Action Masking in Policy Gradient Algorithms" (arXiv 2020; FLAIRS-35, 2022):
  - masking is a **valid policy gradient** (a state-dependent differentiable function applied to the action distribution);
  - it scales with the number of invalid actions;
  - the alternative of **penalizing invalid actions with negative reward fails to scale**, sometimes not even finding the first reward;
  - code is at vwxyzjn/invalid-action-masking.

  — [arXiv 2006.14171](https://arxiv.org/pdf/2006.14171); [FLAIRS](https://journals.flvc.org/FLAIRS/article/view/130584)
- In DiDi dispatch, the dynamic set of drivers and orders (a changing action space) is handled by learning a **state-value function** and pushing feasibility (one-to-one) into a **bipartite matching layer**, rather than a policy over a variable action set. — [survey §4.2](https://arxiv.org/abs/2105.01099)
- Kullman et al. (2022) use **attention over vehicle embeddings** in a DQN to handle a variable fleet. Holler et al. (2019) embed global supply-demand info into a context vector via attention. — [survey Table 2](https://arxiv.org/abs/2105.01099)
- **Battery constraints in DRL-VRP:** battery level enters the vehicle state; charging stations are added as nodes, and the action is the next node. Routes are built with pointer/attention decoders that typically mask infeasible nodes, following Nazari 2018 and Kool 2018. Lin, Ghaddar & Nathwani (T-ITS 2021) apply this to EVRPTW. The survey also notes EVs "have to be routed to a charging station when the battery level is low (but sufficiently high to be able to travel to the station)". — [survey §4.6, §5.3](https://arxiv.org/abs/2105.01099)
- **Grid and safety constraints as a CMDP:** Liao et al. (TR-C 2025) convert constraints to an unconstrained problem with a **Lagrangian** inside PPO (safe RL). — [arXiv 2407.20679](https://arxiv.org/abs/2407.20679)
- **Feasibility-aware reward design** was identified as a top factor in the COBRA-EV bandit/RL benchmark (abstract only). — [ResearchGate](https://www.researchgate.net/publication/403840693_Benchmarking_Adaptive_EV_Charging_Recommendation_Under_Feasibility_Constraints_and_Non-Stationary_Infrastructure)
- **Failure handling as a capped penalty:** MASTER gives requests waiting more than 45 min a fixed failure penalty (−60 for CWT, −2.8 for CP) rather than unbounded waiting. — [Zhang et al. 2021, App. A](https://arxiv.org/abs/2102.07359)

### Inferences
- **Recommended action design for the user's replay MDP:**
  - actions = {go to candidate i, for i in top-K feasible stations by reachable distance given SoC} ∪ {wait Δ at current station} ∪ {give up / home-charge};
  - mask any station whose energy-to-reach exceeds SoC minus a reserve, plus out-of-service stations;
  - score candidates with a shared network over per-candidate features (distance, ETA, P(free) at 15/30/60 min, power, price, POI), so K can vary and the model generalizes across 2,837 stations without per-station agents.
- A **hard battery constraint should be a mask** (infeasible means never chosen), not a reward penalty, per Huang & Ontañón. Soft preferences (price, detour) belong in the reward.
- Using the 15/30/60-min calibrated P(free) as state features follows the "prediction-assisted RL" precedent (Liao et al.). Expected wait can be derived from survival over the 15-min grid.

### Gaps
- No EV charging paper was found that explicitly reports ablations of action masking vs. penalty for battery infeasibility.
- Large-discrete-action methods (Dulac-Arnold et al. 2015 Wolpertinger; SlateQ for slate recommendation, Ie et al. IJCAI 2019) were not retrieved in this session and are not cited here.
