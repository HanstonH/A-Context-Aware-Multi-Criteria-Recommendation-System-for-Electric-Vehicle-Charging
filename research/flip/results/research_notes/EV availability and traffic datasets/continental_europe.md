# EV charging availability + road traffic dataset pairs in continental Western Europe

Scope: historical (not real-time-only) EV charging status/occupancy archives that can be paired with road traffic data (flow/speed/occupancy) for the same area and an overlapping period, for a spatio-temporal GNN that predicts station availability or "becomes full" events 15 to 60 minutes ahead. Research date: 2026-11-20. About 20 search/fetch calls. Countries not reached in that budget are listed under Gaps.

**Short summary across all questions:** Paris is the only place found with a genuine, downloadable, station-level availability archive (Belib', 15-min, 91 stations x 3 plugs, Jul 2020 to Mar 2021, Zenodo, CC BY 4.0) plus a public traffic archive for the same city and period (Paris permanent loop counters, hourly, >3,000 road segments, archive 2010 to last year). Every national AFIR access point checked (NL DOT-NL, DE Mobilithek, FR transport.data.gouv.fr, BE transportdata.be) publishes **live** dynamic status only. None of them was found to archive it; NL says outright that it does not. For CH, DE and NL the status history exists only in private or industry hands, or you have to scrape it yourself from now on.

---

## Q1. Paris: Belib' availability archive + Paris permanent traffic counters

### Takeaway
Yes, this is a usable pair. EDF R&D scraped Belib' every 15 minutes from July 2020 and published it on Zenodo (CC BY 4.0) for the Smarter Mobility Data Challenge. Paris's permanent loop-detector counts (hourly flow and occupancy, >3,000 segments) have a yearly historical archive back to 2010 that covers the same months. The Zenodo record says its V1 is "augmented with exogenous features such as weather and traffic". The challenge paper itself used no traffic data and said traffic would be added in a later release. Download the 3.3 GB zip and inspect it to confirm which traffic features are inside.

### Cited Findings
**Charging side (Belib' / Smarter Mobility Data Challenge)**
- Source network: "real-time charging station occupancy information of the Belib network, which is available on the Paris Data platform (ODbL)". Paris Data does not keep history, so EDF R&D collected it through the API into a Hadoop data lake — [arXiv 2306.06142 (HTML)](https://arxiv.org/html/2306.06142)
- Resolution: "set up a pipeline to collect this data every 15 minutes from July 2020" — [arXiv 2306.06142](https://arxiv.org/html/2306.06142)
- Size: "The Belib network consists of 91 charging stations in Paris, each offering 3 plugs." Stations fall into 4 geographic areas, and forecasts are evaluated at station, area and global level — [arXiv 2306.06142](https://arxiv.org/html/2306.06142); [arXiv abstract](https://arxiv.org/abs/2306.06142). The paper elsewhere says "33 plugs" in one team section. That contradicts the a+c+p+o=3 identity and looks like a typo — [arXiv HTML](https://arxiv.org/html/2306.06142)
- Status classes per station: counts of plugs that are Available (a), Charging (c), Passive (connected, fully charged) (p) and Other (o, out of order), with a+c+p+o=3 — [arXiv 2306.06142](https://arxiv.org/html/2306.06142)
- Period: train 2020-07-03 00:00 to 2021-02-18 23:45 CET; test 2021-02-19 00:00 to 2021-03-10 23:45 CET (public and private split) — [arXiv 2306.06142](https://arxiv.org/html/2306.06142)
- Exogenous features in the challenge release: only temporal (date, time of day, day of week, trend) and spatial (lat, lon, area). "In a forthcoming release of the dataset, we intend to incorporate traffic data and meteorological data." — [arXiv 2306.06142](https://arxiv.org/html/2306.06142)
- Zenodo record "Electric vehicle occupancy of charging points in the city of Paris", DOI 10.5281/zenodo.8280566, published 2023-08-24, CC BY 4.0, single data.zip of 3.3 GB. "V1: data provided for the Smarter Mobility Challenge, augmented with exogenous features such as weather and traffic. V2: additional raw occupancy observations, with initial data processing." It is meant to be dropped into the GitLab repo `smarter-mobility-data-challenge/additional_materials` — [Zenodo 8280566](https://zenodo.org/records/8280566)
- GitLab additional_materials repo: GPL-3.0-or-later, created 2023-08-23. The README holds the details, and the overview page did not list the traffic source — [GitLab](https://gitlab.com/smarter-mobility-data-challenge/additional_materials); code and benchmarks are in [gitlab.com/smarter-mobility-data-challenge/tutorials](https://gitlab.com/smarter-mobility-data-challenge/tutorials) per the [arXiv abstract](https://arxiv.org/abs/2306.06142)
- Published as Amara-Ouali et al., "Forecasting Electric Vehicle Charging Station Occupancy: Smarter Mobility Data Challenge", Journal of Data-centric Machine Learning Research (DMLR) 2024 — [mlanthology](https://mlanthology.org/dmlr/2024/amaraouali2024dmlr-forecasting); [PDF](https://data.mlr.press/assets/pdf/v01-16.pdf)
- The old data.gouv.fr mirror "Stations Belib – Disponibilité en temps réel" is marked archived. Its status column is open (1) or closed (0), i.e. a live snapshot with no history — [data.gouv.fr](https://data.gouv.fr/en/datasets/stations-belib-disponibilite-en-temps-reel)
- No third-party GitHub archive of Belib' was found. The closest analogue is Vélib' bike-share history scraped by GitHub Actions since Dec 2019 (lovasoa/historique-velib-opendata), which notes that Paris publishes real time only, with no history — [linuxfr.org](https://linuxfr.org/users/lovasoa/journaux/velib-et-open-data); the git-scraping pattern is in [MaxHalford/bike-sharing-history](https://github.com/MaxHalford/bike-sharing-history)

**Traffic side (Paris "Comptages routiers permanents")**
- Current dataset: hourly flow (débit, vehicles per hour) and occupancy rate (taux d'occupation, % of time a loop is occupied). Timestamp marks the end of the hour. More than 3,000 road segments ("tronçons"). Published daily (D-1) on a rolling 13-month window — [opendata.paris.fr comptages-routiers-permanents](https://opendata.paris.fr/explore/dataset/comptages-routiers-permanents/information/)
- Historical archive "Comptage routier – Historique": data "depuis 2010 jusqu'à l'année A-1" as attachments (pièces jointes), hourly, Paris local time. Some stations record occupancy only, others occupancy and counts. The geo reference is EPSG:2154 — [opendata.paris.fr comptages-routiers-permanents-historique](https://opendata.paris.fr/explore/dataset/comptages-routiers-permanents-historique/information/)
- Licence: neither traffic page states it inline. Both link to the generic "Conditions d'utilisation" — [same pages as above]

### Inferences
- Overlap: the Belib' archive (2020-07-03 to 2021-03-10) falls entirely within the 2010 to last-year traffic archive. Traffic for all of 2020 and 2021 should be in the yearly attachments, so the overlap is complete.
- Resolution mismatch: charging is 15-min and traffic is hourly. You would have to upsample or interpolate traffic, or predict at hourly steps. Hourly loop counts are coarse for a 15-min horizon but workable as a slow context feature.
- Graph size: 91 nodes is small. Each node holds 3 plugs, so "becomes full" means a=0 (all 3 plugs in c, p or o), an event with a fairly high base rate.
- COVID confound: the period covers France's second lockdown (late Oct to mid Dec 2020) and the curfews that followed. Both traffic and charging are abnormal. This is general knowledge, not checked in a source here.
- Licence caveat: the Paris Data original is ODbL, which is share-alike. The EDF Zenodo redistribution is CC BY 4.0, and the GitLab code is GPL-3.0.
- Since Paris Data keeps no history, any newer Belib' period would have to be scraped from now on.

### Gaps
- What traffic features Zenodo V1 actually holds (Paris loop counts or something else, which sensors, how they are matched to stations, resolution) could not be confirmed without downloading data.zip or reading the GitLab README.
- The V2 date range ("additional raw occupancy observations") is not stated on the Zenodo page. It may extend beyond March 2021.
- No paper was found that combines Belib' occupancy with Paris traffic counts in a GNN. The DMLR paper explicitly did not use traffic.
- The current Belib' real-time dataset ID on opendata.paris.fr, and whether it is now per-connector, was not verified.

---

## Q2. France national: IRVE dynamic (transport.data.gouv.fr) + French traffic

### Takeaway
France has a national IRVE "dynamique" schema with consolidation on transport.data.gouv.fr. Producers are told to serve it as live remote links refreshed at least every minute. No documentation was found showing that the national platform archives past statuses. Some individual producer datasets on data.gouv.fr claim temporal coverage (e.g. Fuzed from 27 May 2024), but that describes the feed's validity period, not a downloadable history. Treat France national as real-time only, so scraping would be required.

### Cited Findings
- transport.data.gouv.fr guidance: dynamic IRVE data aims to deliver real-time information, should be hosted at a remote link, and should be refreshed within 1 minute — [doc.transport.data.gouv.fr – publier des données dynamiques](https://doc.transport.data.gouv.fr/type-donnees/infrastructures-de-recharge-de-vehicules-electriques-irve/donnees-dynamiques/publier-des-donnees-dynamiques)
- The old data.gouv "IRVE dynamique" dataset was last updated in January 2024, with documentation flagged as missing — [data.gouv.fr IRVE dynamique](https://www.data.gouv.fr/datasets/irve-dynamique)
- The Gireve IRVE file is published to schema etalab/schema-irve-dynamique (updated June 2026) — [data.gouv.fr Fichier IRVE Gireve](https://www.data.gouv.fr/datasets/fichier-irve-gireve)
- Fuzed "IRVE dynamique": real-time frequency, temporal coverage 27 May 2024 to 31 Dec 2025, documentation missing — [data.gouv.fr Fuzed](https://www.data.gouv.fr/datasets/irve-dynamique-organisation-fuzed-fuzed/informations)
- The static national base is moving to transport.data.gouv.fr consolidation. The old data.gouv static base stays until 31/12/2026. A July 2026 discussion reports "consolidation bloquée" — [data.gouv.fr Base nationale IRVE](https://www.data.gouv.fr/datasets/base-nationale-des-irve-infrastructures-de-recharge-pour-vehicules-electriques); [discussions](https://www.data.gouv.fr/datasets/base-nationale-des-irve-infrastructures-de-recharge-pour-vehicules-electriques/discussions)

### Inferences
- transport.data.gouv.fr does keep version history for many file-based datasets. Because IRVE dynamic is served as live remote URLs, any snapshots the platform keeps would be sparse at best. This is unverified.

### Gaps
- No document was found that confirms or rules out a national archive of dynamic IRVE statuses. Ask the transport.data.gouv.fr team directly (contact@transport.data.gouv.fr).
- French traffic sources other than Paris were not researched in this budget: DIR (Directions interdépartementales des routes) loop data, Sytadin (Île-de-France motorways), Bison Futé, and city portals such as Lyon/Grand Lyon, Rennes or Bordeaux.

---

## Q3. Netherlands: NDW traffic + Dutch charging data

### Takeaway
Traffic is excellent: NDW's Dexter holds speeds, flows and travel times back to 2010/2011. Full Dexter access is for government and education, and universities qualify. A smaller open-data export is available to everyone. Charging status history is the blocker. NDW's AFIR access point DOT-NL states it has **no historical database**. The occupancy KPIs in NDW's LINDA portal are restricted to authorised users. ElaadNL publishes only aggregated dashboards and old session data. No public Dutch status time series was found.

### Cited Findings
- DOT-NL (NDW's AFIR access point): static and dynamic data (availability, pricing) in OCPI 2.2.1 and GeoJSON, DATEX II "forthcoming", OCPI 2.3 migration planned. Dynamic updates arrive within 1 minute of a change. Push delivery is planned for about end-2026. **There is no historical database, so historical data cannot be retrieved.** Free for anyone to consume — [NDW docs DOT-NL FAQ](https://docs.ndw.nu/en/faq/DOT-NL/)
- Example static OCPI location file: `https://opendata.ndw.nu/charging_point_locations_ocpi.json.gz` — cited in search results from the [NDW DOT-NL docs](https://docs.ndw.nu/en/faq/DOT-NL/) (URL not independently fetched)
- NDW LINDA shows KPIs such as occupancy rate, charging time and energy, but "the data is only available to authorised users". The parties aim to open non-privacy-sensitive data later — [NDW LINDA](https://english.ndw.nu/products-and-services/linda)
- Dexter (NDW's historical traffic database): speeds, intensities, journey times, bridge openings, incidents and bicycle data, with CSV/Excel export. NDW's Dexter page says data runs from 2010, while the open-data page says July 2011, so the sources conflict — [NDW Dexter](https://english.ndw.nu/products-and-services/dexter); [NDW open data](https://english.ndw.nu/our-data/i-want-to-use-open-data)
- Dexter access is reserved for government organisations and training institutes (schools, universities). Commercial parties get limited access under a Data + Services agreement. A limited open-data set is available from the export section — [NDW docs Dexter](https://docs.ndw.nu/en/handleidingen/DEXTER/)
- ElaadNL Open Data dashboard: aggregated indicators from public, private and workplace charging, with downloadable data behind each graph, covering roughly 2018 to 2020 — [ElaadNL](https://elaad.nl/en/?p=3630)
- ElaadNL raw transactions 2012-01 to 2016-05 were used in a Zenodo annex, but "raw data is not provided", only derived files — [Zenodo 4972871](https://zenodo.org/record/4972871)
- 4TU dataset of EV charging sessions at a large office parking lot (sessions, not public on-street) — [4TU.ResearchData](https://data.4tu.nl/datasets/80ef3824-3f5d-4e45-8794-3b8791efbd13)
- EVnetNL session data is referenced in Dutch research (e.g. GIS popularity prediction) — [arXiv 1910.02498](https://ar5iv.labs.arxiv.org/html/1910.02498); access terms not confirmed
- A Dutch applied-research output "Predicting charging infrastructure availability based on a space-time series model" exists (HvA/IDO-laad context). Its data source and traffic use were not checked — [publinova](https://publinova.nl/en/product/predicting-charging-infrastructure-availability-based-on-a-space-time-series-model)

### Inferences
- The practical Dutch route is to start scraping DOT-NL dynamic OCPI/GeoJSON now (free, national, 1-min freshness) and pair it with Dexter or the NDW open-data traffic feeds. A university account can probably get Dexter history. Usable overlap would only begin once your scraper starts.
- Amsterdam, Rotterdam, The Hague and Utrecht (G4) session data, as used by the HvA IDO-laad research group, is usually available only under research agreements. This is not verified here.

### Gaps
- Whether NDW's own raw open-data archive (opendata.ndw.nu historical files) is publicly downloadable in bulk for past dates was not confirmed.
- No published Dutch dataset combining charging status and NDW traffic was found.
- Eco-Movement (a commercial aggregator) historical availability was not researched. It is likely paid.

---

## Q4. Germany

### Takeaway
No public raw status archive was found. The best academic source is Hecht, Figgener and Sauer (RWTH Aachen) on 2019 to 2021 status logs from industry partners Hubject and SMART/LAB. Their Mendeley deposit (CC BY 4.0) describes "usage patterns" of German stations. Whether it holds per-station status time series with coordinates was not confirmed. Mobilithek (Germany's AFIR access point) carries live dynamic status. No archive or retention statement was found.

### Cited Findings
- Hecht, Figgener and Sauer, iScience 25(12) Dec 2022, DOI 10.1016/j.isci.2022.105634: occupancy, arrival times, energy and profitability for 22,200 stations. The arXiv preprint says 27,800 stations, so the figures conflict — [DOAJ](https://doaj.org/article/aba2c7eed4b540e2a5ad7eefeb28a1f2); [arXiv 2206.09582](https://arxiv.org/pdf/2206.09582.pdf)
- Status logs "list when a PCS is available, occupied, etc."; data from industry partners Hubject and SMART/LAB — search snippet of [arXiv 2206.09582](https://arxiv.org/pdf/2206.09582), not fully fetched
- Mendeley Data "Analysis of EV charging station usage and profitability in Germany based on empirical data": usage patterns of German stations 2019 to 2021, CC BY 4.0, v1 21 Nov 2022 (DOI 10.17632/ddv53zsf9m.1). Format and resolution are not visible on the landing page — [Mendeley Data](https://data.mendeley.com/datasets/ddv53zsf9m)
- The same group: "Predicting EV Charging Station Availability Using Ensemble Machine Learning" (Energies 2021), and a 2023 Electricity paper on 2,079 fast-charging stations with 4,602 connectors — [Energies 14(23) 7834](https://p.gyb.elementfx.com/1996-1073/14/23/7834); [DOAJ Electricity 2023](https://doaj.org/article/04e5149406294f248c0f18e9f7dac890)
- AFIR in Germany: CPOs have had to supply static and dynamic data (operational status, availability) to Mobilithek free of charge since 14 April 2025, in DATEX II from 14 April 2026. Dynamic data must update within 1 minute of a change — [Nationale Leitstelle](https://nationale-leitstelle.de/en/bestand-ausbau/afir/)

### Inferences
- The Mendeley data is probably aggregated or anonymised (no station coordinates?), which would limit graph construction. Check it before relying on it.
- On Mobilithek, dynamic data is published per CPO as subscription offers, so a self-built scraper would need many subscriptions.

### Gaps
- No German traffic source was researched in budget: Mobilithek or MDM traffic feeds, BASt automatic counting stations (hourly, public yearly files), and city open data (Hamburg's traffic counts / "Verkehrslage", Munich).
- City-level charging status archives (Hamburg Stromnetz, SWM Munich) were not checked.

---

## Q5. Switzerland

### Takeaway
The federal BFE/SFOE feed (ich-tanke-strom.ch, OICP JSON on data.geo.admin.ch) is national, open and fine-grained, but real-time only. Its history survives only as monthly key figures (Jan 2020 to Dec 2024). A hackathon team once worked with about 10 GB of 5-minute snapshots (Feb to Aug 2020), but no public hosting was found. Self-scraping is the realistic path. Pairing with ASTRA traffic counts was not researched.

### Cited Findings
- opendata.swiss "Ladestationen" real-time status in OICP format at data.geo.admin.ch under `ch.bfe.ladestellen-elektromobilitaet/status/oicp`, a current snapshot — [opendata.swiss ladestationen](https://ckan.opendata.swiss/dataset/ladestationen); [resource](https://opendata.swiss/en/dataset/ladestationen/resource/20c4fc97-75f8-4916-94ad-ab39f4a939bb)
- The SFOE bulk datasets are built from the OICP eRoamingEVSEData and eRoamingEVSEStatus services — [OICP Switzerland profile PDF](https://www.tp-info.ch/sites/default/files/2023-05/open_intercharge_protocol_oicp_eng_0.pdf)
- "Key figures about the charging infrastructure" covers Jan 2020 to Dec 2024, updated monthly. It is derived from daily evaluations of the real-time data, averaged per month, so it is aggregate only — [opendata.swiss key figures](https://opendata.swiss/en/dataset/kennzahlen-offentliche-ladeinfrastruktur-elektromobilitat)
- Energy hackathon project "E-Mobility Behavior Analysis": historical ich-tanke-strom.ch data, Feb to Aug 2020, about 10 GB in 48,000 JSON files at "5 minutes resolution", with EVSEStatusRecords per EVSE ID. Hosting and download location not stated — [hack.opendata.ch project 507](https://hack.opendata.ch/project/507)

### Inferences
- The SFOE probably holds an internal archive (it computes daily key figures). A direct data request to the SFOE may work, but this is unverified.

### Gaps
- ASTRA national traffic counts (hourly, permanent counting stations) and city sources (Zürich, Basel loop data on opendata.swiss) were not verified.
- No public copy of the 2020 hackathon snapshots was found.

---

## Q6. Belgium, Austria, Spain, Italy

### Takeaway
Belgium's access point (transportdata.be) lists AFIR dynamic charging status (DATEX II, selected CPOs). It looks live only, and no archive was found. Austria, Spain and Italy were not researched within the call budget.

### Cited Findings
- transportdata.be "Public charging infrastructure – dynamic dataset (selected CPOs) – DATEX II", resource "Dynamic status – DATEX II (AFIR)" — [transportdata.be](https://transportdata.be/dataset/public-charging-infrastructure-dynamic-dataset-selected-cpos-datex-ii/resource/8938e9ff-1b00-40a1-af90-83e2300eca62); a CPO example is [EnergyVision AFIR/OCPI 2.2.1](https://transportdata.be/dataset/fd399aa5-8897-488e-add4-4278e69cf483)
- Out-of-scope but notable: Barcelona charge-event records (session logs) are on Zenodo — mentioned in search results; record not opened. Scotland has a 2022 to 2025 open longitudinal charging benchmark (UK, outside scope; traffic not mentioned) — [arXiv 2604.19841](https://arxiv.org/abs/2604.19841)

### Gaps
- Belgium: Flanders Verkeerscentrum loop detector open data (minute-level, historically available via its "meetgegevens" XML feed) was not verified. Brussels Mobility traffic counts API was not checked.
- Austria: E-Control Ladestellenverzeichnis (static plus, reportedly, live status) and any archive were not checked. ASFINAG traffic was not checked.
- Spain: Barcelona or Madrid charging sessions plus Madrid's "Informo" loop-detector archive (15-min, historical monthly files) is a plausible pair. Not verified in this session.
- Italy: nothing researched.

---

## Q7. EU AFIR access points: is anyone archiving dynamic availability?

### Takeaway
Not as far as could be found. Under AFIR Art. 20, the access points must publish dynamic status free of charge with ≤1-minute freshness. Every one checked (NL, DE, BE, FR) is a live feed, and NL explicitly states there is no historical database. To get history you must collect it yourself.

### Cited Findings
- NL DOT-NL: "no historical database", so history cannot be retrieved — [NDW docs](https://docs.ndw.nu/en/faq/DOT-NL/); NDW also documents the EU 2025 implementing-regulation obligations — [NDW European Obligations](https://docs.ndw.nu/en/data-uitwisseling/interface-beschrijvingen/dafne-api/VerplichtingConformUitvoeringsverordeningEU2025/)
- DE Mobilithek: dynamic status mandated since 14 Apr 2025, DATEX II from 14 Apr 2026, updates within 1 min. No archive statement found — [Nationale Leitstelle](https://nationale-leitstelle.de/en/bestand-ausbau/afir/)
- FR: dynamic data recommended as remote live links, ≤1 min refresh — [doc.transport.data.gouv.fr](https://doc.transport.data.gouv.fr/type-donnees/infrastructures-de-recharge-de-vehicules-electriques-irve/donnees-dynamiques/publier-des-donnees-dynamiques)
- BE: AFIR dynamic status DATEX II resource exists — [transportdata.be](https://transportdata.be/dataset/public-charging-infrastructure-dynamic-dataset-selected-cpos-datex-ii/resource/8938e9ff-1b00-40a1-af90-83e2300eca62)

### Inferences
- For the researcher, the fastest route to a new pair is the Paris Belib' Zenodo archive (2020 to 2021) with the Paris hourly loop-count archive. If a fresher or larger dataset is needed, start scraping an AFIR access point now. NL DOT-NL with NDW traffic is the strongest pairing because both cover the whole country and NDW traffic history is deep. The catch is that useful history only builds up from the day you start.

### Gaps
- data.europa.eu was not searched for archived AFIR snapshots.
- Whether any commercial aggregator (Eco-Movement, Chargeprice, Open Charge Map) offers historical status to academics was not researched.
