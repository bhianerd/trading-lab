"""Round 7: the best-known strategies from public GitHub repos, ported to our engine and run with US costs.

    python -m tradelab.round7

Sources (read on Dec 31, 2026; we ported the rules, we never ran their code):
  awesome-systematic-trading  https://github.com/paperswithbacktest/awesome-systematic-trading (16.8k stars):
      QuantConnect versions of Quantpedia's classic strategies in static/strategies.
  quant-trading               https://github.com/je-suis-tm/quant-trading (11.5k stars): technical-indicator backtests.
  freqtrade-strategies        https://github.com/freqtrade/freqtrade-strategies (5.8k stars): crypto bot strategies.
  Jesse example strategies    https://github.com/jesse-ai/example-strategies: crypto bot strategies.
Left out, with reasons in ROUND7.md: Microsoft Qlib and FinRL (machine-learning frameworks trained on Chinese A-shares or
the Dow 30, not fixed strategies), NostalgiaForInfinity (thousands of lines on 5-minute candles), 1- to 15-minute scalpers
(Coinbase fees of 0.60% a trade are several times their targets), strategies that need shorting, single-stock universes or
paid data.

Each strategy keeps the repo's own default settings (no tuning here), long only:
  - crypto: Coinbase spot BTC, ETH and SOL from Coinbase's own hourly candles (4-hour and daily bars built from them);
    0.60% a trade (Coinbase Advanced maker), idle dollars earn nothing; stops and take-profits fill at their level.
  - ETFs: Yahoo prices with dividends; 0.05% a trade; idle money earns T-bills.
Protocol: rank on 2022-24, confirm on 2025, then check history the strategy's settings never saw here (2018-21 for crypto,
2005-21 for ETFs). 2026 is shown but no longer clean. "Held up" = beat T-bills in 2022-24, 2025 and the earlier period, and
beat holding the same asset for the same share of the time over 2022-25. Those that held up get a random-timing luck check.
Nothing here connects to an exchange or account, holds keys or places orders.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import round2 as R2
from . import round5 as R5
from . import round6 as R6
from . import sweep as S
from .metrics import stats

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "round7"
PRIOR_TRIALS = R6.PRIOR_TRIALS + 10
CRYPTO_FEE, ETF_FEE = 0.006, 0.0005
COINS = ["BTC-USD", "ETH-USD", "SOL-USD"]
REPO = {"awesome": "https://github.com/paperswithbacktest/awesome-systematic-trading/blob/main/static/strategies/",
        "quanttrading": "https://github.com/je-suis-tm/quant-trading/blob/master/",
        "freqtrade": "https://github.com/freqtrade/freqtrade-strategies/blob/main/user_data/strategies/",
        "jesse": "https://github.com/jesse-ai/example-strategies/tree/master/"}
ETFS = ["SPY", "QQQ", "EFA", "EEM", "IEF", "TLT", "AGG", "GLD", "DBC", "GSG", "VNQ", "OEF",
        "XLK", "XLE", "XLV", "XLF", "XLI", "XLB", "XLY", "XLP", "XLU", "^IRX"]
EARLY = {"crypto": ("2018-01-01", "2021-12-31"), "etf": ("2005-01-01", "2021-12-31")}
WEIGHTS: dict = {}  # (strategy, market) -> rebalance weights, for the random-pick luck check


# --------------------------------------------------------------------------- data

def yahoo_ohlc(sym: str, host: str = "query1", span: str = "period1=0&period2=9999999999") -> pd.DataFrame:
    """Daily OHLC with dividends: open/high/low scaled by adjusted close / close."""
    from .data.http import get_json
    url = (f"https://{host}.finance.yahoo.com/v8/finance/chart/{sym.replace('^', '%5E')}"
           f"?{span}&interval=1d&events=div%7Csplit&includeAdjustedClose=true")
    res = get_json(url, cache=False)["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    adj = (res["indicators"].get("adjclose") or [{}])[0].get("adjclose") or q["close"]
    df = pd.DataFrame({"open": q["open"], "high": q["high"], "low": q["low"], "close": q["close"], "adj": adj},
                      index=pd.to_datetime(res["timestamp"], unit="s", utc=True).normalize()).dropna()
    k = df["adj"] / df["close"]
    out = pd.DataFrame({"open": df.open * k, "high": df.high * k, "low": df.low * k, "close": df.adj})
    return out[~out.index.duplicated(keep="last")]


def bars(h: pd.DataFrame, rule: str) -> pd.DataFrame:
    if rule == "1h":
        return h[["open", "high", "low", "close", "volume"]]
    return h.resample(rule, label="left", closed="left").agg(
        {"open": "first", "high": "max", "low": "min", "close": "last", "volume": "sum"}).dropna()


def load() -> dict:
    end = pd.Timestamp.now(tz="UTC").normalize()
    d = {"hourly": {}, "etf": {}}
    for c in COINS:
        try:
            h = R6.coinbase_hourly(c, "2017-06-01", f"{end:%Y-%m-%d}")
            d["hourly"][c] = h[h["volume"] > 0]
            print(c, len(h), "hours from", h.index[0] if len(h) else None)
        except Exception as e:  # noqa: BLE001
            print(c, "hourly unavailable:", e)
    for t in ETFS:
        try:
            d["etf"][t] = yahoo_ohlc(t)
        except Exception as e:  # noqa: BLE001
            print(t, "unavailable:", e)
    irx = d["etf"].pop("^IRX", pd.DataFrame({"close": [4.0]}, index=[end]))["close"]
    idx = pd.date_range(pd.Timestamp("2004-01-01", tz="UTC"), end, freq="D")
    d["cash"] = (irx.reindex(idx).ffill() / 100 / 360).fillna(S.RF / 365)
    d["idx"] = idx
    return d


# --------------------------------------------------------------------------- indicators

def sma(x, n):
    return x.rolling(n, min_periods=n).mean()


def ema(x, n):
    return x.ewm(span=n, adjust=False, min_periods=n).mean()


def wilder(x, n):
    return x.ewm(alpha=1 / n, adjust=False, min_periods=n).mean()


def rsi(x, n):
    d = x.diff()
    up, dn = wilder(d.clip(lower=0), n), wilder((-d).clip(lower=0), n)
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def atr(df, n):
    pc = df.close.shift()
    tr = pd.concat([df.high - df.low, (df.high - pc).abs(), (df.low - pc).abs()], axis=1).max(axis=1)
    return wilder(tr, n)


def dmi(df, n=14, di_n=None):
    up, dn = df.high.diff(), -df.low.diff()
    pdm = up.where((up > dn) & (up > 0), 0.0)
    mdm = dn.where((dn > up) & (dn > 0), 0.0)
    out = {}
    for k in {n, di_n or n}:
        tr = wilder(pd.concat([df.high - df.low, (df.high - df.close.shift()).abs(), (df.low - df.close.shift()).abs()], axis=1).max(axis=1), k)
        p, m = 100 * wilder(pdm, k) / tr, 100 * wilder(mdm, k) / tr
        out[k] = (p, m, wilder(100 * (p - m).abs() / (p + m).replace(0, np.nan), k))
    p, m = out[di_n or n][:2]
    return out[n][2], p, m


def macd(x, f=12, s=26, g=9):
    m = ema(x, f) - ema(x, s)
    return m, ema(m, g)


def ao(df):
    mid = (df.high + df.low) / 2
    return sma(mid, 5) - sma(mid, 34)


def crossed_above(a, b):
    b = b if isinstance(b, pd.Series) else pd.Series(b, index=a.index)
    return (a > b) & (a.shift() <= b.shift())


def crossed_below(a, b):
    b = b if isinstance(b, pd.Series) else pd.Series(b, index=a.index)
    return (a < b) & (a.shift() >= b.shift())


def supertrend_up(df, period=14, mult=4):
    """freqtrade technical's supertrend direction (True = 'up')."""
    a = atr(df, period).to_numpy()
    hl2 = ((df.high + df.low) / 2).to_numpy()
    c = df.close.to_numpy()
    ub, lb = hl2 + mult * a, hl2 - mult * a
    fu, fl = ub.copy(), lb.copy()
    up = np.zeros(len(c), dtype=bool)
    for i in range(1, len(c)):
        if np.isnan(a[i]):
            continue
        fu[i] = ub[i] if (ub[i] < fu[i - 1] or c[i - 1] > fu[i - 1] or np.isnan(fu[i - 1])) else fu[i - 1]
        fl[i] = lb[i] if (lb[i] > fl[i - 1] or c[i - 1] < fl[i - 1] or np.isnan(fl[i - 1])) else fl[i - 1]
        up[i] = c[i] > fu[i - 1] if not up[i - 1] else c[i] >= fl[i - 1]
    return pd.Series(up, index=df.index)


def psar(df, af0=0.02, step=0.02, amax=0.2):
    h, l = df.high.to_numpy(), df.low.to_numpy()
    n = len(h)
    sar, bull = np.zeros(n), np.ones(n, dtype=bool)
    if n < 3:
        return pd.Series(bull, index=df.index)
    sar[0], ep, af, b = l[0], h[0], af0, True
    for i in range(1, n):
        s = sar[i - 1] + af * (ep - sar[i - 1])
        if b:
            s = min(s, l[i - 1], l[i - 2] if i > 1 else l[i - 1])
            if l[i] < s:
                b, s, ep, af = False, ep, l[i], af0
            elif h[i] > ep:
                ep, af = h[i], min(af + step, amax)
        else:
            s = max(s, h[i - 1], h[i - 2] if i > 1 else h[i - 1])
            if h[i] > s:
                b, s, ep, af = True, ep, h[i], af0
            elif l[i] < ep:
                ep, af = l[i], min(af + step, amax)
        sar[i], bull[i] = s, b
    return pd.Series(bull, index=df.index)


def ichimoku_above(df, conv=9, base=26, lag=52, disp=26):
    mid = lambda n: (df.high.rolling(n).max() + df.low.rolling(n).min()) / 2  # noqa: E731
    span_a = ((mid(conv) + mid(base)) / 2).shift(disp)
    span_b = mid(lag).shift(disp)
    return (df.close > span_a) & (df.close > span_b)


def kdj(df, n=9, k_n=3, d_n=3):
    lo, hi = df.low.rolling(n).min(), df.high.rolling(n).max()
    fastk = 100 * (df.close - lo) / (hi - lo).replace(0, np.nan)
    k = sma(fastk, k_n)
    dd = sma(k, d_n)
    return k, dd, 3 * k - 2 * dd


# --------------------------------------------------------------------------- engines

def run_bars(df, enter, exit_, fee, roi=None, sl=None, trail=None, tp=None, atr_stop=None, profit_exit=None,
             bar_minutes=60):
    """Long-only, all in or out. Signals are read at a bar's close and filled at that close. While held, a stop (sl, or
    atr_stop price set at entry) and a take-profit (tp, or freqtrade's minimal_roi table by minutes held) fill at their
    level if the bar's range reaches it. trail = (positive, offset, only_offset) as in freqtrade.
    Returns daily returns (UTC days), the per-bar position and the number of trades."""
    o, h, l, c = (df[k].to_numpy() for k in ("open", "high", "low", "close"))
    en, ex = enter.fillna(False).to_numpy(), exit_.fillna(False).to_numpy()
    pe = profit_exit.fillna(False).to_numpy() if profit_exit is not None else None
    stop_px = atr_stop.to_numpy() if atr_stop is not None else None
    roi_t = sorted((int(k), v) for k, v in roi.items()) if roi else None
    eq = np.ones(len(c))
    pos = np.zeros(len(c))
    inpos, entry, peak, stop, held, trades, val = False, 0.0, 0.0, None, 0, 0, 1.0
    for i in range(len(c)):
        if inpos:
            held += 1
            peak = max(peak, h[i])
            out_px = None
            if sl is not None or trail is not None or stop is not None:
                lvl = stop if stop is not None else -np.inf
                if sl is not None:
                    lvl = max(lvl, entry * (1 + sl))
                if trail is not None:
                    tpos, off, only = trail
                    if peak / entry - 1 >= off:
                        lvl = max(lvl, peak * (1 - tpos))
                    elif not only and sl is not None:
                        lvl = max(lvl, peak * (1 + sl))
                if l[i] <= lvl:
                    out_px = min(o[i], lvl)
            if out_px is None:
                target = None
                if tp is not None:
                    target = entry * (1 + tp)
                elif roi_t:
                    mins = held * bar_minutes
                    r = [v for k, v in roi_t if mins >= k]
                    target = entry * (1 + r[-1]) if r else None
                if target is not None and h[i] >= target:
                    out_px = max(o[i], target)
            if out_px is None and (ex[i] or (pe is not None and pe[i] and c[i] > entry)):
                out_px = c[i]
            prev = c[i - 1] if i else o[i]
            if out_px is not None:
                val *= out_px / prev * (1 - fee)
                inpos = False
            else:
                val *= c[i] / prev
                pos[i] = 1
        elif en[i]:
            inpos, entry, peak, held, trades = True, c[i], c[i], 0, trades + 1
            stop = stop_px[i] if stop_px is not None and np.isfinite(stop_px[i]) else None
            val *= 1 - fee
        eq[i] = val
    s = pd.Series(eq, index=df.index)
    daily = s.groupby(s.index.normalize()).last()
    r = daily.pct_change().fillna(daily.iloc[0] - 1)
    return r, pd.Series(pos, index=df.index), trades


def run_weights(d, W: pd.DataFrame, fee=ETF_FEE):
    """ETF weights decided at a trading day's close (index = trading days), held from the next day; rest in T-bills."""
    names = list(W.columns)
    P = pd.DataFrame({t: d["etf"][t]["close"] for t in names}).reindex(d["idx"]).ffill()
    R = P.pct_change(fill_method=None).fillna(0.0)
    Wd = W.reindex(d["idx"]).ffill().fillna(0.0)
    held = Wd.shift(1).fillna(0.0)
    r = (held * R).sum(axis=1) + (1 - held.sum(axis=1)) * d["cash"]
    return r - Wd.diff().abs().sum(axis=1).fillna(0.0) * fee, held.sum(axis=1)


def month_ends(ix):
    ym = pd.Series(ix.year * 100 + ix.month, index=ix)
    return ix[(ym != ym.shift(-1)).to_numpy()]


# --------------------------------------------------------------------------- strategies

def etf_strategies(d):
    E = d["etf"]
    close = lambda t: E[t]["close"]  # noqa: E731
    out = []

    def rotation(name, file, syms, how, top=3, n=252):
        P = pd.DataFrame({t: close(t) for t in syms}).dropna(how="all")
        tdays = P.dropna().index
        W = pd.DataFrame(0.0, index=month_ends(tdays), columns=syms)
        for t in W.index:
            hist = P.loc[:t].dropna()
            if len(hist) <= n:
                continue
            if how == "sma":
                sm = hist.iloc[-210:].mean()
                ok = [s for s in syms if hist[s].iloc[-1] > sm[s]]
            else:
                roc = hist.iloc[-1] / hist.iloc[-1 - n] - 1
                ok = list(roc.sort_values(ascending=False).index[:top])
            for s in ok:
                W.loc[t, s] = 1 / len(ok)
        r, expo = run_weights(d, W)
        out.append((name, "awesome", file, "ETFs: " + ", ".join(syms), r, expo))
        WEIGHTS[(name, "ETFs: " + ", ".join(syms))] = W

    rotation("Asset class trend following", "asset-class-trend-following.py", ["SPY", "EFA", "IEF", "VNQ", "GSG"], "sma")
    rotation("Asset class momentum (top 3 of 5)", "asset-class-momentum-rotational-system.py", ["SPY", "EFA", "IEF", "VNQ", "GSG"], "roc")
    rotation("Sector momentum (top 3 of 10)", "sector-momentum-rotational-system.py",
             ["VNQ", "XLK", "XLE", "XLV", "XLF", "XLI", "XLB", "XLY", "XLP", "XLU"], "roc")

    # Paired switching: each quarter, hold whichever of SPY and AGG rose more over the prior 90 days.
    P = pd.DataFrame({"SPY": close("SPY"), "AGG": close("AGG")}).dropna()
    qe = [t for t in month_ends(P.index) if t.month % 3 == 0]
    W = pd.DataFrame(0.0, index=qe, columns=["SPY", "AGG"])
    for t in qe:
        h = P.loc[t - pd.Timedelta(days=90):t]
        if len(h) > 40:
            W.loc[t, (h.iloc[-1] / h.iloc[0] - 1).idxmax()] = 1.0
    r, expo = run_weights(d, W)
    out.append(("Paired switching (stocks vs bonds, quarterly)", "awesome", "paired-switching.py", "ETFs: SPY, AGG", r, expo))
    WEIGHTS[("Paired switching (stocks vs bonds, quarterly)", "ETFs: SPY, AGG")] = W

    def held_days(name, file, sym, held):
        """held: 1 on each trading day whose return the strategy earns; bought at the previous close."""
        W = pd.DataFrame({sym: held.shift(-1).fillna(0.0)})
        r, expo = run_weights(d, W)
        out.append((name, "awesome", file, f"ETF: {sym}", r, expo))

    spy = close("SPY")
    td = spy.index
    ym = pd.Series(list(zip(td.year, td.month)), index=td)
    first_of = ym != ym.shift()
    last_of = ym != ym.shift(-1)
    k = first_of.cumsum()
    nth = pd.Series(1, index=td).groupby(k).cumsum()
    held = (last_of | (nth <= 3)).astype(float)
    held_days("Turn of the month", "turn-of-the-month-in-equity-indexes.py", "SPY", held)

    jan_up = {}
    for y in sorted(set(td.year)):
        jan = spy[(td.year == y) & (td.month == 1)]
        before = spy[td < pd.Timestamp(year=y, month=1, day=1, tz="UTC")]
        if len(jan) and len(before):
            jan_up[y] = jan.iloc[-1] > before.iloc[-1]
    held = pd.Series([1.0 if t.month == 1 else float(jan_up.get(t.year, False)) for t in td], index=td)
    held_days("January barometer", "january-barometer.py", "SPY", held)

    oef = close("OEF").index
    third_fri = {}
    for y, m in set(zip(oef.year, oef.month)):
        d15 = pd.Timestamp(year=y, month=m, day=15, tz="UTC")
        third_fri[(y, m)] = d15 + pd.Timedelta(days=(4 - d15.weekday()) % 7)
    held = pd.Series([float(third_fri[(t.year, t.month)] - pd.Timedelta(days=4) <= t <= third_fri[(t.year, t.month)]) for t in oef], index=oef)
    held_days("Option-expiration week", "option-expiration-week-effect.py", "OEF", held)

    on16 = pd.Series([t.day >= 16 for t in td], index=td)
    held = (on16 & ~on16.groupby(k).shift().fillna(False).astype(bool)).astype(float)
    held_days("Payday (hold the 16th)", "payday-anomaly.py", "SPY", held)

    syms = ["SPY", "EFA", "EEM", "IEF", "TLT", "GLD", "DBC", "VNQ"]
    P = pd.DataFrame({t: close(t) for t in syms})
    W = pd.DataFrame(0.0, index=month_ends(P.dropna().index), columns=syms)
    for t in W.index:
        h = P.loc[:t].dropna()
        if len(h) <= 252:
            continue
        mom = h.iloc[-1] / h.iloc[-253] - 1 - d["cash"].loc[:t].iloc[-365:].sum()
        vol = h.pct_change().iloc[-60:].std()
        ok = mom[mom > 0].index
        if len(ok):
            w = (1 / vol[ok]) / (1 / vol[ok]).sum()
            W.loc[t, ok] = w.values
    r, expo = run_weights(d, W)
    WEIGHTS[("Time-series momentum, long only (8 asset ETFs)", "ETFs: " + ", ".join(syms))] = W
    out.append(("Time-series momentum, long only (8 asset ETFs)", "awesome", "time-series-momentum-effect.py", "ETFs: " + ", ".join(syms), r, expo))
    return out


def crypto_strategies(d):
    out = []
    for coin, h in d["hourly"].items():
        if not len(h):
            continue
        b1, b4, bd = bars(h, "1h"), bars(h, "4h"), bars(h, "1D")
        f = CRYPTO_FEE

        def add(name, src, file, df, enter, exit_, minutes, **kw):
            r, pos, n = run_bars(df, enter, exit_, f, bar_minutes=minutes, **kw)
            expo = pos.groupby(pos.index.normalize()).mean()
            out.append((name, src, file, f"Coinbase {coin}", r, expo, n))

        # Jesse example strategies
        dc_up, dc_lo = bd.high.rolling(20).max().shift(), bd.low.rolling(20).min().shift()
        add("Donchian breakout (daily)", "jesse", "Donchian", bd, (bd.close > dc_up) & (bd.close > sma(bd.close, 200)), bd.close < dc_lo, 1440)
        add("SMA 50/200 golden cross (daily)", "jesse", "SMACrossover", bd, sma(bd.close, 50) > sma(bd.close, 200), sma(bd.close, 50) < sma(bd.close, 200), 1440)
        add("Connors RSI(2) (daily)", "jesse", "RSI2", bd, (bd.close > sma(bd.close, 200)) & (rsi(bd.close, 2) <= 10), bd.close > sma(bd.close, 5), 1440)
        m, s = macd(b1.close)
        add("MACD + 100 EMA (hourly)", "jesse", "MACD_EMA", b1, (b1.close > ema(b1.close, 100)) & (m > s), (m < s) & (b1.close < ema(b1.close, 100)), 60)
        hl2 = (b1.high + b1.low) / 2
        bb_up, bb_mid = sma(hl2, 20) + 2 * hl2.rolling(20).std(ddof=0), sma(hl2, 20)
        add("Bollinger breakout + Ichimoku (hourly)", "jesse", "SimpleBollinger", b1, ichimoku_above(b1) & (b1.close > bb_up), b1.close < bb_mid, 60)
        k, dd, j = kdj(bd)
        add("KDJ (daily)", "jesse", "KDJstrategy", bd, j > dd, j < dd, 1440, atr_stop=bd.close - 2 * atr(bd, 14),
            profit_exit=j < j.shift())
        r5 = rsi(b4.close, 5)
        add("TradingView RSI trend (4-hour)", "jesse", "TradingView_RSI", b4, crossed_above(r5, 35),
            crossed_below(r5, 75) | crossed_below(r5, 10), 240, sl=-0.05, tp=0.10)
        add("Turtle rules, system 1 (daily)", "jesse", "TurtleRules", bd, bd.high >= bd.high.rolling(20).max().shift(),
            bd.low <= bd.low.rolling(10).min().shift(), 1440, atr_stop=bd.close - 2 * atr(bd, 20))

        # freqtrade-strategies
        st = supertrend_up(b1, 14, 4)
        add("Supertrend (hourly)", "freqtrade", "Supertrend.py", b1, st, ~st, 60,
            roi={"0": 0.087, "372": 0.058, "861": 0.029, "2221": 0}, sl=-0.265, trail=(0.05, 0.144, False))
        hl2_4 = (b4.high + b4.low) / 2
        rr = rsi(hl2_4, 10)
        adx4, _, _ = dmi(b4, 14)
        e5, e10 = ema(b4.close, 5), ema(b4.close, 10)
        add("HLHB (4-hour)", "freqtrade", "hlhb.py", b4, crossed_above(rr, 50) & crossed_above(e5, e10) & (adx4 > 25),
            crossed_below(rr, 50) & crossed_below(e5, e10) & (adx4 > 25), 240,
            roi={"0": 0.6225, "703": 0.2187, "2849": 0.0363, "5520": 0}, sl=-0.3211, trail=(0.0117, 0.0186, True))
        tp_ = (b1.high + b1.low + b1.close) / 3
        lower = sma(tp_, 20) - 2 * tp_.rolling(20).std(ddof=0)
        r14 = rsi(b1.close, 14)
        add("Bollinger + RSI dip buy (hourly)", "freqtrade", "berlinguyinca/BbandRsi.py", b1, (r14 < 30) & (b1.close < lower), r14 > 70, 60,
            roi={"0": 0.1}, sl=-0.25)
        adx1, pdi, mdi = dmi(b1, 14, 25)
        mom = b1.close - b1.close.shift(14)
        add("ADX momentum (hourly)", "freqtrade", "berlinguyinca/ADXMomentum.py", b1, (adx1 > 25) & (mom > 0) & (pdi > 25) & (pdi > mdi),
            (adx1 > 25) & (mom < 0) & (mdi > 25) & (pdi < mdi), 60, roi={"0": 0.01}, sl=-0.25)
        adx14, _, _ = dmi(b1, 14)
        s3, s6 = sma(b1.close, 3), sma(b1.close, 6)
        add("ADX + SMA 3/6 cross (hourly)", "freqtrade", "berlinguyinca/AdxSmas.py", b1, (adx14 > 25) & crossed_above(s3, s6),
            (adx14 < 25) & crossed_above(s6, s3), 60, roi={"0": 0.1}, sl=-0.25)
        m1, _ = macd(b1.close)
        a1 = ao(b1)
        add("Awesome oscillator + MACD (hourly)", "freqtrade", "berlinguyinca/AwesomeMacd.py", b1, (m1 > 0) & (a1 > 0) & (a1.shift() < 0),
            (m1 < 0) & (a1 < 0) & (a1.shift() > 0), 60, roi={"0": 0.1}, sl=-0.25)
        e8, e21 = ema(b4.close, 8), ema(b4.close, 21)
        add("EMA 8/21 cross (4-hour)", "freqtrade", "berlinguyinca/AverageStrategy.py", b4, crossed_above(e8, e21), crossed_above(e21, e8), 240,
            roi={"0": 0.5}, sl=-0.2)

        # quant-trading (daily rules)
        out.extend(quanttrading(bd, f"Coinbase {coin}", CRYPTO_FEE))

    # awesome-systematic-trading: Bitcoin intraday seasonality (hold 22:00-24:00 UTC)
    h = d["hourly"].get("BTC-USD")
    if h is not None and len(h):
        hh = bars(h, "1h")
        en = pd.Series(hh.index.hour == 21, index=hh.index)  # decided at the 21:00 bar's close = 22:00
        ex = pd.Series(hh.index.hour == 23, index=hh.index)  # out at the 23:00 bar's close = 24:00
        r, pos, n = run_bars(hh, en, ex, CRYPTO_FEE)
        out.append(("Bitcoin 22:00-24:00 UTC seasonality", "awesome", "intraday-seasonality-in-bitcoin.py", "Coinbase BTC-USD", r,
                    pos.groupby(pos.index.normalize()).mean(), n))
    return out


def quanttrading(bd, label, fee):
    out = []

    def add(name, file, enter, exit_):
        r, pos, n = run_bars(bd, enter, exit_, fee, bar_minutes=1440)
        out.append((name, "quanttrading", file, label, r, pos.groupby(pos.index.normalize()).mean(), n))

    s10, s21 = sma(bd.close, 10), sma(bd.close, 21)
    add("Moving-average oscillator 10/21 (daily)", "MACD%20Oscillator%20backtest.py", s10 >= s21, s10 < s21)
    up = psar(bd)
    add("Parabolic SAR (daily)", "Parabolic%20SAR%20backtest.py", up, ~up)
    r14 = rsi(bd.close, 14)
    add("RSI 30/70 (daily)", "RSI%20Pattern%20Recognition%20backtest.py", r14 < 30, r14 > 70)
    a = ao(bd)
    add("Awesome oscillator (daily)", "Awesome%20Oscillator%20backtest.py", a > 0, a < 0)
    ha_c = (bd.open + bd.high + bd.low + bd.close) / 4
    ha_o = ha_c.copy()
    for i in range(1, len(ha_o)):
        ha_o.iloc[i] = (ha_o.iloc[i - 1] + ha_c.iloc[i - 1]) / 2
    bull = ha_c > ha_o
    add("Heikin-Ashi trend (daily)", "Heikin-Ashi%20backtest.py", bull & bull.shift().fillna(False), ~bull & ~bull.shift().fillna(True))
    return out


# --------------------------------------------------------------------------- evaluation

def per_year(r, a, b):
    x = S.window(r, (a, b))
    return float((1 + x).prod() ** (365 / len(x)) - 1) if len(x) > 30 else np.nan


def hold_returns(d, label, idx):
    if label.startswith("Coinbase "):
        h = d["hourly"][label.split(" ", 1)[1]]
        c = h["close"].groupby(h.index.normalize()).last()
        return c.reindex(idx).ffill().pct_change(fill_method=None).fillna(0.0), 0.0
    syms = label.split(": ", 1)[1].split(", ")
    P = pd.DataFrame({t: d["etf"][t]["close"] for t in syms}).reindex(idx).ffill()
    return P.pct_change(fill_method=None).fillna(0.0).mean(axis=1), None


def evaluate(d, rows):
    out, keep = [], {}
    for row in rows:
        name, src, file, label, r, expo = row[:6]
        n = row[6] if len(row) > 6 else None
        kind = "crypto" if label.startswith("Coinbase") else "etf"
        cal = pd.date_range(r.index[0], r.index[-1], freq="D")
        if len(r) < len(cal):  # trading-day bars: put them on calendar days so a year counts 365 days
            r, expo = r.reindex(cal).fillna(0.0), expo.reindex(cal).ffill().fillna(0.0)
            if kind == "etf":  # idle money at a broker earns T-bills, as in the weight-based ETF strategies
                r = r + (1 - expo.shift(1).fillna(0.0)) * d["cash"].reindex(cal).fillna(0.0)
        cash = pd.Series(0.0, index=r.index) if kind == "crypto" else d["cash"].reindex(r.index).fillna(0.0)
        tb = d["cash"]
        hold, _ = hold_returns(d, label, r.index)
        f = float(expo.reindex(r.index).fillna(0).loc["2022-01-01":"2025-12-31"].mean())
        matched = f * hold + (1 - f) * cash
        fe = float(expo.reindex(r.index).fillna(0).loc[EARLY[kind][0]:EARLY[kind][1]].mean() or 0.0)
        matched_early = fe * hold + (1 - fe) * cash
        rec = {"strategy": name, "source": src, "link": REPO[src] + file, "market": label,
               "time_in_market_2022_25": round(f, 3), "trades": n,
               "per_year_2022_24": per_year(r, "2022-01-01", "2024-12-31"), "per_year_2025": per_year(r, "2025-01-01", "2025-12-31"),
               "per_year_early": per_year(r, *EARLY[kind]), "early_period": "-".join(x[:4] for x in EARLY[kind]),
               "per_year_2026": per_year(r, "2026-01-01", "2026-12-31"),
               "hold_per_year_2022_24": per_year(hold, "2022-01-01", "2024-12-31"), "hold_per_year_2025": per_year(hold, "2025-01-01", "2025-12-31"),
               "matched_per_year_2022_25": per_year(matched, "2022-01-01", "2025-12-31"),
               "per_year_2022_25": per_year(r, "2022-01-01", "2025-12-31"),
               "matched_per_year_early": per_year(matched_early, *EARLY[kind]),
               "tbills_2022_24": per_year(tb, "2022-01-01", "2024-12-31"), "tbills_2025": per_year(tb, "2025-01-01", "2025-12-31"),
               "tbills_early": per_year(tb, *EARLY[kind])}
        x = S.window(r, ("2022-01-01", "2025-12-31"))
        st = stats(x, 365, S.RF) if len(x) > 30 else {}
        rec["worst_drop_2022_25"], rec["sharpe_2022_25"] = st.get("max_drawdown"), st.get("sharpe")
        e = rec["per_year_early"]
        rec["held_up"] = bool(rec["per_year_2022_24"] > rec["tbills_2022_24"] and rec["per_year_2025"] > rec["tbills_2025"]
                              and (np.isnan(e) or (e > rec["tbills_early"] and e > rec["matched_per_year_early"]))
                              and rec["per_year_2022_25"] > rec["matched_per_year_2022_25"])
        rec["twenty_pct"] = bool(rec["per_year_2022_24"] >= 0.2 and rec["per_year_2025"] >= 0.2)
        out.append(rec)
        keep[(name, label)] = (r, expo, hold, cash)
    return pd.DataFrame(out), keep


def random_timing(r_hold, cash, expo, fee, n=300, seed=7):
    rng = np.random.default_rng(seed)
    on = (expo > 0.5).astype(float)
    sw = max(int((on.diff().abs() > 0).sum()), 1)
    block = max(int(len(on) / sw), 2)
    res = []
    for _ in range(n):
        pick = rng.random(int(np.ceil(len(on) / block))) < on.mean()
        x = pd.Series(np.repeat(pick, block)[: len(on)].astype(float), index=on.index)
        held = x.shift(1).fillna(0.0)
        rr = held * r_hold + (1 - held) * cash - x.diff().abs().fillna(0.0) * fee
        res.append(per_year(rr, "2022-01-01", "2025-12-31"))
    return np.array(res)


def random_picks(d, W, n=300, seed=9):
    """Same rebalance dates and number of funds held, but the funds picked at random."""
    rng = np.random.default_rng(seed)
    cols = list(W.columns)
    k = (W > 0).sum(axis=1).to_numpy()
    res = []
    for _ in range(n):
        Wr = pd.DataFrame(0.0, index=W.index, columns=cols)
        for i, t in enumerate(W.index):
            if k[i]:
                Wr.loc[t, list(rng.choice(cols, size=int(k[i]), replace=False))] = 1.0 / k[i]
        r, _ = run_weights(d, Wr)
        res.append(per_year(r, "2022-01-01", "2025-12-31"))
    return np.array(res)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    d = load()
    rows = etf_strategies(d) + crypto_strategies(d)
    rows += [r for b in ("SPY", "QQQ") if b in d["etf"] for r in quanttrading(d["etf"][b], f"ETFs: {b}", ETF_FEE)]
    df, keep = evaluate(d, rows)
    n_trials = PRIOR_TRIALS + len(df)
    luck = []
    for i, rec in df[df.held_up].iterrows():
        r, expo, hold, cash = keep[(rec.strategy, rec.market)]
        fee = CRYPTO_FEE if rec.market.startswith("Coinbase") else ETF_FEE
        e = expo.reindex(r.index).fillna(0.0)
        W = WEIGHTS.get((rec.strategy, rec.market))
        null = random_picks(d, W) if W is not None else random_timing(hold, cash, e, fee)
        df.loc[i, "luck_check"] = "random picks" if W is not None else "random timing"
        df.loc[i, "share_random_timing_beat"] = float((null >= rec.per_year_2022_25).mean())
        x = S.window(r, ("2022-01-01", "2025-12-31"))
        sr = x.mean() / x.std() * np.sqrt(365) if x.std() > 0 else 0
        dsr = S.deflated_sharpe(sr / np.sqrt(365), n_trials, 0.5 / 365, len(x), float(x.skew()), float(x.kurt() + 3))
        df.loc[i, "deflated_sharpe_prob"] = dsr
        luck.append(rec.strategy + " / " + rec.market)
    df.to_csv(OUT / "public_strategies.csv", index=False)
    eq = {f"{k[0]} | {k[1]}": (100 * (1 + S.window(v[0], ("2022-01-01", "2026-12-31"))).cumprod()).resample("ME").last()
          for k, v in keep.items() if df[(df.strategy == k[0]) & (df.market == k[1])].held_up.any()}
    if eq:
        pd.DataFrame(eq).to_csv(OUT / "held_up_100.csv")
    (OUT / "meta.json").write_text(json.dumps({"trials_total": int(n_trials), "new_trials": int(len(df)), "luck_checked": luck}, indent=1))
    cols = ["strategy", "market", "per_year_2022_24", "per_year_2025", "per_year_early", "per_year_2026", "hold_per_year_2022_24",
            "matched_per_year_2022_25", "worst_drop_2022_25", "time_in_market_2022_25", "held_up"]
    with open(ROOT / "results" / "ROUND7.md", "w") as fh:
        fh.write("# Round 7: public GitHub strategies\n\n" + (__doc__ or "") + "\n\n" + R2.md(df[cols], False) + "\n")
    print(df[cols].to_string())


if __name__ == "__main__":
    main()
