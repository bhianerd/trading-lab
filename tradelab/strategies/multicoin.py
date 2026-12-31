"""Strategies E: many coins at once, on Binance USD-M perpetuals.

Universe each week = the 150 perps with the highest 30-day average dollar volume at that
moment (point in time, delisted coins included). Weights are set at a weekly close and
earn from the next day on. Rules are fixed in advance (no parameter search), so the whole
development period counts as out-of-sample for the rules themselves.

E1 momentum, long only        : equal weight in the top 20% by 28-day return (skipping the last day)
E2 E1 with a Bitcoin trend filter: E1 scaled by the share of BTC trend signals that are "on"
E3 momentum, long-short       : long top 20%, short bottom 20%, market neutral
E4 multi-factor, long-short   : rank on momentum, low volatility and low funding; long best 20%, short worst 20%
E5 short-term reversal        : daily; long yesterday's 20% biggest losers vs BTC, short the biggest winners

Costs: 5 bps taker fee plus slippage by liquidity rank (3/8/15/25 bps for ranks 1-20/21-50/51-100/101+)
on every change in weight. Longs pay funding, shorts receive it.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .trend import GRID

TOP_N = 150
FEE_BPS = 5.0


def _slip_bps(rank: pd.Series) -> pd.Series:
    return pd.cut(rank, [0, 20, 50, 100, np.inf], labels=[3.0, 8.0, 15.0, 25.0]).astype(float)


def _zs(x: pd.Series) -> pd.Series:
    x = x.replace([np.inf, -np.inf], np.nan)
    sd = x.std()
    return (x - x.mean()) / sd if sd and sd > 0 else x * 0


def target_weights(close: pd.DataFrame, qvol: pd.DataFrame, funding: pd.DataFrame, kind: str,
                   rebalance: str = "W-MON", q: float = 0.2, mom_lookback: int = 28, rev_lookback: int = 1,
                   factors=None, long_only: bool = False):
    """Return (weights decided at each rebalance close, liquidity rank at that time)."""
    ret = close.pct_change(fill_method=None)
    dv30 = qvol.rolling(30, min_periods=20).mean()
    hist = close.notna().cumsum()
    mom = close.shift(1) / close.shift(1 + mom_lookback) - 1
    vol = ret.rolling(28, min_periods=20).std()
    fund7 = funding.rolling(7, min_periods=3).mean()
    btc_ret = ret.get("BTCUSDT")
    rev_ret = close / close.shift(rev_lookback) - 1
    resid1 = rev_ret.sub(rev_ret["BTCUSDT"], axis=0) if btc_ret is not None else rev_ret
    if rebalance == "D":
        dates = close.index
    else:
        dates = close.resample(rebalance).last().index.intersection(close.index)
    W, R = {}, {}
    for d in dates:
        live = close.loc[d].notna() & (hist.loc[d] >= 60) & dv30.loc[d].notna()
        uni = dv30.loc[d][live].sort_values(ascending=False).iloc[:TOP_N]
        if len(uni) < 30:
            continue
        rank = pd.Series(np.arange(1, len(uni) + 1), index=uni.index, dtype=float)
        k = max(int(len(uni) * q), 1)
        w = pd.Series(0.0, index=uni.index)
        if kind in ("E1", "E2", "E3"):
            s = mom.loc[d, uni.index].dropna().sort_values()
            w[s.index[-k:]] = 1.0 / k if kind != "E3" else 0.5 / k
            if kind == "E3":
                w[s.index[:k]] = -0.5 / k
        elif kind == "E4":
            idx = uni.index
            score = (_zs(mom.loc[d, idx]) - _zs(vol.loc[d, idx]) - _zs(fund7.loc[d, idx].fillna(0))).dropna().sort_values()
            w[score.index[-k:]] = 0.5 / k
            w[score.index[:k]] = -0.5 / k
        elif kind == "FACTOR":
            idx = uni.index
            parts = {"momentum": _zs(mom.loc[d, idx]), "low_vol": -_zs(vol.loc[d, idx]),
                     "low_funding": -_zs(fund7.loc[d, idx].fillna(0)), "small_size": -_zs(np.log(dv30.loc[d, idx]))}
            score = sum(parts[f] for f in factors).dropna().sort_values()
            if long_only:
                w[score.index[-k:]] = 1.0 / k
            else:
                w[score.index[-k:]] = 0.5 / k
                w[score.index[:k]] = -0.5 / k
        elif kind == "E5":
            s = resid1.loc[d, uni.index].dropna().sort_values()
            w[s.index[:k]] = 0.5 / k   # losers
            w[s.index[-k:]] = -0.5 / k  # winners
        W[d], R[d] = w, rank
    W = pd.DataFrame(W).T.reindex(columns=close.columns).fillna(0.0)
    R = pd.DataFrame(R).T.reindex(columns=close.columns)
    return W, R


def btc_trend_scale(btc_close: pd.Series) -> pd.Series:
    """Share of the trend-following lookbacks that are 'on' for BTC (0 to 1), untuned."""
    on = sum((btc_close > btc_close.rolling(n, min_periods=n).mean()).astype(float) for n in GRID) / len(GRID)
    return on


def backtest(close: pd.DataFrame, qvol: pd.DataFrame, funding: pd.DataFrame, kind: str,
             capital_usd: float = 100_000.0) -> tuple[pd.Series, dict]:
    if kind in ("E6", "E7"):
        W, R = ml_weights(close, qvol, funding, long_only=(kind == "E7"))
    else:
        reb = "D" if kind == "E5" else "W-MON"
        W, R = target_weights(close, qvol, funding, "E1" if kind == "E2" else kind, rebalance=reb)
    if kind in ("E2", "E7"):
        W = W.mul(btc_trend_scale(close["BTCUSDT"]).reindex(W.index).fillna(0.0), axis=0)
    # hold target weights from the day after each decision until the next one
    held = W.reindex(close.index).ffill().fillna(0.0)
    ret = close.pct_change(fill_method=None).fillna(0.0)
    gross = (held.shift(1) * ret).sum(axis=1)
    fund = (held.shift(1) * funding.reindex(close.index).fillna(0.0)).sum(axis=1)  # longs pay, shorts receive
    dW = W.diff().abs()
    dW.iloc[0] = W.iloc[0].abs()
    slip = _slip_bps(R.stack()).unstack().reindex_like(dW).fillna(25.0)
    cost = (dW * (FEE_BPS + slip) / 1e4).sum(axis=1).reindex(close.index).fillna(0.0)
    net = gross - fund - cost
    # liquidity check: each position as a share of that coin's 30-day average daily dollar volume
    dv30 = qvol.rolling(30, min_periods=20).mean().reindex(W.index)
    share = ((W.abs() * capital_usd) / dv30.where(dv30 > 0)).where(W != 0)
    info = {
        "avg_positions": float((W != 0).sum(axis=1).mean()),
        "annual_turnover": float(dW.sum(axis=1).sum() / max(len(close) / 365, 1e-9)),
        "max_position_share_of_daily_volume": float(np.nanmax(share.values)) if share.size else float("nan"),
        "coins_ever_held": int((W != 0).any().sum()),
        "delisted_coins_ever_held": int(((W != 0).any() & close.iloc[-30:].isna().all()).sum()),
    }
    return net, info


# ---------------------------------------------------------------------------
# E6 / E7: a small machine-learning ranker (gradient-boosted trees), walk-forward.
#
# Every week, each coin in the universe gets features computed from data up to that close.
# The target is the coin's next-week return relative to the median coin that week.
# At the start of each month the model is retrained on every past week whose target had
# fully finished before that month began, then it scores the coins for the month's weeks.
# Hyperparameters are fixed in advance and deliberately small to limit memorizing noise.
# E6: long the top 20% by score, short the bottom 20%. E7: long the top 20% only, with the BTC trend filter.
# ---------------------------------------------------------------------------

FEATURES = ["mom7", "mom14", "mom28", "mom56", "mom90", "vol28", "fund7", "logdv30", "dvchg", "rel_btc7", "dist_hi90"]


def _feature_frames(close, qvol, funding):
    ret = close.pct_change(fill_method=None)
    dv30 = qvol.rolling(30, min_periods=20).mean()
    btc = close["BTCUSDT"] if "BTCUSDT" in close else close.iloc[:, 0]
    f = {f"mom{n}": close / close.shift(n) - 1 for n in (7, 14, 28, 56, 90)}
    f["vol28"] = ret.rolling(28, min_periods=20).std()
    f["fund7"] = funding.rolling(7, min_periods=3).mean()
    f["logdv30"] = np.log(dv30)
    f["dvchg"] = np.log(qvol.rolling(7, min_periods=5).mean() / dv30)
    f["rel_btc7"] = f["mom7"].sub(btc / btc.shift(7) - 1, axis=0)
    f["dist_hi90"] = close / close.rolling(90, min_periods=60).max() - 1
    return f


def ml_weights(close, qvol, funding, long_only: bool = False, q: float = 0.2, min_train_weeks: int = 52):
    from sklearn.ensemble import HistGradientBoostingRegressor

    feats = _feature_frames(close, qvol, funding)
    dv30 = qvol.rolling(30, min_periods=20).mean()
    hist = close.notna().cumsum()
    fwd = close.shift(-7) / close - 1  # target only; used for training rows whose week has ended
    dates = close.resample("W-MON").last().index.intersection(close.index)
    rows = []
    for d in dates:
        live = close.loc[d].notna() & (hist.loc[d] >= 90) & dv30.loc[d].notna()
        uni = dv30.loc[d][live].sort_values(ascending=False).iloc[:TOP_N]
        if len(uni) < 30:
            continue
        X = pd.DataFrame({k: v.loc[d, uni.index] for k, v in feats.items()})
        X = X.rank(pct=True)  # cross-sectional ranks: scale-free and robust to outliers
        y = fwd.loc[d, uni.index]
        X["date"], X["sym"], X["rank"] = d, uni.index, np.arange(1, len(uni) + 1)
        X["y"] = (y - y.median()).clip(-0.5, 0.5).values
        rows.append(X)
    panel = pd.concat(rows, ignore_index=True)
    W, R = {}, {}
    months = sorted(set(panel["date"].dt.tz_localize(None).dt.to_period("M")))
    for m in months:
        mstart = m.start_time.tz_localize(close.index.tz)
        train = panel[(panel["date"] + pd.Timedelta(days=8) <= mstart) & panel["y"].notna()]
        if train["date"].nunique() < min_train_weeks:
            continue
        model = HistGradientBoostingRegressor(max_iter=150, learning_rate=0.05, max_leaf_nodes=15,
                                              min_samples_leaf=200, l2_regularization=1.0, random_state=0)
        model.fit(train[FEATURES], train["y"])
        test = panel[panel["date"].dt.tz_localize(None).dt.to_period("M") == m]
        for d, g in test.groupby("date"):
            score = pd.Series(model.predict(g[FEATURES]), index=g["sym"].values).sort_values()
            k = max(int(len(score) * q), 1)
            w = pd.Series(0.0, index=score.index)
            if long_only:
                w[score.index[-k:]] = 1.0 / k
            else:
                w[score.index[-k:]] = 0.5 / k
                w[score.index[:k]] = -0.5 / k
            W[d], R[d] = w, pd.Series(g["rank"].values, index=g["sym"].values, dtype=float)
    W = pd.DataFrame(W).T.reindex(columns=close.columns).fillna(0.0)
    R = pd.DataFrame(R).T.reindex(columns=close.columns)
    return W, R
