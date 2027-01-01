"""Round 19's look back: what being filled cost on past market days that paid for resting orders.

    python -m tradelab.round19_history --each 700 --seed 2

Random market-days from the program's own public history, each with its one-minute prices. One unit rests on both sides at the best bids, moved every
minute; after a fill only the other side stays up. "through" counts a fill only when somebody traded at a worse price than ours, "touch" as soon as
somebody traded at ours. Left-overs are valued at the day's end at the middle of the market, or at the price they could be sold for.
Past order books are not public, so the pay itself can't be looked up for past days; only a live record can show it (tradelab/round19.py).
"""
from __future__ import annotations

import argparse
import random
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import round10 as R
from .data import http
from .round19 import get, when

OUT = R.ROOT / "results" / "round19"


def history() -> dict:
    """Program id -> (ticker, series, start, end) for every past liquidity program."""
    out = {}
    for status in ("paid_out", "closed"):
        cur = None
        for _ in range(600):
            r = get("/incentive_programs", status=status, limit=1000, **({"cursor": cur} if cur else {}))
            for p in r.get("incentive_programs", []):
                if p.get("incentive_type") == "liquidity":
                    out[p["id"]] = (p["market_ticker"], p.get("series_ticker"), p["start_date"], p["end_date"])
            cur = r.get("next_cursor") or r.get("cursor")
            if not cur or not r.get("incentive_programs"):
                break
    return out


def num(d, k):
    v = (d or {}).get(k, (d or {}).get(k + "_dollars"))
    return float(v) if v not in (None, "") else np.nan


def one_day(p: tuple, day: int):
    """One market's minute prices for one paid day and the day before."""
    t, s, a, b = p[0], p[1], when(p[2]), when(p[3])
    x0 = int(a + day * 86400)
    x1 = int(min(x0 + 86400, b))
    if x1 - x0 < 6 * 3600:
        return None
    for path in (f"/historical/markets/{t}/candlesticks", f"/series/{s}/markets/{t}/candlesticks"):
        try:
            C = get(path, start_ts=x0 - 86400, end_ts=x1 + 3600, period_interval=1).get("candlesticks") or []
        except RuntimeError:
            C = []
        if C:
            break
    else:
        return None
    vol = lambda c: float(c.get("volume", c.get("volume_fp", 0)) or 0)  # noqa: E731
    before = [c for c in C if c["end_period_ts"] <= x0]
    A = np.full(((x1 - x0) // 60 + 60, 4), np.nan)
    for c in C:
        i = (c["end_period_ts"] - x0) // 60 - 1
        if 0 <= i < len(A):
            A[i] = num(c["yes_bid"], "close"), num(c["yes_ask"], "close"), num(c["price"], "low"), num(c["price"], "high")
    return {"prices": A, "minutes": (x1 - x0) // 60, "traded_before": sum(map(vol, before)) if len(before) > 60 else np.nan}


def rest(r: dict, how: str, lowest: float = 0.03):
    """One unit a side: (result with left-overs at the middle, if sold, fills), as a share of the money needed."""
    A = r["prices"]
    bid, ask = (pd.Series(A[:, k]).ffill().to_numpy() for k in (0, 1))
    n, e = min(r["minutes"], len(A) - 1), 1e-6 if how == "through" else -1e-6
    held = cash = fills = 0
    need = []
    for m in range(n):
        b, a = bid[m], ask[m]
        if not (b >= lowest - 1e-6 and 1 - a >= lowest - 1e-6):
            continue
        need.append(b + 1 - a)
        low, high = A[m + 1, 2], A[m + 1, 3]
        buy, sell = held <= 0 and low < b - e, held >= 0 and high > a + e
        if buy and sell:
            fills += 2
            cash += a - b if held == 0 else 0
        elif buy:
            held, cash, fills = held + 1, cash - b, fills + 1
        elif sell:
            held, cash, fills = held - 1, cash + a, fills + 1
    if not need:
        return None
    k = np.mean(need)
    return (cash + held * (bid[n] + ask[n]) / 2) / k, (cash + held * (bid[n] if held > 0 else ask[n])) / k, fills


def table(days: list) -> pd.DataFrame:
    rows = []
    for how in ("through", "touch"):
        D = pd.DataFrame([(r["traded_before"], *x) for r in days if (x := rest(r, how))], columns=["before", "middle", "sold", "fills"])
        for name, lo, hi in (("no trades the day before", -1, 0), ("1 to 100 contracts", 0, 100), ("100 to 1,000", 100, 1e3), ("1,000 to 10,000", 1e3, 1e4), ("over 10,000", 1e4, 1e12)):
            g = D[(D.before > lo) & (D.before <= hi)]
            rows.append({"traded_day_before": name, "filled_when": how, "market_days": len(g), "no_fill": (g.fills == 0).mean(), "result_at_middle": g.middle.mean(),
                         "se_middle": g.middle.sem(), "result_if_sold": g.sold.mean(), "se_sold": g.sold.sem()})
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--each", type=int, default=700, help="market-days a month")
    ap.add_argument("--seed", type=int, default=2)
    a = ap.parse_args()
    http.MIN_GAP["api.elections.kalshi.com"] = 0.2
    rng, months, pick = random.Random(a.seed), {}, []
    for p in history().values():
        months.setdefault(p[2][:7], []).append(p)
    for _, L in sorted(months.items()):
        pick += rng.sample(L, min(len(L), a.each))
    jobs = [(p, rng.randrange(max(int((when(p[3]) - when(p[2])) / 86400), 1))) for p in pick]
    with ThreadPoolExecutor(5) as ex:
        days = [r for r in ex.map(lambda j: one_day(*j), jobs) if r]
    T = table(days)
    OUT.mkdir(parents=True, exist_ok=True)
    T.round(5).to_csv(OUT / "fill_costs.csv", index=False)
    print(T.round(4).to_string())


if __name__ == "__main__":
    main()
