# Round 9: brainstorm and tests

Round 9: a structured brainstorm, then tests of the new ideas that free data allows.

    python -m tradelab.round9

How the ideas were found (the way hard problems get attacked):
  1. Change the question: not "where is the price going" but "who has to trade at a known time, whatever the price".
  2. Look for an invariant: prices that should agree but sometimes don't.
  3. Solve a smaller case first: one fund, one event type.
  4. Work backward from rounds 1-8: fees ate frequent crypto trading, shorting isn't available, and rules fit to 2022-24
     broke in 2025. So: few trades, long only (inverse funds where a short is needed), and picked on old data.
BRAINSTORM below lists every idea with its reason and what happened to it.

Protocol (new for this round): every rule is fixed from its paper, picked on 2005-21 (history no earlier round ranked on),
then checked on 2022-24, 2025 and 2026. "Held up" = beat T-bills and the same fund held for the same share of the time in
2005-21, and beat T-bills in 2022-24 and in 2025. Then one combination of everything that cleared 2005-21, weighted
by 2005-21 risk and levered to 15% volatility using 2005-21 only, is checked on 2022-26.
ETFs at 0.05% a trade (0.01% for SPY, QQQ, IWM, TLT, which trade with one-cent spreads); idle money earns T-bills;
leverage above 1x borrows at T-bills + 1.5%. Nothing here connects to an exchange or account, holds keys or places orders.


## Ideas

| idea | why it could work | status |
|---|---|---|
| Month-end pension rebalancing (stocks vs Treasuries) | Pension and balanced funds must sell the winner of stocks vs bonds near month-end (Harvey, Mazzoleni & Melone 2024) | Tested |
| Pre-FOMC drift | Stocks rose in the day before Fed announcements as dealers' inventory risk falls (Lucca & Moench 2015) | Tested |
| Pre-holiday effect | Shorts close before long weekends; documented since Ariel 1990 | Tested |
| Treasury auction cycle | Dealers must absorb new supply, so Treasuries dip before auctions and recover after (Lou, Yan & Zhang 2013) | Tested |
| Year-end small caps | Tax-loss selling pushes small caps down into mid-December, then they recover (January effect) | Tested |
| Buy fear: VIX above 30 | When volatility spikes, forced de-leveraging overshoots and stocks recover over the next month | Tested |
| Buy fear: VIX jumps 20% in a day | Same forced selling, caught on the day it happens | Tested |
| Oil predicts stocks | Investors react slowly to oil news, so a falling oil month predicts higher stocks (Driesprong, Jacobsen & Maat 2008) | Tested |
| Weekly sector reversal | Liquidity providers get paid for absorbing a week's one-sided sector selling (short-term reversal) | Tested |
| Halloween with 2x leverage | Stocks earned most of their gains November to April (Bouman & Jacobsen 2002); leverage only in the good half | Tested |
| Combination of everything that clears 2005-21 | Several small, unrelated edges add up; leverage the mix, not one edge | Tested |
| S&P 500 additions | Index funds must buy added stocks on the effective date | Cut: free lists give effective dates, not the announcement dates the trade needs |
| Russell reconstitution in June | Index funds must rebalance small caps on one known Friday | Cut: the effect reversed after FTSE Russell changed its timing; too few events (one a year) |
| Leveraged ETF end-of-day rebalancing | 3x funds must buy into the close on up days | Cut: needs minute data, which isn't free for past years |
| Bitcoin ETF creations and redemptions | Authorized participants must buy or sell Bitcoin for flows | Cut: the only free flow source blocks scripts (round 6) |
| Futures roll (oil, VIX) | Funds like USO must roll on known days | Partly tested: VIX roll via SVXY in round 8; oil roll needs futures curves |
| Options expiry pinning | Dealers' hedging pins prices near big strikes | Tested in round 7 (option-expiration week): failed |
| Token unlocks | Insiders get large token unlocks on known dates and sell | Cut: unlock calendars are paid data |
| Coinbase futures funding resets | Hourly funding forces the crowded side to pay | Tested as hedged staked Ether (rounds 4-5), now paper trading |
| Coinbase spot vs US futures vs CME basis | Prices that must converge at expiry | Tested in rounds 2-4: about T-bills or less after costs |
| IBIT premium or discount to Bitcoin | An ETF must trade near its net asset value | Cut: authorized participants keep it within a few hundredths of a percent |
| GBTC and ETHE discounts | Closed-end trust discounts closed when they became ETFs | Cut: a one-off event that can't repeat |
| Options-implied odds vs Kalshi odds | Two prices for the same Bitcoin level must agree | Paused: prediction markets are on hold |
| Strategy-company premium (MSTR vs its Bitcoin) | The premium to its Bitcoin should mean-revert | Cut: needs its Bitcoin holdings history, which isn't a clean free series |
| Long-short crypto momentum with inverse funds | Binance momentum's edge came from the short side | Cut: only Bitcoin and Ether have inverse funds; round 3 tested US futures coins |
| Volatility decay of leveraged ETF pairs | Holding both 3x long and 3x short loses to decay, so shorting both earns it | Cut: needs shorting |
| More crypto timing rules |  | Cut: rounds 1-8 tested thousands; Coinbase fees make frequent trading lose |
| More moving-average or momentum grids |  | Cut: rounds 1-8 show their settings don't carry from one period to the next |

## Results

| strategy | time_in_market | per_year_early | matched_early | per_year_2022_24 | per_year_2025 | per_year_2026 | worst_drop_2022_26 | clears_early | held_up | twenty_pct |
|---|---|---|---|---|---|---|---|---|---|---|
| Month-end pension rebalancing (SPY or TLT, last 4 days) | 0.197 | 0.097 | 0.028 | 0.128 | 0.070 | -0.035 | -0.065 | True | True | False |
| Pre-FOMC drift (SPY on Fed announcement days) | 0.023 | 0.035 | 0.014 | 0.039 | 0.190 | 0.016 | -0.065 | True | False | False |
| Pre-holiday (SPY the day before market holidays) | 0.086 | 0.019 | 0.021 | 0.057 | 0.047 | 0.049 | -0.019 | False | False | False |
| Treasury auction cycle (TLT 5 days after 10- and 30-year auctions) | 0.143 | 0.044 | 0.020 | -0.002 | 0.075 | 0.043 | -0.123 | True | False | False |
| Year-end small caps (IWM Dec 16 to Jan 15) | 0.086 | 0.030 | 0.021 | 0.024 | 0.032 | 0.131 | -0.078 | True | False | False |
| Buy fear: SPY 20 days after VIX closes at 30 or more | 0.181 | 0.046 | 0.031 | 0.079 | 0.144 | 0.232 | -0.160 | True | True | False |
| Buy fear: SPY 20 days after VIX jumps 20% in a day | 0.311 | 0.023 | 0.044 | 0.048 | 0.172 | -0.018 | -0.109 | False | False | False |
| Oil predicts stocks (SPY after a down month for oil) | 0.440 | 0.039 | 0.057 | 0.146 | 0.089 | 0.020 | -0.167 | False | False | False |
| Weekly sector reversal (last week's worst sector) | 1.000 | 0.075 | 0.105 | -0.020 | -0.025 | 0.226 | -0.336 | False | False | False |
| Weekly sector reversal (last week's worst 3 sectors) | 1.000 | 0.069 | 0.105 | 0.049 | 0.073 | 0.183 | -0.204 | False | False | False |
| Halloween (SPY November to April) | 0.496 | 0.075 | 0.062 | 0.080 | -0.028 | 0.034 | -0.188 | True | False | False |
| Halloween with 2x leverage (SSO November to April) | 0.992 | 0.111 | 0.105 | 0.094 | -0.128 | 0.001 | -0.352 | True | False | False |
| Combination of the 7 that cleared 2005-21, at 3.0x | 1.000 | 0.103 | 0.105 | 0.028 | 0.151 | 0.042 | -0.126 | False | False | False |
