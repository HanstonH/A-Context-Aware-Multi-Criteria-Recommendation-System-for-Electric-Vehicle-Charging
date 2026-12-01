# Public EV charging availability/occupancy + road traffic dataset pairs: North America and Australia/New Zealand

Scope note: I looked for historical, publicly accessible pairs of (1) per-station/per-connector charging status or session logs and (2) road traffic data for the same area and an overlapping period, usable for a spatio-temporal GNN that predicts availability 15-60 min ahead. About 35 search/fetch calls. Several portal pages (Boulder, Palo Alto) did not render for the fetch tool, so some details are second-hand and flagged.

**Headline finding:** I found no public North American or Australian dataset that archives connector *status* over time. Every usable public charging source is a *session log*, and occupancy has to be rebuilt from plug-in/plug-out times. I found no public paper that pairs ACN-Data, Palo Alto or Boulder with PeMS or any other traffic feed. The one US paper that combines charging with traffic (TW-GCN, Tennessee) used proprietary ChargePoint data and RITIS traffic data, which needs an access grant.

---

## Q1. California: ACN-Data and Palo Alto with Caltrans PeMS

### Takeaway
California is the strongest public pair in the Americas. ACN-Data (sessions with exact connect/disconnect times, open API with a free token) and Palo Alto (sessions July 2011 to Dec 2020) both overlap in time with the PeMS loop-detector archive (free registration, more than 10 years of history). Both have a weak spatial graph, though. ACN is 3 sites and 112 EVSEs, most of them in two garages. Palo Alto is about 47-48 ports at about 10 locations. PeMS mostly covers freeways. I found no paper that combines either one with PeMS.

### Cited Findings
**ACN-Data (Caltech / PowerFlex)**
- 3 sites, 112 EVSEs in total: Caltech (54 EVSEs in one campus garage; open to the public but mostly used by faculty, staff and students), JPL (50 EVSEs, La Cañada, employees only) and Office 1 (8 EVSEs, Silicon Valley, employees only). — [ACN-Data "About the Dataset"](https://ev.caltech.edu/dataset)
- Each record is one session, with `connectionTime`, `disconnectTime`, `doneChargingTime`, `kWhDelivered`, `stationID`, `spaceID` and optional `userInputs`. A `/ts` endpoint adds `chargingCurrent` and `pilotSignal` time series. — [ACN-Data](https://ev.caltech.edu/dataset)
- Access: web download as JSON, or the REST API `https://ev.caltech.edu/api/v1/sessions/<site_id>`, which needs a free registration to get a token. There is also a Python client in `acnportal`. The page asks users to cite Lee, Li and Low (e-Energy '19) and states no explicit licence. — [ACN-Data](https://ev.caltech.edu/dataset)
- Known issue: web-interface timestamps before 10 Oct 2019 were offset by 7-8 h because of a timezone bug. The API and Python client were not affected. — [ACN-Data](https://ev.caltech.edu/dataset)
- The dataset page does not state the overall date range or whether collection is still ongoing in 2024-2026. — [ACN-Data](https://ev.caltech.edu/dataset)

**Palo Alto (City of Palo Alto)**
- A dataset titled "Electric Vehicle Charging Station Usage (July 2011 - Dec 2020)" is mirrored on ORNL/DOE OpenEnergy Hub. The fetched page showed no fields or licence. — [OpenEnergy Hub](https://openenergyhub.ornl.gov/explore/dataset/electric-vehicle-charging-station-usage-july-2011-dec-2020/)
- One paper reports 259,407 charging events at 48 stations across 10 locations, from 29 Jul 2011 to 31 Dec 2020. — [arXiv 2503.17055](https://arxiv.org/pdf/2503.17055)
- Another paper reports 47 stations, July 2011 to Dec 2020, and 259,415 sessions, aggregated by the authors to 10-minute intervals per station. — [arXiv 2512.17257](https://arxiv.org/html/2512.17257)

**Caltrans PeMS**
- Caltrans says PeMS (http://pems.dot.ca.gov) needs an account application. Registration is free, approval usually takes 1-2 business days, and the archive holds "more than ten years of data". It cites nearly 40,000 detectors. — [Caltrans PeMS Data Source](https://dot.ca.gov/programs/traffic-operations/mpr/pems-source)
- PeMS 14 (2014) reprocessed the historical speed data with updated algorithms and dropped conventional highways (Districts 3, 5, 10 and 11) from aggregate performance calculations. The page announces no replacement system. — [Caltrans PeMS Data Source](https://dot.ca.gov/programs/traffic-operations/mpr/pems-source)
- Modernisation: Compiler LLC was rebuilding PeMS as open source for Caltrans. Its 2025 roadmap had a test launch for Caltrans users in Q2 2025 with go-live "Date TBD", and a contract ending Sept 2025 with a possible extension to Dec 2025. — [Compiler PeMS preview (unofficial)](https://pems-95--compiler-previews.netlify.app)
- A mirrored README says the Compiler PeMS project "has ended" as of Oct 2025 and the repository is archived. This comes from a secondary mirror and its dates are inconsistent. — [ecosyste.ms mirror](https://awesome.ecosyste.ms/projects/github.com%2Fcompilerla%2Fpems)

### Inferences
- **PeMS access status:** I found no evidence that PeMS has been shut down or restricted. The official page still describes free registration. The open-source rebuild seems to have ended in 2025 without a confirmed go-live. The legacy pems.dot.ca.gov archive therefore appears to still be the access route, but this should be checked directly.
- **Spatial matching (my inference, not from a source):** Caltech (Pasadena) and JPL (La Cañada Flintridge) are in Caltrans District 7, near I-210 and SR-134. Office 1 (Silicon Valley) and Palo Alto are in District 4, near US-101, I-280 and SR-82/El Camino. PeMS station data comes in 5-minute and hourly aggregates, which suits 15-60 min horizons.
- **Occupancy reconstruction:** ACN `connectionTime`/`disconnectTime` per `spaceID` gives exact per-EVSE occupancy. This is the cleanest "becomes full" label among public US data. However, the 54 Caltech EVSEs sit in a single garage, so a GNN would mostly model *within-site* EVSE relations, not a road-network graph. That makes the traffic signal effectively one or two freeway corridors per site.
- **Palo Alto:** its 10 locations across one city make a small but real spatial graph. The data ends Dec 2020, and 2020 is distorted by COVID. Palo Alto sessions are also known to have data-quality quirks such as duplicates and timezone shifts (general knowledge, unverified here).

### Gaps
- ACN-Data's exact current date range and whether it still updates (the page is silent). From memory, collection started around April 2018 at Caltech and Sept 2018 at JPL. That is unverified here.
- The official Palo Alto portal URL (data.cityofpaloalto.org) and its licence could not be fetched. Only the ORNL mirror title and the papers confirm the range.
- No paper found that combines ACN-Data or Palo Alto with PeMS. My searches turned up none, but the literature search was not exhaustive.
- Whether the PeMS Clearinghouse bulk download still works in late 2026 is not verified.

---

## Q2. Colorado: Boulder, Fort Collins and Denver with CDOT or city traffic

### Takeaway
Boulder public charging *session* data (27 stations, Jan 2018 to Mar 2021) is used in several papers and redistributed in an open GitHub collection. I could not fetch the city portal page to confirm the current URL, date range or licence. I found no matching Boulder or CDOT traffic archive in my searches, so Colorado is an unverified pair.

### Cited Findings
- Boulder, CO: 27 stations, Jan 2018 to Mar 2021, 24,081 individual sessions. — [arXiv 2512.17257](https://arxiv.org/html/2512.17257)
- A Boulder study reports results on 26 charging stations. — [arXiv 2505.06657 (search snippet)](https://export.arxiv.org/pdf/2505.06657)
- Boulder is one of 8 open charging datasets redistributed in the `ev-load-open-data` GitHub repo, alongside Dundee, Perth & Kinross, Palo Alto, Paris, Electric Chargepoint Analysis, SAP Labs and ACN. The repo is GPLv3, and it is unclear whether that licence covers the raw data. — [GitHub yvenn-amara/ev-load-open-data](https://github.com/yvenn-amara/ev-load-open-data)
- The City of Boulder lists 48 public charging ports at city facilities: Chautauqua, the recreation centres and downtown garages. — [City of Boulder EV charging page](https://bouldercolorado.gov/services/electric-vehicle-charging-stations)
- Colorado statewide: the EValuateCO dashboard (Colorado Energy Office) has charging use and cost data for Charge Ahead Colorado-funded stations from Blink, ChargePoint, EVgo, Tesla and others, *updated quarterly*. That makes it aggregated, not a status time series. — [Colorado EVs dashboard](https://climate.colorado.gov/evs-in-colorado-dashboard)
- The Colorado Energy Office has session data (May-Dec 2019, 28 counties) with transaction start and end times and kWh. It was used in a CU Denver student project, and I found no public download. — [CU Denver Math Clinic](https://clas.ucdenver.edu/math-clinic/content/analysis-electric-vehicle-charging-stations)

### Inferences
- With 27 stations, Boulder is a reasonable graph size. Sessions with start/end times allow an occupancy reconstruction. The data ends Mar 2021 (at least in the redistributed copy), so any traffic data would need to cover 2018-2021.
- CDOT runs continuous count stations and a COTrip feed. Whether a public 5-15-min historical archive exists for Boulder arterials was not established.

### Gaps
- Boulder open data portal: dataset title, URL, whether it is still updated after 2021, and licence. The fetch returned an empty shell, and searches did not surface the dataset page.
- CDOT or City of Boulder historical traffic counts and speeds (format, resolution, archive): not researched successfully.
- Fort Collins and Denver: no charging session or status open data found. Not searched in depth.

---

## Q3. Tennessee / Chattanooga (TW-GCN, arXiv 2510.09048)

### Takeaway
TW-GCN used **proprietary ChargePoint session logs** (86 stations, 13 months) and **RITIS TMC traffic data**. Neither is openly downloadable, and the code link is masked. It is not a usable public pair, and the paper covers Tennessee statewide rather than Chattanooga or EPB specifically.

### Cited Findings
- Tupayachi, Camur, Heaslip and Li, "Spatio-Temporal Graph Convolutional Networks for EV Charging Demand Forecasting Using Real-World Multi-Modal Data Integration" (v3, 7 Nov 2025). It forecasts EV charging *demand/energy* in Tennessee (East, Middle and West). — [arXiv 2510.09048](https://arxiv.org/abs/2510.09048v3)
- Charging data is described as "proprietary EV transaction data from a leading charging network operator in Tennessee", identified as ChargePoint, covering 86 stations (about 7.5% of TN public locations) with session-level logs over 13 months. Table 3 gives N = 85 nodes and T = 7021 time steps per fold. The January 2024 analysis covers 61 stations. — [arXiv 2510.09048 HTML](https://arxiv.org/html/2510.09048v3)
- Traffic data comes from Traffic Message Channels (TMCs) via the Regional Integrated Transportation Information System (RITIS). Weather is from Weather Underground (45 stations) and POIs from OSM within 500 m. — [arXiv 2510.09048 HTML](https://arxiv.org/html/2510.09048v3)
- The code link is "MASKED FOR PEER REVIEW", and no data release is stated. — [arXiv 2510.09048 HTML](https://arxiv.org/html/2510.09048v3)

### Inferences
- RITIS (UMD CATT Lab) probe/TMC data is usually licensed to public agencies and their academic partners, not openly released (general knowledge, not verified here). A researcher in Taiwan would likely not get access without a US agency sponsor.
- The target is demand/energy over 1-6 h lags, not 15-60 min availability, so the task framing differs too.

### Gaps
- The paper does not state the exact 13-month window, and I did not read the final third of the HTML.
- Nothing found on EPB (Chattanooga) charging data being public.

---

## Q4. Other US cities, national NREL data and Canada

### Takeaway
None of the other North American cities I checked yielded a public charging session or status archive paired with traffic. NYC has strong public traffic-speed archives but no public charger-usage data was found. EV WATTS (DOE/NREL/Energetics) is a free national session database for 2019-2022, but its location granularity is unclear, and it is likely too coarse for a road-graph GNN. Canada has station lists only.

### Cited Findings
**EV WATTS (national)**
- "EV Watts Public Database", DOI 10.15483/1970735. Plug-in EV and EVSE data collected 2019-2022, with sensitive attributes removed. Partner-lab researchers under an NDA can request extra attributes (evwattsdata@energetics.com). — [OSTI 1970735](https://www.osti.gov/biblio/1970735)
- The anonymised EV WATTS databases are hosted on the DOE Livewire Data Platform and need a free account to download. — [CLEAResult/Energetics EV WATTS](https://www.clearesult.com/insights/evwatts)
- A reliability study drew on 13,192,532 sessions (10.68M AC Level 2 and 2.51M DC fast). — [EV WATTS reliability white paper](https://clearesult.com/sites/default/files/2024-05/EV-WATTS_White-Paper_Charging-Station-Reliability.pdf)
- NREL notes that the data are not a statistically representative sample of US charging infrastructure. — [NREL preprint](https://research-hub.nrel.gov/en/publications/evaluating-electric-vehicle-public-charging-utilization-in-the-un/)

**New York City (traffic side only)**
- NYC DOT "Traffic Speeds NBE" (i4gi-tjb9) is built from E-ZPass readers on about 110 segments and updated several times a day. — [StreetLight on NYC DOT data](https://www.streetlightdata.com/nycdot-data-validates-streetlight-vehicle-speed-data/)
- A separate NYC OpenData listing covers July 2024 to present and points users to another dataset for history. — [data.gov catalog](https://catalog.data.gov/dataset/ez-pass-readers-july-2024-current)
- A third-party archive of NYC urban traffic speeds for 2015-2019 is on Zenodo. — [Zenodo 3606982](https://zenodo.org/records/3606982)
- NYC "Traffic Volume Counts (Historical)" also exists. — [data.gov](https://catalog.data.gov/dataset/traffic-volume-counts)

**Atlanta / Georgia Tech**
- A 2024 *Discover Applied Sciences* paper (Gunasekaran et al.) uses a fusion GCN with an enhanced GRU, evaluated on "EV charging data from Georgia Tech in Atlanta". The search results do not show where that data is hosted. — [DOAJ record](https://doaj.org/article/74954563d5a54d1bbd467caa62c6586f), [Springer](https://link.springer.com/article/10.1007/s42452-024-06326-x)

**Other US**
- Town of Cary, NC publishes session details for town-owned public chargers. — [data.gov listing via search](https://catalog.data.gov/dataset/electric-vehicle-charging-stations)
- A STGATE paper used 1,320 sessions from 462 stations in five US cities in early 2024. It is a small sample and its source is unclear. — [search snippet only; no primary URL verified]
- The AFDC station API has a per-station status field (Available, Planned, Temporarily unavailable). This is a directory field, not an occupancy time series. — [ai-analytics.org AFDC description](https://ai-analytics.org/writing/doe-ev-charging-stations/)

**Canada**
- Circuit électrique (Hydro-Québec) has 7,760 ports in Canada according to the AFDC networks table (import dated April 2026). — [AFDC Charging Networks](https://www.afdc.energy.gov/stations/charging-networks)
- Circuit électrique publishes a station list ("Liste des bornes de recharge") under CC-BY. Its partner FAQ indicates user and usage data is not shared. — [IRIU data](https://dev.donnees.iriu.ca/dataset/activity/liste-des-bornes-de-recharge); [Circuit électrique partner FAQ](https://lecircuitelectrique.com/en/faq-partners)
- Montréal publishes a list of public charging stations ("bornes de recharge publiques"), which is static. — [Données Québec](https://www.donneesquebec.ca/recherche/dataset/vmtl-bornes-recharge-publiques/resource/98ef3ed6-56ca-4d5e-a213-fd72066b18b5)
- Open Canada publishes a static "Public charging stations for electric cars" dataset, updated monthly. — [open.canada.ca](https://open.canada.ca/data/en/dataset/c999d1a9-8333-4871-9226-7d3a53f490a6)

### Inferences
- EV WATTS could only pair with traffic if station locations are released at a fine level. The user's brief says ZIP level, which I could not confirm. ZIP-level locations would not support road-segment matching or a station graph.
- NYC is "traffic-rich, charging-poor" in public data. LA (LADOT), Seattle, Chicago, DC, Austin, Dallas and Kansas City had no public charging session or status archive in my searches. Absence of results is not proof none exists.

### Gaps
- EV WATTS field list, location granularity, session timestamps and licence: the Livewire page was not fetched.
- LADOT/ATSAC traffic archive access, the Georgia Tech dataset host, and the Seattle, Chicago, DC, Austin, Dallas, Kansas City, Ottawa and Toronto charging open data were not checked in depth because of the tool-call budget.
- The NYC i4gi-tjb9 time resolution and archive depth were not confirmed on the portal itself.

---

## Q5. Real-time status feeds with historical archives (ChargePoint, PlugShare, Open Charge Map, AFDC, researcher scrapes)

### Takeaway
I found no public historical archive of connector status for any North American or Australian network. Status-based public occupancy archives found in the literature are European (Paris) or Chinese (UrbanEV, Shenzhen). Both fall outside this note's scope, but they are the reference examples of what is missing here.

### Cited Findings
- EDF R&D's Zenodo archive (3.3 GB) holds real-time occupancy of Paris public charging points collected from Paris Data. It covers France, not this region. — [Zenodo 8280566](https://zenodo.org/record/8280566)
- The Smarter Mobility Data Challenge has 91 stations in 4 areas over 7 months (2020-2021), from Paris. — [arXiv 2306.06142](https://arxiv.org/pdf/2306.06142)
- UrbanEV includes an `occupancy.csv` (occupancy rate per interval) and covers China. — [Dryad UrbanEV](https://datadryad.org/dataset/doi:10.5061/dryad.np5hqc04z)
- Open Charge Map reflects current status at retrieval time only. Reporting is voluntary, and some operators do not update. — [Swinburne Australian EV Infrastructure Monitor](https://hdia.github.io/ev_charging_monitor)
- Chargefox OCPI endpoints reportedly need authentication, with no open feed. This is a secondary source. — [API Evangelist](https://providers.apievangelist.com/providers/chargefox/)
- The US DriveElectric.gov spec describes publishing OCPI 2.2.1 real-time port status. It is a standard, not an archive. — [DriveElectric API protocol](https://driveelectric.gov/files/api-standardized-protocol.pdf)

### Inferences
- In the US, NEVI-funded stations are required to provide real-time status via third-party-accessible APIs (general knowledge of the NEVI rule, 23 CFR 680; not verified here). A researcher could *start* scraping now, but no historical archive exists for past periods.
- To get a status-based target in these regions, the realistic options are (a) rebuilding occupancy from session logs (ACN, Palo Alto, Boulder, Sydney kerbside) or (b) building one's own scrape going forward.

### Gaps
- I did not find any GitHub or Zenodo scrape of ChargePoint, PlugShare or AFDC status for US, Canadian or Australian stations. Searches were limited, and such scrapes may exist inside paper supplements.

---

## Q6. Australia / New Zealand

### Takeaway
Australia has **excellent public traffic archives**: Victoria's SCATS 15-min volumes from 2014 onward (CC BY 4.0) and NSW hourly permanent counts from 2006 (CC BY 3.0 AU). Public charging *usage* data is thin, though. The only promising new item is a **Sydney Eastern Suburbs kerbside charging session dataset (about 27k sessions, Sep 2025 to Feb 2026, CC BY 4.0, but the files are access-restricted)**, which could pair with NSW traffic counts. Watch out: the "Perth" charging dataset common in the literature is **Perth & Kinross, Scotland**, not Perth, Western Australia.

### Cited Findings
**Victoria (traffic)**
- The DTP "Traffic Signal Volume Data" holds 15-minute volume counts per SCATS site and detector lane. It is offered as yearly ZIPs from 2014 and monthly files from 2025 onward (monthly resources up to 2026 are listed), under CC BY 4.0. A maximum of 24 volume detectors per site is available. — [opendata.transport.vic.gov.au](https://opendata.transport.vic.gov.au/dataset/traffic-signal-volume-data); [discover.data.vic.gov.au](https://discover.data.vic.gov.au/dataset/traffic-signal-volume-data)
- A showcase describes charging operator JOLT using SCATS volumes plus vehicle registrations by postcode to *site* chargers. It is a planning use, not usage forecasting. — [Vic DTP showcase JOLT](https://opendata.transport.vic.gov.au/Showcases/JOLT)

**Victoria (charging)**
- Only a static list of government-funded chargers (Destination Charging Across Victoria: location, kW, plug type, owner) was found. — [discover.data.vic.gov.au DCAV](https://discover.data.vic.gov.au/dataset/government-funded-public-ev-chargers/resource/985694a6-608f-47d6-bc37-a9588f714eb6)

**NSW (traffic)**
- The "NSW Roads Traffic Volume Counts API" has count data from 2006, including a permanent-station hourly counts table and a bulk ZIP, under CC BY 3.0 AU. TfNSW warns the volume datasets "have been experiencing issues with data quality and sensor availability" and that a rebuild is underway with no completion date. — [opendata.transport.nsw.gov.au](https://opendata.transport.nsw.gov.au/dataset/nsw-roads-traffic-volume-counts-api); [data.nsw.gov.au](https://data.nsw.gov.au/data/dataset/2-nsw-roads-traffic-volume-counts-api)

**NSW (charging)**
- TfNSW "EV Charging Locations" is static, updated quarterly, CC-BY, and covers government-funded chargers only. — [TfNSW EV Charging Locations](https://opendata.transport.nsw.gov.au/dataset/ev-charging-locations)
- **"Kerbside electric vehicle charging data from the Eastern Suburbs of Sydney"** (Sturmberg and Teymouri), DOI 10.5281/zenodo.19233669. About 27,000 sessions from council-owned public kerbside chargers in Waverley, Woollahra and Randwick, Sep 2025 to Feb 2026, CC BY 4.0. The **files are restricted** (login or request needed), and a newer version exists. — [Zenodo 19233669](https://zenodo.org/records/19233669)
- Hawkesbury City Council (NSW) publishes "Fleet Electric Vehicle Charging Usage", which is council fleet data, not public charging. Fields and range were not visible. — [Hawkesbury open data](https://data.hawkesbury.nsw.gov.au/explore/dataset/electric-vehicle-usage)

**Real-time status (AU)**
- The EV Council's Charge@Large app shows real-time status across participating operators (Exploren, ChargeN'Go, Wevolt, Charge Hub, Sonic Charge). Data is shared initially with the NSW and WA governments. No public API or archive was found. — [The Driven](https://thedriven.io/2025/03/07/ev-lobby-launches-new-charging-app-to-displace-plugshare-with-real-time-availability); [ESD News](https://esdnews.com.au/real-time-ev-app-set-to-improve-charging-experience/)
- UWA research reports that many "online" chargers are unusable and calls for an open KPI standard, which implies none exists yet. — [UWA news](https://www.uwa.edu.au/news/article/2025/october/many-public-ev-chargers-are-unusable-despite-being-online)

**"Perth" mislabel**
- arXiv 2512.17257 labels a dataset "Perth (Australia)": 36 stations, Jan 2016 to Dec 2019, 66,664 sessions. — [arXiv 2512.17257](https://arxiv.org/html/2512.17257)
- That paper's cited source repo lists it as **"Perth & Kinross" (UK)**. — [GitHub ev-load-open-data](https://github.com/yvenn-amara/ev-load-open-data)
- The Perth & Kinross Council ChargePlace Scotland session data is on IEEE DataPort. — [IEEE DataPort](https://ieee-dataport.org/documents/perth-and-kinross-council-charging-station-usage-data)

### Inferences
- **Sydney pair (most promising AU option, worth checking):** Eastern Suburbs kerbside sessions (Sep 2025 to Feb 2026), many curbside chargers in a dense area, and NSW permanent-station hourly counts in the same period. Caveats: hourly traffic resolution is coarse for 15-min targets, permanent count stations in the Eastern Suburbs are probably sparse, NSW has warned about data quality, and the session files need an access request. Kerbside chargers are mostly AC with long dwell times, so "becomes full" events at single-plug sites are essentially binary.
- **Melbourne:** SCATS 15-min volume data is very good for a road-graph GNN, but no public Melbourne charging session or status archive was found to pair with it.
- New Zealand and Queensland: nothing found (see Gaps).

### Gaps
- New Zealand (e.g., Waka Kotahi TMS traffic counts, ChargeNet usage), Queensland (Electric Super Highway usage) and Perth WA: not searched because of budget.
- The Sydney kerbside dataset's charger count, timestamp resolution, and whether it includes plug-in/plug-out times (needed for occupancy) are unverified. The record lists only "location and usage".
- Evie and Chargefox historical status archives: none found.

---

## Q7. Papers that combined charging datasets with traffic, and overall ranking

### Takeaway
In the target regions, the only charging-plus-traffic GNN paper found is TW-GCN (ChargePoint TN + RITIS TMC, both closed). Papers built on the open session datasets (Palo Alto, Boulder, ACN) explicitly leave traffic out. Pairing ACN or Palo Alto with PeMS would therefore be a novel, publicly reproducible contribution.

### Cited Findings
- TW-GCN: proprietary ChargePoint TN sessions + RITIS TMC traffic + Weather Underground + OSM POIs; demand forecasting. — [arXiv 2510.09048](https://arxiv.org/html/2510.09048v3)
- arXiv 2512.17257 (Palo Alto, Boulder, Dundee, "Perth") uses historical load and calendar features only. It lists traffic as an unmodelled exogenous driver. The only traffic-integrated work it cites is Mystakidis et al., hourly EV demand at a site in **Trondheim, Norway**, which is outside this region. — [arXiv 2512.17257](https://arxiv.org/html/2512.17257)
- AST-GIN (GCN + Informer for station availability) cites ACN-Data, but which dataset it trained on was not confirmed. — [MDPI Sensors 23(4):1975](https://www.mdpi.com/1424-8220/23/4/1975)
- Gunasekaran et al. 2024 (fusion GCN, Georgia Tech data): no traffic input appeared in the snippets. — [Springer](https://link.springer.com/article/10.1007/s42452-024-06326-x)

### Inferences: candidate ranking for the user's purpose (15-60 min availability, public, overlapping)
1. **Palo Alto sessions (2011-2020, ~47-48 ports / ~10 locations) + PeMS District 4.** Long overlap, both public. Small graph, freeway-only traffic, ends 2020.
2. **ACN-Data (Caltech/JPL, 2018 onward) + PeMS District 7.** Cleanest per-EVSE occupancy labels and open API. Spatially degenerate (one garage per site; JPL is employees-only, a workplace pattern).
3. **Sydney Eastern Suburbs kerbside sessions (Sep 2025 to Feb 2026) + NSW hourly permanent counts.** Recent and dense. Files are restricted, traffic is hourly, and NSW has flagged data quality issues.
4. **Boulder sessions (27 stations, 2018 to Mar 2021) + Colorado traffic.** The traffic side is unverified.
- Not viable publicly: Tennessee TW-GCN (closed), EV WATTS (likely too coarse spatially; unverified), NYC (no charging data), Melbourne (no charging data), Canada (station lists only).
- No candidate gives a true *status* time series. All need session-to-occupancy reconstruction, which misses non-networked or faulted ports and any "occupied but not plugged in" states.

### Gaps
- No systematic Google Scholar pass was done for "PeMS" + "ACN" or "Palo Alto" + "occupancy". A targeted citation search of the ACN-Data paper (Lee et al. 2019) for "traffic" would settle whether anyone has made the pairing.
