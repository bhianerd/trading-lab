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
START, TRIALS, NY = 1500.0, 13780, "America/New_York"  # tries in all rounds, this one included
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
    at = pd.date_range("2021-06-01", ix[-1].tz_convert(NY).normalize(), freq="D", tz=NY).tz_convert("UTC")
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
    for fid in (60, 720, 1440):
        r = get_json("https://clob.polymarket.com/prices-history?" + urllib.parse.urlencode({"market": tok, "interval": "max", "fidelity": fid})) or {}
        print(m["question"], fid, len(r.get("history") or []), (r.get("history") or [None])[0], flush=True)
        if len(r.get("history") or []) > 200:
            rows = r["history"]
            break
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


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--part", required=True)
    globals()[f"part_{p.parse_args().part}"]()


if __name__ == "__main__":
    main()
