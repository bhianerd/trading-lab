# Round 3: US-tradable strategies and checks on the leader

Variants: 35; all variants so far: 3,768. Best deflated probability 0.09.

| family | params | train_cagr | train_maxdd | val_cagr | val_maxdd | train_sharpe |
|---|---|---|---|---|---|---|
| us_spot_trend | {"asset": "BTCUSDT", "spot_fee_pct": 0.25, "check": "W-SUN"} | 0.287 | -0.351 | -0.068 | -0.212 | 0.785 |
| us_spot_trend | {"asset": "BTCUSDT", "spot_fee_pct": 0.25, "check": "ME"} | 0.276 | -0.358 | -0.030 | -0.205 | 0.760 |
| us_spot_trend | {"asset": "BTCUSDT", "spot_fee_pct": 0.6, "check": "ME"} | 0.260 | -0.367 | -0.046 | -0.208 | 0.720 |
| us_spot_trend | {"asset": "BTCUSDT", "spot_fee_pct": 0.6, "check": "W-SUN"} | 0.252 | -0.369 | -0.102 | -0.224 | 0.702 |
| us_futures_momentum | {"lookback": 90, "k": 3, "scale": "btc"} | 0.086 | -0.327 | -0.039 | -0.179 | 0.293 |
| us_futures_momentum | {"lookback": 90, "k": 2, "scale": "btc"} | 0.052 | -0.405 | -0.036 | -0.188 | 0.157 |
| us_futures_momentum | {"lookback": 28, "k": 2, "scale": "vol"} | -0.017 | -0.571 | -0.185 | -0.425 | 0.112 |
| us_spot_trend | {"asset": "ETHUSDT", "spot_fee_pct": 0.25, "check": "W-SUN"} | -0.015 | -0.434 | 0.355 | -0.255 | 0.045 |
| us_spot_trend | {"asset": "ETHUSDT", "spot_fee_pct": 0.25, "check": "ME"} | -0.015 | -0.392 | 0.080 | -0.310 | 0.037 |
| us_spot_trend | {"asset": "ETHUSDT", "spot_fee_pct": 0.6, "check": "ME"} | -0.030 | -0.401 | 0.067 | -0.312 | -0.002 |
| us_futures_momentum | {"lookback": 56, "k": 2, "scale": "btc"} | 0.001 | -0.508 | -0.133 | -0.240 | -0.026 |
| us_futures_momentum | {"lookback": 28, "k": 3, "scale": "btc"} | 0.011 | -0.393 | -0.077 | -0.157 | -0.028 |
| us_spot_trend | {"asset": "ETHUSDT", "spot_fee_pct": 0.6, "check": "W-SUN"} | -0.045 | -0.440 | 0.321 | -0.260 | -0.034 |
| us_futures_momentum | {"lookback": 28, "k": 2, "scale": "none"} | -0.030 | -0.454 | -0.149 | -0.330 | -0.061 |
| us_futures_momentum | {"lookback": 90, "k": 3, "scale": "vol"} | -0.077 | -0.573 | -0.133 | -0.383 | -0.069 |

## Candidates for the one-time 2026 check (rule fixed before 2026 was loaded)


## Checks on the round-1 leader (diagnostics, nothing chosen)

| version | return_2022_25 | return_2026 | worst_drop_2026 |
|---|---|---|---|
| day 1 | 0.332 | 0.319 | -0.160 |
| day 8 | 1.104 | 0.289 | -0.283 |
| day 15 | 0.539 | 0.194 | -0.241 |
| day 22 | 0.389 | 0.447 | -0.177 |
| 4 tranches | 0.613 | 0.338 | -0.158 |

{
 "random_runs": 500,
 "share_random_beating_leader_2022_25": 0.058,
 "share_random_beating_leader_2026": 0.016,
 "random_median_2022_25": -0.07697177988928722,
 "random_median_2026": -0.0031676756931123817
}
