"""Round 12: does the option-premium sleeve survive real option trades, and is the Coinbase premium signal more than luck?

    python -m tradelab.round12 --part realopt|premium|smoke

realopt: round 11 priced Bitcoin options with a formula. Here every weekly sale uses the prices people actually traded at on
Deribit that Monday (12:00 to 24:00 UTC), from Deribit's public trade history. Rules unchanged: each Monday sell the
at-the-money straddle that expires closest to 28 days out, on a quarter of the account, hedge its direction once a day, hold
to expiry; with and without bought wings about 30% away. Sold 3% under and bought 5% over the average traded price, for the
spread. A US account would do this with options on the Bitcoin ETF, which only exist since Nov 2024, so this is a stand-in.
premium: round 11's Coinbase premium rule over every mix of windows, on Bitcoin, Ether and Solana, and a day late. A real effect
should show up across the board, not in one setting.
Nothing here places orders.
"""
from __future__ import annotations

import argparse
import itertools
import math
import urllib.parse

import numpy as np
import pandas as pd

from . import round10 as R
from . import round11 as E
from .data import binance as B
from .data import coinbase as CB
from .data.http import MIN_GAP, _cache_path, get_json

OUT = R.ROOT / "results" / "round12"
HIST = "https://history.deribit.com/api/v2/public/get_last_trades_by_currency_and_time"
MIN_GAP["history.deribit.com"] = 0.12


def save(name, rows, series=None):
    keep, R.OUT = R.OUT, OUT
    try:
        return R.save(name, rows, series)
    finally:
        R.OUT = keep


def option_trades(cur: str, a: pd.Timestamp, b: pd.Timestamp) -> pd.DataFrame:
    rows, lo, hi = [], int(a.timestamp() * 1000), int(b.timestamp() * 1000)
    for _ in range(60):
        q = {"currency": cur, "kind": "option", "start_timestamp": lo, "end_timestamp": hi, "count": 1000, "sorting": "asc"}
        res = (get_json(f"{HIST}?{urllib.parse.urlencode(q)}") or {}).get("result", {})
        t = res.get("trades", [])
        rows += t
        if not res.get("has_more") or not t:
            break
        nxt = int(t[-1]["timestamp"])
        lo = nxt if nxt > lo else nxt + 1
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows).drop_duplicates("trade_id")
    p = df["instrument_name"].str.split("-", expand=True)
    ok = p[3].isin(["C", "P"]) & p[2].str.isdigit()
    df, p = df[ok], p[ok]
    return pd.DataFrame({"exp": pd.to_datetime(p[1], format="%d%b%y", utc=True) + pd.Timedelta(hours=8), "K": p[2].astype(float), "call": p[3] == "C",
                         "usd": df["price"].astype(float) * df["index_price"].astype(float), "S": df["index_price"].astype(float),
                         "iv": df["iv"].astype(float), "amt": df["amount"].astype(float)})


def pick(df: pd.DataFrame, day: pd.Timestamp):
    """The straddle nearest 28 days and nearest the price, plus the nearest traded wings about 30% away."""
    if df.empty:
        return None
    S0 = float((df.S * df.amt).sum() / df.amt.sum())
    g = df.groupby(["exp", "K", "call"]).apply(lambda x: pd.Series({"usd": (x.usd * x.amt).sum() / x.amt.sum(), "iv": (x.iv * x.amt).sum() / x.amt.sum(),
                                                                   "S": (x.S * x.amt).sum() / x.amt.sum()}), include_groups=False)
    best = None
    for exp in sorted(set(g.index.get_level_values(0)), key=lambda e: abs((e - day).total_seconds() / 86400 - 28)):
        dte = (exp - day).total_seconds() / 86400
        if not 18 <= dte <= 45:
            continue
        x = g.loc[exp]
        both = [k for k in set(x.index.get_level_values(0)) if (k, True) in x.index and (k, False) in x.index]
        both = [k for k in both if abs(k / S0 - 1) < 0.05]
        if not both:
            continue
        k = min(both, key=lambda z: abs(z - S0))
        up = [z for z, c in x.index if c and 1.22 <= z / S0 <= 1.42]
        dn = [z for z, c in x.index if not c and 0.60 <= z / S0 <= 0.78]
        best = {"exp": exp, "K": k, "S0": S0, "call": x.loc[(k, True)], "put": x.loc[(k, False)]}
        if up and dn:
            a, b = min(up, key=lambda z: abs(z / S0 - 1.3)), min(dn, key=lambda z: abs(z / S0 - 0.7))
            best.update(up=(a, x.loc[(a, True)]), dn=(b, x.loc[(b, False)]))
        break
    return best


def run_real(picks: dict, hourly: pd.Series, cash: pd.Series, wings: bool, size=0.25, hedge_bps=8.0):
    """Daily account returns (days end at 00:00 UTC). Between sale and expiry, options are marked at the volatility they traded at."""
    daily = hourly[hourly.index.hour == 0]
    out = pd.Series(0.0, index=daily.index)
    hedge = pd.Series(0.0, index=daily.index)  # units of Bitcoin held against the options at each midnight
    n = 0
    for day, b in picks.items():
        if b is None or (wings and "up" not in b):
            continue
        legs = [(b["K"], True, -1, b["call"]), (b["K"], False, -1, b["put"])]
        if wings:
            legs += [(b["up"][0], True, 1, b["up"][1]), (b["dn"][0], False, 1, b["dn"][1])]
        u = size / b["S0"]
        t0 = day + pd.Timedelta(days=1)  # the midnight after the sale
        days = daily.index[(daily.index >= t0) & (daily.index < b["exp"])]
        if not len(days) or b["exp"] not in hourly.index:
            continue
        n += 1
        prev = sum(-sg * float(x.usd) * (0.97 if sg < 0 else 1.05) for _, _, sg, x in legs)  # cash taken in
        cash_in, last = prev, None
        val_prev = -cash_in  # the position starts at what it sold for, net of the spread
        for t in days:
            T, S0 = (b["exp"] - t).total_seconds() / 86400 / 365, float(daily[t])
            v = dl = 0.0
            for K, call, sg, x in legs:
                q, de = E.bs(S0, K, T, max(float(x.iv) / 100, 0.05), call)
                v, dl = v + sg * q, dl + sg * de
            out[t] += u * (v - val_prev)
            hedge[t] += -u * dl
            val_prev, last = v, t
        SX = float(hourly[b["exp"]])
        pay = sum(sg * max((SX - K) if call else (K - SX), 0.0) for K, call, sg, _ in legs)
        nx = last + pd.Timedelta(days=1)
        if nx in out.index:
            out[nx] += u * (pay - val_prev)
            # the hedge for this position is closed at expiry, 08:00, not at midnight
            out[nx] += -hedge_share(u, legs, b, daily, last) * (float(daily[nx]) - SX)
    pnl = out + hedge.shift(1).fillna(0.0) * daily.diff().fillna(0.0) - hedge.diff().abs().fillna(0.0) * daily * hedge_bps / 1e4
    pnl.index = pnl.index - pd.Timedelta(days=1)  # label by the day that just ended
    return pnl + cash.reindex(pnl.index).fillna(0.045 / 365), n


def hedge_share(u, legs, b, daily, last):
    T, S0 = (b["exp"] - last).total_seconds() / 86400 / 365, float(daily[last])
    return -u * sum(sg * E.bs(S0, K, T, max(float(x.iv) / 100, 0.05), call)[1] for K, call, sg, x in legs)


# ---- the same test from hourly trade candles, which Deribit keeps for every expired option

CHART = "https://www.deribit.com/api/v2/public/get_tradingview_chart_data"
MIN_GAP["www.deribit.com"] = 0.08


def option_hours(name: str, a: pd.Timestamp, b: pd.Timestamp) -> pd.DataFrame | None:
    """Hours in [a, b) in which this option traded: last price (in coin) and amount. None if it was never listed."""
    q = urllib.parse.urlencode({"instrument_name": name, "start_timestamp": int(a.timestamp() * 1000), "end_timestamp": int(b.timestamp() * 1000) - 1, "resolution": 60})
    none = _cache_path(f"{CHART}?{q}", ".none")  # remembers options that never existed
    if none.exists():
        return None
    try:
        r = get_json(f"{CHART}?{q}")["result"]
    except RuntimeError as e:
        if "400" in str(e) or "404" in str(e):
            none.write_bytes(b"")
            return None
        raise
    if r.get("status") != "ok" or not r.get("ticks"):
        return pd.DataFrame(columns=["px", "amt"])
    x = pd.DataFrame({"px": r["close"], "amt": r["volume"]}, index=pd.to_datetime(r["ticks"], unit="ms", utc=True))
    return x[x.amt > 0]


def implied(px: float, S0: float, K: float, T: float, call: bool) -> float:
    lo, hi = 0.02, 5.0
    if not E.bs(S0, K, T, lo, call)[0] < px < E.bs(S0, K, T, hi, call)[0]:
        return np.nan
    for _ in range(45):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if E.bs(S0, K, T, mid, call)[0] < px else (lo, mid)
    return (lo + hi) / 2


def traded_vol(cur, exp, K, call, day, h):
    """Average volatility this option traded at on `day` (UTC), weighted by amount; NaN if it did not trade."""
    nm = f"{cur}-{exp.day}{exp:%b%y}-{int(K)}-{'C' if call else 'P'}".upper()
    x = option_hours(nm, day, day + pd.Timedelta(days=1))
    if x is None:
        return None
    iv, w = [], []
    for t, r in x.iterrows():
        t1 = t + pd.Timedelta(hours=1)  # the candle's last price is from near the end of its hour
        if t1 in h.index:
            v = implied(float(r.px) * float(h[t1]), float(h[t1]), K, (exp - t1).total_seconds() / 86400 / 365, call)
            if v == v:
                iv.append(v), w.append(float(r.amt))
    return float(np.average(iv, weights=w)) if iv else np.nan


def strikes(cur, S0, lo, hi):
    step = (250 if S0 < 8000 else 500 if S0 < 20000 else 1000) if cur == "BTC" else (10 if S0 < 400 else 20 if S0 < 1000 else 50)
    return [k * step for k in range(math.ceil(lo * S0 / step), math.floor(hi * S0 / step) + 1)]


def chart_pick(cur, day, h, tenor=(25, 32, 18, 39)):
    """What could be sold on `day` (a Monday): the traded straddle nearest the price about 4 weeks out, and the traded wings near 30%."""
    t1 = day + pd.Timedelta(days=1)
    if t1 not in h.index:
        return None
    S0 = float(h[t1])
    for dte in tenor:
        exp = day + pd.Timedelta(days=dte, hours=8)
        T = (exp - t1).total_seconds() / 86400 / 365
        got = lambda K, call: traded_vol(cur, exp, K, call, day, h)  # noqa: E731
        atm, miss = None, 0
        for K in sorted(strikes(cur, S0, 0.95, 1.05), key=lambda k: abs(k / S0 - 1)):
            c = got(K, True)
            if c is None:
                miss += 1
                if miss >= 5 and atm is None:
                    break
                continue
            p = got(K, False) if c == c else np.nan
            if p is not None and c == c and p == p:
                atm = (K, c, p)
                break
        if atm is None:
            continue
        leg = lambda K, call, v: pd.Series({"usd": E.bs(S0, K, T, v, call)[0], "iv": v * 100})  # noqa: E731
        b = {"exp": exp, "K": atm[0], "S0": S0, "call": leg(atm[0], True, atm[1]), "put": leg(atm[0], False, atm[2])}
        big = 10 if S0 * (1 if cur == "BTC" else 20) > 60000 else 4
        for side, call, lo, hi, mid in (("up", True, 1.22, 1.42, 1.3), ("dn", False, 0.60, 0.78, 0.7)):
            ks = strikes(cur, S0, lo, hi)
            rnd = [k for k in ks if k % (big * (1000 if cur == "BTC" else 50) // 2) == 0] or ks  # far strikes are only listed at round numbers
            for K in sorted(rnd, key=lambda k: abs(k / S0 - mid))[:8]:
                v = got(K, call)
                if v is not None and v == v:
                    b[side] = (K, leg(K, call, v))
                    break
        if not ("up" in b and "dn" in b):
            b.pop("up", None), b.pop("dn", None)
        return b
    return None


def chart_picks(cur, start, stop, h, weekday="W-MON", tenor=(25, 32, 18, 39)):
    from concurrent.futures import ThreadPoolExecutor
    days = list(pd.date_range(pd.Timestamp(start, tz="UTC"), pd.Timestamp(stop, tz="UTC"), freq=weekday))
    with ThreadPoolExecutor(12) as ex:
        return dict(zip(days, ex.map(lambda d: chart_pick(cur, d, h, tenor), days)))


# ---- which options to sell: fixed list of structures, every one reported

SHAPES = {  # (moneyness, is a call, side); all delta-hedged daily, a quarter of the account per Monday
    "put 30% below": [(0.70, False, -1)],
    "put 15% below": [(0.85, False, -1)],
    "call 15% above": [(1.15, True, -1)],
    "call 30% above": [(1.30, True, -1)],
    "strangle 15% away": [(0.85, False, -1), (1.15, True, -1)],
    "strangle 30% away": [(0.70, False, -1), (1.30, True, -1)],
    "put spread, sell 15% below, buy 30% below": [(0.85, False, -1), (0.70, False, 1)],
    "strangle 15% away with wings 30% away": [(0.85, False, -1), (1.15, True, -1), (0.70, False, 1), (1.30, True, 1)],
    "straddle": [(1.0, True, -1), (1.0, False, -1)],
}


def near_strike(cur, S0, m, call, exp, day, h, tol=0.06):
    """The traded option closest to moneyness m: (strike, volatility), or None."""
    ks = strikes(cur, S0, m - tol, m + tol)
    big = {"BTC": 5000 if S0 > 30000 else 1000, "ETH": 100 if S0 > 1000 else 20}[cur]
    rnd = [k for k in ks if k % big == 0] or ks
    for K in sorted(rnd, key=lambda k: abs(k / S0 - m))[:6]:
        v = traded_vol(cur, exp, K, call, day, h)
        if v is not None and v == v:
            return K, v
    return None


def run_legs(pos: dict, h: pd.Series, cash: pd.Series, size=0.25, hedge_bps=8.0, hedged=True, cut=0.03, hour=0, late=0):
    """pos: day -> (expiry, spot, [(strike, is call, side, volatility)]). Sold 3% under the traded price at the money and 5% under
    away from it; bought 5% over. Same bookkeeping as run_real. cut: how far under the traded price an at-the-money option is sold;
    hour: when the hedge is redone (UTC); late: days between seeing the price and selling (the volatility seen, the later spot)."""
    daily = h[h.index.hour == hour]
    out, hedge, n = pd.Series(0.0, index=daily.index), pd.Series(0.0, index=daily.index), 0
    for day, (exp, S0, legs) in pos.items():
        t0, u = day + pd.Timedelta(days=1 + late, hours=hour), size / S0
        days = daily.index[(daily.index >= t0) & (daily.index < exp)]
        if not len(days) or (exp <= h.index[-1] and exp not in h.index):
            continue
        n += 1
        cost = 0.0
        for K, call, sg, v in legs:
            q = E.bs(S0 if not (late or hour) else float(daily[days[0]]), K, (exp - t0).total_seconds() / 86400 / 365, v, call)[0]
            cost += sg * q * (1.02 + cut if sg > 0 else 1 - cut if abs(K / S0 - 1) < 0.05 else 0.98 - cut)
        prev, last, dl = cost, None, 0.0
        for t in days:
            T, px = (exp - t).total_seconds() / 86400 / 365, float(daily[t])
            val = dl = 0.0
            for K, call, sg, v in legs:
                q, de = E.bs(px, K, T, v, call)
                val, dl = val + sg * q, dl + sg * de
            out[t] += u * (val - prev)
            if hedged:
                hedge[t] -= u * dl
            prev, last = val, t
        if exp > h.index[-1]:
            continue  # still open at the end: marked at the volatility it was sold at
        SX, nx = float(h[exp]), last + pd.Timedelta(days=1)
        if nx in out.index:
            out[nx] += u * (sum(sg * max((SX - K) if call else (K - SX), 0.0) for K, call, sg, _ in legs) - prev)
            if hedged:
                out[nx] += u * dl * (float(daily[nx]) - SX)  # the hedge is closed at expiry, 08:00, not at midnight
    pnl = out + hedge.shift(1).fillna(0.0) * daily.diff().fillna(0.0) - hedge.diff().abs().fillna(0.0) * daily * hedge_bps / 1e4
    pnl.index = pnl.index - pd.Timedelta(days=1)
    return pnl + cash.reindex(pnl.index).fillna(0.045 / 365), n


def part_shapes(start="2018-07-02", stop="2026-11-20"):
    from concurrent.futures import ThreadPoolExecutor
    cash = E.setup()
    rows, series, info = [], {}, []
    for cur in ("BTC", "ETH"):
        h = B.klines(f"{cur}USDT", "1h", "2018-05", B.today_month())["open"]
        h = h.reindex(pd.date_range(h.index[0], h.index[-1], freq="h")).ffill()
        atm = {d: b for d, b in chart_picks(cur, start, stop, h).items() if b}
        jobs = [(d, m, c) for d in atm for m, c in ((0.70, False), (0.85, False), (1.15, True), (1.30, True))]
        with ThreadPoolExecutor(12) as ex:
            got = dict(zip(jobs, ex.map(lambda j: near_strike(cur, atm[j[0]]["S0"], j[1], j[2], atm[j[0]]["exp"], j[0], h), jobs)))
        for d, b in atm.items():
            got[(d, 1.0, True)], got[(d, 1.0, False)] = (b["K"], b["call"].iv / 100), (b["K"], b["put"].iv / 100)
            info.append({"coin": cur, "day": str(d.date()), **{f"{'call' if c else 'put'} {m:.2f}": (got[(d, m, c)][1] if got[(d, m, c)] else np.nan)
                                                              for m, c in ((0.70, False), (0.85, False), (1.0, False), (1.0, True), (1.15, True), (1.30, True))}})
        for nm, legs in SHAPES.items():
            pos = {d: (b["exp"], b["S0"], [(*got[(d, m, c)][:1], c, sg, got[(d, m, c)][1]) for m, c, sg in legs]) for d, b in atm.items() if all(got[(d, m, c)] for m, c, _ in legs)}
            for hg in (True, False):
                r, n = run_legs(pos, h, cash, hedged=hg)
                r = r[(r.index >= min(atm)) & (r.index <= pd.Timestamp(stop, tz="UTC") + pd.Timedelta(days=30))]
                k = f"{cur}: sell {nm}{'' if hg else ', not hedged'}"
                series[k] = r
                rows.append(E.line(k, r, cash, sales=n, y2020=R.cagr(r, ("2020-01-01", "2020-12-31"))))
    f = pd.DataFrame(info)
    f["y"] = f.day.str[:4]
    print(f.groupby(["coin", "y"]).mean(numeric_only=True).round(3).to_string())
    save("option_shapes", rows, series)


def part_chartopt(start="2018-07-02", stop="2026-11-20", name="real_options_hourly"):
    from .data import deribit
    cash = E.setup()
    rows, series, info = [], {}, []
    for cur in ("BTC", "ETH"):
        h = B.klines(f"{cur}USDT", "1h", "2018-05", B.today_month())["open"]
        h = h.reindex(pd.date_range(h.index[0], h.index[-1], freq="h")).ffill()
        picks = chart_picks(cur, start, stop, h)
        dv = deribit.dvol_daily(cur)
        for day, b in picks.items():
            info.append({"coin": cur, "day": str(day.date()), "sold": b is not None, **({} if b is None else {
                "expiry": str(b["exp"].date()), "strike": b["K"], "spot": round(b["S0"], 1), "atm_iv": round((b["call"].iv + b["put"].iv) / 2, 2), "dvol": float(dv.get(day, np.nan)),
                "up_iv": round(b["up"][1].iv, 2) if "up" in b else np.nan, "down_iv": round(b["dn"][1].iv, 2) if "dn" in b else np.nan})})
        first = min((d for d, b in picks.items() if b), default=None)
        for w in (False, True):
            r, n = run_real(picks, h, cash, w)
            r = r[(r.index >= first) & (r.index <= pd.Timestamp(stop, tz="UTC") + pd.Timedelta(days=30))]
            nm = f"{cur}: {'straddle with real wings' if w else 'straddle, no wings'}, real traded prices"
            series[nm] = r
            rows.append(E.line(nm, r, cash, sales=n))
    f = pd.DataFrame(info)
    OUT.mkdir(parents=True, exist_ok=True)
    f.to_csv(OUT / f"{name}_sales.csv", index=False)
    f["y"] = f.day.str[:4]
    for c in ("atm_iv", "up_iv", "down_iv"):
        f[c + "_minus_dvol"] = f[c] - f["dvol"]
    print(f.groupby(["coin", "y"])[["sold", "atm_iv", "dvol", "atm_iv_minus_dvol", "up_iv_minus_dvol", "down_iv_minus_dvol"]].mean().round(2).to_string())
    save(name, rows, series)
    for k, r in series.items():
        print(k, {str(y): round(float((1 + x).prod() - 1), 3) for y, x in r.groupby(r.index.year)})


# ---- the candidate: the whole trend grid plus Bitcoin option sales, and every attempt to break it

PRIOR_TRIALS = 13200  # versions tried in all rounds up to here, rounded up


def straddles(picks):
    return {d: (b["exp"], b["S0"], [(b["K"], True, -1, b["call"].iv / 100), (b["K"], False, -1, b["put"].iv / 100)]) for d, b in picks.items() if b}


def btc_hours():
    """Bitcoin at the start of every hour: Binance's archive, then Coinbase for the days the archive lacks."""
    h = B.klines("BTCUSDT", "1h", "2018-05", B.today_month())["open"]
    rows, now = [], pd.Timestamp.now(tz="UTC").floor("h")
    for a in pd.date_range(h.index[-1] - pd.Timedelta(days=2), now, freq="12D"):
        z = min(a + pd.Timedelta(days=12), now)
        rows += get_json(f"https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600&start={a:%Y-%m-%dT%H:%M:%SZ}&end={z:%Y-%m-%dT%H:%M:%SZ}", cache=False)
    c = pd.DataFrame(rows, columns=["t", "low", "high", "open", "close", "volume"]).drop_duplicates("t")
    s = pd.Series(c.open.astype(float).to_numpy(), index=pd.to_datetime(c.t, unit="s", utc=True)).sort_index()
    h = pd.concat([h, s[s.index > h.index[-1]]])
    return h.reindex(pd.date_range(h.index[0], h.index[-1], freq="h")).ffill()


def hac(y, X, lags=20):
    """Yearly intercept and its t-value, allowing for returns that lean on each other for up to 20 days (Newey-West)."""
    b = np.linalg.lstsq(X, y, rcond=None)[0]
    e, XX = y - X @ b, np.linalg.inv(X.T @ X)
    Q = X * e[:, None]
    V = Q.T @ Q
    for k in range(1, lags + 1):
        G = Q[k:].T @ Q[:-k]
        V = V + (1 - k / (lags + 1)) * (G + G.T)
    return float(b[0] * 365), float(b[0] / math.sqrt((XX @ V @ XX)[0, 0]))


def part_candidate():
    from statistics import NormalDist
    irx = R.yahoo("^IRX")["close"]
    cash = R.tbills(irx, R.drange("2014-01-01"))
    cash = cash.reindex(pd.date_range(cash.index[0], pd.Timestamp.now(tz="UTC").normalize(), freq="D")).ffill()
    h, now = btc_hours(), pd.Timestamp.now(tz="UTC").normalize()
    last = f"{now - pd.Timedelta(days=2):%Y-%m-%d}"
    picks = {wd: chart_picks("BTC", "2018-07-02", last, h, wd, tenor) for wd, tenor in
             (("W-MON", (25, 32, 18, 39)), ("W-WED", (30, 23, 37, 16)), ("W-FRI", (28, 21, 35, 14)))}
    px = {c: CB.candles(f"{c}-USD", a, f"{now:%Y-%m-%d}")["close"].dropna() for c, a in (("BTC", "2015-07-20"), ("ETH", "2016-05-20"))}
    px = {c: x[x.index < now] for c, x in px.items()}
    fund = {}
    for c in px:
        f = B.funding(f"{c}USDT", "2020-01", B.today_month())
        fund[c] = f.groupby(f.index.floor("D")).sum()

    def trend(futures=False, extra=0.0, **kw):
        out = []
        for c, x in px.items():
            p = R.grid_average(x, True)
            r = R.trend_returns(x, p, fund[c], cash, **kw)
            if futures:  # longs through futures too: the cash stays in T-bills, longs pay funding
                lo = p.shift(1).fillna(0.0).clip(lower=0)
                r = r + lo * (0.0025 / 365 + cash.reindex(x.index).ffill() - fund[c].reindex(x.index).fillna(0.0) - extra / 365)
            out.append(r)
        return ((out[0] + out[1]).dropna() / 2)

    ex = lambda r: (r - cash.reindex(r.index)).rename(None)  # noqa: E731

    def sold(wd, **kw):
        r, _ = run_legs(straddles(picks[wd]), h, cash, **kw)
        r.index = r.index.floor("D")
        return ex(r)

    T, O = ex(trend()), {wd: sold(wd) for wd in picks}
    avg = pd.concat(O, axis=1).mean(axis=1)
    tests = {
        "THE CANDIDATE: trend plus Bitcoin option sales, sold Mondays": (T, O["W-MON"]),
        "sold Wednesdays instead": (T, O["W-WED"]), "sold Fridays instead": (T, O["W-FRI"]), "sold on all three days, a third each": (T, avg),
        "option sale a day late": (T, sold("W-MON", late=1)), "option sale three days late": (T, sold("W-MON", late=3)),
        "hedged at 12:00 UTC instead of midnight": (T, sold("W-MON", hour=12)), "hedged at 20:00 UTC (US afternoon)": (T, sold("W-MON", hour=20)),
        "options sold 6% under the traded price, not 3%": (T, sold("W-MON", cut=0.06)), "options sold 10% under the traded price": (T, sold("W-MON", cut=0.10)),
        "hedging costs tripled": (T, sold("W-MON", hedge_bps=24)), "trend traded a day late": (ex(trend(lag=2)), O["W-MON"]),
        "trend costs 0.25% a trade": (ex(trend(long_cost=25, short_cost=25)), O["W-MON"]),
        "trend longs through futures, paying funding": (ex(trend(True)), O["W-MON"]), "the same, with funding 5% a year dearer": (ex(trend(True, 0.05)), O["W-MON"]),
        "half the options": (T, O["W-MON"] * 0.5), "one and a half times the options": (T, O["W-MON"] * 1.5),
        "the trend alone": (T, O["W-MON"] * 0), "the option sales alone": (T * 0, O["W-MON"])}
    rows, series, t0 = [], {}, pd.Timestamp("2018-07-09", tz="UTC")
    for nm, (a, b) in tests.items():
        m = (a + b.reindex(a.index).fillna(0.0))[t0:]
        r = m + cash.reindex(m.index)
        series[nm] = r
        rows.append({**E.line(nm, r, cash), **{f"y{y}": float((1 + r[str(y)]).prod() - 1) for y in range(2018, 2027)}, "hac_t": hac(m.to_numpy(), np.ones((len(m), 1)))[1]})
    save("candidate", rows, series)

    # luck: the strict count over every version tried, and the stretches no earlier choice had seen
    y = R.yahoo("BTC-USD")["close"]
    y = y[~y.index.duplicated()]
    early = ex(R.trend_returns(y, R.grid_average(y, True), pd.Series(0.0, index=y.index), cash, long_cost=25, short_cost=25))["2015-04-01":"2018-07-08"]
    main = series[next(iter(tests))] - cash
    main, hold, one = main.dropna(), ex(y.pct_change(fill_method=None).fillna(0.0)), lambda n: np.ones((n, 1))
    luck = []
    for nm, x in {"candidate, Jul 2018 to 2026": main, "candidate, 2022 to 2026": main["2022":], "with Bitcoin trend alone before Jul 2018 (from Apr 2015)": pd.concat([early, main]),
                  "never looked at before: option sales, Jul 2018 to Mar 2021": O["W-MON"]["2018-07-09":"2021-03-23"],
                  "never looked at before: the trend grid on Bitcoin, Apr 2015 to Jul 2018": early}.items():
        d = pd.concat([x.rename("x"), hold.rename("m")], axis=1, sort=True).dropna().to_numpy()
        a, t = hac(d[:, 0], one(len(d)))
        al, at = hac(d[:, 0], np.c_[one(len(d)), d[:, 1]])
        p = 1 - NormalDist().cdf(t)
        luck.append({"stretch": nm, "excess_per_year": a, "t": t, "beyond_holding_per_year": al, "beyond_holding_t": at, "chance_if_luck": p, "expected_lucky_among_all_tries": p * PRIOR_TRIALS})
    save("candidate_luck", luck)


def part_realopt_early():
    """The same rule on 2018-20, years no earlier test of option selling here has seen."""
    part_realopt("2018-07-02", "2020-12-31", "real_options_early")


def part_ibit():
    """Today's real Bitcoin ETF options (Cboe's delayed quotes): volatility and bid-ask spread next to Deribit's index."""
    from .data import deribit
    js = get_json("https://cdn.cboe.com/api/global/delayed_quotes/options/IBIT.json", cache=False)["data"]
    S0, rows = float(js["current_price"]), []
    for o in js["options"]:
        nm = o["option"][4:]
        exp, call, K = pd.Timestamp("20" + nm[:6], tz="UTC"), nm[6] == "C", int(nm[7:]) / 1000
        dte = (exp - pd.Timestamp.now(tz="UTC").normalize()).days
        if 14 <= dte <= 60 and 0.65 <= K / S0 <= 1.35:
            rows.append({"expiry": str(exp.date()), "days": dte, "call": call, "strike": K, "moneyness": K / S0, "bid": o["bid"], "ask": o["ask"], "iv": o["iv"] * 100,
                         "open_interest": o["open_interest"], "volume": o["volume"]})
    df = pd.DataFrame(rows)
    df["spread_pct_of_mid"] = (df.ask - df.bid) / ((df.ask + df.bid) / 2)
    dv = deribit.dvol_daily("BTC").iloc[-1]
    print("IBIT price", S0, "Deribit index", dv)
    near = df[(df.moneyness - 1).abs() < 0.04]
    print(near.groupby("expiry")[["days", "iv", "spread_pct_of_mid", "open_interest"]].mean().round(3).to_string())
    save("ibit_snapshot", df.assign(ibit_price=S0, dvol=dv).to_dict("records"))


def part_realopt(start="2021-01-04", stop=None, name="real_options"):
    from .data import deribit
    cash = E.setup()
    rows, series, info = [], {}, []
    for cur in ("BTC", "ETH"):
        h = B.klines(f"{cur}USDT", "1h", str(pd.Timestamp(start) - pd.Timedelta(days=40))[:7], "2021-03" if stop else B.today_month())["open"]  # the price at the start of each hour
        idx = pd.date_range(h.index[0], h.index[-1], freq="h")
        h = h.reindex(idx).ffill()
        dv = deribit.dvol_daily(cur) if not stop else pd.Series(dtype=float)
        picks = {}
        for day in pd.date_range(pd.Timestamp(start, tz="UTC"), pd.Timestamp(stop, tz="UTC") if stop else h.index[-1].normalize() - pd.Timedelta(days=45), freq="W-MON"):
            try:
                picks[day] = pick(option_trades(cur, day + pd.Timedelta(hours=12), day + pd.Timedelta(hours=24)), day + pd.Timedelta(hours=18))
            except Exception as e:  # noqa: BLE001
                print(cur, day.date(), "failed:", str(e)[:150])
                picks[day] = None
            b = picks[day]
            if b:
                v = float(dv.get(day, np.nan))
                info.append({"coin": cur, "day": str(day.date()), "expiry": str(b["exp"].date()), "strike": b["K"], "spot": round(b["S0"], 1),
                             "atm_iv": round((float(b["call"].iv) + float(b["put"].iv)) / 2, 2), "dvol": v,
                             "up_iv": round(float(b["up"][1].iv), 2) if "up" in b else np.nan, "down_iv": round(float(b["dn"][1].iv), 2) if "dn" in b else np.nan})
        for w in (False, True):
            r, n = run_real(picks, h, cash, w)
            r = r[(r.index >= pd.Timestamp(start, tz="UTC")) & (r.index <= (pd.Timestamp(stop, tz="UTC") if stop else r.index[-1]))]
            nm = f"{cur}: {'straddle with real wings' if w else 'straddle, no wings'}, real traded prices"
            series[nm] = r
            rows.append(E.line(nm, r, cash, sales=n))
    f = pd.DataFrame(info)
    OUT.mkdir(parents=True, exist_ok=True)
    f.to_csv(OUT / f"{name}_sales.csv", index=False)
    if not len(f):
        raise SystemExit("no option trades came back")
    f["y"] = f.day.str[:4]
    for c in ("atm_iv", "up_iv", "down_iv"):
        f[c + "_minus_dvol"] = f[c] - f["dvol"]
    print(f.groupby(["coin", "y"])[["atm_iv", "dvol", "atm_iv_minus_dvol", "up_iv_minus_dvol", "down_iv_minus_dvol"]].mean().round(1).to_string())
    save(name, rows, series)
    for k, r in series.items():
        print(k, {str(y): round(float((1 + x).prod() - 1), 3) for y, x in r.groupby(r.index.year)})


def part_premium(data=None, cash=None):
    end = pd.Timestamp.now(tz="UTC").normalize()
    if data is None:
        cash, data = E.setup(), {}
        usdt = CB.candles("USDT-USD", "2021-05-01", f"{end:%Y-%m-%d}")["close"]
        for c in ("BTC", "ETH", "SOL"):
            bn = B.klines(f"{c}USDT", "1d", "2021-05", B.today_month())["close"]
            data[c] = pd.concat({"cb": CB.candles(f"{c}-USD", "2021-05-01", f"{end:%Y-%m-%d}")["close"], "bn": bn, "t": usdt}, axis=1).dropna()
    rows, series = [], {}
    for c, x in data.items():
        prem = (x.cb / (x.bn * x.t) - 1).clip(-0.02, 0.02)
        zero, hold = pd.Series(0.0, index=x.index), x.cb.pct_change().fillna(0.0)
        allr = {}
        for a, b, lag in itertools.product((1, 3, 7, 14), (30, 60, 90, 180), (1, 2)):
            m, base = prem.rolling(a).mean(), prem.rolling(b).mean()
            pos = np.sign(m - base).fillna(0.0)
            r = R.trend_returns(x.cb, pos, zero, cash, lag=lag)
            r = r[r.index >= "2021-12-01"]
            allr[(a, b, lag)] = r
            rows.append({"rule": f"{c}: {a}-day premium against its {b}-day average, long or short{', a day late' if lag > 1 else ''}", "coin": c, "fast": a, "slow": b, "lag": lag,
                         **R.summary(r, cash), "2022_26": R.cagr(r, E.W5), **R.alpha(r, hold, cash, E.W5)})
        for lag in (1, 2):
            avg = pd.DataFrame({k: v for k, v in allr.items() if k[2] == lag}).mean(axis=1)
            nm = f"{c}: all 16 windows at once, long or short{', a day late' if lag > 1 else ''}"
            series[nm] = avg
            rows.append({**E.line(nm, avg, cash, **R.alpha(avg, hold, cash, E.W5)), "coin": c, "lag": lag})
    df = save("premium_windows", rows, series)
    g = df[df.fast.notna()].groupby(["coin", "lag"])[["2022_24", "2025", "2026", "2022_26", "alpha_t"]].median()
    print("median version:\n", g.round(3).to_string())


def part_smoke():
    global OUT
    import tempfile
    from pathlib import Path
    OUT = Path(tempfile.mkdtemp())
    rng = np.random.default_rng(8)
    cash = pd.Series(0.0, index=pd.date_range("2015-01-01", "2026-12-31", freq="D", tz="UTC"))
    res = []
    for seed in range(6):  # fairly priced options (implied = actual 60%) should earn about minus the spread
        rng = np.random.default_rng(seed)
        hh = pd.date_range("2021-01-01", "2025-12-31 23:00", freq="h", tz="UTC")
        v = 0.6 / math.sqrt(365 * 24)
        h = pd.Series(100 * np.exp(np.cumsum(rng.normal(-v * v / 2, v, len(hh)))), index=hh)
        picks = {}
        for d in pd.date_range("2021-01-04", "2025-11-01", freq="W-MON", tz="UTC"):
            t, exp = d + pd.Timedelta(hours=18), d + pd.Timedelta(days=28 + 4, hours=8)
            S0, T = float(h[t]), (exp - t).total_seconds() / 86400 / 365
            mk = lambda K, c: pd.Series({"usd": E.bs(S0, K, T, 0.6, c)[0], "iv": 60.0})  # noqa: E731
            picks[d] = {"exp": exp, "K": S0, "S0": S0, "call": mk(S0, True), "put": mk(S0, False), "up": (S0 * 1.3, mk(S0 * 1.3, True)), "dn": (S0 * 0.7, mk(S0 * 0.7, False))}
        for w in (False, True):
            r, n = run_real(picks, h, cash, w)
            res.append({"seed": seed, "wings": w, "n": n, "per_year": R.cagr(r), "vol": float(r.std() * math.sqrt(365))})
    print(pd.DataFrame(res).groupby("wings")[["n", "per_year", "vol"]].mean())
    df = pd.DataFrame({"price": [0.05, 0.05, 0.01, 0.012], "x": 1})
    del df
    days = pd.date_range("2021-05-01", "2026-11-30", freq="D", tz="UTC")
    p = pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.03, len(days)))), index=days)
    part_premium({"BTC": pd.DataFrame({"cb": p * (1 + rng.normal(0, 3e-4, len(days))), "bn": p, "t": 1.0})}, cash)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", required=True, choices=["candidate", "chartopt", "shapes", "realopt", "realopt_early", "ibit", "premium", "smoke"])
    globals()[f"part_{ap.parse_args().part}"]()


if __name__ == "__main__":
    main()
