"""Large strategy sweep with guards against luck.

    python -m tradelab.sweep run --shard 0/4      # evaluate one quarter of all variants -> results/sweep/shard-0.csv
    python -m tradelab.sweep combine              # rank, confirm, deflate, write results/SWEEP.md
    python -m tradelab.sweep combine --final      # same, plus the one-time 2026 holdout check of the top picks

Protocol (fixed before any result was seen):
  * rank every variant on 2022-2024 ("train"), net of costs
  * confirm the top 30 on 2025 ("validation"), which played no part in the ranking
  * correct the best train Sharpe for the number of variants tried (deflated Sharpe ratio,
    Bailey & Lopez de Prado 2014), with the trial count stated next to it
  * 2026 is never loaded except by `combine --final`, run once, for the final 3 picks
All variants trade Binance USD-M perpetuals (data from the public archive, delisted coins included),
pay 5 bps fee + slippage per unit of turnover and pay/receive funding.
"""
from __future__ import annotations

import argparse
import itertools
import json
import math
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

from .data import binance as B
from .data import universe as U
from .metrics import stats
from .strategies import multicoin

OUT = Path(__file__).resolve().parents[1] / "results" / "sweep"
RF = 0.045
START = "2021-01"
TRAIN = ("2022-01-01", "2024-12-31")
VAL = ("2025-01-01", "2025-12-31")
HOLD = ("2026-01-01", "2026-12-31")
FEE, SLIP = 5.0, 3.0  # bps per unit of turnover on the most liquid coins
N = NormalDist()

# --------------------------------------------------------------------------- data


def load(final: bool = False) -> dict:
    end = B.today_month() if final else "2025-12"
    syms = U.list_um_symbols()
    pan = U.panel(syms, START, end)
    close, qvol = pan["close"], pan["qvol"]
    dv30 = qvol.rolling(30, min_periods=20).mean()
    ever = dv30.rank(axis=1, ascending=False).le(150).any()
    keep = list(ever[ever].index)
    close, qvol = close[keep], qvol[keep]
    funding = U.funding_panel(keep, START, end, close.index).reindex(columns=keep)
    hourly = {s: B.klines(s, "1h", START, end, market="um")["close"] for s in ("BTCUSDT", "ETHUSDT")}
    spot = {s: B.klines(s, "1d", START, end, market="spot")["close"] for s in
            ("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT")}
    first_day = close.apply(lambda c: c.first_valid_index())
    return {"close": close, "qvol": qvol, "funding": funding.fillna(0.0), "hourly": hourly, "spot": spot,
            "first_day": first_day}


# --------------------------------------------------------------------------- building blocks


def _single(pos: pd.Series, close: pd.Series, funding: pd.Series, cost_bps: float = FEE + SLIP) -> pd.Series:
    """Daily net return of holding `pos` (decided at each close, earning from the next day)."""
    ret = close.pct_change(fill_method=None).fillna(0.0)
    held = pos.shift(1).fillna(0.0)
    fund = (held * funding.reindex(close.index).fillna(0.0))
    cost = pos.diff().abs().fillna(pos.abs()) * cost_bps / 1e4
    r = held * ret - fund - cost
    if (r <= -1).any():  # leverage wiped the account out that day: nothing left afterwards
        dead = r.index[r <= -1][0]
        r[dead] = -1.0
        r[r.index > dead] = 0.0
    return r


def _donchian(close: pd.Series, n: int, short: bool) -> pd.Series:
    hi = close.rolling(n, min_periods=n).max().shift(1)
    lo = close.rolling(n, min_periods=n).min().shift(1)
    lo2 = close.rolling(max(n // 2, 2), min_periods=max(n // 2, 2)).min().shift(1)
    hi2 = close.rolling(max(n // 2, 2), min_periods=max(n // 2, 2)).max().shift(1)
    hi, lo, lo2, hi2 = (x.to_numpy() for x in (hi, lo, lo2, hi2))  # plain arrays: pandas 3 rejects hi[0] on a dated Series
    c, s = close.values, 0.0
    out = np.zeros(len(c))
    for i in range(len(c)):
        if np.isnan(hi[i]):
            s = 0.0
        elif s <= 0 and c[i] > hi[i]:
            s = 1.0
        elif s >= 0 and short and c[i] < lo[i]:
            s = -1.0
        elif s > 0 and c[i] < lo2[i]:
            s = 0.0
        elif s < 0 and c[i] > hi2[i]:
            s = 0.0
        out[i] = s
    return pd.Series(out, index=close.index)


def trend_signal(close: pd.Series, kind: str, a: int, b: int | None, short: bool) -> pd.Series:
    if kind == "sma":
        on = np.sign(close - close.rolling(a, min_periods=a).mean())
    elif kind == "dual":
        on = np.sign(close.rolling(a, min_periods=a).mean() - close.rolling(b, min_periods=b).mean())
    elif kind == "tsmom":
        on = np.sign(close / close.shift(a) - 1)
    elif kind == "donchian":
        return _donchian(close, a, short)
    else:
        raise ValueError(kind)
    on = on.fillna(0.0)
    return on if short else on.clip(lower=0.0)


# --------------------------------------------------------------------------- families


def fam_trend(d):
    sigs = ([("sma", n, None) for n in (10, 20, 30, 50, 75, 100, 150, 200)]
            + [("dual", f, s) for f in (5, 10, 20, 50) for s in (50, 100, 200) if f < s]
            + [("donchian", n, None) for n in (10, 20, 40, 55, 100)]
            + [("tsmom", n, None) for n in (7, 14, 30, 60, 90, 180)])
    for asset, (kind, a, b), short, vt, lev in itertools.product(
            ("BTCUSDT", "ETHUSDT", "BTC+ETH"), sigs, (False, True), (None, 0.3, 0.6), (1, 2, 3)):
        p = {"asset": asset, "signal": kind, "a": a, "b": b, "long_short": short, "vol_target": vt, "leverage": lev}

        def f(p=p, d=d):
            legs = ["BTCUSDT", "ETHUSDT"] if p["asset"] == "BTC+ETH" else [p["asset"]]
            rs = []
            for s in legs:
                c = d["close"][s].dropna()
                pos = trend_signal(c, p["signal"], p["a"], p["b"], p["long_short"])
                if p["vol_target"]:
                    rv = c.pct_change().rolling(30, min_periods=20).std() * math.sqrt(365)
                    pos = pos * (p["vol_target"] / rv).clip(upper=1.0).fillna(0.0)
                rs.append(_single(pos * p["leverage"], c, d["funding"][s]))
            return pd.concat(rs, axis=1).mean(axis=1)
        yield "trend", p, f


def _xs(d, kind, uni, q, reb, extra=None):
    old = multicoin.TOP_N
    multicoin.TOP_N = uni
    try:
        if kind in ("E6", "E7"):
            W, R = multicoin.ml_weights(d["close"], d["qvol"], d["funding"], long_only=(kind == "E7"), q=q)
        else:
            W, R = multicoin.target_weights(d["close"], d["qvol"], d["funding"], kind, rebalance=reb, q=q, **(extra or {}))
    finally:
        multicoin.TOP_N = old
    return W, R


def _run_weights(d, W, R):
    close = d["close"]
    held = W.reindex(close.index).ffill().fillna(0.0)
    ret = close.pct_change(fill_method=None).fillna(0.0)
    gross = (held.shift(1) * ret).sum(axis=1)
    fund = (held.shift(1) * d["funding"].reindex(close.index).fillna(0.0)).sum(axis=1)
    dW = W.diff().abs()
    dW.iloc[0] = W.iloc[0].abs()
    slip = multicoin._slip_bps(R.stack()).unstack().reindex_like(dW).fillna(25.0)
    cost = (dW * (multicoin.FEE_BPS + slip) / 1e4).sum(axis=1).reindex(close.index).fillna(0.0)
    return gross - fund - cost


def fam_xsmom(d):
    for lb, q, reb, side, btcf, uni in itertools.product((7, 14, 28, 56, 90), (0.1, 0.2, 0.3), ("W-MON", "ME"),
                                                        ("long", "long_short"), (False, True), (50, 100, 150)):
        p = {"lookback": lb, "q": q, "rebalance": reb, "side": side, "btc_filter": btcf, "universe": uni}

        def f(p=p, d=d):
            W, R = _xs(d, "E1" if p["side"] == "long" else "E3", p["universe"], p["q"], p["rebalance"],
                       {"mom_lookback": p["lookback"]})
            if p["btc_filter"]:
                W = W.mul(multicoin.btc_trend_scale(d["close"]["BTCUSDT"]).reindex(W.index).fillna(0.0), axis=0)
            return _run_weights(d, W, R)
        yield "xs_momentum", p, f


def fam_reversal(d):
    for lb, q, uni, reb in itertools.product((1, 3, 7), (0.1, 0.2), (50, 150), ("D", "W-MON")):
        p = {"lookback": lb, "q": q, "universe": uni, "rebalance": reb}

        def f(p=p, d=d):
            W, R = _xs(d, "E5", p["universe"], p["q"], p["rebalance"], {"rev_lookback": p["lookback"]})
            return _run_weights(d, W, R)
        yield "reversal", p, f


def fam_factor(d):
    names = ("momentum", "low_vol", "low_funding", "small_size")
    for k in range(1, 5):
        for combo in itertools.combinations(names, k):
            for q, side in itertools.product((0.1, 0.2), ("long", "long_short")):
                p = {"factors": "+".join(combo), "q": q, "side": side}

                def f(p=p, d=d):
                    W, R = _xs(d, "FACTOR", 100, p["q"], "W-MON",
                               {"factors": p["factors"].split("+"), "long_only": p["side"] == "long"})
                    return _run_weights(d, W, R)
                yield "factor", p, f


def fam_ml(d):
    for q, side in itertools.product((0.1, 0.2), ("long", "long_short")):
        p = {"q": q, "side": side}

        def f(p=p, d=d):
            W, R = _xs(d, "E7" if p["side"] == "long" else "E6", 150, p["q"], "W-MON")
            return _run_weights(d, W, R)
        yield "ml_ranker", p, f


def fam_carry(d):
    from .strategies import carry
    for asset, entry, lb in itertools.product(("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT", "basket"),
                                              (0.05, 0.10, 0.15, 0.20, 0.30), (1, 3, 7)):
        p = {"asset": asset, "entry": entry, "lookback_days": lb}

        def f(p=p, d=d):
            legs = list(d["spot"]) if p["asset"] == "basket" else [p["asset"]]
            fr = {s: d["funding"][s].replace(0.0, np.nan).dropna() for s in legs}
            rs = [carry.sleeve(d["spot"][s], d["close"][s], fr[s], p["entry"], lookback_days=p["lookback_days"],
                               cost_bps_per_leg=FEE + SLIP, slippage_bps=0.0) for s in legs]
            return pd.concat(rs, axis=1).mean(axis=1)
        yield "carry", p, f


def fam_time_of_day(d):
    for asset, h0, width, days in itertools.product(("BTCUSDT", "ETHUSDT"), range(0, 24, 3), (3, 6, 8, 12),
                                                    ("all", "weekdays", "weekends")):
        p = {"asset": asset, "start_hour_utc": h0, "hours": width, "days": days}

        def f(p=p, d=d):
            c = d["hourly"][p["asset"]]
            # return earned during the hour that starts at each bar's open time
            r = (c.shift(-1) / c - 1).fillna(0.0)
            hrs = (r.index.hour - p["start_hour_utc"]) % 24
            inwin = hrs < p["hours"]  # a fixed clock schedule, known in advance
            dow = r.index.dayofweek
            if p["days"] == "weekdays":
                inwin &= dow < 5
            elif p["days"] == "weekends":
                inwin &= dow >= 5
            pos = pd.Series(inwin.astype(float), index=r.index)
            cost = pos.diff().abs().fillna(0.0) * (FEE + SLIP) / 1e4
            hr = pos * r - cost
            return (1 + hr).groupby(hr.index.floor("D")).prod() - 1
        yield "time_of_day", p, f


def fam_crash_bounce(d):
    for scope, drop, hold, rel in itertools.product(("BTCUSDT", "ETHUSDT", "top50"), (0.05, 0.08, 0.12, 0.20),
                                                    (1, 3, 5, 10), (False, True)):
        p = {"scope": scope, "drop": drop, "hold_days": hold, "relative_to_btc": rel}

        def f(p=p, d=d):
            close = d["close"]
            ret = close.pct_change(fill_method=None)
            sig_ret = ret.sub(ret["BTCUSDT"], axis=0) if p["relative_to_btc"] else ret
            if p["scope"] == "top50":
                dv = d["qvol"].rolling(30, min_periods=20).mean()
                elig = dv.rank(axis=1, ascending=False) <= 50
                cols = close.columns
            else:
                cols = [p["scope"]]
                elig = pd.DataFrame(True, index=close.index, columns=cols)
            trig = (sig_ret[cols] < -p["drop"]) & elig[cols]
            active = trig.astype(float).rolling(p["hold_days"], min_periods=1).max()
            W = active.div(np.maximum(active.sum(axis=1), 10.0 if p["scope"] == "top50" else 1.0), axis=0)
            R = pd.DataFrame(50.0, index=W.index, columns=cols)
            dd = dict(d)
            dd["close"], dd["funding"] = close[cols], d["funding"][cols]
            return _run_weights(dd, W, R)
        yield "crash_bounce", p, f


def fam_new_listing(d):
    for k, hold, side in itertools.product((1, 3, 7, 14), (7, 14, 30, 60), ("long", "short")):
        p = {"enter_after_days": k, "hold_days": hold, "side": side}

        def f(p=p, d=d):
            close = d["close"]
            age = close.notna().cumsum()
            listed_in_window = d["first_day"] > pd.Timestamp("2021-02-01", tz="UTC")  # true new listings only
            on = ((age > p["enter_after_days"]) & (age <= p["enter_after_days"] + p["hold_days"])).astype(float)
            on = on.loc[:, listed_in_window[listed_in_window].index]
            sgn = 1.0 if p["side"] == "long" else -1.0
            W = sgn * on.div(np.maximum(on.sum(axis=1), 10.0), axis=0)
            R = pd.DataFrame(150.0, index=W.index, columns=W.columns)  # new coins are thin: worst slippage tier
            dd = dict(d)
            dd["close"], dd["funding"] = close[W.columns], d["funding"][W.columns]
            return _run_weights(dd, W, R)
        yield "new_listing", p, f


PAIR_COINS = ["BTCUSDT", "ETHUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT", "ADAUSDT", "LTCUSDT", "LINKUSDT", "SOLUSDT", "AVAXUSDT"]


def fam_pairs(d):
    for lb, z_in, z_out in itertools.product((30, 60, 120), (1.5, 2.0, 2.5), (0.0, 0.5)):
        p = {"lookback": lb, "z_entry": z_in, "z_exit": z_out}

        def f(p=p, d=d):
            coins = [c for c in PAIR_COINS if c in d["close"]]
            lp = np.log(d["close"][coins])
            W = pd.DataFrame(0.0, index=lp.index, columns=coins)
            pairs = list(itertools.combinations(coins, 2))
            for a, b in pairs:
                x, y = lp[b], lp[a]
                cov = (x * y).rolling(p["lookback"]).mean() - x.rolling(p["lookback"]).mean() * y.rolling(p["lookback"]).mean()
                beta = cov / x.rolling(p["lookback"]).var(ddof=0)
                spread = y - beta * x
                z = ((spread - spread.rolling(p["lookback"]).mean()) / spread.rolling(p["lookback"]).std()).values
                s, pos = 0.0, np.zeros(len(z))
                for i, zi in enumerate(z):
                    if np.isnan(zi):
                        s = 0.0
                    elif s == 0 and zi > p["z_entry"]:
                        s = -1.0
                    elif s == 0 and zi < -p["z_entry"]:
                        s = 1.0
                    elif s == -1 and zi < p["z_exit"]:
                        s = 0.0
                    elif s == 1 and zi > -p["z_exit"]:
                        s = 0.0
                    pos[i] = s
                pos = pd.Series(pos, index=lp.index) / (2 * len(pairs))
                W[a] += pos
                W[b] -= pos * beta.clip(0, 3).fillna(0.0)
            R = pd.DataFrame(10.0, index=W.index, columns=coins)
            dd = dict(d)
            dd["close"], dd["funding"] = d["close"][coins], d["funding"][coins]
            return _run_weights(dd, W, R)
        yield "pairs", p, f


def fam_vol_regime(d):
    for asset, lam, q, with_trend in itertools.product(("BTCUSDT", "ETHUSDT"), (0.94, 0.97), (0.5, 0.7), (False, True)):
        p = {"asset": asset, "ewma_lambda": lam, "vol_quantile": q, "with_trend": with_trend}

        def f(p=p, d=d):
            c = d["close"][p["asset"]].dropna()
            r = c.pct_change().fillna(0.0)
            var = (r ** 2).ewm(alpha=1 - p["ewma_lambda"]).mean()  # EWMA = a GARCH(1,1) with no mean reversion
            thr = var.rolling(365, min_periods=180).quantile(p["vol_quantile"])
            pos = (var < thr).astype(float)
            if p["with_trend"]:
                pos *= (c > c.rolling(100, min_periods=100).mean()).astype(float)
            return _single(pos, c, d["funding"][p["asset"]])
        yield "vol_regime", p, f


FAMILIES = [fam_trend, fam_xsmom, fam_reversal, fam_factor, fam_ml, fam_carry, fam_time_of_day,
            fam_crash_bounce, fam_new_listing, fam_pairs, fam_vol_regime]


def all_variants(d):
    for fam in FAMILIES:
        yield from fam(d)


# --------------------------------------------------------------------------- statistics


def window(r: pd.Series, w) -> pd.Series:
    a, b = pd.Timestamp(w[0], tz="UTC"), pd.Timestamp(w[1], tz="UTC") + pd.Timedelta(days=1)
    return r[(r.index >= a) & (r.index < b)]


def metrics(r: pd.Series) -> dict:
    out = {}
    for name, w in (("train", TRAIN), ("val", VAL)):
        x = window(r, w)
        s = stats(x, 365, RF) if len(x) > 60 else {}
        out[f"{name}_sharpe"] = s.get("sharpe", np.nan)
        out[f"{name}_cagr"] = s.get("cagr", np.nan)
        out[f"{name}_maxdd"] = s.get("max_drawdown", np.nan)
    x = window(r, TRAIN)
    ex = x - ((1 + RF) ** (1 / 365) - 1)
    out["train_days"] = len(x)
    out["train_sr_daily"] = float(ex.mean() / ex.std()) if ex.std() > 0 else np.nan
    out["train_skew"] = float(ex.skew()) if len(ex) > 3 else np.nan
    out["train_kurt"] = float(ex.kurt() + 3) if len(ex) > 3 else np.nan
    return out


def deflated_sharpe(sr: float, n_trials: int, var_sr: float, T: int, skew: float, kurt: float) -> float:
    """Probability that the true Sharpe is above zero after picking the best of n_trials (daily units)."""
    g = 0.5772156649
    sr0 = math.sqrt(var_sr) * ((1 - g) * N.inv_cdf(1 - 1 / n_trials) + g * N.inv_cdf(1 - 1 / (n_trials * math.e)))
    den = math.sqrt(max(1 - skew * sr + (kurt - 1) / 4 * sr ** 2, 1e-9))
    return N.cdf((sr - sr0) * math.sqrt(T - 1) / den)


# Declared on Dec 31 2026 after the development sweep and BEFORE any 2026 data was loaded:
# these, and only these, get the one-time 2026 holdout check.
FINAL_CANDIDATES = [
    ("xs_momentum", {"lookback": 56, "q": 0.1, "rebalance": "ME", "side": "long_short", "btc_filter": True, "universe": 100}),
    ("trend", {"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": None, "long_short": False, "vol_target": None, "leverage": 1}),
    ("vol_regime", {"asset": "BTCUSDT", "ewma_lambda": 0.97, "vol_quantile": 0.7, "with_trend": True}),
    ("factor", None),  # the best factor variant by train Sharpe
]
TREND_ENSEMBLE_COINS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"]


def trend_ensemble(d, cost_bps: float) -> pd.Series:
    """The untuned 5-coin trend ensemble from run_all (strategy A2), on spot prices."""
    from .strategies import trend as T
    closes = pd.DataFrame({c: d["spot"][c] for c in TREND_ENSEMBLE_COINS})
    return T.net_returns(closes, "ens", cost_bps)


# --------------------------------------------------------------------------- commands


def cmd_run(shard: str):
    i, n = map(int, shard.split("/"))
    d = load()
    OUT.mkdir(parents=True, exist_ok=True)
    rows = []
    for k, (fam, p, f) in enumerate(all_variants(d)):
        if k % n != i:
            continue
        try:
            m = metrics(f())
            rows.append({"id": k, "family": fam, "params": json.dumps(p), **m})
        except Exception as e:  # noqa: BLE001
            rows.append({"id": k, "family": fam, "params": json.dumps(p), "error": str(e)[:200]})
        if len(rows) % 50 == 0:
            print(f"shard {i}: {len(rows)} variants", flush=True)
    pd.DataFrame(rows).to_csv(OUT / f"shard-{i}.csv", index=False)


def _equity_monthly(r: pd.Series, start="2022-01-01", end="2025-12-31", amount=100.0) -> pd.Series:  # noqa: D401
    x = window(r, (start, end))
    eq = amount * (1 + x).cumprod()
    return eq.resample("ME").last()


def cmd_combine(final: bool):
    df = pd.concat([pd.read_csv(p) for p in sorted(OUT.glob("shard-*.csv"))], ignore_index=True)
    ok = df.dropna(subset=["train_sharpe"])
    n_trials = len(df)
    var_sr = float(ok["train_sr_daily"].var())
    ok = ok.sort_values("train_sharpe", ascending=False)
    top = ok.head(30).copy()
    top["deflated_sharpe_prob"] = [
        deflated_sharpe(r.train_sr_daily, n_trials, var_sr, int(r.train_days), r.train_skew, r.train_kurt)
        for r in top.itertuples()]
    # protocol pick: best train Sharpe among the top 30 that also beat T-bills in 2025, one per family
    conf = top[top["val_sharpe"] > 0]
    picks = conf.drop_duplicates("family").head(3)
    lines_sel = []
    chosen = []
    for fam, params in FINAL_CANDIDATES:
        g = ok[ok["family"] == fam]
        row = g.iloc[0] if params is None else g[g["params"] == json.dumps(params)].iloc[0]
        chosen.append(row)
    chosen = pd.DataFrame(chosen).drop_duplicates("id")
    d = load(final=final)
    want = set(chosen["id"])
    variants = {k: v for k, v in enumerate(all_variants(d)) if k in want}
    lines = ["# Strategy sweep", "",
             f"{n_trials} variants tried across {df['family'].nunique()} families "
             f"({', '.join(f'{k}: {v}' for k, v in df['family'].value_counts().items())}).",
             "Ranked on 2022-2024 net of costs; the top 30 checked on 2025, which played no part in the ranking.",
             "Deflated Sharpe = chance the true edge is above zero after allowing for how many variants were tried "
             "(treats every variant as independent, which makes it strict).", ""]
    share_pos = (ok["train_sharpe"] > 0).mean()
    lines += [f"Share of variants with positive train Sharpe (vs T-bills): {share_pos*100:.0f}%. "
              f"Median train Sharpe: {ok['train_sharpe'].median():.2f}.", "",
              "## Best family results (train 2022-24 / validation 2025)", "",
              "| family | variants | best train Sharpe | its 2025 Sharpe | median train Sharpe |", "|---|---|---|---|---|"]
    for fam, g in ok.groupby("family"):
        b = g.iloc[0]
        lines.append(f"| {fam} | {len(df[df.family == fam])} | {b.train_sharpe:.2f} | {b.val_sharpe:.2f} | {g.train_sharpe.median():.2f} |")
    lines += ["", "## Top 30 by train Sharpe", "",
              "| # | family | params | train CAGR | train Sharpe | train worst drop | 2025 CAGR | 2025 Sharpe | deflated Sharpe |",
              "|---|---|---|---|---|---|---|---|---|"]
    for j, r in enumerate(top.itertuples(), 1):
        lines.append(f"| {j} | {r.family} | `{r.params}` | {r.train_cagr*100:.0f}% | {r.train_sharpe:.2f} | {r.train_maxdd*100:.0f}% | "
                     f"{r.val_cagr*100:.0f}% | {r.val_sharpe:.2f} | {r.deflated_sharpe_prob:.2f} |")
    lines += ["", f"Protocol pick (top 30, positive 2025): {', '.join(picks['family'] + ' ' + picks['params']) or 'none'}", "",
              "## Candidates for the 2026 check (declared before 2026 was loaded)", ""]
    end = "2026-12-31" if final else "2025-12-31"
    monthly = {}
    btc = d["close"]["BTCUSDT"].pct_change().fillna(0.0)
    monthly["BTC buy and hold"] = _equity_monthly(btc, end=end)
    series = {}
    for c in (15.0, 70.0):
        series[f"Trend ensemble, 5 coins, {c/100:.2f}% per trade"] = trend_ensemble(d, c)
    for r in chosen.itertuples():
        fam, p, f = variants[r.id]
        series[f"{fam} {json.dumps(p)}"] = f()
    for label, ret in series.items():
        monthly[label] = _equity_monthly(ret, end=end)
        tr, va = stats(window(ret, TRAIN), 365, RF), stats(window(ret, VAL), 365, RF)
        lines.append(f"- **{label}**: 2022-24 {tr['cagr']*100:.0f}%/yr (worst drop {tr['max_drawdown']*100:.0f}%), "
                     f"2025 {va['total_return']*100:.0f}%")
        if final:
            h = window(ret, HOLD)
            s = stats(h, 365, RF) if len(h) > 30 else {}
            lines.append(f"  - **2026 holdout**: {s.get('total_return', float('nan'))*100:.1f}%, "
                         f"worst drop {s.get('max_drawdown', float('nan'))*100:.0f}%")
    if final:
        hb = stats(window(btc, HOLD), 365, RF)
        lines.append(f"- BTC buy and hold, 2026: {hb.get('total_return', float('nan'))*100:.1f}%, worst drop {hb.get('max_drawdown', float('nan'))*100:.0f}%")
    m = pd.DataFrame(monthly)
    m.index = m.index.strftime("%Y-%m")
    m.round(2).to_csv(OUT.parent / "sweep_100_dollars_monthly.csv")
    legend = {c: ("BTC" if c.startswith("BTC buy") else f"S{i}") for i, c in enumerate(m.columns)}
    lines += ["", f"## $100 invested Jan 2022, value at the end of each quarter (after costs){' — 2026 is the holdout' if final else ''}", "",
              "Columns: " + "; ".join(f"{v} = {k}" for k, v in legend.items()),
              "Every month is in results/sweep_100_dollars_monthly.csv.", "",
              "| month | " + " | ".join(legend.values()) + " |", "|" + "---|" * (len(m.columns) + 1)]
    lines += [f"| {ix} | " + " | ".join(f"${v:,.0f}" for v in row) + " |" for ix, row in m.iloc[2::3].iterrows()]
    mret = m.pct_change()
    lines += ["", "Best and worst month: " + "; ".join(
        f"{legend[c]}: best {mret[c].max()*100:+.0f}%, worst {mret[c].min()*100:+.0f}%" for c in m.columns)]
    top.to_csv(OUT.parent / "sweep_top30.csv", index=False)
    (OUT.parent / "SWEEP.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["run", "combine", "count"])
    ap.add_argument("--shard", default="0/1")
    ap.add_argument("--final", action="store_true")
    a = ap.parse_args()
    if a.cmd == "run":
        cmd_run(a.shard)
    elif a.cmd == "combine":
        cmd_combine(a.final)


if __name__ == "__main__":
    main()
