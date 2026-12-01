# EV charging availability + road traffic dataset pairs: UK, Ireland, Nordics

Scope: publicly accessible HISTORICAL archives of (1) EV charger status or session logs (from which occupancy can be rebuilt) and (2) road traffic (flow, speed, travel time) for the same area and an overlapping period, usable for a spatio-temporal GNN predicting 15–60 min availability / "becomes full" events.

Overall bottom line: I found **no ready-made UK or Nordic public dataset that pairs per-connector availability with traffic**, and no paper that combines the two for these countries. The pairs that could work are ones you assemble yourself: council or network session logs (Dundee, Perth & Kinross, ChargePlace Scotland, Leeds, DfT 2017), paired with a separate traffic archive. Only England (National Highways WebTRIS / the 15-min journey-time dataset) and Norway (Statens vegvesen hourly API) clearly have public, long historical traffic archives. Scotland's local and trunk-road counters are not openly archived at sub-daily resolution as far as I could verify. Ireland, Denmark, Sweden and Finland were not covered in depth (see Gaps).

---

## 1. Dundee and Perth & Kinross (Scotland): charging data contents, and Scottish traffic for the same area and period

### Takeaway
Dundee's 2017–2018 session logs (57 charge points, three quarterly files) are the dataset behind AST-GIN and an LSTM occupancy paper. They are session logs (start/end time per connector), not status feeds. Perth & Kinross sessions for Sept 2018–Aug 2019 are mirrored on IEEE DataPort (CC BY 4.0, subscription to download). Neither has a verified matching Scottish traffic archive at sub-daily resolution. DfT counts in Scotland are mostly annual AADF or 12-hour manual counts, and Transport Scotland's roughly 1,500 automatic counters are not openly archived online as far as I found. So **Dundee and P&K are weak candidates for a charging + traffic pair**.

### Cited Findings
**Dundee charging data**
- AST-GIN (Luo et al., Sensors 2023, 23(4):1975) cites its source as `https://data.dundeecity.gov.uk/dataset/ev-charging-data` (accessed 10 Oct 2022). It lists three periods: 01/09/17–01/12/17, 02/12/17–02/03/18 and 05/03/18–05/06/18, and used only the last. — [AST-GIN, PMC9966234](https://pmc.ncbi.nlm.nih.gov/articles/PMC9966234/)
- AST-GIN counts "57 charging points in Dundee" (40 slow, 8 fast, 9 rapid) and 16,773 sessions in the Mar–Jun 2018 file (5,894 slow, 1,416 fast, 9,463 rapid). The fields are charging point ID, connector ID, start and end time, energy consumed, location and charger type. — [AST-GIN, PMC9966234](https://pmc.ncbi.nlm.nih.gov/articles/PMC9966234/)
- AST-GIN defines availability as 1 − (used connectors / all connectors) at a **30-minute** step and predicts 30/60/90/120 min ahead. Its external attributes are hourly weather (5 categories) and static POI. **It uses no traffic data**; traffic appears only in the introduction. — [AST-GIN, PMC9966234](https://pmc.ncbi.nlm.nih.gov/articles/PMC9966234/)
- An earlier hybrid-LSTM occupancy paper used the Dundee open-data sessions from 5 Mar to 4 Jun 2018 (91 days). It found rapid chargers had the most irregular occupancy. — [arXiv 2106.04986](https://arxiv.org/pdf/2106.04986)
- A 2021 spatio-temporal GCN demand-forecasting paper lists Dundee alongside Palo Alto and Boulder as public datasets. — [arXiv 2106.10940](https://arxiv.org/pdf/2106.10940)
- Dundee's portal now runs on ArcGIS Hub. Newer files exist, such as "Public EV Charge Point Usage Dundee City Council Jan2025 to Aug2025" (created 24 Sep 2025) and annual 2022 and 2023 files. A mirror lists the licence as "No licence"; it is unverified on the primary page. — [Open Data Scotland mirror (jkan)](https://jkan.pages.dev/datasets/dundee+city+council-public+ev+charge+point+usage+dundee+city+council+jan2025+to+aug2025/); [2022 file mirror](https://jkan.pages.dev/datasets/dundee+city+council-public+ev+charge+point+usage+dundee+city+council+2022/); [2023 file mirror](https://jkan.pages.dev/datasets/dundee+city+council-public+ev+charge+point+usage+dundee+city+council+2023/)
- Press reported 31,112 sessions since the start of 2017. The busiest point was the Clepington Road depot (5,958 uses). — [The Courier](https://thecourier.co.uk/fp/news/dundee/613727/council-on-point-with-charging-stations)
- Dundee has since moved from ChargePlace Scotland to the eVolt back office. Expect a format or ID break between eras. — [TransportXtra](https://www.transportxtra.com/publications/parking-review/news/79867/dundee-migrates-from-chargeplace-scotland-to-evolt)

**Perth & Kinross charging data**
- An IEEE DataPort record, "Perth and Kinross Council charging station usage data" (DOI 10.21227/3dbt-2v65), holds the file "EV Charge Station Use Sept 2018 to Aug 2019" (about 1.89 MB). It contains anonymous per-session data from the council's ChargePlace Scotland chargers. Licence CC BY 4.0, but downloading needs an IEEE DataPort subscription. Uploaded 13 Jan 2025 by a third party, not the council. — [IEEE DataPort](https://ieee-dataport.org/documents/perth-and-kinross-council-charging-station-usage-data)
- P&K also publishes a static charge-point location layer (updated 2023). — [data.gov.uk](https://www.data.gov.uk/dataset/b87965ec-1ab9-4c38-836b-b77729961a86/perth-kinross-electric-vehicle-charging-points)

**Scottish traffic data**
- DfT's roadtraffic.dft.gov.uk offers bulk CSV/JSON/API for Scotland: raw counts (314,544 records) and AADF. Its manual counts are 12-hour weekday counts. It also states that Transport Scotland operates over 1,500 automatic traffic counters on motorways and A roads. — [DfT road traffic, Scotland](https://roadtraffic.dft.gov.uk/regions/3); [DfT FAQ](https://roadtraffic.dft.gov.uk/frequently-asked-questions)
- Transport Scotland's "Road Network and Traffic" dataset on data.gov.scot runs 2003–2024, is updated annually and uses OGL. It holds annual statistics, not time series. — [data.gov.scot](https://data.gov.scot/dataset/road_network_and_traffic/resource/ca07caf3-4762-4919-968c-ef2bf2a7f1c9)
- Transport Scotland published "Monitored Automatic Traffic Counter data" spreadsheets weekly during COVID (2020 only). — [Transport Scotland, 31 May 2020](https://www.transportscotland.gov.uk/publication/monitored-automatic-traffic-counter-data-as-of-31-may-2020)
- Site-level automatic counter data has been released on request under FOI/EIR, for example counts on the B9001 and B9170. — [gov.scot EIR release](https://www.gov.scot/publications/foi-19-01142/)

### Inferences
- For Dundee 2017–2018 (sessions) and P&K 2018–2019, the only public traffic sources found are annual AADF or manual counts. These cannot drive a 15–60 min GNN. The realistic route is an EIR request to Transport Scotland for 15-min or hourly ATC data. Dundee's A90 Kingsway and P&K's M90/A9 trunk roads are where automatic counters would sit, but I did not verify any specific site IDs.
- Dundee is small (57 points, 3-month files with gaps between them). This limits GNN training. It has been the standard benchmark mainly because it is open, not because it is rich.
- Session logs let you rebuild occupancy per connector at any resolution (including 15 min). But sessions missing an end time, and idle-but-plugged time, will bias "becomes full" labels.

### Gaps
- I could not open the primary Dundee portal page (it returned only a title), so the licence and the current availability of the 2017–2018 files are unverified.
- I could not confirm the claimed P&K 2016–2019 range or a council-hosted source (data.pkc.gov.uk). Only the Sept 2018–Aug 2019 file was verified.
- I found no Traffic Scotland or Transport Scotland online archive of historical 15-min or hourly counter data, and could not verify the NRTDB name or how to access it.
- I found no paper combining Dundee or P&K charging with traffic data.

---

## 2. Scotland-wide: ChargePlace Scotland sessions (2022–2025)

### Takeaway
The largest open UK session archive is ChargePlace Scotland (CPS). Monthly session data from Oct 2022 is downloadable, and a processed Oct 2022–Apr 2025 version is on Zenodo. It is session-level, which is good for rebuilding occupancy, but Scotland lacks an open sub-daily traffic archive (Section 1). It would pair with traffic only via an EIR request or a commercial or probe-traffic source.

### Cited Findings
- A Scottish Government FOI reply says CPS data from 1 Oct 2022 onward can be viewed and downloaded on the CPS website ("Monthly Charge Point Performance"). — [gov.scot FOI](https://www.gov.scot/publications/foi-202100265877/); [CPS network performance](https://chargeplacescotland.org/network-performance-2)
- A University of Strathclyde dataset covers CPS public network sessions from Oct 2022 to Mar 2024. Fields include start time, CP ID, energy, local authority and amount paid. — [Strathclyde Pure](https://pureportal.strath.ac.uk/en/datasets/scottish-public-electric-vehicle-charging-chargeplace-scotland-oc/)
- arXiv 2604.19841 releases a processed CPS benchmark (Oct 2022–Apr 2025) on Zenodo (record 18727698). Fields are start/end timestamps, duration, kWh, local authority, CPID, power class and postcode. It removes months with reporting failures (Oct 2022, Mar and Jun 2023, early 2024). The Glasgow subset has 96 CPIDs and 104,041 sessions. It uses weather covariates and **no traffic**, and names no data licence. — [arXiv 2604.19841](https://arxiv.org/html/2604.19841); [Zenodo 18727698](https://zenodo.org/records/18727698)
- A related paper on charger location and use in Scotland (Davies et al., WEVJ 2024) supplies charger metadata. — [Strathprints 91516](https://strathprints.strath.ac.uk/91516)
- A 2025 Strathclyde paper uses a GNN for equitable charger placement and mentions traffic patterns. I did not confirm its traffic source. — [Strathprints 92529](https://strathprints.strath.ac.uk/id/eprint/92529)

### Inferences
- CPS 2022–2025 has many more stations than Dundee, so it gives a usable graph. The Glasgow and Edinburgh subsets would be the natural targets if an EIR request yields hourly or 15-min ATC data for the M8/M74/M90/A720 corridors.

### Gaps
- The licence of the CPS monthly downloads is unverified.
- Whether the CPS data has connector-level IDs (needed for "full" events) is unverified.

---

## 3. UK national (England, Wales, Northern Ireland): charging status and session sources, traffic archives, overlapping pairs

### Takeaway
England has the best open traffic archive in scope. National Highways WebTRIS covers MIDAS, TAME and TMU sites on the strategic road network, free with no API key. A separate 15-minute journey-time/speed/flow dataset for all motorways and A roads that National Highways manages runs from April 2015. But **historical public charger status does not exist as an archive**. The Public Charge Point Regulations 2023 require only live OCPI status (since Nov 2024), with no archive requirement. Usable session archives from the time WebTRIS was operating are mostly 2017-era (DfT Electric Chargepoint Analysis 2017; Leeds City Council 2017–2018).

### Cited Findings
**Charging**
- The Public Charge Point Regulations 2023 (SI 2023/1168) came into force on 24 Nov 2023. Operators must publish free, open, machine-readable availability data via OCPI, with EVSE status updated within 30 s of a change. Real-time OCPI was due by 24 Nov 2024. — [legislation.gov.uk Part 4](https://www.legislation.gov.uk/en/uksi/2023/1168/part/4/made); [CMS summary](https://cms.law/en/gbr/legal-updates/uk-government-announces-new-regulations-for-the-public-ev-charging-network)
- I found no mandated public historical status archive. A University of Southampton paper only *recommends* that historical datasets be made available for research. — [Southampton (Arcanjo)](https://www.southampton.ac.uk/leaf_content/uploads/data_ai_energy_system_ii_arcanjo.pdf)
- "Electric Chargepoint Analysis 2017: Public Sector Fasts" covers OLEV-funded public-sector fast chargepoints across the UK in 2017. It provides a raw CSV (11.3 MB) and a CSV of anomalous records, under OGL v3.0. — [GOV.UK](https://www.gov.uk/government/statistics/electric-chargepoint-analysis-2017-public-sector-fasts)
- DfT's notes say events missing StartTime or EndTime were removed. A domestic chargepoint dataset for 2017 also exists. — [DfT notes and definitions](https://assets.publishing.service.gov.uk/media/60996850d3bf7f288f04e436/electric-chargepoint-analysis-notes-and-definitions.pdf); [Domestics](https://www.gov.uk/government/statistics/electric-chargepoint-analysis-2017-domestics)
- Leeds City Council publishes 2017 chargepoint use CSVs, for example "2017 EVCP use Q3 and Q4.csv". Columns: Charging event, User ID, CP ID, Connector, Start Date, Start Time, End Date, End Time, Total kWh, Site, Model. — [data.gov.uk preview](https://www.data.gov.uk/dataset/5bb5c097-0e2f-42a3-8aee-1c0189a39082/electric-vehicle-chargepoints-operated-by-leeds-city-council1/datafile/d66c0d1a-ff90-44bd-87af-74e99fd30a9c/preview); [CKAN resource](https://ckan.publishing.service.gov.uk/dataset/electric-vehicle-chargepoints-operated-by-leeds-city-council1/resource/82b46dd3-6791-467c-83c1-df1daa1d7623)

**Traffic**
- WebTRIS API: free, no registration or API key. Endpoints include sites, daily and monthly reports, areas, site types and data quality. Batch reports are capped at 30 sites. — [WebTRIS Swagger](https://webtris.nationalhighways.co.uk/api/swagger/ui/index); [WebTRIS FAQ](https://webtris.highwaysengland.co.uk/Home/Faqs)
- Motorway sites are mainly MIDAS inductive loops; other types are TMU, TAME and TRADS Legacy. Data is uploaded about a month after collection. — [WebTRIS FAQ via search](https://webtris.highwaysengland.co.uk/Home/Faqs); [DfT Find Transport Data](https://findtransportdata.dft.gov.uk/dataset/webtris-traffic-flow-api)
- WebTRIS currently shows a notice that **data updates are paused**, while all historic data up to the pause stays accessible. National Highways also notes a service interruption around July 2026 and says publication will continue. — [WebTRIS home](https://webtris.nationalhighways.co.uk/); [National Highways notice](https://nationalhighways.co.uk/help-centre/webtris-service-interruption/)
- "Highways England network journey time and traffic flow data" gives average journey time, speed and flow per 15-minute period on the strategic road network. It starts April 2015 and covers all motorways and A roads managed by Highways England. — [data.gov.uk](https://www.data.gov.uk/dataset/9562c512-4a0b-45ee-b6ad-afc0f99b841f/highways-england-network-journey-time-and-traffic-flow-data)
- Minute-level MIDAS data exists for single sites, for example M1 J37 (flow, lane speed, headway) on Data Mill North. — [Data Mill North](https://datamillnorth.org/dataset/m1-junction-37-traffic-flow)

### Inferences
- **Candidate pair A: Leeds 2017 sessions + WebTRIS / 15-min journey-time data, 2017.** The time overlap is very likely (the WebTRIS examples show 2015–2017 ranges). However, the strategic road network (M1, M62, A1(M), A64) carries mostly inter-urban traffic, and the council chargers are urban. Expect weak spatial coupling unless chargers sit near SRN junctions.
- **Candidate pair B: DfT 2017 public-sector fast sessions + WebTRIS 2017.** Usefulness depends on whether the CSV has charger locations or at least local-authority codes. This is unverified (see Gaps).
- **Live-collection option:** since Nov 2024, UK operators publish open OCPI status feeds, and WebTRIS has historic flow. A researcher could start logging OCPI status now, but this yields a new dataset, not a historical one.
- Note that WebTRIS's own "daily" report is commonly understood to contain 15-minute rows (flow by vehicle length class, average speed). This is my background knowledge and was **not confirmed** from a primary page in this session; the 15-min period is confirmed only for the separate journey-time dataset.

### Gaps
- I did not verify a public archive for Zap-Map, Open Charge Map status history, the National Chargepoint Registry status field (NCR is understood to be static), Electric Nation, UKPN/SSEN/WPD trials, Milton Keynes, or Westminster/TfL/Source London session data. None turned up in the searches done; not found ≠ does not exist.
- I did not check TfL SCOOT/detector historical archive access or the London Datastore.
- Whether the DfT 2017 CSVs include location fields is unverified (the GOV.UK page does not say).
- The current Leeds data.gov.uk dataset page returned 404, so its full date range and licence are unverified; only the 2017 Q3/Q4 resource preview was confirmed.

---

## 4. Norway: Statens vegvesen traffic + Norwegian charging data

### Takeaway
Norway has the strongest open traffic archive in scope: the Statens vegvesen Traffic Data API (GraphQL), hourly volumes, with the current system's counters online since Nov 2014, under the NLOD open licence. But public **station availability history is not archived**. NOBIL provides static data plus partial real-time status via a keyed API, with no history found. The open charging session data found is **residential** (Risvollan housing cooperative, Trondheim, Dec 2018–Jan 2020, plus a 12-location extension). This suits demand studies, not public "becomes full" prediction.

### Cited Findings
- Traffic Data API at `https://trafikkdata-api.atlas.vegvesen.no/`, docs at `trafikkdata.atlas.vegvesen.no/#/om-api`. Open licence (NLOD), updated hourly. Covers state and county roads plus some municipal roads. — [dataut.vegvesen.no](https://dataut.vegvesen.no/en/dataset/trafikkdata/resource/968a10a7-f704-4cd7-9795-de69e8cad2bc); [data.norge.no](https://data.norge.no/en/datasets/7ab63208-d84b-36e9-a7bf-112437867171)
- The first registration equipment in the current system went live for motor vehicles in Nov 2014 (bicycles Jul 2015). — [data.norge.no dataset page](https://data.norge.no/en/datasets/396c112c-682a-45d7-b8aa-293ab1bc7973)
- A community GraphQL example queries `trafficData` by registration point ID over a from/to range and returns hourly volumes with cursor pagination. Unofficial. — [GitHub gist](https://gist.github.com/torgeir/32b665a14fcbbc74db8789e7fd60c61f)
- NOBIL: free API (registration and key, Creative Commons terms). Real-time status exists only for stations whose operators connect. I found no historical status archive. — [OSM wiki: Nordic import](https://wiki.OpenStreetMap.org/wiki/Import/Catalogue/Nordic_Charging_Station_Import); [RVO IDACS deliverable](https://english.rvo.nl/sites/default/files/2023-07/20220630_IDACSActivity_2_Deliverable_2.2.6.pdf)
- Statistics Norway notes that some operators stopped reporting updated data to NOBIL, so NOBIL's coverage is incomplete. — [SSB table 14725](https://www.ssb.no/en/statbank1/table/14725/)
- Sørensen et al. (Data in Brief 2021): 6,878 residential charging sessions from 97 user IDs, Dec 2018–Jan 2020, at Risvollan, Trondheim. Mendeley DOI 10.17632/jbks2rcwyj.1. Includes hourly loads and idle capacity for private and shared charge points. A 2024 extension has more than 35,000 sessions from 267 user IDs across 12 Norwegian locations. — [PMC8134705](https://pmc.ncbi.nlm.nih.gov/articles/PMC8134705); [DOAJ Data in Brief Dec 2024](https://doaj.org/article/2135814bed834ace9bbff57c4f0f0e14)

### Inferences
- **Candidate pair C: Risvollan/Trondheim sessions (Dec 2018–Jan 2020) + trafikkdata hourly counts at Trondheim points in the same period.** The time overlap is certain because trafikkdata runs from 2014. But the chargers are private or shared residential points behind a housing cooperative, a single site. So there is no multi-station public graph, and traffic gives hourly, not 15-min, resolution. Weak for the target task.
- Norway would become strong only if NOBIL status were logged going forward, or a CPO (for example Mer, Fortum/Recharge, Tesla) shared history. None was found publicly.

### Gaps
- Whether the trafikkdata API gives sub-hourly (15-min) data publicly is unverified. Only hourly was confirmed.
- I found no public Norwegian session or status archive for *public* stations. The Elbil association data was not checked.

---

## 5. Denmark, Sweden, Finland, Ireland

### Takeaway
I found only Danish **residential** charging datasets on DTU Data (2022–2023, about 5,534 residential chargers, plus residential profile percentiles). I found no public availability archive, no verified pairing with Vejdirektoratet traffic data, and no Sweden, Finland or Ireland candidates within the search budget.

### Cited Findings
- DTU Data: "EV charging behaviour in Denmark 2022–2023", based on 5,534 residential chargers. — [data.dtu.dk](https://data.dtu.dk/articles/dataset/EV_charging_behaviour_in_Denmark_2022_-_2023/25407898)
- DTU Data: "Danish Residential EV Charging Profiles for Distribution Grid Planning" — percentile load profiles from about 3,500 residential chargers of a large Danish CPO. Raw sessions are not described as released. — [data.dtu.dk](https://data.dtu.dk/articles/dataset/Danish_Residential_Electric_Vehicle_Charging_Profiles_for_Distribution_Grid_Planning_and_Design/25348213)
- Clever (Denmark's largest CPO) appears only in commercial location datasets. I found no open session or status archive from Clever. — [Geolocet listing](https://geolocet.com/products/denmark-clever-ev)
- Commercial utilisation data exists (EVSE Insights, daily utilisation, US/EU), but it is paid and its country coverage is unverified. — [Datarade](https://datarade.ai/data-providers/evse-insights/profile)

### Inferences
- Danish residential data is aggregated or private-charger data. It cannot model public station "becomes full" events.

### Gaps
- Vejdirektoratet / Mastra traffic archive access, Copenhagen city traffic counts, Swedish Trafikverket and Finnish Fintraffic/Digitraffic historical traffic (Digitraffic TMS has open raw data, from background knowledge, not verified here), Irish TII traffic counters, and Irish ESB eCars data were **not researched** within the tool budget.

---

## 6. Prior papers combining these charging datasets with traffic data

### Takeaway
I found none for the UK or Nordics. Dundee-based GNN and LSTM papers use weather and POI only, and the Scottish CPS benchmark uses weather only. Charging + traffic GNN pairs in the literature are Chinese (Shenzhen ST-EVCDP) or US.

### Cited Findings
- AST-GIN (Dundee): weather + POI, no traffic. — [PMC9966234](https://pmc.ncbi.nlm.nih.gov/articles/PMC9966234/)
- CPS Scottish benchmark: weather covariates, no traffic. — [arXiv 2604.19841](https://arxiv.org/html/2604.19841)
- ST-EVCDP (Shenzhen) pairs charging occupancy with a traffic-zone graph. A newer version has 1,682 stations, hourly, Sep 2022–Sep 2023. — [Gitee ST-EVCDP](https://gitee.com/zhimintu/ST-EVCDP); [arXiv 2309.05259](https://arxiv.org/pdf/2309.05259)
- Contra Costa County (CA) study used about 130 stations' utilisation together with traffic flows (non-graph models). Tennessee TW-GCN combines traffic and weather for charging demand. — [UCR paper](https://intra.ece.ucr.edu/~nyu/papers/2021-ST-Forecasting-EV-CS.pdf); [TAMU slide deck](https://katedavis.engr.tamu.edu/wp-content/uploads/sites/180/2024/02/SGRE_TAMUQ_by_Shahriar.pdf)

### Inferences
- Pairing Dundee or CPS with any traffic source would itself be new for UK data. The bottleneck is Scottish traffic access, not charging data.

### Gaps
- The Google Scholar search was limited. A deeper search for "WebTRIS" + "charging" or "trafikkdata" + "charging" may find grid-side papers I missed.

---

## Summary table of candidate pairs

| # | Area | Charging (type, period) | Traffic (type, period) | Overlap | Verdict |
|---|------|------------------------|------------------------|---------|---------|
| A | Leeds, England | Leeds CC sessions (connector-level), 2017 | WebTRIS / NH 15-min journey time-speed-flow (SRN), 2015+ | Yes (2017) | Plausible; SRN only near urban chargers |
| B | UK-wide (England) | DfT 2017 public-sector fasts sessions, OGL | WebTRIS / NH 15-min data, 2015+ | Yes (2017) | Depends on location fields (unverified) |
| C | Trondheim, Norway | Risvollan residential sessions, Dec 2018–Jan 2020 | trafikkdata hourly API, 2014+, NLOD | Yes | Residential single site; hourly traffic |
| D | Dundee, Scotland | DCC sessions (57 points), Sep 2017–Jun 2018 (3 files) | Only AADF/manual counts publicly; ATC via EIR | No open sub-daily traffic | Weak unless EIR succeeds |
| E | Perth & Kinross | Sessions Sep 2018–Aug 2019 (IEEE DataPort, CC BY, paywalled) | Same as D | No open sub-daily traffic | Weak |
| F | Scotland (Glasgow etc.) | CPS sessions Oct 2022–Apr 2025 (Zenodo) | Same as D | No open sub-daily traffic | Best Scottish charging data; traffic missing |
| G | England (going forward) | Live OCPI status (mandatory since Nov 2024), self-logged | WebTRIS (updates currently paused) | Only going forward | Not historical |
