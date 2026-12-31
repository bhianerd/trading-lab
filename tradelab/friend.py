"""Reverse-engineering a friend's result: about +30% in 2026 from a US account, managing about 160 coins, while Bitcoin
fell about 44%. This is a fit on 2026 on purpose: it asks which kinds of strategy COULD have made that, not which one to
trust. Each family is then shown with its 2022-24 and 2025 numbers, so you can see whether you'd have picked it in advance.

    python -m tradelab.friend

What a US account can do, and what's tested here:
  A. Long-only rotation across Coinbase's USD coins (the ~160 most traded), parked in dollars or USDC (no yield counted)
     whenever a market filter says the trend is down. Signals: momentum over 3 to 90 days; top 10, 20 or 40 coins;
     weekly or daily rebalancing; filters: none, Bitcoin above its 50/100/200-day average, or more than half the coins
     above their 50-day average. 0.60% a trade (Coinbase Advanced maker) plus slippage by liquidity; a coin whose
     candles stop is marked down 30%.
  C. Trend with shorts on the coins with Coinbase US futures: long above an n-day average, short below (or dollars
     above, short below), weekly; spot prices as the stand-in for the futures before Jul 2025; funding not counted.
  B. Long-short and short-only on Coinbase's US perpetual-style futures, using their real prices since they launched
     (Jul 2025): long the strongest third and short the weakest third, or hold dollars and short only the weakest third.
     0.08% a side; funding not counted (unknown before Coinbase published it).
Nothing here connects to an exchange or account, holds keys or places orders.
"""
from __future__ import annotations

import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import round2 as R2
from . import sweep as S
from .data import coinbase as CB
from .data import coinbase_fut as CF
from .data.http import get_json
from .metrics import stats

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "friend"
SPOT_FEE = 0.006
PERP_FEE = 0.0008
DELIST_HIT = -0.30


def load():
    end = (pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    cb = CB.panel("2021-01-01", end)
    perps = {}
    try:
        js = get_json(f"{CF.ADV}/products?product_type=FUTURE", cache=False) or {}
        for p in js.get("products", []):
            pid = str(p.get("product_id", ""))
            if not pid.endswith("20DEC30-CDE"):
                continue
            det = p.get("future_product_details") or {}
            root = str(det.get("contract_root_unit") or pid.split("-")[0]).upper()
            s = CF.candles_daily(pid, "2025-07-01", end)
            if len(s) > 60:
                perps[root] = s
    except Exception as e:  # noqa: BLE001
        print("perps unavailable:", e)
    print("perps:", sorted(perps))
    return cb, perps


def simulate(close: pd.DataFrame, targets: dict, fee) -> pd.Series:
    """Hold real quantities: weights drift between rebalances; costs on what's actually traded; a coin whose price stops
    while held loses 30%. fee: a number, or a Series of per-coin fees."""
    P = close.to_numpy()
    R = np.where(np.isfinite(P[1:]) & np.isfinite(P[:-1]), P[1:] / P[:-1] - 1, np.nan)
    T, N = P.shape
    feev = fee.to_numpy() if isinstance(fee, pd.Series) else np.full(N, fee)
    w = np.zeros(N)
    out = np.zeros(T)
    for t in range(1, T):
        r = R[t - 1]
        dead = (w != 0) & ~np.isfinite(r)
        rr = np.where(np.isfinite(r), r, 0.0)
        rr[dead] = DELIST_HIT
        g = float((w * rr).sum())
        out[t] = g
        w = w * (1 + rr) / (1 + g) if g > -0.99 else w * 0
        w[dead] = 0.0
        if t in targets:
            tgt = targets[t]
            out[t] -= float((np.abs(tgt - w) * feev).sum())
            w = tgt.copy()
    return pd.Series(out, index=close.index)


def spot_targets(close, vol, universe, lookback, k, rebalance, filt, btc_col="BTCUSDT"):
    dv30 = vol.rolling(30, min_periods=10).mean().shift(1)
    mom = (close.shift(1) / close.shift(1 + lookback) - 1)
    btc = close[btc_col] if btc_col in close else close.iloc[:, 0]
    above50 = (close > close.rolling(50, min_periods=50).mean()).sum(axis=1) / close.notna().sum(axis=1).replace(0, np.nan)
    gates = {"none": pd.Series(True, index=close.index),
             "btc50": btc > btc.rolling(50).mean(), "btc100": btc > btc.rolling(100).mean(),
             "btc200": btc > btc.rolling(200).mean(), "breadth": above50 > 0.5}
    gate = gates[filt].shift(1).fillna(False)
    days = range(len(close)) if rebalance == "D" else [i for i, t in enumerate(close.index) if t.weekday() == 0]
    tg = {}
    rank = dv30.rank(axis=1, ascending=False)
    for i in days:
        if i < 120:
            continue
        w = np.zeros(close.shape[1])
        if gate.iloc[i]:
            ok = (rank.iloc[i] <= universe) & mom.iloc[i].notna() & close.iloc[i].notna()
            m = mom.iloc[i][ok]
            if len(m):
                pick = m.sort_values(ascending=False).index[: k]
                w[[close.columns.get_loc(c) for c in pick]] = 1.0 / len(pick)
        tg[i] = w
    return tg


def per_year(r, a, b):
    x = S.window(r, (a, b))
    return float((1 + x).prod() ** (365 / len(x)) - 1) if len(x) > 30 else np.nan


def ret(r, a, b):
    x = S.window(r, (a, b))
    return float((1 + x).prod() - 1) if len(x) else np.nan


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cb, perps = load()
    close, vol = cb["close"], cb["usd_volume"]
    # slippage by liquidity rank: 0.03% to 0.40% on top of the 0.60% fee
    rk = vol.rolling(30, min_periods=10).mean().iloc[-400:].mean().rank(ascending=False)
    fee = SPOT_FEE + pd.cut(rk, [0, 10, 30, 80, 150, 1e9], labels=[0.0003, 0.0008, 0.0015, 0.0025, 0.0040]).astype(float).reindex(close.columns).fillna(0.004)
    rows, curves = [], {}
    grid = itertools.product((160, 50), (3, 7, 14, 28, 56, 90), (10, 20, 40), ("W", "D"), ("none", "btc50", "btc100", "btc200", "breadth"))
    for uni, lb, k, reb, filt in grid:
        if reb == "D" and lb > 14:
            continue
        if k > uni:
            continue
        tg = spot_targets(close, vol, uni, lb, k, reb, filt)
        r = simulate(close, tg, fee)
        expo = pd.Series({close.index[i]: float(w.sum() > 0) for i, w in tg.items()}).reindex(close.index).ffill().fillna(0)
        name = f"Top {k} of {uni} by {lb}-day momentum, {'daily' if reb == 'D' else 'weekly'}, filter {filt}"
        x26 = S.window(r, ("2026-01-01", "2026-12-31"))
        rows.append({"family": "A long-only rotation, parked in dollars", "strategy": name, "universe": uni, "lookback": lb, "top": k,
                     "rebalance": reb, "filter": filt, "return_2026": ret(r, "2026-01-01", "2026-12-31"),
                     "worst_drop_2026": stats(x26, 365, 0).get("max_drawdown") if len(x26) > 30 else np.nan,
                     "per_year_2022_24": per_year(r, "2022-01-01", "2024-12-31"), "return_2025": ret(r, "2025-01-01", "2025-12-31"),
                     "time_in_market_2026": float(expo.loc["2026-01-01":].mean())})
        curves[name] = r
    btc = close["BTCUSDT"]
    rows.append({"family": "benchmark", "strategy": "Bitcoin held", "return_2026": ret(btc.pct_change().fillna(0), "2026-01-01", "2026-12-31"),
                 "per_year_2022_24": per_year(btc.pct_change().fillna(0), "2022-01-01", "2024-12-31"),
                 "return_2025": ret(btc.pct_change().fillna(0), "2025-01-01", "2025-12-31")})
    # B. Coinbase US perps, real prices since launch
    if len(perps) >= 6:
        PP = pd.DataFrame(perps).sort_index()
        PP.index = pd.to_datetime(PP.index, utc=True).normalize()
        PP = PP[~PP.index.duplicated()].asfreq("D").ffill()
        for lb, reb, mode in itertools.product((7, 14, 28, 56), ("W", "M"), ("long_short", "short_weak")):
            mom = PP.shift(1) / PP.shift(1 + lb) - 1
            days = [i for i, t in enumerate(PP.index) if (t.weekday() == 0 if reb == "W" else t.day == 1)]
            tg = {}
            for i in days:
                m = mom.iloc[i].dropna()
                w = np.zeros(PP.shape[1])
                if len(m) >= 6:
                    k = max(len(m) // 3, 1)
                    srt = m.sort_values()
                    weak, strong = srt.index[:k], srt.index[-k:]
                    if mode == "long_short":
                        w[[PP.columns.get_loc(c) for c in strong]] = 0.5 / k
                    w[[PP.columns.get_loc(c) for c in weak]] = -0.5 / k
                tg[i] = w
            r = simulate(PP, tg, PERP_FEE)
            name = f"Coinbase US futures: {'long strongest third, short weakest third' if mode == 'long_short' else 'short the weakest third only'}, {lb}-day momentum, {'weekly' if reb == 'W' else 'monthly'}"
            x26 = S.window(r, ("2026-01-01", "2026-12-31"))
            rows.append({"family": "B Coinbase US futures (real prices since Jul 2025)", "strategy": name, "lookback": lb, "rebalance": reb,
                         "return_2026": ret(r, "2026-01-01", "2026-12-31"),
                         "worst_drop_2026": stats(x26, 365, 0).get("max_drawdown") if len(x26) > 30 else np.nan,
                         "return_2025_h2": ret(r, "2025-07-01", "2025-12-31")})
            curves[name] = r
    # C. Trend with shorts on the coins that have Coinbase US futures: long above the n-day average, short below.
    # Signals and returns come from Coinbase spot prices (the futures track spot; they only exist since Jul 2025).
    perp_cols = [f"{c}USDT" for c in (perps or {"BTC": 0, "ETH": 0, "SOL": 0}) if f"{c}USDT" in close]
    for coins, label in ((["BTCUSDT"], "Bitcoin"), (["BTCUSDT", "ETHUSDT"], "Bitcoin and Ether"), (perp_cols, f"the {len(perp_cols)} futures coins")):
        coins = [c for c in coins if c in close]
        if not coins:
            continue
        C = close[coins]
        for n, side in itertools.product((20, 50, 100, 200), ("long_short", "short_only")):
            sma = C.rolling(n, min_periods=n).mean()
            sig = np.sign(C - sma).shift(1)  # decided at yesterday's close
            if side == "short_only":
                sig = sig.clip(upper=0)
            days = [i for i, t in enumerate(C.index) if t.weekday() == 0]
            tg = {}
            for i in days:
                s_ = sig.iloc[i]
                live = s_.notna() & C.iloc[i].notna()
                w = np.zeros(len(coins))
                if live.sum():
                    w[live.to_numpy()] = s_[live].to_numpy() / live.sum()
                tg[i] = w
            r = simulate(C, tg, PERP_FEE)
            name = f"{label}: {'long above, short below' if side == 'long_short' else 'short below, dollars above'} the {n}-day average, weekly"
            x26 = S.window(r, ("2026-01-01", "2026-12-31"))
            rows.append({"family": "C trend with shorts on Coinbase US futures", "strategy": name, "lookback": n,
                         "return_2026": ret(r, "2026-01-01", "2026-12-31"),
                         "worst_drop_2026": stats(x26, 365, 0).get("max_drawdown") if len(x26) > 30 else np.nan,
                         "per_year_2022_24": per_year(r, "2022-01-01", "2024-12-31"), "return_2025": ret(r, "2025-01-01", "2025-12-31")})
            curves[name] = r
    df = pd.DataFrame(rows).sort_values("return_2026", ascending=False)
    df.to_csv(OUT / "friend.csv", index=False)
    a = df[df.family.str.startswith("A")]
    summary = {"spot_variants": int(len(a)), "spot_at_least_25pct_2026": int((a.return_2026 >= 0.25).sum()),
               "spot_positive_2026": int((a.return_2026 > 0).sum()), "perp_variants": int(df.family.str.startswith("B").sum()),
               "perps": sorted(perps)}
    (OUT / "summary.json").write_text(json.dumps(summary, indent=1))
    with open(ROOT / "results" / "FRIEND.md", "w") as fh:
        fh.write("# Reverse-engineering a +30% 2026 from a US account\n\n" + (__doc__ or "") + "\n\n" + json.dumps(summary) + "\n\n"
                 + R2.md(df.head(40), False) + "\n")
    print(json.dumps(summary, indent=1))
    print(df.head(30).to_string())


if __name__ == "__main__":
    main()
