"""Round 6: the ideas Codex (gpt-6.3-astra, via Abs's Mac) proposed in PR #3, each tested as one frozen rule.

    python -m tradelab.round6

Every rule below was written down from research/ROUND4-IDEAS-CODEX.md before any return was computed, with no tuning
and one version each (11 new trials). Because each rule is fixed in advance there is no selection, so all periods are
reported at once: 2018-21, 2022-24, 2025 and 2026, plus 2018 onward.

Crypto rules hold Coinbase spot (BTC-USD or ETH-USD) or US dollars; dollars on an exchange earn nothing. Costs 0.60% a
side (Coinbase Advanced maker tier), stressed at 1.20% (taker) with a one-day delay. External data is used two days
after its date. ETF rules (R1, R2) use Yahoo prices with dividends, 0.05% a side; idle money earns T-bills.

  1 inventory   BTC: 30-day net withdrawals from exchanges / exchange supply 30 days earlier > 2% -> in; <= 0 -> out.
  2 real_yield  BTC: 10-year real yield (FRED DFII10) down 0.40 points or more over 63 readings -> in; change >= 0 -> out.
  3 cftc        BTC: CME Bitcoin asset managers' (long - short) / open interest up more than 5 points over 4 reports
                -> in; change <= 0 -> out. Checked each Monday after the Friday release.
  4 eth_supply  ETH (from Oct 2022): 60-day supply growth < -0.05% -> in; > +0.05% -> out.
  5 rebalance   BTC: start 50% BTC / 50% dollars; each Monday, back to 50/50 only if BTC is under 35% or over 65%.
  6 miner       BTC: arm when 14-day average hash rate < 90% of its 60-day average; buy on the first cross back above
                the 60-day average; hold 90 days.
  7 eth_tx      ETH: 28-day ETH / BTC transaction count > 115% of its 365-day median -> in; below the median -> out.
  8 absorption  BTC: yesterday's down-hours traded more than twice their 60-day median, yet the day closed in the top
                quarter of its range and within +-2% -> hold 14 days (Coinbase hourly candles).
  R1 coin_biti  Each Monday, if Coinbase BTC+ETH dollar volume over the last 7 days beat the median of the 8 weeks before,
                hold COIN and the inverse Bitcoin fund BITI (sized 1 : COIN's 60-day Bitcoin beta, so Bitcoin cancels)
                until Friday's close; otherwise T-bills.
  R2 mara_biti  At each Bitcoin difficulty change smaller than the median of the previous 6, hold MARA and BITI (beta
                sized as R1) for 10 trading days, starting two days after the change.
Not tested: R3 (ETF flow data blocks scripts), R4 and R5 (need Kraken trade counts and EUR volumes not available keyless).

Pass test (Codex's, all must hold): at the stressed cost, beats T-bills by 3 points a year; beats holding the same coin
for the same share of the time; worst drop no more than 30%; beats T-bills in at least two of 2022-24, 2025 and 2026.
Nothing here connects to an exchange or account, holds keys or places orders.
"""
from __future__ import annotations

import io
import json
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

from . import round2 as R2
from . import round5 as R5
from . import sweep as S
from .data import coinbase as CB
from .data import signals as SG
from .data.http import MIN_GAP, get_bytes, get_json
from .metrics import stats

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "round6"
PRIOR_TRIALS = 2527 + 1206 + 35 + 8502 + 29 + 142
COST, STRESS, ETF_COST = 0.006, 0.012, 0.0005
LAG = 2
START = "2017-06-01"
PERIODS = {"2018_21": ("2018-01-01", "2021-12-31"), "2022_24": ("2022-01-01", "2024-12-31"),
           "2025": ("2025-01-01", "2025-12-31"), "2026": ("2026-01-01", "2026-12-31"), "2018_26": ("2018-01-01", "2026-12-31")}
CM = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
MIN_GAP["community-api.coinmetrics.io"] = 0.7
MIN_GAP["www.cftc.gov"] = 1.0
MIN_GAP["api.blockchain.info"] = 1.0


# --------------------------------------------------------------------------- data

def coinmetrics(asset: str, metrics: list[str]) -> pd.DataFrame:
    cols = {}
    for m in metrics:  # one metric a request, so a metric the free tier lacks doesn't sink the others
        url = f"{CM}?assets={asset}&metrics={m}&frequency=1d&start_time=2015-01-01&page_size=10000"
        rows = []
        try:
            while url:
                js = get_json(url, cache=False)
                rows += js.get("data", [])
                url = js.get("next_page_url")
        except Exception as e:  # noqa: BLE001
            print("Coin Metrics", asset, m, "unavailable:", e)
        if rows:
            s = pd.Series({r["time"]: r.get(m) for r in rows}, dtype=object)
            s = pd.to_numeric(s, errors="coerce")
            s.index = pd.to_datetime(s.index, utc=True).normalize()
            cols[m] = s[~s.index.duplicated(keep="last")]
    return pd.DataFrame(cols)


def cftc_btc() -> pd.Series:
    """Asset managers' net position as a share of open interest, CME Bitcoin (code 133741), indexed by the first Monday
    the report could be used (report date is a Tuesday; release the following Friday)."""
    parts = []
    for y in range(2017, pd.Timestamp.now().year + 1):
        raw = get_bytes(f"https://www.cftc.gov/files/dea/history/fut_fin_txt_{y}.zip", cache=y < pd.Timestamp.now().year,
                        missing_ok=True, retries=3)
        if not raw:
            continue
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            for n in z.namelist():
                df = pd.read_csv(z.open(n), low_memory=False)
                parts.append(df)
    if not parts:
        return pd.Series(dtype=float)
    df = pd.concat(parts, ignore_index=True)
    code = df["CFTC_Contract_Market_Code"].astype(str).str.strip()
    df = df[code == "133741"]
    date_col = next(c for c in df.columns if c.startswith("Report_Date_as_YYYY"))
    t = pd.to_datetime(df[date_col], utc=True)
    net = (pd.to_numeric(df["Asset_Mgr_Positions_Long_All"], errors="coerce")
           - pd.to_numeric(df["Asset_Mgr_Positions_Short_All"], errors="coerce")) / pd.to_numeric(df["Open_Interest_All"], errors="coerce")
    s = pd.Series(net.values, index=t + pd.Timedelta(days=6)).sort_index()  # Tuesday data -> usable the next Monday
    return s[~s.index.duplicated(keep="last")]


def real_yield_10y() -> pd.Series:
    """10-year real Treasury yield: FRED DFII10, or the US Treasury's own daily real yield curve files if FRED times out."""
    try:
        s = SG.fred("DFII10")
        if len(s) > 500:
            return s
    except Exception as e:  # noqa: BLE001
        print("DFII10 from FRED unavailable:", e)
    parts = []
    for y in range(2015, pd.Timestamp.now().year + 1):
        url = ("https://home.treasury.gov/resource-center/data-chart-center/interest-rates/daily-treasury-rates.csv/"
               f"{y}/all?type=daily_treasury_real_yield_curve&field_tdr_date_value={y}&page&_format=csv")
        raw = get_bytes(url, cache=y < pd.Timestamp.now().year, retries=3, missing_ok=True)
        if raw:
            df = pd.read_csv(io.BytesIO(raw))
            col = next(c for c in df.columns if c.strip().upper() == "10 YR")
            parts.append(pd.Series(pd.to_numeric(df[col], errors="coerce").values, index=pd.to_datetime(df["Date"], utc=True)))
    return SG._daily(pd.concat(parts).dropna()) if parts else pd.Series(dtype=float)


def difficulty() -> pd.Series:
    js = get_json("https://api.blockchain.info/charts/difficulty?timespan=all&format=json&sampled=false", cache=False)
    s = pd.Series({pd.Timestamp(v["x"], unit="s", tz="UTC"): float(v["y"]) for v in js["values"]}).sort_index()
    return s[s.pct_change().abs().fillna(1) > 1e-4]  # one row per actual adjustment (about every two weeks)


def coinbase_hourly(product: str, start: str, end: str) -> pd.DataFrame:
    a, b = pd.Timestamp(start, tz="UTC"), pd.Timestamp(end, tz="UTC")
    today = pd.Timestamp.now(tz="UTC").normalize()
    out, t = [], a
    while t < b:
        u = min(t + pd.Timedelta(hours=299), b)
        url = (f"{CB.API}/products/{product}/candles?granularity=3600&start={t:%Y-%m-%dT%H:00:00Z}&end={u:%Y-%m-%dT%H:00:00Z}")
        try:
            js = get_json(url, cache=u < today - pd.Timedelta(days=2), missing_ok=True) or []
        except RuntimeError:
            js = []
        if isinstance(js, list):
            out += js
        t = u + pd.Timedelta(hours=1)
    df = pd.DataFrame(out, columns=["time", "low", "high", "open", "close", "volume"]).drop_duplicates("time")
    df.index = pd.to_datetime(df["time"], unit="s", utc=True)
    return df.sort_index().astype(float)


def load(final: bool = True) -> dict:
    end = pd.Timestamp.now(tz="UTC").normalize()
    idx = pd.date_range(pd.Timestamp(START, tz="UTC"), end, freq="D")
    d = {"idx": idx}
    for c in ("BTC-USD", "ETH-USD"):
        cd = CB.candles(c, "2016-01-01", f"{end:%Y-%m-%d}")
        cd.index = cd.index.normalize()
        d[c] = cd.reindex(idx)
    etf = R5.load(final=True, total_return=True, start=START, tickers=["COIN", "BITI", "MARA", "^IRX"])
    d["P"], d["cash"] = etf["P"].reindex(idx), etf["cash"].reindex(idx).fillna(S.RF / 365)
    d["cm_btc"] = coinmetrics("btc", ["FlowInExNtv", "FlowOutExNtv", "SplyExNtv", "HashRate", "TxCnt"])
    d["cm_eth"] = coinmetrics("eth", ["SplyCur", "TxCnt"])
    for k, fn in (("dfii10", real_yield_10y), ("cftc", cftc_btc), ("difficulty", difficulty)):
        try:
            d[k] = fn()
        except Exception as e:  # noqa: BLE001
            print(k, "unavailable:", e)
            d[k] = pd.Series(dtype=float)
    try:
        d["hourly"] = coinbase_hourly("BTC-USD", START, f"{end:%Y-%m-%d}")
    except Exception as e:  # noqa: BLE001
        print("hourly candles unavailable:", e)
        d["hourly"] = pd.DataFrame()
    for k in ("cm_btc", "cm_eth"):
        print(k, {c: (str(v.first_valid_index())[:10], str(v.last_valid_index())[:10]) for c, v in d[k].items()})
    print("cftc", len(d["cftc"]), "difficulty", len(d["difficulty"]), "dfii10", len(d["dfii10"]), "hourly", len(d["hourly"]))
    return d


# --------------------------------------------------------------------------- engine

def hysteresis(enter: pd.Series, exit_: pd.Series) -> pd.Series:
    state, out = 0.0, []
    for e, x in zip(enter.fillna(False), exit_.fillna(False)):
        if state == 0 and e:
            state = 1.0
        elif state == 1 and x:
            state = 0.0
        out.append(state)
    return pd.Series(out, index=enter.index)


def run_spot(d, coin: str, on: pd.Series, cost: float = COST, delay: int = 0, cash_rate=None) -> pd.Series:
    """Hold real coin units while `on` (decided at a day's close, traded at the next close), else dollars (0% or cash_rate)."""
    px = d[coin]["close"].reindex(d["idx"]).ffill()
    r = px.pct_change(fill_method=None).fillna(0.0)
    pos = on.reindex(d["idx"]).fillna(0.0).shift(1 + delay).fillna(0.0)
    cash = 0.0 if cash_rate is None else cash_rate
    return pos * r + (1 - pos) * cash - pos.diff().abs().fillna(pos) * cost


def lagged(s: pd.Series, idx) -> pd.Series:
    s = s.copy()
    s.index = s.index + pd.Timedelta(days=LAG)
    return s.reindex(idx.union(s.index)).ffill().reindex(idx)


def sig_inventory(d):
    cm = d["cm_btc"]
    if not {"FlowInExNtv", "FlowOutExNtv", "SplyExNtv"} <= set(cm):
        return None
    net = (cm["FlowOutExNtv"] - cm["FlowInExNtv"]).rolling(30).sum() / cm["SplyExNtv"].shift(30)
    x = lagged(net, d["idx"])
    return hysteresis(x > 0.02, x <= 0)


def sig_real_yield(d):
    s = d["dfii10"]
    if not len(s):
        return None
    ch = s.dropna().diff(63)
    x = lagged(ch, d["idx"])
    return hysteresis(x <= -0.40, x >= 0)


def sig_cftc(d):
    s = d["cftc"].dropna()
    if len(s) < 10:
        return None
    ch = s.diff(4)
    x = ch.reindex(d["idx"].union(ch.index)).ffill().reindex(d["idx"])
    return hysteresis(x > 0.05, x <= 0)


def sig_eth_supply(d):
    cm = d["cm_eth"]
    if "SplyCur" not in cm:
        return None
    g = cm["SplyCur"] / cm["SplyCur"].shift(60) - 1
    x = lagged(g, d["idx"])
    x[x.index < "2022-10-01"] = np.nan
    return hysteresis(x < -0.0005, x > 0.0005)


def sig_miner(d):
    cm = d["cm_btc"]
    if "HashRate" not in cm:
        return None
    h = cm["HashRate"]
    a14, a60 = h.rolling(14).mean(), h.rolling(60).mean()
    armed_raw, cross = lagged(a14 < 0.9 * a60, d["idx"]).fillna(False), lagged(a14 > a60, d["idx"]).fillna(False)
    on, armed, left = [], False, 0
    for t in d["idx"]:
        if left > 0:
            left -= 1
            on.append(1.0)
            continue
        if armed_raw.loc[t]:
            armed = True
        elif armed and cross.loc[t]:
            armed, left = False, 89
            on.append(1.0)
            continue
        on.append(0.0)
    return pd.Series(on, index=d["idx"])


def sig_eth_tx(d):
    e, b = d["cm_eth"].get("TxCnt"), d["cm_btc"].get("TxCnt")
    if e is None or b is None:
        return None
    ratio = e.rolling(28).sum() / b.rolling(28).sum()
    med = ratio.rolling(365).median()
    x, m = lagged(ratio, d["idx"]), lagged(med, d["idx"])
    return hysteresis(x > 1.15 * m, x < m)


def sig_absorption(d):
    h = d["hourly"]
    if not len(h):
        return None
    h = h.copy()
    h["ret"] = h["close"] / h["open"] - 1
    h["usd"] = h["close"] * h["volume"]
    day = h.index.normalize()
    neg_vol = h["usd"].where(h["ret"] < 0, 0.0).groupby(day).sum()
    agg = h.groupby(day).agg(high=("high", "max"), low=("low", "min"), close=("close", "last"), open=("open", "first"))
    rng = (agg["high"] - agg["low"]).replace(0, np.nan)
    pos_in_range = (agg["close"] - agg["low"]) / rng
    dret = agg["close"] / agg["close"].shift(1) - 1
    med = neg_vol.rolling(60).median().shift(1)
    fire = (neg_vol > 2 * med) & (pos_in_range >= 0.75) & dret.between(-0.02, 0.02)
    fire = fire.reindex(d["idx"]).fillna(False)
    on, left = [], 0
    for f in fire:
        if left > 0:
            left -= 1
            on.append(1.0)
        elif f:
            left = 13
            on.append(1.0)
        else:
            on.append(0.0)
    return pd.Series(on, index=d["idx"])


def rebalance_5050(d, cost=COST, band=(0.35, 0.65)):
    px = d["BTC-USD"]["close"].reindex(d["idx"]).ffill()
    r = px.pct_change(fill_method=None).fillna(0.0)
    w, out = 0.5, []
    first = True
    for t, x in r.items():
        g = w * x
        w = w * (1 + x) / (1 + g)
        c = 0.0
        if first:
            c, first = 0.5 * cost, False
        elif t.weekday() == 0 and not (band[0] <= w <= band[1]):
            c, w = abs(w - 0.5) * cost, 0.5
        out.append(g - c)
    return pd.Series(out, index=d["idx"])


def hold_5050(d, cost=COST):
    px = d["BTC-USD"]["close"].reindex(d["idx"]).ffill()
    eq = 0.5 + 0.5 * px / px.iloc[0]
    r = eq.pct_change().fillna(0.0)
    r.iloc[0] -= 0.5 * cost
    return r


def _beta(d, stock: str) -> pd.Series:
    rs = d["P"][stock].pct_change(fill_method=None)
    rb = d["BTC-USD"]["close"].reindex(d["idx"]).ffill().pct_change(fill_method=None)
    wk = rs.index.weekday < 5
    cov = rs[wk].rolling(60).cov(rb[wk])
    var = rb[wk].rolling(60).var()
    return (cov / var).clip(0, 3).reindex(d["idx"]).ffill()


def hedged_pair(d, stock: str, on: pd.Series, cost=ETF_COST, delay: int = 0) -> pd.Series:
    """Hold stock and BITI in 1 : beta (so the Bitcoin part cancels) while on; T-bills otherwise."""
    P = d["P"]
    if stock not in P or "BITI" not in P or P["BITI"].notna().sum() < 100:
        return None
    beta = _beta(d, stock).shift(1)
    ws, wb = 1 / (1 + beta), beta / (1 + beta)
    rs, rb = P[stock].pct_change(fill_method=None).fillna(0.0), P["BITI"].pct_change(fill_method=None).fillna(0.0)
    avail = P["BITI"].notna() & P[stock].notna()
    pos = (on.reindex(d["idx"]).fillna(0.0) * avail).shift(1 + delay).fillna(0.0)
    r = pos * (ws * rs + wb * rb) + (1 - pos) * d["cash"]
    return r - pos.diff().abs().fillna(pos) * cost * 2


def sig_coin_biti(d):
    vol = sum(d[c]["usd_volume"].reindex(d["idx"]).fillna(0.0) for c in ("BTC-USD", "ETH-USD"))
    wk = vol.rolling(7).sum()
    on = pd.Series(0.0, index=d["idx"])
    mondays = [t for t in d["idx"] if t.weekday() == 0]
    for t in mondays:
        last = wk.shift(1).get(t)  # the 7 days to Sunday
        prior = [wk.shift(1).get(t - pd.Timedelta(days=7 * k)) for k in range(1, 9)]
        if last is None or any(p is None or np.isnan(p) for p in prior) or np.isnan(last):
            continue
        if last > np.median(prior):
            on.loc[t:t + pd.Timedelta(days=3)] = 1.0  # bought at Monday's close, sold at Friday's close
    return on


def sig_mara_biti(d):
    diff = d["difficulty"]
    if len(diff) < 10:
        return None
    ch = diff.pct_change()
    on = pd.Series(0.0, index=d["idx"])
    busy_until = pd.Timestamp("1970-01-01", tz="UTC")
    trading = d["P"]["MARA"].dropna().index
    for i in range(7, len(ch)):
        t = ch.index[i]
        if ch.iloc[i] < ch.iloc[i - 6:i].median():
            start = t.normalize() + pd.Timedelta(days=2)
            days = trading[trading >= start][:10]
            if len(days) < 1 or days[0] <= busy_until:
                continue
            on.loc[days[0]:days[-1] - pd.Timedelta(days=1)] = 1.0
            busy_until = days[-1]
    return on


# --------------------------------------------------------------------------- run

def per_year(r, a, b):
    x = S.window(r, (a, b))
    if len(x) < 30:
        return np.nan
    return float((1 + x).prod() ** (365 / len(x)) - 1)


def summarize(name, base, stress, delayed, bench, cash, exposure, entries):
    row = {"idea": name, "days_in_market": round(float(exposure), 3), "entries": int(entries)}
    for k, (a, b) in PERIODS.items():
        row[f"per_year_{k}"] = per_year(base, a, b)
    for k in ("2018_26",):
        row[f"stressed_per_year_{k}"] = per_year(stress, *PERIODS[k])
        row[f"delayed_per_year_{k}"] = per_year(delayed, *PERIODS[k])
        row[f"matched_hold_per_year_{k}"] = per_year(bench, *PERIODS[k]) if bench is not None else np.nan
        row[f"tbills_per_year_{k}"] = per_year(cash, *PERIODS[k])
    x = S.window(stress, PERIODS["2018_26"])
    row["worst_drop_stressed"] = stats(x, 365, S.RF).get("max_drawdown") if len(x) > 30 else np.nan
    beats = sum(1 for k in ("2022_24", "2025", "2026")
                if per_year(stress, *PERIODS[k]) > per_year(cash, *PERIODS[k]))
    row["periods_beating_tbills"] = beats
    row["passes"] = bool(row["stressed_per_year_2018_26"] > row["tbills_per_year_2018_26"] + 0.03
                         and (bench is None or row["stressed_per_year_2018_26"] > row["matched_hold_per_year_2018_26"])
                         and (row["worst_drop_stressed"] or -1) >= -0.30 and beats >= 2
                         and row["delayed_per_year_2018_26"] > row["tbills_per_year_2018_26"])
    return row


def matched_hold(d, coin, on, cash):
    """Hold the coin a fixed share of the money equal to the rule's average time in market, the rest in dollars."""
    px = d[coin]["close"].reindex(d["idx"]).ffill()
    f = float(on.reindex(d["idx"]).fillna(0).mean())
    return f * px.pct_change(fill_method=None).fillna(0.0) + (1 - f) * cash


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    d = load()
    cash = d["cash"]
    zero = pd.Series(0.0, index=d["idx"])
    rows, curves = [], {}
    spot = {"1 exchange inventory depletion (BTC)": ("BTC-USD", sig_inventory),
            "2 real-yield easing (BTC)": ("BTC-USD", sig_real_yield),
            "3 CFTC asset-manager buying (BTC)": ("BTC-USD", sig_cftc),
            "4 ETH supply shrinking (ETH)": ("ETH-USD", sig_eth_supply),
            "6 miner recovery (BTC)": ("BTC-USD", sig_miner),
            "7 ETH/BTC transaction ratio (ETH)": ("ETH-USD", sig_eth_tx),
            "8 selling-pressure absorption (BTC)": ("BTC-USD", sig_absorption)}
    for name, (coin, fn) in spot.items():
        try:
            on = fn(d)
        except Exception as e:  # noqa: BLE001
            print(name, "failed:", e)
            on = None
        if on is None or on.sum() == 0:
            rows.append({"idea": name, "note": "data unavailable or never fired"})
            continue
        base, stress = run_spot(d, coin, on), run_spot(d, coin, on, STRESS)
        delayed = run_spot(d, coin, on, STRESS, delay=1)
        rows.append(summarize(name, base, stress, delayed, matched_hold(d, coin, on, zero), cash,
                              on.mean(), (on.diff() > 0).sum()))
        curves[name] = base
    base, stress = rebalance_5050(d), rebalance_5050(d, STRESS)
    row = summarize("5 BTC 50/50 band rebalancing", base, stress, stress, hold_5050(d, STRESS), cash, 0.5, 0)
    row["note"] = "benchmark is an untouched 50/50 start"
    rows.append(row)
    curves["5 BTC 50/50 band rebalancing"] = base
    for name, stock, fn in (("R1 Coinbase stock vs inverse Bitcoin on busy weeks", "COIN", sig_coin_biti),
                            ("R2 MARA vs inverse Bitcoin after easy difficulty", "MARA", sig_mara_biti)):
        try:
            on = fn(d)
            base = hedged_pair(d, stock, on) if on is not None else None
        except Exception as e:  # noqa: BLE001
            print(name, "failed:", e)
            base = None
        if base is None:
            rows.append({"idea": name, "note": "data unavailable"})
            continue
        stress = hedged_pair(d, stock, on, cost=ETF_COST * 3)
        delayed = hedged_pair(d, stock, on, cost=ETF_COST * 3, delay=1)
        avail = (on.reindex(d["idx"]).fillna(0) * d["P"]["BITI"].notna()).astype(float)
        rows.append(summarize(name, base, stress, delayed, None, cash, avail.mean(), (avail.diff() > 0).sum()))
        rows[-1]["note"] = "starts when BITI listed (Jun 2022)"
        curves[name] = base
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "ideas.csv", index=False)
    eq = pd.DataFrame({k: (100 * (1 + S.window(v, ("2018-01-01", "2026-12-31"))).cumprod()).resample("ME").last()
                       for k, v in curves.items()})
    eq.to_csv(OUT / "ideas_100.csv")
    n = PRIOR_TRIALS + len(rows)
    (OUT / "meta.json").write_text(json.dumps({"trials_total": n, "new_trials": len(rows)}, indent=1))
    with open(ROOT / "results" / "ROUND6.md", "w") as fh:
        fh.write("# Round 6: Codex's ideas, one frozen rule each\n\n" + (__doc__ or "") + "\n\n" + R2.md(df, False) + "\n")
    print(df.to_string())


if __name__ == "__main__":
    main()
