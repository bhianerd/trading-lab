"""Free market-wide signals for round 2 (all public, read-only, no API keys).

  binance_metrics  futures open interest, top-trader long/short ratio, taker buy/sell ratio (Binance archive)
  fear_greed       Crypto Fear & Greed index (alternative.me)
  fred             US macro and stock-market series (FRED's public CSV, with Stooq and US Treasury files as backups)
  coinmetrics      on-chain metrics from the Coin Metrics community API (MVRV, active addresses)
  stablecoins      total stablecoin supply (DefiLlama)
  aave_usdc_apy    USDC lending yield on Aave v3 Ethereum (DefiLlama yields), a "safe yield" baseline
  quarterly_futures daily closes of Binance USD-M quarterly futures (for cash-and-carry basis trades)

Every series comes back as a daily pandas Series on a UTC midnight index. Sources that publish with a delay
(FRED, Coin Metrics) are used one extra day late by the strategies, never the same day.
"""
from __future__ import annotations

import io
import re
import urllib.parse
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

import pandas as pd

from . import binance as B
from .http import get_bytes, get_json
from .universe import LIST_URL


def _daily(s: pd.Series) -> pd.Series:
    s = s.sort_index()
    s.index = pd.to_datetime(s.index, utc=True).normalize()
    return s[~s.index.duplicated(keep="last")].astype(float)


def binance_metrics(symbol: str, start: str, end: str) -> pd.DataFrame:
    days = pd.date_range(start, end, freq="D")
    urls = [f"{B.BASE}/futures/um/daily/metrics/{symbol}/{symbol}-metrics-{d:%Y-%m-%d}.zip" for d in days]
    with ThreadPoolExecutor(8) as ex:
        blobs = list(ex.map(lambda u: get_bytes(u, missing_ok=True), urls))
    frames = []
    for blob in blobs:
        if not blob:
            continue
        try:
            frames.append(B._read_zip_csv(blob))
        except Exception:  # noqa: BLE001  (a damaged daily file is skipped, not guessed)
            continue
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    df["create_time"] = pd.to_datetime(df["create_time"], utc=True, errors="coerce")
    df = df.dropna(subset=["create_time"]).set_index("create_time").sort_index()
    num = df.drop(columns=[c for c in ("symbol",) if c in df.columns]).apply(pd.to_numeric, errors="coerce")
    out = pd.DataFrame({
        "open_interest_usd": num["sum_open_interest_value"].resample("1D").last(),
        "top_trader_ls": num["sum_toptrader_long_short_ratio"].resample("1D").mean(),
        "all_accounts_ls": num["count_long_short_ratio"].resample("1D").mean(),
        "taker_buy_sell": num["sum_taker_long_short_vol_ratio"].resample("1D").mean(),
    })
    out.index = out.index.normalize()
    return out


def fear_greed() -> pd.Series:
    js = get_json("https://api.alternative.me/fng/?limit=0&format=json", cache=False)
    rows = js.get("data", [])
    s = pd.Series({pd.to_datetime(int(r["timestamp"]), unit="s", utc=True): float(r["value"]) for r in rows})
    return _daily(s)


STOOQ = {"SP500": "^spx", "VIXCLS": "^vix", "DTWEXBGS": "dx.f"}
YAHOO = {"SP500": "^GSPC", "VIXCLS": "^VIX", "DTWEXBGS": "DX-Y.NYB"}


def _yahoo(sym: str) -> pd.Series:
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{urllib.parse.quote(sym)}?range=10y&interval=1d"
    js = get_json(url, cache=False)
    res = js["chart"]["result"][0]
    s = pd.Series(res["indicators"]["quote"][0]["close"], index=pd.to_datetime(res["timestamp"], unit="s", utc=True), dtype=float)
    return _daily(s.dropna())
TREASURY = {"DTB3": ("daily_treasury_bill_rates", "13 WEEKS BANK DISCOUNT"), "DGS10": ("daily_treasury_yield_curve", "10 Yr")}


def _stooq(sym: str) -> pd.Series:
    raw = get_bytes(f"https://stooq.com/q/d/l/?s={urllib.parse.quote(sym)}&i=d", cache=False, retries=3)
    df = pd.read_csv(io.BytesIO(raw))
    s = pd.to_numeric(df["Close"], errors="coerce")
    s.index = pd.to_datetime(df["Date"], utc=True)
    return _daily(s.dropna())


def _treasury(kind: str, col: str) -> pd.Series:
    parts = []
    for y in range(2020, pd.Timestamp.today().year + 1):
        url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
               f"{y}/all?type={kind}&field_tdr_date_value={y}&page&_format=csv")
        raw = get_bytes(url, cache=False, retries=3, missing_ok=True)
        if not raw:
            continue
        df = pd.read_csv(io.BytesIO(raw))
        c = next((x for x in df.columns if x.strip().upper() == col.upper()), None)
        if c is None:
            continue
        s = pd.to_numeric(df[c], errors="coerce")
        s.index = pd.to_datetime(df[df.columns[0]], utc=True)
        parts.append(s.dropna())
    return _daily(pd.concat(parts)) if parts else pd.Series(dtype=float)


def fred(series_id: str) -> pd.Series:
    """A FRED series; FRED often times out from cloud runners, so fall back to Stooq or the US Treasury's own files."""
    try:
        raw = get_bytes(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={urllib.parse.quote(series_id)}", cache=False, retries=2)
        df = pd.read_csv(io.BytesIO(raw))
        s = pd.to_numeric(df[series_id].replace(".", None), errors="coerce")
        s.index = pd.to_datetime(df[df.columns[0]], utc=True)
        return _daily(s.dropna())
    except Exception as e:  # noqa: BLE001
        print(f"FRED {series_id} unavailable ({e}); trying a backup source")
    if series_id in STOOQ:
        for fn, key in ((_stooq, STOOQ), (_yahoo, YAHOO)):
            try:
                out = fn(key[series_id])
                if len(out) > 100:
                    return out
            except Exception as e:  # noqa: BLE001
                print(f"backup for {series_id} failed: {e}")
    if series_id in TREASURY:
        return _treasury(*TREASURY[series_id])
    raise RuntimeError(f"no source for {series_id}")


def coinmetrics(asset: str, metrics: list[str], start: str = "2020-01-01") -> pd.DataFrame:
    q = {"assets": asset, "metrics": ",".join(metrics), "frequency": "1d", "start_time": start, "page_size": 10000}
    url = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?" + urllib.parse.urlencode(q)
    rows = []
    for _ in range(20):
        js = get_json(url, cache=False)
        rows += js.get("data", [])
        url = js.get("next_page_url")
        if not url:
            break
    if not rows:
        return pd.DataFrame()
    df = pd.DataFrame(rows)
    df.index = pd.to_datetime(df["time"], utc=True).dt.normalize()
    return df[[m for m in metrics if m in df.columns]].apply(pd.to_numeric, errors="coerce")


def stablecoins() -> pd.Series:
    js = get_json("https://stablecoins.llama.fi/stablecoincharts/all", cache=False)
    s = pd.Series({pd.to_datetime(int(r["date"]), unit="s", utc=True):
                   float((r.get("totalCirculatingUSD") or {}).get("peggedUSD") or 0) for r in js})
    return _daily(s[s > 0])


def aave_usdc_apy() -> pd.Series:
    """Daily APY (in %) of USDC supplied to Aave v3 on Ethereum."""
    pools = get_json("https://yields.llama.fi/pools", cache=False).get("data", [])
    cand = [p for p in pools if p.get("project") == "aave-v3" and p.get("chain") == "Ethereum" and p.get("symbol") == "USDC"]
    if not cand:
        return pd.Series(dtype=float)
    pool = max(cand, key=lambda p: p.get("tvlUsd") or 0)["pool"]
    js = get_json(f"https://yields.llama.fi/chart/{pool}", cache=False).get("data", [])
    s = pd.Series({pd.to_datetime(r["timestamp"], utc=True): float(r.get("apy") or 0) for r in js})
    return _daily(s)


def list_quarterly(base: str) -> list[str]:
    """Binance USD-M quarterly contracts for a base asset, e.g. BTCUSDT_230331, delisted ones included."""
    ns = "{http://s3.amazonaws.com/doc/2006-03-01/}"
    q = {"delimiter": "/", "prefix": f"data/futures/um/monthly/klines/{base}USDT_"}
    xml = get_bytes(f"{LIST_URL}?{urllib.parse.urlencode(q)}")
    root = ET.fromstring(xml)
    out = [p.find(f"{ns}Prefix").text.rstrip("/").split("/")[-1] for p in root.findall(f"{ns}CommonPrefixes")]
    return sorted(s for s in out if re.fullmatch(rf"{base}USDT_\d{{6}}", s))


def quarterly_futures(base: str, start: str, end: str) -> dict[str, pd.Series]:
    out = {}
    for sym in list_quarterly(base):
        k = B.klines(sym, "1d", start, end, market="um")
        if not k.empty:
            out[sym] = k["close"].astype(float)
    return out
