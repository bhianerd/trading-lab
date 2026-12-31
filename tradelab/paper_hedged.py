"""Paper trading (forward test) of the hedged staked Ether trade, with pretend money only.

    python -m tradelab.paper_hedged

The trade: hold staked Ether on Coinbase and short the same amount of Coinbase's US perpetual-style Ether future
(nano ETH, 0.1 ETH a contract), so Ether's price cancels out. It earns:
  - the funding the short side receives (positive when the future trades above spot),
  - staking rewards after Coinbase's commission (25% assumed),
  - T-bill interest on the third of the money kept as margin.
Rules frozen on Dec 31, 2026, after its 2026 test. Paper start Jan 1, 2027 with $100. One-time entry cost: 0.60% spot fee,
0.10% staking slippage and 0.08% on the future, as in the backtest.

Each daily run reads, from public endpoints only (no account, keys or orders):
  - the US future's details from Coinbase's public product list, including any funding rate it publishes,
  - the future's price and Coinbase's Ether spot price (its premium over spot is the backtest's funding estimate),
  - Lido's staking yield (DefiLlama) and the 3-month T-bill rate,
and appends them to results/paper/hedged_log.csv. The paper account accrues each day at the rates read that morning.
When Coinbase publishes a funding rate it is used (and the premium estimate is logged beside it); otherwise the estimate.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from .data import signals as SG
from .data.http import MIN_GAP, get_json

OUT = Path(__file__).resolve().parents[1] / "results" / "paper"
LOG = OUT / "hedged_log.csv"
PAPER_START = pd.Timestamp("2027-01-01", tz="UTC")
COMMISSION = 0.25
MARGIN = 1 / 3
ENTRY_COST = (60 + 10 + 8) / 1e4
ADV = "https://api.coinbase.com/api/v3/brokerage/market"
MIN_GAP["api.coinbase.com"] = 0.15


def _flatten(d: dict, prefix: str = "") -> dict:
    out = {}
    for k, v in (d or {}).items():
        key = f"{prefix}{k}"
        if isinstance(v, dict):
            out.update(_flatten(v, key + "."))
        else:
            out[key] = v
    return out


def _hours(v) -> float | None:
    """'3600s', '1h', 3600 or '8' -> hours."""
    if v is None or v == "":
        return None
    s = str(v).strip().lower()
    try:
        if s.endswith("s"):
            return float(s[:-1]) / 3600
        if s.endswith("h"):
            return float(s[:-1])
        x = float(s)
        return x / 3600 if x > 48 else x
    except ValueError:
        return None


def snapshot() -> dict:
    now = pd.Timestamp.now(tz="UTC")
    row = {"date": str(now.date()), "read_at": now.isoformat(timespec="seconds")}
    try:
        js = get_json(f"{ADV}/products?product_type=FUTURE", cache=False) or {}
        p = next((x for x in js.get("products", []) if str(x.get("product_id", "")).startswith("ETP-")), None)
    except Exception as e:  # noqa: BLE001
        print("Coinbase futures list unavailable:", e)
        p = None
    if p:
        det = _flatten(p.get("future_product_details") or {})
        row["product_id"] = p.get("product_id")
        row["future_price"] = float(p.get("price") or "nan")
        fund = {k: v for k, v in det.items() if "funding" in k.lower()}
        row["published_funding_fields"] = json.dumps(fund, sort_keys=True)
        rate = next((v for k, v in fund.items() if k.lower().endswith("funding_rate") and v not in (None, "")), None)
        interval = next((v for k, v in fund.items() if "interval" in k.lower() and v not in (None, "")), None)
        try:
            rate = float(rate) if rate not in (None, "") else None
        except (TypeError, ValueError):
            rate = None
        hrs = _hours(interval) or 1.0  # Coinbase's US perps settle funding hourly unless the product says otherwise
        row["published_rate"] = rate
        row["published_interval_hours"] = hrs
        row["published_daily"] = rate * 24 / hrs if rate is not None else None
    try:
        t = get_json("https://api.exchange.coinbase.com/products/ETH-USD/ticker", cache=False) or {}
        row["spot_price"] = float(t.get("price") or "nan")
    except Exception as e:  # noqa: BLE001
        print("Coinbase spot price unavailable:", e)
    if row.get("future_price") and row.get("spot_price"):
        row["premium"] = row["future_price"] / row["spot_price"] - 1
    try:
        js = get_json("https://yields.llama.fi/chart/747c1d2a-c668-4682-b9f9-296708a3dd90", cache=False) or {}
        row["staking_apr_pct"] = float(js.get("data", [])[-1]["apy"])
    except Exception as e:  # noqa: BLE001
        print("staking yield unavailable:", e)
    try:
        row["tbill_pct"] = float(SG.fred("DTB3").iloc[-1])
    except Exception as e:  # noqa: BLE001
        print("T-bill rate unavailable:", e)
    return row


def equity(log: pd.DataFrame) -> pd.DataFrame:
    """Accrue the pretend $100 from PAPER_START at the rates read each morning."""
    if log.empty:
        return pd.DataFrame()
    lg = log.copy()
    lg["date"] = pd.to_datetime(lg["date"], utc=True)
    lg = lg.drop_duplicates("date", keep="last").set_index("date").sort_index()
    days = lg.index[lg.index >= PAPER_START]
    if not len(days):
        return pd.DataFrame()
    prem = lg.get("premium", pd.Series(np.nan, index=lg.index)).astype(float).rolling(7, min_periods=1).mean()
    pub = lg.get("published_daily", pd.Series(np.nan, index=lg.index)).astype(float)
    use_pub = pub.notna() & (pub.abs() < 0.01)  # anything above 1% a day is a unit mix-up, so the estimate is used
    f = pub.where(use_pub, prem).fillna(0.0)
    src = pd.Series(np.where(use_pub, "Coinbase's published rate", "premium estimate"), index=lg.index)
    stake = lg.get("staking_apr_pct", pd.Series(np.nan, index=lg.index)).astype(float).ffill().fillna(3.0) / 100 / 365 * (1 - COMMISSION)
    cash = lg.get("tbill_pct", pd.Series(np.nan, index=lg.index)).astype(float).ffill().fillna(4.0) / 100 / 360
    r = (f + stake + MARGIN * cash) / (1 + MARGIN)
    r = r.reindex(days)
    r.iloc[0] -= ENTRY_COST / (1 + MARGIN)
    eq = 100 * (1 + r).cumprod()
    return pd.DataFrame({"paper_value_usd": eq.round(4), "funding_daily": f.reindex(days).round(6),
                         "funding_source": src.reindex(days), "staking_daily": stake.reindex(days).round(6),
                         "tbill_daily": cash.reindex(days).round(6)})


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    row = snapshot()
    log = pd.read_csv(LOG) if LOG.exists() else pd.DataFrame()
    if len(log):
        log = log[log["date"] != row["date"]]
    log = pd.concat([log, pd.DataFrame([row])], ignore_index=True)
    log.to_csv(LOG, index=False)
    eq = equity(log)
    if len(eq):
        eq.to_csv(OUT / "equity_hedged.csv", index_label="date")
    lines = ["", "## Hedged staked Ether (pretend $100)", "",
             "Staked Ether held on Coinbase, the same amount shorted on Coinbase's US Ether future; rules frozen Dec 31 2026.",
             f"Today's read: future {row.get('product_id', 'not found')}, premium over spot "
             + (f"{row['premium'] * 100:+.3f}%" if row.get("premium") is not None else "n/a")
             + ", published funding fields " + str(row.get("published_funding_fields", "none")) + "."]
    if len(eq):
        days = len(eq)
        ann = (eq["paper_value_usd"].iloc[-1] / 100) ** (365 / days) - 1 if days >= 30 else float("nan")
        lines += [f"- Paper account: ${eq['paper_value_usd'].iloc[-1]:.2f} after {days} days"
                  + (f" (about {ann * 100:.1f}% a year)" if days >= 30 else ""),
                  f"- Funding used today: {eq['funding_source'].iloc[-1]}"]
    else:
        lines.append("- Starts Jan 1 2027.")
    with open(OUT / "SUMMARY.md", "a") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
