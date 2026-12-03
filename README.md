# A Context-Aware Multi-Criteria Recommendation System for EV Charging

Recommends EV charging stations in Taiwan by ranking them with **TOPSIS** over four
criteria (distance, nearby POIs, cost, free connectors), with weights that shift with
battery level and urgency.

## Repository map

| Folder | What it is | Area |
|---|---|---|
| [`AI/`](AI/README.md) | Recommendation algorithm (TOPSIS) and the TDX data collector | **Algorithm & research** |
| ├ `AI/Algorithm/` | `logic.py` (ranking engine), API clients, prediction notebooks, `models/` | Algorithm & research |
| ├ [`AI/extraction/`](AI/extraction/README.md) | `python -m extraction …`: archives TDX static/live/traffic data | Algorithm & research |
| └ `AI/scripts/` | Windows Task Scheduler launchers for the live collector | Algorithm & research |
| [`research/`](research/README.md) | Availability-prediction study (Taiwan) + Paris replication + papers | **Algorithm & research** |
| `ev_station_location/` | `stations_master.parquet`: processed station list | Data |
| `Simulation/` | SUMO Palo Alto network + TraCI harness for testing recommendations | Evaluation |
| `frontend/` | Next.js web client | Product |
| `app/`, `backend/`, `ev-charging-backend/` | Expo app, Flask API, legacy Express API (code lives on `main`) | Product |
| [`docs/`](docs/) | Project-wide surveys and audits | — |

> On this branch (`prediction_model`), `app/`, `backend/` and `ev-charging-backend/` only
> hold local installs (`node_modules`, `.venv`, `.env`). Their code lives on `main`.

## Where to start

1. [`AI/README.md`](AI/README.md): the algorithm, its weights, APIs and limits.
2. [`research/README.md`](research/README.md): the research questions and results.
3. [`docs/PROJECT_OVERVIEW.md`](docs/PROJECT_OVERVIEW.md): whole-repo survey, branches, risks.

## Do not move

Several folders reference each other by relative or absolute path, so renaming or moving
them breaks things:

- `research/flip/config.yaml` and `research/flip/scripts/deck/add_skill_slide.py` read
  `AI/Algorithm/prediction_model.ipynb`.
- `research/paris/pflip/run.py` imports `research/flip/src` as a sibling folder.
- `AI/extraction/` loads `AI/Algorithm/` and `AI/.env` relative to itself.
- The Windows scheduled task `EV-Live-Connector-Hourly` runs `AI/scripts/run_extract_live.bat`
  by absolute path.
- `research/flip/.venv` would break if moved (Windows venvs store absolute paths).

## Secrets

`.env` files (root, `AI/`, `app/`, `backend/`) are git-ignored. Never commit them.
