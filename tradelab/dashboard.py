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
     "Momentum long-short made +34% while Bitcoin fell 32%; the rest were flat or lost. (Corrected in round 10: that +34% was wrong.)"),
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

    build_round2()
    build_checklist()

    # Paper trading
    eq = RES / "paper" / "equity.csv"
    prow = []
    if eq.exists():
        e = pd.read_csv(eq)
        equ = RES / "paper" / "equity_us.csv"
        if equ.exists():
            e = e.merge(pd.read_csv(equ), on="date", how="outer")
        ede = RES / "paper" / "equity_edges.csv"
        if ede.exists():
            e = e.merge(pd.read_csv(ede), on="date", how="outer")
        for extra in ("equity_trend.csv", "equity_options.csv"):
            if (RES / "paper" / extra).exists():
                e = e.merge(pd.read_csv(RES / "paper" / extra).assign(date=lambda x: x["date"].astype(str).str[:10]), on="date", how="outer")
        prow = [{k: (_f(v) if k != "date" else str(v)) for k, v in r.items()} for r in e.to_dict("records")]
    write("paper", prow, [{"label": "Input", "value": "results/paper/equity.csv"}])


R2_FAMILY = {
    "signal_rule": ("One signal, one coin", "Hold Bitcoin or Ether only while one signal (sentiment, positioning, on-chain, macro) is high or low."),
    "momentum_filter": ("Momentum, switched by a signal", "Run the momentum leader only while a signal says conditions are good."),
    "momentum_leader": ("Momentum leader (reference)", "The strategy that passed the 2026 test, unchanged."),
    "signal_model": ("All signals in one model", "A model retrained monthly on all signals decides when to hold Bitcoin or Ether."),
    "evolved_rule": ("Evolved rules", "Rules of up to three signal conditions, bred and mutated over 18 generations, scored on 2022, 2023 and 2024 separately."),
    "basis_carry": ("Spot vs futures (cash and carry)", "Buy the coin and short its quarterly future when the future trades at a premium; collect the gap at expiry."),
    "hedge": ("Crash protection", "Momentum leader plus Bitcoin puts (priced from options volatility) or a Bitcoin futures short."),
    "us_momentum": ("US-tradable momentum", "The momentum idea using only coins on Coinbase and US perps, at US fees."),
}


def build_round2():
    r2 = RES / "round2"
    v = r2 / "variants.csv"
    lessons = [
        {"round": 1, "date": "2026-12-31", "tried": "2,527 versions in 11 families, price data only",
         "learned": "Single-coin price rules rarely survived 2025; monthly long-short momentum across coins was the only one to pass the sealed 2026 test.",
         "next": "Add non-price signals, test them as filters on momentum, breed rules that must work in each year, and try basis trades and crash protection."},
    ]
    lc = RES / "lean" / "comparison.csv"
    if lc.exists():
        write("lean", [{k: (_f(v) if k != "period" else v) for k, v in r.items()} for r in pd.read_csv(lc).to_dict("records")])
    if not v.exists():
        write("rounds", lessons)
        return
    df = pd.read_csv(v)
    fam_rows = []
    for fam, g in df.groupby("family"):
        name, what = R2_FAMILY.get(fam, (fam, ""))
        fam_rows.append({"family": name, "what_it_does": what, "versions": int(len(g)),
                         "share_beat_both": _f(((g.train_cagr > RF) & (g.val_cagr > RF)).mean()),
                         "best_yearly_2022_24": _f(g.train_cagr.max()), "median_2025": _f(g.val_cagr.median()),
                         "best_2025": _f(g.val_cagr.max())})
    write("round2_families", fam_rows)
    sig = r2 / "signals.csv"
    if sig.exists():
        sg = pd.read_csv(sig)
        write("signals", [{"signal": r["what"], "verdict": r["verdict"], "model_improvement": _f(r["model_improvement"]),
                           "momentum_filter_gain": _f(r["momentum_filter_gain"]),
                           "rules_beating_tbills_both": int(r["rules_beating_tbills_both"]), "rules": int(r["rules"]),
                           "days_of_data": int(r["days_of_data"])} for r in sg.to_dict("records")])
    lead = df[df.family == "momentum_leader"].iloc[0]
    h = df[df.family.isin(["hedge", "momentum_leader"])].copy()
    hrows = []
    for r in h.to_dict("records"):
        p = json.loads(r["params"])
        if not p:
            label = "No protection (momentum leader)"
        elif p["hedge"] == "bitcoin_put":
            label = f"Bitcoin puts on {int(p['size'] * 100)}% of the account, strike {int(p['strike_vs_spot'] * 100)}% of price"
        else:
            label = f"Bitcoin futures short, {int(p['size'] * 100)}% of the account" + (", only in downtrends" if p["only_in_downtrend"] else "")
        hrows.append({"protection": label, "yearly_2022_24": _f(r["train_cagr"]), "worst_drop_2022_24": _f(r["train_maxdd"]),
                      "return_2025": _f(r["val_cagr"]), "worst_drop_2025": _f(r["val_maxdd"])})
    write("hedges", hrows)
    urows = []
    for r in df[df.family == "us_momentum"].to_dict("records"):
        p = json.loads(r["params"])
        urows.append({"version": f"{'Long only' if p['side'] == 'long_only' else 'Long + short BTC/ETH/SOL/XRP perps'}, top {p['universe']} Coinbase coins, {p['spot_fee_pct']:.2f}% per trade",
                      "yearly_2022_24": _f(r["train_cagr"]), "worst_drop_2022_24": _f(r["train_maxdd"]),
                      "return_2025": _f(r["val_cagr"]), "worst_drop_2025": _f(r["val_maxdd"])})
    urows.append({"version": "Global version: top 100 Binance perps, long and short (not available to US residents)",
                  "yearly_2022_24": _f(lead["train_cagr"]), "worst_drop_2022_24": _f(lead["train_maxdd"]),
                  "return_2025": _f(lead["val_cagr"]), "worst_drop_2025": _f(lead["val_maxdd"])})
    write("us_versions", urows)
    yb = r2 / "yield_baselines.csv"
    if yb.exists():
        write("yields", [{"baseline": r["baseline"], "yearly_2022_24": _f(r["yearly_2022_24"]), "return_2025": _f(r["return_2025"])}
                         for r in pd.read_csv(yb).to_dict("records")])
    best = df[df.family != "momentum_leader"].sort_values("train_sharpe", ascending=False)
    both = df[(df.train_cagr > RF) & (df.val_cagr > RF) & (df.family != "momentum_leader")]
    sig_good = []
    if sig.exists():
        sig_good = [r["what"] for r in pd.read_csv(sig).to_dict("records") if r["verdict"] == "Adds some value"]
    lessons.append({"round": 2, "date": "2026-12-31", "tried": f"{len(df):,} versions: 15 signals, evolved rules, basis trades, crash protection, US-tradable momentum",
                    "learned": (f"{len(both):,} versions beat T-bills in both 2022-24 and 2025. "
                                + (f"Signals that added some value: {', '.join(sig_good[:4])}." if sig_good else "No signal clearly added value.")
                                + f" Best deflated probability {df['deflated_sharpe_prob'].max():.2f} after {ROUND1_TRIALS + len(df):,} total tries."),
                    "next": "One-time 2026 check of the 3 candidates fixed by rule; then breed the next round from what passed."})
    ho = r2 / "holdout_2026.csv"
    if ho.exists():
        h = pd.read_csv(ho)
        c = h[h.family != "benchmark"]
        eth = h.loc[h.params == "ETH buy and hold", "return_2026"]
        lessons[-1]["learned"] += (f" The 3 evolved Ether rules then lost in the sealed 2026 test ({c.return_2026.min():+.0%} to {c.return_2026.max():+.0%}"
                                   + (f", vs Ether {eth.iloc[0]:+.0%}" if len(eth) else "") + "), and more at US fees. "
                                   "The US-tradable momentum version failed too: its edge came from shorting weak small coins, which US residents can't do.")
        lessons[-1]["next"] = ("Round 3 only tests what a US resident can trade: Bitcoin and Ether trend with few trades and limit orders, "
                               "long-short among the 4 US perps for larger accounts, and spot-vs-futures trades on US venues.")
    r3 = RES / "round3" / "variants.csv"
    if r3.exists():
        v3 = pd.read_csv(r3)
        both = v3[(v3.train_cagr > RF) & (v3.val_cagr > RF)]
        btc = v3[v3.params.str.contains("BTCUSDT") & (v3.family == "us_spot_trend")]
        nul = RES / "round3" / "random_null.json"
        nj = json.loads(nul.read_text()) if nul.exists() else {}
        lessons.append({"round": 3, "date": "2026-12-31", "tried": f"{len(v3)} US-tradable versions, plus luck checks on the leader",
                        "learned": ((f"{len(both)} US-tradable versions beat" if len(both) else f"None of the {len(v3)} US-tradable versions beat") + " T-bills in both 2022-24 and 2025. Bitcoin spot trend made "
                                    f"{btc.train_cagr.min():.0%} to {btc.train_cagr.max():.0%} a year in 2022-24 but lost in 2025; long-short among "
                                    "the coins with US futures was weak. The Binance leader passed the luck checks: it made money from every "
                                    "rebalance day tried" + (f", and only {nj.get('share_random_beating_leader_2026', 0):.0%} of 500 random portfolios "
                                    "beat it in 2026" if nj else "") + "."),
                        "next": "Keep paper trading both versions from Jan 1; look for US routes to the leader's short side as US futures listings grow."})
        rows = []
        st = RES / "round3" / "staggered.csv"
        if st.exists():
            for r in pd.read_csv(st).to_dict("records"):
                rows.append({"check": f"Rebalance on {r['version']}" if r["version"] != "4 tranches" else "Average of the 4 rebalance days",
                             "return_2022_25": _f(r["return_2022_25"]), "return_2026": _f(r["return_2026"])})
        if nj:
            rows.append({"check": "Typical random portfolio built the same way", "return_2022_25": _f(nj["random_median_2022_25"]),
                         "return_2026": _f(nj["random_median_2026"])})
        write("leader_checks", rows)
    d4 = build_round4()
    if d4 is not None:
        both = d4[(d4.train_cagr > RF) & (d4.val_cagr > RF)]
        nov = d4[d4.family == "novel"]
        wide = d4[d4.family == "wide"]
        tj = RES / "round4" / "trend_2025.json"
        t = json.loads(tj.read_text()) if tj.exists() else {}
        learned = (f"{len(both):,} of {len(d4):,} US-tradable versions beat T-bills in both 2022-24 and 2025. "
                   f"Wide Coinbase baskets made at best {wide.train_cagr.max():.0%} a year in 2022-24 and at best {wide.val_cagr.max():+.0%} in 2025. "
                   f"Our new strong-coins-minus-Bitcoin design lost {-nov.train_cagr.max():.0%} a year or more in 2022-24: the coins that beat Bitcoin kept crashing afterwards.")
        if t.get("2025"):
            x = t["2025"]
            learned += (f" Bitcoin trend lost {-x['strategy_return']:.0%} in 2025 because Bitcoin moved sideways (the least straight of the four years), "
                        f"so it was in half the time, kept buying after rises and selling after dips, and switching cost about {x['switching_cost']:.0%}.")
        ho = RES / "round4" / "holdout_2026.csv"
        nxt = "One-time 2026 check of the candidates fixed by rule, with random-pick and rebalance-day luck checks."
        if ho.exists():
            h = pd.read_csv(ho)
            learned += f" In the sealed 2026 test the {len(h)} candidates returned {h.return_2026.min():+.0%} to {h.return_2026.max():+.0%}."
            nxt = ("None held up, so nothing new goes to paper trading. The only US results that beat T-bills over 2022-24 and again in 2025 are "
                   "the low-risk hedged trades (staked Ether or Bitcoin with a US futures short, 5-9% a year), which still need their own 2026 check.")
            hg = RES / "round4" / "hedged_2026.csv"
            if hg.exists():
                hh = pd.read_csv(hg)
                tb = float(hh.loc[hh.kind == "baseline", "return_2026"].iloc[0])
                us = hh[(hh.kind == "us_carry") & (hh.funding_source == "coinbase_us")]
                bn = hh[(hh.kind == "us_carry") & (hh.funding_source == "binance")]
                learned += (f" The hedged trades' own 2026 test: {us.return_2026.min():.0%} to {us.return_2026.max():.0%} using Coinbase's US futures "
                            f"(funding estimated from their premium), but {bn.return_2026.min():.0%} to {bn.return_2026.max():.0%} using Binance's rates, "
                            f"against {tb:.1%} for T-bills.")
                nxt = ("Whether the hedged trades beat T-bills depends on the funding Coinbase's US futures really pay, which Coinbase doesn't publish; "
                       "paper trading the staked-Ether version would show it.")
        lessons.append({"round": 4, "date": "2026-12-31", "tried": f"{len(d4):,} US-tradable versions: evolved strategies, wide baskets, ETF options, yield, and a new design",
                        "learned": learned, "next": nxt})
    r5 = build_round5()
    if r5 is not None:
        d5, h5 = r5
        hit = d5[(d5.train_cagr >= 0.2) & (d5.val_cagr >= 0.2)]
        learned = (f"{len(hit)} of {len(d5)} versions made 20%+ a year in both 2022-24 and 2025, all of them monthly switching between "
                   "assets that included Bitcoin. Leveraged stock trend made at most "
                   f"{d5[d5.family == 'stock_trend'].train_cagr.max():.0%} a year in 2022-24; leveraged Bitcoin trend lost in 2025.")
        nxt = "One-time 2026 check of the 5 candidates fixed by rule, with random-timing and neighbouring-setting checks."
        if len(h5):
            c = h5[h5.family != "benchmark"]
            learned += (f" In the sealed 2026 test the {len(c)} candidates returned {c.return_2026.min():+.0%} to {c.return_2026.max():+.0%}: "
                        "the versions with Bitcoin lost as Bitcoin fell, and the best was monthly switching between Nasdaq, S&P, gold and Treasuries.")
            nxt = "Paper trade the stock, gold and Treasury switching from Jan 1, if you want it, beside the others."
        sl = RES / "round5" / "luck_dual_momentum.csv"
        if sl.exists():
            L = pd.read_csv(sl)
            b = L.iloc[0]
            q = L[L.check == "benchmark: QQQ buy and hold"].iloc[0]
            lb = L[L.check.str.contains("lookback")]
            learned += (f" Luck checks on the switching, with dividends and history back to 2005: {b.per_year_2005_21:.0%} a year over 2005-21 "
                        f"(Nasdaq {q.per_year_2005_21:.0%}); with 1 to 12 month lookbacks {lb.per_year_2005_26.min():.0%} to "
                        f"{lb.per_year_2005_26.max():.0%} a year over 2005-26, so the 4-month setting was the lucky one.")
            nxt = "Test Codex's ideas as fixed rules (round 6)."
        lessons.append({"round": 5, "date": "2026-12-31", "tried": f"{len(d5)} versions aimed at 20% a year: stock ETF trend at 1-3x, Bitcoin at 1-2x, monthly switching, mixes",
                        "learned": learned, "next": nxt})
    r6 = build_round6()
    if r6 is not None:
        ok = r6[r6.get("passes", pd.Series(False, index=r6.index)).fillna(False).astype(bool)]
        tested = r6[r6.get("per_year_2018_26").notna()] if "per_year_2018_26" in r6 else r6.iloc[0:0]
        learned = (f"{len(tested)} of Codex's ideas could be tested; {len(ok)} passed every check (beat T-bills by 3 points a year "
                   "at taker fees, beat holding the coin the same share of the time, worst drop under 30%, and beat T-bills in two of "
                   "2022-24, 2025 and 2026).")
        if len(tested):
            best = tested.sort_values("stressed_per_year_2018_26", ascending=False).iloc[0]
            learned += (f" Best at taker fees: {best.idea[2:].strip()}, {best.stressed_per_year_2018_26:.0%} a year over 2018-26, "
                        f"but with a {abs(best.worst_drop_stressed):.0%} worst drop and only {int(best.entries)} entries.")
        nxt = ("Paper trade the ones that passed." if len(ok) else
               "Nothing new goes to paper trading; the hedged staked Ether and momentum paper trades start Jan 1, 2027.")
        lessons.append({"round": 6, "date": "2026-12-31", "tried": "Codex's ideas, one fixed rule each, no tuning",
                        "learned": learned, "next": nxt})
    r7 = build_round7()
    if r7 is not None:
        ok = r7[r7.held_up.astype(bool)]
        best = r7.sort_values("per_year_2022_25", ascending=False).iloc[0]
        fast = r7[r7.strategy.str.contains("hourly|4-hour")]
        learned = (f"{len(r7)} versions of {r7.strategy.nunique()} strategies from public GitHub repos; {len(ok)} held up. "
                   f"The hourly and 4-hour crypto bots lost {abs(fast.per_year_2022_25.median()):.0%} a year (median) after Coinbase's "
                   "0.60% a trade. Best over 2022-25: " + f"{best.strategy} on {best.market.replace('Coinbase ', '')}, "
                   f"{best.per_year_2022_25:.0%} a year, but it failed the earlier-years check.")
        lessons.append({"round": 7, "date": "2026-12-31", "tried": "The best-known strategies from public GitHub repos (awesome-systematic-trading, quant-trading, freqtrade, Jesse), repo defaults, US costs",
                        "learned": learned, "next": "Round 8: volatility-selling with a VIX filter, the overnight stock effect, and volatility-managed leverage."})
    r8f = RES / "round8" / "ideas.csv"
    if r8f.exists():
        r8 = pd.read_csv(r8f)
        write("round8_ideas", [{"strategy": r["strategy"], "per_year_2022_24": _f(r["per_year_2022_24"]), "per_year_2025": _f(r["per_year_2025"]),
                                "per_year_early": _f(r["per_year_early"]), "early_period": r["early_period"],
                                "matched_per_year_early": _f(r["matched_per_year_early"]), "worst_drop_2022_25": _f(r["worst_drop_2022_25"]),
                                "verdict": "Held up" if r["held_up"] else "Failed"} for r in r8.to_dict("records")])
        best = r8.sort_values("per_year_2022_25", ascending=False).iloc[0]
        lessons.append({"round": 8, "date": "2026-12-31", "tried": "Selling volatility in calm markets (SVXY), holding stocks overnight only, and volatility-managed leverage on SPY and QQQ: 12 versions from published papers",
                        "learned": (f"{int(r8.held_up.sum())} held up. Best over 2022-25: {best.strategy}, {best.per_year_2022_25:.0%} a year, "
                                    f"but in {best.early_period} it made {best.per_year_early:.0%} a year against {best.matched_per_year_early:.0%} for "
                                    "simply holding the same fund at the same average leverage."),
                        "next": "Round 9: long-short momentum among the coins with Coinbase US futures, the US version of the one strategy that held up."})
    r9f = RES / "round9" / "ideas.csv"
    if r9f.exists():
        r9 = pd.read_csv(r9f)
        bs = RES / "round9" / "brainstorm.csv"
        if bs.exists():
            write("round9_brainstorm", pd.read_csv(bs).fillna("").to_dict("records"))
        t = r9[r9.per_year_early.notna()]
        write("round9_tests", [{"strategy": r["strategy"], "time_in_market": _f(r["time_in_market"]), "per_year_early": _f(r["per_year_early"]),
                                "matched_early": _f(r["matched_early"]), "per_year_2022_24": _f(r["per_year_2022_24"]),
                                "per_year_2025": _f(r["per_year_2025"]), "per_year_2026": _f(r["per_year_2026"]),
                                "verdict": "Held up" if r["held_up"] else ("Cleared 2005-21 only" if r["clears_early"] else "Failed")}
                               for r in t.to_dict("records")])
        ok = t[t.held_up.astype(bool)]
        learned = (f"28 ideas written down, {len(t)} tested, picked on 2005-21 and checked on 2022-26. {len(ok)} held up: "
                   + "; ".join(f"{r.strategy} ({r.per_year_early:.0%} a year in 2005-21, {r.per_year_2022_24:.0%} in 2022-24, {r.per_year_2025:.0%} in 2025)"
                               for r in ok.itertuples())
                   + ". They're real but small, because they hold stocks only a fifth of the time; even combined at 3x they make far less than 20%.")
        ff = RES / "friend" / "friend.csv"
        if ff.exists():
            fr = pd.read_csv(ff)
            write("friend", [{"strategy": r["strategy"], "family": str(r["family"])[2:] if str(r["family"])[:2] in ("A ", "B ", "C ") else r["family"],
                              "return_2026": _f(r.get("return_2026")), "worst_drop_2026": _f(r.get("worst_drop_2026")),
                              "per_year_2022_24": _f(r.get("per_year_2022_24")), "return_2025": _f(r.get("return_2025"))}
                             for r in fr.head(25).to_dict("records")])
            a = fr[fr.family.str.startswith("A")]
            best = fr[fr.family != "benchmark"].iloc[0]
            learned += (f" Your friend's +30%: none of {len(a)} long-only rotations across Coinbase's coins made more than "
                        f"{a.return_2026.max():.0%} in 2026; the best US-tradable version found was {best.strategy}, {best.return_2026:+.0%}.")
        lessons.append({"round": 9, "date": "2026-12-31", "tried": "A structured brainstorm (forced trading at known times, prices that must agree, working back from failures) and a reverse-engineering of a +30% 2026",
                        "learned": learned, "next": "Paper trade the two small edges that held up; more needs prediction markets, shorting with more Coinbase futures history, or paid stock data."})
    build_rounds10to13(lessons)
    build_forward(lessons)
    write("rounds", lessons)


TRIES_21 = 13700  # every version tried in rounds 1 to 21

PAPER_GOALS = [
    {"account": "Kalshi resting orders, $20,000", "must_show": "At least $21,000 if everything were sold at once, up in at least 6 of its 8 weeks, and no single event behind more than a quarter of the gain",
     "by": "March 1, 2027", "stop": "It falls below $19,000, or Kalshi changes or ends the program", "then": "Worth a small real try, until the program ends on June 1, 2027. It can never show several years."},
    {"account": "The candidate: trend plus Bitcoin option sales", "must_show": "20% a year or more on average after costs over two years, with a worst drop under 30%. At one year, January 1, 2028, at least 10% ahead",
     "by": "January 1, 2029", "stop": "It falls 30% from its high; its worst tested drop was 25%", "then": "Good evidence, still with no limit on a crash loss. At its tested pace the strict luck count on 2018 onward would only pass around mid 2030."},
    {"account": "The variant with a smaller trend part", "must_show": "The same as the candidate", "by": "January 1, 2029", "stop": "It falls 25% from its high; its worst tested drop was 19%",
     "then": "It counts on its own only from January 1, 2027, because its size was picked after the fact."},
    {"account": "The 369 strategies of round 20", "must_show": "Each one: 20% a year after costs, beyond what Bitcoin and US stocks explain and too big for luck among all of them, both halves of 2027 up, worst drop under 35%",
     "by": "January 1, 2028", "stop": "Nothing is dropped early", "then": "A find worth a small real try. The 10 nearest misses get a second test on 2028 alone."},
    {"account": "Kalshi payment times, $1,500", "must_show": "At least $1,575 after every cost, which is a pace of about 20% a year, from 30 trades or more, and still a gain without its 3 best trades",
     "by": "April 2, 2027", "stop": "It falls below $1,425, its last 30 trades lose money on average, or Kalshi changes how the payment works",
     "then": "Worth a small real try. It would still be less than a year old, so it can't count as proven."},
    {"account": "Kalshi payment times plus the Bitcoin and Ether trend, $1,500", "must_show": "20% a year or more after every cost, with a worst drop under 35%", "by": "January 2, 2028",
     "stop": "It falls 35% from its high; the trend's worst tested drop was 33%", "then": "The $1,500 version of this whole search would have one good year on fresh prices."},
    {"account": "Kalshi price contracts and crypto in one book, $1,500", "must_show": "At least $1,800 after every cost, a worst drop under 35%, and at least $150 more than the trend alone over the same days, from contracts on 6 or more end dates",
     "by": "January 2, 2028", "stop": "It falls 35% from its high, or the sold contracts have lost money once 20 have ended",
     "then": "One good year on fresh prices for the one strategy that uses both. Most of its contracts end on the same day, December 31, 2027, so a second year would still be needed."}]


def _small22(cols):
    """Round 22's correction: the trend's longs as fund shares, which pay no futures funding."""
    f = RES / "round22" / "small.csv"
    d = pd.read_csv(f).set_index("rule") if f.exists() else pd.DataFrame()
    names = {"longs as fund shares, shorts in Kalshi's small futures": "Fund shares for longs, Kalshi for shorts", "the same, no interest at all": "The same, if idle money earns nothing"}
    return [{"version": v, **{c: _f(d.loc[k, c]) for c in cols if c in d}, "2018_21": _f((1 + d.loc[k, ["y2018", "y2019", "y2020", "y2021"]]).prod() ** 0.25 - 1), "worst_drop": _f(d.loc[k, "drop_in_a_year"]), "worst_drop_usd": round(float(d.loc[k, "drop_in_a_year_usd"]))}
            for k, v in names.items() if k in d.index]


def build_round22(lessons):
    """Round 22: the candidate on a real $12,000 account."""
    f = RES / "round22" / "real.csv"
    if not f.exists():
        return
    d, a = pd.read_csv(f).set_index("rule"), pd.read_csv(RES / "round22" / "any_month.csv").set_index("rule")
    names = {"longs held as fund shares instead": "The candidate, $12,000", "THE CANDIDATE on a real $12,000 account: futures both ways": "Longs in futures instead of fund shares", "options sold on Wednesdays": "Longs in futures, options sold on Wednesdays",
             "options sold on Fridays": "Longs in futures, options sold on Fridays", "options sold 6% under the traded price": "Longs in futures, options sold 6% under the traded price", "the trend alone, longs as fund shares": "The trend alone", "the option sales alone": "The option sales alone",
             "twice the money, $24,000": "Longs in futures, $24,000 account", "half the money, $6,000": "Longs in futures, $6,000 account"}
    write("candidate_real", [{"version": v, **{c: _f(d.loc[k, c]) for c in ("2022_24", "y2022", "y2023", "y2024", "2025", "2026", "2022_26")}, "worst_drop": _f(d.loc[k, "drop_in_a_year"]), "worst_drop_usd": round(float(d.loc[k, "drop_in_a_year_usd"])), "lucky": round(float(d.loc[k, "expected_lucky"]), 1)}
                             for k, v in names.items()])
    b, c = d.loc["longs held as fund shares instead"], d.loc["THE CANDIDATE on a real $12,000 account: futures both ways"]
    w = a.loc["longs held as fund shares instead"]
    lessons.append({"round": 22, "date": "2027-01-02", "tried": "The candidate again on a real $12,000 account: whole contracts, funding on every futures position, and interest only on cash that really earns it",
                    "learned": f"It mostly holds if the long side is fund shares, which pay no funding: {b['2022_26']:.0%} a year from 2022 to 2026 instead of the 25% first reported, with a worst drop within a year of {abs(b['drop_in_a_year']):.0%}, about ${abs(b['drop_in_a_year_usd']):,.0f}. "
                               f"With futures for the long side too, it's {c['2022_26']:.0%} a year, and 2023 lost money. Started in any month since 2018, {w['share_losing']:.0%} of first years lost money. Round 21's $1,500 number had the same mistake the other way: with fund shares for longs the trend alone makes 14% to 16% a year there, not 12%.",
                    "next": "Nothing to tune. The paper account decides."})


def build_round23(lessons):
    """Round 23: prediction markets and crypto in one strategy."""
    d = RES / "round23"
    if not (d / "covers.csv").exists():
        return
    c, g, k = (pd.read_csv(d / f).set_index("rule") for f in ("covers.csv", "signals.csv", "break.csv"))
    names = [(c, "C6 one book, 5 cents", "One book: sell dear Kalshi contracts beside the trend"), (c, "C5 one book, 3 cents", "The same, selling from 3 cents dearer"), (c, "C7 the 5 cent book without the trend", "The Kalshi part alone, direction cancelled"),
             (k, "a day late", "One book, traded a day late"), (k, "sold 2 cents lower", "One book, sold 2 cents lower"), (k, "trading costs doubled", "One book, coin trading costs doubled"),
             (c, "C1 paid cover", "Sell a Kalshi contract against the trend each month"), (c, "C3 crash cover", "Buy a Kalshi contract as crash cover each month"), (c, "the trend alone", "The trend alone, same days")]
    write("combo_tests", [{"version": v, **{y: _f(t.loc[r, y]) for y in ("y2024", "y2025", "y2026", "per_year", "worst_drop")}, "worst_drop_usd": round(float(t.loc[r, "worst_drop_usd"])), "trades": int(t.loc[r, "trades"]), "lucky": round(float(t.loc[r, "expected_lucky"]))} for t, r, v in names])
    sig = [("F5", "Interest rate Kalshi expects, 5-day change"), ("R5", "Kalshi's recession odds, 5-day change"), ("W5", "Kalshi's crypto law odds, 5-day change"), ("T5", "Trump's 2024 odds, 5-day change"), ("D", "Kalshi's Bitcoin crowd gloomier than usual"), ("V", "All of them voting")]
    write("combo_signals", [{"signal": v, "from": str(g.loc[f"{r}, alone", "from"])[:7], "alone": _f(g.loc[f"{r}, alone", "per_year"]), "half": _f(g.loc[f"{r}, half", "per_year"]), "flat": _f(g.loc[f"{r}, flat", "per_year"]), "trend": _f(g.loc[f"{r}, alone", "trend_same_days"])} for r, v in sig])
    b, t = c.loc["C6 one book, 5 cents"], c.loc["the trend alone"]
    wk = pd.read_csv(d / "weekly.csv") if (d / "weekly.csv").exists() else pd.DataFrame()
    lessons.append({"round": 23, "date": "2027-01-02", "tried": "One strategy that uses prediction markets and crypto together, on $1,500: odds as the signal, odds as a size dial on the trend, Kalshi price contracts beside the coins, Kalshi against options, and which market moves first",
                    "learned": "Odds don't predict Bitcoin: interest rate, recession, crypto law and election odds all failed as a signal and as a dial on the trend. Hour by hour, only Kalshi's Bitcoin contracts hint at the next move, by about 0.016%, a fraction of what one trade costs. Kalshi contracts as cover cost more than they gave. "
                               + (f"Kalshi's Friday contracts against options didn't pay either, in {int(wk.bets.sum()):,} bets. " if len(wk) else "")
                               + f"One combination helped: sell Kalshi's Bitcoin and Ether price contracts that are at least 5 cents dearer than options, and net their direction into the trend. It made {b['per_year']:.0%} a year where the trend alone made {t['per_year']:.0%}, "
                               f"but that is {int(b['trades'])} trades on {int(b['end_dates'])} end dates since March 2024, it lost {abs(b['y2024']):.0%} in 2024, and it fails the luck check by a wide margin.",
                    "next": "A $1,500 paper account from January 2, 2027, beside one that spreads the same rule thinner and one with the trend alone."})


def build_round21(lessons):
    """Round 21: what a $1,500 account can run."""
    d = RES / "round21"
    sm, pd_, tb, tc = (pd.read_csv(d / f) if (d / f).exists() else pd.DataFrame() for f in ("small.csv", "payday.csv", "touch_bets.csv", "touch.csv"))
    if not (len(sm) and len(pd_)):
        return
    names = {"any size, 0.08% a side": "As tested before, any size", "Coinbase whole contracts, $0.27 each a side": "Coinbase, whole contracts", "Coinbase whole contracts, $12,000": "Coinbase, whole contracts, $12,000 account",
             "Kalshi small contracts, trades under 5% of the account skipped": "Kalshi, small contracts, both ways"}
    cols = ["2018_21", "2022_24", "2025", "2026", "2022_26", "worst_drop"]
    write("small_trend", [{"version": v, **{c: _f(sm[sm.rule == k].iloc[0][c]) for c in cols}, "worst_drop_usd": round(float(sm[sm.rule == k].iloc[0]["worst_drop_usd"]) * 1500 / float(sm[sm.rule == k].iloc[0]["start"]))}
                          for k, v in names.items()] + _small22(cols))
    who = {"gold": "Gold", "silver": "Silver", "other metals": "Copper, platinum, palladium, aluminum", "stock indexes": "US stock indexes", "energy": "Oil and gas", "metals and indexes together": "Metals and indexes together"}
    from .round21 import student_tail
    write("payday_tests", [{"markets": who[r["markets"]], "trades": int(r["trades"]), "payment": round(r["payment_bp"] / 1e4, 6), "kept": round(r["kept_bp"] / 1e4, 6), "won": _f(r["won"]),
                            "lucky": round(student_tail(r["t"], int(r["times"]) - 1) * TRIES_21, 3), "pace": _f(r["year_if_0bp_worse"]), "pace_worse": _f(r["year_if_1bp_worse"]), "pace_much_worse": _f(r["year_if_2bp_worse"])}
                           for r in pd_.to_dict("records") if r["markets"] in who])
    if len(tb):
        write("touch_bets", [{"rule": r["rule"][0].upper() + r["rule"][1:], "bets": int(r["bets"]), "won": _f(r["won"]), "result": _f(r["result"]), "hedged": _f(r["hedged_result"]),
                               "lucky": round(student_tail(r["hedged_t"], int(r["end_dates"]) - 1) * TRIES_21, 1)} for r in tb.to_dict("records")])
    k, a = sm[sm.rule == "Kalshi small contracts, trades under 5% of the account skipped"].iloc[0], pd_[pd_["markets"] == "metals and indexes together"].iloc[0]
    w = sm[sm.rule == "Coinbase whole contracts, $0.27 each a side"].iloc[0]
    lessons.append({"round": 21, "date": "2027-01-02", "tried": "What $1,500 can run: the trend in whole contracts, Kalshi's price contracts in place of option sales, and Kalshi's own futures",
                    "learned": f"In Coinbase's whole contracts the trend makes only {w['2022_26']:.0%} a year since 2022 on $1,500. Kalshi's futures come in pieces of about $5, which brings it to {k['2022_26']:.0%}. Kalshi's monthly price contracts "
                               "can't replace the option sales. But Kalshi's gold, silver and index futures pay whoever holds them at one second a day, and prices barely move to make up for it. Being there only for those seconds "
                               f"kept {a['kept_bp'] / 100:.3f}% a trade after every cost in {int(a['trades'])} trades, which is too regular for luck. It is only 16 weeks old, so it isn't proven.",
                    "next": "Two $1,500 paper accounts from January 2, 2027, at the prices really on offer at those seconds."})


def build_forward(lessons):
    """Round 20: the frozen set that runs side by side through 2027. Reads what the daily paper run wrote; names no strategy before the judging day."""
    d = RES / "forward"
    if not (d / "FROZEN.json").exists():
        return
    z, k = json.loads((d / "FROZEN.json").read_text()), json.loads((d / "luck.json").read_text())
    now = json.loads((d / "summary.json").read_text()) if (d / "summary.json").exists() else {}
    fam, mid = pd.read_csv(d / "strategies.csv"), now.get("families", {})
    ex = {"One coin, one rule": "Hold Bitcoin while it's above its 50-day average", "Coins against each other": "Buy the 5 coins with the strongest month, sell the 5 weakest",
          "Pairs": "Ether against Bitcoin, back to normal after a stretch", "Funding": "Hold Ether, sell its future, collect what buyers pay",
          "Crypto steered by other markets": "Hold Bitcoin while the dollar is weak", "Crypto stocks": "MSTR while Bitcoin is above its 50-day average",
          "Crypto next to gold and stocks": "Bitcoin when it's rising, gold when it isn't", "Funds": "The S&P 500 around the turn of the month", "Funds against each other": "The 3 strongest US sectors, monthly",
          "Comparison: just holding": "Bitcoin, bought and held", "Comparison: coin flips": "Long or short Bitcoin by a weekly coin flip"}
    write("forward_families", [{"family": f, "strategies": int(n), "example": ex[f], "middle": mid.get(f, {}).get("middle")} for f, n in fam.family.value_counts().reindex(list(ex)).items()])
    lk = k["clear_20_by_luck_if_markets_go_nowhere"]
    days = now.get("paper_days", 0)
    rows = [{"what": "Strategies running", "value": f"{z['strategies']}, plus {z['comparisons']} comparisons"},
            {"what": "Full days on paper", "value": f"{days} of 364" if days else f"None yet: first orders fill at the {z['first_orders_fill']}"},
            {"what": "Would reach 20% in a year by luck, with no skill at all", "value": f"about {lk['average']:.0f} (19 times in 20, under {lk['1 in 20 above']})"}]
    if days:
        rows += [{"what": "Ahead so far", "value": f"{now['ahead']} of {now['strategies']}"}, {"what": "Middle strategy so far", "value": f"{now['middle']:+.1%}"},
                 {"what": "Already up 20% or more", "value": f"{now['up_20_or_more']} strategies and {now['coin_flips_up_20_or_more']} of {now['coin_flips']} coin flips"},
                 {"what": "Bitcoin held since the start", "value": f"{now['holding']['BTC']:+.1%}"}]
        v = now["verdict"]
        rows.append({"what": "Verdict", "value": v if isinstance(v, str) else f"{len(v['passed'])} passed; {len(v['shortlist_for_2028'])} on the shortlist for 2028"})
    write("forward_now", rows)
    p = k["chance_a_real_edge_passes_by_quality"]
    write("forward_power", [{"edge": w, "first": p[q]["all"], "second": p[q]["shortlist"]} for q, w in
                            (("1", "Good: earns as much as it swings in a year"), ("2", "Excellent: earns twice its swings"), ("3", "Rare: three times"), ("4", "Almost unheard of: four times"))])
    lessons.append({"round": 20, "date": "2027-01-01", "tried": f"Nothing on past prices. {z['strategies']} different strategies, frozen before their first day, run side by side on paper through 2027",
                    "learned": f"Trying hundreds at once mostly finds luck: with no skill at all, about {lk['average']:.0f} of them would still make 20% in a year. So the bar for each one is much higher than 20%.",
                    "next": "No verdict before January 1, 2028."})


def build_rounds10to13(lessons):
    """Rounds 10-13: rechecks, new crypto ideas, and the candidate (trend plus Bitcoin option sales) with every attempt to break it."""
    cols = ("2022_24", "2025", "2026", "2022_26", "worst_drop")

    def rd(rel):
        f = RES / rel
        return pd.read_csv(f) if f.exists() else pd.DataFrame()

    lc = rd("round10/leader_checks.csv")
    if len(lc):
        names = {"as in round 1": "As first reported", "without stock and metal contracts": "Without Binance's stock and metal contracts",
                 "missing days filled": "Missing days filled in", "weights drift between rebalances": "Real position sizes between monthly trades",
                 "all three": "All three corrections (the honest number)"}
        write("leader_correction", [{"version": names.get(r["version"], r["version"]), **{c: _f(r[c]) for c in ("2022_24", "2025", "2026", "worst_drop")}} for r in lc.to_dict("records")])

    picks = [("round10/trend_ensemble.csv", "BTC+ETH, all 30 trend rules at once, long/short", 10, "All 30 trend rules at once on Bitcoin and Ether, long or short", "Best trend result; part of the candidate"),
             ("round10/trend_ensemble.csv", "top 10 coins, all 30 trend rules at once, long/short", 10, "The same on the 10 most traded coins", "Failed"),
             ("round10/us_list.csv", "all 24 momentum versions at once", 10, "Long-short momentum across the 25 most traded Coinbase coins, all 24 versions at once", "Failed"),
             ("round10/btc_vs_alts_us.csv", "long Bitcoin, short top 10 altcoins, dollar-matched", 10, "Long Bitcoin, short the 10 most traded altcoins", "Failed"),
             ("round10/staked_carry.csv", "hedged staked Ether, 25% staking commission", 10, "Staked Ether held, the same amount shorted", "Steady but small"),
             ("round10/staked_carry.csv", "hedged staked Solana, 25% staking commission", 10, "Staked Solana held, the same amount shorted", "Failed"),
             ("round10/diversified_trend.csv", "trend across 14 markets incl. Bitcoin, long/short, 10% volatility", 10, "Trend across 14 markets, Bitcoin included", "Under 20%"),
             ("round11/ratio_trend.csv", "top 20 altcoins against Bitcoin, whole trend grid", 11, "Altcoins against Bitcoin by trend, 20 coins", "Failed"),
             ("round11/cascade.csv", "buy after a crash, hold 24 hours, 0.12% a side", 11, "Buy a coin after a sudden hourly crash, hold a day", "Lost money in 2018 to 2020, years it hadn't seen"),
             ("round12/premium_windows.csv", "BTC: all 16 windows at once, long or short, a day late", 12, "Coinbase's price gap to Binance as a signal, traded a day late", "Luck"),
             ("round12/real_options_hourly.csv", "BTC: straddle, no wings, real traded prices", 12, "Sell Bitcoin options every week at real traded prices", "Held up; part of the candidate"),
             ("round12/real_options_hourly.csv", "BTC: straddle with real wings, real traded prices", 12, "The same with crash protection bought", "Under 20%"),
             ("round12/real_options_hourly.csv", "ETH: straddle, no wings, real traded prices", 12, "Sell Ether options every week", "Failed"),
             ("round14/far_calls.csv", "calls 30% above the price, futures premium taken out", 14, "Sell only far-away Bitcoin calls, 30% above the price", "Steady but small"),
             ("round14/far_calls.csv", "trend plus both far calls, twice the account", 14, "Trend plus far-away Bitcoin calls, twice the account", "Close to the candidate"),
             ("round13/fee_growth.csv", "fee growth, Codex's 6 coins, monthly, 1x", 13, "Codex: long coins whose network fees grow fastest, short the slowest", "Failed")]
    rows = []
    for rel, rule, n, label, verdict in picks:
        d = rd(rel)
        if len(d) and (d.iloc[:, :2].astype(str) == rule).any(axis=1).any():
            r = d[(d.iloc[:, :2].astype(str) == rule).any(axis=1)].iloc[0]
            rows.append({"strategy": label, "round": n, **{c: _f(r.get(c)) for c in cols}, "verdict": verdict})
    write("round10_tests", rows)

    c, k = rd("round12/candidate.csv"), rd("round14/luck.csv")
    if len(c):
        write("candidate_tests", [{"test": r["rule"].replace("THE CANDIDATE: trend plus Bitcoin option sales, sold Mondays", "The candidate"), "to_2021": _f(r["to_2021"]), **{x: _f(r[x]) for x in cols}} for r in c.to_dict("records")])
        b = c.iloc[0]
        write("candidate_years", [{"year": str(y), "candidate": _f(b[f"y{y}"]), "trend_alone": _f(c[c.rule == "the trend alone"].iloc[0][f"y{y}"]),
                                   "options_alone": _f(c[c.rule == "the option sales alone"].iloc[0][f"y{y}"])} for y in range(2018, 2027)])
    if len(k):
        write("candidate_luck", [{"stretch": r["stretch"], "excess_per_year": _f(r["excess_per_year"]), "t": _f(r["t"]),
                                  "tries_counted": int(r["tries_counted"]), "expected_lucky": _f(r["expected_lucky"])} for r in k.to_dict("records")])
    q, m = rd("round15/capped.csv"), rd("round15/sudden_moves.csv")
    if len(q):
        keep = {"The candidate, no protection": "The candidate, no protection", "protection 30% away": "Protection bought 30% away", "protection 50% below, 60% above": "Protection bought 50% below and 60% above",
                "farthest protection that traded, Mondays": "Farthest protection that traded, sold Mondays", "farthest protection that traded, Wednesdays": "The same, sold Wednesdays",
                "farthest protection that traded, Fridays": "The same, sold Fridays", "spread that follows the trend, 15% away and 30% away": "Capped spreads that follow the trend",
                "no protection, sudden 30% move limited to 60% of the account": "No protection, a sudden 30% move may cost 60% at most", "no protection, sudden 30% move limited to 45% of the account": "No protection, 45% at most",
                "no protection, sudden 30% move limited to 35% of the account": "No protection, 35% at most",
                "farthest protection, one and a half times the options": "Farthest protection, half again as many options, sold Mondays",
                "farthest protection, sold on all three days, one and a half times the options": "The same, spread over Mondays, Wednesdays and Fridays",
                "no protection, sold on all three days, sudden 30% move limited to 60%": "No protection, spread over the three days, 60% at most",
                "no protection, sold on all three days, sudden 30% move limited to 45%": "No protection, spread over the three days, 45% at most"}
        write("capped_tests", [{"version": v, **{c: _f(q[q.rule == k].iloc[0][c]) for c in (*cols, "y2023", "without_best_5_months_2022_26", "months_up_2022_26")}} for k, v in keep.items() if (q.rule == k).any()])
    if len(m):
        write("sudden_moves", [{"version": r["version"][0].upper() + r["version"][1:].replace("sudden 30% move limited", "limited"), "usual_loss": _f(r["usual_loss"]), "worst_1pct_loss": _f(r["worst_1pct_loss"]), "worst_loss": _f(r["worst_loss"])} for r in m.to_dict("records")])
    a = rd("round18/account.csv")
    if len(a):
        top = a.iloc[0]
        write("account_tests", [{"test": "The variant" if r["rule"].startswith("THE ACCOUNT") else r["rule"][0].upper() + r["rule"][1:], "to_2021": _f(r["to_2021"]), **{x: _f(r[x]) for x in cols}, "y2023": _f(r["y2023"]),
                                 "expected_lucky": round(float(r["expected_lucky"]), 3)} for r in a.to_dict("records")])
        write("account_years", [{"year": str(y), "account": _f(top[f"y{y}"]), "without_trend": _f(a[a.rule == "without the trend"].iloc[0][f"y{y}"]), "candidate": _f(c.iloc[0][f"y{y}"]) if len(c) else None} for y in range(2018, 2027)])
    h, lp = rd("round19/fill_costs.csv"), rd("round19/live_pay.csv")
    if len(h) and len(lp):
        row = lambda g, how: h[(h.traded_day_before == g) & (h.filled_when == how)].iloc[0]  # noqa: E731
        write("resting_orders", [{"market": g[0].upper() + g[1:], "markets": int(x.markets), "pay": _f(x.pay_per_money_mean), "market_days": int(row(g, "through").market_days),
                                  "harsh": _f(row(g, "through").result_at_middle), "sold": _f(row(g, "through").result_if_sold), "kind": _f(row(g, "touch").result_at_middle)}
                                 for g, x in lp.set_index("traded_day_before").iterrows()])
    build_round21(lessons)
    build_round22(lessons)
    build_round23(lessons)
    write("paper_goals", PAPER_GOALS)
    done = {x["round"] for x in lessons}
    add = [{"round": 10, "date": "2026-12-31", "tried": "Rechecked rounds 1 to 9 for errors, then trend with all 30 rules at once, long-short momentum on coins US accounts can short, Bitcoin against altcoins, staking hedges and a 14-market trend",
            "learned": "Three errors changed earlier answers. The Binance momentum leader's +34% in 2026 was wrong: without Binance's stock and metal contracts and with real position sizes it lost 12%, with a 53% worst drop. All 270 breakout versions in round 1 had crashed and were counted as tested; fixed, they behave like the other trend rules. And crypto futures in the US cost far less than round 7 assumed. Among new ideas, only holding all 30 trend rules at once on Bitcoin and Ether, long and short, made money every year since 2018, about 18% a year since 2022.",
            "next": "Look for a second crypto income that does not move with the trend."},
           {"round": 11, "date": "2026-12-31", "tried": "Selling Bitcoin and Ether options (model prices), altcoins against Bitcoin by trend, Coinbase's price gap, buying sudden hourly crashes",
            "learned": "Options on Bitcoin usually cost more than the moves that follow, so selling them every week paid, and it did not move with the trend. Everything else failed.",
            "next": "Replay the option sales at prices people really traded at."},
           {"round": 12, "date": "2026-12-31", "tried": "Weekly Bitcoin and Ether option sales at real hourly trade prices since 2018, and every way to break the mix of trend plus option sales",
            "learned": ("" if not len(c) else f"The Bitcoin sales held up at real prices, including 2018 to 2020, which no earlier choice had seen; Ether's lost. Trend plus Bitcoin option sales made {c.iloc[0]['2022_24']:.0%} a year in 2022-24, {c.iloc[0]['2025']:.0%} in 2025 and {c.iloc[0]['2026']:.0%} in 2026 after costs, worst drop {abs(c.iloc[0]['worst_drop']):.0%}. Other sale days, late trades and other hedging times change little; selling 10% under the traded price breaks it. ")
                       + "On 2018 to 2026 alone it misses the strictest luck check.",
            "next": "Paper trade it from January 1, 2027, and look for more evidence."},
           {"round": 13, "date": "2026-12-31", "tried": "Two ideas from Codex's second brainstorm: coins ranked by growth in network fees, and the funding paid on Kraken's US futures",
            "learned": "Fee growth failed in every version. The funding is real: Bitnomial, the exchange behind Kraken's US futures, has paid short sellers a flat 11% a year since May 2026. Seven months is too short to judge, and it would make roughly 8 to 15% a year, not 20%.",
            "next": "Look for evidence nobody has used yet: older Bitcoin prices, other strikes, and the margin a broker would ask for."},
           {"round": 14, "date": "2026-12-31", "tried": "The unchanged trend rules on Bitcoin's 2011 to 2015 prices, 18 ways to sell Bitcoin options at real prices, a fairer option price for US buyers, and broker margin",
            "learned": "The trend rules worked on the older years too, including a small loss of 2% in 2014 while Bitcoin fell 56%. With all years since 2011, the combination passes the strictest luck check, which counts all 13,400 versions tried. Selling only far-away calls is the steadiest option sale, but part of it came from how Deribit prices calls, so the original combination stays. Broker margin for the options would usually take about a quarter of the account, and 77% at worst, in June 2019.",
            "next": "Paper trading from January 1, 2027 is the only clean test left."},
           {"round": 15, "date": "2026-12-31", "tried": "Capping the candidate's loss: 13 ways to buy protection or trade capped spreads, and a limit on what a sudden 30% move may cost",
            "learned": "Bought protection costs too much: at the same size it takes 2022-24 to between 14% and 19% a year. Selling half again as many options brings that back above 20% on Mondays and Wednesdays but not Fridays, and a sudden 30% move could then still take nearly everything. A limit works better: sell a third of the options on each of three days, and buy some back whenever a sudden 30% move would cost over 60% of the account. That made 22% a year in 2022-24, 21% in 2025 and 33% in 2026. It is still not proven on 2018 to 2026 alone. The candidate also leans on a few months: without its five best it makes about 3% a year since 2022, and 48% of months were up.",
            "next": "Look for a different edge, starting with Kalshi's Bitcoin contracts from the side that posts prices and waits."},
           {"round": 16, "date": "2026-12-31", "tried": "Kalshi's 15-minute and hourly Bitcoin, Ether, Solana and XRP contracts, from the side that posts a price and waits; buying after sudden crashes on older years",
            "learned": "No usable edge. Across every trade of 159 markets, the side that waits earned less than a tenth of a cent a contract, and lost over a cent from the back of the line. One rule, offering unlikely outcomes in the hourly contracts, looked like 3 cents a contract even on hours it hadn't seen, but that came from averaging hour by hour: losing hours hold many trades and winning hours few. Judged on an account over 1,174 more Bitcoin hours and 381 Ether hours, from January 2025 to December 2026, it made nothing. Buying after crashes lost money in 2018 to 2020.",
            "next": "Try slower Kalshi markets, where speed matters less."},
           {"round": 17, "date": "2026-12-31", "tried": "The same fixed rule, posting a price and waiting, on slower Kalshi markets: daily weather, smaller sports games, stock indexes, currencies, gold and oil",
            "learned": "No edge. Across 9,646 bets in 25,000 markets, weather and small sports come out around zero and the financial markets lose about 7% of the money risked. Contracts that pay if Bitcoin touches a price within a month or year lose after fees too. From Codex's last ideas: selling around Strategy's share sales has only two episodes, and free data can't test forced sales in crypto lending. Buying the stock market a day later after the fear gauge (VIX) spikes barely changes round 9's rule: 4.4% a year instead of 4.6% in 2005 to 2021, 7.6% instead of 7.8% in 2022 to 2024, 20% instead of 14% in 2025 and 18% instead of 23% in 2026.",
            "next": "Stop looking for mispriced contracts there, and look for income that someone pays openly."},
           {"round": 18, "date": "2026-12-31", "tried": "One account from the pieces that held up: the trend at 60%, Bitcoin options sold on three days a week, and calls far above the price, inside a US broker's cash rules",
            "learned": "About 20% a year in every period after costs: 22% in 2022 to 2024, 20% in 2025 and 19% in 2026, with a worst drop of 19%. It is a variant of the same candidate, not a find: I picked the trend size after seeing the results, so a luck count of 0.04 isn't a real pass, and the loss has no limit. Higher costs hurt: options sold 6% under the traded price or hedging at double the cost take it to about 16% a year, and both together with late trades to about 11%. Hedged staked Ether helps on paper but a broker's cash rules leave no room for it.",
            "next": "No more tuning of this family. The paper accounts decide from here."},
           {"round": 19, "date": "2027-01-01", "tried": "Getting paid for resting orders: Kalshi pays US members a fixed daily amount for keeping orders near the best price, about $145,000 a day across 6,800 markets",
            "learned": "The pay is real and public, and it is the first idea that doesn't need a forecast. The danger is being filled just before bad news. On 785 past days of markets nobody had traded the day before, that cost 0.3% to 0.8% of the money in use a day, about what the average quiet market pays, so only the better-paying quiet markets could be worth it. In busier markets the fills cost more than the pay unless every order were first in line. Past order books aren't public, so history can't settle it. The pay can also shrink fast: on January 1, 2027 it fell to about $81,000 a day across 4,600 markets.",
            "next": "A $20,000 paper account started on January 1, 2027, with a rule that was fixed before any result. It looks twice an hour."}]
    for x in add:
        if x["round"] not in done:
            lessons.append(x)


def build_round7():
    f = RES / "round7" / "public_strategies.csv"
    if not f.exists():
        return None
    df = pd.read_csv(f)
    write("round7_public", [{"strategy": r["strategy"], "repo": r["link"], "market": r["market"].replace("Coinbase ", "").replace("ETFs: ", "").replace("ETF: ", ""),
                             "per_year_2022_24": _f(r["per_year_2022_24"]), "per_year_2025": _f(r["per_year_2025"]),
                             "per_year_early": _f(r["per_year_early"]), "early_period": r["early_period"],
                             "worst_drop_2022_25": _f(r["worst_drop_2022_25"]), "verdict": "Held up" if r["held_up"] else "Failed"}
                            for r in df.to_dict("records")])
    return df


def build_round6():
    f = RES / "round6" / "ideas.csv"
    if not f.exists():
        return None
    df = pd.read_csv(f)
    rows = []
    for r in df.to_dict("records"):
        rows.append({"idea": r["idea"], "days_in_market": _f(r.get("days_in_market")),
                     "per_year_2018_21": _f(r.get("per_year_2018_21")), "per_year_2022_24": _f(r.get("per_year_2022_24")),
                     "per_year_2025": _f(r.get("per_year_2025")), "per_year_2026": _f(r.get("per_year_2026")),
                     "stressed_per_year_2018_26": _f(r.get("stressed_per_year_2018_26")),
                     "worst_drop_stressed": _f(r.get("worst_drop_stressed")),
                     "verdict": ("Passed" if r.get("passes") is True or str(r.get("passes")) == "True"
                                 else (str(r.get("note")) if isinstance(r.get("note"), str) and "unavailable" in r.get("note") else "Failed"))})
    write("round6_ideas", rows)
    return df


ROUND1_TRIALS = 2527

R4_FAMILY = {
    "wide": ("Wide Coinbase baskets", "Hold 50-200 Coinbase coins (all, or the stronger half or third), equal, risk or volume weighted, rebalanced monthly or quarterly, with optional Bitcoin-trend or breadth filters."),
    "evolve": ("Evolved strategies (judged on 2022-24)", "Bred over 40 generations from rules that each set the coins, ranking signal, weighting, rebalance speed, market filters and an optional Bitcoin short; 2025 kept for checking."),
    "evolve_4fold": ("Evolved strategies (judged on 2022-25)", "The same search, but each strategy had to do well in 2025 as well as 2022-24, so 2026 is its only check."),
    "novel": ("New: strong coins minus Bitcoin", "Our own design: hold the Coinbase coins that beat their Bitcoin exposure most, skip crowded ones, short Bitcoin's US future against them, in 4 weekly tranches."),
    "etf_options": ("Bitcoin ETF with options", "Hold IBIT always or with the Bitcoin trend, plus monthly covered calls, put spreads, collars or puts priced from options volatility."),
    "yield": ("Low-risk yield", "T-bills, the CME futures premium (ETF long, futures short), and US cash-and-carry with or without staked Ether."),
}


def r4_label(fam: str, p: dict) -> str:
    """Plain words for a round 4 strategy."""
    if fam in ("wide", "evolve", "evolve_4fold"):
        u = p.get("universe")
        coins = {1: "Bitcoin", 2: "Bitcoin and Ether"}.get(u, f"top {u} Coinbase coins")
        sig = {"mom": "momentum", "resid": "momentum beyond Bitcoin", "lowvol": "low volatility", "sharpe": "risk-adjusted momentum",
               "high": "closeness to the 90-day high", "vtrend": "rising volume", "rev": "last week's losers"}
        if u and u > 2 and p.get("top", 1.0) < 1.0:
            k, _, n = str(p.get("signal", "")).partition("_")
            coins += f", best {int(p['top'] * 100)}% by {sig.get(k, k)} ({n} days)"
        reb = {"W": "weekly", "2W": "every 2 weeks", "M": "monthly", "Q": "quarterly"}.get(p.get("rebalance"), p.get("rebalance"))
        parts = [coins, f"{p.get('weight', 'equal')} weight" if u and u > 2 else None, reb]
        if p.get("exposure") == "btc_scale":
            parts.append("sized by the Bitcoin trend")
        plain = {"chop": "Bitcoin's 30-day straightness", "dvol": "Bitcoin options volatility", "taker_buy_sell": "Binance buy/sell pressure",
                 "top_trader_ls": "Binance top traders' long/short ratio", "crowd_ls": "Binance crowd long/short ratio",
                 "btc_trend": "Bitcoin trend share", "breadth": "share of coins in uptrends", "fear_greed": "fear and greed index"}
        for c in p.get("conds", []):
            parts.append(f"only when {plain.get(c['signal'], c['signal'].replace('_', ' '))} {'above' if c['op'] == '>' else 'below'} {c['thr']}" + ("" if c["z"] == "raw" else f" (vs its {c['z']}-day norm)"))
        if p.get("hedge"):
            parts.append(f"short Bitcoin future at {p['hedge']:.0%} of the basket's beta")
        if p.get("tvol"):
            parts.append(f"aim for {p['tvol']:.0%} yearly volatility")
        return ", ".join(x for x in parts if x)
    if fam == "novel":
        return (f"Top {p['k']} of {p['universe']} coins by {p['lookback']}-day momentum beyond Bitcoin"
                + (", Bitcoin short against them" if p["hedge"] else ", no Bitcoin short") + (", crowded coins skipped" if p["veto"] else ""))
    if fam == "etf_options":
        rule = {"hold": "Always hold IBIT", "trend_weekly": "IBIT sized by the Bitcoin trend, weekly",
                "trend_monthly": "IBIT sized by the Bitcoin trend, monthly", "trend_weekly_binary": "IBIT on/off with the Bitcoin trend, weekly"}[p["rule"]]
        ov = {"none": "", "cc5": " + covered calls 5% above", "cc10": " + covered calls 10% above", "cc15": " + covered calls 15% above",
              "putspread": " + put spread 10-25% below", "collar": " + collar (put 10% below, call 10% above)", "put10": " + puts 10% below"}[p["overlay"]]
        return rule + ov
    if fam == "yield":
        if p["kind"] == "tbills":
            return "T-bills"
        if p["kind"] == "cme_basis":
            return (f"IBIT long, CME futures short, {int(p['buffer'] * 100)}% cash buffer"
                    + (", only when the premium beats T-bills by 1%+" if p["min_spread"] else ""))
        return (f"{'Staked ' if p['staked'] else ''}{p['asset']} on Coinbase, short its US future"
                + (f", {int(p['commission'] * 100)}% staking commission" if p["staked"] else "")
                + (", off when funding turns negative" if p["only_positive"] else ""))
    return json.dumps(p)


R5_FAMILY = {"stock_trend": "Stock ETF trend (1x-3x)", "btc_lev_trend": "Bitcoin trend at 1-2x", "dual_momentum": "Monthly switching (dual momentum)",
             "hfea": "3x Nasdaq + 3x Treasuries", "blend": "Mixes", "benchmark": "Benchmark"}
MENU_NAMES = {"btc_qqq": "Bitcoin or Nasdaq", "btc_qqq_gld": "Bitcoin, Nasdaq or gold", "btc_qqq_spy_gld_tlt": "Bitcoin, Nasdaq, S&P, gold or Treasuries",
              "qqq_spy_gld_tlt": "Nasdaq, S&P, gold or Treasuries", "tqqq_btc": "3x Nasdaq or Bitcoin"}


def r5_label(fam: str, p: dict) -> str:
    if fam == "stock_trend":
        fund = {("nasdaq", 1): "QQQ", ("nasdaq", 2): "QLD (2x Nasdaq)", ("nasdaq", 3): "TQQQ (3x Nasdaq)",
                ("sp500", 1): "SPY", ("sp500", 2): "SSO (2x S&P)", ("sp500", 3): "UPRO (3x S&P)"}[(p["index"], p["L"])]
        if p["check"] == "buy_and_hold":
            return f"{fund}, always held"
        return (f"{fund} while the index is above its {p['n']}-day average, checked {'weekly' if p['check'] == 'W' else 'daily'}"
                + (", 2% band" if p["band"] else ""))
    if fam == "btc_lev_trend":
        rule = {"scaled": "sized by the Bitcoin trend", "binary": "on/off with the Bitcoin trend",
                "binary_straight": "on/off with the Bitcoin trend, only in straight-line markets"}[p["rule"]]
        return f"Bitcoin ETF at {p['L']:g}x, {rule}"
    if fam == "dual_momentum":
        months = {63: 3, 126: 6, 252: 12}[p["lookback"]]
        return f"Each month, hold the best {p['top']} of {MENU_NAMES[p['menu']]} by {months}-month return, if it beat T-bills"
    if fam == "hfea":
        return "55% TQQQ / 45% TMF, rebalanced quarterly" + (", each only above its 200-day average" if p["trend"] else "")
    if fam == "blend":
        return "Mix: " + p["mix"].replace("btc", "Bitcoin trend ").replace("stock", "stock trend ").replace("dual", "switching ").replace(
            "eth", "hedged Ether ").replace("_", ", ").strip()
    return str(p)


def build_round5():
    r5 = RES / "round5"
    v = r5 / "variants.csv"
    if not v.exists():
        return None
    df = pd.read_csv(v)
    rows = []
    for fam, g in df.groupby("family"):
        rows.append({"family": R5_FAMILY.get(fam, fam), "versions": int(len(g)),
                     "beat_tbills_both": int(((g.train_cagr > RF) & (g.val_cagr > RF)).sum()),
                     "hit_20pct_both": int(((g.train_cagr >= 0.2) & (g.val_cagr >= 0.2)).sum()),
                     "best_yearly_2022_24": _f(g.train_cagr.max()), "best_2025": _f(g.val_cagr.max())})
    write("round5_families", rows)
    top = df.sort_values("fitness3", ascending=False).head(20)
    write("round5_top", [{"strategy": r5_label(r["family"], json.loads(r["params"])), "yearly_2022_24": _f(r["train_cagr"]),
                          "worst_drop_2022_24": _f(r["train_maxdd"]), "return_2025": _f(r["val_cagr"]),
                          "worst_drop_2025": _f(r["val_maxdd"])} for r in top.to_dict("records")])
    ho = r5 / "holdout_2026.csv"
    cands = json.loads((RES / "round5_candidates.json").read_text()) if (RES / "round5_candidates.json").exists() else []
    h = pd.read_csv(ho) if ho.exists() else pd.DataFrame()
    crow = []
    for c in cands:
        key = json.dumps(c["params"], sort_keys=True)
        m = df[(df.family == c["family"]) & (df.params == key)]
        hh = h[(h.family == c["family"]) & (h.params == key)] if len(h) else h
        crow.append({"strategy": r5_label(c["family"], c["params"]),
                     "yearly_2022_24": _f(m.train_cagr.iloc[0]) if len(m) else None, "worst_drop_2022_24": _f(m.train_maxdd.iloc[0]) if len(m) else None,
                     "return_2025": _f(m.val_cagr.iloc[0]) if len(m) else None,
                     "return_2026": _f(hh.return_2026.iloc[0]) if len(hh) else None, "worst_drop_2026": _f(hh.worst_drop_2026.iloc[0]) if len(hh) else None})
    if len(h):
        for r in h[h.family == "benchmark"].to_dict("records"):
            crow.append({"strategy": r["params"], "yearly_2022_24": None, "worst_drop_2022_24": None, "return_2025": None,
                         "return_2026": _f(r["return_2026"]), "worst_drop_2026": _f(r["worst_drop_2026"])})
    write("round5_candidates", crow)
    lc = r5 / "luck_checks.csv"
    if lc.exists():
        names = {f"{c['family']} {json.dumps(c['params'], sort_keys=True)}": r5_label(c["family"], c["params"]) for c in cands}
        out = []
        for r in pd.read_csv(lc).to_dict("records"):
            nm = names.get(r["candidate"], r["candidate"])
            if r["check"].startswith("share"):
                out.append({"strategy": nm, "check": f"Random timing that beat it: {r['return_2022_25']:.0%} in 2022-25, {r['return_2026']:.0%} in 2026",
                            "return_2022_25": None, "return_2026": None})
            else:
                out.append({"strategy": nm, "check": r["check"].capitalize(), "return_2022_25": _f(r["return_2022_25"]), "return_2026": _f(r["return_2026"])})
        write("round5_luck", out)
    sl = r5 / "luck_dual_momentum.csv"
    if sl.exists():
        write("round5_switch_luck", [{"check": r["check"][0].upper() + r["check"][1:], "per_year_2005_21": _f(r["per_year_2005_21"]),
                                      "per_year_2022_25": _f(r["per_year_2022_25"]), "per_year_2026": _f(r["per_year_2026"]),
                                      "worst_drop_2005_26": _f(r["worst_drop_2005_26"])} for r in pd.read_csv(sl).to_dict("records")])
    return df, h


def build_round4():
    r4 = RES / "round4"
    v = r4 / "variants.csv"
    if not v.exists():
        return None
    df = pd.read_csv(v)
    fam_rows = []
    for fam, g in df.groupby("family"):
        name, what = R4_FAMILY.get(fam, (fam, ""))
        fam_rows.append({"family": name, "what_it_does": what, "versions": int(len(g)),
                         "beat_tbills_both": int(((g.train_cagr > RF) & (g.val_cagr > RF)).sum()),
                         "best_yearly_2022_24": _f(g.train_cagr.max()), "median_2025": _f(g.val_cagr.median()),
                         "best_2025": _f(g.val_cagr.max())})
    write("round4_families", fam_rows)
    top = df.sort_values("fitness3", ascending=False).drop_duplicates(subset=["train_cagr", "val_cagr"]).head(30)
    write("round4_top", [{"strategy": r4_label(r["family"], json.loads(r["params"])), "kind": R4_FAMILY.get(r["family"], (r["family"],))[0],
                          "yearly_2022_24": _f(r["train_cagr"]), "worst_drop_2022_24": _f(r["train_maxdd"]),
                          "return_2025": _f(r["val_cagr"]), "worst_drop_2025": _f(r["val_maxdd"]),
                          "verdict": verdict(r["train_cagr"], r["val_cagr"])} for r in top.to_dict("records")])
    ev = r4 / "evolution.csv"
    if ev.exists():
        e = pd.read_csv(ev)
        write("round4_evolution", [{"search": "Judged on 2022-24" if r["search"] == "evolve" else "Judged on 2022-25",
                                    "generation": int(r["generation"]), "best_score": _f(r["best_fitness"]),
                                    "strategies_tried": int(r["evaluated"])} for r in e.to_dict("records")
                                   if int(r["generation"]) in (1, 5, 10, 20, 30, 40) or int(r["generation"]) == int(e.generation.max())])
    nv = df[df.family == "novel"].sort_values("fitness3", ascending=False).head(12)
    write("round4_novel", [{"version": r4_label("novel", json.loads(r["params"])), "yearly_2022_24": _f(r["train_cagr"]),
                            "worst_drop_2022_24": _f(r["train_maxdd"]), "return_2025": _f(r["val_cagr"]),
                            "worst_drop_2025": _f(r["val_maxdd"])} for r in nv.to_dict("records")])
    tj = r4 / "trend_2025.json"
    if tj.exists():
        t = json.loads(tj.read_text())
        write("trend_2025", [{"year": y, "strategy_return": _f(x["strategy_return"]), "bitcoin_return": _f(x["bitcoin_return"]),
                              "weekly_position_changes": int(x["weekly_position_changes"]), "average_exposure": _f(x["average_exposure"]),
                              "choppiness": _f(x["average_choppiness"]), "switching_cost": _f(x["switching_cost"])} for y, x in t.items()])
    cands = json.loads((RES / "round4_candidates.json").read_text()) if (RES / "round4_candidates.json").exists() else []
    ho = r4 / "holdout_2026.csv"
    hmap = {}
    if ho.exists():
        for r in pd.read_csv(ho).to_dict("records"):
            hmap[(r["family"], json.dumps(json.loads(r["params"]), sort_keys=True))] = r
    crow = []
    for c in cands:
        key = (c["family"], json.dumps(c["params"], sort_keys=True))
        m = df[(df.family == c["family"]) & (df.params == json.dumps(c["params"], sort_keys=True))]
        m = m.iloc[0] if len(m) else None
        h = hmap.get(key)
        crow.append({"strategy": r4_label(c["family"], c["params"]), "chosen_by": "Beat T-bills 2022-24 and 2025" if c["stream"] == "A" else "Bred on 2022-25",
                     "yearly_2022_24": _f(m["train_cagr"]) if m is not None else None, "return_2025": _f(m["val_cagr"]) if m is not None else None,
                     "return_2026": _f(h["return_2026"]) if h else None, "worst_drop_2026": _f(h["worst_drop_2026"]) if h else None})
    write("round4_candidates", crow)
    hg = r4 / "hedged_2026.csv"
    if hg.exists():
        src = {"-": "", "binance": "Binance's funding (stand-in)", "coinbase_international": "Coinbase International's funding",
               "coinbase_us": "Coinbase US futures from Jul 2025 (estimated from their premium), Binance before", "CME prices": "CME futures prices"}
        write("hedged_2026", [{"trade": r["trade"], "funding": src.get(r["funding_source"], r["funding_source"]),
                               "yearly_2022_24": _f(r["return_2022_24"]), "return_2025": _f(r["return_2025"]),
                               "return_2026": _f(r["return_2026"]), "worst_drop_2026": _f(r["worst_drop_2026"])}
                              for r in pd.read_csv(hg).to_dict("records")])
    lc = r4 / "luck_checks.csv"
    if lc.exists():
        rows = []
        names = {f"{c['family']} {json.dumps(c['params'], sort_keys=True)}": r4_label(c["family"], c["params"]) for c in cands}
        for r in pd.read_csv(lc).to_dict("records"):
            nm = names.get(r["candidate"], r["candidate"])
            if r["check"].startswith("share"):
                rows.append({"strategy": nm, "check": f"Random coin picks that beat it: {r['return_2022_25']:.0%} in 2022-25, {r['return_2026']:.0%} in 2026",
                             "return_2022_25": None, "return_2026": None})
            else:
                rows.append({"strategy": nm, "check": r["check"].capitalize(), "return_2022_25": _f(r["return_2022_25"]),
                             "return_2026": _f(r["return_2026"])})
        write("round4_luck", rows)
    return df


def build_checklist():
    items = []

    def add(step, status, detail):
        items.append({"step": step, "status": status, "detail": detail})
    add("Passed a sealed test on unseen data", "Partly",
        "The momentum strategy's +34% in 2026 was wrong and is withdrawn. The new candidate's option sales passed on 2018 to 2020, which no earlier choice had seen, but no clean unseen year is left for the whole mix.")
    us = RES / "round2" / "variants.csv"
    if us.exists():
        df = pd.read_csv(us)
        u = df[(df.family == "us_momentum") & df.params.str.contains('"spot_fee_pct": 0.6')]
        if len(u):
            best = u.sort_values("train_cagr", ascending=False).iloc[0]
            ok = best.train_cagr > RF and best.val_cagr > RF
            add("Still works with only US-tradable coins and US fees", "Done" if ok else "Not yet",
                f"No. Best US version at 0.60% fees: about {best.train_cagr:.0%} a year in 2022-24 and {best.val_cagr:.0%} in 2025; the edge came from shorting weak small coins.".replace("-0%", "0%"))
    else:
        add("Still works with only US-tradable coins and US fees", "Running", "Testing Coinbase-listed coins at US fees.")
    lc = RES / "lean" / "comparison.csv"
    if lc.exists():
        c = pd.read_csv(lc)
        row = c[c.period == "2022 to date"]
        if len(row):
            r = row.iloc[0]
            status = "Done" if r.daily_correlation > 0.85 else "Partly" if r.daily_correlation > 0.6 else "Not yet"
            add("A second engine (QuantConnect LEAN) gets similar results", status,
                f"LEAN {r.LEAN_total_return:+.0%} vs mine {r.ours_total_return:+.0%} since 2022, with a deeper worst drop "
                f"({r.LEAN_worst_drop:.0%} vs {r.ours_worst_drop:.0%}); day-to-day match {r.daily_correlation:.2f}.")
    else:
        add("A second engine (QuantConnect LEAN) gets similar results", "Running", "LEAN run in progress on GitHub.")
    eq = RES / "paper" / "equity_us.csv"
    months = 0
    if eq.exists():
        e = pd.read_csv(eq)
        months = len(e) / 30
    add("At least 3 months of paper trading in line with the backtest", "Done" if months >= 3 else "Not yet",
        f"{months:.1f} months so far; paper trading starts Jan 1, 2027.")
    add("Daily broker-ready order list", "Done" if (RES / "paper" / "orders").exists() else "Built, not running yet",
        "Each day the paper run writes the orders a $100 US account would send to Coinbase (it runs daily once the new code is on the main branch).")
    add("Stop rule if losses run past the tested worst case", "Not yet",
        "Suggested: pause if the account falls 40% from its high; the worst tested drop was 33% (mine) to 38% (LEAN).")
    add("Exchange account, API keys and funding", "Yours to do",
        "Opening an account, creating keys and sending money stay with you; nothing here connects to an exchange.")
    add("Tax records for every trade", "Yours to do", "Monthly rebalancing creates many taxable trades; plan for it before going live.")
    write("live_checklist", items)


if __name__ == "__main__":
    build()
