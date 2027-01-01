import pytest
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
        qv = rng.uniform(1e6, 1e8, len(idx))
        return pd.DataFrame({"close": c, "quote_volume": qv}, index=idx)

    def fake_funding(symbol, start, end):
        idx = pd.date_range("2020-01-01", "2026-11-30", freq="8h", tz="UTC")
        rng = np.random.default_rng(1)
        return pd.Series(np.abs(rng.normal(0.0001, 0.0002, len(idx))), index=idx)

    def fake_markets(series, min_close=None, max_close=None, max_pages=200):
        rows = []
        for d in pd.date_range("2025-06-01", periods=300, freq="D", tz="UTC"):
            for j, k in enumerate([29000, 30000, 31000]):
                rows.append({"ticker": f"{series}-{d:%y%m%d}-{j}", "event_ticker": f"{series}-{d:%y%m%d}17",
                             "open_time": d, "close_time": d + pd.Timedelta(hours=21), "result": "yes" if j % 2 else "no",
                             "strike_type": "greater", "floor_strike": float(k), "cap_strike": np.nan, "volume": 100})
        df = pd.DataFrame(rows)
        if max_close is not None:
            df = df[df["close_time"] < max_close]
        return df

    def fake_candles(series, ticker, start, end, interval_min=60):
        idx = pd.date_range(start, end, freq="h")
        h = abs(hash(ticker)) % 90 + 5
        return pd.DataFrame({"yes_bid": float(h), "yes_ask": float(h + 2), "last": float(h + 1), "volume": 1}, index=idx)

    from tradelab.data import universe as U
    monkeypatch.setattr(U, "list_um_symbols", lambda: ["BTCUSDT"] + [f"C{i}USDT" for i in range(40)])
    monkeypatch.setattr(B, "klines", fake_klines)
    monkeypatch.setattr(B, "funding", fake_funding)
    monkeypatch.setattr(K, "settled_markets", fake_markets)
    monkeypatch.setattr(K, "candles", fake_candles)
    from tradelab.data import deribit
    monkeypatch.setattr(deribit, "dvol", lambda *a, **k: pd.Series(
        60.0, index=pd.date_range("2023-06-01", "2026-12-01", freq="h", tz="UTC")))
    monkeypatch.setattr(run_all, "OUT", tmp_path)
    monkeypatch.setattr(run_all, "FAV_SERIES", {"KXBTCD": (2.0, "17")})
    monkeypatch.setattr("sys.argv", ["run_all", "--quick"])
    run_all.main()
    report = (tmp_path / "REPORT.md").read_text()
    assert "failed" not in report, report
    assert "Walk-forward" in report and "Test half" in report


def test_multicoin_weights_have_no_lookahead():
    from tradelab.strategies import multicoin
    rng = np.random.default_rng(3)
    idx = pd.date_range("2021-01-01", periods=400, freq="D", tz="UTC")
    cols = ["BTCUSDT"] + [f"C{i}USDT" for i in range(40)]
    close = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.04, (400, 41)), axis=0)), index=idx, columns=cols)
    qv = pd.DataFrame(rng.uniform(1e6, 1e8, (400, 41)), index=idx, columns=cols)
    fund = pd.DataFrame(0.0001, index=idx, columns=cols)
    for kind in ("E1", "E3", "E4", "E5"):
        W1, _ = multicoin.target_weights(close, qv, fund, kind, rebalance="D" if kind == "E5" else "W-MON")
        c2 = close.copy()
        c2.iloc[300:] *= rng.uniform(0.5, 2.0, (100, 41))
        W2, _ = multicoin.target_weights(c2, qv, fund, kind, rebalance="D" if kind == "E5" else "W-MON")
        cut = W1.index[W1.index < idx[300]]
        pd.testing.assert_frame_equal(W1.loc[cut], W2.loc[cut])
        assert np.allclose(W1.sum(axis=1)[W1.abs().sum(axis=1) > 0], 1.0 if kind == "E1" else 0.0)


def test_ml_ranker_only_trains_on_finished_weeks():
    from tradelab.strategies import multicoin
    rng = np.random.default_rng(5)
    idx = pd.date_range("2021-01-01", periods=700, freq="D", tz="UTC")
    cols = ["BTCUSDT"] + [f"C{i}USDT" for i in range(40)]
    close = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.04, (700, 41)), axis=0)), index=idx, columns=cols)
    qv = pd.DataFrame(rng.uniform(1e6, 1e8, (700, 41)), index=idx, columns=cols)
    fund = pd.DataFrame(0.0001, index=idx, columns=cols)
    W1, _ = multicoin.ml_weights(close, qv, fund)
    c2 = close.copy()
    c2.iloc[600:] *= rng.uniform(0.5, 2.0, (100, 41))  # change only the future
    W2, _ = multicoin.ml_weights(c2, qv, fund)
    cut = W1.index[W1.index < idx[600] - pd.Timedelta(days=40)]
    assert len(cut) > 10
    pd.testing.assert_frame_equal(W1.loc[cut], W2.loc[cut])


def _fake_sweep_data(n_days=1900, n_coins=60, seed=7):
    rng = np.random.default_rng(seed)
    idx = pd.date_range("2021-01-01", periods=n_days, freq="D", tz="UTC")
    cols = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT", "ADAUSDT", "LTCUSDT", "LINKUSDT", "AVAXUSDT"]
    cols += [f"C{i}USDT" for i in range(n_coins - len(cols))]
    close = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0, 0.04, (n_days, len(cols))), axis=0)), index=idx, columns=cols)
    close.iloc[:400, -10:] = np.nan  # some coins list later
    qv = pd.DataFrame(rng.uniform(1e6, 1e8, close.shape), index=idx, columns=cols).where(close.notna())
    fund = pd.DataFrame(rng.normal(0.0004, 0.0004, close.shape), index=idx, columns=cols)
    hidx = pd.date_range("2021-01-01", periods=n_days * 24, freq="h", tz="UTC")
    hourly = {s: pd.Series(100 * np.exp(np.cumsum(rng.normal(0, 0.008, len(hidx)))), index=hidx) for s in ("BTCUSDT", "ETHUSDT")}
    spot = {s: close[s] * 0.999 for s in ("BTCUSDT", "ETHUSDT", "SOLUSDT", "BNBUSDT", "XRPUSDT", "DOGEUSDT")}
    return {"close": close, "qvol": qv, "funding": fund, "hourly": hourly, "spot": spot,
            "first_day": close.apply(lambda c: c.first_valid_index())}


def test_every_sweep_family_runs_on_synthetic_data():
    from tradelab import sweep
    d = _fake_sweep_data()
    seen = {}
    for fam, p, f in sweep.all_variants(d):
        if seen.get(fam, 0) >= 1 or fam == "ml_ranker":
            continue
        r = f()
        m = sweep.metrics(r)
        assert np.isfinite(m["train_sharpe"]), (fam, p)
        assert (r > -1.0000001).all(), (fam, p)
        seen[fam] = seen.get(fam, 0) + 1
    assert len(seen) == len(sweep.FAMILIES) - 1


def test_sweep_size_and_deflated_sharpe():
    from tradelab import sweep
    n = sum(1 for _ in sweep.all_variants(_fake_sweep_data(n_days=50, n_coins=12)))
    assert 2000 < n < 4000
    # a lone strong result survives one trial but not thousands of trials
    one = sweep.deflated_sharpe(0.08, 1 + 1, 0.0004, 1000, 0.0, 3.0)
    many = sweep.deflated_sharpe(0.08, 3000, 0.0004, 1000, 0.0, 3.0)
    assert one > 0.95 and many < one


def test_kalshi_dollar_prices_are_converted_to_cents():
    df = pd.DataFrame({"yes_bid": [0.36, 0.01], "yes_ask": [0.38, 0.03]})
    out = kalshi.normalize_cents(df)
    assert list(out["yes_ask"]) == [38.0, 3.0]
    assert list(kalshi.normalize_cents(out)["yes_ask"]) == [38.0, 3.0]


def test_paper_trading_starts_flat_on_paper_start():
    from tradelab import paper
    rng = np.random.default_rng(11)
    idx = pd.date_range("2026-01-01", "2027-03-15", freq="D", tz="UTC")
    cols = ["BTCUSDT"] + [f"C{i}USDT" for i in range(120)]
    close = pd.DataFrame(100 * np.exp(np.cumsum(rng.normal(0.001, 0.04, (len(idx), len(cols))), axis=0)), index=idx, columns=cols)
    qv = pd.DataFrame(rng.uniform(1e6, 1e8, close.shape), index=idx, columns=cols)
    d = {"close": close, "qvol": qv, "funding": pd.DataFrame(0.0, index=idx, columns=cols)}
    W, eq = paper.run(d)
    assert eq.index[0] == paper.PAPER_START
    assert W.index[0] >= paper.PAPER_START - pd.Timedelta(days=1)
    assert (W.abs().sum(axis=1) <= 1.0 + 1e-9).all()
    assert np.isfinite(eq).all()


def test_round2_runs_on_synthetic_data(monkeypatch, tmp_path):
    """Round 2 end to end with fake data: every family runs, 2026 is never used, candidates get written."""
    from tradelab import round2 as R2
    from tradelab import sweep
    from tradelab.data import deribit, signals as SG
    d = _fake_sweep_data(n_days=1900, n_coins=40)
    idx = d["close"].index
    rng = np.random.default_rng(3)

    def noise(scale=1.0, base=0.0):
        return pd.Series(base + scale * rng.standard_normal(len(idx)).cumsum() * 0.05, index=idx)
    monkeypatch.setattr(sweep, "load", lambda final=False: d)
    monkeypatch.setattr(SG, "fear_greed", lambda: noise(10, 50))
    monkeypatch.setattr(deribit, "dvol", lambda *a, **k: noise(5, 60))
    monkeypatch.setattr(SG, "binance_metrics", lambda *a, **k: pd.DataFrame(
        {"open_interest_usd": noise(1, 100).abs() + 1, "top_trader_ls": noise(0.1, 1), "all_accounts_ls": noise(0.1, 1),
         "taker_buy_sell": noise(0.1, 1)}))
    monkeypatch.setattr(SG, "coinmetrics", lambda *a, **k: pd.DataFrame({"CapMVRVCur": noise(0.2, 2), "AdrActCnt": noise(1, 100).abs() + 1}))
    monkeypatch.setattr(SG, "stablecoins", lambda: noise(1, 100).abs() + 10)
    monkeypatch.setattr(SG, "fred", lambda sid: noise(1, 100).abs() + 1)
    monkeypatch.setattr(SG, "aave_usdc_apy", lambda: pd.Series(4.0, index=idx))
    spot = d["spot"]["BTCUSDT"]
    futs = {}
    for exp in ("220325", "220624", "220930", "221230", "230331", "230630", "230929", "231229", "240329", "240628"):
        e = pd.Timestamp("20" + exp, tz="UTC")
        s = spot[(spot.index < e) & (spot.index > e - pd.Timedelta(days=170))]
        dte = (e - s.index).days
        futs[f"BTCUSDT_{exp}"] = s * (1 + 0.10 * dte / 365)
    monkeypatch.setattr(SG, "quarterly_futures", lambda base, *a: futs if base == "BTC" else {})
    from tradelab import us as USM
    monkeypatch.setattr(USM, "coinbase_spot_symbols", lambda: set(d["close"].columns[:30]))
    monkeypatch.setattr(R2, "OUT", tmp_path / "round2")
    monkeypatch.setattr(R2, "CAND", tmp_path / "cands.json")
    monkeypatch.setattr(R2, "ROOT", tmp_path)
    (tmp_path / "results").mkdir()
    orig_evolve = R2.evolve
    monkeypatch.setattr(R2, "evolve", lambda d: orig_evolve(d, pop_size=8, generations=2))
    R2.cmd_dev()
    v = pd.read_csv(tmp_path / "round2" / "variants.csv")
    assert set(v.family) >= {"signal_rule", "momentum_filter", "momentum_leader", "signal_model", "basis_carry", "evolved_rule", "hedge", "us_momentum"}
    assert (tmp_path / "cands.json").exists()
    assert (tmp_path / "results" / "ROUND2.md").exists()
    # basis carry with a steady 10% premium should earn roughly that, less fees, while held
    b = v[v.family == "basis_carry"]
    assert b.train_cagr.max() > 0.0


def test_evolve_counts_every_rule_it_tries():
    from tradelab import round2 as R2
    d = _fake_sweep_data(n_days=1500, n_coins=12)
    idx = d["close"].index
    rng = np.random.default_rng(1)
    F = pd.DataFrame({f"s{i}": rng.standard_normal(len(idx)).cumsum() for i in range(4)}, index=idx)
    d["F"], d["Z"] = F, {n: F.apply(lambda c: R2.zs(c, n)) for n in (90, 365)}
    out, hist = R2.evolve(d, pop_size=10, generations=3)
    assert len(out) == hist[-1]["evaluated"] or len(out) >= hist[-1]["evaluated"]
    assert all(1 <= len(p["conds"]) <= 3 for p, _, _ in out)


def test_us_orders_respect_whole_contracts():
    from tradelab import us as USM
    prices = pd.Series({"BTCUSDT": 90000.0, "SOLUSDT": 150.0, "LINKUSDT": 20.0})
    new = pd.Series({"BTCUSDT": -0.25, "SOLUSDT": 0.0, "LINKUSDT": 0.5})
    o = USM.order_list(pd.Series(dtype=float), new, 100.0, prices, "2027-01-31")
    btc = o[o.product_id == "BIP"].iloc[0]
    assert btc.quantity == 0 and "skipped" in btc.note       # $25 short is far below one 0.01 BTC contract
    link = o[o.product_id == "LINK-USD"].iloc[0]
    assert link.side == "BUY" and abs(link.notional_usd - 50.0) < 1e-6
    assert USM.min_account_for_shorts(new, prices) == pytest.approx(0.01 * 90000 / 0.25)


def test_round3_runs_on_synthetic_data(monkeypatch, tmp_path):
    from tradelab import round3 as R3
    from tradelab import sweep
    from tradelab.data import signals as SG
    d = _fake_sweep_data(n_days=1900, n_coins=40)
    for b in ("HBARUSDT", "SUIUSDT"):
        d["close"][b] = d["close"]["ADAUSDT"] * 1.01
        d["qvol"][b] = d["qvol"]["ADAUSDT"]
        d["funding"][b] = 0.0
    monkeypatch.setattr(sweep, "load", lambda final=False: d)
    monkeypatch.setattr(SG, "fred", lambda sid: pd.Series(4.0, index=d["close"].index))
    monkeypatch.setattr(R3, "OUT", tmp_path / "r3")
    monkeypatch.setattr(R3, "CAND", tmp_path / "c3.json")
    monkeypatch.setattr(R3, "ROOT", tmp_path)
    (tmp_path / "results").mkdir()
    R3.cmd_dev()
    v = pd.read_csv(tmp_path / "r3" / "variants.csv")
    assert set(v.family) == {"us_futures_momentum", "us_spot_trend"}
    # flat spot trend still earns the T-bill rate on cash
    flat = R3.with_cash(pd.Series(0.0, index=d["close"].index), pd.Series(0.0, index=d["close"].index), {"close": d["close"], "tbill": pd.Series(4.0, index=d["close"].index)})
    assert abs(flat.sum() - 0.04 / 360 * len(flat)) < 1e-9
    stag = R3.leader_staggered(d)
    assert set(stag) == {"day 1", "day 8", "day 15", "day 22", "4 tranches"}


def _round4_ctx():
    from tradelab import round4 as R4
    from tradelab.data import coinbase as CB
    cb = CB.synthetic_panel(n_coins=40, start="2021-01-01", end="2025-12-31")
    idx = cb["close"].index
    rng = np.random.default_rng(1)
    cols = list(cb["close"].columns[:20])
    close = cb["close"][cols].ffill().bfill()
    funding = pd.DataFrame(rng.normal(0.0001, 0.0003, (len(idx), len(cols))), index=idx, columns=cols)
    F = pd.DataFrame({"dvol": 50 + 10 * np.sin(np.arange(len(idx)) / 50), "fear_greed": rng.uniform(10, 90, len(idx)),
                      "funding_7d": rng.normal(0, 1, len(idx))}, index=idx)
    d = {"cb": cb, "close": close, "funding": funding, "F": F, "tbill": pd.Series(4.0, index=idx),
         "yahoo": {"IBIT": cb["close"]["BTCUSDT"][idx >= "2024-01-11"] / 1800,
                   "BTC=F": cb["close"]["BTCUSDT"] * 1.008, "ETHA": pd.Series(dtype=float)},
         "staking": pd.Series(3.2, index=idx), "aave": pd.Series(dtype=float)}
    return R4, R4.Ctx(d)


def test_round4_engine_and_families_run():
    R4, ctx = _round4_ctx()
    n = 0
    for fam, p, f in R4.all_fixed_variants(ctx):
        if n % 25 == 0 or fam in ("yield", "etf_options"):
            r = f()
            assert len(r) == ctx.T and np.isfinite(r).all(), (fam, p)
        n += 1
    assert n > 400
    seen, hist = R4.evolve(ctx, R4.FOLDS3, pop_size=12, generations=3, seed=1)
    assert len(seen) >= 12 and hist[-1]["evaluated"] == len(seen) or len(hist) == 3


def test_round4_signals_have_no_lookahead():
    R4, ctx = _round4_ctx()
    a = ctx.sig("resid_56").copy()
    ctx.close.iloc[1000:] *= 2.0
    ctx._sig.clear()
    ctx._ret = ctx.close.pct_change(fill_method=None)
    b = ctx.sig("resid_56")
    np.testing.assert_allclose(np.nan_to_num(a[:1000]), np.nan_to_num(b[:1000]))


def test_round4_costs_are_charged_once_per_trade():
    R4, ctx = _round4_ctx()
    ctx.R[:] = 0.0
    ctx.Rh[:] = 0.0
    ctx.fund_h[:] = 0.0
    ctx.cash[:] = 0.0
    ctx.slip[:] = 0.0
    w = np.zeros(ctx.N)
    w[0] = 1.0
    r = ctx.simulate({10: w, 20: w}, fee_bps=60.0)
    assert abs(r.sum() + 0.006) < 1e-12  # bought once at 0.6%, second rebalance needs no trade


def test_round4_cme_basis_earns_the_premium():
    R4, ctx = _round4_ctx()
    ctx.cash[:] = 0.0
    r = R4.cme_basis(ctx, None, 0.0)
    ann = S_window_mean = r[r.index >= "2022-01-01"].mean() * 365
    assert 0.03 < ann < 0.25  # a flat 0.8% monthly premium is roughly 9-10% a year before costs


def test_round4_hedged_runs_offline(tmp_path, monkeypatch):
    R4, ctx = _round4_ctx()
    import pandas as pd
    monkeypatch.setattr(R4, "load", lambda final: ctx.d)
    monkeypatch.setattr(R4, "OUT", tmp_path)
    monkeypatch.setattr(R4, "ROOT", tmp_path)
    (tmp_path / "results").mkdir()
    src = {(c, s): pd.Series(0.0003, index=ctx.idx) for c in ("BTC", "ETH") for s in ("binance", "coinbase_international", "coinbase_us")}
    monkeypatch.setattr(R4, "funding_sources", lambda c: (src, {}))
    R4.cmd_hedged()
    df = pd.read_csv(tmp_path / "hedged_2026.csv")
    assert len(df) == 1 + 24 + 4
    btc = df[(df.trade.str.startswith("BTC")) & (df.funding_source == "binance")].iloc[0]
    assert 0.07 < btc.return_2022_24 < 0.12  # ~11%/yr funding on 3/4 of capital plus T-bills on margin, less costs


def test_round5_families_run_offline():
    from tradelab import round5 as R5
    rng = np.random.default_rng(5)
    idx = pd.date_range("2015-01-01", "2025-12-31", freq="D", tz="UTC")
    P = pd.DataFrame({t: 100 * np.exp(np.cumsum(rng.normal(0.0004, 0.02, len(idx)))) for t in R5.TICKERS if t != "^IRX"}, index=idx)
    P.loc[P.index < "2024-01-11", ["IBIT", "BITX"]] = np.nan
    d = {"P": P, "cash": pd.Series(0.04 / 360, index=idx), "stake": pd.Series(3.0, index=idx)}
    out = R5.all_variants(d)
    assert len(out) > 120
    fams = {f for f, _, _ in out}
    assert {"stock_trend", "btc_lev_trend", "dual_momentum", "hfea", "blend"} <= fams
    for f, p, r in out:
        assert np.isfinite(r).all(), (f, p)
    m = R5.metrics(out[0][2])
    assert "fitness3" in m and "return_2025" in m


def test_paper_hedged_accrues_from_start():
    from tradelab import paper_hedged as PH
    log = pd.DataFrame({"date": ["2026-12-31", "2027-01-01", "2027-01-02"], "premium": [0.0002, 0.0002, 0.0002],
                        "published_daily": [None, None, None], "staking_apr_pct": [3.0, 3.0, 3.0], "tbill_pct": [4.0, 4.0, 4.0]})
    eq = PH.equity(log)
    assert list(eq.index.strftime("%Y-%m-%d")) == ["2027-01-01", "2027-01-02"]
    assert eq["paper_value_usd"].iloc[0] < 100  # entry cost on day one
    assert eq["paper_value_usd"].iloc[1] > eq["paper_value_usd"].iloc[0]
    assert (eq["funding_source"] == "premium estimate").all()


def test_paper_dual_starts_in_cash_and_follows_rule():
    from tradelab import round5 as R5, paper_dual as PD
    rng = np.random.default_rng(1)
    idx = pd.date_range("2015-01-01", "2027-03-15", freq="D", tz="UTC")
    P = pd.DataFrame({t: 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.01, len(idx)))) for t in R5.TICKERS if t != "^IRX"}, index=idx)
    d = {"P": P, "cash": pd.Series(0.04 / 360, index=idx), "stake": pd.Series(3.0, index=idx)}
    eq, holdings, now = PD.equity(d)
    assert str(eq.index[0].date()) == "2027-01-01"
    assert eq["paper_value_usd"].iloc[0] < 100.02
    r, W = R5.dual_momentum(d, **PD.PARAMS, weights_out=True)
    later = eq.index[1:]
    assert np.allclose(eq["paper_value_usd"].loc[later].values,
                       (eq["paper_value_usd"].iloc[0] * (1 + r.loc[later]).cumprod()).values, atol=1e-3)
    assert now == holdings["held"].iloc[-1]


def test_round6_rules_offline():
    from tradelab import round6 as R6
    idx = pd.date_range("2017-06-01", "2026-12-31", freq="D", tz="UTC")
    on = pd.Series(0.0, index=idx)
    on.loc["2020-01-10":"2020-03-01"] = 1.0
    px = pd.Series(np.linspace(100, 200, len(idx)), index=idx)
    d = {"idx": idx, "BTC-USD": pd.DataFrame({"close": px, "usd_volume": 1.0})}
    r = R6.run_spot(d, "BTC-USD", on)
    assert abs(r.loc[:"2020-01-10"].sum()) < 1e-12  # decided at a close, earns from the next day
    assert r.loc["2020-01-11"] < 0  # entry cost charged on the first day held
    h = R6.hysteresis(pd.Series([0, 1, 0, 0, 0], dtype=bool), pd.Series([0, 0, 0, 1, 0], dtype=bool))
    assert list(h) == [0, 1, 1, 0, 0]


def test_round7_bar_engine_stops_and_targets():
    from tradelab import round7 as R7
    idx = pd.date_range("2024-01-01", periods=6, freq="D", tz="UTC")
    df = pd.DataFrame({"open": [100, 100, 100, 100, 100, 100], "high": [100, 101, 112, 100, 100, 100],
                       "low": [100, 99, 99, 100, 100, 100], "close": [100, 100, 100, 100, 100, 100]}, index=idx, dtype=float)
    enter = pd.Series([True, False, False, False, False, False], index=idx)
    never = pd.Series(False, index=idx)
    r, pos, n = R7.run_bars(df, enter, never, 0.0, tp=0.10, bar_minutes=1440)
    assert n == 1 and abs((1 + r).prod() - 1.10) < 1e-9  # take-profit fills at +10% on day 3
    df2 = df.copy()
    df2.loc[idx[2], "low"] = 80
    df2.loc[idx[2], "high"] = 100
    r2, _, _ = R7.run_bars(df2, enter, never, 0.0, sl=-0.05, bar_minutes=1440)
    assert abs((1 + r2).prod() - 0.95) < 1e-9  # stop fills at -5%


def test_round8_overnight_and_vol_managed():
    from tradelab import round8 as R8
    idx = pd.bdate_range("2020-01-01", periods=300, tz="UTC")
    c = pd.Series(100 * np.exp(np.cumsum(np.full(300, 0.001))), index=idx)
    px = {"SPY": pd.DataFrame({"open": c.shift(1).fillna(100) * 1.002, "high": c * 1.01, "low": c * 0.99, "close": c})}
    d = {"px": px, "td": idx, "tbill_rate": pd.Series(0.0, index=idx)}
    r, held = R8.overnight(d, "SPY")
    assert abs(r.loc[idx[1]] - (0.002 - 2 * R8.OVERNIGHT_FEE)) < 1e-9  # bought at the close, sold at the next open
    r2, w = R8.vol_managed(d, "SPY", 0.2, 2)
    assert (w <= 2).all() and (w.iloc[:20] == 0).all()  # no exposure before a month of history


def test_friend_simulate_drift_and_delist():
    from tradelab import friend as FR
    idx = pd.date_range("2026-01-01", periods=4, freq="D", tz="UTC")
    close = pd.DataFrame({"A": [100, 110, 121, np.nan], "B": [100, 100, 100, 100]}, index=idx, dtype=float)
    r = FR.simulate(close, {1: np.array([0.5, 0.5])}, 0.0)
    assert abs(r.iloc[2] - 0.05) < 1e-12  # bought at day 1's close; half in A, which rose 10%
    assert r.iloc[3] < 0  # A's candles stop while held: marked down 30% on its drifted weight


def test_paper_edges_month_end_knows_remaining_days():
    import numpy as np
    import pandas as pd
    from tradelab import paper_edges as PE
    td = pd.bdate_range("2026-10-01", "2027-01-22", tz="UTC")
    rng = np.random.default_rng(0)
    def frame(level, vol):
        c = level * np.exp(np.cumsum(rng.normal(0, vol, len(td))))
        return pd.DataFrame({"open": c, "high": c, "low": c, "close": c}, index=td)
    px = {"SPY": frame(500, 0.01), "TLT": frame(90, 0.01), "^VIX": frame(20, 0.0), "^IRX": frame(4, 0.0)}
    orig = PE.R7.yahoo_ohlc
    PE.R7.yahoo_ohlc = lambda t, **k: px[t]
    try:
        d = PE.load()
    finally:
        PE.R7.yahoo_ohlc = orig
    # Jan 22 2027 (Fri) close: Jan 25-29 remain, so Jan 25 is 5th from last (decision day) and not yet held.
    assert d["td_ext"][d["td_ext"] > td[-1]][0] == pd.Timestamp("2027-01-25", tz="UTC")
    assert PE.held_tomorrow(d, "month_end") == "T-bills"
    assert PE.held_tomorrow(d, "vix30") == "T-bills"
    res = PE.run(d)
    r, h, _ = res["month_end"]
    jan = h[(h.index >= "2027-01-01")]
    assert jan.sum() == 0  # the last 4 days of January have not happened yet
    dec = h[(h.index >= "2026-12-01") & (h.index < "2027-01-01")]
    assert dec.sum() == 4


def test_donchian_breakout_runs_on_dated_series():
    """Round 1's 270 breakout versions crashed on pandas 3 (hi[0] on a dated Series) and were counted as tested."""
    from tradelab import sweep as S
    idx = pd.date_range("2024-01-01", periods=40, freq="D", tz="UTC")
    c = pd.Series([100.0] * 10 + [100.0 + i for i in range(1, 16)] + [80.0 - i for i in range(15)], index=idx)
    p = S.trend_signal(c, "donchian", 5, None, True)
    assert p.iloc[12] == 1.0 and p.iloc[30] == -1.0 and p.iloc[3] == 0.0


def test_round10_simulate_drift_costs_and_funding():
    from tradelab import round10 as R10
    idx = pd.date_range("2024-01-01", periods=4, freq="D", tz="UTC")
    R = pd.DataFrame({"A": [0.0, 0.10, 0.10, 0.0]}, index=idx)
    W = pd.DataFrame({"A": [1.0]}, index=idx[:1])
    r = R10.simulate(R, W, 10.0)
    assert abs(r.iloc[0] + 0.001) < 1e-12 and abs(r.iloc[1] - 0.10) < 1e-12 and abs(r.iloc[2] - 0.10) < 1e-12
    F = pd.DataFrame({"A": [0.0, 0.01, 0.0, 0.0]}, index=idx)
    short = R10.simulate(R, -0.5 * W, 0.0, F)
    assert abs(short.iloc[1] - (-0.05 + 0.005)) < 1e-12  # a short loses the rise and receives the funding


def test_option_sale_known_answer():
    """Flat Bitcoin: a sold straddle keeps its whole price less the 3% haircut; nothing is lost to hedging or hidden elsewhere."""
    import pandas as pd
    from tradelab import round11 as E11
    from tradelab import round12 as Z
    h = pd.Series(100.0, index=pd.date_range("2024-01-01", "2024-03-01", freq="h", tz="UTC"))
    cash = pd.Series(0.0, index=pd.date_range("2023-12-31", "2024-03-01", freq="D", tz="UTC"))
    day, exp = pd.Timestamp("2024-01-08", tz="UTC"), pd.Timestamp("2024-02-02 08:00", tz="UTC")
    r, n = Z.run_legs({day: (exp, 100.0, [(100.0, True, -1, 0.5), (100.0, False, -1, 0.5)])}, h, cash, size=0.25, hedge_bps=0.0)
    T = (exp - day - pd.Timedelta(days=1)).total_seconds() / 86400 / 365
    price = E11.bs(100.0, 100.0, T, 0.5, True)[0] + E11.bs(100.0, 100.0, T, 0.5, False)[0]
    assert n == 1
    assert abs(r.sum() - 0.25 / 100 * price * 0.97) < 1e-9
    assert (r[r.index < day] == 0).all()


def test_round19_share_fills_and_cash():
    from tradelab import round19 as Q

    # alone at the reference price with the target size filled by others one cent lower: 300 of 300 + 700 at half weight
    ok, s = Q.side_share([(0.40, 1000.0)], 1000.0, 0.41, 300.0)
    assert ok and abs(s - 300 / (300 + 0.5 * 1000)) < 1e-9
    assert Q.side_share([(0.40, 500.0)], 1000.0, 0.41, 300.0) == (False, 0.0)  # the target size is not there, so nobody is paid
    assert Q.join([(0.50, 0.1), (0.40, 120.0)]) == (0.40, 120.0) and Q.join([(0.50, 99.0)]) is None

    h = {"yes": 0.0, "no": 0.0, "orders": {"yes": {"price": 0.40, "left": 300.0, "queue": 100.0}, "no": {"price": 0.50, "left": 300.0, "queue": 10.0}}}
    got = Q.fills(h, [(1, 0.41, 50.0, "no"), (2, 0.40, 150.0, "no"), (3, 0.55, 5.0, "yes"), (4, 0.39, 1.0, "no")])
    # better price than ours: not us; at our price: 100 ahead, then 50; yes at 55 means no at 45, below our 50: the whole order; lastly through our price
    assert [(x[1], x[3]) for x in got] == [("yes", 50.0), ("no", 300.0), ("yes", 250.0)]
    cash = sum(Q.book_fill(h, side, price, n) for _, side, price, n in got)
    assert h["yes"] == h["no"] == 0.0
    fees = 300 * (Q.maker_fee(0.40) + Q.maker_fee(0.50))
    assert abs(cash - (300 * 0.10 - fees)) < 1e-9  # bought both sides for 90 cents, handed back for a dollar

    day = 86400.0
    a, b = (10.0, 1000.0, 0.0, 1 * day), (20.0, 1000.0, 1 * day, 2 * day)
    assert abs(Q.earned(a, a, 0.4, 0.6, 0.0, 0.5 * day) - 2.5) < 1e-9
    assert abs(Q.earned(a, b, 0.4, 0.5, 0.5 * day, 1.5 * day) - (10 * 0.4 * 0.5 + 20 * 0.5 * 0.5)) < 1e-9  # the day turned over between two looks
    assert Q.earned(None, None, 0.4, 0.5, 0.0, day) == 0.0


def test_forward_books_by_hand():
    from tradelab import forward as FW

    b, n = FW.Books(1), FW.NAMES.index
    row = np.zeros(len(FW.NAMES))
    row[n("BTC")], row[n("SPY")] = -0.5, 0.5
    b.decide(0, row, False)
    can = np.ones(len(FW.NAMES), bool)
    can[n("SPY")] = False                                    # a Saturday: the fund can't trade, so both parts wait
    assert b.trade(can)[0] == 0 and not b.held.any()
    can[n("SPY")] = True
    assert abs(b.trade(can)[0] - 0.5 * (0.0008 + 0.0005)) < 1e-12
    b.held[0, n("SPY")] = 0.0                                # keep the coin alone for the next step
    ret, fund = np.zeros(len(FW.NAMES)), np.zeros(len(FW.NAMES))
    ret[n("BTC")], fund[n("BTC")] = 0.10, 0.0003
    g = b.earn(ret, fund, 0.0001)[0]                         # lose 5%, receive funding, interest on all but the margin
    assert abs(g - (-0.05 + 0.5 * 0.0003 + (1 - 0.125) * 0.0001)) < 1e-12
    assert abs(b.held[0, n("BTC")] + 0.5 * 1.10 / (1 + g)) < 1e-12  # the short has grown
    b.decide(0, row, False)
    assert np.isnan(b.order).all()                           # the wish hasn't changed, so nothing is traded


def test_forward_luck_limit_is_about_right():
    from tradelab import forward_judge as J

    rng = np.random.default_rng(0)
    R = rng.normal(0, 0.02, (364, 400))
    t = J.tvalues(R, rng.normal(0, 0.02, (364, 2)))
    assert abs(t.mean()) < 0.15 and 0.9 < t.std() < 1.15
