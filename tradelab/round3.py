"""Round 3: only what a US resident can trade, plus honesty checks on the round-1 leader.

    python -m tradelab.round3            # development: 2022-24 to rank, 2025 to check; 2026 only for the diagnostics
    python -m tradelab.round3 --final    # one-time 2026 check of the US candidates written by the last dev run

What round 2 taught, and what round 3 does about it:
  1. The leader's edge came from shorting weak small coins on Binance, which US residents can't do, and a long-only
     Coinbase version lost. -> long-short only among the ~15 coins with US futures on Coinbase Derivatives
     (BTC, ETH, SOL, XRP, AVAX, BCH, ADA, LINK, DOGE, HBAR, LTC, DOT, SHIB, XLM, SUI; list per The Block, Nov 2025).
  2. US spot fees (0.25-0.90% a trade) punish frequent trading. -> slow Bitcoin and Ether trend, checked weekly.
  3. Cash sat idle when strategies were flat. -> credit the T-bill rate on cash for every strategy here.
  4. One month-end rebalance date and one lucky year can fool us. -> the leader is rerun with four staggered
     rebalance days, and against 500 random portfolios built the same way (diagnostics only; nothing is picked
     on 2026 here).
Volatility-managed momentum (Barroso & Santa-Clara 2015) replaces the on/off Bitcoin filter as a new idea.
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
from .strategies import multicoin

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "round3"
CAND = ROOT / "results" / "round3_candidates.json"
RF = S.RF
US_FUT = ["BTC", "ETH", "SOL", "XRP", "AVAX", "BCH", "ADA", "LINK", "DOGE", "HBAR", "LTC", "DOT", "SHIB", "XLM", "SUI"]
FUT_FEE_BPS = 5.0
PRIOR_TRIALS = 2527 + 1206


def _sym(base: str, cols) -> str | None:
    for s in (f"{base}USDT", f"1000{base}USDT"):
        if s in cols:
            return s
    return None


def cash_rate(d) -> pd.Series:
    idx = d["close"].index
    tb = d.get("tbill", pd.Series(dtype=float))
    if len(tb):
        return (tb.reindex(idx, method="ffill") / 100 / 360).fillna(RF / 365)
    return pd.Series(RF / 365, index=idx)


def with_cash(r: pd.Series, gross_exposure: pd.Series, d) -> pd.Series:
    """Add T-bill interest on the part of the account not tied up in positions (futures margin assumed 25%)."""
    idle = (1 - gross_exposure.reindex(r.index).fillna(0.0).clip(0, 1)).clip(lower=0.0)
    return r + idle * cash_rate(d).reindex(r.index).fillna(0.0)


def us_futures_momentum(d, lookback=56, k=3, rebalance="ME", scale="btc", target_vol=0.4):
    """Long the k strongest and short the k weakest of the US-futures coins; monthly; scaled by the BTC trend or by vol."""
    cols = [c for c in (_sym(b, d["close"].columns) for b in US_FUT) if c]
    close = d["close"][cols]
    mom = close.shift(1) / close.shift(1 + lookback) - 1
    dates = close.resample(rebalance).last().index.intersection(close.index)
    W = pd.DataFrame(0.0, index=dates, columns=d["close"].columns)
    for t in dates:
        m = mom.loc[t].dropna().sort_values()
        if len(m) < 2 * k:
            continue
        W.loc[t, m.index[-k:]] = 0.5 / k
        W.loc[t, m.index[:k]] = -0.5 / k
    if scale == "btc":
        W = W.mul(multicoin.btc_trend_scale(d["close"]["BTCUSDT"]).reindex(W.index).fillna(0.0), axis=0)
    elif scale == "vol":
        raw = _weights_returns(d, W)
        vol = raw.rolling(126, min_periods=60).std() * math.sqrt(365)
        f = (target_vol / vol).clip(upper=2.0).reindex(W.index).fillna(0.0)
        W = W.mul(f, axis=0)
    r = _weights_returns(d, W)
    gross = W.abs().sum(axis=1).reindex(d["close"].index).ffill().fillna(0.0) * 0.25  # futures margin
    return with_cash(r, gross, d)


def _weights_returns(d, W, fee_bps=FUT_FEE_BPS):
    close = d["close"]
    held = W.reindex(close.index).ffill().fillna(0.0)
    ret = close.pct_change(fill_method=None).fillna(0.0)
    gross = (held.shift(1) * ret).sum(axis=1)
    fund = (held.shift(1) * d["funding"].reindex(close.index).fillna(0.0)).sum(axis=1)  # proxy for US futures carry
    dW = W.diff().abs()
    if len(W):
        dW.iloc[0] = W.iloc[0].abs()
    cost = (dW * (fee_bps + 8.0) / 1e4).sum(axis=1).reindex(close.index).fillna(0.0)
    return gross - fund - cost


def spot_trend(d, asset, fee_bps, check="W-SUN"):
    """Hold the coin (spot) while it is above the blend of its 20-200 day averages, checked weekly; T-bills otherwise."""
    close = d["spot"][asset] if asset in d["spot"] else d["close"][asset]
    on = sum((close > close.rolling(n, min_periods=n).mean()).astype(float) for n in multicoin.GRID) / len(multicoin.GRID)
    w = on.resample(check).last().reindex(close.index).ffill().fillna(0.0)
    r = S._single(w, close, pd.Series(0.0, index=close.index), fee_bps)
    return with_cash(r, w, d)


def leader_staggered(d):
    """The leader rebalanced monthly on day 1, 8, 15 or 22: each offset alone, and the four as equal tranches."""
    out = {}
    close = d["close"]
    for day in (1, 8, 15, 22):
        dates = close.index[close.index.day == day]
        W, R = _leader_on_dates(d, dates)
        out[f"day {day}"] = S._run_weights(d, W, R)
    out["4 tranches"] = sum(out.values()) / 4
    return out


def _leader_on_dates(d, dates):
    old = multicoin.TOP_N
    multicoin.TOP_N = 100
    try:
        W, R = multicoin.target_weights(d["close"], d["qvol"], d["funding"], "E3", rebalance="D", q=0.1, mom_lookback=56)
    finally:
        multicoin.TOP_N = old
    W, R = W.reindex(dates).dropna(how="all"), R.reindex(dates).dropna(how="all")
    W = W.mul(multicoin.btc_trend_scale(d["close"]["BTCUSDT"]).reindex(W.index).fillna(0.0), axis=0)
    return W, R


def random_null(d, n=500, seed=11):
    """Same universe, same monthly dates, same Bitcoin scaling, but 10 random longs and 10 random shorts."""
    rng = np.random.default_rng(seed)
    Wl, R = R2.leader_weights(d)
    close = d["close"]
    ret = close.pct_change(fill_method=None).fillna(0.0)
    out = []
    for _ in range(n):
        W = pd.DataFrame(0.0, index=Wl.index, columns=Wl.columns)
        for t in Wl.index:
            uni = R.loc[t].dropna().index
            if len(uni) < 30:
                continue
            pick = rng.permutation(uni)
            k = max(int(len(uni) * 0.1), 1)
            s = Wl.loc[t].abs().sum()
            W.loc[t, pick[:k]] = 0.5 / k * (s if s else 0)
            W.loc[t, pick[k:2 * k]] = -0.5 / k * (s if s else 0)
        held = W.reindex(close.index).ffill().fillna(0.0)
        r = (held.shift(1) * ret).sum(axis=1) - (W.diff().abs().sum(axis=1).reindex(close.index).fillna(0.0) * 13 / 1e4)
        out.append({"2022_25": float((1 + S.window(r, ("2022-01-01", "2025-12-31"))).prod() - 1),
                    "2026": float((1 + S.window(r, S.HOLD)).prod() - 1)})
    return pd.DataFrame(out)


def variants(d):
    for lb in (28, 56, 90):
        for k in (2, 3, 4):
            for scale in ("btc", "vol", "none"):
                p = {"lookback": lb, "k": k, "scale": scale}
                yield "us_futures_momentum", p, (lambda p=p: us_futures_momentum(d, p["lookback"], p["k"], scale=p["scale"]))
    for asset in ("BTCUSDT", "ETHUSDT"):
        for fee in (25.0, 60.0):
            for check in ("W-SUN", "ME"):
                p = {"asset": asset, "spot_fee_pct": fee / 100, "check": check}
                yield "us_spot_trend", p, (lambda p=p: spot_trend(d, p["asset"], p["spot_fee_pct"] * 100, p["check"]))


def cmd_dev(final=False):
    d = S.load(final)
    try:
        d["tbill"] = SG.fred("DTB3")
    except Exception as e:  # noqa: BLE001
        print("T-bills unavailable, using 4.5%:", e)
        d["tbill"] = pd.Series(dtype=float)
    if not final:
        if len(d["tbill"]):
            d["tbill"] = d["tbill"][d["tbill"].index < pd.Timestamp("2026-01-01", tz="UTC")]
    OUT.mkdir(parents=True, exist_ok=True)
    rows, series = [], {}
    for fam, p, f in variants(d):
        r = f()
        rows.append({"family": fam, "params": json.dumps(p), **R2.metrics(r)})
        series[(fam, json.dumps(p))] = r
    df = pd.DataFrame(rows)
    n_trials = PRIOR_TRIALS + len(df)
    var_sr = float(df["train_sr_daily"].var())
    df["deflated_sharpe_prob"] = [S.deflated_sharpe(r.train_sr_daily, n_trials, var_sr, int(r.train_days), r.train_skew, r.train_kurt)
                                  if pd.notna(r.train_sr_daily) else np.nan for r in df.itertuples()]
    df.to_csv(OUT / "variants.csv", index=False)
    pool = df[(df.train_cagr > RF) & (df.val_cagr > RF)]
    cands = pool.sort_values("train_sharpe", ascending=False).head(3)
    CAND.write_text(json.dumps([{"family": r.family, "params": json.loads(r.params)} for r in cands.itertuples()], indent=1))
    lines = ["# Round 3: US-tradable strategies and checks on the leader", "",
             f"Variants: {len(df)}; all variants so far: {n_trials:,}. Best deflated probability {df.deflated_sharpe_prob.max():.2f}.", "",
             R2.md(df[["family", "params", "train_cagr", "train_maxdd", "val_cagr", "val_maxdd", "train_sharpe"]]
                   .sort_values("train_sharpe", ascending=False).head(15), False), "",
             "## Candidates for the one-time 2026 check (rule fixed before 2026 was loaded)", ""]
    lines += [f"- {r.family} {r.params}: 2022-24 {r.train_cagr:.1%}/yr, 2025 {r.val_cagr:+.1%}" for r in cands.itertuples()]
    (ROOT / "results" / "ROUND3.md").write_text("\n".join(lines) + "\n")


def cmd_diagnostics():
    """Checks on the round-1 leader that use 2026, which that leader has already been tested on: nothing is chosen here."""
    d = S.load(final=True)
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, r in leader_staggered(d).items():
        a, b = S.window(r, ("2022-01-01", "2025-12-31")), S.window(r, S.HOLD)
        rows.append({"version": name, "return_2022_25": float((1 + a).prod() - 1), "return_2026": float((1 + b).prod() - 1),
                     "worst_drop_2026": stats(b, 365, RF).get("max_drawdown") if len(b) > 30 else np.nan})
    pd.DataFrame(rows).to_csv(OUT / "staggered.csv", index=False)
    null = random_null(d)
    actual = {r["version"]: r for r in rows}["day 1"]
    summary = {"random_runs": len(null),
               "share_random_beating_leader_2022_25": float((null["2022_25"] >= actual["return_2022_25"]).mean()),
               "share_random_beating_leader_2026": float((null["2026"] >= actual["return_2026"]).mean()),
               "random_median_2022_25": float(null["2022_25"].median()), "random_median_2026": float(null["2026"].median())}
    (OUT / "random_null.json").write_text(json.dumps(summary, indent=1))
    with open(ROOT / "results" / "ROUND3.md", "a") as fh:
        fh.write("\n## Checks on the round-1 leader (diagnostics, nothing chosen)\n\n" + R2.md(pd.DataFrame(rows), False)
                 + "\n\n" + json.dumps(summary, indent=1) + "\n")


def cmd_final():
    cands = json.loads(CAND.read_text())
    d = S.load(final=True)
    try:
        d["tbill"] = SG.fred("DTB3")
    except Exception:  # noqa: BLE001
        d["tbill"] = pd.Series(dtype=float)
    lookup = {(fam, json.dumps(p, sort_keys=True)): f for fam, p, f in variants(d)}
    rows = []
    for c in cands:
        r = lookup[(c["family"], json.dumps(c["params"], sort_keys=True))]()
        h = S.window(r, S.HOLD)
        rows.append({"family": c["family"], "params": json.dumps(c["params"]), "return_2026": float((1 + h).prod() - 1),
                     "worst_drop_2026": stats(h, 365, RF).get("max_drawdown") if len(h) > 30 else np.nan})
    pd.DataFrame(rows).to_csv(OUT / "holdout_2026.csv", index=False)
    with open(ROOT / "results" / "ROUND3.md", "a") as fh:
        fh.write("\n## 2026 holdout (run once)\n\n" + R2.md(pd.DataFrame(rows), False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--diagnostics", action="store_true")
    a = ap.parse_args()
    if a.final:
        cmd_final()
    elif a.diagnostics:
        cmd_diagnostics()
    else:
        cmd_dev()


if __name__ == "__main__":
    main()
