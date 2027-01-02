"""Paper account of round 23: Kalshi's Bitcoin and Ether price contracts and a Bitcoin and Ether position in one book (paper only; reads public data,
never signs in, never places an order).

    python -m tradelab.paper_book --state FOLDER            one look now, if today's is still missing

Once a day, with the other daily paper accounts (after 03:30 UTC):
  compare   every open "will Bitcoin (Ether) reach this price by the end of the month (year)" contract with what Deribit's options say at that moment
  sell      a contract the first time its bid after the fee is 5 cents or more above that, holding it until it ends: 4% of the account at risk each
            ("book") or 2% ("book_small"), 40% in all, and never more than the orders resting within a cent of the best price
  cancel    what the sold contracts lean on is added to round 10's trend position, so one trade a day in Bitcoin and Ether serves both
  hold      longs as shares of a Bitcoin or Ether fund (0.05% a side, 0.25% a year), shorts in Kalshi's small futures (0.13% a side, funding counted)
Three pretend accounts of $1,500: "book" is round 23's rule C6, written down before its test. "book_small" spreads the same rule over more contracts. "trend"
holds the trend alone, for comparison. Do not tune the rules on what follows.
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import time
from pathlib import Path

import pandas as pd

from . import paper_payday as P
from . import round10 as R10
from . import round21 as Q
from .data import coinbase as CB
from .data.http import get_json

START, EDGE, MOST = 1500.0, 0.05, 0.40
EACH = {"book": 0.04, "book_small": 0.02, "trend": 0.0}
SERIES = [f"KX{c}{s}" for c in ("BTC", "ETH") for s in ("MAXMON", "MINMON", "MAXY", "MINY")]
FUND, FUTURE, YEARLY = 5e-4, 13e-4, 0.0025
PERP = {"BTC": ("KXBTCPERP", 1e-4), "ETH": ("KXETHPERP", 1e-3)}


def fee(p: float) -> float:
    return 0.07 * p * (1 - p)


def options(cur: str) -> tuple[float, pd.DataFrame]:
    """Deribit's own volatility for every listed option, and the coin's price."""
    base = "https://www.deribit.com/api/v2/public/"
    S = float(get_json(f"{base}get_index_price?index_name={cur.lower()}_usd", cache=False)["result"]["index_price"])
    rows = []
    for x in get_json(f"{base}get_book_summary_by_currency?currency={cur}&kind=option", cache=False)["result"]:
        p = x["instrument_name"].split("-")
        if len(p) == 4 and p[2].isdigit() and x.get("mark_iv") and (x.get("bid_price") or x.get("ask_price")):
            rows.append((pd.to_datetime(p[1], format="%d%b%y", utc=True) + pd.Timedelta(hours=8), float(p[2]), p[3] == "C", float(x["mark_iv"])))
    return S, pd.DataFrame(rows, columns=["exp", "K", "call", "iv"])


def say(df, S, K, end, now):
    """What options say a touch of K by `end` is worth, and the volatility used; the same way as round 21."""
    T, got = (end - now).total_seconds() / 86400 / 365, []
    for e in sorted(df.exp.unique(), key=lambda e: abs((pd.Timestamp(e) - end).total_seconds()))[:3]:
        te = (pd.Timestamp(e) - now).total_seconds() / 86400 / 365
        z = Q.smile(df, S, K, e, now) if 0.4 < te / T < 2.5 else None
        if z:
            got.append((1 / (abs(math.log(te / T)) + 0.05), *z))
    if not got:
        return None
    w = sum(g[0] for g in got)
    v, sl = (sum(g[0] * g[i] for g in got) / w for i in (1, 2))
    return Q.touch_price(S, K, T, v, sl), v


def contracts(now):
    out = {}
    for s in SERIES:
        for m in P.get("markets", series_ticker=s, status="open", limit=200).get("markets") or []:
            K = m.get("floor_strike") or m.get("cap_strike")
            if K:
                out[m["ticker"]] = {"cur": s[2:5], "up": "MAX" in s, "K": float(K), "end": pd.Timestamp(m["close_time"]), "bid": float(m.get("yes_bid_dollars") or 0), "ask": float(m.get("yes_ask_dollars") or 1)}
        time.sleep(0.3)
    return out


def resting(ticker, n):
    """Average price for selling n contracts into the orders resting within a cent of the best, and how many of them fit."""
    b = (P.get(f"markets/{ticker}/orderbook").get("orderbook_fp") or {}).get("yes_dollars") or []
    b = sorted(((float(p), float(q)) for p, q in b if float(q) >= 1), reverse=True)
    got = cost = 0.0
    for p, q in b:
        if p < b[0][0] - 0.0101 or got >= n:
            break
        x = min(math.floor(q), n - got)
        got, cost = got + x, cost + x * p
    return (cost / got, int(got)) if got else (0.0, 0)


def add(path: Path, rows: list[dict]):
    if rows:
        new = not path.exists()
        with open(path, "a", newline="") as fh:
            w = csv.DictWriter(fh, list(rows[0]))
            if new:
                w.writeheader()
            w.writerows(rows)


def look(folder: Path):
    now = pd.Timestamp.now(tz="UTC")
    day = f"{now:%Y-%m-%d}"
    f = folder / "book_state.json"
    s = json.loads(f.read_text()) if f.exists() else {"started": str(now)[:19], "day": "", "at": time.time(), "price": {}, "accounts": {a: {"money": START, "coins": {"BTC": 0.0, "ETH": 0.0}, "have": {}, "seen": []} for a in EACH}}
    if s["day"] == day:
        return
    C, opt = contracts(now), {c: options(c) for c in PERP}
    S = {c: opt[c][0] for c in opt}
    utc = f"{now:%Y-%m-%d}"
    close = {c: CB.candles(f"{c}-USD", "2025-06-01", utc)["close"].dropna() for c in PERP}
    close = {c: x[x.index < pd.Timestamp(utc, tz="UTC")] for c, x in close.items()}
    if any(x.index[-1] != pd.Timestamp(utc, tz="UTC") - pd.Timedelta(days=1) for x in close.values()) or not C:
        print("the book waits: a price is missing", flush=True)
        return
    trend = {c: float(R10.grid_average(x, True).iloc[-1]) for c, x in close.items()}
    paid = {c: sum(float(x["funding_rate"]) for x in P.get("margin/funding_rates/historical", ticker=k, start_ts=int(s["at"]) + 1, end_ts=int(now.timestamp())).get("funding_rates") or []) if s["price"] else 0.0
            for c, (k, _) in PERP.items()}
    seen = []
    for t, m in C.items():
        x = say(opt[m["cur"]][1], S[m["cur"]], m["K"], m["end"], now) if (m["K"] > S[m["cur"]]) == m["up"] else None
        m["say"], m["iv"] = x or (None, None)
        seen.append({"day": day, "contract": t, "price": S[m["cur"]], "bid": m["bid"], "ask": m["ask"], "options_say": x and round(x[0], 4), "volatility": x and round(x[1], 4)})
    trades, daily = [], {"day": day}
    for a, each in EACH.items():
        z = s["accounts"][a]
        for c in PERP:  # the coins since the last look
            if s["price"]:
                n, was = z["coins"][c], s["price"][c]
                z["money"] += n * (S[c] - was) - max(n, 0) * was * YEARLY * (now.timestamp() - s["at"]) / 86400 / 365 - min(n, 0) * was * paid[c]
        for t in list(z["have"]):
            x = z["have"][t]
            if t in C:
                v, done = C[t]["ask"] if C[t]["ask"] > C[t]["bid"] else x["mark"], False
            else:
                m = (P.get(f"markets/{t}").get("market") or {}) or next(iter(P.get("historical/markets", tickers=t).get("markets") or []), {})
                done = m.get("result") in ("yes", "no")
                v = float(m["result"] == "yes") if done else x["mark"]
            z["money"] -= x["n"] * (v - x["mark"])
            x["mark"] = v
            if done:
                trades.append({"day": day, "account": a, "contract": t, "what": "ended " + m["result"], "n": x["n"], "price": v, "options_say": "", "won": round(x["n"] * (x["sold"] - v - fee(x["sold"])), 4)})
                del z["have"][t]
        if each:
            for t, m in sorted(C.items(), key=lambda q: q[1]["say"] or 9):
                risk = sum(x["n"] * (1 - x["sold"]) for x in z["have"].values())
                if t in z["seen"] or m["say"] is None or not 0 < m["bid"] < m["ask"] or m["bid"] - fee(m["bid"]) < m["say"] + EDGE or risk + each * z["money"] > MOST * z["money"]:
                    continue
                n = math.floor(each * z["money"] / (1 - m["bid"]))
                p, n = resting(t, n) if n else (0.0, 0)
                if not n or p - fee(p) < m["say"] + EDGE:
                    continue
                z["money"] -= n * (m["ask"] - p) + n * fee(p)
                z["have"][t] = {"n": n, "sold": p, "mark": m["ask"], "K": m["K"], "cur": m["cur"], "end": str(m["end"]), "iv": m["iv"], "up": m["up"]}
                z["seen"].append(t)
                trades.append({"day": day, "account": a, "contract": t, "what": "sold", "n": n, "price": round(p, 4), "options_say": round(m["say"], 4), "won": ""})
        for c in PERP:
            lean = 0.0
            for t, x in z["have"].items():
                if x["cur"] == c and (x["K"] > S[c]) == x["up"]:
                    x["iv"] = (C.get(t) or {}).get("iv") or x["iv"]
                    lean += x["n"] * Q.touch_delta(S[c], x["K"], max((pd.Timestamp(x["end"]) - now).total_seconds() / 86400 / 365, 1 / 365), x["iv"])
            new, old = trend[c] * z["money"] / 2 / S[c] + lean, z["coins"][c]
            z["money"] -= (abs(max(new, 0) - max(old, 0)) * FUND + abs(min(new, 0) - min(old, 0)) * FUTURE) * S[c]
            z["coins"][c] = new
        daily |= {a: round(z["money"], 4), f"{a}_contracts": len(z["have"]), f"{a}_at_risk": round(sum(x["n"] * (1 - x["sold"]) for x in z["have"].values()), 2), **{f"{a}_{c}_usd": round(z["coins"][c] * S[c], 2) for c in PERP}}
    s |= {"day": day, "at": now.timestamp(), "price": S}
    folder.mkdir(parents=True, exist_ok=True)
    add(folder / "book_seen.csv", seen)
    add(folder / "book_trades.csv", trades)
    add(folder / "book_daily.csv", [daily])
    tmp = folder / "book_state.tmp"
    tmp.write_text(json.dumps(s, indent=1))
    tmp.replace(f)
    print("book", day, {a: round(s["accounts"][a]["money"], 2) for a in EACH}, "sold today", sum(x["what"] == "sold" for x in trades), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--state", required=True)
    look(Path(p.parse_args().state))


if __name__ == "__main__":
    main()
