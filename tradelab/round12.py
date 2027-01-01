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
from .data.http import MIN_GAP, get_json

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
    ap.add_argument("--part", required=True, choices=["realopt", "realopt_early", "ibit", "premium", "smoke"])
    globals()[f"part_{ap.parse_args().part}"]()


if __name__ == "__main__":
    main()
