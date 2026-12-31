# Round 5: aiming for ~20% a year, US-tradable

Variants: 142; all variants since round 1: 12,441. Best deflated probability 0.48.

| family | variants | best_train_cagr | best_val_cagr | best_deflated | beat_tbills_both | hit_20pct_both |
|---|---|---|---|---|---|---|
| blend | 5 | 0.347 | 0.279 | 0.320 | 5 | 0 |
| btc_lev_trend | 9 | 0.412 | -0.048 | 0.240 | 0 | 0 |
| dual_momentum | 24 | 0.395 | 0.636 | 0.481 | 18 | 7 |
| hfea | 2 | -0.021 | 0.199 | 0.012 | 0 | 0 |
| stock_trend | 102 | 0.194 | 0.632 | 0.126 | 58 | 0 |

## Best 20 by fitness on 2022-24

| family | params | train_cagr | train_maxdd | val_cagr | val_maxdd | fitness3 |
|---|---|---|---|---|---|---|
| dual_momentum | {"lookback": 126, "menu": "btc_qqq_gld", "top": 2} | 0.291 | -0.133 | 0.237 | -0.145 | 0.283 |
| dual_momentum | {"lookback": 126, "menu": "btc_qqq_gld", "top": 1} | 0.274 | -0.236 | 0.182 | -0.260 | 0.234 |
| dual_momentum | {"lookback": 126, "menu": "btc_qqq_spy_gld_tlt", "top": 1} | 0.273 | -0.236 | 0.182 | -0.260 | 0.234 |
| stock_trend | {"L": 3, "band": 0.0, "check": "W", "index": "sp500", "n": 50} | 0.114 | -0.376 | 0.458 | -0.179 | 0.169 |
| stock_trend | {"L": 2, "band": 0.0, "check": "W", "index": "sp500", "n": 50} | 0.100 | -0.254 | 0.315 | -0.120 | 0.149 |
| blend | {"legs": {"hedged_eth": "hedged_eth", "stock_trend": "{\"L\": 3, \"band\": 0.0, \"check\": \"W\", \"index\": \"sp500\", \"n\": 50}"}, "mix": "stock60_eth40"} | 0.091 | -0.231 | 0.279 | -0.108 | 0.121 |
| stock_trend | {"L": 3, "band": 0.0, "check": "buy_and_hold", "index": "sp500", "n": 0} | 0.051 | -0.640 | 0.306 | -0.490 | 0.099 |
| stock_trend | {"L": 2, "band": 0.0, "check": "buy_and_hold", "index": "sp500", "n": 0} | 0.081 | -0.468 | 0.252 | -0.353 | 0.096 |
| blend | {"legs": {"btc_lev_trend": "{\"L\": 2.0, \"rule\": \"scaled\"}", "stock_trend": "{\"L\": 3, \"band\": 0.0, \"check\": \"W\", \"index\": \"sp500\", \"n\": 50}"}, "mix": "btc50_stock50"} | 0.347 | -0.366 | 0.112 | -0.231 | 0.073 |
| stock_trend | {"L": 1, "band": 0.0, "check": "W", "index": "sp500", "n": 50} | 0.072 | -0.121 | 0.175 | -0.058 | 0.067 |
| stock_trend | {"L": 1, "band": 0.0, "check": "buy_and_hold", "index": "sp500", "n": 0} | 0.073 | -0.254 | 0.164 | -0.190 | 0.051 |
| blend | {"legs": {"btc_lev_trend": "{\"L\": 2.0, \"rule\": \"scaled\"}", "hedged_eth": "hedged_eth", "stock_trend": "{\"L\": 3, \"band\": 0.0, \"check\": \"W\", \"index\": \"sp500\", \"n\": 50}"}, "mix": "btc40_stock40_eth20"} | 0.299 | -0.299 | 0.101 | -0.188 | 0.048 |
| blend | {"legs": {"btc_lev_trend": "{\"L\": 2.0, \"rule\": \"scaled\"}", "hedged_eth": "hedged_eth", "stock_trend": "{\"L\": 3, \"band\": 0.0, \"check\": \"W\", \"index\": \"sp500\", \"n\": 50}"}, "mix": "btc33_stock33_eth33"} | 0.262 | -0.252 | 0.092 | -0.158 | 0.028 |
| blend | {"legs": {"btc_lev_trend": "{\"L\": 2.0, \"rule\": \"scaled\"}", "dual_momentum": "{\"lookback\": 126, \"menu\": \"btc_qqq_gld\", \"top\": 2}", "hedged_eth": "hedged_eth", "stock_trend": "{\"L\": 3, \"band\": 0.0, \"check\": \"W\", \"index\": \"sp500\", \"n\": 50}"}, "mix": "btc25_stock25_dual25_eth25"} | 0.275 | -0.192 | 0.131 | -0.140 | 0.010 |
| stock_trend | {"L": 3, "band": 0.02, "check": "D", "index": "sp500", "n": 50} | 0.096 | -0.353 | 0.297 | -0.154 | 0.005 |
| dual_momentum | {"lookback": 126, "menu": "qqq_spy_gld_tlt", "top": 1} | 0.102 | -0.151 | 0.409 | -0.101 | 0.004 |
| dual_momentum | {"lookback": 126, "menu": "btc_qqq", "top": 1} | 0.395 | -0.236 | 0.024 | -0.260 | -0.003 |
| stock_trend | {"L": 2, "band": 0.02, "check": "D", "index": "sp500", "n": 50} | 0.090 | -0.235 | 0.215 | -0.104 | -0.015 |
| stock_trend | {"L": 2, "band": 0.0, "check": "buy_and_hold", "index": "nasdaq", "n": 0} | 0.067 | -0.632 | 0.301 | -0.418 | -0.019 |
| stock_trend | {"L": 3, "band": 0.02, "check": "D", "index": "nasdaq", "n": 50} | 0.194 | -0.395 | 0.461 | -0.264 | -0.021 |

## Candidates for the one-time 2026 check (fixed before 2026 was loaded)

- [A] dual_momentum {"lookback": 126, "menu": "btc_qqq_gld", "top": 2}
- [A] stock_trend {"L": 3, "band": 0.0, "check": "W", "index": "sp500", "n": 50}
- [A] stock_trend {"L": 3, "band": 0.0, "check": "buy_and_hold", "index": "sp500", "n": 0}
- [B] dual_momentum {"lookback": 126, "menu": "qqq_spy_gld_tlt", "top": 1}
- [B] dual_momentum {"lookback": 252, "menu": "btc_qqq_gld", "top": 2}

## 2026 holdout (run once)

| stream | family | params | return_2026 | worst_drop_2026 | return_2022 | return_2023 | return_2024 | return_2025 |
|---|---|---|---|---|---|---|---|---|
| A | dual_momentum | {"lookback": 126, "menu": "btc_qqq_gld", "top": 2} | -0.079 | -0.207 | -0.000 | 0.306 | 0.648 | 0.237 |
| A | stock_trend | {"L": 3, "band": 0.0, "check": "W", "index": "sp500", "n": 50} | 0.072 | -0.192 | -0.108 | 0.284 | 0.207 | 0.458 |
| A | stock_trend | {"L": 3, "band": 0.0, "check": "buy_and_hold", "index": "sp500", "n": 0} | 0.007 | -0.351 | -0.570 | 0.670 | 0.619 | 0.306 |
| B | dual_momentum | {"lookback": 126, "menu": "qqq_spy_gld_tlt", "top": 1} | 0.138 | -0.192 | -0.037 | 0.249 | 0.115 | 0.409 |
| B | dual_momentum | {"lookback": 252, "menu": "btc_qqq_gld", "top": 2} | -0.109 | -0.253 | -0.150 | 0.479 | 0.638 | 0.452 |
| benchmark | benchmark | QQQ buy and hold | 0.073 | -0.199 | nan | nan | nan | nan |
| benchmark | benchmark | Bitcoin buy and hold | -0.440 | -0.556 | nan | nan | nan | nan |
| benchmark | benchmark | T-bills | 0.039 | 0.000 | nan | nan | nan | nan |

## Luck checks

| candidate | check | return_2022_25 | return_2026 |
|---|---|---|---|
| stock_trend {"L": 3, "band": 0.0, "check": "W", "index": "sp500", "n": 50} | 100-day average instead | -0.143 | 0.196 |
| stock_trend {"L": 3, "band": 0.0, "check": "W", "index": "sp500", "n": 50} | share of 200 random-timing versions that beat it | 0.200 | 0.320 |
