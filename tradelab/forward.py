"""Runs the forward set (tradelab/forward_rules.py) side by side on paper. Pretend money, public prices, no account and no orders.

    python -m tradelab.forward freeze     # once, before the first paper day: writes the list and the fingerprints
    python -m tradelab.forward day        # every day: adds the days that have finished since the last run, never rewriting one
    python -m tradelab.forward rehearse   # past prices: checks the code and measures how much luck alone would do

Every strategy starts with $100. A decision is made with one day's close (crypto days end at midnight UTC) and traded at the next close, so every order could
really have been placed. Between trades positions drift with prices. Each trade pays forward_rules.cost_bps. Buyers of futures pay the funding Coinbase
publishes, read once a day, and sellers receive it. A position that grows past one and a half times the account is cut back. Money not spent on coins or funds earns the 3-month T-bill rate, less a quarter of the account kept as
margin behind futures. Selling a stock or fund short costs 1% a year. Nobody borrows: positions never add up to more than the account when opened.
Not counted: taxes, whole-contract sizes, and that our own orders would move thin markets.
"""
from __future__ import annotations

import argparse
import concurrent.futures as cf
import hashlib
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import forward_rules as Q
from .data import coinbase as CB
from .data.http import get_json

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "forward"
ADV = "https://api.coinbase.com/api/v3/brokerage/market"
HISTORY = "2024-01-01"                       # prices are always read from here, so a rule sees the same past every day
FIRST, LAST = "2027-01-01", "2028-12-31"     # the close of the first decision; orders fill at the next close. Judged on 2027; 2028 is for the shortlist
FILES = ["forward_rules.py", "forward.py", "forward_judge.py"]
FUNDING_IF_UNKNOWN = 0.00024                 # a day, about 9% a year: Coinbase's usual rate
NYSE_CLOSED = ["2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24"]
NAMES = Q.PERPS + [f"{c}.s" for c in Q.SPOT] + Q.STOCKS
FUTURE = np.array([n in Q.PERPS for n in NAMES])
STOCK = np.array([n in Q.STOCKS for n in NAMES])
COST = np.array([Q.cost_bps(n) for n in NAMES]) / 1e4


def day(s) -> pd.Timestamp:
    return pd.Timestamp(s, tz="UTC")


def fingerprints() -> dict:
    return {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in [*(Path(__file__).parent / f for f in FILES), OUT / "strategies.csv", OUT / "luck.json"]}


# --------------------------------------------------------------------------------------------------------------- prices

def candles(coin: str, start: str, end: str) -> pd.DataFrame:
    """Coinbase's daily closes and dollar volumes. A failed request stops the run instead of leaving a hole; the next day's run catches up."""
    out, t, b = [], day(start), day(end)
    while t <= b:
        u = min(t + pd.Timedelta(days=299), b)
        js = get_json(f"{CB.API}/products/{coin}-USD/candles?granularity=86400&start={t:%Y-%m-%dT00:00:00Z}&end={u:%Y-%m-%dT00:00:00Z}", cache=u < pd.Timestamp.now(tz="UTC") - pd.Timedelta(days=5), missing_ok=True)
        out += js or []
        t = u + pd.Timedelta(days=1)
    d = pd.DataFrame(out, columns=["time", "low", "high", "open", "close", "volume"]).drop_duplicates("time").sort_values("time").astype(float)
    return pd.DataFrame({"close": d.close.to_numpy(), "usd_volume": (d.close * d.volume).to_numpy()}, index=pd.to_datetime(d.time.astype("int64"), unit="s", utc=True))


def crypto(start: str, end: str):
    coins = list(dict.fromkeys(Q.PERPS + Q.SPOT))
    with cf.ThreadPoolExecutor(6) as ex:
        D = dict(zip(coins, ex.map(lambda c: candles(c, start, end), coins)))
    idx = pd.date_range(day(start), day(end), freq="D")
    C = pd.DataFrame({c: d["close"] for c, d in D.items() if len(d)}).reindex(index=idx, columns=coins).ffill()
    V = pd.DataFrame({c: d["usd_volume"] for c, d in D.items() if len(d)}).reindex(index=idx, columns=coins)
    return C, V.fillna(0.0).where(C.notna())


def stocks(start: str) -> pd.DataFrame:
    """Daily closes with dividends counted in."""
    from .round7 import yahoo_ohlc
    out = {}
    for s in Q.STOCKS + Q.SIGNALS:
        for attempt in range(6):
            try:
                out[s] = yahoo_ohlc(s, host=("query2", "query1")[attempt % 2], span=f"period1={int(day(start).timestamp())}&period2=9999999999")["close"]
                break
            except Exception as e:  # noqa: BLE001
                if attempt == 5:
                    raise RuntimeError(f"no prices for {s}") from e
                time.sleep(20 * (attempt + 1))
    return pd.DataFrame(out)


def panel(start: str, end: str, K: pd.DataFrame | None = None) -> tuple:
    """All prices on calendar days up to `end`; which days each stock really traded; coin volumes."""
    C, V = crypto(start, end)
    K = (stocks(start) if K is None else K).reindex(C.index)
    P = pd.concat([C[Q.PERPS], C[Q.SPOT].add_suffix(".s"), K.ffill()], axis=1)
    Q.TRADED.clear()
    Q.TRADED.update({s: K[s].notna() for s in K})
    return P, V


def funding_now() -> dict:
    """Coinbase's funding for its US futures at this moment, as a daily rate."""
    out = {}
    for p in (get_json(f"{ADV}/products?product_type=FUTURE", cache=False) or {}).get("products", []):
        d = p.get("future_product_details") or {}
        c, r = d.get("contract_root_unit"), d.get("funding_rate")
        if c in Q.PERPS and str(d.get("contract_expiry"))[:4] >= "2030" and r not in (None, ""):  # the ones that don't expire
            hours = float(str(d.get("funding_interval") or "3600s").rstrip("s")) / 3600
            if abs(float(r)) * 24 / hours < 0.02:
                out[c] = float(r) * 24 / hours
    return out


# ------------------------------------------------------------------------------------------------------------- accounts

class Books:
    """All accounts at once: money, positions (shares of the account), orders waiting for the next close, and the last target traded to."""

    def __init__(self, n: int):
        self.money, self.held = np.full(n, 100.0), np.zeros((n, len(NAMES)))
        self.order, self.target = np.full((n, len(NAMES)), np.nan), np.full((n, len(NAMES)), np.nan)

    def earn(self, ret, fund, tbill):
        """One day of prices. Returns each account's gain."""
        w = self.held
        coins_funds = w[:, ~FUTURE].clip(min=0).sum(axis=1)
        margin = 0.25 * np.abs(w[:, FUTURE]).sum(axis=1).clip(max=1.0)
        g = w @ ret - w[:, FUTURE] @ fund[FUTURE] + (1 - coins_funds - margin).clip(0, 1) * tbill - (-w[:, STOCK]).clip(min=0).sum(axis=1) * 0.01 / 365
        g = np.maximum(g, -1.0)
        dead = g <= -0.99
        self.held = np.where(dead[:, None], 0.0, w * (1 + ret) / np.where(dead, 1.0, 1 + g)[:, None])
        self.money = self.money * (1 + g)
        return g

    def trade(self, can: np.ndarray):
        """Fill waiting orders. When one part of a decision can't trade today (a stock on a Saturday), all of it waits, so no account ever holds
        two things on the same money. Coins not listed yet are skipped. Returns each account's cost."""
        wants = ~np.isnan(self.order) & (np.abs(np.nan_to_num(self.order) - self.held) > 1e-12)
        stuck = (wants & STOCK[None, :] & ~can[None, :]).any(axis=1)
        go = ~np.isnan(self.order) & can[None, :] & ~stuck[:, None]
        new = np.where(go, np.nan_to_num(self.order), self.held)
        cost = np.abs(new - self.held) @ COST
        done = go | (np.abs(self.order - new) < 1e-12)  # nothing left to do there
        self.held, self.order = new, np.where(done, np.nan, self.order)
        self.money = self.money * (1 - cost)
        return cost

    def decide(self, i: int, row: np.ndarray, always: bool):
        """Place orders when the wanted position changed, or on every check day for rules that only look weekly or monthly."""
        if always or not np.allclose(row, self.target[i], equal_nan=False, atol=1e-9):
            self.order[i], self.target[i] = row, row

    def cut_back(self):
        """A position that has drifted to half again the account it may use goes back to its target at the next close, as a broker would insist."""
        for i in np.flatnonzero(np.abs(self.held).sum(axis=1) > 1.5 * np.maximum(np.abs(np.nan_to_num(self.target)).sum(axis=1), 1.0)):
            if np.isnan(self.order[i]).all():
                self.order[i] = self.target[i]


def decisions(S: list, P, V, F) -> list:
    """Each strategy's targets over all days: (dates that are check days, values on them, whether checks are sparse)."""
    out = []
    for s in S:
        W = s["fn"](P, V, F)
        A = W.reindex(columns=NAMES).fillna(0.0).to_numpy()
        gross = np.abs(A).sum(axis=1)
        most = 1.5 if s["family"] == "Funding" else 1.0  # holding a coin and selling its future ties up the coin's price plus margin
        A = A / np.maximum(gross / most, 1.0)[:, None]
        out.append(({t: k for k, t in enumerate(W.index)}, A, len(W) < 0.9 * len(P)))
    return out


def run(S, P, V, F, days, books: Books, D: list, tbill, fresh: bool):
    """Walk through `days`, adding each day's gain. Returns a table of account values."""
    R = P[NAMES].pct_change(fill_method=None).fillna(0.0)
    known = F.reindex(columns=Q.PERPS)
    rows = []
    for t in days:
        m = known[known.index <= t]
        today = m.loc[t] if t in m.index else pd.Series(np.nan, Q.PERPS)
        f = today.fillna(m.mean()).fillna(FUNDING_IF_UNKNOWN)
        fund = np.array([f[n] if n in f.index else 0.0 for n in NAMES])
        g = np.zeros(len(S)) if fresh else books.earn(R.loc[t].to_numpy(), fund, float(tbill.loc[t]))
        cost = books.trade(np.where(STOCK, bool(Q.TRADED["SPY"].loc[t]), True) & P.loc[t, NAMES].notna().to_numpy())
        for i, (at, A, sparse) in enumerate(D):
            if t in at:
                books.decide(i, A[at[t]], sparse)
            elif fresh:  # the very first day: start from the last check day's position
                past = [x for x in at if x < t]
                if past:
                    books.decide(i, A[at[max(past)]], True)
        fresh = False
        books.cut_back()
        rows.append((1 + g) * (1 - cost) - 1)
    return pd.DataFrame(rows, index=days, columns=[s["id"] for s in S])


def save(books: Books, S: list, t):
    def pack(row):
        return {NAMES[j]: round(float(row[j]), 6) for j in np.flatnonzero(~np.isnan(row) & (np.abs(np.nan_to_num(row)) > 1e-9))}
    st = {s["id"]: {"money": round(float(books.money[i]), 6), "held": pack(books.held[i]), "target": pack(books.target[i]),
                    "waiting": [NAMES[j] for j in np.flatnonzero(~np.isnan(books.order[i]) & ((np.abs(np.nan_to_num(books.order[i])) > 1e-9) | (np.abs(books.held[i]) > 1e-9)))], "order": pack(books.order[i])} for i, s in enumerate(S)}
    (OUT / "accounts.json").write_text("{\"after_close_of\": \"" + str(t.date()) + "\", \"accounts\": {\n" + ",\n".join(f"{json.dumps(k)}: {json.dumps(v)}" for k, v in st.items()) + "\n}}\n")


def restore(S: list):
    f = OUT / "accounts.json"
    b = Books(len(S))
    if not f.exists():
        return b, None
    js = json.loads(f.read_text())
    at = {n: j for j, n in enumerate(NAMES)}
    for i, s in enumerate(S):
        a = js["accounts"][s["id"]]
        b.money[i], b.target[i] = a["money"], 0.0
        for k, v in a["held"].items():
            b.held[i, at[k]] = v
        for k, v in a["target"].items():
            b.target[i, at[k]] = v
        for k in a["waiting"]:
            b.order[i, at[k]] = a["order"].get(k, 0.0)
    return b, day(js["after_close_of"])


# ------------------------------------------------------------------------------------------------------------ commands

def cmd_freeze():
    if (OUT / "accounts.json").exists():
        raise SystemExit("The paper run has started; the list can't be frozen again.")
    OUT.mkdir(parents=True, exist_ok=True)
    S = Q.build()
    pd.DataFrame([{"id": s["id"], "family": s["family"], "counts": not Q.is_control(s), "what it does": s["words"]} for s in S]).to_csv(OUT / "strategies.csv", index=False)
    pd.DataFrame({"market": NAMES, "cost_each_way_percent": COST * 100}).to_csv(OUT / "costs.csv", index=False)
    (OUT / "FROZEN.json").write_text(json.dumps({"frozen_at": pd.Timestamp.now(tz="UTC").strftime("%Y-%m-%d %H:%M UTC"), "strategies": sum(not Q.is_control(s) for s in S),
                                                "comparisons": sum(Q.is_control(s) for s in S), "first_decision": f"{FIRST} close", "first_orders_fill": str((day(FIRST) + pd.Timedelta(days=1)).date()) + " close",
                                                "judged_on": "2027-01-02 to 2027-12-31", "last_day": LAST, "sha256": fingerprints()}, indent=1) + "\n")
    print((OUT / "FROZEN.json").read_text())


def finished(P, t) -> bool:
    """A weekday the stock market was open counts as finished once SPY's close, or a later one, is in."""
    return bool(Q.TRADED["SPY"].loc[t:].any()) or t.weekday() >= 5 or str(t.date()) in NYSE_CLOSED


def cmd_day():
    if json.loads((OUT / "FROZEN.json").read_text())["sha256"] != fingerprints():
        raise SystemExit("The frozen files have changed since they were frozen. Nothing was added.")
    S = Q.build()
    books, last = restore(S)
    now = pd.Timestamp.now(tz="UTC").normalize()
    end = min(now - pd.Timedelta(days=1), day(LAST))
    # today's funding reading stands for the last finished day
    log = OUT / "funding.csv"
    F = pd.read_csv(log, index_col=0) if log.exists() else pd.DataFrame(columns=Q.PERPS, dtype=float)
    F.index = pd.to_datetime(F.index, utc=True)
    if now - pd.Timedelta(days=1) >= day(FIRST) and now - pd.Timedelta(days=1) not in F.index:
        try:
            F.loc[now - pd.Timedelta(days=1)] = pd.Series(funding_now()).reindex(Q.PERPS)
            F.sort_index().rename_axis("date").rename(index=lambda t: str(t.date())).to_csv(log)
        except Exception as e:  # noqa: BLE001
            print("funding not readable today:", e)
    days = [t for t in pd.date_range(day(FIRST) if last is None else last + pd.Timedelta(days=1), end, freq="D")]
    if not days:
        print("No finished day to add.")
        return
    P, V = panel(HISTORY, f"{end:%Y-%m-%d}")
    keep = []
    for t in days:
        if not finished(P, t) or P.loc[t, "BTC"] != P.loc[t, "BTC"]:
            print("waiting for prices of", t.date())
            break
        keep.append(t)
    if not keep:
        return
    F = F.sort_index().astype(float)
    F = F[F.index <= keep[-1]]
    tb = (P["^IRX"] / 100 / 365).ffill()
    D = decisions(S, P, V, F.reindex(P.index))
    lines, fresh = [], last is None
    for t in keep:
        run(S, P, V, F, [t], books, D, tb, fresh)
        fresh = False
        lines.append([str(t.date()), now.strftime("%Y-%m-%d"), *np.round(books.money, 4)])
    f = OUT / "accounts.csv"
    pd.DataFrame(lines, columns=["date", "recorded_on", *[s["id"] for s in S]]).to_csv(f, mode="a", header=not f.exists(), index=False)
    save(books, S, keep[-1])
    from .forward_judge import summary
    print(json.dumps(summary(), indent=1))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("command", choices=["freeze", "day", "rehearse", "rehearse-crypto"])
    a = ap.parse_args().command
    if a == "freeze":
        cmd_freeze()
    elif a == "day":
        cmd_day()
    else:
        from .forward_judge import rehearse
        rehearse(stocks_too=a == "rehearse")


if __name__ == "__main__":
    main()
