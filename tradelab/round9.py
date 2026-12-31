"""Round 9: a structured brainstorm, then tests of the new ideas that free data allows.

    python -m tradelab.round9

How the ideas were found (the way hard problems get attacked):
  1. Change the question: not "where is the price going" but "who has to trade at a known time, whatever the price".
  2. Look for an invariant: prices that should agree but sometimes don't.
  3. Solve a smaller case first: one fund, one event type.
  4. Work backward from rounds 1-8: fees ate frequent crypto trading, shorting isn't available, and rules fit to 2022-24
     broke in 2025. So: few trades, long only (inverse funds where a short is needed), and picked on old data.
BRAINSTORM below lists every idea with its reason and what happened to it.

Protocol (new for this round): every rule is fixed from its paper, picked on 2005-21 (history no earlier round ranked on),
then checked on 2022-24, 2025 and 2026. "Held up" = beat T-bills and the same fund held for the same share of the time in
2005-21, and beat T-bills in 2022-24 and in 2025. Then one combination of everything that cleared 2005-21, weighted
by 2005-21 risk and levered to 15% volatility using 2005-21 only, is checked on 2022-26.
ETFs at 0.05% a trade (0.01% for SPY, QQQ, IWM, TLT, which trade with one-cent spreads); idle money earns T-bills;
leverage above 1x borrows at T-bills + 1.5%. Nothing here connects to an exchange or account, holds keys or places orders.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from . import round2 as R2
from . import round7 as R7
from . import round8 as R8
from . import sweep as S
from .data.http import get_bytes, get_json
from .metrics import stats

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "round9"
PRIOR_TRIALS = R8.PRIOR_TRIALS + 12
TIGHT = {"SPY", "QQQ", "IWM", "TLT"}
TICKERS = ["SPY", "QQQ", "IWM", "TLT", "SSO", "QLD", "XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY",
           "CL=F", "^VIX", "^IRX"]
EARLY = ("2005-01-01", "2021-12-31")

BRAINSTORM = [
    # (idea, reason it could work, status)
    ("Month-end pension rebalancing (stocks vs Treasuries)", "Pension and balanced funds must sell the winner of stocks vs bonds near month-end (Harvey, Mazzoleni & Melone 2024)", "Tested"),
    ("Pre-FOMC drift", "Stocks rose in the day before Fed announcements as dealers' inventory risk falls (Lucca & Moench 2015)", "Tested"),
    ("Pre-holiday effect", "Shorts close before long weekends; documented since Ariel 1990", "Tested"),
    ("Treasury auction cycle", "Dealers must absorb new supply, so Treasuries dip before auctions and recover after (Lou, Yan & Zhang 2013)", "Tested"),
    ("Year-end small caps", "Tax-loss selling pushes small caps down into mid-December, then they recover (January effect)", "Tested"),
    ("Buy fear: VIX above 30", "When volatility spikes, forced de-leveraging overshoots and stocks recover over the next month", "Tested"),
    ("Buy fear: VIX jumps 20% in a day", "Same forced selling, caught on the day it happens", "Tested"),
    ("Oil predicts stocks", "Investors react slowly to oil news, so a falling oil month predicts higher stocks (Driesprong, Jacobsen & Maat 2008)", "Tested"),
    ("Weekly sector reversal", "Liquidity providers get paid for absorbing a week's one-sided sector selling (short-term reversal)", "Tested"),
    ("Halloween with 2x leverage", "Stocks earned most of their gains November to April (Bouman & Jacobsen 2002); leverage only in the good half", "Tested"),
    ("Combination of everything that clears 2005-21", "Several small, unrelated edges add up; leverage the mix, not one edge", "Tested"),
    ("S&P 500 additions", "Index funds must buy added stocks on the effective date", "Cut: free lists give effective dates, not the announcement dates the trade needs"),
    ("Russell reconstitution in June", "Index funds must rebalance small caps on one known Friday", "Cut: the effect reversed after FTSE Russell changed its timing; too few events (one a year)"),
    ("Leveraged ETF end-of-day rebalancing", "3x funds must buy into the close on up days", "Cut: needs minute data, which isn't free for past years"),
    ("Bitcoin ETF creations and redemptions", "Authorized participants must buy or sell Bitcoin for flows", "Cut: the only free flow source blocks scripts (round 6)"),
    ("Futures roll (oil, VIX)", "Funds like USO must roll on known days", "Partly tested: VIX roll via SVXY in round 8; oil roll needs futures curves"),
    ("Options expiry pinning", "Dealers' hedging pins prices near big strikes", "Tested in round 7 (option-expiration week): failed"),
    ("Token unlocks", "Insiders get large token unlocks on known dates and sell", "Cut: unlock calendars are paid data"),
    ("Coinbase futures funding resets", "Hourly funding forces the crowded side to pay", "Tested as hedged staked Ether (rounds 4-5), now paper trading"),
    ("Coinbase spot vs US futures vs CME basis", "Prices that must converge at expiry", "Tested in rounds 2-4: about T-bills or less after costs"),
    ("IBIT premium or discount to Bitcoin", "An ETF must trade near its net asset value", "Cut: authorized participants keep it within a few hundredths of a percent"),
    ("GBTC and ETHE discounts", "Closed-end trust discounts closed when they became ETFs", "Cut: a one-off event that can't repeat"),
    ("Options-implied odds vs Kalshi odds", "Two prices for the same Bitcoin level must agree", "Paused: prediction markets are on hold"),
    ("Strategy-company premium (MSTR vs its Bitcoin)", "The premium to its Bitcoin should mean-revert", "Cut: needs its Bitcoin holdings history, which isn't a clean free series"),
    ("Long-short crypto momentum with inverse funds", "Binance momentum's edge came from the short side", "Cut: only Bitcoin and Ether have inverse funds; round 3 tested US futures coins"),
    ("Volatility decay of leveraged ETF pairs", "Holding both 3x long and 3x short loses to decay, so shorting both earns it", "Cut: needs shorting"),
    ("More crypto timing rules", "", "Cut: rounds 1-8 tested thousands; Coinbase fees make frequent trading lose"),
    ("More moving-average or momentum grids", "", "Cut: rounds 1-8 show their settings don't carry from one period to the next"),
]


# --------------------------------------------------------------------------- data

def fomc_dates() -> list[pd.Timestamp]:
    """Scheduled FOMC statement days (the last day of each scheduled meeting) from the Fed's own calendar pages."""
    months = "January|February|March|April|May|June|July|August|September|October|November|December"
    pat = re.compile(rf"({months})(?:/({months}))?\s+(\d{{1,2}})(?:-(\d{{1,2}}))?\s*(\*|\(unscheduled\)|Meeting)?", re.I)
    out = set()
    pages = [f"https://www.federalreserve.gov/monetarypolicy/fomchistorical{y}.htm" for y in range(2004, 2021)]
    pages.append("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm")
    for url in pages:
        try:
            html = get_bytes(url, cache=True, retries=3, missing_ok=True)
        except Exception as e:  # noqa: BLE001
            print("FOMC page unavailable:", url, e)
            continue
        if not html:
            continue
        text = re.sub(r"<[^>]+>", " ", html.decode("utf-8", "ignore"))
        text = re.sub(r"\s+", " ", text)
        if "fomchistorical" in url:
            y = int(url[-8:-4])
            for m in re.finditer(rf"({months})(?:/({months}))?\s+(\d{{1,2}})(?:-(\d{{1,2}}))?\s+(Meeting)\s*-\s*{y}", text):
                mon = m.group(2) or m.group(1)
                day = int(m.group(4) or m.group(3))
                out.add(pd.Timestamp(f"{y}-{mon}-{day}", tz="UTC"))
        else:
            for block in re.split(r"(\d{4}) FOMC Meetings", text)[1:]:
                pass
            parts = re.split(r"(20\d\d) FOMC Meetings", text)
            for i in range(1, len(parts) - 1, 2):
                y = int(parts[i])
                for m in pat.finditer(parts[i + 1]):
                    if m.group(5) and "unscheduled" in m.group(5).lower():
                        continue
                    mon = m.group(2) or m.group(1)
                    day = int(m.group(4) or m.group(3))
                    try:
                        out.add(pd.Timestamp(f"{y}-{mon}-{day}", tz="UTC"))
                    except ValueError:
                        pass
    return sorted(t for t in out if t.year >= 2004)


def auction_dates() -> list[pd.Timestamp]:
    """10- and 30-year Treasury auctions (new issues and reopenings) from Treasury's Fiscal Data API."""
    base = "https://api.fiscaldata.treasury.gov/services/api/fiscal_service/v1/accounting/od/auctions_query"
    out = set()
    for term in ("10-Year", "30-Year", "29-Year 11-Month", "29-Year 10-Month", "9-Year 11-Month", "9-Year 10-Month"):
        page = 1
        while True:
            url = f"{base}?filter=security_term:eq:{term}&fields=auction_date&page[size]=1000&page[number]={page}"
            try:
                js = get_json(url, cache=False)
            except Exception as e:  # noqa: BLE001
                print("auctions unavailable:", term, e)
                break
            for r in js.get("data", []):
                if r.get("auction_date"):
                    out.add(pd.Timestamp(r["auction_date"], tz="UTC"))
            if page >= int(js.get("meta", {}).get("total-pages", 1)):
                break
            page += 1
    return sorted(out)


def load() -> dict:
    px = {}
    for t in TICKERS:
        try:
            px[t] = R7.yahoo_ohlc(t)
        except Exception as e:  # noqa: BLE001
            print(t, "unavailable:", e)
    td = px["SPY"].index
    tb = (px["^IRX"]["close"].reindex(td).ffill() / 100).fillna(S.RF)
    fomc, auctions = [], []
    try:
        fomc = fomc_dates()
    except Exception as e:  # noqa: BLE001
        print("FOMC dates failed:", e)
    try:
        auctions = auction_dates()
    except Exception as e:  # noqa: BLE001
        print("auction dates failed:", e)
    print("FOMC dates", len(fomc), fomc[:3], fomc[-3:], "auctions", len(auctions), auctions[:2], auctions[-2:])
    return {"px": px, "td": td, "tbill_rate": tb, "fomc": fomc, "auctions": auctions}


# --------------------------------------------------------------------------- engine

def fee(sym):
    return 0.0001 if sym in TIGHT else 0.0005


def hold_days(d, sym, held: pd.Series):
    """held[t] = 1 means the strategy earns sym's return on trading day t (bought at the previous close)."""
    c = d["px"][sym]["close"]
    h = held.reindex(c.index).fillna(0.0).astype(float)
    r = h * c.pct_change(fill_method=None).fillna(0.0)
    trades = h.diff().abs().fillna(h)
    r = r - trades.shift(-1).fillna(0.0) * fee(sym)  # buys are charged the day before the held day, sells on it
    return R8.to_calendar(r, d, 1 - h), h


def synth_2x(d, base):
    c = d["px"][base]["close"]
    ret = c.pct_change(fill_method=None).fillna(0.0)
    rate = d["tbill_rate"].reindex(c.index).ffill()
    days = pd.Series(c.index, index=c.index).diff().dt.days.fillna(1)
    return 2 * ret - (rate + 0.015) / 360 * days - 0.0089 / 365 * days  # borrowing plus a 0.89% fund fee


def trading_index(d):
    return d["px"]["SPY"].index


def nth_of_month(td):
    ym = pd.Series(td.year * 100 + td.month, index=td)
    k = (ym != ym.shift()).cumsum()
    first = pd.Series(1, index=td).groupby(k).cumsum()
    last = pd.Series(1, index=td).groupby(k).cumsum(ascending=False) if False else pd.Series(1, index=td)[::-1].groupby(k[::-1]).cumsum()[::-1]
    return first, last


# --------------------------------------------------------------------------- strategies

def month_end_rebalance(d):
    td = trading_index(d)
    first, last = nth_of_month(td)
    spy, tlt = d["px"]["SPY"]["close"].reindex(td), d["px"]["TLT"]["close"].reindex(td)
    ym = pd.Series(td.year * 100 + td.month, index=td)
    start = pd.Series(np.nan, index=td)
    prev_close_spy = spy.shift(1).where(first == 1).groupby(ym).transform("first")
    prev_close_tlt = tlt.shift(1).where(first == 1).groupby(ym).transform("first")
    gap = (spy / prev_close_spy - 1) - (tlt / prev_close_tlt - 1)  # month to date, known at each close
    decide = last == 5  # decided at the close 5 trading days before month-end; held for the last 4 days
    sig = gap.where(decide).groupby(ym).transform("first")
    hold_spy = ((last <= 4) & (sig < 0)).astype(float)
    hold_tlt = ((last <= 4) & (sig > 0)).astype(float)
    r1, h1 = hold_days(d, "SPY", hold_spy)
    r2, h2 = hold_days(d, "TLT", hold_tlt)
    cal = r1.index.union(r2.index)
    rate = d["tbill_rate"].reindex(cal).ffill() / 360
    # each leg's own idle interest was added; remove the double count so idle money earns T-bills once
    r = r1.reindex(cal).fillna(0) + r2.reindex(cal).fillna(0) - rate.fillna(0)
    del start
    return r, (h1 + h2).clip(upper=1), "SPY/TLT"


def pre_fomc(d):
    td = trading_index(d)
    held = pd.Series(0.0, index=td)
    for t in d["fomc"]:
        if t in held.index:
            held.loc[t] = 1.0
    r, h = hold_days(d, "SPY", held)
    return r, h, "SPY"


def pre_holiday(d):
    td = trading_index(d)
    bdays = pd.bdate_range(td[0], td[-1], tz="UTC")
    missing = set(bdays) - set(td)
    held = pd.Series([float((t + pd.offsets.BDay(1)) in missing) for t in td], index=td)
    r, h = hold_days(d, "SPY", held)
    return r, h, "SPY"


def auction_cycle(d):
    c = d["px"]["TLT"]["close"]
    held = pd.Series(0.0, index=c.index)
    for a in d["auctions"]:
        after = c.index[c.index > a][:5]  # bought at the auction day's close, held 5 days
        held.loc[after] = 1.0
    r, h = hold_days(d, "TLT", held)
    return r, h, "TLT"


def year_end_small(d):
    c = d["px"]["IWM"]["close"]
    held = pd.Series([float((t.month == 12 and t.day > 15) or (t.month == 1 and t.day <= 15)) for t in c.index], index=c.index)
    r, h = hold_days(d, "IWM", held)
    return r, h, "IWM"


def vix_fear(d, kind):
    v = d["px"]["^VIX"]["close"].reindex(trading_index(d)).ffill()
    sig = v >= 30 if kind == "level" else v / v.shift(1) - 1 >= 0.20
    held = pd.Series(0.0, index=v.index)
    idx = list(v.index)
    for i, t in enumerate(idx):
        if sig.iloc[i]:
            held.iloc[i + 1:i + 21] = 1.0  # bought at the signal's close, held 20 trading days
    r, h = hold_days(d, "SPY", held)
    return r, h, "SPY"


def oil_predicts(d):
    oil = d["px"]["CL=F"]["close"]
    td = trading_index(d)
    first, last = nth_of_month(td)
    oil_td = oil.reindex(td).ffill()
    ym = pd.Series(td.year * 100 + td.month, index=td)
    month_ret = oil_td.where(last == 1).dropna()
    month_ret = month_ret / month_ret.shift(1) - 1
    down = pd.Series((month_ret < 0).values, index=ym.loc[month_ret.index].values)
    nxt = {}
    keys = list(down.index)
    for i in range(len(keys) - 1):
        nxt[keys[i + 1]] = down.iloc[i]
    held = pd.Series([float(nxt.get(m, False)) for m in ym.values], index=td)
    r, h = hold_days(d, "SPY", held)
    return r, h, "SPY"


def sector_reversal(d, k=1):
    secs = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"]
    P = pd.DataFrame({s: d["px"][s]["close"] for s in secs}).dropna()
    fridays = P.index[(P.index.weekday == 4) | (pd.Series(P.index.weekday, index=P.index).shift(-1).fillna(0).values < P.index.weekday)]
    fridays = P.index[np.r_[np.diff(P.index.isocalendar().week.values.astype(int)) != 0, True]]  # last trading day of each week
    W = pd.DataFrame(0.0, index=fridays, columns=secs)
    for t in fridays:
        h = P.loc[:t]
        if len(h) < 6:
            continue
        w5 = h.iloc[-1] / h.iloc[-6] - 1
        pick = list(w5.sort_values().index[:k])
        W.loc[t, pick] = 1.0 / k
    cal = pd.date_range(P.index[0], P.index[-1], freq="D")
    Pc = P.reindex(cal).ffill()
    R = Pc.pct_change(fill_method=None).fillna(0.0)
    Wd = W.reindex(cal).ffill().fillna(0.0)
    held = Wd.shift(1).fillna(0.0)
    r = (held * R).sum(axis=1) - Wd.diff().abs().sum(axis=1).fillna(0.0) * 0.0005
    return r, held.sum(axis=1), "sector SPDRs"


def halloween(d, lev):
    c = d["px"]["SPY"]["close"]
    held = pd.Series([float(t.month >= 11 or t.month <= 4) for t in c.index], index=c.index)
    if lev == 1:
        r, h = hold_days(d, "SPY", held)
        return r, h, "SPY"
    r2 = synth_2x(d, "SPY")
    if "SSO" in d["px"]:
        real = d["px"]["SSO"]["close"].pct_change(fill_method=None)
        r2 = real.reindex(c.index).combine_first(r2) if real.notna().sum() > 500 else r2
    h = held.astype(float)
    r = h * r2.fillna(0.0) - h.diff().abs().fillna(h).shift(-1).fillna(0.0) * 0.0005
    return R8.to_calendar(r, d, 1 - h), 2 * h, "SPY"  # exposure counts the leverage, so the matched hold is SPY at 2x x time in


# --------------------------------------------------------------------------- evaluation

def per_year(r, a, b):
    return R8.per_year(r, a, b)


def evaluate(d, name, r, held, asset):
    tb = R8.to_calendar(pd.Series(0.0, index=d["td"]), d, pd.Series(1.0, index=d["td"]))
    if asset in d["px"]:
        hold = R8.to_calendar(d["px"][asset]["close"].pct_change(fill_method=None).fillna(0.0), d)
    else:  # sector SPDRs or SPY/TLT: an equal mix held all along
        syms = ["XLB", "XLE", "XLF", "XLI", "XLK", "XLP", "XLU", "XLV", "XLY"] if asset == "sector SPDRs" else ["SPY", "TLT"]
        hold = R8.to_calendar(pd.DataFrame({s: d["px"][s]["close"] for s in syms}).pct_change(fill_method=None).mean(axis=1).fillna(0.0), d)
    cal = r.index
    expo = held.reindex(cal).ffill().fillna(0.0)

    def matched(a, b):
        f = float(expo.loc[a:b].mean())
        return per_year(f * hold.reindex(cal).fillna(0.0) + (1 - f) * tb.reindex(cal).fillna(0.0), a, b), f

    me, fe = matched(*EARLY)
    rec = {"strategy": name, "asset": asset, "time_in_market": round(fe, 3),
           "per_year_early": per_year(r, *EARLY), "matched_early": me, "tbills_early": per_year(tb, *EARLY),
           "per_year_2022_24": per_year(r, "2022-01-01", "2024-12-31"), "per_year_2025": per_year(r, "2025-01-01", "2025-12-31"),
           "per_year_2026": per_year(r, "2026-01-01", "2026-12-31"),
           "tbills_2022_24": per_year(tb, "2022-01-01", "2024-12-31"), "tbills_2025": per_year(tb, "2025-01-01", "2025-12-31"),
           "matched_2022_25": matched("2022-01-01", "2025-12-31")[0], "per_year_2022_25": per_year(r, "2022-01-01", "2025-12-31")}
    x = S.window(r, EARLY)
    st = stats(x, 365, S.RF) if len(x) > 30 else {}
    rec["worst_drop_early"], rec["sharpe_early"] = st.get("max_drawdown"), st.get("sharpe")
    y = S.window(r, ("2022-01-01", "2026-12-31"))
    rec["worst_drop_2022_26"] = stats(y, 365, S.RF).get("max_drawdown") if len(y) > 30 else np.nan
    rec["clears_early"] = bool(rec["per_year_early"] > rec["tbills_early"] and rec["per_year_early"] > me)
    rec["held_up"] = bool(rec["clears_early"] and rec["per_year_2022_24"] > rec["tbills_2022_24"] and rec["per_year_2025"] > rec["tbills_2025"])
    rec["twenty_pct"] = bool(rec["held_up"] and min(rec["per_year_early"], rec["per_year_2022_24"], rec["per_year_2025"]) >= 0.2)
    return rec


def combine(d, series: dict, tb: pd.Series):
    """Inverse-volatility mix of the excess returns over T-bills, scaled to 15% volatility, all from 2005-21 only."""
    X = pd.DataFrame({k: v - tb.reindex(v.index).fillna(0.0) for k, v in series.items()}).fillna(0.0)
    early = X.loc[EARLY[0]:EARLY[1]]
    w = (1 / early.std()) / (1 / early.std()).sum()
    mix = (X * w).sum(axis=1)
    lev = float(min(3.0, 0.15 / (mix.loc[EARLY[0]:EARLY[1]].std() * np.sqrt(365))))
    rate = tb.reindex(mix.index).fillna(0.0)
    borrow = max(lev - 1, 0) * 0.015 / 360  # cash for the margin: the legs' own exposure already earns or pays T-bills
    return rate + lev * mix - borrow, lev, w.to_dict()


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(BRAINSTORM, columns=["idea", "why_it_could_work", "status"]).to_csv(OUT / "brainstorm.csv", index=False)
    d = load()
    runs = [("Month-end pension rebalancing (SPY or TLT, last 4 days)", month_end_rebalance),
            ("Pre-FOMC drift (SPY on Fed announcement days)", pre_fomc),
            ("Pre-holiday (SPY the day before market holidays)", pre_holiday),
            ("Treasury auction cycle (TLT 5 days after 10- and 30-year auctions)", auction_cycle),
            ("Year-end small caps (IWM Dec 16 to Jan 15)", year_end_small),
            ("Buy fear: SPY 20 days after VIX closes at 30 or more", lambda d: vix_fear(d, "level")),
            ("Buy fear: SPY 20 days after VIX jumps 20% in a day", lambda d: vix_fear(d, "jump")),
            ("Oil predicts stocks (SPY after a down month for oil)", oil_predicts),
            ("Weekly sector reversal (last week's worst sector)", lambda d: sector_reversal(d, 1)),
            ("Weekly sector reversal (last week's worst 3 sectors)", lambda d: sector_reversal(d, 3)),
            ("Halloween (SPY November to April)", lambda d: halloween(d, 1)),
            ("Halloween with 2x leverage (SSO November to April)", lambda d: halloween(d, 2))]
    rows, series = [], {}
    for name, fn in runs:
        try:
            r, held, asset = fn(d)
        except Exception as e:  # noqa: BLE001
            print(name, "failed:", e)
            rows.append({"strategy": name, "note": f"failed: {e}"})
            continue
        if held.sum() == 0:
            rows.append({"strategy": name, "note": "no data or never fired"})
            continue
        rows.append(evaluate(d, name, r, held, asset))
        series[name] = r
    df = pd.DataFrame(rows)
    tb = R8.to_calendar(pd.Series(0.0, index=d["td"]), d, pd.Series(1.0, index=d["td"]))
    chosen = [r["strategy"] for r in rows if r.get("clears_early")]
    if len(chosen) >= 2:
        mix, lev, w = combine(d, {k: series[k] for k in chosen}, tb)
        rec = evaluate(d, f"Combination of the {len(chosen)} that cleared 2005-21, at {lev:.1f}x", mix, pd.Series(1.0, index=d["td"]), "SPY")
        rec["weights"] = json.dumps({k: round(v, 3) for k, v in w.items()})
        df = pd.concat([df, pd.DataFrame([rec])], ignore_index=True)
        series["combination"] = mix
    df.to_csv(OUT / "ideas.csv", index=False)
    pd.DataFrame({k: (100 * (1 + S.window(v, ("2022-01-01", "2026-12-31"))).cumprod()).resample("ME").last() for k, v in series.items()}).to_csv(OUT / "ideas_100.csv")
    (OUT / "meta.json").write_text(json.dumps({"trials_total": int(PRIOR_TRIALS + len(df)), "fomc_dates": len(d["fomc"]),
                                               "auction_dates": len(d["auctions"])}, indent=1))
    cols = ["strategy", "time_in_market", "per_year_early", "matched_early", "per_year_2022_24", "per_year_2025", "per_year_2026",
            "worst_drop_2022_26", "clears_early", "held_up", "twenty_pct"]
    with open(ROOT / "results" / "ROUND9.md", "w") as fh:
        fh.write("# Round 9: brainstorm and tests\n\n" + (__doc__ or "") + "\n\n## Ideas\n\n"
                 + R2.md(pd.DataFrame(BRAINSTORM, columns=["idea", "why it could work", "status"]), False) + "\n\n## Results\n\n"
                 + R2.md(df[[c for c in cols if c in df]], False) + "\n")
    print(df.to_string())


if __name__ == "__main__":
    main()
