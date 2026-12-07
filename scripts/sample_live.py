"""Sample live depth snapshots for a few minutes and log the LSS series.

Usage: python scripts/sample_live.py [n_snapshots] [interval_seconds]
Appends rows to results/live_sample.csv. Evidence for the LIVE book engine
(as opposed to the historical kline-proxy study).
"""

import csv
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from booksignal.api import fetch_depth  # noqa: E402
from booksignal.features import compute_features  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 12
GAP = float(sys.argv[2]) if len(sys.argv) > 2 else 10.0
OUT = ROOT / "results" / "live_sample.csv"
new = not OUT.exists()
rows = []
for i in range(N):
    for sym in ("BTCUSDT", "ETHUSDT"):
        f = compute_features(fetch_depth(sym, limit=1000), sym)
        rows.append(
            {
                "ts_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "symbol": sym,
                "mid": round(f["mid"], 2),
                "spread_bps": round(f["spread_bps"], 3),
                "imbalance_2pct": round(f["imbalance"][-1], 3),
                "depth_usd_2pct": round(f["depth_usd_2pct"]),
                "stress_score": round(f["stress_score"], 1),
            }
        )
        print(rows[-1])
    if i < N - 1:
        time.sleep(GAP)
with OUT.open("a", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
    if new:
        w.writeheader()
    w.writerows(rows)
print(f"wrote {len(rows)} rows -> {OUT}")
