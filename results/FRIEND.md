# Reverse-engineering a +30% 2026 from a US account

Reverse-engineering a friend's result: about +30% in 2026 from a US account, managing about 160 coins, while Bitcoin
fell about 44%. This is a fit on 2026 on purpose: it asks which kinds of strategy COULD have made that, not which one to
trust. Each family is then shown with its 2022-24 and 2025 numbers, so you can see whether you'd have picked it in advance.

    python -m tradelab.friend

What a US account can do, and what's tested here:
  A. Long-only rotation across Coinbase's USD coins (the ~160 most traded), parked in dollars or USDC (no yield counted)
     whenever a market filter says the trend is down. Signals: momentum over 3 to 90 days; top 10, 20 or 40 coins;
     weekly or daily rebalancing; filters: none, Bitcoin above its 50/100/200-day average, or more than half the coins
     above their 50-day average. 0.60% a trade (Coinbase Advanced maker) plus slippage by liquidity; a coin whose
     candles stop is marked down 30%.
  B. Long-short and short-only on Coinbase's US perpetual-style futures, using their real prices since they launched
     (Jul 2025): long the strongest third and short the weakest third, or hold dollars and short only the weakest third.
     0.08% a side; funding not counted (unknown before Coinbase published it).
Nothing here connects to an exchange or account, holds keys or places orders.


{"spot_variants": 270, "spot_at_least_25pct_2026": 0, "spot_positive_2026": 13, "perp_variants": 16, "perps": ["AAVE", "ADA", "AVAX", "BCH", "BNB", "BTC", "DOGE", "DOT", "ENA", "ETH", "HBAR", "HYPE", "LINK", "LTC", "NEAR", "ONDO", "PAXG", "PEPE", "SHIB", "SOL", "SUI", "XLM", "XRP", "ZEC"]}

| family | strategy | universe | lookback | top | rebalance | filter | return_2026 | worst_drop_2026 | per_year_2022_24 | return_2025 | time_in_market_2026 | return_2025_h2 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| A long-only rotation, parked in dollars | Top 10 of 50 by 3-day momentum, weekly, filter breadth | 50.000 | 3.000 | 10.000 | W | breadth | 0.125 | -0.213 | -0.103 | -0.450 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 40 of 50 by 90-day momentum, weekly, filter breadth | 50.000 | 90.000 | 40.000 | W | breadth | 0.072 | -0.196 | -0.115 | -0.328 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 40 of 50 by 14-day momentum, weekly, filter breadth | 50.000 | 14.000 | 40.000 | W | breadth | 0.071 | -0.203 | -0.050 | -0.344 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 40 of 50 by 7-day momentum, weekly, filter breadth | 50.000 | 7.000 | 40.000 | W | breadth | 0.065 | -0.200 | -0.088 | -0.364 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 10 of 50 by 14-day momentum, weekly, filter breadth | 50.000 | 14.000 | 10.000 | W | breadth | 0.064 | -0.258 | -0.067 | -0.327 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 40 of 50 by 28-day momentum, weekly, filter breadth | 50.000 | 28.000 | 40.000 | W | breadth | 0.059 | -0.203 | -0.075 | -0.342 | 0.212 | nan |
| B Coinbase US futures (real prices since Jul 2025) | Coinbase US futures: short the weakest third only, 7-day momentum, weekly | nan | 7.000 | nan | W | nan | 0.050 | -0.370 | nan | nan | nan | 0.007 |
| B Coinbase US futures (real prices since Jul 2025) | Coinbase US futures: short the weakest third only, 14-day momentum, monthly | nan | 14.000 | nan | M | nan | 0.034 | -0.331 | nan | nan | nan | 0.000 |
| A long-only rotation, parked in dollars | Top 20 of 50 by 3-day momentum, weekly, filter breadth | 50.000 | 3.000 | 20.000 | W | breadth | 0.021 | -0.222 | -0.073 | -0.448 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 40 of 50 by 56-day momentum, weekly, filter breadth | 50.000 | 56.000 | 40.000 | W | breadth | 0.020 | -0.227 | -0.120 | -0.337 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 20 of 50 by 28-day momentum, weekly, filter breadth | 50.000 | 28.000 | 20.000 | W | breadth | 0.020 | -0.250 | -0.205 | -0.357 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 40 of 50 by 3-day momentum, weekly, filter breadth | 50.000 | 3.000 | 40.000 | W | breadth | 0.018 | -0.211 | -0.031 | -0.379 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 20 of 50 by 7-day momentum, weekly, filter breadth | 50.000 | 7.000 | 20.000 | W | breadth | 0.011 | -0.212 | -0.156 | -0.412 | 0.212 | nan |
| B Coinbase US futures (real prices since Jul 2025) | Coinbase US futures: short the weakest third only, 28-day momentum, weekly | nan | 28.000 | nan | W | nan | 0.009 | -0.351 | nan | nan | nan | 0.000 |
| A long-only rotation, parked in dollars | Top 20 of 50 by 14-day momentum, weekly, filter breadth | 50.000 | 14.000 | 20.000 | W | breadth | 0.006 | -0.245 | -0.077 | -0.326 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 40 of 160 by 3-day momentum, weekly, filter breadth | 160.000 | 3.000 | 40.000 | W | breadth | 0.004 | -0.248 | -0.093 | -0.323 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 10 of 50 by 90-day momentum, weekly, filter breadth | 50.000 | 90.000 | 10.000 | W | breadth | -0.008 | -0.264 | -0.190 | -0.424 | 0.212 | nan |
| B Coinbase US futures (real prices since Jul 2025) | Coinbase US futures: short the weakest third only, 14-day momentum, weekly | nan | 14.000 | nan | W | nan | -0.008 | -0.332 | nan | nan | nan | 0.017 |
| B Coinbase US futures (real prices since Jul 2025) | Coinbase US futures: short the weakest third only, 28-day momentum, monthly | nan | 28.000 | nan | M | nan | -0.012 | -0.316 | nan | nan | nan | 0.000 |
| A long-only rotation, parked in dollars | Top 40 of 160 by 14-day momentum, weekly, filter breadth | 160.000 | 14.000 | 40.000 | W | breadth | -0.022 | -0.260 | -0.022 | -0.239 | 0.212 | nan |
| B Coinbase US futures (real prices since Jul 2025) | Coinbase US futures: short the weakest third only, 7-day momentum, monthly | nan | 7.000 | nan | M | nan | -0.029 | -0.373 | nan | nan | nan | 0.000 |
| B Coinbase US futures (real prices since Jul 2025) | Coinbase US futures: long strongest third, short weakest third, 28-day momentum, monthly | nan | 28.000 | nan | M | nan | -0.044 | -0.110 | nan | nan | nan | 0.000 |
| B Coinbase US futures (real prices since Jul 2025) | Coinbase US futures: long strongest third, short weakest third, 7-day momentum, weekly | nan | 7.000 | nan | W | nan | -0.046 | -0.213 | nan | nan | nan | -0.017 |
| A long-only rotation, parked in dollars | Top 40 of 160 by 56-day momentum, weekly, filter breadth | 160.000 | 56.000 | 40.000 | W | breadth | -0.049 | -0.260 | -0.109 | -0.287 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 40 of 160 by 90-day momentum, weekly, filter breadth | 160.000 | 90.000 | 40.000 | W | breadth | -0.063 | -0.261 | -0.180 | -0.332 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 20 of 160 by 14-day momentum, weekly, filter breadth | 160.000 | 14.000 | 20.000 | W | breadth | -0.077 | -0.262 | -0.091 | -0.084 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 10 of 50 by 56-day momentum, weekly, filter breadth | 50.000 | 56.000 | 10.000 | W | breadth | -0.079 | -0.316 | -0.240 | -0.457 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 10 of 50 by 28-day momentum, weekly, filter breadth | 50.000 | 28.000 | 10.000 | W | breadth | -0.084 | -0.311 | -0.134 | -0.425 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 20 of 50 by 56-day momentum, weekly, filter breadth | 50.000 | 56.000 | 20.000 | W | breadth | -0.093 | -0.292 | -0.189 | -0.375 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 20 of 50 by 90-day momentum, weekly, filter breadth | 50.000 | 90.000 | 20.000 | W | breadth | -0.093 | -0.261 | -0.172 | -0.393 | 0.212 | nan |
| B Coinbase US futures (real prices since Jul 2025) | Coinbase US futures: short the weakest third only, 56-day momentum, weekly | nan | 56.000 | nan | W | nan | -0.095 | -0.338 | nan | nan | nan | 0.000 |
| A long-only rotation, parked in dollars | Top 40 of 160 by 28-day momentum, weekly, filter breadth | 160.000 | 28.000 | 40.000 | W | breadth | -0.098 | -0.268 | -0.122 | -0.258 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 20 of 160 by 90-day momentum, weekly, filter breadth | 160.000 | 90.000 | 20.000 | W | breadth | -0.100 | -0.303 | -0.196 | -0.419 | 0.212 | nan |
| B Coinbase US futures (real prices since Jul 2025) | Coinbase US futures: long strongest third, short weakest third, 56-day momentum, monthly | nan | 56.000 | nan | M | nan | -0.110 | -0.257 | nan | nan | nan | 0.000 |
| A long-only rotation, parked in dollars | Top 40 of 50 by 14-day momentum, daily, filter btc200 | 50.000 | 14.000 | 40.000 | D | btc200 | -0.111 | -0.387 | -0.214 | -0.791 | 0.234 | nan |
| B Coinbase US futures (real prices since Jul 2025) | Coinbase US futures: long strongest third, short weakest third, 14-day momentum, weekly | nan | 14.000 | nan | W | nan | -0.114 | -0.146 | nan | nan | nan | 0.015 |
| A long-only rotation, parked in dollars | Top 20 of 160 by 28-day momentum, weekly, filter breadth | 160.000 | 28.000 | 20.000 | W | breadth | -0.129 | -0.318 | -0.098 | -0.169 | 0.212 | nan |
| A long-only rotation, parked in dollars | Top 10 of 160 by 28-day momentum, weekly, filter breadth | 160.000 | 28.000 | 10.000 | W | breadth | -0.141 | -0.434 | -0.255 | -0.091 | 0.212 | nan |
| B Coinbase US futures (real prices since Jul 2025) | Coinbase US futures: short the weakest third only, 56-day momentum, monthly | nan | 56.000 | nan | M | nan | -0.144 | -0.442 | nan | nan | nan | 0.000 |
| B Coinbase US futures (real prices since Jul 2025) | Coinbase US futures: long strongest third, short weakest third, 7-day momentum, monthly | nan | 7.000 | nan | M | nan | -0.144 | -0.251 | nan | nan | nan | 0.000 |
