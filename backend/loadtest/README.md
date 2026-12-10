# Backend load test

How many people can use the backend at the same time before it gets slow? This folder
answers that by running the **real backend code** and sending it traffic from hundreds of
simulated users.

## How it works

```
 run.py ──starts──► Locust (simulated users) ──HTTP──► serve.py (the real backend, 8 threads)
                                                           │
                                     fake Gemini (waits 8 s) ┘ fake OSRM (waits 50 ms)
```

**1. `serve.py` starts the backend** exactly as the app uses it: same code, same
endpoints, same database code, 1 process with 8 threads like gunicorn on Railway (it uses
`waitress`, because gunicorn doesn't run on Windows). Only the **outside services are
faked**, because thousands of test requests would use up the Gemini quota and get us
blocked by the public OSRM server:

| Real | In the test | Why it's still realistic |
|---|---|---|
| Gemini answers a chat in several seconds | Waits 8 s, returns "fake answer" | What matters for load is that a server thread is busy waiting, and that's the same |
| OSRM road distances | Waits 50 ms, uses the straight-line estimate | Same as a self-hosted OSRM nearby |
| Accounts in `users.db` | A throwaway database in `.tmp/` with 50 test accounts | Real SQLite, real password hashing, real tokens |
| Rate limit per IP | Raised | All simulated users share one IP (127.0.0.1) |

**2. `locustfile.py` describes the users.** [Locust](https://locust.io) runs each
simulated user as a loop:

- **MapUser** opens the station list, then every **5–15 s** picks an action at random:
  recommendations (most often), save or read search history, check login, open a station,
  reopen the map, or log in again.
- **ChatUser** asks the AI a question every 1–3 s.

**3. `run.py` runs one step.** It adds users gradually (about 20 s), **resets the numbers**
once everyone has started, then measures for **60 s** and prints a summary. The
numbers to look at:

- **req/s:** requests the server handled per second.
- **p50 / p95:** half of the requests were faster than p50, and 95% were faster than p95.
  p95 is what the unlucky users feel.
- **failed:** errors or no answer within 30 s.

## Run it

From the repo root, with the backend's virtual environment:

```bash
# once: the load-test tools (kept out of the server's own requirements)
backend/.venv/Scripts/python -m pip install -r backend/loadtest/requirements.txt

# terminal 1: the backend under test (http://127.0.0.1:8100)
backend/.venv/Scripts/python backend/loadtest/serve.py

# terminal 2: the tests
backend/.venv/Scripts/python backend/loadtest/run.py map200 200                  # 200 map users
STRESS=1 backend/.venv/Scripts/python backend/loadtest/run.py stress 16          # the maximum req/s
CHATTERS=8 backend/.venv/Scripts/python backend/loadtest/run.py chat8 208 MapUser ChatUser   # 200 map users + 8 chatting
```

On macOS/Linux use `backend/.venv/bin/python`. On Windows PowerShell set variables with
`$env:STRESS=1` on its own line first. Raw results are saved as CSV in `out/`.

**Don't** point it at the live Railway backend: real users would feel it. Use a staging
copy (`HOST=https://<staging-domain>`; it then uses real Gemini and OSRM, so turn chatters off).

## Results (2026-12-04, Windows PC: AMD Ryzen 7 7435HS, 8 cores / 16 threads, 16 GB RAM)

**Map users only** (an action every 5–15 s each):

| Users at once | req/s | All requests p95 | Recommend p95 | Failed |
|---|---|---|---|---|
| 50 | 5 | 230 ms | 61 ms | 0% |
| 100 | 10 | 240 ms | 63 ms | 0% |
| 200 | 20 | 190 ms | 66 ms | 0% |
| 400 | 40 | 240 ms | 73 ms | 0% |

**Maximum** (`STRESS=1`): about **145 req/s**, already at 16 users; more users only made
answers slower, with no errors. At one action per user every ~10 s that's about
**1,450 users at the limit, ~1,000 with good response times**. The limit is one CPU core:
Python runs this server's code on one core at a time.

**With people chatting to the AI** (200 map users held steady + N chatters, 8 server
threads, fake 8 s answers, 60 s per step):

| AI chatters | Map req/s | Recommend p50 / p95 | Read history p50 / p95 | AI chat p50 / p95 | Failed |
|---|---|---|---|---|---|
| 0 | 19.8 | 59 / 68 ms | 11 / 32 ms | – | 0 / 1,192 |
| 2 | 19.5 | 59 / 67 ms | 11 / 20 ms | 8.0 / 8.0 s | 0 / 1,165 |
| 4 | 19.9 | 59 / 67 ms | 11 / 30 ms | 8.0 / 8.0 s | 0 / 1,202 |
| 6 | 19.9 | 60 / 99 ms | 11 / 41 ms | 8.0 / 8.1 s | 0 / 1,211 |
| **8** | 17.1 | **690 / 4,800 ms** | **930 / 5,600 ms** | 8.0 / 8.0 s | 0 / 1,056 |
| **12** | 15.0 | **3,700 / 5,600 ms** | **3,600 / 5,800 ms** | 11 / 13 s | 0 / 891 |
| **16** | 12.2 | **9,500 / 14,000 ms** | **9,600 / 13,000 ms** | 15 / 17 s | 0 / 756 |

- **Up to 6 chatters the AI changes nothing:** recommendations stay around 60 ms.
- **From 8 chatters every thread can be waiting on Gemini at once**, so map requests queue
  behind the AI, even a 10 ms history read. The CPU is mostly idle; the server is out of
  threads, not power.
- **Map req/s drops as users go up** (19.8 → 12.2): each simulated user waits for an answer
  before its next action, so slower answers mean fewer requests per user.
- **AI answers top out at threads ÷ answer time = 8 ÷ 8 s = 1 chat per second** (measured
  0.76 → 0.93 → 0.97 chats/s at 8, 12, 16 chatters); more chatters only lengthen the queue.
- **No failures**, because everything finished within the 30 s timeout, but a 10 s wait for
  a recommendation is a failure to the user.

To rerun this table (terminal 2, with `serve.py` running; bash):

```bash
backend/.venv/Scripts/python backend/loadtest/run.py ai0 200 MapUser
for N in 2 4 6 8 12 16; do
  CHATTERS=$N backend/.venv/Scripts/python backend/loadtest/run.py ai$N $((200 + N)) MapUser ChatUser
done
```

**Conclusion:** without the AI, roughly 1,000 users at once. But every AI answer holds one
of the 8 server threads for its whole wait, so **8 people chatting at once make the app
slow for everyone**. That's the first thing to fix: limit how many AI calls run at once
(for example 4 of the 8 threads) and add threads, since waiting on Gemini costs almost no CPU.

**Limits of this test:**
- Your PC is not Railway. Railway's CPU is probably slower, so repeat the test on a
  staging copy for real numbers.
- Above ~500 users the test itself breaks on Windows (waitress can't hold more open
  connections). That's why the maximum comes from the `STRESS=1` run instead.
- Locust runs on the same computer, so it uses some of the CPU too.
