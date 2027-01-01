"""Paper trading (forward test) of round 9's two small stock edges, with pretend money only.

    python -m tradelab.paper_edges

Two rules, frozen Dec 31, 2026, after round 9 (picked on 2005-21, held up in 2022-24 and 2025):
  1. Month-end pension rebalancing. At the close 5 trading days before month-end, compare SPY's and TLT's returns
     for the month so far. Hold whichever is behind (funds rebalancing must buy it) for the last 4 trading days of the
     month; T-bills otherwise. Harvey, Mazzoleni & Melone (2024).
  2. Buy fear. When the VIX closes at 30 or more, buy SPY at that close and hold 20 trading days (a new close at 30 or
     more extends the hold); T-bills otherwise.
Each is its own pretend $100 account from Jan 1, 2027, with the backtest's costs (0.01% a side on SPY and TLT). Both use
one fund at a time, so they work with $100 at an ordinary broker that sells fractional shares.

Each daily run reads public Yahoo prices for SPY, TLT, ^VIX and ^IRX (no account, keys or orders), recomputes the
rules with the round 9 backtest code, and writes results/paper/equity_edges.csv and results/paper/edges_today.json.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import pandas as pd

from . import round7 as R7
from . import round9 as R9
from . import sweep as S

OUT = Path(__file__).resolve().parents[1] / "results" / "paper"
PAPER_START = pd.Timestamp("2027-01-01", tz="UTC")
# NYSE full-day closures for 2027 (Saturday holidays move to Friday), so the month-end rule knows which days are left.
NYSE_2027 = ["2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05",
             "2027-09-06", "2027-11-25", "2027-12-24"]
RULES = {"month_end": "Month-end pension rebalancing (SPY or TLT, last 4 days)",
         "vix30": "Buy fear: SPY 20 days after VIX closes at 30 or more"}


def recent(sym: str) -> pd.DataFrame:
    """Two years of daily prices (all the rules need); Yahoo rate-limits busy runners, so try both hosts and wait."""
    last = None
    for attempt in range(4):
        for host in ("query2", "query1"):
            try:
                return R7.yahoo_ohlc(sym, host=host, span="range=2y")
            except Exception as e:  # noqa: BLE001
                last = e
        time.sleep(60 * (attempt + 1))
    raise RuntimeError(f"Yahoo prices for {sym} unavailable: {last}")


def load() -> dict:
    px = {t: recent(t) for t in ("SPY", "TLT", "^VIX", "^IRX")}
    td = px["SPY"].index
    tb = (px["^IRX"]["close"].reindex(td).ffill() / 100).fillna(S.RF)
    # Trading days still to come this month and next, so "the last 4 days of the month" is known in advance.
    future = pd.bdate_range(td[-1] + pd.Timedelta(days=1), td[-1] + pd.offsets.MonthEnd(2), tz="UTC")
    future = future[~future.normalize().isin(pd.DatetimeIndex(NYSE_2027, tz="UTC"))]
    return {"px": px, "td": td, "td_ext": td.union(future), "tbill_rate": tb, "fomc": [], "auctions": []}


def run(d):
    orig = R9.trading_index
    R9.trading_index = lambda dd: dd["td_ext"]
    try:
        out = {"month_end": R9.month_end_rebalance(d), "vix30": R9.vix_fear(d, "level")}
    finally:
        R9.trading_index = orig
    return out


def held_tomorrow(d, k) -> str:
    """What the rule holds over the next trading day, decided at the latest close."""
    td, last_day = d["td_ext"], d["td"][-1]
    nxt = td[td > last_day][:1]
    if not len(nxt):
        return "T-bills"
    t = nxt[0]
    if k == "vix30":
        v = d["px"]["^VIX"]["close"]
        hits = v.index[v >= 30]
        if len(hits):
            pos = list(td).index(hits[-1]) if hits[-1] in td else None
            if pos is not None and list(td).index(t) <= pos + 20:
                return "SPY"
        return "T-bills"
    ym = pd.Series(td.year * 100 + td.month, index=td)
    first, last = R9.nth_of_month(td)
    if last.loc[t] > 4:
        return "T-bills"
    dec = td[(ym == ym.loc[t]) & (last == 5)]
    if not len(dec) or dec[0] > last_day:
        return "T-bills"
    m0 = td[(ym == ym.loc[t]) & (first == 1)][0]
    spy, tlt = d["px"]["SPY"]["close"], d["px"]["TLT"]["close"]
    prev = lambda c: c[c.index < m0].iloc[-1]  # noqa: E731
    gap = (spy.loc[dec[0]] / prev(spy) - 1) - (tlt.loc[dec[0]] / prev(tlt) - 1)
    return "SPY" if gap < 0 else "TLT"


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    d = load()
    res = run(d)
    eq = {}
    today = {"as_of_close": str(d["td"][-1].date())}
    for k, (r, h, _) in res.items():
        r = r[r.index >= PAPER_START]
        if len(r):
            eq[k] = (100 * (1 + r).cumprod()).round(4)
        today[k] = {"rule": RULES[k], "hold_next_trading_day": held_tomorrow(d, k)}
    if eq:
        pd.DataFrame(eq).rename(columns={"month_end": "month_end_usd", "vix30": "vix30_usd"}).to_csv(OUT / "equity_edges.csv", index_label="date")
    (OUT / "edges_today.json").write_text(json.dumps(today, indent=1))
    lines = ["", "## Round 9's two stock edges (pretend $100 each)", "",
             "Rules frozen Dec 31 2026: SPY or TLT for the last 4 trading days of each month (whichever is behind), and SPY for 20 days after the VIX closes at 30 or more; T-bills otherwise."]
    for k in res:
        s = f"- {RULES[k]}: holds {today[k]['hold_next_trading_day']} next trading day"
        if k in eq:
            n = len(eq[k])
            v = eq[k].iloc[-1]
            s += f"; paper account ${v:.2f} after {n} days" + (f" (about {((v / 100) ** (365 / n) - 1) * 100:.1f}% a year)" if n >= 30 else "")
        else:
            s += "; starts Jan 1 2027"
        lines.append(s)
    with open(OUT / "SUMMARY.md", "a") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
