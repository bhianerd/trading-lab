# Paper trading: monthly long-short momentum

**Correction, Dec 31 2026:** the +34% this strategy showed for 2026 was wrong. Binance had added stock and gold contracts that
the test ranked as if they were coins, and the test reset every position to its target size daily without trading. With only coins and real
position sizes, 2026 is a loss of about 12% with a worst drop of 53%. It keeps running on paper as a record, not as a leading strategy.

Rules frozen on Dec 31 2026: {'lookback': 56, 'q': 0.1, 'rebalance': 'ME', 'side': 'long_short', 'btc_filter': True, 'universe': 100}.
Paper start: 2027-01-01 with $100. No real money, orders or accounts.
Last data day: 2026-11-30. Last rebalance decision: none yet.

- No paper results yet: the first positions are set at the Dec 31 2026 close and earn from Jan 1 2027.

## US version (what a US resident could run with $100)

Rules: {'side': 'long_only', 'universe': 100, 'spot_fee_pct': 0.6}. Buys only coins listed for USD on Coinbase; no shorts at this account size.

- No US paper results yet (starts Jan 1 2027).
- Orders today: 0 (results/paper/orders/latest.csv)

The global version trades Binance perpetuals, which are not available to US residents; it is kept as a
research comparison only.

Funding for the current month is counted once Binance publishes the month's funding file.

## Hedged staked Ether (pretend $100)

Staked Ether held on Coinbase, the same amount shorted on Coinbase's US Ether future; rules frozen Dec 31 2026.
Today's read: future ETP-20DEC30-CDE, premium over spot -0.013%, published funding fields {"funding_interval": "3600s", "funding_rate": "-0.000003", "funding_time": "2027-01-02T10:00:00Z", "perpetual_details.funding_rate": "", "perpetual_details.funding_time": null}.
- Paper account: $99.44 after 2 days
- Funding used today: Coinbase's published rate

## Round 9's two stock edges (pretend $100 each)

Rules frozen Dec 31 2026: SPY or TLT for the last 4 trading days of each month (whichever is behind), and SPY for 20 days after the VIX closes at 30 or more; T-bills otherwise.
- Month-end pension rebalancing (SPY or TLT, last 4 days): holds T-bills next trading day; starts Jan 1 2027
- Buy fear: SPY 20 days after VIX closes at 30 or more: holds T-bills next trading day; starts Jan 1 2027

## Bitcoin and Ether trend with shorts on Coinbase US futures (pretend $100 each)

Started Jan 1 2027. Both were chosen after seeing 2026, so only what happens from here counts.
- Long above, short below the 50-day average, weekly (picked after seeing 2026): now BTC -50%, ETH -50%; paper account $103.51 after 1 days
- All 30 trend rules at once, long and short, daily: now BTC -18%, ETH -15%; paper account $100.76 after 1 days

## Trend plus Bitcoin option sales (pretend $100)

Started Jan 1 2027. The strongest strategy found so far. It passes the strict luck check on all years since 2011 but not on 2018-26 alone, so this account is the real test. It sells options without protection, which can lose a lot in a crash.
- Now: Bitcoin trend -18%, Ether trend -15% of the account; 2 option sets open.
- Trend plus option sales: $100.69 after 1 days
- Option sales alone: $99.92 after 1 days
- Round 18's account: 60% trend, sales on three days, far calls: $100.31 after 1 days
