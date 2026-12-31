"""Strategies C and D: Kalshi event contracts.

C. Favorites: shortly before close, buy whichever side (YES or NO) is priced
   in a "favorite" band (e.g. 80-96c) at the ask, paying the taker fee.
   Research (Burgi, Deng & Whelan 2025) finds contracts above ~70c earned
   small positive returns after fees; this tests whether that survives
   buying at the ask at a fixed time before close.

D. Bitcoin contracts priced from spot: for Kalshi's daily BTC price markets,
   estimate the fair probability from Binance BTC spot and trailing realized
   volatility (driftless lognormal), and buy a side only when the model's
   edge beats the ask plus fees by a margin `m`.

Both use one snapshot per market: the best YES bid/ask at the hourly candle
closing `hours_before` hours before the market closes. Nothing after that
moment is used except the official result.
"""
from __future__ import annotations

import math
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from ..data import kalshi as K


def _snap_one(series: str, m: dict, hours_before: float):
    t = m["close_time"] - pd.Timedelta(hours=hours_before)
    c = K.candles(series, m["ticker"], t - pd.Timedelta(hours=3), t)
    if c.empty:
        return None
    c = c[c.index <= t]
    if c.empty or c.index[-1] < t - pd.Timedelta(hours=2):  # missing or stale quote
        return None
    yb, ya = c["yes_bid"].iloc[-1], c["yes_ask"].iloc[-1]
    if yb is None or ya is None or np.isnan(yb) or np.isnan(ya) or ya <= 0 or ya > 100:
        return None
    row = dict(m)
    row.update({"snap_ts": t, "yes_bid": float(yb), "yes_ask": float(ya)})
    return row


def snapshots(series: str, hours_before: float, max_events: int = 400, keep=None, holdout=None,
              final: bool = False, min_close=None, event_suffix: str | None = None, workers: int = 4) -> pd.DataFrame:
    """One row per settled market: YES bid/ask `hours_before` hours before close.

    keep(markets_of_one_event) -> subset, lets callers limit requests (e.g. strikes near spot).
    holdout: events closing on/after it are excluded unless final=True (then all of them are added).
    max_events caps the number of pre-holdout events (the most recent ones are kept).
    event_suffix: keep only events whose ticker ends with it (e.g. "17" = the 5pm ET Bitcoin event).
    """
    mk = K.settled_markets(series, min_close=min_close, max_close=None if final else holdout)
    if mk.empty:
        return mk
    if event_suffix:
        mk = mk[mk["event_ticker"].fillna("").str.endswith(event_suffix)]
    ev = mk.drop_duplicates("event_ticker", keep="last").sort_values("close_time")
    pre = ev if holdout is None else ev[ev["close_time"] < holdout]
    chosen = set(pre["event_ticker"].iloc[-max_events:])
    if final and holdout is not None:
        chosen |= set(ev.loc[ev["close_time"] >= holdout, "event_ticker"])
    mk = mk[mk["event_ticker"].isin(chosen)]
    todo = []
    for _, grp in mk.groupby("event_ticker"):
        if keep is not None:
            grp = keep(grp)
        todo += [m for _, m in grp.iterrows()]
    with ThreadPoolExecutor(workers) as ex:
        rows = [r for r in ex.map(lambda m: _snap_one(series, m.to_dict(), hours_before), todo) if r]
    return normalize_cents(pd.DataFrame(rows))


def normalize_cents(df: pd.DataFrame) -> pd.DataFrame:
    """Kalshi's newer API can return candle prices in dollars. If no quote in a series is above $1, convert to cents."""
    if len(df) and df["yes_ask"].max() <= 1.0:
        df = df.copy()
        df["yes_bid"] *= 100
        df["yes_ask"] *= 100
    return df


def _settle(side: str, result: str, price: float) -> float:
    """Net return on capital of one contract bought at `price` cents incl. taker fee."""
    fee = K.taker_fee_cents(price)
    won = (side == "yes") == (result == "yes")
    return ((100.0 if won else 0.0) - price - fee) / (price + fee)


def favorites_trades(snap: pd.DataFrame, lo: float, hi: float) -> pd.DataFrame:
    out = []
    for _, r in snap.iterrows():
        no_ask = 100 - r["yes_bid"]
        if lo <= r["yes_ask"] <= hi:
            side, px = "yes", r["yes_ask"]
        elif lo <= no_ask <= hi:
            side, px = "no", no_ask
        else:
            continue
        out.append({"event_ticker": r["event_ticker"], "ticker": r["ticker"], "close_time": r["close_time"],
                    "side": side, "price": px, "ret": _settle(side, r["result"], px)})
    return pd.DataFrame(out)


def norm_cdf(x: float) -> float:
    return 0.5 * (1 + math.erf(x / math.sqrt(2)))


def model_prob(spot: float, sigma_hourly: float, hours: float, strike_type: str, floor, cap) -> float | None:
    s = sigma_hourly * math.sqrt(max(hours, 1e-6))
    if s <= 0 or spot <= 0:
        return None

    def above(k):
        return norm_cdf(math.log(spot / k) / s - s / 2)

    st = (strike_type or "").lower()
    if st.startswith("greater") and floor and floor > 0:
        return above(floor)
    if st.startswith("less") and cap and cap > 0:
        return 1 - above(cap)
    if st == "between" and floor and cap and floor > 0 and cap > 0:
        return max(above(floor) - above(cap), 0.0)
    return None


def btc_model_trades(snap: pd.DataFrame, btc_hourly: pd.Series, hours_before: float, margin: float,
                     vol_window: int = 24 * 7, implied_vol: pd.Series | None = None) -> pd.DataFrame:
    """implied_vol: optional hourly annualized implied vol in percent (e.g. Deribit DVOL) used instead of realized vol."""
    lr = np.log(btc_hourly).diff()
    if implied_vol is not None and len(implied_vol):
        sig = (implied_vol / 100 / math.sqrt(24 * 365)).reindex(btc_hourly.index, method="ffill")
    else:
        sig = lr.rolling(vol_window, min_periods=vol_window // 2).std()
    out = []
    for _, r in snap.iterrows():
        t = r["snap_ts"]
        hist = btc_hourly[btc_hourly.index <= t]
        if hist.empty or (t - hist.index[-1]) > pd.Timedelta(hours=2):
            continue
        spot, sg = float(hist.iloc[-1]), float(sig[sig.index <= t].iloc[-1])
        p = model_prob(spot, sg, hours_before, r.get("strike_type"), r.get("floor_strike"), r.get("cap_strike"))
        if p is None or np.isnan(sg):
            continue
        ya, na = r["yes_ask"], 100 - r["yes_bid"]
        e_yes = p * 100 - ya - K.taker_fee_cents(ya)
        e_no = (1 - p) * 100 - na - K.taker_fee_cents(na)
        rec = {"event_ticker": r["event_ticker"], "ticker": r["ticker"], "close_time": r["close_time"],
               "model_p": p, "mid_p": (r["yes_bid"] + r["yes_ask"]) / 200, "y": 1.0 if r["result"] == "yes" else 0.0}
        if e_yes > margin and e_yes >= e_no:
            rec.update(side="yes", price=ya, ret=_settle("yes", r["result"], ya))
        elif e_no > margin:
            rec.update(side="no", price=na, ret=_settle("no", r["result"], na))
        else:
            rec.update(side=None, price=np.nan, ret=np.nan)
        out.append(rec)
    return pd.DataFrame(out)


def event_level(trades: pd.DataFrame) -> pd.Series:
    """Average trade return per event (contracts in one event are correlated), indexed by close date."""
    empty = pd.Series(dtype=float, index=pd.DatetimeIndex([], tz="UTC"))
    if trades.empty or "ret" not in trades:
        return empty
    t = trades.dropna(subset=["ret"])
    if t.empty:
        return empty
    g = t.groupby("event_ticker").agg(ret=("ret", "mean"), close=("close_time", "max"))
    return g.set_index("close")["ret"].sort_index()


def summarize(ev: pd.Series) -> dict:
    if len(ev) < 2:
        return {"events": int(len(ev))}
    m, sd = ev.mean(), ev.std(ddof=1)
    return {"events": int(len(ev)), "mean_ret_per_bet": float(m), "win_rate": float((ev > 0).mean()),
            "t_stat": float(m / (sd / math.sqrt(len(ev)))) if sd > 0 else float("nan"),
            "worst_bet": float(ev.min()), "start": str(ev.index.min())[:10], "end": str(ev.index.max())[:10]}


def split_half(ev_index: pd.Index) -> pd.Timestamp:
    return ev_index.sort_values()[len(ev_index) // 2]
