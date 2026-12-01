# Public EV charging availability datasets paired with road traffic data in East and Southeast Asia (China/Shenzhen, South Korea, Singapore, Hong Kong, Japan)

Scope note: the target pairing is (1) a historical time series of charger or station availability/occupancy, or session logs that can be turned into one, plus (2) road traffic data (speed, flow, travel time) for the same area and an overlapping period, to use in a 15–60 min spatio-temporal GNN. Labels: **[ARCHIVE]** means downloadable historical data. **[REAL-TIME ONLY]** means a live API with no official history. **[VERIFIED]** means I checked it in this session against a primary page or a live API call. **[UNVERIFIED]** means it comes from secondary sources or prior knowledge and was not confirmed here.

---

## Q1. Shenzhen: UrbanEV and ST-EVCDP contents, and is there Shenzhen traffic data for the same dates?

### Takeaway
UrbanEV (Sep 2022–Feb 2023, hourly, 275 traffic zones) and ST-EVCDP (19 Jun–18 Jul 2022, 5-min, 247 traffic zones) are the best open historical occupancy datasets in the region. Both are aggregated to traffic-analysis zones, not to individual connectors. I found **no public Shenzhen road speed/flow dataset that overlaps either period**. The known public Shenzhen traffic sets are SZ-taxi (Jan 2015) and a geomagnetic flow set (2019–Aug 2020). In these datasets, "traffic zone" means a TAZ boundary from the travel survey and contains no traffic measurements.

### Cited Findings
**UrbanEV (Li, Qu, Tan, You, Zhu, Fan; Scientific Data 12:523, 2025; DOI 10.1038/s41597-025-04874-4)** [ARCHIVE] [VERIFIED from the paper PDF]
- Raw coverage is 1,682 public charging stations with 24,798 piles in Shenzhen. After cleaning: 1,362 stations, 17,532 piles. Period 1 Sep 2022 to 28 Feb 2023, released at **hourly** granularity — [UrbanEV paper PDF (author copy)](https://felix-rz.github.io/pdf/2025_UrbanEV.pdf)
- Collection method: data was "automatically collected from a mobile platform used by EV drivers to locate public charging stations," exposing real-time pile availability (busy/idle), price and coordinates. The authors "recorded the charging-related data at five-minute intervals." The paper's Table 1 lists UrbanEV granularity as "5min/1hour" — [UrbanEV paper PDF](https://felix-rz.github.io/pdf/2025_UrbanEV.pdf)
- Variables: three charging series (occupancy, duration, volume), four dynamic factors (electricity price, service price, weather, time of day), three spatial attributes (adjacency, distance, coordinates) and four static ones (POI, pile number, station number). Occupancy is the count of in-use piles. A pile counts as "active charging" when it is busy at two consecutive 5-min timestamps. Volume is estimated as duration × rated power — [UrbanEV paper PDF](https://felix-rz.github.io/pdf/2025_UrbanEV.pdf)
- Spatial unit: stations are grouped into traffic zones "delineated by the sixth Residential Travel Survey of Shenzhen." Weather comes from two meteorological stations on the Shenzhen Government Data Open Platform. POI comes from the AMap API. The paper lists no road traffic speed or flow variable — [UrbanEV paper PDF](https://felix-rz.github.io/pdf/2025_UrbanEV.pdf)
- Missing values were forward/backward filled and outliers were IQR-corrected with coefficient 4, so the released series is **cleaned and imputed, not raw** — [UrbanEV paper PDF](https://felix-rz.github.io/pdf/2025_UrbanEV.pdf)
- Files: `inf.csv`, `occupancy.csv` (hourly busy count), `duration.csv`, `volume.csv`, `e_price.csv`, `s_price.csv`, `weather_airport.csv`, `weather_central.csv`. "Occupancy" counts all unavailable/busy piles, while duration and volume count only piles actually supplying power — [ST-EVCDP GitHub README (UrbanEV section)](https://github.com/IntelligentSystemsLab/ST-EVCDP)
- Download: GitHub [IntelligentSystemsLab/UrbanEV](https://github.com/IntelligentSystemsLab/UrbanEV) and Dryad doi:10.5061/dryad.np5hqc04z (version dated 25 Apr 2025) — [Dryad record](https://datadryad.org/dataset/doi:10.5061/dryad.np5hqc04z)
- Zone count: secondary summaries give 275 zones after processing, but one search snippet said "331 regions / 4,344 timestamps". This conflicts and should be checked against the Dryad README — [Emergent Mind summary](https://www.emergentmind.com/topics/shenzhen-urbanev-dataset) (secondary)

**ST-EVCDP (original, v1)** [ARCHIVE] [VERIFIED from the GitHub README]
- 18,061 public charging piles in Shenzhen, **19 June–18 July 2022 (30 days)**, 5-minute resolution (8,640 timestamps). Graph of 247 traffic-zone nodes and 1,006 edges. 57 zones use time-of-use pricing — [GitHub ST-EVCDP](https://github.com/IntelligentSystemsLab/ST-EVCDP)
- Files: `adj.csv`, `distance.csv`, `information.csv` (capacity, coordinates, CBD flag, pricing flag), `occupancy.csv`, `duration.csv`, `volume.csv`, `price.csv`, `time.csv`, `Shenzhen.qgz`, and weather `SZweather20220619-20220718.csv` (added May 2024). Repo licence is MIT. No road traffic file — [GitHub ST-EVCDP](https://github.com/IntelligentSystemsLab/ST-EVCDP)
- Associated papers: Qu, Kuang, Li, You, "A physics-informed and attention-based graph learning approach for regional EV charging demand prediction," IEEE T-ITS (doi:10.1109/TITS.2024.3401850). Kuang et al., Sustainable Cities and Society 2024 (doi:10.1016/j.scs.2024.105836). Qu et al., ChatEV, Transp. Res. Part D 2024 (doi:10.1016/j.trd.2024.104470) — [GitHub ST-EVCDP](https://github.com/IntelligentSystemsLab/ST-EVCDP). The README's BibTeX and its text list disagree on some author names and years.
- An ST-EVCDP-v2 early-access version (Google Drive, July 2024) was later released as UrbanEV in Feb 2025. One secondary write-up says v2 runs Sep 2022–**Sep 2023**, but the UrbanEV paper says Sep 2022–Feb 2023. Use the paper — [GitHub ST-EVCDP](https://github.com/IntelligentSystemsLab/ST-EVCDP); [UrbanEV PDF](https://felix-rz.github.io/pdf/2025_UrbanEV.pdf)

**Related Shenzhen charging data (not occupancy)**
- Autosun/PolyU Mendeley dataset: 1-min charging-process telemetry (current, voltage, SOC, power, energy, gun temperature, fault label) from 30 Autosun stations in Shenzhen, Oct 2020–Oct 2023. The subset over 30 min has 21,175 sessions and 10,154 EVs, CC BY 4.0. It contains session records that could be used to reconstruct occupancy at those 30 stations, but no traffic data — [Mendeley Data c7gg94tmvz v3](https://data.mendeley.com/datasets/c7gg94tmvz)
- CHARGED / "GlobalEV" (Guo, You, Zhu, Zhang, Yuen; Scientific Data 2025): hourly data, 1 Apr–30 Sep 2023, about 12,000 chargers in 6 cities including Shenzhen. Core metrics are duration, volume, electricity price and service price. Snippets did not confirm whether occupancy is included — [CHARGED record](https://library.kab.ac.ug/Record/doaj-art-2178242843384156a60d33d45fdf3dcf/Description); [author PDF](https://felix-rz.github.io/pdf/2025_GlobalEV.pdf)

**Shenzhen traffic data candidates**
- STF-G Shenzhen geomagnetic sensor **flow** (urban roads), 5-min, 1 Jan 2019–31 Aug 2020. No overlap with ST-EVCDP or UrbanEV — [IEEE BigData 2022 geomagnetic dataset paper](https://wanghchen.github.io/publications/geomagnetic-dataset/2022-IEEEBigData-Geomagnetic.pdf)
- SZ-taxi (T-GCN): Shenzhen taxi speeds, January 2015 only. No overlap — reported in [search summary](https://wanghchen.github.io/publications/geomagnetic-dataset/2022-IEEEBigData-Geomagnetic.pdf). From prior knowledge [UNVERIFIED here]: 156 Luohu roads, 15-min, from [lehaifeng/T-GCN](https://github.com/lehaifeng/T-GCN).
- Shenzhen traffic-camera vehicle trajectory dataset (Scientific Data, Oct 2023; Jinan and Shenzhen) includes a road-network edge file. It is trajectories, not a speed time series, and its period was not confirmed — [zoshs2 blog summary](https://zoshs2.github.io/posts/TrafficCamTraj) (secondary)
- A Shenzhen North Railway Station travel-time-index dataset (10-min TTI, 12 road sections) appeared in search, but its dates and host were not confirmed — [IEEE DataPort node](https://ieee-dataport.org/node/12889) [UNVERIFIED]
- The Shenzhen Government Data Open Platform (opendata.sz.gov.cn) reportedly lists transport data such as checkpoint passes, traffic flow, operating-vehicle GPS and road-segment attributes, according to a 2020 summary. I could not confirm a downloadable 2022–2023 segment speed archive — [Bilibili 2020 data roundup](https://www.bilibili.com/opus/460442123594289496) (secondary)

**Papers using these datasets with traffic**
- Work on ST-EVCDP (e.g., G-STAN, CityEVCP, arXiv 2410.18766) uses the 247 "traffic zones" as graph nodes, but the search found no road speed or flow inputs — [arXiv 2410.18766](https://arxiv.org/pdf/2410.18766); [G-STAN, ScienceDirect](https://www.sciencedirect.com/science/article/abs/pii/S2352467725003571)
- An Electronics 2026 paper, "Graph Neural Networks for City-Scale EV Charging Demand and Road-Network Flow Forecasting" (doi:10.3390/electronics15040859), uses charging volume, duration and occupancy targets with price covariates. A snippet says it also forecasts road-network flow, but MDPI returned 403, so I could not see where the flow data comes from or whether it overlaps UrbanEV — [DOI link](https://doi.org/10.3390/electronics15040859) [UNVERIFIED]

### Inferences
- UrbanEV and ST-EVCDP give **zone-level** occupancy (busy-pile counts per TAZ), not per-station or per-connector status. "Becomes full" can only be defined at zone level, for example occupancy ≥ capacity − k. The released hourly UrbanEV series is too coarse for 15-min horizons. ST-EVCDP's 5-min, 30-day series fits 15–60 min work.
- For traffic in Shenzhen, the realistic options are (a) proxies such as time-of-day or TAZ-level travel-survey OD, or (b) commercial data (AMap/Baidu traffic APIs, Didi), which have no public historical archive. **No verified public open traffic archive overlaps Jun–Jul 2022 or Sep 2022–Feb 2023.**
- The 5-min raw string records behind UrbanEV are not published. The authors (Linlin You's group, Sun Yat-sen University; IntelligentSystemsLab) might share them on request.

### Gaps
- Whether opendata.sz.gov.cn has a 2022–2023 road speed/flow download, and whether it requires a mainland phone number. I could not reach or search the portal catalogue.
- The source and period of the road-network flow data in the Electronics 2026 paper (blocked by 403).
- The exact UrbanEV zone count (275 vs 331) and the Dryad licence (Dryad normally uses CC0, not verified here).

---

## Q2. Other Chinese charging datasets with occupancy and co-located traffic

### Takeaway
Beyond Shenzhen (UrbanEV, ST-EVCDP, the Autosun sessions, and the Shenzhen part of CHARGED), I found no verified open Chinese charging-occupancy dataset that comes with co-located traffic data. There is a public Chinese link-speed archive (Chengdu 2015), but no charging data for that city and period.

### Cited Findings
- "Electric Vehicle Usage and Charging Analysis Dataset Across Seven Major Cities in China" exists on Zenodo (record 13852045). I did not open it, so its contents (vehicle-side usage vs station occupancy) are unverified — [Zenodo 13852045](https://zenodo.org/records/13852045) [UNVERIFIED]
- Chengdu urban link travel speed dataset: 1,902 nodes, 5,943 directed links, speeds from floating-car GPS, 1 Jun–15 Jul 2015 (Scientific Data 2019, doi:10.1038/s41597-019-0060-3). This is speed only, with no charging data — [Scientific Data / PMC6522518](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6522518/)

### Inferences
- Within China, the most realistic charging–traffic pair is still Shenzhen, and only if the researcher can get commercial or portal traffic data for 2022–2023.

### Gaps
- I did not verify Beijing, Hangzhou, Changsha or Shanghai charging-occupancy repositories within the tool budget. The Zenodo 7-city record needs inspection.

---

## Q3. South Korea: KECO / data.go.kr charger status history, Seoul TOPIS speed history, prior combined work

### Takeaway
The national charger-status API from the Korea Environment Corporation (KECO, 한국환경공단) is **real-time only**. Official history covers only aggregates: monthly per-charger energy, count and time for public fast chargers (2015–2025), and Jeju daily aggregates. The only status archive I found is a small community scraper for Gumi city. Seoul TOPIS publishes link speeds from taxi GPS at 5-min resolution live, but I could not confirm a downloadable historical archive below the hourly level. **No open Korean pair with overlapping status and traffic history was found.**

### Cited Findings
- KECO "전기자동차 충전소 정보" Open API (data.go.kr 15076352) returns charger ID, status and status-update time (상태갱신일시). It needs an API key application and provides current status only. No historical status endpoint was found — [data.go.kr 15076352](https://www.data.go.kr/data/15076352/openapi.do) (via search summary)
- A community collector notes that the API's "last charge start/end" fields are not a full charging history and that short sessions between polls are missed, so history must be built from your own periodic snapshots — [GitHub alcale266/ev-charger-data](https://github.com/alcale266/ev-charger-data)
- That repo stores gzipped JSON snapshots six times per hour (:07, :17 … :57) via GitHub Actions. It covers **Gumi city only**: it fetches all of Gyeongbuk (zcode=47) and keeps records whose address contains 구미시. Start date and charger count are not stated. Source data licence is KOGL Type 1 — [GitHub alcale266/ev-charger-data](https://github.com/alcale266/ev-charger-data) [VERIFIED README]
- KECO public fast-charger monthly charging volume dataset: monthly energy, session count and charging time per charger ID, Jan 2015–Aug 2025. This is aggregated and cannot be used to reconstruct occupancy — [data.edmgr.kr mirror of data.go.kr 15151225](https://data.edmgr.kr/dataView.do?id=www-data-go-kr-data-filedata-15151225)
- Jeju "일별 전기차 충전 이력 데이터" (data.go.kr 15109639): a daily aggregate (count summed; time, energy and fee averaged), not per session. Registered and modified 2022-12-09. Licence is KOGL Type 4 (attribution, non-commercial, no derivatives) — [data.go.kr 15109639](https://www.data.go.kr/data/15109639/openapi.do) [VERIFIED]
- The KSGA (Korea Smart Grid Association) charger info API application page also exists — [chargeinfo.ksga.org](https://chargeinfo.ksga.org/front/cs/api/infomation) [not inspected]
- Seoul TOPIS speed: taxi GPS records from about 72,000 taxis stored every 10 s, collected every 2.5 min and provided at 5-min resolution. Free speed, volume and incident Open APIs are available via data.seoul.go.kr and topis.seoul.go.kr — [Seoul traffic news 2016](https://news.seoul.go.kr/traffic/?p=32641); [Seoul traffic news](https://news.seoul.go.kr/traffic/archives/30775?listPage=1)
- Seoul Open Data "서울시 차량통행속도 보고서" (OA-12872): source system TOPIS, update "수시" (as needed), last data update 2023-04-03, file list shows "파일이 없습니다" (no files). The page has a generic service-termination notice. Licence is shown inconsistently: "제한 없음" (no restriction) in my fetch vs KOGL Type 2 (attribution, non-commercial) in a search snippet — [data.seoul.go.kr OA-12872](https://data.seoul.go.kr/dataList/OA-12872/L/1/datasetView.do)
- Related Seoul datasets: OA-15059 (road-function traffic information, annual file, KOGL Type 1) — [OA-15059](https://data.seoul.go.kr/dataList/OA-15059/S/1/datasetView.do?tab=A). A national file (data.go.kr 15085204) gives speed-survey periods (all-day 06–22, AM 07–09, midday 12–14, PM 17–19) — [data.go.kr 15085204](https://www.data.go.kr/data/15085204/fileData.do)
- Prior Korean work combining traffic and charging covers **demand**, not occupancy. Choi & Kim (2022) forecast traffic volume on roads next to stations and then charging demand. Kim et al. (2023, AICS workshop, GIST) used nearby traffic-volume features in a neural-network demand model — [KoreaScience](https://koreascience.kr/article/JAKO202433472009703.page?lang=en); [GIST scholar](https://scholar.gist.ac.kr/handle/local/21122)
- Kim (2024, J. Korean Soc. ITS) used KECO data to analyse Seoul charger utilisation: fast 49.1%, slow 24.6% — [KoreaScience PDF](https://koreascience.kr/article/JAKO202433472009703.pdf)

### Inferences
- Korea has strong real-time data on both sides (national charger status, Seoul TOPIS 5-min speeds) but **no public historical archive** of charger status, so a researcher would have to collect both going forward.
- From prior knowledge [UNVERIFIED]: TOPIS historically offered monthly Excel files of link-level hourly speeds ("서울시 차량통행속도" monthly data). If that is still available, it would give hourly traffic for Seoul, but there is still no matching charger status history.

### Gaps
- I found no Korean charger-status dataset on AIHub or Kaggle. The searches did not surface one, but AIHub was not searched directly.
- The exact current location and depth of TOPIS historical link-speed downloads could not be verified.

---

## Q4. Singapore: LTA DataMall EV charging availability and history; LTA traffic speed bands

### Takeaway
LTA DataMall now includes an EV Charging Points dataset with an availability status field, but it is **[REAL-TIME ONLY]**. No official history was found, and the government has said only that it "will look into" publishing utilisation data. LTA Traffic Speed Bands are also real-time only [UNVERIFIED]. **No public overlapping archive exists.** A researcher would have to self-collect both.

### Cited Findings
- A community Python wrapper documents the DataMall EV charging points endpoint as returning "electric vehicle charging points in Singapore and their availabilities." Status codes are "0" = all points occupied, "1" = at least one available, "100" = none available (status unknown or unavailable). The location ID is built from longitude digits plus the postal code — [landtransportsg docs](https://landtransportsg.readthedocs.io/en/latest/package/landtransportsg.electric_vehicle.html)
- A GitHub project uses the DataMall batch API (EVCBatch), which returns a download link to a snapshot. Access requires DataMall registration — [ev-charging-points-sg](https://gh.r-mj.com/alfredang/ev-charging-points-sg)
- DataMall homepage lists an update to the Electric Vehicle Charging Points dataset dated 21 Oct 2026 — [LTA DataMall](https://datamall.lta.gov.sg/) (via search summary)
- MOT written reply of 7 May 2026: average utilisation is about 20% at HDB carparks (higher at night; higher in Tengah, Punggol, Sengkang) and about 9% at JTC carparks. LTA publishes adoption and deployment data and "will look into doing so for utilisation." No hourly utilisation data is published — [MOT newsroom](https://www.mot.gov.sg/news-resources/newsroom/regular-publication-of-data-on-electric-vehicle-charger-utilisation-rates-across-public-carparks-by-hour-and-estate-demand/) [VERIFIED]
- MOT also reported that chargers at petrol kiosks and public carparks averaged about 5 hours of use per day from Jan to Aug 2026 — [MOT newsroom](https://www.mot.gov.sg/news-resources/newsroom/utilisation-rates-of-ev-charging-points-at-petrol-kiosks-relative-to-public-car-parks/)

### Inferences
- Singapore's status field appears to be **location-level and coarse** (any available / all occupied / unknown), which matches a "becomes full" label well. Its spatial units are locations, not connectors.
- LTA Traffic Speed Bands (road-segment speed bands, refreshed every 5 min) are from prior knowledge [UNVERIFIED in this session]. DataMall is generally real-time and keeps no archive, so a self-collected DataMall pair for EV status plus speed bands would need several months of polling.

### Gaps
- I found no third-party historical archive of Singapore EV availability or speed bands (e.g., on Kaggle or GitHub).
- I did not confirm from the official DataMall API guide the update frequency of the EV availability field or whether it reports per connector.

---

## Q5. Hong Kong: data.gov.hk EV charger availability and Transport Department traffic archives

### Takeaway
Hong Kong has the **best traffic archive in the region**, verified by live calls to the data.gov.hk Historical Archive API. Processed segment speeds (`irnAvgSpeed`) and raw detector speed, volume and occupancy are archived about every 1–2 minutes from late March 2021 to the present, and the Traffic Speed Map is archived as well. The CLP EV charger feed has per-charger real-time status but is **not in the Historical Archive**. Searches for EV, charger, CLP and HK Electric returned no archived files, and the archived Transport Department car-park vacancy feed has no EV-bay field. **Traffic is an archive. Charger status is real-time only.**

### Cited Findings
- Historical Archive API endpoints: `https://app.data.gov.hk/v1/historical-archive/list-file-versions` (url, start, end; at most 10,000 results) and `.../get-file` (url, time; 302 redirect). Latest data is from yesterday. All times are GMT+8 — [data.gov.hk API spec](https://data.gov.hk/en/help/api-spec) [VERIFIED]
- Live calls to `list-files` on 2026-11-20 (search "speed", "detector", "vacancy") returned these archived traffic files [VERIFIED]:
  - TD "Traffic Speeds of Road Network Segments (Processed Data)" `https://resource.data.one.gov.hk/td/traffic-detectors/irnAvgSpeed-all.xml`: about 1.4 million versions. Earliest version 2021-03-30 09:09. Roughly 2–4-min cadence. Still archived in Nov 2025 (1,249 versions over 1–2 Nov 2025) — [data.gov.hk dataset page](https://data.gov.hk/en-data/dataset/hk-td-sm_4-traffic-data-strategic-major-roads/resource/78f89483-8e15-4186-9533-b562d0fca6f2)
  - TD "Traffic Speed, Volume and Road Occupancy (Raw Data)" `.../traffic-detectors/rawSpeedVol-all.xml`: about 2.18 million versions. Earliest 2021-03-29. About 1-min cadence. Plus a detector-locations CSV — [data.gov.hk](https://data.gov.hk/en-data/dataset/hk-td-sm_4-traffic-data-strategic-major-roads/resource/edc0bb61-81b3-447e-9da5-157a95d665ed)
  - TD smart-lamppost detectors `rawSpeedVol_SLP-all.xml` (about 942k versions) — [data.gov.hk](https://data.gov.hk/en-data/dataset/hk-td-tis_33-traffic-data-traffic-detectors-installed-at-smart-lampposts/resource/b914e460-1042-4a25-8940-7a4687ef254b)
  - TD Traffic Speed Map `speedmap.xml` (about 1.39 million versions; superseded by a 2nd-generation dataset) and the OGCIO City Dashboard traffic-speed CSV/JSON (about 760k versions, from 2019-12) — [data.gov.hk speed map](https://data.gov.hk/en-data/dataset/hk-td-sm_1-traffic-speed-map/resource/18a8636c-9419-4717-a672-1d3eda2357b5)
  - TD car-park vacancy `vacancy_all.json`: archived from 2017-06, at 15-min cadence in 2022 and 2025 (483 car parks in a 2025-11-01 snapshot). I inspected that snapshot: vehicle types are P, P_D, M, L, H, B, C, T, O, N, and vacancy types are A, B, C, T. **There is no EV-charging-bay vacancy field**
- Live `list-files` searches for "electric vehicle", "charger", "clp" and "hkelectric" returned **0 archived files** (2026-11-20) [VERIFIED]
- CLP "Electric Vehicle Charging Stations" on data.gov.hk exposes per-charger status ("Charging_Available", "Charging_Not_Available", "Status_Not_Available") with a last-update timestamp. The API moves from `api.clp.com.hk/evcharger/list` to a new transDist path on 15 Aug 2026, and the old URL stops on 1 Jan 2027 — [data.gov.hk CLP dataset](https://data.gov.hk/en-data/dataset/clp-team1-electric-vehicle-charging-stations); [CLP spec PDF](https://static.data.gov.hk/opendata/clp/Electric-Vehicle-Charging-Stations.pdf) (via search summary)
- EPD "Electric Vehicle Chargers for Public Access" covers locations and details, updated quarterly. HK Electric's dataset is a static location CSV — [EPD dataset](https://data.gov.hk/en-data/dataset/hk-epd-evcpateam-evc-1); [HK Electric dataset](https://data.gov.hk/en-data/dataset/hkelectric-tnd_cs_ci-hkelectric-ev-location)
- Under the Fast Charger Incentive Scheme, subsidised chargers must transmit real-time availability to EPD's web map. EPD's "EV-Charging Easy" app (2022) shows real-time availability. No public historical export was found — [EEB FCIS](https://www.eeb.gov.hk/en/FCIS); [HKSAR press release 2022](https://www.info.gov.hk/gia/general/202206/17/P2022061700322.htm)

### Inferences
- Hong Kong is the strongest **traffic-side** option, with about 1–2-min detector speed, volume and occupancy and segment speeds back to March 2021. A researcher who starts polling CLP's per-charger status now automatically gets overlapping traffic history from the archive afterwards, so only the charger side needs collecting.
- CLP covers Kowloon, the New Territories and Lantau only. HK Electric (Hong Kong Island) has no status feed on data.gov.hk, so charger coverage would be partial.

### Gaps
- Whether anyone has archived the CLP status feed (e.g., GitHub scrapers). None was found.
- Whether the get-file `time` parameter accepts minute precision (`YYYYMMDD-HHMM`). It worked in practice in my call, but the spec only documents `YYYYMMDD`.

---

## Q6. Japan: open charger status plus JARTIC traffic history

### Takeaway
No open Japanese charger-status feed or archive was found. Real-time availability exists only through commercial channels (ENECHANGE "EVsmart data API", OCPI-based, about 35,000 ports; Electromaps app). JARTIC traffic history was not researched in depth. **No open pair.**

### Cited Findings
- ENECHANGE provides charging-location and availability data through its "EVsmart data API" (ENECHANGE Cloud EV, OCPI-compliant), aggregating about 35,000 ports from many operators. It is shown live (empty/full) in NAVITIME's EV app. This is a commercial licence — [ENECHANGE press 2024-11-07](https://news.enechange.co.jp/news/press/en/20241107); [ENECHANGE press 2023-01-24](https://news.enechange.co.jp/news/press/en/20230124)
- Electromaps shows real-time charger status in its app. No bulk data offer was found — [Electromaps Japan](https://electromaps.com/en/charging-stations/japan)

### Inferences
- Japan is the least promising region for an open pair. JARTIC history is generally paid or under licence [UNVERIFIED].

### Gaps
- I did not verify JARTIC's open traffic data (published from 2023 or later, if any), e-Mobility Power or GoGoEV.

---

## Q7. Cross-region synthesis: which pair is usable, and has anyone combined charging occupancy with traffic in these regions?

### Takeaway
**No region has a public, historical, overlapping pair of charger availability and road traffic data.** The closest options:
1. **Shenzhen ST-EVCDP or UrbanEV**: occupancy archive exists, but there is no overlapping open traffic data.
2. **Hong Kong**: traffic archive from 2021 onward exists, but charger status (CLP) is real-time only. Collecting status yourself gives an overlapping pair immediately, because traffic history is backfilled from the archive.
3. **Korea and Singapore**: both sides real-time only.

I found no paper in these regions that feeds road traffic speed or flow into a charging-occupancy GNN.

### Cited Findings
- AST-GIN (Luo et al.; Sensors 2023) forecasts station availability with GCN plus Informer and attribute augmentation. It is a Dundee (UK) case — [PMC9966234](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC9966234/); [arXiv 2209.03356](https://arxiv.org/pdf/2209.03356)
- TW-GCN (arXiv 2510.09048) combines traffic and weather with a GCN for EV charging demand, but for Tennessee, USA — [arXiv 2510.09048](https://arxiv.org/html/2510.09048v2)
- Data relevant to the user's Taiwan context surfaced in search: data.gov.tw publishes real-time charging-gun status for freeway service areas and an airport charging station — [data.gov.tw 170219](https://data.gov.tw/en/datasets/170219); [data.gov.tw 174345](https://data.gov.tw/en/datasets/174345) (real-time; archive not checked)

### Inferences
- For a TDX-like replacement with genuine overlap, **Hong Kong (self-collected CLP status plus archived TD detector and segment speeds)** is the most practical new collection. It needs no local phone number: data.gov.hk APIs are open without registration, as my calls succeeded without a key.
- For an immediately usable historical benchmark, **ST-EVCDP (5-min, 30 days)** works for 15–60 min occupancy prediction without traffic. Traffic could be approximated only with proxies such as POI, time of day or TAZ OD, unless commercial Shenzhen traffic data for Jun–Jul 2022 can be obtained.

### Gaps
- Google Scholar was not queried directly. A small paper combining UrbanEV with Baidu or AMap congestion indices may exist and was not found.
