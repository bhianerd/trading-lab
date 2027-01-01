"""Round 13: two ideas from Codex's second brainstorm (pull request 16), checked here rather than taken on trust.

    python -m tradelab.round13 --part fees|bitnomial|smoke

  A. Network fees. Rank coins by how fast the fees paid on their own network are growing (last 28 days against the 84 days before,
     counted in the coin itself), using DefiLlama's free daily data that is at least two days old. Buy the fastest growing and
     short the slowest, equal money each side, rebalanced monthly or weekly. Codex's fixed list of 6 coins, and every coin US accounts can
     short that has fee data. Cost 0.12% a side, real funding, positions drift.
  B. Bitnomial's funding. The exchange behind Kraken's US perpetual futures appears to pay shorts a flat 0.01% every 8 hours.
     Measure it for every coin from the public history, next to Binance's for the same days.
2026 has been looked at by earlier rounds, so it is not a clean test. Nothing here places orders.
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from . import round10 as R
from . import round11 as E
from .data import binance as B
from .data.http import get_json

OUT = R.ROOT / "results" / "round13"
SLUGS = {"BTC": "bitcoin", "ETH": "ethereum", "SOL": "solana", "AVAX": "avalanche", "ADA": "cardano", "BCH": "bitcoin-cash", "LTC": "litecoin",
         "DOGE": "doge", "NEAR": "near", "SUI": "sui", "HBAR": "hedera", "XLM": "stellar", "DOT": "polkadot", "TRX": "tron", "XTZ": "tezos", "XRP": "ripple",
         "AAVE": "aave", "UNI": "uniswap", "ENA": "ethena", "HYPE": "hyperliquid", "ZEC": "zcash", "LINK": "chainlink"}
CODEX6 = ["BTC", "ETH", "SOL", "AVAX", "ADA", "BCH"]


def save(name, rows, series=None):
    keep, R.OUT = R.OUT, OUT
    try:
        return R.save(name, rows, series)
    finally:
        R.OUT = keep


def chain_fees(slug):
    try:
        js = get_json(f"https://api.llama.fi/summary/fees/{slug}?dataType=dailyFees", missing_ok=True) or {}
    except RuntimeError as e:
        print(slug, str(e)[-40:])
        js = {}
    t = js.get("totalDataChart") or []
    s = pd.Series({pd.Timestamp(int(a), unit="s", tz="UTC").normalize(): float(b) for a, b in t if b is not None}, dtype=float)
    return s[~s.index.duplicated(keep="last")].sort_index()


def fee_weights(native: pd.DataFrame, usd: pd.DataFrame, live: pd.DataFrame, freq: str, frac: float) -> pd.DataFrame:
    ok = (usd.rolling(28, min_periods=28).sum() > 1000) & (native.rolling(112, min_periods=112).count() >= 112) & live
    score = np.log(native.rolling(28).sum() / (native.shift(28).rolling(84).sum() / 3)).where(ok)
    score = score.replace([np.inf, -np.inf], np.nan)
    days = score.index[score.index.day == 1] if freq == "M" else score.index[score.index.dayofweek == 0]
    out = {}
    for t in days:
        x = score.loc[t].dropna().sort_values()
        if len(x) < 4:
            out[t] = pd.Series(0.0, index=score.columns)
            continue
        k = max(2, int(round(len(x) * frac)))
        w = pd.Series(0.0, index=score.columns)
        w[x.index[-k:]], w[x.index[:k]] = 0.5 / k, -0.5 / k
        out[t] = w
    return pd.DataFrame(out).T


def fee_tests(px, usd, fund, cash, rng_check=True):
    idx = px.index
    native = (usd / px).shift(2)  # fees are used two days after their date
    usd2, live = usd.shift(2), px.notna() & px.shift(30).notna()
    rows, series = [], {}
    for lab, cols in (("Codex's 6 coins", [c for c in CODEX6 if c in px]), (f"all {px.shape[1]} coins with fee data", list(px.columns))):
        for freq, fl in (("M", "monthly"), ("W", "weekly")):
            for gross in (1, 2):
                W = fee_weights(native[cols], usd2[cols], live[cols], freq, 1 / 3) * gross
                r = R.simulate(px[cols].pct_change(fill_method=None), W, 12.0, fund[cols], cash, cash_share=1.0)
                start = W.index[W.abs().sum(axis=1) > 0]
                if not len(start):
                    continue
                r = r[r.index > start[0]]
                nm = f"fee growth, {lab}, {fl}, {gross}x"
                series[nm] = r
                rows.append(E.line(nm, r, cash))
    return rows, series


def part_fees():
    cash = E.setup()
    usd, px, fund = {}, {}, {}
    for c, s in SLUGS.items():
        f = chain_fees(s)
        k = B.klines(f"{c}USDT", "1d", "2019-01", B.today_month())
        if len(f) < 200 or not len(k):
            print(c, "no data", len(f), len(k))
            continue
        q = B.funding(f"{c}USDT", "2020-01", B.today_month())
        usd[c], px[c] = f, k["close"]
        fund[c] = q.groupby(q.index.floor("D")).sum() if len(q) else pd.Series(dtype=float)
        print(c, "fees from", f.index[0].date(), "to", f.index[-1].date(), "price from", k.index[0].date())
    px = pd.DataFrame(px)
    px = px.reindex(pd.date_range(px.index[0], px.index[-1], freq="D"))
    usd, fund = pd.DataFrame(usd).reindex(px.index), pd.DataFrame(fund).reindex(index=px.index, columns=px.columns).fillna(0.0)
    rows, series = fee_tests(px, usd, fund, cash)
    save("fee_growth", rows, series)


def part_bitnomial():
    js = get_json("https://bitnomial.com/exchange/api/v1/product-specs/?active=true&limit=500", cache=False, missing_ok=True)
    print("product list:", str(js)[:400])
    rows = []
    end = pd.Timestamp.now(tz="UTC")
    for c, pid in {"BTC": 5614, "ETH": 5608, "SOL": 5609, "small BTC": 6687, "small ETH": 6682, "small SOL": 6683}.items():
        got, t = [], pd.Timestamp("2026-05-01", tz="UTC")
        for _ in range(40):
            js = get_json(f"https://bitnomial.com/exchange/api/v1/funding-rates/?product_id={pid}&begin_time={t:%Y-%m-%dT%H:%M:%SZ}&limit=100&order=asc", cache=False)
            d = js.get("data", js) if isinstance(js, dict) else js
            if not d:
                break
            if not got:
                print(c, "first record", d[0])
            got += d
            key = next(k for k in ("funding_time", "interval_end", "time", "timestamp", "end_time") if k in d[-1]) if isinstance(d[-1], dict) else None
            nt = pd.Timestamp(d[-1][key])
            nt = nt.tz_localize("UTC") if nt.tzinfo is None else nt.tz_convert("UTC")
            if nt <= t or nt >= end:
                break
            t = nt + pd.Timedelta(seconds=1)
        rk = next((k for k in ("funding_rate", "rate") if got and k in got[0]), None)
        x = pd.Series([float(g[rk]) for g in got]) if rk else pd.Series(dtype=float)
        rows.append({"contract": c, "records": len(x), "average_rate_8h": x.mean(), "share_at_0.01pct": float(np.isclose(x, 1e-4).mean()) if len(x) else np.nan, "per_year": x.mean() * 3 * 365})
    save("bitnomial_funding", rows)


def part_smoke():
    """Random prices and fees: should earn about the T-bill rate minus costs."""
    global OUT
    import tempfile
    from pathlib import Path
    OUT = Path(tempfile.mkdtemp())
    cash, res = pd.Series(1e-4, index=pd.date_range("2015-01-01", "2026-12-31", freq="D", tz="UTC")), []
    for seed in range(8):
        rng = np.random.default_rng(seed)
        idx, c = pd.date_range("2020-01-01", "2026-12-20", freq="D", tz="UTC"), [*CODEX6, *"abcdefgh"]
        px = pd.DataFrame(np.exp(np.cumsum(rng.normal(0, 0.04, (len(idx), len(c))), axis=0)), index=idx, columns=c)
        usd = pd.DataFrame(1e5 * np.exp(np.cumsum(rng.normal(0, 0.05, px.shape), axis=0)), index=idx, columns=c) * px
        rows, _ = fee_tests(px, usd, px * 0, cash)
        res += [{"rule": r["rule"], "sharpe": r["sharpe"]} for r in rows]
    print(pd.DataFrame(res).groupby("rule").sharpe.agg(["mean", "std"]).round(2).to_string())


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--part", required=True, choices=["fees", "bitnomial", "smoke"])
    globals()[f"part_{ap.parse_args().part}"]()
