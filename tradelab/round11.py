"""Round 11: four new crypto sleeves, then a mix of crypto sleeves that don't move together.

    python -m tradelab.round11 --part options|ratio|premium|cascade|mix|smoke

Rules fixed here before any result was seen. All can be run from a US account (futures at Coinbase, Kraken or Kalshi; options on
the Bitcoin and Ether ETFs). Costs: 0.08% a side on Bitcoin and Ether futures, 0.12% on altcoin futures; cash earns T-bills.
  A. Option premium. Options on Bitcoin usually cost more than the moves that follow. Each week sell a 4-week at-the-money
     straddle on a quarter of the account and buy wings 30% away, so the worst loss is capped; hedge the direction daily.
     Priced with Black-Scholes from Deribit's implied-volatility index, sold 4 points below it and with wings bought at
     a 9-point premium (a model: no free history of real ETF option prices exists). Also: without wings, and only when
     implied volatility is above the last month's actual volatility.
  B. Altcoins against Bitcoin by trend. The whole 30-rule trend grid applied to each coin's price in Bitcoin, for the 10, 20
     or 30 most traded altcoins at each date; Bitcoin futures cancel the rest, so only relative moves matter. Plus Ether against
     Bitcoin alone, from 2016.
  C. Coinbase premium. Bitcoin's price on Coinbase against Binance (in dollars): US buyers paying up. Long while the 7-day
     premium is above its 90-day average, otherwise cash or short.
  D. Crashes inside the day. After an hour that falls more than 4 usual hourly moves and at least 3%, buy at that hour's close
     and hold 6, 24 or 72 hours; the mirror image (short after a jump) is tested too. Top 25 coins at each month's start.
  E. The mix: equal risk in the crypto sleeves, each taken as the average of its versions so that no version is picked.
2026 has been looked at by earlier rounds, so it is not a clean test. Nothing here places orders.
"""
from __future__ import annotations

import argparse
import itertools
import math
from statistics import NormalDist

import numpy as np
import pandas as pd

from . import round10 as R
from . import sweep as S
from .data import binance as B
from .data import coinbase as CB
from .data import deribit

OUT = R.ROOT / "results" / "round11"
W5 = ("2022-01-01", "2026-12-31")
ND = NormalDist()


def save(name, rows, series=None):
    R.OUT, keep = OUT, R.OUT
    try:
        return R.save(name, rows, series)
    finally:
        R.OUT = keep


def line(nm, r, cash, **kw):
    b, p = R.bootstrap(S.window(r, W5)) if len(S.window(r, W5)) > 400 else ([np.nan] * 3, np.nan)
    return {"rule": nm, **R.summary(r, cash), "2022_26": R.cagr(r, W5), "boot5_2022_26": b[0], "boot95_2022_26": b[2], "chance_20pct": p, **kw}


def setup():
    return R.tbills(R.yahoo("^IRX")["close"], R.drange("2015-01-01"))


# ------------------------------------------------------------------------------------------------- A. option premium

def bs(S0, K, T, v, call):
    """Black-Scholes value and delta (no interest)."""
    if T <= 0:
        itm = S0 > K if call else S0 < K
        return (max(S0 - K, 0.0) if call else max(K - S0, 0.0)), (1.0 if call else -1.0) * itm
    d1 = (math.log(S0 / K) + 0.5 * v * v * T) / (v * math.sqrt(T))
    d2 = d1 - v * math.sqrt(T)
    return (S0 * ND.cdf(d1) - K * ND.cdf(d2), ND.cdf(d1)) if call else (K * ND.cdf(-d2) - S0 * ND.cdf(-d1), ND.cdf(d1) - 1)


def option_sleeve(px: pd.Series, iv: pd.Series, cash: pd.Series, wings=True, rich_only=False, cut=4.0, wing_up=9.0, hedge_bps=5.0, size=0.25):
    """Daily account return. Every Monday's close opens one 28-day position on `size` of the account (4 overlap)."""
    x = pd.concat({"p": px, "v": iv}, axis=1).dropna()
    rv = x.p.pct_change().rolling(30).std() * math.sqrt(365) * 100
    idx, p, v = x.index, x.p.to_numpy(), x.v.to_numpy() / 100
    out = np.zeros(len(x))
    book, hedge = [], 0.0  # each position: expiry index, units, legs [(strike, call?, sign, wing?)], last value
    for i in range(1, len(x)):
        pnl, delta, live = hedge * (p[i] - p[i - 1]), 0.0, []
        for b in book:
            T = (b["end"] - i) / 365
            val = 0.0
            for K, call, sg, wing in b["legs"]:
                q, dl = bs(p[i], K, T, max(v[i] + (wing_up if wing else -cut / 2) / 100, 0.05), call)
                val += sg * q
                delta += b["u"] * sg * dl
            pnl += b["u"] * (val - b["val"])
            b["val"] = val
            if i < b["end"]:
                live.append(b)
            else:
                delta -= 0.0
        book = live
        # the delta of positions that just expired is gone
        delta = 0.0
        for b in book:
            T = (b["end"] - i) / 365
            for K, call, sg, wing in b["legs"]:
                delta += b["u"] * sg * bs(p[i], K, T, max(v[i] + (wing_up if wing else -cut / 2) / 100, 0.05), call)[1]
        eq = 1.0
        if idx[i].weekday() == 0 and i + 28 < len(x) and (not rich_only or v[i] * 100 > rv.iloc[i]):
            legs = [(p[i], True, -1, False), (p[i], False, -1, False)]
            if wings:
                legs += [(p[i] * 1.3, True, 1, True), (p[i] * 0.7, False, 1, True)]
            val = mid = 0.0
            u = size * eq / p[i]
            for K, call, sg, wing in legs:
                q, dl = bs(p[i], K, 28 / 365, max(v[i] + (wing_up if wing else -cut) / 100, 0.05), call)  # traded price
                m = bs(p[i], K, 28 / 365, max(v[i] + (wing_up if wing else -cut / 2) / 100, 0.05), call)[0]  # marked price
                val, mid, delta = val + sg * m, mid + sg * (q - m), delta + u * sg * dl
            pnl += -u * mid * 1.0 - u * 0.0065 * len(legs) * p[i] / 60  # $0.65 a contract of 100 shares at about $60
            book.append({"end": i + 28, "u": u, "legs": legs, "val": val})
        pnl -= abs(-delta - hedge) * p[i] * hedge_bps / 1e4
        hedge = -delta
        out[i] = pnl
        # positions are sized on the starting account each week; returns are per dollar of account
    r = pd.Series(out, index=idx)
    return r + cash.reindex(idx).fillna(0.045 / 365)


def part_options(data=None, cash=None):
    end = pd.Timestamp.now(tz="UTC").normalize()
    if data is None:
        cash, data = setup(), {}
        for c in ("BTC", "ETH"):
            v = deribit.dvol_daily(c)
            data[c] = (CB.candles(f"{c}-USD", "2021-01-01", f"{end:%Y-%m-%d}")["close"], v)
    rows, series = [], {}
    for c, (px, v) in data.items():
        x = pd.concat({"p": px, "v": v}, axis=1).dropna()
        nxt = x.p.pct_change().rolling(30).std().shift(-30) * math.sqrt(365) * 100
        print(c, "implied minus the next 30 days' actual volatility, by year:", (x.v - nxt).groupby(x.index.year).mean().round(1).to_dict())
        for nm, kw in {"straddle with wings": {}, "straddle without wings": {"wings": False}, "straddle with wings, only when implied is above actual": {"rich_only": True},
                       "straddle with wings, sold 8 points below the index": {"cut": 8.0}}.items():
            r = option_sleeve(px, v, cash, **kw)
            series[f"{c}: {nm}"] = r
            rows.append(line(f"{c}: {nm}", r, cash))
    for nm in ("straddle with wings", "straddle with wings, only when implied is above actual"):
        r = (series[f"BTC: {nm}"] + series[f"ETH: {nm}"]).dropna() / 2
        series[f"BTC+ETH: {nm}"] = r
        rows.append(line(f"BTC+ETH: {nm}", r, cash))
    save("options", rows, series)


# ------------------------------------------------------------------------------------ B. altcoins against Bitcoin by trend

def ratio_trend(d, n, cash, scale=1.0, mult=1.0, lag=0):
    close, rk = R.point_in_time(d, n)
    b = close["BTCUSDT"]
    rk2 = rk.drop(columns=["BTCUSDT"]).rank(axis=1)
    use = [c for c in rk2.columns if (rk2[c] <= n).any()]
    month = pd.Series(close.index.strftime("%Y%m"), index=close.index)
    mem = (rk2[use] <= n).where(month != month.shift()).ffill().fillna(False).astype(bool)
    P = pd.DataFrame({c: R.grid_average(close[c] / b, True) for c in use}).reindex(close.index).fillna(0.0)
    w = P.where(mem, 0.0) / n * scale
    w["BTCUSDT"] = -w.sum(axis=1)
    if lag:
        w = w.shift(lag).fillna(0.0)
    cost = pd.Series(R.ALT, index=w.columns)
    cost["BTCUSDT"] = R.FUT
    r = R.simulate(close[w.columns].pct_change(fill_method=None), w, cost * mult, d["funding"].reindex(columns=w.columns), cash, 0.75)
    return r[r.index >= "2020-10-01"], w


def part_ratio(d=None, cash=None, long_px=None):
    if d is None:
        cash, d = setup(), R.load_us()
        end = f"{pd.Timestamp.now(tz='UTC'):%Y-%m-%d}"
        long_px = {"BTC": CB.candles("BTC-USD", "2016-05-20", end)["close"], "ETH": CB.candles("ETH-USD", "2016-05-20", end)["close"]}
    rows, series = [], {}
    for n, sc in itertools.product((10, 20, 30), (1.0, 2.0)):
        r, w = ratio_trend(d, n, cash, sc)
        nm = f"top {n} altcoins against Bitcoin, whole trend grid{', sized up 2x' if sc > 1 else ''}"
        series[nm] = r
        alts = w.drop(columns=["BTCUSDT"])
        rows.append(line(nm, r, cash, avg_gross=float(w.abs().sum(axis=1).mean()), avg_net_alts=float(alts.sum(axis=1).mean())))
    for nm, kw in {"a day late": {"lag": 1}, "three times the cost": {"mult": 3.0}}.items():
        rows.append(line(f"check on top 20: {nm}", ratio_trend(d, 20, cash, **kw)[0], cash))
    x = pd.concat(long_px, axis=1).dropna()
    p = R.grid_average(x["ETH"] / x["BTC"], True).reindex(x.index).fillna(0.0)
    W = pd.DataFrame({"ETH": p, "BTC": -p})
    r = R.simulate(x.pct_change(), W[["BTC", "ETH"]], R.FUT, None, cash, 0.75)
    r = r[r.index >= "2016-12-20"]
    series["Ether against Bitcoin, whole trend grid"] = r
    rows.append(line("Ether against Bitcoin, whole trend grid (no funding counted)", r, cash))
    save("ratio_trend", rows, series)


# ------------------------------------------------------------------------------------------------- C. Coinbase premium

def part_premium(data=None, cash=None):
    end = pd.Timestamp.now(tz="UTC").normalize()
    if data is None:
        cash, data = setup(), {}
        usdt = CB.candles("USDT-USD", "2021-05-01", f"{end:%Y-%m-%d}")["close"]
        for c in ("BTC", "ETH"):
            bn = B.klines(f"{c}USDT", "1d", "2021-05", B.today_month())["close"]
            data[c] = pd.concat({"cb": CB.candles(f"{c}-USD", "2021-05-01", f"{end:%Y-%m-%d}")["close"], "bn": bn, "t": usdt}, axis=1).dropna()
    rows, series = [], {}
    for c, x in data.items():
        prem = (x.cb / (x.bn * x.t) - 1).clip(-0.02, 0.02)
        m = prem.rolling(7).mean()
        on = (m > prem.rolling(90).mean()).astype(float).where(prem.rolling(90).mean().notna(), 0.0)
        print(c, "average premium in basis points by year", (prem * 1e4).groupby(x.index.year).mean().round(1).to_dict())
        zero = pd.Series(0.0, index=x.index)
        for nm, pos in {"long or cash": on, "long or short": (2 * on - 1).where(prem.rolling(90).mean().notna(), 0.0)}.items():
            r = R.trend_returns(x.cb, pos, zero, cash)
            r = r[r.index >= "2021-09-01"]
            hold = x.cb.pct_change().fillna(0.0)
            rows.append(line(f"{c}: Coinbase premium above its average, {nm}", r, cash, time_long=float(on.mean()),
                             switches_a_year=float(pos.diff().abs().gt(0).sum() / len(pos) * 365), **R.alpha(r, hold, cash, W5)))
            series[rows[-1]["rule"]] = r
    save("premium", rows, series)


# ------------------------------------------------------------------------------------------- D. crashes inside the day

def part_cascade(H=None, member=None, cash=None):
    """H: hourly closes by coin; member: for each month start, the coins that count."""
    if H is None:
        cash, d = setup(), R.load_us()
        close, rk = R.point_in_time(d, 25)
        month = pd.Series(close.index.strftime("%Y%m"), index=close.index)
        member = (rk <= 25).where(month != month.shift()).ffill().fillna(False).astype(bool)
        use = [c for c in member.columns if member[c].any()]
        K = {c: B.klines(c, "1h", "2020-08", B.today_month(), market="um") for c in use}
        H = pd.DataFrame({c: k["close"] for c, k in K.items() if len(k)}).dropna(axis=1, how="all")
    use = list(H.columns)
    ret = H.pct_change(fill_method=None)
    sd = ret.rolling(720, min_periods=360).std().shift(1)
    day = H.index.floor("D")
    use = list(H.columns)
    ok = pd.DataFrame(member[use].reindex(day - pd.Timedelta(days=1)).fillna(False).to_numpy(bool), index=H.index, columns=use)
    rows, series = [], {}
    for side, hold in itertools.product(("buy after a crash", "short after a jump", "buy after a jump"), (6, 24, 72)):
        z = ret / sd
        hit = ((z < -4) & (ret < -0.03)) if "crash" in side else ((z > 4) & (ret > 0.03))
        hit &= ok
        sg = -1.0 if side.startswith("short") else 1.0
        on = hit.rolling(hold, min_periods=1).max().fillna(0.0)  # held for the `hold` hours after the signal hour
        w = sg * on * 0.10
        g = w.abs().sum(axis=1)
        w = w.div(g.clip(lower=1.0), axis=0)  # 10% of the account a coin, never more than 100% in total
        hr = (w.shift(1) * ret).sum(axis=1)
        for cb in (12.0, 30.0):
            r = hr - w.diff().abs().sum(axis=1).fillna(0.0) * cb / 1e4
            dly = (1 + r).groupby(r.index.floor("D")).prod() - 1
            dly = dly + 0.75 * cash.reindex(dly.index).fillna(0.0)
            dly = dly[dly.index >= "2020-10-01"]
            ev = hit & ~(hit.shift(1).rolling(hold, min_periods=1).max().fillna(0) > 0)
            fwd = (H.shift(-hold) / H - 1).where(ev).stack().dropna()
            nm = f"{side}, hold {hold} hours, {cb / 100:.2f}% a side"
            series[nm] = dly
            rows.append(line(nm, dly, cash, events=int(ev.to_numpy().sum()), avg_move_after=float(sg * fwd.mean()), median_move_after=float(sg * fwd.median()),
                             win_rate=float((sg * fwd > 0).mean()), time_in_market=float((g > 0).mean())))
    save("cascade", rows, series)


# --------------------------------------------------------------------------------------------------------- E. the mix

def part_mix():
    rd = lambda p, f: pd.read_csv(p / f, index_col=0, parse_dates=True)  # noqa: E731
    cash = setup()
    r10 = R.ROOT / "results" / "round10"
    ens, alt, car = rd(r10, "trend_ensemble_daily.csv.gz"), rd(r10, "btc_vs_alts_daily.csv.gz"), rd(r10, "staked_carry_daily.csv.gz")
    opt, rat = rd(OUT, "options_daily.csv.gz"), rd(OUT, "ratio_trend_daily.csv.gz")
    pick = lambda df, *w: df[[c for c in df.columns if all(x in c for x in w)]]  # noqa: E731
    mean = lambda df: df.dropna(how="all").mean(axis=1)  # noqa: E731
    L = {"trend, Bitcoin and Ether, long/short": ens["BTC+ETH, all 30 trend rules at once, long/short"],
         "trend, top coins, long/short": mean(ens[[f"top {n} coins, all 30 trend rules at once, long/short" for n in (5, 10, 20)]]),
         "altcoins against Bitcoin by trend": mean(rat[[f"top {n} altcoins against Bitcoin, whole trend grid" for n in (10, 20, 30)]]),
         "long Bitcoin, short altcoins": mean(alt), "option premium": opt["BTC+ETH: straddle with wings"],
         "hedged staking": mean(pick(car, "25%"))}
    X = pd.DataFrame(L)
    print(X.loc["2021-06":].corr().round(2).to_string())
    X.loc["2021-06":].corr().round(3).to_csv(OUT / "mix_correlations.csv")
    rows = [line(k, v.dropna(), cash) for k, v in L.items()]
    series = {}
    sets = {"all six": list(L), "without option premium": [k for k in L if k != "option premium"],
            "trend sleeves and hedged staking": [k for k in L if k.startswith("trend") or "trend" in k or "staking" in k],
            "without long Bitcoin, short altcoins": [k for k in L if k != "long Bitcoin, short altcoins"]}
    for nm, ks in sets.items():
        for tv in (0.10, 0.15, 0.20, 0.25):
            r, H = R.stack({k: L[k] for k in ks}, cash, tv, cap=6.0)
            series[f"mix: {nm}, {int(tv * 100)}% volatility"] = r
            rows.append(line(f"mix: {nm}, {int(tv * 100)}% volatility", r, cash, avg_leverage=float(H.sum(axis=1).mean()), max_leverage=float(H.sum(axis=1).max())))
    save("mix", rows, series)


# ------------------------------------------------------------------------------------------------------------- smoke

def part_smoke():
    """Random prices: every sleeve should come out near T-bills minus costs (a check for peeking ahead)."""
    global OUT
    import tempfile
    from pathlib import Path
    OUT = Path(tempfile.mkdtemp())
    rng = np.random.default_rng(5)
    days = pd.date_range("2021-01-01", "2026-12-20", freq="D", tz="UTC")
    walk = lambda ix, v: pd.Series(100 * np.exp(np.cumsum(rng.normal(-v * v / 2, v, len(ix)))), index=ix)  # noqa: E731
    cash = pd.Series(1e-4, index=pd.date_range("2015-01-01", "2026-12-31", freq="D", tz="UTC"))
    v = 0.6 / math.sqrt(365)  # actual volatility 60%; implied 62% so a 4-point discount loses a little
    part_options({c: (walk(days, v), pd.Series(62.0, index=days)) for c in ("BTC", "ETH")}, cash)
    sy = CB.synthetic_panel(60, "2020-01-01", "2026-12-20")
    c = sy["close"] * np.exp(-np.arange(len(sy["close"])) * 0.0016)[:, None]
    d = {"close": c, "qvol": sy["usd_volume"], "funding": c * 0}
    part_ratio(d, cash, {k: walk(pd.date_range("2016-05-20", "2026-12-20", freq="D", tz="UTC"), 0.035) for k in ("BTC", "ETH")})
    p = walk(days, 0.03)
    part_premium({"BTC": pd.DataFrame({"cb": p * (1 + rng.normal(0, 3e-4, len(days))), "bn": p, "t": 1.0})}, cash)
    hh = pd.date_range("2021-01-01", "2024-12-31 23:00", freq="h", tz="UTC")
    H = pd.DataFrame({f"C{i}USDT": 100 * np.exp(np.cumsum(rng.standard_t(3, len(hh)) * 0.006)) for i in range(12)}, index=hh)
    part_cascade(H, pd.DataFrame(True, index=days, columns=H.columns), cash)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", required=True, choices=["options", "ratio", "premium", "cascade", "mix", "smoke"])
    globals()[f"part_{ap.parse_args().part}"]()


if __name__ == "__main__":
    main()
