"""Write the data files behind the trading-lab dashboard page (results/dashboard/*.json).

    python -m tradelab.dashboard

Each file is {"rows": [...], "meta": [...]}: the rows the page draws and where they came from. No network needed;
it reads the saved results in results/. The page itself lives in a Claude dashboard artifact.
"""
from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from .workbook import FAMILIES, SOURCES, RES, code, load_sweep, parse_holdout, kalshi_table

OUT = RES / "dashboard"
RF = 0.045  # Treasury-bill rate used as the bar to beat

PLAIN_FAMILY = {
    "trend": "Trend following",
    "xs_momentum": "Momentum across coins",
    "reversal": "Buy the losers (reversal)",
    "factor": "Multi-factor coin ranking",
    "ml_ranker": "Machine-learning ranker",
    "carry": "Funding carry",
    "time_of_day": "Time of day",
    "crash_bounce": "Buy after a crash",
    "new_listing": "New coin listings",
    "pairs": "Pairs trading",
    "vol_regime": "Calm-market filter",
}

LEADER_KEY = 'xs_momentum {"lookback": 56, "q": 0.1, "rebalance": "ME", "side": "long_short", "btc_filter": true, "universe": 100}'

CANDIDATE_NAMES = {
    "Trend ensemble, 5 coins, 0.15% per trade": ("Trend, 5 coins (low fees)", "trend"),
    "Trend ensemble, 5 coins, 0.70% per trade": ("Trend, 5 coins (high fees)", "trend"),
    LEADER_KEY: ("Momentum long-short, top 100 coins", "xs_momentum"),
    'trend {"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": null, "long_short": false, "vol_target": null, "leverage": 1}':
        ("Bitcoin above its 200-day average", "trend"),
    'vol_regime {"asset": "BTCUSDT", "ewma_lambda": 0.97, "vol_quantile": 0.7, "with_trend": true}':
        ("Bitcoin only in calm markets", "vol_regime"),
    'factor {"factors": "low_funding", "q": 0.1, "side": "long_short"}': ("Low-funding coins long-short", "factor"),
    "BTC buy and hold": ("Bitcoin buy and hold", None),
}

LOG = [
    ("2026-12-30", "Read the latest research on crypto and prediction-market strategies",
     "Edges exist but are thin after fees; picked trend, funding carry and Kalshi favorites to test first."),
    ("2026-12-30", "Built the backtester on free exchange data, with fees, slippage and funding",
     "Runs on GitHub so it needs nothing from you; tests check it never peeks at future prices."),
    ("2026-12-30", "Tested trend following on 5 big coins",
     "About 17-23% a year in 2022-25 with a worst drop near 20%; still positive with high fees."),
    ("2026-12-30", "Tested funding carry", "About 2% a year, below Treasury bills, so dropped."),
    ("2026-12-31", "Tested strategies across the top 150 coins, plus a machine-learning ranker",
     "Only the multi-factor ranking made money; the ML ranker lost after fees."),
    ("2026-12-31", "Swept 2,527 strategy versions, ranked on 2022-24 and checked on 2025",
     "None beat luck once corrected for how many were tried; the best 2022-24 versions all lost in 2025."),
    ("2026-12-31", "Opened the sealed 2026 data once, for 6 candidates picked in advance",
     "Momentum long-short made +34% while Bitcoin fell 32%; the rest were flat or lost."),
    ("2026-12-31", "Tested Kalshi favorites and Kalshi Bitcoin contracts against spot and options prices",
     "Every Kalshi test lost money after fees; Kalshi's own prices were as accurate as the models."),
    ("2026-12-31", "Started paper trading the momentum strategy with a pretend $100",
     "Updates daily on GitHub from Jan 1, 2027. No real money."),
]


def _f(v):
    if v is None:
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return round(v, 4) if math.isfinite(v) else None


def plain_settings(family: str, p: dict) -> str:
    g = p.get
    if family == "trend":
        sig = {"sma": f"price above its {g('a')}-day average", "dual_sma": f"{g('a')}-day average above {g('b')}-day",
               "breakout": f"new {g('a')}-day high", "tsmom": f"up over the last {g('a')} days"}.get(g("signal"), g("signal"))
        s = f"{str(g('asset', '')).replace('USDT', '')}: {sig}"
        if g("long_short"):
            s += ", short otherwise"
        if g("vol_target"):
            s += f", aim for {int(g('vol_target') * 100)}% volatility"
        if g("leverage", 1) != 1:
            s += f", {g('leverage')}x leverage"
        return s
    if family == "xs_momentum":
        s = f"Top {g('universe')} coins, {g('lookback')}-day rise, {'long best and short worst' if g('side') == 'long_short' else 'long best only'} {int(g('q') * 100)}%"
        s += ", monthly" if g("rebalance") == "ME" else ", weekly"
        return s + (", only when Bitcoin trends up" if g("btc_filter") else "")
    if family == "reversal":
        return f"Top {g('universe', 150)} coins, buy the {round(g('q', 0.1) * 100)}% that fell most over {g('lookback')} days, short the risers"
    if family == "factor":
        side = "long best and short worst" if g("side") == "long_short" else "long best only"
        return f"Rank on {str(g('factors')).replace('_', ' ').replace('+', ' + ')}, {side} {round(g('q', 0.1) * 100)}%"
    if family == "carry":
        return f"{str(g('asset', '')).replace('USDT', '')}: enter when yearly funding is above {round(g('entry', 0) * 100)}%"
    if family == "time_of_day":
        days = {"all": "every day", "weekdays": "weekdays", "weekends": "weekends"}.get(g("days"), g("days"))
        return f"{str(g('asset', '')).replace('USDT', '')}: hold {g('hours')} hours from {g('start_hour_utc')}:00 UTC, {days}"
    if family == "crash_bounce":
        scope = str(g("scope", "")).replace("USDT", "").replace("top", "top ")
        return f"{scope}: buy after a {round(g('drop', 0) * 100)}% one-day drop{' vs Bitcoin' if g('relative_to_btc') else ''}, hold {g('hold_days')} days"
    if family == "new_listing":
        return f"{'Buy' if g('side') == 'long' else 'Short'} new listings from day {g('enter_after_days')}, hold {g('hold_days')} days"
    if family == "pairs":
        return f"{g('lookback')}-day spread, enter at {g('z_entry')} and exit at {g('z_exit')} standard deviations"
    if family == "ml_ranker":
        return f"{'Long best and short worst' if g('side') == 'long_short' else 'Long best only'} {round(g('q', 0) * 100)}%"
    if family == "vol_regime":
        return f"{str(g('asset', '')).replace('USDT', '')}: hold when volatility is below its {int(g('vol_quantile', 0) * 100)}th percentile" + (", and trending up" if g("with_trend") else "")
    return ", ".join(f"{k} {v}" for k, v in p.items())


def verdict(train_cagr, val_cagr) -> str:
    if train_cagr is None or not train_cagr > RF:
        return "Lost to T-bills 2022-24"
    if val_cagr is not None and val_cagr > RF:
        return "Beat T-bills both periods"
    return "Beat T-bills 2022-24 only"


def write(name: str, rows: list, extra_meta: list | None = None):
    OUT.mkdir(parents=True, exist_ok=True)
    meta = [{"label": "dashboard.py", "value": Path(__file__).read_text(), "type": "code", "lang": "python"},
            {"label": "Built", "value": datetime.now(timezone.utc).isoformat(timespec="seconds")}] + (extra_meta or [])
    (OUT / f"{name}.json").write_text(json.dumps({"rows": rows, "meta": meta}, allow_nan=False))
    print(f"{name}: {len(rows)} rows")


def build():
    sweep = load_sweep()
    md = (RES / "SWEEP.md").read_text() if (RES / "SWEEP.md").exists() else ""
    hold = parse_holdout(md)

    # Candidates checked on 2026
    rows = []
    for h in hold:
        name, fam = CANDIDATE_NAMES.get(h["strategy"], (h["strategy"], None))
        rows.append({"strategy": name, "family": PLAIN_FAMILY.get(fam, "Benchmark"), "is_leader": h["strategy"] == LEADER_KEY,
                     "yearly_2022_24": _f(h["cagr_2022_24"]), "worst_drop_2022_24": _f(h["maxdd_2022_24"]),
                     "return_2025": _f(h["return_2025"]), "return_2026": _f(h["return_2026"]),
                     "worst_drop_2026": _f(h["maxdd_2026"])})
    write("finalists", rows, [{"label": "Input", "value": "results/SWEEP.md"}])

    # $100 month by month
    m = pd.read_csv(RES / "sweep_100_dollars_monthly.csv")
    cols = {"BTC buy and hold": "bitcoin", LEADER_KEY: "momentum", "Trend ensemble, 5 coins, 0.15% per trade": "trend"}
    for k, v in CANDIDATE_NAMES.items():
        if k in m.columns and k not in cols:
            cols[k] = v[0]
    g = m.rename(columns={"open_time": "month", **cols})[["month", "bitcoin", "momentum", "trend"]]
    write("growth", [{k: (_f(v) if k != "month" else v) for k, v in r.items()} for r in g.to_dict("records")],
          [{"label": "Input", "value": "results/sweep_100_dollars_monthly.csv"}])

    # Every version tried
    vrows = []
    for r in sweep.to_dict("records"):
        p = json.loads(r["params"]) if isinstance(r["params"], str) else {}
        fam = r["family"]
        vrows.append({"id": int(r["id"]), "family": PLAIN_FAMILY.get(fam, fam), "settings": plain_settings(fam, p),
                      "yearly_2022_24": _f(r["train_cagr"]), "worst_drop_2022_24": _f(r["train_maxdd"]),
                      "return_2025": _f(r["val_cagr"]), "risk_adjusted": _f(r["train_sharpe"]),
                      "verdict": verdict(_f(r["train_cagr"]), _f(r["val_cagr"]))})
    write("variants", vrows, [{"label": "Input", "value": "results/sweep/shard-*.csv"}])

    # Families
    frows = []
    for fam, sub in sweep.groupby("family"):
        what, path, srcs = FAMILIES.get(fam, ("", "tradelab/sweep.py", []))
        frows.append({"family": PLAIN_FAMILY.get(fam, fam), "what_it_does": what, "versions": int(len(sub)),
                      "share_beat_tbills": _f((sub["train_cagr"] > RF).mean()),
                      "share_beat_both": _f(((sub["train_cagr"] > RF) & (sub["val_cagr"] > RF)).mean()),
                      "best_yearly_2022_24": _f(sub["train_cagr"].max()),
                      "median_2025": _f(sub["val_cagr"].median()),
                      "code": code(path),
                      "research": SOURCES[srcs[0]][1] if srcs else None,
                      "research_title": SOURCES[srcs[0]][0] if srcs else None})
    frows.sort(key=lambda r: -(r["share_beat_tbills"] or 0))
    write("families", frows)

    # Kalshi
    krows = []
    kt = kalshi_table()
    if len(kt):
        for r in kt[kt["series"] == "All series"].to_dict("records"):
            krows.append({"test": f"Buy favorites priced {r['band']}", "bets": int(r["bets"]),
                          "avg_return_per_bet": _f(r["avg_return_per_bet"]), "win_rate": _f(r["win_rate"])})
    res = json.loads((RES / "results-favorites_btc.json").read_text())
    for key, label in [("btc_model", "Bitcoin contracts vs a spot-volatility model"),
                       ("btc_model_iv", "Bitcoin contracts vs options-implied volatility")]:
        t = (res.get(key) or {}).get("test") or {}
        if t:
            krows.append({"test": label + " (test half)", "bets": int(t.get("events", 0)),
                          "avg_return_per_bet": _f(t.get("mean_ret_per_bet")), "win_rate": _f(t.get("win_rate"))})
    write("kalshi", krows, [{"label": "Input", "value": "results/kalshi_snapshots.csv, results/results-favorites_btc.json"}])

    write("log", [{"date": d, "step": s, "finding": f} for d, s, f in LOG])

    # Paper trading
    eq = RES / "paper" / "equity.csv"
    prow = []
    if eq.exists():
        e = pd.read_csv(eq)
        prow = [{k: (_f(v) if k != "date" else str(v)) for k, v in r.items()} for r in e.to_dict("records")]
    write("paper", prow, [{"label": "Input", "value": "results/paper/equity.csv"}])


if __name__ == "__main__":
    build()
