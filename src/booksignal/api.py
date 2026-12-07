"""Binance public market-data access (no API key, read-only).

Hosts: ``api.binance.com`` is geo-blocked from some regions (HTTP 451);
``data-api.binance.vision`` is Binance's public data host serving the same
``/api/v3`` paths. We try the vision host first and fall back to the main
host. Research only: this module never touches authenticated endpoints.
"""

from __future__ import annotations

import time
from typing import Any

import requests

HOSTS = ("https://data-api.binance.vision", "https://api.binance.com")
TIMEOUT = 20


def _get(path: str, params: dict[str, Any]) -> Any:
    last_exc: Exception | None = None
    for host in HOSTS:
        try:
            resp = requests.get(f"{host}{path}", params=params, timeout=TIMEOUT)
            resp.raise_for_status()
            return resp.json()
        except Exception as exc:  # noqa: BLE001 - try next host
            last_exc = exc
    raise RuntimeError(f"all Binance hosts failed for {path}: {last_exc}")


def fetch_depth(symbol: str, limit: int = 1000) -> dict:
    """One order-book depth snapshot: {'bids': [[price, qty], ...], 'asks': ...}."""
    return _get("/api/v3/depth", {"symbol": symbol, "limit": limit})


def parse_klines(raw: list[list]) -> list[dict]:
    """Convert raw Binance kline arrays into plain dicts (floats/ints)."""
    out = []
    for row in raw:
        out.append(
            {
                "open_time": int(row[0]),
                "open": float(row[1]),
                "high": float(row[2]),
                "low": float(row[3]),
                "close": float(row[4]),
                "volume": float(row[5]),
                "close_time": int(row[6]),
                "quote_volume": float(row[7]),
                "trades": int(row[8]),
                "taker_buy_base": float(row[9]),
                "taker_buy_quote": float(row[10]),
            }
        )
    return out


def fetch_klines(
    symbol: str,
    interval: str = "1m",
    start_ms: int | None = None,
    end_ms: int | None = None,
    pause: float = 0.25,
) -> list[dict]:
    """Paginated kline download (1000 rows per call) between start/end (ms)."""
    rows: list[dict] = []
    cursor = start_ms
    while True:
        params: dict[str, Any] = {"symbol": symbol, "interval": interval, "limit": 1000}
        if cursor is not None:
            params["startTime"] = cursor
        if end_ms is not None:
            params["endTime"] = end_ms
        batch = parse_klines(_get("/api/v3/klines", params))
        if not batch:
            break
        rows.extend(batch)
        if len(batch) < 1000:
            break
        cursor = batch[-1]["open_time"] + 1
        if end_ms is not None and cursor > end_ms:
            break
        time.sleep(pause)
    return rows
