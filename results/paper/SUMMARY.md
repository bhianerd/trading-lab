# Paper trading: monthly long-short momentum

Rules frozen on Dec 31 2026: {'lookback': 56, 'q': 0.1, 'rebalance': 'ME', 'side': 'long_short', 'btc_filter': True, 'universe': 100}.
Paper start: 2027-01-01 with $100. No real money, orders or accounts.
Last data day: 2026-12-29. Last rebalance decision: none yet.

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
Today's read: future ETP-20DEC30-CDE, premium over spot -0.698%, published funding fields {"funding_interval": "3600s", "funding_rate": "0.000011", "funding_time": "2026-12-31T22:00:00Z", "perpetual_details.funding_rate": "", "perpetual_details.funding_time": null}.
- Starts Jan 1 2027.

## Round 9's two stock edges (pretend $100 each)

Rules frozen Dec 31 2026: SPY or TLT for the last 4 trading days of each month (whichever is behind), and SPY for 20 days after the VIX closes at 30 or more; T-bills otherwise.
- Month-end pension rebalancing (SPY or TLT, last 4 days): holds T-bills next trading day; starts Jan 1 2027
- Buy fear: SPY 20 days after VIX closes at 30 or more: holds T-bills next trading day; starts Jan 1 2027
