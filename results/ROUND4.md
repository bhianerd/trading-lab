# Round 4: US-tradable search

Variants this round: 8,502; all variants since round 1: 12,270. Best deflated probability 1.00.

| family | variants | beat_tbills_both | best_train_cagr | median_train_cagr | median_val_cagr | best_deflated |
|---|---|---|---|---|---|---|
| etf_options | 28 | 9 | 0.336 | 0.142 | 0.072 | 0.000 |
| evolve | 4527 | 384 | 2.517 | 0.255 | -0.143 | 0.000 |
| evolve_4fold | 3502 | 636 | 1.040 | 0.101 | 0.007 | 0.006 |
| novel | 48 | 0 | -0.489 | -0.529 | -0.660 | 0.000 |
| wide | 384 | 17 | 0.160 | -0.126 | -0.214 | 0.000 |
| yield | 13 | 8 | 0.091 | 0.067 | 0.048 | 1.000 |

## Best 20 by fitness on 2022-24

| family | params | train_cagr | train_maxdd | val_cagr | val_maxdd | fitness3 |
|---|---|---|---|---|---|---|
| evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 0.5, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.6, "universe": 20, "weight": "volume"} | 1.131 | -0.193 | -0.013 | -0.061 | 1.935 |
| evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 1.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": null, "universe": 20, "weight": "volume"} | 0.874 | -0.240 | -0.009 | -0.084 | 1.924 |
| evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 1.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.6, "universe": 20, "weight": "volume"} | 0.865 | -0.231 | -0.009 | -0.084 | 1.914 |
| evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": -0.5, "z": 365}], "exposure": "binary", "hedge": 0.5, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.6, "universe": 20, "weight": "volume"} | 1.053 | -0.193 | -0.013 | -0.061 | 1.893 |
| evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 0.5, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": null, "universe": 20, "weight": "signal"} | 1.028 | -0.218 | 0.033 | -0.072 | 1.890 |
| evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 0.5, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.6, "universe": 20, "weight": "signal"} | 1.030 | -0.185 | 0.033 | -0.072 | 1.888 |
| evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": -0.5, "z": 365}], "exposure": "binary", "hedge": 1.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.6, "universe": 20, "weight": "volume"} | 0.786 | -0.231 | -0.009 | -0.084 | 1.858 |
| evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": -0.5, "z": 365}], "exposure": "binary", "hedge": 0.5, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.6, "universe": 20, "weight": "signal"} | 0.943 | -0.185 | 0.033 | -0.072 | 1.851 |
| evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": null, "universe": 20, "weight": "volume"} | 1.552 | -0.301 | -0.018 | -0.124 | 1.846 |
| evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.6, "universe": 20, "weight": "volume"} | 1.477 | -0.215 | -0.018 | -0.124 | 1.843 |
| evolve | {"buffer": false, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.6, "universe": 10, "weight": "equal"} | 1.508 | -0.239 | -0.039 | -0.142 | 1.832 |
| evolve | {"buffer": false, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.6, "universe": 10, "weight": "invvol"} | 1.508 | -0.239 | -0.039 | -0.142 | 1.832 |
| evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.6, "universe": 10, "weight": "equal"} | 1.508 | -0.239 | -0.039 | -0.142 | 1.832 |
| evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.6, "universe": 10, "weight": "volume"} | 1.508 | -0.239 | -0.039 | -0.142 | 1.832 |
| evolve | {"buffer": false, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.6, "universe": 10, "weight": "signal"} | 1.508 | -0.239 | -0.039 | -0.142 | 1.832 |
| evolve | {"buffer": false, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.6, "universe": 10, "weight": "volume"} | 1.508 | -0.239 | -0.039 | -0.142 | 1.832 |
| evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.6, "universe": 10, "weight": "invvol"} | 1.508 | -0.239 | -0.039 | -0.142 | 1.832 |
| evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.6, "universe": 10, "weight": "signal"} | 1.508 | -0.239 | -0.039 | -0.142 | 1.832 |
| evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 1.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.6, "universe": 20, "weight": "invvol"} | 0.839 | -0.208 | -0.002 | -0.083 | 1.829 |
| evolve | {"buffer": false, "conds": [{"op": ">", "signal": "dvol", "thr": 0.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.4, "universe": 10, "weight": "equal"} | 1.535 | -0.213 | -0.524 | -0.546 | 1.825 |

## Candidates for the one-time 2026 check (rule fixed before 2026 was loaded)

- [A] evolve {"buffer": true, "conds": [{"op": "<", "signal": "taker_buy_sell", "thr": 1.0, "z": 365}, {"op": ">", "signal": "dvol", "thr": -0.5, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.4, "universe": 10, "weight": "signal"}
- [A] evolve {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": -0.5, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.2, "tvol": 0.4, "universe": 20, "weight": "equal"}
- [A] evolve {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "top_trader_ls", "thr": 0.0, "z": 90}], "exposure": "binary", "hedge": 0.0, "rebalance": "W", "signal": "lowvol_90", "top": 0.2, "tvol": 0.4, "universe": 100, "weight": "equal"}
- [B] evolve_4fold {"buffer": false, "conds": [{"op": "<", "signal": "btc_trend", "thr": 0.2, "z": "raw"}, {"op": "<", "signal": "crowd_ls", "thr": 2.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "resid_56", "top": 0.5, "tvol": null, "universe": 5, "weight": "volume"}
- [B] evolve_4fold {"buffer": true, "conds": [{"op": "<", "signal": "btc_trend", "thr": 0.2, "z": "raw"}, {"op": "<", "signal": "crowd_ls", "thr": 2.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.5, "tvol": null, "universe": 5, "weight": "volume"}

## 2026 holdout (run once)

| stream | family | params | return_2026 | worst_drop_2026 | return_2022_25 | return_2022 | return_2023 | return_2024 | return_2025 | share_of_rebalances_invested | coins_held_most |
|---|---|---|---|---|---|---|---|---|---|---|---|
| A | evolve | {"buffer": true, "conds": [{"op": "<", "signal": "taker_buy_sell", "thr": 1.0, "z": 365}, {"op": ">", "signal": "dvol", "thr": -0.5, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.4, "universe": 10, "weight": "signal"} | -0.219 | -0.496 | 17.550 | 0.633 | 1.322 | 2.354 | 0.458 | 0.312 | XRP 9, BTC 6, AVAX 4, MATIC 3, LINK 3, ZEC 3, ADA 2, ATOM 2 |
| A | evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": -0.5, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.2, "tvol": 0.4, "universe": 20, "weight": "equal"} | -0.031 | -0.341 | 6.697 | 0.352 | 0.953 | 1.790 | 0.046 | 0.127 | BTC 7, SOL 6, XRP 6, RNDR 5, DOGE 4, ADA 3, LTC 3, ETH 3 |
| A | evolve | {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "top_trader_ls", "thr": 0.0, "z": 90}], "exposure": "binary", "hedge": 0.0, "rebalance": "W", "signal": "lowvol_90", "top": 0.2, "tvol": 0.4, "universe": 100, "weight": "equal"} | -0.068 | -0.202 | 3.666 | 0.449 | 0.530 | 0.992 | 0.057 | 0.141 | ETH 44, BTC 44, LTC 38, XRP 31, LINK 30, DOT 29, ETC 28, QNT 28 |
| B | evolve_4fold | {"buffer": false, "conds": [{"op": "<", "signal": "btc_trend", "thr": 0.2, "z": "raw"}, {"op": "<", "signal": "crowd_ls", "thr": 2.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "resid_56", "top": 0.5, "tvol": null, "universe": 5, "weight": "volume"} | -0.426 | -0.479 | 1.864 | 0.401 | 0.320 | 0.196 | 0.295 | 0.153 | BTC 15, XRP 8, ZEC 5, ETH 4, DOGE 4, ADA 3, MATIC 3, SOL 3 |
| B | evolve_4fold | {"buffer": true, "conds": [{"op": "<", "signal": "btc_trend", "thr": 0.2, "z": "raw"}, {"op": "<", "signal": "crowd_ls", "thr": 2.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.5, "tvol": null, "universe": 5, "weight": "volume"} | -0.353 | -0.441 | 1.995 | 0.503 | 0.378 | 0.206 | 0.199 | 0.153 | BTC 20, ETH 13, XRP 8, SOL 3, ADA 1, MATIC 1, SUI 1, ZEC 1 |

## Luck checks

| candidate | check | return_2022_25 | return_2026 |
|---|---|---|---|
| evolve {"buffer": true, "conds": [{"op": "<", "signal": "taker_buy_sell", "thr": 1.0, "z": 365}, {"op": ">", "signal": "dvol", "thr": -0.5, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.1, "tvol": 0.4, "universe": 10, "weight": "signal"} | share of 200 random picks that beat it | 0.000 | 0.705 |
| evolve {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "dvol", "thr": -0.5, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.2, "tvol": 0.4, "universe": 20, "weight": "equal"} | share of 200 random picks that beat it | 0.005 | 0.230 |
| evolve {"buffer": true, "conds": [{"op": ">", "signal": "chop", "thr": 0.3, "z": "raw"}, {"op": ">", "signal": "top_trader_ls", "thr": 0.0, "z": 90}], "exposure": "binary", "hedge": 0.0, "rebalance": "W", "signal": "lowvol_90", "top": 0.2, "tvol": 0.4, "universe": 100, "weight": "equal"} | share of 200 random picks that beat it | 0.150 | 0.495 |
| evolve_4fold {"buffer": false, "conds": [{"op": "<", "signal": "btc_trend", "thr": 0.2, "z": "raw"}, {"op": "<", "signal": "crowd_ls", "thr": 2.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "resid_56", "top": 0.5, "tvol": null, "universe": 5, "weight": "volume"} | share of 200 random picks that beat it | 0.390 | 0.570 |
| evolve_4fold {"buffer": true, "conds": [{"op": "<", "signal": "btc_trend", "thr": 0.2, "z": "raw"}, {"op": "<", "signal": "crowd_ls", "thr": 2.0, "z": 365}], "exposure": "binary", "hedge": 0.0, "rebalance": "2W", "signal": "vtrend_60", "top": 0.5, "tvol": null, "universe": 5, "weight": "volume"} | share of 200 random picks that beat it | 0.290 | 0.250 |

## Hedged trades: one-time 2026 test (declared 2026-12-31)

| trade | kind | funding_source | return_2022_24 | return_2025 | return_2026 | worst_drop_2026 |
|---|---|---|---|---|---|---|
| T-bills | baseline | - | 0.042 | 0.042 | 0.039 | 0.000 |
| BTC held, same amount shorted on a US future | us_carry | binance | 0.073 | 0.050 | 0.033 | -0.001 |
| BTC held, same amount shorted on a US future | us_carry | coinbase_international | 0.073 | 0.050 | 0.033 | -0.001 |
| BTC held, same amount shorted on a US future | us_carry | coinbase_us | 0.073 | 0.050 | 0.033 | -0.001 |
| BTC held, same amount shorted on a US future, paused when funding turns negative | us_carry | binance | 0.068 | 0.050 | 0.029 | -0.006 |
| BTC held, same amount shorted on a US future, paused when funding turns negative | us_carry | coinbase_international | 0.068 | 0.050 | 0.029 | -0.006 |
| BTC held, same amount shorted on a US future, paused when funding turns negative | us_carry | coinbase_us | 0.068 | 0.050 | 0.029 | -0.006 |
| ETH held, same amount shorted on a US future | us_carry | binance | 0.067 | 0.048 | 0.025 | -0.002 |
| ETH held, same amount shorted on a US future | us_carry | coinbase_international | 0.067 | 0.048 | 0.025 | -0.002 |
| ETH held, same amount shorted on a US future | us_carry | coinbase_us | 0.067 | 0.048 | 0.025 | -0.002 |
| ETH held, same amount shorted on a US future, paused when funding turns negative | us_carry | binance | 0.059 | 0.048 | 0.020 | -0.008 |
| ETH held, same amount shorted on a US future, paused when funding turns negative | us_carry | coinbase_international | 0.059 | 0.048 | 0.020 | -0.008 |
| ETH held, same amount shorted on a US future, paused when funding turns negative | us_carry | coinbase_us | 0.059 | 0.048 | 0.020 | -0.008 |
| Staked ETH held, same amount shorted on a US future, 25% staking commission | us_carry | binance | 0.091 | 0.065 | 0.039 | -0.001 |
| Staked ETH held, same amount shorted on a US future, 25% staking commission | us_carry | coinbase_international | 0.091 | 0.065 | 0.039 | -0.001 |
| Staked ETH held, same amount shorted on a US future, 25% staking commission | us_carry | coinbase_us | 0.091 | 0.065 | 0.039 | -0.001 |
| Staked ETH held, same amount shorted on a US future, 25% staking commission, paused when funding turns negative | us_carry | binance | 0.080 | 0.065 | 0.030 | -0.006 |
| Staked ETH held, same amount shorted on a US future, 25% staking commission, paused when funding turns negative | us_carry | coinbase_international | 0.080 | 0.065 | 0.030 | -0.006 |
| Staked ETH held, same amount shorted on a US future, 25% staking commission, paused when funding turns negative | us_carry | coinbase_us | 0.080 | 0.065 | 0.030 | -0.006 |
| Staked ETH held, same amount shorted on a US future, 35% staking commission | us_carry | binance | 0.088 | 0.063 | 0.037 | -0.001 |
| Staked ETH held, same amount shorted on a US future, 35% staking commission | us_carry | coinbase_international | 0.088 | 0.063 | 0.037 | -0.001 |
| Staked ETH held, same amount shorted on a US future, 35% staking commission | us_carry | coinbase_us | 0.088 | 0.063 | 0.037 | -0.001 |
| Staked ETH held, same amount shorted on a US future, 35% staking commission, paused when funding turns negative | us_carry | binance | 0.077 | 0.063 | 0.029 | -0.007 |
| Staked ETH held, same amount shorted on a US future, 35% staking commission, paused when funding turns negative | us_carry | coinbase_international | 0.077 | 0.063 | 0.029 | -0.007 |
| Staked ETH held, same amount shorted on a US future, 35% staking commission, paused when funding turns negative | us_carry | coinbase_us | 0.077 | 0.063 | 0.029 | -0.007 |
| Bitcoin ETF held, CME futures shorted, 30% cash buffer | cme_basis | CME prices | -0.000 | -0.006 | -0.010 | -0.010 |
| Bitcoin ETF held, CME futures shorted, 50% cash buffer | cme_basis | CME prices | 0.005 | 0.000 | -0.003 | -0.005 |
| Bitcoin ETF held, CME futures shorted, 30% cash buffer, only when the premium beats T-bills by 1%+ | cme_basis | CME prices | 0.045 | 0.046 | 0.040 | -0.001 |
| Bitcoin ETF held, CME futures shorted, 50% cash buffer, only when the premium beats T-bills by 1%+ | cme_basis | CME prices | 0.044 | 0.046 | 0.039 | -0.001 |

Funding data coverage: {"BTC": {"coinbase_international_from": null, "coinbase_us_perp": null, "coinbase_us_from": null}, "ETH": {"coinbase_international_from": null, "coinbase_us_perp": null, "coinbase_us_from": null}}

## Hedged trades with Coinbase US futures data

| trade | kind | funding_source | return_2022_24 | return_2025 | return_2026 | worst_drop_2026 |
|---|---|---|---|---|---|---|
| T-bills | baseline | - | 0.042 | 0.042 | 0.039 | 0.000 |
| BTC held, same amount shorted on a US future | us_carry | binance | 0.073 | 0.050 | 0.033 | -0.001 |
| BTC held, same amount shorted on a US future | us_carry | coinbase_us | 0.073 | 0.063 | 0.051 | -0.000 |
| BTC held, same amount shorted on a US future, paused when funding turns negative | us_carry | binance | 0.068 | 0.050 | 0.029 | -0.006 |
| BTC held, same amount shorted on a US future, paused when funding turns negative | us_carry | coinbase_us | 0.068 | 0.063 | 0.039 | -0.009 |
| ETH held, same amount shorted on a US future | us_carry | binance | 0.067 | 0.048 | 0.025 | -0.002 |
| ETH held, same amount shorted on a US future | us_carry | coinbase_us | 0.067 | 0.095 | 0.068 | -0.000 |
| ETH held, same amount shorted on a US future, paused when funding turns negative | us_carry | binance | 0.059 | 0.048 | 0.020 | -0.008 |
| ETH held, same amount shorted on a US future, paused when funding turns negative | us_carry | coinbase_us | 0.059 | 0.095 | 0.068 | -0.000 |
| Staked ETH held, same amount shorted on a US future, 25% staking commission | us_carry | binance | 0.091 | 0.065 | 0.039 | -0.001 |
| Staked ETH held, same amount shorted on a US future, 25% staking commission | us_carry | coinbase_us | 0.091 | 0.112 | 0.083 | -0.000 |
| Staked ETH held, same amount shorted on a US future, 25% staking commission, paused when funding turns negative | us_carry | binance | 0.080 | 0.065 | 0.030 | -0.006 |
| Staked ETH held, same amount shorted on a US future, 25% staking commission, paused when funding turns negative | us_carry | coinbase_us | 0.080 | 0.112 | 0.083 | -0.000 |
| Staked ETH held, same amount shorted on a US future, 35% staking commission | us_carry | binance | 0.088 | 0.063 | 0.037 | -0.001 |
| Staked ETH held, same amount shorted on a US future, 35% staking commission | us_carry | coinbase_us | 0.088 | 0.110 | 0.081 | -0.000 |
| Staked ETH held, same amount shorted on a US future, 35% staking commission, paused when funding turns negative | us_carry | binance | 0.077 | 0.063 | 0.029 | -0.007 |
| Staked ETH held, same amount shorted on a US future, 35% staking commission, paused when funding turns negative | us_carry | coinbase_us | 0.077 | 0.110 | 0.081 | -0.000 |
| Bitcoin ETF held, CME futures shorted, 30% cash buffer | cme_basis | CME prices | -0.000 | -0.006 | -0.010 | -0.010 |
| Bitcoin ETF held, CME futures shorted, 50% cash buffer | cme_basis | CME prices | 0.005 | 0.000 | -0.003 | -0.005 |
| Bitcoin ETF held, CME futures shorted, 30% cash buffer, only when the premium beats T-bills by 1%+ | cme_basis | CME prices | 0.045 | 0.046 | 0.040 | -0.001 |
| Bitcoin ETF held, CME futures shorted, 50% cash buffer, only when the premium beats T-bills by 1%+ | cme_basis | CME prices | 0.044 | 0.046 | 0.039 | -0.001 |

{"BTC": {"coinbase_us_perp": "BIP-20DEC30-CDE", "coinbase_us_from": "2025-07-20", "coinbase_us_yearly_rate_2026": 0.05329722638236924, "binance_yearly_rate_2026": 0.03106899052197802, "daily_correlation_when_both": 0.07854480149570876}, "ETH": {"coinbase_us_perp": "ETP-20DEC30-CDE", "coinbase_us_from": "2025-07-20", "coinbase_us_yearly_rate_2026": 0.07491052882250336, "binance_yearly_rate_2026": 0.020073255219780223, "daily_correlation_when_both": 0.2261157163556319}}
