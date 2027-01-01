"""Round 14: does the candidate (trend plus Bitcoin option sales) survive older history, the margin a broker asks for, and a fairer option price?

    python -m tradelab.round14 --part luck|calls

  A. Older history. No round had looked at Bitcoin before 2015. The same 30-rule trend grid, unchanged, on Coin Metrics' daily
     price from March 2011, at 0.50% a trade (exchanges were dear then). Shorting was barely possible in those years, so this is
     evidence about the rule, not money anyone could have made.
  B. Margin. The cushion a US broker asks for uncovered calls and puts (the larger side: 20% of the price less the distance to the
     strike, at least 10%) and 30% on the hedge, day by day.
  C. The futures premium inside Deribit's prices. Deribit's options are priced off futures, which in bull markets sit above the
     spot price; that makes calls look dearer than the same calls on IBIT. It is measured from each Monday's call and put at one strike
     (7-sale median) and taken out.
  D. Far calls. Of 18 ways to sell Bitcoin options tested at real prices (round12 --part shapes), calls 15% and 30% above the price did
     best for their risk. They are re-tested with C, on three sale days, and with the worst price assumptions.
Nothing here places orders.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from statistics import NormalDist

import numpy as np
import pandas as pd

from . import round10 as R
from . import round11 as E
from . import round12 as Z
from .data.http import get_bytes

OUT = R.ROOT / "results" / "round14"
TRIALS = 13300  # every version tried in all rounds, this one included, rounded up
DAY = pd.Timedelta(days=1)
SALE_DAYS = {"W-MON": (25, 32, 18, 39), "W-WED": (30, 23, 37, 16), "W-FRI": (28, 21, 35, 14)}


def save(name, rows, series=None):
    keep, R.OUT = R.OUT, OUT
    try:
        return R.save(name, rows, series)
    finally:
        R.OUT = keep


def cash_daily(start="2010-01-01"):
    c = R.tbills(R.yahoo("^IRX")["close"], R.drange(start))
    return c.reindex(pd.date_range(c.index[0], pd.Timestamp.now(tz="UTC").normalize(), freq="D")).ffill()


def old_bitcoin():
    import io
    d = pd.read_csv(io.BytesIO(get_bytes("https://raw.githubusercontent.com/coinmetrics/data/master/csv/btc.csv")), usecols=["time", "PriceUSD"]).dropna()
    return pd.Series(d.PriceUSD.to_numpy(), index=pd.to_datetime(d.time, utc=True))


def margin(picks, h, size=0.25):
    """What a broker asks the account to be worth for the option part alone, each midnight, as a share of the account. What the options
    would cost to buy back is already taken off the account's worth, so only the safety cushion counts; hedge shares cover their
    part of the calls. The account is taken at its starting size for each sale, so a gain or loss in between is left out."""
    daily, out = h[h.index.hour == 0], {}
    for d in daily.index[daily.index >= "2018-07-10"]:
        S0, calls, puts, units, delta = float(daily[d]), 0.0, 0.0, 0.0, 0.0
        for a, (exp, S_, legs) in picks.items():
            if a + DAY <= d < exp:
                u, T = size / S_, (exp - d).total_seconds() / 86400 / 365
                (K, _, _, vc), (_, _, _, vp) = legs
                dc, dp = E.bs(S0, K, T, vc, True)[1], E.bs(S0, K, T, vp, False)[1]
                calls, puts = calls + u * max(0.2 * S0 - max(K - S0, 0), 0.1 * S0), puts + u * max(0.2 * S0 - max(S0 - K, 0), 0.1 * K)
                units, delta = units + u, delta + u * (dc + dp)
        covered = min(max(delta, 0.0) / units, 1.0) if units else 0.0  # long hedge shares stand behind this share of the calls
        out[d] = max(calls * (1 - covered), puts) + 0.3 * abs(delta) * S0
    return pd.Series(out)


def part_luck():
    cash = cash_daily()
    rd = pd.read_csv(R.ROOT / "results" / "round12" / "candidate_daily.csv.gz", index_col=0, parse_dates=True)
    ex = lambda s: (s - cash.reindex(s.index)).dropna()  # noqa: E731
    cand, trend, opt = (ex(rd[k]) for k in ("THE CANDIDATE: trend plus Bitcoin option sales, sold Mondays", "the trend alone", "the option sales alone"))
    c = old_bitcoin()
    zero = pd.Series(0.0, index=c.index)
    r = R.trend_returns(c, R.grid_average(c, True), zero, cash, long_cost=50, short_cost=50)
    early = ex(r)["2011-03-01":"2018-07-08"]
    y = R.yahoo("BTC-USD")["close"]
    y = y[~y.index.duplicated()]
    hold = pd.concat([ex(c.pct_change(fill_method=None).dropna())[:"2018-07-08"], ex(y.pct_change(fill_method=None).dropna())["2018-07-09":]])
    rows = []
    for nm, x, seen in (("Candidate, every year since 2011 (trend alone until Jul 2018)", pd.concat([early, cand]), True), ("Trend alone, every year since 2011", pd.concat([early, trend]), True),
                        ("Trend alone, Mar 2011 to Mar 2015, never looked at before", early[:"2015-03-31"], False), ("Option sales, Jul 2018 to Mar 2021, never looked at before", opt[:"2021-03-23"], False),
                        ("Candidate, Jul 2018 to 2026 only", cand, True), ("Candidate, 2022 to 2026 only", cand["2022":], True)):
        d = pd.concat([x.rename("x"), hold.rename("m")], axis=1, sort=True).dropna().to_numpy()
        one = np.ones((len(d), 1))
        (a, t), (al, at) = Z.hac(d[:, 0], one), Z.hac(d[:, 0], np.c_[one, d[:, 1]])
        p = 1 - NormalDist().cdf(t)
        rows.append({"stretch": nm, "excess_per_year": a, "t": t, "beyond_holding_per_year": al, "beyond_holding_t": at, "tries_counted": TRIALS if seen else 1, "expected_lucky": p * (TRIALS if seen else 1)})
    save("luck", rows)
    yr = r["2011-03-01":"2018-07-08"]
    save("old_trend_years", [{"year": int(k), "trend": float((1 + g).prod() - 1), "bitcoin": float((1 + c.pct_change(fill_method=None).reindex(g.index)).prod() - 1)} for k, g in yr.groupby(yr.index.year)])


def part_calls():
    cash, h = cash_daily("2015-01-01"), Z.btc_hours()
    last = f"{pd.Timestamp.now(tz='UTC').normalize() - pd.Timedelta(days=2):%Y-%m-%d}"
    P = {wd: {d: b for d, b in Z.chart_picks("BTC", "2018-07-02", last, h, wd, tn).items() if b} for wd, tn in SALE_DAYS.items()}
    prem = {}
    for wd in P:
        for d, b in P[wd].items():
            T = (b["exp"] - d - DAY).total_seconds() / 86400 / 365
            prem[d] = (E.bs(b["S0"], b["K"], T, b["call"].iv / 100, True)[0] - E.bs(b["S0"], b["K"], T, b["put"].iv / 100, False)[0] - (b["S0"] - b["K"])) / b["S0"] / T
    prem = pd.Series(prem).sort_index().rolling(7, min_periods=3).median().bfill()
    print("futures premium a year inside the option prices:", prem.groupby(prem.index.year).median().round(3).to_dict())
    ser = lambda p, **kw: (lambda r: (r - cash.reindex(r.index)).dropna()["2018-07-09":])(Z.run_legs(p, h, cash, **kw)[0])  # noqa: E731

    def fair(d, exp, S0, K, v, call):
        T = (exp - d - DAY).total_seconds() / 86400 / 365
        F = S0 * (1 + float(prem[:d].iloc[-1]) * T)
        w = Z.implied(E.bs(S0, K, T, v, call)[0] / S0 * F, F, K, T, call)
        return w if w == w else v

    rows, series = [], {}
    rd = pd.read_csv(R.ROOT / "results" / "round12" / "candidate_daily.csv.gz", index_col=0, parse_dates=True)["the trend alone"]
    trend = (rd - cash.reindex(rd.index)).dropna()

    def add(nm, x):
        r = x + cash.reindex(x.index)
        series[nm] = r
        rows.append({**E.line(nm, r, cash), **{f"y{y}": float((1 + r[str(y)]).prod() - 1) for y in range(2018, 2027)}, "hac_t": Z.hac(x.to_numpy(), np.ones((len(x), 1)))[1]})

    st = Z.straddles(P["W-MON"])
    sf = {d: (e, s, [(K, c, g, fair(d, e, s, K, v, c)) for K, c, g, v in legs]) for d, (e, s, legs) in st.items()}
    a = ser(sf)
    add("candidate, futures premium taken out", (trend + a.reindex(trend.index).fillna(0.0)))
    calls = {}
    for wd in P:
        jobs = [(d, m) for d in P[wd] for m in (1.15, 1.30)]
        with ThreadPoolExecutor(12) as ex:
            got = dict(zip(jobs, ex.map(lambda j: Z.near_strike("BTC", P[wd][j[0]]["S0"], j[1], True, P[wd][j[0]]["exp"], j[0], h), jobs)))
        for m in (1.15, 1.30):
            calls[(wd, m)] = {d: (P[wd][d]["exp"], P[wd][d]["S0"], [(g[0], True, -1, g[1])]) for (d, mm), g in got.items() if mm == m and g}
    fc = {k: {d: (e, s, [(L[0][0], True, -1, fair(d, e, s, L[0][0], L[0][3], True))]) for d, (e, s, L) in p.items()} for k, p in calls.items()}
    mean = lambda X: pd.concat(X, axis=1).mean(axis=1)  # noqa: E731
    both = mean([ser(p) for p in fc.values()])
    for m in (1.15, 1.30):
        add(f"calls {round((m - 1) * 100)}% above the price, as traded", mean([ser(p) for k, p in calls.items() if k[1] == m]))
        add(f"calls {round((m - 1) * 100)}% above the price, futures premium taken out", mean([ser(p) for k, p in fc.items() if k[1] == m]))
    add("both far calls, futures premium taken out, sold 10% under", mean([ser(p, cut=0.08) for p in fc.values()]))
    add("trend plus both far calls, twice the account", (trend + 2 * both.reindex(trend.index).fillna(0.0)))
    add("trend plus both far calls, twice the account, sold 10% under", (trend + 2 * mean([ser(p, cut=0.08) for p in fc.values()]).reindex(trend.index).fillna(0.0)))
    save("far_calls", rows, series)
    mg = margin(st, h)
    print("candidate's option margin as a share of the account:", mg.describe(percentiles=[0.5, 0.95, 0.99]).round(2).to_dict(), "highest on", mg.idxmax().date())
    save("margin", [{"year": int(y), "median": float(g.median()), "highest": float(g.max())} for y, g in mg.groupby(mg.index.year)])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", required=True, choices=["luck", "calls"])
    globals()[f"part_{ap.parse_args().part}"]()
