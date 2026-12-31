# Round 6: Codex's ideas, one frozen rule each

Round 6: the ideas Codex (gpt-6.3-astra, via Abs's Mac) proposed in PR #3, each tested as one frozen rule.

    python -m tradelab.round6

Every rule below was written down from research/ROUND4-IDEAS-CODEX.md before any return was computed, with no tuning
and one version each (11 new trials). Because each rule is fixed in advance there is no selection, so all periods are
reported at once: 2018-21, 2022-24, 2025 and 2026, plus 2018 onward.

Crypto rules hold Coinbase spot (BTC-USD or ETH-USD) or US dollars; dollars on an exchange earn nothing. Costs 0.60% a
side (Coinbase Advanced maker tier), stressed at 1.20% (taker) with a one-day delay. External data is used two days
after its date. ETF rules (R1, R2) use Yahoo prices with dividends, 0.05% a side; idle money earns T-bills.

  1 inventory   BTC: 30-day net withdrawals from exchanges / exchange supply 30 days earlier > 2% -> in; <= 0 -> out.
  2 real_yield  BTC: 10-year real yield (FRED DFII10) down 0.40 points or more over 63 readings -> in; change >= 0 -> out.
  3 cftc        BTC: CME Bitcoin asset managers' (long - short) / open interest up more than 5 points over 4 reports
                -> in; change <= 0 -> out. Checked each Monday after the Friday release.
  4 eth_supply  ETH (from Oct 2022): 60-day supply growth < -0.05% -> in; > +0.05% -> out.
  5 rebalance   BTC: start 50% BTC / 50% dollars; each Monday, back to 50/50 only if BTC is under 35% or over 65%.
  6 miner       BTC: arm when 14-day average hash rate < 90% of its 60-day average; buy on the first cross back above
                the 60-day average; hold 90 days.
  7 eth_tx      ETH: 28-day ETH / BTC transaction count > 115% of its 365-day median -> in; below the median -> out.
  8 absorption  BTC: yesterday's down-hours traded more than twice their 60-day median, yet the day closed in the top
                quarter of its range and within +-2% -> hold 14 days (Coinbase hourly candles).
  R1 coin_biti  Each Monday, if Coinbase BTC+ETH dollar volume over the last 7 days beat the median of the 8 weeks before,
                hold COIN and the inverse Bitcoin fund BITI (sized 1 : COIN's 60-day Bitcoin beta, so Bitcoin cancels)
                until Friday's close; otherwise T-bills.
  R2 mara_biti  At each Bitcoin difficulty change smaller than the median of the previous 6, hold MARA and BITI (beta
                sized as R1) for 10 trading days, starting two days after the change.
Not tested: R3 (ETF flow data blocks scripts), R4 and R5 (need Kraken trade counts and EUR volumes not available keyless).

Pass test (Codex's, all must hold): at the stressed cost, beats T-bills by 3 points a year; beats holding the same coin
for the same share of the time; worst drop no more than 30%; beats T-bills in at least two of 2022-24, 2025 and 2026.
Nothing here connects to an exchange or account, holds keys or places orders.


| idea | days_in_market | entries | per_year_2018_21 | per_year_2022_24 | per_year_2025 | per_year_2026 | per_year_2018_26 | stressed_per_year_2018_26 | delayed_per_year_2018_26 | matched_hold_per_year_2018_26 | tbills_per_year_2018_26 | worst_drop_stressed | periods_beating_tbills | passes | note |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 exchange inventory depletion (BTC) | 0.208 | 14.000 | 0.202 | 0.128 | 0.018 | -0.345 | 0.080 | 0.062 | 0.078 | 0.066 | 0.028 | -0.576 | 1.000 | False | nan |
| 2 real-yield easing (BTC) | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan | nan | data unavailable or never fired |
| 3 CFTC asset-manager buying (BTC) | 0.241 | 29.000 | -0.031 | -0.012 | 0.000 | 0.020 | -0.016 | -0.053 | -0.036 | 0.075 | 0.028 | -0.628 | 0.000 | False | nan |
| 4 ETH supply shrinking (ETH) | 0.126 | 1.000 | 0.000 | 0.317 | 0.000 | 0.000 | 0.096 | 0.095 | 0.091 | 0.052 | 0.028 | -0.292 | 1.000 | False | nan |
| 6 miner recovery (BTC) | 0.129 | 5.000 | 0.635 | 0.000 | 0.000 | 0.127 | 0.261 | 0.253 | 0.218 | 0.043 | 0.028 | -0.252 | 1.000 | False | nan |
| 7 ETH/BTC transaction ratio (ETH) | 0.441 | 5.000 | 0.917 | -0.045 | 0.370 | -0.352 | 0.298 | 0.288 | 0.275 | 0.135 | 0.028 | -0.788 | 1.000 | False | nan |
| 8 selling-pressure absorption (BTC) | 0.080 | 20.000 | 0.045 | 0.082 | -0.207 | -0.267 | -0.014 | -0.038 | -0.027 | 0.027 | 0.028 | -0.485 | 1.000 | False | nan |
| 5 BTC 50/50 band rebalancing | 0.500 | 0.000 | 0.328 | 0.220 | -0.036 | -0.246 | 0.170 | 0.169 | 0.169 | 0.137 | 0.028 | -0.484 | 1.000 | False | benchmark is an untouched 50/50 start |
| R1 Coinbase stock vs inverse Bitcoin on busy weeks | 0.131 | 115.000 | 0.000 | 0.026 | 0.148 | 0.122 | 0.037 | -0.014 | 0.006 | nan | 0.028 | -0.517 | 1.000 | False | starts when BITI listed (Jun 2022) |
| R2 MARA vs inverse Bitcoin after easy difficulty | 0.290 | 113.000 | 0.011 | 0.006 | 0.219 | 0.190 | 0.049 | -0.002 | 0.051 | nan | 0.028 | -0.471 | 2.000 | False | starts when BITI listed (Jun 2022) |
