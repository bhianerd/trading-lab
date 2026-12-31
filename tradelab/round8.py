"""Round 8: three published effects that could plausibly reach 20% a year with ETFs at an ordinary US broker.

    python -m tradelab.round8

Each rule is fixed from its paper before any return is computed here (14 versions in all):
  A. Selling volatility only in calm markets (Simon & Campasano 2014, "The VIX Futures Basis: Evidence and Trading
     Strategies"; Whaley 2013). Hold SVXY (short VIX futures; -1x until Feb 2018, -0.5x since) while VIX is below its
     3-month version VIX3M (futures in contango), T-bills otherwise. Versions: ratio < 1, ratio < 0.95, and ratio < 1 with
     SPY above its 200-day average. The same calm-market filter is also used to time QQQ and 2x QLD.
  B. The overnight effect (Cooper, Cliff & Gulen 2008; Kelly & Clark 2011; Lou, Polk & Skouras 2019): nearly all of the
     stock market's gain has come overnight. Buy at the close, sell at the next open: SPY, QQQ, and QQQ only while it's
     above its 200-day average. Costs 0.01% a side (these ETFs trade with a one-cent spread) on every trade.
  C. Volatility-managed exposure (Moreira & Muir 2017, "Volatility-Managed Portfolios"): hold target volatility / last
     month's volatility of SPY or QQQ, capped, rebalanced daily (0.05% on each change). Leverage above 1x is borrowed at
     T-bills + 1.5% (a typical broker margin rate). Versions: SPY 15% target 2x cap, QQQ 20% target 2x cap, QQQ 25% target
     3x cap, and QQQ 20% / 2x cap with a 200-day trend filter.
Signals use data up to the previous close (VIX settles 15 minutes after stocks, so VIX rules wait one extra day).
Protocol as before: rank 2022-24, confirm 2025, earlier years 2005-21 (SVXY from 2012), 2026 shown. "Held up" = beat T-bills
in all three periods and beat the matched benchmark (same asset, same average exposure) in 2022-25 and in the earlier
years. Luck checks for those that held up: random timing at the same exposure, or constant leverage at the same average.
Nothing here connects to an exchange or account, holds keys or places orders.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import round2 as R2
from . import round7 as R7
from . import sweep as S
from .metrics import stats

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "round8"
PRIOR_TRIALS = R7.PRIOR_TRIALS + 80
ETF_FEE, OVERNIGHT_FEE, MARGIN_SPREAD = 0.0005, 0.0001, 0.015
TICKERS = ["SPY", "QQQ", "QLD", "SVXY", "^VIX", "^VIX3M", "^IRX"]


def load() -> dict:
    px = {}
    for t in TICKERS:
        try:
            px[t] = R7.yahoo_ohlc(t)
        except Exception as e:  # noqa: BLE001
            print(t, "unavailable:", e)
    td = px["SPY"].index
    tb = (px["^IRX"]["close"].reindex(td).ffill() / 100).fillna(S.RF) if "^IRX" in px else pd.Series(S.RF, index=td)
    return {"px": px, "td": td, "tbill_rate": tb}


def to_calendar(r_td: pd.Series, d, idle: pd.Series | None = None) -> pd.Series:
    """Trading-day returns onto calendar days; idle share earns T-bills every calendar day."""
    cal = pd.date_range(r_td.index[0], r_td.index[-1], freq="D")
    r = r_td.reindex(cal).fillna(0.0)
    if idle is not None:
        rate = d["tbill_rate"].reindex(cal).ffill() / 360
        r = r + idle.reindex(cal).ffill().fillna(1.0) * rate
    return r


def hold_on(d, sym: str, on: pd.Series, fee=ETF_FEE):
    """on[t] (known at the close of t) -> holds sym over day t+1."""
    c = d["px"][sym]["close"]
    on = on.reindex(c.index).fillna(0.0).astype(float)
    held = on.shift(1).fillna(0.0)
    r = held * c.pct_change(fill_method=None).fillna(0.0) - on.diff().abs().fillna(on) * fee
    return to_calendar(r, d, 1 - held), held


def calm(d, thr=1.0):
    v, v3 = d["px"]["^VIX"]["close"], d["px"]["^VIX3M"]["close"]
    ratio = (v / v3).reindex(d["td"]).ffill()
    return (ratio < thr).shift(1).fillna(False)  # one extra day: VIX settles after the stock close


def above_sma(d, sym, n=200):
    c = d["px"][sym]["close"]
    return (c > c.rolling(n).mean()).reindex(d["td"]).fillna(False)


def overnight(d, sym, filt=None):
    p = d["px"][sym]
    on_r = (p["open"] / p["close"].shift(1) - 1).fillna(0.0)
    held = pd.Series(1.0, index=p.index) if filt is None else filt.reindex(p.index).shift(1).fillna(False).astype(float)
    r = held * on_r - held * 2 * OVERNIGHT_FEE
    return to_calendar(r, d), held


def vol_managed(d, sym, target, cap, trend=False):
    c = d["px"][sym]["close"]
    ret = c.pct_change(fill_method=None).fillna(0.0)
    vol = ret.rolling(21).std() * np.sqrt(252)
    w = (target / vol).clip(upper=cap).fillna(0.0)
    if trend:
        w = w.where(above_sma(d, sym).reindex(c.index), 0.0)
    held = w.shift(1).fillna(0.0)
    rate = d["tbill_rate"].reindex(c.index).ffill()
    days = pd.Series(c.index, index=c.index).diff().dt.days.fillna(1)  # interest accrues over weekends
    borrow = (held - 1).clip(lower=0) * (rate + MARGIN_SPREAD) / 360 * days
    idle = (1 - held).clip(lower=0) * rate / 360 * days
    r = held * ret - borrow + idle - w.diff().abs().fillna(w) * ETF_FEE
    return to_calendar(r, d), held


def constant_leverage(d, sym, lev):
    c = d["px"][sym]["close"]
    ret = c.pct_change(fill_method=None).fillna(0.0)
    rate = d["tbill_rate"].reindex(c.index).ffill()
    days = pd.Series(c.index, index=c.index).diff().dt.days.fillna(1)
    r = lev * ret - max(lev - 1, 0) * (rate + MARGIN_SPREAD) / 360 * days + max(1 - lev, 0) * rate / 360 * days
    return to_calendar(r, d), pd.Series(lev, index=c.index)


def per_year(r, a, b):
    x = S.window(r, (a, b))
    return float((1 + x).prod() ** (365 / len(x)) - 1) if len(x) > 30 else np.nan


def evaluate(d, name, family, asset, r, held, early_start="2005-01-01"):
    c = d["px"][asset]["close"]
    hold = to_calendar(c.pct_change(fill_method=None).fillna(0.0), d)
    cal = r.index
    expo = held.reindex(cal).ffill().fillna(0.0)
    tb = to_calendar(pd.Series(0.0, index=d["td"]), d, pd.Series(1.0, index=d["td"]))
    early = (max(early_start, str(r.index[0].date() + pd.Timedelta(days=300))), "2021-12-31")

    def matched(a, b):
        f = float(expo.loc[a:b].mean())
        m = f * hold.reindex(cal).fillna(0.0) + (1 - f) * tb.reindex(cal).fillna(0.0)
        return per_year(m, a, b), f

    m25, f25 = matched("2022-01-01", "2025-12-31")
    me, _ = matched(*early)
    rec = {"strategy": name, "family": family, "asset": asset, "average_exposure_2022_25": round(f25, 3),
           "per_year_2022_24": per_year(r, "2022-01-01", "2024-12-31"), "per_year_2025": per_year(r, "2025-01-01", "2025-12-31"),
           "per_year_early": per_year(r, *early), "early_period": f"{early[0][:4]}-2021", "per_year_2026": per_year(r, "2026-01-01", "2026-12-31"),
           "per_year_2022_25": per_year(r, "2022-01-01", "2025-12-31"), "matched_per_year_2022_25": m25, "matched_per_year_early": me,
           "hold_per_year_2022_25": per_year(hold, "2022-01-01", "2025-12-31"),
           "tbills_2022_24": per_year(tb, "2022-01-01", "2024-12-31"), "tbills_2025": per_year(tb, "2025-01-01", "2025-12-31"),
           "tbills_early": per_year(tb, *early)}
    for k, (a, b) in {"2022_25": ("2022-01-01", "2025-12-31"), "early": early}.items():
        x = S.window(r, (a, b))
        rec[f"worst_drop_{k}"] = stats(x, 365, S.RF).get("max_drawdown") if len(x) > 30 else np.nan
    rec["held_up"] = bool(rec["per_year_2022_24"] > rec["tbills_2022_24"] and rec["per_year_2025"] > rec["tbills_2025"]
                          and rec["per_year_early"] > rec["tbills_early"] and rec["per_year_2022_25"] > m25
                          and rec["per_year_early"] > me)
    rec["twenty_pct"] = bool(rec["per_year_2022_24"] >= 0.2 and rec["per_year_2025"] >= 0.2 and rec["per_year_early"] >= 0.2)
    return rec


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    d = load()
    runs = []
    if "SVXY" in d["px"] and "^VIX3M" in d["px"]:
        runs += [("Short VIX (SVXY) when VIX < VIX3M", "A calm-market volatility selling", "SVXY", *hold_on(d, "SVXY", calm(d, 1.0))),
                 ("Short VIX (SVXY) when VIX < 0.95 x VIX3M", "A calm-market volatility selling", "SVXY", *hold_on(d, "SVXY", calm(d, 0.95))),
                 ("Short VIX (SVXY) when VIX < VIX3M and SPY above its 200-day average", "A calm-market volatility selling", "SVXY",
                  *hold_on(d, "SVXY", calm(d, 1.0) & above_sma(d, "SPY"))),
                 ("QQQ when VIX < VIX3M", "A calm-market volatility selling", "QQQ", *hold_on(d, "QQQ", calm(d, 1.0))),
                 ("2x Nasdaq (QLD) when VIX < VIX3M", "A calm-market volatility selling", "QLD", *hold_on(d, "QLD", calm(d, 1.0)))]
    runs += [("SPY overnight only", "B overnight effect", "SPY", *overnight(d, "SPY")),
             ("QQQ overnight only", "B overnight effect", "QQQ", *overnight(d, "QQQ")),
             ("QQQ overnight only, above its 200-day average", "B overnight effect", "QQQ", *overnight(d, "QQQ", above_sma(d, "QQQ")))]
    runs += [("SPY, 15% volatility target, up to 2x", "C volatility-managed leverage", "SPY", *vol_managed(d, "SPY", 0.15, 2)),
             ("QQQ, 20% volatility target, up to 2x", "C volatility-managed leverage", "QQQ", *vol_managed(d, "QQQ", 0.20, 2)),
             ("QQQ, 25% volatility target, up to 3x", "C volatility-managed leverage", "QQQ", *vol_managed(d, "QQQ", 0.25, 3)),
             ("QQQ, 20% volatility target, up to 2x, above its 200-day average", "C volatility-managed leverage", "QQQ",
              *vol_managed(d, "QQQ", 0.20, 2, trend=True))]
    rows, curves = [], {}
    for name, fam, asset, r, held in runs:
        start = "2012-01-01" if asset == "SVXY" else "2005-01-01"
        rows.append(evaluate(d, name, fam, asset, r, held, start))
        curves[name] = (r, held, asset)
    df = pd.DataFrame(rows)
    n_trials = PRIOR_TRIALS + len(df)
    rng = np.random.default_rng(5)
    for i, rec in df[df.held_up].iterrows():
        r, held, asset = curves[rec.strategy]
        c = d["px"][asset]["close"]
        ret = c.pct_change(fill_method=None).fillna(0.0)
        hb = held.reindex(c.index).fillna(0.0)
        res = []
        if rec.family.startswith("C"):
            lev = float(hb.loc["2022-01-01":"2025-12-31"].mean())
            rr, _ = constant_leverage(d, asset, lev)
            res.append(per_year(rr, "2022-01-01", "2025-12-31"))
        else:
            on = (hb > 0).astype(float)
            sw = max(int((on.diff().abs() > 0).sum()), 1)
            block = max(int(len(on) / sw), 1)
            for _ in range(300):
                pick = rng.random(int(np.ceil(len(on) / block))) < on.mean()
                x = pd.Series(np.repeat(pick, block)[: len(on)].astype(float), index=on.index)
                held_x = x.shift(1).fillna(0.0)
                rr = to_calendar(held_x * ret - x.diff().abs().fillna(x) * ETF_FEE, d, 1 - held_x)
                res.append(per_year(rr, "2022-01-01", "2025-12-31"))
        res = np.array(res)
        df.loc[i, "luck_check"] = "constant leverage at the same average" if rec.family.startswith("C") else "random timing, same exposure"
        df.loc[i, "luck_benchmark_per_year_2022_25"] = float(np.median(res))
        df.loc[i, "share_luck_beat"] = float((res >= rec.per_year_2022_25).mean())
        x = S.window(r, ("2022-01-01", "2025-12-31"))
        sr = x.mean() / x.std() if x.std() > 0 else 0
        df.loc[i, "deflated_sharpe_prob"] = S.deflated_sharpe(sr, n_trials, 0.5 / 365, len(x), float(x.skew()), float(x.kurt() + 3))
    df.to_csv(OUT / "ideas.csv", index=False)
    pd.DataFrame({k: (100 * (1 + S.window(v[0], ("2022-01-01", "2026-12-31"))).cumprod()).resample("ME").last() for k, v in curves.items()}).to_csv(OUT / "ideas_100.csv")
    (OUT / "meta.json").write_text(json.dumps({"trials_total": int(n_trials), "new_trials": int(len(df))}, indent=1))
    cols = ["strategy", "per_year_2022_24", "per_year_2025", "per_year_early", "early_period", "per_year_2026", "matched_per_year_2022_25",
            "matched_per_year_early", "worst_drop_2022_25", "worst_drop_early", "held_up", "twenty_pct"]
    with open(ROOT / "results" / "ROUND8.md", "w") as fh:
        fh.write("# Round 8: volatility selling, the overnight effect, volatility-managed leverage\n\n" + (__doc__ or "") + "\n\n"
                 + R2.md(df[[c for c in cols if c in df]], False) + "\n")
    print(df.to_string())


if __name__ == "__main__":
    main()
