"""Free historical Kalshi data from its public, unauthenticated market-data endpoints.

Read-only: no account, no keys, no orders. Only GET requests for public market data.
"""
from __future__ import annotations

import math
import urllib.parse

import pandas as pd

from .http import get_json

BASE = "https://api.elections.kalshi.com/trade-api/v2"


def _cents(obj, key: str):
    """Read a price in cents from old (int cents) or new (`*_dollars` string) API fields."""
    if obj is None:
        return None
    if isinstance(obj, dict):
        if obj.get(key) is not None:
            return float(obj[key])
        d = obj.get(f"{key}_dollars")
        if d is not None:
            return float(d) * 100
    return None


def settled_markets(series: str, min_close=None, max_close=None, max_pages: int = 2000) -> pd.DataFrame:
    """All settled markets in a series (e.g. KXBTCD = Bitcoin price), optionally within a close-time window.

    Recent markets come from /markets, older ones from /historical/markets.
    """
    rows = []
    for path in ("/markets", "/historical/markets"):
        cursor = ""
        for _ in range(max_pages):
            q = {"series_ticker": series, "limit": 1000}
            if path == "/markets":
                q["status"] = "settled"
            if min_close is not None:
                q["min_close_ts"] = int(pd.Timestamp(min_close).timestamp())
            if max_close is not None:
                q["max_close_ts"] = int(pd.Timestamp(max_close).timestamp())
            if cursor:
                q["cursor"] = cursor
            js = get_json(f"{BASE}{path}?{urllib.parse.urlencode(q)}", missing_ok=True)
            if not js:
                break
            for m in js.get("markets", []):
                if m.get("result") not in ("yes", "no"):
                    continue
                rows.append({
                    "ticker": m["ticker"],
                    "event_ticker": m.get("event_ticker"),
                    "open_time": m.get("open_time"),
                    "close_time": m.get("close_time") or m.get("expiration_time"),
                    "result": m["result"],
                    "strike_type": m.get("strike_type"),
                    "floor_strike": m.get("floor_strike"),
                    "cap_strike": m.get("cap_strike"),
                    "volume": m.get("volume") or m.get("volume_fp"),
                })
            cursor = js.get("cursor") or ""
            if not cursor or not js.get("markets"):
                break
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df.drop_duplicates("ticker")
    for c in ("open_time", "close_time"):
        df[c] = pd.to_datetime(df[c], utc=True, errors="coerce")
    for c in ("floor_strike", "cap_strike", "volume"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    if min_close is not None:
        df = df[df["close_time"] >= pd.Timestamp(min_close)]
    if max_close is not None:
        df = df[df["close_time"] < pd.Timestamp(max_close)]
    return df.sort_values("close_time").reset_index(drop=True)


def candles(series: str, ticker: str, start: pd.Timestamp, end: pd.Timestamp, interval_min: int = 60) -> pd.DataFrame:
    """Hourly (default) candles with best YES bid/ask at each bar close, in cents."""
    q = {"start_ts": int(start.timestamp()), "end_ts": int(end.timestamp()), "period_interval": interval_min}
    js = None
    for path in (f"/series/{series}/markets/{ticker}/candlesticks", f"/historical/markets/{ticker}/candlesticks"):
        js = get_json(f"{BASE}{path}?{urllib.parse.urlencode(q)}", missing_ok=True)
        if js and js.get("candlesticks"):
            break
    rows = []
    for c in (js or {}).get("candlesticks", []):
        rows.append({
            "ts": pd.to_datetime(c["end_period_ts"], unit="s", utc=True),
            "yes_bid": _cents(c.get("yes_bid"), "close"),
            "yes_ask": _cents(c.get("yes_ask"), "close"),
            "last": _cents(c.get("price"), "close"),
            "volume": c.get("volume"),
        })
    return pd.DataFrame(rows).set_index("ts").sort_index() if rows else pd.DataFrame()


def taker_fee_cents(price_cents: float, contracts: int = 1) -> float:
    """Kalshi general taker fee: ceil(0.07 * C * P * (1-P)) dollars, rounded up to the cent."""
    p = price_cents / 100.0
    return math.ceil(round(0.07 * contracts * p * (1 - p) * 100, 6))
