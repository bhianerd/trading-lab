"""Strategy A: long/flat crypto trend following with volatility targeting.

Signal (decided on day t's close, applied to day t+1's return):
    in the market when close > simple moving average of the last `n` closes.
Weight = min(max_lev, target_vol / trailing 30-day realized vol).
Costs are charged on every change in weight.

Walk-forward: each calendar year, choose `n` from a grid using only the
previous two years, then trade the next year with it. Only those stitched
out-of-sample years are reported as the strategy's result.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..metrics import stats

GRID = [20, 50, 100, 150, 200]


def positions(close: pd.Series, n: int, target_vol: float = 0.4, max_lev: float = 1.0) -> pd.Series:
    ret = close.pct_change()
    sma = close.rolling(n, min_periods=n).mean()
    on = (close > sma).astype(float)
    rv = ret.rolling(30, min_periods=20).std() * np.sqrt(365)
    w = (target_vol / rv).clip(upper=max_lev).fillna(0.0)
    pos = (on * w).where(sma.notna(), 0.0)
    return pos  # position held from the close of day t onward


def ensemble_positions(close: pd.Series, grid=GRID, **kw) -> pd.Series:
    """Average of the long/flat signals over every lookback: no parameter is chosen at all."""
    return sum(positions(close, n, **kw) for n in grid) / len(grid)


def net_returns(closes: pd.DataFrame, n, cost_bps: float, lag: int = 1, **kw) -> pd.Series:
    """Equal-weight portfolio of per-asset trend sleeves, net of costs. n="ens" uses the ensemble."""
    sleeves = []
    for col in closes:
        c = closes[col].dropna()
        pos = ensemble_positions(c, **kw) if n == "ens" else positions(c, n, **kw)
        held = pos.shift(lag).fillna(0.0)  # lag=1: decided at yesterday's close; lag=2: traded a full day late
        gross = held * c.pct_change().fillna(0.0)
        cost = (pos.diff().abs().fillna(pos.abs()) * cost_bps / 1e4).shift(lag - 1).fillna(0.0)
        sleeves.append((gross - cost).rename(col))
    df = pd.concat(sleeves, axis=1)
    live = closes.notna().astype(float).reindex(df.index).fillna(0.0)
    return (df.fillna(0.0) * live).sum(axis=1) / live.sum(axis=1).replace(0, np.nan)


def buy_and_hold(closes: pd.DataFrame) -> pd.Series:
    r = closes.pct_change()
    return r.mean(axis=1, skipna=True)


def walk_forward(closes: pd.DataFrame, cost_bps: float = 15.0, train_days: int = 730, **kw):
    by_n = {n: net_returns(closes, n, cost_bps, **kw) for n in GRID}
    idx = closes.index
    years = sorted(set(idx.year))
    oos, picks = [], {}
    for y in years:
        start = pd.Timestamp(f"{y}-01-01", tz=idx.tz)
        train = (idx < start) & (idx >= start - pd.Timedelta(days=train_days))
        if train.sum() < train_days * 0.9:
            continue
        scores = {n: stats(r[train])["sharpe"] for n, r in by_n.items()}
        best = max(scores, key=lambda k: -1e9 if np.isnan(scores[k]) else scores[k])
        picks[y] = best
        oos.append(by_n[best][idx.year == y])
    oos_r = pd.concat(oos) if oos else pd.Series(dtype=float)
    return oos_r, picks, by_n
