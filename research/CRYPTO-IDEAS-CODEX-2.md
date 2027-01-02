# Crypto ideas from Codex, round 2, with checks

Two Codex runs (GPT-6.3 Astra, read-only, on an existing ChatGPT plan, no paid API), 31 December 2026, against main at `e13d172`. The checks in this first section are Claude's. Codex's text follows in Parts 1 and 2, unedited apart from heading levels and math formatting.

**Nothing here is a proven 20% strategy, and nothing was backtested.** No exchange sign-ins, no orders.

## Result

- Codex's first report had 8 ideas. Public data knocked out four before any backtest, and Codex then dropped all 8.
- It offered 4 replacements (A to D). Its base cases are 3% to 11% a year and its upside cases 24% to 31%. All of those are assumptions.
- Checking idea D turned up something neither report had: **a fixed funding payment of about 11% a year to shorts on Bitnomial**, the exchange behind Kraken's US perpetual futures. It is written up as idea E below. A realistic ceiling looks like about 15% a year, not 20%.

**Suggested order**

1. Re-run the +34% Binance momentum result with real position sizes (see "Problems in our own tests").
2. Measure idea E for 30 days by logging public data.
3. Idea B (chain fees): its data exists, so it can be tested now.
4. Idea A (Strategy's share sales): first count how many separate episodes there have been.

## Idea E (Claude's addition): collect Bitnomial's fixed funding

**What was measured** (public endpoints, no account)

- Funding history for 16 coins, 17 May to 31 December 2026 (TRX from 24 July), 685 eight-hour intervals per coin. The rate was exactly 0.01% in 99% to 100% of intervals for every coin. That is 10.95% a year, paid by longs to shorts. Bitcoin had 2 exceptions, Ether none, Solana 3.
- The small contracts listed on 4 September 2026 show the same rate in the five checked (BTC, ETH, SOL, ADA, DOT).
- Source: `https://bitnomial.com/exchange/api/v1/funding-rates/?product_id={id}&begin_time={UTC}&limit=100&order=asc`. Ids: 5614 BTC, 5608 ETH, 5609 SOL, 6687 small BTC, 6682 small ETH, 6683 small SOL. Codex's URL with `/prod/` returns 404.

**Why it probably happens.** [Bitnomial's formula](https://bitnomial.com/exchange/docs/market-operations/settlements/digital-asset-perpetual-pricing/) adds a fixed 0.01% to a premium measured from the average price of the *whole* order book. The whole-book bid average normally sits below spot and the ask average above it, so the premium comes out as zero and only the fixed 0.01% is left. This is my reading of the formula, not something Bitnomial states.

**Who pays.** People who hold long positions there and do not compare funding across venues.

**How it differs from what was tested.** Rounds 4 and 5 hedged spot Ether with *Coinbase* futures, using funding estimated from prices. This uses a different venue with a published funding history.

**The trade.** Short a coin on Bitnomial through Kraken and hold the same amount long, either as spot or as a Coinbase perpetual when its funding is well below 11%.

| Version | Arithmetic | Per year |
|---|---|---:|
| Spot Bitcoin long, 30% extra cash as margin | 10.95% / 1.3 | about 8% |
| Staked Ether long, 30% extra cash as margin | (10.95% + about 2% staking) / 1.3 | about 10% |
| Coinbase perpetual long, 1.3x position, 5.5 points net | 1.3 x 5.5% | about 7% |
| Coinbase perpetual long, 1.4x position, zero Coinbase funding | 1.4 x 10.95% | about 15% |

These are before fees and spreads. The 5.5 points uses the repo's *estimate* of Coinbase Bitcoin funding in 2026, backed out of `results/dashboard/hedged_2026.json`. Coinbase lists overnight margin of 24% (long) and 30% (short) on Ether, so a position much above 1.4x leaves almost no cushion on either side.

One snapshot of Coinbase's published hourly rate, annualized: BTC 6%, ETH 0%, SOL -3%, XRP 4%, AAVE 1%, ADA 25%, XLM 26%, HBAR 27%. It moves a lot: Ether was about 10% two and a half hours earlier.

**What could break it**

- **Size.** Open interest is small: about $0.64M in small BTC contracts, $0.29M in small ETH and $0.22M in small SOL. Best quotes were often one contract.
- **Fees on small contracts.** Kraken charges $0.0113 per contract per side. If that applied to the small contracts it would be 0.7% a side on 0.001 ETH and 0.23% on 0.0001 BTC. On the standard contracts it is negligible.
- **Access.** Kraken's page lists the 16 standard contracts at launch. I could not confirm that a retail account gets the small ones.
- **Standard contracts are mispriced and barely trade.** In a five-minute sample, standard BTC sat about 0.8% above Coinbase and standard ETH about 1% below. That helps a BTC short and hurts an ETH short.
- **Liquidation.** The two sides are at different firms, so a fast rally can liquidate the short while the gain sits elsewhere. Kraken takes only US dollars as collateral.
- **Rule change.** Bitnomial could change the formula at any time.

**Rule to freeze before testing.** Log every 8 hours for 30 days: Bitnomial funding, Coinbase published funding, and best bid and ask on both, for BTC, ETH and SOL. Kill the idea if (1) Bitnomial's average falls below 8% a year, (2) funding received minus funding paid minus fees and spread is under T-bills plus 3 points a year, (3) the price gap between venues moves more than 1.5% in any week, or (4) Kraken does not offer a contract that trades daily with a round-trip fee under 0.3%.

**This also matters for the long-short tests now running.** On Bitnomial, longs pay about 11% a year and shorts receive it. A balanced long-short book nets to about zero, but a Bitcoin and Ether trend rule pays 11% when long and earns it when short. `results/FRIEND.md` counts no funding at all.

## Cheap checks on Codex's four replacements

| Idea | Check | Result |
|---|---|---|
| A. Strategy sells shares to buy back preferred stock | Count of episodes | Codex's table gives 7 qualifying weeks in only 2 runs. SEC filing pages block scripts, so I could not confirm the amounts. Too few episodes to judge yet. |
| B. Rank coins by growth in network fees | Is the free data there? | **Yes.** All 6 chains respond at `api.llama.fi/summary/fees/{slug}`, updated to 29 or 30 December. Starts: Bitcoin 2011, Ethereum 2015, Cardano 2018, Solana 2021, Avalanche November 2022, Bitcoin Cash only May 2025. Needs about $3,200 for one standard ETH contract at 25%, less if the small contracts are available. |
| C. Buy Ether after Aave liquidation waves | Count of events | **Not measured.** Every free Ethereum node tried blocked, limited or rate-limited history queries. Codex's suggested node returns 403 for old data. |
| D. Price gaps between US venues | Live gaps, 20 readings over about 5 minutes | No reading reached the 1.4% entry. Small BTC, ETH and SOL contracts stayed within about 0.1% of Coinbase. Standard BTC and ETH showed standing gaps of 0.8% to 1% that did not close. |

## Why the first eight were dropped

| Idea | Measurement |
|---|---|
| Strategy's STRC preferred | Using Codex's own inputs (0.4 x Bitcoin value plus cash), coverage is 0.92 counting all preferred stock and 1.12 counting only senior and equal claims. Its rule needs 1.25. Base case 9.7%. |
| USDG below $1 on Kraken | Free conversion and fees confirmed. The price touched the trigger on 68 of 721 days, but only 11 in 2026. |
| Better Solana validators | The best gain is about 0.3 points a year. Its own pass mark is 0.75. |
| Discounted cbETH | Largest dip since May 2023 was 0.67% against its 61-day median, on daily closes. Its rule needs 4%. |
| IBIT straddles | One costs roughly $500, so the 15% cap needs about $3,400. No free history of option quotes. |
| Small-holder tender offers | Needs about nine offers a year to reach 20%. Only one past example found. |
| Lending crypto stocks | MARA's borrow fee was 0.00% in every late-December reading. About 15% is needed. |
| Three-way spot arbitrage | Codex's own base case is zero. |

## Problems in our own tests

I read the cited code for each of these and it matches. I did not measure how much any of them changes a result.

1. **The +34% Binance momentum result resets every position to its target size daily, without charging for those trades** (`tradelab/sweep.py:156-166`). The paper account does the same (`tradelab/paper.py:93-105`). `tradelab/friend.py:64-86` already handles this properly. Treat the 34% as unconfirmed until it is re-run.
2. **The "1.6% of random portfolios did better" check is not like for like.** Random portfolios skip funding and pay a flat 0.13%, and they are compared with the day-1 version, not the month-end original (`tradelab/round3.py:110-155,216-220`).
3. **Funding is missing from the US futures results** (`tradelab/friend.py`), including the +50% Bitcoin and Ether trend result.
4. **The VIX rule buys SPY at the same close that triggers it** (`tradelab/round9.py:261-269`), and VIX settles after stocks close. The live paper version reuses that code.
5. **Round 6 says trades fill at the next close but counts returns one day early** (`tradelab/round6.py:202-209`). The delayed column in `results/ROUND6.md` already shows the effect, for example 26.1% falling to 21.8% for miner recovery.
6. **The paper account shows zero funding for the current month** until the monthly file arrives (`tradelab/paper.py:60-80`).
7. **The tests can rarely confirm a real edge.** A true 20% a year with 40% volatility has about a 1 in 4 chance of passing a standard test after 5 years. Failing is often "not enough evidence", not "no edge".

## The other session's claims

| Claim | Verdict |
|---|---|
| Binance long-short made about 34% in 2026 | Matches `results/SWEEP.md` (34.1%), subject to problem 1. |
| About 27 coins shortable from the US | Plausible. Coinbase lists 24 including gold, and Bitnomial adds XTZ and TRX. Kalshi adds UNI, VVV and WLD. |
| Bitcoin trend about 27% a year, then flat | 2022-24 and 2025 match the monthly version (27.6%, then -3.0%). No matching 2026 figure was found for that exact rule. |
| Bitcoin and Ether trend with shorts, +50% in 2025 and 2026 | Matches `results/FRIEND.md`, using spot prices with no funding. |

## Not checked

Codex's probabilities and return scenarios, SEC filing amounts, Coinbase help pages, Kraken's margin requirement for these contracts, whether Kraken credits funding exactly as Bitnomial publishes it, and taxes. Pages at SEC, Coinbase Help, Strategy, Fidelity and OCC refused scripts; Nasdaq and FRED did not respond. The repo's tests were not run because only this file was added.

---

## Part 1: Codex's revised report (ideas A to D)

### Trading Lab — Round 10 reconsidered

**31 December 2026 · US retail crypto · Read-only research**

#### 1. Executive judgment

I would drop all eight original proposals from the search for a 20% annual return. Two remain interesting as investment or financing questions outside that search.

Your measurements expose the principal weakness of my previous report. I assigned hypothetical frequencies to opportunities before establishing whether the underlying events occurred often enough. In several cases, the gap between the assumed and observed opportunity set was enormous.

I found four replacements worth distinguishing from the previous work. Three warrant research. The fourth warrants a relatively inexpensive examination of market data availability and executable spreads before any strategy development.

| Replacement | Economic mechanism | What is actually established |
|---|---|---|
| Treasury-company capital allocation | Common shareholders finance the retirement of preferred claims | Eight qualifying disclosures in nine recent weekly filings |
| Blockchain fee growth | Relative demand for economically useful block space | Public fee measurements and overlapping US futures exist |
| Aave liquidation exhaustion | Temporary selling by mechanically liquidated borrowers | Large, concentrated collateral seizures occur |
| US perpetual price fragmentation | Different clearing systems temporarily value identical underlying exposure differently | Contracts and public market-data interfaces exist |

**None has demonstrated a 20% expected return.** Their attraction is that the underlying economic events can be large enough for that objective to be mathematically credible. Their frequencies, predictability and execution economics still need establishing.

I inspected `e13d172`, which matches `origin/main`. The current checkout is named `codex-crypto-ideas`. The local `main` reference points to `dca37dc`. I also examined the two earlier Codex proposals from Git history at `3f07505` and `da761b3`.

No backtests, sign-ins, orders, keyed API requests or file changes were made. Direct shell networking was blocked and the approval request failed. I used public web access instead. I distinguish retrieved documents, retrieved market data and inaccessible endpoints throughout.

---

#### 2. Decisions on the original eight

##### 1. STRC — DROP from the 20% search

Your coverage objection is substantially correct. I retrieved [Strategy's September 2026 10-Q](https://www.sec.gov/Archives/edgar/data/1050446/000105044626000060/mstr-20260930.htm). Liquidation priority runs STRF, STRC, STRE, STRK, STRD. The actual first two claims total $1.330B + $9.096B = $10.426B. Using your remaining inputs, coverage is **1.122**, below 1.25. There is an important subsequent development. Nine November–December filings report repurchases of 23.145 million STRC shares, and the [December 28 filing](https://www.sec.gov/Archives/edgar/data/1050446/000119312526509243/mstr-20261228.htm) reports 855,000 BTC, $3.64B USD Reserve and $1.14B USD Cash. Holding September debt and everything else constant, subtracting those repurchases at $100 gives indicative coverage of 1.21 excluding the reserve or 1.46 including it. Neither is an audited current figure. Even qualifying credit at roughly 12% income needs considerable appreciation to reach 20%. Retain the credit analysis separately.

##### 2. USDG conversion — DROP

Your 68 intraday touches in 721 days imply approximately 34.4 touch-days annually, falling to about ten annually at the most recent half-year rate. Even generously assigning one executable conversion to every historical touch-day gives $34.4\times0.5\times0.0004=0.69\%$ annually. The latest rate implies 0.20%. The eight qualifying daily VWAP observations underline the execution problem. Multiple fills within one event are possible, but the thousand successful fills required annually remain entirely unsupported.

##### 3. SOL validator selection — DROP

With your measured 5.4% gross inflation yield, eliminating a 5% validator commission adds 0.27 percentage points annually. A further percentage point of uptime adds approximately 0.054 points. The original 0.75-point hurdle is inconsistent with the proposed eligible universe and reward definition. A corrected rule could switch at 0.15 points after downtime, but even the combined illustrative 0.324-point advantage contributes only 0.292 points at 90% allocation. SOL appreciation would have to provide virtually all the desired return.

##### 4. cbETH redemption — DROP

The measured 0.15% discount is approximately one-seventeenth of the original modeled 2.6% transaction cost. The largest observed deviation from the rolling median, 0.67%, also falls far short. That median is an imperfect substitute for the contemporaneous contractual conversion rate, but five annual 4.6% opportunities have no evidentiary foundation. Lowering the entry threshold would eliminate the modeled profit.

##### 5. IBIT straddles — DROP

Your sizing correction stands. A $500 package requires approximately $3,333 before commissions at a 15% allocation. At four purchases annually, maximum ordinary premium deployment totals 60% of NAV. With 4% execution friction on premium and 3.5% cash contribution, reaching 20% requires average gross package appreciation of roughly **31.5%**, before commissions. At 12% average deployment it requires 38.4%. I found no verified inexpensive historical executable-chain dataset or compelling reason to expect that magnitude of systematic option underpricing.

##### 6. Crypto odd-lot tenders — DROP

At $1,000 NAV, 50% deployment, 5% gross spread, 0.2% execution cost and $5 administration, each successful offer contributes $19, or 1.9% of NAV. Even assuming 4% idle income and ignoring cancellations, reaching 20% needs approximately nine events annually. The original evidence established one historical preference provision. It did not establish a recurring crypto-specific opportunity set anywhere near that size.

##### 7. Fully paid equity lending — DROP

At the sourced maximum 15% revenue share and 90% allocation, earning two additional percentage points requires a weighted average gross borrow fee of $2/(0.9\times0.15)=14.81\%$ at full utilization. At half utilization it requires 29.63%. Your zero MARA readings eliminate the contribution from that holding. For precision, MARA alone cannot establish the weighted fee across all three stocks, but the previous base assumption was unsupported and the strategy would still depend overwhelmingly on equity appreciation.

##### 8. Three-book spot arbitrage — DROP

Three 0.80% taker charges consume approximately 2.38% before slippage. At the proposed 0.5% net hurdle and 25% deployment, 160 successful cycles annually would be required for 20%. There is no evidence of that frequency. A negative control does not deserve a place in this research queue.

---

#### 3. Replacement research conventions

The following apply to all four proposals.

**SOURCED** denotes information retrieved from the linked public sources. **MEASURED** refers to your supplied observations. **REPO** denotes existing code or results. **ASSUMPTION** covers every proposed threshold, prospective frequency, return scenario, risk estimate and probability unless expressly identified otherwise.

All scenario calculations are first-order annual return arithmetic on total starting capital. They are capacity checks. Actual CAGR requires compounding realized account wealth, including losses, skipped trades, idle time and contract rounding.

Use UTC throughout. Securities orders require regular exchange sessions. No execution occurs before information becomes public. No position is opened with missing contract specifications, uncertain eligibility, stale executable prices or unverified account costs.

Use settled USD and no margin borrowing. Futures positions require fully funded collateral reserves, with initial gross notional limited to 100% of NAV. A short futures position can still generate losses exceeding its initial allocation. No assumed interest on exchange collateral. Brokerage cash interest is modeled at 4% only where expressly included.

The primary account sizes to investigate are $1,000, $3,400 and $10,000. A rule that works only at the largest size must be classified accordingly.

Record failed opportunities as well as successful ones. Historical observations through December 2026 are exploratory. Prospective observations begin January 2027. All probabilities below concern five-year net CAGR before personal taxes, including the possibility that a mechanism proves inaccessible or rarely trades.

---

#### 4. Four replacement mechanisms

##### A. Short common-equity issuance used to retire preferred capital

**1. Thesis.** Repeated common-share issuance to repay senior capital can reduce the incremental Bitcoin exposure obtained by common shareholders. Test whether the equity market incorporates that change in financing policy gradually.

**2. Nearest prior work.** `results/ROUND9.md:50` rejected mean reversion in MSTR's premium to its Bitcoin holdings. `results/ROUND6.md:26-30` tested hedged exchange and mining economics. This rule uses publicly disclosed financing transactions. It never estimates MSTR's fair premium, BTC-per-share trend or historical NAV discount.

**3. Losing side and persistence.** Investors buying MSTR as amplified Bitcoin exposure may continue valuing issuance according to the historical policy of accumulating Bitcoin. Future common investors absorb supply while part of the capital retires preferred claims. Reducing senior liabilities can also improve common-equity value. That competing effect is real and could reverse the proposed signal.

**4. Frequency and size screen.** I inspected nine consecutive weekly disclosures. The following are reported amounts, in millions of dollars.

| Filing | Common ATM proceeds | Used for BTC | Used for STRC repurchases |
|---|---:|---:|---:|
| [Nov 2](https://www.sec.gov/Archives/edgar/data/1050446/000119312526442707/mstr-20261102.htm) | 164.0 | 65.5 | 0* |
| [Nov 9](https://www.sec.gov/Archives/edgar/data/1050446/000119312526452693/mstr-20261109.htm) | 283.8 | 81.9 | 188.3 |
| [Nov 16](https://www.sec.gov/Archives/edgar/data/1050446/000119312526462151/mstr-20261116.htm) | 244.7 | 33.4 | 206.3 |
| [Nov 23](https://www.sec.gov/Archives/edgar/data/1050446/000119312526470961/mstr-20261123.htm) | 176.7 | 29.6 | 147.1 |
| [Nov 30](https://www.sec.gov/Archives/edgar/data/1050446/000119312526480940/mstr-20261130.htm) | 22.8 | 22.8 | 0* |
| [Dec 7](https://www.sec.gov/Archives/edgar/data/1050446/000119312526488929/mstr-20261207.htm) | 319.7 | 24.1 | 292.7 |
| [Dec 14](https://www.sec.gov/Archives/edgar/data/1050446/000119312526495265/mstr-20261214.htm) | 364.9 | 23.8 | 307.2 |
| [Dec 21](https://www.sec.gov/Archives/edgar/data/1050446/000119312526504333/mstr-20261221.htm) | 629.5 | 68.3 | 328.3 |
| [Dec 28](https://www.sec.gov/Archives/edgar/data/1050446/000119312526509243/mstr-20261228.htm) | 300.0 | 0 | 242.6 |

\*Zero from the specified common-stock proceeds. Other cash sources funded separate repurchases.

**SOURCED.** Eight weeks exceed $100M of common proceeds with less than half used to purchase BTC. Seven additionally direct at least half of proceeds to STRC repurchases.

These seven observations form only **two continuous qualifying runs**. Annualizing them would be irresponsible. At 20 eligible weeks annually, earning 20% requires approximately one percentage point of net account return per week. That is substantial but conceivable for MSTR relative to BTC.

**5. Frozen rule.** Each weekday at 14:45 UTC inspect accepted Strategy 8-Ks covering completed ATM activity. Require at least $100M common-stock net proceeds and at least 50% explicitly allocated to STRC repurchases. At 15:05 UTC during the first regular session after observation, allocate 25% to MSTZ, 60% to IBIT and retain 15% cash. Exit at 15:05 UTC four trading sessions later. No overlapping positions. Skip ambiguous allocations or disclosures covering more than ten calendar days. Do not rebalance during the holding period.

**6. Free data and history.** [SEC submissions JSON](https://data.sec.gov/submissions/CIK0001050446.json) and the nine linked filings were fetched. Use `acceptanceDateTime` and the original filing HTML. The earliest complete weekly use-of-proceeds series remains unverified.

[Nasdaq MSTZ](https://www.nasdaq.com/market-activity/etf/mstz) and [IBIT](https://www.nasdaq.com/market-activity/etf/ibit) pages were retrieved. No validated historical executable bid/ask series was obtained. Prospective quote capture is required. [MSTZ](https://www.rexshares.com/MSTZ/) began September 18, 2024. [IBIT](https://www.ishares.com/us/products/333011/ishares-bitcoin-trust-etf/) reports fund inception January 5, 2024.

**7. Venue, instruments and minimums.** US cash brokerage, one whole share minimum for each ETF under this experiment. Required NAV is the larger of MSTZ ask divided by 0.25 and IBIT ask divided by 0.60. MSTZ targets −200% of **daily** MSTR performance. The proposed mix approximates short 50% MSTR and long 60% BTC initially. It will have changing BTC sensitivity.

**8. Costs.** SOURCED — MSTZ total expense ratio 1.05%, IBIT sponsor fee 0.25%, and [Fidelity](https://www.fidelity.com/trading/commissions-margin-rates/) advertises $0 online US ETF commissions. ASSUMPTION — 0.20% NAV per completed basket covering spreads, impact and short holding-period tracking costs. Fund expenses and actual compounding must be captured through traded prices.

**9. Annual scenarios.** ASSUMPTION — gross basket returns include both assets and daily inverse-fund compounding. Ignore cash income conservatively.

- Pessimistic — 15 weeks × (−1.5% − 0.20%) = **−25.5%**.
- Base — 16 weeks × (0.8% − 0.20%) = **9.6%**.
- Upside — 24 weeks × (1.3% − 0.20%) = **26.4%**.

**10. Drawdown.** A rapid MSTR doubling can destroy most of the MSTZ sleeve. A simultaneous 25% BTC decline would additionally cost approximately 15% of NAV through IBIT. A 35–50% account drawdown is a reasonable research stress. Preferred repurchases may be strongly value-accretive, directly invalidating the thesis.

**11. Kill test and probabilities.** First count qualifying weeks and distinct runs across the entire accessible disclosure history. Kill the recurring strategy if fewer than 12 qualifying weeks per trailing year persist across two years, or if a single financing campaign explains more than 75% of observations. For a performance decision require 40 eligible weeks across eight runs, mean net return above 1% per week, positive performance against matched nonqualifying issuance weeks and a positive lower 95% block-bootstrap bound on incremental return.

**ASSUMPTION:** P(CAGR ≥20%) **12%**. P(beat bills) **37%**.

---

##### B. Long accelerating blockchain fee demand, short deteriorating demand

**1. Thesis.** Test whether changes in the quantity of native assets spent purchasing block space predict relative token returns before changes in network economics are fully reflected in valuations.

**2. Nearest prior work.** `results/ROUND6.md:19,23` tested ETH supply contraction and ETH/BTC transaction counts. `tradelab/strategies/multicoin.py:73-78` combines price momentum, volatility, size and funding. The earlier Codex proposal at `3f07505:research/ROUND4-IDEAS-CODEX.md:275-287` examined relative utilization. This replacement ranks multiple shortable chains by changes in fees actually paid, denominated in native units.

**3. Losing side and persistence.** Investors may react slowly to changes in users' willingness to pay for network capacity. Validators, miners and token holders have different claims on that spending. Fee growth might represent growing economic demand, temporary speculation, congestion or failed transactions. The lack of a consistent connection between network expenditure and token-holder income is the biggest conceptual weakness.

**4. Frequency and size screen.** Twelve monthly portfolios, each 50% long and 50% short, require a 3.33-percentage-point average monthly winner-minus-loser spread before costs to generate 20%.

The retrieved [DefiLlama chain-fee table](https://defillama.com/fees/chains) included the following observations in one public snapshot.

| Chain | 7-day fees | 30-day fees |
|---|---:|---:|
| Ethereum | $1.14M | $14.83M |
| Solana | $2.07M | $9.66M |
| Bitcoin | $889,529 | $5.38M |
| Avalanche | $48,122 | $397,282 |
| Cardano | $7,710 | $34,524 |
| Bitcoin Cash | $384 | $1,676 |

**SOURCED.** The differences demonstrate measurable economic activity. They establish neither a predictive relationship nor a persistent cross-sectional return spread. Very small fee bases also suggest severe measurement noise.

**5. Frozen rule.** Universe fixed to BTC, ETH, SOL, AVAX, ADA and BCH. Record daily chain-level network fees and corresponding USD/native prices. Divide each day's USD fees by that day's contemporaneous USD price to approximate native fees.

On the first UTC day of each month at 12:00, use complete observations ending two UTC days earlier. Calculate

$$
S_i=\log\frac{\sum_{d=1}^{28}F_{i,d}}
{\frac13\sum_{d=29}^{112}F_{i,d}}.
$$

Require 112 valid daily observations for all six chains and at least $1,000 equivalent fees during each 28-day block. If any chain fails, exclude it. Require at least four survivors. Long the two highest scores and short the two lowest, equal target notional of 25% each. Execute at 12:05 UTC. Hold actual contract quantities until the next review. Skip a portfolio if either side is below 40% NAV after rounding.

**6. Free data and history.** Use `https://api.llama.fi/summary/fees/{slug}` with `ethereum`, `solana`, `bitcoin`, `avalanche`, `cardano` and `bitcoin-cash`. The Ethereum endpoint responded through web access. I could not retrieve the other five direct responses or verify complete historical start dates and adapter definitions. The public fee table was accessible.

Use `https://api.exchange.coinbase.com/products/{COIN}-USD/candles?granularity=86400&start={UTC}&end={UTC}` for daily spot prices. I verified [Coinbase's public market-data documentation](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/products/get-product-candles) only to the extent available from the existing public Exchange interface and repository implementation. I did not obtain six simultaneous historical series.

The fee-source test must reject protocol-level application fees accidentally substituted for native network fees. Archive original observations to prevent historical adapter changes from revising the signal.

**7. Venue, contracts and minimums.** [Kraken Derivatives US](https://support.kraken.com/articles/us-perpetual-futures) lists these Bitnomial perpetuals. I checked the individual exchange rulebook specifications.

| Contract | Minimum quantity represented by one contract |
|---|---:|
| [PBTCUC](https://bitnomial.com/exchange/rulebook/product/crypto/pbtcuc/) | 0.01 BTC |
| [PETHUI](https://bitnomial.com/exchange/rulebook/product/crypto/pethui/) | 0.5 ETH |
| [PSOLUS](https://bitnomial.com/exchange/rulebook/product/crypto/psolus/) | 5 SOL |
| [PAVXUD](https://bitnomial.com/exchange/rulebook/product/crypto/pavxud/) | 50 AVAX |
| [PADAUK](https://bitnomial.com/exchange/rulebook/product/crypto/padauk/) | 5,000 ADA |
| [PBCHUS](https://bitnomial.com/exchange/rulebook/product/crypto/pbchus/) | 1 BCH |

At your BTC price, one BTC contract is $493.45. A 25% target requires at least $1,974 for that leg alone. Other contracts could demand considerably more. Test $10,000 first.

**8. Costs.** [Kraken US futures fees](https://support.kraken.com/articles/us-futures-fees) specify $0.0113 all-in per perpetual contract per side. Include actual contract counts and signed funding. ASSUMPTION — 15 bp one-way execution friction on traded notional and 0.20% monthly adverse net funding. Full monthly replacement costs approximately 0.50% NAV before the small fixed contract charges.

**9. Annual scenarios.** ASSUMPTION — twelve full replacements, with the preceding 0.50% monthly cost.

- Pessimistic — $12(0.5\times-3\%-0.5\%)=$ **−24%**.
- Base — $12(0.5\times2.5\%-0.5\%)=$ **9%**.
- Upside — $12(0.5\times5\%-0.5\%)=$ **24%**.

The 20% hurdle becomes a **4.33-point monthly cross-sectional spread** after these costs.

**10. Drawdown.** If the long pair loses 40% while the short pair gains 60%, the portfolio loses 50% before funding and execution. A sharp rally in previously inactive chains is particularly dangerous. Contract granularity could further unbalance the portfolio.

**11. Kill test and probabilities.** First determine whether four simultaneous series have 112 complete days of comparable native-fee data and executable contract sizes. Kill if fewer than four survive on more than six of twelve monthly decisions, or if daily fee sources cannot be reconciled within 10% against independent chain-level samples.

For performance require 36 nonoverlapping months, average net account return above 1.67% monthly, positive median monthly return and statistically positive incremental performance against randomized assignments preserving contract size, liquidity, market beta and funding. Separately control for trailing price momentum.

**ASSUMPTION:** P(CAGR ≥20%) **15%**. P(beat bills) **43%**. The $1,000 implementation has substantially worse prospects.

---

##### C. Buy ETH after concentrated Aave liquidation exhaustion

**1. Thesis.** Identify forced collateral disposal directly from loan liquidations. Buy ETH after a large seizure wave has subsided, provided the market remains operational.

**2. Nearest prior work.** `tradelab/sweep.py:255-269` tested price-decline reversals. `results/ROUND6.md:24-25` tested high selling volume followed by a strong close. This proposal observes actual lending contracts transferring collateral involuntarily. No price-decline threshold or closing-price recovery condition determines entry.

**3. Losing side and persistence.** Borrowers cannot choose the timing of liquidation once collateral constraints bind. Liquidators obtain collateral and may sell or hedge it immediately. Market participants demanding compensation for absorbing that inventory can profit if selling exhausts before fundamental value declines further. Watching the transaction after confirmation avoids competing to execute liquidations.

**4. Frequency and size screen.** [Chaos Labs' February 2025 report](https://governance.aave.com/t/chaos-labs-risk-report-insights-from-recent-market-events-02-03-25/20919) reports $96M WETH liquidated on Ethereum Core during a major event. Its [February 2026 report](https://governance.aave.com/t/chaos-labs-risk-report-insights-from-recent-market-events-02-02-26/23986) describes $467M of seized collateral across markets over seven days and substantial concentration on Ethereum Core. [Aave's historical review](https://aave.com/blog/historical-liquidations) confirms persistent liquidation activity.

These are credible large events. Thousands of liquidation transactions can represent a single market shock. At ten independent shocks and 80% deployment, the strategy needs 2.5% net appreciation per event. At four shocks it needs 6.25%. Event count is the immediate research question.

**5. Frozen rule.** At each UTC hour, inspect finalized Ethereum blocks through the previous completed hour. Sum WETH collateral seized through Aave V3 Ethereum `LiquidationCall` events, excluding transactions where the liquidator elects to receive aTokens.

Arm after at least 2,000 WETH seized during any rolling six-hour interval. Enter at the first hourly check when the most recent two complete hours contain fewer than 100 WETH of additional seizures, within 18 hours of arming. Purchase 80% NAV ETH exposure at the next executable quote five minutes later. Hold 72 hours. Do not reset the timer. Require seven consecutive days without another qualifying six-hour surge before rearming.

Exclude announced oracle failures, protocol exploits, asset freezes and Ethereum finality incidents known before entry. Record excluded events separately. These exclusions must be timestamped, with no retrospective discretionary classifications.

**6. Free data and history.** [Aave V3 Ethereum launched January 27, 2023](https://governance.aave.com/t/arc-chaos-labs-risk-parameter-updates-aave-v3-ethereum-2023-02-22/12015). I fetched its [address book](https://raw.githubusercontent.com/aave-dao/aave-address-book/main/src/AaveV3Ethereum.sol), [event interface](https://raw.githubusercontent.com/aave/aave-v3-core/master/contracts/interfaces/IPool.sol) and [PublicNode documentation](https://ethereum.publicnode.com/).

- Ethereum JSON-RPC POST `https://ethereum-rpc.publicnode.com`
- Methods `eth_getLogs` and `eth_getBlockByNumber`
- Pool `0x87870Bca3F3fD6335C3F4ce8392D69350B4fA4E2`
- WETH `0xC02aaA39b223FE8D0A0e5C4F27eAD9083C756Cc2`
- Event `LiquidationCall(address,address,address,uint256,uint256,address,bool)`

Filter by indexed WETH collateral address and decode `liquidatedCollateralAmount` using 18 decimals. I did not execute RPC requests. Public archive completeness and query limits remain unverified. Contract interfaces must be checked against applicable historical implementations.

**7. Venue, contract and minimums.** Coinbase US [nano ETH perpetual ETP](https://help.coinbase.com/en/derivatives/perpetual-style-futures/contract-specifications), 0.10 ETH per contract. Round down to 80% NAV notional. Require at least 65% actual deployment. At ETH price $P$, the minimum account for one contract under the target rule is $0.1P/0.8$.

**8. Costs.** REPO — `tradelab/friend.py:39` uses 8 bp per futures side. This is a modeling input. I could not verify the current applicable retail fee from an unauthenticated account-specific schedule. ASSUMPTION — 12 bp per side including execution and 6 bp adverse funding over 72 hours, totaling 0.30% of deployed capital. Stress at 1.0% during liquidation conditions. Use actual settlements for evaluation.

**9. Annual scenarios.**

- Pessimistic — six events × 80% × (−6% − 1%) = **−33.6%**.
- Base — eight events × 80% × (2% − 0.30%) = **10.9%**.
- Upside — twelve events × 80% × (3.5% − 0.30%) = **30.7%**.

All frequencies and conditional returns are ASSUMPTIONS. There is no measured post-liquidation return in these calculations.

**10. Drawdown.** A further 35% ETH decline after entry costs approximately 28% NAV. Two such losses compound to about 48%. Liquidation exhaustion can precede another liquidation wave, and protocol-specific impairment may create persistent selling.

**11. Kill test and probabilities.** Count independent triggers from inception without calculating returns. Kill if fewer than six qualifying episodes per year on average or more than half occur within one crisis quarter. For performance require 30 independent episodes, mean net deployed return above 3%, positive excess over matched ETH purchases following comparable volatility and price declines, and positive median incremental return.

Count the first eligible entry following an event, even when it performs badly.

**ASSUMPTION:** P(CAGR ≥20%) **10%**. P(beat bills) **35%**.

---

##### D. Same-coin dislocations between independent US perpetual venues

**1. Thesis.** Temporarily isolated liquidity, forced liquidations and different collateral arrangements may produce executable same-coin price discrepancies between Coinbase Derivatives and Bitnomial.

**2. Nearest prior work.** `results/ROUND9.md:45-46` covers funding and spot/futures convergence. `tradelab/sweep.py:303-318` considers statistical pairs. The proposed trade simultaneously buys and sells matching quantities of the identical coin across two domestic perpetual books. There is no spot inventory, expiry convergence or estimated statistical equilibrium.

**3. Losing side and persistence.** A trader facing a margin liquidation must execute against the available venue. Market makers cannot instantly transfer margin between clearing arrangements. This creates a possible temporary imbalance. Professional firms already maintain multiple funded accounts, making persistent retail-accessible discrepancies unlikely.

**4. Frequency and size screen.** With half the capital reserved at each venue, 40% directional notional on each side, and 1% net convergence per matched dollar, **50 completed dislocations annually** produce 20% arithmetic return. A 0.20% net opportunity requires 250 annual events. I obtained no synchronous evidence supporting either frequency.

That makes this a market-data feasibility investigation only.

**5. Frozen rule.** Monitor BTC, ETH and SOL every UTC second between minute 05 and minute 35 of each hour. Compare executable depth for identical rounded underlying quantities, targeting 40% NAV on each side. Require both books younger than one second and a rich-side bid at least 1.40% above the cheap-side ask.

Repeat after five seconds. Simulate two simultaneous immediate-or-cancel orders. Close both legs when the executable reverse spread costs at most 0.15%, or at minute 50, whichever occurs first. No new trades during scheduled maintenance or within an interval that crosses a funding determination. Immediately unwind unmatched quantities. One active pair maximum. Require six hours between qualifying episodes in the same asset.

**6. Free data and history.** I fetched Coinbase's [public product-book specification](https://docs.cdp.coinbase.com/api-reference/advanced-trade-api/rest-api/public/get-public-product-book), Bitnomial's [public REST overview](https://bitnomial.com/exchange/docs/api/rest/overview), [book interface](https://bitnomial.com/exchange/docs/api/websocket/book/) and [funding specification](https://bitnomial.com/exchange/docs/api/rest/funding-rates).

Exact proposed interfaces are:

- `https://api.coinbase.com/api/v3/brokerage/market/products?product_type=FUTURE`
- `https://api.coinbase.com/api/v3/brokerage/market/product_book?product_id={id}&limit=50`
- `https://bitnomial.com/exchange/api/v1/prod/product/specs/`
- `https://bitnomial.com/exchange/api/v1/prod/funding-rates/?base_symbol={root}&begin_time={UTC}`
- `wss://bitnomial.com/exchange/ws`, channel `book`

The direct REST attempts did not provide usable responses here. I did not connect to WebSockets. No synchronized historical books were verified. Prospective history must begin with successful public access.

There is a material documentation discrepancy. Bitnomial's funding API describes 00:00, 08:00 and 16:00 UTC. Its [pricing specification](https://bitnomial.com/exchange/docs/market-operations/settlements/digital-asset-perpetual-pricing/) gives 19:00, 03:00 and 11:00 Central time. Those schedules diverge during standard time. Resolve the actual `interval_end` before assuming funding avoidance. [Coinbase calculates funding hourly](https://help.coinbase.com/en/derivatives/perpetual-style-futures/funding-rate).

**7. Venue, contracts and minimums.** Coinbase BIP against Bitnomial PBTCUC matches 0.01 BTC. Five Coinbase ETP against one PETHUI match 0.5 ETH. Coinbase SLP against PSOLUS matches 5 SOL.

At your BTC price a single matched pair represents $493.45 per side. The 40% rule requires at least $1,234 NAV. Use $3,400 and $10,000 feasibility ledgers. Both accounts require separate eligibility and collateral.

**8. Costs.** SOURCED — Bitnomial through Kraken costs $0.0113 per contract per side. REPO — Coinbase 8 bp per side. ASSUMPTION — total round-trip friction of 0.25% per matched dollar including residual slippage, subject to actual fee verification. At the threshold, 1.40% opening less 0.15% closing less 0.25% costs leaves approximately 1%.

**9. Annual scenarios.**

- Pessimistic — five 1% successes and two 8% unmatched-leg losses, all at 40% deployment = **−4.4%**.
- Base — ten completed opportunities × 40% × 0.75% = **3%**.
- Upside — 60 completed opportunities × 40% × 1% = **24%**.

These are ASSUMPTIONS conditional on access. No observed spread justifies the upside case yet.

**10. Drawdown.** A 30% adverse move on an orphaned leg costs 12% NAV. A perfectly matched position can still be liquidated on one venue when the other venue holds the offsetting profit. Collateral segregation is the central failure mode.

**11. Kill test and probabilities.** Establish seven uninterrupted days of valid public books first. Reject immediately if either venue requires keyed access to the necessary feed. Then require ten independent qualifying discrepancies over 90 days after the five-second delay. Count only opportunities with sufficient executable depth in both directions. For further evaluation require 100 independent episodes, at least 98% matched completion and positive profitability with twice the observed execution delay.

**ASSUMPTION:** P(CAGR ≥20%) **3%**. P(beat bills) **14%**.

---

#### 5. Other directions rejected on inspection

**Kalshi versus other perpetuals.** [Kalshi's crypto specifications](https://help.kalshi.com/en/articles/19008067-crypto) document 19 contracts. Its [published fee schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf) shows 12 bp entry-tier taker fees, and its [funding rules](https://help.kalshi.com/en/articles/19008083-funding) use three daily observations with settlement times shifting relative to UTC. However, the [margin WebSocket requires API-key authentication](https://docs.kalshi.com/margin-ws/websockets/websocket-connection). I could not establish an equivalent accessible synchronized public feed. Exclude it under the present restrictions.

**Ordinary new-listing returns.** I discovered an important overlap with prior work. `tradelab/sweep.py:281-297` already tests buying and shorting new listings after 1, 3, 7 and 14 days for four holding periods. Changing exchanges would be insufficient novelty. Kraken did publish multiple December listings, including [ANTS](https://blog.kraken.com/product/asset-listings/ants-is-available-for-trading), [STRN](https://blog.kraken.com/product/asset-listings/strn-is-available-for-trading) and [GEN](https://blog.kraken.com/product/asset-listings/gen-is-available-for-trading). Those announcements establish supply of events, with geographic restrictions still relevant.

**Delisting liquidations.** [Kraken's November announcement](https://support.kraken.com/articles/us-ca-delisting) documents a real forced-sale mechanism. US trading ended December 9, with residual liquidation scheduled for April 19–30, 2027. The affected US trader loses access to the relevant book months before liquidation. The announcement does not establish where the eventual forced inventory will execute. A retail trade against that flow is presently speculative.

**CME weekend gaps.** [CME launched continuous cryptocurrency futures and options trading on May 29, 2026](https://www.cmegroup.com/media-room/press-releases/2026/6/01/cme-group-announceslaunchof247cryptocurrencyfuturesandoptionstra). Traditional weekend closure assumptions are obsolete for that market. ETF openings still exist, but the weekend BTC movement is already public when the ETF opens.

**Remaining discounted trusts.** I did not verify a US retail-accessible trust with sufficiently frequent large discounts, a dated convergence mechanism and inexpensive hedging. A persistent discount without enforceable redemption can widen indefinitely.

---

#### 6. Corrections and revised ranking of the repository problems

Your verification supports the original code findings. I would change their relative importance and make four substantive corrections.

| New rank | Problem | Previous rank | Reason |
|---:|---|---:|---|
| 1 | Quantity accounting and solvency | 1 | Can change both the winner and its survival |
| 2 | Paper-trading integrity | 9 | Errors are already entering prospective evidence |
| 3 | Information timing and fills | 7 | Affects apparent winners and current paper rules |
| 4 | Actual funding and basis | 2 | Essential to every US derivatives conclusion |
| 5 | Missing instruments and observations | 6 | Disappearing shorts can manufacture gains |
| 6 | Contaminated holdout | 3 | Limits every current performance claim |
| 7 | Economically comparable nulls | 5 | Determines whether the reported luck comparison means anything |
| 8 | Selection pressure and statistical power | 4 | Limits confidence even after accounting repairs |
| 9 | Benchmark and pass criteria | 8 | Separates attractive exposure from incremental advantage |
| 10 | Interpretation of the 20% objective | 10 | Important for research allocation |

##### Correction 1. Paper trading deserves immediate attention

`tradelab/paper.py:93-105` repeats the daily target-restoration problem, potentially drops the opening charge and zeros missing funding. The previous ranking understated the urgency.

More importantly, `tradelab/paper_edges.py:9,61-67` explicitly describes the VIX same-close entry and invokes the round-nine implementation. Consequently, the timing error has crossed from retrospective analysis into prospective tracking.

Repair paper accounting before collecting another year of ostensibly independent evidence. Historical published snapshots should remain identifiable, with corrected series clearly separated.

##### Correction 2. Daily restoration creates two distinct economic strategies

The original explanation was correct, but its implications deserve emphasis. Daily rebalancing can generate genuine rebalancing gains or losses independently of transaction fees. A long-short portfolio maintaining fixed weights also continuously changes its leverage after underlying price movements.

The decisive comparison is three separate implementations of `tradelab/sweep.py:156-166`:

1. Existing arithmetic, retained for reconciliation.
2. Daily target restoration with complete trading costs.
3. Fixed contract quantities between scheduled changes.

Include insolvency and collateral constraints in both economic implementations. The difference between the latter two is itself a material research result.

##### Correction 3. The existing random exceedance rate should be withdrawn as evidence of significance

`tradelab/round3.py:110-155,216-220` compares different dates, execution charges and funding treatments. It is reasonable to retain the published 1.6% as an output of that particular simulation. It should carry essentially no weight in deciding whether the original long-short strategy discovered a genuine ranking advantage.

Matching turnover requires care. If the signal itself reduces turnover, conditioning every null on identical turnover can remove an economic benefit. Report an unrestricted matched-universe null and a second turnover-conditioned null.

##### Correction 4. The original statistical criticism overstated one conclusion

Omitting initial wealth in `tradelab/metrics.py:12-21` unambiguously understates some drawdowns. The independent-observation t-statistic is also unreliable under serial dependence. However, serial dependence can increase **or decrease** the correct standard error according to the autocorrelation structure. My earlier categorical claim that it overstates precision was too strong.

Similarly, the original illustrative power calculation is valid under its stated Gaussian assumptions. The conclusion that every departure necessarily worsens power is too broad.

I would retain the round-six miner-recovery result as **inconclusive**, with an additional qualification. `tradelab/round6.py:202-208` credits an earlier return interval than its execution documentation promises. The five-entry result deserves reconstruction before any interpretation of its economic magnitude.

---

#### 7. Final ranked research queue

All eight original proposals are dropped. The following table therefore covers every surviving replacement, including the conditional market-data investigation.

Base scenarios and probabilities are **ASSUMPTIONS**, with no fitted return estimates. Ranking combines potential return, economic distinctiveness and the cost of obtaining decisive negative evidence.

| Rank | Mechanism | First useful capital test | Base arithmetic | Upside arithmetic | P(CAGR ≥20%) | P(beat bills) |
|---:|---|---:|---:|---:|---:|---:|
| **1** | MSTR financing allocation | $1,000 | 9.6% | 26.4% | 12% | 37% |
| **2** | Blockchain fee cross-section | $10,000 | 9.0% | 24.0% | 15% | 43% |
| **3** | Aave liquidation exhaustion | $1,000–3,400 | 10.9% | 30.7% | 10% | 35% |
| 4 | US perpetual fragmentation | $3,400 | 3.0% | 24.0% | 3% | 14% |

##### First three tests

**First, reconstruct Strategy's financing calendar.** This has the strongest directly observed event evidence and the cheapest initial measurement. Determine how often common proceeds finance preferred retirement, how long those policies persist and whether multiple years contain independent campaigns. The recent sample already establishes that the underlying transaction is real and material.

**Second, establish the native-fee universe and contract-size feasibility.** This has the best chance of generating a recurring portfolio independent of a particular company's management decisions. The decisive early questions concern comparable accounting across networks and whether a small US account can implement the rankings.

**Third, count distinct Aave liquidation waves.** This is the clearest involuntary seller among the replacement proposals. An event census can eliminate it without looking at subsequent prices. If the frequency survives, compare it directly with the previously tested crash-reversal family.

I would place the existing long-short winner's quantity-ledger reconstruction ahead of all four new performance studies. Its original reported return is already large enough. Establishing how much survives realistic accounting has greater immediate value than discovering another attractive historical curve.

**The revised conclusion is that the next search should begin with observed economic events, their independent frequency and the executable capital required to trade them.** Twenty percent remains a legitimate objective for a risk-tolerant account. None of the present proposals has earned a live allocation.

---

## Part 2: Codex's first report (all eight ideas since dropped; section 5 is the full critique)

### Trading Lab — Round 10 research report

**31 December 2026 · US retail crypto · Research only**

#### Executive judgment

I would abandon 20% as a screening criterion and retain it as an investment objective.

There is a considerable difference between finding a strategy whose historical return exceeded 20%, finding a mechanism capable of generating 20%, and having sufficient evidence that the mechanism will deliver 20% on this account. Trading Lab has repeatedly accomplished the first. It has occasionally accomplished the second. I see no compelling evidence of the third.

The most interesting result remains the international cross-sectional momentum portfolio. Its US implementations have materially different economics. The most interesting *new* opportunity is the possibility of extracting a small premium from an institutional arrangement available to retail traders on unusually favorable terms. Kraken's free stablecoin conversion facility is one example. Another is preferential treatment of small shareholders in certain corporate actions.

Neither has demonstrated sufficient capacity or frequency to justify a 20% expectation.

My highest-priority research candidate with meaningful return potential is actually a security further up the capital structure of a Bitcoin treasury company. That involves identifiable credit risk. It also gives us something the previous searches largely lacked — an explicit counterparty paying for capital.

**My conclusion is that a defensible 20% net CAGR has not been found.** I would investigate the eight mechanisms below, with particularly low expectations for the last two.

I inspected the repository at `e13d172`, matching `origin/main`, including the two historical Codex proposals. No backtests were run, files changed, accounts accessed or orders placed. Direct shell access to public market data was blocked and the escalation request failed. I used public web access for source verification, distinguishing successful data retrieval from documentation and unsuccessful requests below.

---

#### 1. Audit of the four incoming claims

##### Claim 1 — International long-short momentum made approximately 34% on unseen 2026 data

**CONFIRMED, with three important qualifications.**

`results/SWEEP.md:68-69` reports 23% annualized in 2022–24, 5% in 2025, and **34.1% in January–November 2026**, with an 11% maximum drawdown during that last period. The monthly equity file ends in November, `results/sweep_100_dollars_monthly.csv:60`.

The exact implementation matters.

- Binance USD-M perpetual futures, ranked by trailing 30-day dollar volume with a minimum trading history.
- The most liquid 100 eligible contracts, subject to availability.
- Rank by 56-day return, skipping the latest day.
- Long the strongest decile and short the weakest decile, ordinarily 50% gross on each side.
- Scale the entire portfolio by the fraction of five BTC moving averages below spot.
- Reconstitute at month-end.

See `tradelab/sweep.py:143-179,399-405`, `tradelab/strategies/multicoin.py:38-68,94-97` and `tradelab/strategies/trend.py:19`.

The code does include funding and estimated turnover costs. It also implicitly restores portfolio weights daily without charging for that restoration. This is consequential for volatile shorts.

The original holdout designation is credible as a documented research protocol. I cannot independently prove what anyone viewed before declaring the candidates. Subsequent work has consumed that holdout.

The exact offshore portfolio is unavailable to this US account. Binance.US's recent [application for US derivatives infrastructure](https://blog.binance.us/cftc-application/) does not establish access to Binance's international USD-M universe.

##### Claim 2 — Approximately 27 cryptocurrencies are shortable in the US

**DIRECTIONALLY CONFIRMED. The exact count is unverified.**

The repository found 24 Coinbase roots, including PAXG, in `results/FRIEND.md:23`. Its discovery code requires an identifier ending in `20DEC30-CDE` and more than 60 candles, `tradelab/friend.py:43-57`.

Public documentation establishes additional venues.

- [Kraken Derivatives US](https://support.kraken.com/articles/us-perpetual-futures) lists 16 Bitnomial perpetual contracts at launch, including Tezos.
- [Kalshi's crypto specifications](https://help.kalshi.com/en/articles/19008067-crypto) list 19, including UNI, VVV and WLD.
- [Coinbase's current specifications](https://help.coinbase.com/en/derivatives/perpetual-style-futures/contract-specifications) document nano contracts, including 0.01 BTC and 0.10 ETH. Its documentation now describes contracts without a final expiration date.

Taking the repository's list and adding XTZ, UNI, VVV and WLD gives **28 roots, or 27 excluding tokenized gold**. This reconciles the claim arithmetically. I could not retrieve a contemporaneous complete Coinbase catalog, so it remains a provisional union of different snapshots.

Eligibility, simultaneous listing, executable depth and affordable contract sizes will shrink the usable universe. The old Coinbase suffix filter itself needs revision.

I exclude basic US long-short momentum from the proposals.

##### Claim 3 — BTC long/cash earned approximately 27% annually, then went flat

**PARTIALLY CONFIRMED. Several distinct strategies have been conflated.**

| REPO strategy | 2022–24 CAGR | 2025 | 2026 |
|---|---:|---:|---:|
| Monthly BTC trend ensemble, 25 bp | 27.6% | −3.0% | Unverified |
| Monthly BTC trend ensemble, 60 bp | 26.0% | −4.6% | Unverified |
| Weekly BTC trend ensemble, 60 bp | 25.2% | −10.2% | Unverified |
| Binance BTC 200-day rule | 43% | −20% | +1.4% |
| Five-coin ensemble, 15 bp | 22% | +5% | −1.2% |

Sources are `results/ROUND3.md:7-10` and `results/SWEEP.md:64-71`. The spot implementation is in `tradelab/round3.py:101-107`.

The 27% characterization is reasonable for the first implementation. I found no reported matching 2026 observation for that exact rule. The round-three candidate file is empty. The single BTC 200-day rule has a substantially different development record.

##### Claim 4 — Weekly BTC/ETH 50-day long-short trend made approximately 50% in both recent years

**CONFIRMED as a spot-price simulation.**

`results/FRIEND.md:27` reports −14.0% annualized in 2022–24, +50.8% in 2025, +50.0% in 2026 and a 29.1% 2026 drawdown.

`tradelab/friend.py:182-212` uses Coinbase **spot prices throughout**, including after futures became available. It reads yesterday's signal, trades weekly on Mondays, splits weight equally across available coins, allows drift between rebalances and charges eight basis points per side. Funding, margin calls and contract rounding are absent.

The report deliberately sorts on 2026 performance, `tradelab/friend.py:213-214`. This is a useful reconstruction exercise and exceptionally weak forward evidence.

---

#### 2. Ranked research queue

There are eight proposals. I deliberately resisted filling ten slots with further transformations of existing signals.

The probabilities are subjective priors for five-year net compound returns on the specified standalone capital, before personal taxes. They include execution failures and the possibility that the strategy rarely trades. They are not fitted probabilities.

| Rank | Mechanism | Practical starting capital | Base annual scenario | P(CAGR ≥15%) | P(beat bills) |
|---:|---|---:|---:|---:|---:|
| 1 | Bitcoin treasury preferred credit | $500 | 9.7% | 12% | 61% |
| 2 | USDG conversion dislocations | $100 | 1.0% | 2% | 16% |
| 3 | SOL validator selection | $150 | 8.0% | 34% | 50% |
| 4 | Discounted cbETH redemption | $500 | 5.0% | 25% | 45% |
| 5 | IBIT long convexity | $2,500+ | −1.8% | 15% | 29% |
| 6 | Crypto-company odd-lot tenders | $200+ | 4.4% | 2% | 42% |
| 7 | Fully paid crypto-equity lending | $100+ | 5.1% | 25% | 39% |
| 8 | Three-book spot arbitrage | $250 | 0% | <1% | 2% |

**Every numerical scenario and probability in this table is an ASSUMPTION.** Capital figures are experimental minimums, subject to the actual order minimums below.

##### First three tests

1. **Preferred credit.** Reconstruct contractual cash flows, corporate seniority, issuance and stress coverage before collecting historical returns.
2. **USDG conversion.** Establish whether opportunities survive the actual fee schedule and a human-scale execution delay. This should be cheap to disprove.
3. **SOL validator selection.** Determine whether realized net rewards vary persistently across eligible validators. Separate the staking decision from the SOL investment decision.

The first tests investigate a financing premium, a conversion privilege and a protocol payment mechanism. Their possible failure modes are distinct.

---

#### 3. Frozen conventions

These conventions are part of every proposal unless specifically replaced.

**Evidence labels**

- **SOURCED** means a public document or endpoint, linked alongside the claim.
- **REPO** means an existing implementation or result, cited by file and line.
- **ASSUMPTION** covers every proposed threshold, trading frequency, cost allowance, capital allocation, forecast, probability and hypothetical drawdown. Scenario arithmetic inherits that label, even when one input is sourced.

No scenario below is a historical result.

**Portfolio accounting.** Start with settled USD. No borrowing, margin debt or reinvestment of unsettled proceeds. Maximum total committed capital is 100%. Round quantities down to valid increments. Unused exchange USD earns zero. Brokerage cash earns the actual available sweep yield, modeled at 4% annually for scenarios. No interest on collateral unless independently established. No perpetual funding on these eight proposals.

**Time.** UTC throughout. US securities decisions use 15:00 UTC on regular trading days, with execution no earlier than 15:05 UTC. Skip exchange holidays. Use the next eligible regular session when necessary. Crypto operation is continuous unless a different schedule is specified.

**Data integrity.** Record publication time, receipt time, venue status, bid, ask, relevant depth and fees. Skip new trades when required observations are missing or stale. Never interpolate executable prices. For an existing position, retain the last mark for reporting with a stale flag, attempt liquidation at the first available eligible quote when due, and include a zero-recovery impairment stress. Resolve otherwise equal choices by ascending permanent identifier.

**Benchmark.** Use the prior published observation of [FRED DGS3MO](https://fred.stlouisfed.org/data/DGS3MO), available from September 1, 1981. I retrieved the table and verified the start. Accrue a daily investable approximation using the quoted investment yield, recording the approximation separately from actual sweep income.

**Evaluation.** Each proposal is frozen once. Historical evidence through December 2026 is exploratory. Prospective evidence begins January 1, 2027. Failure to reach the independent-event minimum means insufficient evidence. It does not authorize a threshold change.

For randomization tests use 10,000 draws with seed 104729, preserving overlapping positions, capital limits and costs. Report the one-sided empirical probability with the standard plus-one correction. The individual gates below are research gates. Apply Holm correction across the eight hypotheses before claiming discovery.

---

#### 4. Eight genuinely different mechanisms

##### 1. Bitcoin treasury preferred credit — buy the financing premium

**Thesis.** Earn the price Bitcoin treasury companies pay to obtain perpetual capital without selling their underlying Bitcoin.

**Nearest prior work.** `results/ROUND9.md:50` rejected trading MSTR's premium to Bitcoin. This proposal owns a contractual preferred claim and never estimates common-stock fair value or trades against Bitcoin.

**Why it might persist.** Strategy wants funding for a volatile asset. Common shareholders accept a senior claim in exchange for maintaining leveraged upside. Income investors require compensation for concentrated credit, unconventional financing and uncertain dividends. Mandate restrictions and credit-analysis complexity can sustain a premium. Retail investors also have considerable capacity to underestimate the risk.

**Instrument and source.** Strategy's STRC, one whole Nasdaq-listed preferred share through a US brokerage, cash purchase only. Its [July 29, 2025 offering announcement](https://www.sec.gov/Archives/edgar/data/1050446/000119312525167987/d43815dex991.htm) documents the original $90 offering. [Issuer information](https://www.strategy.com/strc/learn) states a $100 reference amount and a 12% variable annualized dividend for the indicated October 2026 record dates, subject to change and payment risk. Both fetched.

Use [Strategy's SEC submissions](https://data.sec.gov/submissions/CIK0001050446.json), its [STRC page](https://www.strategy.com/strc), and [Nasdaq historical prices](https://www.nasdaq.com/market-activity/stocks/strc/historical). The SEC endpoint and issuer page responded. I did not obtain a complete executable historical price series. Begin no earlier than issuance. Archive original dividend notices rather than applying today's rate retrospectively.

**Frozen rule.** On the first US session each quarter, read the latest accepted 10-Q/10-K, subsequent 8-Ks and declared annualized rate. Compute conservative coverage:

$$
C=\frac{0.4\times BTC_{\rm held}\times BTC_{\rm USD}+{\rm unrestricted\ cash}}
{\rm debt\ principal+preferred\ liquidation\ claims\ senior\ or\ equal}
$$

Include the complete outstanding STRC claim. Use the previous UTC BTC close. Exclude noncash assets and uncommitted financing. Buy up to 90% of NAV when $C\ge1.25$, ask ≤$100 and declared annualized dollars per share divided by ask exceeds bills by seven percentage points. Otherwise hold cash. Exit at the next review if any condition fails, or at the next trading session after a missed declared payment. No automatic dividend reinvestment between reviews. Missing liability schedules prohibit entry.

Capital minimum is one share divided by 0.9. Prefer five shares or more. Ordinary US securities eligibility applies.

**Economics.** [Fidelity's commission schedule](https://www.fidelity.com/trading/commissions-margin-rates/) lists commission-free online US stock trades. ASSUMPTION — one round trip annually, 15 bp each side including spread and price impact, 0.3% drag on invested capital.

| ASSUMPTION | Calculation on total capital | Return |
|---|---|---:|
| Pessimistic | 90% × (6% dividends − 35% price loss − 0.3%) + 0.4% cash | −26.0% |
| Base | 90% × (10.6% dividends − 0.3%) + 0.4% cash | 9.7% |
| Upside | 90% × (12% dividends + 8% appreciation − 0.3%) + 0.4% cash | 18.1% |

A stressed 70% security decline costs 63% of NAV. Insolvency could consume the entire invested sleeve. The killer regime is declining BTC, expensive refinancing, depleted cash and preferred distributions postponed together.

**Kill test.** Compare with bills and a duration-matched diversified preferred fund, using actual distributions. Randomize eligible entry quarters while preserving holding length. Require 20 quarterly decisions spanning at least three distinct credit-stress episodes, net excess over bills ≥4 points annually, excess over the preferred benchmark ≥2 points and drawdown ≤35%. Reject immediately if coverage cannot be reconstructed without future disclosures.

**Prior:** 12% probability of 15% CAGR, 61% of beating bills. At present this is an interesting credit study with unusually short history.

##### 2. USDG conversion dislocations — monetize a retail redemption privilege

**Thesis.** Purchase Global Dollar below par when Kraken's order book temporarily diverges from its separate dollar conversion facility.

**Nearest prior work.** `results/ROUND9.md:46-47` considered futures and ETF convergence. Here the retail account itself can execute a documented one-for-one conversion. There is no futures hedge, AP requirement or maturity.

**Source discovery.** Kraken's [free stablecoin conversions policy](https://support.kraken.com/articles/free-stablecoin-conversions), updated November 25, 2026, documents free USDG↔USD conversion for Kraken clients, with a $10 million daily limit in either direction. Its [Pro fee schedule](https://www.kraken.com/pro/fees) separately shows 0% maker and 0.01% taker for USDG at entry level. Both fetched.

[Launch specifications](https://blog.kraken.com/product/asset-listings/usdg-is-available-for-trading) establish trading from November 4, 2024 at 21:00 UTC, with five USDG minimum at launch. Verify the current minimum from `https://api.kraken.com/0/public/AssetPairs?pair=USDGUSD` and depth from `https://api.kraken.com/0/public/Depth?pair=USDGUSD`. Neither specific endpoint returned through my web access. The equivalent [USDC depth endpoint](https://api.kraken.com/0/public/Depth?pair=USDCUSD) did return a public book. Use [Kraken WebSocket v2](https://docs.kraken.com/exchange/api-reference/spot-websocket) prospectively, at `wss://ws.kraken.com/v2`.

There is no verified historical archive of simultaneous conversion availability and executable quotes.

**Who pays.** A seller using the order book despite a cheaper conversion route, possibly because of automation, account restrictions or urgency. Professional arbitrageurs should eliminate most gaps. The possible advantage is access to a subsidized retail facility at tiny scale.

**Frozen rule.** At each whole UTC minute inspect USDG/USD depth. Require valid checksum, quote age ≤2 seconds, enabled conversions and no outstanding USDG. Calculate executable VWAP for 50% of settled USD. Require VWAP ≤0.99940 and an independently displayed 1:1 conversion with no fee. Recheck after 30 seconds. Submit an immediate-or-cancel buy limited to 0.99940 and immediately convert any fill using the documented retail facility. Never exceed one attempt per hour or 50% NAV outstanding. If conversion fails, offer at the best bid after five minutes, liquidate at 30 minutes, and suspend until service has been continuously available for seven days.

No withdrawal, self-cross, maker queue assumption or stablecoin interest. Use the Kraken US eligibility restrictions, including its [current geographic exclusions](https://support.kraken.com/articles/where-is-kraken-licensed-or-regulated). Minimum experiment $100.

**Economics.** SOURCED taker fee 1 bp. ASSUMPTION additional execution allowance 1 bp, making 4 bp net per filled dollar at the threshold.

- Pessimistic — ten successes and one 3% impaired conversion cost approximately **−1.3%** of NAV.
- Base — 50 fills × 50% × 0.04% = **1.0%**. Annual fee and execution drag 0.5%.
- Upside — 250 fills × 50% × 0.08% = **10%**, with 2.5% drag.

Reaching 20% at the base spread requires **1,000 successful independent-sized fills annually**. I doubt they exist. A full depeg before conversion can lose 50% of NAV. The principal danger is a conversion facility becoming unavailable precisely when most valuable.

**Kill test.** Require 100 independent dislocation episodes separated by six hours of normalized pricing. Compare observed results against bills and timestamp-shifted executable books. Require net realized 3 bp per filled dollar, conversion success ≥99%, annualized NAV excess over bills ≥2 points, and no unresolved conversion. If fewer than 20 qualifying episodes occur in the first six months, terminate as economically irrelevant.

**Prior:** 2% and 16%.

##### 3. SOL validator selection — harvest differences in protocol revenue sharing

**Thesis.** Improve the return on an independently chosen SOL allocation by delegating to reliable validators that retain less of the rewards.

**Nearest prior work.** `tradelab/round4.py:638-660` treats staking as a common yield stream layered onto an ETH futures hedge. This proposal treats validator choice and realized delegation rewards as the object of research. There is no directional signal or hedge.

**Source.** [Solana staking documentation](https://solana.com/staking), [public RPC methods](https://solana.com/developers/docs/rpc/http), [vote accounts](https://solana.com/developers/docs/rpc/http/getvoteaccounts) and [minimum delegation](https://solana.com/docs/rpc/http/getstakeminimumdelegation). Documentation fetched. Use JSON-RPC POST `https://api.mainnet.solana.com` with `getEpochInfo`, `getVoteAccounts`, `getStakeMinimumDelegation`, `getInflationReward`, `getProgramAccounts` and `getBlockTime`. I did not execute RPC requests. Public archive depth and the earliest recoverable complete validator cross-section remain unverified.

For spot acquisition, [Kraken's SOL ticker](https://api.kraken.com/0/public/Ticker?pair=SOLUSD) returned data. Capture the account and commission history from January 2027 onward.

**Why it might persist.** Validators differ in uptime, commission and distribution of ancillary revenue. Passive delegates tolerate underpayment because of switching friction, custodial defaults and information costs. Protocol issuance dilutes unstaked owners. This is primarily an improvement over passive SOL ownership.

**Frozen rule.** At 12:00 UTC daily, obtain finalized epoch state. At the first observation after every eighth completed epoch, select validators with all eight epochs observed, commission ≤5%, at least 100,000 SOL delegated, no delinquency at any snapshot and median vote-credit production ≥99% of the cross-sectional median among active validators. Rank by median realized inflation rewards per delegated SOL from the sampled stake accounts over those epochs. Include only rewards observable by the cutoff. Break ties by vote-account address.

Delegate 90% of NAV equally to the top three distinct vote accounts, retaining 10% for fees and liquidity. Retain an existing eligible delegate unless its replacement improves annualized reward by 0.75 percentage points. Deactivate before redelegating, accrue no reward during downtime, and use the first finalized eligible activation. Missing data freezes existing assignments, with forced deactivation after two missed reviews.

Use a self-custodial native stake account if eligible. The live protocol minimum plus rent exemption applies separately to each delegation. Minimum capital is three such balances divided by 0.9 plus transaction reserve. At small balances use no reduced-validator substitute.

**Costs and scenarios.** ASSUMPTION — 0.8% acquisition, 0.8% eventual disposal, 0.2% annual operational drag from network fees and inactivity, four switches annually. Five-year amortized drag approximately 0.52 percentage points.

- Pessimistic — 90% × (0.55 × 1.04 − 1) − 0.52% = **−39.0%**.
- Base — 90% × (1.03 × 1.063 − 1) − 0.52% = **8.0%**.
- Upside — 90% × (1.30 × 1.08 − 1) − 0.52% = **35.8%**.

These are hypothetical SOL price and reward combinations. An 85% SOL drawdown would cost approximately 76% before rewards. Validator failure, key loss or extended network disruption compound the risk.

**Kill test.** Compare with randomly selected eligible validators, stake-weighted delegation and passive SOL. Require 50 nonoverlapping eight-epoch cohorts and 15 independent validator changes. Measure paired returns in SOL. Require ≥0.75 percentage points annual improvement after switching costs, positive median improvement across cohorts and randomization p<0.05. Separately compare USD CAGR with bills.

**Prior:** 34% and 50%. Most upside probability comes from SOL itself.

##### 4. Discounted cbETH redemption — get paid to tolerate an exit queue

**Thesis.** Buy transferable staked Ether below its documented conversion value, unwrap it and wait for standard unstaking.

**Nearest prior work.** `results/ROUND4.md:116-118` collects continuous ETH staking and futures funding. This mechanism purchases a discrete liquidity discount and exits through a contractual conversion process. It never shorts ETH.

**Sources.** Coinbase documents the [cbETH conversion endpoint](https://docs.cdp.coinbase.com/api-reference/exchange-api/rest-api/wrapped-assets/get-wrapped-asset-conversion-rate), [eligibility for unwrapping purchased cbETH](https://help.coinbase.com/en/coinbase/coinbase-staking/staking/wrap-unwrap-staked-eth), and [standard unstaking without an instant-exit fee](https://help.coinbase.com/en/coinbase/coinbase-staking/staking/stake-unstake).

The documentation and [CBETH-USD trading page](https://exchange.coinbase.com/trade/CBETH-USD) were accessible. These public requests did not return usable data here:

- `https://api.exchange.coinbase.com/wrapped-assets/CBETH/conversion-rate`
- `https://api.exchange.coinbase.com/products/CBETH-USD/book?level=2`
- `https://api.exchange.coinbase.com/products/ETH-USD/book?level=2`

Use the `amount` field, representing staked ETH units per cbETH. Historical conversion rates and queue lengths are unverified. Begin simultaneous capture prospectively. Do not use the latest conversion rate to reconstruct early discounts.

**Who pays.** Holders who need immediate ETH liquidity. Arbitrage desks can also convert, but face uncertain queue length, directional risk, balance-sheet usage and conversion restrictions.

**Frozen rule.** At 16:00 UTC daily calculate $d=1-A_c/(rB_e)$, where $A_c$ is the executable cbETH ask, $B_e$ the ETH bid and $r$ the official conversion rate. Require quotes less than five seconds old, conversion data less than 24 hours old, confirmed account eligibility and $d\ge4\%$. Commit 50% of settled USD, limited by depth within 10 bp. Unwrap immediately, request standard unstaking immediately and sell all resulting ETH at the next executable bid after release. Remain flat until completion. No new entry when the displayed processing estimate exceeds 30 days, is missing, or deposits/conversions are restricted.

Coinbase Advanced USD spot and the Coinbase staking facility are required. No margin. Use live product minimums and staking eligibility, including state restrictions. I could not verify a universal minimum. Experimental floor $500.

**Economics.** REPO stress cost 1.2% per spot transaction, `results/ROUND6.md:11-13`. ASSUMPTION additional combined spread 0.2%, total 2.6% per completed cycle.

- Pessimistic — two 4% discounts, 20% ETH declines during both queues → approximately **−18.6%**.
- Base — five 4.6% discounts, flat ETH → **5.0%** after 6.5% annual account-level trading drag.
- Upside — eight 6% discounts and mean 2% ETH appreciation in queue → **21.6%**.

The linear approximations slightly understate discount-to-redemption returns. A 60% ETH crash can cost 30% in one queue. Insolvency or unrecoverable conversion impairment can consume the invested half.

**Kill test.** Compare against buying ETH at identical timestamps and selling on the same release dates, and against cash. Require 30 distinct discount episodes, each separated by an intervening seven-day period below 1% discount. Pass only with annual incremental return ≥3 points over matched ETH, ≥2 points over bills, and lower 95% block-bootstrap confidence bound on redemption premium above zero.

**Prior:** 25% and 45%. Account-level return will be heavily driven by ETH exposure while waiting.

##### 5. IBIT long convexity — purchase large-move exposure without forecasting direction

**Thesis.** Test whether two-sided jumps in Bitcoin exceed the premium actually charged for short-dated listed options.

**Nearest prior work.** `tradelab/round4.py:544-549,564-592` modeled covered calls, protective puts, collars and put spreads against BTC holdings. Here there is no underlying position. Both directions are purchased together, and fills must come from actual US option quotes.

**Why it might persist.** Dealers or systematic option sellers may underprice discontinuous moves outside US trading hours. Conversely, buyers often overpay for precisely this feature. My prior is unfavorable.

**Data.** [Nasdaq IBIT option chain](https://www.nasdaq.com/market-activity/etf/ibit/option-chain) and [Cboe quotes](https://www.cboe.com/delayed_quotes/ibit/quote_table) were accessible as pages. I could not retrieve a validated historical chain. Cboe explicitly restricts automated extraction of that displayed table. Do not scrape it. I did not establish a free unrestricted historical executable-chain API. This is a **forward manual quote-capture experiment only**. REPO `tradelab/round4.py:548-549` places listed-option availability in November 2024.

**Frozen rule.** First regular US trading day of each quarter, 15:00 UTC. Select the standard IBIT expiration nearest 75 calendar days, restricted to 65–85 days, ties earlier. Choose the strike nearest the contemporaneous IBIT midpoint, ties lower. Buy one matching call and put simultaneously at a combined limit no higher than the sum of their observed asks, provided combined bid/ask width ≤5% of the midpoint and premium plus commissions ≤15% of NAV. Skip otherwise.

Close both five trading sessions before expiration at 15:05 UTC, using executable package bids. Never exercise deliberately, never sell uncovered options, never overlap quarters. Missing exit quotes trigger broker-assisted liquidation before expiration and an assumed total premium loss in the stress ledger.

[OCC specifications](https://www.theocc.com/clearance-and-settlement/clearing/equity-options-product-specifications) establish the standard 100-share multiplier. [Schwab](https://www.schwab.com/options/options-trading) lists $0.65 per online option contract. Options approval is required. Capital floor is $100(C_{\rm ask}+P_{\rm ask})/0.15$ plus fees. $2,500 is an illustrative minimum, often inadequate.

**Economics.** ASSUMPTION — four packages per year, average premium 12% of NAV, round-trip spread 4% of premium, $10.40 annual commissions at four completed packages. At $2,500, approximately 2.34% total drag. Assume cash contribution of 3.5%.

- Pessimistic — lose 50% of premiums on average → **−22.8%**.
- Base — lose 6% on gross premium value → **−1.7%**, approximately −1.8% allowing incidentals.
- Upside — earn 50% on gross premium value → **25.2%**.

Four consecutive total premium losses at 15% sizing compound to a 47.8% decline before interest. Repeated quiet markets are fatal.

**Kill test.** Against bills and a matched-premium randomized-quarter entry schedule using actual collected quotes. Require 32 independent expirations, ≥3 points net excess over bills and p<0.05, with no single expiration providing more than half of cumulative gains. Failure to obtain lawful quote coverage ends the idea.

**Prior:** 15% and 29%.

##### 6. Crypto-company odd-lot tenders — exploit an explicit small-account preference

**Thesis.** Participate in qualifying repurchases where small holders receive priority ahead of large, potentially prorated holders.

**Nearest prior work.** `results/ROUND9.md:38-39` considered forced index demand. Here payment follows legally specified tender terms and an explicit holding-size preference.

**Evidence.** An actual [MicroStrategy tender document](https://www.sec.gov/Archives/edgar/data/1050446/000119312520216338/d78323dex99a1v.htm) provides priority for qualifying holders of fewer than 100 shares tendering their entire position. Fetched. This proves the corporate-action mechanism, not a recurring post-Bitcoin Strategy opportunity.

[SEC historical indexes](https://www.sec.gov/search-filings/edgar-search-assistance/accessing-edgar-data) extend to 1994Q3. Use `https://www.sec.gov/Archives/edgar/daily-index/YYYY/QTRq/master.YYYYMMDD.idx`, filtering SC TO-I and amendments. The specific December daily file attempted was unavailable through web access. Issuer submissions endpoints responded.

**Who pays.** Issuers prioritizing administrative simplicity and larger holders facing proration. The edge has a genuine capacity ceiling of fewer than 100 beneficially owned shares per qualifying holder.

**Frozen rule.** Define the universe prospectively as US-listed issuers whose latest filed annual report shows either over half of revenue from crypto mining/exchange operations or over half of reported assets in digital assets. At 22:00 UTC each weekday inspect new cash issuer tenders. Require explicit odd-lot priority, a fixed offer or enforceable auction floor, at least ten trading sessions remaining, no financing contingency, no previous beneficial ownership and broker confirmation of participation.

At 15:05 UTC next session buy the smaller of 99 shares and 50% NAV divided by ask, only if the floor net of all fees exceeds purchase cost by 4%. Tender every share at the minimum qualifying price, at least five sessions ahead of the broker cutoff. One position at a time, prefer highest net floor spread. On cancellation sell at the next session's executable bid. No splitting positions across accounts.

Cash securities account. Minimum capital two times one share plus fees. Verify corporate-action charges individually. No assumed waiver.

**Economics.** ASSUMPTION — 0.2% round-trip execution allowance, $5 tender administration per completed event, $1,000 NAV, 50% deployed for one month.

- Pessimistic — one cancellation with a 20% stock decline, approximately **−6.8%** including idle income.
- Base — one 5% spread every four years, approximate incremental 0.4 points annually → **4.4%**.
- Upside — three 7% offers in a year, approximately **12%** including idle income.

Three events consume 1.8% of annual NAV in modeled direct costs. Cancellation and fraud can destroy 50% of account capital.

**Kill test.** Compare with ordinary prorated participation and bills. Require 25 independent issuer events across at least ten issuers, average net accepted return ≥3% and annual excess ≥2 points. Terminate the crypto-only study if fewer than five qualifying historical events can be verified.

**Prior:** 2% and 42%. This is the cleanest small-capacity mechanism here and potentially the least frequent.

##### 7. Fully paid crypto-equity lending — sell borrow scarcity

**Thesis.** Earn a share of short sellers' financing payments on fully paid crypto infrastructure equities.

**Nearest prior work.** `results/ROUND6.md:26-30` trades COIN and MARA against BITI following predicted business conditions. Securities lending monetizes ownership rights without changing positions in response to prices or business signals.

**Data and access.** [Robinhood's stock-lending terms](https://robinhood.com/us/en/support/articles/stock-lending/) document eligibility through account size, reported income or trading experience, whole-share requirements and compensation up to 15% of lending revenue. Fetched. The [MARA Robinhood borrow-rate page](https://chartexchange.com/symbol/nasdaq-mara/borrow-fee/?source=rh) returned dated observations, including zero borrow fees in late December. History inception is unverified.

Borrower quotes are an upper-bound input. Actual lender revenue requires account statements, which were not accessed. Consequently, public data can reject an implausible opportunity but cannot establish realized revenue.

**Frozen rule.** First trading session each January at 15:05 UTC purchase equal dollar amounts of COIN, MARA and RIOT, 30% of NAV each, whole shares. Hold for twelve months, enable fully paid lending if eligible, and keep the remaining 10% in cash. Exclude any position if one share exceeds its allocation. Annual rebalance only. Record actual monthly rebates separately. No margin borrowing or reinvesting against loaned securities. Exit on delisting at realized recovery. No replacement.

Minimum workable capital is the largest individual share ask divided by 0.30. This may exceed $100 substantially. Brokerage approval and actual lending allocation are required.

**Economics.** ASSUMPTION — 0.2% annual execution drag, four to six stock orders, 50% loan utilization and 10% gross borrow cost in the base illustration. At Robinhood's sourced maximum share of 15%, additional return is $0.9×0.5×0.10×0.15=0.675\%$.

- Pessimistic — equities −50%, zero lending → **−44.8%**.
- Base — equities +4.7%, modeled lending and cash → **5.1%**.
- Upside — equities +30%, 30% borrow rate and 80% utilization → **30.4%**.

A permanent 80% equity decline costs approximately 72%. Short sellers may have unusually good reasons to borrow scarce shares.

**Kill test.** Benchmark exactly the same positions without lending. Require 36 nonoverlapping monthly statements and 12 substantially different borrow-demand episodes. Require incremental 2% annually after any lost dividends, fees and withholding differences. Reject before trading if public borrow quotes imply under 2% even with 100% utilization and maximum revenue sharing.

**Prior:** 25% and 39%, almost entirely equity risk. I expect this to fail the incremental hurdle.

##### 8. Three-book spot arbitrage — test executable currency-cycle consistency

**Thesis.** A closed USD→BTC→ETH→USD conversion occasionally returns more dollars than it consumes after trading costs.

**Nearest prior work.** `results/SWEEP.md:3` includes pairs trading, and `results/ROUND9.md:46` includes futures convergence. This is an instantaneous three-leg identity with no estimated mean, holding-period forecast or short position.

**Sources.** Kraken's [BTC/USD book](https://api.kraken.com/0/public/Depth?pair=XBTUSD) and [ETH/BTC book](https://api.kraken.com/0/public/Depth?pair=ETHXBT) returned public depth. The [ETH/USD ticker](https://api.kraken.com/0/public/Ticker?pair=ETHUSD) and [pair metadata](https://api.kraken.com/0/public/AssetPairs?pair=ETHUSD) responded. ETH/USD depth did not. These independent responses were asynchronous and cannot establish an arbitrage.

Use WebSocket v2 `book`, depth 10, and follow [checksum verification](https://docs.kraken.com/exchange/guides/websockets/book-checksum-v2). No verified historical synchronized archive. Use prospective collection only.

**Who pays.** Urgent traders crossing individual books faster than liquidity providers can update quotes. Professional competition and retail fees make this an intentionally demanding negative control.

**Frozen rule.** At every UTC second simulate both cycle directions using depth for exactly 25% of NAV, rounding down each intermediate quantity and charging the published taker fee on each leg. Require all books younger than 250 milliseconds and post-fee proceeds ≥100.5% of input. Wait one second and repeat. If still eligible, execute sequential immediate-or-cancel orders, limiting each price to the observed depth boundary. Convert residual inventory directly back to USD immediately after any failure. One cycle per minute, no concurrent exposure.

Kraken Pro US spot only. Require all three live order minimums. The retrieved ETH/USD metadata showed 0.002 ETH, while Kraken's [general minimum documentation](https://support.kraken.com/in/articles/360001389303-overview-of-cryptocurrency-minimums) provided different illustrative minimums. Use current instrument metadata and the more restrictive applicable trading rule. Experimental capital $250.

**Economics.** Kraken's [updated fee-tier document](https://support.kraken.com/articles/cross-platform-fee-tier-changes) shows a starting 0.80% spot taker fee. Verify the exact account schedule before testing. Three such charges consume approximately 2.38% of cycled dollars before additional slippage.

- Pessimistic — four incomplete cycles losing 2% each on the deployed quarter → **−2%**.
- Base — no executable opportunities → **0%**.
- Upside — 40 successful 0.5% net cycles × 25% → **5%**, requiring roughly 24% of NAV annually in gross fee payments at the starting tier.

A failed leg during a market halt could cost the entire 25% sleeve.

**Kill test.** Require 200 dislocations separated by at least ten minutes, ≥95% simulated completion after the one-second delay, net excess over bills ≥3 points and positive profitability under twice the measured latency. Compare with independently time-shifted books to expose false arbitrage from stale data. Kill after 90 days without ten qualifying opportunities.

**Prior:** below 1% and 2%. This is worth implementing only if reliable book infrastructure already exists.

---

#### 5. What Trading Lab is doing wrong

Ranked by the likelihood that fixing each problem could reverse an investment conclusion.

##### 1. The portfolio accounting changes the strategy being measured

**CONFIRMED — highest priority.**

`tradelab/sweep.py:156-166` forward-fills monthly target weights, multiplies them by daily returns and charges turnover only when the target table changes.

Suppose a $100 portfolio starts with $50 long and $50 short. The short doubles and the long stays flat. Equity falls to $50. The next day's fixed-weight calculation assumes $25 long and $25 short. The actual untraded portfolio still has $50 long and $100 short exposure.

That discrepancy is enormous precisely in the environments driving cross-sectional crypto returns.

`tradelab/friend.py:64-86` already contains a materially better drift treatment. Its fee deduction and extreme-loss handling still need refinement.

**Fix.** One event-driven quantity ledger for every study. Track units, cash, contracts, mark-to-market P&L, fees, funding, collateral and liquidation. Recompute the original winner before investigating more variants. Report both economically distinct implementations if daily target restoration is intended.

##### 2. The US futures funding evidence is substantially weaker than the labels suggest

**CONFIRMED.**

`tradelab/friend.py:154-181,182-212` omits funding from both the real-price and spot-proxy futures families.

`tradelab/data/coinbase_fut.py:76-84` estimates daily funding from a seven-day rolling mean of closing premiums. `tradelab/round4.py:1030-1036` fills missing US estimates with Binance funding.

Coinbase's [actual documented mechanism](https://help.coinbase.com/en/derivatives/perpetual-style-futures/funding-rate) uses twenty three-minute observations per hour, scaling and smoothing with the previous hourly rate. A closing premium is an imperfect proxy.

The distinction matters for the reported 8.3% hedged-staking return in `results/ROUND4.md:117`. That estimate also assumes margin earns interest, and `tradelab/round4.py:646-660` omits the changing spot/futures basis from daily P&L. The earlier implementation in `tradelab/strategies/carry.py:41-46` explicitly includes the price difference.

**Fix.** Require actual contract settlements for investable performance claims. Separate Binance proxy history, reconstructed US funding and observed US settlements into three series. Include variation margin and both legs' marks. An unavailable series is missing evidence.

##### 3. The holdout has become a shared development dataset

**CONFIRMED.**

The original sweep explicitly declares candidates, `tradelab/sweep.py:399-405`. Later rounds expanded the research using outcomes from the same era. Round seven correctly acknowledges contaminated 2026 data, `results/ROUND7.md:22-23`. FRIEND deliberately fits that year.

Round four's five selected candidates subsequently lost approximately 22%, 3%, 7%, 43% and 35%, `results/ROUND4.md:51-55`. This should materially update expectations about the search process.

**Fix.** Label everything through 2026 exploratory, including old periods newly inspected after a recent result prompted a hypothesis. Freeze the research queue, data sources and evaluation dates. A promising 2027 result cannot simultaneously select the winning strategy and independently validate it. Reserve a subsequent confirmation period.

##### 4. The project has considerable selection pressure and very little statistical power

**CONFIRMED methods; ASSUMPTION power illustration.**

`results/ROUND5.md:3` reports 12,441 cumulative variants. `tradelab/sweep.py:391-396` uses a deflated-Sharpe approximation incorporating trial count, skewness and kurtosis. `tradelab/round4.py:753-758` combines cumulative trial count with the current round's Sharpe variance.

This is useful skepticism. The numerical probability should not be interpreted as a calibrated posterior. Thousands of correlated moving-average rules are not thousands of independent hypotheses. Adaptive idea generation also introduces selection that a fixed-grid correction misses.

Consider a genuine 20% arithmetic annual return against 4% bills, with 40% annual volatility. Assume independent Gaussian annual excess returns, known volatility and a one-sided 5% test.

$$
\text{Power}(T)=\Phi(0.4\sqrt{T}-1.645)
$$

| Years | Approximate power |
|---:|---:|
| 1 | 11% |
| 3 | 17% |
| 5 | 22% |
| 10 | 35% |
| 20 | 56% |
| 39 | 80% |

This optimistic calculation already shows why a real edge can fail. Serial dependence, regime changes and multiplicity worsen the problem. CAGR and arithmetic return also differ substantially at crypto volatility.

Round six effectively requires several favorable outcomes simultaneously, `tradelab/round6.py:417-425`. The 30% drawdown constraint can reject a profitable high-risk strategy even when its return estimate is correct.

**Fix.** Maintain two decisions. First, whether evidence supports positive incremental expected return. Second, whether risk and capital requirements suit this particular account. Use hierarchical families, paired returns and joint block-bootstrap maximum statistics. Publish uncertainty intervals and classify underpowered findings as inconclusive.

##### 5. Random portfolios are not always economically comparable

**CONFIRMED.**

The often-cited 1.6% random exceedance rate comes from `results/ROUND3.md:36-41`.

`tradelab/round3.py:134-155` preserves some important features such as the universe and BTC scaling. It omits funding and applies a flat 13 bp charge. The leader uses liquidity-tiered costs and signed funding, `tradelab/sweep.py:156-166`.

A further discrepancy appears in `tradelab/round3.py:110-130,216-220`. The comparison uses the day-one implementation, whereas the original winner rebalances at month-end.

**Fix.** Construct randomized target portfolios conditional on identical dates, liquidity buckets, gross exposure, turnover, contract sizes, funding availability and survivorship. Run every null through the same execution function as the strategy. Include a second null matching market beta, because a return-ranked short book can contain substantial systematic risk.

##### 6. The point-in-time universes and missing observations need stronger controls

**CONFIRMED implementation; SUSPECTED magnitude.**

The Binance loader commendably enumerates archived symbols, `tradelab/data/universe.py:20-56`. The sweep prefilters assets that ever reach the top 150, `tradelab/sweep.py:45-54`. That prefilter is not automatically lookahead for a correctly implemented top-100 rule. Its interaction with history requirements deserves testing.

The more serious issue is that missing monthly files are skipped in `tradelab/data/binance.py:55-65,76-87`, and missing returns and funding can become zero.

Coinbase's universe starts from today's product catalog, `tradelab/data/coinbase.py:24-30,59-81`. Forward and backward availability identify internal gaps. FRIEND also assigns slippage using the last 400 observations across the whole study, `tradelab/friend.py:129-131`.

Finally, `tradelab/friend.py:75-81` applies a −30% underlying return to disappearing coins. This creates a favorable return for an outstanding short even when the disappearance is an outage.

**Fix.** Archive daily product catalogs, listing announcements, trading restrictions and final settlements. Distinguish a data outage, nontrading day, suspension, token migration and bankruptcy. Require contemporaneous liquidity classifications. Include pessimistic delisting and inaccessible-collateral scenarios.

##### 7. Several execution assumptions permit trades at prices unavailable when the signal becomes known

**CONFIRMED mechanics; SUSPECTED realized bias.**

`tradelab/round6.py:202-209` describes trading at the next close but shifts the signal once against close-to-close returns. A signal known at Tuesday's close earns Tuesday-close-to-Wednesday-close performance. A genuine Wednesday-close execution begins earning on Thursday.

`tradelab/round7.py:218-222` explicitly fills signals at their observed closing bar. Its stop logic does handle unfavorable opening gaps, `tradelab/round7.py:236-248`, which is a useful improvement.

Round nine's VIX winner is particularly problematic. `tradelab/round9.py:261-269` uses the closing VIX and assumes the stock position was bought at that close. Round eight correctly inserts an additional delay, `tradelab/round8.py:74-77`. [Cboe's dissemination notice](https://datashop.cboe.com/new-product-launch-high-level-option-sentiment-10222021) confirms the later calculation window.

**Fix.** Separate observation, publication, order and fill timestamps. Default to the next executable quote. For bar-only studies, delay a complete bar. Charge taker fees unless a conservative queue model demonstrates maker fills.

##### 8. Benchmarks and pass criteria change between rounds

**CONFIRMED.**

Round six matches a constant fractional coin allocation, `tradelab/round6.py:429-433`, but the equity hedges explicitly bypass that benchmark, lines 479–482. The pass function also requires a delayed-cost result in addition to its reported stressed criteria. Its expression `(worst_drop_stressed or -1)` inadvertently penalizes an exact zero drawdown, lines 422–425.

Round nine computes later matched performance but only requires the matched benchmark in the early period, `tradelab/round9.py:344-362`. Its combination is evaluated against SPY at full exposure, lines 409–413, despite containing several assets and leverage.

**Fix.** Require three permanent benchmarks for every strategy: investable cash, a passive economic alternative and a risk/exposure-matched alternative. Specify the primary comparison before seeing returns. Use actual interest available to the account. Evaluate levered combinations against an equally financed, volatility-matched passive mix.

##### 9. Paper trading can reproduce backtest errors instead of measuring execution

**CONFIRMED.**

`tradelab/paper.py:60-80` supplements this month's prices with daily archives but loads funding only through the previous completed month and fills missing values with zero. Lines 93–105 also restore target weights daily and can exclude the opening transaction charge when the position was established immediately before the reporting boundary.

`tradelab/paper_hedged.py:89-102,112-132` annualizes a sampled funding rate or substitutes a rolling closing premium, supplies fallback staking and cash yields and compounds only logged dates. It does not maintain a trade-by-trade USD and contract ledger.

**Fix.** Make prospective paper trading an immutable observation exercise. Record every scheduled decision, missing feed, rejected order, hypothetical partial fill, cash movement and settlement. Maintain separate $100, $1,000 and $3,000 ledgers with actual minimums. Never revise yesterday's displayed equity silently when a bulk archive arrives. Publish an explicit reconciliation.

##### 10. The 20% objective encourages the wrong search direction

**CONFIRMED design; SUSPECTED behavioral impact.**

Round five announces the objective in `results/ROUND5.md:1`. Round nine requires its designated twenty-percent result to clear 20% in every selected historical segment, `tradelab/round9.py:360-362`.

A strategy with genuine 20% expected return should frequently deliver less than 20%. Requiring the target in every segment selects unusually smooth historical luck, unusually favorable regimes or underestimated risks.

`tradelab/metrics.py:12-21` also uses the conventional independent-observation t-statistic and omits initial wealth from the running drawdown maximum. That understates losses beginning on the first observation and overstates precision when returns cluster.

**Fix.** Optimize expected excess return per unit of downside risk after realistic implementation. Include initial wealth in drawdown. Report calendar span, independent bets, block-bootstrap uncertainty, worst liquidity demand and compounded after-cost wealth. Treat 20% as a scenario, with its required risk clearly stated.

---

#### 6. Ideas rejected before testing

- **Basic US perpetual momentum** — already under investigation, with overlapping historical work in rounds three and FRIEND.
- **Another BTC/ETH long-short trend ensemble** — selecting the 50-day rule after its two exceptional years repeats the current selection problem.
- **Leveraged hedged ETH** — actual US funding, collateral and liquidation remain unresolved.
- **Token unlock shorts** — no complete free, point-in-time unlock calendar verified.
- **ETF creation-demand rotation** — no independently verified free historical announcement feed overcoming the round-six and round-nine objection.
- **MSTR common-stock premium arbitrage** — unreliable historical holdings alignment, plus shorting constraints.
- **IBIT NAV discount scalping** — institutional creation/redemption competition and retail execution costs.
- **Calendar-based option expiry effects** — previously considered, with inadequate executable options history.
- **Generic USDC lending** — `results/ROUND2.md:62-67` already reports 3.6% and 4.2% on Aave against 4.2% bills in both corresponding periods.
- **Crypto news sentiment models** — revision, publication timestamp and historical corpus problems dominate the attractive narrative.
- **DeFi liquidation bots** — sophisticated competition, transaction ordering and failed-transaction costs overwhelm the small-account premise.
- **Additional international exchange signal grids** — more predictive discoveries would still face the unresolved US implementation gap.

---

#### 7. Final recommendation

I would allocate the next research effort approximately as follows, entirely as an **ASSUMPTION** about priorities.

- **50%** to correcting the original winner's quantity accounting, null portfolios and settlement treatment.
- **25%** to establishing a genuinely executable prospective US market dataset.
- **25%** to the first three mechanisms in this report.

The most informative result in round six is arguably the miner-recovery rule, `results/ROUND6.md:44`. Its stressed CAGR was 25.3%, drawdown 25.2%, and there were only five entries. It failed the project's consistency requirement. Five entries cannot establish that a 25% edge exists, and the consistency failure cannot establish that it does not. The proper classification is insufficient evidence.

For this account, a verified 7–10% return mechanism with transparent risks would already be a useful discovery. The historical hedged-ETH estimate and the preferred-credit scenario are the closest candidates in that category, with substantial unresolved risks in each.

The route to 20% probably involves accepting substantial cryptocurrency beta, concentrated credit exposure, leverage or a capacity-constrained operational advantage. Of those, the last is the most intellectually attractive. The necessary frequency and execution quality have yet to be demonstrated.

**I would keep the money in an appropriate cash benchmark while investigating. I would not promote any of these eight proposals, or the existing 2026 winners, to live capital on the present evidence.**
