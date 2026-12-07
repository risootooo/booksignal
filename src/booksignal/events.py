"""Historical event study on kline-derived liquidity proxies.

Honesty note: free historical *order-book* data for Binance does not exist,
so the historical study cannot use the live book features. Instead it uses
proxies computable from 1-minute klines, all known at minute t (no
look-ahead):

* ``vol_z``       — quote-volume z-score vs trailing 24h
* ``range_z``     — (high-low)/close vs trailing 24h median (range expansion)
* ``flow_imb``    — taker-buy share of base volume, centred: 2*share - 1
* ``mom_5``       — trailing 5-minute return (in trailing-vol units)

Composite **proxy stress score** (0-100): percentile-free fixed formula
documented in ``proxy_stress`` — a blend of volume shock, range expansion
and one-sided flow. It is a *different instrument* from the live book LSS
and results are reported separately.

Event definition (objective, frozen before evaluation): minute t is an
event start if the forward 5-minute absolute log return exceeds
``EVENT_K`` x the trailing 24h 5-minute volatility, with a 60-minute
cooldown so overlapping windows are not double-counted.

Metrics: base rate, hit rate in the top score decile, rank AUC
(Mann-Whitney) of score vs event label, Spearman correlation of score
with forward absolute return, and the same for each single proxy.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

EVENT_K = 3.0
COOLDOWN_MIN = 60
HORIZON = 5  # forward minutes


def rank_auc(scores: np.ndarray, labels: np.ndarray) -> float:
    """Mann-Whitney AUC via average ranks (ties handled)."""
    scores = np.asarray(scores, dtype=float)
    labels = np.asarray(labels, dtype=int)
    order = np.argsort(scores, kind="mergesort")
    ranks = np.empty(len(scores), dtype=float)
    sorted_scores = scores[order]
    i = 0
    while i < len(scores):
        j = i
        while j + 1 < len(scores) and sorted_scores[j + 1] == sorted_scores[i]:
            j += 1
        ranks[order[i : j + 1]] = (i + j) / 2.0 + 1.0
        i = j + 1
    n_pos = labels.sum()
    n_neg = len(labels) - n_pos
    if n_pos == 0 or n_neg == 0:
        return float("nan")
    return float((ranks[labels == 1].sum() - n_pos * (n_pos + 1) / 2.0) / (n_pos * n_neg))


def build_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Add proxy features and forward labels to a 1m kline frame."""
    d = df.sort_values("open_time").reset_index(drop=True).copy()
    close = d["close"].astype(float)
    logret = np.log(close / close.shift(1))
    d["logret"] = logret

    win = 24 * 60  # trailing 24h in minutes
    qv = d["quote_volume"].astype(float)
    d["vol_z"] = (qv - qv.rolling(win).mean()) / qv.rolling(win).std()
    rng = (d["high"] - d["low"]) / close
    d["range_z"] = rng / rng.rolling(win).median()
    share = d["taker_buy_base"] / d["volume"].replace(0, np.nan)
    d["flow_imb"] = (2 * share - 1).fillna(0.0)
    vol_1m = logret.rolling(win).std()
    d["mom_5"] = logret.rolling(5).sum() / (vol_1m * np.sqrt(5))

    # forward 5-minute absolute return and trailing 5m vol for the threshold
    d["fwd_abs_5"] = np.log(close.shift(-HORIZON) / close).abs()
    trail_5 = logret.rolling(5).sum().rolling(win).std()
    d["event"] = (d["fwd_abs_5"] > EVENT_K * trail_5).astype(float)
    d.loc[trail_5.isna(), "event"] = np.nan
    d["proxy_stress"] = proxy_stress(d)
    return d


def proxy_stress(d: pd.DataFrame) -> pd.Series:
    """Fixed-formula proxy stress score in [0, 100] (see module docstring)."""
    vol_c = np.clip(d["vol_z"].fillna(0) / 4.0, 0, 1)          # z=4 -> max
    rng_c = np.clip((d["range_z"].fillna(1) - 1.0) / 2.0, 0, 1)  # 3x median -> max
    flow_c = d["flow_imb"].abs().clip(0, 1)
    return 100.0 * (0.4 * vol_c + 0.35 * rng_c + 0.25 * flow_c)


def select_events(d: pd.DataFrame) -> np.ndarray:
    """Event-start indices with the frozen cooldown applied."""
    idx = np.flatnonzero(d["event"].to_numpy() == 1.0)
    chosen, last = [], -10**9
    for i in idx:
        if i - last >= COOLDOWN_MIN:
            chosen.append(i)
            last = i
    return np.asarray(chosen, dtype=int)


def evaluate(d: pd.DataFrame) -> dict:
    """Event-study metrics for the composite score and each proxy."""
    valid = d.dropna(subset=["proxy_stress", "event", "fwd_abs_5"]).reset_index(drop=True)
    event_idx = set(select_events(valid).tolist())
    labels_all = np.zeros(len(valid), dtype=int)
    labels_all[list(event_idx)] = 1
    # evaluation rows: minutes where a full trailing window exists
    scores = valid["proxy_stress"].to_numpy()
    out: dict = {
        "n_minutes": int(len(valid)),
        "n_events": int(labels_all.sum()),
        "base_rate": float(labels_all.mean()),
        "event_k": EVENT_K,
        "horizon_min": HORIZON,
        "cooldown_min": COOLDOWN_MIN,
    }
    decile_cut = np.quantile(scores, 0.9)
    top = scores >= decile_cut
    out["top_decile_hit_rate"] = float(labels_all[top].mean()) if top.any() else float("nan")
    out["lift_vs_base"] = out["top_decile_hit_rate"] / out["base_rate"] if out["base_rate"] else float("nan")
    out["auc_proxy_stress"] = rank_auc(scores, labels_all)
    out["spearman_score_fwdabs"] = float(
        pd.Series(scores).corr(pd.Series(valid["fwd_abs_5"].to_numpy()), method="spearman")
    )
    for col in ("vol_z", "range_z", "flow_imb", "mom_5"):
        v = valid[col].to_numpy(dtype=float)
        ok = np.isfinite(v)
        out[f"auc_{col}"] = rank_auc(np.abs(v[ok]), labels_all[ok]) if col != "flow_imb" else rank_auc(np.abs(v[ok]), labels_all[ok])
    # event-window detail: median score in the 5 minutes before event starts
    if event_idx:
        pre = [scores[max(0, i - 5) : i] for i in sorted(event_idx) if i >= 1]
        pre = [p for p in pre if len(p)]
        out["median_pre_event_score"] = float(np.median(np.concatenate(pre))) if pre else float("nan")
        out["median_score_all"] = float(np.median(scores))
    return out
