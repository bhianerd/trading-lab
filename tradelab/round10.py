"""Round 10: recheck rounds 1-9 for errors that could hide a real edge, then test ideas those rounds never tried.

    python -m tradelab.round10 --part trend|bots|cross|intraday|multi|stack|ensemble|nighttrend|uslist
    python -m tradelab.round10 --part smoke      # made-up data, no network: checks the code runs

What the recheck of the code found, and what is rerun here because of it:
  R1. Bitcoin and Ether trend was only ever judged on 2022-26, although free prices start in 2015-16. -> whole grid on
      2016-26, every rule the same as in round 1, longs at ETF cost, shorts at US futures cost, cash earning T-bills.
  R2. Round 5's stock-trend grid used prices without dividends, only from 2015, and counted "days" as calendar days
      (its 200-day average was about 138 trading days). -> rerun on trading days with dividends, from 2000.
  R3. Round 7 charged every crypto bot Coinbase's 0.60% spot fee. US accounts have been able to trade futures at a few
      hundredths of a percent since July 2025. -> same 57 crypto versions at 0.08%, with funding charged.
  R4. The Binance momentum leader: free daily rebalancing, days without prices, one-day price jumps, stock and metal
      contracts in the "coin" universe, and December 2026 (never loaded by any earlier round).
  R5. "US accounts can't short small coins" is out of date: Coinbase lists 24 perpetual-style futures. -> momentum and
      Bitcoin-against-altcoins among the 10 to 30 most traded coins at each date, from 2020.
New ideas (rules fixed here before any result was seen):
  N1. Bitcoin's night premium: own it only from the New York close to the next open (Quantpedia; Falkenstein 2025).
  N2. Intraday breakout with an average-move band (Zarattini, Aziz & Barbon 2024, "Beat the Market"), on Bitcoin and Ether.
  N3. Long Bitcoin, short a basket of the biggest altcoins (altcoin supply grows through unlocks and staking rewards).
  N4. Hedged staked Solana (staking pays about 6-7%, twice Ether's), next to hedged staked Ether.
  N5. Diversified trend following, long and short, across stocks, bonds, metals, commodities, currencies and Bitcoin
      (Moskowitz, Ooi & Pedersen 2012).
  N6. A stack: stocks, N5, Bitcoin trend, N3 and N4 at equal risk, sized to 15% or 20% volatility.
2026 is not a clean test any more (earlier rounds used it), except December for the leader. Nothing is picked on it.
Nothing here connects to an exchange or account, holds keys or places orders.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from . import sweep as S
from .data import binance as B
from .data import coinbase as CB
from .data import universe as U
from .data.http import get_bytes, get_json
from .metrics import stats

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "round10"
PRIOR_TRIALS = 12556 + 13 + 298  # rounds 1-9 plus the friend grid
RF = S.RF
ETF, FUT, ALT = 5.0, 8.0, 12.0   # bps per side: Bitcoin/stock ETFs, US futures on BTC and ETH, US futures on altcoins
PERIODS = {"to_2021": ("2015-01-01", "2021-12-31"), "2022_24": ("2022-01-01", "2024-12-31"),
           "2025": ("2025-01-01", "2025-12-31"), "2026": ("2026-01-01", "2026-12-31")}
# contracts on Binance that are not coins (stocks, funds, metals, energy), plus stablecoins
NOT_COINS = set("XAU XAG XPT XPD PAXG XAUT COPPER NATGAS CL BZ TSLA NVDA AAPL AMZN GOOGL META MSFT COIN MSTR HOOD CRCL PLTR "
                "INTC AMD QQQ SPY EWJ EWY MU SNDK NFLX BABA ORCL AVGO TSM SPCX RKLB USDC BUSD TUSD FDUSD DAI USDE BTCDOM "
                "DEFI FOOTBALL BLUEBIRD ALL".split())
US_LISTED = ["AAVE", "ADA", "AVAX", "BCH", "BNB", "BTC", "DOGE", "DOT", "ENA", "ETH", "HBAR", "HYPE", "LINK", "LTC",
             "NEAR", "ONDO", "PEPE", "SHIB", "SOL", "SUI", "XLM", "XRP", "ZEC"]  # Coinbase US perps seen in round 9


# ----------------------------------------------------------------------------------------------------- shared helpers

def cagr(r: pd.Series, w=None) -> float:
    x = S.window(r, w) if w else r
    x = x.dropna()
    if len(x) < 30:
        return np.nan
    g = float((1 + x).prod())
    return g ** (365 / len(x)) - 1 if g > 0 else -1.0


def summary(r: pd.Series, cash: pd.Series, bench: pd.Series | None = None, start=None) -> dict:
    """Yearly returns per period, worst drop, Sharpe and t-value over T-bills. r and cash are calendar-day returns."""
    r = r.dropna()
    if start:
        r = r[r.index >= pd.Timestamp(start, tz="UTC")]
    c = cash.reindex(r.index).fillna(RF / 365)
    out = {"from": str(r.index[0].date())}
    for k, w in PERIODS.items():
        w = (str(max(pd.Timestamp(w[0], tz="UTC"), r.index[0]).date()), w[1])
        out[k] = cagr(r, w)
        if bench is not None:
            out[f"bench_{k}"] = cagr(bench.reindex(r.index).fillna(0.0), w)
    out["all"] = cagr(r)
    if bench is not None:
        out["bench_all"] = cagr(bench.reindex(r.index).fillna(0.0))
    ex = r - c
    sd = float(ex.std())
    eq = (1 + r).cumprod()
    out["worst_drop"] = float((eq / eq.cummax() - 1).min())
    out["vol"] = sd * math.sqrt(365)
    out["sharpe"] = float(ex.mean() / sd * math.sqrt(365)) if sd > 0 else np.nan
    out["t"] = float(ex.mean() / sd * math.sqrt(len(ex))) if sd > 0 else np.nan
    return out


def to_days(r_td: pd.Series, cash: pd.Series, idle=0.0) -> pd.Series:
    """Trading-day returns on calendar days; `idle` (share of the account in cash) earns T-bills every day."""
    cal = pd.date_range(r_td.index[0], r_td.index[-1], freq="D")
    r = r_td.reindex(cal).fillna(0.0)
    i = idle.reindex(cal).ffill().fillna(0.0) if isinstance(idle, pd.Series) else idle
    return r + i * cash.reindex(cal).ffill().fillna(RF / 365)


def drange(start: str) -> pd.DatetimeIndex:
    return pd.date_range(pd.Timestamp(start, tz="UTC"), pd.Timestamp.now(tz="UTC").normalize(), freq="D")


def tbills(irx: pd.Series, idx) -> pd.Series:
    return (irx.reindex(idx, method="ffill") / 100 / 360).fillna(RF / 365)


def simulate(R: pd.DataFrame, targets: pd.DataFrame, cost_bps, funding: pd.DataFrame | None = None,
             cash: pd.Series | None = None, cash_share=0.0) -> pd.Series:
    """Hold real quantities between rebalances (weights drift), pay for what is traded, longs pay and shorts receive funding.
    targets: weights decided at the close of each date, earning from the next day. cash_share earns T-bills."""
    idx, cols = R.index, list(R.columns)
    X = np.nan_to_num(R.to_numpy(float))
    F = np.zeros_like(X) if funding is None else np.nan_to_num(funding.reindex(index=idx, columns=cols).to_numpy(float))
    C = np.zeros(len(idx)) if cash is None else cash.reindex(idx).fillna(RF / 365).to_numpy()
    cb = np.broadcast_to(np.asarray(cost_bps.reindex(cols) if isinstance(cost_bps, pd.Series) else cost_bps, float), (len(cols),)) / 1e4
    tg = {idx.get_loc(t): w for t, w in zip(targets.index, targets.reindex(columns=cols).fillna(0.0).to_numpy()) if t in idx}
    w, out = np.zeros(len(cols)), np.zeros(len(idx))
    for t in range(len(idx)):
        g = float(w @ X[t] - w @ F[t]) + cash_share * C[t]
        if g <= -0.99:
            out[t] = -1.0
            break
        out[t] = g
        w = w * (1 + X[t]) / (1 + g)
        if t in tg:
            out[t] -= float(np.abs(tg[t] - w) @ cb)
            w = tg[t].copy()
    return pd.Series(out, index=idx)


def save(name: str, rows: list, series: dict | None = None):
    OUT.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(OUT / f"{name}.csv", index=False)
    if series:
        pd.DataFrame(series).round(7).to_csv(OUT / f"{name}_daily.csv.gz")
    with pd.option_context("display.width", 250, "display.max_columns", 40, "display.max_rows", 400, "display.float_format", "{:.3f}".format):
        print(f"\n== {name} ==\n{df.to_string()}", flush=True)
    return df


def yahoo(sym):
    from .round7 import yahoo_ohlc
    return yahoo_ohlc(sym)


# ------------------------------------------------------------------------------------- R1 and R2: trend, longer history

def crypto_trend_rows(px: dict, fund: dict, cash: pd.Series):
    """Round 1's trend grid (unlevered) on each coin's full history. Weights known at a close earn from the next day."""
    sigs = ([("sma", n, None) for n in (10, 20, 30, 50, 75, 100, 150, 200)]
            + [("dual", f, s) for f in (5, 10, 20, 50) for s in (50, 100, 200) if f < s]
            + [("donchian", n, None) for n in (10, 20, 40, 55, 100)]
            + [("tsmom", n, None) for n in (7, 14, 30, 60, 90, 180)])
    rows, series = [], {}

    def run(c, pos, f):
        ret = c.pct_change(fill_method=None).fillna(0.0)
        h = pos.shift(1).fillna(0.0)
        lo, sh = h.clip(lower=0), (-h).clip(lower=0)
        tl, ts = pos.clip(lower=0).diff().abs().fillna(0.0), (-pos).clip(lower=0).diff().abs().fillna(0.0)
        k = cash.reindex(c.index).fillna(RF / 365)
        # longs: a Bitcoin ETF (0.25% a year); shorts: US futures, receiving funding where history exists (2020 on, Binance's)
        return (lo * (ret - 0.0025 / 365) - sh * ret + sh * f.reindex(c.index).fillna(0.0)
                + (1 - lo) * k - (tl * ETF + ts * FUT) / 1e4), h

    for coin, c in px.items():
        c = c.dropna()
        ret = c.pct_change(fill_method=None).fillna(0.0)
        k = cash.reindex(c.index).fillna(RF / 365)
        start = str((c.index[0] + pd.Timedelta(days=201)).date())
        f = fund.get(coin, pd.Series(dtype=float))
        for (kind, a, b), short, vt in itertools.product(sigs, (False, True), (None, 0.4)):
            pos = S.trend_signal(c, kind, a, b, short)
            if vt:
                pos = pos * (vt / (ret.rolling(30, min_periods=20).std() * math.sqrt(365))).clip(upper=1.0).fillna(0.0)
            r, h = run(c, pos, f)
            e = h[h.index >= start].mean()
            rows.append({"coin": coin, "rule": f"{kind} {a}{'/' + str(b) if b else ''}", "side": "long_short" if short else "long",
                         "vol_target": vt or 0, "avg_position": float(e), **summary(r, cash, e * ret + (1 - e) * k, start)})
        for short in (False, True):  # no choice of lookback at all: the average of the five round-1 averages, checked weekly
            pos = sum(S.trend_signal(c, "sma", n, None, short) for n in (20, 50, 100, 150, 200)) / 5
            pos = pos.resample("W-SUN").last().reindex(c.index).ffill().fillna(0.0)
            r, h = run(c, pos, f)
            e = h[h.index >= start].mean()
            nm = f"{coin} blend of 5 averages, weekly, {'long/short' if short else 'long/cash'}"
            series[nm] = r[r.index >= start]
            rows.append({"coin": coin, "rule": "blend weekly", "side": "long_short" if short else "long", "vol_target": 0,
                         "avg_position": float(e), **summary(r, cash, e * ret + (1 - e) * k, start)})
    return rows, series


def stock_trend_rows(etf: dict, cash_td: pd.Series, cash: pd.Series):
    """Round 5's grid on trading days with dividends. Leverage: the real 2x/3x fund once it exists, before that the index
    times L, less borrowing at T-bills + 0.5% and a 0.95% fee."""
    rows, series = [], {}
    funds = {"QQQ": {2: "QLD", 3: "TQQQ"}, "SPY": {2: "SSO", 3: "UPRO"}}
    for base in ("QQQ", "SPY"):
        c = etf[base]["close"]
        ret = c.pct_change(fill_method=None).fillna(0.0)
        days = pd.Series(c.index, index=c.index).diff().dt.days.fillna(1)
        k = cash_td.reindex(c.index).ffill() * days
        for L in (1, 2, 3):
            syn = L * ret - (L - 1) * (k + 0.005 / 365 * days) - (0.0095 / 365 * days if L > 1 else 0.0)
            real = etf.get(funds[base].get(L), pd.DataFrame({"close": pd.Series(dtype=float)}))["close"].pct_change(fill_method=None)
            lr = real.reindex(c.index).combine_first(syn) if L > 1 else ret
            for n, band, chk in itertools.product((50, 100, 150, 200), (0.0, 0.02), ("D", "W")):
                m = c.rolling(n, min_periods=n).mean()
                st = pd.Series(np.nan, index=c.index)
                st[c > m * (1 + band)], st[c < m * (1 - band)] = 1.0, 0.0
                st = st.ffill().fillna(0.0)
                if chk == "W":
                    last = pd.Series(c.index.isocalendar().week.to_numpy(), index=c.index)
                    st = st.where(last != last.shift(-1)).ffill().fillna(0.0)
                h = st.shift(1).fillna(0.0)
                r = h * lr - st.diff().abs().fillna(0.0) * ETF / 1e4
                r = to_days(r, cash, 1 - h)
                e = float(h[h.index >= "2000-01-01"].mean()) * L  # same average exposure held all the time
                b = e * ret - max(e - 1, 0) * (k + 0.005 / 365 * days)
                b = to_days(b, cash, max(1 - e, 0))
                rows.append({"index": base, "L": L, "n": n, "band": band, "check": chk, "avg_exposure": e,
                             **{("to_2021" if q == "to_2021" else q): v for q, v in summary(r, cash, b, "2000-01-01").items()},
                             "2000_2021": cagr(r, ("2000-01-01", "2021-12-31")), "bench_2000_2021": cagr(b, ("2000-01-01", "2021-12-31")),
                             "bench_worst_drop": float(((1 + b[b.index >= "2000-01-01"]).cumprod() / (1 + b[b.index >= "2000-01-01"]).cumprod().cummax() - 1).min())})
    return rows, series


def part_trend(px=None, fund=None, etf=None):
    end = pd.Timestamp.now(tz="UTC").normalize()
    if px is None:
        px = {"BTC": CB.candles("BTC-USD", "2015-07-20", f"{end:%Y-%m-%d}")["close"], "ETH": CB.candles("ETH-USD", "2016-05-20", f"{end:%Y-%m-%d}")["close"]}
        fund = {}
        for c in px:
            f = B.funding(f"{c}USDT", "2020-01", B.today_month())
            fund[c] = f.groupby(f.index.floor("D")).sum()
        etf = {t: yahoo(t) for t in ("QQQ", "QLD", "TQQQ", "SPY", "SSO", "UPRO", "^IRX")}
    irx = etf["^IRX"]["close"]
    cash = tbills(irx, drange("1999-01-01"))
    a, sa = crypto_trend_rows(px, fund, cash)
    save("crypto_trend", a, sa)
    b, _ = stock_trend_rows(etf, tbills(irx, etf["SPY"].index), cash)
    save("stock_trend", b)


# ------------------------------------------------------------------------------- R3: public crypto bots at futures cost

def part_bots():
    from . import round7 as R7
    end = pd.Timestamp.now(tz="UTC").normalize()
    d = {"hourly": {}, "etf": {}}
    for c in R7.COINS:
        h = R7.R6.coinbase_hourly(c, "2017-06-01", f"{end:%Y-%m-%d}")
        d["hourly"][c] = h[h["volume"] > 0]
    irx = yahoo("^IRX")["close"]
    d["idx"] = drange("2004-01-01")
    d["cash"] = tbills(irx, d["idx"])
    R7.CRYPTO_FEE = FUT / 1e4
    rows = R7.crypto_strategies(d)
    fund = {}
    for c in R7.COINS:
        f = B.funding(c.replace("-USD", "USDT"), "2020-01", B.today_month())
        fund[f"Coinbase {c}"] = f.groupby(f.index.floor("D")).sum()
    fixed = []
    for name, src, file, label, r, expo, n in rows:  # longs in futures pay funding; before 2020 assume 10% a year
        f = fund[label].reindex(r.index)
        f = f.where(f.notna(), 0.10 / 365)
        fixed.append((name, src, file, label, r - expo.reindex(r.index).fillna(0.0) * f, expo, n))
    df, _ = R7.evaluate(d, fixed)
    cols = ["strategy", "market", "trades", "time_in_market_2022_25", "per_year_early", "matched_per_year_early", "per_year_2022_24",
            "per_year_2025", "per_year_2026", "per_year_2022_25", "matched_per_year_2022_25", "worst_drop_2022_25", "sharpe_2022_25", "held_up"]
    save("bots_futures_cost", df[cols].to_dict("records"))


# --------------------------------------------------------------------- R4, R5, N3, N4: many coins, from Binance's archive

def december(symbols, close, qvol):
    """December 2026 from the daily files (the monthly file does not exist yet)."""
    last = close.index[-1]
    days = [t for t in pd.date_range(last + pd.Timedelta(days=1), pd.Timestamp.now(tz="UTC").normalize() - pd.Timedelta(days=1), freq="D")]
    urls = {(s, t): f"{B.BASE}/futures/um/daily/klines/{s}/1d/{s}-1d-{t:%Y-%m-%d}.zip" for s in symbols for t in days}
    blobs = B._fetch_all(list(urls.values()))
    C, Q = pd.DataFrame(np.nan, index=days, columns=close.columns), pd.DataFrame(np.nan, index=days, columns=close.columns)
    for (s, t), b in zip(urls, blobs):
        if b:
            df = B._read_zip_csv(b, B.KLINE_COLS)
            df.columns = B.KLINE_COLS[: df.shape[1]]
            C.loc[t, s], Q.loc[t, s] = float(df["close"].iloc[0]), float(df["quote_volume"].iloc[0])
    got = C.notna().any(axis=1)
    return pd.concat([close, C[got]]), pd.concat([qvol, Q[got]])


def load_cross():
    syms = U.list_um_symbols()
    pan = U.panel(syms, "2020-01", B.today_month())
    close, qvol = pan["close"], pan["qvol"]
    dv = qvol.rolling(30, min_periods=20).mean()
    ever = dv.rank(axis=1, ascending=False).le(150).any()
    close, qvol = close[ever[ever].index], qvol[ever[ever].index]
    live = dv[close.columns].iloc[-1].rank(ascending=False)
    close, qvol = december(list(live[live <= 150].index), close, qvol)
    funding = U.funding_panel(list(close.columns), "2020-01", B.today_month(), close.index).reindex(columns=close.columns)
    print("coins", close.shape, "last day", close.index[-1], "funding to", funding.dropna(how="all").index[-1])
    return {"close": close, "qvol": qvol, "funding": funding.fillna(0.0)}


def load_us(start="2019-01-01"):
    """What a US account could plausibly short, without hindsight: Coinbase's own prices and dollar volumes, every coin it has
    listed (delisted ones too), and only once a coin has traded there for a year. Binance's most traded list, used at first,
    is full of thin new coins in 2025-26 that no US futures venue lists. Funding is Binance's for the same coin."""
    end = pd.Timestamp.now(tz="UTC").normalize() - pd.Timedelta(days=1)
    p = CB.panel(start, f"{end:%Y-%m-%d}")
    close, vol = p["close"], p["usd_volume"]
    dv = vol.rolling(30, min_periods=20).mean()
    ever = dv.rank(axis=1, ascending=False).le(45).any()
    close, vol = close[ever[ever].index], vol[ever[ever].index]
    F = {}
    for c in close.columns:
        for s in (c, f"1000{c}"):
            f = B.funding(s, "2020-01", B.today_month())
            if len(f):
                F[c] = f.groupby(f.index.floor("D")).sum()
                break
    funding = pd.DataFrame(F).reindex(index=close.index, columns=close.columns).fillna(0.0)
    print("Coinbase universe", close.shape, "with funding", len(F), "last day", close.index[-1])
    return {"close": close, "qvol": vol, "funding": funding, "min_age": 365}


def is_coin(s: str) -> bool:
    b = s[:-4]
    return b not in NOT_COINS and b.replace("1000", "") not in NOT_COINS


def leader(d, exclude_non_coins=False, fill_gaps=False, drift=False):
    from . import round2 as R2
    dd = dict(d)
    if exclude_non_coins:
        keep = [c for c in d["close"].columns if is_coin(c)]
        dd = {k: d[k][keep] for k in ("close", "qvol", "funding")}
    if fill_gaps:
        c = dd["close"]
        dd["close"] = c.ffill().where(c.bfill().notna())
    W, R = R2.leader_weights(dd)
    if drift:
        rk = R.reindex(columns=dd["close"].columns)
        cost = (5.0 + rk.apply(lambda x: S.multicoin._slip_bps(x), axis=1)).mean().fillna(30.0)
        return simulate(dd["close"].pct_change(fill_method=None), W, cost, dd["funding"]), W, dd
    return S._run_weights(dd, W, R), W, dd


def leader_checks(d, cash):
    rows = []
    for nm, kw in {"as in round 1": {}, "without stock and metal contracts": {"exclude_non_coins": True},
                   "missing days filled": {"fill_gaps": True}, "weights drift between rebalances": {"drift": True},
                   "all three": {"exclude_non_coins": True, "fill_gaps": True, "drift": True}}.items():
        r, W, dd = leader(d, **kw)
        rows.append({"version": nm, **summary(r, cash, start="2022-01-01"), "jan_nov_2026": float((1 + S.window(r, ("2026-01-01", "2026-11-30"))).prod() - 1),
                     "december_2026": float((1 + S.window(r, ("2026-12-01", "2026-12-31"))).prod() - 1)})
    r, W, dd = leader(d)
    held = W.reindex(dd["close"].index).ffill().shift(1).fillna(0.0)
    ret = dd["close"].pct_change(fill_method=None)
    con = (held * ret)[lambda x: x.index >= "2022-01-01"].stack()
    con = con[con != 0]
    big = con[(ret.stack().reindex(con.index).abs() > 0.6)]
    j = [{"kind": "daily move over 60% while held", "day": str(i[0].date()), "coin": i[1], "move": float(ret.at[i[0], i[1]]), "contribution": float(v)} for i, v in big.items()]
    a = con.groupby([con.index.get_level_values(0).year, con.index.get_level_values(1)]).sum()
    for y in sorted(set(a.index.get_level_values(0))):
        for c, v in a.loc[y].sort_values(key=np.abs, ascending=False).head(6).items():
            j.append({"kind": f"biggest contributors {y}", "day": "", "coin": c, "move": np.nan, "contribution": float(v)})
    nc = [c for c in W.columns if (W[c] != 0).any() and not is_coin(c)]
    gap = int(((held != 0) & dd["close"].isna()).loc["2022-01-01":].to_numpy().sum())
    j.append({"kind": f"held contracts that are not coins: {', '.join(nc) or 'none'}", "day": "", "coin": "", "move": np.nan, "contribution": float(con[con.index.get_level_values(1).isin(nc)].sum()) if nc else 0.0})
    j.append({"kind": "coin-days held with no price (2022 on)", "day": "", "coin": "", "move": gap, "contribution": np.nan})
    save("leader_checks", rows, {"leader": r})
    save("leader_detail", j)


def point_in_time(d, n):
    """Rank of each real coin by its 30-day average dollar volume, using data up to that close; at least 60 days old."""
    keep = [c for c in d["close"].columns if is_coin(c)]
    close = d["close"][keep]
    dv = d["qvol"][keep].rolling(30, min_periods=20).mean()
    ok = close.notna() & (close.notna().cumsum() >= d.get("min_age", 60)) & (dv > 0)
    return close, dv.where(ok).rank(axis=1, ascending=False)


def btc_vs_alts(d, n, weight, which, freq="ME", lag=0, legs=0.75, listed=None):
    """0.75 long Bitcoin (ETF), 0.75 short an equal basket of the n most traded altcoins (US futures); 0.25 in cash."""
    close, rk = point_in_time(d, n)
    if listed:
        cols = [c for c in close.columns if c[:-4].replace("1000", "") in listed]
        close, rk = close[cols], rk[cols].rank(axis=1)
    ret = close.pct_change(fill_method=None)
    b = ret["BTCUSDT"]
    beta = (ret.rolling(90, min_periods=45).cov(b)).div(b.rolling(90, min_periods=45).var(), axis=0).clip(0.5, 2.5)
    mom = close / close.shift(56) - 1
    rk2 = rk.drop(columns=["BTCUSDT"]).rank(axis=1)
    dates = close.resample(freq).last().index.intersection(close.index)
    W = pd.DataFrame(0.0, index=dates, columns=close.columns)
    for t in dates:
        x = rk2.loc[t]
        pick = list(x[x <= n].index)
        if len(pick) < min(n, 8) * 0.8:
            continue
        if which == "weak":  # only the weaker half by 56-day return
            m = mom.loc[t, pick].dropna().sort_values()
            pick = list(m.index[: max(len(m) // 2, 1)])
        s = legs
        if weight == "beta":  # shorts sized so that Bitcoin's own moves cancel
            s = legs / float(beta.loc[t, pick].fillna(1.2).mean())
        W.loc[t, pick] = -s / len(pick)
        W.loc[t, "BTCUSDT"] = legs
    if lag:
        W.index = W.index + pd.Timedelta(days=lag)
    F = d["funding"].reindex(columns=close.columns).copy()
    F["BTCUSDT"] = 0.0025 / 365
    cost = pd.Series(ALT, index=close.columns)
    cost["BTCUSDT"] = ETF
    return ret, W, F, cost


def alt_rows(d, cash):
    rows, series = [], {}

    def live(r, W):
        on = W.index[(W != 0).any(axis=1)]
        return r[r.index > on[0]] if len(on) else r

    for n, w, which in itertools.product((10, 20, 30), ("dollar", "beta"), ("all", "weak")):
        ret, W, F, cost = btc_vs_alts(d, n, w, which)
        r = simulate(ret, W, cost, F, cash, 0.25)
        first = W.index[(W != 0).any(axis=1)][0]
        nm = f"long Bitcoin, short {'weaker half of ' if which == 'weak' else ''}top {n} altcoins, {w}-matched"
        series[nm] = r[r.index > first]
        rows.append({"rule": nm, "n": n, "weight": w, "which": which, **summary(series[nm], cash)})
    base = dict(n=20, weight="beta", which="all")
    for nm, kw, mult in (("traded one day late", {"lag": 1}, 1), ("weekly instead of monthly", {"freq": "W-MON"}, 1), ("three times the trading cost", {}, 3)):
        ret, W, F, cost = btc_vs_alts(d, **{**base, **kw})
        r = simulate(ret, W, cost * mult, F, cash, 0.25)
        rows.append({"rule": f"check on top 20, beta-matched, all: {nm}", **summary(live(r, W), cash)})
    ret, W, F, cost = btc_vs_alts(d, **base)
    r = simulate(ret, W, cost, F * 0 + 0.0, cash, 0.25)
    rows.append({"rule": "check on top 20, beta-matched, all: no funding counted", **summary(live(r, W), cash)})
    ret, W, F, cost = btc_vs_alts(d, **{**base, "listed": US_LISTED})
    r = simulate(ret, W, cost, F, cash, 0.25)
    rows.append({"rule": "only coins with a Coinbase US future today (hindsight: today's list)", **summary(live(r, W), cash)})
    for days in (7, 14, 21):  # other monthly rebalance days
        close, _ = point_in_time(d, 20)
        ret, W, F, cost = btc_vs_alts(d, 20, "beta", "all", freq="D")
        W = W[W.index.day == days]
        r = simulate(ret, W, cost, F, cash, 0.25)
        rows.append({"rule": f"check on top 20, beta-matched, all: rebalanced on day {days}", **summary(live(r, W), cash)})
    return rows, series


# coins a US account can short today: Coinbase (public product list), Kraken (support.kraken.com/articles/us-perpetual-futures)
# and Kalshi (kalshi.com/perps/categories/crypto), read Dec 31, 2026
US_SHORTABLE = sorted(set(US_LISTED) | set("BTC AAVE AVAX BCH ADA LINK DOGE ETH HBAR LTC DOT SHIB SOL XLM XTZ XRP".split())
                      | set("BTC ETH ZEC XRP SOL WLD DOGE VVV NEAR HYPE BCH UNI SHIB BNB ADA LTC LINK SUI AAVE".split()))


def us_momentum_rows(d, cash, listed=None):
    """Long the strongest and short the weakest of the 25 most traded coins at each date, at US futures cost.
    listed: use this fixed list of coins instead (today's list on past years is hindsight)."""
    rows, series = [], {}
    close, rk = point_in_time(d, 25)
    if listed:
        cols = [c for c in close.columns if c[:-4].removeprefix("1000") in listed]
        close, rk = close[cols], rk[cols].where(rk[cols].isna(), 1.0)
    ret = close.pct_change(fill_method=None)
    F = d["funding"].reindex(columns=close.columns)
    cost = pd.Series(ALT, index=close.columns)
    cost[["BTCUSDT", "ETHUSDT"]] = FUT
    scale = S.multicoin.btc_trend_scale(close["BTCUSDT"])
    for lb, freq, q, sc in itertools.product((28, 56, 90), ("W-MON", "ME"), (0.2, 0.33), ("none", "btc")):
        mom = close.shift(1) / close.shift(1 + lb) - 1
        dates = close.resample(freq).last().index.intersection(close.index)
        W = pd.DataFrame(0.0, index=dates, columns=close.columns)
        for t in dates:
            x = rk.loc[t]
            m = mom.loc[t, x[x <= 25].index].dropna().sort_values()
            if len(m) < 15:
                continue
            k = max(int(round(len(m) * q)), 1)
            e = float(scale.get(t, 0.0)) if sc == "btc" else 1.0
            W.loc[t, m.index[-k:]], W.loc[t, m.index[:k]] = 0.75 * e / k, -0.75 * e / k
        r = simulate(ret, W, cost, F, cash, 0.75)
        r = r[r.index > W.index[(W != 0).any(axis=1)][0]]
        nm = f"top-25 long/short momentum, {lb} days, {'weekly' if freq == 'W-MON' else 'monthly'}, {int(q * 100)}% each side, {'scaled by Bitcoin trend' if sc == 'btc' else 'always on'}"
        series[nm] = r
        rows.append({"rule": nm, "lookback": lb, "freq": freq, "q": q, "scale": sc, **summary(r, cash)})
    return rows, series


def part_uslist(d=None, cash=None):
    """Long-short momentum and the whole trend grid on coins a US account could short: the 15 or 25 most traded on Coinbase
    at each date (listed at least a year), next to today's 27 shortable coins, which is hindsight for past years."""
    if d is None:
        cash, d = tbills(yahoo("^IRX")["close"], drange("2015-01-01")), load_us()
    rows, series, W5 = [], {}, ("2022-01-01", "2026-12-31")
    close, rk = point_in_time(d, 25)
    cols = [c for c in close.columns if c[:-4].removeprefix("1000") in US_SHORTABLE]
    print("today's US list found:", len(cols), cols)
    for y in ("2021-01-31", "2023-01-31", "2025-01-31", "2026-11-30"):
        t = pd.Timestamp(y, tz="UTC")
        if t in rk.index:
            print("top 25 on", y, [c[:-4] for c in rk.loc[t].nsmallest(25).index])
    for lab, lst in (("25 most traded on Coinbase at each date", None), ("today's US list (hindsight)", US_SHORTABLE)):
        a, sr = us_momentum_rows(d, cash, lst)
        for x in a:
            rows.append({"universe": lab, "kind": "momentum", **x, "2022_26": cagr(sr[x["rule"]], W5)})
        use = cols if lst else [c for c in close.columns if (rk[c] <= 25).any()]
        mem = (close[use].notna() & (close[use].notna().cumsum() >= 60)) if lst else (rk[use] <= 25)
        month = pd.Series(close.index.strftime("%Y%m"), index=close.index)
        mem = mem.where(month != month.shift()).ffill().fillna(False).astype(bool)
        pos = pd.DataFrame({c: grid_average(close[c], True) for c in use}).reindex(close.index).fillna(0.0).where(mem, 0.0)
        w = pos.div(mem.sum(axis=1).clip(lower=5), axis=0)
        sets = {"all 24 momentum versions at once": pd.DataFrame(sr).mean(axis=1)}
        for scale in (1.0, 2.0):
            sets[f"whole trend grid, long and short{', sized up 2x' if scale > 1 else ''}"] = simulate(
                close[use].pct_change(fill_method=None), w * scale, ALT, d["funding"].reindex(columns=use), cash, 0.75)
        for k, r in sets.items():
            r = r[r.index >= "2020-10-01"]
            q, p20 = bootstrap(S.window(r, W5))
            series[f"{lab}: {k}"] = r
            rows.append({"universe": lab, "kind": k, **summary(r, cash), "2022_26": cagr(r, W5), "boot5_2022_26": q[0], "boot95_2022_26": q[2], "chance_20pct": p20})
    save("us_list", rows, series)


def staking_history() -> dict:
    """Yearly staking yields in percent from DefiLlama's public yields API: Lido (Ether) and Jito (Solana)."""
    from .round4 import staking_apr
    out = {}
    try:
        out["ETH"] = staking_apr()
    except Exception as e:  # noqa: BLE001
        print("ETH staking unavailable:", e)
    try:
        pools = get_json("https://yields.llama.fi/pools", cache=False)["data"]
        c = [p for p in pools if p.get("chain") == "Solana" and p.get("symbol", "").upper() == "JITOSOL" and "jito" in p.get("project", "")]
        c = sorted(c, key=lambda p: -(p.get("tvlUsd") or 0))
        js = get_json(f"https://yields.llama.fi/chart/{c[0]['pool']}", cache=False)
        x = pd.DataFrame(js["data"])
        out["SOL"] = pd.Series(x["apy"].astype(float).values, index=pd.to_datetime(x["timestamp"], utc=True)).resample("1D").last().ffill()
        print("SOL staking from", out["SOL"].index[0], out["SOL"].describe().to_dict())
    except Exception as e:  # noqa: BLE001
        print("SOL staking unavailable:", e)
    return out


def carry_rows(d, cash, stake, spot):
    """Hold the staked coin, short the same amount in futures. Price gap between spot and future is counted day by day."""
    rows, series = [], {}
    for coin, default in (("ETH", 3.0), ("SOL", 6.0)):
        s, p = spot[coin], d["close"][f"{coin}USDT"]
        x = pd.concat({"s": s, "p": p}, axis=1).dropna()
        f = d["funding"][f"{coin}USDT"].reindex(x.index).fillna(0.0)
        y = stake.get(coin, pd.Series(dtype=float))
        y = (y.reindex(x.index, method="ffill") if len(y) else pd.Series(np.nan, index=x.index)).fillna(default).clip(0, 12)
        k = cash.reindex(x.index).fillna(RF / 365)
        for com in (0.0, 0.25):
            m = 1 / 3
            gap = x.s.pct_change().fillna(0.0) - x.p.pct_change().fillna(0.0)
            r = (gap + f + y / 100 / 365 * (1 - com) + m * k) / (1 + m)
            nm = f"hedged staked {'Ether' if coin == 'ETH' else 'Solana'}, {int(com * 100)}% staking commission"
            series[nm] = r
            rows.append({"rule": nm, "avg_funding_per_year": float(f.mean() * 365), "avg_staking": float(y.mean()), **summary(r, cash),
                         "funding_2025": float(S.window(f, PERIODS["2025"]).mean() * 365), "funding_2026": float(S.window(f, PERIODS["2026"]).mean() * 365)})
    return rows, series


def part_usalts():
    """Long Bitcoin, short altcoins again, on coins a US account could plausibly short at each date."""
    cash, d = tbills(yahoo("^IRX")["close"], drange("2015-01-01")), load_us()
    a, sa = alt_rows(d, cash)
    save("btc_vs_alts_us", a, sa)


def part_cross():
    end = pd.Timestamp.now(tz="UTC").normalize()
    cash = tbills(yahoo("^IRX")["close"], drange("2015-01-01"))
    d = load_cross()
    leader_checks(d, cash)
    a, sa = alt_rows(d, cash)
    save("btc_vs_alts", a, sa)
    b, sb = us_momentum_rows(d, cash)
    save("us_momentum", b, sb)
    spot = {c: B.klines(f"{c}USDT", "1d", "2020-08", B.today_month())["close"] for c in ("ETH", "SOL")}
    c, sc = carry_rows(d, cash, staking_history(), spot)
    save("staked_carry", c, sc)


# ------------------------------------------------------------------------------------------- N1 and N2: inside the day

def ny_grid(k: pd.DataFrame, days):
    """Half-hour opening prices by New York date and time."""
    x = k.copy()
    ny = x.index.tz_convert("America/New_York")
    x["d"], x["t"] = ny.strftime("%Y-%m-%d"), ny.strftime("%H:%M")
    P = x.pivot_table(index="d", columns="t", values="open", aggfunc="first")
    V = x.pivot_table(index="d", columns="t", values="volume", aggfunc="sum")
    Q = x.pivot_table(index="d", columns="t", values="quote_volume", aggfunc="sum")
    keep = P.index.intersection([str(t.date()) for t in days])
    return P.loc[keep], V.loc[keep], Q.loc[keep]


def ts(ix):
    return pd.to_datetime(ix, utc=True)


def night_rows(coin, k, days, cash):
    P, _, _ = ny_grid(k, days)
    o, c = P["09:30"], P["16:00"]
    night, day = (o / c.shift(1) - 1), (c / o - 1)
    wk = pd.Series(pd.to_datetime(P.index).dayofweek, index=P.index)
    up = (c > c.rolling(50, min_periods=50).mean()).shift(1).fillna(False).astype(bool)
    hold = c / c.shift(1) - 1
    e = 2.0 / 1e4  # half the spread of IBIT or ETHA, each side
    rules = {"own it only at night (New York close to open)": night - 2 * e, "own it only during New York hours": day - 2 * e,
             "own it only over weekends (Friday close to Monday open)": (night - 2 * e).where(wk == 0, 0.0),
             "own it at night, only above its 50-day average": (night - 2 * e).where(up, 0.0),
             "own it at night, short it during New York hours": night - day - 4 * e,
             "hold it all the time": hold}
    rows, series = [], {}
    for nm, r in rules.items():
        r = r.dropna()
        r.index = ts(r.index)
        q = to_days(r, cash, 0.0)
        series[f"{coin}: {nm}"] = q
        s = summary(q, cash)
        rows.append({"coin": coin, "rule": nm, "avg_bps_a_day": float(r.mean() * 1e4), **s})
    return rows, series


def noise_rows(coin, k, days, cash, cost=5.0):
    rows, series = [], {}
    for anchor in ("New York session", "24-hour UTC day"):
        if anchor.startswith("New"):
            P, V, Q = ny_grid(k, days)
            cols = [f"{h:02d}:{m:02d}" for h in range(9, 17) for m in (0, 30) if (h, m) >= (9, 30) and (h, m) <= (16, 0)]
            P, V, Q = P[cols].dropna(), V[cols[:-1]].reindex(P[cols].dropna().index), Q[cols[:-1]].reindex(P[cols].dropna().index)
            A = P.to_numpy()
            prev = np.r_[A[0, 0], A[:-1, -1]]
        else:
            x = k.copy()
            x["d"], x["t"] = x.index.strftime("%Y-%m-%d"), x.index.strftime("%H:%M")
            P = x.pivot_table(index="d", columns="t", values="open", aggfunc="first")
            V = x.pivot_table(index="d", columns="t", values="volume", aggfunc="sum").reindex(P.index)
            Q = x.pivot_table(index="d", columns="t", values="quote_volume", aggfunc="sum").reindex(P.index)
            half = [f"{h:02d}:{m:02d}" for h in range(24) for m in (0, 30)]  # Binance outages left a few odd start times
            P, V, Q = P[half], V[half], Q[half]
            P["end"] = P["00:00"].shift(-1)
            P = P.dropna()
            V, Q = V.loc[P.index], Q.loc[P.index]
            A = P.to_numpy()
            prev = A[:, 0]
        op = A[:, [0]]
        mv = pd.DataFrame(np.abs(A / op - 1), index=P.index)
        sig = mv.rolling(14, min_periods=14).mean().shift(1).to_numpy()  # average move by this time of day, last 14 days
        ub = np.maximum(op[:, 0], prev)[:, None] * (1 + sig)
        lb = np.minimum(op[:, 0], prev)[:, None] * (1 - sig)
        vw = np.c_[A[:, 0], Q.fillna(0).to_numpy().cumsum(1) / np.maximum(V.fillna(0).to_numpy().cumsum(1), 1e-12)][:, : A.shape[1]]
        for side in ("long_short", "long"):
            pos = np.where((A > ub) & (A > vw), 1.0, np.where((A < lb) & (A < vw), -1.0, 0.0))[:, :-1]
            pos[:, 0] = 0.0
            if side == "long":
                pos = np.maximum(pos, 0.0)
            seg = A[:, 1:] / A[:, :-1] - 1
            turn = np.abs(np.diff(np.c_[np.zeros(len(pos)), pos, np.zeros(len(pos))], axis=1)).sum(1)
            for cb in (cost, 0.0):
                r = pd.Series((pos * seg).sum(1) - turn * cb / 1e4, index=ts(P.index))
                q = to_days(r, cash, 0.75)
                nm = f"{coin}: breakout from the average-move band, {anchor}, {'long and short' if side == 'long_short' else 'long only'}" + ("" if cb else " (no costs)")
                if cb:
                    series[nm] = q
                rows.append({"coin": coin, "rule": nm, "trades_a_day": float(turn.mean()), **summary(q, cash)})
    P, _, _ = ny_grid(k, days)
    first, last = P["10:00"] / P["16:00"].shift(1) - 1, P["16:00"] / P["15:30"] - 1
    for cb in (cost, 0.0):
        r = (np.sign(first) * last - 2 * cb / 1e4).dropna()
        r.index = ts(r.index)
        rows.append({"coin": coin, "rule": f"{coin}: last half hour follows the first (New York)" + ("" if cb else " (no costs)"), "trades_a_day": 2.0,
                     **summary(to_days(r, cash, 0.75), cash)})
    return rows, series


def part_intraday():
    end = pd.Timestamp.now(tz="UTC").normalize()
    spy = yahoo("SPY")
    cash = tbills(yahoo("^IRX")["close"], drange("2015-01-01"))
    n, sn, z, sz = [], {}, [], {}
    for coin in ("BTC", "ETH"):
        k = B.klines(f"{coin}USDT", "30m", "2017-08", B.today_month())
        a, sa = night_rows(coin, k, spy.index, cash)
        b, sb = noise_rows(coin, k, spy.index, cash)
        n, z = n + a, z + b
        sn.update(sa)
        sz.update(sb)
    for t in ("IBIT", "ETHA"):  # the real funds, from their own opening and closing prices
        p = yahoo(t)
        r = (p["open"] / p["close"].shift(1) - 1).dropna()
        for nm, x in (("own it only at night", r - 4e-4), ("own it only during New York hours", (p["close"] / p["open"] - 1).dropna() - 4e-4), ("hold it all the time", p["close"].pct_change(fill_method=None).dropna())):
            n.append({"coin": t, "rule": nm, "avg_bps_a_day": float(x.mean() * 1e4), **summary(to_days(x, cash), cash)})
    save("night", n, sn)
    save("breakout", z, sz)


# ------------------------------------------------------------------------------------- N5: trend across many markets

MARKETS = ["SPY", "EFA", "EEM", "IEF", "TLT", "GLD", "SLV", "DBC", "USO", "UUP", "FXE", "FXY", "VNQ"]


def diversified(P: pd.DataFrame, cash_td: pd.Series, short: bool, target: float, lookbacks=(21, 63, 252), lag=1, cost=ETF, cap=4.0, freq="W"):
    """Average sign of the 1-, 3- and 12-month return per market, equal risk per market, whole book sized to `target`
    volatility from its own trailing covariance. Positions are funded like futures: account cash earns T-bills,
    and holding more than the account borrows at T-bills + 0.5%. Short positions pay 0.5% a year to borrow."""
    ret = P.pct_change(fill_method=None)
    days = pd.Series(P.index, index=P.index).diff().dt.days.fillna(1)
    k = cash_td.reindex(P.index).ffill() * days
    sig = sum(np.sign(P / P.shift(n) - 1) for n in lookbacks) / len(lookbacks)
    if not short:
        sig = sig.clip(lower=0)
    vol = ret.ewm(halflife=30, min_periods=60).std() * math.sqrt(252)
    raw = (sig / vol).where(vol > 0.01).fillna(0.0)
    raw = raw.div((1 / vol).where(sig.notna()).sum(axis=1).replace(0, np.nan), axis=0).fillna(0.0)
    X = ret.fillna(0.0)
    book = (raw.shift(1) * X).sum(axis=1)
    # size the book by what today's weights would have done over the last 126 days (no future data)
    A, W = X.to_numpy(), raw.to_numpy()
    lev = np.zeros(len(P))
    for t in range(260, len(P)):
        h = A[t - 125: t + 1] @ W[t]
        s = h.std() * math.sqrt(252)
        lev[t] = min(target / s, cap / max(np.abs(W[t]).sum(), 1e-9)) if s > 0 else 0.0
    del book
    w = raw.mul(lev, axis=0)
    if freq == "W":
        wk = pd.Series(P.index.isocalendar().week.to_numpy(), index=P.index)
        w = w.where(wk != wk.shift(-1)).ffill().fillna(0.0)
    h = w.shift(lag).fillna(0.0)
    gross_l, gross_s = h.clip(lower=0).sum(axis=1), (-h.clip(upper=0)).sum(axis=1)
    r = k + (h * X.sub(k, axis=0)).sum(axis=1) - gross_s * 0.005 / 365 * days - (gross_l - 1).clip(lower=0) * 0.005 / 365 * days
    r = r - w.diff().abs().sum(axis=1).fillna(0.0) * cost / 1e4
    return r, h


def part_multi(P=None, irx=None):
    end = pd.Timestamp.now(tz="UTC").normalize()
    if P is None:
        P = pd.DataFrame({t: yahoo(t)["close"] for t in MARKETS})
        P = P[P["SPY"].notna()].loc["2003-01-01":].ffill()
        btc = CB.candles("BTC-USD", "2015-07-20", f"{end:%Y-%m-%d}")["close"]
        P["BTC"] = btc.reindex(P.index)
        irx = yahoo("^IRX")["close"]
    cash = tbills(irx, drange("2002-01-01"))
    ctd = tbills(irx, P.index)
    rows, series = [], {}
    spy = P["SPY"].pct_change(fill_method=None).fillna(0.0)
    for short, btc_in, tv in itertools.product((True, False), (True, False), (0.10, 0.20)):
        Q = P if btc_in else P.drop(columns=["BTC"], errors="ignore")
        r, h = diversified(Q, ctd, short, tv)
        r = to_days(r[r.index >= "2005-01-03"], cash)
        nm = f"trend across {'14' if btc_in else '13'} markets{' incl. Bitcoin' if btc_in else ''}, {'long/short' if short else 'long only'}, {int(tv * 100)}% volatility"
        series[nm] = r
        rows.append({"rule": nm, "avg_gross": float(h.abs().sum(axis=1).loc["2005":].mean()), "corr_with_SPY": float(r.reindex(spy.index).corr(spy)),
                     **summary(r, cash), "2005_2014": cagr(r, ("2005-01-01", "2014-12-31"))})
    for nm, kw in {"traded a day later": {"lag": 2}, "cost four times higher": {"cost": 20.0}, "only 12-month signal": {"lookbacks": (252,)}, "only 1-month signal": {"lookbacks": (21,)}, "only 3-month signal": {"lookbacks": (63,)}}.items():
        r, _ = diversified(P, ctd, True, 0.20, **kw)
        r = to_days(r[r.index >= "2005-01-03"], cash)
        rows.append({"rule": f"check on long/short incl. Bitcoin, 20%: {nm}", **summary(r, cash), "2005_2014": cagr(r, ("2005-01-01", "2014-12-31"))})
    r = to_days(spy[spy.index >= "2005-01-03"], cash)
    series["SPY held"] = r
    rows.append({"rule": "SPY held", **summary(r, cash), "2005_2014": cagr(r, ("2005-01-01", "2014-12-31"))})
    save("diversified_trend", rows, series)


# ------------------------------------------------------------------------------------------------------ N6: the stack

def bootstrap(r: pd.Series, n=2000, block=30, seed=3):
    """5th, 50th and 95th percentile yearly return from resampling the history in 30-day blocks."""
    rng, x = np.random.default_rng(seed), np.log1p(r.dropna().to_numpy())
    m = int(np.ceil(len(x) / block))
    s = rng.integers(0, len(x), size=(n, m))
    tot = np.array([x[(a[:, None] + np.arange(block)) % len(x)].ravel()[: len(x)].sum() for a in s])
    return [float(np.expm1(np.quantile(tot, q) * 365 / len(x))) for q in (0.05, 0.5, 0.95)], float((tot * 365 / len(x) >= math.log(1.2)).mean())


def stack(legs: dict, cash: pd.Series, target: float, cap=3.0):
    """Equal risk in each leg from its own trailing-year volatility, whole mix sized to `target` from the mix's own trailing
    year; both use data up to the previous month-end. Borrowing beyond the account costs T-bills + 1.5%."""
    X = pd.DataFrame(legs).dropna()
    ex = X.sub(cash.reindex(X.index).fillna(RF / 365), axis=0)
    vol = ex.rolling(365, min_periods=180).std() * math.sqrt(365)
    w = (1 / vol).div((1 / vol).sum(axis=1), axis=0)
    mix = np.full(len(X), np.nan)
    A = ex.to_numpy()
    for i in range(364, len(X)):
        mix[i] = (A[i - 364: i + 1] @ w.iloc[i].to_numpy()).std() * math.sqrt(365)
    lev = (target / pd.Series(mix, index=X.index)).clip(upper=cap)
    W = w.mul(lev, axis=0)
    me = pd.Series(X.index.strftime("%Y%m"), index=X.index)
    W = W.where(np.repeat((me != me.shift(-1)).to_numpy()[:, None], W.shape[1], axis=1)).ffill()
    H = W.shift(1)
    r = cash.reindex(X.index) + (H * ex).sum(axis=1, min_count=1) - (H.sum(axis=1) - 1).clip(lower=0) * 0.015 / 365
    r = r - W.diff().abs().sum(axis=1).fillna(0.0) * 0.0010
    return r[H.notna().all(axis=1)], H


def part_stack():
    rd = lambda f: pd.read_csv(OUT / f, index_col=0, parse_dates=True)  # noqa: E731
    div, tr, alt, car = rd("diversified_trend_daily.csv.gz"), rd("crypto_trend_daily.csv.gz"), rd("btc_vs_alts_daily.csv.gz"), rd("staked_carry_daily.csv.gz")
    irx = yahoo("^IRX")["close"]
    cash = tbills(irx, drange("2004-01-01"))
    L = {"stocks": div["SPY held"], "trend": div["trend across 13 markets, long/short, 10% volatility"],
         "bitcoin": tr["BTC blend of 5 averages, weekly, long/cash"], "alts": alt["long Bitcoin, short top 20 altcoins, beta-matched"],
         "carry": car["hedged staked Ether, 25% staking commission"]}
    rows, series = [], {}
    sets = {"stocks + trend": ["stocks", "trend"], "stocks + trend + Bitcoin trend": ["stocks", "trend", "bitcoin"],
            "stocks + trend + Bitcoin trend + Bitcoin against altcoins": ["stocks", "trend", "bitcoin", "alts"],
            "everything, with hedged staked Ether": ["stocks", "trend", "bitcoin", "alts", "carry"]}
    for nm, keys in sets.items():
        for tv in (0.15, 0.20):
            r, H = stack({k: L[k] for k in keys}, cash, tv)
            q, p20 = bootstrap(r)
            rows.append({"rule": f"{nm}, {int(tv * 100)}% volatility", "avg_leverage": float(H.sum(axis=1).mean()), **summary(r, cash),
                         "boot_5pct": q[0], "boot_median": q[1], "boot_95pct": q[2], "chance_20pct_or_more": p20})
            series[f"{nm}, {int(tv * 100)}% volatility"] = r
    ref = rows[-1]["from"]
    for tv in (None, 0.20):  # stocks alone over the same dates, and stocks levered to the same volatility
        r = L["stocks"][L["stocks"].index >= pd.Timestamp(ref, tz="UTC")]
        if tv:
            lv = tv / float((r - cash.reindex(r.index)).std() * math.sqrt(365))
            r = cash.reindex(r.index) + lv * (r - cash.reindex(r.index)) - max(lv - 1, 0) * 0.015 / 365
        rows.append({"rule": "SPY held" + (" with leverage to 20% volatility" if tv else ""), **summary(r, cash)})
    pd.DataFrame({k: v - cash.reindex(v.index) for k, v in L.items()}).dropna().corr().round(2).to_csv(OUT / "stack_correlations.csv")
    print(pd.read_csv(OUT / "stack_correlations.csv").to_string())
    save("stack", rows, series)


# ------------------------------------------------------------------ the whole trend grid held at once (no rule is picked)

GRID = ([("sma", n, None) for n in (10, 20, 30, 50, 75, 100, 150, 200)]
        + [("dual", f, s) for f in (5, 10, 20, 50) for s in (50, 100, 200) if f < s]
        + [("donchian", n, None) for n in (10, 20, 40, 55, 100)]
        + [("tsmom", n, None) for n in (7, 14, 30, 60, 90, 180)])


def grid_average(c: pd.Series, short: bool) -> pd.Series:
    """Average position of all 30 round-1 trend rules, sized down when the coin's 30-day volatility is above 40%."""
    c = c.dropna()
    p = sum(S.trend_signal(c, k, a, b, short) for k, a, b in GRID) / len(GRID)
    vol = c.pct_change(fill_method=None).rolling(30, min_periods=20).std() * math.sqrt(365)
    return (p * (0.4 / vol).clip(upper=1.0)).fillna(0.0)


def trend_returns(c, pos, f, cash, long_cost=ETF, short_cost=FUT, lag=1):
    c = c.dropna()
    ret = c.pct_change(fill_method=None).fillna(0.0)
    h = pos.shift(lag).fillna(0.0)
    lo, sh = h.clip(lower=0), (-h).clip(lower=0)
    k = cash.reindex(c.index).fillna(RF / 365)
    return (lo * (ret - 0.0025 / 365) - sh * ret + sh * f.reindex(c.index).fillna(0.0) + (1 - lo) * k
            - (h.clip(lower=0).diff().abs().fillna(0.0) * long_cost + h.clip(upper=0).diff().abs().fillna(0.0) * short_cost) / 1e4)


def alpha(r, m, cash, w):
    """Yearly return not explained by simply holding the coin (regression on its excess return), and its t-value."""
    x = pd.concat([r - cash.reindex(r.index), m - cash.reindex(r.index)], axis=1).dropna()
    x = S.window(x, w)
    A = np.c_[np.ones(len(x)), x.iloc[:, 1]]
    b, *_ = np.linalg.lstsq(A, x.iloc[:, 0].to_numpy(), rcond=None)
    e = x.iloc[:, 0].to_numpy() - A @ b
    se = math.sqrt(float(e @ e) / (len(x) - 2) * np.linalg.inv(A.T @ A)[0, 0])
    return {"alpha": float(b[0] * 365), "alpha_t": float(b[0] / se), "beta": float(b[1])}


def shifted_luck(c, pos, f, cash, w, n=1000, seed=4):
    """Share of random time shifts of the same positions (same exposure, same trading) that did at least as well."""
    rng, base = np.random.default_rng(seed), cagr(trend_returns(c, pos, f, cash), w)
    v, out = pos.to_numpy(), 0
    for k in rng.integers(60, len(v) - 60, n):
        out += cagr(trend_returns(c, pd.Series(np.roll(v, k), index=pos.index), f, cash), w) >= base
    return out / n


def part_ensemble(px=None, fund=None, cash=None, d=None):
    if px is None:
        end = pd.Timestamp.now(tz="UTC").normalize()
        cash = tbills(yahoo("^IRX")["close"], drange("2015-01-01"))
        px = {c: CB.candles(f"{c}-USD", a, f"{end:%Y-%m-%d}")["close"].dropna() for c, a in (("BTC", "2015-07-20"), ("ETH", "2016-05-20"))}
        fund = {}
        for c in px:
            f = B.funding(f"{c}USDT", "2020-01", B.today_month())
            fund[c] = f.groupby(f.index.floor("D")).sum()
        d = load_cross()
    W5, W9 = ("2022-01-01", "2026-12-31"), ("2018-01-01", "2026-12-31")
    rows, series, hold = [], {}, {c: x.pct_change(fill_method=None).fillna(0.0) for c, x in px.items()}
    hold["BTC+ETH"] = (hold["BTC"] + hold["ETH"]).dropna() / 2

    def add(nm, r, m, **kw):
        q, p20 = bootstrap(S.window(r, W5))
        yr = {str(y): float((1 + S.window(r, (f"{y}-01-01", f"{y}-12-31"))).prod() - 1) for y in range(2018, 2027)}
        rows.append({"rule": nm, **summary(r, cash, start="2018-01-01"), "2022_26": cagr(r, W5), "worst_drop_2022_26": summary(S.window(r, W5), cash)["worst_drop"],
                     **{f"{k}_2022_26": v for k, v in alpha(r, m, cash, W5).items()}, **{f"{k}_2018_26": v for k, v in alpha(r, m, cash, W9).items()},
                     "boot5_2022_26": q[0], "boot95_2022_26": q[2], "chance_20pct": p20, **yr, **kw})
        series[nm] = r[r.index >= "2018-01-01"]

    for side in ("long/cash", "long/short"):
        sh = side == "long/short"
        pos = {c: grid_average(x, sh) for c, x in px.items()}
        for label, kw in {"": {}, ", traded a day later": {"lag": 2}, ", 0.60% a trade" if not sh else ", 0.25% a trade": {"long_cost": 60.0 if not sh else 25.0, "short_cost": 25.0}}.items():
            rr = {c: trend_returns(x, pos[c], fund[c], cash, **kw) for c, x in px.items()}
            rr["BTC+ETH"] = (rr["BTC"] + rr["ETH"]).dropna() / 2
            for c, r in rr.items():
                luck = {f"shifts_beating_{k}": shifted_luck(px[c], pos[c], fund[c], cash, w) for k, w in (("2022_26", W5), ("2018_26", W9))} if not label and c in px else {}
                add(f"{c}, all 30 trend rules at once, {side}{label}", r, hold[c], **luck)
    for c, r in hold.items():
        add(f"{c} held", r, r)
    # the same rule on the most traded coins at each date (Binance prices from 2020, US futures costs)
    close, rk = point_in_time(d, 20)
    top = [c for c in close.columns if (rk[c] <= 20).any()]
    ret, F = close[top].pct_change(fill_method=None), d["funding"].reindex(columns=top)
    cost = pd.Series(ALT, index=top)
    cost[["BTCUSDT", "ETHUSDT"]] = FUT
    P = {sh: pd.DataFrame({c: grid_average(close[c], sh) for c in top}).reindex(close.index).fillna(0.0) for sh in (False, True)}
    for sh, n in itertools.product((False, True), (5, 10, 20)):
        month = pd.Series(close.index.to_period("M"), index=close.index)
        mem = (rk[top] <= n).where(month != month.shift()).ffill().fillna(False).astype(bool)  # membership set once a month
        w = P[sh].where(mem, 0.0) / n
        basket = (ret.where(mem.shift(1, fill_value=False)).mean(axis=1)).fillna(0.0)  # the same coins held in equal parts
        for lab, scale in (("", 1.0), (", sized up 2x", 2.0)):
            r = simulate(ret, w * scale, cost, F, cash, 0.75)
            r = r[r.index >= "2020-10-01"]
            add(f"top {n} coins, all 30 trend rules at once, {'long/short' if sh else 'long/cash'}{lab}", r, basket.reindex(r.index), avg_gross=float((w.abs().sum(axis=1) * scale).mean()))
    save("trend_ensemble", rows, series)


def part_nighttrend(ks=None, days=None, cash=None, px=None):
    """The whole trend grid again, but owning the coin only from the New York close to the next open (N1 with the trend)."""
    if ks is None:
        end = pd.Timestamp.now(tz="UTC").normalize()
        spy = yahoo("SPY")
        days, cash = spy.index, tbills(yahoo("^IRX")["close"], drange("2015-01-01"))
        ks = {c: B.klines(f"{c}USDT", "30m", "2017-08", B.today_month()) for c in ("BTC", "ETH")}
        px = {c: CB.candles(f"{c}-USD", a, f"{end:%Y-%m-%d}")["close"].dropna() for c, a in (("BTC", "2015-07-20"), ("ETH", "2016-05-20"))}
    rows, series, W5 = [], {}, ("2022-01-01", "2026-12-31")
    parts = {}
    for coin, k in ks.items():
        P, _, _ = ny_grid(k, days)
        o, c = P["09:30"], P["16:00"]
        night, day = o / c.shift(1) - 1, c / o - 1
        # yesterday's daily (UTC) close decides tonight's position: known hours before the New York close
        g = grid_average(px[coin], False)
        g.index = g.index.strftime("%Y-%m-%d")
        pos = pd.Series([g.get(str((pd.Timestamp(d) - pd.Timedelta(days=1)).date()), 0.0) for d in P.index], index=P.index)
        h = pos.shift(1).fillna(0.0)  # set at the previous New York close
        for cb in (2.0, 5.0):
            parts[(coin, "night only", cb)] = h * night - 2 * h * cb / 1e4
        parts[(coin, "all day", 2.0)] = h * ((1 + night) * (1 + day) - 1) - h.diff().abs().fillna(0.0) * 2 / 1e4
        parts[(coin, "New York hours only", 2.0)] = h * day - 2 * h * 2 / 1e4
    keys = sorted({k[1:] for k in parts})
    for kind, cb in keys:
        legs = {c: parts[(c, kind, cb)] for c in ks}
        legs["BTC+ETH"] = sum(legs.values()) / len(ks)
        for coin, r in legs.items():
            r = r.dropna()
            r.index = ts(r.index)
            q = to_days(r, cash, 0.0)
            nm = f"{coin}: trend grid, {kind}, {cb / 100:.2f}% a side"
            series[nm] = q
            b, p20 = bootstrap(S.window(q, W5))
            rows.append({"rule": nm, **summary(q, cash), "2022_26": cagr(q, W5), "worst_drop_2022_26": summary(S.window(q, W5), cash)["worst_drop"], "boot5": b[0], "boot95": b[2], "chance_20pct": p20,
                         **{str(y): float((1 + S.window(q, (f"{y}-01-01", f"{y}-12-31"))).prod() - 1) for y in range(2018, 2027)}})
    save("night_trend", rows, series)


# ------------------------------------------------------------------------------------------------------------- smoke

def part_smoke():
    global OUT
    import tempfile
    OUT = Path(tempfile.mkdtemp())
    rng = np.random.default_rng(1)
    days = pd.date_range("2015-07-20", "2026-12-30", freq="D", tz="UTC")
    td = pd.bdate_range("1999-06-01", "2026-12-30", tz="UTC")
    walk = lambda ix, v, m=0.0003: pd.Series(100 * np.exp(np.cumsum(rng.normal(m, v, len(ix)))), index=ix)  # noqa: E731
    irx = pd.DataFrame({"close": pd.Series(3.0, index=td)})
    etf = {t: pd.DataFrame({"close": walk(td, 0.012)}) for t in ("QQQ", "SPY")} | {"QLD": pd.DataFrame({"close": walk(td[2000:], 0.024)}), "^IRX": irx}
    part_trend({"BTC": walk(days, 0.03), "ETH": walk(days[300:], 0.04)}, {"BTC": pd.Series(1e-4, index=days[1700:])}, etf)
    P = pd.DataFrame({t: walk(td, 0.01) for t in MARKETS}).loc["2003":]
    P["BTC"] = walk(td[4200:], 0.03)
    part_multi(P, irx["close"])
    sy = CB.synthetic_panel(60, "2020-01-01", "2026-12-20")
    d = {"close": sy["close"], "qvol": sy["usd_volume"], "funding": sy["close"] * 0 + 1e-4}
    cash = tbills(irx["close"], days)
    leader_checks(d, cash)
    a, sa = alt_rows(d, cash)
    save("btc_vs_alts", a, sa)
    b, sb = us_momentum_rows(d, cash)
    save("us_momentum", b[:4], sb)
    d["close"]["SOLUSDT"], d["qvol"]["SOLUSDT"], d["funding"]["SOLUSDT"] = d["close"]["C5USDT"], d["qvol"]["C5USDT"], 1e-4
    part_ensemble({"BTC": walk(days, 0.03), "ETH": walk(days[300:], 0.04)}, {c: pd.Series(1e-4, index=days[1700:]) for c in ("BTC", "ETH")}, cash, d)
    c, sc = carry_rows(d, cash, {}, {"ETH": d["close"]["ETHUSDT"], "SOL": d["close"]["SOLUSDT"]})
    save("staked_carry", c, sc)
    hh = pd.date_range("2019-01-01", "2026-11-30 23:30", freq="30min", tz="UTC")
    p = walk(hh, 0.004, 0.00001)
    k = pd.DataFrame({"open": p, "volume": 1.0, "quote_volume": p})
    save("night", night_rows("BTC", k, td, cash)[0])
    part_nighttrend({"BTC": k, "ETH": k}, td, cash, {c: walk(days, 0.03) for c in ("BTC", "ETH")})
    save("breakout", noise_rows("BTC", k, td, cash)[0])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", required=True, choices=["trend", "bots", "cross", "intraday", "multi", "stack", "ensemble", "nighttrend", "uslist", "usalts", "smoke"])
    globals()[f"part_{ap.parse_args().part}"]()


if __name__ == "__main__":
    main()
