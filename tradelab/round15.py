"""Round 15: can the candidate's loss be capped and still make about 20% a year? Every version uses real option prices (Deribit, hourly).

    python -m tradelab.round15 --part capped

  A. Protection. The same weekly sale (a call and a put at the price, or 15% away, a quarter of the account), with far options bought on both sides:
     30%, 40/45% or 50/60% away, on the call side only, or "the farthest that traded that day" between 30% and 60% away. Bought 5%
     over the traded price, sold 3-5% under. Chosen on Monday sales; the farthest-protection version is then run on Wednesday and
     Friday sales, which were not looked at while choosing.
  B. Spreads that follow the trend: sell a put spread in an uptrend, a call spread in a downtrend. Not hedged, loss capped by design.
  C. A limit on sudden loss: size new sales, and buy sets back (2% over, at 15% higher volatility), so that an instant 30% move either way never costs
     the whole account more than 60%, 45% or 35%.
  D. What an instant move costs the candidate today, on a usual day and on the worst day; and how much of the result sits in five months.
Nothing here places orders.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import round10 as R
from . import round11 as E
from . import round12 as Z
from . import round14 as F
from .data import coinbase as CB

OUT = R.ROOT / "results" / "round15"
DAY = pd.Timedelta(days=1)
AWAY = [(0.5, False), (0.6, False), (0.7, False), (0.85, False), (1.15, True), (1.3, True), (1.45, True), (1.6, True)]
ATM = [(1.0, True, -1), (1.0, False, -1)]
STR = [(1.15, True, -1), (0.85, False, -1)]
SHAPES = {"protection 30% away": ATM + [(0.7, False, 1), (1.3, True, 1)], "protection 40% below, 45% above": ATM + [(0.6, False, 1), (1.45, True, 1)],
          "protection 50% below, 60% above": ATM + [(0.5, False, 1), (1.6, True, 1)], "call protection 30% above only": ATM + [(1.3, True, 1)],
          "call protection 45% above only": ATM + [(1.45, True, 1)], "call protection 60% above only": ATM + [(1.6, True, 1)],
          "sold 15% away, protection 40% below, 45% above": STR + [(0.6, False, 1), (1.45, True, 1)], "sold 15% away, call protection 60% above only": STR + [(1.6, True, 1)]}


def save(name, rows, series=None):
    keep, R.OUT = R.OUT, OUT
    try:
        return R.save(name, rows, series)
    finally:
        R.OUT = keep


class Book:
    """One weekday's sales: the at-the-money pair and everything that traded near the listed distances that day."""

    def __init__(self, wd, h, last):
        self.P = {d: b for d, b in Z.chart_picks("BTC", "2018-07-02", last, h, wd, F.SALE_DAYS[wd]).items() if b}
        jobs = [(d, m, c) for d in self.P for m, c in AWAY]
        with ThreadPoolExecutor(12) as ex:
            self.g = dict(zip(jobs, ex.map(lambda j: Z.near_strike("BTC", self.P[j[0]]["S0"], j[1], j[2], self.P[j[0]]["exp"], j[0], h, tol=0.06 if 0.6 < j[1] < 1.4 else 0.1), jobs)))

    def leg(self, d, m, c, sg):
        if m == 1.0:
            b = self.P[d]
            return b["K"], c, sg, (b["call"] if c else b["put"]).iv / 100
        x = self.g.get((d, m, c))
        return x and (x[0], c, sg, x[1])

    def sets(self, shape):
        out = {d: (b["exp"], b["S0"], [self.leg(d, *s) for s in shape]) for d, b in self.P.items()}
        return {d: v for d, v in out.items() if all(v[2])}

    def farthest(self, core=tuple(ATM)):
        out = {}
        for d, b in self.P.items():
            legs = [self.leg(d, *s) for s in core]
            for c, ms in ((True, (1.6, 1.45, 1.3)), (False, (0.5, 0.6, 0.7))):
                legs.append(next((self.leg(d, m, c, 1) for m in ms if self.leg(d, m, c, 1)), None))
            if all(legs):
                out[d] = (b["exp"], b["S0"], legs)
        return out


def simulate(sets, h, trend_pos, limit=9.0, shock=0.3, size=0.25, cut=0.03, over=0.02, dearer=1.15, hedge_bps=8.0, cash=None, spare=0.0, far=0.02):
    """Day by day, written apart from round12.run_legs so that each checks the other. Returns daily P&L above T-bills, and for each
    midnight what an instant `shock` either way would cost trend and options together. With `cash`, the sets must also fit a US broker's standard
    cushion for uncovered options (20% of the price less the distance to the strike, at least 10%; the larger side) plus 30% of all futures, kept
    under `cash` of the account; `spare` is a cushion other positions already use."""
    daily = h[h.index.hour == 0]
    daily = daily[daily.index >= "2018-07-09"]
    idx, X, n = list(daily.index), daily.to_numpy(), len(daily)
    sales = {a + DAY: v for a, v in sets.items()}
    pnl, hd, book, risk, sold, closed = np.zeros(n), np.zeros(n), [], {}, 0.0, 0
    moves = (-shock, shock)
    for i, d in enumerate(idx):
        S0, t0, keep = X[i], float(trend_pos.get(d, 0.0) or 0.0), []
        for b in book:
            if b["exp"] <= d:
                SX = float(h[b["exp"]])
                pay = sum(sg * max((SX - K) if c else (K - SX), 0.0) for K, c, sg, _ in b["L"])
                pnl[i] += b["u"] * (pay - b["v"]) + b["u"] * b["dl"] * (S0 - SX)
            else:
                keep.append(b)
        book = keep

        def mark(b):
            T = (b["exp"] - d).total_seconds() / 86400 / 365
            q = [(sg, *E.bs(S0, K, T, v, c)) for K, c, sg, v in b["L"]]
            b["v"], b["dl"] = sum(sg * a for sg, a, _ in q), sum(sg * e for sg, _, e in q)
            b["side"] = {k: b["u"] * sum(max(0.2 * S0 - max((K - S0) if c else (S0 - K), 0.0), 0.1 * (S0 if c else K)) for K, c, sg, _ in b["L"] if c == k and sg < 0) for k in (True, False)}
            b["hit"] = {m: b["u"] * (sum(sg * E.bs(S0 * (1 + m), K, T, min(v * 1.5, 3.0), c)[0] for K, c, sg, v in b["L"]) - b["v"] - b["dl"] * S0 * m) for m in moves}

        for b in book:
            was = b["v"]
            mark(b)
            pnl[i] += b["u"] * (b["v"] - was)
        worst = lambda B: min((t0 * m + sum(b["hit"][m] for b in B), m) for m in moves)  # noqa: E731
        need = lambda B: max(sum(b["side"][k] for b in B) for k in (True, False)) + 0.3 * (abs(sum(b["u"] * b["dl"] for b in B)) * S0 + abs(t0) + spare) if B else 0.0  # noqa: E731
        fits = lambda B: cash is None or need(B) <= cash  # noqa: E731
        while book and (worst(book)[0] < -limit or not fits(book)):
            m = worst(book)[1]
            j = min(range(len(book)), key=lambda j: book[j]["hit"][m]) if worst(book)[0] < -limit else max(range(len(book)), key=lambda j: max(book[j]["side"].values()))
            b = book.pop(j)
            T = (b["exp"] - d).total_seconds() / 86400 / 365
            out = sum(sg * E.bs(S0, K, T, min(v * (dearer if sg < 0 else 1.0), 4.0), c)[0] * (1 + over if sg < 0 else 1 - over) for K, c, sg, v in b["L"])
            pnl[i] += b["u"] * (out - b["v"])
            closed += 1
        if d in sales:
            exp, S_, L = sales[d]
            T = (exp - d).total_seconds() / 86400 / 365
            for f in (1.0, 0.5):
                b = {"exp": exp, "L": L, "u": size * f / S_}
                mark(b)
                if worst(book + [b])[0] >= -limit and fits(book + [b]):
                    got = sum(sg * E.bs(S0, K, T, v, c)[0] * (1.02 + cut if sg > 0 else 1 - cut if abs(K / S0 - 1) < 0.05 else 1 - far - cut) for K, c, sg, v in L)
                    pnl[i] += b["u"] * (b["v"] - got)
                    book.append(b)
                    sold += f
                    break
        hd[i] = -sum(b["u"] * b["dl"] for b in book)
        risk[d] = worst(book)[0]
    tot = pnl + np.r_[0.0, hd[:-1] * np.diff(X)] - np.abs(np.diff(np.r_[0.0, hd])) * X * hedge_bps / 1e4
    return pd.Series(tot, index=daily.index - DAY), pd.Series(risk), sold, closed


def part_capped():
    cash, h = F.cash_daily("2015-01-01"), Z.btc_hours()
    last = f"{pd.Timestamp.now(tz='UTC').normalize() - pd.Timedelta(days=2):%Y-%m-%d}"
    rd = pd.read_csv(R.ROOT / "results" / "round12" / "candidate_daily.csv.gz", index_col=0, parse_dates=True)
    trend = (rd["the trend alone"] - cash.reindex(rd.index)).dropna()
    px = {c: CB.candles(f"{c}-USD", a, last)["close"].dropna() for c, a in (("BTC", "2015-07-20"), ("ETH", "2016-05-20"))}
    pos = sum(R.grid_average(x, True).shift(1) for x in px.values()) / 2
    raw = sum(R.S.trend_signal(px["BTC"], k, a, b, True) for k, a, b in R.GRID) / len(R.GRID)
    books = {wd: Book(wd, h, last) for wd in F.SALE_DAYS}
    mon = books["W-MON"]
    ser = lambda p, **kw: (lambda r: (r - cash.reindex(r.index)).dropna()["2018-07-09":])(Z.run_legs(p, h, cash, **kw)[0])  # noqa: E731
    rows, series = [], {}

    def add(nm, x, **kw):
        m = (trend + x.reindex(trend.index).fillna(0.0))
        r = m + cash.reindex(m.index)
        mo = (1 + r["2022":]).resample("ME").prod() - 1
        yrs = len(r["2022":]) / 365
        series[nm] = r
        rows.append({**E.line(nm, r, cash), **{f"y{y}": float((1 + r[str(y)]).prod() - 1) for y in range(2018, 2027)}, "hac_t": Z.hac(m.to_numpy(), np.ones((len(m), 1)))[1],
                     "without_best_5_months_2022_26": float((1 + mo.drop(mo.nlargest(5).index)).prod() ** (1 / yrs) - 1), "months_up_2022_26": float((mo > 0).mean()), **kw})

    plain = mon.sets(ATM)
    add("The candidate, no protection", ser(plain), sales=len(plain))
    for nm, s in SHAPES.items():
        p = mon.sets(s)
        add(nm, ser(p), sales=len(p))
    for wd, b in books.items():
        p = b.farthest()
        day = {"W-MON": "Mondays", "W-WED": "Wednesdays", "W-FRI": "Fridays"}[wd]
        add(f"farthest protection that traded, {day}", ser(p), sales=len(p))
    far = mon.farthest()
    add("farthest protection, one and a half times the options", 1.5 * ser(far), sales=len(far))
    add("farthest protection, sold 6% under and bought 8% over", ser(far, cut=0.06), sales=len(far))
    add("sold 15% away, farthest protection", ser(mon.farthest(tuple(STR))), sales=len(mon.farthest(tuple(STR))))
    for a, b in ((1.0, 0.15), (0.15, 0.30)):
        p = {}
        for d, bb in mon.P.items():
            s = float(raw.get(d, 0.0))
            up = s > 0
            near, far_ = (1.0 if a == 1.0 else 1 - a if up else 1 + a), (1 - b if up else 1 + b)
            L = [mon.leg(d, near, not up, -1), mon.leg(d, far_, not up, 1)]
            if all(L):
                p[d] = (bb["exp"], bb["S0"], L)
        add(f"spread that follows the trend, {'at the price' if a == 1.0 else '15% away'} and {round(b * 100)}% away", ser(p, hedged=False), sales=len(p))
    shocks = []
    for lab, p in (("no protection", plain), ("farthest protection", far)):
        for lim in (9.0, 0.60, 0.45, 0.35):
            x, risk, sold, closed = simulate(p, h, pos, lim)
            if lim < 9:
                add(f"{lab}, sudden 30% move limited to {round(lim * 100)}% of the account", x, sales=sold, bought_back=closed)
            else:
                print(lab, "two separate programs agree to", float((x - ser(p).reindex(x.index)).abs()["2018-07-10":].max()))
            shocks.append({"version": lab + ("" if lim == 9 else f", limited to {round(lim * 100)}%"), "usual_loss": float(risk.median()), "worst_1pct_loss": float(risk.quantile(0.01)), "worst_loss": float(risk.min())})
    for lab, kind in (("no protection", "sets"), ("farthest protection", "farthest")):  # all three sale days, a third each, so no single day is picked
        p = {}
        for b in books.values():
            p.update(b.sets(ATM) if kind == "sets" else b.farthest())
        for k, lim in ((1.0, 9.0), (1.0, 0.60), (1.0, 0.45), (1.5, 9.0), (1.5, 0.60)):
            if kind == "sets" and k > 1:
                continue
            x, risk, sold, closed = simulate(p, h, pos, lim, size=0.25 * k / 3)
            nm = f"{lab}, sold on all three days{'' if k == 1 else ', one and a half times the options'}{'' if lim == 9 else f', sudden 30% move limited to {round(lim * 100)}%'}"
            add(nm, x, sales=sold, bought_back=closed)
            shocks.append({"version": nm, "usual_loss": float(risk.median()), "worst_1pct_loss": float(risk.quantile(0.01)), "worst_loss": float(risk.min())})
    save("capped", rows, series)
    save("sudden_moves", shocks)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", required=True, choices=["capped"])
    globals()[f"part_{ap.parse_args().part}"]()
