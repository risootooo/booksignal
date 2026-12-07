import json
from pathlib import Path

from booksignal.api import parse_klines

FIXTURES = Path(__file__).parent / "fixtures"


def test_parse_recorded_klines():
    raw = json.loads((FIXTURES / "klines_btcusdt.json").read_text())
    rows = parse_klines(raw)
    assert len(rows) == len(raw) == 5
    r = rows[0]
    assert r["open"] > 0 and r["high"] >= r["low"] > 0
    assert r["close_time"] > r["open_time"]
    assert 0 <= r["taker_buy_base"] <= r["volume"] + 1e-9


def test_parse_empty():
    assert parse_klines([]) == []
