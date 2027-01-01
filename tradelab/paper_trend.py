"""Paper trading (forward test) of Bitcoin and Ether trend with shorts on Coinbase's US futures, pretend money only.

    python -m tradelab.paper_trend

Two $100 accounts from Jan 1, 2027, each half Bitcoin and half Ether, no borrowing beyond the account:
  1. sma50: long a coin while it is above its 50-day average, short while below, checked every Monday (round 9's friend
     table). PICKED AFTER SEEING 2026: it made about +50% in 2026 and +51% in 2025 but lost about 14% a year in 2022-24,
     so its past numbers are not evidence. That is why it is here.
  2. grid: all 30 trend rules of round 1 held at once, long and short, sized down when a coin's volatility is above 40%,
     checked daily (round 10). No single rule is picked, but the family was chosen after seeing 2026 too.
Costs: 0.08% a side on what is traded. Funding: the hourly rate Coinbase publishes for its US Bitcoin and Ether futures, read
once a day and logged (longs pay it, shorts receive it; a missing day uses the average of the days read). Three quarters
of the account earns the 3-month T-bill rate; the rest is margin. Real contracts are 0.01 Bitcoin and 0.1 Ether, so a real
account would need a few thousand dollars to hold these sizes; the pretend account holds fractions.

Reads public data only (Coinbase prices and product list, the T-bill rate). No account, keys or orders.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import round10 as R10
from .data import coinbase as CB
from .data import signals as SG
from .data.http import get_json
from .paper_hedged import ADV, OUT, _flatten, _hours

LOG = OUT / "trend_log.csv"
PAPER_START = pd.Timestamp("2027-01-01", tz="UTC")
COINS = {"BTC": "BIP-", "ETH": "ETP-"}
NAMES = {"sma50": "Long above, short below the 50-day average, weekly (picked after seeing 2026)",
         "grid": "All 30 trend rules at once, long and short, daily"}


def snapshot() -> dict:
    row = {"date": str(pd.Timestamp.now(tz="UTC").date())}
    try:
        products = (get_json(f"{ADV}/products?product_type=FUTURE", cache=False) or {}).get("products", [])
    except Exception as e:  # noqa: BLE001
        print("Coinbase futures list unavailable:", e)
        products = []
    for coin, code in COINS.items():
        p = next((x for x in products if str(x.get("product_id", "")).startswith(code)), None)
        det = _flatten((p or {}).get("future_product_details") or {})
        rate = next((v for k, v in det.items() if k.lower().endswith("funding_rate") and v not in (None, "")), None)
        hrs = _hours(next((v for k, v in det.items() if "funding_interval" in k.lower() and v not in (None, "")), None)) or 1.0
        row[f"{coin}_funding_daily"] = float(rate) * 24 / hrs if rate is not None else np.nan
    try:
        row["tbill_pct"] = float(SG.fred("DTB3").iloc[-1])
    except Exception as e:  # noqa: BLE001
        print("T-bill rate unavailable:", e)
    return row


def targets(close: pd.DataFrame) -> dict:
    """Weights decided at each close; the same rules as the backtests."""
    sig = np.sign(close - close.rolling(50, min_periods=50).mean()).shift(1)  # Sunday's close decides, Monday's close trades
    w1 = (sig / 2)[close.index.weekday == 0].dropna()
    w2 = pd.DataFrame({c: R10.grid_average(close[c], True) for c in close}).reindex(close.index).fillna(0.0) / 2
    return {"sma50": w1, "grid": w2}


def accounts(close: pd.DataFrame, log: pd.DataFrame):
    ret = close.pct_change(fill_method=None)
    lg = log.copy()
    lg.index = pd.to_datetime(lg["date"], utc=True)
    lg = lg[~lg.index.duplicated(keep="last")]
    F = pd.DataFrame({c: pd.to_numeric(lg[f"{c}_funding_daily"], errors="coerce") for c in close}).reindex(ret.index)
    F = F.where(F.abs() < 0.01).fillna(F.where(F.abs() < 0.01).mean()).fillna(0.0)
    cash = pd.to_numeric(lg["tbill_pct"], errors="coerce").reindex(ret.index).ffill().bfill().fillna(4.0) / 100 / 360
    eq, now = {}, {}
    for k, W in targets(close).items():
        before = W[W.index < PAPER_START].iloc[-1:]  # the position the rule held going into Jan 1
        before.index = [PAPER_START - pd.Timedelta(days=1)]
        W = pd.concat([before, W[W.index >= PAPER_START]])
        now[k] = W.iloc[-1].round(3).to_dict()
        X = ret[ret.index >= PAPER_START - pd.Timedelta(days=1)].copy()
        X.iloc[0] = 0.0
        r = R10.simulate(X, W, R10.FUT, F, cash, 0.75)
        if len(r) > 1:
            r.iloc[1] = (1 + r.iloc[0]) * (1 + r.iloc[1]) - 1 - cash.iloc[-1] * 0.75  # entry cost lands on the first day
            eq[k] = (100 * (1 + r.iloc[1:]).cumprod()).round(4)
    return eq, now


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    today = pd.Timestamp.now(tz="UTC").normalize()
    row = snapshot()
    log = pd.read_csv(LOG) if LOG.exists() else pd.DataFrame()
    if len(log):
        log = log[log["date"] != row["date"]]
    log = pd.concat([log, pd.DataFrame([row])], ignore_index=True)
    log.to_csv(LOG, index=False)
    close = pd.DataFrame({c: CB.candles(f"{c}-USD", "2026-01-01", f"{today:%Y-%m-%d}")["close"] for c in COINS})
    close = close[close.index < today].ffill()  # whole days only
    eq, now = accounts(close, log)
    if eq:
        pd.DataFrame(eq).rename(columns=lambda c: f"{c}_usd").to_csv(OUT / "equity_trend.csv", index_label="date")
    (OUT / "trend_today.json").write_text(json.dumps({"as_of_close": str(close.index[-1].date()), **{k: {"rule": NAMES[k], "position": v} for k, v in now.items()}}, indent=1))
    lines = ["", "## Bitcoin and Ether trend with shorts on Coinbase US futures (pretend $100 each)", "",
             "Started Jan 1 2027. Both were chosen after seeing 2026, so only what happens from here counts."]
    for k in NAMES:
        s = f"- {NAMES[k]}: now " + ", ".join(f"{c} {v * 100:+.0f}%" for c, v in now[k].items())
        if k in eq:
            n, v = len(eq[k]), eq[k].iloc[-1]
            s += f"; paper account ${v:.2f} after {n} days" + (f" (about {((v / 100) ** (365 / n) - 1) * 100:.1f}% a year)" if n >= 30 else "")
        lines.append(s)
    with open(OUT / "SUMMARY.md", "a") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
