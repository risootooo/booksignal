import json
from pathlib import Path

import numpy as np
import pytest

from booksignal.features import compute_features, liquidity_stress_score

FIXTURES = Path(__file__).parent / "fixtures"


def book(bid_levels, ask_levels):
    return {
        "bids": [[str(p), str(q)] for p, q in bid_levels],
        "asks": [[str(p), str(q)] for p, q in ask_levels],
    }


def symmetric_book():
    bids = [(100.0 - 0.05 * i, 1.0) for i in range(50)]
    asks = [(100.05 + 0.05 * i, 1.0) for i in range(50)]
    # shift asks so best ask is 100.05 -> mid 100.025; make exact mirror:
    bids = [(100.0 - 0.05 * i, 1.0) for i in range(50)]
    asks = [(100.1 + 0.05 * i, 1.0) for i in range(50)]
    return book(bids, asks)


def test_imbalance_bounds_random_books():
    rng = np.random.default_rng(7)
    for _ in range(50):
        mid = 100.0
        bids = [(mid - rng.uniform(0.01, 3), rng.uniform(0.01, 5)) for _ in range(100)]
        asks = [(mid + rng.uniform(0.01, 3), rng.uniform(0.01, 5)) for _ in range(100)]
        bids.sort(key=lambda x: -x[0])
        asks.sort(key=lambda x: x[0])
        f = compute_features(book(bids, asks))
        for imb in f["imbalance"]:
            assert -1.0 <= imb <= 1.0


def test_symmetric_book_zero_imbalance():
    f = compute_features(symmetric_book())
    for imb in f["imbalance"]:
        assert abs(imb) < 0.05


def test_microprice_between_bid_and_ask():
    f = compute_features(symmetric_book())
    assert f["best_bid"] <= f["microprice"] <= f["best_ask"]
    # bid-heavy top of book pulls microprice toward the ask
    heavy_bids = book([(100.0, 10.0), (99.9, 1.0)], [(100.1, 1.0), (100.2, 1.0)])
    f2 = compute_features(heavy_bids)
    assert f2["microprice"] > f2["mid"]


def test_one_sided_book_positive_imbalance():
    bids = [(100.0 - 0.05 * i, 50.0) for i in range(50)]
    asks = [(100.1 + 0.05 * i, 0.1) for i in range(50)]
    f = compute_features(book(bids, asks))
    assert f["imbalance"][-1] > 0.9


def test_score_always_in_range():
    rng = np.random.default_rng(3)
    for _ in range(50):
        bids = [(100.0 - rng.uniform(0.01, 2), rng.uniform(0, 10)) for _ in range(80)]
        asks = [(100.05 + rng.uniform(0.01, 2), rng.uniform(0, 10)) for _ in range(80)]
        bids.sort(key=lambda x: -x[0])
        asks.sort(key=lambda x: x[0])
        f = compute_features(book(bids, asks), "BTCUSDT")
        assert 0.0 <= f["stress_score"] <= 100.0
        score, comp = liquidity_stress_score(f, "BTCUSDT")
        assert score == pytest.approx(f["stress_score"])
        assert all(0.0 <= v <= 1.0 for v in comp.values())


def test_empty_side_raises():
    with pytest.raises(ValueError):
        compute_features({"bids": [], "asks": [["100", "1"]]})


def test_recorded_fixture_features():
    snap = json.loads((FIXTURES / "depth_btcusdt.json").read_text())
    f = compute_features(snap, "BTCUSDT")
    assert f["mid"] > 0
    assert f["spread_bps"] >= 0
    assert f["best_bid"] < f["best_ask"]
    assert 0.0 <= f["stress_score"] <= 100.0
    assert len(f["imbalance"]) == 4
