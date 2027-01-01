"""How the forward set is judged. Written and frozen before the first paper day; see results/forward/HOW_JUDGED.md for the same in plain words.

    python -m tradelab.forward_judge             # where things stand; gives a verdict only from a judging day on

A strategy passes only if all four hold, over every day since its first order:
  1. it made 20% a year or more after costs;
  2. what it made beyond simply riding Bitcoin and the US stock market is too good for luck, counting every strategy in the set: its t-value is above
     LIMIT, the value that the best of all of them reaches by luck only 1 time in 40 when none has any edge;
  3. it was up in both halves of the time;
  4. its worst drop stayed under 35%.
First judging day: January 1, 2028. Those that meet 1, 3 and 4 but not 2 can make a shortlist, the 10 with the highest t-values, which runs on
unchanged through 2028 and is judged on 2028 alone, with the limit for 10 strategies. That second test also allows luck 1 time in 40.
"""
from __future__ import annotations

import json
import math

import numpy as np
import pandas as pd

from . import forward as FW
from . import forward_rules as Q

GOAL, WORST, LAGS, CHANCE = 0.20, 0.35, 5, 0.025
JUDGED = pd.Timestamp("2028-01-01", tz="UTC")


def tvalues(R: np.ndarray, M: np.ndarray, moved: np.ndarray | None = None) -> np.ndarray:
    """t-value of each column's average gain beyond its exposure to the markets in M (daily, over cash); allows for five days of memory.
    Zero for anything that had a gain or loss on fewer than 60 days: a few lucky days can't be judged this way."""
    X = np.column_stack([np.ones(len(R)), M])
    G = np.linalg.pinv(X.T @ X)
    B = G @ X.T @ R
    E = R - X @ B
    U = X @ G[:, 0]                       # the weights that turn daily leftovers into the average
    Z = E * U[:, None]
    var = (Z ** 2).sum(axis=0)
    for k in range(1, LAGS + 1):
        var += 2 * (1 - k / (LAGS + 1)) * (Z[k:] * Z[:-k]).sum(axis=0)
    t = np.where(var > 1e-18, B[0] / np.sqrt(np.maximum(var, 1e-18)), 0.0)
    return t if moved is None else np.where(moved, t, 0.0)


def active(X: np.ndarray) -> np.ndarray:
    return (np.abs(X) > 2e-4).sum(axis=0) >= 60


def score(R: pd.DataFrame, cash: pd.Series, market: pd.DataFrame) -> pd.DataFrame:
    """Daily gains in, one line a strategy out."""
    eq = (1 + R).cumprod()
    half = len(R) // 2
    return pd.DataFrame({"per_year": eq.iloc[-1] ** (365 / len(R)) - 1, "t": tvalues(R.sub(cash, axis=0).to_numpy(), market.sub(cash, axis=0).to_numpy(), active(R.sub(cash, axis=0).to_numpy())),
                         "first_half": eq.iloc[half - 1] - 1, "second_half": eq.iloc[-1] / eq.iloc[half - 1] - 1,
                         "worst_drop": 1 - (eq / eq.cummax().clip(lower=1.0)).min()}, index=R.columns)


def passes(s: pd.DataFrame, limit: float) -> pd.Series:
    return (s.per_year >= GOAL) & (s.t > limit) & (s.first_half > 0) & (s.second_half > 0) & (s.worst_drop < WORST)


# ------------------------------------------------------------------------------------- how much luck alone does (rehearsal)

def resample(n: int, days: int, block: int, rng) -> np.ndarray:
    k = math.ceil(days / block)
    return ((rng.integers(0, n, k)[:, None] + np.arange(block)) % n).ravel()[:days]


def luck(R: pd.DataFrame, cash: pd.Series, market: pd.DataFrame, draws=3000, days=364, block=20, seed=27) -> dict:
    """Takes every strategy's real past swings and how they move together, removes any past edge, and replays made-up years of that."""
    rng, ids = np.random.default_rng(seed), list(R.columns)
    c = float(cash.mean())
    X = R.sub(cash, axis=0).fillna(0.0).to_numpy()
    m = market.sub(cash, axis=0).fillna(0.0).to_numpy()
    flat, still = X - X.mean(axis=0), m - m.mean(axis=0)   # nobody, and no market, earns more than cash on average
    D = np.column_stack([np.ones(len(m)), m])
    noedge = X - (D @ np.linalg.lstsq(D, X, rcond=None)[0])[:, :]  # leftovers after the markets
    beta = np.linalg.lstsq(D, X, rcond=None)[0][1:]
    clear, clear_up, best, best10, t_all, passed = [], [], [], [], [], []
    for _ in range(draws):
        i = resample(len(X), days, block, rng)
        y = flat[i]
        total = np.exp(np.log1p(np.maximum(y + c, -0.99)).sum(axis=0)) - 1
        clear.append(int((total >= GOAL).sum()))
        lucky = noedge[i] + m[i] @ beta                         # no skill, but the markets themselves as good as in 2022 to 2026
        clear_up.append(int((np.exp(np.log1p(np.maximum(lucky + c, -0.99)).sum(axis=0)) - 1 >= GOAL).sum()))
        t = tvalues(y, still[i], active(X[i]))
        t_all.append(t)
        best.append(t.max())
        best10.append(t[rng.choice(len(t), min(10, len(t)), replace=False)].max())
        passed.append((total, t))
    T = np.array(t_all)
    limit, limit10 = float(np.quantile(best, 1 - CHANCE)), float(np.quantile(best10, 1 - CHANCE))
    sd = T.std(axis=0)
    power = {str(s): {"all": round(float(np.mean([(T[:, j] + s * math.sqrt(days / 365) > limit).mean() for j in range(T.shape[1])])), 3),
                      "shortlist": round(float(np.mean([(T[:, j] + s * math.sqrt(days / 365) > limit10).mean() for j in range(T.shape[1])])), 3)} for s in (1, 2, 3, 4)}
    q = lambda a: {"average": round(float(np.mean(a)), 1), "1 in 20 below": int(np.quantile(a, .05)), "1 in 20 above": int(np.quantile(a, .95))}  # noqa: E731
    rho = np.corrcoef(X.T)
    ev = np.clip(np.linalg.eigvalsh(np.nan_to_num(rho)), 0, None)
    return {"strategies": len(ids), "past_days_used": len(R), "swings_a_year_middle": round(float(np.median(X.std(axis=0)) * 365 ** .5), 3),
            "clear_20_by_luck_if_markets_go_nowhere": q(clear), "clear_20_by_luck_if_markets_do_as_in_2022_to_2026": q(clear_up),
            "limit_all": round(limit, 2), "limit_shortlist_of_10": round(limit10, 2), "t_spread": round(float(np.median(sd)), 2),
            "chance_a_real_edge_passes_by_quality": power, "worth_about_this_many_unrelated_strategies": round(float(ev.sum() ** 2 / (ev ** 2).sum()), 1)}


def rehearse(stocks_too=True, start="2020-06-01", use="2022-01-01"):
    """Past prices: does every rule run, trade and stay within its limits, and what would luck do? Past returns are neither saved nor used to pick."""
    end = "2026-12-30"
    K = None if stocks_too else pd.DataFrame(index=pd.date_range(FW.day(start), FW.day(end), freq="D"), columns=Q.STOCKS + Q.SIGNALS, dtype=float)
    P, V = FW.panel(start, end, K)
    S = [s for s in Q.build()]
    rng = np.random.default_rng(1)
    F = pd.DataFrame(0.00024 + rng.normal(0, 0.0002, (len(P), len(Q.PERPS))), P.index, Q.PERPS)  # stand-in: Coinbase has no free funding history
    tb = (P["^IRX"] / 100 / 365).ffill().fillna(0.04 / 365)
    D = FW.decisions(S, P, V, F)
    days = P.index[P.index >= FW.day(use)]
    books = FW.Books(len(S))
    R, held, trades = [], [], np.zeros(len(S))
    fresh = True
    for t in days:
        before = books.held.copy()
        R.append(FW.run(S, P, V, F, [t], books, D, tb, fresh))
        fresh = False
        trades += np.abs(books.held - before).sum(axis=1) / 2
        held.append(np.abs(books.held).sum(axis=1))
    R = pd.concat(R)
    use_ids = [s["id"] for s in S if not Q.is_control(s)]
    never = [i for i in R if (R[i].abs() > 1e-3).sum() < 30]
    chk = pd.DataFrame({"family": [s["family"] for s in S], "in_use": np.mean(held, axis=0).round(2), "most": np.max(held, axis=0).round(2), "swings": (R.std() * 365 ** .5).round(3).to_numpy(),
                        "turned_over_a_year": (trades / len(R) * 365).round(1)}, index=R.columns)
    FW.OUT.mkdir(parents=True, exist_ok=True)
    print(chk.groupby("family")[["in_use", "most", "swings", "turned_over_a_year"]].agg(["median", "max"]).to_string())
    print("barely moving:", never)
    chk.to_csv(FW.OUT / "rehearsal.csv")
    market = pd.DataFrame({"BTC": P["BTC"].pct_change(fill_method=None), "SPY": P["SPY"].pct_change(fill_method=None)}).reindex(R.index).fillna(0.0)
    good = [i for i in use_ids if i not in never]
    J = luck(R[good], tb.reindex(R.index), market)
    J["left_out_because_they_hardly_move"] = [i for i in use_ids if i in never]
    flips = [i for i in R if i.startswith("flip-")]
    J["coin_flip_check"] = {"flips": len(flips), "years_over_20_percent": round(float(np.mean([((1 + R[flips].iloc[k:k + 365]).prod() - 1 >= GOAL).mean() for k in range(0, len(R) - 364, 91)])), 3)}
    if stocks_too:
        (FW.OUT / "luck.json").write_text(json.dumps(J, indent=1) + "\n")
    print(json.dumps(J, indent=1))
    return R, chk, J


# ------------------------------------------------------------------------------------------------------ where things stand

def summary() -> dict:
    """Written after every run for the dashboard: counts against luck. No strategy is named as good or bad before the judging day."""
    f = FW.OUT / "accounts.csv"
    A = pd.read_csv(f, index_col=0).drop(columns="recorded_on")
    A.index = pd.to_datetime(A.index, utc=True)
    S = Q.build()
    cand, flips = [s["id"] for s in S if not Q.is_control(s)], [s["id"] for s in S if s["id"].startswith("flip-")]
    n = max(len(A) - 1, 0)
    last = A.iloc[-1] / 100 - 1
    L = json.loads((FW.OUT / "luck.json").read_text())
    out = {"after_close_of": str(A.index[-1].date()), "paper_days": n, "strategies": len(cand), "ahead": int((last[cand] > 0).sum()), "middle": round(float(last[cand].median()), 4),
           "up_20_or_more": int((last[cand] >= GOAL).sum()), "coin_flips": len(flips), "coin_flips_up_20_or_more": int((last[flips] >= GOAL).sum()),
           "holding": {s["id"][5:]: round(float(last[s["id"]]), 4) for s in S if s["id"].startswith("hold-")},
           "families": {k: {"strategies": len(v), "middle": round(float(last[v].median()), 4)} for k, v in pd.Series({s["id"]: s["family"] for s in S}).groupby(lambda i: next(s["family"] for s in S if s["id"] == i)).groups.items()},
           "first_judging_day": str(JUDGED.date()), "verdict": "No verdict before January 1, 2028."}
    out["verdict"] = verdicts(A, cand, L) or out["verdict"]
    (FW.OUT / "summary.json").write_text(json.dumps(out, indent=1) + "\n")
    return out


def verdicts(A: pd.DataFrame, cand: list, L: dict) -> dict | None:
    """Each verdict is reached once, on the first run that has the whole year, and never again."""
    first, second = FW.OUT / "verdict_2027.csv", FW.OUT / "verdict_2028.csv"

    def judged(ids, a, b):
        X = A.loc[FW.day(a) - pd.Timedelta(days=1):FW.day(b), ids]
        R = X.pct_change().iloc[1:]
        P, _ = FW.panel(FW.HISTORY, b)
        tb = (P["^IRX"] / 100 / 365).ffill().reindex(R.index)
        M = P[["BTC", "SPY"]].pct_change(fill_method=None).reindex(R.index).fillna(0.0)
        return score(R, tb, M)

    if not first.exists() and A.index[-1] >= JUDGED - pd.Timedelta(days=1):
        s = judged(cand, "2027-01-02", "2027-12-31")
        s["passes"] = passes(s, L["limit_all"])
        near = s[(s.per_year >= GOAL) & (s.first_half > 0) & (s.second_half > 0) & (s.worst_drop < WORST) & ~s.passes]
        s["shortlist"] = s.index.isin(near.sort_values("t", ascending=False).index[:10])
        s.sort_values("t", ascending=False).round(4).to_csv(first)
    if not first.exists():
        return None
    s = pd.read_csv(first, index_col=0)
    out = {"passed": list(s.index[s.passes]), "shortlist_for_2028": list(s.index[s.shortlist])}
    if out["shortlist_for_2028"] and not second.exists() and A.index[-1] >= FW.day("2028-12-31"):
        z = judged(out["shortlist_for_2028"], "2028-01-01", "2028-12-31")
        z["passes"] = passes(z, L["limit_shortlist_of_10"])
        z.round(4).to_csv(second)
    if second.exists():
        z = pd.read_csv(second, index_col=0)
        out["passed_in_2028"] = list(z.index[z.passes])
    return out


if __name__ == "__main__":
    print(json.dumps(summary(), indent=1))
