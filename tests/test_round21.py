import math

import numpy as np
import pandas as pd

from tradelab import paper_payday as P
from tradelab import round21 as Q


def test_walk_takes_the_best_orders_first_and_refuses_a_thin_book():
    book = [(10.0, 5.0), (11.0, 5.0)]
    assert P.walk(book, n=5) == (10.0, 5.0)
    avg, n = P.walk(book, usd=105.0)
    assert math.isclose(n, 10.0) and math.isclose(avg, 10.5)
    assert P.walk(book, n=11) is None and P.walk([], usd=1) is None


def test_touch_price_is_a_chance_and_grows_with_time_and_nearness():
    a, b, c = Q.touch_price(100, 110, 0.05, 0.6, 0.0), Q.touch_price(100, 110, 0.2, 0.6, 0.0), Q.touch_price(100, 105, 0.05, 0.6, 0.0)
    assert 0 < a < b < 1 and a < c < 1
    assert 0 < Q.touch_price(100, 60, 0.05, 0.6, -0.5) < Q.touch_price(100, 90, 0.05, 0.6, -0.5)


def test_student_tail():
    assert abs(Q.student_tail(2.0, 10) - 0.0367) < 1e-3 and abs(Q.student_tail(1.96, 10000) - 0.025) < 1e-3


def test_small_account_holds_whole_contracts_and_pays_for_them():
    days = pd.date_range("2024-01-01", periods=3, tz="UTC")
    px = {"BTC": pd.Series([100.0, 110.0, 110.0], days), "ETH": pd.Series([100.0, 100.0, 100.0], days)}
    pos = {"BTC": pd.Series(1.0, days), "ETH": pd.Series(0.0, days)}
    none = {c: pd.Series(0.0, days) for c in px}
    e, paid = Q.small_account(px, pos, none, pd.Series(0.0, days), days[0], days[-1], cap=1500.0, fee=0.0, half_bp=0.0)
    # half of $1,500 buys 1.59 contracts of $472.30: two of them, which gain 10%
    assert math.isclose(e.iloc[1], 1500 + 2 * 472.3 * 0.1) and paid == 0.0


def test_payday_account_splits_what_pays_at_once():
    t = pd.Timestamp("2026-10-01 14:00", tz="UTC")
    y = pd.DataFrame({"at": [t, t], "market": ["A", "B"], "net_bp": [10.0, 30.0]})
    a = Q.payday_account(y, {"A": 20.0, "B": 4.0})
    assert np.isclose(a.r.iloc[0], (2.5 * 10 + 1.0 * 30) / 1e4)
