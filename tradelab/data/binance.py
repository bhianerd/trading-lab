"""Free historical crypto data from Binance's public bulk archive (data.binance.vision).

Read-only public files: no account, no API key.
"""
from __future__ import annotations

import io
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pandas as pd

from .http import get_bytes

BASE = "https://data.binance.vision/data"
KLINE_COLS = ["open_time", "open", "high", "low", "close", "volume", "close_time",
              "quote_volume", "trades", "taker_base", "taker_quote", "ignore"]


def _months(start: str, end: str):
    p = pd.period_range(start=start, end=end, freq="M")
    return [(x.year, x.month) for x in p]


def _fetch_all(urls):
    with ThreadPoolExecutor(6) as ex:
        return list(ex.map(lambda u: get_bytes(u, missing_ok=True), urls))


def _read_zip_csv(blob: bytes, names=None) -> pd.DataFrame:
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        name = z.namelist()[0]
        with z.open(name) as f:
            raw = f.read()
    first_tok = raw.split(b"\n", 1)[0].split(b",")[0].strip()
    try:
        float(first_tok)
        has_header = False
    except ValueError:
        has_header = True
    df = pd.read_csv(io.BytesIO(raw), header=0 if has_header else None)
    if names is not None and not has_header:
        df.columns = names[: df.shape[1]]
    return df


def _to_ts(x: pd.Series) -> pd.Series:
    x = pd.to_numeric(x)
    # Binance switched spot timestamps to microseconds in 2025.
    us = x > 10**14
    return pd.to_datetime(x.where(~us, x // 1000), unit="ms", utc=True)


def klines(symbol: str, interval: str, start: str, end: str, market: str = "spot") -> pd.DataFrame:
    """OHLCV bars. market: 'spot' or 'um' (USD-M perpetual futures)."""
    root = f"{BASE}/spot/monthly/klines" if market == "spot" else f"{BASE}/futures/um/monthly/klines"
    urls = [f"{root}/{symbol}/{interval}/{symbol}-{interval}-{y}-{m:02d}.zip" for y, m in _months(start, end)]
    frames = []
    for blob in _fetch_all(urls):
        if blob is None:
            continue
        df = _read_zip_csv(blob, KLINE_COLS)
        df.columns = KLINE_COLS[: df.shape[1]]
        frames.append(df)
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df["open_time"] = _to_ts(df["open_time"])
    for c in ["open", "high", "low", "close", "volume", "quote_volume"]:
        df[c] = pd.to_numeric(df[c])
    df = df.drop_duplicates("open_time").set_index("open_time").sort_index()
    return df[["open", "high", "low", "close", "volume", "quote_volume"]]


def funding(symbol: str, start: str, end: str) -> pd.Series:
    """Perpetual funding rate per settlement (usually every 8h), as a fraction."""
    urls = [f"{BASE}/futures/um/monthly/fundingRate/{symbol}/{symbol}-fundingRate-{y}-{m:02d}.zip"
            for y, m in _months(start, end)]
    frames = []
    for blob in _fetch_all(urls):
        if blob is None:
            continue
        df = _read_zip_csv(blob, ["calc_time", "funding_interval_hours", "last_funding_rate"])
        frames.append(df)
    if not frames:
        return pd.Series(dtype=float)
    df = pd.concat(frames, ignore_index=True)
    tcol = [c for c in df.columns if "time" in str(c).lower()][0]
    rcol = [c for c in df.columns if "rate" in str(c).lower()][0]
    s = pd.Series(pd.to_numeric(df[rcol]).values, index=_to_ts(df[tcol]), name=f"{symbol}_funding")
    return s[~s.index.duplicated()].sort_index()


def today_month() -> str:
    d = date.today().replace(day=1)
    prev = (pd.Timestamp(d) - pd.offsets.MonthBegin(1))
    return prev.strftime("%Y-%m")
