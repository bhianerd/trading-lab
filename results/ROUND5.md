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

## Luck checks: monthly switching between Nasdaq, S&P, gold and Treasuries (dividends included, 2005-26)

| check | per_year_2005_21 | per_year_2022_25 | per_year_2026 | per_year_2005_26 | worst_drop_2005_26 |
|---|---|---|---|---|---|
| the rule as paper traded (126 calendar days, about 4 months) | 0.093 | 0.165 | 0.141 | 0.108 | -0.337 |
| switch on day 8 of the month instead of day 1 | 0.050 | 0.097 | 0.069 | 0.059 | -0.399 |
| switch on day 15 of the month instead of day 1 | 0.095 | 0.010 | -0.005 | 0.074 | -0.309 |
| switch on day 22 of the month instead of day 1 | 0.079 | 0.137 | -0.070 | 0.082 | -0.293 |
| 30-day lookback (about 1 months) | 0.060 | 0.087 | 0.072 | 0.065 | -0.431 |
| 61-day lookback (about 2 months) | 0.089 | 0.137 | -0.001 | 0.093 | -0.345 |
| 91-day lookback (about 3 months) | 0.113 | 0.129 | 0.016 | 0.111 | -0.324 |
| 152-day lookback (about 5 months) | 0.103 | 0.094 | -0.028 | 0.095 | -0.288 |
| 182-day lookback (about 6 months) | 0.064 | 0.139 | -0.054 | 0.071 | -0.433 |
| 213-day lookback (about 7 months) | 0.048 | 0.129 | -0.060 | 0.057 | -0.393 |
| 243-day lookback (about 8 months) | 0.101 | 0.129 | -0.072 | 0.098 | -0.320 |
| 273-day lookback (about 9 months) | 0.077 | 0.128 | -0.153 | 0.074 | -0.380 |
| 304-day lookback (about 10 months) | 0.108 | 0.088 | -0.153 | 0.091 | -0.373 |
| 365-day lookback (about 12 months) | 0.099 | 0.161 | 0.000 | 0.105 | -0.372 |
| hold the top 2 instead of the top 1 | 0.112 | 0.111 | 0.055 | 0.109 | -0.274 |
| no T-bill filter (always hold the best) | 0.099 | 0.108 | 0.116 | 0.101 | -0.320 |
| benchmark: QQQ buy and hold | 0.154 | 0.122 | 0.084 | 0.145 | -0.534 |
| benchmark: SPY buy and hold | 0.105 | 0.110 | 0.072 | 0.105 | -0.552 |
| benchmark: equal mix of the four, monthly | 0.111 | 0.093 | -0.016 | 0.101 | -0.269 |
| benchmark: 60/40 SPY/TLT, monthly | 0.096 | 0.027 | 0.019 | 0.079 | -0.310 |
| benchmark: T-bills | 0.012 | 0.042 | 0.039 | 0.018 | -0.000 |

Share of 1,000 random monthly picks (same four funds, same share of months in T-bills) that did at least as well: 2005_21 43%, 2022_25 6%, 2026 12%, 2005_26 18%.

Year by year: 2005 +5.4%, 2006 +27.8%, 2007 +26.8%, 2008 +26.4%, 2009 -7.4%, 2010 -2.9%, 2011 +14.5%, 2012 -13.9%, 2013 +39.5%, 2014 +24.3%, 2015 -18.7%, 2016 -5.9%, 2017 +22.5%, 2018 -3.7%, 2019 -3.4%, 2020 +28.3%, 2021 +21.4%, 2022 -6.8%, 2023 +25.1%, 2024 +11.9%, 2025 +41.1%, 2026 +14.1%
