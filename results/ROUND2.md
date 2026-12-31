# Round 2: crypto signals, evolving rules, basis trades

Variants in this round: 1,206. Variants tried in total, round 1 included: 3,733.
Best deflated probability (chance the best result is real after 3,733 tries): 0.13.

## By family

| family | versions | beat_tbills_2022_24 | beat_both | best_yearly_2022_24 | median_2025 |
|---|---|---|---|---|---|
| basis_carry | 16.000 | 0.625 | 0.375 | 0.059 | 0.044 |
| evolved_rule | 679.000 | 0.707 | 0.228 | 0.819 | -0.092 |
| hedge | 12.000 | 0.917 | 0.583 | 0.227 | 0.047 |
| momentum_filter | 120.000 | 0.442 | 0.142 | 0.169 | -0.018 |
| momentum_leader | 1.000 | 1.000 | 1.000 | 0.229 | 0.052 |
| signal_model | 6.000 | 0.500 | 0.000 | 0.148 | -0.032 |
| signal_rule | 360.000 | 0.453 | 0.164 | 0.544 | -0.050 |
| us_momentum | 12.000 | 0.000 | 0.000 | 0.033 | -0.536 |

## Signals

| signal | days_of_data | best_rule_yearly_2022_24 | best_rule_2025 | rules_beating_tbills_both | rules | momentum_filter_gain | model_improvement | in_top_evolved | verdict |
|---|---|---|---|---|---|---|---|---|---|
| fear_greed | 1825 | 0.183 | 0.021 | 2 | 24 | -0.318 | -0.009 | 20 | Mixed |
| dvol | 1744 | 0.485 | -0.096 | 4 | 24 | -0.458 | -0.053 | 20 | Mixed |
| oi_change_7d | 1484 | 0.250 | 0.131 | 9 | 24 | -0.563 | -0.007 | 20 | Mixed |
| top_trader_ls | 1198 | 0.239 | 0.229 | 9 | 24 | -0.184 | -0.145 | 20 | Mixed |
| crowd_ls | 1491 | 0.544 | 0.115 | 10 | 24 | -0.679 | 0.004 | 20 | Adds some value |
| taker_buy_sell | 1392 | 0.312 | -0.371 | 3 | 24 | -0.904 | 0.024 | 20 | Adds some value |
| funding_7d | 1824 | 0.301 | -0.071 | 5 | 24 | -0.623 | -0.012 | 20 | Mixed |
| mvrv | 1825 | 0.348 | -0.041 | 3 | 24 | -0.222 | -0.028 | 20 | Mixed |
| active_addresses_30d | 1825 | 0.158 | -0.095 | 2 | 24 | -0.657 | -0.009 | 20 | Mixed |
| stablecoin_supply_30d | 1825 | 0.331 | 0.022 | 3 | 24 | -0.373 | 0.005 | 19 | Adds some value |
| spx_trend | 1825 | 0.290 | 0.040 | 5 | 24 | -0.207 | -0.081 | 20 | Mixed |
| vix | 1825 | 0.151 | 0.022 | 1 | 24 | -0.341 | -0.042 | 20 | Mixed |
| dollar_30d | 1825 | 0.244 | -0.088 | 1 | 24 | -0.070 | -0.064 | 20 | Mixed |
| yield10_30d | 1825 | 0.266 | -0.140 | 0 | 24 | -0.297 | 0.003 | 20 | Mixed |
| btc_vol_30d | 1806 | 0.250 | 0.031 | 2 | 24 | -0.363 | -0.067 | 20 | Mixed |

## Evolving search

| generation | best_fitness | evaluated |
|---|---|---|
| 1 | 0.421 | 59 |
| 2 | 0.635 | 102 |
| 3 | 1.054 | 142 |
| 4 | 1.054 | 187 |
| 5 | 1.054 | 229 |
| 6 | 1.227 | 264 |
| 7 | 1.227 | 306 |
| 8 | 1.237 | 344 |
| 9 | 1.466 | 378 |
| 10 | 1.466 | 414 |
| 11 | 1.466 | 450 |
| 12 | 1.466 | 483 |
| 13 | 1.466 | 515 |
| 14 | 1.466 | 544 |
| 15 | 1.549 | 571 |
| 16 | 1.549 | 596 |
| 17 | 1.549 | 625 |
| 18 | 1.549 | 655 |

## Yield baselines

| baseline | yearly_2022_24 | return_2025 |
|---|---|---|
| T-bills (3-month) | 0.042 | 0.042 |
| USDC lending on Aave | 0.036 | 0.042 |

## Candidates for the one-time 2026 check (rule fixed before 2026 was loaded)

- evolved_rule {"asset": "ETHUSDT", "conds": [{"op": "<", "signal": "taker_buy_sell", "thr": 1.0, "z": 90}, {"op": "<", "signal": "oi_change_7d", "thr": 0.0, "z": 365}, {"op": "<", "signal": "crowd_ls", "thr": 0.0, "z": 365}]}: 2022-24 60.1%/yr (worst drop -11%), 2025 +7.8%
- evolved_rule {"asset": "ETHUSDT", "conds": [{"op": "<", "signal": "oi_change_7d", "thr": 0.0, "z": 365}, {"op": "<", "signal": "taker_buy_sell", "thr": 1.0, "z": 90}, {"op": "<", "signal": "crowd_ls", "thr": 0.0, "z": 365}]}: 2022-24 60.1%/yr (worst drop -11%), 2025 +7.8%
- evolved_rule {"asset": "ETHUSDT", "conds": [{"op": ">", "signal": "active_addresses_30d", "thr": -1.5, "z": 90}, {"op": "<", "signal": "crowd_ls", "thr": 0.0, "z": 365}, {"op": "<", "signal": "taker_buy_sell", "thr": 1.0, "z": 90}]}: 2022-24 81.9%/yr (worst drop -19%), 2025 +14.6%

## 2026 holdout (run once)

| family | params | return_2026 | worst_drop_2026 | days_in_market_2026 | return_2026_us_spot_0.60pct | us_spot_2022_24 | us_spot_2025 |
|---|---|---|---|---|---|---|---|
| evolved_rule | {"asset": "ETHUSDT", "conds": [{"op": "<", "signal": "taker_buy_sell", "thr": 1.0, "z": 90}, {"op": "<", "signal": "oi_change_7d", "thr": 0.0, "z": 365}, {"op": "<", "signal": "crowd_ls", "thr": 0.0, "z": 365}]} | -0.021 | -0.103 | 67.000 | -0.210 | 0.217 | -0.153 |
| evolved_rule | {"asset": "ETHUSDT", "conds": [{"op": ">", "signal": "active_addresses_30d", "thr": -1.5, "z": 90}, {"op": "<", "signal": "crowd_ls", "thr": 0.0, "z": 365}, {"op": "<", "signal": "taker_buy_sell", "thr": 1.0, "z": 90}]} | -0.173 | -0.220 | 150.000 | -0.371 | 0.497 | -0.090 |
| evolved_rule | {"asset": "ETHUSDT", "conds": [{"op": "<", "signal": "crowd_ls", "thr": 0.0, "z": 365}, {"op": "<", "signal": "taker_buy_sell", "thr": 1.0, "z": 90}, {"op": "<", "signal": "active_addresses_30d", "thr": 1.0, "z": 90}]} | -0.103 | -0.192 | 142.000 | -0.303 | 0.337 | -0.084 |
| benchmark | ETH buy and hold | -0.440 | nan | nan | nan | nan | nan |
| benchmark | BTC buy and hold | -0.320 | nan | nan | nan | nan | nan |
