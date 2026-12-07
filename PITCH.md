# booksignal — pitch

## Customer
Crypto trading desks, prop firms, market-making shops and execution-algo
providers running size on Binance and other large venues.

## Pain
Liquidity failure is the tail risk nobody sees coming. The book looks
deep until the moment it isn't: depth pulls, spreads gap, and a desk
discovers its slippage model was fiction — usually during the exact
volatility spike when it can least afford it. Existing tooling reports
price and volume *after* the move. Nobody sells a simple, honest,
*pre-move* liquidity-fragility gauge.

## Wedge
One interpretable number — the **Liquidity Stress Score (0–100)** — built
from order-book structure (band imbalance, depth thinness, spread,
microprice deviation, depth-slope asymmetry), streamed per symbol with
alerts when it crosses desk-set thresholds. Open methodology, frozen
definitions, published base rates: the anti-curve-fit signal vendor.

Validated so far (public repo, reproducible): the live engine runs on
real Binance snapshots today; a 30-day, 292-event historical study of
liquidity-stress proxies shows a top-decile stress reading ≈ **2× the
base rate** of a violent move in the next 5 minutes. Modest, real, and
stated as such — which is precisely why quant buyers will trust the feed.

## Product path
1. **Now:** open-source engine + live LSS for BTC/ETH spot (this repo).
2. **Next:** websocket book maintenance, 20+ symbols, futures venues,
   alert webhooks, forward-validation dashboard (the score judged live,
   in public, every day).
3. **Then:** cross-exchange composite, spoofing/pull detection, and an
   execution-cost API ("what will this order actually cost right now?").

## Pricing idea
- Free: delayed LSS for BTC/ETH (open-source goodwill, top of funnel).
- **Desk plan: $499/month per venue** — real-time scores, alerts, API.
- **Pro plan: $2,000/month** — all venues, execution-cost API, custom
  thresholds, SLA. One avoided bad fill pays for a year.

## Ask
Pre-seed to fund 2 engineers for 9 months: websocket infrastructure,
forward-validation run, and the first 10 paying desk pilots.
