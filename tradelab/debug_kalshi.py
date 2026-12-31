"""Print what Kalshi's public endpoints return for each series, to debug empty results."""
from __future__ import annotations

import json
import urllib.parse
from pathlib import Path

from .data.http import get_json

BASE = "https://api.elections.kalshi.com/trade-api/v2"
SERIES = ["KXBTCD", "KXETHD", "KXHIGHNY", "KXINXU", "KXNASDAQ100U"]


def _probe(url):
    try:
        js = get_json(url, cache=False, missing_ok=True)
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)[:300]}
    if js is None:
        return {"status": 404}
    out = {"keys": list(js.keys())[:10]}
    for k, v in js.items():
        if isinstance(v, list):
            out[f"{k}_len"] = len(v)
            if v:
                out[f"{k}_first"] = v[0]
        elif k == "cursor":
            out["cursor"] = bool(v)
    return out


def main(out_path: Path):
    rep = {}
    for s in SERIES:
        r = {}
        for path, extra in (("/markets", {"status": "settled"}), ("/historical/markets", {}), ("/events", {"status": "settled"})):
            q = {"series_ticker": s, "limit": 3, **extra}
            r[path] = _probe(f"{BASE}{path}?{urllib.parse.urlencode(q)}")
        first = (r["/markets"].get("markets_first") or r["/historical/markets"].get("markets_first") or {})
        t = first.get("ticker")
        if t:
            ct = first.get("close_time")
            import pandas as pd
            end = int(pd.Timestamp(ct).timestamp())
            q = urllib.parse.urlencode({"start_ts": end - 6 * 3600, "end_ts": end, "period_interval": 60})
            r["candles_series"] = _probe(f"{BASE}/series/{s}/markets/{t}/candlesticks?{q}")
            r["candles_hist"] = _probe(f"{BASE}/historical/markets/{t}/candlesticks?{q}")
        rep[s] = r
    for extra in ("/historical/cutoff", "/series/KXBTCD"):
        rep[extra] = _probe(f"{BASE}{extra}")
    out_path.write_text(json.dumps(rep, indent=1, default=str)[:200000])
