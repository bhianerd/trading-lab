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

Stress test of the untuned ensemble (same years): higher fees and trading a full day late.

| fees + slippage per trade | traded at signal close | traded one day late |
|---|---|---|
| 0.15% | 17.4%/yr, worst drop -19% | 18.3%/yr, worst drop -22% |
| 0.40% | 12.6%/yr, worst drop -24% | 13.5%/yr, worst drop -24% |
| 0.70% | 7.1%/yr, worst drop -30% | 8.0%/yr, worst drop -27% |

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

## E. Many coins at once (top 150 Binance perpetuals by volume, point in time, delisted coins included)

Universe: 927 USDT perpetual symbols in Binance's archive, 633 with data in the window, 609 ever in the top 150.
Costs: 5 bps fee + 3 to 25 bps slippage by liquidity on every weight change; funding paid by longs, received by shorts.
Weights are held fixed between weekly rebalances (daily for E5). Rules were fixed before seeing any result: nothing tuned.

- **E1 momentum, long only**: 2021-04-01→2025-12-31  CAGR  -33.7%  Sharpe -0.08  MaxDD  -93.1%  vol  87.5%  t=-0.17
  - avg 28 positions, turnover 38x/yr, 454 coins ever held (22 since delisted), largest position inf% of that coin's daily volume at $100k
- **E2 momentum + BTC trend filter**: 2021-04-01→2025-12-31  CAGR  -17.3%  Sharpe -0.12  MaxDD  -84.4%  vol  57.5%  t=-0.26
  - avg 21 positions, turnover 25x/yr, 425 coins ever held (21 since delisted), largest position inf% of that coin's daily volume at $100k
- **E3 momentum, long-short**: 2021-04-01→2025-12-31  CAGR   -1.3%  Sharpe -0.13  MaxDD  -55.6%  vol  23.2%  t=-0.28
  - avg 56 positions, turnover 42x/yr, 513 coins ever held (24 since delisted), largest position inf% of that coin's daily volume at $100k
- **E4 multi-factor, long-short**: 2021-04-01→2025-12-31  CAGR   12.4%  Sharpe  0.43  MaxDD  -45.5%  vol  23.1%  t=0.94
  - avg 56 positions, turnover 40x/yr, 516 coins ever held (23 since delisted), largest position inf% of that coin's daily volume at $100k
- **E5 daily reversal, long-short**: 2021-04-01→2025-12-31  CAGR  -60.5%  Sharpe -3.80  MaxDD  -98.9%  vol  24.7%  t=-8.29
  - avg 56 positions, turnover 542x/yr, 532 coins ever held (24 since delisted), largest position inf% of that coin's daily volume at $100k
- BTC buy and hold, same dates: 2021-04-01→2025-12-31  CAGR    8.7%  Sharpe  0.35  MaxDD  -76.7%  vol  56.2%  t=0.77

Calendar-year returns:

| open_time | BTC buy and hold | E1 momentum, long only | E2 momentum + BTC trend filter | E3 momentum, long-short | E4 multi-factor, long-short | E5 daily reversal, long-short |
|---|---|---|---|---|---|---|
| 2021 | -21% | 8% | 57% | -4% | 27% | -53% |
| 2022 | -64% | -83% | -44% | -25% | -14% | -54% |
| 2023 | 156% | 63% | 23% | -17% | -13% | -64% |
| 2024 | 121% | -25% | -47% | -9% | 14% | -61% |
| 2025 | -6% | -38% | -29% | 72% | 62% | -61% |
