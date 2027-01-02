# Round 4 ideas from a second model (Codex)

Dec 31, 2026. Research only: no strategy here has been backtested, and no result below is a performance claim.

The Codex CLI (gpt-6.3-astra) read the round 1-3 reports and code read-only, critiqued the winners and proposed
ideas. Claude then checked the main claims and sent Codex one follow-up. Codex's text in parts 1 and 2 is unedited
apart from heading levels and its title. **Where it conflicts with "Checks by Claude", use the checks.**

## Checks by Claude

### What to test first

1. **Fix the backtest accounting, then rerun the momentum leader** (part 1, section 2.1).
2. **R1, exchange revenue surprise hedged against BTC** (part 2).
3. **Idea 3, CFTC institutional accumulation** (part 1).
4. **R3, ETF creation rotation** (part 2), only if a usable flow source turns up (see Data corrections).

Drop ideas 4 and 6. Don't spend trials on 1, 2 or 7 unless they are reworked. Codex itself expects 7, R4 and R5 to fail.

### How often each part 1 signal fires

Signal counts only, no returns computed. Rules as written, 2-day data lag, Jan 2018 onward (idea 4 from Oct 2022).
Coin Metrics signals run to May 2026, real yields and CFTC to Dec 2026. CFTC reports were assumed usable the Monday
after their report date; holiday and shutdown delays were not modeled.

| Idea | Entries | Verdict |
|---|---|---|
| 1 Exchange inventory | 6 | Too few to test |
| 2 Real-yield easing | 4 | Too few to test |
| 3 CFTC accumulation | 29 (28 completed) | Testable; clears its own minimum of 12 |
| 4 ETH supply contraction | 1 | Fails its own minimum of 6 |
| 5 Inventory rebalancing | not counted | Testable against an untouched 50/50 |
| 6 Miner recovery | 4 | Fails its own minimum of 8 |
| 7 ETH/BTC transaction ratio | 4 | Too few to test |
| 8 Selling-pressure absorption | not counted | Count first |

At these rates ideas 1, 2 and 7 would need decades to give the 12 episodes part 1 asks for.
Part 2 replaces that rule with a fixed 36-month evaluation.

### Code claims

These were read against the cited lines and hold:

- **Free daily rebalancing.** `_run_weights` holds target weights constant every day but charges only monthly changes.
  The size and direction of the effect are unknown. `lean/main.py` already holds real quantities, so LEAN is the first
  comparison: +58% against our +86% for 2022-24, but +159% against +162% for 2022 to date.
- **The random-portfolio test is not like for like.** Random portfolios rebalance at month end, pay flat 13 bps and no
  funding, and are compared with the day-1 leader, which pays funding and tiered slippage. Don't quote the 5.8% and
  1.6% figures until it is rerun.
- **Missing prices and funding become zero.** A delisted coin freezes until the next rebalance.
- **The round 2 "US spot" replay uses Binance perpetual prices**, with funding switched off.
- **Quarterly basis returns** subtract percentage changes instead of holding equal quantities.
- **`in_top_evolved` in round 2 is wrong.** It filters by signal before taking the top 20. Recounted: crowd_ls 20,
  taker_buy_sell 11, oi_change_7d 2. The 679 evolved rules are 598 distinct ones.

The other code claims were not checked independently.

### Data corrections

- **The Coin Metrics GitHub archive stops on May 23, 2026.** Use the keyless community API
  (`https://community-api.coinmetrics.io/v4/timeseries/asset-metrics`) for later data. It returned Dec 2026 values for
  every metric in ideas 1, 4, 6 and 7. Recent exchange-flow values are marked "flash", so they may be revised.
- **R1 has a better volume source.** Coinbase's own keyless candles
  (`https://api.exchange.coinbase.com/products/BTC-USD/candles`) measure Coinbase volume directly, which addresses
  Codex's main worry about using Kraken volume. Pick one source before computing returns.
- **Kraken's entry fees are confirmed** at 0.40% maker and 0.80% taker, above the repo's 0.25-0.60% range.
- **Costs weigh on R4 and R5.** At about 17 switches a year and 1.2% a switch, fees take roughly 20% a year.
- **R3's flow source blocks scripts.** Both Farside pages returned HTTP 403 to a plain scripted request. R3 is on hold
  until a free source that allows automated access is found.
- **R1 and R2 prices are available.** Yahoo's chart endpoint returned COIN and BITI daily data, and blockchain.info
  returned difficulty history. MARA was not checked.

## Part 1: Codex critique and first eight ideas

### 1. Bottom line

- **No current strategy qualifies for deployment.** The Binance momentum leader merits further investigation, but its implementation, statistical evidence and US accessibility each present independent problems.
- The strongest finding from this review is an accounting error. The monthly momentum backtest effectively rebalances positions daily while charging monthly transaction costs.
- The random-portfolio comparison is invalid as implemented. The reported 5.8% and 1.6% exceedance rates cannot establish statistical significance.
- Round 4 should spend its budget on eight distinct economic hypotheses, using executable US spot prices and a realistic $100 account. I expect most to fail.
- **2026 is spent.** Historical improvements can justify prospective paper testing. Only subsequently collected, untouched observations can provide clean confirmation.

### 2. Critique of current winners

#### 2.1 Monthly long-short momentum

The leader ranked 24th by training Sharpe, with a 0.96 training Sharpe, 0.17 validation Sharpe and 0.00 reported deflated probability (`results/SWEEP.md:52`). Its 2026 performance is interesting, particularly against falling BTC. The implementation needs substantial reconciliation.

**CONFIRMED — Free daily rebalancing.** `tradelab/sweep.py:156-166` forward-fills monthly target weights and multiplies them by daily returns. This restores target percentages every day regardless of price movements. Costs are charged only on changes between monthly targets. The same issue appears in `tradelab/strategies/multicoin.py:109-118` and `tradelab/round3.py:88-98`.

A short that doubles in price should become considerably more dangerous. Here its portfolio weight resets automatically.

**Test:** Maintain actual coin quantities, cash and marked equity between scheduled rebalances. Compare against a second implementation that genuinely trades back to target daily and charges every adjustment. Include margin breaches.

**CONFIRMED — Broken random comparison.** `tradelab/round2.py:44,187-190` creates month-end leader weights. `tradelab/round3.py:137-155` randomizes on those dates, excludes funding and charges flat 13-basis-point costs. Lines 216-220 compare those portfolios against the **day-1** leader, which pays funding and liquidity-dependent costs.

**Test:** Generate 10,000 permutations on identical dates using the identical accounting engine, funding, eligibility, gross exposure and costs. Add a second null matched by liquidity, volatility and BTC beta. Report Monte Carlo probabilities with the standard plus-one correction.

**CONFIRMED — Missing prices become zero returns.** `tradelab/sweep.py:159` converts missing returns to zero. `tradelab/data/binance.py:60-67,81-87` skips unavailable archives. A disappearing contract can effectively freeze until the next rebalance. Funding gaps are also zero-filled (`sweep.py:59`). HTTP 404 responses are cached indefinitely (`tradelab/data/http.py:38-43,58-61`).

**Test:** Produce an exception ledger for every held instrument with missing prices or funding. Obtain settlement prices for delistings. Stress unresolved exits at adverse 10%, 30% and 100% moves. Reject results dependent on unresolved observations.

**SUSPECTED — Historical universe contamination.** `tradelab/sweep.py:47-54` prefilters instruments using whether they ever entered the top 150 over the entire loaded period. The subsequent contemporaneous ranking and 60-observation requirement (`multicoin.py:43-62`) mitigate this for the top-100 leader. The prefilter alone does not prove lookahead.

**Test:** Reconstruct each rebalance using only archives available through that date. Compare membership with the full-panel implementation and reconcile discontinued and renamed symbols.

**CONFIRMED — Execution timing is optimistic.** Momentum skips the latest close, but liquidity eligibility and BTC scaling use that close (`multicoin.py:43-58,94-97`). The simulation effectively executes at the same close.

**Test:** Freeze signals after midnight UTC and execute using the following hour's prices. Repeat with a full-day delay as a robustness diagnostic.

**CONFIRMED — LEAN reconciliation remains incomplete.** `lean/main.py:83-96,103-125` applies funding to actual holdings and uses monthly `SetHoldings`. Training returns differ by 27.8 percentage points. The reported −38% LEAN drawdown occurred in 2025, while training drawdown was −19% (`results/lean/LEAN.md:5-8`).

**Test:** Reconcile daily holdings, fills, funding and equity from the first divergent date. Require agreement within one basis point per day on synthetic identical-fill inputs.

#### 2.2 BTC 200-day trend

**CONFIRMED — The headline 1× result uses perpetual futures.** `tradelab/sweep.py:129-139` selects perpetual closes and funding. `_single` charges eight basis points per side (`sweep.py:39,66-72`). This materially understates the proposed small-account spot costs.

**Test:** Replay the frozen 200-day rule on actual BTC/USD spot, with delayed execution and 25, 40 and 60 basis points per side. Report turnover, exposure, whipsaw losses and performance against an exposure-matched passive allocation.

**CONFIRMED — Threshold selection was extensive.** The trend grid contains 1,620 variants (`sweep.py:120-127`). A 43% training CAGR followed by −20% in 2025 provides weak support for continued parameter searching.

**Test:** Evaluate the frozen rule across independent historical regimes. Attribute profits to the five largest winning trades and report results excluding each individually.

#### 2.3 Basis and funding carry

**CONFIRMED — Quarterly basis accounting does not hold equal quantities.** `tradelab/round2.py:334-369` subtracts percentage returns on spot and futures, dividing by 1.25. A fixed-quantity hedge instead earns

\[
\Delta V=q[(S_t-S_{t-1})-(F_t-F_{t-1})].
\]

The existing calculation implicitly changes hedge quantities. It also substitutes the daily spot close for official expiry settlement.

**Test:** On synthetic prices with initial spot 100, future 105 and identical final settlement, verify gross profit of 5 per coin for every intermediate path. Then replay actual settlement timestamps, collateral and fees.

**CONFIRMED — Funding signs are correct.** Long perpetual exposure pays positive funding (`sweep.py:69-72,161-166`), and a spot-long/perpetual-short sleeve receives it (`tradelab/strategies/carry.py:40-46`). The low-funding factor correctly favors lower rates (`multicoin.py:74-83`). I found no sign reversal explaining its collapse.

**Test:** Assert equal and opposite funding P&L on fixed long and short quantities under positive and negative rates. Reconcile individual settlement timestamps against daily aggregates (`tradelab/data/universe.py:59-65`).

**CONFIRMED — US implementation economics are missing.** Round 2 uses eight basis points per leg and fixed collateral assumptions (`round2.py:43,334-341`). The best quarterly basis training CAGR was only 5.9% (`results/ROUND2.md:10`).

**Test:** Require actual US contract histories, executable spreads, whole contracts, overnight margin and collateral yield before reconsideration.

#### 2.4 Evolved ETH rules

**CONFIRMED — The US spot replay uses perpetual prices.** `tradelab/round2.py:168-173,606-610` switches funding off for `spot=True` while continuing to use `d["close"]`, the Binance perpetual panel.

**Test:** Substitute actual US ETH/USD prices. Inject deliberately divergent spot and perpetual series and assert the spot replay is unaffected by changes in perpetual execution prices.

**CONFIRMED — Candidate reporting is inconsistent.** `results/ROUND2.md:71-73` lists the same logical rule twice in different condition orders. The holdout table at lines 79-81 includes a different third rule. I verified that the saved candidate JSON agrees with the holdout CSV. Current canonicalization code exists at `round2.py:540-548`, so the Markdown appears stale.

Separately, `round2.py:520-531` filters by signal before taking the top 20, making `in_top_evolved` misleading. Recounting the saved results gives 20 global top-20 appearances for crowd positioning, 11 for taker flow and two for open-interest change. Removing repeated identical conditions reduces 679 evolved records to 598 distinct conjunctions.

**Test:** Canonicalize conditions as sets, hash actual position paths, and generate every report from one immutable candidate manifest. Rank globally before counting signal appearances.

**SUSPECTED — Signal publication leakage.** BTC derivatives metrics are aggregated through the full day and used without a publication lag (`tradelab/data/signals.py:35-61`, `round2.py:72-94`). Historical downloadable files may have become available later.

**Test:** Apply a 48-hour availability delay and preserve first-seen timestamps prospectively. Compare against revised historical files.

#### 2.5 Round 3 US versions

**CONFIRMED — Synthetic US futures history.** `tradelab/round3.py:37-38,63-98` backfills a later US product list onto Binance prices and funding. Coinbase announced its US perpetual-style launch for July 2025, with hourly funding accrual and twice-daily settlement. The simulated 2022–24 contracts therefore lack equivalent US execution history. [Coinbase launch announcement](https://www.coinbase.com/blog/coming-july-21-us-perpetual-style-futures).

Round 2 additionally applies today's Coinbase spot listings retrospectively (`tradelab/us.py:27-41`) and uses Binance perpetual returns (`us.py:63-69`).

**Test:** Require dated product eligibility and venue-specific prices. Label prelaunch simulations as economic proxies and exclude them from executable evidence.

**CONFIRMED — Fractional futures and optimistic cash.** Round 3 assumes continuous weights, 25% margin and interest on remaining cash (`round3.py:49-60,83-85`). Contract rounding exists only in separate paper-order code (`us.py:83-110`). Cash uses the DTB3 discount quote divided by 360, while selection compares CAGR against a fixed 4.5% (`round3.py:194`, `sweep.py:34`).

**Test:** Simulate integer contracts, actual margin schedules and zero yield on inaccessible collateral. Use a matched daily Treasury benchmark.

**CONFIRMED — Statistical interpretation is too strong.** `sweep.py:391-397` uses an independent-trial approximation. `round3.py:189-192` combines 3,768 trials with Sharpe dispersion estimated from only 35 new variants. The reported deflated probability is an approximation under assumptions, not a posterior probability of a real edge.

**Test:** Bootstrap joint daily strategy returns in time blocks and repeat the full selection procedure inside each resample.

### 3. Round 4 ideas

#### Execution specification shared by all eight ideas

Use **Kraken Pro US BTC/USD or ETH/USD spot**, subject to residency and product eligibility. Kraken currently excludes Maine and New York. Individual eligibility remains unverified. [US availability](https://support.kraken.com/articles/quick-start-for-clients-in-the-united-states).

- **Minimum research account:** $100 for each idea. Fractional spot only. Published order minimums are 0.00006 BTC and 0.002 ETH. Check current `ordermin`, `costmin` and precision before every simulated order. Skip undersized adjustments. [Minimums](https://support.kraken.com/articles/360001389303-overview-of-cryptocurrency-minimums) and [public pair metadata](https://docs.kraken.com/api-reference/market-data/get-tradable-asset-pairs).
- **Execution:** Unless specified otherwise, evaluate at 00:05 UTC on the first day of each month using completed observations. Target 98% of equity when invested, otherwise USD. Hold actual units between decisions. No leverage, borrowing or interest on exchange cash.
- **Costs:** Kraken's published entry tier currently shows 0.40% maker and 0.80% taker. Model post-only orders at 0.40%, stress at 0.60%, and show 0.25% solely as an optimistic sensitivity. Report a separate 0.80% taker replay plus five basis points slippage. [Fee schedule](https://www.kraken.com/pro/fees).
- **Passive fills:** Place simulated buys 10 basis points below the last completed minute close, sells 10 above. Require a subsequent minute to trade through the limit by another five basis points. Cancel after 24 hours and retry daily for three attempts. Otherwise retain existing holdings until the next signal. No assumed fills on touches.
- **Data:** Kraken's [downloadable OHLCVT histories](https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data), [Coin Metrics free daily archives](https://github.com/coinmetrics/data), FRED and CFTC. All proposed sources are public and keyless. Delay daily external observations by two full calendar days unless a later actual publication time applies. Require complete lookbacks.

Each idea has **one fixed variant**. Kill criteria supplement the common protocol below.

#### 1. BTC exchange inventory depletion

**Hypothesis:** Sustained withdrawals reduce immediately saleable inventory. Impatient sellers and buyers requiring immediate liquidity pay the potential premium.

**Venue/minimum:** Kraken BTC/USD, $100. Common costs.

**Data:** Coin Metrics BTC `FlowOutExNtv`, `FlowInExNtv`, `SplyExNtv`.

**Rule:** Calculate 30-day cumulative net withdrawals divided by exchange supply 30 days earlier. Enter above 2%. Exit at or below zero. Maintain the previous state between thresholds.

**Failure:** Custody migration and address reclassification can mimic accumulation.

**Kill:** Reject if a single observation contributes over half of aggregate positive entry-window withdrawals, or if prospective first-seen data reverse over 10% of historical signal classifications.

#### 2. BTC real-yield easing

**Hypothesis:** Falling real discount rates encourage investors to accept speculative duration risk. Risk-averse sellers supply that exposure.

**Venue/minimum:** Kraken BTC/USD, $100. Common costs.

**Data:** FRED [DFII10](https://fred.stlouisfed.org/series/DFII10), the ten-year inflation-indexed Treasury yield.

**Rule:** Compute the change over 63 published observations. Enter when real yields fall at least 0.40 percentage points. Exit when the change reaches zero or becomes positive.

**Failure:** Recession-driven easing can coincide with liquidation. Round 2 tested nominal ten-year changes, which makes this a related but economically distinct hypothesis.

**Kill:** Reject if performance excluding the strongest individual easing episode fails to beat Treasury cash.

#### 3. CFTC institutional accumulation

**Hypothesis:** Institutional allocation programs execute gradually. Liquidity providers and early sellers may concede subsequent appreciation.

**Venue/minimum:** Kraken BTC/USD, $100. Common costs. Futures positioning is a signal only.

**Data:** [CFTC historical Traders in Financial Futures reports](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm), futures-only CME Bitcoin, code 133741.

**Rule:** For each report calculate `(asset-manager longs − shorts) / total open interest`. Enter when its four-report change exceeds five percentage points. Exit when the change is nonpositive. Evaluate every Monday using only actually released reports.

**Failure:** Changes may represent hedging or category migration. Publication delays matter.

**Kill:** Reject if fewer than 12 independent completed episodes exist across development history, or if eliminating the largest episode removes all excess return.

#### 4. ETH supply contraction

**Hypothesis:** Persistent net supply contraction reflects network demand and reduced dilution. Buyers anticipating future scarcity may pay holders.

**Venue/minimum:** Kraken ETH/USD, $100. Common costs.

**Data:** Coin Metrics ETH `SplyCur`.

**Rule:** Begin after 1 October 2022. Calculate 60-day supply growth. Enter below −0.05%. Exit above +0.05%. Hold state inside the band.

**Failure:** Changes in transaction economics can permanently alter the relationship. Expect a small effective sample.

**Kill:** Reject if fewer than six completed development episodes exist or if the signal stays continuously invested or flat for more than 80% of observations.

#### 5. BTC inventory rebalancing

**Hypothesis:** Repeated price oscillations allow a patient inventory holder to transact against directional demand. This deliberately tests a portfolio-management effect without predicting returns.

**Venue/minimum:** Kraken BTC/USD, $100. Common costs.

**Data:** Kraken daily and minute candles.

**Rule:** Begin 50% BTC and 50% USD. Check weekly on Monday. Restore 50% only when BTC weight falls below 35% or exceeds 65%. Otherwise do nothing.

**Failure:** Persistent trends favor passive holding. Cash drag and fees consume rebalancing gains.

**Kill:** Reject unless terminal wealth exceeds an untouched initial 50/50 allocation after costs and maximum drawdown is no worse.

#### 6. BTC miner recovery

**Hypothesis:** Miner shutdowns can create forced selling. A subsequent recovery in mining activity may identify exhaustion of distressed inventory.

**Venue/minimum:** Kraken BTC/USD, $100. Common costs.

**Data:** Coin Metrics BTC `HashRate`.

**Rule:** Check weekly. Arm after the 14-day average hash rate falls below 90% of its 60-day average. Enter on the first subsequent crossing above the 60-day average. Hold 90 calendar days. Reset after exit.

**Failure:** Difficulty changes, weather and hardware upgrades create unrelated fluctuations. Likely underpowered.

**Kill:** Reject if fewer than eight independent entries exist in development history or median net trade return is nonpositive.

#### 7. ETH relative network utilization

**Hypothesis:** Persistent transaction activity shifting toward Ethereum may precede relative demand for ETH. Investors reacting slowly to changing network usage provide the potential return.

**Venue/minimum:** Kraken ETH/USD, $100. Common costs.

**Data:** Coin Metrics BTC and ETH `TxCnt`.

**Rule:** Divide trailing 28-day ETH transaction count by trailing 28-day BTC transaction count. Enter ETH when this ratio exceeds 115% of its trailing 365-day median. Exit below the median.

**Failure:** Layer-two migration or spam may disconnect transaction counts from economic value. I expect this one to fail.

**Kill:** Reject if excess performance disappears after excluding the single strongest calendar quarter, or if ETH buy-and-hold at matched average exposure wins.

#### 8. BTC selling-pressure absorption

**Hypothesis:** Heavy selling volume with little lasting price impact may reveal deep resting demand. Forced sellers pay for immediate execution.

**Venue/minimum:** Kraken BTC/USD, $100. Common costs.

**Data:** Kraken hourly OHLCVT.

**Rule:** At each daily decision, identify the previous day's negative-return hours. Require their combined USD volume, approximated by close times base volume, to exceed twice the trailing 60-day median daily negative-hour volume. Require the daily close to be in the upper quarter of its high-low range and the daily return between −2% and +2%. Enter for 14 days. Ignore overlapping signals.

**Failure:** Candle direction is a weak proxy for aggressor flow. Fees and adverse selection are likely fatal.

**Kill:** Reject if median gross trade return is below 1.2%, or if delayed execution by one day eliminates positive net performance.

#### Why no futures idea makes the shortlist

Coinbase's [official US contract specifications](https://help.coinbase.com/en/derivatives/perpetual-style-futures/contract-specifications) establish these whole-contract sizes.

| Contract | Minimum quantity | Illustrative price | One contract | Account for 25% target weight |
|---|---:|---:|---:|---:|
| BIP | 0.01 BTC | $100,000 | $1,000 | $4,000 |
| ETP | 0.10 ETH | $3,000 | $300 | $1,200 |
| SLP | 5 SOL | $150 | $750 | $3,000 |
| XPP | 500 XRP | $2 | $1,000 | $4,000 |

These are illustrative sizing calculations, not current quotes or broker minimums. A matched spot/short hedge also requires spot capital plus separate futures collateral and reserves.

For a future dated-contract investigation, [Optimus publishes](https://optimusfutures.com/nano-bitcoin-futures.php) a nano BTC **BIT** example totaling $0.46 per contract per side across commission, exchange, clearing and regulatory charges. Add at least one tick of slippage each way and model rolls. This is a different contract from BIP. Exact current Coinbase retail perpetual-style fees and overnight margin remain unverified. Do not substitute the repository's blanket five-basis-point assumption.

### 4. Round 4 test protocol

#### Evidence and budget

Treat all observations through 31 December 2026 as development data, including previously unexamined signals. The existing LEAN comparison ends November 2026. December can extend diagnostics without restoring a clean holdout.

- **Eight new strategy trials**, bringing the nominal cumulative count to 3,776.
- One frozen specification per idea. No threshold tuning, replacement signals or alternative holding periods.
- Cost scenarios, null simulations and implementation checks are mandatory diagnostics and cannot be selected as winning variants.
- Register the rules, data sources, timestamps, benchmark, software revision and candidate manifest before computing results.

Use the earliest reliable common history for each strategy. Report 2018–21, 2022–24, 2025 and 2026 separately wherever available. Missing history stays missing.

#### Benchmarks and pass criteria

Use a daily cash hurdle based on lagged [DGS3MO](https://fred.stlouisfed.org/series/DGS3MO), quoted on an investment basis. Convert to daily accrual using a documented day-count convention. Exchange cash earns zero in the primary simulation.

Also compare against passive BTC or ETH with the strategy's average invested fraction and the remainder in USD. This is a retrospective attribution benchmark. For idea 5, use its specified initial 50/50 comparator.

A candidate enters prospective paper testing only if it satisfies **all** development gates.

1. Annualized net return exceeds the Treasury hurdle by at least three percentage points at 0.60% per side.
2. Positive cumulative excess return against the exposure-matched benchmark.
3. Maximum drawdown no greater than 30%.
4. Positive net Treasury excess in at least two of the three periods 2022–24, 2025 and 2026, subject to complete availability.
5. Positive cumulative Treasury excess under delayed execution and the separate 0.80% taker simulation.
6. No unresolved execution, data-availability or strategy-specific kill condition.

#### Clean confirmation

Freeze qualifying candidates before prospective collection begins. Start no earlier than 1 January 2027. Record immutable first-seen data, simulated orders, fills and positions. No researcher-directed parameter changes.

Evaluate once after **36 complete months**, extending without interim selection until at least 12 independent completed investment episodes exist for each timing strategy. Require at least 12 completed rebalances for idea 5.

Use 10,000 joint stationary-bootstrap resamples with mean block length 30 days. Test mean net daily excess over Treasury against zero using centered returns. Apply Holm correction across all eight registered hypotheses at familywise 5%. Require the economic return and drawdown gates again.

If evidence remains insufficient, classify the result as **inconclusive**. A three-year prospective sample may still have little power to distinguish modest genuine returns from noise.

### 5. What not to test again

- **More moving-average, momentum or leverage grids.** The existing search already provides substantial evidence of parameter instability.
- **Additional genetic searches over the same signals.** Repeated conjunctions and correlated trials offer little new information.
- **Low-funding variants with reversed signs.** The existing funding accounting direction is correct. Explain the −59% collapse before designing another factor.
- **Historical US futures portfolios synthesized from Binance.** They cannot establish venue-specific profitability.
- **Thin carry spreads at $100.** Whole-contract sizing, execution and collateral dominate the plausible edge.
- **Kalshi favorite thresholds or simple BTC probability models.** Revisit only with a new source of predictive information and executable historical order-book data.

### 6. Suggested order of work

1. **Rebuild and reconcile the momentum accounting.** Implement fixed quantities, settlement handling and identical random comparisons. Establish how much of the leader survives.
2. **Test BTC exchange inventory depletion.** Audit historical revisions and missing flow observations before calculating investment returns.
3. **Test BTC real-yield easing.** It has a comparatively straightforward publication schedule, inexpensive implementation and a distinct macroeconomic hypothesis.

Stop early if the implementation audit cannot produce reliable execution histories. A better backtester is the most valuable potential outcome of this round.

### 7. Sources

All external sources accessed **31 December 2026**. Venue rules and fees can change.

| Source | Use |
|---|---|
| [Kraken US availability](https://support.kraken.com/articles/quick-start-for-clients-in-the-united-states) · [Geographic restrictions](https://support.kraken.com/articles/where-is-kraken-licensed-or-regulated) | US retail eligibility |
| [Kraken Pro fees](https://www.kraken.com/pro/fees) · [Post-only orders](https://support.kraken.com/articles/how-to-set-prices-for-limit-orders-on-kraken-pro) | Execution assumptions |
| [Kraken trade minimums](https://support.kraken.com/articles/360001389303-overview-of-cryptocurrency-minimums) · [AssetPairs](https://docs.kraken.com/api-reference/market-data/get-tradable-asset-pairs) | Account sizing and order precision |
| [Kraken OHLCVT downloads](https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data) · [Public WebSocket](https://docs.kraken.com/exchange/guides/websockets/introduction) | Historical and prospective market data |
| [Coinbase US perpetual-style launch](https://www.coinbase.com/blog/coming-july-21-us-perpetual-style-futures) · [Contract specifications](https://help.coinbase.com/en/derivatives/perpetual-style-futures/contract-specifications) | Product dates, funding and contract multipliers |
| [Optimus nano Bitcoin futures](https://optimusfutures.com/nano-bitcoin-futures.php) | Dated futures fee example |
| [Coin Metrics archives](https://github.com/coinmetrics/data) · [BTC CSV](https://raw.githubusercontent.com/coinmetrics/data/master/csv/btc.csv) · [ETH CSV](https://raw.githubusercontent.com/coinmetrics/data/master/csv/eth.csv) | Public blockchain metrics and verified column names |
| [CFTC COT methodology](https://www.cftc.gov/MarketReports/CommitmentsofTraders/index.htm) · [Historical files](https://www.cftc.gov/MarketReports/CommitmentsofTraders/HistoricalCompressed/index.htm) | Institutional positions and release timing |
| [FRED DFII10](https://fred.stlouisfed.org/series/DFII10) · [DTB3](https://fred.stlouisfed.org/series/DTB3) · [DGS3MO](https://fred.stlouisfed.org/series/DGS3MO) | Real yields and Treasury benchmark conventions |

Repository findings come from the requested source files, saved reports, candidate manifests, CSV results and `lean/main.py`. Round 4 strategies are proposed hypotheses. No Round 4 performance results were generated, no repository files were edited, and no accounts or trading credentials were used.

## Part 2: Codex replacement ideas

Codex was given the entry counts above and asked for ideas with enough independent bets.

### R1. Exchange revenue surprise, BTC-hedged

**Why and who pays.** Exchanges monetize trading activity regardless of direction. Equity investors extrapolating Bitcoin prices may underestimate transaction revenue during unusually busy periods.

**Venue/minimum.** Fidelity cash brokerage, long Coinbase (COIN) and inverse Bitcoin ETF (BITI). Target $100. Fidelity generally permits [$1 fractional orders](https://www.fidelity.com/trading/fractional-shares) with [$0 online commissions](https://www.fidelity.com/trading/commissions-margin). Specific BITI fractional eligibility and account restrictions are unverified. Otherwise require whole shares in the prescribed proportions.

**Data.** [Kraken hourly archives](https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data), [COIN](https://chartexchange.com/symbol/nasdaq-coin/historical), [BITI](https://chartexchange.com/symbol/nyse-biti/historical/). [BITI launched June 2022](https://www.proshares.com/our-etfs/leveraged-and-inverse/BITI).

**Rule.** Every Monday, compare combined BTC/USD and ETH/USD seven-day dollar volume against the median of the preceding eight nonoverlapping weeks. Above median, buy COIN and BITI, otherwise hold cash. Estimate COIN's BTC beta from 60 preceding synchronized daily returns, clipped to 0–3. Allocate equity in proportions `1:beta`. Exit Friday close.

**Sample/economics.** Approximately 220 decisions after warm-up, 110 anticipated active weeks, perhaps 50–80 independent bets. Approximately 52× annual traded notional. Break-even 20 bp per portfolio round trip assuming 10 bp per side.

**Failure/kill.** Kraken volume poorly represents Coinbase revenue. Reject if net excess disappears controlling for Nasdaq returns or realized absolute BTC beta exceeds 0.20.

### R2. Mining competition relief, BTC-hedged

**Why and who pays.** Lower-than-usual difficulty growth improves expected production per unit of mining capacity. Investors focused on BTC prices may underreact to changing competitive economics.

**Venue/minimum.** Fidelity, MARA plus BITI. Same fractional and account qualifications as R1.

**Data.** [Bitcoin difficulty history](https://www.blockchain.com/explorer/charts/difficulty?timespan=all), [MARA prices](https://chartexchange.com/symbol/nasdaq-mara/historical), BITI above.

**Rule.** At every difficulty adjustment, calculate percentage difficulty change. If below the median of the preceding six adjustments, enter MARA plus BITI using R1's beta sizing at the first regular-session open following 48 hours. Exit at the tenth trading-session close. Ignore overlapping entries.

**Sample/economics.** Approximately 118 adjustments since BITI inception, 50–60 anticipated completed trades, perhaps 30–45 independent bets. Approximately 24× annual turnover. Break-even 30 bp round trip at 15 bp per side.

**Failure/kill.** Difficulty relief accompanies industry distress, dilution or collapsing hash economics. Reject if fewer than 30 completed episodes, absolute BTC beta exceeds 0.20, or removing the three best episodes eliminates net excess.

This differs from miner recovery in both the economic exposure and the observable event.

### R3. ETF creation demand rotation

**Why and who pays.** Persistent brokerage allocation programs can generate multiday creation demand. Early liquidity suppliers may surrender subsequent appreciation.

**Venue/minimum.** Fidelity IBIT or ETHA, $100 target, generally $1 fractional minimum subject to eligibility. Otherwise one share of the selected ETF.

**Data.** Farside [Bitcoin flows](https://farside.co.uk/btc/) and [Ethereum flows](https://farside.co.uk/eth/), [IBIT prices](https://chartexchange.com/symbol/nasdaq-ibit/historical), [ETHA prices](https://chartexchange.com/symbol/nasdaq-etha/historical/).

**Rule.** Starting after ETHA's July 2024 launch and 20 sessions of history, every Monday rank IBIT and ETHA by five-session net creations divided by preceding 20-session dollar trading volume. Buy the higher ratio at the open, even if both negative. Hold until the following Monday. Trade only when selection changes.

**Sample/economics.** Approximately 122 decisions, potentially 40–65 switches and 35–55 independent allocations. Approximately 40× annual turnover. Break-even 10 bp per switch at five bp per side.

**Failure/kill.** Published flows reflect completed demand or arbitrage. Reject unless net wealth beats a passive initial equal-dollar allocation and excess survives an additional trading-day publication delay.

### R4. Large-ticket participation rotation

**Why and who pays.** Large execution programs split purchases over multiple days. Rising typical transaction size may identify institutional participation before orders finish.

**Venue/minimum.** Kraken Pro US, $100 target. [Published minimums](https://support.kraken.com/articles/360001389303-overview-of-cryptocurrency-minimums) are 0.00006 BTC, 0.002 ETH, 0.08 LTC and 0.018 BCH respectively. Required capital equals the largest selected minimum's dollar value plus fees.

**Data.** [Kraken OHLCVT](https://support.kraken.com/articles/360047124832-downloadable-historical-ohlcvt-open-high-low-close-volume-trades-data), including trade counts.

**Rule.** Every second Monday beginning January 2018, calculate each asset's seven-day USD volume divided by trade count, relative to the corresponding preceding 56-day average ticket. Hold the highest ratio in USD spot. Require complete histories. Retain unchanged winners.

**Sample/economics.** Approximately 230 decisions, 130–170 anticipated switches, perhaps 80–120 independent bets. Approximately 34× annual turnover. Break-even 80 bp per switch at maker rates, 120 bp stressed.

**Failure/kill.** Trade fragmentation and exchange reporting changes dominate investor identity. Reject if relative performance disappears after removing the strongest coin or fails against equal-weight buy-and-hold.

### R5. Geographic demand migration

**Why and who pays.** Regional investor allocations can propagate asynchronously across exchanges and currencies. Slower regional participants potentially pay early holders.

**Venue/minimum.** Same Kraken USD instruments and minimums as R4. EUR markets supply signals only.

**Data.** Same Kraken archive, using matched USD and EUR base-asset volumes. Historical completeness of every EUR pair is unverified.

**Rule.** Every second Monday from January 2018, calculate each asset's seven-day USD share of combined USD and EUR base volume minus its preceding 56-day share. Hold the asset with the largest increase. Require all eight markets and complete lookbacks. No price-return input.

**Sample/economics.** Approximately 230 possible decisions, 140–180 anticipated switches, perhaps 80–120 independent bets. Approximately 36× annual turnover. Break-even 80 bp maker, 120 bp stressed per switch.

**Failure/kill.** Currency choice reflects banking access or market-maker routing. Reject if fewer than 100 eligible decisions or positive relative performance depends on one calendar year.

### Common implementation and skepticism

All counts are **planning estimates, not measured signals or returns**. Independent-bet estimates explicitly discount clustering but remain unverified. Count actual exposures before computing performance.

Apply the original 48-hour external-data lag, actual quantities and passive-fill protocol. Kraken's [fees](https://www.kraken.com/pro/fees) imply 50/80/120 bp round trips at 25/40/60 bp per side, and 170 bp including assumed taker slippage. Check [US eligibility](https://support.kraken.com/articles/quick-start-for-clients-in-the-united-states). Brokerage friction assumptions require validation. Include [BITI distributions](https://www.proshares.com/resources/distributions/dividends-in-proshares-crypto-funds-and-OILK), splits and daily-reset tracking effects. Public price tables exist, but complete keyless historical extraction and corporate-action reconciliation remain unverified.

R1 and R2 target BTC independence. Neither earns that designation until measured. R3–R5 retain directional exposure.

I expect **R4 and R5 to fail on costs**, R2 on company-specific financing risk, and probably R3 on publication latency. R1 is my strongest replacement.

### Revised first three tests

1. **R1** — distinct revenue mechanism, inexpensive hedge, adequate decision frequency.
2. **R3** — directly observable demand and low switching costs.
3. **Original idea 3, CFTC accumulation** — 29 observed entries justify retaining it, although completed episodes and publication dates still need reconciliation.

### One protocol change

Replace the universal 12-episode confirmation requirement with **one fixed 36-month prospective evaluation of nonoverlapping weekly portfolio excess returns**, including inactive weeks. Retain joint block bootstrap, Holm correction and economic gates. Require at least 30 active weeks and report effective sample size. Sparse strategies remain inconclusive.

This makes confirmation schedulable without pretending repeated observations of one prolonged position are independent bets.
