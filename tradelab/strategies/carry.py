"""Strategy B: funding-rate carry (long spot + short perpetual, market neutral).

When the perpetual's funding rate is high, longs pay shorts. Holding spot and
shorting the same amount of perp collects funding with (almost) no price
exposure. Risks that this backtest does NOT capture: exchange failure,
stablecoin de-peg, auto-deleveraging, and margin calls on the short leg
during violent rallies (we size the perp margin at `perp_leverage`).

Daily P&L per $1 notional on day d:
    spot return - perp return + funding received on day d
The on/off decision for day d uses funding known by the end of day d-1.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from ..metrics import stats

ENTRY_GRID = [0.05, 0.10, 0.15, 0.20, 0.30]  # annualized funding needed to switch on


def sleeve(spot: pd.Series, perp: pd.Series, funding: pd.Series, entry: float, exit_: float | None = None,
           cost_bps_per_leg: float = 10.0, slippage_bps: float = 3.0, perp_leverage: float = 3.0,
           lookback_days: int = 3) -> pd.Series:
    exit_ = entry / 3 if exit_ is None else exit_
    daily_f = funding.groupby(funding.index.floor("D")).sum()
    df = pd.concat({"s": spot, "p": perp, "f": daily_f}, axis=1).dropna(subset=["s", "p"])
    df["f"] = df["f"].fillna(0.0)
    ann = df["f"].rolling(lookback_days, min_periods=lookback_days).mean() * 365
    state, on = 0.0, []
    for a in ann.values:  # hysteresis: enter above `entry`, leave below `exit_`
        if np.isnan(a):
            state = 0.0
        elif state == 0.0 and a > entry:
            state = 1.0
        elif state == 1.0 and a < exit_:
            state = 0.0
        on.append(state)
    pos = pd.Series(on, index=df.index)          # decided at end of day d
    held = pos.shift(1).fillna(0.0)                # earns on day d+1
    pnl = held * (df["s"].pct_change().fillna(0) - df["p"].pct_change().fillna(0) + df["f"])
    trade_cost = 2 * (cost_bps_per_leg + slippage_bps) / 1e4  # both legs each time we switch
    pnl -= pos.diff().abs().fillna(pos.abs()) * trade_cost
    capital = 1 + 1 / perp_leverage
    return pnl / capital


def portfolio(data: dict, entry: float, **kw) -> pd.Series:
    sleeves = {k: sleeve(v["spot"], v["perp"], v["funding"], entry, **kw) for k, v in data.items()}
    df = pd.DataFrame(sleeves)
    live = df.notna().astype(float)
    return df.fillna(0).sum(axis=1) / live.sum(axis=1).replace(0, np.nan)


def walk_forward(data: dict, train_days: int = 730, **kw):
    by_e = {e: portfolio(data, e, **kw) for e in ENTRY_GRID}
    idx = next(iter(by_e.values())).index
    oos, picks = [], {}
    for y in sorted(set(idx.year)):
        start = pd.Timestamp(f"{y}-01-01", tz=idx.tz)
        train = (idx < start) & (idx >= start - pd.Timedelta(days=train_days))
        if train.sum() < train_days * 0.9:
            continue
        scores = {e: stats(r[train])["sharpe"] for e, r in by_e.items()}
        best = max(scores, key=lambda k: -1e9 if np.isnan(scores[k]) else scores[k])
        picks[y] = best
        oos.append(by_e[best][idx.year == y])
    return (pd.concat(oos) if oos else pd.Series(dtype=float)), picks, by_e


def funding_summary(data: dict) -> pd.DataFrame:
    """Average annualized funding per asset per year: how big is the raw carry?"""
    out = {}
    for k, v in data.items():
        f = v["funding"]
        out[k] = f.groupby(f.index.year).sum() / f.groupby(f.index.year).apply(
            lambda x: max((x.index.max() - x.index.min()).days, 1) / 365)
    return pd.DataFrame(out)
