"""Independent check of the momentum leader in QuantConnect's LEAN engine.

    python -m tradelab.lean_check prepare   # write lean/data/*.csv and results/lean/ours_daily.csv
    python -m tradelab.lean_check compare   # read LEAN's log, compare with our engine, write results/lean/LEAN.md

LEAN itself runs in Docker on GitHub (see .github/workflows/lean.yml). No QuantConnect account or broker is used.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import sweep as S
from .metrics import stats

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "lean" / "data"
OUT = ROOT / "results" / "lean"


def prepare():
    from . import round2 as R2
    d = S.load(final=True)
    DATA.mkdir(parents=True, exist_ok=True)
    OUT.mkdir(parents=True, exist_ok=True)
    dv30 = d["qvol"].rolling(30, min_periods=20).mean()
    ever = dv30.rank(axis=1, ascending=False).le(120).any()
    for s in ever[ever].index:
        df = pd.DataFrame({"close": d["close"][s], "qvol": d["qvol"][s], "funding": d["funding"][s]}).dropna(subset=["close"])
        df.index = df.index.strftime("%Y-%m-%d")
        df.to_csv(DATA / f"{s.lower()}.csv", header=False, float_format="%.10g")
    W, R = R2.leader_weights(d)
    r = S._run_weights(d, W, R)
    r.rename("ours").to_csv(OUT / "ours_daily.csv", index_label="date")
    print(f"wrote {int(ever.sum())} coins")


def compare(log_path: str):
    eq = {}
    for line in Path(log_path).read_text(errors="ignore").splitlines():
        if "EQ," in line:
            _, dt, v = line[line.index("EQ,"):].strip().split(",")[:3]
            eq[dt] = float(v)
    lean = pd.Series(eq, dtype=float)
    lean.index = pd.to_datetime(lean.index, utc=True)
    lean = lean.sort_index()
    OUT.mkdir(parents=True, exist_ok=True)
    lean.rename("lean_equity").to_csv(OUT / "lean_daily.csv", index_label="date")
    lean_r = lean.pct_change().dropna()
    ours = pd.read_csv(OUT / "ours_daily.csv", index_col=0, parse_dates=True)["ours"]
    ours.index = pd.to_datetime(ours.index, utc=True)
    both = pd.concat({"LEAN": lean_r, "ours": ours}, axis=1).dropna()
    rows = []
    for label, w in (("2022-24", S.TRAIN), ("2025", S.VAL), ("2026 to date", S.HOLD), ("2022 to date", ("2022-01-01", "2026-12-31"))):
        x = S.window(both, w) if isinstance(w, tuple) else both
        if len(x) < 20:
            continue
        a, b = stats(x["LEAN"], 365, S.RF), stats(x["ours"], 365, S.RF)
        rows.append({"period": label, "LEAN_total_return": float((1 + x["LEAN"]).prod() - 1),
                     "ours_total_return": float((1 + x["ours"]).prod() - 1),
                     "LEAN_worst_drop": a.get("max_drawdown"), "ours_worst_drop": b.get("max_drawdown"),
                     "daily_correlation": float(x["LEAN"].corr(x["ours"]))})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "comparison.csv", index=False)
    lags = {k: float(both["LEAN"].shift(k).corr(both["ours"])) for k in (-2, -1, 0, 1, 2)}
    weekly = (1 + both).resample("W").prod() - 1
    print("daily correlation by lag (LEAN shifted):", lags, "weekly correlation:", float(weekly["LEAN"].corr(weekly["ours"])))
    m = (100 * (1 + S.window(both, ("2022-01-01", "2026-12-31"))).cumprod()).resample("ME").last()
    m.to_csv(OUT / "monthly_100.csv", index_label="month")
    lines = ["# Momentum leader: LEAN engine vs our backtester", "",
             "| period | LEAN | ours | LEAN worst drop | ours worst drop | daily correlation |", "|---|---|---|---|---|---|"]
    for r in rows:
        lines.append(f"| {r['period']} | {r['LEAN_total_return']:+.1%} | {r['ours_total_return']:+.1%} | "
                     f"{r['LEAN_worst_drop']:.0%} | {r['ours_worst_drop']:.0%} | {r['daily_correlation']:.2f} |")
    (OUT / "LEAN.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    prepare() if sys.argv[1] == "prepare" else compare(sys.argv[2])
