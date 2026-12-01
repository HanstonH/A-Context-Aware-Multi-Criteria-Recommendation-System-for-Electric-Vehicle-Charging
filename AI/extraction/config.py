"""Paths and defaults for TDX data extraction to Synology Drive."""
from __future__ import annotations

import os
from pathlib import Path

# Synology Drive sync folder (override with EV_DATA_ROOT).
_DEFAULT_DATA_ROOT = Path(
    r"C:\Users\mcu\SynologyDrive\ev-data"
)

DATA_ROOT = Path(os.getenv("EV_DATA_ROOT", str(_DEFAULT_DATA_ROOT))).resolve()

# Pause between TDX API calls (seconds).
REQUEST_INTERVAL_SEC = float(os.getenv("EV_EXTRACT_INTERVAL_SEC", "2.5"))

# IANA timezone for live archive folders.
TIMEZONE = os.getenv("EV_EXTRACT_TIMEZONE", "Asia/Taipei")

# Live connector snapshot interval (minutes).
LIVE_INTERVAL_MINUTES = int(os.getenv("EV_LIVE_INTERVAL_MINUTES", "15"))

# Traffic step: stop starting new calls after this long, so EV + traffic stay
# inside the 14-minute scheduled-task limit.
TRAFFIC_TIME_BUDGET_SEC = float(os.getenv("EV_TRAFFIC_TIME_BUDGET_SEC", "150"))

# A reading older than this is logged as stale (it is still archived).
TRAFFIC_FRESH_MINUTES = 15
