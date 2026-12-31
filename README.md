# trading-lab

An honest test of whether a simple, retail-sized trading strategy in crypto or
prediction markets makes money after fees. Research, backtests and paper
trading only: nothing here places orders, signs in anywhere, or touches money.

Run the whole study with one command:

```
./run_all.sh            # full run, writes results/REPORT.md
./run_all.sh --quick    # fewer Kalshi events
```

## Data (all free, public, read-only, no API keys)

| Source | Host | Used for |
|---|---|---|
| Binance bulk archive | `data.binance.vision` | daily and hourly spot and perpetual prices, funding rates (2020 onward) |
| Kalshi public market data | `api.elections.kalshi.com` | settled markets, results, hourly best bid/ask |

## What the research says (2023 to 2026)

- **Kalshi prices are biased, but mostly against cheap contracts.** Burgi, Deng and Whelan
  (2025, [UCD WP2025_19](https://www.ucd.ie/economics/t4media/WP2025_19.pdf)) find contracts
  under 10c lose over 60% on average, while contracts above ~70c earn small positive returns.
  Makers buying at 50c+ earned about +1.9% after fees; takers lost about 31% on average.
  Kalshi's fee is `ceil(0.07 x contracts x P x (1-P))`, which hurts most near 50c.
- **Polymarket shows the same pattern but the favorite edge is tiny**: about +0.3% to +0.8% per
  bet before fees for contracts at 90c+ (Cardozo & Rivero-Wildemauwe, [arXiv 2609.12878](https://arxiv.org/pdf/2609.12878)).
- **Arbitrage inside Polymarket existed** (~$40M extracted Apr 2024 to Apr 2025,
  [arXiv 2508.03474](https://arxiv.org/abs/2508.03474)), but it is a speed game won by bots.
- **Prediction-market BTC contracts vs options**: Polymarket "BTC above X" traded ~5 to 6 points
  above option-implied odds in 2023, but the tradable profit after costs was not statistically
  solid in a 16-trade sample ([arXiv 2606.19517](https://arxiv.org/html/2606.19517)).
- **Crypto carry (futures/perp premium) averaged >10%/yr** but swings wildly and predicts crashes
  ([BIS WP 1087](https://www.bis.org/publ/work1087.pdf)). Perp-spot deviations shrink about 11% a
  year as arbitrage capital grows ([He, Manela et al.](https://arxiv.org/abs/2212.06888)).
- **Crypto trend/momentum** looks great in-sample but a 2026 replication finds the full-universe
  trend factor has a *negative* return after realistic costs ([arXiv 2611.01951](https://arxiv.org/pdf/2611.01951)).

## The four strategies tested

| | Strategy | Why it might work | Main risk |
|---|---|---|---|
| A | Trend following on BTC, ETH, SOL, BNB, XRP: long when above a moving average, flat otherwise, vol-targeted | Crypto trends; avoids the worst crashes | Whipsaw; edge may be gone |
| B | Funding carry: long spot + short perp when funding is high | Leveraged longs pay shorts | Exchange or stablecoin failure; margin calls |
| C | Kalshi favorites: buy the side priced 70 to 98c two hours before close | Longshot bias | One upset wipes out many small wins |
| D | Kalshi daily BTC contracts vs a spot + volatility model | Combines Kalshi with the spot market | Model risk; thin books |

## How the tests stay honest

- **No lookahead**: every decision uses only data available at that moment (tested in `tests/`).
- **Costs**: exchange fees, slippage, Kalshi's taker fee, buying at the ask.
- **Out-of-sample**: parameters are picked on past data only (yearly walk-forward for A and B,
  first half / second half split for C and D). Only the out-of-sample numbers count.
- **Benchmarks**: buy-and-hold for A, a 4.5% T-bill rate for everything.
- **Clustering**: Kalshi contracts in the same event are averaged into one bet, so t-stats are not inflated.

## Holdout and experiment log

All 2026 data is a holdout. Development runs (`./run_all.sh`) stop at Dec 2025, and every
design choice is made on that data. `./run_all.sh --final` adds 2026 and is run once at the end.
Every variant tried is listed here, so the final result can be judged against how many ideas were tested.

| # | Date | Variant | Development result |
|---|---|---|---|
| 1 | Dec 30 2026 | A trend, walk-forward SMA lookback | 23.2%/yr 2022-25, worst drop -23% (BTC/ETH/SOL/BNB/XRP buy and hold: 16.6%, -72%) |
| 2 | Dec 30 2026 | B funding carry, walk-forward entry threshold | 2.0%/yr 2022-25, below T-bills |
| 3 | Dec 30 2026 | A2 trend ensemble, nothing tuned | 17.4%/yr 2022-25, worst drop -19% |
| 4-5 | Dec 30 2026 | C Kalshi favorites, D Kalshi BTC model | first runs had no data (rate limits, wrong windows); fixed |
| 6-10 | Dec 31 2026 | E1-E5 multi-coin strategies (top 150 perps) | pending |
| 11-12 | Dec 31 2026 | E6-E7 gradient-boosted tree ranker, retrained monthly on past weeks only | pending |
| 13-2539 | Dec 31 2026 | Sweep of 2,527 variants in 11 families (`python -m tradelab.sweep`) | best 2022-24 results were leveraged BTC trend (up to 100%/yr) but all lost money in 2025; deflated Sharpe 0.00 for every top-30 variant. See results/SWEEP.md |

**2026 holdout (Jan-Nov 2026):** monthly long-short momentum with a BTC filter +34% (worst drop -11%); 5-coin trend ensemble -1%;
BTC 200-day trend +1%; BTC volatility regime -1%; low-funding factor -59%; BTC buy and hold -32%.

Every result is also in `results/trading-lab-results.xlsx` (rebuilt by `python -m tradelab.workbook`).

Candidates for the one-time 2026 check were fixed in `FINAL_CANDIDATES` in `tradelab/sweep.py` before 2026 data was loaded.

## The sweep

`tradelab/sweep.py` tests 2,527 variants: trend (4 signal types, long-flat or long-short, vol targets,
1x-3x leverage), cross-sectional momentum, reversal, factor combinations, the ML ranker, funding carry,
time-of-day and weekend windows, buying after crashes, new listings, pairs trading, and volatility regimes.
Every variant is ranked on 2022-2024, the top 30 are checked on 2025, and the best score is deflated for the
number of variants tried. The 2026 holdout is used once, for the final three picks (`.github/run-sweep` = `final`).
