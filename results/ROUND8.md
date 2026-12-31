# Round 8: volatility selling, the overnight effect, volatility-managed leverage

Round 8: three published effects that could plausibly reach 20% a year with ETFs at an ordinary US broker.

    python -m tradelab.round8

Each rule is fixed from its paper before any return is computed here (14 versions in all):
  A. Selling volatility only in calm markets (Simon & Campasano 2014, "The VIX Futures Basis: Evidence and Trading
     Strategies"; Whaley 2013). Hold SVXY (short VIX futures; -1x until Feb 2018, -0.5x since) while VIX is below its
     3-month version VIX3M (futures in contango), T-bills otherwise. Versions: ratio < 1, ratio < 0.95, and ratio < 1 with
     SPY above its 200-day average. The same calm-market filter is also used to time QQQ and 2x QLD.
  B. The overnight effect (Cooper, Cliff & Gulen 2008; Kelly & Clark 2011; Lou, Polk & Skouras 2019): nearly all of the
     stock market's gain has come overnight. Buy at the close, sell at the next open: SPY, QQQ, and QQQ only while it's
     above its 200-day average. Costs 0.01% a side (these ETFs trade with a one-cent spread) on every trade.
  C. Volatility-managed exposure (Moreira & Muir 2017, "Volatility-Managed Portfolios"): hold target volatility / last
     month's volatility of SPY or QQQ, capped, rebalanced daily (0.05% on each change). Leverage above 1x is borrowed at
     T-bills + 1.5% (a typical broker margin rate). Versions: SPY 15% target 2x cap, QQQ 20% target 2x cap, QQQ 25% target
     3x cap, and QQQ 20% / 2x cap with a 200-day trend filter.
Signals use data up to the previous close (VIX settles 15 minutes after stocks, so VIX rules wait one extra day).
Protocol as before: rank 2022-24, confirm 2025, earlier years 2005-21 (SVXY from 2012), 2026 shown. "Held up" = beat T-bills
in all three periods and beat the matched benchmark (same asset, same average exposure) in 2022-25 and in the earlier
years. Luck checks for those that held up: random timing at the same exposure, or constant leverage at the same average.
Nothing here connects to an exchange or account, holds keys or places orders.


| strategy | per_year_2022_24 | per_year_2025 | per_year_early | early_period | per_year_2026 | matched_per_year_2022_25 | matched_per_year_early | worst_drop_2022_25 | worst_drop_early | held_up | twenty_pct |
|---|---|---|---|---|---|---|---|---|---|---|---|
| Short VIX (SVXY) when VIX < VIX3M | -0.037 | 0.135 | 0.231 | 2012-2021 | -0.080 | 0.155 | 0.052 | -0.579 | -0.663 | False | False |
| Short VIX (SVXY) when VIX < 0.95 x VIX3M | -0.053 | 0.191 | 0.204 | 2012-2021 | -0.152 | 0.144 | 0.079 | -0.431 | -0.632 | False | False |
| Short VIX (SVXY) when VIX < VIX3M and SPY above its 200-day average | -0.062 | 0.193 | 0.207 | 2012-2021 | -0.112 | 0.139 | 0.069 | -0.541 | -0.610 | False | False |
| QQQ when VIX < VIX3M | 0.006 | 0.157 | 0.134 | 2005-2021 | 0.028 | 0.119 | 0.128 | -0.444 | -0.276 | False | False |
| 2x Nasdaq (QLD) when VIX < VIX3M | -0.088 | 0.238 | 0.247 | 2007-2021 | -0.034 | 0.126 | 0.251 | -0.728 | -0.516 | False | False |
| SPY overnight only | -0.008 | 0.030 | 0.034 | 2005-2021 | 0.089 | 0.110 | 0.105 | -0.239 | -0.298 | False | False |
| QQQ overnight only | 0.001 | 0.104 | 0.068 | 2005-2021 | 0.073 | 0.122 | 0.154 | -0.295 | -0.290 | False | False |
| QQQ overnight only, above its 200-day average | 0.074 | 0.182 | 0.069 | 2005-2021 | -0.031 | 0.104 | 0.131 | -0.135 | -0.196 | False | False |
| SPY, 15% volatility target, up to 2x | 0.092 | 0.123 | 0.106 | 2005-2021 | 0.010 | 0.115 | 0.123 | -0.187 | -0.363 | False | False |
| QQQ, 20% volatility target, up to 2x | 0.147 | 0.175 | 0.171 | 2005-2021 | 0.061 | 0.124 | 0.190 | -0.264 | -0.384 | False | False |
| QQQ, 25% volatility target, up to 3x | 0.165 | 0.170 | 0.204 | 2005-2021 | 0.056 | 0.136 | 0.229 | -0.326 | -0.463 | False | False |
| QQQ, 20% volatility target, up to 2x, above its 200-day average | 0.167 | 0.163 | 0.115 | 2005-2021 | 0.012 | 0.114 | 0.174 | -0.155 | -0.277 | False | False |
