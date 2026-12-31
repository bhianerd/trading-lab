# Backtest report

Data window 2020-01 to 2025-12 (development run, 2026 holdout excluded). Every number below is net of fees and slippage.

## A. Crypto trend following (long/flat, vol-targeted, walk-forward)

Costs: 15 bps per unit of turnover (exchange fee + slippage). Sharpe is vs a 4.5% T-bill rate.

- **Walk-forward (out-of-sample)**: 2022-01-01→2025-12-31  CAGR   23.2%  Sharpe  0.83  MaxDD  -23.3%  vol  22.9%  t=1.67
- Buy and hold, same assets and dates: 2022-01-01→2025-12-31  CAGR   16.6%  Sharpe  0.49  MaxDD  -72.2%  vol  62.0%  t=0.98
- Lookback picked each year: {2022: 20, 2023: 50, 2024: 150, 2025: 50}

In-sample, each fixed lookback over the whole period (for reference only):

- SMA 20: 2020-01-01→2025-12-31  CAGR   36.0%  Sharpe  1.26  MaxDD  -32.5%  vol  23.0%  t=3.09
- SMA 50: 2020-01-01→2025-12-31  CAGR   40.6%  Sharpe  1.39  MaxDD  -32.9%  vol  23.4%  t=3.40
- SMA 100: 2020-01-01→2025-12-31  CAGR   29.3%  Sharpe  1.01  MaxDD  -44.1%  vol  24.0%  t=2.47
- SMA 150: 2020-01-01→2025-12-31  CAGR   39.3%  Sharpe  1.26  MaxDD  -27.3%  vol  25.3%  t=3.10
- SMA 200: 2020-01-01→2025-12-31  CAGR   36.2%  Sharpe  1.17  MaxDD  -28.0%  vol  25.5%  t=2.86

- **A2 ensemble of all lookbacks (nothing tuned), same out-of-sample years**: 2022-01-01→2025-12-31  CAGR   17.4%  Sharpe  0.64  MaxDD  -19.3%  vol  21.6%  t=1.29

Calendar-year returns (out-of-sample):

| open_time | strategy | buy_hold |
|---|---|---|
| 2022 | -19.8% | -71.1% |
| 2023 | 53.8% | 184.1% |
| 2024 | 57.5% | 134.8% |
| 2025 | 18.8% | -4.2% |

## B. Funding-rate carry (long spot + short perp, walk-forward)

Costs: 10 bps fee + 3 bps slippage per leg each time a position opens or closes; capital = spot + 1/3 margin on the perp.

Average annualized funding paid to shorts, by year:

| calc_time | BTCUSDT | ETHUSDT | SOLUSDT | BNBUSDT | XRPUSDT | DOGEUSDT |
|---|---|---|---|---|---|---|
| 2020 | 17.2% | 27.5% | -12.6% | 2.5% | 24.6% | 9.4% |
| 2021 | 30.7% | 37.6% | 28.7% | 21.8% | 48.3% | 38.6% |
| 2022 | 4.2% | 0.8% | -38.1% | -12.7% | 0.0% | 3.5% |
| 2023 | 7.9% | 8.3% | 1.3% | -8.4% | 8.2% | 10.0% |
| 2024 | 12.0% | 13.0% | 13.7% | -3.3% | 14.2% | 14.0% |
| 2025 | 5.1% | 4.9% | 0.4% | -2.1% | 3.5% | 4.4% |

- **Walk-forward (out-of-sample)**: 2022-01-01→2025-12-31  CAGR    2.0%  Sharpe -6.10  MaxDD   -0.3%  vol   0.4%  t=-12.21
- Entry threshold picked each year: {2022: 0.15, 2023: 0.15, 2024: 0.15, 2025: 0.15}

In-sample by entry threshold (reference only):

- enter above 5%/yr: 2020-01-01→2025-12-31  CAGR    6.5%  Sharpe  1.28  MaxDD   -4.2%  vol   1.5%  t=3.13
- enter above 10%/yr: 2020-01-01→2025-12-31  CAGR    7.4%  Sharpe  1.95  MaxDD   -1.6%  vol   1.4%  t=4.78
- enter above 15%/yr: 2020-01-01→2025-12-31  CAGR    7.5%  Sharpe  2.12  MaxDD   -1.2%  vol   1.3%  t=5.20
- enter above 20%/yr: 2020-01-01→2025-12-31  CAGR    7.3%  Sharpe  1.95  MaxDD   -1.2%  vol   1.3%  t=4.78
- enter above 30%/yr: 2020-01-01→2025-12-31  CAGR    6.5%  Sharpe  1.46  MaxDD   -1.2%  vol   1.3%  t=3.58

Calendar-year returns (out-of-sample): 2022: 0.1%, 2023: 2.0%, 2024: 5.9%, 2025: 0.1%

## C. Kalshi favorites (buy the side priced in a favorite band, 2h before close, at the ask)

- KXHIGHNY: 60 events, 360 market snapshots
- KXHIGHCHI: 60 events, 360 market snapshots
- KXHIGHMIA: 60 events, 359 market snapshots
- KXHIGHAUS: 60 events, 360 market snapshots

**favorites failed:**
```
Traceback (most recent call last):
  File "/home/runner/work/trading-lab/trading-lab/tradelab/run_all.py", line 196, in main
    job()
  File "/home/runner/work/trading-lab/trading-lab/tradelab/run_all.py", line 190, in <lambda>
    ("favorites", lambda: run_favorites(lines, results, max_events, a.final)),
                          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/runner/work/trading-lab/trading-lab/tradelab/run_all.py", line 121, in run_favorites
    ev_by = _dev_only({b: kalshi.event_level(kalshi.favorites_trades(snap, *b)) for b in bands}, final)
                          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/runner/work/trading-lab/trading-lab/tradelab/strategies/kalshi.py", line 144, in event_level
    t = trades.dropna(subset=["ret"])
        ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.12.16/x64/lib/python3.12/site-packages/pandas/core/frame.py", line 8727, in dropna
    raise KeyError(np.array(subset)[check].tolist())
KeyError: ['ret']

```

## D. Kalshi daily Bitcoin contracts vs a spot + volatility model (2h before close)

No Kalshi KXBTCD data available.
