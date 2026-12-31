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
