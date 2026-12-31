"""Performance statistics. All inputs are simple (not log) periodic returns."""
from __future__ import annotations

import numpy as np
import pandas as pd


def stats(r: pd.Series, periods_per_year: float = 365.0, rf_annual: float = 0.0) -> dict:
    r = pd.Series(r).dropna()
    if len(r) < 2:
        return {"n": len(r)}
    eq = (1 + r).cumprod()
    years = len(r) / periods_per_year
    cagr = eq.iloc[-1] ** (1 / years) - 1 if eq.iloc[-1] > 0 else -1.0
    rf = (1 + rf_annual) ** (1 / periods_per_year) - 1
    ex = r - rf
    sd = ex.std(ddof=1)
    sharpe = float(ex.mean() / sd * np.sqrt(periods_per_year)) if sd > 0 else float("nan")
    dd = (eq / eq.cummax() - 1).min()
    # t-stat of mean excess return (is the edge distinguishable from zero?)
    t = float(ex.mean() / (sd / np.sqrt(len(ex)))) if sd > 0 else float("nan")
    return {
        "n": int(len(r)),
        "start": str(r.index[0])[:10],
        "end": str(r.index[-1])[:10],
        "total_return": float(eq.iloc[-1] - 1),
        "cagr": float(cagr),
        "vol": float(r.std(ddof=1) * np.sqrt(periods_per_year)),
        "sharpe": sharpe,
        "max_drawdown": float(dd),
        "t_stat": t,
    }


def fmt(s: dict) -> str:
    if "cagr" not in s:
        return f"n={s.get('n', 0)} (not enough data)"
    return (f"{s['start']}→{s['end']}  CAGR {s['cagr']*100:6.1f}%  Sharpe {s['sharpe']:5.2f}  "
            f"MaxDD {s['max_drawdown']*100:6.1f}%  vol {s['vol']*100:5.1f}%  t={s['t_stat']:.2f}")
