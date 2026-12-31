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
