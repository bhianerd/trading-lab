# Strategy sweep

2527 variants tried across 11 families (trend: 1620, xs_momentum: 360, time_of_day: 192, carry: 105, crash_bounce: 96, factor: 60, new_listing: 32, reversal: 24, pairs: 18, vol_regime: 16, ml_ranker: 4).
Ranked on 2022-2024 net of costs; the top 30 checked on 2025, which played no part in the ranking.
Deflated Sharpe = chance the true edge is above zero after allowing for how many variants were tried (treats every variant as independent, which makes it strict).

Share of variants with positive train Sharpe (vs T-bills): 54%. Median train Sharpe: 0.06.

## Best family results (train 2022-24 / validation 2025)

| family | variants | best train Sharpe | its 2025 Sharpe | median train Sharpe |
|---|---|---|---|---|
| carry | 105 | 0.85 | -6.44 | -3.02 |
| crash_bounce | 96 | 0.27 | -0.65 | -0.29 |
| factor | 60 | 0.66 | 0.15 | -0.13 |
| ml_ranker | 4 | 0.03 | -0.77 | -0.24 |
| new_listing | 32 | 0.31 | 0.05 | -0.22 |
| pairs | 18 | -0.46 | -0.41 | -1.12 |
| reversal | 24 | 0.29 | -0.21 | -0.78 |
| time_of_day | 192 | -0.40 | -0.71 | -1.67 |
| trend | 1620 | 1.13 | -0.50 | 0.28 |
| vol_regime | 16 | 0.97 | -0.02 | 0.13 |
| xs_momentum | 360 | 0.96 | 0.17 | -0.18 |

## Top 30 by train Sharpe

| # | family | params | train CAGR | train Sharpe | train worst drop | 2025 CAGR | 2025 Sharpe | deflated Sharpe |
|---|---|---|---|---|---|---|---|---|
| 1 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": null, "long_short": false, "vol_target": 0.6, "leverage": 3}` | 100% | 1.13 | -72% | -62% | -0.50 | 0.00 |
| 2 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": null, "long_short": false, "vol_target": null, "leverage": 3}` | 100% | 1.13 | -74% | -64% | -0.54 | 0.00 |
| 3 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 150, "b": null, "long_short": false, "vol_target": 0.6, "leverage": 3}` | 98% | 1.12 | -69% | -49% | -0.37 | 0.00 |
| 4 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 150, "b": null, "long_short": false, "vol_target": null, "leverage": 3}` | 98% | 1.12 | -71% | -49% | -0.37 | 0.00 |
| 5 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": null, "long_short": false, "vol_target": 0.6, "leverage": 2}` | 79% | 1.11 | -53% | -41% | -0.53 | 0.00 |
| 6 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": null, "long_short": false, "vol_target": null, "leverage": 2}` | 80% | 1.11 | -54% | -43% | -0.56 | 0.00 |
| 7 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 150, "b": null, "long_short": false, "vol_target": 0.6, "leverage": 2}` | 78% | 1.10 | -51% | -30% | -0.40 | 0.00 |
| 8 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 150, "b": null, "long_short": false, "vol_target": null, "leverage": 2}` | 79% | 1.10 | -52% | -30% | -0.40 | 0.00 |
| 9 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 150, "b": null, "long_short": false, "vol_target": 0.3, "leverage": 3}` | 77% | 1.09 | -55% | -41% | -0.41 | 0.00 |
| 10 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": null, "long_short": false, "vol_target": 0.3, "leverage": 3}` | 75% | 1.07 | -53% | -44% | -0.38 | 0.00 |
| 11 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 150, "b": null, "long_short": false, "vol_target": 0.3, "leverage": 2}` | 55% | 1.06 | -39% | -25% | -0.44 | 0.00 |
| 12 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": null, "long_short": false, "vol_target": null, "leverage": 1}` | 43% | 1.04 | -29% | -20% | -0.63 | 0.00 |
| 13 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": null, "long_short": false, "vol_target": 0.6, "leverage": 1}` | 42% | 1.04 | -28% | -19% | -0.59 | 0.00 |
| 14 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": null, "long_short": false, "vol_target": 0.3, "leverage": 2}` | 54% | 1.04 | -37% | -27% | -0.40 | 0.00 |
| 15 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 150, "b": null, "long_short": false, "vol_target": null, "leverage": 1}` | 42% | 1.04 | -27% | -13% | -0.47 | 0.00 |
| 16 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 150, "b": null, "long_short": false, "vol_target": 0.6, "leverage": 1}` | 41% | 1.04 | -27% | -13% | -0.47 | 0.00 |
| 17 | trend | `{"asset": "BTC+ETH", "signal": "sma", "a": 150, "b": null, "long_short": false, "vol_target": 0.3, "leverage": 3}` | 61% | 0.99 | -48% | -21% | -0.11 | 0.00 |
| 18 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": null, "long_short": true, "vol_target": 0.6, "leverage": 3}` | 46% | 0.98 | -89% | -80% | -0.69 | 0.00 |
| 19 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": null, "long_short": true, "vol_target": null, "leverage": 3}` | 35% | 0.97 | -90% | -82% | -0.76 | 0.00 |
| 20 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": null, "long_short": true, "vol_target": 0.6, "leverage": 2}` | 67% | 0.97 | -74% | -59% | -0.71 | 0.00 |
| 21 | vol_regime | `{"asset": "BTCUSDT", "ewma_lambda": 0.97, "vol_quantile": 0.7, "with_trend": true}` | 35% | 0.97 | -30% | 1% | -0.02 | 0.00 |
| 22 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 150, "b": null, "long_short": false, "vol_target": 0.3, "leverage": 1}` | 28% | 0.96 | -21% | -11% | -0.53 | 0.00 |
| 23 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": null, "long_short": true, "vol_target": null, "leverage": 2}` | 65% | 0.96 | -74% | -62% | -0.77 | 0.00 |
| 24 | xs_momentum | `{"lookback": 56, "q": 0.1, "rebalance": "ME", "side": "long_short", "btc_filter": true, "universe": 100}` | 23% | 0.96 | -14% | 5% | 0.17 | 0.00 |
| 25 | trend | `{"asset": "BTC+ETH", "signal": "sma", "a": 150, "b": null, "long_short": false, "vol_target": 0.3, "leverage": 2}` | 44% | 0.96 | -34% | -11% | -0.15 | 0.00 |
| 26 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 150, "b": null, "long_short": true, "vol_target": 0.6, "leverage": 3}` | 40% | 0.96 | -87% | -72% | -0.40 | 0.00 |
| 27 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 150, "b": null, "long_short": true, "vol_target": null, "leverage": 3}` | 30% | 0.95 | -87% | -72% | -0.41 | 0.00 |
| 28 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": null, "long_short": false, "vol_target": 0.3, "leverage": 1}` | 28% | 0.95 | -19% | -11% | -0.49 | 0.00 |
| 29 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 150, "b": null, "long_short": true, "vol_target": 0.6, "leverage": 2}` | 63% | 0.94 | -70% | -48% | -0.42 | 0.00 |
| 30 | trend | `{"asset": "BTCUSDT", "signal": "sma", "a": 150, "b": null, "long_short": true, "vol_target": null, "leverage": 2}` | 61% | 0.94 | -70% | -49% | -0.43 | 0.00 |

Protocol pick (top 30, positive 2025): xs_momentum {"lookback": 56, "q": 0.1, "rebalance": "ME", "side": "long_short", "btc_filter": true, "universe": 100}

## Candidates for the 2026 check (declared before 2026 was loaded)

- **Trend ensemble, 5 coins, 0.15% per trade**: 2022-24 22%/yr (worst drop -19%), 2025 5%
  - **2026 holdout**: -1.2%, worst drop -15%
- **Trend ensemble, 5 coins, 0.70% per trade**: 2022-24 11%/yr (worst drop -30%), 2025 -4%
  - **2026 holdout**: -8.1%, worst drop -16%
- **xs_momentum {"lookback": 56, "q": 0.1, "rebalance": "ME", "side": "long_short", "btc_filter": true, "universe": 100}**: 2022-24 23%/yr (worst drop -14%), 2025 5%
  - **2026 holdout**: 34.1%, worst drop -11%
- **trend {"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": null, "long_short": false, "vol_target": null, "leverage": 1}**: 2022-24 43%/yr (worst drop -29%), 2025 -20%
  - **2026 holdout**: 1.4%, worst drop -18%
- **vol_regime {"asset": "BTCUSDT", "ewma_lambda": 0.97, "vol_quantile": 0.7, "with_trend": true}**: 2022-24 35%/yr (worst drop -30%), 2025 1%
  - **2026 holdout**: -1.2%, worst drop -14%
- **factor {"factors": "low_funding", "q": 0.1, "side": "long_short"}**: 2022-24 19%/yr (worst drop -33%), 2025 -4%
  - **2026 holdout**: -59.2%, worst drop -68%
- BTC buy and hold, 2026: -32.0%, worst drop -40%

## $100 invested Jan 2022, value at the end of each quarter (after costs) — 2026 is the holdout

Columns: BTC = BTC buy and hold; S1 = Trend ensemble, 5 coins, 0.15% per trade; S2 = Trend ensemble, 5 coins, 0.70% per trade; S3 = xs_momentum {"lookback": 56, "q": 0.1, "rebalance": "ME", "side": "long_short", "btc_filter": true, "universe": 100}; S4 = trend {"asset": "BTCUSDT", "signal": "sma", "a": 200, "b": null, "long_short": false, "vol_target": null, "leverage": 1}; S5 = vol_regime {"asset": "BTCUSDT", "ewma_lambda": 0.97, "vol_quantile": 0.7, "with_trend": true}; S6 = factor {"factors": "low_funding", "q": 0.1, "side": "long_short"}
Every month is in results/sweep_100_dollars_monthly.csv.

| month | BTC | S1 | S2 | S3 | S4 | S5 | S6 |
|---|---|---|---|---|---|---|---|
| 2022-03 | $98 | $98 | $97 | $97 | $100 | $107 | $108 |
| 2022-06 | $43 | $91 | $88 | $101 | $100 | $90 | $113 |
| 2022-09 | $42 | $88 | $84 | $97 | $100 | $81 | $101 |
| 2022-12 | $36 | $81 | $76 | $100 | $100 | $79 | $102 |
| 2023-03 | $62 | $91 | $84 | $94 | $140 | $123 | $103 |
| 2023-06 | $66 | $86 | $77 | $111 | $148 | $110 | $100 |
| 2023-09 | $58 | $84 | $72 | $118 | $125 | $95 | $123 |
| 2023-12 | $92 | $114 | $96 | $131 | $181 | $135 | $119 |
| 2024-03 | $154 | $163 | $134 | $146 | $289 | $214 | $127 |
| 2024-06 | $136 | $150 | $120 | $164 | $248 | $203 | $120 |
| 2024-09 | $137 | $143 | $111 | $173 | $214 | $188 | $107 |
| 2024-12 | $202 | $181 | $137 | $186 | $293 | $244 | $170 |
| 2025-03 | $179 | $167 | $124 | $178 | $225 | $235 | $179 |
| 2025-06 | $232 | $169 | $123 | $165 | $256 | $264 | $244 |
| 2025-09 | $247 | $206 | $146 | $169 | $268 | $249 | $172 |
| 2025-12 | $190 | $190 | $132 | $195 | $235 | $246 | $163 |
| 2026-03 | $148 | $184 | $126 | $195 | $235 | $246 | $147 |
| 2026-06 | $127 | $178 | $118 | $223 | $235 | $222 | $109 |
| 2026-09 | $181 | $215 | $140 | $244 | $281 | $269 | $111 |

Best and worst month: BTC: best +44%, worst -37%; S1: best +32%, worst -9%; S2: best +31%, worst -10%; S3: best +19%, worst -16%; S4: best +42%, worst -18%; S5: best +43%, worst -16%; S6: best +36%, worst -40%
