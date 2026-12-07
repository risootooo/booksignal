"""Order-book feature engine and the Liquidity Stress Score (LSS).

Given one Binance depth snapshot we compute, per distance band around the
midprice (0.1%, 0.5%, 1%, 2%):

* **band depth** — cumulative quote-currency (USD) depth on each side;
* **imbalance** — (bid_depth - ask_depth) / (bid_depth + ask_depth) in [-1, 1];
* **depth slope / curvature** — from a linear fit of cumulative USD depth vs
  band width per side (slope) and the normalised second difference of the
  band depths (curvature).

Top-of-book features: spread (bps), midprice, and the **microprice**
(size-weighted price: (best_ask * bid_qty + best_bid * ask_qty) /
(bid_qty + ask_qty)) and its deviation from mid in bps.

Liquidity Stress Score (0-100, higher = more fragile book)
----------------------------------------------------------
Five components, each clipped to [0, 1], combined with fixed weights::

    LSS = 100 * (0.25 * spread_stress
               + 0.30 * imbalance_stress
               + 0.25 * thinness
               + 0.10 * microprice_stress
               + 0.10 * slope_asymmetry)

* spread_stress     = clip(spread_bps / 5, 0, 1)         (5 bps = fully stressed)
* imbalance_stress  = max |imbalance| across the 4 bands (one-sided book)
* thinness          = 1 - clip(depth_usd_within_2pct / REF_DEPTH_USD, 0, 1)
* microprice_stress = clip(|microprice - mid| / mid * 1e4 / 2, 0, 1)  (2 bps)
* slope_asymmetry   = |slope_bid - slope_ask| / (slope_bid + slope_ask)

REF_DEPTH_USD is a per-symbol "deep book" reference (BTCUSDT $60M, ETHUSDT
$25M within +-2%); it is a documented calibration constant, not a fitted
parameter. The score is a *fragility gauge*, not a price prediction.
"""

from __future__ import annotations

import numpy as np

BANDS_PCT = (0.1, 0.5, 1.0, 2.0)
REF_DEPTH_USD = {"BTCUSDT": 60_000_000.0, "ETHUSDT": 25_000_000.0}
DEFAULT_REF_DEPTH_USD = 10_000_000.0

_WEIGHTS = {
    "spread": 0.25,
    "imbalance": 0.30,
    "thinness": 0.25,
    "microprice": 0.10,
    "slope_asymmetry": 0.10,
}


def _levels(raw: list) -> tuple[np.ndarray, np.ndarray]:
    arr = np.asarray(raw, dtype=float)
    if arr.size == 0:
        return np.empty(0), np.empty(0)
    return arr[:, 0], arr[:, 1]


def band_depth_usd(prices: np.ndarray, qtys: np.ndarray, mid: float, band_pct: float, side: str) -> float:
    """Cumulative USD depth within +/-band_pct of mid on one side."""
    if prices.size == 0:
        return 0.0
    width = mid * band_pct / 100.0
    if side == "bid":
        mask = prices >= mid - width
    else:
        mask = prices <= mid + width
    return float(np.sum(prices[mask] * qtys[mask]))


def _slope_curvature(depths: list[float]) -> tuple[float, float]:
    """Slope (USD per %-band step, least squares) and normalised curvature."""
    x = np.asarray(BANDS_PCT, dtype=float)
    y = np.asarray(depths, dtype=float)
    slope = float(np.polyfit(x, y, 1)[0]) if len(x) > 1 else 0.0
    if len(y) >= 3 and y[-1] > 0:
        second = y[2] - 2 * y[1] + y[0]
        curvature = float(second / y[-1])
    else:
        curvature = 0.0
    return slope, curvature


def compute_features(snapshot: dict, symbol: str = "") -> dict:
    """Full feature dict for one depth snapshot."""
    bid_p, bid_q = _levels(snapshot["bids"])
    ask_p, ask_q = _levels(snapshot["asks"])
    if bid_p.size == 0 or ask_p.size == 0:
        raise ValueError("snapshot has an empty book side")

    best_bid, best_ask = float(bid_p[0]), float(ask_p[0])
    mid = (best_bid + best_ask) / 2.0
    spread_bps = (best_ask - best_bid) / mid * 1e4
    microprice = (best_ask * bid_q[0] + best_bid * ask_q[0]) / (bid_q[0] + ask_q[0])
    micro_dev_bps = (microprice - mid) / mid * 1e4

    bid_depths = [band_depth_usd(bid_p, bid_q, mid, b, "bid") for b in BANDS_PCT]
    ask_depths = [band_depth_usd(ask_p, ask_q, mid, b, "ask") for b in BANDS_PCT]
    imbalances = [
        (b - a) / (b + a) if (b + a) > 0 else 0.0 for b, a in zip(bid_depths, ask_depths)
    ]
    bid_slope, bid_curv = _slope_curvature(bid_depths)
    ask_slope, ask_curv = _slope_curvature(ask_depths)

    feats: dict = {
        "best_bid": best_bid,
        "best_ask": best_ask,
        "mid": mid,
        "spread_bps": float(spread_bps),
        "microprice": float(microprice),
        "microprice_dev_bps": float(micro_dev_bps),
        "bid_depth_usd": bid_depths,
        "ask_depth_usd": ask_depths,
        "imbalance": [float(x) for x in imbalances],
        "bid_slope": bid_slope,
        "ask_slope": ask_slope,
        "bid_curvature": bid_curv,
        "ask_curvature": ask_curv,
        "depth_usd_2pct": bid_depths[-1] + ask_depths[-1],
    }
    feats["stress_score"], feats["stress_components"] = liquidity_stress_score(feats, symbol)
    return feats


def liquidity_stress_score(feats: dict, symbol: str = "") -> tuple[float, dict]:
    """Composite Liquidity Stress Score in [0, 100] plus its components."""
    ref = REF_DEPTH_USD.get(symbol, DEFAULT_REF_DEPTH_USD)
    denom = abs(feats["bid_slope"]) + abs(feats["ask_slope"])
    components = {
        "spread": float(np.clip(feats["spread_bps"] / 5.0, 0, 1)),
        "imbalance": float(max(abs(x) for x in feats["imbalance"])),
        "thinness": float(1.0 - np.clip(feats["depth_usd_2pct"] / ref, 0, 1)),
        "microprice": float(np.clip(abs(feats["microprice_dev_bps"]) / 2.0, 0, 1)),
        "slope_asymmetry": float(abs(feats["bid_slope"] - feats["ask_slope"]) / denom)
        if denom > 0
        else 0.0,
    }
    score = 100.0 * sum(_WEIGHTS[k] * components[k] for k in _WEIGHTS)
    return float(np.clip(score, 0, 100)), components


def reading(feats: dict) -> str:
    """One plain-language reading of a feature dict."""
    s = feats["stress_score"]
    if s >= 60:
        level = "HIGH stress — book is fragile; a market order can move price a long way"
    elif s >= 35:
        level = "ELEVATED stress — liquidity is uneven; slippage risk is above normal"
    elif s >= 20:
        level = "MODERATE — book is serviceable but not deep on both sides"
    else:
        level = "CALM — deep, balanced book; liquidity looks healthy"
    imb = feats["imbalance"][-1]
    side = "bid-heavy" if imb > 0.1 else "ask-heavy" if imb < -0.1 else "balanced"
    return (
        f"LSS {s:.1f}/100: {level}. Book within ±2% is {side} "
        f"(imbalance {imb:+.2f}), spread {feats['spread_bps']:.2f} bps, "
        f"±2% depth ${feats['depth_usd_2pct']/1e6:.1f}M."
    )
