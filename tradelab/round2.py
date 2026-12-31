"""Round 2: crypto only. More signals, an evolving rule search, basis trades and yield baselines.

    python -m tradelab.round2            # development: 2022-24 to rank, 2025 to check, 2026 never loaded
    python -m tradelab.round2 --final    # one-time 2026 check of the candidates written by the last dev run

What round 1 taught (see results/SWEEP.md), and what round 2 does about it:
  1. Price-only rules on one coin rarely survive 2025. -> add information that is not price: positioning
     (open interest, long/short ratios, taker flow), options volatility, sentiment, on-chain, stablecoin flows, macro.
  2. Monthly long-short momentum across coins was the only 2026 survivor. -> test whether any signal improves it
     as an on/off filter, instead of replacing it.
  3. Best-of-thousands results are mostly luck. -> every variant is counted, round 1's 2,527 included, and the best
     result is deflated for the total; the evolving search is scored on three separate years (2022, 2023, 2024)
     so a rule must work in each, then checked on 2025, which it never saw.
  4. The leader's worst drops are what would stop someone holding it. -> test crash protection: modeled Bitcoin
     puts (priced from options volatility) and Bitcoin futures shorts, to see what protection costs.
  5. Direction bets are not the only way to earn. -> spot-vs-quarterly-futures basis trades (cash and carry), and
     T-bills and stablecoin lending as the bar any strategy must beat.
"""
from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path

import numpy as np
import pandas as pd

from . import sweep as S
from .data import deribit
from .data import signals as SG
from .metrics import stats
from .strategies import multicoin
from . import us as US

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "round2"
CAND = ROOT / "results" / "round2_candidates.json"
RF = S.RF
FOLDS = [("2022-01-01", "2022-12-31"), ("2023-01-01", "2023-12-31"), ("2024-01-01", "2024-12-31")]
ROUND1_TRIALS = 2527
COST = S.FEE + S.SLIP
LEADER = {"lookback": 56, "q": 0.1, "rebalance": "ME", "side": "long_short", "btc_filter": True, "universe": 100}

SIGNAL_INFO = {
    "fear_greed": "Crypto Fear & Greed index (sentiment)",
    "dvol": "Bitcoin options implied volatility (Deribit DVOL)",
    "oi_change_7d": "Bitcoin futures open interest, 7-day change",
    "top_trader_ls": "Top traders' long/short ratio on Binance",
    "crowd_ls": "All accounts' long/short ratio on Binance",
    "taker_buy_sell": "Aggressive buy vs sell volume on Binance futures",
    "funding_7d": "Bitcoin perpetual funding rate, 7-day average",
    "mvrv": "Bitcoin market value vs realized value (on-chain)",
    "active_addresses_30d": "Bitcoin active addresses, 30-day change (on-chain)",
    "stablecoin_supply_30d": "Total stablecoin supply, 30-day change",
    "spx_trend": "S&P 500 vs its 100-day average",
    "vix": "Stock-market fear gauge (VIX)",
    "dollar_30d": "US dollar index, 30-day change",
    "yield10_30d": "US 10-year yield, 30-day change",
    "btc_vol_30d": "Bitcoin realized volatility, 30 days",
}

# --------------------------------------------------------------------------- data


def build_features(d: dict, end: str) -> pd.DataFrame:
    idx = d["close"].index
    btc = d["close"]["BTCUSDT"]
    f = {}

    def put(name, s, lag=0):
        try:
            s = s.reindex(idx, method="ffill") if len(s) else pd.Series(np.nan, index=idx)
            f[name] = s.shift(lag)
        except Exception as e:  # noqa: BLE001
            print(f"signal {name} unavailable: {e}")

    def attempt(name, fn, lag=0):
        try:
            put(name, fn(), lag)
        except Exception as e:  # noqa: BLE001
            print(f"signal {name} unavailable: {e}")

    attempt("fear_greed", SG.fear_greed, lag=1)
    attempt("dvol", lambda: deribit.dvol("BTC", pd.Timestamp("2021-03-24", tz="UTC"), pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1),
                                         resolution="1D").resample("1D").last())
    try:
        m = SG.binance_metrics("BTCUSDT", "2021-12-01", end)
        if len(m):
            put("oi_change_7d", m["open_interest_usd"].pct_change(7, fill_method=None))
            put("top_trader_ls", m["top_trader_ls"])
            put("crowd_ls", m["all_accounts_ls"])
            put("taker_buy_sell", m["taker_buy_sell"].rolling(3, min_periods=1).mean())
    except Exception as e:  # noqa: BLE001
        print(f"binance metrics unavailable: {e}")
    put("funding_7d", d["funding"]["BTCUSDT"].rolling(7, min_periods=3).mean())
    try:
        cm = SG.coinmetrics("btc", ["CapMVRVCur", "AdrActCnt"])
        if "CapMVRVCur" in cm:
            put("mvrv", cm["CapMVRVCur"], lag=1)
        if "AdrActCnt" in cm:
            put("active_addresses_30d", cm["AdrActCnt"].rolling(7).mean().pct_change(30, fill_method=None), lag=1)
    except Exception as e:  # noqa: BLE001
        print(f"coin metrics unavailable: {e}")
    attempt("stablecoin_supply_30d", lambda: SG.stablecoins().pct_change(30, fill_method=None), lag=1)
    attempt("spx_trend", lambda: (lambda s: s / s.rolling(100, min_periods=60).mean() - 1)(SG.fred("SP500")), lag=1)
    attempt("vix", lambda: SG.fred("VIXCLS"), lag=1)
    attempt("dollar_30d", lambda: SG.fred("DTWEXBGS").pct_change(21, fill_method=None), lag=1)
    attempt("yield10_30d", lambda: SG.fred("DGS10").diff(21), lag=1)
    put("btc_vol_30d", btc.pct_change(fill_method=None).rolling(30, min_periods=20).std() * math.sqrt(365))
    F = pd.DataFrame(f).replace([np.inf, -np.inf], np.nan)
    cut = pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1)
    F = F[F.index < cut]
    print("signals loaded:", {c: int(F[c].notna().sum()) for c in F.columns})
    return F


def zs(x: pd.Series, n: int) -> pd.Series:
    m = x.rolling(n, min_periods=n // 2).mean()
    sd = x.rolling(n, min_periods=n // 2).std()
    return (x - m) / sd.replace(0, np.nan)


def load(final: bool) -> dict:
    d = S.load(final)
    end = (pd.Timestamp.today(tz="UTC") - pd.Timedelta(days=1)).strftime("%Y-%m-%d") if final else "2025-12-31"
    d["F"] = build_features(d, end)
    d["Z"] = {n: d["F"].apply(lambda c: zs(c, n)).replace([np.inf, -np.inf], np.nan).clip(-10, 10) for n in (90, 365)}
    try:
        d["tbill"] = SG.fred("DTB3")
    except Exception as e:  # noqa: BLE001
        print("T-bill series unavailable:", e)
        d["tbill"] = pd.Series(dtype=float)
    try:
        d["aave"] = SG.aave_usdc_apy()
    except Exception as e:  # noqa: BLE001
        print("Aave yield unavailable:", e)
        d["aave"] = pd.Series(dtype=float)
    try:
        d["us_spot"] = US.coinbase_spot_symbols()
    except Exception as e:  # noqa: BLE001
        print("Coinbase product list unavailable:", e)
        d["us_spot"] = set()
    d["quarterly"] = {}
    for base in ("BTC", "ETH"):
        try:
            d["quarterly"][base] = SG.quarterly_futures(base, S.START, S.B.today_month() if final else "2025-12")
        except Exception as e:  # noqa: BLE001
            print(f"{base} quarterly futures unavailable:", e)
    if not final:
        cut = pd.Timestamp("2026-01-01", tz="UTC")
        for k in ("tbill", "aave"):
            if len(d[k]):
                d[k] = d[k][d[k].index < cut]
    return d


# --------------------------------------------------------------------------- strategies


def cond_series(d, c) -> pd.Series:
    z = d["Z"][c["z"]][c["signal"]]
    s = (z > c["thr"]) if c["op"] == ">" else (z < c["thr"])
    return s & z.notna()


def run_long_flat(d, asset, on: pd.Series, cost_bps: float = COST, spot: bool = False) -> pd.Series:
    """Hold `asset` while `on`, else cash. Perpetual by default (pays funding); spot=True holds the coin itself."""
    close = d["close"][asset]
    pos = on.reindex(close.index).fillna(False).astype(float)
    fund = d["funding"][asset] * (0.0 if spot else 1.0)
    return S._single(pos, close, fund, cost_bps)


def rule_variants(d):
    for sig in d["F"].columns:
        for zn in (90, 365):
            for op in (">", "<"):
                for thr in (0.0, 0.5, 1.0):
                    for asset in ("BTCUSDT", "ETHUSDT"):
                        c = {"signal": sig, "z": zn, "op": op, "thr": thr if op == ">" else -thr}
                        p = {"asset": asset, "conds": [c]}
                        yield "signal_rule", p, (lambda p=p: run_long_flat(d, p["asset"], cond_series(d, p["conds"][0])))


def leader_weights(d):
    W, R = S._xs(d, "E3", LEADER["universe"], LEADER["q"], LEADER["rebalance"], {"mom_lookback": LEADER["lookback"]})
    W = W.mul(multicoin.btc_trend_scale(d["close"]["BTCUSDT"]).reindex(W.index).fillna(0.0), axis=0)
    return W, R


def filter_variants(d, WR):
    W, R = WR
    daily = W.reindex(d["close"].index).ffill().fillna(0.0)
    yield "momentum_leader", {}, (lambda: S._run_weights(d, W, R))
    for sig in d["F"].columns:
        for zn in (90, 365):
            for op in (">", "<"):
                for thr in (0.0, 1.0):
                    c = {"signal": sig, "z": zn, "op": op, "thr": thr if op == ">" else -thr}

                    def f(c=c):
                        on = cond_series(d, c).reindex(daily.index).fillna(False).astype(float)
                        return S._run_weights(d, daily.mul(on, axis=0), R)
                    yield "momentum_filter", {"conds": [c]}, f


def walkforward_probs(d, cols, asset="BTCUSDT", horizon=7):
    """Monthly-retrained logistic regression: P(next `horizon`-day return > 0), trained only on finished labels."""
    from sklearn.linear_model import LogisticRegression
    X = d["Z"][365][cols]
    close = d["close"][asset]
    y = (close.shift(-horizon) / close - 1 > 0).astype(float).where(close.shift(-horizon).notna()).reindex(X.index)
    probs = pd.Series(np.nan, index=X.index)
    months = pd.date_range(pd.Timestamp("2022-01-01", tz="UTC"), X.index.max(), freq="MS")
    for m in months:
        tr = X.index < m - pd.Timedelta(days=horizon + 1)
        Xt, yt = X[tr], y[tr]
        ok = Xt.notna().all(axis=1) & yt.notna()
        if ok.sum() < 250:
            continue
        mdl = LogisticRegression(C=0.3, max_iter=500).fit(Xt[ok].values, yt[ok].values)
        te = (X.index >= m) & (X.index < m + pd.offsets.MonthBegin(1))
        Xe = X[te].fillna(0.0)
        if len(Xe):
            probs[Xe.index] = mdl.predict_proba(Xe.values)[:, 1]
    return probs, y


def model_variants(d):
    cols = [c for c in d["F"].columns if d["F"][c].notna().sum() > 400]
    cache = {}
    for asset in ("BTCUSDT", "ETHUSDT"):
        for thr in (0.5, 0.55, 0.6):
            def f(asset=asset, thr=thr):
                if asset not in cache:
                    cache[asset] = walkforward_probs(d, cols, asset)[0]
                return run_long_flat(d, asset, cache[asset] > thr)
            yield "signal_model", {"asset": asset, "threshold": thr, "signals": len(cols)}, f


def signal_value(d) -> pd.DataFrame:
    """Drop-one test inside the walk-forward model: does leaving a signal out make 2022-24 predictions worse?"""
    cols = [c for c in d["F"].columns if d["F"][c].notna().sum() > 400]
    full, y = walkforward_probs(d, cols)

    def logloss(p):
        m = S.window(p.dropna(), S.TRAIN).index
        yy, pp = y.reindex(m), p.reindex(m).clip(1e-4, 1 - 1e-4)
        ok = yy.notna()
        return float(-(yy[ok] * np.log(pp[ok]) + (1 - yy[ok]) * np.log(1 - pp[ok])).mean())
    base = logloss(full)
    rows = []
    for c in cols:
        p, _ = walkforward_probs(d, [x for x in cols if x != c])
        rows.append({"signal": c, "model_improvement": logloss(p) - base})
    return pd.DataFrame(rows)


# ---- evolving rule search

def _sharpe(r):
    if len(r) < 60 or r.std() == 0:
        return -9.0
    ex = r - ((1 + RF) ** (1 / 365) - 1)
    return float(ex.mean() / ex.std() * math.sqrt(365))


def fitness(r: pd.Series) -> float:
    s = [_sharpe(S.window(r, w)) for w in FOLDS]
    return float(np.mean(s) - 0.5 * np.std(s))


def random_cond(rng, sigs):
    return {"signal": rng.choice(sigs), "z": rng.choice([90, 365]), "op": rng.choice([">", "<"]),
            "thr": round(rng.choice([-1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5]), 2)}


def evolve(d, pop_size=60, generations=18, seed=7):
    """Genetic search over rules of 1-3 conditions (all must hold) for holding BTC or ETH, else cash."""
    rng = random.Random(seed)
    sigs = list(d["F"].columns)
    seen = {}

    def key(p):
        q = {"asset": p["asset"], "conds": sorted(p["conds"], key=lambda c: json.dumps(c, sort_keys=True))}
        return json.dumps(q, sort_keys=True)

    def evaluate(p):
        k = key(p)
        if k not in seen:
            on = pd.concat([cond_series(d, c) for c in p["conds"]], axis=1).all(axis=1)
            r = run_long_flat(d, p["asset"], on)
            seen[k] = (fitness(r), r)
        return seen[k][0]

    pop = [{"asset": rng.choice(["BTCUSDT", "ETHUSDT"]), "conds": [random_cond(rng, sigs) for _ in range(rng.randint(1, 3))]}
           for _ in range(pop_size)]
    history = []
    for g in range(generations):
        scored = sorted(pop, key=evaluate, reverse=True)
        history.append({"generation": g + 1, "best_fitness": evaluate(scored[0]), "evaluated": len(seen)})
        elite = scored[: pop_size // 5]
        children = []
        while len(children) < pop_size - len(elite):
            a, b = rng.sample(elite + scored[: pop_size // 2], 2)
            conds = (a["conds"] + b["conds"])
            rng.shuffle(conds)
            child = {"asset": rng.choice([a["asset"], b["asset"]]), "conds": [dict(c) for c in conds[: rng.randint(1, 3)]]}
            if rng.random() < 0.7:  # mutate one condition
                c = rng.choice(child["conds"])
                what = rng.choice(["signal", "z", "op", "thr", "new"])
                if what == "new":
                    child["conds"][child["conds"].index(c)] = random_cond(rng, sigs)
                elif what == "thr":
                    c["thr"] = round(max(-2.0, min(2.0, c["thr"] + rng.choice([-0.5, 0.5]))), 2)
                else:
                    c[what] = random_cond(rng, sigs)[what]
            children.append(child)
        pop = elite + children
    for p in pop:
        evaluate(p)
    out = [(json.loads(k), v[0], v[1]) for k, v in seen.items()]
    return out, history


# ---- basis (cash and carry) and yield baselines

def _expiry(sym: str) -> pd.Timestamp:
    return pd.Timestamp("20" + sym.split("_")[1], tz="UTC")


def basis_carry(d, base: str, thr: float, early_exit: bool, margin: float = 0.25) -> pd.Series:
    """Buy spot and short the same amount of a quarterly future when its yearly premium is above `thr`; hold to expiry.
    Capital = spot notional plus `margin` for the futures collateral. Fees on all four trades; idle cash earns nothing."""
    spot = d["spot"][f"{base}USDT"]
    futs = d["quarterly"].get(base, {})
    idx = spot.index
    r = pd.Series(0.0, index=idx)
    held, entry_cost = None, 2 * COST / 1e4
    for i in range(1, len(idx)):
        t, tp = idx[i], idx[i - 1]
        if held is not None:
            F = futs[held]
            exp = _expiry(held)
            s0, s1 = spot.get(tp), spot.get(t)
            f0 = F.get(tp)
            f1 = s1 if t >= exp - pd.Timedelta(days=0) else F.get(t)
            if any(pd.isna(x) for x in (s0, s1, f0, f1)):
                continue
            r[t] = ((s1 / s0 - 1) - (f1 / f0 - 1)) / (1 + margin)
            dte = (exp - t).days
            ann = (f1 / s1 - 1) * 365 / max(dte, 1)
            if t >= exp or (early_exit and dte > 3 and ann < 0):
                r[t] -= (COST / 1e4) * (1 if t >= exp else 2) / (1 + margin)
                held = None
            continue
        best, best_ann = None, thr
        for sym, F in futs.items():
            dte = (_expiry(sym) - t).days
            if 20 <= dte <= 120 and t in F.index and not pd.isna(F[t]) and not pd.isna(spot.get(t)):
                ann = (F[t] / spot[t] - 1) * 365 / dte
                if ann > best_ann:
                    best, best_ann = sym, ann
        if best is not None:
            held = best
            r[t] -= entry_cost / (1 + margin)
    return r


def basis_variants(d):
    for base in ("BTC", "ETH"):
        if not d["quarterly"].get(base):
            continue
        for thr in (0.03, 0.05, 0.08, 0.12):
            for ee in (False, True):
                p = {"asset": base, "min_yearly_premium": thr, "exit_if_premium_turns_negative": ee}
                yield "basis_carry", p, (lambda p=p: basis_carry(d, p["asset"], p["min_yearly_premium"], p["exit_if_premium_turns_negative"]))


def yield_series(d) -> dict[str, pd.Series]:
    idx = d["close"].index
    out = {}
    if len(d["tbill"]):
        out["T-bills (3-month)"] = (d["tbill"].reindex(idx, method="ffill") / 100 / 360).fillna(0.0)
    if len(d["aave"]):
        out["USDC lending on Aave"] = (d["aave"].reindex(idx, method="ffill") / 100 / 365).fillna(0.0)
    return out


# ---- crash protection (hedges) on the momentum leader

def _bs_put(S0, K, T, sigma, r=RF):
    from statistics import NormalDist
    nd = NormalDist()
    if sigma <= 0 or T <= 0:
        return max(K - S0, 0.0)
    d1 = (math.log(S0 / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    return K * math.exp(-r * T) * nd.cdf(-d2) - S0 * nd.cdf(-d1)


def put_hedge(d, size: float, moneyness: float) -> pd.Series:
    """Each month-end, buy 1-month Bitcoin puts on `size` x portfolio value, strike `moneyness` x spot.
    Priced from Deribit's DVOL plus a skew charge for out-of-the-money puts (5 vol points at 10% OTM, 10 at 20%),
    plus 3% of the premium for the bid/ask spread. No free history of actual put prices exists, so this is a model."""
    btc = d["spot"]["BTCUSDT"]
    dvol = d["F"].get("dvol")
    r = pd.Series(0.0, index=btc.index)
    if dvol is None:
        return r
    ends = btc.resample("ME").last().index.intersection(btc.index)
    for a, b in zip(ends[:-1], ends[1:]):
        iv = dvol.get(a)
        if iv is None or pd.isna(iv):
            continue
        S0, S1 = btc[a], btc[b]
        K = moneyness * S0
        sigma = iv / 100 + (1 - moneyness) * 0.5
        T = (b - a).days / 365
        prem = _bs_put(S0, K, T, sigma) * 1.03
        r[a] -= size * prem / S0
        r[b] += size * max(K - S1, 0.0) / S0
    return r


def short_hedge(d, size: float, only_in_downtrend: bool) -> pd.Series:
    """Short Bitcoin perpetuals worth `size` x portfolio value (optionally only when BTC is below its 100-day average)."""
    close = d["close"]["BTCUSDT"]
    on = (close < close.rolling(100, min_periods=100).mean()) if only_in_downtrend else pd.Series(True, index=close.index)
    pos = -size * on.astype(float)
    return S._single(pos, close, d["funding"]["BTCUSDT"], COST)


def us_variants(d):
    """The momentum strategy as a US resident could run it (see tradelab/us.py)."""
    if not d.get("us_spot"):
        return
    for side in ("long_only", "long_short"):
        for uni in (50, 100):
            cache = {}
            for fee in (25.0, 60.0, 90.0):
                p = {"side": side, "universe": uni, "spot_fee_pct": fee / 100}

                def f(side=side, uni=uni, fee=fee, cache=cache):
                    if "w" not in cache:
                        cache["w"] = US.us_weights(d["close"], d["qvol"], d["funding"], d["us_spot"], side, uni)
                    return US.us_returns(d, *cache["w"], fee)
                yield "us_momentum", p, f


def hedge_variants(d, WR):
    W, R = WR
    base = S._run_weights(d, W, R)
    for size in (0.1, 0.25, 0.5):
        for m in (0.9, 0.8):
            p = {"hedge": "bitcoin_put", "size": size, "strike_vs_spot": m}
            yield "hedge", p, (lambda p=p: base + put_hedge(d, p["size"], p["strike_vs_spot"]).reindex(base.index).fillna(0.0))
        for dt in (False, True):
            p = {"hedge": "perp_short", "size": size, "only_in_downtrend": dt}
            yield "hedge", p, (lambda p=p: base + short_hedge(d, p["size"], p["only_in_downtrend"]).reindex(base.index).fillna(0.0))


# --------------------------------------------------------------------------- run


def metrics(r: pd.Series) -> dict:
    m = S.metrics(r)
    m["fold_2022"], m["fold_2023"], m["fold_2024"] = [_sharpe(S.window(r, w)) for w in FOLDS]
    return m


def _equity(r, start="2022-01-01", end="2025-12-31"):
    x = S.window(r, (start, end))
    return (100 * (1 + x).cumprod()).resample("ME").last()


def cmd_dev():
    d = load(final=False)
    OUT.mkdir(parents=True, exist_ok=True)
    rows, series = [], {}
    WR = leader_weights(d)
    gens = [rule_variants(d), filter_variants(d, WR), model_variants(d), basis_variants(d), hedge_variants(d, WR), us_variants(d)]
    for g in gens:
        for fam, p, f in g:
            try:
                r = f()
                m = metrics(r)
                rows.append({"family": fam, "params": json.dumps(p), **m})
                series[(fam, json.dumps(p))] = r
            except Exception as e:  # noqa: BLE001
                rows.append({"family": fam, "params": json.dumps(p), "error": str(e)[:200]})
        print(f"{len(rows)} variants so far", flush=True)
    evolved, history = evolve(d)
    for p, fit, r in evolved:
        rows.append({"family": "evolved_rule", "params": json.dumps(p), "fitness": fit, **metrics(r)})
        series[("evolved_rule", json.dumps(p))] = r
    df = pd.DataFrame(rows)
    df["id"] = range(len(df))

    # deflate the best train result for every variant ever tried (round 1 + round 2)
    n_trials = ROUND1_TRIALS + len(df)
    ok = df.dropna(subset=["train_sr_daily"])
    var_sr = float(ok["train_sr_daily"].var())
    df["deflated_sharpe_prob"] = [
        S.deflated_sharpe(r.train_sr_daily, n_trials, var_sr, int(r.train_days), r.train_skew, r.train_kurt)
        if pd.notna(r.train_sr_daily) else np.nan for r in df.itertuples()]
    df.to_csv(OUT / "variants.csv", index=False)

    # value of each signal
    sv = signal_value(d)
    lead_train = df.loc[df.family == "momentum_leader", "train_sharpe"].iloc[0]
    sig_rows = []
    for sig in d["F"].columns:
        def has(p, sig=sig):
            return any(c["signal"] == sig for c in json.loads(p).get("conds", []))
        rules = df[(df.family == "signal_rule") & df.params.map(has)]
        filt = df[(df.family == "momentum_filter") & df.params.map(has)]
        evo = df[(df.family == "evolved_rule") & df.params.map(has)]
        best_rule = rules.sort_values("train_sharpe", ascending=False).head(1)
        mi = sv.loc[sv.signal == sig, "model_improvement"]
        sig_rows.append({
            "signal": sig, "what": SIGNAL_INFO.get(sig, sig), "days_of_data": int(d["F"][sig].notna().sum()),
            "best_rule_yearly_2022_24": float(best_rule.train_cagr.iloc[0]) if len(best_rule) else np.nan,
            "best_rule_2025": float(best_rule.val_cagr.iloc[0]) if len(best_rule) else np.nan,
            "rules_beating_tbills_both": int(((rules.train_cagr > RF) & (rules.val_cagr > RF)).sum()),
            "rules": int(len(rules)),
            "momentum_filter_gain": float(filt.train_sharpe.max() - lead_train) if len(filt) else np.nan,
            "model_improvement": float(mi.iloc[0]) if len(mi) else np.nan,
            "in_top_evolved": int(evo.sort_values("fitness", ascending=False).head(20).shape[0]),
        })
    sig = pd.DataFrame(sig_rows)
    sig["verdict"] = np.where((sig.model_improvement > 0) & (sig.rules_beating_tbills_both > 0), "Adds some value",
                              np.where((sig.model_improvement > 0) | (sig.rules_beating_tbills_both > 0), "Mixed", "No clear value"))
    sig.to_csv(OUT / "signals.csv", index=False)

    # candidates for the one-time 2026 check, chosen by a rule fixed here, before any 2026 data is loaded:
    # the 3 best round-2 variants by 2022-24 risk-adjusted return that also beat T-bills in 2022-24 and in 2025
    def canon(r):
        p = json.loads(r.params)
        if "conds" in p:
            p["conds"] = sorted(p["conds"], key=lambda c: json.dumps(c, sort_keys=True))
        return r.family + json.dumps(p, sort_keys=True)
    pool = df[(df.family != "momentum_leader") & (df.train_cagr > RF) & (df.val_cagr > RF)].copy()
    pool["key"] = pool.apply(canon, axis=1)
    cands = pool.drop_duplicates("key").sort_values("train_sharpe", ascending=False).head(3)
    CAND.write_text(json.dumps([{"family": r.family, "params": json.loads(r.params)} for r in cands.itertuples()], indent=1))

    # $100 month by month for the leader, the top candidates and the yield baselines
    eq = {"Momentum leader": _equity(series[("momentum_leader", "{}")])}
    for r in cands.itertuples():
        eq[f"{r.family} #{r.id}"] = _equity(series[(r.family, r.params)])
    for name, y in yield_series(d).items():
        eq[name] = _equity(y)
    pd.DataFrame(eq).to_csv(OUT / "monthly_100.csv", index_label="month")
    pd.DataFrame(history).to_csv(OUT / "evolution.csv", index=False)

    ybase = []
    for name, y in yield_series(d).items():
        ybase.append({"baseline": name, "yearly_2022_24": float((1 + S.window(y, S.TRAIN)).prod() ** (365 / max(len(S.window(y, S.TRAIN)), 1)) - 1),
                      "return_2025": float((1 + S.window(y, S.VAL)).prod() - 1)})
    pd.DataFrame(ybase).to_csv(OUT / "yield_baselines.csv", index=False)
    write_report(df, sig, cands, history, ybase, n_trials)


def md(df: pd.DataFrame, index: bool = True) -> str:
    """Markdown table without extra dependencies."""
    t = df.reset_index() if index else df
    def cell(v):
        return f"{v:.3f}" if isinstance(v, float) else str(v)
    head = "| " + " | ".join(map(str, t.columns)) + " |\n|" + "---|" * len(t.columns)
    return head + "\n" + "\n".join("| " + " | ".join(cell(v) for v in row) + " |" for row in t.itertuples(index=False))


def write_report(df, sig, cands, history, ybase, n_trials):
    fam = df.groupby("family").apply(lambda g: pd.Series({
        "versions": len(g), "beat_tbills_2022_24": float((g.train_cagr > RF).mean()),
        "beat_both": float(((g.train_cagr > RF) & (g.val_cagr > RF)).mean()),
        "best_yearly_2022_24": g.train_cagr.max(), "median_2025": g.val_cagr.median()}), include_groups=False)
    lines = ["# Round 2: crypto signals, evolving rules, basis trades", "",
             f"Variants in this round: {len(df):,}. Variants tried in total, round 1 included: {n_trials:,}.",
             f"Best deflated probability (chance the best result is real after {n_trials:,} tries): {df.deflated_sharpe_prob.max():.2f}.",
             "", "## By family", "", md(fam), "", "## Signals", "",
             md(sig.drop(columns=["what"]), False), "", "## Evolving search", "",
             md(pd.DataFrame(history), False), "", "## Yield baselines", "",
             md(pd.DataFrame(ybase), False), "",
             "## Candidates for the one-time 2026 check (rule fixed before 2026 was loaded)", ""]
    for r in cands.itertuples():
        lines.append(f"- {r.family} {r.params}: 2022-24 {r.train_cagr:.1%}/yr (worst drop {r.train_maxdd:.0%}), 2025 {r.val_cagr:+.1%}")
    (ROOT / "results" / "ROUND2.md").write_text("\n".join(lines) + "\n")


def cmd_final():
    cands = json.loads(CAND.read_text())
    d = load(final=True)
    WR = leader_weights(d)
    lookup = {}
    for g in (rule_variants(d), filter_variants(d, WR), model_variants(d), basis_variants(d), hedge_variants(d, WR), us_variants(d)):
        for fam, p, f in g:
            lookup[(fam, json.dumps(p, sort_keys=True))] = f
    rows = []
    for c in cands:
        k = (c["family"], json.dumps(c["params"], sort_keys=True))
        us = None
        if c["family"] == "evolved_rule":
            p = c["params"]
            on = pd.concat([cond_series(d, x) for x in p["conds"]], axis=1).all(axis=1)
            r = run_long_flat(d, p["asset"], on)
            us = run_long_flat(d, p["asset"], on, cost_bps=60.0, spot=True)  # the same rule on Coinbase spot at 0.60%
        else:
            r = lookup[k]()
        h = S.window(r, S.HOLD)
        s = stats(h, 365, RF) if len(h) > 30 else {}
        row = {"family": c["family"], "params": json.dumps(c["params"]), "return_2026": float((1 + h).prod() - 1),
               "worst_drop_2026": s.get("max_drawdown", np.nan), "days_in_market_2026": int((S.window(r, S.HOLD) != 0).sum())}
        if us is not None:
            hu = S.window(us, S.HOLD)
            row["return_2026_us_spot_0.60pct"] = float((1 + hu).prod() - 1)
            for name, w in (("2022_24", S.TRAIN), ("2025", S.VAL)):
                x = S.window(us, w)
                row[f"us_spot_{name}"] = float((1 + x).prod() ** (365 / max(len(x), 1)) - 1) if name == "2022_24" else float((1 + x).prod() - 1)
        rows.append(row)
    btc = S.window(d["close"]["BTCUSDT"].pct_change(fill_method=None).fillna(0.0), S.HOLD)
    eth = S.window(d["close"]["ETHUSDT"].pct_change(fill_method=None).fillna(0.0), S.HOLD)
    rows.append({"family": "benchmark", "params": "ETH buy and hold", "return_2026": float((1 + eth).prod() - 1)})
    rows.append({"family": "benchmark", "params": "BTC buy and hold", "return_2026": float((1 + btc).prod() - 1)})
    pd.DataFrame(rows).to_csv(OUT / "holdout_2026.csv", index=False)
    with open(ROOT / "results" / "ROUND2.md", "a") as fh:
        fh.write("\n## 2026 holdout (run once)\n\n" + md(pd.DataFrame(rows), False) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--final", action="store_true")
    a = ap.parse_args()
    cmd_final() if a.final else cmd_dev()


if __name__ == "__main__":
    main()
