"""Round 22: the $12,000 candidate on the terms of a real account (research only; nothing here places orders).

    python -m tradelab.round22 --part real|small

The same rules as round 12: round 10's Bitcoin and Ether trend, half the account each, plus every Monday a call and a put sold on Bitcoin about four
weeks out on a quarter of the account, direction hedged once a day. What changes is the account:
  sizes     whole option contracts (100 shares of the Bitcoin fund IBIT, about $2,800) and whole Coinbase futures (0.01 Bitcoin, 0.1 Ether), at
            January 2027's dollar size at the start of every stretch, moving with the price after that
  costs     $0.65 an option contract a leg, sold 3% under the price that traded, with Deribit's futures premium taken out of it; $0.27 a futures
            contract a side plus 0.02%; fund shares 0.05% and 0.25% a year
  futures   longs pay and shorts collect funding (Binance's, as Coinbase publishes no history). Before 2020 there is no record: longs pay the later
            average and shorts get nothing
  interest  only on money that can sit in Treasury bills at the broker: not on what backs the futures (45% of their size plus 5% of the account),
            and not on what fund shares cost
  broker    the standard cushion for uncovered options has to fit in the broker's part of the account; if it stops fitting, a sale is bought back
Each calendar year starts again at $12,000 with the last four weeks' option sales already open. "Any month" starts a new account every month.
"""
from __future__ import annotations

import argparse
import math
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from . import round10 as R
from . import round11 as E
from . import round12 as Z
from . import round14 as F
from . import round18 as Q
from .data import binance as B
from .data import coinbase as CB

OUT = R.ROOT / "results" / "round22"
DAY = pd.Timedelta(days=1)
START, TODAY = 12000.0, {"BTC": 47230.0, "ETH": 1542.0}
COIN, OPTION = {"BTC": 0.01, "ETH": 0.1}, 2800.0 / 47230.0  # a future in coins; an option contract in Bitcoin
TRIALS = 13720  # every version tried in all rounds, rounded up
D: dict = {}


def save(name, rows, series=None):
    keep, R.OUT = R.OUT, OUT
    try:
        return R.save(name, rows, series)
    finally:
        R.OUT = keep


def load(options=True):
    """Prices, funding, T-bills, trend positions and every option sale."""
    cash, h = F.cash_daily("2015-01-01"), Z.btc_hours()
    last = f"{pd.Timestamp.now(tz='UTC').normalize() - 2 * DAY:%Y-%m-%d}"
    px = {c: CB.candles(f"{c}-USD", a, last)["close"].dropna() for c, a in (("BTC", "2015-07-20"), ("ETH", "2016-05-20"))}
    fund = {}
    for c in px:
        f = B.funding(f"{c}USDT", "2020-01", B.today_month())
        fund[c] = f.groupby(f.index.floor("D")).sum()
    pos = {c: R.grid_average(x, True) for c, x in px.items()}
    pair = Q.option_sets(h, last)[0] if options else {}
    h0 = h[h.index.hour == 0]
    days = [d for d in h0.index if d >= pd.Timestamp("2018-07-10", tz="UTC") and all(d - DAY in x.index for x in px.values())]
    mean = {c: float(f.mean()) for c, f in fund.items()}
    row = {c: [(float(pos[c][d - DAY]), *((float(fund[c].get(d - DAY, 0.0)),) * 2 if d.year >= 2020 else (mean[c], 0.0))) for d in days] for c in px}
    return {"days": days, "S": {"BTC": [float(h0[d]) for d in days], "ETH": [float(px["ETH"][d - DAY]) for d in days]}, "row": row, "cash": [float(cash.get(d - DAY, 0.0)) for d in days],
            "pair": pair, "h": h}


def put_data(d):
    D.update(d)


def account(a, b, cap=START, trend=1.0, options=1.0, whole=True, shares=False, interest=True, cut=0.03, weekday=0, seed=True, half_bp=2.0, any_cost=8e-4):
    """One account from midnight a to midnight b, in dollars. Returns its value each day and how often a sale didn't fit or was bought back."""
    days, S, row = D["days"], D["S"], D["row"]
    i0 = next(i for i, d in enumerate(days) if d >= a)
    k = {c: TODAY[c] / S[c][i0] for c in COIN}
    eq, fut, shr, book, curve, skipped = cap, dict.fromkeys(COIN, 0.0), dict.fromkeys(COIN, 0.0), [], [], 0

    def value(x, d, s):
        T = (x["exp"] - d).total_seconds() / 86400 / 365
        q = [(sg, *E.bs(s, K, T, v, c)) for K, c, sg, v in x["L"]]
        return sum(sg * p for sg, p, _ in q), sum(sg * e for sg, _, e in q), T

    def cushion(B_, s):  # what a US broker wants behind uncovered options, the larger side
        side = {c: sum(x["n"] * max(0.2 * s - max((K - s) if c else (s - K), 0.0), 0.1 * (s if c else K)) for x in B_ for K, cc, _, _ in x["L"] if cc == c) for c in (True, False)}
        return OPTION * k["BTC"] * max(side.values()) if B_ else 0.0

    sales = {x + DAY: v for x, v in D["pair"].items() if x.weekday() == weekday}
    for i in range(i0, len(days)):
        d = days[i]
        if d > b:
            break
        s = {c: S[c][i] for c in COIN}
        u = OPTION * k["BTC"]  # dollars an option contract gains for each dollar of Bitcoin's own price
        if i > i0:
            dt = (d - days[i - 1]) / DAY
            g = 0.0
            for c in COIN:
                move = (s[c] - S[c][i - 1]) * k[c]
                _, pay, get = row[c][i]
                f = fut[c] * S[c][i - 1] * k[c]
                g += (fut[c] + shr[c]) * move - f * (pay if f > 0 else get) - shr[c] * S[c][i - 1] * k[c] * 0.0025 / 365 * dt
            if interest:
                back = 0.05 * eq + 0.45 * sum(abs(fut[c]) * S[c][i - 1] * k[c] for c in COIN)
                g += max(eq - back - sum(shr[c] * S[c][i - 1] * k[c] for c in COIN), 0.0) * D["cash"][i]
            keep = []
            for x in book:
                if x["exp"] <= d:
                    SX = float(D["h"][x["exp"]])
                    pay = sum(sg * max((SX - K) if c else (K - SX), 0.0) for K, c, sg, _ in x["L"])
                    g += x["n"] * u * (pay - x["v"] + x["dl"] * (s["BTC"] - SX))  # its hedge is closed at expiry, 08:00
                else:
                    v, x["dl"], _ = value(x, d, s["BTC"])
                    g += x["n"] * u * (v - x["v"])
                    x["v"] = v
                    keep.append(x)
            book, eq = keep, eq + g
        if eq <= 0:
            curve += [(z, 0.0) for z in days[i:] if z <= b]
            break
        if i == i0 and seed and options:  # sales of the last four weeks, as if the account had been running
            for t, (exp, S_, L) in sales.items():
                if t < d < exp:
                    x = {"exp": exp, "L": L, "n": 0.25 * options * cap / (u * s["BTC"])}
                    x["n"] = round(x["n"]) if whole else x["n"]
                    x["v"], x["dl"], _ = value(x, d, s["BTC"])
                    book.append(x)
        room = lambda: eq * 0.95 - 0.45 * sum(abs(fut[c]) * s[c] * k[c] for c in COIN) - 0.3 * sum(shr[c] * s[c] * k[c] for c in COIN)  # noqa: E731
        while book and cushion(book, s["BTC"]) > room():
            x = max(book, key=lambda x: cushion([x], s["BTC"]))
            book.remove(x)
            T = (x["exp"] - d).total_seconds() / 86400 / 365
            back = sum(sg * E.bs(s["BTC"], K, T, min(v * 1.15, 4.0), c)[0] * 1.02 for K, c, sg, v in x["L"])
            eq += x["n"] * u * (back - x["v"]) - x["n"] * 0.65 * 2
            skipped += 1
        if options and d in sales:
            exp, S_, L = sales[d]
            n = 0.25 * options * eq / (u * s["BTC"])
            x = {"exp": exp, "L": L, "n": round(n) if whole else n}
            if x["n"]:
                x["v"], x["dl"], T = value(x, d, s["BTC"])
                if cushion(book + [x], s["BTC"]) <= room():
                    got = sum(sg * E.bs(s["BTC"], K, T, v, c)[0] * (1 - cut) for K, c, sg, v in L)
                    eq += x["n"] * u * (x["v"] - got) - x["n"] * 0.65 * 2
                    book.append(x)
                else:
                    skipped += 1
        for c in COIN:
            p = s[c] * k[c]
            w = row[c][i][0] * trend
            want = w * eq / 2 / p - (sum(x["n"] * x["dl"] for x in book) * OPTION if c == "BTC" else 0.0)  # in today's coins
            sh = max(want, 0.0) if shares else 0.0
            fu = want - sh
            if whole:
                n, cur = fu / COIN[c], fut[c] / COIN[c]
                fu = (cur if abs(n - cur) <= 0.5 else round(n)) * COIN[c]
            x, y = abs(fu - fut[c]), abs(sh - shr[c])
            if y * p < 30.0 and sh > 0:  # not worth a trade
                sh, y = shr[c], 0.0
            eq -= (x / COIN[c] * 0.27 + x * p * half_bp / 1e4 if whole else x * p * any_cost) + y * p * 5e-4
            fut[c], shr[c] = fu, sh
        curve.append((d, eq))
    e = pd.Series(dict(curve))
    return e, skipped


YEARS = range(2018, 2027)


def one(job):
    nm, kw, kind = job
    cap = kw.get("cap", START)
    mid = lambda y: pd.Timestamp(f"{y}-01-01", tz="UTC")  # noqa: E731
    if kind == "years":
        out, rets, sk = {}, [], 0
        drop = usd = 0.0
        for y in YEARS:
            e, s = account(max(mid(y), pd.Timestamp("2018-07-10", tz="UTC")), mid(y + 1), **kw)
            top = np.maximum(e.cummax(), cap)
            out[f"y{y}"], drop, usd, sk = e.iloc[-1] / cap - 1, min(drop, float((e / top - 1).min())), min(usd, float((e - top).min())), sk + s
            r = pd.concat([pd.Series([cap]), e]).pct_change(fill_method=None).iloc[1:]
            rets.append(r if y == 2018 else pd.Series(r.to_numpy()[1:], e.index[1:]))
        g = lambda a, b: float(np.prod([1 + out[f"y{i}"] for i in range(a, b + 1)]) ** (1 / (b - a + 1)) - 1)  # noqa: E731
        r = pd.concat(rets)
        r.index = r.index - DAY
        x = (r - pd.Series(D["cash"], [d - DAY for d in D["days"]]).reindex(r.index).fillna(0.0)).to_numpy()
        t, t5 = (Z.hac(z, np.ones((len(z), 1)))[1] for z in (x, x[r.index >= mid(2022)]))
        chain = (1 + r).cumprod()
        return {"rule": nm, "start": cap, "2022_24": g(2022, 2024), "2025": out["y2025"], "2026": out["y2026"], "2022_26": g(2022, 2026), **out, "drop_in_a_year": drop, "drop_in_a_year_usd": usd,
                "drop_across_years": float((chain / np.maximum(chain.cummax(), 1.0) - 1).min()), "sales_dropped": sk, "t": t, "t_2022_26": t5, "expected_lucky": TRIALS * 0.5 * math.erfc(t / math.sqrt(2))}, r
    low, end, fall = [], [], []
    for a in pd.date_range("2018-08-01", "2026-01-01", freq="MS", tz="UTC"):
        e, _ = account(a, a + 365 * DAY, **{**kw, "seed": False})
        low.append((float(e.min() - cap), a)), end.append(float(e.iloc[-1] / cap - 1)), fall.append((float((e - np.maximum(e.cummax(), cap)).min()), a))
    n = sum(a.year >= 2022 for _, a in low)
    return {"rule": nm, "starts": len(end), "deepest_under_start_usd": min(low)[0], "that_start": str(min(low)[1])[:10], "worst_year_end": min(end), "share_losing": float(np.mean(np.array(end) < 0)),
            "share_20pct": float(np.mean(np.array(end) >= 0.2)), "share_20pct_2022_on": float(np.mean(np.array(end[-n:]) >= 0.2)), "biggest_fall_from_high_usd": min(fall)[0], "fall_start": str(min(fall)[1])[:10]}, None


def part_small():
    """The trend alone on $1,500, with a fund for the longs: Kalshi's small futures (0.13% a side) or Coinbase's whole contracts for the shorts."""
    put_data(load(options=False))
    base = dict(options=0.0, cap=1500.0)
    runs = {"longs as fund shares, shorts in Kalshi's small futures": dict(whole=False, shares=True, any_cost=13e-4), "the same, no interest at all": dict(whole=False, shares=True, any_cost=13e-4, interest=False),
            "longs as fund shares, shorts in Coinbase's whole contracts": dict(shares=True), "futures both ways, Kalshi": dict(whole=False, any_cost=13e-4), "futures both ways, Kalshi, no interest": dict(whole=False, any_cost=13e-4, interest=False)}
    got = [one((k, {**base, **v}, "years")) for k, v in runs.items()]
    save("small", [r for r, _ in got], {r["rule"]: s for r, s in got})
    save("small_any_month", [one((k, {**base, **v}, "months"))[0] for k, v in runs.items()])


def part_real():
    put_data(load())
    real = {"THE CANDIDATE on a real $12,000 account: futures both ways": {}, "longs held as fund shares instead": dict(shares=True)}
    runs = {**real, "no interest at all": dict(interest=False), "any size, same costs": dict(whole=False), "any size, longs as fund shares": dict(whole=False, shares=True),
            "options sold 6% under the traded price": dict(cut=0.06), "options sold on Wednesdays": dict(weekday=2), "options sold on Fridays": dict(weekday=4),
            "the trend alone": dict(options=0.0), "the trend alone, longs as fund shares": dict(options=0.0, shares=True), "the option sales alone": dict(trend=0.0),
            "twice the money, $24,000": dict(cap=24000.0), "half the money, $6,000": dict(cap=6000.0)}
    jobs = [(k, v, "years") for k, v in runs.items()] + [(k, v, "months") for k, v in real.items()]
    with ProcessPoolExecutor(initializer=put_data, initargs=(dict(D),)) as ex:
        got = list(ex.map(one, jobs))
    save("real", [r for r, s in got if s is not None], {r["rule"]: s for r, s in got if s is not None})
    save("any_month", [r for r, s in got if s is None])


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", required=True, choices=["real", "small"])
    globals()[f"part_{ap.parse_args().part}"]()
