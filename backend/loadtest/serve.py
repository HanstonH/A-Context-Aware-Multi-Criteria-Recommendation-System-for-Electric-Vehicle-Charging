"""Start the real backend for a load test.

Runs backend.server's Flask app under waitress with 1 process and 8 threads, the same
shape as gunicorn on Railway (gunicorn itself doesn't run on Windows). Only the outside
services are replaced, so the test is safe, free and repeatable:

- Gemini:  chat() is replaced by a fake that just waits FAKE_AI_SECONDS (default 8),
           like a real answer. No requests go to Google, no quota is used.
- OSRM:    road distances wait FAKE_OSRM_MS (default 50, like a self-hosted OSRM) and
           then use the straight-line estimate. No requests go to the public server.
- Limits:  per-IP rate limits are raised, since every simulated user comes from 127.0.0.1.
- Users:   a throwaway users database in loadtest/.tmp/, with N_ACCOUNTS (default 50)
           accounts made up front. Their login tokens go to .tmp/tokens.txt for Locust.

Run from the repo root:  python backend/loadtest/serve.py     (listens on 127.0.0.1:8100)
"""

import logging
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
TMP = HERE / ".tmp"
THREADS = int(os.getenv("THREADS", "8"))
FAKE_AI_SECONDS = float(os.getenv("FAKE_AI_SECONDS", "8"))
FAKE_OSRM_MS = float(os.getenv("FAKE_OSRM_MS", "50"))
N_ACCOUNTS = int(os.getenv("N_ACCOUNTS", "50"))
PORT = int(os.getenv("LOADTEST_PORT", "8100"))
# Windows can watch at most ~512 sockets; keep a margin under that (see the serve() call).
CONNECTION_LIMIT = int(os.getenv("CONNECTION_LIMIT", "400"))

# Fresh users database for every run. Settings must be in place before the backend
# is imported, because it reads them (and builds the rate limiters) at import time.
TMP.mkdir(exist_ok=True)
for p in TMP.glob("users.db*"):
    p.unlink()
os.environ.update(
    USERS_DB_PATH=str(TMP / "users.db"),
    SECRET_KEY="loadtest",
    GEMINI_API_KEY="",
    RATE_LIMIT_PER_MIN="100000000",
    RATE_LIMIT_AI_PER_MIN="100000000",
    RATE_LIMIT_AUTH_PER_MIN="100000000",
    RATE_LIMIT_SPEECH_PER_MIN="100000000",
)
sys.path.insert(0, str(REPO))
logging.disable(logging.WARNING)

from backend import algorithm, auth, config, server  # noqa: E402
from backend.geo import haversine_km  # noqa: E402


def fake_chat(message, history, ctx):
    time.sleep(FAKE_AI_SECONDS)  # waiting on Gemini holds a server thread but uses no CPU
    return {"reply": "fake answer", "stations": []}


def fake_road_distances(origin, dests):
    time.sleep(FAKE_OSRM_MS / 1000)
    metres = [haversine_km(origin[0], origin[1], a, b) * 1000 * config.ROAD_DETOUR_FACTOR for a, b in dests]
    return metres, [None] * len(dests), "estimate"


server.chat = fake_chat
algorithm.road_distances = fake_road_distances

# Real users log in once and keep a 30-day token, so the test starts with accounts and
# tokens ready instead of one long queue of (deliberately slow) password hashing.
tokens = [auth.register(f"user{i}@load.test", "password123")["token"] for i in range(N_ACCOUNTS)]
(TMP / "tokens.txt").write_text("\n".join(tokens))

if sys.platform == "win32":
    # Keep Windows from going to sleep mid-test (a standby once froze a run for 12 minutes).
    # Lasts while this process runs; closing a laptop's lid can still put it to sleep.
    import ctypes

    ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
    ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)

from waitress import serve  # noqa: E402

print(
    f"Load-test backend on http://127.0.0.1:{PORT}  threads={THREADS}  "
    f"fake AI {FAKE_AI_SECONDS:g} s  fake OSRM {FAKE_OSRM_MS:g} ms  accounts {N_ACCOUNTS}",
    flush=True,
)
# connection_limit: on Windows waitress crashes above ~500 open sockets (a select() limit),
# so stay under it. Linux/gunicorn on Railway doesn't have this limit.
serve(server.app, host="127.0.0.1", port=PORT, threads=THREADS, connection_limit=CONNECTION_LIMIT, channel_timeout=60, _quiet=True)
