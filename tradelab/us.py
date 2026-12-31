"""A version of the momentum strategy that a US resident can actually trade, and broker-ready order lists.

Why: the strategy that passed the 2026 check trades the top 100 Binance perpetuals, long and short. Binance's futures
are not available to US residents, and US-regulated perpetuals cover only a few large coins (Coinbase's nano perps:
BTC, ETH, SOL, XRP; contract sizes from help.coinbase.com, "US Perpetual-Style Futures Contract Specifications").
So the US version:
  * buys only coins listed for USD on Coinbase spot (read from Coinbase's public product list, no account),
  * shorts, if at all, only through those four US perps, and only when the account can hold one whole contract,
  * pays US spot fees (scenarios 0.25%, 0.60%, 0.90% per trade, plus slippage by liquidity rank).
Prices and volumes still come from Binance's public archive, which tracks the same coins closely.

Nothing here connects to an exchange or account, holds keys or places orders.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data.http import get_json
from .strategies import multicoin

US_PERPS = {"BTCUSDT": ("BIP", 0.01), "ETHUSDT": ("ETP", 0.10), "SOLUSDT": ("SLP", 5.0), "XRPUSDT": ("XPP", 500.0)}
PERP_FEE_BPS = 5.0
STABLE = {"USDT", "USDC", "DAI", "PYUSD", "EURC", "GUSD", "PAX", "USDP", "TUSD", "BUSD", "USDS", "FDUSD"}


def coinbase_spot_symbols() -> set[str]:
    """Binance-style symbols (e.g. SOLUSDT) of coins that trade against USD on Coinbase spot today."""
    js = get_json("https://api.exchange.coinbase.com/products", cache=False)
    out = set()
    for p in js:
        if p.get("quote_currency") == "USD" and p.get("status") == "online" and not p.get("trading_disabled"):
            b = str(p.get("base_currency", "")).upper()
            if b and b not in STABLE:
                out.add(f"{b}USDT")
    return out


def us_weights(close, qvol, funding, spot: set[str], side: str = "long_only", universe: int = 100,
               q: float = 0.1, lookback: int = 56):
    cols = [c for c in close.columns if c in spot or c == "BTCUSDT"]
    old = multicoin.TOP_N
    multicoin.TOP_N = universe
    try:
        W, R = multicoin.target_weights(close[cols], qvol[cols], funding[cols], "E1", rebalance="ME", q=q,
                                        mom_lookback=lookback)
    finally:
        multicoin.TOP_N = old
    W = W.reindex(columns=close.columns).fillna(0.0)
    R = R.reindex(columns=close.columns)
    if side == "long_short":
        W = W * 0.5
        mom = close.shift(1) / close.shift(1 + lookback) - 1
        perps = [p for p in US_PERPS if p in close.columns]
        for t in W.index:
            m = mom.loc[t, perps].dropna().sort_values()
            for p in m.index[:2]:
                W.loc[t, p] -= 0.25
    W = W.mul(multicoin.btc_trend_scale(close["BTCUSDT"]).reindex(W.index).fillna(0.0), axis=0)
    return W, R


def us_returns(d, W, R, spot_fee_bps: float) -> pd.Series:
    close = d["close"]
    held = W.reindex(close.index).ffill().fillna(0.0)
    ret = close.pct_change(fill_method=None).fillna(0.0)
    gross = (held.shift(1) * ret).sum(axis=1)
    shorts = held.clip(upper=0.0)  # only the US perps can be short; they pay or receive funding
    fund = (shorts.shift(1) * d["funding"].reindex(close.index).fillna(0.0)).sum(axis=1)
    dW = W.diff().abs()
    if len(W):
        dW.iloc[0] = W.iloc[0].abs()
    slip = multicoin._slip_bps(R.stack()).unstack().reindex_like(dW).fillna(25.0)
    is_perp_trade = pd.DataFrame(False, index=dW.index, columns=dW.columns)
    for p in US_PERPS:
        if p in is_perp_trade.columns:
            is_perp_trade[p] = (W[p] < 0) | (W[p].shift(1) < 0)
    fee = pd.DataFrame(spot_fee_bps, index=dW.index, columns=dW.columns).where(~is_perp_trade, PERP_FEE_BPS)
    cost = (dW * (fee + slip) / 1e4).sum(axis=1).reindex(close.index).fillna(0.0)
    return gross - fund - cost


def min_account_for_shorts(weights: pd.Series, prices: pd.Series) -> float:
    """Smallest account value at which every short in `weights` is at least one whole US perp contract."""
    need = 0.0
    for p, w in weights.items():
        if w < 0 and p in US_PERPS:
            contract_usd = US_PERPS[p][1] * float(prices[p])
            need = max(need, contract_usd / abs(w))
    return need


def order_list(prev: pd.Series, new: pd.Series, equity: float, prices: pd.Series, date: str) -> pd.DataFrame:
    """Orders to move a paper account from `prev` to `new` target weights, in a broker-ready layout.
    Spot coins: Coinbase Advanced product ids (e.g. SOL-USD). Shorts: Coinbase nano perps, whole contracts only."""
    rows = []
    idx = prev.index.union(new.index)
    prev, new = prev.reindex(idx).fillna(0.0), new.reindex(idx).fillna(0.0)
    for s in idx:
        dw = new[s] - prev[s]
        if abs(dw) < 1e-9 or pd.isna(prices.get(s)):
            continue
        px = float(prices[s])
        base = s[:-4]
        if new[s] < 0 or prev[s] < 0:
            code, size = US_PERPS.get(s, (None, None))
            contracts = int(round(dw * equity / (size * px))) if code else 0
            rows.append({"date": date, "venue": "Coinbase Derivatives (US perps)", "product_id": code or f"{base} (no US perp)",
                         "side": "BUY" if dw > 0 else "SELL", "order_type": "LIMIT", "limit_price": round(px, 6),
                         "quantity": abs(contracts), "unit": "contracts", "notional_usd": round(abs(contracts) * size * px, 2),
                         "note": "" if contracts else "skipped: smaller than one contract at this account size"})
        else:
            rows.append({"date": date, "venue": "Coinbase Advanced (spot)", "product_id": f"{base}-USD",
                         "side": "BUY" if dw > 0 else "SELL", "order_type": "LIMIT", "limit_price": round(px, 6),
                         "quantity": round(abs(dw) * equity / px, 8), "unit": base, "notional_usd": round(abs(dw) * equity, 2),
                         "note": ""})
    cols = ["date", "venue", "product_id", "side", "order_type", "limit_price", "quantity", "unit", "notional_usd", "note"]
    return pd.DataFrame(rows, columns=cols)
