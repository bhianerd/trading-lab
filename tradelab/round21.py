"""Round 21: what can a $1,500 account run? (research only; reads public data, never signs in, never places an order)

    python -m tradelab.round21 --part small|touch|payday|gap

small:  the Bitcoin and Ether trend rules of round 10 on $1,500, in Coinbase's whole contracts (0.01 Bitcoin, 0.1 Ether) with fees per contract and
        funding, and in Kalshi's own futures, which come in pieces of about $5. Each year starts again at $1,500 with contracts at today's dollar size.
touch:  Kalshi's "will Bitcoin reach X this month / this year" contracts against Deribit option prices at the same moment: are they dear enough to sell
        in place of options? Quotes come from tradelab/inputs/touch_quotes.csv.gz (daily best bid and ask of every settled Bitcoin and Ether contract).
payday: Kalshi's futures settle a payment between buyers and sellers once a day (gold 10:00, stock indexes 16:00 New York time). Only who holds at that
        second counts. Hold the side that gets paid for a few seconds, if the payment is larger than the fees and the spread known a minute before.
gap:    long a coin where buyers pay less, short it where they pay more, between Kalshi and Coinbase.
"""
from __future__ import annotations

import argparse

import math
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import round10 as R
from . import round12 as R12
from .data import binance as B
from .data import coinbase as CB
from .data.http import get_json

OUT = R.ROOT / "results" / "round21"
INPUTS = R.ROOT / "tradelab" / "inputs"
API = "https://api.elections.kalshi.com/trade-api/v2"
START = 1500.0
SIZE, TODAY = {"BTC": 0.01, "ETH": 0.1}, {"BTC": 47230.0, "ETH": 1542.0}  # contract sizes; prices on Jan 1, 2027
FEE_BP = {"Metals": 0.72, "Indices": 0.72, "FX": 1.68, "Energy": 2.4, "Crypto": 12.0, "Equities": 12.0}  # Kalshi, smallest customers, a side


def save(name, rows, series=None):
    keep, R.OUT = R.OUT, OUT
    try:
        return R.save(name, rows, series)
    finally:
        R.OUT = keep


# ------------------------------------------------------------------ the trend on $1,500

def small_account(px, pos, fund, cash, a, b, cap=START, whole=True, fee=0.27, half_bp=2.0, cost_bp=13.0, band=0.0, interest=0.0, today=True):
    """One account in dollars. whole: Coinbase's contracts, fee dollars a contract a side plus half the spread. Otherwise any size at cost_bp a side."""
    days = px["ETH"].index[(px["ETH"].index >= a) & (px["ETH"].index <= b)]
    k = {c: TODAY[c] / px[c].loc[days[0]] if today else 1.0 for c in SIZE}
    q, eq, paid, curve, prev = dict.fromkeys(SIZE, 0.0), cap, 0.0, [], None
    for t in days:
        if prev is not None:
            g = eq * float(cash.get(t, 0.0)) * interest
            for c in q:
                p0, p1 = px[c].loc[prev] * k[c], px[c].loc[t] * k[c]
                g += q[c] * (p1 - p0) - q[c] * p0 * float(fund[c].get(t, 0.0))
            eq += g
        for c in q:
            p = px[c].loc[t] * k[c]
            want = pos[c].loc[t] * eq / 2 / p
            if whole:
                n, cur = want / SIZE[c], q[c] / SIZE[c]
                new = (cur if abs(n - cur) <= 0.5 + band else round(n)) * SIZE[c]
                x = abs(new - q[c])
                cost = x / SIZE[c] * fee + x * p * half_bp / 1e4
            else:
                new = want if abs(want - q[c]) * p >= band * eq else q[c]
                cost = abs(new - q[c]) * p * cost_bp / 1e4
            eq, paid, q[c] = eq - cost, paid + cost, new
        curve.append(eq)
        prev = t
    return pd.Series(curve, days), paid


def part_small():
    now = pd.Timestamp.now(tz="UTC").normalize()
    cash = R.tbills(R.yahoo("^IRX")["close"], R.drange("2014-01-01"))
    px = {c: CB.candles(f"{c}-USD", a, f"{now:%Y-%m-%d}")["close"].dropna() for c, a in (("BTC", "2015-07-20"), ("ETH", "2016-05-20"))}
    px = {c: x[x.index < now] for c, x in px.items()}
    fund = {}
    for c in px:
        f = B.funding(f"{c}USDT", "2020-01", B.today_month())
        fund[c] = f.groupby(f.index.floor("D")).sum()
    pos = {c: R.grid_average(x, True) for c, x in px.items()}
    free = {c: f * 0.0 for c, f in fund.items()}
    runs = {
        "any size, 0.08% a side, three quarters in T-bills": dict(whole=False, cost_bp=8.0, interest=0.75),
        "any size, 0.08% a side": dict(whole=False, cost_bp=8.0),
        "Coinbase whole contracts, $0.27 each a side": dict(),
        "Coinbase whole contracts, $0.15 each a side": dict(fee=0.15),
        "Coinbase whole contracts, trading less often": dict(band=0.25),
        "Coinbase whole contracts, $750": dict(cap=750.0),
        "Coinbase whole contracts, $3,000": dict(cap=3000.0),
        "Coinbase whole contracts, $12,000": dict(cap=12000.0),
        "Kalshi small contracts, 0.13% a side": dict(whole=False),
        "Kalshi small contracts, trades under 5% of the account skipped": dict(whole=False, band=0.05),
        "Kalshi small contracts, trades under 10% of the account skipped": dict(whole=False, band=0.10),
        "Kalshi small contracts, 5% rule, no funding at all": dict(whole=False, band=0.05, fund=free),
        "Kalshi small contracts, 5% rule, three quarters earning the T-bill rate": dict(whole=False, band=0.05, interest=0.75),
    }
    rows = []
    for nm, kw in runs.items():
        kw = dict(kw)
        f, cap, y, drop, usd, fees = kw.pop("fund", fund), kw.get("cap", START), {}, 0.0, 0.0, []
        for yr in range(2018, 2027):
            e, paid = small_account(px, pos, f, cash, f"{yr}-01-01" if yr == 2018 else f"{yr - 1}-12-31", f"{yr}-12-31", **kw)
            top = np.maximum(e.cummax(), cap)
            y[yr], drop, usd = e.iloc[-1] / cap - 1, min(drop, float((e / top - 1).min())), min(usd, float((e - top).min()))
            fees.append(paid / cap)
        g = lambda a, b: float(np.prod([1 + y[i] for i in range(a, b + 1)]) ** (1 / (b - a + 1)) - 1)  # noqa: E731
        rows.append({"rule": nm, "start": cap, "2018_21": g(2018, 2021), "2022_24": g(2022, 2024), "2025": y[2025], "2026": y[2026], "2022_26": g(2022, 2026),
                     "worst_drop": drop, "worst_drop_usd": usd, "fees_a_year": float(np.mean(fees)), **{f"y{k}": v for k, v in y.items()}})
    save("small", rows)


# ------------------------------------------------------------------ Kalshi's price-touch contracts against options

def _phi(x):
    return math.exp(-x * x / 2) / math.sqrt(2 * math.pi)


def _n(x):
    return 0.5 * math.erfc(-x / math.sqrt(2))


def touch_price(S, K, T, v, slope):
    """Chance that the price reaches K within T years, from the option market's volatility at K and its slope (per unit of log strike)."""
    s, b, up = v * math.sqrt(T), abs(math.log(K / S)), K > S
    nu = (-v * v / 2) * (1 if up else -1)  # drift of the log price, towards the strike
    hit = _n((-b + nu * T) / s) + math.exp(2 * nu * b / v ** 2) * _n((-b - nu * T) / s)
    d1 = (math.log(S / K) + v * v * T / 2) / s
    flat = _n(d1 - s) if up else _n(s - d1)
    tilt = S * _phi(d1) * math.sqrt(T) * slope / K  # the smile changes what a bet on finishing past K is worth
    ratio = (flat + (-tilt if up else tilt)) / flat if flat > 1e-9 else 1.0
    return min(max(hit * min(max(ratio, 0.5), 2.0), 0.0), 1.0)


def smile(df, S, K, exp, now):
    """Volatility at K and its slope from trades in one expiry."""
    x = df[(df.exp == exp) & (df.iv > 5) & (df.iv < 300)]
    x = x[np.where(x.K >= S, x.call, ~x.call)]
    if len(x) < 4:
        return None
    g = x.groupby("K").iv.median() / 100
    m = np.log(g.index.to_numpy() / K)
    near = np.argsort(np.abs(m))[:4]
    if len(near) < 3 or np.abs(m[near[:2]]).max() > 0.12 or not (m.min() <= 0.02 and m.max() >= -0.02):
        return None
    slope, v = np.polyfit(m[near], g.to_numpy()[near], 1)
    return (float(v), float(slope)) if 0.05 < v < 3 else None


def part_touch():
    d = pd.read_csv(INPUTS / "touch_quotes.csv.gz")
    d["cur"] = np.where(d.s.str.contains("BTC"), "BTC", "ETH")
    d["at"] = pd.to_datetime(d.ts, unit="s", utc=True)
    d["end"] = pd.to_datetime(d.close, utc=True, format="ISO8601").groupby(d.ev).transform("max")
    d = d[(d.ask > d.bid) & (d.bid > 0) & (d.ask < 1) & (d["end"] - d["at"] > pd.Timedelta(days=2)) & (pd.to_datetime(d.close, utc=True, format="ISO8601") > d["at"])]
    d = d.reset_index(drop=True)
    jobs = sorted(set(zip(d.cur, d["at"])))
    print(len(d), "quotes at", len(jobs), "moments", flush=True)

    def book(j):
        try:
            return j, R12.option_trades(j[0], j[1] - pd.Timedelta(hours=6), j[1])
        except Exception as e:  # noqa: BLE001
            print(j, e, flush=True)
            return j, pd.DataFrame()
    out = []
    with ThreadPoolExecutor(6) as ex:
        for j, df in ex.map(book, jobs):
            if not len(df):
                continue
            S = float(df.S.iloc[-1])
            for r in d[(d.cur == j[0]) & (d["at"] == j[1])].itertuples():
                up = "MAX" in r.s
                if (r.K > S) != up:
                    continue
                T, got = (r.end - r.at).total_seconds() / 86400 / 365, []
                for e in sorted(df.exp.unique(), key=lambda e: abs((pd.Timestamp(e) - r.end).total_seconds()))[:3]:
                    te = (pd.Timestamp(e) - r.at).total_seconds() / 86400 / 365
                    q = smile(df, S, r.K, e, r.at) if 0.4 < te / T < 2.5 else None
                    if q:
                        got.append((te, *q))
                if got:
                    w = np.array([1 / (abs(math.log(g[0] / T)) + 0.05) for g in got])
                    v, sl = (float(w @ [g[i] for g in got] / w.sum()) for i in (1, 2))
                    out.append({"ev": r.ev, "t": r.t, "cur": r.cur, "up": up, "K": r.K, "yes": r.yes, "at": r.at, "end": r.end, "S": S, "years": T, "iv": v, "bid": r.bid, "ask": r.ask,
                                "vol": r.vol, "options_say": touch_price(S, r.K, T, v, sl)})
    x = pd.DataFrame(out)
    OUT.mkdir(parents=True, exist_ok=True)
    x.round(5).to_csv(OUT / "touch_pairs.csv.gz", index=False)
    x["mid"], x["spread"], x["gap"] = (x.bid + x.ask) / 2, x.ask - x.bid, (x.bid + x.ask) / 2 - x.options_say
    x["kind"] = np.where(x.ev.str.contains("MON|MAXM"), "month", "year")
    x["band"] = pd.cut(x.options_say, [0, .05, .1, .2, .4, .7, 1])
    rows = [{"group": f"{k[0]}, {'up' if k[1] else 'down'}, options say {k[2]}", "quotes": len(g), "contracts": g.t.nunique(), "kalshi_middle": g.mid.mean(), "options_say": g.options_say.mean(),
             "happened": g.groupby("t").yes.first().mean(), "kalshi_dearer_by": g.gap.mean(), "spread": g.spread.median(), "contracts_a_day": g.vol.median()}
            for k, g in x.groupby(["kind", "up", "band"], observed=True) if len(g) >= 20]
    save("touch", rows)
    touch_bets(x)


def touch_delta(S, K, T, v):
    """How much a $1 contract's worth moves for each dollar the price moves."""
    def worth(z):
        return 1.0 if (z >= K) == (K > S) or z == K else touch_price(z, K, max(T, 1 / 365), v, 0.0)
    return (worth(S * 1.01) - worth(S * 0.99)) / (S * 0.02)


def hedge(r, spot, vol, cost=13e-4):
    """Gain from holding the contract's ups and downs in small futures, reset once a day, until it ends. 0.13% of what is traded."""
    s = spot[r.cur]
    s = s[(s.index >= r.at) & (s.index < r.end)]
    v, up, got, d, last = vol[r.cur].reindex(s.index).ffill(), r.K > r.S, 0.0, 0.0, r.S
    for i, (t, p) in enumerate(s.items()):
        got += d * (p - last)
        last = p
        if (p >= r.K) == up or p == r.K:
            return got - abs(d) * p * cost
        new = touch_delta(p, r.K, (r.end - t).total_seconds() / 86400 / 365, r.iv if i == 0 else float(v.loc[t]))
        got, d = got - abs(new - d) * p * cost, new
    return got + (d * (r.K - last) if r.yes else 0.0) - abs(d) * last * cost


def touch_bets(x):
    fee = lambda p: 0.07 * p * (1 - p)  # noqa: E731
    spot, vol, rows = {c: g.groupby("at").S.median() for c, g in x.groupby("cur")}, {c: g.groupby("at").iv.median() for c, g in x.groupby("cur")}, []
    for nm, side, edge in (("sell where Kalshi's bid is above what options say, after the fee", "sell", 0.0), ("sell where it is 3 cents or more above", "sell", 0.03),
                           ("sell where it is 5 cents or more above", "sell", 0.05), ("buy where Kalshi's ask is below what options say, after the fee", "buy", 0.0),
                           ("buy where it is 3 cents or more below", "buy", 0.03), ("sell every contract that options price at 5 to 40%, whatever Kalshi's price", "all", 0.0)):
        y = x.sort_values("at")
        y = y[y.bid - y.bid.map(fee) > y.options_say + edge] if side == "sell" else y[y.ask + y.ask.map(fee) < y.options_say - edge] if side == "buy" else y[y.options_say.between(.05, .4)]
        y = y.groupby("t", as_index=False).first()  # the first time it happens, then hold to the end
        sell = side != "buy"
        y["risk"] = np.where(sell, 1 - y.bid, y.ask)
        plain = np.where(sell, y.bid - y.bid.map(fee) - y.yes, y.yes - y.ask - y.ask.map(fee))
        row = {"rule": nm, "bets": len(y)}
        for k, pnl in (("", plain), ("hedged_", plain + (1 if sell else -1) * np.array([hedge(r, spot, vol) for r in y.itertuples()]))):
            m = y.assign(pnl=pnl).groupby("end")[["pnl", "risk"]].sum()
            r = m.pnl / m.risk
            row |= {"end_dates": len(m), f"{k}won": float((pnl > 0).mean()), f"{k}result": float(pnl.sum() / y.risk.sum()), f"{k}worst_end_date": float(r.min()), f"{k}t": float(r.mean() / r.std() * math.sqrt(len(r)))}
        rows.append(row)
    save("touch_bets", rows)


# ------------------------------------------------------------------ being there when Kalshi's futures pay

def kget(path, **q):
    for i in range(6):
        try:
            return get_json(f"{API}/{path}?{urllib.parse.urlencode(q)}", cache=False) or {}
        except Exception as e:  # noqa: BLE001
            if i == 5:
                raise
            print("waiting", e, flush=True)
            time.sleep(5 * (i + 1))


def quote(c, at):
    """Best bid and ask at the end of the last minute that closed at or before `at`."""
    ok = [x for x in c if x["end_period_ts"] <= at and (x.get("bid") or {}).get("close") and (x.get("ask") or {}).get("close")]
    return (float(ok[-1]["bid"]["close"]), float(ok[-1]["ask"]["close"])) if ok else (np.nan, np.nan)


def payday_event(j):
    """One payment: quotes a minute before and after, and the prices at which others really sold and bought within seconds of it."""
    tk, kind, t, rate = j
    at, fee, side = int(t.timestamp()), FEE_BP[kind], -1 if rate > 0 else 1  # a positive rate: buyers pay, so be short
    c = kget(f"margin/markets/{tk}/candlesticks", start_ts=at - 1200, end_ts=at + 300, period_interval=1).get("candlesticks") or []
    b0, a0 = quote(c, at - 60)
    after = [x for x in c if x["end_period_ts"] >= at + 60 and (x.get("bid") or {}).get("close") and (x.get("ask") or {}).get("close")]
    b1, a1 = (float(after[0]["bid"]["close"]), float(after[0]["ask"]["close"])) if after else (np.nan, np.nan)
    rb, spread = abs(rate) * 1e4, (a0 / b0 - 1) * 1e4 if b0 else np.nan
    row = {"market": tk, "kind": kind, "at": t, "rate_bp": rate * 1e4, "spread_bp": spread, "fee_bp": fee, "signal": bool(rb > 2 * fee + spread), "price": (a0 + b0) / 2}
    if not row["signal"]:
        return row
    paid = math.floor(abs(rate) * row["price"] * 1e4) / 1e4 / row["price"] * 1e4  # Kalshi cuts the payment per contract to a hundredth of a cent
    row["quotes_bp"] = ((1 - a1 / b0) if side < 0 else (b1 / a0 - 1)) * 1e4 + paid - 2 * fee
    tr, cur = [], None
    for _ in range(15):
        q = kget("margin/trades", ticker=tk, limit=1000, min_ts=at - 60, max_ts=at + 61, **({"cursor": cur} if cur else {}))
        tr += [((pd.Timestamp(x["created_time"]) - t).total_seconds(), float(x["price"]), float(x["count"]), x["taker_side"]) for x in q.get("trades") or [] if not x.get("is_block_trade")]
        cur = q.get("cursor")
        if not cur or not q.get("trades"):
            break
    tr.sort()
    enter, leave = ("bid", "ask") if side > 0 else ("ask", "bid")  # a taker on the bid side buys at the ask
    for w in (15, 30, 60):
        e = [x for x in tr if -w <= x[0] < -1 and x[3] == enter]
        z = [x for x in tr if 0.5 <= x[0] < w and x[3] == leave]
        row[f"trades{w}_bp"] = side * (z[0][1] / e[-1][1] - 1) * 1e4 + paid - 2 * fee if e and z else np.nan
    row["usd_before"] = sum(x[1] * x[2] for x in tr if x[0] < 0)
    row["usd_after"] = sum(x[1] * x[2] for x in tr if x[0] >= 0)
    row["net_bp"] = next((row[k] for k in ("trades15_bp", "trades30_bp", "trades60_bp", "quotes_bp") if np.isfinite(row[k])), np.nan)
    return row


def payday_account(y, lev, share=0.5, cap=5.0, worse=0.0):
    """Every signal taken with share of the largest position the exchange allows, at most cap times the account, split when several pay at once."""
    eq, out = 1.0, []
    for t, z in y.sort_values("at").groupby("at"):
        w = (z.market.map(lev) * share).clip(upper=cap) / len(z)
        r = float((w * (z.net_bp - worse)).sum()) / 1e4
        eq *= 1 + r
        out.append((t, r, eq))
    return pd.DataFrame(out, columns=["at", "r", "money"])


def part_payday():
    mk = {m["ticker"]: m for m in kget("margin/markets")["markets"]}
    f = pd.DataFrame(kget("margin/funding_rates/historical")["funding_rates"])
    f["at"] = pd.to_datetime(f.funding_time, utc=True, format="ISO8601")
    f["kind"] = f.market_ticker.map(lambda t: mk.get(t, {}).get("asset_class"))
    f = f[f["at"] < "2027-01-02"]
    save("payday_rates", [{"market": t, "kind": g.kind.iloc[0], "from": str(g["at"].min())[:10], "payments": len(g), "share_not_zero": float((g.funding_rate != 0).mean()),
                           "sum": float(g.funding_rate.sum()), "average_size_bp": float(g.funding_rate.abs().mean() * 1e4)} for t, g in f.groupby("market_ticker")])
    want = f[f.kind.isin(FEE_BP) & (f.funding_rate.abs() * 1e4 > 2 * f.kind.map(FEE_BP))]  # smaller payments can't cover the fees
    print(len(f), "payments,", len(want), "larger than the fees", flush=True)
    jobs = [(r.market_ticker, r.kind, r.at, float(r.funding_rate)) for r in want.itertuples()]
    with ThreadPoolExecutor(4) as ex:
        x = pd.DataFrame(ex.map(payday_event, jobs)).sort_values("at")
    OUT.mkdir(parents=True, exist_ok=True)
    x.round({c: 4 for c in x if c.endswith("_bp")}).to_csv(OUT / "payday_events.csv", index=False)
    payday_tables(x, {t: float(m.get("leverage_estimate") or 1) for t, m in mk.items()})


def student_tail(t, n):
    """Chance of a t-value this high or higher by luck, with n degrees of freedom."""
    x = np.linspace(t, t + 80, 400001)
    c = math.exp(math.lgamma((n + 1) / 2) - math.lgamma(n / 2)) / math.sqrt(n * math.pi)
    y = c * (1 + x * x / n) ** (-(n + 1) / 2)
    return float(((y[1:] + y[:-1]) / 2 * np.diff(x)).sum())


def payday_tables(x, lev):
    y = x[x.signal & x.net_bp.notna()]
    g = {"gold": y[y.market == "KXGOLDPERP"], "silver": y[y.market == "KXSILVERPERP"], "other metals": y[(y.kind == "Metals") & ~y.market.isin(["KXGOLDPERP", "KXSILVERPERP"])],
         "stock indexes": y[y.kind == "Indices"], "energy": y[y.kind == "Energy"], "metals and indexes together": y[y.kind.isin(["Metals", "Indices"])], "everything": y}
    days = (pd.Timestamp("2027-01-02", tz="UTC") - pd.Timestamp("2026-09-11", tz="UTC")).days
    rows, series = [], {}
    for nm, z in g.items():
        if len(z) < 5:
            continue
        per = z.groupby("at").net_bp.mean()  # several markets pay at the same second: count them once
        t = float(per.mean() / per.std() * math.sqrt(len(per)))
        r = {"markets": nm, "trades": len(z), "payment_bp": float(z.rate_bp.abs().mean()), "spread_bp": float(z.spread_bp.median()), "kept_bp": float(z.net_bp.mean()), "won": float((z.net_bp > 0).mean()),
             "worst_bp": float(z.net_bp.min()), "times": len(per), "t": t, "chance_if_luck": student_tail(t, len(per) - 1), "from_real_trades": float(z.trades60_bp.notna().mean())}
        for w in (0, 1, 2, 3):
            a = payday_account(z, lev, worse=w)
            r[f"year_if_{w}bp_worse"] = float(a.money.iloc[-1] ** (365 / days) - 1)
            if w == 0:
                r["worst_drop"] = float((a.money / a.money.cummax() - 1).min())
                r |= {f"m{k}": float(v) for k, v in a.groupby(a["at"].dt.strftime("%Y_%m")).r.sum().items()}
                series[nm] = a.set_index("at").r.groupby(lambda s: s.floor("D")).sum()
        rows.append(r)
    save("payday", rows, series)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--part", required=True)
    globals()[f"part_{p.parse_args().part}"]()


if __name__ == "__main__":
    main()
