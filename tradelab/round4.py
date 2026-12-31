"""Round 4: a large, evolving search over strategies a US resident can trade, built on what rounds 1-3 taught.

    python -m tradelab.round4            # development: rank on 2022-24, check on 2025; 2026 is never loaded
    python -m tradelab.round4 --final    # one-time 2026 check of the candidates the last dev run wrote, plus luck checks

US-tradable means: coins on Coinbase spot (long only), Coinbase's US perpetual-style futures on BTC and ETH (short
for hedging), Bitcoin and Ether ETFs and their listed options at an ordinary US broker, and CME Bitcoin futures.

Lessons carried in from rounds 1-3, and what this round does with each:
  1. The only real edge (Binance long-short momentum) came from shorting weak small coins, which US residents can't do.
     -> long the strong coins on Coinbase and, optionally, short Bitcoin itself (a US perp) to strip out the market,
        so a strategy can earn "strong coins beat Bitcoin" without needing small-coin shorts.
  2. Coinbase fees (0.40-0.60% a trade) ate the frequent traders. -> monthly or slower rebalancing, buffers that keep
     a coin until it drops well out of the top, and ETF versions that trade at about 0.02%.
  3. Bitcoin trend broke in 2025 by whipsawing in a range. -> a "choppiness" signal (efficiency ratio) and market
     breadth are offered to the search as regime filters, and a second search scores on 2022-25 so it must survive 2025.
  4. Universes built from today's listings flatter results. -> Coinbase's own daily candles, every USD coin including
     ones later delisted, each counted only from its first Coinbase candle; a coin whose candles stop is marked down 30%.
  5. One rebalance date and one lucky run can fool us. -> deflated Sharpe across every trial since round 1, random-pick
     baselines and rebalance-day offsets for the finalists, and the 2026 data stays sealed until candidates are fixed.

Nothing here connects to an exchange or account, holds keys or places orders.
"""
from __future__ import annotations

import argparse
import json
import math
import random
from pathlib import Path
from statistics import NormalDist

import numpy as np
import pandas as pd

from . import round2 as R2
from . import sweep as S
from .data import coinbase as CB
from .data import signals as SG
from .data.http import get_json
from .metrics import stats

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "round4"
CAND = ROOT / "results" / "round4_candidates.json"
RF = S.RF
PRIOR_TRIALS = 2527 + 1206 + 35
FOLDS3 = R2.FOLDS
FOLDS4 = R2.FOLDS + [("2025-01-01", "2025-12-31")]
SPOT_FEE_BPS = 60.0     # Coinbase Advanced taker fee for small accounts
PERP_COST_BPS = 8.0     # US perp fee plus slippage, per side
ETF_COST_BPS = 2.0      # ETF spread at a zero-commission broker
DELIST_HIT = -0.30      # what a coin is marked down when its Coinbase candles stop
ND = NormalDist()


# --------------------------------------------------------------------------- data

def staking_apr() -> pd.Series:
    """Lido stETH staking APR history from DefiLlama's public yields API (percent a year)."""
    js = get_json("https://yields.llama.fi/chart/747c1d2a-c668-4682-b9f9-296708a3dd90", cache=False)
    df = pd.DataFrame(js.get("data", []))
    s = pd.Series(df["apy"].astype(float).values, index=pd.to_datetime(df["timestamp"], utc=True)).sort_index()
    return s.resample("1D").last().ffill()


def load(final: bool) -> dict:
    end = (pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=1)).strftime("%Y-%m-%d") if final else "2025-12-31"
    d = S.load(final)
    d["F"] = R2.build_features(d, end)

    def attempt(name, fn, default):
        try:
            return fn()
        except Exception as e:  # noqa: BLE001
            print(f"{name} unavailable: {e}")
            return default

    d["tbill"] = attempt("T-bills", lambda: SG.fred("DTB3"), pd.Series(dtype=float))
    d["aave"] = attempt("Aave USDC", SG.aave_usdc_apy, pd.Series(dtype=float))
    d["cb"] = CB.panel("2021-01-01", end)
    d["yahoo"] = {s: attempt(s, lambda s=s: SG._yahoo(s), pd.Series(dtype=float)) for s in ("IBIT", "ETHA", "BTC=F")}
    d["staking"] = attempt("staking APR", staking_apr, pd.Series(dtype=float))
    cut = pd.Timestamp(end, tz="UTC") + pd.Timedelta(days=1)
    for k in ("tbill", "aave", "staking"):
        if len(d[k]):
            d[k] = d[k][d[k].index < cut]
    d["yahoo"] = {k: v[v.index < cut] for k, v in d["yahoo"].items()}
    return d


# --------------------------------------------------------------------------- the shared engine

class Ctx:
    """Everything the strategies read, as aligned numpy arrays on the Coinbase daily calendar.
    Every signal for day t uses data up to the close of day t-1; trades happen at day t's close."""

    def __init__(self, d: dict):
        cb = d["cb"]
        close = cb["close"]
        self.idx = close.index
        self.cols = list(close.columns)
        T, N = close.shape
        self.T, self.N = T, N
        self.close = close
        ret = close.pct_change(fill_method=None)
        last = close.apply(lambda c: c.last_valid_index())
        end = self.idx[-1]
        R = ret.fillna(0.0).to_numpy(copy=True)
        for j, c in enumerate(self.cols):  # coins whose Coinbase candles stop before the end are marked down
            lv = last[c]
            if lv is not None and lv < end - pd.Timedelta(days=5):
                i = self.idx.get_loc(lv) + 1
                if i < T:
                    R[i, j] = DELIST_HIT
        self.R = R
        self.alive = close.notna().to_numpy()
        age = close.notna().cumsum()
        dv30 = cb["usd_volume"].rolling(30, min_periods=20).mean().shift(1)
        eligible = (age.shift(1) >= 30) & dv30.notna() & (dv30 > 0)
        self.rank = dv30.where(eligible).rank(axis=1, ascending=False).to_numpy()  # 1 = most traded
        self.dv30 = dv30.to_numpy()
        self.btc_j = self.cols.index("BTCUSDT")
        self.eth_j = self.cols.index("ETHUSDT") if "ETHUSDT" in self.cols else None
        rb = ret["BTCUSDT"].fillna(0.0)
        self._ret, self._rb = ret, rb
        self._sig: dict[str, np.ndarray] = {}
        self.vol90 = (ret.rolling(90, min_periods=45).std().shift(1) * math.sqrt(365)).to_numpy()
        cov = (ret.mul(rb, axis=0)).rolling(90, min_periods=45).mean() - ret.rolling(90, min_periods=45).mean().mul(
            rb.rolling(90, min_periods=45).mean(), axis=0)
        self.beta90 = cov.div(rb.rolling(90, min_periods=45).var(ddof=0), axis=0).shift(1).clip(-1, 3).to_numpy()
        # hedge leg: Bitcoin US perpetual-style future, priced from Binance's perpetual, which tracks it closely
        bc = d["close"]["BTCUSDT"].reindex(self.idx).ffill()
        self.Rh = bc.pct_change(fill_method=None).fillna(0.0).to_numpy(copy=True)
        self.fund_h = d["funding"]["BTCUSDT"].reindex(self.idx).fillna(0.0).to_numpy(copy=True)
        tb = d.get("tbill", pd.Series(dtype=float))
        self.cash = ((tb.reindex(self.idx, method="ffill") / 100 / 360).fillna(RF / 365) if len(tb)
                     else pd.Series(RF / 365, index=self.idx)).to_numpy(copy=True)
        slip = np.select([self.rank <= 20, self.rank <= 50, self.rank <= 100, self.rank <= 150], [3, 8, 15, 25], 40)
        self.slip = np.where(np.isnan(self.rank), 40, slip).astype(float)
        # regime features: round 2's 15 signals plus breadth, choppiness and the Bitcoin trend share
        btc = close["BTCUSDT"]
        F = d["F"].reindex(self.idx).ffill().copy()
        top = pd.DataFrame(self.rank, index=self.idx, columns=self.cols) <= 100
        above = close > close.rolling(50, min_periods=50).mean()
        F["breadth"] = (above & top).sum(axis=1).div(top.sum(axis=1).replace(0, np.nan)).shift(1)
        move = btc.diff().abs().rolling(30, min_periods=30).sum()
        F["chop"] = ((btc - btc.shift(30)).abs() / move).shift(1)  # efficiency ratio: 1 = straight line, 0 = choppy
        F["btc_trend"] = (sum((btc > btc.rolling(n, min_periods=n).mean()).astype(float) for n in (20, 50, 100, 150, 200))
                          / 5).shift(1)
        self.F = F
        self.Z = {n: F.apply(lambda c: R2.zs(c, n)).replace([np.inf, -np.inf], np.nan).clip(-10, 10) for n in (90, 365)}
        self.d = d

    # ---- per-coin signals ("higher is better"), cached
    def sig(self, name: str) -> np.ndarray:
        if name in self._sig:
            return self._sig[name]
        c, ret, rb = self.close, self._ret, self._rb
        kind, _, n = name.partition("_")
        n = int(n) if n else 0
        if kind == "mom":
            s = c.shift(1) / c.shift(1 + n) - 1
        elif kind == "rev":
            s = -(c.shift(1) / c.shift(1 + n) - 1)
        elif kind == "lowvol":
            s = -ret.rolling(n, min_periods=n // 2).std().shift(1)
        elif kind == "sharpe":
            s = (c.shift(1) / c.shift(1 + n) - 1) / ret.rolling(n, min_periods=n // 2).std().shift(1)
        elif kind == "high":
            s = c.shift(1) / c.rolling(n, min_periods=n // 2).max().shift(1) - 1
        elif kind == "vtrend":
            v = self.d["cb"]["usd_volume"]
            s = v.rolling(7, min_periods=5).mean().shift(1) / v.rolling(n, min_periods=n // 2).mean().shift(1) - 1
        elif kind == "resid":  # residual momentum vs Bitcoin (Blitz, Huij & Martens 2011), as a t-statistic
            m = n // 2
            cov = ret.mul(rb, axis=0).rolling(n, min_periods=m).mean() - ret.rolling(n, min_periods=m).mean().mul(
                rb.rolling(n, min_periods=m).mean(), axis=0)
            beta = cov.div(rb.rolling(n, min_periods=m).var(ddof=0), axis=0)
            e = ret - beta.mul(rb, axis=0)
            s = (e.rolling(n, min_periods=m).sum() / (e.rolling(n, min_periods=m).std() * math.sqrt(n))).shift(1)
        else:
            raise KeyError(name)
        a = s.replace([np.inf, -np.inf], np.nan).to_numpy()
        self._sig[name] = a
        return a

    def rebalance_days(self, freq: str, offset: int = 0) -> np.ndarray:
        i = self.idx
        if freq == "W":
            m = i.dayofweek == (offset % 7)
        elif freq == "2W":
            m = (i.dayofweek == (offset % 7)) & (((i - i[0]).days // 7) % 2 == 0)
        elif freq == "M":
            m = i.day == 1 + offset
        elif freq == "Q":
            m = (i.day == 1 + offset) & (i.month.isin([1, 4, 7, 10]))
        else:
            raise KeyError(freq)
        return np.flatnonzero(m)

    def cond(self, c: dict) -> np.ndarray:
        if c["z"] == "raw":
            x = self.F[c["signal"]].to_numpy()
        else:
            x = self.Z[c["z"]][c["signal"]].to_numpy()
        ok = ~np.isnan(x)
        return ok & ((x > c["thr"]) if c["op"] == ">" else (x < c["thr"]))

    def simulate(self, targets: dict, hedges: dict | None = None, fee_bps: float = SPOT_FEE_BPS) -> pd.Series:
        """Daily net returns. Positions drift with prices between rebalances; costs are charged on the actual trades.
        Idle cash (including the part not tied up as 25% margin on the hedge) earns the T-bill rate."""
        hedges = hedges or {}
        T, N, R, Rh, fh, cash = self.T, self.N, self.R, self.Rh, self.fund_h, self.cash
        w = np.zeros(N)
        h = 0.0
        out = np.zeros(T)
        for t in range(T):
            if t:
                r = R[t]
                gross = w @ r - h * Rh[t] + h * fh[t]
                idle = max(1.0 - w.sum() - 0.25 * h, 0.0)
                pr = gross + idle * cash[t]
                out[t] = pr
                if w.any() or h:
                    g = 1.0 + pr if pr > -0.99 else 0.01
                    w = w * (1.0 + r) / g
                    h = h * (1.0 + Rh[t]) / g
            if t in targets:
                tw = targets[t]
                th = hedges.get(t, 0.0)
                cost = float(np.abs(tw - w) @ ((fee_bps + self.slip[t]) / 1e4)) + abs(th - h) * PERP_COST_BPS / 1e4
                out[t] -= cost
                w, h = tw.copy(), th
        return pd.Series(out, index=self.idx)


# --------------------------------------------------------------------------- allocation programs (the search space)

SIGNALS = ["mom_14", "mom_28", "mom_56", "mom_90", "mom_180", "resid_56", "resid_90", "lowvol_30", "lowvol_90",
           "sharpe_90", "high_90", "vtrend_60", "rev_7"]
UNIVERSES = [1, 2, 5, 10, 20, 30, 50, 100, 150, 200]
TOPS = [1.0, 0.5, 0.3, 0.2, 0.1]
WEIGHTS = ["equal", "invvol", "signal", "volume"]
REBAL = ["W", "2W", "M", "Q"]
EXPOSURE = ["binary", "btc_scale"]
HEDGES = [0.0, 0.5, 1.0]
TVOLS = [None, 0.4, 0.6]
RAW_THR = {"btc_trend": [0.2, 0.4, 0.6, 0.8], "breadth": [0.3, 0.4, 0.5, 0.6], "chop": [0.1, 0.15, 0.2, 0.3]}


def program_targets(ctx: Ctx, p: dict, offset: int = 0, scale: np.ndarray | None = None):
    """Turn a program into target weights and hedge sizes on its rebalance days."""
    days = ctx.rebalance_days(p["rebalance"], offset)
    on = np.ones(ctx.T, bool)
    for c in p.get("conds", []):
        on &= ctx.cond(c)
    expo = on.astype(float)
    if p.get("exposure") == "btc_scale":
        bt = ctx.F["btc_trend"].to_numpy()
        expo = expo * np.nan_to_num(bt)
    sig = ctx.sig(p["signal"]) if p["universe"] > 2 else None
    targets, hedges = {}, {}
    held = np.zeros(ctx.N, bool)
    for t in days:
        w = np.zeros(ctx.N)
        e = expo[t] * (scale[t] if scale is not None else 1.0)
        rk = ctx.rank[t]
        uni = np.flatnonzero(~np.isnan(rk) & (rk <= p["universe"]))
        if p["universe"] == 1:
            uni = np.array([ctx.btc_j])
        elif p["universe"] == 2:
            uni = np.array([j for j in (ctx.btc_j, ctx.eth_j) if j is not None])
        if e > 0 and len(uni):
            if sig is not None:
                s = sig[t, uni]
                ok = ~np.isnan(s)
                uni, s = uni[ok], s[ok]
            if len(uni):
                if sig is not None and p["top"] < 1.0:
                    k = max(int(round(len(uni) * p["top"])), 1)
                    order = np.argsort(-s)
                    if p.get("buffer"):  # keep a held coin while it stays inside the top 2k
                        keep = [i for i in order[: 2 * k] if held[uni[i]]]
                        pick = keep[:k] + [i for i in order if i not in keep][: k - len(keep[:k])]
                    else:
                        pick = list(order[:k])
                    sel, ss = uni[pick], s[pick]
                else:
                    sel = uni
                    ss = s if sig is not None else np.ones(len(uni))
                wt = p.get("weight", "equal")
                if wt == "invvol":
                    v = np.nan_to_num(ctx.vol90[t, sel], nan=np.nanmedian(ctx.vol90[t, sel]) if np.isfinite(
                        ctx.vol90[t, sel]).any() else 1.0)
                    raw = 1.0 / np.maximum(v, 0.1)
                elif wt == "signal":
                    raw = np.argsort(np.argsort(ss)) + 1.0
                elif wt == "volume":
                    raw = np.sqrt(np.nan_to_num(ctx.dv30[t, sel], nan=0.0)) + 1e-9
                else:
                    raw = np.ones(len(sel))
                raw = raw / raw.sum()
                raw = np.minimum(raw, 0.25) if len(sel) >= 8 else raw
                raw = raw / raw.sum()
                hedge = p.get("hedge", 0.0)
                long_w = 1.0 / (1.0 + 0.25 * hedge)  # leave room for the hedge's margin
                w[sel] = raw * e * long_w
                if hedge:
                    b = float(np.nansum(np.nan_to_num(ctx.beta90[t, sel], nan=1.0) * raw))
                    hedges[t] = hedge * max(min(b, 2.0), 0.0) * e * long_w
        held = w > 0
        targets[t] = w
    return targets, hedges


def run_program(ctx: Ctx, p: dict, offset: int = 0) -> pd.Series:
    fee = ETF_COST_BPS if p.get("venue") == "etf" else SPOT_FEE_BPS
    tg, hg = program_targets(ctx, p, offset)
    r = ctx.simulate(tg, hg, fee)
    if p.get("tvol"):
        vol = r.rolling(60, min_periods=30).std().shift(1).to_numpy() * math.sqrt(365)
        scale = np.clip(p["tvol"] / np.where(vol > 0, vol, np.nan), 0, 1)
        scale = np.nan_to_num(scale, nan=1.0)
        tg, hg = program_targets(ctx, p, offset, scale)
        r = ctx.simulate(tg, hg, fee)
    return r


def canon(p: dict) -> str:
    q = dict(p)
    q["conds"] = sorted(q.get("conds", []), key=lambda c: json.dumps(c, sort_keys=True))
    if q["universe"] <= 2:
        q.update(signal="-", top=1.0, weight="equal" if q.get("weight") != "invvol" else "invvol", buffer=False)
    if q.get("top", 1.0) == 1.0:
        q["buffer"] = False
    return json.dumps(q, sort_keys=True)


def random_cond(rng: random.Random, sigs: list[str]) -> dict:
    s = rng.choice(sigs + list(RAW_THR) * 2)
    if s in RAW_THR and rng.random() < 0.7:
        return {"signal": s, "z": "raw", "op": rng.choice([">", "<"]), "thr": rng.choice(RAW_THR[s])}
    return {"signal": s, "z": rng.choice([90, 365]), "op": rng.choice([">", "<"]),
            "thr": rng.choice([-1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5])}


def random_program(rng: random.Random, sigs: list[str]) -> dict:
    return {"universe": rng.choice(UNIVERSES), "signal": rng.choice(SIGNALS), "top": rng.choice(TOPS),
            "weight": rng.choice(WEIGHTS), "rebalance": rng.choice(REBAL), "buffer": rng.random() < 0.5,
            "conds": [random_cond(rng, sigs) for _ in range(rng.choice([0, 1, 1, 2]))],
            "exposure": rng.choice(EXPOSURE), "hedge": rng.choice(HEDGES), "tvol": rng.choice(TVOLS)}


SEEDS = [  # starting points written from rounds 1-3's lessons
    {"universe": 1, "signal": "-", "top": 1.0, "weight": "equal", "rebalance": "W", "buffer": False, "hedge": 0.0,
     "conds": [], "exposure": "btc_scale", "tvol": None},  # round 3's Bitcoin trend
    {"universe": 1, "signal": "-", "top": 1.0, "weight": "equal", "rebalance": "W", "buffer": False, "hedge": 0.0,
     "conds": [{"signal": "btc_trend", "z": "raw", "op": ">", "thr": 0.6},
               {"signal": "chop", "z": "raw", "op": ">", "thr": 0.15}], "exposure": "binary", "tvol": None},  # 2025 fix
    {"universe": 150, "signal": "mom_90", "top": 1.0, "weight": "equal", "rebalance": "M", "buffer": False,
     "hedge": 0.0, "conds": [], "exposure": "btc_scale", "tvol": None},  # wide basket (the friend's style)
    {"universe": 100, "signal": "resid_90", "top": 0.1, "weight": "equal", "rebalance": "M", "buffer": True,
     "hedge": 1.0, "conds": [], "exposure": "binary", "tvol": None},  # strong coins minus Bitcoin
    {"universe": 100, "signal": "mom_56", "top": 0.1, "weight": "equal", "rebalance": "M", "buffer": False,
     "hedge": 0.0, "conds": [], "exposure": "btc_scale", "tvol": None},  # round 1's long leg, US version
    {"universe": 30, "signal": "sharpe_90", "top": 0.3, "weight": "invvol", "rebalance": "M", "buffer": True,
     "hedge": 0.0, "conds": [{"signal": "breadth", "z": "raw", "op": ">", "thr": 0.4}], "exposure": "binary",
     "tvol": 0.6},
]


def fold_sharpe(r: pd.Series) -> float:
    """Yearly Sharpe over T-bills, with daily volatility floored at 0.2% (about 4% a year) so a strategy that sits
    in cash almost all year can't score a huge Sharpe from a handful of lucky days."""
    if len(r) < 60:
        return -9.0
    ex = r - ((1 + RF) ** (1 / 365) - 1)
    sd = max(float(ex.std()), 0.002)
    v = float(ex.mean() / sd * math.sqrt(365))
    return v if np.isfinite(v) else -9.0


def fitness(r: pd.Series, folds) -> float:
    s = [fold_sharpe(S.window(r, w)) for w in folds]
    return float(np.mean(s) - 0.5 * np.std(s))


def evolve(ctx: Ctx, folds, pop_size=120, generations=30, seed=17, label="evolve"):
    """Genetic search over allocation programs. Fitness uses only the given yearly folds."""
    rng = random.Random(seed)
    sigs = [c for c in ctx.F.columns if c not in RAW_THR] + ["breadth", "chop", "btc_trend"]
    seen: dict[str, tuple] = {}

    def evaluate(p):
        k = canon(p)
        if k not in seen:
            try:
                r = run_program(ctx, p)
                seen[k] = (fitness(r, folds), r, json.loads(k))
            except Exception as e:  # noqa: BLE001
                print("program failed:", k, e)
                seen[k] = (-99.0, None, json.loads(k))
        return seen[k][0]

    pop = [dict(s) for s in SEEDS] + [random_program(rng, sigs) for _ in range(pop_size - len(SEEDS))]
    history = []
    for g in range(generations):
        scored = sorted(pop, key=evaluate, reverse=True)
        best = scored[0]
        history.append({"search": label, "generation": g + 1, "best_fitness": round(evaluate(best), 4),
                        "evaluated": len(seen), "best": canon(best)})
        print(label, history[-1]["generation"], history[-1]["best_fitness"], len(seen), flush=True)
        elite = scored[: pop_size // 5]
        children = []
        while len(children) < pop_size - len(elite):
            a, b = rng.sample(elite + scored[: pop_size // 2], 2)
            child = {k: rng.choice([a[k], b[k]]) for k in a if k != "conds"}
            conds = [dict(c) for c in a.get("conds", []) + b.get("conds", [])]
            rng.shuffle(conds)
            child["conds"] = conds[: rng.choice([0, 1, 1, 2, 2])]
            for _ in range(rng.choice([1, 1, 2])):
                gene = rng.choice(["universe", "signal", "top", "weight", "rebalance", "buffer", "exposure", "hedge",
                                   "tvol", "cond"])
                if gene == "cond":
                    if child["conds"] and rng.random() < 0.6:
                        c = rng.choice(child["conds"])
                        if c["z"] == "raw":
                            c["thr"] = rng.choice(RAW_THR[c["signal"]])
                        else:
                            c["thr"] = round(max(-2.0, min(2.0, c["thr"] + rng.choice([-0.5, 0.5]))), 2)
                        c["op"] = c["op"] if rng.random() < 0.8 else ("<" if c["op"] == ">" else ">")
                    elif len(child["conds"]) < 2:
                        child["conds"].append(random_cond(rng, sigs))
                    else:
                        child["conds"].pop(rng.randrange(len(child["conds"])))
                else:
                    child[gene] = random_program(rng, sigs)[gene]
            children.append(child)
        pop = elite + children
    for p in pop:
        evaluate(p)
    return seen, history


# --------------------------------------------------------------------------- the novel strategy

def novel_targets(ctx: Ctx, universe: int, lookback: int, k: int, hedge: float, veto: bool, offset: int):
    """"Strong coins minus Bitcoin, skipping crowded trades":
    - rank Coinbase coins by residual momentum against Bitcoin (what a coin did beyond its Bitcoin exposure);
    - skip any coin whose Binance perpetual funding over 14 days is in the top fifth of the universe that day:
      traders there are paying a lot to stay long, which round 1 found tends to precede drops. Binance is only read
      as public information; nothing is traded there;
    - hold the k strongest equally on Coinbase and short Bitcoin's US perp sized to their combined beta, so the
      result is the coins' edge over Bitcoin, not Bitcoin's direction;
    - each of four tranches rebalances monthly on its own week (offset), the fix for the rebalance-day luck we found."""
    sig = ctx.sig(f"resid_{lookback}")
    fund = ctx.d["funding"]
    cols = [c for c in ctx.cols if c in fund.columns]
    f14 = fund[cols].rolling(14, min_periods=7).mean().shift(1).reindex(ctx.idx).reindex(columns=ctx.cols).to_numpy()
    targets, hedges = {}, {}
    for t in ctx.rebalance_days("M", offset):
        w = np.zeros(ctx.N)
        rk = ctx.rank[t]
        uni = np.flatnonzero(~np.isnan(rk) & (rk <= universe) & (np.arange(ctx.N) != ctx.btc_j))
        s = sig[t, uni]
        ok = ~np.isnan(s)
        uni, s = uni[ok], s[ok]
        if veto and len(uni):
            f = f14[t, uni]
            if np.isfinite(f).sum() >= 10:
                cut = np.nanquantile(f, 0.8)
                keep = ~(f > cut)
                uni, s = uni[keep], s[keep]
        if len(uni) >= k:
            sel = uni[np.argsort(-s)[:k]]
            long_w = 1.0 / (1.0 + 0.25 * hedge)
            w[sel] = long_w / k
            if hedge:
                b = float(np.mean(np.nan_to_num(ctx.beta90[t, sel], nan=1.0)))
                hedges[t] = hedge * max(min(b, 2.0), 0.0) * long_w
        targets[t] = w
    return targets, hedges


def novel(ctx: Ctx, universe=100, lookback=90, k=10, hedge=1.0, veto=True, tranches=True) -> pd.Series:
    offs = (0, 7, 14, 21) if tranches else (0,)
    rs = [ctx.simulate(*novel_targets(ctx, universe, lookback, k, hedge, veto, o)) for o in offs]
    return sum(rs) / len(rs)


def novel_variants(ctx):
    for uni in (50, 100):
        for lb in (56, 90):
            for k in (5, 10, 15):
                for hedge in (0.0, 1.0):
                    for veto in (False, True):
                        p = {"universe": uni, "lookback": lb, "k": k, "hedge": hedge, "veto": veto}
                        yield "novel", p, (lambda p=p: novel(ctx, **p))


# --------------------------------------------------------------------------- wide baskets (the friend's style)

def wide_variants(ctx):
    for uni in (50, 100, 150, 200):
        for sel in (("mom_90", 1.0), ("mom_90", 0.5), ("sharpe_90", 0.5), ("resid_90", 0.3)):
            for wt in ("equal", "invvol", "volume"):
                for reb in ("M", "Q"):
                    for reg in ("none", "btc_scale", "breadth", "both"):
                        p = {"universe": uni, "signal": sel[0], "top": sel[1], "weight": wt, "rebalance": reb,
                             "buffer": sel[1] < 1.0, "hedge": 0.0, "tvol": None,
                             "exposure": "btc_scale" if reg in ("btc_scale", "both") else "binary",
                             "conds": ([{"signal": "breadth", "z": "raw", "op": ">", "thr": 0.4}]
                                       if reg in ("breadth", "both") else [])}
                        yield "wide", p, (lambda p=p: run_program(ctx, p))


# --------------------------------------------------------------------------- Bitcoin ETF with listed options

def etf_price(ctx: Ctx, which: str = "IBIT") -> pd.Series:
    """The ETF's own closes where they exist; before it launched, the coin's Coinbase price less a 0.25%/yr fee,
    scaled to join the real series (a stand-in, marked as such on the dashboard)."""
    coin = ctx.close["BTCUSDT" if which == "IBIT" else "ETHUSDT"]
    real = ctx.d["yahoo"].get(which, pd.Series(dtype=float)).reindex(ctx.idx).ffill()
    drag = pd.Series((1 - 0.0025) ** (np.arange(ctx.T) / 365), index=ctx.idx)
    synth = coin * drag
    first = real.first_valid_index()
    if first is None:
        return synth
    synth = synth * (real[first] / synth[first])
    return real.where(real.index >= first, synth)


def _bs(S0, K, T, sig, call: bool, r=RF):
    if sig <= 0 or T <= 0:
        return max((S0 - K) if call else (K - S0), 0.0)
    d1 = (math.log(S0 / K) + (r + 0.5 * sig ** 2) * T) / (sig * math.sqrt(T))
    d2 = d1 - sig * math.sqrt(T)
    if call:
        return S0 * ND.cdf(d1) - K * math.exp(-r * T) * ND.cdf(d2)
    return K * math.exp(-r * T) * ND.cdf(-d2) - S0 * ND.cdf(-d1)


def etf_options(ctx: Ctx, rule: str, overlay: str) -> pd.Series:
    """Hold the Bitcoin ETF (always, or while the Bitcoin trend rule is on) and, each month, write or buy 1-month options.
    Options are priced with Black-Scholes from Deribit's DVOL (IBIT's own implied volatility tracks it), with a
    skew charge on puts (5 vol points per 10% out of the money), 5% of the premium lost to the bid/ask spread on every
    leg, and $0.65 a contract. No free history of real IBIT option prices exists, so this is a model; listed IBIT
    options only started in November 2024. One contract covers 100 shares (about $5,000-6,000)."""
    px = etf_price(ctx)
    ret = px.pct_change(fill_method=None).fillna(0.0)
    if rule == "hold":
        pos = pd.Series(1.0, index=ctx.idx)
    else:
        bt = ctx.F["btc_trend"].fillna(0.0)
        freq = "W-SUN" if rule == "trend_weekly" else "ME"
        pos = bt.resample(freq).last().reindex(ctx.idx).ffill().fillna(0.0)
        if rule.endswith("binary"):
            pos = (pos >= 0.6).astype(float)
    held = pos.shift(1).fillna(0.0)
    r = held * ret + (1 - held) * pd.Series(ctx.cash, index=ctx.idx) - pos.diff().abs().fillna(0) * ETF_COST_BPS / 1e4
    if overlay == "none":
        return r
    dvol = ctx.F["dvol"].ffill() / 100 if "dvol" in ctx.F else pd.Series(np.nan, index=ctx.idx)
    starts = ctx.idx[ctx.idx.day == 1]
    legs = {"cc5": [("call", 1.05, -1)], "cc10": [("call", 1.10, -1)], "cc15": [("call", 1.15, -1)],
            "putspread": [("put", 0.90, 1), ("put", 0.75, -1)], "collar": [("put", 0.90, 1), ("call", 1.10, -1)],
            "put10": [("put", 0.90, 1)]}[overlay]
    for a, b in zip(starts[:-1], starts[1:]):
        size = float(pos.get(a, 0.0))
        iv = dvol.get(a, np.nan)
        if size <= 0 or not np.isfinite(iv):
            continue
        S0, S1, T = px[a], px[b], (b - a).days / 365
        for kind, m, sgn in legs:
            K = S0 * m
            sig = iv + (max(1 - m, 0) * 0.5 if kind == "put" else 0.0)
            prem = _bs(S0, K, T, sig, kind == "call")
            pay = max((S1 - K) if kind == "call" else (K - S1), 0.0)
            fee = 0.65 / 100
            if sgn > 0:  # bought: pay premium plus half-spread
                r[a] -= size * (prem * 1.05 + fee) / S0
                r[b] += size * pay / S0
            else:        # written: receive premium less half-spread
                r[a] += size * (prem * 0.95 - fee) / S0
                r[b] -= size * pay / S0
    return r


def etf_variants(ctx):
    for rule in ("hold", "trend_weekly", "trend_monthly", "trend_weekly_binary"):
        for overlay in ("none", "cc5", "cc10", "cc15", "putspread", "collar", "put10"):
            p = {"rule": rule, "overlay": overlay}
            yield "etf_options", p, (lambda p=p: etf_options(ctx, p["rule"], p["overlay"]))


# --------------------------------------------------------------------------- low-risk yield

def _last_friday(ts: pd.Timestamp) -> pd.Timestamp:
    end = ts + pd.offsets.MonthEnd(0)
    return end - pd.Timedelta(days=(end.dayofweek - 4) % 7)


def cme_basis(ctx: Ctx, min_spread: float | None, buffer: float) -> pd.Series:
    """Hold the Bitcoin ETF and short the same amount of front-month CME Bitcoin futures, rolled at each monthly
    expiry (last Friday). The futures premium over spot, locked at each roll, is the return; `buffer` of the spot
    amount sits as cash margin earning T-bills. With min_spread, only when the locked yield beats T-bills by that much.
    CME's continuous front-month close from Yahoo (BTC=F) is compared with Coinbase's close, which is about 5 hours
    apart, so the premium is the median of the 5 days before each roll. Micro contracts are 0.1 BTC (about $9,000)."""
    fut = ctx.d["yahoo"].get("BTC=F", pd.Series(dtype=float)).reindex(ctx.idx)
    spot = ctx.close["BTCUSDT"]
    cash = pd.Series(ctx.cash, index=ctx.idx)
    r = cash.copy()
    if fut.notna().sum() < 100:
        return r
    rolls = sorted({_last_friday(t) for t in ctx.idx})
    for a, b in zip(rolls[:-1], rolls[1:]):
        if a not in ctx.idx:
            continue
        win = ctx.idx[(ctx.idx > a - pd.Timedelta(days=8)) & (ctx.idx <= a)]
        nxt = _last_friday(a + pd.Timedelta(days=7))
        dte = np.array([(nxt - t).days for t in win])
        prem = (fut[win] / spot[win] - 1).to_numpy()
        ann = prem * 365 / np.maximum(dte, 1)
        ann = ann[np.isfinite(ann)]
        if not len(ann):
            continue
        y = float(np.median(ann))
        span = ctx.idx[(ctx.idx > a) & (ctx.idx <= b)]
        if min_spread is not None and y < float(cash.get(a, RF / 365)) * 360 + min_spread:
            continue
        daily = (y / 365 - 0.0025 / 365 + buffer * cash[span]) / (1 + buffer)
        r[span] = daily
        r[span[:1]] -= (2 * 5 + 2 * ETF_COST_BPS) / 1e4 / (1 + buffer)  # futures roll and ETF trades
    return r


def carry_us(ctx: Ctx, asset: str, staked: bool, commission: float, only_positive: bool,
             funding: pd.Series | None = None) -> pd.Series:
    """Long the coin on Coinbase (optionally staked) and short the same amount of its US perpetual-style future, so the
    price cancels out. Earns the funding shorts receive (Binance's funding stands in for Coinbase's, which is set the
    same way but is not published as free history) plus staking rewards after Coinbase's commission. A third of the
    amount sits as margin earning T-bills. With only_positive, the trade is closed in months when 30-day funding was
    negative (closing and reopening costs both legs)."""
    sym = f"{asset}USDT"
    f = (funding if funding is not None else ctx.d["funding"][sym]).reindex(ctx.idx).fillna(0.0)
    cash = pd.Series(ctx.cash, index=ctx.idx)
    stake = pd.Series(0.0, index=ctx.idx)
    if staked:
        sa = ctx.d["staking"]
        st = (sa.reindex(ctx.idx, method="ffill") if len(sa) else pd.Series(3.0, index=ctx.idx)).fillna(3.0)
        stake = st / 100 / 365 * (1 - commission)
    margin = 1 / 3
    on = pd.Series(1.0, index=ctx.idx)
    if only_positive:
        m = f.rolling(30, min_periods=10).mean().shift(1)
        on = (m > 0).astype(float).resample("ME").last().reindex(ctx.idx).ffill().fillna(1.0)
    held = on.shift(1).fillna(0.0)
    r = (held * (f + stake + margin * cash) + (1 - held) * (1 + margin) * cash) / (1 + margin)
    r -= on.diff().abs().fillna(on) * (SPOT_FEE_BPS + 10 + PERP_COST_BPS) / 1e4 / (1 + margin)
    return r


def yield_variants(ctx):
    yield "yield", {"kind": "tbills"}, (lambda: pd.Series(ctx.cash, index=ctx.idx))
    for ms in (None, 0.01):
        for buf in (0.3, 0.5):
            p = {"kind": "cme_basis", "min_spread": ms, "buffer": buf}
            yield "yield", p, (lambda p=p: cme_basis(ctx, p["min_spread"], p["buffer"]))
    for asset, staked in (("BTC", False), ("ETH", False), ("ETH", True)):
        for op in (False, True):
            for com in ((0.25, 0.35) if staked else (0.0,)):
                p = {"kind": "us_carry", "asset": asset, "staked": staked, "commission": com, "only_positive": op}
                yield "yield", p, (lambda p=p: carry_us(ctx, p["asset"], p["staked"], p["commission"], p["only_positive"]))


# --------------------------------------------------------------------------- why Bitcoin trend broke in 2025

def trend_2025(ctx: Ctx) -> dict:
    """Round 3's weekly Bitcoin trend on Coinbase, year by year: how often it switched and what each switch cost."""
    p = SEEDS[0]
    r = run_program(ctx, p)
    bt = ctx.F["btc_trend"].resample("W-SUN").last()
    btc = ctx.close["BTCUSDT"]
    out = {}
    for y in (2022, 2023, 2024, 2025):
        w = (f"{y}-01-01", f"{y}-12-31")
        x = S.window(r, w)
        s = bt[(bt.index >= pd.Timestamp(w[0], tz="UTC")) & (bt.index <= pd.Timestamp(w[1], tz="UTC"))]
        b = S.window(btc, w)
        ch = S.window(ctx.F["chop"], w)
        out[str(y)] = {"strategy_return": float((1 + x).prod() - 1), "bitcoin_return": float(b.iloc[-1] / b.iloc[0] - 1),
                       "weekly_position_changes": int((s.diff().abs() > 0).sum()),
                       "average_exposure": float(s.mean()), "average_choppiness": float(ch.mean()),
                       "switching_cost": float(s.diff().abs().sum() * (SPOT_FEE_BPS + 3) / 1e4)}
    return out


# --------------------------------------------------------------------------- run

def metrics(r: pd.Series) -> dict:
    m = R2.metrics(r)
    m["fold_2025"] = fold_sharpe(S.window(r, FOLDS4[-1]))
    m["fitness3"] = fitness(r, FOLDS3)
    m["fitness4"] = fitness(r, FOLDS4)
    x = S.window(r, ("2022-01-01", "2025-12-31"))
    m["cagr_2022_25"] = stats(x, 365, RF).get("cagr", np.nan) if len(x) > 60 else np.nan
    return m


def _decorrelated(pool: pd.DataFrame, series: dict, k: int, chosen: list | None = None, max_corr: float = 0.9):
    picked = list(chosen or [])
    out = []
    for row in pool.itertuples():
        r = series[(row.family, row.params)]
        if any(abs(np.corrcoef(r.values, series[q].values)[0, 1]) > max_corr for q in picked):
            continue
        out.append(row)
        picked.append((row.family, row.params))
        if len(out) == k:
            break
    return out, picked


def all_fixed_variants(ctx):
    yield from wide_variants(ctx)
    yield from novel_variants(ctx)
    yield from etf_variants(ctx)
    yield from yield_variants(ctx)


def cmd_dev(pop=160, gens=40):
    d = load(final=False)
    ctx = Ctx(d)
    OUT.mkdir(parents=True, exist_ok=True)
    rows, series = [], {}
    for fam, p, f in all_fixed_variants(ctx):
        r = f()
        key = (fam, json.dumps(p, sort_keys=True))
        series[key] = r
        rows.append({"family": fam, "params": key[1], **metrics(r)})
    print("fixed families done:", len(rows), flush=True)
    hist = []
    for label, folds, seed in (("evolve", FOLDS3, 17), ("evolve_4fold", FOLDS4, 29)):
        seen, h = evolve(ctx, folds, pop, gens, seed, label)
        hist += h
        for k, (_, r, p) in seen.items():
            if r is None:
                continue
            key = (label, k)
            series[key] = r
            rows.append({"family": label, "params": k, **metrics(r)})
    df = pd.DataFrame(rows)
    n_trials = PRIOR_TRIALS + len(df)
    var_sr = float(df["train_sr_daily"].var())
    df["deflated_sharpe_prob"] = [S.deflated_sharpe(r.train_sr_daily, n_trials, var_sr, int(r.train_days), r.train_skew,
                                                    r.train_kurt) if pd.notna(r.train_sr_daily) else np.nan
                                  for r in df.itertuples()]
    df.to_csv(OUT / "variants.csv", index=False)
    pd.DataFrame(hist).to_csv(OUT / "evolution.csv", index=False)
    (OUT / "trend_2025.json").write_text(json.dumps(trend_2025(ctx), indent=1))
    # Candidates, fixed here before any 2026 data exists in this process:
    #  A) any family except evolve_4fold: beat T-bills in 2022-24 AND in 2025, best fitness on 2022-24, top 3
    #  B) evolve_4fold (scored on 2022-25, so 2025 is not a separate check): beat T-bills over 2022-25, top 2
    #  near-duplicates (daily correlation above 0.9 with one already picked) are skipped
    a = df[(df.family != "evolve_4fold") & (df.train_cagr > RF) & (df.val_cagr > RF)].sort_values("fitness3", ascending=False)
    ca, picked = _decorrelated(a, series, 3)
    b = df[(df.family == "evolve_4fold") & (df.cagr_2022_25 > RF)].sort_values("fitness4", ascending=False)
    cb, _ = _decorrelated(b, series, 2, picked)
    cands = [{"family": r.family, "params": json.loads(r.params), "stream": s} for s, rr in (("A", ca), ("B", cb)) for r in rr]
    CAND.write_text(json.dumps(cands, indent=1))
    eq = {f"{c['family']} {json.dumps(c['params'], sort_keys=True)}":
          R2._equity(series[(c["family"], json.dumps(c["params"], sort_keys=True))]) for c in cands}
    if eq:
        pd.DataFrame(eq).to_csv(OUT / "candidates_100.csv")
    fam = df.groupby("family").agg(variants=("params", "size"), beat_tbills_both=("train_cagr", lambda s: 0),
                                   best_train_cagr=("train_cagr", "max"), median_train_cagr=("train_cagr", "median"),
                                   median_val_cagr=("val_cagr", "median"), best_deflated=("deflated_sharpe_prob", "max"))
    both = df[(df.train_cagr > RF) & (df.val_cagr > RF)].groupby("family").size()
    fam["beat_tbills_both"] = both.reindex(fam.index).fillna(0).astype(int)
    fam.to_csv(OUT / "families.csv")
    lines = ["# Round 4: US-tradable search", "",
             f"Variants this round: {len(df):,}; all variants since round 1: {n_trials:,}. "
             f"Best deflated probability {df.deflated_sharpe_prob.max():.2f}.", "", R2.md(fam), "",
             "## Best 20 by fitness on 2022-24", "",
             R2.md(df.sort_values("fitness3", ascending=False).head(20)[
                 ["family", "params", "train_cagr", "train_maxdd", "val_cagr", "val_maxdd", "fitness3"]], False), "",
             "## Candidates for the one-time 2026 check (rule fixed before 2026 was loaded)", ""]
    lines += [f"- [{c['stream']}] {c['family']} {json.dumps(c['params'])}" for c in cands] or ["- none passed"]
    (ROOT / "results" / "ROUND4.md").write_text("\n".join(lines) + "\n")


def build_from_key(ctx: Ctx, family: str, params: dict):
    if family in ("evolve", "evolve_4fold") or family == "wide":
        return lambda offset=0: run_program(ctx, params, offset)
    for fam, p, f in all_fixed_variants(ctx):
        if fam == family and json.dumps(p, sort_keys=True) == json.dumps(params, sort_keys=True):
            return lambda offset=0, f=f: f()
    raise KeyError((family, params))


def random_pick_null(ctx: Ctx, p: dict, n: int = 200, seed: int = 5) -> pd.DataFrame:
    """Same universe, dates, exposure and hedge as the program, but its coins picked at random (equal weight)."""
    rng = np.random.default_rng(seed)
    base_t, base_h = program_targets(ctx, p)
    out = []
    for _ in range(n):
        tg = {}
        for t, w in base_t.items():
            k = int((w > 0).sum())
            if not k:
                tg[t] = w
                continue
            rk = ctx.rank[t]
            uni = np.flatnonzero(~np.isnan(rk) & (rk <= p["universe"]))
            pick = rng.choice(uni, size=min(k, len(uni)), replace=False)
            x = np.zeros(ctx.N)
            x[pick] = w.sum() / len(pick)
            tg[t] = x
        r = ctx.simulate(tg, base_h)
        out.append({"2022_25": float((1 + S.window(r, ("2022-01-01", "2025-12-31"))).prod() - 1),
                    "2026": float((1 + S.window(r, S.HOLD)).prod() - 1)})
    return pd.DataFrame(out)


def cmd_final():
    cands = json.loads(CAND.read_text())
    d = load(final=True)
    ctx = Ctx(d)
    OUT.mkdir(parents=True, exist_ok=True)
    rows, eq, checks = [], {}, []
    for c in cands:
        fn = build_from_key(ctx, c["family"], c["params"])
        r = fn()
        h = S.window(r, S.HOLD)
        name = f"{c['family']} {json.dumps(c['params'], sort_keys=True)}"
        rows.append({"stream": c["stream"], "family": c["family"], "params": json.dumps(c["params"]),
                     "return_2026": float((1 + h).prod() - 1),
                     "worst_drop_2026": stats(h, 365, RF).get("max_drawdown") if len(h) > 30 else np.nan,
                     "return_2022_25": float((1 + S.window(r, ("2022-01-01", "2025-12-31"))).prod() - 1)})
        eq[name] = (100 * (1 + S.window(r, ("2022-01-01", "2026-12-31"))).cumprod()).resample("ME").last()
        p = c["params"]
        rows[-1].update({f"return_{y}": float((1 + S.window(r, (f"{y}-01-01", f"{y}-12-31"))).prod() - 1)
                         for y in (2022, 2023, 2024, 2025)})
        if c["family"] in ("evolve", "evolve_4fold", "wide"):
            tg, _ = program_targets(ctx, p)
            held = pd.Series([ctx.cols[j] for w in tg.values() for j in np.flatnonzero(w > 0)]).value_counts()
            rows[-1]["share_of_rebalances_invested"] = float(np.mean([w.sum() > 0 for w in tg.values()]))
            rows[-1]["coins_held_most"] = ", ".join(f"{k[:-4]} {v}" for k, v in held.head(8).items())
        if c["family"] in ("evolve", "evolve_4fold", "wide") and p.get("rebalance") == "M":
            for off in (7, 14, 21):
                ro = fn(off)
                checks.append({"candidate": name, "check": f"rebalance on day {1 + off}",
                               "return_2022_25": float((1 + S.window(ro, ("2022-01-01", "2025-12-31"))).prod() - 1),
                               "return_2026": float((1 + S.window(ro, S.HOLD)).prod() - 1)})
        if c["family"] in ("evolve", "evolve_4fold", "wide") and p.get("universe", 0) > 2 and p.get("top", 1.0) < 1.0:
            null = random_pick_null(ctx, p)
            checks.append({"candidate": name, "check": "share of 200 random picks that beat it",
                           "return_2022_25": float((null["2022_25"] >= rows[-1]["return_2022_25"]).mean()),
                           "return_2026": float((null["2026"] >= rows[-1]["return_2026"]).mean())})
    pd.DataFrame(rows).to_csv(OUT / "holdout_2026.csv", index=False)
    pd.DataFrame(checks).to_csv(OUT / "luck_checks.csv", index=False)
    if eq:
        pd.DataFrame(eq).to_csv(OUT / "holdout_100.csv")
    with open(ROOT / "results" / "ROUND4.md", "a") as fh:
        fh.write("\n## 2026 holdout (run once)\n\n" + (R2.md(pd.DataFrame(rows), False) if rows else "No candidates.")
                 + "\n\n## Luck checks\n\n" + (R2.md(pd.DataFrame(checks), False) if checks else "None applicable.") + "\n")


def _contributions(ctx: Ctx, targets: dict, hedges: dict, top: int = 15) -> pd.DataFrame:
    """The biggest single-day gains and losses by coin, from the same drift logic as simulate()."""
    w = np.zeros(ctx.N)
    rec = []
    for t in range(ctx.T):
        if t:
            c = w * ctx.R[t]
            pr = float(c.sum())
            for j in np.flatnonzero(np.abs(c) > 0.01):
                rec.append((ctx.idx[t].date(), ctx.cols[j], round(float(w[j]), 3), round(float(ctx.R[t, j]), 3), round(float(c[j]), 4)))
            g = 1.0 + pr
            w = w * (1.0 + ctx.R[t]) / (g if g > 0.01 else 0.01)
        if t in targets:
            w = targets[t].copy()
    df = pd.DataFrame(rec, columns=["date", "coin", "weight", "coin_return", "contribution"])
    return pd.concat([df.nlargest(top, "contribution"), df.nsmallest(top, "contribution")])


def cmd_inspect():
    """Data-quality and sanity checks on the dev data only (2026 never loaded)."""
    d = load(final=False)
    ctx = Ctx(d)
    cb = d["cb"]
    last = cb["close"].apply(lambda c: c.last_valid_index())
    stopped = last[last < ctx.idx[-1] - pd.Timedelta(days=5)]
    lines = ["# Round 4 inspection (dev data, 2026 not loaded)", "",
             f"Coins with candles: {ctx.N}. Coins whose candles stop more than 5 days before the end: {len(stopped)}, "
             f"of which Coinbase still lists as online: {int((cb['status'].reindex(stopped.index) == 'online').sum())}.", ""]
    st = pd.DataFrame({"last_candle": stopped.dt.date, "status": cb["status"].reindex(stopped.index)})
    lines += ["## Coins that stop early (first 40)", "", R2.md(st.head(40)), ""]
    ret = cb["close"].pct_change(fill_method=None)
    big = ret.stack()
    big = big[(big > 1.0) | (big < -0.6)]
    lines += [f"Daily moves above +100% or below -60%: {len(big)}", ""]
    rk = pd.DataFrame(ctx.rank, index=ctx.idx, columns=ctx.cols)
    bt = pd.DataFrame({"move": big.round(3), "volume_rank": [rk.at[i, c] for i, c in big.index]}).sort_values("move")
    lines += [R2.md(pd.concat([bt.head(20), bt.tail(20)])), ""]
    v = pd.read_csv(OUT / "variants.csv")
    picks = [r for r in v[v.family == "evolve"].sort_values("fitness3", ascending=False).head(2).itertuples()]
    picks += [r for r in v[v.family == "novel"].sort_values("fitness3", ascending=False).head(1).itertuples()]
    for r in picks:
        p = json.loads(r.params)
        if r.family == "novel":
            tg, hg = novel_targets(ctx, p["universe"], p["lookback"], p["k"], p["hedge"], p["veto"], 0)
        else:
            tg, hg = program_targets(ctx, p)
        res = ctx.simulate(tg, hg)
        yearly = {y: float((1 + S.window(res, (f"{y}-01-01", f"{y}-12-31"))).prod() - 1) for y in (2022, 2023, 2024, 2025)}
        held = pd.Series([int((w > 0).sum()) for w in tg.values()])
        lines += [f"## {r.family} {r.params}", "", f"Yearly (tranche 0 only for novel): {json.dumps({k: round(x, 3) for k, x in yearly.items()})}",
                  f"Coins held per rebalance: median {held.median():.0f}, rebalances {len(tg)}", "",
                  R2.md(_contributions(ctx, tg, hg), False), ""]
    (ROOT / "results" / "ROUND4_INSPECT.md").write_text("\n".join(lines) + "\n")


HEDGED_DECLARED = "2026-12-31"  # the hedged-trade set below was fixed on this day, before its 2026 results were seen


def funding_sources(ctx: Ctx) -> dict:
    """Funding each hedged trade earns, by source. Earlier dates fall back to the next source and say so."""
    from .data import coinbase_fut as CF
    out, cover = {}, {}
    ids = {}
    try:
        ids = CF.us_perp_ids()
    except Exception as e:  # noqa: BLE001
        print("US perp list unavailable:", e)
    for coin in ("BTC", "ETH"):
        bn = ctx.d["funding"][f"{coin}USDT"].reindex(ctx.idx)
        try:
            intl = CF.intx_funding_daily(f"{coin}-PERP").reindex(ctx.idx)
        except Exception as e:  # noqa: BLE001
            print(coin, "Coinbase International funding unavailable:", e)
            intl = pd.Series(np.nan, index=ctx.idx)
        us = pd.Series(np.nan, index=ctx.idx)
        if coin in ids:
            try:
                us = CF.us_perp_funding_estimate(coin, ids[coin], "2025-06-01", str(ctx.idx[-1].date())).reindex(ctx.idx)
            except Exception as e:  # noqa: BLE001
                print(coin, "US perp candles unavailable:", e)
        out[(coin, "binance")] = bn
        out[(coin, "coinbase_international")] = intl.combine_first(bn)
        out[(coin, "coinbase_us")] = us.combine_first(intl).combine_first(bn)
        cover[coin] = {"coinbase_international_from": str(intl.first_valid_index().date()) if intl.notna().any() else None,
                       "coinbase_us_perp": ids.get(coin), "coinbase_us_from": str(us.first_valid_index().date()) if us.notna().any() else None}
    return out, cover


def cmd_hedged():
    """One-time 2026 test of the hedged (price-neutral) trades, declared before their 2026 results were seen."""
    d = load(final=True)
    ctx = Ctx(d)
    OUT.mkdir(parents=True, exist_ok=True)
    srcs, cover = funding_sources(ctx)
    tb = pd.Series(ctx.cash, index=ctx.idx)
    periods = {"2022_24": ("2022-01-01", "2024-12-31"), "2025": ("2025-01-01", "2025-12-31"), "2026": S.HOLD}

    def row(label, kind, source, r):
        out = {"trade": label, "kind": kind, "funding_source": source}
        for k, w in periods.items():
            x = S.window(r, w)
            out[f"return_{k}"] = (stats(x, 365, RF).get("cagr", np.nan) if k == "2022_24" else float((1 + x).prod() - 1)) if len(x) > 30 else np.nan
        h = S.window(r, S.HOLD)
        out["worst_drop_2026"] = stats(h, 365, RF).get("max_drawdown", np.nan) if len(h) > 30 else np.nan
        return out

    rows = [row("T-bills", "baseline", "-", tb)]
    for coin, staked, com in (("BTC", False, 0.0), ("ETH", False, 0.0), ("ETH", True, 0.25), ("ETH", True, 0.35)):
        for op in (False, True):
            for src in ("binance", "coinbase_international", "coinbase_us"):
                r = carry_us(ctx, coin, staked, com, op, srcs[(coin, src)])
                label = (f"{'Staked ' if staked else ''}{coin} held, same amount shorted on a US future"
                         + (f", {int(com * 100)}% staking commission" if staked else "") + (", paused when funding turns negative" if op else ""))
                rows.append(row(label, "us_carry", src, r))
    for ms in (None, 0.01):
        for buf in (0.3, 0.5):
            rows.append(row(f"Bitcoin ETF held, CME futures shorted, {int(buf * 100)}% cash buffer"
                            + (", only when the premium beats T-bills by 1%+" if ms else ""), "cme_basis", "CME prices", cme_basis(ctx, ms, buf)))
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "hedged_2026.csv", index=False)
    (OUT / "hedged_coverage.json").write_text(json.dumps({"declared": HEDGED_DECLARED, "coverage": cover}, indent=1))
    with open(ROOT / "results" / "ROUND4.md", "a") as fh:
        fh.write("\n## Hedged trades: one-time 2026 test (declared " + HEDGED_DECLARED + ")\n\n" + R2.md(df, False)
                 + "\n\nFunding data coverage: " + json.dumps(cover) + "\n")


class _Lite:
    """Just what carry_us needs: the calendar, T-bill cash rate, Binance funding and staking yields."""

    def __init__(self, end: str):
        from .data import universe as U
        self.idx = pd.date_range(pd.Timestamp("2021-01-01", tz="UTC"), pd.Timestamp(end, tz="UTC"), freq="D")
        try:
            tb = SG.fred("DTB3")
        except Exception as e:  # noqa: BLE001
            print("T-bills unavailable:", e)
            tb = pd.Series(dtype=float)
        self.cash = ((tb.reindex(self.idx, method="ffill") / 100 / 360).fillna(RF / 365) if len(tb)
                     else pd.Series(RF / 365, index=self.idx)).to_numpy(copy=True)
        st = pd.Series(dtype=float)
        try:
            st = staking_apr()
        except Exception as e:  # noqa: BLE001
            print("staking APR unavailable:", e)
        self.d = {"funding": U.funding_panel(["BTCUSDT", "ETHUSDT"], S.START, end[:7], self.idx).fillna(0.0), "staking": st}


def cmd_hedged_us():
    """The hedged trades again, now with Coinbase's US perpetual-style futures where they exist (from July 2025).
    Coinbase International's funding history could not be read from the test machines, so it is left out.
    Same trades as declared on Dec 31, 2026; the CME rows from that run are kept as they were."""
    from .data import coinbase_fut as CF
    end = (pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    ctx = _Lite(end)
    ids = CF.us_perp_ids()
    print("US perps:", ids)
    tb = pd.Series(ctx.cash, index=ctx.idx)
    periods = {"2022_24": ("2022-01-01", "2024-12-31"), "2025": ("2025-01-01", "2025-12-31"), "2026": S.HOLD}
    cover, src = {}, {}
    for coin in ("BTC", "ETH"):
        bn = ctx.d["funding"][f"{coin}USDT"]
        us = pd.Series(dtype=float)
        if coin in ids:
            us = CF.us_perp_funding_estimate(coin, ids[coin], "2025-07-01", end)
        us = us.reindex(ctx.idx)
        src[(coin, "binance")] = bn
        src[(coin, "coinbase_us")] = us.combine_first(bn)
        both = pd.concat([us, bn], axis=1).dropna()
        cover[coin] = {"coinbase_us_perp": ids.get(coin), "coinbase_us_from": str(us.first_valid_index().date()) if us.notna().any() else None,
                       "coinbase_us_yearly_rate_2026": float(S.window(us, S.HOLD).mean() * 365) if us.notna().any() else None,
                       "binance_yearly_rate_2026": float(S.window(bn, S.HOLD).mean() * 365),
                       "daily_correlation_when_both": float(both.corr().iloc[0, 1]) if len(both) > 30 else None}

    def row(label, kind, source, r):
        out = {"trade": label, "kind": kind, "funding_source": source}
        for k, w in periods.items():
            x = S.window(r, w)
            out[f"return_{k}"] = (stats(x, 365, RF).get("cagr", np.nan) if k == "2022_24" else float((1 + x).prod() - 1)) if len(x) > 30 else np.nan
        h = S.window(r, S.HOLD)
        out["worst_drop_2026"] = stats(h, 365, RF).get("max_drawdown", np.nan) if len(h) > 30 else np.nan
        return out

    rows = [row("T-bills", "baseline", "-", tb)]
    for coin, staked, com in (("BTC", False, 0.0), ("ETH", False, 0.0), ("ETH", True, 0.25), ("ETH", True, 0.35)):
        for op in (False, True):
            for s_ in ("binance", "coinbase_us"):
                r = carry_us(ctx, coin, staked, com, op, src[(coin, s_)])
                label = (f"{'Staked ' if staked else ''}{coin} held, same amount shorted on a US future"
                         + (f", {int(com * 100)}% staking commission" if staked else "") + (", paused when funding turns negative" if op else ""))
                rows.append(row(label, "us_carry", s_, r))
    old = OUT / "hedged_2026.csv"
    cme = pd.read_csv(old)[lambda x: x.kind == "cme_basis"] if old.exists() else pd.DataFrame()
    df = pd.concat([pd.DataFrame(rows), cme], ignore_index=True)
    df.to_csv(OUT / "hedged_2026.csv", index=False)
    (OUT / "hedged_coverage.json").write_text(json.dumps({"declared": HEDGED_DECLARED, "coverage": cover,
                                                          "note": "Coinbase International funding could not be read from the test machines."}, indent=1))
    with open(ROOT / "results" / "ROUND4.md", "a") as fh:
        fh.write("\n## Hedged trades with Coinbase US futures data\n\n" + R2.md(df, False) + "\n\n" + json.dumps(cover) + "\n")


def cmd_probe():
    """Print what Coinbase's futures endpoints return from this machine (no market data loaded)."""
    from .data.http import get_bytes
    urls = ["https://api.international.coinbase.com/api/v1/instruments/BTC-PERP/funding?result_limit=3",
            "https://api.coinbase.com/api/v3/brokerage/market/products?product_type=FUTURE&contract_expiry_type=PERPETUAL",
            "https://api.coinbase.com/api/v3/brokerage/market/products?product_type=FUTURE",
            "https://api.exchange.coinbase.com/products/BIP-20DEC30-CDE/candles?granularity=86400"]
    lines = ["# Coinbase futures endpoint probe", ""]
    for u in urls:
        try:
            b = get_bytes(u, cache=False, retries=2) or b""
            txt = b[:1500].decode("utf-8", "replace")
            ids = sorted(set(__import__("re").findall(r'"product_id":"([^"]+)"', b.decode("utf-8", "replace"))))
            lines += [f"## {u}", "", f"{len(b)} bytes; product ids: {', '.join(i for i in ids if 'CDE' in i or 'PERP' in i)[:1500]}", "",
                      "```", txt, "```", ""]
        except Exception as e:  # noqa: BLE001
            lines += [f"## {u}", "", f"failed: {e}", ""]
    (ROOT / "results" / "PROBE.md").write_text("\n".join(lines) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--probe", action="store_true")
    ap.add_argument("--hedged-us", action="store_true")
    ap.add_argument("--hedged", action="store_true")
    ap.add_argument("--inspect", action="store_true")
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--pop", type=int, default=160)
    ap.add_argument("--gens", type=int, default=40)
    a = ap.parse_args()
    if a.hedged_us:
        cmd_hedged_us()
    elif a.probe:
        cmd_probe()
    elif a.hedged:
        cmd_hedged()
    elif a.inspect:
        cmd_inspect()
    elif a.final:
        cmd_final()
    else:
        cmd_dev(a.pop, a.gens)


if __name__ == "__main__":
    main()
