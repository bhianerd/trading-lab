"""Paper trading (forward test) of round 5's monthly switching between Nasdaq, S&P, gold and Treasuries. Pretend money only.

    python -m tradelab.paper_dual

The rule (frozen Dec 31, 2026, after round 5's sealed 2026 test): on the first day of each month, look at the 6-month
(126-day) return of QQQ, SPY, GLD and TLT up to the day before. Hold the one with the best return for the month, if it
beat T-bills over the same 6 months; otherwise hold T-bills. Antonacci (2014) "Dual Momentum Investing".
Paper start Jan 1, 2027 with $100; 0.05% cost on each buy or sell, as in the backtest. One fund at a time, so it works
with $100 at an ordinary broker that sells fractional shares.

Each daily run reads public Yahoo prices and the T-bill rate (no account, keys or orders), recomputes the rule from the
backtest code, and writes results/paper/equity_dual.csv and results/paper/dual_holdings.csv.
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

from . import round5 as R5

OUT = Path(__file__).resolve().parents[1] / "results" / "paper"
PAPER_START = pd.Timestamp("2027-01-01", tz="UTC")
PARAMS = {"menu": "qqq_spy_gld_tlt", "lookback": 126, "top": 1}
NAMES = {"QQQ": "Nasdaq (QQQ)", "SPY": "S&P 500 (SPY)", "GLD": "gold (GLD)", "TLT": "long Treasuries (TLT)"}


def equity(d) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    r, W = R5.dual_momentum(d, **PARAMS, weights_out=True)
    months = W.index[W.index.day == 1]
    held = W.loc[months].idxmax(axis=1).where(W.loc[months].sum(axis=1) > 0, "T-bills")
    holdings = pd.DataFrame({"month": months.strftime("%Y-%m"), "held": held.values})
    now = held.iloc[-1] if len(held) else "T-bills"
    days = r.index[r.index >= PAPER_START]
    if not len(days):
        return pd.DataFrame(), holdings, now
    rr = r.reindex(days).copy()
    # Day one: the account starts in cash and buys the month's pick at the close (held from the next day).
    rr.iloc[0] = d["cash"].reindex(days).iloc[0] - W.reindex(days).iloc[0].sum() * R5.COST
    eq = 100 * (1 + rr).cumprod()
    pos = W.shift(1).reindex(days).idxmax(axis=1).where(W.shift(1).reindex(days).sum(axis=1) > 0, "T-bills")
    pos.iloc[0] = "T-bills (buying the pick at the close)"
    return pd.DataFrame({"paper_value_usd": eq.round(4), "holding": pos}), holdings, now


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    d = R5.load(final=True)
    eq, holdings, now = equity(d)
    holdings.to_csv(OUT / "dual_holdings.csv", index=False)
    if len(eq):
        eq.to_csv(OUT / "equity_dual.csv", index_label="date")
    lines = ["", "## Monthly switching: Nasdaq, S&P, gold, Treasuries (pretend $100)", "",
             "Each month hold whichever of QQQ, SPY, GLD and TLT rose most over 6 months, if it beat T-bills; rules frozen Dec 31 2026.",
             f"- This month's pick: {NAMES.get(now, now)}"]
    if len(eq):
        n = len(eq)
        v = eq["paper_value_usd"].iloc[-1]
        lines.append(f"- Paper account: ${v:.2f} after {n} days" + (f" (about {((v / 100) ** (365 / n) - 1) * 100:.1f}% a year)" if n >= 30 else ""))
    else:
        lines.append("- Starts Jan 1 2027.")
    with open(OUT / "SUMMARY.md", "a") as fh:
        fh.write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
