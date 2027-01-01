"""The forward set: a few hundred different strategies, frozen before their first paper day and run side by side through 2027.

This file is the whole list. Every strategy is a name, a family, a plain description, and a function that turns past prices into target weights.
They were chosen for variety (many kinds of idea, usual textbook settings) and not for past returns. None was dropped or changed for how it did in the past.
Nothing here may change after the first paper day: the daily run stops if this file's fingerprint differs from results/forward/FROZEN.json.

Names of things that can be held: "BTC" is Coinbase's US Bitcoin future (long or short), "BTC.s" is the coin itself (long only), "SPY" is the fund.
A target is a share of the account. A row of targets is a decision made with that day's close; it's traded at the next close.
"""
from __future__ import annotations

import hashlib

import numpy as np
import pandas as pd

PERPS = "BTC ETH SOL XRP ZEC HYPE AAVE BNB BCH LTC NEAR AVAX LINK SUI ADA ONDO ENA DOT HBAR XLM DOGE SHIB PEPE PAXG".split()
COINS = [c for c in PERPS if c != "PAXG"]
# the 59 coins with the most dollar volume on Coinbase in December 2026, gold tokens left out
SPOT = ("BTC ETH ZEC SOL XRP HYPE NEAR ADA VVV STRK TAO LTC LINK SUI XLM DOGE UNI HBAR ALGO AERO ONDO QNT AAVE AVAX ENA PEPE MON PUMP USELESS FIGHT BCH "
        "LIGHTER ICP TRUMP BNB WLFI INJ WLD FET PEARL PONS DOT HOME ZRO O RENDER FARTCOIN MORPHO TON DRV PENGU CRV ZETA RITUAL FIL ICNT TRUST GNO WIF").split()
CRYPTO_STOCKS = "COIN MSTR MARA RIOT CLSK HOOD".split()
SECTORS = "XLK XLF XLE XLV XLY XLP XLI XLU XLB".split()
FUNDS = ("SPY QQQ IWM EFA EEM VNQ TLT IEF LQD HYG SHY GLD SLV USO DBC UUP SMH MTUM USMV QUAL VLUE TQQQ UPRO TMF BITX " + " ".join(SECTORS)).split()
STOCKS = FUNDS + CRYPTO_STOCKS
SIGNALS = ["^VIX", "^IRX"]  # read, never held
TRADED: dict = {}  # which days each stock or fund really traded; filled in when prices are loaded
THIN = {"PAXG", "DOT", "SHIB", "PEPE", "BNB", "AVAX", "DOGE", "BCH"}  # futures trading under about $300,000 a day when the list was frozen


def cost_bps(name: str) -> float:
    """What a trade costs, each way, in hundredths of a percent: fees plus the gap between buying and selling prices."""
    if name.endswith(".s"):
        return 50.0
    if name in ("BTC", "ETH"):
        return 8.0
    if name in PERPS:
        return 25.0 if name in THIN else 12.0
    return 10.0 if name in CRYPTO_STOCKS + ["TMF", "BITX"] else 5.0


# ------------------------------------------------------------------------------------------- rules for one price series
# Each takes a price series and returns a wanted position between -1 and 1 for every day. "Long or cash" cuts off the shorts.

def _hold(enter_long, exit_long, enter_short=None, exit_short=None, days=None):
    """Step through the days: get in on one condition, out on another (or after a number of days)."""
    n, s, left, out = len(enter_long), 0.0, 0, np.zeros(len(enter_long))
    es = np.zeros(n, bool) if enter_short is None else np.asarray(enter_short)
    xs = np.zeros(n, bool) if exit_short is None else np.asarray(exit_short)
    el, xl = np.asarray(enter_long), np.zeros(n, bool) if exit_long is None else np.asarray(exit_long)
    for i in range(n):
        if s and days:
            left -= 1
            s = s if left > 0 else 0.0
        if s > 0 and xl[i] or s < 0 and xs[i]:
            s = 0.0
        if s == 0 and (el[i] or es[i]):
            s, left = (1.0 if el[i] else -1.0), days or 0
        out[i] = s
    return out


def rsi(c, n):
    d = c.diff()
    up, dn = d.clip(lower=0).ewm(alpha=1 / n, min_periods=n).mean(), (-d.clip(upper=0)).ewm(alpha=1 / n, min_periods=n).mean()
    return 100 - 100 / (1 + up / dn.replace(0, np.nan))


def ma(c, n):
    return c.rolling(n, min_periods=n).mean()


def s_ma(c, n=50):
    return np.sign(c - ma(c, n))


def s_cross(c, a=20, b=100):
    return np.sign(ma(c, a) - ma(c, b))


def s_mom(c, n=30):
    return np.sign(c / c.shift(n) - 1)


def s_break(c, n=20):
    hi, lo = c.rolling(n).max().shift(1), c.rolling(n).min().shift(1)
    h2, l2 = c.rolling(n // 2).max().shift(1), c.rolling(n // 2).min().shift(1)
    return pd.Series(_hold(c > hi, c < l2, c < lo, c > h2), c.index)


def s_macd(c):
    m = c.ewm(span=12, min_periods=12).mean() - c.ewm(span=26, min_periods=26).mean()
    return np.sign(m - m.ewm(span=9, min_periods=9).mean())


def s_slope(c, n=60):
    """Direction of a straight line through the last n log prices, only when the line fits (R squared over 0.3)."""
    x, y = pd.Series(np.arange(len(c), dtype=float), c.index), np.log(c)
    r = y.rolling(n).corr(x)
    return np.sign(r).where(r ** 2 > 0.3, 0.0)


def s_high(c, n=365):
    """Long within 10% of the year's high, short when more than half below it."""
    d = c / c.rolling(n, min_periods=n).max()
    return pd.Series(np.where(d > 0.9, 1.0, np.where(d < 0.5, -1.0, 0.0)), c.index)


def s_boll(c, n=20, k=2.0):
    m, s = ma(c, n), c.rolling(n).std()
    return pd.Series(_hold(c < m - k * s, c >= m, c > m + k * s, c <= m), c.index)


def s_rsi14(c):
    r = rsi(c, 14)
    return pd.Series(_hold(r < 30, r > 50, r > 70, r < 50), c.index)


def s_rsi2(c, n=200):
    r, m = rsi(c, 2), ma(c, n)
    return pd.Series(_hold((r < 10) & (c > m), r > 60, (r > 90) & (c < m), r < 40), c.index)


def s_fade(c, k=1.5):
    """The day after an unusually large move, bet on the opposite."""
    r = c.pct_change(fill_method=None)
    s = r.rolling(30).std().shift(1)
    return pd.Series(np.where(r > k * s, -1.0, np.where(r < -k * s, 1.0, 0.0)), c.index)


def s_follow(c, k=1.5, days=5):
    """After an unusually large move, go along with it for five days."""
    r = c.pct_change(fill_method=None)
    s = r.rolling(30).std().shift(1)
    return pd.Series(_hold(r > k * s, None, r < -k * s, None, days), c.index)


def s_rev(c, n=7):
    return -np.sign(c / c.shift(n) - 1)


def s_dip(c):
    """Buy 25% under the 90-day high, sell back at 5% under it."""
    d = c / c.rolling(90, min_periods=90).max()
    return pd.Series(_hold(d < 0.75, d > 0.95), c.index)


def s_quiet(c):
    """Long while prices are calmer than their usual half-year, short while wilder."""
    v = c.pct_change(fill_method=None).rolling(20).std()
    return np.sign(v.rolling(180, min_periods=120).median() - v)


def s_clean(c, n=10):
    """Direction of the last ten days, only when most of the movement went one way."""
    e = (c - c.shift(n)) / c.diff().abs().rolling(n).sum()
    return np.sign(e).where(e.abs() > 0.4, 0.0)


def s_speed(c):
    m = c / c.shift(30) - 1
    return pd.Series(np.where((m > 0) & (m > m.shift(30)), 1.0, np.where((m < 0) & (m < m.shift(30)), -1.0, 0.0)), c.index)


def s_grid(c):
    """Thirty trend rules held at once: 8 averages, 11 pairs of averages, 5 breakouts and 6 directions; smaller when swings pass 40% a year."""
    P = [s_ma(c, n) for n in (10, 20, 30, 50, 75, 100, 150, 200)]
    P += [s_cross(c, a, b) for a in (5, 10, 20, 50) for b in (50, 100, 200) if a < b]
    P += [s_break(c, n) for n in (10, 20, 40, 55, 100)] + [s_mom(c, n) for n in (7, 14, 30, 60, 90, 180)]
    v = c.pct_change(fill_method=None).rolling(30, min_periods=20).std() * 365 ** 0.5
    return sum(p.fillna(0.0) for p in P) / len(P) * (0.4 / v).clip(upper=1.0)


def s_sized(c, target=0.30):
    """Always long, sized so the swings stay near 30% a year."""
    v = c.pct_change(fill_method=None).rolling(30).std() * 365 ** 0.5
    return (target / v).clip(upper=1.0).round(1)


def s_weekend(c):
    return pd.Series(np.where(c.index.weekday.isin([4, 5]), 1.0, 0.0), c.index)


def s_weekdays(c):
    return 1.0 - s_weekend(c)


def s_turn(c):
    """Hold the last two days of a month and the first four of the next (the day count allows for trading one close later)."""
    d, n = c.index.day, c.index.days_in_month
    return pd.Series(np.where((d >= n - 3) | (d <= 3), 1.0, 0.0), c.index)


BOTH = {  # rules that can be long or short: short name, function, plain words
    "ma50": (s_ma, "above or below its 50-day average"),
    "ma200": (lambda c: s_ma(c, 200), "above or below its 200-day average"),
    "cross": (s_cross, "20-day average against the 100-day average"),
    "break20": (s_break, "new 20-day highs and lows, out at the 10-day ones"),
    "break55": (lambda c: s_break(c, 55), "new 55-day highs and lows, out at the 27-day ones"),
    "mom7": (lambda c: s_mom(c, 7), "direction of the last 7 days"),
    "mom30": (s_mom, "direction of the last 30 days"),
    "mom90": (lambda c: s_mom(c, 90), "direction of the last 90 days"),
    "mom365": (lambda c: s_mom(c, 365), "direction of the last year"),
    "macd": (s_macd, "MACD against its signal line"),
    "slope": (s_slope, "a 60-day trend line that fits"),
    "high": (s_high, "near its yearly high, or under half of it"),
    "clean": (s_clean, "ten days that mostly went one way"),
    "speed": (s_speed, "a month's move that is speeding up"),
    "boll": (s_boll, "back to the 20-day average after a two-sigma stretch"),
    "rsi14": (s_rsi14, "RSI(14) under 30 or over 70, until 50"),
    "rsi2": (s_rsi2, "a two-day dip inside a 200-day uptrend, and the mirror image"),
    "rev7": (s_rev, "against the last 7 days"),
    "fade": (s_fade, "against an unusually large day"),
    "follow": (s_follow, "with an unusually large day, for five days"),
    "quiet": (s_quiet, "long when calmer than usual, short when wilder"),
    "grid": (s_grid, "30 trend rules at once, smaller when prices are wild"),
}
LONG = {  # long or cash only
    "dip": (s_dip, "buy 25% under the 90-day high, sell 5% under it"),
    "sized": (s_sized, "always held, sized to 30% swings a year"),
    "weekend": (s_weekend, "held over weekends only"),
    "weekdays": (s_weekdays, "held on weekdays only"),
    "turn": (s_turn, "held around the turn of the month only"),
}
WEEKLY = {"ma200", "mom365", "high", "rev7", "grid", "sized"}  # looked at on Sundays; the rest every day


# ------------------------------------------------------------------------------------------------------- building blocks

def weekly(W: pd.DataFrame, day: int = 6) -> pd.DataFrame:
    return W[W.index.weekday == day]


def monthly(W: pd.DataFrame) -> pd.DataFrame:
    return W[W.index.is_month_end]


def z(X: pd.DataFrame) -> pd.DataFrame:
    return X.sub(X.mean(axis=1), axis=0).div(X.std(axis=1).replace(0, np.nan), axis=0)


def own(C: pd.DataFrame, name: str) -> pd.Series:
    """A market's prices on the days it really traded."""
    c = C[name]
    return c[TRADED[name].reindex(c.index).fillna(False)].dropna() if name in TRADED else c.dropna()


def one(C, name, fn, short=True, week=False, size=1.0, hold=None):
    """One market by one rule."""
    p = fn(own(C, name)).reindex(C.index).ffill().fillna(0.0)
    W = pd.DataFrame({hold or name: (p if short else p.clip(lower=0.0)) * size})
    return weekly(W) if week else W


def each(C, names, fn, short=True, week=False, size=1.0):
    """Many markets, each by its own rule, equal shares of the account."""
    k = size / len(names)
    W = pd.concat([one(C, n, fn, short, False, k) for n in names], axis=1)
    return weekly(W) if week else W


def ranked(S: pd.DataFrame, n: int, short: bool, size: float = 1.0) -> pd.DataFrame:
    """Hold the n highest scores and, if short, sell the n lowest; equal shares. Needs at least three times n to choose from."""
    ok = S.notna().sum(axis=1) >= 3 * n
    hi, lo = S.rank(axis=1, ascending=False, method="first") <= n, S.rank(axis=1, method="first") <= n
    W = hi.astype(float) - (lo.astype(float) if short else 0.0)
    return W.where(ok, 0.0) * size / (2 * n if short else n)


def top(S: pd.DataFrame, n: int) -> pd.DataFrame:
    """The n highest scores, equal shares, with a score of zero or less left in cash."""
    return ((S.rank(axis=1, ascending=False, method="first") <= n) & (S > 0)).astype(float) / n


def inverse_risk(C, names, n=60):
    v = C[names].pct_change(fill_method=None).rolling(n, min_periods=n).std()
    return (1 / v).div((1 / v).sum(axis=1), axis=0).fillna(0.0)


SCORES = {  # how to rank coins against each other; higher is bought
    "mom7": (lambda X, V: X / X.shift(7) - 1, "strongest last 7 days"),
    "mom30": (lambda X, V: X / X.shift(30) - 1, "strongest last 30 days"),
    "mom90": (lambda X, V: X / X.shift(90) - 1, "strongest last 90 days"),
    "mom180": (lambda X, V: X / X.shift(180) - 1, "strongest last 180 days"),
    "skip": (lambda X, V: X.shift(7) / X.shift(90) - 1, "strongest 90 days, leaving out the last 7"),
    "rev1": (lambda X, V: -(X / X.shift(1) - 1), "weakest last day"),
    "rev3": (lambda X, V: -(X / X.shift(3) - 1), "weakest last 3 days"),
    "rev7": (lambda X, V: -(X / X.shift(7) - 1), "weakest last 7 days"),
    "calm": (lambda X, V: -X.pct_change(fill_method=None).rolling(30).std(), "calmest last 30 days"),
    "nolottery": (lambda X, V: -X.pct_change(fill_method=None).rolling(30).max(), "smallest best day of the last 30"),
    "volume": (lambda X, V: V.rolling(7).mean() / V.rolling(60).mean(), "trading volume growing fastest"),
    "small": (lambda X, V: -np.log(V.rolling(30).mean().where(lambda v: v > 0)), "least traded"),
    "nearhigh": (lambda X, V: X / X.rolling(90).max(), "closest to the 90-day high"),
    "lowbeta": (lambda X, V: -_beta(X), "moves least with Bitcoin"),
    "own": (lambda X, V: _residual(X), "strongest 30 days after taking out Bitcoin's part"),
    "skew": (lambda X, V: -X.pct_change(fill_method=None).rolling(60).skew(), "fewest lopsided jumps up"),
    "speedup": (lambda X, V: X / X.shift(30) - 1 - ((X / X.shift(90)) ** (1 / 3) - 1), "last month faster than the quarter"),
    "steady": (lambda X, V: (X.diff() > 0).where(X.shift(30).notna()).rolling(30).mean(), "most up days in the last 30"),
    "smooth": (lambda X, V: (X / X.shift(30) - 1) / X.pct_change(fill_method=None).rolling(30).std(), "strongest 30 days for its swings"),
    "mix": (lambda X, V: z(X / X.shift(30) - 1) + z(-X.pct_change(fill_method=None).rolling(30).std()) + z(X / X.rolling(90).max()), "strength, calm and nearness to the high together"),
}


def _beta(X, n=90):
    r = np.log(X).diff()
    b = r["BTC"]
    return r.rolling(n).cov(b).div(b.rolling(n).var(), axis=0)


def _residual(X):
    m, b = np.log(X / X.shift(30)), _beta(X)
    return (m - b.mul(m["BTC"], axis=0)).drop(columns="BTC").reindex(columns=X.columns)


def perps(C):
    X = C[COINS]
    return X.where(X.notna().rolling(120).sum() >= 120)


def coins_held(C):
    X = C[[f"{c}.s" for c in SPOT]].rename(columns=lambda c: c[:-2])
    return X.where(X.notna().rolling(120).sum() >= 120)


def pair(C, a, b, kind):
    """Half the account long one, half short the other, on the ratio of their prices."""
    r = (C[a] / C[b]).dropna()
    p = np.sign(r - ma(r, 60)) if kind == "trend" else pd.Series(_hold(*(lambda s: (s < -1.5, s > 0, s > 1.5, s < 0))((r - ma(r, 30)) / r.rolling(30).std())), r.index)
    p = p.reindex(C.index).fillna(0.0) / 2
    return pd.DataFrame({a: p, b: -p})


def when(C, cond: pd.Series, weights: dict, otherwise: dict | None = None):
    """Hold `weights` while a condition is true, `otherwise` (or cash) when not."""
    on = cond.reindex(C.index).ffill().fillna(False).astype(bool)
    other, out = otherwise or {}, {}
    for k in {**weights, **other}:
        out[k] = np.where(on, weights.get(k, 0.0), other.get(k, 0.0))
    return pd.DataFrame(out, C.index)


def fixed(C, weights: dict, every=monthly):
    return every(pd.DataFrame({k: v for k, v in weights.items()}, C.index, dtype=float))


def coin_flips(C, name, names):
    """A weekly coin flip for each market: long or short, equal shares. The same flips every time it's run."""
    days = C.index[C.index.weekday == 6]
    f = lambda d, n: 1.0 if hashlib.sha256(f"{name}|{d:%Y-%m-%d}|{n}".encode()).digest()[0] % 2 else -1.0  # noqa: E731
    return pd.DataFrame([[f(d, n) / len(names) for n in names] for d in days], days, names)


# -------------------------------------------------------------------------------------------------------------- the list

def build() -> list[dict]:
    """Every strategy: id, family, words, fn(C, V, F) -> targets. C prices, V dollar volumes, F funding read so far."""
    L = []

    def add(i, family, words, fn):
        L.append({"id": i, "family": family, "words": words, "fn": fn})

    # 1. one crypto market, one rule: four coins and all coins at once; long or short, and long or cash for Bitcoin and for all coins
    sets = [(c, c, [c]) for c in ("BTC", "ETH", "SOL", "XRP")] + [("ALL", "23 coins, each by its own signal", COINS)]
    for tag, label, names in sets:
        for k, (f, w) in BOTH.items():
            add(f"ts-{tag}-{k}-ls", "One coin, one rule", f"{label}: {w}; long or short", lambda C, V, F, n=names, f=f, k=k: each(C, n, f, True, k in WEEKLY))
            if tag in ("BTC", "ALL") and k != "quiet":
                add(f"ts-{tag}-{k}-long", "One coin, one rule", f"{label}: {w}; long or cash", lambda C, V, F, n=names, f=f, k=k: each(C, n, f, False, k in WEEKLY))
        if tag in ("BTC", "ETH", "ALL"):
            for k, (f, w) in LONG.items():
                add(f"ts-{tag}-{k}-long", "One coin, one rule", f"{label}: {w}", lambda C, V, F, n=names, f=f, k=k: each(C, n, f, False, k in WEEKLY))

    # 2. coins ranked against each other, every Sunday (futures) or month end (coins bought outright)
    uptrend = lambda C: C["BTC"] > ma(C["BTC"], 100)  # noqa: E731
    for k, (f, w) in SCORES.items():
        add(f"xs-{k}-ls", "Coins against each other", f"Buy the 5 futures with the {w}, sell the 5 at the other end, weekly", lambda C, V, F, f=f: weekly(ranked(f(perps(C), V[COINS]), 5, True)))
        add(f"xs-{k}-long", "Coins against each other", f"Hold the 5 futures with the {w}, weekly, while Bitcoin is above its 100-day average", lambda C, V, F, f=f: weekly(ranked(f(perps(C), V[COINS]), 5, False).mul(uptrend(C).astype(float), axis=0)))
        add(f"xs-{k}-coins", "Coins against each other", f"Buy the 10 Coinbase coins with the {w}, monthly, while Bitcoin is above its 100-day average",
            lambda C, V, F, f=f: monthly(ranked(f(coins_held(C), V[SPOT]), 10, False).mul(uptrend(C).astype(float), axis=0)).rename(columns=lambda c: f"{c}.s"))

    # 3. pairs
    for a, b in (("ETH", "BTC"), ("SOL", "ETH"), ("SOL", "BTC"), ("XRP", "BTC"), ("LTC", "BTC"), ("BCH", "BTC"), ("ZEC", "BTC"), ("XLM", "XRP"), ("SUI", "SOL"), ("AAVE", "ETH"), ("LINK", "ETH"), ("DOGE", "BTC")):
        add(f"pair-{a}-{b}-trend", "Pairs", f"{a} against {b}, with the 60-day direction of their ratio", lambda C, V, F, a=a, b=b: pair(C, a, b, "trend"))
        add(f"pair-{a}-{b}-back", "Pairs", f"{a} against {b}, back to normal after their ratio stretches 1.5 sigma", lambda C, V, F, a=a, b=b: pair(C, a, b, "back"))

    # 4. funding: what futures buyers pay sellers, read once a day from Coinbase
    for c in ("BTC", "ETH", "SOL", "XRP"):
        add(f"carry-{c}", "Funding", f"Hold {c} and sell the same amount of its future, to collect the funding", lambda C, V, F, c=c: fixed(C, {f"{c}.s": 0.75, c: -0.75}))
    add("carry-top5", "Funding", "The same with the 5 coins that paid most in the last 7 readings, monthly",
        lambda C, V, F: monthly((lambda W: pd.concat([-W, W.rename(columns=lambda c: f"{c}.s")], axis=1))(ranked(F[[c for c in COINS if c in SPOT]].rolling(7, min_periods=1).mean(), 5, False, 0.75))))
    add("carry-rank", "Funding", "Buy the 5 futures with the lowest funding, sell the 5 with the highest, weekly", lambda C, V, F: weekly(ranked(-F[COINS].rolling(7, min_periods=1).mean(), 5, True)))

    # 5. Bitcoin and Ether steered by other markets
    g = lambda C, n: own(C, n)  # noqa: E731
    macro = {"nasdaq": ("the Nasdaq 100 fund is above its 100-day average", lambda C: g(C, "QQQ") > ma(g(C, "QQQ"), 100)),
             "dollar": ("the dollar is below its 50-day average", lambda C: g(C, "UUP") < ma(g(C, "UUP"), 50)),
             "gold": ("gold is above its 100-day average", lambda C: g(C, "GLD") > ma(g(C, "GLD"), 100)),
             "calmvix": ("the stock fear gauge (VIX) is under 20", lambda C: g(C, "^VIX") < 20),
             "vixfall": ("the VIX is below its 50-day average", lambda C: g(C, "^VIX") < ma(g(C, "^VIX"), 50)),
             "bonds": ("government bonds rose over 60 days", lambda C: g(C, "IEF") > g(C, "IEF").shift(60)),
             "credit": ("risky bonds beat safe ones, against the 50-day average", lambda C: (g(C, "HYG") / g(C, "IEF")).pipe(lambda r: r > ma(r, 50))),
             "coinbase": ("Coinbase's stock beats Bitcoin, against the 50-day average", lambda C: (g(C, "COIN") / C["BTC"]).dropna().pipe(lambda r: r > ma(r, 50))),
             "smallcaps": ("small US companies beat large ones, against the 50-day average", lambda C: (g(C, "IWM") / g(C, "SPY")).pipe(lambda r: r > ma(r, 50))),
             "alts": ("Ether beats Bitcoin, against the 60-day average", lambda C: (C["ETH"] / C["BTC"]).pipe(lambda r: r > ma(r, 60)))}
    for k, (w, cond) in macro.items():
        add(f"macro-{k}-BTC", "Crypto steered by other markets", f"Long Bitcoin while {w}, otherwise cash", lambda C, V, F, q=cond: when(C, q(C), {"BTC": 1.0}))
        add(f"macro-{k}-BTCls", "Crypto steered by other markets", f"Long Bitcoin while {w}, otherwise short", lambda C, V, F, q=cond: when(C, q(C), {"BTC": 1.0}, {"BTC": -1.0}))
        add(f"macro-{k}-ETH", "Crypto steered by other markets", f"Long Ether while {w}, otherwise cash", lambda C, V, F, q=cond: when(C, q(C), {"ETH": 1.0}))

    # 6. crypto stocks
    for s in ("COIN", "MSTR", "MARA", "HOOD"):
        add(f"cs-{s}-trend", "Crypto stocks", f"{s} while above its 50-day average", lambda C, V, F, s=s: one(C, s, s_ma, False))
        add(f"cs-{s}-dip", "Crypto stocks", f"{s} after a two-day dip inside a 200-day uptrend", lambda C, V, F, s=s: one(C, s, s_rsi2, False))
    K = CRYPTO_STOCKS
    btcup = lambda C: C["BTC"] > ma(C["BTC"], 50)  # noqa: E731
    add("cs-basket-trend", "Crypto stocks", "Six crypto stocks, each held while above its 50-day average", lambda C, V, F: each(C, K, s_ma, False))
    add("cs-top2", "Crypto stocks", "The two crypto stocks with the strongest 60 days, monthly", lambda C, V, F: monthly(top(C[K] / C[K].shift(60) - 1, 2)))
    add("cs-weak2", "Crypto stocks", "The two crypto stocks with the weakest week, weekly", lambda C, V, F: weekly(ranked(-(C[K] / C[K].shift(7) - 1), 2, False)))
    add("cs-btc-basket", "Crypto stocks", "Six crypto stocks while Bitcoin is above its 50-day average", lambda C, V, F: when(C, btcup(C), {k: 1 / 6 for k in K}))
    add("cs-btc-MSTR", "Crypto stocks", "MSTR while Bitcoin is above its 50-day average", lambda C, V, F: when(C, btcup(C), {"MSTR": 1.0}))
    add("cs-btc-BITX", "Crypto stocks", "The twice-Bitcoin fund BITX while Bitcoin is above its 50-day average", lambda C, V, F: when(C, btcup(C), {"BITX": 1.0}))
    add("cs-btc-BITX-half", "Crypto stocks", "The same with half the account", lambda C, V, F: when(C, btcup(C), {"BITX": 0.5}))
    for s in ("MSTR", "COIN", "MARA"):
        add(f"cs-{s}-BTC-back", "Crypto stocks", f"{s} against Bitcoin, back to normal after a stretch", lambda C, V, F, s=s: pair(C, s, "BTC", "back"))
        add(f"cs-{s}-BTC-trend", "Crypto stocks", f"{s} against Bitcoin, with the 60-day direction", lambda C, V, F, s=s: pair(C, s, "BTC", "trend"))

    # 7. crypto next to gold and stocks
    add("mix-risk", "Crypto next to gold and stocks", "Bitcoin, gold and the Nasdaq 100, equal risk, monthly", lambda C, V, F: monthly(inverse_risk(C, ["BTC", "GLD", "QQQ"])))
    add("mix-btc-gold", "Crypto next to gold and stocks", "Whichever of Bitcoin and gold rose more in 90 days, monthly", lambda C, V, F: monthly(top(C[["BTC", "GLD"]] / C[["BTC", "GLD"]].shift(90) - 1, 1)))
    add("mix-btc-else-gold", "Crypto next to gold and stocks", "Bitcoin above its 100-day average, otherwise gold", lambda C, V, F: when(C, uptrend(C), {"BTC": 1.0}, {"GLD": 1.0}))
    add("mix-btc-else-qqq", "Crypto next to gold and stocks", "Bitcoin above its 100-day average, otherwise the Nasdaq 100", lambda C, V, F: when(C, uptrend(C), {"BTC": 1.0}, {"QQQ": 1.0}))
    add("mix-three", "Crypto next to gold and stocks", "The best of Bitcoin, Ether, gold, Nasdaq 100 and bonds over 60 days, monthly",
        lambda C, V, F: monthly(top(C[["BTC", "ETH", "GLD", "QQQ", "TLT"]] / C[["BTC", "ETH", "GLD", "QQQ", "TLT"]].shift(60) - 1, 1)))
    add("mix-9010", "Crypto next to gold and stocks", "90% in short bonds and 10% in Bitcoin, monthly", lambda C, V, F: fixed(C, {"SHY": 0.9, "BTC": 0.1}))
    add("mix-barbell", "Crypto next to gold and stocks", "Half gold, half Bitcoin, sized to equal risk", lambda C, V, F: monthly(inverse_risk(C, ["BTC", "GLD"])))

    # 8. funds by trend, dips and calendar
    for s in ("SPY", "QQQ", "IWM", "EEM", "GLD", "SLV", "USO", "TLT", "SMH"):
        add(f"fund-{s}-ma200", "Funds", f"{s} while above its 200-day average, weekly", lambda C, V, F, s=s: one(C, s, lambda c: s_ma(c, 200), False, True))
    for s in ("SPY", "QQQ", "IWM", "SMH", "XLE", "GLD"):
        add(f"fund-{s}-dip", "Funds", f"{s} after a two-day dip inside a 200-day uptrend", lambda C, V, F, s=s: one(C, s, s_rsi2, False))
    for s in ("SPY", "QQQ", "TLT", "GLD"):
        add(f"fund-{s}-boll", "Funds", f"{s} long or short, back to the 20-day average after a two-sigma stretch", lambda C, V, F, s=s: one(C, s, s_boll))
    for s in ("SPY", "QQQ", "IWM"):
        add(f"fund-{s}-turn", "Funds", f"{s} around the turn of the month only", lambda C, V, F, s=s: one(C, s, s_turn, False))
    M = ["GLD", "SLV", "USO", "DBC", "UUP", "TLT"]
    add("fund-six-ls", "Funds", "Gold, silver, oil, commodities, the dollar and bonds, each with its 12-month direction, weekly", lambda C, V, F: each(C, M, lambda c: s_mom(c, 252), True, True))
    add("fund-TQQQ-ma200", "Funds", "The triple Nasdaq fund TQQQ while the Nasdaq 100 is above its 200-day average", lambda C, V, F: when(C, g(C, "QQQ") > ma(g(C, "QQQ"), 200), {"TQQQ": 1.0}))
    add("fund-UPRO-ma200", "Funds", "The triple S&P fund UPRO while the S&P 500 is above its 200-day average", lambda C, V, F: when(C, g(C, "SPY") > ma(g(C, "SPY"), 200), {"UPRO": 1.0}))
    add("fund-TQQQ-calm", "Funds", "TQQQ while the VIX is under 20, otherwise cash", lambda C, V, F: when(C, g(C, "^VIX") < 20, {"TQQQ": 1.0}))
    add("fund-UPRO-TMF", "Funds", "55% triple stocks, 45% triple bonds, monthly", lambda C, V, F: fixed(C, {"UPRO": 0.55, "TMF": 0.45}))
    add("fund-SMH-halloween", "Funds", "Chip stocks from November to April only", lambda C, V, F: when(C, pd.Series(C.index.month.isin([11, 12, 1, 2, 3, 4]), C.index), {"SMH": 1.0}))
    add("fund-vix-relief", "Funds", "The S&P 500 for 20 trading days after the VIX falls back under 25 from above", lambda C, V, F: when(C, (lambda v: pd.Series(_hold((v < 25) & (v.shift(1) >= 25), None, days=20), v.index) > 0)(g(C, "^VIX")), {"SPY": 1.0}))
    add("fund-credit-qqq", "Funds", "The Nasdaq 100 while risky bonds beat safe ones, otherwise cash", lambda C, V, F: when(C, macro["credit"][1](C), {"QQQ": 1.0}))
    for a, b in (("SMH", "QQQ"), ("IWM", "QQQ"), ("EEM", "SPY"), ("SLV", "GLD"), ("XLE", "USO")):
        add(f"fund-{a}-{b}-trend", "Funds", f"{a} against {b}, with the 60-day direction of their ratio", lambda C, V, F, a=a, b=b: pair(C, a, b, "trend"))
        add(f"fund-{a}-{b}-back", "Funds", f"{a} against {b}, back to normal after a stretch", lambda C, V, F, a=a, b=b: pair(C, a, b, "back"))

    # 9. funds ranked against each other, and published mixes
    r = lambda C, n, names: C[names] / C[names].shift(n) - 1  # noqa: E731
    rot = "Funds against each other"
    add("rot-sector3", rot, "The 3 US sectors with the strongest 6 months, monthly", lambda C, V, F: monthly(top(r(C, 182, SECTORS), 3)))
    add("rot-sector-weak", rot, "The 3 US sectors with the weakest month, monthly", lambda C, V, F: monthly(ranked(-r(C, 30, SECTORS), 3, False)))
    add("rot-sector-calm", rot, "The 3 calmest US sectors, monthly", lambda C, V, F: monthly(ranked(-C[SECTORS].pct_change(fill_method=None).rolling(90).std(), 3, False)))
    add("rot-sector-ls", rot, "Buy the 3 strongest US sectors, sell the 3 weakest, by 12 months, monthly", lambda C, V, F: monthly(ranked(r(C, 365, SECTORS), 3, True)))
    add("rot-style", rot, "The stock style fund (momentum, calm, quality, value) with the strongest 6 months, monthly", lambda C, V, F: monthly(top(r(C, 182, ["MTUM", "USMV", "QUAL", "VLUE"]), 1)))
    A = ["SPY", "QQQ", "IWM", "EFA", "EEM", "VNQ", "DBC", "GLD", "TLT", "LQD"]
    add("rot-gem", rot, "US or foreign stocks, whichever had the better year, and bonds when both lag cash (Antonacci)",
        lambda C, V, F: monthly((lambda R: pd.DataFrame({"SPY": (R.SPY >= R.EFA) & (R.SPY > 0.03), "EFA": (R.EFA > R.SPY) & (R.SPY > 0.03), "IEF": R.SPY <= 0.03}).astype(float))(r(C, 365, ["SPY", "EFA"]))))
    add("rot-top3", rot, "The 3 strongest of 10 kinds of assets over 6 months, monthly", lambda C, V, F: monthly(top(r(C, 182, A), 3)))
    add("rot-top1", rot, "The single strongest of 10 kinds of assets over 3 months, monthly", lambda C, V, F: monthly(top(r(C, 91, A), 1)))
    add("rot-faber", rot, "Five kinds of assets, each held above its 10-month average (Faber)", lambda C, V, F: monthly(each(C, ["SPY", "EFA", "IEF", "VNQ", "DBC"], lambda c: s_ma(c, 210), False)))
    fast = lambda C, n: 12 * r(C, 30, n) + 4 * r(C, 91, n) + 2 * r(C, 182, n) + r(C, 365, n)  # noqa: E731
    add("rot-vaa", rot, "The strongest of US, foreign, emerging stocks and bonds, and safe bonds when any is falling (Keller's VAA)",
        lambda C, V, F: monthly((lambda R, S: top(R, 1).mul((R > 0).all(axis=1).astype(float), axis=0).join(ranked(S, 1, False).mul((~(R > 0).all(axis=1)).astype(float), axis=0), rsuffix="_safe"))(fast(C, ["SPY", "EFA", "EEM", "LQD"]), fast(C, ["SHY", "IEF", "HYG"]))))
    add("rot-haa", rot, "The 4 strongest of 8 kinds of assets while bonds are rising, otherwise cash (after Keller's HAA)", lambda C, V, F: monthly(top(fast(C, ["SPY", "IWM", "EFA", "EEM", "VNQ", "DBC", "IEF", "TLT"]), 4).mul((fast(C, ["IEF"])["IEF"] > 0).astype(float), axis=0)))
    add("rot-permanent", rot, "A quarter each in stocks, long bonds, gold and short bonds, monthly (Browne)", lambda C, V, F: fixed(C, {"SPY": .25, "TLT": .25, "GLD": .25, "SHY": .25}))
    add("rot-risk", rot, "Stocks, bonds, gold and commodities at equal risk, monthly", lambda C, V, F: monthly(inverse_risk(C, ["SPY", "TLT", "GLD", "DBC"])))
    add("rot-dips", rot, "The 3 of 10 kinds of assets with the weakest week, weekly", lambda C, V, F: weekly(ranked(-r(C, 7, A), 3, False)))

    # comparisons, not candidates: simply holding things, and coin flips that show what luck alone does
    H = "Comparison: just holding"
    for k, w, d in (("BTC", {"BTC.s": 1.0}, "Bitcoin"), ("ETH", {"ETH.s": 1.0}, "Ether"), ("SPY", {"SPY": 1.0}, "The S&P 500"), ("QQQ", {"QQQ": 1.0}, "The Nasdaq 100"), ("GLD", {"GLD": 1.0}, "Gold"),
                    ("6040", {"SPY": .6, "IEF": .4}, "60% stocks, 40% bonds"), ("COINS", {f"{c}.s": 1 / len(COINS) for c in COINS}, "The 23 coins in equal parts")):
        add(f"hold-{k}", H, f"{d}, bought and held" + (", evened out monthly" if len(w) > 1 else ""), lambda C, V, F, w=w: fixed(C, w) if len(w) > 1 else fixed(C, w, lambda W: W))
    for i in range(1, 26):
        add(f"flip-big4-{i:02d}", "Comparison: coin flips", "Long or short Bitcoin, Ether, Solana and XRP by a weekly coin flip", lambda C, V, F, i=i: coin_flips(C, f"big4-{i}", ["BTC", "ETH", "SOL", "XRP"]))
        add(f"flip-one-{i:02d}", "Comparison: coin flips", "Long or short Bitcoin by a weekly coin flip", lambda C, V, F, i=i: coin_flips(C, f"one-{i}", ["BTC"]))
    return L


def is_control(s: dict) -> bool:
    return s["family"].startswith("Comparison")
