"""booksignal live check — one command.

    python run.py [SYMBOL ...]        (default: BTCUSDT ETHUSDT)

Fetches a FRESH Binance depth snapshot (public data host, no API key),
computes the order-book feature table and the Liquidity Stress Score,
and prints a plain-language reading. Research only — no trading.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from booksignal.api import fetch_depth  # noqa: E402
from booksignal.features import BANDS_PCT, compute_features, reading  # noqa: E402

SYMBOLS = sys.argv[1:] or ["BTCUSDT", "ETHUSDT"]


def show(symbol: str) -> None:
    snap = fetch_depth(symbol, limit=1000)
    f = compute_features(snap, symbol)
    print(f"\n=== {symbol} — live depth snapshot ===")
    print(f"mid {f['mid']:,.2f} | spread {f['spread_bps']:.2f} bps | "
          f"microprice dev {f['microprice_dev_bps']:+.2f} bps")
    print(f"{'band':>8} {'bid $M':>10} {'ask $M':>10} {'imbalance':>10}")
    for i, b in enumerate(BANDS_PCT):
        print(f"±{b:>5.1f}% {f['bid_depth_usd'][i]/1e6:>10.2f} "
              f"{f['ask_depth_usd'][i]/1e6:>10.2f} {f['imbalance'][i]:>+10.2f}")
    comp = ", ".join(f"{k}={v:.2f}" for k, v in f["stress_components"].items())
    print(f"components: {comp}")
    print(reading(f))


if __name__ == "__main__":
    for sym in SYMBOLS:
        show(sym)
