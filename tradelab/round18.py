"""Round 18: put the pieces that held up on their own into one account, and try to break it.

    python -m tradelab.round18 --part account

  trend    all 30 round-1 trend rules at once on Bitcoin and Ether, long or short, 40% volatility limit a coin, at 60% of the account
  options  every Monday, Wednesday and Friday, sell a call and a put on Bitcoin at the price, about 25 days out, a twelfth of the account each time
           (four weeks overlap), direction hedged once a day
  calls    with each of those, sell a call about 30% above the price, same size, hedged the same way
Option prices are what really traded on Deribit, with the futures premium inside them taken out, sold 3% under (the far calls 20% under, since
they are cheap and a one-cent step on a US option is a large part of them). New sales shrink, and old ones are bought back, when an instant 30%
move either way would cost the whole account more than 60%, or when a US broker's standard cushion for uncovered options would not fit.
Hedged staked Ether was tried as a fourth piece: the broker's cushion leaves no room for more than a little of it.
The trend size was chosen after seeing 50%, 75% and 100%; all of them are in the table and in the count of tries. Cash earns T-bills.
Nothing here places orders.
"""
from __future__ import annotations

import argparse
import math
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import round10 as R
from . import round11 as E
from . import round12 as Z
from . import round14 as F
from .data import coinbase as CB
from .round15 import simulate

OUT = R.ROOT / "results" / "round18"
DAY = pd.Timedelta(days=1)
TREND = 0.6
TRIALS = 13600  # every version tried in all rounds, this one included, rounded up


def save(name, rows, series=None):
    keep, R.OUT = R.OUT, OUT
    try:
        return R.save(name, rows, series)
    finally:
        R.OUT = keep


def option_sets(h, last, start="2018-07-02"):
    """Each sale day's at-the-money pair and the call about 30% above, at volatilities with Deribit's futures premium taken out."""
    P = {}
    for wd, tn in F.SALE_DAYS.items():
        P.update({d: b for d, b in Z.chart_picks("BTC", start, last, h, wd, tn).items() if b})
    prem = {}
    for d, b in P.items():
        T = (b["exp"] - d - DAY).total_seconds() / 86400 / 365
        prem[d] = (E.bs(b["S0"], b["K"], T, b["call"].iv / 100, True)[0] - E.bs(b["S0"], b["K"], T, b["put"].iv / 100, False)[0] - (b["S0"] - b["K"])) / b["S0"] / T
    prem = pd.Series(prem).sort_index().rolling(7, min_periods=1).median()

    def fair(d, exp, S0, K, v, call):
        T = (exp - d - DAY).total_seconds() / 86400 / 365
        w = Z.implied(E.bs(S0, K, T, v, call)[0] / S0 * S0 * (1 + float(prem[d]) * T), S0 * (1 + float(prem[d]) * T), K, T, call)
        return w if w == w else v

    with ThreadPoolExecutor(12) as ex:
        far = dict(zip(P, ex.map(lambda d: Z.near_strike("BTC", P[d]["S0"], 1.30, True, P[d]["exp"], d, h), P)))
    pair, calls = {}, {}
    for d, b in P.items():
        pair[d] = (b["exp"], b["S0"], [(b["K"], c, -1, fair(d, b["exp"], b["S0"], b["K"], b["call" if c else "put"].iv / 100, c)) for c in (True, False)])
        if far[d]:
            calls[d] = (b["exp"], b["S0"], [(far[d][0], True, -1, fair(d, b["exp"], b["S0"], far[d][0], far[d][1], True))])
    return pair, calls


def part_account():
    cash, h = F.cash_daily("2015-01-01"), Z.btc_hours()
    last = f"{pd.Timestamp.now(tz='UTC').normalize() - 2 * DAY:%Y-%m-%d}"
    rd = lambda p: pd.read_csv(R.ROOT / "results" / p, index_col=0, parse_dates=True)  # noqa: E731
    ex = lambda s: (s - cash.reindex(s.index)).dropna()  # noqa: E731
    C = rd("round12/candidate_daily.csv.gz")
    trend, late = ex(C["the trend alone"]), ex(C["trend traded a day late"]) - ex(C["the option sales alone"])
    carry = ex(rd("round10/staked_carry_daily.csv.gz")["hedged staked Ether, 25% staking commission"])
    px = {c: CB.candles(f"{c}-USD", a, last)["close"].dropna() for c, a in (("BTC", "2015-07-20"), ("ETH", "2016-05-20"))}
    pos = sum(R.grid_average(x, True).shift(1) for x in px.values()) / 2
    pair, calls = option_sets(h, last)
    both = {d: (e, s, L + (calls[d][2] if d in calls else [])) for d, (e, s, L) in pair.items()}
    idx = trend["2018-07-09":].index
    z = lambda s: s.reindex(idx).fillna(0.0)  # noqa: E731
    memo, rows, series, shocks = {}, [], {}, []

    def opt(sets, name, k, wt, lim, **kw):
        key = (name, k, wt, lim, tuple(sorted(kw.items())))
        if key not in memo:
            memo[key] = simulate(sets, h, pos * wt, lim, size=0.25 * k / 3, **kw)
        return memo[key]

    def add(nm, wt, sets, sname, k, wc, lim=0.60, tr=None, carry_cut=0.0, **kw):
        kw = {"cash": 1 - wc, "spare": wc, "far": 0.17, **kw}  # the staked half can't back the options, and its futures need a cushion too
        o = opt(sets, sname, k, wt, lim, **kw) if sets else None
        m = wt * z(trend if tr is None else tr) + (z(o[0]) if sets else 0.0) + wc * z(carry - carry_cut / 365)
        r = m + cash.reindex(idx)
        mo, yrs = (1 + r["2022":]).resample("ME").prod() - 1, len(r["2022":]) / 365
        t = Z.hac(m.to_numpy(), np.ones((len(m), 1)))[1]
        series[nm] = r
        rows.append({**E.line(nm, r, cash), **{f"y{y}": float((1 + r[str(y)]).prod() - 1) for y in range(2018, 2027)}, "hac_t": t,
                     "expected_lucky": TRIALS * 0.5 * math.erfc(t / math.sqrt(2)), "hac_t_2022_26": Z.hac(m["2022":].to_numpy(), np.ones((len(m["2022":]), 1)))[1],
                     "without_best_5_months_2022_26": float((1 + mo.drop(mo.nlargest(5).index)).prod() ** (1 / yrs) - 1), "months_up_2022_26": float((mo > 0).mean())})
        if o:
            shocks.append({"version": nm, "usual_loss": float(o[1].median()), "worst_1pct_loss": float(o[1].quantile(0.01)), "worst_loss": float(o[1].min())})

    W = TREND
    add("THE ACCOUNT: trend at 60%, options and far calls", W, both, "both", 1.0, 0.0)
    for wt in (0.5, 0.75, 1.0):
        add(f"trend at {round(wt * 100)}% instead", wt, both, "both", 1.0, 0.0)
    for w in (0.15, 0.5):
        add(f"plus hedged staked Ether on {round(w * 100)}% of the account", W, both, "both", 1.0, w)
    add("without the trend", 0.0, both, "both", 1.0, 0.0)
    add("without the options at the price", W, calls, "calls", 1.0, 0.0)
    add("without the far calls", W, pair, "pair", 1.0, 0.0)
    for wd, lab in ((0, "Mondays"), (2, "Wednesdays"), (4, "Fridays")):
        add(f"options sold on {lab} only", W, {d: v for d, v in both.items() if d.weekday() == wd}, lab, 3.0, 0.0)
    add("options sold 6% under the traded price, not 3%", W, both, "both", 1.0, 0.0, cut=0.06)
    add("options sold 10% under the traded price", W, both, "both", 1.0, 0.0, cut=0.10)
    add("hedging costs doubled", W, both, "both", 1.0, 0.0, hedge_bps=16.0)
    add("hedging costs tripled", W, both, "both", 1.0, 0.0, hedge_bps=24.0)
    add("trend traded a day late", W, both, "both", 1.0, 0.0, tr=late)
    add("three at once: options 6% under, hedging doubled, trend a day late", W, both, "both", 1.0, 0.0, tr=late, cut=0.06, hedge_bps=16.0)
    add("a sudden 30% move may cost 45% at most", W, both, "both", 1.0, 0.0, lim=0.45)
    add("a sudden 30% move may cost 35% at most", W, both, "both", 1.0, 0.0, lim=0.35)
    add("no limit on a sudden move and no broker limit", W, both, "both", 1.0, 0.0, lim=9.0, cash=None)
    save("account", rows, series)
    save("account_sudden_moves", shocks)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", required=True, choices=["account"])
    globals()[f"part_{ap.parse_args().part}"]()
