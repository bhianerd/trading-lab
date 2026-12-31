"""Run every backtest end to end and write results/REPORT.md.

    python -m tradelab.run_all            # full run
    python -m tradelab.run_all --quick    # fewer Kalshi events, faster
"""
from __future__ import annotations

import argparse
import json
import traceback
from pathlib import Path

import numpy as np
import pandas as pd

from .data import binance as B
from .metrics import fmt, stats
from .data import universe as U
from .strategies import carry, kalshi, multicoin, trend

OUT = Path(__file__).resolve().parents[1] / "results"
RF = 0.045  # roughly what US Treasury bills paid over 2023-2026: the bar any "safe" strategy must beat
HOLDOUT = pd.Timestamp("2026-01-01", tz="UTC")  # untouched until --final; every design choice is made before it

TREND_ASSETS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT"]
CARRY_ASSETS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT"]
# series -> (hours before close to take the snapshot, event ticker suffix to keep or None)
# Weather markets close at 11:59pm local, so a snapshot 2h before close already knows the day's high;
# 14h before close is the morning of the day. Crypto/index series are hourly: keep one event per day.
FAV_SERIES = {"KXBTCD": (2.0, "17"), "KXETHD": (2.0, "17"), "KXINXU": (2.0, "H1600"), "KXNASDAQ100U": (2.0, "H1600"),
              "KXHIGHNY": (14.0, None), "KXHIGHCHI": (14.0, None), "KXHIGHMIA": (14.0, None), "KXHIGHAUS": (14.0, None)}
KALSHI_START = pd.Timestamp("2024-07-01", tz="UTC")


def md_table(df: pd.DataFrame) -> str:
    cols = [str(df.index.name or "")] + [str(c) for c in df.columns]
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for i, row in df.iterrows():
        out.append("| " + " | ".join([str(i)] + [str(v) for v in row.values]) + " |")
    return "\n".join(out)


def section(lines, title):
    lines += ["", f"## {title}", ""]


def run_trend(lines, start, end, results, final=False):
    section(lines, "A. Crypto trend following (long/flat, vol-targeted, walk-forward)")
    closes = pd.DataFrame({a: B.klines(a, "1d", start, end)["close"] for a in TREND_ASSETS})
    closes = closes.dropna(how="all")
    oos, picks, by_n = trend.walk_forward(closes, cost_bps=15.0)
    bh = trend.buy_and_hold(closes).reindex(oos.index)
    s_oos, s_bh = stats(oos, 365, RF), stats(bh, 365, RF)
    lines += ["Costs: 15 bps per unit of turnover (exchange fee + slippage). Sharpe is vs a 4.5% T-bill rate.", "",
              f"- **Walk-forward (out-of-sample)**: {fmt(s_oos)}",
              f"- Buy and hold, same assets and dates: {fmt(s_bh)}",
              holdout_line(oos, final),
              f"- Lookback picked each year: {picks}", "", "In-sample, each fixed lookback over the whole period (for reference only):", ""]
    lines += [f"- SMA {n}: {fmt(stats(r.dropna(), 365, RF))}" for n, r in by_n.items()]
    ens = trend.net_returns(closes, "ens", 15.0).reindex(oos.index)
    s_ens = stats(ens, 365, RF)
    lines += ["", f"- **A2 ensemble of all lookbacks (nothing tuned), same out-of-sample years**: {fmt(s_ens)}", "",
              "Stress test of the untuned ensemble (same years): higher fees and trading a full day late.", "",
              "| fees + slippage per trade | traded at signal close | traded one day late |", "|---|---|---|"]
    stress = {}
    for c in (15, 40, 70):
        cells = []
        for lag in (1, 2):
            st = stats(trend.net_returns(closes, "ens", float(c), lag=lag).reindex(oos.index), 365, RF)
            stress[f"{c}bps_lag{lag}"] = st
            cells.append(f"{st['cagr']*100:.1f}%/yr, worst drop {st['max_drawdown']*100:.0f}%")
        lines.append(f"| {c/100:.2f}% | " + " | ".join(cells) + " |")
    results["trend"] = {"oos": s_oos, "ensemble": s_ens, "buy_hold": s_bh, "picks": picks, "stress": stress}
    yearly = pd.DataFrame({"strategy": oos, "buy_hold": bh}).groupby(oos.index.year).apply(lambda d: (1 + d).prod() - 1)
    lines += ["", "Calendar-year returns (out-of-sample):", "", md_table(yearly.map(lambda x: f"{x*100:.1f}%"))]


def holdout_line(r: pd.Series, final: bool) -> str:
    if not final:
        return ""
    h = r[r.index >= HOLDOUT]
    return f"- 2026 holdout only: {fmt(stats(h, 365, RF))}" if len(h) > 30 else "- 2026 holdout: not enough data"


def run_multicoin(lines, start, end, results, final):
    section(lines, "E. Many coins at once (top 150 Binance perpetuals by volume, point in time, delisted coins included)")
    syms = U.list_um_symbols()
    pan = U.panel(syms, start, end)
    close, qvol = pan["close"], pan["qvol"]
    dv30 = qvol.rolling(30, min_periods=20).mean()
    ever = dv30.rank(axis=1, ascending=False).le(multicoin.TOP_N).any()
    held_syms = list(ever[ever].index)
    funding = U.funding_panel(held_syms, start, end, close.index).reindex(columns=close.columns)
    lines += [f"Universe: {len(syms)} USDT perpetual symbols in Binance's archive, {close.shape[1]} with data in the window, "
              f"{len(held_syms)} ever in the top {multicoin.TOP_N}.",
              "Costs: 5 bps fee + 3 to 25 bps slippage by liquidity on every weight change; funding paid by longs, received by shorts.",
              "Weights are held fixed between weekly rebalances (daily for E5). Rules were fixed before seeing any result: nothing tuned.", ""]
    btc_bh = close["BTCUSDT"].pct_change(fill_method=None).fillna(0)
    first = close.index[0] + pd.Timedelta(days=90)
    rows = {"BTC buy and hold": btc_bh}
    names = {"E1": "E1 momentum, long only", "E2": "E2 momentum + BTC trend filter", "E3": "E3 momentum, long-short",
             "E4": "E4 multi-factor, long-short", "E5": "E5 daily reversal, long-short",
             "E6": "E6 machine-learning ranker, long-short", "E7": "E7 machine-learning ranker, long only + BTC trend filter"}
    results["multicoin"] = {}
    for k, label in names.items():
        try:
            r, info = multicoin.backtest(close, qvol, funding, k)
            rows[label] = r
            dev = r[(r.index >= first) & (r.index < HOLDOUT)]
            st = stats(dev, 365, RF)
            results["multicoin"][k] = {"dev": st, **info}
            lines.append(f"- **{label}**: {fmt(st)}")
            lines.append(f"  - avg {info['avg_positions']:.0f} positions, turnover {info['annual_turnover']:.0f}x/yr, "
                         f"{info['coins_ever_held']} coins ever held ({info['delisted_coins_ever_held']} since delisted), "
                         f"largest position {info['max_position_share_of_daily_volume']*100:.2f}% of that coin's daily volume at $100k")
            hl = holdout_line(r, final)
            if hl:
                lines.append("  " + hl)
        except Exception as e:  # noqa: BLE001
            lines.append(f"- {label}: failed ({e})")
    lines.append(f"- BTC buy and hold, same dates: {fmt(stats(btc_bh[(btc_bh.index >= first) & (btc_bh.index < HOLDOUT)], 365, RF))}")
    df = pd.DataFrame(rows)
    df = df[df.index >= first]
    yearly = df.groupby(df.index.year).apply(lambda d: (1 + d).prod() - 1)
    lines += ["", "Calendar-year returns:", "", md_table(yearly.map(lambda x: f"{x*100:.0f}%"))]


def run_carry(lines, start, end, results):
    section(lines, "B. Funding-rate carry (long spot + short perp, walk-forward)")
    data = {}
    for a in CARRY_ASSETS:
        sp = B.klines(a, "1d", start, end, "spot")["close"]
        pp = B.klines(a, "1d", start, end, "um")["close"]
        f = B.funding(a, start, end)
        if len(sp) and len(pp) and len(f):
            data[a] = {"spot": sp, "perp": pp, "funding": f}
    fs = carry.funding_summary(data)
    oos, picks, by_e = carry.walk_forward(data)
    s_oos = stats(oos, 365, RF)
    lines += ["Costs: 10 bps fee + 3 bps slippage per leg each time a position opens or closes; capital = spot + 1/3 margin on the perp.",
              "", "Average annualized funding paid to shorts, by year:", "", md_table(fs.map(lambda x: "" if pd.isna(x) else f"{x*100:.1f}%")), "",
              f"- **Walk-forward (out-of-sample)**: {fmt(s_oos)}", f"- Entry threshold picked each year: {picks}", "",
              "In-sample by entry threshold (reference only):", ""]
    lines += [f"- enter above {e*100:.0f}%/yr: {fmt(stats(r.dropna(), 365, RF))}" for e, r in by_e.items()]
    yearly = oos.groupby(oos.index.year).apply(lambda d: (1 + d).prod() - 1)
    lines += ["", "Calendar-year returns (out-of-sample): " + ", ".join(f"{y}: {v*100:.1f}%" for y, v in yearly.items())]
    results["carry"] = {"oos": s_oos, "picks": picks, "funding_by_year": fs.to_dict()}


def _split(allev: pd.Series, final: bool):
    """Dev mode: drop the holdout, split the rest in half. Final mode: train on all pre-holdout, test on holdout."""
    if final:
        return HOLDOUT
    return kalshi.split_half(allev[allev.index < HOLDOUT].index)


def _dev_only(ev_by: dict, final: bool) -> dict:
    return ev_by if final else {k: v[v.index < HOLDOUT] for k, v in ev_by.items()}


def _best_on_train(ev_by_param: dict, split):
    scores = {}
    for p, ev in ev_by_param.items():
        tr = ev[ev.index < split]
        scores[p] = tr.mean() if len(tr) >= 30 else -np.inf
    return max(scores, key=scores.get)


def run_favorites(lines, results, max_events, final=False):
    section(lines, "C. Kalshi favorites (buy the side priced in a favorite band, at the ask, paying the taker fee)")
    bands = [(70, 85), (80, 92), (85, 95), (90, 97), (93, 98)]
    snaps = []
    for s, (hb, suffix) in FAV_SERIES.items():
        try:
            sn = kalshi.snapshots(s, hb, max_events=max_events, holdout=HOLDOUT, final=final, min_close=KALSHI_START,
                                  event_suffix=suffix, keep=lambda g: g.iloc[:: max(1, len(g) // 6)])
            lines.append(f"- {s} ({hb:g}h before close): {sn['event_ticker'].nunique() if len(sn) else 0} events, {len(sn)} market snapshots")
            if len(sn):
                sn["series"] = s
                snaps.append(sn)
        except Exception as e:  # keep going if one series is missing
            lines.append(f"- {s}: skipped ({e})")
    if not snaps:
        lines.append("No Kalshi data available.")
        return
    snap = pd.concat(snaps, ignore_index=True)
    snap = snap[snap["yes_ask"] < 100]
    snap.to_csv(OUT / "kalshi_snapshots.csv", index=False)
    ev_by = _dev_only({b: kalshi.event_level(kalshi.favorites_trades(snap, *b)) for b in bands}, final)
    allev = pd.concat(ev_by.values())
    split = _split(allev, final)
    best = _best_on_train(ev_by, split)
    test = ev_by[best][ev_by[best].index >= split]
    lines += ["", f"Train/test split at {str(split)[:10]}. Band chosen on train: {best[0]}-{best[1]}c.", "",
              f"- **Test half (out-of-sample)**: {json.dumps(kalshi.summarize(test))}", "", "All bands, whole sample (reference):", ""]
    lines += [f"- {b[0]}-{b[1]}c: {json.dumps(kalshi.summarize(ev))}" for b, ev in ev_by.items()]
    results["favorites"] = {"band": best, "test": kalshi.summarize(test)}
    return snap


def run_btc_model(lines, results, start, end, max_events, final=False, hours_before=2.0):
    section(lines, f"D. Kalshi daily Bitcoin contracts vs a spot + volatility model ({hours_before:g}h before close)")
    btc = B.klines("BTCUSDT", "1h", start, end)["close"]
    btc.index = btc.index + pd.Timedelta(hours=1)  # a bar's close is known at the end of the hour

    def near_spot(g):
        t = g["close_time"].iloc[0] - pd.Timedelta(hours=hours_before)
        h = btc[btc.index <= t]
        if h.empty:
            return g.iloc[0:0]
        s = h.iloc[-1]
        k = g["floor_strike"].fillna(g["cap_strike"])
        return g.loc[(k / s - 1).abs().sort_values().index[:8]]

    snap = kalshi.snapshots("KXBTCD", hours_before, max_events=max_events, holdout=HOLDOUT, final=final,
                            min_close=KALSHI_START, event_suffix="17", keep=near_spot)
    if snap.empty:
        lines.append("No Kalshi KXBTCD data available.")
        return
    snap = snap[snap["yes_ask"] < 100]
    margins = [0.0, 2.0, 4.0, 6.0, 10.0]
    iv = None
    try:  # options-implied volatility (Deribit DVOL): Kalshi odds vs the options market
        from .data import deribit
        iv = deribit.dvol("BTC", pd.Timestamp(start + "-01", tz="UTC"), pd.Timestamp.now(tz="UTC"))
        iv.index = iv.index + pd.Timedelta(hours=1)  # the hour's close is known at its end
        if not final:
            iv = iv[iv.index < HOLDOUT]
    except Exception as e:  # noqa: BLE001
        lines.append(f"(Options-implied volatility unavailable: {e})")
    if iv is not None and len(iv):
        tr_iv = kalshi.btc_model_trades(snap, btc, hours_before, margin=-1e9, implied_vol=iv)
        if not tr_iv.empty:
            b_iv = float(((tr_iv["model_p"] - tr_iv["y"]) ** 2).mean())
            lines += [f"Options-implied version (Deribit DVOL): Brier score {b_iv:.4f} on {len(tr_iv)} contracts.", ""]
            results["btc_model_brier_iv"] = b_iv
            ev_iv = _dev_only({m: kalshi.event_level(kalshi.btc_model_trades(snap, btc, hours_before, m, implied_vol=iv))
                               for m in margins}, final)
            alliv = pd.concat([e for e in ev_iv.values() if len(e)])
            if len(alliv):
                sp = _split(alliv, final)
                bm = _best_on_train(ev_iv, sp)
                tst = ev_iv[bm][ev_iv[bm].index >= sp]
                lines += [f"- **Options-implied model, test half**: margin {bm}c, {json.dumps(kalshi.summarize(tst))}"]
                lines += [f"  - margin {m}c, whole sample: {json.dumps(kalshi.summarize(ev))}" for m, ev in ev_iv.items()]
                results["btc_model_iv"] = {"margin": bm, "test": kalshi.summarize(tst),
                                           "all": {str(m): kalshi.summarize(ev) for m, ev in ev_iv.items()}}
                lines.append("")
    all_tr = kalshi.btc_model_trades(snap, btc, hours_before, margin=-1e9)
    if not all_tr.empty:
        brier_m = float(((all_tr["model_p"] - all_tr["y"]) ** 2).mean())
        brier_k = float(((all_tr["mid_p"] - all_tr["y"]) ** 2).mean())
        lines += [f"Calibration on {len(all_tr)} contracts (lower is better): Brier score model {brier_m:.4f} vs Kalshi mid price {brier_k:.4f}.", ""]
        results["btc_model_brier"] = {"model": brier_m, "kalshi_mid": brier_k}
    ev_by = _dev_only({m: kalshi.event_level(kalshi.btc_model_trades(snap, btc, hours_before, m)) for m in margins}, final)
    allev = pd.concat([e for e in ev_by.values() if len(e)])
    split = _split(allev, final)
    best = _best_on_train(ev_by, split)
    test = ev_by[best][ev_by[best].index >= split]
    lines += [f"Train/test split at {str(split)[:10]}. Edge margin chosen on train: {best}c.", "",
              f"- **Test half (out-of-sample)**: {json.dumps(kalshi.summarize(test))}", "", "All margins, whole sample (reference):", ""]
    lines += [f"- margin {m}c: {json.dumps(kalshi.summarize(ev))}" for m, ev in ev_by.items()]
    results["btc_model"] = {"margin": best, "test": kalshi.summarize(test),
                            "all": {str(m): kalshi.summarize(ev) for m, ev in ev_by.items()}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", default="2020-01")
    ap.add_argument("--end", default=B.today_month())
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--only", default="", help="comma list of: trend,carry,favorites,btc,multicoin")
    ap.add_argument("--final", action="store_true", help="include the 2026 holdout (run once, at the end)")
    ap.add_argument("--debug-kalshi", action="store_true", help="also save raw samples of Kalshi responses")
    a = ap.parse_args()
    if not a.final:  # development runs never see the holdout
        a.end = min(a.end, (HOLDOUT - pd.Timedelta(days=1)).strftime("%Y-%m"))
    OUT.mkdir(exist_ok=True)
    if a.debug_kalshi:
        from .debug_kalshi import main as dbg
        dbg(OUT / "kalshi_debug.json")
        print("done: kalshi debug", flush=True)
    max_events = 60 if a.quick else 200
    only = set(filter(None, a.only.split(","))) or {"trend", "carry", "favorites", "btc", "multicoin"}
    lines, results = ["# Backtest report", "", f"Data window {a.start} to {a.end} ({'FINAL run, includes the 2026 holdout' if a.final else 'development run, 2026 holdout excluded'}). Every number below is net of fees and slippage."], {}
    jobs = [("trend", lambda: run_trend(lines, a.start, a.end, results, a.final)),
            ("carry", lambda: run_carry(lines, a.start, a.end, results)),
            ("favorites", lambda: run_favorites(lines, results, max_events, a.final)),
            ("btc", lambda: run_btc_model(lines, results, "2023-06", a.end, max_events, a.final)),
            ("multicoin", lambda: run_multicoin(lines, "2021-01", a.end, results, a.final))]
    for name, job in jobs:
        if name not in only:
            continue
        try:
            job()
        except Exception:
            lines += ["", f"**{name} failed:**", "```", traceback.format_exc()[-2000:], "```"]
        print(f"done: {name}", flush=True)
    tag = ("-" + a.only.replace(",", "_")) if a.only else ""
    (OUT / f"REPORT{tag}.md").write_text("\n".join(lines) + "\n")
    (OUT / f"results{tag}.json").write_text(json.dumps(results, indent=2, default=str))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
