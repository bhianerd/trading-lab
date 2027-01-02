"""Paper account of round 21: be in Kalshi's futures for the few seconds when their holders are paid (paper only; reads public data, never signs in,
never places an order).

    python -m tradelab.paper_payday --state FOLDER --hours 5        watch until then
    python -m tradelab.paper_payday --linger                         sleep past a payment that is less than 15 minutes away

Two pretend accounts of $1,500 from January 2, 2027. "payday" does only this. "both" also holds round 10's Bitcoin and Ether trend, in Kalshi's own
futures, checked after each UTC day. The rule was fixed on January 2, 2027, from payments between September and January 1. Do not tune it on what follows.
  when     each payment time of Kalshi's metal, stock index, currency and energy futures (New York 10:00, 16:00, 11:00, 14:30)
  pick     one minute before: the payment Kalshi expects, less two fees and the spread our size would pay, is above zero
  enter    about five seconds before, on the side that is paid, at the prices other people's orders really offer at that moment
  leave    about one second after, the same way. The payment is the one Kalshi publishes, cut to a hundredth of a cent a contract as Kalshi does
  size     half the largest position the exchange would allow, at most 5 times the account, split when several pay at once. Never more than the book holds.
  fees     Kalshi's for its smallest customers
"""
from __future__ import annotations

import argparse
import csv
import json
import math
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://api.elections.kalshi.com/trade-api/v2"
FEE_BP = {"Metals": 0.72, "Indices": 0.72, "FX": 1.68, "Energy": 2.4}
CRYPTO_BP, START, SHARE, CAP, BAND = 12.0, 1500.0, 0.5, 5.0, 0.05
TREND = {"BTC": "KXBTCPERP", "ETH": "KXETHPERP"}
COLS = ["paid_at", "market", "expected_bp", "paid_bp", "side", "entered_sec_before", "left_sec_after", "in", "out", "mark", "half_spread_bp", "kept_bp",
        "usd_payday", "usd_both", "won_payday", "won_both", "payday", "both"]


def get(path: str, tries: int = 4, **q):
    for i in range(tries):
        try:
            rq = urllib.request.Request(f"{API}/{path}?{urllib.parse.urlencode(q)}", headers={"User-Agent": "tradelab-backtest/0.1"})
            with urllib.request.urlopen(rq, timeout=10 if tries > 1 else 4) as r:
                return json.load(r)
        except Exception as e:  # noqa: BLE001
            if i == tries - 1:
                print("no answer:", path, e, flush=True)
                return {}
            time.sleep(1.5 * (i + 1))


def when(s: str) -> float:
    return datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def stamp(t: float) -> str:
    return datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def markets() -> dict:
    out = {}
    for m in get("margin/markets").get("markets") or []:
        if m.get("asset_class") in FEE_BP and m.get("status") == "active":
            e = get("margin/funding_rates/estimate", ticker=m["ticker"])
            t = when(e["next_funding_time"]) if e.get("next_funding_time") else 0
            if t > time.time():
                out[m["ticker"]] = {"fee": FEE_BP[m["asset_class"]], "lev": float(m.get("leverage_estimate") or 1), "t": t}
            time.sleep(0.3)
    return out


def books(tickers) -> tuple[dict, float]:
    """Order books, and when the answer arrived."""
    r = get("margin/markets/orderbooks", tries=1, tickers=",".join(tickers)).get("orderbooks") or []
    out = {}
    for x in r:
        b = x.get("orderbook") or {}
        out[x["ticker"]] = {"bids": sorted(((float(p), float(n)) for p, n in b.get("bids") or [] if float(n) > 0), reverse=True),
                            "asks": sorted((float(p), float(n)) for p, n in b.get("asks") or [] if float(n) > 0)}
    return out, time.time()


def walk(levels, usd: float = 0.0, n: float = 0.0):
    """Average price for taking usd dollars (or n contracts) from a list of orders, best first, and how many contracts that is. None if too thin."""
    got = cost = 0.0
    for p, q in levels:
        x = min(q, (usd - cost) / p if usd else n - got)
        got, cost = got + x, cost + x * p
        if (usd and cost >= usd - 1e-6) or (n and got >= n - 1e-6):
            return cost / got, got
    return None


def sizes(pick: dict, M: dict) -> dict:
    return {k: min(M[k]["lev"] * SHARE, CAP) / len(pick) for k in pick}


def load(folder: Path) -> dict:
    f = folder / "payday_state.json"
    return json.loads(f.read_text()) if f.exists() else {
        "started": stamp(time.time()), "payday": START, "both": START, "trend": {c: 0.0 for c in TREND}, "trend_mark": {}, "trend_day": "", "trend_paid_to": time.time(), "trend_won": 0.0, "checked": 0}


def keep(folder: Path, s: dict, rows=(), log=None):
    folder.mkdir(parents=True, exist_ok=True)
    if rows:
        f = folder / "payday_trades.csv"
        new = not f.exists()
        with open(f, "a", newline="") as fh:
            w = csv.DictWriter(fh, COLS)
            if new:
                w.writeheader()
            w.writerows({c: (round(r[c], 6) if isinstance(r.get(c), float) else r.get(c, "")) for c in COLS} for r in rows)
    if log:
        f = folder / "payday_checks.csv"
        new = not f.exists()
        with open(f, "a", newline="") as fh:
            w = csv.writer(fh)
            if new:
                w.writerow(["paid_at", "markets", "signals", "traded", "payday", "both"])
            w.writerow(log)
    tmp = folder / "payday_state.tmp"
    tmp.write_text(json.dumps(s, indent=1))
    tmp.replace(folder / "payday_state.json")


def payday(t: float, M: dict, folder: Path, test: bool = False):
    """One payment time, for every market that pays at it."""
    due = [k for k, m in M.items() if abs(m["t"] - t) < 1]
    time.sleep(max(t - 75 - time.time(), 0))
    exp = {}
    for k in due:
        e = get("margin/funding_rates/estimate", tries=2, ticker=k)
        if e.get("funding_rate"):
            exp[k] = float(e["funding_rate"])
        time.sleep(0.15)
    s, pick = load(folder), {}
    if exp:
        B, _ = books(list(exp))
        for k, r in exp.items():
            b = B.get(k)
            if not b or not b["bids"] or not b["asks"]:
                continue
            usd = min(M[k]["lev"] * SHARE, CAP) * s["both"]
            x, y = walk(b["asks"], usd=usd), walk(b["bids"], usd=usd)
            if x and y and abs(r) * 1e4 > 2 * M[k]["fee"] + (x[0] / y[0] - 1) * 1e4:
                pick[k] = {"r": r, "side": -1 if r > 0 else 1, "spread": (x[0] / y[0] - 1) * 1e4}
    rows = []
    if pick:
        w = sizes(pick, M)
        time.sleep(max(t - 5 - time.time(), 0))
        B0, at0 = books(list(pick))
        if t - at0 > 0.3:
            for k, p in pick.items():
                lv = (B0.get(k) or {}).get("asks" if p["side"] > 0 else "bids") or []
                p["in"] = {a: walk(lv, usd=w[k] * s[a]) for a in ("payday", "both")}
            time.sleep(max(t + 0.7 - time.time(), 0))
            out = {}
            for _ in range(20):  # until the book answers
                left = [k for k, p in pick.items() if p["in"]["both"] and k not in out]
                if not left:
                    break
                B1, at1 = books(left)
                for k in left:
                    lv = (B1.get(k) or {}).get("bids" if pick[k]["side"] > 0 else "asks") or []
                    q = {a: walk(lv, n=pick[k]["in"][a][1]) for a in ("payday", "both")}
                    if all(q.values()):
                        out[k] = (q, at1)
                if len(out) < len([k for k, p in pick.items() if p["in"]["both"]]):
                    time.sleep(1)
            real = {}
            for _ in range(20):  # the payment as published
                for k in [k for k in out if k not in real]:
                    for x in get("margin/funding_rates/historical", ticker=k, start_ts=int(t) - 60, end_ts=int(t) + 60).get("funding_rates") or []:
                        real[k] = (float(x["funding_rate"]), float(x["mark_price"]))
                if len(real) == len(out) or test:
                    break
                time.sleep(20)
            for k, (q, at1) in out.items():
                p = pick[k]
                rate, mark = real.get(k, (p["r"] if test else 0.0, p["in"]["both"][0]))
                each = math.floor(abs(rate) * mark * 1e4) / 1e4 * (-1 if rate > 0 else 1) * p["side"]  # what one contract is paid; short is paid when the rate is above zero
                r = {"paid_at": stamp(t), "market": k, "expected_bp": p["r"] * 1e4, "paid_bp": rate * 1e4, "side": "buy" if p["side"] > 0 else "sell", "entered_sec_before": round(t - at0, 2),
                     "left_sec_after": round(at1 - t, 2), "in": p["in"]["both"][0], "out": q["both"][0], "mark": mark, "half_spread_bp": p["spread"] / 2}
                for a in ("payday", "both"):
                    (i, n), (o, _) = p["in"][a], q[a]
                    r[f"usd_{a}"] = i * n
                    r[f"won_{a}"] = n * (p["side"] * (o - i) + each) - n * (i + o) * M[k]["fee"] / 1e4
                r["kept_bp"] = r["won_both"] / r["usd_both"] * 1e4
                rows.append(r)
    s = load(folder)
    for r in rows:
        s["payday"], s["both"] = s["payday"] + r["won_payday"], s["both"] + r["won_both"]
    for r in rows:
        r |= {"payday": s["payday"], "both": s["both"]}
    keep(folder, s, rows, [stamp(t), len(due), len(pick), len(rows), round(s["payday"], 4), round(s["both"], 4)])
    print(stamp(t), "due", len(due), "expected", {k: round(v * 1e4, 2) for k, v in exp.items()}, "picked", list(pick), "kept", [round(r["kept_bp"], 2) for r in rows], flush=True)


def trend(folder: Path):
    """The Bitcoin and Ether trend inside the "both" account: value it, pay its funding, and move it to the new day's target."""
    from . import round10 as R10
    from .data import coinbase as CB
    import pandas as pd
    s, today = load(folder), stamp(time.time())[:10]
    if s["trend_day"] == today:
        return
    close = {c: CB.candles(f"{c}-USD", "2025-06-01", today)["close"].dropna() for c in TREND}
    close = {c: x[x.index < pd.Timestamp(today, tz="UTC")] for c, x in close.items()}
    if any(str(x.index[-1])[:10] != str(pd.Timestamp(today) - pd.Timedelta(days=1))[:10] for x in close.values()):
        print("yesterday's close is not out yet", flush=True)
        return
    B, now = books(list(TREND.values()))
    if len(B) < 2 or not all(b["bids"] and b["asks"] for b in B.values()):
        return
    gain = 0.0
    for c, k in TREND.items():
        n, mid = s["trend"][c], (B[k]["bids"][0][0] + B[k]["asks"][0][0]) / 2
        if n:
            gain += n * (mid - s["trend_mark"][c])
            for x in get("margin/funding_rates/historical", ticker=k, start_ts=int(s["trend_paid_to"]) + 1, end_ts=int(now)).get("funding_rates") or []:
                gain -= n * float(x["funding_rate"]) * float(x["mark_price"])
        s["trend_mark"][c] = mid
    s["both"], s["trend_won"], s["trend_paid_to"] = s["both"] + gain, s["trend_won"] + gain, now
    for c, k in TREND.items():
        mid, n = s["trend_mark"][c], s["trend"][c]
        move = float(R10.grid_average(close[c], True).iloc[-1]) * s["both"] / 2 / mid - n
        if abs(move) * mid < BAND * s["both"]:
            continue
        x = walk(B[k]["asks"] if move > 0 else B[k]["bids"], n=abs(move))
        if x:
            cost = abs(move) * (abs(x[0] - mid) + x[0] * CRYPTO_BP / 1e4)
            s["both"], s["trend_won"], s["trend"][c] = s["both"] - cost, s["trend_won"] - cost, n + move
    s["trend_day"] = today
    f = folder / "payday_daily.csv"
    new = not f.exists()
    keep(folder, s)
    with open(f, "a", newline="") as fh:
        w = csv.writer(fh)
        if new:
            w.writerow(["date", "payday", "both", "trend_won", *[f"{c}_usd" for c in TREND]])
        w.writerow([today, round(s["payday"], 4), round(s["both"], 4), round(s["trend_won"], 4), *[round(s["trend"][c] * s["trend_mark"][c], 2) for c in TREND]])
    print("trend", today, s["trend"], "both", round(s["both"], 2), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--state")
    p.add_argument("--hours", type=float, default=5.0)
    p.add_argument("--linger", action="store_true")
    p.add_argument("--test", type=float, default=0.0, help="pretend every market pays this many seconds from now")
    a = p.parse_args()
    if a.linger:
        nxt = min((m["t"] for m in markets().values()), default=0)
        if 0 < nxt - time.time() < 900:
            print("waiting for the payment at", stamp(nxt), flush=True)
            time.sleep(nxt - time.time() + 200)
        return
    folder, end = Path(a.state), time.time() + a.hours * 3600
    if a.test:
        M, t = markets(), time.time() + a.test
        payday(t, {k: m | {"t": t} for k, m in M.items()}, folder, test=True)
        return trend(folder)
    while time.time() < end:
        try:
            trend(folder)
            M = markets()
            nxt = min((m["t"] for m in M.values()), default=0)
            if nxt and nxt - time.time() < 1500:
                payday(nxt, M, folder)
                continue
        except Exception as e:  # noqa: BLE001
            print("skipped a look:", repr(e), flush=True)
        time.sleep(600)


if __name__ == "__main__":
    main()
