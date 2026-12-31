# Round 7: public GitHub strategies

Round 7: the best-known strategies from public GitHub repos, ported to our engine and run with US costs.

    python -m tradelab.round7

Sources (read on Dec 31, 2026; we ported the rules, we never ran their code):
  awesome-systematic-trading  https://github.com/paperswithbacktest/awesome-systematic-trading (16.8k stars):
      QuantConnect versions of Quantpedia's classic strategies in static/strategies.
  quant-trading               https://github.com/je-suis-tm/quant-trading (11.5k stars): technical-indicator backtests.
  freqtrade-strategies        https://github.com/freqtrade/freqtrade-strategies (5.8k stars): crypto bot strategies.
  Jesse example strategies    https://github.com/jesse-ai/example-strategies: crypto bot strategies.
Left out, with reasons in ROUND7.md: Microsoft Qlib and FinRL (machine-learning frameworks trained on Chinese A-shares or
the Dow 30, not fixed strategies), NostalgiaForInfinity (thousands of lines on 5-minute candles), 1- to 15-minute scalpers
(Coinbase fees of 0.60% a trade are several times their targets), strategies that need shorting, single-stock universes or
paid data.

Each strategy keeps the repo's own default settings (no tuning here), long only:
  - crypto: Coinbase spot BTC, ETH and SOL from Coinbase's own hourly candles (4-hour and daily bars built from them);
    0.60% a trade (Coinbase Advanced maker), idle dollars earn nothing; stops and take-profits fill at their level.
  - ETFs: Yahoo prices with dividends; 0.05% a trade; idle money earns T-bills.
Protocol: rank on 2022-24, confirm on 2025, then check history the strategy's settings never saw here (2018-21 for crypto,
2005-21 for ETFs). 2026 is shown but no longer clean. "Held up" = beat T-bills in 2022-24, 2025 and the earlier period, and
beat holding the same asset for the same share of the time over 2022-25. Those that held up get a random-timing luck check.
Nothing here connects to an exchange or account, holds keys or places orders.


| strategy | market | per_year_2022_24 | per_year_2025 | per_year_early | per_year_2026 | hold_per_year_2022_24 | matched_per_year_2022_25 | worst_drop_2022_25 | time_in_market_2022_25 | held_up |
|---|---|---|---|---|---|---|---|---|---|---|
| Asset class trend following | ETFs: SPY, EFA, IEF, VNQ, GSG | -0.006 | 0.117 | 0.069 | 0.078 | 0.027 | 0.053 | -0.292 | 0.958 | False |
| Asset class momentum (top 3 of 5) | ETFs: SPY, EFA, IEF, VNQ, GSG | -0.002 | 0.168 | 0.068 | 0.135 | 0.027 | 0.053 | -0.213 | 1.000 | False |
| Sector momentum (top 3 of 10) | ETFs: VNQ, XLK, XLE, XLV, XLF, XLI, XLB, XLY, XLP, XLU | 0.153 | 0.048 | 0.081 | 0.267 | 0.065 | 0.080 | -0.162 | 1.000 | True |
| Paired switching (stocks vs bonds, quarterly) | ETFs: SPY, AGG | 0.031 | 0.074 | 0.083 | -0.065 | 0.035 | 0.057 | -0.262 | 1.000 | False |
| Turn of the month | ETF: SPY | 0.018 | 0.035 | 0.022 | 0.156 | 0.088 | 0.057 | -0.093 | 0.199 | False |
| January barometer | ETF: SPY | 0.150 | 0.177 | 0.046 | 0.071 | 0.088 | 0.097 | -0.188 | 0.772 | True |
| Option-expiration week | ETF: OEF | -0.015 | 0.100 | 0.012 | -0.042 | 0.111 | 0.065 | -0.179 | 0.229 | False |
| Payday (hold the 16th) | ETF: SPY | 0.024 | 0.011 | 0.015 | -0.003 | 0.088 | 0.047 | -0.049 | 0.066 | False |
| Time-series momentum, long only (8 asset ETFs) | ETFs: SPY, EFA, EEM, IEF, TLT, GLD, DBC, VNQ | -0.049 | 0.236 | 0.063 | 0.022 | 0.008 | 0.055 | -0.319 | 0.960 | False |
| Donchian breakout (daily) | Coinbase BTC-USD | 0.161 | -0.178 | 0.469 | -0.044 | 0.264 | 0.108 | -0.471 | 0.436 | False |
| SMA 50/200 golden cross (daily) | Coinbase BTC-USD | 0.331 | -0.298 | 0.184 | -0.429 | 0.264 | 0.133 | -0.383 | 0.582 | False |
| Connors RSI(2) (daily) | Coinbase BTC-USD | 0.036 | -0.052 | -0.047 | 0.029 | 0.264 | 0.020 | -0.248 | 0.071 | False |
| MACD + 100 EMA (hourly) | Coinbase BTC-USD | -0.732 | -0.869 | -0.461 | -0.789 | 0.264 | 0.118 | -0.997 | 0.492 | False |
| Bollinger breakout + Ichimoku (hourly) | Coinbase BTC-USD | -0.795 | -0.885 | -0.691 | -0.757 | 0.264 | 0.062 | -0.999 | 0.229 | False |
| KDJ (daily) | Coinbase BTC-USD | -0.349 | -0.461 | -0.446 | -0.557 | 0.264 | 0.072 | -0.853 | 0.272 | False |
| TradingView RSI trend (4-hour) | Coinbase BTC-USD | -0.551 | -0.645 | -0.629 | -0.598 | 0.264 | 0.121 | -0.970 | 0.508 | False |
| Turtle rules, system 1 (daily) | Coinbase BTC-USD | 0.172 | -0.005 | 0.343 | -0.005 | 0.264 | 0.094 | -0.393 | 0.370 | False |
| Supertrend (hourly) | Coinbase BTC-USD | -0.839 | -0.893 | -0.810 | -0.828 | 0.264 | 0.116 | -1.000 | 0.479 | False |
| HLHB (4-hour) | Coinbase BTC-USD | -0.230 | -0.293 | -0.425 | -0.399 | 0.264 | 0.056 | -0.698 | 0.206 | False |
| Bollinger + RSI dip buy (hourly) | Coinbase BTC-USD | -0.468 | -0.191 | -0.477 | -0.552 | 0.264 | 0.118 | -0.894 | 0.490 | False |
| ADX momentum (hourly) | Coinbase BTC-USD | -0.884 | -0.810 | -0.904 | -0.902 | 0.264 | 0.094 | -1.000 | 0.367 | False |
| ADX + SMA 3/6 cross (hourly) | Coinbase BTC-USD | -0.781 | -0.798 | -0.799 | -0.855 | 0.264 | 0.112 | -0.998 | 0.460 | False |
| Awesome oscillator + MACD (hourly) | Coinbase BTC-USD | -0.540 | -0.676 | -0.361 | -0.632 | 0.264 | 0.113 | -0.968 | 0.464 | False |
| EMA 8/21 cross (4-hour) | Coinbase BTC-USD | -0.293 | -0.554 | -0.001 | -0.624 | 0.264 | 0.117 | -0.846 | 0.483 | False |
| Moving-average oscillator 10/21 (daily) | Coinbase BTC-USD | -0.022 | -0.203 | 0.406 | -0.086 | 0.264 | 0.121 | -0.629 | 0.505 | False |
| Parabolic SAR (daily) | Coinbase BTC-USD | -0.158 | -0.261 | 0.041 | -0.242 | 0.264 | 0.114 | -0.639 | 0.466 | False |
| RSI 30/70 (daily) | Coinbase BTC-USD | -0.000 | 0.021 | 0.073 | -0.453 | 0.264 | 0.107 | -0.504 | 0.431 | False |
| Awesome oscillator (daily) | Coinbase BTC-USD | 0.085 | -0.135 | 0.573 | 0.036 | 0.264 | 0.116 | -0.595 | 0.477 | False |
| Heikin-Ashi trend (daily) | Coinbase BTC-USD | -0.161 | -0.424 | -0.053 | -0.386 | 0.264 | 0.079 | -0.661 | 0.300 | False |
| Donchian breakout (daily) | Coinbase ETH-USD | 0.082 | -0.082 | 0.808 | -0.013 | -0.032 | 0.036 | -0.465 | 0.314 | False |
| SMA 50/200 golden cross (daily) | Coinbase ETH-USD | -0.049 | -0.187 | 0.505 | -0.335 | -0.032 | 0.035 | -0.623 | 0.497 | False |
| Connors RSI(2) (daily) | Coinbase ETH-USD | -0.106 | 0.142 | -0.059 | -0.014 | -0.032 | 0.011 | -0.343 | 0.062 | False |
| MACD + 100 EMA (hourly) | Coinbase ETH-USD | -0.717 | -0.840 | -0.144 | -0.823 | -0.032 | 0.036 | -0.996 | 0.483 | False |
| Bollinger breakout + Ichimoku (hourly) | Coinbase ETH-USD | -0.760 | -0.751 | -0.577 | -0.768 | -0.032 | 0.032 | -0.997 | 0.235 | False |
| KDJ (daily) | Coinbase ETH-USD | -0.407 | -0.662 | -0.455 | -0.645 | -0.032 | 0.036 | -0.934 | 0.298 | False |
| TradingView RSI trend (4-hour) | Coinbase ETH-USD | -0.578 | -0.660 | -0.676 | -0.739 | -0.032 | 0.036 | -0.976 | 0.480 | False |
| Turtle rules, system 1 (daily) | Coinbase ETH-USD | -0.022 | 0.097 | 1.200 | -0.123 | -0.032 | 0.037 | -0.451 | 0.318 | False |
| Supertrend (hourly) | Coinbase ETH-USD | -0.862 | -0.865 | -0.840 | -0.845 | -0.032 | 0.037 | -1.000 | 0.458 | False |
| HLHB (4-hour) | Coinbase ETH-USD | -0.350 | -0.208 | -0.365 | -0.389 | -0.032 | 0.009 | -0.783 | 0.050 | False |
| Bollinger + RSI dip buy (hourly) | Coinbase ETH-USD | -0.403 | -0.475 | -0.651 | -0.591 | -0.032 | 0.036 | -0.901 | 0.470 | False |
| ADX momentum (hourly) | Coinbase ETH-USD | -0.908 | -0.921 | -0.946 | -0.936 | -0.032 | 0.037 | -1.000 | 0.338 | False |
| ADX + SMA 3/6 cross (hourly) | Coinbase ETH-USD | -0.711 | -0.745 | -0.800 | -0.773 | -0.032 | 0.036 | -0.994 | 0.469 | False |
| Awesome oscillator + MACD (hourly) | Coinbase ETH-USD | -0.602 | -0.419 | -0.228 | -0.696 | -0.032 | 0.038 | -0.964 | 0.387 | False |
| EMA 8/21 cross (4-hour) | Coinbase ETH-USD | -0.384 | -0.670 | 0.126 | -0.709 | -0.032 | 0.037 | -0.923 | 0.464 | False |
| Moving-average oscillator 10/21 (daily) | Coinbase ETH-USD | 0.008 | -0.285 | 1.099 | -0.107 | -0.032 | 0.037 | -0.568 | 0.439 | False |
| Parabolic SAR (daily) | Coinbase ETH-USD | -0.329 | -0.531 | 0.671 | -0.233 | -0.032 | 0.038 | -0.860 | 0.423 | False |
| RSI 30/70 (daily) | Coinbase ETH-USD | 0.050 | -0.125 | -0.004 | -0.418 | -0.032 | 0.038 | -0.575 | 0.378 | False |
| Awesome oscillator (daily) | Coinbase ETH-USD | -0.142 | 0.409 | 1.033 | 0.052 | -0.032 | 0.038 | -0.487 | 0.412 | False |
| Heikin-Ashi trend (daily) | Coinbase ETH-USD | -0.271 | -0.274 | -0.037 | -0.369 | -0.032 | 0.035 | -0.776 | 0.275 | False |
| Donchian breakout (daily) | Coinbase SOL-USD | 0.426 | -0.412 | 0.000 | 0.104 | 0.036 | 0.086 | -0.643 | 0.341 | False |
| SMA 50/200 golden cross (daily) | Coinbase SOL-USD | 0.161 | -0.502 | -0.011 | -0.307 | 0.036 | 0.087 | -0.695 | 0.483 | False |
| Connors RSI(2) (daily) | Coinbase SOL-USD | -0.167 | -0.125 | 0.000 | -0.051 | 0.036 | 0.028 | -0.513 | 0.075 | False |
| MACD + 100 EMA (hourly) | Coinbase SOL-USD | -0.546 | -0.872 | 1.640 | -0.838 | 0.036 | 0.088 | -0.988 | 0.467 | False |
| Bollinger breakout + Ichimoku (hourly) | Coinbase SOL-USD | -0.725 | -0.836 | 0.902 | -0.750 | 0.036 | 0.069 | -0.997 | 0.226 | False |
| KDJ (daily) | Coinbase SOL-USD | -0.380 | -0.461 | 1.565 | -0.579 | 0.036 | 0.079 | -0.872 | 0.283 | False |
| TradingView RSI trend (4-hour) | Coinbase SOL-USD | -0.807 | -0.717 | -0.794 | -0.689 | 0.036 | 0.089 | -0.998 | 0.443 | False |
| Turtle rules, system 1 (daily) | Coinbase SOL-USD | 0.433 | -0.171 | 8.416 | -0.022 | 0.036 | 0.081 | -0.730 | 0.296 | False |
| Supertrend (hourly) | Coinbase SOL-USD | -0.811 | -0.911 | -0.694 | -0.851 | 0.036 | 0.089 | -0.999 | 0.457 | False |
| HLHB (4-hour) | Coinbase SOL-USD | -0.432 | -0.374 | -0.320 | -0.163 | 0.036 | 0.028 | -0.886 | 0.074 | False |
| Bollinger + RSI dip buy (hourly) | Coinbase SOL-USD | -0.490 | -0.463 | -0.323 | -0.634 | 0.036 | 0.089 | -0.940 | 0.435 | False |
| ADX momentum (hourly) | Coinbase SOL-USD | -0.947 | -0.941 | -0.972 | -0.911 | 0.036 | 0.082 | -1.000 | 0.302 | False |
| ADX + SMA 3/6 cross (hourly) | Coinbase SOL-USD | -0.810 | -0.835 | -0.854 | -0.814 | 0.036 | 0.089 | -0.999 | 0.438 | False |
| Awesome oscillator + MACD (hourly) | Coinbase SOL-USD | -0.312 | -0.556 | 1.804 | -0.651 | 0.036 | 0.085 | -0.870 | 0.333 | False |
| EMA 8/21 cross (4-hour) | Coinbase SOL-USD | -0.214 | -0.630 | 0.358 | -0.613 | 0.036 | 0.089 | -0.828 | 0.421 | False |
| Moving-average oscillator 10/21 (daily) | Coinbase SOL-USD | 0.094 | -0.502 | 7.721 | -0.046 | 0.036 | 0.089 | -0.864 | 0.449 | False |
| Parabolic SAR (daily) | Coinbase SOL-USD | 0.377 | -0.408 | 3.143 | 0.035 | 0.036 | 0.089 | -0.587 | 0.433 | False |
| RSI 30/70 (daily) | Coinbase SOL-USD | -0.345 | -0.085 | 0.000 | -0.450 | 0.036 | 0.089 | -0.878 | 0.393 | False |
| Awesome oscillator (daily) | Coinbase SOL-USD | 0.500 | -0.232 | 10.191 | 0.047 | 0.036 | 0.089 | -0.815 | 0.443 | False |
| Heikin-Ashi trend (daily) | Coinbase SOL-USD | -0.086 | -0.430 | 3.437 | -0.193 | 0.036 | 0.077 | -0.710 | 0.268 | False |
| Bitcoin 22:00-24:00 UTC seasonality | Coinbase BTC-USD | -0.986 | -0.987 | -0.987 | -0.990 | 0.264 | 0.012 | -1.000 | 0.042 | False |
| Moving-average oscillator 10/21 (daily) | ETFs: SPY | 0.036 | 0.047 | 0.070 | 0.080 | 0.131 | 0.123 | -0.192 | 0.629 | False |
| Parabolic SAR (daily) | ETFs: SPY | 0.026 | 0.096 | 0.003 | -0.143 | 0.131 | 0.115 | -0.190 | 0.562 | False |
| RSI 30/70 (daily) | ETFs: SPY | 0.116 | 0.167 | 0.054 | 0.243 | 0.131 | 0.098 | -0.206 | 0.423 | True |
| Awesome oscillator (daily) | ETFs: SPY | 0.057 | 0.240 | 0.066 | 0.016 | 0.131 | 0.126 | -0.193 | 0.655 | False |
| Heikin-Ashi trend (daily) | ETFs: SPY | -0.068 | 0.098 | -0.013 | -0.005 | 0.131 | 0.090 | -0.273 | 0.357 | False |
| Moving-average oscillator 10/21 (daily) | ETFs: QQQ | 0.032 | 0.359 | 0.105 | 0.115 | 0.140 | 0.138 | -0.219 | 0.626 | False |
| Parabolic SAR (daily) | ETFs: QQQ | -0.028 | 0.100 | 0.054 | -0.129 | 0.140 | 0.127 | -0.324 | 0.544 | False |
| RSI 30/70 (daily) | ETFs: QQQ | -0.006 | 0.146 | 0.110 | 0.254 | 0.140 | 0.095 | -0.296 | 0.327 | False |
| Awesome oscillator (daily) | ETFs: QQQ | 0.022 | 0.168 | 0.099 | -0.006 | 0.140 | 0.139 | -0.293 | 0.636 | False |
| Heikin-Ashi trend (daily) | ETFs: QQQ | -0.060 | 0.077 | 0.053 | 0.024 | 0.140 | 0.099 | -0.279 | 0.349 | False |
