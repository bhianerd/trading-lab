"""Coinbase's own futures data, read from public endpoints (no account, no keys):

- Coinbase International Exchange perpetual funding history (hourly), e.g. BTC-PERP:
  https://api.international.coinbase.com/api/v1/instruments/BTC-PERP/funding
- Coinbase's US perpetual-style futures (nano BTC "BIP", nano ETH "ETP", listed July 2025) and spot, daily candles:
  https://api.coinbase.com/api/v3/brokerage/market/products/<id>/candles
Coinbase does not publish a free history of the US perps' funding payments, so their funding is estimated from the
perp's daily premium over Coinbase spot (US perp funding is set from that premium).
"""
from __future__ import annotations

import pandas as pd

from .http import MIN_GAP, get_json

INTX = "https://api.international.coinbase.com/api/v1"
ADV = "https://api.coinbase.com/api/v3/brokerage/market"
MIN_GAP["api.international.coinbase.com"] = 0.15
MIN_GAP["api.coinbase.com"] = 0.15


def intx_funding_daily(instrument: str, since: str = "2022-01-01") -> pd.Series:
    """Daily sum of Coinbase International's hourly funding rates (positive: longs pay shorts)."""
    rows, off = [], 0
    stop = pd.Timestamp(since, tz="UTC")
    for _ in range(2000):
        js = get_json(f"{INTX}/instruments/{instrument}/funding?result_limit=100&result_offset={off}", cache=False) or {}
        res = js.get("results", [])
        if not res:
            break
        rows += res
        off += len(res)
        oldest = pd.to_datetime(res[-1].get("event_time"), utc=True)
        if oldest < stop:
            break
    if not rows:
        return pd.Series(dtype=float)
    df = pd.DataFrame(rows)
    s = pd.Series(pd.to_numeric(df["funding_rate"], errors="coerce").values,
                  index=pd.to_datetime(df["event_time"], utc=True)).sort_index()
    s = s[~s.index.duplicated()]
    return s.resample("1D").sum(min_count=1)


def us_perp_ids() -> dict[str, str]:
    """Product ids of Coinbase's US perpetual-style futures, by coin (e.g. {'BTC': 'BIP-20DEC30-CDE'})."""
    js = get_json(f"{ADV}/products?product_type=FUTURE&contract_expiry_type=PERPETUAL", cache=False) or {}
    out = {}
    for p in js.get("products", []):
        pid = str(p.get("product_id", ""))
        det = p.get("future_product_details") or {}
        root = str(det.get("contract_root_unit") or det.get("group_description") or p.get("display_name") or "").upper()
        for coin, code in (("BTC", "BIP"), ("ETH", "ETP")):
            if coin not in out and (pid.startswith(code + "-") or (coin in root and "PERP" in root)):
                out[coin] = pid
    return out


def candles_daily(product_id: str, start: str, end: str) -> pd.Series:
    a, b = pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
    out = []
    t = a
    while t <= b:
        u = min(t + pd.Timedelta(days=340), b)
        js = get_json(f"{ADV}/products/{product_id}/candles?start={int(t.timestamp())}&end={int(u.timestamp())}"
                      f"&granularity=ONE_DAY", cache=False, missing_ok=True) or {}
        out += js.get("candles", [])
        t = u + pd.Timedelta(days=1)
    if not out:
        return pd.Series(dtype=float)
    df = pd.DataFrame(out)
    s = pd.Series(pd.to_numeric(df["close"]).values, index=pd.to_datetime(pd.to_numeric(df["start"]), unit="s", utc=True))
    return s[~s.index.duplicated()].sort_index()


def us_perp_funding_estimate(coin: str, perp_id: str, start: str, end: str) -> pd.Series:
    """Daily funding estimated from the US perp's premium over Coinbase spot (7-day average of daily close premiums)."""
    perp = candles_daily(perp_id, start, end)
    spot = candles_daily(f"{coin}-USD", start, end)
    if perp.empty or spot.empty:
        return pd.Series(dtype=float)
    prem = (perp / spot.reindex(perp.index) - 1).dropna()
    return prem.rolling(7, min_periods=3).mean()
