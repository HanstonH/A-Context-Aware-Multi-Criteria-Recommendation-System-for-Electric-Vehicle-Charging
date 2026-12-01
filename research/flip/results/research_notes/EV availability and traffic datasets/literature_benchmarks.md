# EV charging availability/occupancy prediction with road traffic inputs: literature and benchmark datasets

Scope note: about 22 tool calls (searches, fetches, plus a local PDF text extraction of the Smarter Mobility paper). Several primary sources were paywalled or blocked: MDPI returned 403, Nature/Scientific Data redirected to login, and IEEE TTE and TITS are paywalled. Where a fact comes only from a search-engine snippet or abstract, it is flagged **[abstract-only]** or **[unverified]**. Facts from prior knowledge that I did not re-verify this session are kept out of Cited Findings and appear only in Inferences or Gaps, labelled as such.

## Q1. Which papers combine charging occupancy/availability (or demand) with traffic data, and on which datasets?

### Takeaway
Very few papers use real road traffic as an input for charging *availability/occupancy*, and in none of the ones I found are both the charging and traffic data public and paired. The closest cases are: (1) Su et al. 2023 (SGCN, IEEE TTE), an occupancy model with an explicit "charging station–traffic flow" model; (2) TW-GCN (arXiv 2510.09048), which predicts demand from proprietary ChargePoint data plus RITIS traffic matched to the nearest segment; (3) the Paris Belib' Smarter Mobility dataset, whose V1 Zenodo release is "augmented with … weather and traffic". A larger group of works ("predict-then-queue") forecasts *traffic flow* and turns it into charging load through a queuing model, without using observed charging occupancy as the target. The Electronics 2026 paper (Hung) forecasts charging demand and road-network flow as two *separate* tasks with one STGCN pipeline. It does not feed traffic into the charging model.

### Cited Findings

**Catalogue table (papers)**

| # | Paper | Target | Charging dataset | Traffic dataset | Region / period | Both public? | How traffic enters | Traffic effect reported |
|---|---|---|---|---|---|---|---|---|
| 1 | Su, Li, Chen, Xia, Yamashita, Jurasz, "Operating Status Prediction Model at EV Charging Stations With Fusing Spatiotemporal Graph Convolutional Network", IEEE Trans. Transportation Electrification 2023, DOI 10.1109/TTE.2022.3192285 | Station occupancy / operating status, multistep (tens of minutes) | Not stated in abstract **[paywalled]** | "urban charging station–traffic flow model" (source not stated in abstract) | Not stated in abstract | Unknown | Station–traffic interrelationship modelled before a GCN+GRU (SGCN) **[abstract-only; exact construction, e.g. traffic nodes, not verified]** | Mean forecast error "around 19.21% when estimating 18 min ahead"; guidance "can reduce the number of EV queuing by 60% during high charging demand" and "shortens the average charging waiting time by 4 min". No with/without-traffic ablation visible in the abstract |
| 2 | Tupayachi, Camur, Heaslip, Li, "Spatio-Temporal Graph Convolutional Networks for EV Charging Demand Forecasting Using Real-World Multi-Modal Data Integration" (TW-GCN), arXiv 2510.09048 (v1 10 Oct 2025, v3 7 Nov 2025) | Charging demand/energy (session-based) | Proprietary ChargePoint session logs (13 months) | RITIS (Regional Integrated Transportation Information System) TMC segment data: speed, historical average speed, delay per mile, travel time index, congestion flags | Tennessee (East/Middle/West); traffic/weather analysis focuses on January 2024 (2,522 charging events; 1,939,365 weather observations from 45 stations) | No (charging proprietary; RITIS access-controlled) | Node features: each station observation matched to the nearest road segment's traffic at the same timestamp (nearest-neighbour; no radius given). TRAFFICFEATURE/WEATHERFEATURE/ADJACENCY flags all set True | **No traffic ablation reported.** Best 1DCNN: MAE 0.064, RMSE ≈0.573 (0.575 in another configuration). A search summary says the paper found only a weak correlation between road delay and charging energy **[snippet, exact quote not verified]** |
| 3 | Hung, "Graph Neural Networks for City-Scale Electric Vehicle Charging Demand and Road-Network Flow Forecasting: Empirical Ablations on Graph Structure and Exogenous Features", Electronics 2026, 15(4):859, DOI 10.3390/electronics15040859 | Charging demand (UrbanEV, CHARGED-AMS) **and** road-network flow, as separate tasks | UrbanEV (Shenzhen, 275 nodes used); CHARGED-AMS (Amsterdam, 1,388 nodes) | Road-network flow dataset, second task (name not retrieved; MDPI returned 403) | Shenzhen; Amsterdam | Charging yes (UrbanEV open) | **Not a traffic input to charging.** Same STGCN pipeline run on each task (24 h input → 6 h output); ablations on the static graph and on exogenous features | UrbanEV: removing the graph cut MAE from 116.21 ± 5.43 to 66.53 ± 1.71 (5 seeds), vs persistence MAE 94.16; "all features" MAE 87.32. CHARGED-AMS: volume-only best (MAE 0.127) vs persistence 0.139; extra covariates "may add noise" |
| 4 | Amara-Ouali, Goude, Doumèche et al., "Forecasting Electric Vehicle Charging Station Occupancy: Smarter Mobility Data Challenge", DMLR 2024 / arXiv 2306.06142 | Occupancy states (available / charging / passive / other) at station, area and global level | Paris Belib' real-time feed (Paris Data, ODbL), collected by EDF R&D every 15 min from July 2020; 91 stations × 3 plugs = 273 points; 4 areas; 7 months 2020–2021 | Challenge paper: none (traffic listed as future work). Zenodo V1 description: "augmented with exogenous features such as weather and traffic" (source not described) | Paris, 2020–2021 | Yes (ODbL code/data on GitLab; Zenodo data.zip 3.3 GB, CC BY 4.0) | Not specified in the main paper; a "first attempt" is in Supplementary §4 (not retrieved) | A search-engine summary says the authors found that "conditioning on future weather information has a greater impact than considering past traffic conditions". **[unverified: exact-phrase search found nothing; not in the DMLR main text]** |
| 5 | Li, Zhang, Wang, Wen, Pu, Chung (PolyU), "An Efficient Gated-Attention Spatiotemporal Convolutional Network for Economical Operation of EV Charging Stations", IEEE T-ITS 25(11):16599–16613, 2024, DOI 10.1109/TITS.2024.3436930 | Charging demand *simulated from predicted traffic flow* (then ESS scheduling) | None (charging data "private"; demand simulated) | Traffic flow (source not named on page) | Not stated | Unknown | Traffic is the forecast target; demand is derived from it | Reports only that the operational (ESS) outcome is more economical than benchmarks **[abstract-only]** |
| 6 | Energies 2024 (Sep), "Electric Vehicle Charging Load Prediction Based on Weight Fusion Spatial–Temporal Graph Convolutional Network" (WSTGCN) | Charging load via queuing model | None (traffic-driven, aimed at new stations with no history) | EV traffic flow | Not retrieved | Not retrieved | Predict traffic flow → improved queuing model → load | Paper says its method "relies on traffic flow data rather than historical charging data" **[abstract-only]** |
| 7 | "A physics-informed graph learning approach for citywide EV charging demand prediction and pricing" (Applied Energy 2024, PAG; arXiv 2309.05259) | Charging demand/occupancy (Shenzhen) | ST-EVCDP: 18,061 piles, 247 traffic zones, Shenzhen central area | **None.** "Traffic zones" are spatial units, not traffic measurements | Shenzhen | Yes | n/a | Ablations show graph embedding and multivariate decoding each help (no traffic) |
| 8 | AST-GIN (Sensors 2023; arXiv 2209.03356) | Station availability | Dundee City | None. External attributes are POI and weather | Dundee, UK | Yes | n/a | n/a |
| 9 | Hecht et al., "Predicting Electric Vehicle Charging Station Availability Using Ensemble Machine Learning", Energies 14(23):7834, 2021 | Availability | Not retrieved (MDPI 403) | A traffic feature among weather/calendar features, per search snippet **[unverified]** | Not retrieved | Not retrieved | Feature in ensemble ML | Feature importance reported, numbers not retrieved **[unverified]** |

Sources for the table rows:
- Row 1: [TRID record](https://trid.trb.org/View/2402129); abstract text via the [Bohrium listing](https://bohrium.dp.tech/paper/arxiv/d84fbee05c356d2688fa37895bb0bb0542fecb1a19dee7fec725c48693d5f6e1) (the page now returns 404; abstract quoted from search results)
- Row 2: [arXiv abs 2510.09048](https://arxiv.org/abs/2510.09048); [arXiv HTML v3](https://arxiv.org/html/2510.09048v3)
- Row 3: [DOI 10.3390/electronics15040859](https://doi.org/10.3390/electronics15040859); numbers from the [Semantic Scholar record/abstract](https://api.semanticscholar.org/graph/v1/paper/DOI:10.3390/electronics15040859?fields=title,authors,year,abstract,venue,externalIds,openAccessPdf)
- Row 4: [DMLR PDF](https://data.mlr.press/assets/pdf/v01-16.pdf); [arXiv 2306.06142](https://arxiv.org/abs/2306.06142); [Zenodo 8280566](https://zenodo.org/records/8280566)
- Row 5: [PolyU research portal](https://research.polyu.edu.hk/en/publications/an-efficient-gated-attention-spatiotemporal-convolutional-network/)
- Row 6: [DOAJ record](https://doaj.org/article/426e753a7f0c4fb4ac47a919f81467ea)
- Row 7: [arXiv 2309.05259](https://arxiv.org/pdf/2309.05259); [ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S0306261924004422)
- Row 8: [arXiv 2209.03356](https://arxiv.org/pdf/2209.03356); [PMC9966234](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9966234/)
- Row 9: [MDPI Energies 14/23/7834](https://www.mdpi.com/1996-1073/14/23/7834)

**Further detail**
- SGCN abstract: "An urban charging station-traffic flow model is established to portray the interrelationship between charging stations and traffic. A multistep prediction model based on SGCN for operating status at charging stations is proposed to forecast the occupancy of charging stations over the next tens of minutes." — [TRID](https://trid.trb.org/View/2402129)
- TW-GCN uses RITIS TMC-based features listed in its Table 2. Each charging observation is linked "to the traffic conditions of its closest road segments at the same timestamp". The code link was masked for review. — [arXiv HTML v3](https://arxiv.org/html/2510.09048v3)
- Hung (Electronics 2026) frames each predefined graph as a hypothesis to test. A static graph helps only when it matches the true dependency structure, and otherwise "can substantially hurt accuracy". — [Semantic Scholar record](https://api.semanticscholar.org/graph/v1/paper/DOI:10.3390/electronics15040859?fields=title,authors,year,abstract,venue,externalIds,openAccessPdf)
- Smarter Mobility Limitations section (verbatim): "Numerous covariates, such as mobility and traffic information, meteorological data, and vehicle characteristics, could be included. In a forthcoming release of the dataset, in addition to extending the observation period, we intend to incorporate traffic and meteorological data. A first attempt is proposed in the Section 4 of the supplementary material." — [DMLR PDF](https://data.mlr.press/assets/pdf/v01-16.pdf)
- Related works that use Shenzhen charging data and PEMS08 traffic *as separate tasks*, not as paired inputs: TransLLM (arXiv 2508.14782) is a multi-task framework that notes charging demand has weaker periodicity and greater volatility than traffic flow. STAR (Electronics 2026, 15(17):3833) is also reported in this group. — [TransLLM](https://arxiv.org/pdf/2508.14782); [STAR](https://doi.org/10.3390/electronics15173833) **[abstract/snippet-level]**
- ChatEV (Qu et al., Transportation Research Part D, MIT Senseable) uses ST-EVCDP. In its ablations, dynamic inputs (neighbouring occupancy, price) matter more than static ones (road length, pile count). It uses no traffic measurements. — [ChatEV PDF](https://senseable.mit.edu/papers/pdf/20241023_Qu-etal_ChatEV_TR_D.pdf)
- Hybrid LSTM multistep occupancy (Ma & Faye, arXiv 2106.04986) reports a 22% F1 gain at 10-minute horizons and uses no traffic. — [arXiv 2106.04986](https://arxiv.org/pdf/2106.04986)
- A 2026 IEEE PES GM paper uses a heterogeneous GNN over coupled traffic and distribution networks to forecast charging demand. — [PESGM2026-001521](https://index.mirasmart.com/PESGM2026/PDFfiles/PESGM2026-001521.pdf) **[title/snippet only]**

### Inferences
- The "traffic as input to an availability model" design is rare. Most traffic+charging GNN work either (a) derives demand from traffic flow through queuing, used where charging data is missing (WSTGCN, PolyU T-ITS, physics-informed predict-then-optimise), or (b) puts traffic and charging in one multi-task or foundation-model benchmark without coupling them (TransLLM, Hung 2026).
- For Su et al. (SGCN), the abstract does not show whether traffic is attached as extra graph nodes or as node features. The task brief's description ("SGCN … with traffic nodes") could not be confirmed without the paywalled full text.
- TW-GCN is the clearest template for "nearest-sensor node feature" attachment (nearest RITIS TMC segment, same timestamp). It provides no evidence that traffic helps, because it has no ablation.

### Gaps
- No paper found reports a clean with/without-traffic ablation for charging *availability/occupancy* with numeric deltas. The Smarter Mobility supplement §4 may hold one (the unverified "weather > past traffic" statement); it needs the supplementary PDF from the GitLab repo.
- Su et al. 2023 full text (dataset city, traffic source, graph construction) is paywalled.
- The Electronics 2026 road-network flow dataset name and exogenous-feature list were not retrieved (MDPI 403).
- Hecht et al. 2021 traffic-feature importance numbers were not retrieved (MDPI 403).
- I did not search Chinese-language venues (e.g., 电力系统自动化, 电网技术), where several "traffic–power coupled" charging-load papers exist.

## Q2. Is traffic shown to help, and by how much?

### Takeaway
There is no strong quantitative evidence in the retrieved literature that traffic improves availability/occupancy prediction. TW-GCN includes traffic but runs no ablation, and its authors report only a weak traffic–energy correlation. The Smarter Mobility work reportedly found future weather more useful than past traffic (unverified). Hung 2026 shows that adding exogenous covariates can *hurt* (CHARGED-AMS) or be weaker than a pruned setup (UrbanEV), although those covariates are not traffic.

### Cited Findings
- TW-GCN: traffic/weather flags on, no off-ablation; best MAE 0.064, RMSE ≈0.573. — [arXiv HTML v3](https://arxiv.org/html/2510.09048v3)
- TW-GCN reportedly found only a weak correlation between road traffic delays and charging energy, and concluded that congestion alone does not strongly drive demand. — via search summary of [arXiv 2510.09048](https://arxiv.org/pdf/2510.09048) **[exact wording not verified]**
- Hung 2026: CHARGED-AMS volume-only MAE 0.127 vs persistence 0.139, with the note that extra covariates "may add noise under static modeling". On UrbanEV, all-features MAE 87.32 vs no-graph 66.53 ± 1.71. — [Semantic Scholar abstract](https://api.semanticscholar.org/graph/v1/paper/DOI:10.3390/electronics15040859?fields=title,authors,year,abstract,venue,externalIds,openAccessPdf)
- Smarter Mobility: "conditioning on future weather information has a greater impact than considering past traffic conditions". — search summary attributed to [arXiv 2306.06142](https://arxiv.org/abs/2306.06142) **[unverified; not in the DMLR main text; probably in a later arXiv version or the supplement]**
- SGCN (Su et al.): ~19.21% mean error at 18 min ahead, with no visible traffic ablation. — [TRID](https://trid.trb.org/View/2402129)
- A causal-discovery placement study found utilisation "primarily determined by" proximity to amenities, EV registration density and adjacency to high-traffic routes. This concerns static traffic exposure, not real-time traffic. — [arXiv 2503.17055](https://arxiv.org/html/2503.17055v1)

### Inferences
- Taken together, the evidence suggests a small or neutral marginal value of real-time traffic for short-horizon occupancy once the model has the station's own lagged occupancy and calendar features. If a project finds only a small traffic gain, that is consistent with the literature rather than an anomaly.
- Static "traffic exposure" (whether a station sits near a high-traffic route) appears more useful for *level* or utilisation differences between stations than dynamic traffic is for short-term state changes.

### Gaps
- No published effect size for traffic on availability/occupancy (e.g., ΔMAE or ΔF1 from removing traffic) could be verified.

## Q3. Are there datasets where charging availability time series and traffic were collected by the same authority/project and released jointly?

### Takeaway
I found only one candidate: the Smarter Mobility Data Challenge Zenodo V1 (Paris Belib' occupancy, 15-min) is described as "augmented with exogenous features such as weather and traffic". The traffic source and matching method are undocumented on the record. The charging data comes from the City of Paris open-data portal (Paris Data). No benchmark found bundles charging *availability* with traffic sensor time series as a ready-made spatio-temporal graph dataset.

### Cited Findings
- Zenodo record 8280566 (v0.1, 24 Aug 2023, CC BY 4.0, data.zip 3.3 GB) holds V1 = challenge data "augmented with exogenous features such as weather and traffic" and V2 = additional raw occupancy observations with initial processing. — [Zenodo](https://zenodo.org/records/8280566)
- Belib' raw source: the real-time feed on Paris Data (ODbL), API `parisdata.opendatasoft.com/explore/dataset/belib-points-de-recharge-pour-vehicules-electriques-disponibilite-temps-reel`. EDF R&D archived it every 15 min from July 2020 because "daily data was not stored by Paris Data". — [DMLR PDF](https://data.mlr.press/assets/pdf/v01-16.pdf)
- Code, data and benchmarks: https://gitlab.com/smarter-mobility-data-challenge/tutorials (ODbL). — [DMLR PDF](https://data.mlr.press/assets/pdf/v01-16.pdf)
- UrbanEV (Shenzhen) bundles occupancy, duration and volume with weather, adjacency/distance, POI, area and *road length*. **It has no traffic flow or speed.** — [Scientific Data](https://www.nature.com/articles/s41597-025-04874-4) (via search snippet; page login-redirected)
- A 2026 time-series foundation model benchmark (arXiv 2602.24238) evaluates UrbanEV station occupancy (01/09/2022–28/02/2023, 1 h) next to PeMSD7(M), METR-LA and PEMS-BAY. These are separate datasets in different cities, not paired. — [arXiv 2602.24238](https://arxiv.org/html/2602.24238v1)
- BjTT (Beijing; 1,260 roads; velocity and congestion plus event text) is multi-modal traffic only, with no charging. — [search summary](https://datadryad.org/dataset/doi:10.5061/dryad.np5hqc04z) **[snippet-level; exact BjTT host not verified]**

### Inferences
- Paris is the strongest same-authority candidate. The City of Paris open-data portal also publishes permanent road-traffic counting data ("comptages routiers permanents", loop detectors with flow and occupancy rate). **[prior knowledge, not re-verified this session]** If so, both Belib' availability and traffic counts would come from one authority's portal, under ODbL. The Zenodo V1 "traffic" augmentation probably derives from this source, but that is unconfirmed.
- Shenzhen (UrbanEV / ST-EVCDP) has no public paired traffic source in these releases. Pairing with PeMS-style data is impossible because PeMS is California.

### Gaps
- Contents of the Zenodo V1 traffic features (sensor IDs, matching radius, variables) were not inspected; the 3.3 GB download was not done.
- No Hugging Face, Kaggle or PapersWithCode dataset was found that pairs charging availability with traffic. Dedicated searches on those platforms were not run within the tool budget.

## Q4. Most-used charging-availability datasets and their known limitations

### Takeaway
Among *public* sources, Shenzhen (ST-EVCDP and UrbanEV) and Paris Belib' (Smarter Mobility) are the true occupancy/availability benchmarks. Dundee, Palo Alto, Boulder and ACN are *session* logs from which occupancy has to be reconstructed. None ships traffic measurements.

### Cited Findings
- **ST-EVCDP (Shenzhen)**: 18,061 public piles, 247 traffic zones, central Shenzhen. Used by PAG and ChatEV. Its variables are occupancy, duration and price, with static road length and pile counts. — [arXiv 2309.05259](https://arxiv.org/pdf/2309.05259); [ChatEV](https://senseable.mit.edu/papers/pdf/20241023_Qu-etal_ChatEV_TR_D.pdf); [GitHub ST-EVCDP](https://github.com/IntelligentSystemsLab/ST-EVCDP)
- **UrbanEV (Shenzhen, Scientific Data 2025)**: 1,682 public stations / 24,798 piles, Sep 2022–Feb 2023. 331 regions × 4,344 hourly timestamps after aggregation. Occupancy, duration, volume, weather, adjacency/distance, POI, area and road length. — [Scientific Data](https://www.nature.com/articles/s41597-025-04874-4); [ResearchGate](https://www.researchgate.net/publication/390285409_UrbanEV_An_Open_Benchmark_Dataset_for_Urban_Electric_Vehicle_Charging_Demand_Prediction)
- UrbanEV limitation shown empirically: its static graph prior *degrades* STGCN (MAE 116.21 with graph vs 66.53 without). — [Semantic Scholar abstract](https://api.semanticscholar.org/graph/v1/paper/DOI:10.3390/electronics15040859?fields=title,authors,year,abstract,venue,externalIds,openAccessPdf)
- ST-EVCDP vs UrbanEV: both come from the same lab (IntelligentSystemsLab) and both cover Shenzhen. A search summary suggested they may be versions of the same data, so check station counts and periods before relying on either. — [GitHub](https://github.com/IntelligentSystemsLab/ST-EVCDP) **[relationship not confirmed]**
- **Paris Belib' (Smarter Mobility)**: 91 stations, 273 points, 15-min resolution, 7 months 2020–21. States are available, charging, passive and "other". "Other" lumps reserved, offline and out of order together and is "a noisy version of the offline state". Missing timestamps are left unfilled. There is "a significant number of missing values": most stations have almost none, while 7 stations have ~50% missing, and there are network-wide outage days (e.g., 2020-11-20, 2020-12-29, 2021-01-04). Raw data lists multiple plugs per point, of which only one can be in use, so the authors treated each point as a single plug. The network transferred to TotalEnergies operation in 2021, causing non-stationarity. — [DMLR PDF](https://data.mlr.press/assets/pdf/v01-16.pdf)
- **Dundee**: used by AST-GIN for availability forecasting and by Hybrid LSTM for occupancy. — [AST-GIN](https://arxiv.org/pdf/2209.03356); [Hybrid LSTM](https://arxiv.org/pdf/2106.04986)
- **CHARGED-AMS (Amsterdam)**: 1,388 nodes, used by Hung 2026. Volume-only features beat richer covariates. — [Semantic Scholar abstract](https://api.semanticscholar.org/graph/v1/paper/DOI:10.3390/electronics15040859?fields=title,authors,year,abstract,venue,externalIds,openAccessPdf)
- Google Research describes a simple production model for port-availability prediction on proprietary data. — [Google Research blog](https://research.google/blog/reducing-ev-range-anxiety-how-a-simple-ai-model-predicts-port-availability/)

### Inferences
- **[Prior knowledge, not re-verified this session; check before citing]**
  - Dundee City Council open data (2017–2018 sessions) is session-level, so occupancy must be reconstructed from sessions.
  - City of Palo Alto (2011–2020) and City of Boulder (2018–) are session logs of municipal chargers. They have small networks and COVID-era breaks.
  - Caltech ACN-Data (Lee et al. 2019) covers workplace sites (Caltech, JPL, an office). It is session-level with user inputs and is not public on-street.
  - The Seoul and Netherlands datasets used in the literature are mostly from operators or national registries (e.g., Korea Environment Corporation real-time charger status; Dutch operator datasets such as ElaadNL sessions) and are often not redistributable.
  - None of these ships traffic data. Pairing them requires an external traffic source, for example the Dundee/Scotland DfT counts (sparse, mostly annual) or Seoul TOPIS speeds.
- For a reproducible "availability + traffic" study, the most defensible public pairing appears to be Paris: Belib' availability (15-min, ODbL) plus Paris road-count loops from the same city portal. The Smarter Mobility Zenodo V1 traffic augmentation is the obvious first thing to inspect.

### Gaps
- No verified survey ranking dataset usage frequency was found. The usage claims above come from individual papers.
- Seoul and Netherlands availability datasets with traffic were not located in the retrieved sources.
