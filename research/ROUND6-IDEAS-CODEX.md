# Round 6 ideas from a second model (Codex)

Dec 31, 2026. Research only. **No strategy here has been backtested.** Every forecast is Codex's assumption, not a result.

The Codex CLI (gpt-6.3-astra) read the round 1-5 reports, dashboard data and code read-only and proposed 12 strategies.
Claude measured how often each signal fires and sent the counts back once. Codex then dropped nine and added seven, leaving
**10 strategies**. Where Codex's text conflicts with "Checks by Claude", use the checks.

## Checks by Claude

### Can any of these make 20% a year?

**Only in a good case.** Codex's own base cases run from 1% to 12% a year. Its highest chance of 15%+ a year over five
years is 34%, and it gives none of the 10 a better-than-even chance of beating QQQ. Every upside case near 20% was built
to reach that number. Nine of the 10 use 2x or 3x funds (#4 also uses a volatility fund); R3 uses single-country funds.

### The 10 strategies

Rules for #2, #4 and #8 are in Part 2; their cash and cost updates are in Part 1. Rules for R1-R7 are in Part 1.

| | Strategy | Funds | Codex base / upside / bad case | Planned worst drop | Main problem found |
|---|---|---|---|---|---|
| #2 | Three-market trend, long or inverse | SSO/SDS, UBT/TBT, UGL/GLL | 9% / 20% / -12% | 25-40% | UBT trades only about $1.1M a day |
| #4 | Sell volatility when the VIX curve is calm | SVXY, SSO | 11% / 21% / -25% | 45-70% | An overnight shock beats the exit rule |
| #8 | Turn of the month | UPRO | 12% / 21% / -16% | 25-40% | Published effect may have faded |
| R1 | Cut stock leverage when volatility rises | UPRO, DBMF | 11% / 21% / -19% | 35-55% | Too few switches to prove the timing works |
| R2 | Small-cap value plus gold | AVUV, GLD, UGL | 8% / 20% / -22% | 35-55% | Too few switches; 2x gold used less than assumed |
| R3 | Emerging markets by dollar direction | EWZ, FXI, INDA | 8% / 21% / -21% | 45-65% | Upside falls to about 18% at measured exposure |
| R4 | Bonds or commodities by inflation expectations | TMF, DBC | 6% / 21% / -24% | 50-70% | TMF lost about 15% a year over 10 years |
| R5 | Small caps or defensive stocks by breadth | TNA, USMV | 8% / 20% / -27% | 50-70% | TNA made only 1.7% a year over 10 years |
| R6 | Financials leverage by yield curve | FAS, XLF | 10% / 22% / -32% | 55-75% | Curves also steepen in recessions |
| R7 | Oil leverage by futures carry | UCO, USO | 1% / 21% / -35% | 60-85% | Signal has been on 92% of weeks since 2022 |

#2, R3, R4 and R7 don't need US stocks or Bitcoin to rise, though #2 held its long-stock side in 83% of months.

### What to test first

Codex ranks R1, R2, then #2. **I'd run #2, #8, then R1:**

1. **#2:** history since 2010, 91 direction changes, and it can profit from falling stocks and bonds. Check UBT's real spread first.
2. **#8:** 12 events a year since 2009, so there is enough data to reject it.
3. **R1:** the best odds by Codex's estimate, but judge it as a stock and managed-futures mix. The timing can't pass yet.

R1 and R2 each have fewer than 20 independent entries so far, against Codex's own minimum of 30. R7 is the weakest: its
carry measure includes the interest USO earns on collateral, which probably helps keep it switched on when rates are high.

### Exposure: what Codex expected and what the data shows

Signals only; no strategy returns were computed. Rules as written, through Dec 30, 2026.

| | Expected in main state | Measured | Since 2022 | Switches a year, expected / measured |
|---|---|---|---|---|
| R1, 75% UPRO | 67% | 78% | 79% | 6 / 3.3 |
| R2, UGL instead of GLD | 50% | 31% | 28% | 6 / 2.4 |
| R3, dollar weakening | 50% | 40% | not split | 8 / 7.8 (changes of fund) |
| R4, TMF | 50% | 47% | 53% | 6 / 5.0 |
| R5, TNA | 50% | 46% | 48% | 11 / 11.2 |
| R6, FAS | 50% | 47% | 57% | 6 / 6.7 |
| R7, UCO | 50% | 44% | 92% | 6 / 4.3 |

Putting measured exposure and turnover into Codex's own return assumptions:

- **R1:** about 12% base, 24% upside, -22% bad case. More time in UPRO widens both ends.
- **R2:** about 8% base, 19% upside, -21% bad case.
- **R3:** about 6% base, 18% upside, -20% bad case. It no longer reaches 20% in the upside case.

First-draft ideas that were invested far less than Codex assumed, now dropped:

| First draft | Assumed invested | Measured |
|---|---|---|
| 3 Credit and small caps | 65% | 36% |
| 5 Bitcoin ETF accumulation | 55% | 18%, 4 entries ever |
| 6 Gold monetary regime | 60% | 17% |
| 7 Energy margins | 45% | 24% |
| 9 Treasury carry | 60% | 28% |
| 11 Yen carry | 75% | 34% |

### Round 5 critique

Claude read the code behind Codex's round 5 findings marked CONFIRMED and found no errors in them. Line numbers refer to the round 5
code in [bhianerd/trading-lab#7](https://github.com/bhianerd/trading-lab/pull/7).
Claude then reran round 5's rules on fresh Yahoo prices and matched its saved yearly returns, apart from small 2026 differences.

**The lookback error matters most.** "126-day" and "50-day" are calendar days, about 87 and 35 trading days. The dashboard
calls the first one 6 months, but it is about 4. With dividends included:

| Rule | Lookback (calendar days) | 2022 | 2026 |
|---|---|---|---|
| Nasdaq/S&P/gold/Treasuries, best one | 126, as tested | -7% | +14% |
| same | 182, a true 6 months | -18% | -5% |
| 3x S&P trend, weekly | 50, as tested | -12% | +14% |
| same | 72, a true 50 trading days | -42% | +10% |

**The +14% rule isn't a 20% strategy.** Across 11 lookbacks from 91 to 210 calendar days it made 6-14% a year over 2018-26.
QQQ made 18%. These reruns use 2026 data, so they count as diagnosis, not as new evidence for any setting.

**These errors are real but small here:**

- **Free daily rebalancing** in the two-asset rotations: under 1 point a year in 2022-25 and in 2026.
- **Missing dividends:** usually under 1 point a year for the rotations, up to about 3 for one of them, and up to about 9 for the UPRO trend rules.
- **Trading at the same close that sets the signal:** acting one session later changes the UPRO rule from 19.1% to 18.4% a year in
  2022-25, but from 9% to 16% in 2026, so single-year results are fragile.

### Other claims

- **Fund returns:** the 5- and 10-year figures Codex quoted for UWM, DIG, UGL and YCS match Yahoo to within 0.1 point.
- **Tickers and start dates:** every fund exists. Yahoo prices begin within about three weeks of the stated inception dates.
- **Arithmetic:** all base and bad cases, and the first draft's 20% hurdles, recompute correctly from the stated inputs.
- **Liquidity:** all funds traded by R1-R7 clear Codex's $5M-a-day minimum. UBT, used by #2, doesn't.
- **Data:** all the FRED series loaded with `curl`, but the repo's own downloader timed out on the ten it tried. Fix that first.
- **Sources:** most links loaded. Wiley, ScienceDirect, SEC, EIA, Fidelity, Invesco, Direxion and YCharts block scripts, so those
  weren't checked. Claude checked that the other pages exist, not that each paper supports the claim beside it.
- **Not checked:** fractional-share eligibility, real 9:35 a.m. spreads, expense ratios, tax notes and Codex's probabilities.

2026 data has been used, so only results from January 2027 onward count as clean evidence.

## Part 1: Codex's revised report (use this one)

Codex's text is unedited apart from heading levels and math formatting.

### Trading Lab — Round 6 revised research proposals

**December 31, 2026 | US retail cash account | Paper trading only**

#### Executive assessment

The exposure measurements substantially change my recommendations. My original report overestimated how frequently several signals would invest and underestimated the conditional returns necessary to compensate for inactivity.

I withdraw nine of the twelve original proposals and retain three. I propose seven replacements, producing a final research queue of **ten strategies**.

My first three experiments would be:

1. **R1 — Volatility-managed equities and managed futures**
2. **R2 — Small-cap value and leveraged gold**
3. **#2 — Three-market directional trend**

The revised proposals emphasize continuous participation, diversification, capital efficiency and independently motivated changes in risk exposure.

Three replacements can succeed without rising US stocks or Bitcoin. None requires cryptocurrency exposure, account-level borrowing, individual stock selection or historical options chains.

**The 20% objective remains an upside case.** My highest base-case forecast is approximately 11.6%. Forcing every strategy's central forecast toward 20% would require substantially more optimistic assumptions than the evidence supports.

I inspected the repository's earlier strategy families and implementation code. I used your activity measurements without calculating new strategy returns.

---

#### 1. Revised accounting assumptions

##### Cash

Use [BIL — State Street SPDR Bloomberg 1–3 Month T-Bill ETF](https://www.ssga.com/us/en/individual/etfs/state-street-spdr-bloomberg-1-3-month-t-bill-etf-bil), inception May 25, 2007.

- **Historical cash:** actual BIL total returns, including distributions.
- **Pre-inception proxy:** rolling 91-day Treasury bills using [DTB3](https://fred.stlouisfed.org/series/DTB3), converting discount quotations into purchase prices. Label synthetic results separately.
- **Planning assumption:** 3% annual log return after embedded expenses.
- **Trading cost:** 2 basis points per one-way BIL transaction.

All proposed common evaluation periods begin after BIL's inception.

Let $`f`$ denote invested time, $`g`$ annualized conditional log return, $`b`$ annualized bill log return and $`c`$ annual trading expenses.

```math
\mathrm{CAGR}\approx\exp(fg+(1-f)b-c)-1
```

Consequently,

```math
g_{20}=\frac{\log(1.20)+c-(1-f)b}{f}
```

For event strategies, substitute annual event count times average event log return for $`fg`$.

All forecasts below are pre-personal-tax and net of modeled transaction costs. Fund-level return assumptions already incorporate management expenses, financing, futures roll and daily leverage effects.

##### Evidence labels

- **SOURCED** means published research, issuer documentation or public data.
- **REPO** means information established by inspecting the repository.
- **MEASURED** means your supplied exposure and activity measurements.
- **ASSUMPTION** covers forecasts, execution expenses, future turnover, probabilities and drawdown estimates.

No scenario below is a newly calculated historical strategy result.

---

#### 2. Decisions on the original twelve

##### Strategies to retain

The original signals, thresholds, observation schedules, position sizes and holding periods remain frozen.

| Strategy | Decision | Measured activity | Annual friction | Required for 20% |
|---|---|---:|---:|---:|
| #2 Three-market trend | Keep | 100%, 3.7 trades before drift | 0.45% | 18.68% portfolio log |
| #4 Volatility insurance | Keep | 61%, 12.6 entries | 2.54% | 32.14% conditional log |
| #8 Turn of month | Keep | 12 events | 1.68% | 1.46% log per event |

##### #2 — Three-market directional trend

**Keep.** This is the strongest surviving diversification experiment. Monthly directional decisions across equities, Treasuries and gold permit participation through falling markets.

MEASURED switching turnover is substantially lower than I expected. Allow another 0.8 full-account-equivalent one-way trades annually for restoring sleeve weights, giving 4.5 trades at 10 bp.

| Scenario | ASSUMPTION arithmetic | CAGR |
|---|---|---:|
| Base | $`9-0.45=8.55\%`$ | 8.9% |
| Upside | $`19-0.45=18.55\%`$ | 20.4% |
| Pessimistic | $`-12-0.45=-12.45\%`$ | −11.7% |

The upside requires sustained directional opportunities across several markets. The published evidence for [time-series momentum](https://www.aqr.com/Insights/Research/Journal-Article/Time-Series-Momentum) is stronger than the evidence for this particular six-ETF implementation.

Retain the original 35% drawdown limit and 0.65 Sharpe admission threshold. Report results separately for equities, duration and gold. Verify executable spreads particularly carefully for UBT and GLL.

##### #4 — Volatility insurance with a curve veto

**Keep, subject to unusually strict tail-risk scrutiny.**

Use 25.2 annual risk-asset trades, another 0.3 equivalent drift trades at 8 bp and 25.2 BIL transactions at 2 bp. Total annual friction is approximately 2.544%.

| Scenario | ASSUMPTION arithmetic | CAGR |
|---|---|---:|
| Base | $`0.61(20)+0.39(3)-2.544`$ | 11.4% |
| Upside | $`0.61(33)+0.39(3)-2.544`$ | 20.6% |
| Pessimistic | $`0.61(-45)+0.39(3)-2.544`$ | −25.0% |

The upside requires approximately 39% geometric annualized performance while active. That is demanding, although achievable during prolonged favorable volatility conditions.

The [SVXY factsheet](https://www.proshares.com/globalassets/proshares/fact-sheet/prosharesfactsheetsvxy.pdf) confirms the February 2018 objective change. Continue to exclude earlier performance.

Retain the original drawdown and best-twelve-month exclusion tests. Separately report losses around overnight volatility shocks. The two-session information lag is particularly consequential here.

##### #8 — Turn-of-month equity exposure

**Keep.** Its publication history, predetermined timing and twelve annual events justify a test.

Four sessions per month imply $`48/252=19.05\%`$ invested time. Annual friction becomes $`24(0.05+0.02)=1.68\%`$.

| Scenario | ASSUMPTION arithmetic | CAGR |
|---|---|---:|
| Base | $`12(0.85)+0.8095(3)-1.68`$ | 11.6% |
| Upside | $`12(1.50)+0.8095(3)-1.68`$ | 20.6% |
| Pessimistic | $`12(-1.50)+0.8095(3)-1.68`$ | −15.8% |

The revised hurdle corresponds approximately to 0.49% underlying equity appreciation per four-session window before leverage effects.

[McConnell and Xu](https://rpc.cfainstitute.org/research/financial-analysts-journal/2008/equity-returns-at-the-turn-of-the-month) establish a historical calendar anomaly. Their results do not establish persistence at the proposed opening-price execution times.

Retain the original randomized-window test and require the effect to survive doubled execution costs.

##### Remaining decisions

| # | Decision | Reason |
|---|---|---|
| 1 | Drop | Four thinly traded sector funds undermine the frozen universe and assumed execution costs. |
| 3 | Drop | 36% invested requires 48.3% conditional log return. |
| 5 | Drop | 18% invested requires 88.8%, with only four historical entries. |
| 6 | Drop | 17% invested requires 98.3% conditional log return. |
| 7 | Drop | 24% invested requires 71.1%. |
| 9 | Drop | 28% invested requires 59.2%, rising to approximately 95.6% at 17% exposure. |
| 10 | Drop | Requires 2.90% log return per approximately hedged event, compounded by sector liquidity problems. |
| 11 | Drop | 34% invested requires 53.9%, with weak liquidity in both instruments. |
| 12 | Drop | Requires 3.77% log return per ten-session event. |

These hurdles use measured activity, original risk-asset execution assumptions and the additional cost of trading BIL.

**#1 remains economically interesting.** At 5.3 equivalent trades, its minimum modeled annual friction falls to 0.795% before drift adjustments. The original 14% gross log assumption would produce approximately 14.1% CAGR before those adjustments. Nevertheless, removing illiquid constituents would constitute a different strategy.

**#12 also deserves an explicit correction.** Its 65 observations over fifteen years provide approximately 4.33 events annually. Including bills, the original base assumption produces 9.2% CAGR. The upside hurdle requires a remarkably large predictable post-announcement move. The [New York Fed evidence](https://www.newyorkfed.org/research/staff_reports/sr512.html) concerns a different timing effect.

I would retire these nine specifications without further parameter searches.

---

#### 3. Frozen conventions for all seven replacements

These conventions are incorporated into each replacement's nine fields.

##### Execution

- Use completed US trading sessions and the [NYSE calendar](https://www.nyse.com/trade/hours-calendars).
- Weekly decisions occur at 6 p.m. ET on the week's final trading session. Execute at 9:35 a.m. next session.
- Approximate historical execution using the following session's opening price plus modeled friction.
- Start with $100. Use eligible fractional shares rounded down to 0.001 shares, with a $1 minimum adjustment. [Fidelity's fractional-share documentation](https://www.fidelity.com/learning-center/trading-investing/fractional-shares) establishes the general facility. Eligibility for every fund remains unverified.
- Sell before buying and observe applicable [settlement restrictions](https://www.investor.gov/introduction-investing/investing-basics/glossary/settling-securities-transactions-t1).
- Hold actual quantities between scheduled changes. Restore specified multi-asset weights monthly and immediately following a regime change.
- All residual capital goes into BIL when the minimum order permits.
- Use total-return levels for signals. Apply actual splits and distributions exactly once. Alphabetical order resolves ranking ties. Equality selects the lower-risk branch unless specified otherwise.
- Missing required signal observations send affected capital into BIL. Missing execution prices postpone and flag orders. Never manufacture zero returns for missing observations.

##### Data and liquidity

**P:** Free daily Yahoo chart data, requesting opening prices, closes, volume, splits and distributions. Example [UPRO daily chart endpoint](https://query1.finance.yahoo.com/v8/finance/chart/UPRO?range=max&interval=1d&events=div%2Csplits).

**F:** [FRED CSV downloads](https://fred.stlouisfed.org/graph/fredgraph.csv?id=T10Y3M), substituting each specified identifier. Use observations dated ten completed US sessions before decision time, carrying any unavailable observation forward at most three additional sessions. Apply lookbacks to this lagged series.

REPO: `tradelab/data/signals.py:71–80` substitutes dollar-index instruments for the broad dollar series and extracts raw closes. Disable those substitutions when implementing these specifications.

Before admitting a replacement, require every **traded** instrument to have median daily dollar volume of at least $5 million over the latest 63 complete sessions. This is an execution qualification, outside the trading signal. Reject a failing proposal rather than silently changing its instruments.

I selected established, actively traded funds. I could not independently reproduce your December 30 median-volume calculation for every ticker. Public volume summaries support the selection, including [DBMF](https://ycharts.com/companies/DBMF/average_volume_30) and [UCO](https://ycharts.com/companies/UCO/average_volume_30).

##### Scenario and validation conventions

For two-sleeve strategies, the arithmetic uses weighted annualized log returns as a conservative planning approximation, assigning zero incremental diversification benefit. Actual replay must compound realized portfolio returns.

All replacement cases below appear in **base / upside / pessimistic** order.

Probability estimates concern five-year net CAGR and beating distribution-reinvested QQQ over the same period. They are subjective, with considerable uncertainty.

Require at least three complete years and thirty independent regime entries before declaring a positive timing result. Ordinary monthly drift adjustments do not qualify as independent entries.

For each proposal run 10,000 schedule randomizations with seed 62027, preserving yearly exposure and trading frequency as closely as possible. Require performance above the 95th percentile of its null, the individual admission criteria and a subsequent family-wide maximum-improvement test.

For continuously held allocations, evaluate the allocation separately from the timing overlay. A portfolio can remain a useful benchmark while its timing evidence remains insufficient.

---

### 4. Seven replacements

#### R1 — Volatility-managed equities and managed futures

**1. Thesis.** Reduce equity leverage when realized risk rises and give managed futures a larger capital allocation. Trend-following managers can take long and short positions across equity, commodity, currency and rate markets.

[SOURCED research by Moreira and Muir](https://www.nber.org/papers/w22208) motivates volatility-dependent risk allocation. Managed futures introduce exposures absent from Round 5's leveraged stock/Treasury combination.

**2. Instruments.** [UPRO](https://www.proshares.com/our-etfs/leveraged-and-inverse/upro), June 23, 2009. [DBMF](https://imgpfunds.com/wp-content/uploads/pdfs/holdings/DBMF_FACTSHEETS_EN.pdf), inception May 7, 2019. [SPY](https://www.ssga.com/us/en/individual/etfs/state-street-spdr-sp-500-etf-trust-spy), January 22, 1993, signal only.

**3. Exact rules.** Weekly calculate annualized sample standard deviation of the latest 21 SPY daily log returns using $`\sqrt{252}`$.

- Below 20%, hold 75% UPRO and 25% DBMF.
- At or above 20%, hold 100% DBMF.

Expected exposure is 100%, with approximately two-thirds of weeks in the higher-equity state and six annual switches. The threshold represents a round equity-risk budget. Volatility clustering should produce persistent states.

**4. Data.** P, all three funds. Begin after DBMF's first executable observation and required warm-up. No synthetic managed-futures extension.

**5. Costs.** ASSUMPTION: 8 bp per side, 9.6 equivalent trades including drift, 0.768% annually.

**6. Return arithmetic.** ASSUMPTION: average 50/50 capital allocation. UPRO/DBMF conditional log inputs of 16/6%, 32/8% and −42/2%. Weighted logs of 11%, 20% and −20%, less costs, produce **10.8% / 21.2% / −18.8% CAGR**.

A smooth approximately 15–16% underlying equity log return with moderate volatility could support the upside leveraged contribution.

**7. Drawdown.** 35–55%. A sudden equity crash followed by rapid cross-market reversals can damage both sleeves.

**8. Falsification.** Compare against monthly 50/50 UPRO/DBMF and passive SSO. Require CAGR ≥12%, Sharpe ≥0.7, drawdown ≤45% and at least two percentage points improvement over the fixed blend. Randomize volatility states.

**9. Probabilities.** 34% for ≥15%. 45% for beating QQQ.

---

#### R2 — Small-cap value and leveraged gold

**1. Thesis.** Combine inexpensive, profitable smaller companies with a monetary diversifier. Increase gold leverage when its observed diversification properties are favorable.

[SOURCED research on quality-adjusted size](https://www.aqr.com/insights/research/working-paper/size-matters-if-you-control-your-junk) motivates the equity selection. The correlation overlay is an independent hypothesis.

**2. Instruments.** [AVUV](https://www.avantisinvestors.com/avantis-investments/en-us/avantis-us-small-cap-value-etf/avuv/), September 24, 2019. [GLD](https://www.ssga.com/library-content/products/factsheets/etfs/us/factsheet-us-en-gld.pdf), November 18, 2004. [UGL](https://www.proshares.com/our-etfs/leveraged-and-inverse/ugl), December 1, 2008.

**3. Exact rules.** Weekly compute Pearson correlation between AVUV and GLD daily log returns over 63 sessions. Hold 50% AVUV continuously. Allocate the other 50% to UGL when correlation is negative and GLD otherwise.

Expected exposure is 100%. Assume six switches annually because overlapping quarterly correlation windows change gradually. Average gold notional is approximately 75% of capital.

**4. Data.** P, all three funds, beginning after 63 complete common returns. No small-cap value proxy.

**5. Costs.** ASSUMPTION: 8 bp per side, 6.8 equivalent trades with drift, 0.544% annually.

**6. Return arithmetic.** ASSUMPTION: average AVUV/UGL/GLD weights of 50/25/25%. Component logs of 10/7/5%, 18/26/14% and −27/−30/−14%. Gross weighted logs of 8%, 19% and −24.5% produce **7.7% / 20.3% / −22.2% CAGR**.

The favorable case requires simultaneous value recovery and monetary demand for gold. This could occur during reflation accompanied by declining real financing costs.

**7. Drawdown.** 35–55%. A liquidity crisis or simultaneous collapse in smaller companies and precious metals defeats the diversification assumption.

**8. Falsification.** Compare with static 50/25/25% and 50/50 AVUV/GLD. Require CAGR ≥10%, drawdown ≤45% and ≥1.5 points improvement over the static leveraged allocation. Randomize correlation states.

**9. Probabilities.** 25% and 38%.

---

#### R3 — Emerging-market dollar sensitivity

**1. Thesis.** Dollar funding conditions influence emerging-market equity returns. Different countries exhibit different sensitivities to the dollar.

The BIS paper [Dollar beta and stock returns](https://www.bis.org/publications/working-paper-1000-dollar-beta-and-stock-returns) provides unusually direct economic support for examining this exposure.

**2. Instruments.** [EWZ — Brazil](https://www.ishares.com/us/literature/fact-sheet/ewz-ishares-msci-brazil-etf-fund-fact-sheet-en-us.pdf), July 10, 2000. [FXI — China](https://www.ishares.com/us/literature/fact-sheet/fxi-ishares-china-large-cap-etf-fund-fact-sheet-en-us.pdf), October 5, 2004. [INDA — India](https://www.ishares.com/us/literature/fact-sheet/inda-ishares-msci-india-etf-fund-fact-sheet-en-us.pdf), February 2, 2012.

**3. Exact rules.** Weekly estimate each ETF's ordinary least-squares slope of daily total log returns against daily broad-dollar log changes over 252 contemporaneously aligned observations, ending ten sessions earlier.

If the lagged dollar's 63-session change is negative, invest 100% in the most negative slope. Otherwise invest 100% in the highest slope. Require all estimates and positive dollar variance.

Expected exposure is 100%, with eight switches annually from dollar reversals and changing sensitivity rankings.

**4. Data.** P plus F [DTWEXBGS](https://fred.stlouisfed.org/series/DTWEXBGS). Begin after INDA's launch and one full estimation year.

**5. Costs.** ASSUMPTION: 5 bp per side, sixteen equivalent trades, 0.8% annually.

**6. Return arithmetic.** ASSUMPTION: equal time in weakening/strengthening-dollar states. Conditional logs of 13/3%, 30/9% and −30/−15% yield **7.5% / 20.6% / −20.8% CAGR**.

The upside requires a strong emerging-market recovery, currency appreciation and helpful country selection. It carries substantial country concentration risk.

**7. Drawdown.** 45–65%. Capital controls, political intervention, currency crises and unstable sensitivity estimates.

**8. Falsification.** Benchmark equal-weight three-country allocation. Randomize dollar direction while preserving estimated slopes. Require CAGR ≥11%, improvement ≥4 points and drawdown ≤50%.

**9. Probabilities.** 23% and 34%.

---

#### R4 — Inflation-sensitive duration and commodities

**1. Thesis.** Inflation surprises affect nominal duration and commodity producers' output prices differently. Allocate capital according to changing market-implied inflation expectations.

[SOURCED commodity research](https://www.nber.org/papers/w10595) documents historical relationships with inflation and changes in inflation expectations.

**2. Instruments.** [TMF](https://www.direxion.com/product/daily-20-year-treasury-bull-bear-3x-etfs), April 16, 2009. [DBC](https://www.invesco.com/us/en/financial-products/etfs/invesco-db-commodity-index-tracking-fund.html), February 3, 2006.

**3. Exact rules.** Weekly compute the 63-session change in five-year breakeven inflation. Hold 100% DBC when positive or unchanged. Hold 100% TMF when negative.

Expected exposure is 100%, approximately half in each state. Expect six switches annually from overlapping quarterly changes. This strategy can participate in both inflationary commodity rallies and disinflationary bond rallies.

**4. Data.** P and F [T5YIE](https://fred.stlouisfed.org/series/T5YIE). Evaluate from 2009 after warm-up. Breakevens contain liquidity and risk-premium components.

**5. Costs.** ASSUMPTION: 8 bp per side, twelve trades, 0.96% annually.

**6. Return arithmetic.** ASSUMPTION: TMF/DBC conditional logs of 8/5%, 26/14% and −38/−16%, equally weighted through time. Result **5.7% / 21.0% / −24.4% CAGR**.

A sufficiently large long-yield decline can generate the duration upside. The commodity branch requires sustained appreciation and tolerable futures carry.

**7. Drawdown.** 50–70%. Rising real yields coinciding with falling inflation expectations are especially dangerous.

**8. Falsification.** Benchmark monthly 50/50 TMF/DBC. Require CAGR ≥10%, improvement ≥4 points, drawdown ≤50% and profitable cumulative contributions from both regimes. Shift inflation changes relative to returns.

**9. Probabilities.** 20% and 32%.

---

#### R5 — Market breadth and defensive equity

**1. Thesis.** Broad participation may signify stronger financing access and healthier economic conditions for smaller companies. Concentrated leadership favors defensive equity exposure.

Published [international market-breadth research](https://www.sciencedirect.com/science/article/pii/S0264999319312982) and [Betting Against Beta](https://www.aqr.com/Insights/Research/Journal-Article/Betting-Against-Beta) motivate the two branches.

**2. Instruments.** [TNA](https://www.direxion.com/product/daily-small-cap-bull-bear-3x-etfs), November 5, 2008. [USMV](https://www.ishares.com/us/literature/fact-sheet/usmv-ishares-msci-usa-min-vol-factor-etf-fund-fact-sheet-en-us.pdf), October 18, 2011. Signal-only [RSP](https://www.invesco.com/us/en/financial-products/etfs/invesco-sp-500-equal-weight-etf.html), April 24, 2003, and SPY, January 22, 1993.

**3. Exact rules.** Weekly calculate the 21-session total return of RSP divided by SPY using their total-return index ratio. When the ratio has risen, hold 100% TNA. Otherwise hold 100% USMV.

Expected exposure is 100%, with approximately eleven switches annually. Monthly relative-return windows should reverse more frequently than quarterly signals.

**4. Data.** P for all four instruments. Begin after USMV inception plus warm-up. RSP/SPY is a breadth proxy containing systematic sector and size differences.

**5. Costs.** ASSUMPTION: 7 bp per side, 22 trades, 1.54% annually.

**6. Return arithmetic.** ASSUMPTION: equal state occupancy and TNA/USMV conditional logs of 11/8%, 30/10% and −48/−12%. Result **8.3% / 20.3% / −27.1% CAGR**.

The upside requires a profitable small-company expansion. Daily-reset volatility decay makes turbulent recoveries considerably less attractive.

**7. Drawdown.** 50–70%. False breadth recoveries, small-bank stress and violent small-cap reversals.

**8. Falsification.** Benchmark matched-exposure TNA/USMV. Require CAGR ≥13%, improvement ≥4 points and drawdown ≤50%. Randomize breadth regimes while preserving annual occupancy.

**9. Probabilities.** 28% and 39%.

---

#### R6 — Financial-sector yield-curve leverage

**1. Thesis.** Bank profitability can benefit from favorable interest-rate structures. Increase financial-sector leverage during curve steepening and maintain ordinary sector exposure otherwise.

[BIS research on monetary policy and bank profitability](https://www.bis.org/publications/working-paper-514-influence-monetary-policy-bank-profitability) supports investigating the mechanism. The relationship between slope changes and subsequent equity returns remains uncertain.

**2. Instruments.** [FAS](https://www.direxion.com/product/daily-financial-bull-bear-3x-etfs), November 6, 2008. [XLF](https://www.ssga.com/library-content/products/factsheets/etfs/us/factsheet-us-en-xlf.pdf), December 16, 1998.

**3. Exact rules.** Weekly calculate the change over 63 sessions in the ten-year minus three-month Treasury yield spread. Hold 100% FAS when the change is positive. Otherwise hold 100% XLF.

Expected exposure is 100%, with approximately 2× average underlying exposure and six annual switches. The change signal should alternate more often than the original Treasury carry level conditions.

**4. Data.** P and F [T10Y3M](https://fred.stlouisfed.org/series/T10Y3M). Begin after FAS launch and warm-up. Financial indices also contain insurers and other nonbank businesses.

**5. Costs.** ASSUMPTION: 8 bp per side, twelve trades, 0.96% annually.

**6. Return arithmetic.** ASSUMPTION: equal occupancy, FAS/XLF conditional log returns of 12/8%, 29/12% and −54/−20%. Result **9.5% / 21.6% / −31.6% CAGR**.

A strong credit expansion and orderly steepening could support the upside. Recession-driven steepening could produce the opposite outcome.

**7. Drawdown.** 55–75%. Banking crises, credit losses and emergency rate cuts while financial equities collapse.

**8. Falsification.** Benchmark monthly 50/50 FAS/XLF. Require CAGR ≥13%, excess ≥4 points and drawdown ≤55%. Additionally require positive excess performance excluding the strongest calendar year.

**9. Probabilities.** 29% and 40%.

---

#### R7 — Crude-oil futures carry and scarcity

**1. Thesis.** Tight physical supplies can improve commodity futures economics. Estimate realized futures carry relative to spot crude and increase exposure during favorable periods.

[Gorton, Hayashi and Rouwenhorst](https://www.nber.org/papers/w13249) document relationships between inventories, futures pricing and commodity risk premiums.

**2. Instruments.** [USO](https://www.uscfinvestments.com/uso), April 10, 2006. [UCO](https://www.proshares.com/our-etfs/leveraged-and-inverse/uco), November 24, 2008.

**3. Exact rules.** Weekly calculate

```math
K=\log(USO_t/USO_{t-63})-\log(WTI_t/WTI_{t-63})
```

Use USO total-return levels and contemporaneously aligned spot observations ending ten sessions earlier. Require positive WTI throughout the window.

Hold 100% UCO when $`K>0`$, otherwise 100% USO. Invalid windows go to BIL.

Expected exposure is 95–100%, with six switches annually. Persistent contango could reduce UCO occupancy substantially below the assumed half.

**4. Data.** P and F [DCOILWTICO](https://fred.stlouisfed.org/series/DCOILWTICO). Separate results around UCO's [September 2020 benchmark change](https://prod.proshares.com/press-releases/proshares-announces-benchmark-change-for-its-oil-etfs). Realized tracking differences include collateral income and contract selection, making this an imperfect carry measure.

**5. Costs.** ASSUMPTION: 10 bp per side, twelve trades, 1.2% annually.

**6. Return arithmetic.** ASSUMPTION: equal occupancy and UCO/USO conditional logs of 1/4%, 28/13% and −54/−29%. Result **1.3% / 21.3% / −34.8% CAGR**.

The upside requires an extended oil supply shortage with favorable roll economics. This is the weakest standalone base case and the least convincing candidate for sustained compounding.

**7. Drawdown.** 60–85%. Demand destruction, extreme contango, benchmark disruption and commodity-pool operational constraints.

**8. Falsification.** Require CAGR ≥10%, improvement ≥5 points over monthly 50/50 USO/UCO, drawdown ≤55% and positive excess excluding 2022. Randomize carry regimes.

**9. Probabilities.** 17% and 27%.

---

#### 5. Exposure predictions to measure before returns

The expected counts are deliberately specified before seeing their realized values.

| Strategy | Expected invested | Expected primary state | Switches/yr | Equivalent trades/yr |
|---|---:|---:|---:|---:|
| R1 Volatility/managed futures | 100% | 67% higher equity | 6 | 9.6 |
| R2 Value/gold | 100% | 50% leveraged gold | 6 | 6.8 |
| R3 Emerging-market dollar | 100% | 50% weakening dollar | 8 | 16 |
| R4 Inflation/duration | 100% | 50% duration | 6 | 12 |
| R5 Breadth | 100% | 50% small caps | 11 | 22 |
| R6 Financial curve | 100% | 50% leveraged financials | 6 | 12 |
| R7 Oil carry | 95–100% | 50% leveraged oil | 6 | 12 |

The quarterly sign-change forecasts have a simple statistical motivation. Under independent daily innovations, overlapping 63-session changes sampled five sessions apart have approximate correlation $`58/63`$. A Gaussian sign-change approximation gives roughly 6.6 annual switches. For 21-session changes the corresponding figure is approximately 11.7.

Actual financial series exhibit persistence, jumps and changing volatility. Correlation estimates and volatility thresholds follow different statistical processes. Those counts are planning estimates.

**The most important next measurement is state occupancy.** Continuous investment solves the idle-capital problem while leaving open the possibility that the high-return branch rarely activates.

---

#### 6. Final ranked research queue

Ranking considers economic evidence, incremental information over earlier rounds, implementability, downside severity and plausible compounding.

| Rank | Strategy | Base | Upside | Pessimistic | Drawdown | P≥15% | P>QQQ |
|---:|---|---:|---:|---:|---:|---:|---:|
| **1** | **R1 Volatility/managed futures** | 10.8% | 21.2% | −18.8% | 35–55% | 34% | 45% |
| **2** | **R2 Value/gold** | 7.7% | 20.3% | −22.2% | 35–55% | 25% | 38% |
| **3** | **#2 Three-market trend** | 8.9% | 20.4% | −11.7% | 25–40% | 24% | 43% |
| 4 | #8 Turn of month | 11.6% | 20.6% | −15.8% | 25–40% | 24% | 36% |
| 5 | R3 Emerging-market dollar | 7.5% | 20.6% | −20.8% | 45–65% | 23% | 34% |
| 6 | #4 Volatility insurance | 11.4% | 20.6% | −25.0% | 45–70% | 29% | 39% |
| 7 | R4 Inflation/duration | 5.7% | 21.0% | −24.4% | 50–70% | 20% | 32% |
| 8 | R5 Breadth | 8.3% | 20.3% | −27.1% | 50–70% | 28% | 39% |
| 9 | R6 Financial curve | 9.5% | 21.6% | −31.6% | 55–75% | 29% | 40% |
| 10 | R7 Oil carry | 1.3% | 21.3% | −34.8% | 60–85% | 17% | 27% |

All figures in this table are **ASSUMPTION**. Actual losses could exceed the planning ranges.

#### 7. Selection disclosure and final recommendation

REPO: `tradelab/round5.py:200–239` already covers passive equity leverage, moving-average timing, Bitcoin trend, cross-asset momentum, leveraged stock/Treasury allocations and blends of selected winners. R1–R7 introduce different forecasting variables, asset exposures or both. Earlier cryptocurrency volatility and cross-sectional experiments still create some conceptual overlap.

I chose conventional one-month, quarter and year windows without testing their returns. Instrument selection contains hindsight. DBMF and AVUV are surviving funds with established reputations. Gold's historical strength, awareness of the 2022 inflation shock and the 2020 oil disruption influenced the research questions. The country universe also reflects currently accessible liquid products.

The [SEC leveraged ETF bulletin](https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-alerts/sec) is especially relevant to the upside arithmetic. Daily leverage can destroy substantial capital during volatile sideways conditions. Commodity pools can also complicate taxable-account reporting.

The upside scenarios were deliberately constructed to identify economic conditions capable of crossing 20%. Their similarity around that target reflects hurdle analysis. It provides no evidence that those outcomes are equally likely.

**Run the activity audit first, followed by one frozen return evaluation of the qualifying strategies.** Publish every failure. Separate the return attributable to passive exposures from the return attributable to timing.

My preferred outcome would be a strategy delivering approximately 12–15% with defensible diversification, manageable drawdowns and a credible opportunity to exceed 20% in favorable environments. That would justify considerably more confidence than another optimized historical winner.

Preserve January 2027 onward for prospective evaluation.

## Part 2: Codex's first draft

Kept for the exact rules of #2, #4 and #8, the shared conventions, the round 5 critique and the dropped ideas.
Part 1 replaces its cash rule, forecasts and ranking.

### Trading Lab — Round 6 research proposals

**Research date: December 31, 2026 | US retail account | Paper trading only**

#### Executive assessment

The most promising direction is to diversify the economic sources of return. Another search over Bitcoin moving averages, cryptocurrency rankings or combinations of the previous winners has a poor expected research payoff.

Round 5 found seven configurations that crossed 20% in both development periods. All seven included Bitcoin. The two Bitcoin-inclusive rotation strategies selected for the subsequent test lost money in 2026. The strongest selected strategy that year earned 13.8%, with a 19.2% drawdown.

There are also accounting and execution problems that weaken the historical evidence.

I propose **12 frozen strategies**, including four that can profit independently of rising Nasdaq and Bitcoin prices. My first three experiments would be industry momentum, diversified directional trend and credit-conditioned small caps.

My central conclusions are:

- **20% net annualized is an ambitious upside scenario.** None of the twelve deserves a 20% base-case forecast.
- Most credible routes to 20% involve embedded leverage, concentrated positions, substantial volatility or selling insurance.
- A plausible consequence is a **35–60% peak-to-trough loss**, potentially worse for individual strategies.
- The probability of identifying a genuinely persistent 20% strategy is much lower than the probability of finding another backtest showing one.
- Only observations collected from January 2027 onward constitute clean prospective evidence.

These are research specifications. I have not run new backtests, modified files, accessed accounts or placed orders.

---

### A. Round 5 audit

#### 1. Accounting and implementation

| Finding | Status | Evidence and consequence |
|---|---|---|
| Monthly rotation receives free daily rebalancing | **CONFIRMED** | `tradelab/round5.py:156-166` forward-fills target weights and multiplies them by each day's returns. A 50/50 portfolio remains 50/50 regardless of relative price movements. Transaction costs apply only when targets change. |
| Partial Bitcoin exposure has the same problem | **CONFIRMED** | `round5.py:91-95,109-119,134-142` applies a constant fractional exposure between weekly decisions. Maintaining that exposure requires additional trades. |
| Fixed blends correctly allow drift | **CONFIRMED** | `round5.py:183-198` updates each leg's weight after realized returns. This is a better accounting foundation, although underlying legs can still contain errors. |
| ETF distributions are omitted | **CONFIRMED** | `tradelab/data/signals.py:75-80` extracts Yahoo's `quote.close`, ignoring adjusted closes and distribution events. `round5.py:79-80` calculates returns directly from those prices. This particularly disadvantages Treasury and dividend-paying funds. |
| Missing observations become flat returns | **CONFIRMED** | `round5.py:56-59,79-80,152-153,186` forward-fills missing prices or replaces missing returns with zero. Genuine exchange holidays and data failures become indistinguishable. |
| Maximum drawdown can miss an initial loss | **CONFIRMED** | `tradelab/metrics.py:12-19` begins the running maximum at the first observed ending equity. It should include initial equity of 1.0. |
| Synthetic margin omits its specified fund fee | **CONFIRMED** | `round5.py:83-88,140-141` passes a 0.25% fund fee to the borrowing branch, which never subtracts it. |
| Synthetic Bitcoin exposure is not actual ETF performance | **CONFIRMED** | `round5.py:45,134-142` loads IBIT and BITX but uses BTC-USD arithmetic for the strategy. Futures basis, tracking differences and market-hours gaps are absent. |
| The hedged Ether “floor” is economically optimistic | **CONFIRMED** | `round5.py:178-180` assumes staking and collateral income without execution costs, negative funding, contract rounding or liquidation. `round4.py:59-64` sources Lido APY, rather than actual Coinbase staking distributions. |

The free-rebalancing issue repeats the problem identified in the earlier `origin/codex-round4-ideas` manuscript, section 2.1.

Consider two equally weighted assets. One doubles while the other stays flat. The genuine portfolio ends with weights of 66.7% and 33.3%. Round 5 restores equal weights before earning the next return without recording the trade.

This can either improve or hurt performance. The direction and magnitude require a corrected replay.

#### 2. Calendar and execution

**CONFIRMED — Three, six and twelve months are mislabeled.**
`round5.py:56-57` creates a calendar-day index. Lines `154-155,219-225` use 63, 126 and 252 rows. `tradelab/dashboard.py:463-465` labels these three, six and twelve months.

A 126-calendar-day lookback is approximately 87 US trading sessions, or four months. The advertised six-month winner was never tested with six months of US market observations.

Likewise, the 50-day SPY signal in `round5.py:98-105` averages approximately 35 actual sessions, with Friday prices receiving additional weekend weight.

**CONFIRMED — Some fills implicitly occur at unavailable prices.**
`round5.py:91-95,98-105` calculates a signal using the closing price and receives the subsequent close-to-close return. That requires buying at the same close that completed the signal. A realistic implementation should observe the completed bar and execute subsequently.

**CONFIRMED — The rotation has a different delay.**
`round5.py:154-166` uses information through the previous calendar day, sets weights on the first calendar day and applies them starting the following day. When the first falls on a weekend, ETFs effectively trade at stale Friday prices. Bitcoin continues trading throughout.

**CONFIRMED — Weekly band behavior differs from weekly observation.**
`round5.py:99-105` updates the hysteresis state every calendar day before sampling Fridays. A Wednesday threshold crossing can affect Friday's decision even if Friday's price lies inside the band.

**SUSPECTED — Incomplete final observations.**
`round5.py:56-57` extends the index through the current UTC date. `signals.py:29-32,75-80` normalizes timestamps without establishing bar completeness. A December 31 run could include provisional prices. The saved reports alone cannot establish whether this happened.

#### 3. Cash, scoring and selection

**CONFIRMED — Cash and the performance hurdle differ.**
`round5.py:58-74` uses time-varying bill yields, while `tradelab/sweep.py:34` fixes RF at 4.5%. Candidate admission in `round5.py:299-308` compares CAGR with that fixed number. The actual 2026 bill benchmark was 3.92% (`results/round5/holdout_2026.csv:9`).

Moreover, [DTB3](https://fred.stlouisfed.org/series/DTB3) is a discount-basis quotation. Dividing it by 360 approximates cash accrual without converting it into an investable total return.

**CONFIRMED — Both selection streams consume 2025.**
Stream A requires positive excess performance in 2025. Stream B optimizes across all four years (`round5.py:296-304`). Neither supplies independent validation on 2025.

**CONFIRMED — Diversification uses the entire development series.**
`round4.py:711-722` compares absolute correlations over the supplied vectors, including observations outside the scoring years. `round5.py:263-278` also creates blends from selected training winners. This introduces additional selection beyond counting the final five blend configurations.

**CONFIRMED — The deflated statistic has limited interpretation.**
`round5.py:290-293` combines 12,441 nominal trials with Sharpe dispersion estimated from only the current 142 strategies. `sweep.py:391-396` computes an extreme-value adjustment. Correlated variants, serial dependence, heterogeneous hypotheses and iterative design complicate calibration.

The reported 0.48 is not a posterior probability that a profitable strategy exists.

**CONFIRMED — The data cutoff works more narrowly than advertised.**
`round5.py:49-74` downloads current series before truncating development data. Downstream development calculations exclude 2026. However, the design process had already consumed 2026 evidence from earlier rounds. No further historical splitting repairs that loss of independence.

#### 4. Luck checks and conclusions

**CONFIRMED — The random timing null does not preserve yearly exposure.**
`round5.py:327-343` estimates one full-history exposure fraction and randomly activates blocks. Neither yearly invested days nor turnover nor weekly execution dates are matched. The block length also uses the full series, including 2026.

**CONFIRMED — The strongest rotation candidate never receives a luck check.**
`round5.py:361-383` implements checks for stock and Bitcoin trend only. `results/round5/luck_checks.csv:2-3` contains just two rows.

The actual evidence is sobering:

| Selected strategy | 2026 return | Worst drawdown |
|---|---:|---:|
| BTC/QQQ/GLD rotation, top two, 126 rows | −7.9% | −20.7% |
| Weekly UPRO trend | +7.2% | −19.2% |
| UPRO continuously held | +0.7% | −35.1% |
| QQQ/SPY/GLD/TLT rotation | +13.8% | −19.2% |
| BTC/QQQ/GLD rotation, 252 rows | −10.9% | −25.3% |
| QQQ | +7.3% | −19.9% |

REPO: `results/ROUND5.md:50-57`.

The weekly UPRO strategy was beaten by 32% of its imperfect randomized comparisons in 2026. Changing its average to 100 rows produced −14.3% **cumulative** across 2022–25 (`ROUND5.md:63-64`, `round5.py:365-367`).

The dashboard's suggestion to paper-track the stock/gold/Treasury winner is reasonable as observation. Its selection after seeing 2026 makes it another development candidate.

I would also keep the existing Ether hedge under observation. The reported 8.3% result (`results/ROUND4.md:117`) uses estimated funding from a rolling premium (`tradelab/data/coinbase_fut.py:76-84`), with Binance substituted for missing history (`round4.py:1030-1036`). It cannot establish realized US funding economics.

The existing paper portfolio has no performance history yet (`results/paper/SUMMARY.md:3-7`).

---

### B. Ranked research queue

Ranking reflects expected research value, implementation feasibility, historical coverage and independence from previous searches.

Probabilities are subjective five-year forecasts of geometric annualized returns after trading costs, before personal taxes. They are deliberately conservative.

| Rank | Strategy | Base CAGR | Pessimistic CAGR | Planning drawdown | P(≥15%) | P(beat QQQ) |
|---:|---|---:|---:|---:|---:|---:|
| 1 | Industry momentum | 12.3% | −20.1% | 45–60% | 35% | 46% |
| 2 | Three-market directional trend | 8.1% | −12.4% | 25–40% | 23% | 42% |
| 3 | Credit-conditioned small caps | 10.6% | −17.5% | 40–55% | 28% | 39% |
| 4 | Volatility insurance with a curve veto | 12.1% | −26.5% | 45–70% | 31% | 41% |
| 5 | Bitcoin ETF accumulation | 13.4% | −28.5% | 45–70% | 36% | 40% |
| 6 | Gold monetary regime | 6.8% | −15.5% | 30–45% | 21% | 34% |
| 7 | Energy margin expansion | 9.1% | −23.2% | 45–65% | 25% | 33% |
| 8 | Turn-of-month equity exposure | 9.4% | −17.5% | 25–40% | 20% | 33% |
| 9 | Treasury carry and policy direction | 4.9% | −15.0% | 30–45% | 15% | 29% |
| 10 | Industry liquidation reversal | 8.3% | −23.8% | 30–50% | 20% | 32% |
| 11 | Yen carry and unwind | 5.9% | −14.8% | 25–40% | 16% | 28% |
| 12 | Federal Reserve reaction drift | 9.4% | −17.0% | 25–45% | 17% | 30% |

All table forecasts are **ASSUMPTION**, including drawdowns. Actual losses can exceed them.

##### First three experiments

1. **Industry momentum** has a documented economic precedent, executable long-only instruments and substantial opportunity for a transparent comparison with passive leverage.
2. **Three-market trend** tests whether directional diversification improves survivability. Its contribution could be valuable even at a relatively modest standalone return.
3. **Credit-conditioned small caps** tests a separate forecasting variable with an identifiable economic transmission mechanism. It avoids another moving-average search.

I would run all three under the corrected accounting engine before considering additional variants.

---

### Research conventions applicable to every strategy

These conventions form part of each specification below.

##### Execution and accounting

- Use the [NYSE trading calendar](https://www.nyse.com/trade/hours-calendars). Every lookback below counts **completed US trading sessions**.
- Calculate decisions at 6 p.m. New York time. Execute at 9:35 a.m. ET next session. Weekly means the final trading session of each week. Monthly means the final session of each month.
- Historical daily-bar approximation uses the next session's opening price plus stated execution costs. Record actual 9:35 quotes prospectively. The approximation cannot establish exact historical fills.
- Trade fractional ETF shares in a US taxable cash brokerage account with permission for the specified products. Assume a $1 minimum order and $100 starting capital. [Fidelity](https://www.fidelity.com/trading/fractional-shares) documents fractional trading, although individual product eligibility must be checked.
- Sell before buying. Respect settlement restrictions. Defer any trade that would violate [cash-account rules](https://www.fidelity.com/trading/faqs-trading). Round quantities down to 0.001 shares and skip adjustments below $1.
- Maintain actual quantities and cash between scheduled rebalances. No account borrowing, naked shorts or additional leverage. Idle cash earns **zero**.
- Use total-return prices for signals, split-adjusted actual prices for fills and separately account for distributions. Alphabetical ticker order breaks ranking ties. Strict inequalities exclude equality.
- Require complete signal windows. Missing inputs mean no new exposure and liquidation of affected positions at the next executable price. Missing execution prices postpone the order and flag the observation. Never silently value a delisted holding at its last price.
- For FRED macroeconomic series, use observations dated at least ten trading sessions earlier. For VIX series, use two sessions earlier. Carry a published observation forward for at most three additional sessions. Archive first-seen observations prospectively. Historical revisions remain a limitation.

##### Returns and costs

All scenario calculations use **ASSUMPTION** inputs and outputs unless explicitly labeled otherwise. They are hurdle calculations, not simulated results.

Let $`f`$ be the fraction of the year invested, $`g`$ the annualized log return earned during invested periods after embedded fund expenses, and $`c`$ annual trading friction. Then:

```math
\mathrm{CAGR}\approx \exp(fg-c)-1.
```

For discrete events substitute event count times average log return per event. The net log-return hurdle for 20% CAGR is **18.232%**.

Trading friction includes estimated half-spread, slippage and incidental fees. A full round trip counts twice. Expected turnover uses full-account-equivalent one-way trades. Actual order counts can be higher.

Embedded leverage costs, financing and volatility decay enter through actual fund returns. The [SEC's leveraged ETF bulletin](https://www.investor.gov/introduction-investing/general-resources/news-alerts/alerts-bulletins/investor-alerts/sec) explains why multiplying long-horizon index returns by leverage gives unreliable results.

Tax assumptions are pre-personal-tax. Frequent conventional ETF disposals generally create short-term gains or losses and potential wash-sale issues. See [IRS Publication 550](https://www.irs.gov/publications/p550). Commodity-pool tax reporting can be more complicated.

##### Data and validation

**Price source P:** Yahoo's public chart endpoint, using the specific ticker in each entry, for example [SSO](https://query1.finance.yahoo.com/v8/finance/chart/SSO?range=max&interval=1d). Request daily prices, splits and distributions. Cross-check against [ProShares historical NAV and split files](https://www.proshares.com/resources/data-downloads). Keyless Yahoo availability and complete history are not guaranteed. Start on the first verifiable common observation, with inception dates given below. No synthetic prelaunch performance counts toward validation.

Start development evaluation in 2010 or at the later required common inception plus warm-up. Report separately through 2019, 2020–21 and 2022–26. For newer products report available years individually.

**Common falsification protocol:** Freeze all twelve rules now. For each null below generate 10,000 simulations with seed 62027, identical accounting and costs. Use circular shifts of complete exposure schedules within calendar years unless another method is specified. Recompute performance after each randomization.

A strategy passes only if it meets its individual thresholds, exceeds the specified benchmark's CAGR, and ranks above the 95th percentile of its null. Require a separate family-wide randomization check using the maximum improvement across the twelve rules before claiming discovery.

Repeat unchanged over 2027–31. No retrospective adjustment counts as clean validation. Fewer than three complete years or thirty independent entries means insufficient evidence for a positive finding.

---

### The twelve strategies

#### 1. Industry momentum

**1. Name and thesis.** Industry momentum. Institutional portfolio constraints and slow revisions to industry earnings expectations can leave persistent relative trends for faster reallocators.

**2. Instruments.** ProShares 2× sector funds [DIG](https://www.proshares.com/our-etfs/leveraged-and-inverse/dig), [UYG](https://www.proshares.com/our-etfs/leveraged-and-inverse/uyg), [RXL](https://www.proshares.com/our-etfs/leveraged-and-inverse/rxl), [UXI](https://www.proshares.com/our-etfs/leveraged-and-inverse/uxi), [UGE](https://www.proshares.com/our-etfs/leveraged-and-inverse/uge), [UYM](https://www.proshares.com/our-etfs/leveraged-and-inverse/uym), [UPW](https://www.proshares.com/our-etfs/leveraged-and-inverse/upw), [ROM](https://www.proshares.com/our-etfs/leveraged-and-inverse/rom) and [UCC](https://www.proshares.com/our-etfs/leveraged-and-inverse/ucc). All launched January 30, 2007. US cash brokerage, $100 conditional on fractions.

**3. Exact rules.** Monthly calculate each fund's log return from session $`t-252`$ through $`t-21`$, divided by daily log-return standard deviation over that same interval. Buy the three highest scores at one-third each, including negative scores. Rebalance monthly and sell displaced funds. No other exits. Gross underlying exposure approximately 2×. Require all nine scores. This extends earlier cross-sectional work into industry-level earnings persistence with a skipped recent month and volatility normalization.

**4. Free, keyless data.** P, all nine tickers from 2007. Separate results around the [2023 sector benchmark changes](https://www.proshares.com/press-releases/proshares-and-profunds-announce-benchmark-changes-for-53-geared-sector-funds). No proxy.

**5. Costs.** ASSUMPTION: zero commission and borrow, 15 bp per side, 16 equivalent trades/year, 2.4% annual friction. SOURCED: issuer pages above show approximately 0.93–0.95% net annual expenses. Short-term taxable turnover.

**6. Return arithmetic.** ASSUMPTION: base $`14-2.4=11.6\%`$ log, **12.3% CAGR**. Pessimistic $`-20-2.4=-22.4\%`$, **−20.1% CAGR**. Reaching 20% requires 20.63% annualized fund-level log return before trading costs. Embedded leverage is central.

**7. Expected worst drawdown.** 45–60%. Abrupt leadership reversals, concentrated sector bubbles and correlated equity crashes.

**8. Falsification test.** Benchmark equal-weight nine-fund portfolio rebalanced monthly. Null randomly selects three sectors each month. Require CAGR ≥13%, improvement ≥3 percentage points and drawdown ≤55%.

**9. Honest probabilities.** 35% of netting at least 15% annualized over five years. 46% of beating QQQ.

#### 2. Three-market directional trend

**1. Name and thesis.** Diversified directional trend. Commercial hedgers and slow-moving institutional allocations can sustain directional moves across unrelated markets.

**2. Instruments.** [SSO](https://www.proshares.com/our-etfs/leveraged-and-inverse/sso), June 19, 2006. [SDS](https://www.proshares.com/our-etfs/leveraged-and-inverse/sds), July 11, 2006. [UBT](https://www.proshares.com/our-etfs/leveraged-and-inverse/ubt), January 19, 2010. [TBT](https://www.proshares.com/our-etfs/leveraged-and-inverse/tbt), April 29, 2008. [UGL](https://www.proshares.com/our-etfs/leveraged-and-inverse/ugl) and [GLL](https://www.proshares.com/our-etfs/leveraged-and-inverse/gll), December 1, 2008. US cash account, $100.

**3. Exact rules.** Pair long/inverse funds in the order listed. Monthly compute

```math
s=\log(L_t/L_{t-126})-\log(I_t/I_{t-126}).
```

Allocate one-third to the long fund if positive, inverse if negative, cash if zero. Reset sleeve weights monthly. Maximum approximate gross exposure 2×. Missing pair goes to cash. Unlike Round 5 rotation, every market has an independent long-or-short mandate, including falling equities and falling bonds.

**4. Free, keyless data.** P from January 2010 common inception. No proxy.

**5. Costs.** ASSUMPTION: 10 bp per side, 12 equivalent trades, 1.2% annually, no commission or borrow. SOURCED: net fund expenses 0.84–0.95% from issuer links. Gold funds generate K-1s.

**6. Return arithmetic.** ASSUMPTION: base $`9-1.2=7.8\%`$, **8.1% CAGR**. Pessimistic $`-12-1.2=-13.2\%`$, **−12.4%**. Target requires 19.43% log return from the invested portfolio. Sustained simultaneous trends are necessary.

**7. Expected worst drawdown.** 25–40%. Violent trend reversals and range-bound markets create repeated losses and daily leverage decay.

**8. Falsification test.** Benchmark equal monthly SSO/UBT/UGL. Null independently shifts each sleeve's directional path. Require CAGR ≥10%, Sharpe ≥0.65 and drawdown ≤35%.

**9. Honest probabilities.** 23% and 42%, respectively.

#### 3. Credit-conditioned small caps

**1. Name and thesis.** Small-cap credit transmission. Leveraged smaller companies react disproportionately to financing conditions, which credit investors may recognize before equity investors.

**2. Instruments.** Trade [UWM](https://www.proshares.com/our-etfs/leveraged-and-inverse/uwm), 2× Russell 2000, January 23, 2007. Signal funds [HYG](https://www.ishares.com/us/products/239565/ishares-iboxx-high-yield-corporate-bond-etf-hyg), April 4, 2007, and [IEF](https://www.ishares.com/us/products/239456/ief-ishares-7-10-year-treasury-bond-etf), July 22, 2002. US cash brokerage, $100.

**3. Exact rules.** Weekly calculate $`C=HYG/IEF`$ using total-return levels. Hold 100% UWM if $`C_t/C_{t-63}>1.015`$ and $`C_t/C_{t-21}>1`$. Otherwise exit to cash. Rebalance weekly. Maximum 2× underlying exposure. The signal is relative credit performance, independent of the small-cap price trend.

**4. Free, keyless data.** P from April 2007. No proxy. HYG/IEF contains duration differences, so interpret it as a tradable credit-condition indicator rather than a pure credit spread.

**5. Costs.** ASSUMPTION: 10 bp each side, ten equivalent trades, 1% annually, zero commission and borrow. SOURCED: UWM 0.95% net expense. Short-term taxable gains.

**6. Return arithmetic.** ASSUMPTION: invested 65%. Base $`0.65(17)-1=10.05\%`$, **10.6% CAGR**. Pessimistic $`0.65(-28)-1=-19.2\%`$, **−17.5%**. Target requires 29.59% conditional log return. SOURCED: [UWM](https://www.proshares.com/our-etfs/leveraged-and-inverse/uwm) reported only 7.95% ten-year annualized NAV performance through November 2026. Timing must add considerable value.

**7. Expected worst drawdown.** 40–55%. Credit recovery false starts, bank distress and sudden refinancing shocks.

**8. Falsification test.** Benchmark UWM with the same annual average exposure, remainder cash. Shift weekly exposure schedules. Require CAGR ≥12%, improvement ≥4 points and drawdown ≤45%.

**9. Honest probabilities.** 28% and 39%.

#### 4. Volatility insurance with a curve veto

**1. Name and thesis.** Conditional short volatility. Investors regularly pay for equity crash protection, creating potential compensation for bearing volatility-futures risk.

**2. Instruments.** [SVXY](https://www.proshares.com/our-etfs/strategic/svxy), October 3, 2011, and SSO, June 19, 2006. US brokerage permitting volatility products, $100 with eligible fractions.

**3. Exact rules.** Daily calculate $`VIX3M/VIX`$, using the common two-session publication lag. If ratio exceeds 1.08 and VIX is below 23, enter 60% SVXY and 40% SSO. Exit both if either condition fails. While active, restore weights only monthly. SVXY currently targets −0.5× daily short-term VIX futures exposure. Portfolio equity exposure is approximately 0.8× plus volatility risk.

**4. Free, keyless data.** P and FRED [VXVCLS](https://fred.stlouisfed.org/series/VXVCLS), December 4, 2007, and [VIXCLS](https://fred.stlouisfed.org/series/VIXCLS), January 2, 1990. Begin executable evaluation February 28, 2018, following SVXY's exposure reduction. No pre-change proxy. The implied-volatility curve approximates futures conditions imperfectly.

**5. Costs.** ASSUMPTION: 8 bp per side, 20 equivalent trades, 1.6% annually, no commission or borrow. SOURCED: SVXY 0.95%, SSO 0.84%. SVXY produces a K-1.

**6. Return arithmetic.** ASSUMPTION: 65% invested. Base $`0.65(20)-1.6=11.4\%`$, **12.1% CAGR**. Pessimistic $`0.65(-45)-1.6=-30.85\%`$, **−26.5%**. Target needs 30.51% conditional log return. The premium must compensate for rare severe losses.

**7. Expected worst drawdown.** 45–70%. Overnight volatility explosions can defeat the exit rule before trading resumes. Both holdings may lose simultaneously.

**8. Falsification test.** Benchmark fixed 60/40 SVXY/SSO at matched exposure. Shift complete active blocks. Require CAGR ≥13%, drawdown ≤50% and positive net performance excluding the best twelve months collectively.

**9. Honest probabilities.** 31% and 41%.

#### 5. Bitcoin ETF accumulation

**1. Name and thesis.** Persistent Bitcoin ETF accumulation. Large allocators splitting orders over multiple sessions can transmit gradual buying pressure into Bitcoin prices.

**2. Instruments.** [IBIT](https://www.ishares.com/us/products/333011/ishares-bitcoin-trust-etf), inception January 5, 2024, [exchange trading began January 11](https://www.sec.gov/Archives/edgar/data/1980994/000143774926006058/bit20251231_10k.htm). US brokerage permitting spot Bitcoin trusts, $100.

**3. Exact rules.** Weekly compute daily close-location value $`CLV=(2C-H-L)/(H-L)`$, zero when high equals low. Calculate $`A=\sum_{21}CLV_iC_iV_i/\sum_{21}C_iV_i`$. Enter 100% IBIT when $`A>0.15`$ and 21-session average dollar volume exceeds its preceding 63-session average. Exit when $`A<0`$. Otherwise retain shares. No leverage. This extends the previous ETF-demand idea using exchange-traded volume and intraday location, without claiming to observe actual creations.

**4. Free, keyless data.** P, daily IBIT OHLCV from January 11, 2024. No prelaunch proxy. Bitcoin spot cannot reproduce ETF-specific accumulation.

**5. Costs.** ASSUMPTION: 5 bp per side, twelve equivalent trades, 0.6% annually, zero commission and borrow. SOURCED: IBIT sponsor fee 0.25%. Review the trust's shareholder tax statements, including Bitcoin dispositions for expenses.

**6. Return arithmetic.** ASSUMPTION: 55% invested. Base $`0.55(24)-0.6=12.6\%`$, **13.4% CAGR**. Pessimistic $`0.55(-60)-0.6=-33.6\%`$, **−28.5%**. Target needs 34.24% conditional log return. Bitcoin's volatility makes this conceivable without leverage.

**7. Expected worst drawdown.** 45–70%. ETF selling pressure, weekend gaps and accumulation during a prolonged bear market.

**8. Falsification test.** Benchmark exposure-matched IBIT. Shift weekly signals. Require CAGR ≥15%, improvement ≥5 points and drawdown ≤50%. Existing history remains insufficient for a strong discovery claim.

**9. Honest probabilities.** 36% and 40%.

#### 6. Gold monetary regime

**1. Name and thesis.** Real-yield and dollar-driven gold positioning. Monetary tightening changes the opportunity cost of holding gold, while hedging demand can adjust gradually.

**2. Instruments.** UGL and GLL, both December 1, 2008. US brokerage permitting commodity pools, $100.

**3. Exact rules.** Weekly measure the 63-session change in the ten-year real yield in percentage points and 63-session percentage change in the broad dollar index. Buy 100% UGL if real yield falls at least 0.25 points and the dollar falls at least 2%. Buy 100% GLL if real yield rises at least 0.25 points and the dollar rises at least 2%. Otherwise cash. Replace positions weekly. Maximum 2× directional gold-futures exposure.

**4. Free, keyless data.** P plus FRED [DFII10](https://fred.stlouisfed.org/series/DFII10), January 2, 2003, and [DTWEXBGS](https://fred.stlouisfed.org/series/DTWEXBGS), January 2, 2006. Common trading history begins December 2008. No proxy.

**5. Costs.** ASSUMPTION: 15 bp per side, eight equivalent trades, 1.2% annually, zero commission and borrow. SOURCED: both funds charge 0.95% and generate K-1s.

**6. Return arithmetic.** ASSUMPTION: 60% invested. Base $`0.60(13)-1.2=6.6\%`$, **6.8% CAGR**. Pessimistic $`0.60(-26)-1.2=-16.8\%`$, **−15.5%**. Target needs 32.39% conditional log return. SOURCED: [UGL](https://www.proshares.com/our-etfs/leveraged-and-inverse/ugl) reported 14.62% ten-year annualized NAV return through November 2026.

**7. Expected worst drawdown.** 30–45%. Central-bank purchases, geopolitical shocks and inflation expectations can overwhelm real-yield relationships.

**8. Falsification test.** Benchmark equal-exposure UGL. Shift the joint macro signal. Require CAGR ≥10%, positive performance on both directional sleeves and drawdown ≤40%.

**9. Honest probabilities.** 21% and 34%.

#### 7. Energy margin expansion

**1. Name and thesis.** Energy-sector operating leverage. Fuel demand and refining-margin improvements can precede analyst revisions to integrated energy producers' profits.

**2. Instruments.** DIG, January 30, 2007. US cash brokerage, $100.

**3. Exact rules.** Weekly calculate a simplified gasoline crack spread $`K=42G-W`$, where $`G`$ is Gulf Coast gasoline dollars per gallon and $`W`$ is WTI dollars per barrel. Enter 100% DIG when the 21-session average of $`K`$ exceeds its preceding 126-session average and WTI exceeds its 63-session-old level by 5%. Otherwise exit to cash. Maximum 2× underlying equity exposure.

**4. Free, keyless data.** P and FRED [DGASUSGULF](https://fred.stlouisfed.org/series/DGASUSGULF), June 2, 1986, and [DCOILWTICO](https://fred.stlouisfed.org/series/DCOILWTICO), January 2, 1986. Evaluate from 2007. This simplified margin differs from a refinery's actual product mix.

**5. Costs.** ASSUMPTION: 20 bp per side, eight equivalent trades, 1.6% annually, zero commission or borrow. SOURCED: DIG 0.95% net expense. Short-term gains.

**6. Return arithmetic.** ASSUMPTION: 45% invested. Base $`0.45(23)-1.6=8.75\%`$, **9.1% CAGR**. Pessimistic $`0.45(-55)-1.6=-26.35\%`$, **−23.2%**. Target requires 44.07% conditional log return. SOURCED: [DIG](https://www.proshares.com/our-etfs/leveraged-and-inverse/dig) reported 30.80% annualized over five years but only 4.27% over ten through November 2026. Regime dependence is enormous.

**7. Expected worst drawdown.** 45–65%. Demand collapse, supply intervention and refining windfalls that fail to benefit the broader energy index.

**8. Falsification test.** Benchmark matched-exposure DIG. Shift gasoline spreads relative to WTI. Require CAGR ≥12%, improvement ≥4 points and positive cumulative performance excluding 2022.

**9. Honest probabilities.** 25% and 33%.

#### 8. Turn-of-month equity exposure

**1. Name and thesis.** Turn-of-month liquidity demand. Regular pension contributions, payroll savings and institutional flows may create concentrated equity demand around month boundaries.

**2. Instruments.** [UPRO](https://www.proshares.com/our-etfs/leveraged-and-inverse/upro), June 23, 2009. US cash brokerage, $100.

**3. Exact rules.** At the close of the penultimate session of each month, schedule purchase of 100% UPRO next session. At the close of the third trading session of the new month, schedule complete liquidation next session. Hold cash otherwise. Four opening-to-opening return intervals per event, twelve scheduled events annually. Maximum 3× exposure. No price lookback. This tests a specific US institutional-flow calendar, distinct from the earlier cryptocurrency weekend/time-of-day sweep.

**4. Free, keyless data.** P from June 2009 and NYSE calendars. No proxy. Use historically published calendars where exceptional closures matter.

**5. Costs.** ASSUMPTION: 5 bp per side, 24 trades, 1.2% annually, zero commission and borrow. SOURCED: UPRO 0.88% expense. Short-term taxable gains.

**6. Return arithmetic.** ASSUMPTION: base twelve events averaging 0.85% log return, less 1.2% = 9.0%, **9.4% CAGR**. Pessimistic twelve averaging −1.5%, less 1.2% = −19.2%, **−17.5%**. Target requires 1.62% per four-session event, approximately 0.54% underlying before leverage effects.

**7. Expected worst drawdown.** 25–40%. Concentrated month-end crises, structural disappearance of predictable flows and adverse opening gaps.

**8. Falsification test.** Benchmark exposure-matched passive UPRO. Randomize one four-session window per month. Require CAGR ≥10%, null-adjusted excess ≥4 points and positive returns in at least 60% of years.

**9. Honest probabilities.** 20% and 33%.

#### 9. Treasury carry and policy direction

**1. Name and thesis.** Duration carry with policy confirmation. Borrowers pay term compensation, while policy changes can move long-duration bond prices over extended periods.

**2. Instruments.** UBT, January 19, 2010, and TBT, April 29, 2008. US cash brokerage, $100.

**3. Exact rules.** Monthly compute $`S=Y_{20}-Y_{3m}`$ and $`D=Y_{2,t}-Y_{2,t-63}`$, in percentage points. Hold 100% UBT if $`S>0.75`$ and $`D<0`$. Hold 100% TBT if $`S<0`$ and $`D>0.25`$. Otherwise cash. Replace monthly. Maximum 2× long or inverse Treasury exposure. Yield spreads are signals, not separately credited income.

**4. Free, keyless data.** P and FRED [DGS20](https://fred.stlouisfed.org/series/DGS20), January 2, 1962, [DGS3MO](https://fred.stlouisfed.org/series/DGS3MO), September 1, 1981, and [DGS2](https://fred.stlouisfed.org/series/DGS2), June 1, 1976. Begin trading history January 2010. No proxy.

**5. Costs.** ASSUMPTION: 15 bp per side, eight equivalent trades, 1.2% annually, zero commission and borrow. SOURCED: UBT 0.95%, TBT 0.93%. Taxable distributions and realized gains.

**6. Return arithmetic.** ASSUMPTION: 60% invested. Base $`0.60(10)-1.2=4.8\%`$, **4.9% CAGR**. Pessimistic $`0.60(-25)-1.2=-16.2\%`$, **−15.0%**. Target requires 32.39% conditional log return, achievable only during unusually favorable rate movements.

**7. Expected worst drawdown.** 30–45%. Inflation-driven bear steepening, long-end supply shocks and abrupt central-bank reversals.

**8. Falsification test.** Benchmark matched-exposure UBT. Shift yield signals jointly. Require CAGR ≥8%, Sharpe ≥0.65, drawdown ≤35% and positive cumulative performance during declining-equity years.

**9. Honest probabilities.** 15% and 29%.

#### 10. Industry liquidation reversal

**1. Name and thesis.** Temporary industry liquidation. Investors facing redemptions may sell liquid industry baskets aggressively, rewarding traders who absorb exceptional relative selling.

**2. Instruments.** The nine January 30, 2007 sector funds from strategy 1, plus SDS, July 11, 2006. US brokerage, $100 with fractions.

**3. Exact rules.** Daily calculate each sector's five-session log return minus the nine-sector median. Calculate cross-sectional standard deviation of these residuals. When dispersion exceeds its trailing 252-session 90th percentile and the two weakest residuals are each below −4%, allocate 25% to each loser and 50% to SDS. Hold exactly ten opening-to-opening intervals, then liquidate. Ignore overlapping signals. No interim rebalancing. Approximate equity beta cancellation, with substantial remaining industry and leverage risk. This extends Round 1 reversal into dispersion-triggered, explicitly hedged industry liquidity provision.

**4. Free, keyless data.** P from 2007, plus 257 sessions' warm-up. No proxy.

**5. Costs.** ASSUMPTION: 20 bp per side, eight round trips, 3.2% annually, zero commission and direct borrow. SOURCED: sector expenses 0.93–0.95%, SDS 0.91%. Short-term gains and potential wash sales.

**6. Return arithmetic.** ASSUMPTION: eight events averaging 1.4% log return less 3.2% = 8%, **8.3% CAGR**. Pessimistic eight averaging −3% less 3.2% = −27.2%, **−23.8%**. Target requires 2.68% per event. This is demanding for an approximately hedged portfolio.

**7. Expected worst drawdown.** 30–50%. Fundamental impairment masquerading as forced selling, continued liquidation and mismatched sector betas.

**8. Falsification test.** Benchmark equal-weight nine-sector sleeve with identical SDS hedge and event dates. Null selects two random sectors per event. Require CAGR ≥10%, improvement ≥5 points and profitable median event.

**9. Honest probabilities.** 20% and 32%.

#### 11. Yen carry and unwind

**1. Name and thesis.** Yen funding-cycle positioning. Investors borrowing in low-yield currencies earn carry during stable markets but must sometimes repurchase funding currencies rapidly under stress.

**2. Instruments.** [YCS](https://www.proshares.com/our-etfs/leveraged-and-inverse/ycs) and [YCL](https://www.proshares.com/our-etfs/leveraged-and-inverse/ycl), both November 24, 2008. US brokerage permitting currency commodity pools, $100 conditional on eligibility.

**3. Exact rules.** Weekly calculate the 63-session percentage change in yen per dollar and the 21-session mean VIX. Hold 100% YCS when USD/JPY rises more than 2% and mean VIX is below 20. Hold 100% YCL when USD/JPY falls more than 2% and mean VIX exceeds 25. Otherwise cash. Maximum 2× currency exposure. Product returns incorporate actual financing effects. This is a funding-regime proxy, without directly observing the interest differential.

**4. Free, keyless data.** P plus FRED [DEXJPUS](https://fred.stlouisfed.org/series/DEXJPUS), January 4, 1971, and VIXCLS from 1990. Begin November 2008. No proxy.

**5. Costs.** ASSUMPTION: 30 bp per side, six equivalent trades, 1.8% annually, zero commission and direct borrowing. SOURCED: both expense ratios 0.95%, both K-1 products. Reject executable status if observed spreads invalidate the model.

**6. Return arithmetic.** ASSUMPTION: 75% invested. Base $`0.75(10)-1.8=5.7\%`$, **5.9% CAGR**. Pessimistic $`0.75(-19)-1.8=-16.05\%`$, **−14.8%**. Target requires 26.71% conditional log return. SOURCED: [YCS](https://www.proshares.com/our-etfs/leveraged-and-inverse/ycs) reported 22.87% five-year and 11.31% ten-year annualized NAV returns through November 2026.

**7. Expected worst drawdown.** 25–40%. Sudden Japanese policy changes, intervention and overnight carry unwinds.

**8. Falsification test.** Benchmark exposure-matched YCS. Randomize VIX history relative to currency trends. Require CAGR ≥8%, drawdown ≤35% and improvement ≥3 points over a directional-only control.

**9. Honest probabilities.** 16% and 28%.

#### 12. Federal Reserve reaction drift

**1. Name and thesis.** Post-FOMC cross-market drift. Investors may adjust equity risk gradually when bond and equity markets agree about the implications of monetary policy.

**2. Instruments.** UPRO, June 23, 2009, SDS, July 11, 2006, and signal-only IEF, July 22, 2002. US cash brokerage, $100.

**3. Exact rules.** On each regularly scheduled FOMC statement date, calculate one-session total returns of UPRO and IEF at 6 p.m. If both are positive, buy 100% UPRO next session. If both are negative, buy 100% SDS. Otherwise remain in cash. Hold ten opening-to-opening intervals, then liquidate. Ignore unscheduled decisions and overlapping events. Maximum exposure 3× long or 2× inverse. This tests post-announcement transmission, separate from the documented pre-announcement effect.

**4. Free, keyless data.** P from June 2009 and [Federal Reserve meeting calendars](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm), including linked historical material. Use actual statement dates and archive prospective schedules.

**5. Costs.** ASSUMPTION: 5 bp per side, six round trips annually, 0.6% friction, zero commission and borrow. SOURCED: UPRO 0.88%, SDS 0.91%. Short-term gains.

**6. Return arithmetic.** ASSUMPTION: six qualifying events averaging 1.6% log return less 0.6% = 9%, **9.4% CAGR**. Pessimistic six averaging −3% less 0.6% = −18.6%, **−17.0%**. Target requires 3.14% per ten-session event. Actual qualifying frequency could be materially lower.

**7. Expected worst drawdown.** 25–45%. Policy reversals, inflation surprises and rapid unwinding of announcement-day reactions.

**8. Falsification test.** Benchmark matched-exposure UPRO. Draw placebo announcement dates from the same month and weekday, excluding actual meetings and adjacent sessions. Require CAGR ≥10%, improvement ≥4 points and positive median event.

**9. Honest probabilities.** 17% and 30%.

---

### C. Ideas considered and rejected

- **Another monthly Bitcoin/QQQ/gold rotation:** The calendar and accounting corrections are necessary research maintenance. A fresh parameter search offers little independent evidence.
- **Leveraged Bitcoin moving-average timing:** Earlier rounds already explored this extensively, including poor recent validation.
- **Coinbase spot replication of global momentum:** The dashboard's `us_versions.json` shows substantial deterioration under US universe and fee constraints.
- **Leveraging the staked Ether hedge:** Actual funding, collateral yield, whole-contract sizing and liquidation risk remain unresolved.
- **Offshore perpetual funding arbitrage:** Incompatible with the account's jurisdiction.
- **Weekly naked index put selling:** Tail exposure and margin requirements make it unsuitable for this account.
- **Systematic credit spreads on SPY:** Contract granularity and the absence of verified free historical executable option chains undermine credible testing at this size.
- **Zero-day option strategies:** Intraday spread, fill and path dependence overwhelm what daily free data can establish.
- **Post-earnings drift across individual stocks:** Worth revisiting once point-in-time constituent and timestamped earnings-surprise histories are available without survivorship bias.
- **Leveraged closed-end-fund discount capture:** Historical NAV availability, distributions and stale pricing require a separate data project.
- **Kalshi favorite harvesting:** Existing evidence suggests insufficient net edge after realistic execution,-event dependence and contract rounding.
- **Machine-learned combination of these twelve:** Premature after approximately 12,441 earlier variants. First establish which underlying effects survive independently.

---

### D. Sources and evidence limits

#### Economic research

The following sources motivate hypotheses. None establishes the performance of the exact proposed rules.

- Moskowitz and Grinblatt, [Do Industries Explain Momentum?](https://onlinelibrary.wiley.com/doi/full/10.1111/0022-1082.00146), for industry-level return persistence.
- Moskowitz, Ooi and Pedersen, [Time Series Momentum](https://www.aqr.com/Insights/Research/Journal-Article/Time-Series-Momentum), for directional trends across diversified futures.
- Federal Reserve, [Recession Risk and the Excess Bond Premium](https://www.federalreserve.gov/econresdata/notes/feds-notes/2016/recession-risk-and-the-excess-bond-premium-20160408.html), for credit conditions and economic risk.
- Federal Reserve, [What Is Certain about Uncertainty?](https://www.federalreserve.gov/econres/ifdp/files/ifdp1294.pdf), for interpreting volatility measures.
- Chicago Fed, [What Drives Gold Prices?](https://www.chicagofed.org/publications/chicago-fed-letter/2021/464), for real rates and gold.
- Energy Information Administration, [Crack spread explanation](https://www.eia.gov/todayinenergy/includes/crackspread_explain.php), for refinery-margin economics.
- McConnell and Xu, [Equity Returns at the Turn of the Month](https://rpc.cfainstitute.org/research/financial-analysts-journal/2008/equity-returns-at-the-turn-of-the-month), for calendar effects.
- BIS, [The market turbulence and carry trade unwind of August 2024](https://www.bis.org/publications/bulletin-90-market-turbulence-and-carry-trade-unwind-august-2024), for funding-currency risk.
- New York Fed, [The Pre-FOMC Announcement Drift](https://www.newyorkfed.org/research/staff_reports/sr512.html), providing a related but different monetary-policy event hypothesis.

#### Implementation and benchmarks

Issuer pages linked in each strategy establish inception dates, fund objectives and quoted expenses. Historical fees and benchmark changes can differ from current disclosures.

Use [Invesco QQQ](https://www.invesco.com/us/en/financial-products/etfs/invesco-qqq-trust-series-1.html), inception March 10, 1999, with reinvested distributions for the universal opportunity-cost comparison.

The [FRED CSV endpoint](https://fred.stlouisfed.org/graph/fredgraph.csv?id=DFII10) accepts individual series identifiers listed above. Exact opening-price histories, vintage macroeconomic availability, fractional eligibility of every specialist ETF and observed execution spreads have not been independently established here. These are implementation checks for the backtests.

The repository evidence includes the requested reports, Round 5 CSVs, dashboard rows, market-data modules and prior Round 4 research manuscript. In particular, `results/ROUND4_INSPECT.md` documents 68 cryptocurrency histories ending early and 104 extreme daily moves. Those observations reinforce the case for testing fixed, transparent instrument universes before undertaking another large cryptocurrency search.

#### Final recommendation

Fix the accounting engine first. Run the twelve defaults once, beginning with the first three. Publish every result, including failures, with actual turnover, annual returns, drawdowns, exposure, benchmark differences and randomized comparisons.

A strategy delivering 10–13% with genuinely independent returns and controlled drawdowns would be a valuable discovery. A historical 20% winner that depends on free rebalancing, favorable execution, concentrated leverage or another round of selection would provide much weaker evidence.

**The most important asset remaining in this project is untouched 2027 onward data. Preserve it.**
