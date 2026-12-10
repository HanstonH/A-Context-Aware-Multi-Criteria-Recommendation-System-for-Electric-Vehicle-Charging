"""Run one load-test step and print a one-line summary.

    python backend/loadtest/run.py <label> <users> [MapUser] [ChatUser]

Ramps up to <users> over about 20 s, resets the numbers, then measures for 60 s, so the
result shows steady use rather than the ramp. Raw CSVs go to backend/loadtest/out/.
Environment: STRESS=1 (no pauses), CHATTERS=<n> (with ChatUser), HOST (default
http://127.0.0.1:8100; point it at a staging server to test that instead).
"""

import csv
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE / "out"


def main() -> None:
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    label, users = sys.argv[1], int(sys.argv[2])
    classes = sys.argv[3:] or ["MapUser"]
    rate = max(5, users // 20)  # users added per second
    OUT.mkdir(exist_ok=True)
    cmd = [
        sys.executable, "-m", "locust",
        "-f", str(HERE / "locustfile.py"),
        "--headless", "--only-summary", "--loglevel", "ERROR",
        "-H", os.getenv("HOST", "http://127.0.0.1:8100"),
        "-u", str(users), "-r", str(rate),
        "-t", f"{users // rate + 60}s",
        "--reset-stats",  # count only after every user has started
        "--csv", str(OUT / label),
        *classes,
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=open(OUT / f"{label}.err", "w"))

    with open(OUT / f"{label}_stats.csv", encoding="utf-8") as f:
        rows = {r["Name"]: r for r in csv.DictReader(f)}
    total, rec = rows["Aggregated"], rows.get("POST /api/recommend", {})
    n, failed = int(total["Request Count"]), int(total["Failure Count"])
    print(
        f"{label:>10} | users {users:>5} | {float(total['Requests/s']):6.1f} req/s | "
        f"all p50 {total['50%']:>5} ms p95 {total['95%']:>6} ms | "
        f"recommend p95 {rec.get('95%', '-'):>6} ms | failed {failed}/{n} ({100 * failed / max(n, 1):.1f}%)"
    )
    for name, r in rows.items():
        if name != "Aggregated":
            print(f"{'':12}{name:30s} p50 {r['50%']:>6} ms  p95 {r['95%']:>6} ms  failed {r['Failure Count']}")


if __name__ == "__main__":
    main()
