"""Round 23: prediction markets and crypto in one strategy, for $1,500 (research only; nothing here places orders).

    python -m tradelab.round23 --part signals|covers|lead|weekly|poly

The rules were written down and committed before any result: tradelab/inputs/ROUND23_RULES.md. Kalshi's hourly quotes are saved in tradelab/inputs (r23_*.csv.gz).
"""
from __future__ import annotations

import argparse
import json
import math
import urllib.parse

import numpy as np
import pandas as pd

from . import round10 as R
from . import round12 as Z
from . import round21 as Q
from .data import binance as B
from .data import coinbase as CB
from .data.http import get_json

OUT, INP = R.ROOT / "results" / "round23", R.ROOT / "tradelab" / "inputs"
START, TRIALS, NY = 1500.0, 13820, "America/New_York"  # tries in all rounds, this one included
FUND, FEE_FUND, KFUT = 5e-4, 0.0025 / 365, 13e-4       # fund shares a side, a day; Kalshi's small futures a side
HOUR, DAY = pd.Timedelta(hours=1), pd.Timedelta(days=1)


def save(name, rows, series=None):
    keep, R.OUT = R.OUT, OUT
    try:
        return R.save(name, rows, series)
    finally:
        R.OUT = keep


# ------------------------------------------------------------------ prices and quotes

def prices():
    """Hourly prices, and for every New York midnight since 2021 the price an hour later, the trend's position and the funding until the next one."""
    h = {"BTC": Z.btc_hours()}
    e = B.klines("ETHUSDT", "1h", "2018-05", B.today_month())["open"]
    d = CB.candles("ETH-USD", "2026-11-01", f"{pd.Timestamp.now(tz='UTC'):%Y-%m-%d}")["close"]
    ix = h["BTC"].index
    e = pd.concat([e, d.rename(index=lambda t: t + DAY)[lambda s: s.index > e.index[-1]]])
    h["ETH"] = e[~e.index.duplicated()].reindex(ix).interpolate(limit=30).ffill()
    at = pd.date_range(pd.Timestamp("2021-06-01", tz=NY), ix[-1].tz_convert(NY).normalize(), freq="D").tz_convert("UTC")
    at = at[at + HOUR <= ix[-1]]
    px = pd.DataFrame({c: h[c].reindex(at + HOUR).to_numpy() for c in h}, index=at)
    pos, scale, fund = {}, {}, {}
    for c, a in (("BTC", "2015-07-20"), ("ETH", "2016-05-20")):
        x = CB.candles(f"{c}-USD", a, f"{pd.Timestamp.now(tz='UTC'):%Y-%m-%d}")["close"].dropna()
        x = x[x.index < pd.Timestamp.now(tz="UTC").normalize()]
        g = R.grid_average(x, True)
        v = (0.4 / (x.pct_change(fill_method=None).rolling(30, min_periods=20).std() * math.sqrt(365))).clip(upper=1.0)
        day = pd.DatetimeIndex([t.normalize() - DAY for t in at])  # the last whole UTC day before New York's midnight
        pos[c], scale[c] = g.reindex(day).to_numpy(), v.reindex(day).to_numpy()
        f = B.funding(f"{c}USDT", "2021-05", B.today_month())
        cs = pd.concat([pd.Series([0.0], [f.index[0] - HOUR]), f.cumsum()])
        fund[c] = cs.reindex(at + HOUR, method="ffill").diff().shift(-1).fillna(0.0).to_numpy()
    f = lambda d: pd.DataFrame(d, index=at)  # noqa: E731
    return h, px, f(pos), f(scale), f(fund)


def run(w, px, fund):
    """Daily returns from weights set at each midnight (traded an hour later). Any size, no interest."""
    ret = px.pct_change(fill_method=None).shift(-1)
    lo, sh = w.clip(lower=0), (-w).clip(lower=0)
    r = (w * ret - lo * FEE_FUND + sh * fund).sum(axis=1)
    cost = (lo.diff().abs() * FUND + sh.diff().abs() * KFUT).sum(axis=1)
    return (r - cost)[ret.notna().all(axis=1)]


def line(nm, r, extra=None, base=None):
    """One table row: each year from $1,500, worst drop from the high within a year, and the luck count."""
    y, drop, usd = {}, 0.0, 0.0
    for k, g in r.groupby(r.index.tz_convert(NY).year):
        e = START * (1 + g).cumprod()
        top = np.maximum(e.cummax(), START)
        y[f"y{k}"], drop, usd = float(e.iloc[-1] / START - 1), min(drop, float((e / top - 1).min())), min(usd, float((e - top).min()))
    one = lambda x: np.ones((len(x), 1))  # noqa: E731
    t = Z.hac(r.to_numpy(), one(r))[1]
    row = {"rule": nm, "from": str(r.index[0])[:10], "days": len(r), **y, "per_year": float((1 + r).prod() ** (365 / len(r)) - 1), "worst_drop": drop, "worst_drop_usd": usd, "t": t,
           "expected_lucky": TRIALS * 0.5 * math.erfc(t / math.sqrt(2)), **(extra or {})}
    if base is not None:
        d = (r - base.reindex(r.index)).dropna()
        row |= {"trend_same_days": float((1 + base.reindex(r.index).dropna()).prod() ** (365 / len(d)) - 1), "better_by_t": Z.hac(d.to_numpy(), one(d))[1] if d.abs().sum() > 0 else 0.0}
    return row


def quotes(name, at=None):
    """Middle prices of each contract, hour by hour, carried forward while it is open; or at each midnight."""
    d = pd.read_csv(INP / f"r23_{name}.csv.gz")
    d = d[(d.ask > d.bid) & (d.ask - d.bid <= 0.25)]
    d["at"], d["mid"] = pd.to_datetime(d.ts, unit="s", utc=True), (d.bid + d.ask) / 2
    m = d.pivot_table(index="at", columns="t", values="mid", aggfunc="last")
    ix = m.index.union(at) if at is not None else pd.date_range(m.index[0], m.index[-1], freq="h")
    last = d.groupby("t")["at"].max()
    m = m.reindex(ix).ffill(limit=24 * 7)
    for t in m:
        m.loc[m.index > last[t], t] = np.nan
    return m.reindex(at) if at is not None else m


def info(name):
    m = pd.read_csv(INP / f"r23_{name}_markets.csv").drop_duplicates("ticker").set_index("ticker")
    for c in ("open_time", "close_time"):
        m[c] = pd.to_datetime(m[c], utc=True, format="ISO8601")
    return m


# ------------------------------------------------------------------ reading Kalshi and Polymarket

LAW = ["KXGENIUS", "KXSTABLECOIN", "KXCRYPTOSTRUCTURE", "KXCLARITYACT", "KXBTCRESERVE", "KXCRYPTORESERVE", "KXCRYPTOCAPGAIN"]


def listing(**q):
    """Markets of a series or an event, old and recent."""
    out = {}
    for path, kw in (("historical/markets", {}), ("markets", {})):
        cur = None
        for _ in range(20):
            r = Q.kget(path, limit=1000, **q, **kw, **({"cursor": cur} if cur else {}))
            for m in r.get("markets") or []:
                out.setdefault(m["ticker"], (m, path))
            cur = r.get("cursor")
            if not cur or not r.get("markets"):
                break
    return out


def hourly(series, ticker, path, a, b):
    rows, g = [], lambda d, k: float((d or {}).get(k) or (d or {}).get(k + "_dollars") or "nan")
    while a < b:
        z = min(a + 4900 * 3600, b)
        r = Q.kget(f"historical/markets/{ticker}/candlesticks" if path.startswith("hist") else f"series/{series}/markets/{ticker}/candlesticks", start_ts=a, end_ts=z, period_interval=60)
        rows += [(ticker, x["end_period_ts"], g(x.get("yes_bid"), "close"), g(x.get("yes_ask"), "close"), float(x.get("volume_fp") or x.get("volume") or 0)) for x in r.get("candlesticks") or []]
        a = z
    return rows


def part_law():
    ts = lambda x: int(pd.Timestamp(x).timestamp())  # noqa: E731
    info_, rows = [], []
    for s in LAW:
        for t, (m, path) in listing(series_ticker=s).items():
            info_.append({"s": s, **{k: m.get(k) for k in ("ticker", "event_ticker", "title", "yes_sub_title", "open_time", "close_time", "result", "floor_strike", "cap_strike", "strike_type")}})
            rows += hourly(s, t, path, ts(m["open_time"]), min(ts(m["close_time"]), int(pd.Timestamp.now(tz="UTC").timestamp())))
        print(s, len(info_), len(rows), flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(info_).to_csv(OUT / "r23_law_markets.csv", index=False)
    pd.DataFrame(rows, columns=["t", "ts", "bid", "ask", "vol"]).to_csv(OUT / "r23_law.csv.gz", index=False)


def part_poly():
    """Polymarket's price of Trump winning in 2024: read only, a US member may not trade there."""
    ev = (get_json("https://gamma-api.polymarket.com/events?" + urllib.parse.urlencode({"slug": "presidential-election-winner-2024"})) or [{}])[0]
    m = next(x for x in ev["markets"] if "donald trump" in x["question"].lower())
    tok, rows = json.loads(m["clobTokenIds"])[0], []
    cur = None
    for _ in range(20):
        r = get_json("https://data-api.polymarket.com/v2/prices-history?" + urllib.parse.urlencode({"token_id": tok, "interval": "max", "bucket_seconds": 10800, "limit": 10000, **({"cursor": cur} if cur else {})})) or {}
        rows += [{"t": int(x["timestamp"]), "p": float(x["price"])} for x in r.get("data") or []]
        cur = (r.get("pagination") or {}).get("next_cursor")
        if not cur:
            break
    print(m["question"], len(rows), rows[:1], rows[-1:], flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT / "r23_trump.csv", index=False)


# ------------------------------------------------------------------ Kalshi's Friday contracts against options

def above(S, K, T, v, slope):
    """Chance of ending above K, from the option market's volatility at K and its slope."""
    s = v * math.sqrt(T)
    d1 = (math.log(S / K) + v * v * T / 2) / s
    return min(max(Q._n(d1 - s) - S * Q._phi(d1) * math.sqrt(T) * slope / K, 0.0), 1.0)


def part_weekly():
    from concurrent.futures import ThreadPoolExecutor
    h = {"BTC": Z.btc_hours(), "ETH": B.klines("ETHUSDT", "1h", "2024-06", B.today_month())["open"]}
    found = []
    for day in pd.date_range("2024-08-02", "2026-12-25", freq="W-FRI"):
        for cur in ("BTC", "ETH"):
            end = pd.Timestamp(f"{day:%Y-%m-%d} 17:00", tz=NY).tz_convert("UTC")
            if end - 72 * HOUR not in h[cur].index:
                continue
            S = float(h[cur][end - 72 * HOUR])
            for pre in (f"KX{cur}D", f"{cur}D"):
                got = {t: v for t, v in listing(event_ticker=f"{pre}-{day:%y%b%d}17".upper()).items() if v[0].get("floor_strike") and abs(float(v[0]["floor_strike"]) / S - 1) < 0.15 and v[0].get("result") in ("yes", "no")}
                found += [(cur, end, pre, t, float(m["floor_strike"]), m["result"] == "yes", path) for t, (m, path) in got.items()]
                if got:
                    break
        if day.day <= 7:
            print(day.date(), len(found), flush=True)
    q = {}
    for cur, end, pre, t, K, yes, path in found:
        a = int(end.timestamp())
        for _, ts, b, k, v in hourly(pre, t, path, a - 73 * 3600, a - 23 * 3600):
            q[(t, (a - ts) // 3600)] = (b, k, v)
    print(len(found), "contracts,", len(q), "hourly quotes", flush=True)
    jobs = sorted({(cur, end - n * HOUR) for cur, end, *_ in found for n in (72, 24)})

    def book(j):
        try:
            return j, Z.option_trades(j[0], j[1] - 6 * HOUR, j[1])
        except Exception as e:  # noqa: BLE001
            print(j, e, flush=True)
            return j, pd.DataFrame()
    with ThreadPoolExecutor(6) as ex:
        books = dict(ex.map(book, jobs))
    rows = []
    for cur, end, pre, t, K, yes, path in found:
        for n in (72, 24):
            at, df = end - n * HOUR, books.get((cur, end - n * HOUR))
            b, a, vol = q.get((t, n), (np.nan,) * 3)
            if df is None or not len(df) or not (b > 0 and a > b and a < 1):
                continue
            S, T, got = float(h[cur][at]), n / 24 / 365, []
            for e in sorted(df.exp.unique(), key=lambda e: abs((pd.Timestamp(e) - end).total_seconds()))[:3]:
                te = (pd.Timestamp(e) - at).total_seconds() / 86400 / 365
                z = Q.smile(df, S, K, e, at) if 0.4 < te / T < 2.5 else None
                if z:
                    got.append((te, *z))
            if got:
                w = np.array([1 / (abs(math.log(g[0] / T)) + 0.05) for g in got])
                v, sl = (float(w @ [g[i] for g in got] / w.sum()) for i in (1, 2))
                rows.append({"cur": cur, "end": end, "t": t, "K": K, "yes": yes, "hours": n, "S": S, "iv": v, "bid": b, "ask": a, "options_say": above(S, K, T, v, sl),
                             **{f"S{i}": float(h[cur][at + i * DAY]) for i in range(0, n // 24)}, "S_end": float(h[cur][end])})
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).round(6).to_csv(OUT / "weekly_pairs.csv.gz", index=False)
    weekly_bets(pd.DataFrame(rows))


def weekly_bets(x):
    fee, out = lambda p: 0.07 * p * (1 - p), []  # noqa: E731
    for nm, n, side in (("E1 sell, three days before", 72, 1), ("E2 sell, one day before", 24, 1), ("E3 buy, three days before", 72, -1), ("E4 buy, one day before", 24, -1)):
        y = x[x.hours == n]
        y = y[y.bid - fee(y.bid) >= y.options_say + 0.03] if side > 0 else y[y.ask + fee(y.ask) <= y.options_say - 0.03]
        if len(y) < 5:
            out.append({"rule": nm, "bets": len(y)})
            continue
        plain = np.where(side > 0, y.bid - fee(y.bid) - y.yes, y.yes - y.ask - fee(y.ask))
        hedged = []
        for r in y.itertuples():
            g = d = 0.0
            path = [getattr(r, f"S{i}") for i in range(n // 24)] + [r.S_end]
            for i in range(len(path) - 1):
                T = (n / 24 - i) / 365
                new = side * (above(path[i] * 1.005, r.K, T, r.iv, 0.0) - above(path[i] * 0.995, r.K, T, r.iv, 0.0)) / (path[i] * 0.01)
                g += new * (path[i + 1] - path[i]) - abs(new - d) * path[i] * KFUT
                d = new
            hedged.append(g - abs(d) * path[-1] * KFUT)
        risk = np.where(side > 0, 1 - y.bid, y.ask)
        row = {"rule": nm, "bets": len(y), "weeks": y.end.nunique(), "average_gap": float((y.bid - y.options_say).mean() if side > 0 else (y.options_say - y.ask).mean())}
        for k, pnl in (("", plain), ("hedged_", plain + np.array(hedged))):
            m = y.assign(pnl=pnl, risk=risk).groupby("end")[["pnl", "risk"]].sum()
            z = m.pnl / m.risk
            t = float(z.mean() / z.std() * math.sqrt(len(z)))
            row |= {f"{k}result": float(pnl.sum() / risk.sum()), f"{k}worst_week": float(z.min()), f"{k}t": t, f"{k}lucky": Q.student_tail(t, len(z) - 1) * TRIALS}
        out.append(row)
    save("weekly", out)


# ------------------------------------------------------------------ the signals

def fed_rate(q, m):
    """Expected rate after each meeting: the contracts say how likely the top of the range ends above each level. Returns a table, one column a meeting."""
    out = {}
    for ev, g in m[m.strike_type.isin(["greater", "greater_or_equal"]) & m.floor_strike.notna()].groupby("event_ticker"):
        g = g[g.index.isin(q.columns)].sort_values("floor_strike")
        k = g.floor_strike.to_numpy(float)
        if len(k) < 2:
            continue
        p = q[list(g.index)].to_numpy()
        seen = np.isfinite(p)
        # a contract with no quote yet takes the value its neighbours allow: 1 below the first quoted level, 0 above the last
        full = np.array([np.interp(k, k[s], r[s], left=1.0, right=0.0) if s.sum() >= 2 else np.full(len(k), np.nan) for r, s in zip(p, seen)])
        full = np.minimum.accumulate(full, axis=1)
        out[ev] = pd.Series(k[0] + full[:, 1:] @ np.diff(k), q.index)
    return pd.DataFrame(out)


def near(tab, ends, gap):
    """For each moment, the column that ends next but is at least `gap` away."""
    o = [e for e in sorted(tab.columns, key=lambda e: ends[e])]
    pick = pd.Series(index=tab.index, dtype=object)
    for t in tab.index:
        pick[t] = next((e for e in o if ends[e] - t >= gap and np.isfinite(tab.at[t, e])), None)
    return pick


def change(tab, pick, k):
    """Change over k days of the contract picked today."""
    old = tab.shift(k)
    return pd.Series([tab.at[t, e] - old.at[t, e] if e is not None else np.nan for t, e in pick.items()], tab.index)


def sign(x, least):
    return pd.Series(np.where(x.abs() >= least - 1e-9, np.sign(x), 0.0), x.index).where(x.notna())


def dearness(at):
    """Average of Kalshi less options on the upside contracts, less the same on the downside, at each midnight."""
    d = pd.read_csv(R.ROOT / "results" / "round21" / "touch_pairs.csv.gz")
    d["at"] = pd.to_datetime(d["at"], utc=True)
    d = d[d.options_say.between(0.05, 0.40)]
    d["gap"] = (d.bid + d.ask) / 2 - d.options_say
    g = d.groupby(["at", "up"]).gap.mean().unstack()
    return (g[True] - g[False]).reindex(at)


def signals(at):
    S = {}
    m, q = info("fed"), quotes("fed", at)
    e = fed_rate(q, m)
    ends = m.groupby("event_ticker").close_time.max()
    pk = near(e, ends, DAY)
    for k, lim in ((1, 0.01), (5, 0.03), (20, 0.05)):
        S[f"F{k}"] = -sign(change(e, pk, k), lim)
    m, q = info("rec"), quotes("rec", at)
    pk = near(q, m.close_time, 60 * DAY)
    for k, lim in ((1, 0.02), (5, 0.03), (20, 0.05)):
        S[f"R{k}"] = -sign(change(q, pk, k), lim)
    q = quotes("law", at)
    for k in (5, 20):
        S[f"W{k}"] = sign((q - q.shift(k)).mean(axis=1), 0.01)
    if (INP / "r23_trump.csv").exists():
        p = pd.read_csv(INP / "r23_trump.csv")
        p = pd.Series(p.p.to_numpy(), pd.to_datetime(p.t, unit="s", utc=True)).sort_index().reindex(at, method="ffill", tolerance=pd.Timedelta(hours=26))
        p[p.index > pd.Timestamp("2024-11-05", tz=NY)] = np.nan
        for k in (5, 20):
            S[f"T{k}"] = sign(p - p.shift(k), 0.01)
    g = dearness(at)
    lv = np.sign(g.rolling(60, min_periods=30).median().shift(1) - g)
    S["D"], S["D turned round"], S["B"] = lv, -lv, sign(g.diff(), 0.01)
    v = pd.DataFrame({k: S[k] for k in ("F5", "R5", "W5", "T5", "D") if k in S})
    S["V"] = np.sign(v.sum(axis=1)).where(v.notna().any(axis=1))
    return S


def part_signals():
    _, px, pos, scale, fund = prices()
    S = signals(px.index)
    trend = run(pos / 2, px, fund)
    rows, series = [line("the trend alone", trend[trend.index >= pd.Timestamp("2022-01-01", tz=NY)])], {"the trend alone": trend}
    for k, s in S.items():
        on = s.notna()
        a, b = s.index[on][0], s.index[on][-1]
        s = s[a:b].fillna(0.0)
        P, sc = pos[a:b], scale[a:b]
        off = P.mul(s, axis=0) < 0
        for how, w in (("alone", sc.mul(s, axis=0) / 2), ("half", (P / 2).where(~off, P / 4)), ("flat", (P / 2).where(~off, 0.0))):
            r = run(w, px[a:b], fund[a:b])
            rows.append(line(f"{k}, {how}", r, {"long": float((s > 0).mean()), "short": float((s < 0).mean()), "changes": int((s.diff().abs() > 0).sum())}, trend))
            series[f"{k}, {how}"] = r
    save("signals", rows, series)


# ------------------------------------------------------------------ Kalshi contracts joined to the coins

FEE = lambda p: 0.07 * p * (1 - p)  # noqa: E731


def contract_days():
    """Every settled month and year contract: its quotes at each midnight, what options said, and how it ended."""
    q = pd.read_csv(INP / "touch_quotes.csv.gz")
    q["at"] = pd.to_datetime(q.ts, unit="s", utc=True)
    q["close"] = pd.to_datetime(q.close, utc=True, format="ISO8601")
    p = pd.read_csv(R.ROOT / "results" / "round21" / "touch_pairs.csv.gz")
    p["at"] = pd.to_datetime(p["at"], utc=True)
    p["end"] = pd.to_datetime(p["end"], utc=True, format="ISO8601")
    p["month"] = p.ev.str.contains("MON|MAXM")
    m = q.groupby("t").agg(close=("close", "max"), yes=("yes", "first"))
    return {(a, b): (c, d) for a, b, c, d in zip(q.t, q["at"], q.bid, q.ask) if d > c}, p.set_index("at").sort_index(), m


def book(px, pos, fund, rule, years=(2024, 2025, 2026), edge=0.03, trend=1.0, each=0.04, most=0.40, worse=0.0, late=False, only=None, costs=1.0):
    """One $1,500 account a year: the trend in fund shares and Kalshi's small futures, with Kalshi's price contracts beside it. Returns daily returns and every trade."""
    q, pairs, m = contract_days()
    if only is not None:
        pairs = pairs.query(only)
    if late:  # yesterday's comparison, today's prices
        y = pairs.reset_index().sort_values(["t", "at"])
        old = y.groupby("t")[["bid", "options_say"]].shift(1)
        pairs = y.assign(signal=old.bid - old.options_say).set_index("at").sort_index()
    rets, trades = [], []
    for y in years:
        at = px.index[(px.index >= pd.Timestamp(f"{y}-01-01", tz=NY)) & (px.index <= pd.Timestamp(f"{y + 1}-01-01", tz=NY))]
        eq, hold, have, tried, last = START, dict.fromkeys(px, 0.0), {}, set(), None
        for t in at:
            before = eq
            if last is not None:
                for c in px:
                    a, b = float(px[c][last]), float(px[c][t])
                    eq += hold[c] * (b - a) - max(hold[c], 0) * a * FEE_FUND - min(hold[c], 0) * a * float(fund[c][last])
                for k in list(have):
                    x = have[k]
                    if m.close[k] <= t:
                        v, done = float(m.yes[k]), True
                    else:
                        r = q.get((k, t))
                        v, done = x["mark"] if r is None else r[1 if x["side"] < 0 else 0], False
                    eq += x["side"] * x["n"] * (v - x["mark"])
                    x["mark"] = v
                    if done:
                        x["trade"] |= {"ended": t, "yes": bool(m.yes[k]), "won": x["side"] * x["n"] * (v - x["trade"]["price"]) - x["trade"]["fee"]}
                        del have[k]
            now = pairs.loc[[t]] if t in pairs.index else pairs.iloc[:0]

            def deal(r, n, side):
                nonlocal eq
                price, n = float(r.bid - worse if side < 0 else r.ask + worse), math.floor(n + 1e-9)
                if n < 1:
                    return
                f = n * FEE(price)
                mark = float(r.ask if side < 0 else r.bid)
                eq += side * n * (mark - price) - f
                z = {"year": y, "at": t, "t": r.t, "side": "sell" if side < 0 else "buy", "n": n, "price": price, "options_say": r.options_say, "fee": f, "risk": n * ((1 - price) if side < 0 else price)}
                trades.append(z)
                have[r.t] = {"n": n, "side": side, "mark": mark, "K": r.K, "S0": r.S, "iv": r.iv, "end": r.end, "cur": r.cur, "risk": z["risk"], "trade": z}

            if rule in ("C1", "C2", "C3", "C4"):
                mo = now[now.ev.str.contains("MON|MAXM")]
                for c in px:
                    w = float(pos[c][t]) * trend
                    for ev, g in mo[mo.cur == c].groupby("ev"):
                        up = bool(g.up.iloc[0])
                        if ev in tried or abs(w) < 0.1 or up != ((w > 0) == (rule in ("C1", "C2"))):
                            continue
                        tried.add(ev)
                        coins = abs(w) * eq / 2 / g.S.iloc[0]
                        lo, hi, mid = (0.08, 0.40, 0.20) if rule in ("C1", "C2") else (0.03, 0.20, 0.10)
                        g = g[g.options_say.between(lo, hi)]
                        g = g[g.bid - g.bid.map(FEE) >= g.options_say + 0.03] if rule == "C2" else g[g.ask <= g.options_say] if rule == "C4" else g
                        if not len(g):
                            continue
                        r = g.iloc[(g.options_say - mid).abs().argmin()]
                        move = coins * abs(r.K - r.S)
                        deal(r, min(move, 0.10 * eq / (1 - r.bid)) if rule in ("C1", "C2") else min(move / 2, 0.02 * eq / r.ask), -1 if rule in ("C1", "C2") else 1)
            elif rule == "sell":
                g = now[now.bid - worse - now.bid.map(FEE) >= now.options_say + edge] if not late else now[now.signal - now.bid.map(FEE) >= edge]
                for r in g.sort_values("options_say").itertuples():
                    if r.t not in tried and sum(x["risk"] for x in have.values()) + each * eq <= most * eq:
                        tried.add(r.t)
                        deal(r, each * eq / (1 - r.bid), -1)
            for c in px:
                p = float(px[c][t])
                lean = 0.0
                if rule == "sell":
                    iv = now[now.cur == c].iv.median() if (now.cur == c).any() else None
                    for x in have.values():
                        if x["cur"] == c:
                            x["iv"] = iv or x["iv"]
                            lean += x["n"] * Q.touch_delta(p, x["K"], max((x["end"] - t).total_seconds() / 86400 / 365, 1 / 365), x["iv"]) if (p < x["K"]) == (x["S0"] < x["K"]) else 0.0
                new = float(pos[c][t]) * trend * eq / 2 / p + lean
                eq -= abs(max(new, 0) - max(hold[c], 0)) * p * FUND * costs + abs(min(new, 0) - min(hold[c], 0)) * p * KFUT * costs
                hold[c] = new
            if last is None:
                first = eq / before  # the first day's buying costs go with the first day's result
            else:
                rets.append((last, eq / before * first - 1))
                first = 1.0
            last = t
    r = pd.Series(dict(rets)).sort_index()
    return r, pd.DataFrame(trades)


def _job(a):
    px, pos, fund, kw = a
    kw = dict(kw)
    return book(px, pos, fund, "sell", **kw)


def part_covers():
    _, px, pos, _, fund = prices()
    rows, series, T = [], {}, []
    runs = {"the trend alone": ("none", {}), "C1 paid cover": ("C1", {}), "C2 paid cover, only where dear": ("C2", {}), "C3 crash cover": ("C3", {}), "C4 crash cover, only where cheap": ("C4", {}),
            "C5 one book, 3 cents": ("sell", {}), "C6 one book, 5 cents": ("sell", {"edge": 0.05}), "C7 the 5 cent book without the trend": ("sell", {"edge": 0.05, "trend": 0.0})}
    base = None
    for nm, (rule, kw) in runs.items():
        r, tr = book(px, pos, fund, rule, **kw)
        r = r[r.index >= pd.Timestamp("2024-03-18", tz=NY)]
        base = r if base is None else base
        extra = {"trades": len(tr), "end_dates": tr.ended.nunique() if len(tr) else 0, "contracts_won": float((tr.won > 0).mean()) if len(tr) else None, "from_contracts_usd": float(tr.won.sum()) if len(tr) else 0.0}
        rows.append(line(nm, r, extra, base))
        series[nm] = r
        T.append(tr.assign(rule=nm))
    save("covers", rows, series)
    pd.concat(T).to_csv(OUT / "cover_trades.csv", index=False)


def part_break():
    """The book of sold contracts beside the trend, pushed around. Every line is a try."""
    _, px, pos, _, fund = prices()
    runs = {"C6 as written": {}, "a day late": dict(late=True), "sold 1 cent lower": dict(worse=0.01), "sold 2 cents lower": dict(worse=0.02), "trading costs doubled": dict(costs=2.0), "4 cents dearer": dict(edge=0.04),
            "6 cents dearer": dict(edge=0.06), "8 cents dearer": dict(edge=0.08), "2% at risk each": dict(each=0.02), "8% at risk each": dict(each=0.08), "60% at risk in all": dict(most=0.6), "20% at risk in all": dict(most=0.2),
            "Bitcoin contracts only": dict(only="cur == 'BTC'"), "Ether contracts only": dict(only="cur == 'ETH'"), "month contracts only": dict(only="month"), "year contracts only": dict(only="not month"),
            "upside contracts only": dict(only="up"), "downside contracts only": dict(only="not up")}
    jobs = [(f"{nm}{'' if w else ', without the trend'}", {"edge": 0.05, **kw, "trend": w}) for nm, kw in runs.items() for w in (1.0, 0.0)]
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor() as ex:
        got = list(ex.map(_job, [(px, pos, fund, kw) for _, kw in jobs]))
    since = pd.Timestamp("2024-03-18", tz=NY)
    base = book(px, pos, fund, "none")[0]
    base = base[base.index >= since]
    rows = []
    for (nm, _), (r, tr) in zip(jobs, got):
        by = tr.groupby("ended").won.sum() if len(tr) else pd.Series(dtype=float)
        rows.append(line(nm, r[r.index >= since], {"trades": len(tr), "end_dates": len(by), "contracts_won": float((tr.won > 0).mean()) if len(tr) else None, "from_contracts_usd": float(tr.won.sum()) if len(tr) else 0.0,
                                                   "best_end_date_usd": float(by.max()) if len(by) else 0.0}, base))
    save("break", rows)


# ------------------------------------------------------------------ who moves first

def part_lead():
    h, *_ = prices()
    b = np.log(h["BTC"])
    X = {}
    m, q = info("fed"), quotes("fed")
    e, ends = fed_rate(q, m), m.groupby("event_ticker").close_time.max()
    pick = near(e[::24], ends, DAY).reindex(e.index, method="ffill")
    X["Fed rate Kalshi expects"] = -pd.Series([e.at[t, k] if k else np.nan for t, k in pick.items()], e.index).diff().where(pick == pick.shift())
    m, q = info("rec"), quotes("rec")
    pick = near(q[::24], m.close_time, 60 * DAY).reindex(q.index, method="ffill")
    X["US recession, Kalshi"] = -pd.Series([q.at[t, k] if k else np.nan for t, k in pick.items()], q.index).diff().where(pick == pick.shift())
    m, q = info("pres"), quotes("pres")
    k = [t for t in q if t.endswith("DJT")]
    X["Trump wins, Kalshi, October 2024 on"] = q[k[0]][:pd.Timestamp("2024-11-05 18:00", tz=NY)].diff()
    if (INP / "r23_touch.csv.gz").exists():
        m, q = info("touch"), quotes("touch")
        S = h["BTC"].reindex(q.index)
        parts = []
        for t in q:
            K, end = float(m.floor_strike.get(t) if np.isfinite(m.floor_strike.get(t, np.nan)) else m.cap_strike[t]), m.close_time.groupby(m.event_ticker).transform("max")[t]
            z = q[t].dropna()
            z = z[(z > 0.05) & (z < 0.6)]
            if len(z) < 48:
                continue
            s = S[z.index]
            d = pd.Series([Q.touch_delta(float(p), K, max((end - a).total_seconds() / 86400 / 365, 1 / 365), 0.5) for a, p in s.items()], z.index)
            parts.append((z.diff() - d.shift() * s.diff()).where(z.index.to_series().diff() == HOUR).rename(t))
        X["Kalshi's Bitcoin price contracts, beyond Bitcoin's own move"] = pd.concat(parts, axis=1).mean(axis=1)
    rows = []
    for nm, x in X.items():
        x = x.dropna()
        nxt, past = b.shift(-1) - b, b - b.shift(1)
        row = {"what": nm, "hours": len(x), "hours_it_moved": int((x.abs() > 1e-9).sum())}
        for lab, a, c in (("says something about Bitcoin's next hour", x, nxt), ("moves with Bitcoin in the same hour", x, past)):
            d = pd.concat([a.rename("x"), c.rename("y")], axis=1).dropna()
            d = d[(d.y.abs() < 0.2)]
            z = (d.x - d.x.mean()) / d.x.std()
            row |= {f"bp: {lab}": float((z * d.y).mean() * 1e4), f"t: {lab}": Z.hac((z * (d.y - d.y.mean())).to_numpy(), np.ones((len(d), 1)))[1]}
        d = pd.concat([x.rename("x"), (b - b.shift(1)).shift(1).rename("y")], axis=1).dropna()
        z = (d.x - d.x.mean()) / d.x.std()
        row["t: follows Bitcoin's last hour"] = Z.hac((z * (d.y - d.y.mean())).to_numpy(), np.ones((len(d), 1)))[1]
        big = pd.concat([x.rename("x"), nxt.rename("y")], axis=1).dropna()
        lim = big.x.abs().quantile(0.99)
        big = big[big.x.abs() >= max(lim, 1e-9)]
        row |= {"biggest_moves": len(big), "after_them_bp": float((np.sign(big.x) * big.y).mean() * 1e4)}
        rows.append(row)
    save("lead", rows)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--part", required=True)
    globals()[f"part_{p.parse_args().part}"]()


if __name__ == "__main__":
    main()
