"""Offline tests on synthetic data: fee math, no lookahead, and sanity of each engine."""
import numpy as np
import pandas as pd

from tradelab.data.kalshi import taker_fee_cents
from tradelab.metrics import stats
from tradelab.strategies import carry, kalshi, trend


def _days(n, seed=0, drift=0.0, vol=0.03):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2020-01-01", periods=n, freq="D", tz="UTC")
    return pd.Series(100 * np.exp(np.cumsum(rng.normal(drift, vol, n))), index=idx)


def test_kalshi_fee_matches_published_formula():
    assert taker_fee_cents(50) == 2      # 0.07*0.5*0.5 = $0.0175 -> 2c
    assert taker_fee_cents(95) == 1      # $0.003325 -> 1c
    assert taker_fee_cents(5) == 1


def test_trend_has_no_lookahead():
    c = _days(800)
    base = trend.positions(c, 50)
    c2 = c.copy()
    c2.iloc[600:] *= 3.0  # change the future
    alt = trend.positions(c2, 50)
    pd.testing.assert_series_equal(base.iloc[:600], alt.iloc[:600])


def test_trend_on_random_walk_does_not_print_money():
    sharpes = []
    for seed in range(20):
        c = pd.DataFrame({"X": _days(1500, seed)})
        sharpes.append(stats(trend.net_returns(c, 50, 15.0))["sharpe"])
    assert np.mean(sharpes) < 0.3  # costs should push a no-edge market below zero on average


def test_carry_collects_funding_minus_costs():
    idx = pd.date_range("2021-01-01", periods=400, freq="D", tz="UTC")
    px = pd.Series(100.0, index=idx)
    f_idx = pd.date_range("2021-01-01", periods=400 * 3, freq="8h", tz="UTC")
    f = pd.Series(0.0003, index=f_idx)   # 0.03% every 8h = ~33%/yr
    r = carry.sleeve(px, px, f, entry=0.10, perp_leverage=3.0)
    ann = r.mean() * 365
    expected = 0.0009 * 365 / (1 + 1 / 3)  # ~24.6%/yr on capital
    assert abs(ann - expected) < 0.01


def test_carry_off_when_funding_low():
    idx = pd.date_range("2021-01-01", periods=100, freq="D", tz="UTC")
    px = _days(100)
    f = pd.Series(0.00001, index=pd.date_range("2021-01-01", periods=300, freq="8h", tz="UTC"))
    r = carry.sleeve(px.set_axis(idx), px.set_axis(idx), f, entry=0.10)
    assert (r == 0).all()


def test_model_prob_atm_is_about_half():
    p = kalshi.model_prob(100_000, 0.005, 2.0, "greater", 100_000, None)
    assert abs(p - 0.5) < 0.01
    assert kalshi.model_prob(100_000, 0.005, 2.0, "greater", 90_000, None) > 0.99


def test_favorites_settlement_math():
    snap = pd.DataFrame([{"event_ticker": "E1", "ticker": "T1", "close_time": pd.Timestamp("2025-01-01", tz="UTC"),
                          "yes_bid": 89, "yes_ask": 90, "result": "yes"},
                         {"event_ticker": "E2", "ticker": "T2", "close_time": pd.Timestamp("2025-01-02", tz="UTC"),
                          "yes_bid": 8, "yes_ask": 10, "result": "yes"}])
    t = kalshi.favorites_trades(snap, 85, 95)
    assert list(t["side"]) == ["yes", "no"]
    fee = taker_fee_cents(90)
    assert abs(t["ret"].iloc[0] - (100 - 90 - fee) / (90 + fee)) < 1e-12
    assert t["ret"].iloc[1] == -1.0  # bought NO at 92c, YES won


def test_end_to_end_on_synthetic_data(monkeypatch, tmp_path):
    """Runs the whole pipeline with fake data sources, to catch wiring bugs offline."""
    from tradelab import run_all
    from tradelab.data import binance as B
    from tradelab.data import kalshi as K

    def fake_klines(symbol, interval, start, end, market="spot"):
        freq = "h" if interval == "1h" else "D"
        idx = pd.date_range("2020-01-01", "2026-11-30", freq=freq, tz="UTC")
        rng = np.random.default_rng(abs(hash((symbol, interval))) % 2**32)
        vol = 0.03 if freq == "D" else 0.006
        c = 30000 * np.exp(np.cumsum(rng.normal(0, vol, len(idx))))
        if market == "um":
            c = c * 1.0005
        return pd.DataFrame({"close": c}, index=idx)

    def fake_funding(symbol, start, end):
        idx = pd.date_range("2020-01-01", "2026-11-30", freq="8h", tz="UTC")
        rng = np.random.default_rng(1)
        return pd.Series(np.abs(rng.normal(0.0001, 0.0002, len(idx))), index=idx)

    def fake_markets(series, max_pages=200):
        rows = []
        for d in pd.date_range("2025-01-01", periods=120, freq="D", tz="UTC"):
            for j, k in enumerate([29000, 30000, 31000]):
                rows.append({"ticker": f"{series}-{d:%y%m%d}-{j}", "event_ticker": f"{series}-{d:%y%m%d}",
                             "open_time": d, "close_time": d + pd.Timedelta(hours=21), "result": "yes" if j % 2 else "no",
                             "strike_type": "greater", "floor_strike": float(k), "cap_strike": np.nan, "volume": 100})
        return pd.DataFrame(rows)

    def fake_candles(series, ticker, start, end, interval_min=60):
        idx = pd.date_range(start, end, freq="h")
        h = abs(hash(ticker)) % 90 + 5
        return pd.DataFrame({"yes_bid": float(h), "yes_ask": float(h + 2), "last": float(h + 1), "volume": 1}, index=idx)

    monkeypatch.setattr(B, "klines", fake_klines)
    monkeypatch.setattr(B, "funding", fake_funding)
    monkeypatch.setattr(K, "settled_markets", fake_markets)
    monkeypatch.setattr(K, "candles", fake_candles)
    monkeypatch.setattr(run_all, "OUT", tmp_path)
    monkeypatch.setattr(run_all, "FAV_SERIES", ["KXBTCD"])
    monkeypatch.setattr(kalshi.time, "sleep", lambda s: None)
    monkeypatch.setattr("sys.argv", ["run_all", "--quick"])
    run_all.main()
    report = (tmp_path / "REPORT.md").read_text()
    assert "failed" not in report, report
    assert "Walk-forward" in report and "Test half" in report
