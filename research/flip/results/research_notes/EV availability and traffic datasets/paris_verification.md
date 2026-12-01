# Verification: traffic component of the Paris Belib' "Smarter Mobility Data Challenge" dataset, and the Paris permanent loop-counter archive

Verified 2026-11-20. Sources read: the Zenodo API JSON, the GitLab `additional_materials` README, the repo file tree and three scripts, the arXiv v1 HTML, the DMLR 2024 PDF (text extracted locally), the opendata.paris.fr catalog API for both traffic datasets, and HTTP HEAD checks on the 2020 and 2021 archive zips. The 3.3 GB `data.zip` was **not** downloaded. Its internal file list comes from the paths the repo scripts read, not from a listing of the zip itself.

## Q1. What is in the Zenodo record and the GitLab repo?

### Takeaway
Zenodo 8280566 holds a single file, `data.zip` (3,260,277,244 bytes). It is meant to fill the empty `data/` folder of the GitLab repo `smarter-mobility-data-challenge/additional_materials`. It has two parts. **V1** is the challenge data (July 2020 to March 2021) plus weather and traffic features. **V2** is additional raw Belib' occupancy observations, which the DMLR paper says extend the period to July 2022.

### Cited Findings
- Zenodo title: "Electric vehicle occupancy of charging points in the city of Paris". Description: "Dataset collected by EDF R&D using the Paris Data open data platform". The record says `data.zip` "should be used at the root of the gitlab repository smarter-mobility-data-challenge/additional_materials" and "replaces the empty data folder" — [Zenodo API](https://zenodo.org/api/records/8280566)
- The Zenodo description says V1 is "the data provided for the Smarter Mobility Challenge, augmented with exogenous features such as weather and traffic". V2 is "additional raw observations of occupancy data collected and accompanied by initial data processing" — [Zenodo API](https://zenodo.org/api/records/8280566)
- File: `data.zip`, 3,260,277,244 bytes, MD5 `2ef7687dc4103ad640e7c70bb2c03d99`. Licence: CC BY 4.0. Version 0.1, published 2023-08-24. DOI 10.5281/zenodo.8280566 (concept DOI 10.5281/zenodo.8280565). The record gives no column schema or listing of the zip's contents — [Zenodo API](https://zenodo.org/api/records/8280566)
- The GitLab repo `additional_materials` (project ID 48742967, created 2023-08-23, 7 commits, code under GPLv3). The README describes three folders: `data` ("an empty repository that should be filled with the data available at zenodo"), `scripts` (data preparation and benchmark), and `submissions` (CatBoost predictions "with temporal features augmented with exogenous information"). Authors are N. Doumèche, Y. Goude and Y. Amara-Ouali — [GitLab repo](https://gitlab.com/smarter-mobility-data-challenge/additional_materials); [README](https://gitlab.com/smarter-mobility-data-challenge/additional_materials/-/raw/main/README.md)
- The full repo tree has 26 files. The relevant ones are `scripts/prep_data_V1.R`, `scripts/prep_data_2021_V2.R`, `scripts/prep_data_2022_V2.R`, `scripts/benchmark.py`, `submissions/all_variables_150_iter.zip`, `submissions/all_variables_300_iter.zip`, `submissions/temporal_variables_300_iter.zip`, `submissions/res/{area,global,station}.csv` and `submissions/ref/*.csv` — [GitLab API tree](https://gitlab.com/api/v4/projects/48742967/repository/tree?recursive=true&per_page=100)
- Files inside `data.zip`, inferred from the paths the scripts read:
  - V1 occupancy: `data/V1/occupancy/train.rds` and `data/V1/occupancy/test.rds`
  - V1 weather: `data/V1/weather/meteo_train.rds` and `data/V1/weather/meteo_test.rds`
  - V1 traffic: `data/V1/traffic/trafic_train.rds` and `data/V1/traffic/trafic_test.rds`
  - V1 outputs: `data/merged_train.csv` and `data/merged_test.csv`

  — [prep_data_V1.R](https://gitlab.com/smarter-mobility-data-challenge/additional_materials/-/raw/main/scripts/prep_data_V1.R)
- V2: the script reads raw `;`-delimited CSVs from `data/V2/raw/` (it loops over list indices `8:14`) and writes `data/V2/occupancy_2022.rds` and `data/V2/occupancy_2022.csv`. The raw columns are `TS`, `ID PDC local`, `Adresse station`, `Code INSEE commune` and `Statut du point de recharge`, renamed to `date`, `station`, `address`, `postcode` and `status`. Statuses are translated, for example "Disponible" to "Available", "Occupé (en charge)" to "Charging", "Supprimé" to "Deleted". This script has no traffic or weather handling — [prep_data_2022_V2.R](https://gitlab.com/smarter-mobility-data-challenge/additional_materials/-/raw/main/scripts/prep_data_2022_V2.R)
- The DMLR paper says: "Two more complete datasets using new features and spanning from July 2020 to July 2022 are available at doi.org/10.5281/zenodo.8280566 and at gitlab.com/smarter-mobility-data-challenge/additional_materials. A primary analysis is presented in the supplementary material." — [DMLR 2024 PDF, Conclusion](https://data.mlr.press/assets/pdf/v01-16.pdf)
- The original challenge data is 91 Belib' stations with 3 plugs each, at 15-minute resolution. Training runs 2020-07-03 00:00 to 2021-02-18 23:45 CET and test 2021-02-19 to 2021-03-10 23:45 CET. Targets are Available, Charging, Passive and Other. That data sits in the separate `tutorials` repo under ODbL — [arXiv HTML v1](https://arxiv.org/html/2306.06142v1)

### Inferences
- V1 traffic and weather likely cover only the challenge window (2020-07-03 to 2021-03-10), because V1 is the challenge data with features added. The V2 extension to July 2022 appears to be occupancy only: no repo script joins traffic to V2. To get traffic for 2021–2022 you would have to build it yourself.
- `prep_data_2021_V2.R` (not read) probably covers the 2021 part of V2.

### Gaps
- I did not see the actual list of files inside `data.zip`. Zenodo offers no preview for a 3.3 GB zip, and I did not download it.
- I did not verify the exact date coverage of `trafic_train.rds` / `trafic_test.rds`, or the number of V2 stations and plugs (V2 is per charging point `ID PDC local`, and the network grew after the TotalEnergies takeover).
- I did not read `prep_data_2021_V2.R`.

## Q2. Is there a traffic file? Source, variables, resolution, how it is matched to stations, coverage

### Takeaway
Yes. V1 ships `data/V1/traffic/trafic_{train,test}.rds`. The column names (`iu_ac`, `t_1h`, `q`, `k`, `etat_trafic`, `etat_barre`) are exactly those of the Paris "comptages routiers permanents" loop-counter dataset, so the data is hourly flow and occupancy from the city's permanent sensors. Each EV station is matched to its **single nearest sensor arc by haversine distance, with no radius limit**. The hourly values are joined on exact timestamps to the 15-minute occupancy rows and the gaps are interpolated.

### Cited Findings
- The script reads `traffic = readRDS('data/V1/traffic/trafic_test.rds')` (the train version is commented out). It uses the columns `iu_ac`, `Latitude`, `Longitude`, `t_1h`, `q`, `k`, `etat_trafic` and `etat_barre` — [prep_data_V1.R](https://gitlab.com/smarter-mobility-data-challenge/additional_materials/-/raw/main/scripts/prep_data_V1.R)
- Matching:
  - The sensor list is built with `traf_stations = traffic %>% select(iu_ac, Latitude, Longitude) %>% distinct(iu_ac,.keep_all=TRUE)`.
  - EV station coordinates are the mean Latitude and Longitude per `Station`.
  - `get_closest_station` keeps, for each station, the `iu_ac` with the smallest haversine distance (`radius <- 6371` km). It starts from `dist = 1000`, which is an initial cap and not a search radius.
  - Unmatched sensors are dropped with `na.omit()`.

  — [prep_data_V1.R](https://gitlab.com/smarter-mobility-data-challenge/additional_materials/-/raw/main/scripts/prep_data_V1.R)
- Temporal join: `left_join(tm_final, traffic_final %>% select(-Latitude,-Longitude), by=c('date'='t_1h','Station'='Station'))`. Per station, `q`, `k`, `etat_trafic` and `etat_barre` are then filled with `na.approx` followed by `na.locf` in both directions; `etat_*` values are rounded. Nothing is resampled — [prep_data_V1.R](https://gitlab.com/smarter-mobility-data-challenge/additional_materials/-/raw/main/scripts/prep_data_V1.R)
- Output columns of `merged_{train,test}.csv`:
  - the occupancy columns and `Station`
  - weather: `tmpf`, `relh`, `sknt`, `vsby`
  - traffic: `iu_ac`, `q`, `k`, `traffic_state` (renamed from `etat_trafic`) and `traffic_stopped` (renamed from `etat_barre`)

  — [prep_data_V1.R](https://gitlab.com/smarter-mobility-data-challenge/additional_materials/-/raw/main/scripts/prep_data_V1.R)
- Variable meanings in the Paris source:
  - `q` = "Débit horaire", the number of vehicles counted in the hour.
  - `k` = "Taux d'occupation", the percentage of the hour the measuring station was occupied by vehicles.
  - `etat_trafic`: 0 unknown, 1 free-flowing, 2 near-saturated, 3 saturated, 4 blocked.
  - `etat_barre`: 0 unknown, 1 open, 2 closed, 3 invalid.
  - `t_1h` = hourly timestamp marking the end of the counting period.

  — [opendata.paris.fr API: comptages-routiers-permanents](https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/comptages-routiers-permanents)
- Weather: the script keeps `valid, tmpf, relh, sknt, vsby`, averages per `valid` timestamp, joins on exact timestamp and interpolates. The source is not named in the code — [prep_data_V1.R](https://gitlab.com/smarter-mobility-data-challenge/additional_materials/-/raw/main/scripts/prep_data_V1.R)
- Use in the benchmark: `scripts/benchmark.py` reads `merged_train.csv` and `merged_test.csv`. Its active station features are `['Station','tod','dow','area','trend','Latitude','Longitude']`. The exogenous list `['tmpf','relh','sknt','vsby','traffic_state','traffic_stopped']` appears only commented out, and `q` and `k` are never referenced. The script reports no scores — [benchmark.py](https://gitlab.com/smarter-mobility-data-challenge/additional_materials/-/raw/main/scripts/benchmark.py)

### Inferences
- The source is almost certainly the opendata.paris.fr permanent loop counters: the field names `iu_ac`, `t_1h`, `q`, `k`, `etat_trafic` and `etat_barre` match exactly. The Zenodo description also says the data came from "the Paris Data open data platform".
- The weather columns `valid`, `tmpf` (°F), `relh`, `sknt` (knots) and `vsby` (miles) match the METAR/ASOS export format of the Iowa Environmental Mesonet. A Paris-area airport station is likely, but **this is unverified**.
- There are two quality caveats for reuse:
  - **Alignment:** `t_1h` marks the *end* of the hour, and the join is on exact timestamps. The traffic value stamped HH:00 is therefore the flow for (HH-1):00 to HH:00. The :15, :30 and :45 rows are linearly interpolated toward the *next* hour's value, which leaks up to 45 minutes of future traffic into the feature.
  - **Single nearest arc:** with no distance cap, some stations may be paired with a distant or unrepresentative arc.
- Using a single arc per station is cruder than a radius-based aggregation such as the project's own `traffic_radius_selection.csv` approach.
- **Licence:** the Paris traffic data is ODbL. Zenodo republishes derived traffic under CC BY 4.0. This is a possible share-alike mismatch, so cite ODbL for any traffic features you build yourself.

### Gaps
- I could not verify the actual number of distinct `iu_ac` matched (at most 91) or the distribution of station-to-sensor distances without the zip.
- I could not verify whether the V1 traffic files were filtered in advance to arcs near stations or contain all of Paris.

## Q3. What does Supplementary §4 of arXiv 2306.06142 / DMLR 2024 say about traffic and weather?

### Takeaway
The main paper only *points to* Supplementary §4 as "a first attempt" at adding traffic and weather. The supplementary document itself is not included in the arXiv v1 HTML or the DMLR PDF, and I could not retrieve it. **No result on whether traffic helps was found in any accessible source.**

### Cited Findings
- From the DMLR paper's Limitations section: "Numerous covariates, such as mobility and traffic information, meteorological data, and vehicle characteristics, could be included. In a forthcoming release of the dataset, in addition to extending the observation period, we intend to incorporate traffic and meteorological data. A first attempt is proposed in the Section 4 of the supplementary material." — [DMLR 2024 PDF](https://data.mlr.press/assets/pdf/v01-16.pdf)
- The supplementary is a separate document. The paper describes it as covering "Belib's pricing and park history in Section 1, a detailed data description … in Section 2, … winning strategies … in Section 3, future perspectives about new datasets and benchmarks in Section 4 and a Datasheet in Section 5" — [DMLR 2024 PDF](https://data.mlr.press/assets/pdf/v01-16.pdf)
- The only exogenous-feature result in the main text concerns calendar features: "the addition of relevant exogenous features, such as the national holidays calendar, significantly improved the results" — [DMLR 2024 PDF](https://data.mlr.press/assets/pdf/v01-16.pdf); [arXiv HTML v1](https://arxiv.org/html/2306.06142v1)
- The arXiv v1 HTML has no appendix. The DMLR version is "Journal of Data-centric Machine Learning Research, 16:1-27, 2024" — [arXiv abs](https://arxiv.org/abs/2306.06142)
- The repo contains CatBoost submissions `all_variables_{150,300}_iter.zip` and `temporal_variables_300_iter.zip`, which look like a with/without-exogenous comparison. The README reports no scores — [GitLab API tree](https://gitlab.com/api/v4/projects/48742967/repository/tree?recursive=true&per_page=100); [README](https://gitlab.com/smarter-mobility-data-challenge/additional_materials/-/raw/main/README.md)

### Inferences
- Supplementary §4 most likely presents the V1 CatBoost comparison: all variables versus temporal variables. The scores may be in `submissions/res/{station,area,global}.csv`, which I did not read.

### Gaps
- **I could not obtain the supplementary PDF.** The guessed URLs `data.mlr.press/assets/pdf/v01-16-supp.pdf`, `…-supplementary.pdf` and `assets/supp/v01-16.pdf` all returned 404. The OpenReview/DMLR submission page is a possible next place to look.
- Whether traffic helps remains **unverified**. Next steps would be `submissions/res/*.csv` or running `scripts/score.py` on the three submission zips.

## Q4. The Paris traffic archive: real-time and historical datasets

### Takeaway
Both datasets exist and match the description. Data is hourly `q` (flow) and `k` (occupancy %) for "more than 3,000" road arcs measured by electromagnetic loops. The rolling dataset covers 13 months up to the previous day. The historical dataset has yearly zips from 2010 to 2025. The 2020 and 2021 zips download (HTTP 200, about 226 MB and 237 MB). The licence is **ODbL**, not Etalab or CC BY.

### Cited Findings
- `comptages-routiers-permanents`, titled "Comptage routier - Données trafic issues des capteurs permanents":
  - rolling 13 months up to D-1; mostly electromagnetic loops; "plus de 3000 tronçons de voies"
  - hourly `q` (Débit horaire) and `k` (Taux d'occupation); ODbL; 28,976,208 records; modified 2026-11-17
  - fields: `iu_ac`, `libelle`, `t_1h`, `q`, `k`, `etat_trafic`, `iu_nd_amont`, `libelle_nd_amont`, `iu_nd_aval`, `libelle_nd_aval`, `etat_barre`, `date_debut`, `date_fin`, `geo_point_2d`, `geo_shape`

  — [opendata.paris.fr API](https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/comptages-routiers-permanents)
- `comptages-routiers-permanents-historique`, titled "Comptage routier - Historique - Données trafic issues des capteurs permanents":
  - covers "depuis 2010 jusqu'à l'année A-1"; publisher Direction de la Voirie et des Déplacements, Ville de Paris; ODbL; created 2019-12-20; modified 2026-02-16
  - holds no API records (`records_count: 0`); the data is in zip attachments `opendata_txt_YYYY.zip` for 2010–2019 and 2022–2025, plus 2020 and 2021 (2025 is listed twice)
  - hourly; each timestamp is the end of the hour in Paris time (e.g. "2019-01-01 01:00:00" covers 00:00–01:00)
  - field definitions are in the notice PDF `notice_donnes_trafic_capteurs_permanents_version_20190607`

  — [opendata.paris.fr API](https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/comptages-routiers-permanents-historique)
- Download check (curl HEAD, 2026-11-20):
  - [`opendata_txt_2020.zip`](https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/comptages-routiers-permanents-historique/attachments/opendata_txt_2020_zip): HTTP 200, `application/zip`, 225,803,285 bytes
  - [`opendata_txt_2021.zip`](https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/comptages-routiers-permanents-historique/attachments/opendata_txt_2021_zip): HTTP 200, `application/zip`, 236,605,849 bytes
  - [notice PDF](https://opendata.paris.fr/api/explore/v2.1/catalog/datasets/comptages-routiers-permanents-historique/attachments/notice_donnes_trafic_capteurs_permanents_version_20190607_pdf): HTTP 200, 578,977 bytes

### Inferences
- 28,976,208 records over 13 months (about 9,500 hours) works out to roughly 3,050 arcs. This is consistent with "plus de 3000".
- Sensor coordinates and geometry: the rolling dataset carries `geo_point_2d` and `geo_shape` per `iu_ac`. The yearly historical `.txt` files may not include geometry. If so, arc locations would have to be joined from the rolling dataset or the separate "référentiel géographique" arc dataset. This is **unverified** because I did not open the zips.
- Because the timestamp marks the end of the hour, shift `t_1h` back by one hour before joining traffic to occupancy, to avoid leakage.

### Gaps
- I did not verify the column layout inside the yearly `.txt` files (separator, and whether `libelle` or geometry is present), the exact arc count per year, or 2020–2021 data completeness. COVID lockdowns and sensor outages are likely to affect coverage.

## Q5. Any researcher-archived Belib' status history beyond 2021?

### Takeaway
Yes. The Zenodo V2 data itself extends Belib' occupancy to **July 2022**, according to the DMLR paper, as raw per-charging-point status rows. One search turned up no other GitHub or Kaggle archive. The official Belib' feed on data.gouv.fr / opendata.paris.fr is real-time only.

### Cited Findings
- "Two more complete datasets using new features and spanning from July 2020 to July 2022 are available at doi.org/10.5281/zenodo.8280566" — [DMLR 2024 PDF](https://data.mlr.press/assets/pdf/v01-16.pdf)
- The V2 scripts `prep_data_2021_V2.R` and `prep_data_2022_V2.R` process raw Paris open-data exports. Columns are `TS`, `ID PDC local`, `Adresse station`, `Code INSEE commune` and `Statut du point de recharge`. Output is `data/V2/occupancy_2022.{rds,csv}` — [prep_data_2022_V2.R](https://gitlab.com/smarter-mobility-data-challenge/additional_materials/-/raw/main/scripts/prep_data_2022_V2.R)
- The official dataset "Belib' - Points de recharge pour véhicules électriques - Disponibilité temps réel" is a live feed. Only Belib' points are supervised and provide real-time availability — [data.gouv.fr](https://www.data.gouv.fr/datasets/belib-points-de-recharge-pour-vehicules-electriques-disponibilite-temps-reel)
- The challenge itself ran on CodaLab from 2022-10-03 to 2022-12-05 — [DMLR 2024 PDF](https://data.mlr.press/assets/pdf/v01-16.pdf); [CodaLab](https://codalab.lisn.upsaclay.fr/competitions/7192)

### Inferences
- V2 is the best route to a longer Belib' period (about 2 years). It needs your own cleaning: per charging point, irregular `TS`, status translation, and a network that changed after the 2021 TotalEnergies takeover. Traffic for 2021-03 to 2022-07 would come from the 2021 and 2022 Paris historical zips, which are both listed.

### Gaps
- The search was limited to one query. I found no independent GitHub or Kaggle archive of Belib' status after 2021, and it is unclear whether one exists.
- I did not verify V2's exact start and end timestamps, sampling interval, or station count.
