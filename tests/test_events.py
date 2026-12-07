import numpy as np
import pandas as pd

from booksignal.events import build_frame, evaluate, rank_auc


def test_rank_auc_perfect_and_reverse():
    labels = np.array([0, 0, 1, 1])
    assert rank_auc(np.array([0.1, 0.2, 0.8, 0.9]), labels) == 1.0
    assert rank_auc(np.array([0.9, 0.8, 0.2, 0.1]), labels) == 0.0
    assert 0.0 <= rank_auc(np.array([0.5, 0.5, 0.5, 0.5]), labels) <= 1.0


def synthetic_klines(n=4000, seed=11):
    rng = np.random.default_rng(seed)
    rets = rng.normal(0, 0.0008, n)
    rets[2500:2505] += 0.01  # one violent patch
    close = 100.0 * np.exp(np.cumsum(rets))
    open_ = np.concatenate([[100.0], close[:-1]])
    high = np.maximum(open_, close) * (1 + np.abs(rng.normal(0, 0.0004, n)))
    low = np.minimum(open_, close) * (1 - np.abs(rng.normal(0, 0.0004, n)))
    vol = rng.uniform(5, 50, n)
    return pd.DataFrame(
        {
            "open_time": np.arange(n) * 60_000,
            "open": open_,
            "high": high,
            "low": low,
            "close": close,
            "volume": vol,
            "quote_volume": vol * close,
            "taker_buy_base": vol * rng.uniform(0.3, 0.7, n),
        }
    )


def test_event_study_plumbing():
    frame = build_frame(synthetic_klines())
    for col in ("vol_z", "range_z", "flow_imb", "proxy_stress", "event", "fwd_abs_5"):
        assert col in frame.columns
    assert frame["proxy_stress"].between(0, 100).all()
    res = evaluate(frame)
    assert res["n_minutes"] > 1000
    assert 0.0 <= res["base_rate"] <= 1.0
    assert 0.0 <= res["auc_proxy_stress"] <= 1.0
    assert res["n_events"] >= 0
