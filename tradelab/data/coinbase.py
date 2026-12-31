"""Coinbase Exchange public market data: every USD product (also ones later delisted) and daily candles.

Read-only public endpoints, no account or keys:
  https://api.exchange.coinbase.com/products
  https://api.exchange.coinbase.com/products/<id>/candles?granularity=86400&start=..&end=..
A coin only counts from its first Coinbase candle, which is the date it actually listed there. Coins Coinbase later
delisted are kept for as long as they traded, so the US universe is not built from today's survivors.
"""
from __future__ import annotations

import concurrent.futures as cf

import numpy as np
import pandas as pd

from .http import MIN_GAP, get_json

API = "https://api.exchange.coinbase.com"
MIN_GAP["api.exchange.coinbase.com"] = 0.12  # public limit is about 10 requests a second
STABLE = {"USDT", "USDC", "DAI", "PYUSD", "EURC", "GUSD", "PAX", "USDP", "TUSD", "BUSD", "USDS", "FDUSD", "WBTC",
          "CBETH", "WSTETH", "RETH", "MSOL", "LSETH", "CBBTC", "USD1", "RLUSD", "EUROC"}


def usd_products() -> pd.DataFrame:
    js = get_json(f"{API}/products", cache=False)
    rows = [{"id": p["id"], "base": str(p.get("base_currency", "")).upper(), "status": p.get("status"),
             "trading_disabled": bool(p.get("trading_disabled"))}
            for p in js if p.get("quote_currency") == "USD"]
    df = pd.DataFrame(rows)
    return df[~df["base"].isin(STABLE)].reset_index(drop=True)


def candles(product: str, start: str, end: str) -> pd.DataFrame:
    """Daily close and USD volume for one product between start and end (inclusive), 300 days a request."""
    a, b = pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
    today = pd.Timestamp.now(tz="UTC").normalize()
    out = []
    t = a
    while t <= b:
        u = min(t + pd.Timedelta(days=299), b)
        url = (f"{API}/products/{product}/candles?granularity=86400&start={t:%Y-%m-%dT00:00:00Z}"
               f"&end={u:%Y-%m-%dT00:00:00Z}")
        try:
            js = get_json(url, cache=u < today - pd.Timedelta(days=2), missing_ok=True) or []
        except RuntimeError:
            js = []
        if isinstance(js, list):
            out += js
        t = u + pd.Timedelta(days=1)
    if not out:
        return pd.DataFrame(columns=["close", "usd_volume"])
    df = pd.DataFrame(out, columns=["time", "low", "high", "open", "close", "volume"]).drop_duplicates("time")
    df.index = pd.to_datetime(df["time"], unit="s", utc=True)
    df = df.sort_index()
    return pd.DataFrame({"close": df["close"].astype(float), "usd_volume": df["close"].astype(float) * df["volume"].astype(float)})


def panel(start: str, end: str, workers: int = 4) -> dict:
    """close and usd_volume panels (columns like SOLUSDT, to line up with the Binance data) plus listing dates."""
    prods = usd_products()
    closes, vols, listed, status = {}, {}, {}, {}

    def one(row):
        return row, candles(row["id"], start, end)

    with cf.ThreadPoolExecutor(workers) as ex:
        for row, df in ex.map(one, prods.to_dict("records")):
            if df.empty:
                continue
            sym = f"{row['base']}USDT"
            closes[sym], vols[sym] = df["close"], df["usd_volume"]
            listed[sym] = df.index[0]
            status[sym] = row["status"]
    idx = pd.date_range(pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC"), freq="D")
    close = pd.DataFrame(closes).reindex(idx)
    vol = pd.DataFrame(vols).reindex(idx)
    # a gap inside a coin's life is a day without trades: carry the last price, count no volume
    alive = close.ffill().notna() & close.bfill().notna()
    close = close.ffill().where(alive)
    vol = vol.fillna(0.0).where(alive)
    print(f"Coinbase: {close.shape[1]} USD coins with candles, {sum(s != 'online' for s in status.values())} no longer online")
    return {"close": close, "usd_volume": vol, "listed": pd.Series(listed), "status": pd.Series(status)}


def synthetic_panel(n_coins: int = 60, start: str = "2021-01-01", end: str = "2025-12-31", seed: int = 3) -> dict:
    """Random-walk stand-in with the same shape, for the tests (no network)."""
    rng = np.random.default_rng(seed)
    idx = pd.date_range(pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC"), freq="D")
    mkt = rng.normal(0.0005, 0.035, len(idx))
    cols = ["BTCUSDT", "ETHUSDT"] + [f"C{i}USDT" for i in range(n_coins - 2)]
    beta = rng.uniform(0.7, 1.6, n_coins)
    rets = mkt[:, None] * beta + rng.normal(0, 0.04, (len(idx), n_coins))
    close = pd.DataFrame(100 * np.exp(np.cumsum(rets, axis=0)), index=idx, columns=cols)
    start_i = rng.integers(0, len(idx) // 2, n_coins)
    start_i[:2] = 0
    for j, c in enumerate(cols):
        close.iloc[: start_i[j], j] = np.nan
    vol = pd.DataFrame(np.exp(rng.normal(15, 1.5, (len(idx), n_coins))), index=idx, columns=cols).where(close.notna())
    return {"close": close, "usd_volume": vol, "listed": close.apply(lambda c: c.first_valid_index()),
            "status": pd.Series("online", index=cols)}
