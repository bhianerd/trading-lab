"""Round 17: other Kalshi markets, from the side that posts a price and waits (no fee on these series). Collects hourly prices; the tests read them.

    python -m tradelab.round17 --part weather        (also: sports, news, stocks)

For a random sample of settled events since 2024: every market's hourly candles over its last three days, with the best prices at the end of each
hour and the lowest and highest trade of the next. Saved to results/round17/panel_<part>.csv.gz. Nothing here places orders.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import round10 as R
from .data.http import get_json
from .round16 import API, num

OUT = R.ROOT / "results" / "round17"
WX = "NY CHI MIA AUS DEN LAX PHIL".split()
SERIES = {"weather": [f"KXHIGH{c}" for c in WX] + [f"KXLOWT{c}" for c in ("NYC", "CHI", "MIA", "AUS", "DEN", "LAX", "PHIL")] + ["KXRAINNYC"],
          "sports": "KXATPCHALLENGERMATCH KXITFWMATCH KXITFMATCH KXWTACHALLENGERMATCH KXMLBTOTAL KXMLBSPREAD KXUFCFIGHT KXNCAAWBGAME KXT20MATCH KXCS2GAME KXIPLGAME KXWCSCORE".split(),
          "stocks": "KXINXU KXINX KXNASDAQ100U KXNASDAQ100 KXEURUSD KXUSDJPY KXWTI KXGOLDD KXTNOTED".split()}


def listing(series: str, pages: int = 60) -> list:
    out = []
    for base in (f"{API}/markets?status=settled&", f"{API}/historical/markets?"):
        cur = ""
        for _ in range(pages):
            r = get_json(f"{base}series_ticker={series}&limit=1000" + (f"&cursor={cur}" if cur else ""), cache=False) or {}
            out += [{k: m.get(k) for k in ("ticker", "event_ticker", "open_time", "close_time", "volume_fp", "result", "strike_type", "floor_strike", "cap_strike")} | {"series": series, "old": "historical" in base}
                    for m in r.get("markets", []) if m.get("result") in ("yes", "no") and float(m.get("volume_fp") or 0) >= 200]
            cur = r.get("cursor")
            if not cur or not r.get("markets"):
                break
    print(series, len(out), "markets that traded", flush=True)
    return out


def rows_for(m: dict, hours: int = 72) -> list:
    e, o = int(pd.Timestamp(m["close_time"]).timestamp()), int(pd.Timestamp(m["open_time"]).timestamp())
    a = max(o, e - hours * 3600)
    u = f"{API}/historical/markets/{m['ticker']}/candlesticks" if m["old"] else f"{API}/series/{m['series']}/markets/{m['ticker']}/candlesticks"
    try:
        C = (get_json(f"{u}?start_ts={a}&end_ts={e + 3600}&period_interval=60", cache=False) or {}).get("candlesticks", [])
    except Exception as x:  # noqa: BLE001  one lost market doesn't stop the sample
        print(m["ticker"], repr(x)[:80], flush=True)
        return []
    out = []
    for c, n in zip(C, C[1:] + [None]):
        late = n is not None and n["end_period_ts"] - c["end_period_ts"] == 3600
        out.append((m["series"], m["event_ticker"], m["ticker"], m["close_time"], int(m["result"] == "yes"), float(m["volume_fp"]), c["end_period_ts"], round((e - c["end_period_ts"]) / 3600, 2),
                    num(c["yes_bid"], "close"), num(c["yes_ask"], "close"), num(n["price"], "low") if late else np.nan, num(n["price"], "high") if late else np.nan,
                    float(n.get("volume", n.get("volume_fp", 0))) if late else 0.0))
    return out


def collect(part: str, markets: int = 9000, seed: int = 17):
    OUT.mkdir(parents=True, exist_ok=True)
    rng, M = np.random.default_rng(seed), []
    each = markets // len(SERIES[part])
    for s in SERIES[part]:
        L = listing(s)
        ev = sorted({m["event_ticker"] for m in L})
        by = {}
        for m in L:
            by.setdefault(m["event_ticker"], []).append(m)
        n = 0
        for i in rng.permutation(len(ev)):
            if n >= each:
                break
            g = by[ev[i]]
            g = [g[rng.integers(len(g))]] if part == "sports" else g  # the two sides of a match are one bet
            M += g
            n += len(g)
    print(len(M), "markets to read", flush=True)
    with ThreadPoolExecutor(6) as ex:
        rows = [r for x in ex.map(rows_for, M) for r in x]
    d = pd.DataFrame(rows, columns="series event ticker close yes volume ts hours_left bid ask next_low next_high next_volume".split())
    d.to_csv(OUT / f"panel_{part}.csv.gz", index=False)
    print(len(d), "rows")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", required=True, choices=sorted(SERIES))
    collect(ap.parse_args().part)
