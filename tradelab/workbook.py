"""Build results/trading-lab-results.xlsx from the saved results (no network needed).

    python -m tradelab.workbook

Values only (no formulas), so every viewer shows the same numbers. Links go to the code on GitHub
and to the research each strategy family comes from.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

ROOT = Path(__file__).resolve().parents[1]
RES = ROOT / "results"
REPO = "https://github.com/bhianerd/trading-lab"
BRANCH = "backtest-study"


def code(path: str) -> str:
    return f"{REPO}/blob/{BRANCH}/{path}"


SOURCES = {
    "kalshi_makers_takers": ("Burgi, Deng & Whelan (2025), Makers and Takers: the economics of the Kalshi prediction market",
                             "https://www.ucd.ie/economics/t4media/WP2025_19.pdf",
                             "Takers lost ~31% on average; contracts above ~70c earned small positive returns; makers buying 50c+ earned ~+1.9% after fees."),
    "polymarket_fl": ("Cardozo & Rivero-Wildemauwe (2026), The favorite-longshot bias in prediction markets: evidence from Polymarket",
                      "https://arxiv.org/pdf/2609.12878",
                      "Favorites (90c+) earned about +0.3% to +0.8% per bet before fees; longshots lost."),
    "polymarket_arb": ("Arbitrage in Polymarket (2025)", "https://arxiv.org/abs/2508.03474",
                       "About $40M of arbitrage profit extracted Apr 2024 to Apr 2025, mostly by fast bots."),
    "pm_vs_options": ("Polymarket Bitcoin contracts vs option-implied probabilities (2026)", "https://arxiv.org/html/2606.19517",
                      "Polymarket odds sat 5-6 points above option-implied odds in 2023; the net edge after costs was not statistically solid."),
    "bis_carry": ("Schmeling, Schrimpf & Todorov, Crypto carry (BIS Working Paper 1087)", "https://www.bis.org/publ/work1087.pdf",
                  "Crypto futures carry averaged over 10% a year but swings hard and predicts crashes."),
    "perp_fundamentals": ("He, Manela et al., Fundamentals of perpetual futures", "https://arxiv.org/abs/2212.06888",
                          "Perp-spot arbitrage had Sharpe ~1.8 for retail costs in 2020-22; deviations shrink ~11% a year."),
    "trend_revisited": ("The cryptocurrency trend factor revisited (2026)", "https://arxiv.org/pdf/2611.01951",
                        "The full-universe trend factor had a negative return after realistic costs; results depend on excluding assets after the fact."),
}

FAMILIES = {
    "trend": ("Long (or long/short) BTC, ETH or both when price trends up: moving average, two moving averages, breakout or past return; optional volatility target and 1x-3x leverage.",
              "tradelab/sweep.py", ["trend_revisited"]),
    "xs_momentum": ("Each week or month, buy the coins that rose most over the lookback (and short the worst), among the top 50-150 perps by volume; optional Bitcoin trend filter.",
                    "tradelab/strategies/multicoin.py", ["trend_revisited"]),
    "reversal": ("Buy the coins that fell most over the last 1-7 days and short the ones that rose most, expecting a snap-back.",
                 "tradelab/strategies/multicoin.py", []),
    "factor": ("Rank coins on a mix of momentum, low volatility, low funding and small size; buy the best and short the worst.",
               "tradelab/strategies/multicoin.py", []),
    "ml_ranker": ("Gradient-boosted trees rank coins on 11 price, volume and funding features; retrained monthly on finished weeks only.",
                  "tradelab/strategies/multicoin.py", []),
    "carry": ("Hold spot and short the same amount of perpetual when funding is high, collecting funding with little price exposure.",
              "tradelab/strategies/carry.py", ["bis_carry", "perp_fundamentals"]),
    "time_of_day": ("Hold BTC or ETH only during a fixed window of hours (and optionally only weekdays or weekends).",
                    "tradelab/sweep.py", []),
    "crash_bounce": ("Buy a coin after a one-day drop of 5-20% (forced selling) and hold 1-10 days.",
                     "tradelab/sweep.py", []),
    "new_listing": ("Buy or short coins newly listed as perpetuals, from day 1-14 after listing, for 7-60 days.",
                    "tradelab/sweep.py", []),
    "pairs": ("Trade the spread between two large coins when it moves 1.5-2.5 standard deviations from normal, betting it returns.",
              "tradelab/sweep.py", []),
    "vol_regime": ("Hold BTC or ETH only when volatility (EWMA, a simple GARCH-type model) is below its usual level, optionally only in an uptrend.",
                   "tradelab/sweep.py", []),
    "kalshi_favorites": ("Two hours before close (weather: the morning of the day), buy the side priced in a favorite band at the ask, paying Kalshi's taker fee.",
                         "tradelab/strategies/kalshi.py", ["kalshi_makers_takers", "polymarket_fl"]),
}


def _style_header(ws, row=1):
    for c in ws[row]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="1F4E78")
        c.alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = ws.cell(row=row + 1, column=1)


def _widths(ws, widths):
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def _link(cell, url, text=None):
    cell.value = text or url
    cell.hyperlink = url
    cell.font = Font(color="0563C1", underline="single")


def _txt(v):
    """Store text safely: anything starting with '=' must never become a formula."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@"):
        return "'" + v
    return v


def _num(v, pct=False):
    if v is None or (isinstance(v, float) and not np.isfinite(v)):
        return None
    return float(v)


def load_sweep():
    shards = sorted((RES / "sweep").glob("shard-*.csv"))
    if not shards:
        return pd.DataFrame()
    df = pd.concat([pd.read_csv(p) for p in shards], ignore_index=True).sort_values("id")
    df["train_total"] = (1 + df["train_cagr"]) ** (df["train_days"] / 365) - 1
    return df


def parse_holdout(md: str) -> list[dict]:
    """Read the candidate lines (and 2026 lines, if present) from SWEEP.md."""
    out, cur = [], None
    for line in md.splitlines():
        m = re.match(r"- \*\*(.+?)\*\*: 2022-24 (-?\d+)%/yr \(worst drop (-?\d+)%\), 2025 (-?\d+)%", line)
        if m:
            cur = {"strategy": m.group(1), "cagr_2022_24": int(m.group(2)) / 100, "maxdd_2022_24": int(m.group(3)) / 100,
                   "return_2025": int(m.group(4)) / 100, "return_2026": None, "maxdd_2026": None}
            out.append(cur)
            continue
        m = re.match(r"\s+- \*\*2026 holdout\*\*: (-?[\d.]+|nan)%, worst drop (-?\d+|nan)%", line)
        if m and cur is not None:
            cur["return_2026"] = None if m.group(1) == "nan" else float(m.group(1)) / 100
            cur["maxdd_2026"] = None if m.group(2) == "nan" else int(m.group(2)) / 100
        m = re.match(r"- BTC buy and hold, 2026: (-?[\d.]+)%, worst drop (-?\d+)%", line)
        if m:
            out.append({"strategy": "BTC buy and hold", "cagr_2022_24": None, "maxdd_2022_24": None, "return_2025": None,
                        "return_2026": float(m.group(1)) / 100, "maxdd_2026": int(m.group(2)) / 100})
    return out


def _holdout_summary(hold: list[dict]) -> str:
    h = {x["strategy"]: x for x in hold if x.get("return_2026") is not None}
    best = max((x for x in h.values() if x["strategy"] != "BTC buy and hold"), key=lambda x: x["return_2026"], default=None)
    btc = h.get("BTC buy and hold")
    if not best:
        return ""
    txt = (f"2026 check (January to November): the best candidate was {best['strategy']}, "
           f"{best['return_2026']*100:+.0f}% with a worst drop of {best['maxdd_2026']*100:.0f}%")
    if btc:
        txt += f", while Bitcoin returned {btc['return_2026']*100:+.0f}%"
    return txt + ". One strong year on 11 months of data is encouraging but not proof, so it goes to paper trading, not real money."


def kalshi_table():
    p = RES / "kalshi_snapshots.csv"
    if not p.exists():
        return pd.DataFrame()
    from .strategies import kalshi as KS
    s = pd.read_csv(p, parse_dates=["close_time", "snap_ts"])
    s = KS.normalize_cents(s)
    s = s[s["yes_ask"] < 100]
    rows = []
    for series, sub in [("All series", s)] + list(s.groupby("series")):
        for lo, hi in [(70, 85), (80, 92), (85, 95), (90, 97), (93, 98)]:
            ev = KS.event_level(KS.favorites_trades(sub, lo, hi))
            if len(ev) < 2:
                continue
            rows.append({"series": series, "band": f"{lo}-{hi}c", "bets": len(ev), "avg_return_per_bet": ev.mean(),
                         "win_rate": (ev > 0).mean(), "t_stat": ev.mean() / (ev.std() / np.sqrt(len(ev))),
                         "from": str(ev.index.min())[:10], "to": str(ev.index.max())[:10]})
    return pd.DataFrame(rows)


def build(out: Path):
    wb = Workbook()
    sweep = load_sweep()
    md = (RES / "SWEEP.md").read_text() if (RES / "SWEEP.md").exists() else ""
    final = "2026 holdout" in md and "**2026 holdout**" in md
    hold = parse_holdout(md)

    # --- Read me
    ws = wb.active
    ws.title = "Read me"
    n = len(sweep)
    lines = [
        ("Trading lab: every strategy tested, with results after fees", True),
        (f"Updated {datetime.now(timezone.utc):%Y-%m-%d %H:%M} UTC. Research, backtests and paper trading only: nothing here trades real money.", False),
        ("", False),
        ("Verdict so far", True),
        (f"{n:,} strategy versions were tested across {sweep['family'].nunique() if n else 0} families, plus the named strategies and Kalshi tests on other tabs.", False),
        ("No version beat luck after allowing for how many were tried. The best 2022-24 results (leveraged Bitcoin trend, up to 100% a year) all lost money in 2025.", False),
        ("Trend following was the only family that made money more often than not. Most other families lost after fees.", False),
        ("Kalshi favorites lost money when bought at the asking price with the taker fee (Mar-Dec 2025 data).", False),
        ("2026 was hidden from every test and used once, at the end, for a short list fixed in advance (see the '2026 check' tab)." if final
         else "The one-time 2026 check had not finished when this file was made.", False),
        *([(_holdout_summary(hold), False)] if final else []),
        ("", False),
        ("How to read the numbers", True),
        ("Train = 2022 to 2024, the period used to rank versions. 2025 = the confirmation year, not used for ranking. 2026 = untouched holdout.", False),
        ("CAGR = average yearly growth. Total return = growth over the whole period. Worst drop = largest fall from a peak. Sharpe = return per unit of risk, above a 4.5% Treasury-bill rate (above 1 is good, below 0 means T-bills did better).", False),
        ("All results include exchange fees (0.05% plus 0.03-0.25% slippage per trade on perpetuals) and funding payments. Taxes and withdrawal fees are not included.", False),
        ("", False),
    ]
    for i, (t, bold) in enumerate(lines, 1):
        c = ws.cell(row=i, column=1, value=t)
        c.font = Font(bold=bold, size=14 if i == 1 else 11)
        c.alignment = Alignment(wrap_text=True)
    r = len(lines) + 1
    _link(ws.cell(row=r, column=1), REPO, "Code: the trading-lab repository on GitHub")
    _link(ws.cell(row=r + 1, column=1), f"{REPO}/pull/1", "The pull request with every change and result")
    ws.column_dimensions["A"].width = 120

    # --- Families
    ws = wb.create_sheet("Families")
    hdr = ["Family", "What it does", "Versions tested", "Best 2022-24 Sharpe", "That version's 2025 Sharpe",
           "Median 2022-24 Sharpe", "Share that beat T-bills 2022-24", "Verdict", "Code", "Research"]
    ws.append(hdr)
    for fam, (desc, path, srcs) in FAMILIES.items():
        g = sweep[sweep["family"] == fam].dropna(subset=["train_sharpe"]) if n else pd.DataFrame()
        if len(g):
            b = g.sort_values("train_sharpe", ascending=False).iloc[0]
            best, val, med, share = b.train_sharpe, b.val_sharpe, g.train_sharpe.median(), (g.train_sharpe > 0).mean()
            verdict = ("Worked 2022-24 but lost in 2025" if best > 0 and val < 0 else
                       "Small edge, not distinguishable from luck" if best > 0 and val > 0 else "Did not beat T-bills")
            cnt = int((sweep["family"] == fam).sum())
        else:
            best = val = med = share = None
            cnt, verdict = None, ("Lost money at the ask after fees" if fam == "kalshi_favorites" else "")
        ws.append([fam, desc, cnt, _num(best), _num(val), _num(med), _num(share), verdict])
        row = ws.max_row
        _link(ws.cell(row=row, column=9), code(path), path.split("/")[-1])
        if srcs:
            _link(ws.cell(row=row, column=10), SOURCES[srcs[0]][1], SOURCES[srcs[0]][0][:60])
        else:
            ws.cell(row=row, column=10, value="No specific paper; a standard idea from trading practice")
        ws.cell(row=row, column=7).number_format = "0%"
        for col in (4, 5, 6):
            ws.cell(row=row, column=col).number_format = "0.00"
    _style_header(ws)
    _widths(ws, [16, 70, 10, 12, 12, 12, 12, 34, 18, 50])

    # --- All versions
    ws = wb.create_sheet("All versions")
    ws.append(["#", "Family", "Settings", "2022-24 total return", "2022-24 CAGR", "2022-24 Sharpe", "2022-24 worst drop",
               "2025 return (CAGR)", "2025 Sharpe", "Result", "Code"])
    if n:
        for rrow in sweep.itertuples():
            if pd.isna(getattr(rrow, "train_sharpe", np.nan)):
                res = "Never traded or failed"
            elif rrow.train_sharpe > 0 and rrow.val_sharpe > 0:
                res = "Beat T-bills in both periods"
            elif rrow.train_sharpe > 0:
                res = "Beat T-bills 2022-24 only"
            else:
                res = "Did not beat T-bills 2022-24"
            ws.append([int(rrow.id), rrow.family, _txt(rrow.params), _num(rrow.train_total), _num(rrow.train_cagr),
                       _num(rrow.train_sharpe), _num(rrow.train_maxdd), _num(rrow.val_cagr), _num(rrow.val_sharpe), res])
            row = ws.max_row
            _link(ws.cell(row=row, column=11), code(FAMILIES.get(rrow.family, ("", "tradelab/sweep.py", []))[1]), "code")
            for col in (4, 5, 7, 8):
                ws.cell(row=row, column=col).number_format = "0.0%"
            for col in (6, 9):
                ws.cell(row=row, column=col).number_format = "0.00"
    _style_header(ws)
    ws.auto_filter.ref = ws.dimensions
    _widths(ws, [7, 14, 80, 12, 11, 11, 12, 12, 10, 26, 8])

    # --- Named strategies (first rounds)
    ws = wb.create_sheet("Named strategies")
    ws.append(["Strategy", "Period", "CAGR", "Sharpe", "Worst drop", "Notes", "Code"])
    named = []
    jp = RES / "results-trend_carry_multicoin.json"
    if jp.exists():
        j = json.loads(jp.read_text())
        t = j.get("trend", {})
        if t:
            named.append(("A. Trend, 5 coins, lookback re-picked yearly", t["oos"], "Out-of-sample 2022-25, 0.15% per trade", "tradelab/strategies/trend.py"))
            if "ensemble" in t:
                named.append(("A2. Trend, 5 coins, no tuning (ensemble)", t["ensemble"], "0.15% per trade", "tradelab/strategies/trend.py"))
            for k, v in (t.get("stress") or {}).items():
                fee, lag = k.split("_")
                named.append((f"A2 stress: {int(fee[:-3])/100:.2f}% per trade, {'traded a day late' if lag == 'lag2' else 'traded at signal'}",
                              v, "Same years", "tradelab/strategies/trend.py"))
            named.append(("Buy and hold the same 5 coins", t["buy_hold"], "Reference", "tradelab/strategies/trend.py"))
        c = j.get("carry", {})
        if c:
            named.append(("B. Funding carry, 6 coins, threshold re-picked yearly", c["oos"], "Below T-bills", "tradelab/strategies/carry.py"))
        for k, v in (j.get("multicoin") or {}).items():
            named.append((f"{k}. Many-coin strategy", v["dev"], f"avg {v.get('avg_positions', 0):.0f} positions, turnover {v.get('annual_turnover', 0):.0f}x a year",
                          "tradelab/strategies/multicoin.py"))
    for name, s, note, path in named:
        ws.append([name, f"{s.get('start', '')} to {s.get('end', '')}", _num(s.get("cagr")), _num(s.get("sharpe")),
                   _num(s.get("max_drawdown")), note])
        row = ws.max_row
        _link(ws.cell(row=row, column=7), code(path), path.split("/")[-1])
        ws.cell(row=row, column=3).number_format = "0.0%"
        ws.cell(row=row, column=5).number_format = "0.0%"
        ws.cell(row=row, column=4).number_format = "0.00"
    _style_header(ws)
    _widths(ws, [52, 24, 10, 9, 11, 44, 16])

    # --- 2026 check
    ws = wb.create_sheet("2026 check")
    ws.append(["Candidate (fixed before 2026 was loaded)", "2022-24 CAGR", "2022-24 worst drop", "2025 return", "2026 return (holdout)", "2026 worst drop"])
    for h in hold:
        ws.append([_txt(h["strategy"]), h["cagr_2022_24"], h["maxdd_2022_24"], h["return_2025"], h["return_2026"], h["maxdd_2026"]])
        for col in range(2, 7):
            ws.cell(row=ws.max_row, column=col).number_format = "0%"
    if not final:
        ws.append(["The 2026 check has not been run yet."])
    _style_header(ws)
    _widths(ws, [80, 13, 15, 12, 18, 15])

    # --- $100 monthly
    ws = wb.create_sheet("$100 month by month")
    mp = RES / "sweep_100_dollars_monthly.csv"
    if mp.exists():
        m = pd.read_csv(mp, index_col=0)
        ws.append(["Month end"] + [_txt(c) for c in m.columns])
        for ix, rowv in m.iterrows():
            ws.append([ix] + [None if pd.isna(v) else float(v) for v in rowv.values])
            for col in range(2, len(m.columns) + 2):
                ws.cell(row=ws.max_row, column=col).number_format = '"$"#,##0'
        mret = m.pct_change()
        ws.append([])
        ws.append(["Best month"] + [_num(mret[c].max()) for c in m.columns])
        ws.append(["Worst month"] + [_num(mret[c].min()) for c in m.columns])
        for rr in (ws.max_row - 1, ws.max_row):
            for col in range(2, len(m.columns) + 2):
                ws.cell(row=rr, column=col).number_format = "+0%;-0%"
        _style_header(ws)
        _widths(ws, [11] + [26] * len(m.columns))
        for col in range(2, len(m.columns) + 2):
            ws.cell(row=1, column=col).alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[1].height = 90

    # --- Kalshi
    ws = wb.create_sheet("Kalshi")
    kt = kalshi_table()
    ws.append(["Series", "Price band bought", "Bets (events)", "Average return per bet", "Win rate", "t-stat", "From", "To"])
    for rrow in kt.itertuples():
        ws.append([rrow.series, rrow.band, int(rrow.bets), float(rrow.avg_return_per_bet), float(rrow.win_rate),
                   float(rrow.t_stat), rrow._7, rrow.to])
        ws.cell(row=ws.max_row, column=4).number_format = "+0.0%;-0.0%"
        ws.cell(row=ws.max_row, column=5).number_format = "0%"
        ws.cell(row=ws.max_row, column=6).number_format = "0.00"
    _style_header(ws)
    _widths(ws, [16, 16, 13, 18, 10, 8, 12, 12])
    kj = RES / "results-favorites_btc.json"
    if kj.exists():
        j = json.loads(kj.read_text())
        ws.append([])
        ws.append(["Kalshi daily Bitcoin contracts vs a model price (buy when the model disagrees by more than the margin)"])
        ws.cell(row=ws.max_row, column=1).font = Font(bold=True)
        if "btc_model_brier" in j:
            ws.append(["Accuracy (Brier score, lower is better)", "model (realized vol)", j["btc_model_brier"].get("model"),
                       "Kalshi price", j["btc_model_brier"].get("kalshi_mid"), "options-implied model", j.get("btc_model_brier_iv")])
        ws.append(["Model", "Margin (cents)", "Bets (events)", "Average return per bet", "Win rate", "t-stat", "From", "To"])
        for c in ws[ws.max_row]:
            c.font = Font(bold=True)
        for key, label in (("btc_model", "Spot + realized volatility"), ("btc_model_iv", "Spot + options-implied volatility (Deribit DVOL)")):
            for m, sm in (j.get(key, {}).get("all") or {}).items():
                if sm.get("events", 0) < 2:
                    continue
                ws.append([label, float(m), sm["events"], sm["mean_ret_per_bet"], sm["win_rate"], sm["t_stat"], sm["start"], sm["end"]])
                ws.cell(row=ws.max_row, column=4).number_format = "+0.0%;-0.0%"
                ws.cell(row=ws.max_row, column=5).number_format = "0%"
                ws.cell(row=ws.max_row, column=6).number_format = "0.00"

    # --- Robustness of the winner: neighbours in the sweep
    if n:
        ws = wb.create_sheet("Winner robustness")
        x = sweep[sweep["family"] == "xs_momentum"].copy()
        x["p"] = x["params"].apply(json.loads)
        for k in ("lookback", "q", "rebalance", "side", "btc_filter", "universe"):
            x[k] = x["p"].apply(lambda d, k=k: d[k])
        ls = x[(x["side"] == "long_short") & (x["btc_filter"]) & (x["rebalance"] == "ME")]
        ws.append(["Monthly long-short momentum with the BTC filter: Sharpe of every neighbouring setting. "
                   "A good strategy should look good across neighbours, not only at one setting."])
        ws.cell(row=1, column=1).font = Font(bold=True)
        r0 = 3
        for title, col in (("2022-24 Sharpe", "train_sharpe"), ("2025 Sharpe", "val_sharpe")):
            pv = ls.pivot_table(index=["universe", "q"], columns="lookback", values=col)
            ws.cell(row=r0, column=1, value=title).font = Font(bold=True)
            ws.cell(row=r0 + 1, column=1, value="coins in universe")
            ws.cell(row=r0 + 1, column=2, value="share held each side")
            for j2, lb in enumerate(pv.columns):
                ws.cell(row=r0 + 1, column=3 + j2, value=f"{lb}-day lookback").font = Font(bold=True)
            for i2, (idx, rowv) in enumerate(pv.iterrows()):
                ws.cell(row=r0 + 2 + i2, column=1, value=int(idx[0]))
                ws.cell(row=r0 + 2 + i2, column=2, value=float(idx[1])).number_format = "0%"
                for j2, v in enumerate(rowv.values):
                    c = ws.cell(row=r0 + 2 + i2, column=3 + j2, value=_num(v))
                    c.number_format = "0.00"
            r0 += len(pv) + 4
        _widths(ws, [18, 20, 16, 16, 16, 16, 16])

    # --- Sources
    ws = wb.create_sheet("Sources")
    ws.append(["Source", "What it found", "Link"])
    for title, url, finding in SOURCES.values():
        ws.append([title, finding])
        _link(ws.cell(row=ws.max_row, column=3), url)
    _style_header(ws)
    _widths(ws, [60, 90, 45])

    out.parent.mkdir(parents=True, exist_ok=True)
    wb.save(out)
    return out


def main():
    p = build(RES / "trading-lab-results.xlsx")
    print(f"wrote {p}")


if __name__ == "__main__":
    main()
