"""Download 1m klines for the event-study window into data/ as CSV.

Usage: python scripts/fetch_klines.py [days] [symbol ...]
Defaults: 30 days, BTCUSDT ETHUSDT. Source: Binance public data host
(data-api.binance.vision), no API key.
"""

import sys
import time
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from booksignal.api import fetch_klines  # noqa: E402

DAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 30
SYMBOLS = sys.argv[2:] or ["BTCUSDT", "ETHUSDT"]
OUT = Path(__file__).resolve().parents[1] / "data"

end_ms = int(time.time() * 1000)
start_ms = end_ms - DAYS * 24 * 3600 * 1000

for sym in SYMBOLS:
    rows = fetch_klines(sym, "1m", start_ms=start_ms, end_ms=end_ms)
    df = pd.DataFrame(rows)
    df["datetime"] = pd.to_datetime(df["open_time"], unit="ms", utc=True)
    path = OUT / f"{sym.lower()}_1m.csv"
    df.to_csv(path, index=False)
    print(f"{sym}: {len(df)} rows -> {path} ({path.stat().st_size/1e6:.1f} MB)")
