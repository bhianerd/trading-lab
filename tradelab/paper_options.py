"""Paper trading (forward test) of round 12's candidate: the Bitcoin and Ether trend with shorts plus weekly Bitcoin option sales.

    python -m tradelab.paper_options

Three $100 accounts from Jan 1, 2027, pretend money only. Rules frozen on Dec 31, 2026:
  candidate: the whole 30-rule trend grid on Bitcoin and Ether, half the account each, long or short, sized down when a coin's volatility
             is above 40%; plus, every Monday, sell a call and a put on Bitcoin at the strike nearest the price, about 25 days out, on a
             quarter of the account (four sets overlap), with the direction hedged once a day.
  options:   the option sales alone.
A third account was added the same night, before any of its results: round 18's account, with the trend at 60% of the account, a twelfth of
the account sold every Monday, Wednesday and Friday, a call 30% above the price sold with each, and its two limits on size.
Prices: what those options really traded at on Deribit that Monday, less 3%. A US account can't use Deribit; it would sell the
same thing on the Bitcoin ETF IBIT, whose volatility has tracked Deribit's closely since 2025. Hedging costs 0.08% a side. Cash earns
T-bills. Open options are marked at the volatility they were sold at, so daily values are smoother than a broker would show; each
set's result is exact once it expires. Selling options without protection can lose far more than it takes in: in March 2020 the
option part alone lost 11% in a day, and more before the day's close.
Reads public data only. No account, keys or orders.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from . import round10 as R
from . import round12 as Z
from . import round18 as R18
from .data import coinbase as CB
from .paper_hedged import OUT
from .round15 import simulate
from .paper_trend import LOG as TREND_LOG

SALES = OUT / "options_sales.csv"
START = pd.Timestamp("2027-01-01", tz="UTC")
FIRST_SALE = pd.Timestamp("2026-12-07", tz="UTC")


def hours() -> pd.Series:
    rows, now = [], pd.Timestamp.now(tz="UTC").floor("h")
    for a in pd.date_range(FIRST_SALE, now, freq="12D"):
        z = min(a + pd.Timedelta(days=12), now)
        rows += Z.get_json(f"https://api.exchange.coinbase.com/products/BTC-USD/candles?granularity=3600&start={a:%Y-%m-%dT%H:%M:%SZ}&end={z:%Y-%m-%dT%H:%M:%SZ}", cache=False)
    c = pd.DataFrame(rows, columns=["t", "low", "high", "open", "close", "volume"]).drop_duplicates("t")
    s = pd.Series(c.open.astype(float).to_numpy(), index=pd.to_datetime(c.t, unit="s", utc=True)).sort_index()
    return s.reindex(pd.date_range(s.index[0], s.index[-1], freq="h")).ffill()


def sales(h: pd.Series) -> pd.DataFrame:
    """Each Monday's sale, looked up once and then kept, so later data can't change it."""
    have = pd.read_csv(SALES) if SALES.exists() else pd.DataFrame(columns=["monday"])
    new = []
    for d in pd.date_range(FIRST_SALE, h.index[-1] - pd.Timedelta(days=1), freq="W-MON"):
        if str(d.date()) in set(have["monday"]):
            continue
        b = Z.chart_pick("BTC", d, h)
        new.append({"monday": str(d.date())} if b is None else {
            "monday": str(d.date()), "expiry": b["exp"].isoformat(), "strike": b["K"], "bitcoin_at_sale": round(b["S0"], 2),
            "call_volatility": round(b["call"].iv, 2), "put_volatility": round(b["put"].iv, 2), "call_price_usd": round(b["call"].usd, 2), "put_price_usd": round(b["put"].usd, 2)})
    if new:
        have = pd.concat([have, pd.DataFrame(new)], ignore_index=True)
        have.to_csv(SALES, index=False)
    return have


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    today = pd.Timestamp.now(tz="UTC").normalize()
    h = hours()
    book = sales(h)
    log = pd.read_csv(TREND_LOG) if TREND_LOG.exists() else pd.DataFrame(columns=["date", "tbill_pct"])
    log.index = pd.to_datetime(log["date"], utc=True)
    log = log[~log.index.duplicated(keep="last")]
    days = pd.date_range(pd.Timestamp("2026-01-01", tz="UTC"), today, freq="D")
    col = lambda c: pd.to_numeric(log[c], errors="coerce") if c in log else pd.Series(dtype=float)  # noqa: E731
    cash = col("tbill_pct").reindex(days).ffill().bfill().fillna(4.0) / 100 / 365
    done = book.dropna(subset=["strike"]) if "strike" in book else book.iloc[:0]
    pos = {pd.Timestamp(b.monday, tz="UTC"): (pd.Timestamp(b.expiry), b.bitcoin_at_sale, [(b.strike, True, -1, b.call_volatility / 100), (b.strike, False, -1, b.put_volatility / 100)])
           for b in done.itertuples()}
    opt, _ = Z.run_legs(pos, h, cash)
    opt = opt - cash.reindex(opt.index).fillna(0.045 / 365)
    tr = []
    now = {}
    held = 0.0
    for c in ("BTC", "ETH"):
        x = CB.candles(f"{c}-USD", "2025-09-01", f"{today:%Y-%m-%d}")["close"].dropna()
        x = x[x.index < today]
        p = R.grid_average(x, True)
        f = col(f"{c}_funding_daily")
        f = f.where(f.abs() < 0.01)
        tr.append(R.trend_returns(x, p, f.reindex(x.index).fillna(f.mean() if f.notna().any() else 0.0), cash))
        now[c] = round(float(p.iloc[-1]) / 2, 3)
        held = held + p.shift(1) / 2
    trend = (tr[0] + tr[1]).dropna() / 2
    try:
        pair, calls = R18.option_sets(h, f"{h.index[-1] - pd.Timedelta(days=1):%Y-%m-%d}", start="2026-12-07")
        both = {d: (e, s0, L + (calls[d][2] if d in calls else [])) for d, (e, s0, L) in pair.items()}
        whole = simulate(both, h, held * R18.TREND, 0.60, size=0.25 / 3, cash=1.0, far=0.17)[0]
    except Exception as e:  # noqa: BLE001  the older accounts still get their day
        print("round 18 account skipped:", repr(e))
        both, whole = {}, None
    idx = trend.index[trend.index >= START]
    o = opt.reindex(idx).fillna(0.0)
    eq = pd.DataFrame({"candidate_usd": 100 * (1 + trend.reindex(idx) + o).cumprod(), "options_usd": 100 * (1 + cash.reindex(idx) + o).cumprod()}).round(4)
    if whole is not None:
        k = cash.reindex(idx)
        eq["account_usd"] = (100 * (1 + k + R18.TREND * (trend.reindex(idx) - k) + whole.reindex(idx).fillna(0.0)).cumprod()).round(4)
    if len(eq):
        eq.to_csv(OUT / "equity_options.csv", index_label="date")
    live = [b for b in done.itertuples() if pd.Timestamp(b.expiry) > pd.Timestamp.now(tz="UTC")]
    (OUT / "options_today.json").write_text(json.dumps({"as_of": str(h.index[-1]), "trend_position": now, "open_option_sets": [
        {"sold": b.monday, "expires": b.expiry[:10], "strike": b.strike, "share_of_account": 0.25} for b in live]}, indent=1))
    lines = ["", "## Trend plus Bitcoin option sales (pretend $100)", "",
             "Started Jan 1 2027. The strongest strategy found so far. It passes the strict luck check on all years since 2011 but not on 2018-26 alone, so this account is the real test. It sells options without protection, which can lose a lot in a crash.",
             f"- Now: Bitcoin trend {now['BTC'] * 100:+.0f}%, Ether trend {now['ETH'] * 100:+.0f}% of the account; {len(live)} option sets open."]
    for k, nm in (("candidate_usd", "Trend plus option sales"), ("options_usd", "Option sales alone"), ("account_usd", "Round 18's account: 60% trend, sales on three days, far calls")):
        if k in eq and len(eq):
            n, v = len(eq), float(eq[k].iloc[-1])
            lines.append(f"- {nm}: ${v:.2f} after {n} days" + (f" (about {((v / 100) ** (365 / n) - 1) * 100:.1f}% a year)" if n >= 30 else ""))
    with open(OUT / "SUMMARY.md", "a") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
