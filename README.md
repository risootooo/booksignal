# booksignal

**Crypto order-book liquidity & flash-crash early-warning engine.**

Crypto desks get blindsided the same way every time: the book looks fine,
then liquidity vanishes in seconds, spreads blow out, and a routine order
walks the price several percent. booksignal watches the *structure* of the
Binance order book — not just price — and compresses it into one number,
the **Liquidity Stress Score (LSS, 0–100)**, designed to rise *before* the
move, while there is still time to widen limits, cut size, or pause algos.

Research only. No trading, no wallets, no API keys — Binance **public**
market data (`data-api.binance.vision`, the public data host for the same
`/api/v3` paths; `api.binance.com` is geo-blocked from some regions).

## What it does

1. **Order-book feature engine** (`src/booksignal/features.py`) — from one
   depth snapshot: bid/ask USD depth and imbalance at ±0.1/0.5/1/2% bands,
   microprice vs midprice deviation, spread, depth slope & curvature per
   side, and the composite LSS:

   ```
   LSS = 100 × (0.25·spread_stress + 0.30·imbalance_stress + 0.25·thinness
              + 0.10·microprice_stress + 0.10·slope_asymmetry)
   ```
   Each component is clipped to [0, 1]; the full formula and calibration
   constants are documented in the module docstring.

2. **Live one-command check** — `python run.py` fetches fresh snapshots for
   BTCUSDT and ETHUSDT and prints the feature table + a plain-language
   reading. `scripts/sample_live.py` logs an LSS time series.

3. **Historical event study** (`src/booksignal/events.py`) — see the
   honesty note below for exactly what this can and cannot test.

## Run it

```bash
pip install -e .            # or just have numpy/pandas/requests available
python run.py               # live LSS for BTCUSDT + ETHUSDT
python scripts/fetch_klines.py 30 BTCUSDT ETHUSDT   # refresh study data
python scripts/run_event_study.py                   # rebuild results/
pytest                      # 11 tests
```

## Verified results

### Live book engine (real snapshots, 7 Dec 2026, ~14:57–15:00 UTC)

24 snapshots sampled over ~2.5 minutes (`results/live_sample.csv`):
BTCUSDT LSS ranged **18.3–34.5**, ETHUSDT **11.6–22.1** — both books calm
to moderate, no stress episode in the window. One full `run.py` output is
saved in `results/live_example.txt` (BTC LSS 22.6, ETH LSS 13.0 at capture).

### Historical event study — kline-proxy study (labelled, not book data)

> **Honesty note.** Free historical Binance *order-book* data does not
> exist, so history cannot be tested with the live book features. The
> study below uses proxies computable from 1-minute klines (volume
> z-score, range expansion, taker-flow imbalance, momentum) combined into
> a separate **proxy stress score** with its own fixed formula. It tests
> whether *liquidity-stress-like conditions* precede violent moves — it
> does **not** validate the live LSS itself. The two instruments are
> reported separately, always.

Window: **2026-11-07 14:56 UTC → 2026-12-07 14:55 UTC** (30 days of 1m
klines, 43,200 bars/symbol; 41,751 usable minutes after the 24h trailing
warmup). Event = forward 5-minute |log return| > 3× trailing 24h 5-minute
volatility, 60-minute cooldown (definition frozen before evaluation).

| symbol | events | base rate | proxy AUC | top-decile hit rate | lift | Spearman (score vs fwd \|move\|) |
|---|---|---|---|---|---|---|
| BTCUSDT | 149 | 0.357% | 0.605 | 0.766% | 2.15× | 0.105 |
| ETHUSDT | 143 | 0.343% | 0.606 | 0.647% | 1.89× | 0.132 |

Single-proxy AUCs: range expansion is the strongest ingredient (BTC
0.647, ETH 0.626); momentum helps slightly (0.554 / 0.534); **volume
z-score alone is worthless (0.498 / 0.486) and taker-flow imbalance is
worse than coin-flip as an absolute value (0.441 / 0.468)**. Median proxy
score in the 5 minutes before events: 17.6 (BTC) vs 13.1 overall.

**Reading:** the signal is real but modest — a top-decile stress reading
roughly doubles the odds of a violent next 5 minutes, from a very low
base rate (~0.35%). That is an early-warning *tilt*, useful for risk
throttling, not a crash oracle. Full numbers: `results/event_study.md`.

## Limitations

- REST depth snapshots are capped at 1,000 levels per side; on BTCUSDT
  the returned book may not span the full ±2% band, so the ±2% depth (and
  the thinness component) is a lower bound. A production version needs
  the websocket diff-depth stream with a locally maintained book.
- The LSS calibration constants (e.g. $60M "deep book" reference for BTC)
  are documented judgement calls, not fitted parameters.
- The historical study validates kline proxies, not the book score —
  validating the LSS historically requires paid/archived book data or a
  long forward collection run (the sampler is built for exactly that).
- Binance spot only; no futures basis, no cross-exchange view, no
  spoofing detection.

## Product / funding angle

Desks, prop shops and execution algos pay for risk telemetry that arrives
*before* slippage, not after. booksignal's wedge is a single interpretable
score + alert feed per symbol/venue, sold as an API/webhook subscription
(see `PITCH.md`). The honest backtest discipline in this repo — frozen
event definitions, base rates printed next to every hit rate — is the
sales pitch to quant buyers who have been burned by curve-fit vendors.

## Layout

```
run.py                  live one-command LSS check
src/booksignal/         api.py (public data), features.py (book engine + LSS),
                        events.py (event study)
scripts/                fetch_klines.py, run_event_study.py, sample_live.py
data/                   30 days of 1m klines, BTCUSDT + ETHUSDT (real)
results/                event_study.{json,md}, live_sample.csv, live_example.txt
tests/                  feature maths, event plumbing, recorded-API fixtures
```

MIT license. Built by Samrat Banerjee.
