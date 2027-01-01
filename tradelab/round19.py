"""Round 19: get paid for resting orders on Kalshi (paper only; reads public data, never signs in, never places an order).

    python -m tradelab.round19 --state /path/to/folder

Kalshi pays members a fixed amount a day in several thousand markets for keeping orders near the best price (its Liquidity Incentive Program, open to
US members, announced to run until June 1, 2027). The pay is shared by size and closeness to the best price, on each side, as long as both sides hold the
target size. The danger is being filled just before bad news.

What this file does, a few times an hour: pretend to rest 300 contracts on both sides of quiet paying markets, next to orders other
people already have there, count as filled whatever
the public trade record says would have reached us, and add the pay our share of the book would have earned.

The rule was fixed on January 1, 2027, before any of these results existed. It came from 768 past quiet market days (May to December 2026), where fills
cost 0.1 to 1.1% of the money in use a day, and from one snapshot of what the program paid. Do not tune it on the paper results.
  price    the best price at which others already rest 100 contracts or more. A tiny order at a better price says little: nobody bothers to trade with it,
           while 300 of ours there would tempt anyone who knows better, and the public record could not show that.
  pick     pays; nobody traded in the last 24 hours; open a day or more and closing in more than two days; our price 3 cents or more on both sides;
           expected pay at least 0.5% a day of the money needed. Best pay first, at most 3 markets an event and 10 a series, until $20,000 is in use.
  drop     pay under 0.25% a day, more than 100 contracts traded in 24 hours, or closing within two days.
  filled   only the other side stays up, at the same kind of price, until the position is closed or the market settles.
  cost     every fill pays Kalshi's maker fee even where none is charged; the account is valued at what the positions would fetch if sold at once, after fees.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path

from .data.http import get_json

API = "https://api.elections.kalshi.com/trade-api/v2"
START, SIZE, MIN_BID, COMPANY = 20000.0, 300.0, 0.03, 100.0
ENTER, KEEP, BUSY, MAX_EVENT, MAX_SERIES, CLOSE_DAYS = 0.005, 0.0025, 100.0, 3, 10, 2.0
EPS = 1e-9


def get(path: str, **q):
    return get_json(f"{API}{path}?{urllib.parse.urlencode(q, doseq=True)}", cache=False) or {}


def when(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def maker_fee(p: float) -> float:
    return 0.0175 * p * (1 - p)


def taker_fee(p: float) -> float:
    return 0.07 * p * (1 - p)


def programs(now: float) -> dict:
    """Market -> (dollars a day, target size, start, end) for every market that pays for resting orders right now."""
    out, cur = {}, None
    for _ in range(60):
        r = get("/incentive_programs", status="active", limit=1000, **({"cursor": cur} if cur else {}))
        for p in r.get("incentive_programs", []):
            a, b, target = when(p["start_date"]), when(p["end_date"]), p.get("target_size_fp") or p.get("target_size")
            if p.get("incentive_type") == "liquidity" and target and a <= now < b:
                out[p["market_ticker"]] = (p["period_reward"] / 1e4 / max((b - a) / 86400, 1e-6), float(target), a, b)
        cur = r.get("next_cursor") or r.get("cursor")
        if not cur:
            break
    return out


def markets(tickers: list) -> dict:
    out = {}
    for k in range(0, len(tickers), 100):
        for m in get("/markets", tickers=",".join(tickers[k:k + 100]), limit=1000).get("markets", []):
            out[m["ticker"]] = m
    return out


def books(tickers: list) -> dict:
    """Ticker -> (yes bids, no bids), each a list of (price, contracts), best first."""
    out = {}
    for k in range(0, len(tickers), 100):
        for b in get("/markets/orderbooks", tickers=tickers[k:k + 100]).get("orderbooks", []):
            o = b["orderbook_fp"]
            out[b["ticker"]] = tuple([(float(p), float(q)) for p, q in reversed(o.get(s) or [])] for s in ("yes_dollars", "no_dollars"))
    return out


def trades(ticker: str, since: float) -> list:
    """(time, yes price, contracts, side of the one who took the price), oldest first."""
    out, cur = [], None
    for _ in range(20):
        r = get("/markets/trades", ticker=ticker, min_ts=int(since), limit=1000, **({"cursor": cur} if cur else {}))
        for t in r.get("trades", []):
            out.append((when(t["created_time"]), float(t["yes_price_dollars"]), float(t["count_fp"]), t["taker_side"]))
        cur = r.get("cursor")
        if not cur or not r.get("trades"):
            break
    return sorted(t for t in out if t[0] > since)


def side_share(levels: list, target: float, price: float, size: float, step: float = 0.01) -> tuple:
    """One side of the book with our order added: (is the target size there, our share of that side's score).

    Kalshi's published formula: the reference price is the first level where a fifth of the target has been reached; each cent below it halves the weight;
    levels count until the target is reached; a side without the target size earns nobody anything."""
    L = [[p, q, 0.0] for p, q in levels]
    if size > 0:
        for row in L:
            if abs(row[0] - price) < EPS:
                row[1] += size
                row[2] = size
                break
        else:
            L.append([price, size, size])
            L.sort(key=lambda r: -r[0])
    have, ref, total, mine = 0.0, None, 0.0, 0.0
    for p, q, m in L:
        have += q
        if ref is None and have >= target / 5 - EPS:
            ref = p
        w = 1.0 if ref is None or p >= ref - EPS else 0.5 ** round((ref - p) / step)
        total += w * q
        mine += w * m
        if have >= target - EPS:
            return True, mine / total if total else 0.0
    return False, 0.0


def share(book: tuple, target: float, qy: tuple, qn: tuple) -> float:
    """Our part of the day's pay. qy and qn are our (price, contracts) on each side, or None."""
    a, sy = side_share(book[0], target, *(qy or (0.0, 0.0)))
    b, sn = side_share(book[1], target, *(qn or (0.0, 0.0)))
    return (sy + sn) / 2 if a and b else 0.0


def fills(h: dict, T: list) -> list:
    """What the public trades since the last look would have taken from our resting orders. At our price, everyone ahead of us is served first;
    a trade at a worse price than ours means our whole order went."""
    out = []
    for t, yes, n, taker in T:
        side, price = ("yes", yes) if taker == "no" else ("no", 1 - yes)
        o = h["orders"].get(side)
        if not o or o["left"] <= EPS or price > o["price"] + EPS:
            continue
        if price < o["price"] - EPS:
            got = o["left"]
        else:
            ahead = min(o["queue"], n)
            o["queue"] -= ahead
            got = min(o["left"], n - ahead)
        if got > EPS:
            o["left"] -= got
            out.append((t, side, o["price"], got))
    return out


def book_fill(h: dict, side: str, price: float, n: float) -> float:
    """Update the position; returns the change in cash. A yes and a no together are worth a dollar and are handed back at once."""
    h[side] += n
    pairs = min(h["yes"], h["no"])
    h["yes"] -= pairs
    h["no"] -= pairs
    return pairs - n * (price + maker_fee(price))


def worth(h: dict, book: tuple, mid: bool = False) -> float:
    """Open position valued at the best bid for it after the taker fee, or at the middle of the market."""
    side, n = ("yes", h["yes"]) if h["yes"] > EPS else ("no", h["no"])
    if n <= EPS:
        return 0.0
    bid, other = book if side == "yes" else book[::-1]
    b, a = bid[0][0] if bid else 0.0, 1 - other[0][0] if other else 1.0
    return n * ((a + b) / 2 if mid else max(b - taker_fee(b), 0.0))


def join(bids: list):
    """(price, contracts ahead of us there): the first level by which others rest 100 contracts or more, or None."""
    have = 0.0
    for p, q in bids:
        have += q
        if have >= COMPANY - EPS:
            return p, q
    return None


def quote(h: dict, book: tuple, entry: bool) -> None:
    """Move our orders to where others rest. An order already at that price keeps its place in the line."""
    new = {}
    for side, bids, held, opposite in (("yes", book[0], h["yes"], h["no"]), ("no", book[1], h["no"], h["yes"])):
        size = opposite if opposite > EPS else (SIZE if entry and held <= EPS else 0.0)
        at = join(bids)
        if size <= EPS or at is None or at[0] < (0.01 if opposite > EPS else MIN_BID) - EPS:
            continue
        p, ahead = at
        old = h["orders"].get(side)
        if old and abs(old["price"] - p) < EPS and old["left"] > EPS:
            ahead = min(ahead, old["queue"])
            size = min(size, old["left"]) if opposite > EPS else size
        new[side] = {"price": p, "left": size, "queue": ahead}
    h["orders"] = new


def tied_up(h: dict) -> float:
    """Money an account would have to put up: what the position cost is already out of cash, so only entry orders count here."""
    if h["yes"] > EPS or h["no"] > EPS:
        return 0.0
    return sum(o["left"] * o["price"] for o in h["orders"].values())


def our(h: dict, side: str):
    o = h["orders"].get(side)
    return (o["price"], o["left"]) if o and o["left"] > EPS else None


def earned(old, new, before: float, after: float, last: float, now: float) -> float:
    """Pay since the last look, in dollars. A program that ended in between pays up to its end, and one that began in between pays from its start."""
    if old and new and list(old) == list(new):
        return new[0] * (before + after) / 2 * (now - last) / 86400
    pay = old[0] * before * max(min(now, old[3]) - last, 0.0) / 86400 if old else 0.0
    return pay + (new[0] * after * max(now - max(last, new[2]), 0.0) / 86400 if new else 0.0)


def step(state: dict, now: float) -> dict:
    """One look: pay, fills, settlements, then new orders. Returns the line for the log."""
    P, H = programs(now), state["held"]
    M = markets(sorted(set(P) | set(H)))
    last, log = state.get("time") or now, []
    Bk = books(sorted(H))
    for t, h in list(H.items()):
        m, b = M.get(t), Bk.get(t, ([], []))
        before = h.get("share", 0.0)
        vol = float((m or {}).get("volume_fp") or 0)
        if vol > h["volume"] + EPS:
            for ts, side, price, n in fills(h, trades(t, last)):
                cash = book_fill(h, side, price, n)
                state["cash"] += cash
                h["cash"] += cash
                log.append([ts, t, side, price, n])
            h["volume"] = vol
        pay = earned(h.get("program"), P.get(t), before, share(b, P[t][1], our(h, "yes"), our(h, "no")) if t in P else 0.0, last, now)
        if pay:
            state["cash"] += pay
            state["pay"] += pay
            h["pay"] += pay
        if m and m.get("result") in ("yes", "no"):
            got = h[m["result"]]
            state["cash"] += got
            h["cash"] += got
            log.append([now, t, "settled " + m["result"], 1.0, got])
            state["closed"].append([t, round(h["pay"], 2), round(h["cash"], 2)])
            del H[t]
    # new orders
    def quiet(m, most):
        return float(m.get("volume_24h_fp") or 0) <= most + EPS and m.get("status") == "active" and when(m["close_time"]) - now > CLOSE_DAYS * 86400

    def expected(t, b):
        y, n = join(b[0]), join(b[1])
        if y is None or n is None or min(y[0], n[0]) < MIN_BID - EPS:
            return 0.0
        return P[t][0] * share(b, P[t][1], (y[0], SIZE), (n[0], SIZE)) / (SIZE * (y[0] + n[0]))

    for t, h in list(H.items()):
        b, m = Bk.get(t, ([], [])), M.get(t)
        flat = h["yes"] <= EPS and h["no"] <= EPS
        entry = flat and m is not None and t in P and quiet(m, BUSY) and expected(t, b) >= KEEP
        if flat and not entry:
            state["closed"].append([t, round(h["pay"], 2), round(h["cash"], 2)])
            del H[t]
            continue
        quote(h, b, entry)
    used = sum(tied_up(h) + (h["yes"] + h["no"] > EPS) * max(-h["cash"], 0.0) for h in H.values())
    fresh = [t for t in P if t not in H and t in M and quiet(M[t], 0.0) and now - when(M[t]["open_time"]) > 86400
             and min(float(M[t].get("yes_bid_dollars") or 0), float(M[t].get("no_bid_dollars") or 0)) >= MIN_BID]
    if used < START - SIZE:
        Bn = books(sorted(fresh))
        rank = sorted(((expected(t, b), t) for t, b in Bn.items()), reverse=True)
        ev, se = {}, {}
        for t in H:
            e = M[t]["event_ticker"] if t in M else t
            ev[e] = ev.get(e, 0) + 1
            se[t.split("-")[0]] = se.get(t.split("-")[0], 0) + 1
        for x, t in rank:
            if x < ENTER:
                break
            need, e, s = SIZE * (join(Bn[t][0])[0] + join(Bn[t][1])[0]), M[t]["event_ticker"], t.split("-")[0]
            if ev.get(e, 0) >= MAX_EVENT or se.get(s, 0) >= MAX_SERIES or used + need > min(START, state["cash"]):
                continue
            H[t] = {"yes": 0.0, "no": 0.0, "orders": {}, "cash": 0.0, "pay": 0.0, "volume": float(M[t].get("volume_fp") or 0), "since": now}
            quote(H[t], Bn[t], True)
            Bk[t] = Bn[t]
            used += need
            ev[e], se[s] = ev.get(e, 0) + 1, se.get(s, 0) + 1
    for t, h in H.items():
        h["share"] = share(Bk.get(t, ([], [])), P[t][1], our(h, "yes"), our(h, "no")) if t in P else 0.0
        h["program"] = list(P[t]) if t in P else None
    state["time"] = now
    state["fills"] += sum(1 for x in log if x[2] in ("yes", "no"))
    sold, mid = (state["cash"] + sum(worth(h, Bk.get(t, ([], [])), k) for t, h in H.items()) for k in (False, True))
    rate = sum(P[t][0] * h["share"] for t, h in H.items() if t in P)
    return {"time": datetime.fromtimestamp(now, timezone.utc).strftime("%Y-%m-%d %H:%M"), "markets": len(H), "holding": sum(h["yes"] + h["no"] > EPS for h in H.values()),
            "money_in_use": round(used, 2), "pay_so_far": round(state["pay"], 2), "pay_rate_a_day": round(rate, 2), "fills": state["fills"],
            "account_if_sold_now": round(sold, 2), "account_at_middle": round(mid, 2)}, log


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--state", required=True, help="folder for state.json, account.csv and fills.csv")
    d = Path(ap.parse_args().state)
    d.mkdir(parents=True, exist_ok=True)
    f = d / "state.json"
    state = json.loads(f.read_text()) if f.exists() else {"cash": START, "pay": 0.0, "fills": 0, "held": {}, "closed": [], "time": None}
    row, log = step(state, time.time())
    f.write_text(json.dumps(state, indent=0))
    for name, rows, head in (("account.csv", [list(row.values())], list(row)), ("fills.csv", log, ["time", "ticker", "what", "price", "contracts"])):
        new = not (d / name).exists()
        with open(d / name, "a", newline="") as out:
            w = csv.writer(out)
            if new:
                w.writerow(head)
            w.writerows(rows)
    print(row)
    for x in log:
        print(x)


if __name__ == "__main__":
    main()
