"""Deribit's public DVOL index (30-day implied volatility of Bitcoin options). Read-only, no account."""
from __future__ import annotations

import urllib.parse

import pandas as pd

from .http import get_json

BASE = "https://www.deribit.com/api/v2/public/get_volatility_index_data"


def dvol_daily(currency: str, start="2021-03-24") -> pd.Series:
    """Daily DVOL closes, asked for a year at a time (Deribit answers 400 to one request over the whole history)."""
    a, now, parts = pd.Timestamp(start, tz="UTC"), pd.Timestamp.now(tz="UTC").floor("h"), []
    while a < now:
        b = min(a + pd.Timedelta(days=300), now)
        parts.append(dvol(currency, a, b, "1D"))
        a = b
    s = pd.concat(parts)
    return s[~s.index.duplicated(keep="last")].sort_index().resample("1D").last()


def dvol(currency: str, start: pd.Timestamp, end: pd.Timestamp, resolution: str = "3600") -> pd.Series:
    """Hourly DVOL closes (annualized implied volatility in percent)."""
    rows, hi = [], int(end.timestamp() * 1000)
    lo = int(start.timestamp() * 1000)
    for _ in range(500):
        q = {"currency": currency, "start_timestamp": lo, "end_timestamp": hi, "resolution": resolution}
        js = get_json(f"{BASE}?{urllib.parse.urlencode(q)}")
        data = (js or {}).get("result", {}).get("data", [])
        if not data:
            break
        rows += data
        cont = js["result"].get("continuation")
        if not cont or cont <= lo:
            break
        hi = int(cont)
    if not rows:
        return pd.Series(dtype=float)
    df = pd.DataFrame(rows, columns=["ts", "open", "high", "low", "close"]).drop_duplicates("ts")
    s = pd.Series(df["close"].astype(float).values, index=pd.to_datetime(df["ts"], unit="ms", utc=True)).sort_index()
    return s
