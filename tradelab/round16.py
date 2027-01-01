"""Round 16: crypto contracts on Kalshi, from the side that posts a price and waits (no fee) instead of the side that takes one.

    python -m tradelab.round16 --part hourly --series KXBTCD --hours 600 --seed 1 --start 2025-11-01
    python -m tradelab.round16 --part crash

  A. Hourly "Bitcoin above X at the top of the hour" contracts. For a random sample of hours, every strike that traded, minute by minute (best
     prices, highest and lowest trade) next to Coinbase's one-minute prices. A plain spot model (normal moves, volatility of the last one and
     four hours, and the contract's own rule of averaging the last 60 seconds) says what each contract is worth.
     The fixed rule: at the end of a minute, if an outcome offered at 5 to 20 cents is worth less than that to the model, join the offer.
     It counts as filled in the next minute only if a trade goes THROUGH the price, which is harsh: that means the price moved against us.
     Every fill is held to the top of the hour.
  B. The 15-minute up-or-down contracts were checked the same way, and with every trade of 159 markets: see results/round16/fifteen_minutes.csv.
  C. Buying after a sudden hourly crash (round 11), on 2017 to 2020 prices it had never seen.
Kalshi is open to US retail customers. Nothing here places orders.
"""
from __future__ import annotations

import argparse
import math
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import round10 as R
from . import round12 as Z
from .data import binance as B
from .data import http
from .data.http import get_json

OUT = R.ROOT / "results" / "round16"
API = "https://api.elections.kalshi.com/trade-api/v2"
SPOT = {"KXBTCD": "BTC-USD", "KXETHD": "ETH-USD", "KXSOLD": "SOL-USD", "KXXRPD": "XRP-USD"}
LIVE_FROM = pd.Timestamp.now(tz="UTC").floor("D") - pd.Timedelta(days=30)  # newer hours sit behind the live address
cdf = np.vectorize(lambda z: 0.5 * (1 + math.erf(z / 2**0.5)))


def num(d, k):
    v = (d or {}).get(k, (d or {}).get(k + "_dollars"))
    return float(v) if v not in (None, "") else np.nan


def one_hour(series: str, close: pd.Timestamp, min_volume: float = 300.0, cache: bool = True) -> pd.DataFrame:
    """Every strike of the contract that settles at `close`, one row a minute, with the model's value."""
    e = int(close.timestamp())
    ev = f"{series}-{close.tz_convert('America/New_York'):%y%b%d%H}".upper()
    old = close < LIVE_FROM
    M = (get_json(f"{API}{'/historical' if old else ''}/markets?event_ticker={ev}&limit=1000", cache=cache) or {}).get("markets", [])
    M = [m for m in M if float(m.get("volume_fp") or 0) >= min_volume and m.get("result") in ("yes", "no") and m.get("floor_strike") is not None
         and m.get("strike_type") in ("greater", "greater_or_equal")]
    if not M:
        return pd.DataFrame()
    a = close - pd.Timedelta(minutes=299)
    px = get_json(f"https://api.exchange.coinbase.com/products/{SPOT[series]}/candles?granularity=60&start={a:%Y-%m-%dT%H:%M:%SZ}&end={close:%Y-%m-%dT%H:%M:%SZ}", cache=cache)
    s = pd.Series({x[0]: x[4] for x in px or []}).sort_index()
    if len(s) < 200:
        return pd.DataFrame()
    x = np.log(s.reindex(range(e - 18000, e, 60)).ffill().bfill().to_numpy())  # x[240 + m] is the last price of minute m of the hour
    r2, rows = np.diff(x) ** 2, []
    for m in M:
        t = m["ticker"]
        u = f"{API}/historical/markets/{t}/candlesticks" if old else f"{API}/series/{series}/markets/{t}/candlesticks"
        C = (get_json(f"{u}?start_ts={e - 3600}&end_ts={e}&period_interval=1", cache=cache) or {}).get("candlesticks", [])
        by = {(c["end_period_ts"] - e + 3600) // 60 - 1: c for c in C}
        for i in range(59):
            c, nx = by.get(i), by.get(i + 1)
            if c is None:
                continue
            j = 240 + i
            vol = math.sqrt(0.5 * r2[j - 60:j].mean() + 0.5 * r2[:j].mean())
            fair = float(cdf((x[j] - math.log(m["floor_strike"])) / (vol * math.sqrt(max(59 - i - 0.67, 0.33))))) if vol > 0 else np.nan
            rows.append((t, close, m["floor_strike"], m["result"] == "yes", i, num(c["yes_bid"], "close"), num(c["yes_ask"], "close"),
                         num(nx["price"], "low") if nx else np.nan, num(nx["price"], "high") if nx else np.nan, float(nx.get("volume", nx.get("volume_fp", 0))) if nx else 0.0, fair))
    return pd.DataFrame(rows, columns="ticker close strike yes minute bid ask next_low next_high next_volume fair".split())


def offers(P: pd.DataFrame, lo: float = 0.05, hi: float = 0.20, edge: float = 0.0, how: str = "through") -> pd.DataFrame:
    """The fixed rule's fills: side, price taken in, model value, and whether the outcome happened."""
    k, parts = 1e-9 if how == "through" else -1e-9, []
    for side, price, fair, hit, win in (("yes", P.ask, P.fair, P.next_high > P.ask + k, P.yes), ("no", 1 - P.bid, 1 - P.fair, P.next_low < P.bid - k, ~P.yes.astype(bool))):
        m = (price >= lo) & (price < hi) & (price - fair >= edge) & hit
        parts.append(pd.DataFrame({"close": P.close[m], "ticker": P.ticker[m], "minute": P.minute[m], "side": side, "price": price[m], "fair": fair[m], "happened": win[m].astype(int), "volume": P.next_volume[m]}))
    return pd.concat(parts, ignore_index=True)


def patient_hour(series, close):
    """One hour's contracts, waiting out the exchange's request limit; an hour that still can't be read is left out and counted."""
    for wait in (60, 120, 240, 0):
        try:
            return one_hour(series, close)
        except RuntimeError as err:
            print("waiting" if wait else "left out", close, str(err)[-60:], flush=True)
            time.sleep(wait)
    return pd.DataFrame()


def part_hourly(series="KXBTCD", hours=600, seed=1, start="2025-11-01"):
    OUT.mkdir(parents=True, exist_ok=True)
    H = pd.date_range(pd.Timestamp(start, tz="UTC"), LIVE_FROM + pd.Timedelta(days=28), freq="h")
    pick = np.random.default_rng(seed).choice(len(H), min(hours, len(H)), replace=False)
    http.MIN_GAP["api.elections.kalshi.com"] = 0.4
    with ThreadPoolExecutor(4) as ex:
        P = pd.concat([d for d in ex.map(lambda i: patient_hour(series, H[i]), pick) if len(d)], ignore_index=True)
    F = pd.concat([offers(P, how=h).assign(fill=h) for h in ("through", "touch")])
    F.to_csv(OUT / f"hourly_{series}_{seed}.csv.gz", index=False)
    pd.Series(sorted(P.close.unique())).to_csv(OUT / f"hours_{series}_{seed}.csv", index=False)
    for h, g in F.groupby("fill"):
        for w, W in ((0.0025, 0.03), (0.01, 0.03)):
            e = account(g, w, W).reindex(P.close.unique()).fillna(0.0)
            print(series, h, w, W, len(e), "hours", round(1e4 * e.mean(), 2), "hundredths of a percent an hour, t", round(e.mean() / e.std() * len(e) ** 0.5, 2))


def account(F: pd.DataFrame, w: float = 0.0025, W: float = 0.03) -> pd.Series:
    """Profit per hour as a share of the account: each strike and side may risk w, the hour W, first come first served.

    Never average the profit per contract hour by hour instead: an outcome that is about to happen trades through our price again and again, so
    the losing hours hold many fills and the winning ones few, and the average of averages looks good even when there is no edge at all."""
    out = {}
    for c, g in F.sort_values(["close", "minute"]).groupby("close"):
        used, total, pnl = {}, 0.0, 0.0
        for t, side, price, lost in zip(g.ticker, g.side, g.price, g.happened):
            room = min(w - used.get((t, side), 0.0), W - total)
            if room > 1e-9:
                used[(t, side)] = used.get((t, side), 0.0) + room
                total += room
                pnl += room * (price - lost) / (1 - price)
        out[c] = pnl
    return pd.Series(out)


def part_crash():
    """Round 11's best-looking new rule on years it had never seen: Binance spot, August 2017 to September 2020, 25 most traded of 39 coins."""
    L = ("BTC ETH BNB XRP LTC BCC BCHABC BCH EOS ADA XLM TRX ETC NEO IOTA QTUM ICX ONT VET LINK ALGO ATOM BAT XTZ DASH ZEC XMR NANO OMG ZIL WAVES MATIC ENJ "
         "ZRX FET CELR HOT THETA DOGE").split()
    K = {c: k for c, k in ((c, B.klines(c + "USDT", "1h", "2017-08", "2020-09")) for c in L) if len(k)}
    H, v = pd.DataFrame({c: k["close"] for c, k in K.items()}), pd.DataFrame({c: k["quote_volume"] for c, k in K.items()})
    H = H.reindex(pd.date_range(H.index[0], H.index[-1], freq="h"))
    ok = v.reindex(H.index).rolling(720, min_periods=360).sum().shift(1).rank(axis=1, ascending=False) <= 25
    ret = H.pct_change(fill_method=None)
    hit = (ret / ret.rolling(720, min_periods=360).std().shift(1) < -4) & (ret < -0.03) & ok
    rows = []
    for hold in (6, 24, 72):
        w = hit.rolling(hold, min_periods=1).max().fillna(0.0) * 0.10
        w = w.div(w.sum(axis=1).clip(lower=1.0), axis=0)
        for bps in (12.0, 30.0):
            r = (w.shift(1) * ret).sum(axis=1) - w.diff().abs().sum(axis=1).fillna(0.0) * bps / 1e4
            d = (1 + r).groupby(r.index.floor("D")).prod() - 1
            y = lambda a: float((1 + d[a]).prod() ** (365 / len(d[a])) - 1)  # noqa: E731
            rows.append({"rule": f"buy after a crash, hold {hold} hours, {bps / 100:.2f}% a side", "y2018": y("2018"), "y2019": y("2019"), "y2020_to_sep": y("2020"),
                         "hac_t": Z.hac(d.to_numpy(), np.ones((len(d), 1)))[1]})
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT / "crash_old_years.csv", index=False)
    print(pd.DataFrame(rows).round(3).to_string())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", required=True, choices=["hourly", "crash", "btchours1", "btchours2", "btchours3", "ethhours1"])
    ap.add_argument("--series", default="KXBTCD")
    ap.add_argument("--hours", type=int, default=600)
    ap.add_argument("--seed", type=int, default=1)
    ap.add_argument("--start", default="2025-11-01")
    a = ap.parse_args()
    if a.part == "crash":
        part_crash()
    elif a.part == "hourly":
        part_hourly(a.series, a.hours, a.seed, a.start)
    else:  # the large samples that run on GitHub
        part_hourly("KXBTCD" if a.part.startswith("btc") else "KXETHD", 500, 20 + int(a.part[-1]), "2025-01-15")
