"""Round 5: aiming for about 20% a year with things a US resident can buy at an ordinary broker or on Coinbase.

    python -m tradelab.round5            # development: rank on 2022-24, check on 2025; 2026 cut off before anything runs
    python -m tradelab.round5 --final    # one-time 2026 check of the candidates the last dev run wrote, plus luck checks

Families (all long only, idle money in T-bills, real ETF prices from Yahoo, US costs):
  1. stock_trend: hold a Nasdaq or S&P ETF (1x, 2x or 3x: QQQ/QLD/TQQQ, SPY/SSO/UPRO) while the unlevered index is above
     its N-day average (checked daily or weekly, with an optional 2% band); T-bills otherwise. Faber (2007) "A Quantitative
     Approach to Tactical Asset Allocation"; leveraged versions in Gayed & Bilello (2016) "Leverage for the Long Run".
  2. btc_lev_trend: Bitcoin through an ETF at 1x, 1.5x or 2x while the Bitcoin trend rule is on (2x as a daily-reset
     fund like BITX: 1.85%/yr fee; 1.5x as margin at T-bills + 1.5%). Round 3's rule plus round 4's choppiness lesson.
  3. dual_momentum: each month hold whichever of a few assets did best over 3-12 months, if it beat T-bills; else T-bills.
     Antonacci (2014) "Dual Momentum Investing". Menus include Bitcoin, Nasdaq, S&P, gold and long Treasuries.
  4. hfea: 55% 3x Nasdaq / 45% 3x long Treasuries, rebalanced quarterly (the "Hedgefundie" portfolio), with and without a
     trend filter on each leg.
  5. blend: fixed mixes of the best rule from each family above plus hedged staked Ether (staking rewards and T-bills
     only, no funding, so it is a floor), rebalanced monthly.
Long-short momentum among the US-futures coins was tested in round 3 (15 coins on Coinbase Derivatives) and was weak, so
it isn't repeated here.

Costs: ETFs 0.02% a trade plus 0.03% slippage; Bitcoin ETF the same; leveraged funds' fees are inside their prices.
Nothing here connects to an exchange or account, holds keys or places orders.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from . import round2 as R2
from . import sweep as S
from .data import signals as SG
from .metrics import stats

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "round5"
CAND = ROOT / "results" / "round5_candidates.json"
RF = S.RF
PRIOR_TRIALS = 2527 + 1206 + 35 + 8502 + 29
COST = 5.0 / 1e4
TICKERS = ["QQQ", "QLD", "TQQQ", "SPY", "SSO", "UPRO", "TLT", "TMF", "GLD", "BTC-USD", "ETH-USD", "IBIT", "BITX", "^IRX"]
FOLDS3, FOLDS4 = R2.FOLDS, R2.FOLDS + [("2025-01-01", "2025-12-31")]


def yahoo_total_return(sym: str) -> pd.Series:
    """Full history with dividends reinvested (Yahoo's adjusted close). The round 5 search used plain closes over 10 years,
    which leaves out dividends (about 2-4% a year for SPY and TLT)."""
    from .data.http import get_json
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{sym.replace('^', '%5E')}"
           "?period1=0&period2=9999999999&interval=1d&events=div%7Csplit&includeAdjustedClose=true")
    res = get_json(url, cache=False)["chart"]["result"][0]
    ind = res["indicators"]
    vals = (ind.get("adjclose") or [{}])[0].get("adjclose") or ind["quote"][0]["close"]
    s = pd.Series(vals, index=pd.to_datetime(res["timestamp"], unit="s", utc=True), dtype=float)
    return SG._daily(s.dropna())


def load(final: bool, total_return: bool = False, start: str = "2015-01-01", tickers=None) -> dict:
    px = {}
    for t in (tickers or TICKERS):
        try:
            px[t] = yahoo_total_return(t) if total_return else SG._yahoo(t)
        except Exception as e:  # noqa: BLE001
            print(t, "unavailable:", e)
    idx = pd.date_range(pd.Timestamp(start, tz="UTC"), pd.Timestamp.now(tz="UTC").normalize(), freq="D")
    P = pd.DataFrame({k: v for k, v in px.items()}).reindex(idx).ffill()  # weekends carry Friday's close
    irx = P.pop("^IRX") if "^IRX" in P else pd.Series(np.nan, index=idx)
    cash = (irx / 100 / 360).fillna(RF / 365)
    try:
        st = SG.fred("DTB3")
        cash = (st.reindex(idx, method="ffill") / 100 / 360).combine_first(cash)
    except Exception as e:  # noqa: BLE001
        print("DTB3 unavailable, using ^IRX:", e)
    try:
        from .round4 import staking_apr
        stake = staking_apr().reindex(idx, method="ffill")
    except Exception as e:  # noqa: BLE001
        print("staking APR unavailable:", e)
        stake = pd.Series(np.nan, index=idx)
    if not final:
        cut = pd.Timestamp("2026-01-01", tz="UTC")
        P, cash, stake = P[P.index < cut], cash[cash.index < cut], stake[stake.index < cut]
    return {"P": P, "cash": cash.fillna(RF / 365), "stake": stake.fillna(3.0)}


# --------------------------------------------------------------------------- building blocks

def daily_ret(d, t):
    return d["P"][t].pct_change(fill_method=None).fillna(0.0)


def synth_lev(d, base: str, L: float, fee: float, borrow_spread: float | None = None):
    """Daily-reset L-times fund on `base` (fee a year); or, with borrow_spread, margin borrowing at T-bills + spread."""
    r = daily_ret(d, base)
    if borrow_spread is None:
        return L * r - (L - 1) * d["cash"] - fee / 365
    return L * r - (L - 1) * (d["cash"] + borrow_spread / 360)


def hold_when(d, r: pd.Series, on: pd.Series) -> pd.Series:
    """Earn r while `on` (decided at yesterday's close), T-bills otherwise; 0.05% per switch."""
    on = on.reindex(r.index).fillna(0.0).astype(float)
    held = on.shift(1).fillna(0.0)
    return held * r + (1 - held) * d["cash"] - on.diff().abs().fillna(0.0) * COST


def sma_on(price: pd.Series, n: int, band: float, check: str) -> pd.Series:
    sma = price.rolling(n, min_periods=n).mean()
    up, dn = price > sma * (1 + band), price < sma * (1 - band)
    state = pd.Series(np.nan, index=price.index)
    state[up], state[dn] = 1.0, 0.0
    state = state.ffill().fillna(0.0)
    if check == "W":
        state = state.resample("W-FRI").last().reindex(price.index).ffill().fillna(0.0)
    return state


def btc_on(btc: pd.Series, rule: str) -> pd.Series:
    share = sum((btc > btc.rolling(n, min_periods=n).mean()).astype(float) for n in (20, 50, 100, 150, 200)) / 5
    if rule == "scaled":
        x = share
    elif rule == "binary":
        x = (share >= 0.6).astype(float)
    else:  # binary, and only while Bitcoin moved in a fairly straight line over 30 days (round 4's 2025 lesson)
        move = btc.diff().abs().rolling(30, min_periods=30).sum()
        er = (btc - btc.shift(30)).abs() / move
        x = ((share >= 0.6) & (er > 0.15)).astype(float)
    return x.resample("W-SUN").last().reindex(btc.index).ffill().fillna(0.0)


# --------------------------------------------------------------------------- families

STOCKS = {"nasdaq": ("QQQ", {1: "QQQ", 2: "QLD", 3: "TQQQ"}), "sp500": ("SPY", {1: "SPY", 2: "SSO", 3: "UPRO"})}


def stock_trend(d, index: str, L: int, n: int, band: float, check: str):
    base, funds = STOCKS[index]
    fund = funds[L]
    r = daily_ret(d, fund) if d["P"][fund].notna().sum() > 1000 else synth_lev(d, base, L, 0.0095)
    return hold_when(d, r, sma_on(d["P"][base], n, band, check))


def btc_lev_trend(d, L: float, rule: str):
    btc = d["P"]["BTC-USD"]
    if L == 1:
        r = daily_ret(d, "BTC-USD") - 0.0025 / 365  # spot ETF fee
    elif L == 2:
        r = synth_lev(d, "BTC-USD", 2.0, 0.0185)
    else:
        r = synth_lev(d, "BTC-USD", L, 0.0025, borrow_spread=0.015)
    return hold_when(d, r, btc_on(btc, rule))


MENUS = {"btc_qqq": ["BTC-USD", "QQQ"], "btc_qqq_gld": ["BTC-USD", "QQQ", "GLD"],
         "btc_qqq_spy_gld_tlt": ["BTC-USD", "QQQ", "SPY", "GLD", "TLT"], "qqq_spy_gld_tlt": ["QQQ", "SPY", "GLD", "TLT"],
         "tqqq_btc": ["TQQQ", "BTC-USD"]}


def dual_momentum(d, menu: str, lookback: int, top: int, day: int = 1, abs_filter: bool = True, names=None,
                  weights_out: bool = False):
    names = names or MENUS[menu]
    P = d["P"][names]
    R = P.pct_change(fill_method=None).fillna(0.0)
    mom = P.shift(1) / P.shift(1 + lookback) - 1
    cash_mom = d["cash"].rolling(lookback).sum().shift(1)
    W = pd.DataFrame(0.0, index=P.index, columns=names)
    month_starts = P.index[P.index.day == day]
    for t in month_starts:
        m = mom.loc[t].dropna()
        if abs_filter:
            m = m[m > cash_mom.get(t, 0.0)]
        m = m.sort_values(ascending=False)
        if len(m):
            W.loc[t, m.index[:top]] = 1.0 / top
    W = W.loc[month_starts].reindex(P.index).ffill().fillna(0.0)
    held = W.shift(1).fillna(0.0)
    r = (held * R).sum(axis=1) + (1 - held.sum(axis=1)) * d["cash"]
    r = r - W.diff().abs().sum(axis=1).fillna(0.0) * COST
    return (r, W) if weights_out else r


def _ret(r, a, b):
    return float((1 + S.window(r, (a, b))).prod() - 1)


def cmd_luck_dm(params=None):
    """Luck checks for round 5's pick: monthly switching between QQQ, SPY, GLD and TLT. Run on prices with dividends
    reinvested, back to 2005 (history the search never saw). Lookbacks count calendar days: 126 is about 4 months."""
    params = params or {"menu": "qqq_spy_gld_tlt", "lookback": 126, "top": 1}
    names = MENUS[params["menu"]]
    d = load(final=True, total_return=True, start="2004-01-01", tickers=names + ["^IRX"])
    for t in TICKERS:
        if t not in d["P"]:
            d["P"][t] = np.nan
    OUT.mkdir(parents=True, exist_ok=True)
    base, W = dual_momentum(d, **params, weights_out=True)
    periods = {"2005_21": ("2005-01-01", "2021-12-31"), "2022_25": ("2022-01-01", "2025-12-31"), "2026": S.HOLD,
               "2005_26": ("2005-01-01", "2026-12-31")}
    years = {k: int(v[1][:4]) - int(v[0][:4]) + 1 for k, v in periods.items()}
    yearly = {str(y): _ret(base, f"{y}-01-01", f"{y}-12-31") for y in range(2005, 2027)}
    rows = []

    def add(check, r):
        row = {"check": check}
        for k, v in periods.items():
            tot = _ret(r, *v)
            row[f"per_year_{k}"] = (1 + tot) ** (1 / years[k]) - 1
        row["worst_drop_2005_26"] = stats(S.window(r, periods["2005_26"]), 365, RF).get("max_drawdown")
        rows.append(row)

    add("the rule as paper traded (126 calendar days, about 4 months)", base)
    for day in (8, 15, 22):
        add(f"switch on day {day} of the month instead of day 1", dual_momentum(d, **params, day=day))
    for lb in (30, 61, 91, 152, 182, 213, 243, 273, 304, 365):
        add(f"{lb}-day lookback (about {round(lb / 30.4)} months)", dual_momentum(d, params["menu"], lb, params["top"]))
    add("hold the top 2 instead of the top 1", dual_momentum(d, params["menu"], params["lookback"], 2))
    add("no T-bill filter (always hold the best)", dual_momentum(d, **params, abs_filter=False))
    for k, r in {"QQQ buy and hold": daily_ret(d, "QQQ"), "SPY buy and hold": daily_ret(d, "SPY"),
                 "equal mix of the four, monthly": _fixed_mix(d, {t: daily_ret(d, t) for t in names}, {t: 0.25 for t in names}),
                 "60/40 SPY/TLT, monthly": _fixed_mix(d, {"SPY": daily_ret(d, "SPY"), "TLT": daily_ret(d, "TLT")}, {"SPY": 0.6, "TLT": 0.4}),
                 "T-bills": d["cash"]}.items():
        add(f"benchmark: {k}", r)
    rng = np.random.default_rng(11)
    months = W.index[(W.index.day == 1) & (W.index >= "2005-01-01")]
    in_cash = float((W.loc[months].sum(axis=1) == 0).mean())
    R = d["P"][names].pct_change(fill_method=None).fillna(0.0)
    null = []
    for _ in range(1000):
        Wr = pd.DataFrame(0.0, index=months, columns=names)
        for t in months:
            if rng.random() >= in_cash:
                Wr.loc[t, names[rng.integers(len(names))]] = 1.0
        Wr = Wr.reindex(d["P"].index).ffill().fillna(0.0)
        held = Wr.shift(1).fillna(0.0)
        rr = (held * R).sum(axis=1) + (1 - held.sum(axis=1)) * d["cash"] - Wr.diff().abs().sum(axis=1).fillna(0.0) * COST
        null.append({k: _ret(rr, *v) for k, v in periods.items()})
    null = pd.DataFrame(null)
    beat = {k: float((null[k] >= _ret(base, *v)).mean()) for k, v in periods.items()}
    out = pd.DataFrame(rows)
    out.to_csv(OUT / "luck_dual_momentum.csv", index=False)
    held_names = W.loc[months].idxmax(axis=1).where(W.loc[months].sum(axis=1) > 0, "T-bills")
    pd.DataFrame({"month": months.strftime("%Y-%m"), "held": held_names.values}).to_csv(OUT / "dual_momentum_holdings.csv", index=False)
    lbs = out[out.check.str.contains("lookback")]
    summary = {"params": params, "data": "Yahoo adjusted close (dividends reinvested), 2004 onward", "yearly": yearly,
               "months_in_tbills": in_cash, "share_random_beat": beat,
               "random_null_median_per_year": {k: float((1 + null[k].median()) ** (1 / years[k]) - 1) for k in periods},
               "lookbacks_per_year_2005_26": {"min": float(lbs.per_year_2005_26.min()), "max": float(lbs.per_year_2005_26.max())}}
    (OUT / "luck_dual_momentum.json").write_text(json.dumps(summary, indent=1))
    with open(ROOT / "results" / "ROUND5.md", "a") as fh:
        fh.write("\n## Luck checks: monthly switching between Nasdaq, S&P, gold and Treasuries (dividends included, 2005-26)\n\n"
                 + R2.md(out, False)
                 + "\n\nShare of 1,000 random monthly picks (same four funds, same share of months in T-bills) that did "
                 + "at least as well: " + ", ".join(f"{k} {v:.0%}" for k, v in beat.items()) + ".\n"
                 + "\nYear by year: " + ", ".join(f"{y} {v:+.1%}" for y, v in yearly.items()) + "\n")
    print(out.to_string())
    print(json.dumps(summary, indent=1))


def hfea(d, trend: bool):
    rq = daily_ret(d, "TQQQ") if d["P"]["TQQQ"].notna().sum() > 1000 else synth_lev(d, "QQQ", 3, 0.0095)
    rt = daily_ret(d, "TMF") if d["P"]["TMF"].notna().sum() > 1000 else synth_lev(d, "TLT", 3, 0.0095)
    if trend:
        rq = hold_when(d, rq, sma_on(d["P"]["QQQ"], 200, 0.0, "W"))
        rt = hold_when(d, rt, sma_on(d["P"]["TLT"], 200, 0.0, "W"))
    return _fixed_mix(d, {"q": rq, "t": rt}, {"q": 0.55, "t": 0.45}, "QS")


def hedged_eth_floor(d):
    """Hedged staked Ether counting only staking (25% commission) and T-bills on a third as margin; no funding."""
    return (d["stake"] / 100 / 365 * 0.75 + d["cash"] / 3) / (1 + 1 / 3)


def _fixed_mix(d, legs: dict, w: dict, freq: str = "MS"):
    """Rebalance to fixed weights at each period start; legs drift in between."""
    idx = next(iter(legs.values())).index
    R = pd.DataFrame(legs).reindex(idx).fillna(0.0)
    reb = set(pd.date_range(idx[0], idx[-1], freq=freq).normalize())
    cur = pd.Series(w, dtype=float)
    out = np.zeros(len(idx))
    for i, t in enumerate(idx):
        r = R.iloc[i]
        g = float((cur * r).sum())
        out[i] = g
        cur = cur * (1 + r) / (1 + g if g > -0.99 else 0.01)
        if t in reb:
            out[i] -= float((pd.Series(w) - cur).abs().sum()) * COST
            cur = pd.Series(w, dtype=float)
    return pd.Series(out, index=idx)


def variants(d):
    for index in STOCKS:
        for L in (1, 2, 3):
            for n in (50, 100, 150, 200):
                for band in (0.0, 0.02):
                    for check in ("D", "W"):
                        p = {"index": index, "L": L, "n": n, "band": band, "check": check}
                        yield "stock_trend", p, (lambda p=p: stock_trend(d, **p))
        for L in (1, 2, 3):
            base, funds = STOCKS[index]
            p = {"index": index, "L": L, "n": 0, "band": 0.0, "check": "buy_and_hold"}
            f = funds[L]
            yield "stock_trend", p, (lambda f=f, base=base, L=L: daily_ret(d, f) if d["P"][f].notna().sum() > 1000
                                     else synth_lev(d, base, L, 0.0095))
    for L in (1.0, 1.5, 2.0):
        for rule in ("scaled", "binary", "binary_straight"):
            p = {"L": L, "rule": rule}
            yield "btc_lev_trend", p, (lambda p=p: btc_lev_trend(d, **p))
    for menu in MENUS:
        for lb in (63, 126, 252):
            for top in (1, 2):
                if top > len(MENUS[menu]) - 1:
                    continue
                p = {"menu": menu, "lookback": lb, "top": top}
                yield "dual_momentum", p, (lambda p=p: dual_momentum(d, **p))
    for tr in (False, True):
        yield "hfea", {"trend": tr}, (lambda tr=tr: hfea(d, tr))


def blend_variants(d, best: dict):
    """Mixes of each family's best rule (picked on 2022-24 fitness only) and the hedged Ether floor."""
    legs = {k: v for k, v in best.items()}
    legs["hedged_eth"] = hedged_eth_floor(d)
    mixes = {"btc50_stock50": {"btc_lev_trend": 0.5, "stock_trend": 0.5},
             "btc33_stock33_eth33": {"btc_lev_trend": 1 / 3, "stock_trend": 1 / 3, "hedged_eth": 1 / 3},
             "btc25_stock25_dual25_eth25": {"btc_lev_trend": 0.25, "stock_trend": 0.25, "dual_momentum": 0.25, "hedged_eth": 0.25},
             "stock60_eth40": {"stock_trend": 0.6, "hedged_eth": 0.4},
             "btc40_stock40_eth20": {"btc_lev_trend": 0.4, "stock_trend": 0.4, "hedged_eth": 0.2}}
    for name, w in mixes.items():
        if all(k in legs for k in w):
            p = {"mix": name, "legs": {k: best_names.get(k, k) for k in w}}
            yield "blend", p, (lambda w=w: _fixed_mix(d, {k: legs[k] for k in w}, w))


best_names: dict = {}


# --------------------------------------------------------------------------- run

def metrics(r: pd.Series) -> dict:
    m = R2.metrics(r)
    from .round4 import fitness, fold_sharpe
    m["fold_2025"] = fold_sharpe(S.window(r, FOLDS4[-1]))
    m["fitness3"], m["fitness4"] = fitness(r, FOLDS3), fitness(r, FOLDS4)
    x = S.window(r, ("2022-01-01", "2025-12-31"))
    m["cagr_2022_25"] = stats(x, 365, RF).get("cagr", np.nan) if len(x) > 60 else np.nan
    m["maxdd_2022_25"] = stats(x, 365, RF).get("max_drawdown", np.nan) if len(x) > 60 else np.nan
    for y in (2022, 2023, 2024, 2025):
        m[f"return_{y}"] = float((1 + S.window(r, (f"{y}-01-01", f"{y}-12-31"))).prod() - 1)
    return m


def all_variants(d, rows_so_far=None):
    """Fixed families, then blends built from each family's best on 2022-24 fitness."""
    out = []
    for fam, p, f in variants(d):
        out.append((fam, p, f()))
    best = {}
    for fam in ("btc_lev_trend", "stock_trend", "dual_momentum"):
        cand = [(m, p, r) for (fm, p, r) in out if fm == fam and p.get("check") != "buy_and_hold"
                for m in [metrics(r)["fitness3"]]]
        if cand:
            m, p, r = max(cand, key=lambda x: x[0])
            best[fam] = r
            best_names[fam] = json.dumps(p, sort_keys=True)
    for fam, p, f in blend_variants(d, best):
        out.append((fam, p, f()))
    return out


def cmd_dev():
    d = load(final=False)
    OUT.mkdir(parents=True, exist_ok=True)
    rows, series = [], {}
    for fam, p, r in all_variants(d):
        key = (fam, json.dumps(p, sort_keys=True))
        series[key] = r
        rows.append({"family": fam, "params": key[1], **metrics(r)})
    df = pd.DataFrame(rows)
    n_trials = PRIOR_TRIALS + len(df)
    var_sr = float(df["train_sr_daily"].var())
    df["deflated_sharpe_prob"] = [S.deflated_sharpe(r.train_sr_daily, n_trials, var_sr, int(r.train_days), r.train_skew,
                                                    r.train_kurt) if pd.notna(r.train_sr_daily) else np.nan for r in df.itertuples()]
    df["hit_20pct_both"] = (df.train_cagr >= 0.20) & (df.val_cagr >= 0.20)
    df.to_csv(OUT / "variants.csv", index=False)
    from .round4 import _decorrelated
    # Candidates fixed here, before 2026 exists in this process: top 3 by 2022-24 fitness among those that beat T-bills in
    # 2022-24 and 2025, then top 2 by 2022-25 fitness, skipping near-duplicates (daily correlation above 0.9).
    a = df[(df.train_cagr > RF) & (df.val_cagr > RF)].sort_values("fitness3", ascending=False)
    ca, picked = _decorrelated(a, series, 3)
    b = df[df.cagr_2022_25 > RF].sort_values("fitness4", ascending=False)
    cb, _ = _decorrelated(b, series, 2, picked)
    cands = [{"family": r.family, "params": json.loads(r.params), "stream": s} for s, rr in (("A", ca), ("B", cb)) for r in rr]
    CAND.write_text(json.dumps(cands, indent=1))
    fam = df.groupby("family").agg(variants=("params", "size"), best_train_cagr=("train_cagr", "max"),
                                   best_val_cagr=("val_cagr", "max"), best_deflated=("deflated_sharpe_prob", "max"))
    fam["beat_tbills_both"] = df[(df.train_cagr > RF) & (df.val_cagr > RF)].groupby("family").size().reindex(fam.index).fillna(0).astype(int)
    fam["hit_20pct_both"] = df[df.hit_20pct_both].groupby("family").size().reindex(fam.index).fillna(0).astype(int)
    fam.to_csv(OUT / "families.csv")
    lines = ["# Round 5: aiming for ~20% a year, US-tradable", "",
             f"Variants: {len(df)}; all variants since round 1: {n_trials:,}. Best deflated probability {df.deflated_sharpe_prob.max():.2f}.", "",
             R2.md(fam), "", "## Best 20 by fitness on 2022-24", "",
             R2.md(df.sort_values("fitness3", ascending=False).head(20)[
                 ["family", "params", "train_cagr", "train_maxdd", "val_cagr", "val_maxdd", "fitness3"]], False), "",
             "## Candidates for the one-time 2026 check (fixed before 2026 was loaded)", ""]
    lines += [f"- [{c['stream']}] {c['family']} {json.dumps(c['params'])}" for c in cands] or ["- none"]
    (ROOT / "results" / "ROUND5.md").write_text("\n".join(lines) + "\n")


def _lookup(d, fam, params):
    for f2, p, r in all_variants(d):
        if f2 == fam and json.dumps(p, sort_keys=True) == json.dumps(params, sort_keys=True):
            return r
    raise KeyError((fam, params))


def random_timing_null(d, r_asset: pd.Series, on: pd.Series, n=200, seed=3):
    """Same asset and the same number of days invested in each year, but the days in market placed at random in blocks
    of the rule's typical holding length: does the timing matter, or just how often it was in?"""
    rng = np.random.default_rng(seed)
    on = on.reindex(r_asset.index).fillna(0.0)
    switches = max(int((on.diff().abs() > 0).sum()), 1)
    block = max(int(len(on) / switches), 5)
    out = []
    for _ in range(n):
        frac = float(on.mean())
        blocks = int(np.ceil(len(on) / block))
        pick = rng.random(blocks) < frac
        x = pd.Series(np.repeat(pick, block)[: len(on)].astype(float), index=on.index)
        rr = hold_when(d, r_asset, x)
        out.append({"2022_25": float((1 + S.window(rr, ("2022-01-01", "2025-12-31"))).prod() - 1),
                    "2026": float((1 + S.window(rr, S.HOLD)).prod() - 1)})
    return pd.DataFrame(out)


def cmd_final():
    cands = json.loads(CAND.read_text())
    d = load(final=True)
    OUT.mkdir(parents=True, exist_ok=True)
    allv = {(f, json.dumps(p, sort_keys=True)): r for f, p, r in all_variants(d)}
    rows, checks, eq = [], [], {}
    for c in cands:
        key = (c["family"], json.dumps(c["params"], sort_keys=True))
        r = allv[key]
        h = S.window(r, S.HOLD)
        rows.append({"stream": c["stream"], "family": c["family"], "params": key[1],
                     "return_2026": float((1 + h).prod() - 1),
                     "worst_drop_2026": stats(h, 365, RF).get("max_drawdown") if len(h) > 30 else np.nan,
                     **{f"return_{y}": float((1 + S.window(r, (f"{y}-01-01", f"{y}-12-31"))).prod() - 1) for y in (2022, 2023, 2024, 2025)}})
        eq[f"{c['family']} {key[1]}"] = (100 * (1 + S.window(r, ("2022-01-01", "2026-12-31"))).cumprod()).resample("ME").last()
        p = c["params"]
        if c["family"] == "stock_trend" and p.get("n"):
            for n2 in sorted({max(50, p["n"] - 50), p["n"] + 50} - {p["n"]}):
                rr = stock_trend(d, p["index"], p["L"], n2, p["band"], p["check"])
                checks.append({"candidate": f"{c['family']} {key[1]}", "check": f"{n2}-day average instead",
                               "return_2022_25": float((1 + S.window(rr, ("2022-01-01", "2025-12-31"))).prod() - 1),
                               "return_2026": float((1 + S.window(rr, S.HOLD)).prod() - 1)})
            base, funds = STOCKS[p["index"]]
            fund = funds[p["L"]]
            ra = daily_ret(d, fund) if d["P"][fund].notna().sum() > 1000 else synth_lev(d, base, p["L"], 0.0095)
            null = random_timing_null(d, ra, sma_on(d["P"][base], p["n"], p["band"], p["check"]))
            checks.append({"candidate": f"{c['family']} {key[1]}", "check": "share of 200 random-timing versions that beat it",
                           "return_2022_25": float((null["2022_25"] >= (1 + S.window(r, ("2022-01-01", "2025-12-31"))).prod() - 1).mean()),
                           "return_2026": float((null["2026"] >= rows[-1]["return_2026"]).mean())})
        if c["family"] == "btc_lev_trend":
            btc = d["P"]["BTC-USD"]
            L = p["L"]
            ra = (daily_ret(d, "BTC-USD") if L == 1 else synth_lev(d, "BTC-USD", L, 0.0185 if L == 2 else 0.0025,
                                                                   None if L == 2 else 0.015))
            null = random_timing_null(d, ra, btc_on(btc, p["rule"]))
            checks.append({"candidate": f"{c['family']} {key[1]}", "check": "share of 200 random-timing versions that beat it",
                           "return_2022_25": float((null["2022_25"] >= (1 + S.window(r, ("2022-01-01", "2025-12-31"))).prod() - 1).mean()),
                           "return_2026": float((null["2026"] >= rows[-1]["return_2026"]).mean())})
    bench = {"QQQ buy and hold": daily_ret(d, "QQQ"), "Bitcoin buy and hold": daily_ret(d, "BTC-USD"), "T-bills": d["cash"]}
    for k, r in bench.items():
        h = S.window(r, S.HOLD)
        rows.append({"stream": "benchmark", "family": "benchmark", "params": k, "return_2026": float((1 + h).prod() - 1),
                     "worst_drop_2026": stats(h, 365, RF).get("max_drawdown") if len(h) > 30 else np.nan})
    pd.DataFrame(rows).to_csv(OUT / "holdout_2026.csv", index=False)
    pd.DataFrame(checks).to_csv(OUT / "luck_checks.csv", index=False)
    if eq:
        pd.DataFrame(eq).to_csv(OUT / "holdout_100.csv")
    with open(ROOT / "results" / "ROUND5.md", "a") as fh:
        fh.write("\n## 2026 holdout (run once)\n\n" + R2.md(pd.DataFrame(rows), False) + "\n\n## Luck checks\n\n"
                 + (R2.md(pd.DataFrame(checks), False) if checks else "None applicable.") + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--luck-dm", action="store_true")
    a = ap.parse_args()
    if a.luck_dm:
        return cmd_luck_dm()
    cmd_final() if a.final else cmd_dev()


if __name__ == "__main__":
    main()
