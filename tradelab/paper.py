"""Paper trading (forward test) of the one strategy that passed the 2026 holdout.

    python -m tradelab.paper

No orders, no accounts, no keys: it only reads Binance's public data archive, applies the frozen
rules from the first day of PAPER_START on, and writes what a $100 paper account would hold and be worth:
  results/paper/portfolio.csv   the current target positions (refreshed at each month end)
  results/paper/equity.csv      the paper account's value each day, after the same fees as the backtest
  results/paper/SUMMARY.md      a short summary

Frozen rules (sweep variant, chosen before 2026 was seen, then passed the 2026 check):
  monthly, top 100 Binance USD-M perpetuals by 30-day dollar volume, rank on the 56-day return
  (skipping the last day), long the best 10%, short the worst 10%, scaled by the BTC trend signal.
"""
from __future__ import annotations

import io
import zipfile
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

from .data import binance as B
from .data import universe as U
from .data.http import get_bytes
from .strategies import multicoin
from . import us as US

PAPER_START = pd.Timestamp("2027-01-01", tz="UTC")
RULES = {"lookback": 56, "q": 0.1, "rebalance": "ME", "side": "long_short", "btc_filter": True, "universe": 100}
# The version a US resident can run with $100: long-only on Coinbase-listed coins (no US way to short most coins, and
# a $100 account is too small for even one US perp contract), at 0.60% per trade plus slippage.
US_RULES = {"side": "long_only", "universe": 100, "spot_fee_pct": 0.60}
OUT = Path(__file__).resolve().parents[1] / "results" / "paper"


def _daily_klines(symbol: str, days: list[date]) -> pd.DataFrame:
    rows = []
    for d in days:
        url = f"{B.BASE}/futures/um/daily/klines/{symbol}/1d/{symbol}-1d-{d:%Y-%m-%d}.zip"
        blob = get_bytes(url, missing_ok=True)
        if blob is None:
            continue
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            raw = z.read(z.namelist()[0])
        df = pd.read_csv(io.BytesIO(raw), header=None)
        if not str(df.iloc[0, 0]).replace(".", "").isdigit():  # header row
            df = df.iloc[1:]
        rows.append(df.iloc[:, [0, 4, 7]])
    if not rows:
        return pd.DataFrame()
    df = pd.concat(rows)
    df.columns = ["open_time", "close", "quote_volume"]
    df["open_time"] = B._to_ts(df["open_time"])
    return df.astype({"close": float, "quote_volume": float}).set_index("open_time").sort_index()


def load(today: date | None = None) -> dict:
    today = today or date.today()
    last_full = (pd.Timestamp(today).replace(day=1) - pd.Timedelta(days=1)).strftime("%Y-%m")
    syms = U.list_um_symbols()
    pan = U.panel(syms, "2026-01", last_full)  # ~a year of history is plenty for 56-day ranks
    close, qvol = pan["close"], pan["qvol"]
    # this month so far, from the daily archive, for coins that matter (recent top 200 + BTC)
    dv30 = qvol.rolling(30, min_periods=20).mean().iloc[-1].sort_values(ascending=False)
    keep = list(dict.fromkeys(["BTCUSDT"] + list(dv30.index[:200])))
    first = pd.Timestamp(today).replace(day=1).date()
    days = [first + timedelta(days=i) for i in range((today - first).days)]
    extra_c, extra_v = {}, {}
    for s in keep:
        k = _daily_klines(s, days)
        if len(k):
            extra_c[s], extra_v[s] = k["close"], k["quote_volume"]
    if extra_c:
        close = pd.concat([close, pd.DataFrame(extra_c)]).groupby(level=0).last()
        qvol = pd.concat([qvol, pd.DataFrame(extra_v)]).groupby(level=0).last()
    funding = U.funding_panel(list(close.columns), "2026-01", last_full, close.index).reindex(columns=close.columns)
    return {"close": close.sort_index(), "qvol": qvol.reindex(close.index), "funding": funding.fillna(0.0)}


def run(d: dict):
    close = d["close"]
    old = multicoin.TOP_N
    multicoin.TOP_N = RULES["universe"]
    try:
        W, R = multicoin.target_weights(close, d["qvol"], d["funding"], "E3", rebalance=RULES["rebalance"],
                                        q=RULES["q"], mom_lookback=RULES["lookback"])
    finally:
        multicoin.TOP_N = old
    W = W.mul(multicoin.btc_trend_scale(close["BTCUSDT"]).reindex(W.index).fillna(0.0), axis=0)
    # the paper account starts flat: only decisions made at or after the close before PAPER_START count
    W = W[W.index >= PAPER_START - pd.Timedelta(days=1)]
    held = W.reindex(close.index).ffill().fillna(0.0)
    ret = close.pct_change(fill_method=None).fillna(0.0)
    gross = (held.shift(1) * ret).sum(axis=1)
    fund = (held.shift(1) * d["funding"].reindex(close.index).fillna(0.0)).sum(axis=1)
    dW = W.diff().abs()
    if len(W):
        dW.iloc[0] = W.iloc[0].abs()
    slip = multicoin._slip_bps(R.reindex(W.index).stack()).unstack().reindex_like(dW).fillna(25.0) if len(W) else dW
    cost = (dW * (multicoin.FEE_BPS + slip) / 1e4).sum(axis=1).reindex(close.index).fillna(0.0)
    net = (gross - fund - cost)[close.index >= PAPER_START]
    equity = 100 * (1 + net).cumprod()
    return W, equity


def run_us(d: dict, spot: set[str]):
    close = d["close"]
    W, R = US.us_weights(close, d["qvol"], d["funding"], spot, US_RULES["side"], US_RULES["universe"])
    W = W[W.index >= PAPER_START - pd.Timedelta(days=1)]
    if not len(W):
        return W, pd.Series(dtype=float)
    net = US.us_returns(d, W, R, US_RULES["spot_fee_pct"] * 100)
    net = net[close.index >= PAPER_START]
    return W, 100 * (1 + net).cumprod()


def write_orders(d: dict, W: pd.DataFrame, eq: pd.Series):
    """One broker-ready order file per day: the orders a $100 US paper account would send at that day's close."""
    od = OUT / "orders"
    od.mkdir(parents=True, exist_ok=True)
    today = str(d["close"].index[-1])[:10]
    cols = ["date", "venue", "product_id", "side", "order_type", "limit_price", "quantity", "unit", "notional_usd", "note"]
    orders = pd.DataFrame(columns=cols)
    if len(W) and str(W.index[-1])[:10] == today:
        prev = W.iloc[-2] if len(W) > 1 else pd.Series(0.0, index=W.columns)
        value = float(eq.iloc[-1]) if len(eq) else 100.0
        orders = US.order_list(prev, W.iloc[-1], value, d["close"].loc[W.index[-1]], today)
    orders.to_csv(od / f"{today}.csv", index=False)
    orders.to_csv(od / "latest.csv", index=False)
    return orders


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    d = load()
    W, eq = run(d)
    try:
        spot = US.coinbase_spot_symbols()
    except Exception as e:  # noqa: BLE001
        print("Coinbase product list unavailable:", e)
        spot = set()
    Wu, equ = run_us(d, spot) if spot else (pd.DataFrame(), pd.Series(dtype=float))
    orders = write_orders(d, Wu, equ) if spot else pd.DataFrame()
    if len(equ):
        equ.round(4).to_csv(OUT / "equity_us.csv", header=["us_paper_value_usd"], index_label="date")
    if len(W):
        last = W.iloc[-1]
        pos = last[last != 0].sort_values(ascending=False)
        px = d["close"].loc[W.index[-1], pos.index]
        pd.DataFrame({"weight": pos.round(4), "side": np.where(pos > 0, "long", "short"),
                      "price_at_decision": px.round(6)}).to_csv(OUT / "portfolio.csv", index_label="coin")
        decided = str(W.index[-1])[:10]
    else:
        decided = "none yet"
    eq.round(4).to_csv(OUT / "equity.csv", header=["paper_value_usd"], index_label="date")
    btc = d["close"]["BTCUSDT"]
    btc = btc[btc.index >= PAPER_START - pd.Timedelta(days=1)]
    btc_ret = (btc.iloc[-1] / btc.iloc[0] - 1) if len(btc) > 1 else float("nan")
    lines = ["# Paper trading: monthly long-short momentum", "",
             "**Correction, Dec 31 2026:** the +34% this strategy showed for 2026 was wrong. Binance had added stock and gold contracts that",
             "the test ranked as if they were coins, and the test reset every position to its target size daily without trading. With only coins and real",
             "position sizes, 2026 is a loss of about 12% with a worst drop of 53%. It keeps running on paper as a record, not as a leading strategy.", "",
             f"Rules frozen on Dec 31 2026: {RULES}.",
             f"Paper start: {PAPER_START.date()} with $100. No real money, orders or accounts.",
             f"Last data day: {str(d['close'].index[-1])[:10]}. Last rebalance decision: {decided}.", ""]
    if len(eq):
        lines += [f"- Paper account: ${eq.iloc[-1]:.2f} ({(eq.iloc[-1] / 100 - 1) * 100:+.1f}%)",
                  f"- Worst drop so far: {((eq / eq.cummax()) - 1).min() * 100:.1f}%",
                  f"- BTC over the same days: {btc_ret * 100:+.1f}%"]
    else:
        lines.append("- No paper results yet: the first positions are set at the Dec 31 2026 close and earn from Jan 1 2027.")
    lines += ["", "## US version (what a US resident could run with $100)", "",
              f"Rules: {US_RULES}. Buys only coins listed for USD on Coinbase; no shorts at this account size.", ""]
    if len(equ):
        lines += [f"- US paper account: ${equ.iloc[-1]:.2f} ({(equ.iloc[-1] / 100 - 1) * 100:+.1f}%)"]
    else:
        lines.append("- No US paper results yet (starts Jan 1 2027)." if spot else "- Coinbase's product list could not be read today.")
    lines.append(f"- Orders today: {len(orders)} (results/paper/orders/latest.csv)")
    lines += ["", "The global version trades Binance perpetuals, which are not available to US residents; it is kept as a",
              "research comparison only.", "",
              "Funding for the current month is counted once Binance publishes the month's funding file."]
    (OUT / "SUMMARY.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
