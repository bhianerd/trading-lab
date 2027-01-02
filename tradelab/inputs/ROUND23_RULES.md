# Round 23: prediction markets and crypto in one strategy

Written and committed on January 2, 2027, before any result of this round existed. What round 21 showed is already known: Kalshi's "will Bitcoin or Ether reach
this price" contracts run 1 to 7 cents dearer than options. Every line below is counted as a try, whatever it shows.

**Money:** $1,500, each year starting again. Longs in Bitcoin and Ether as fund shares (0.05% a side, 0.25% a year), shorts in Kalshi's small futures (0.13% a
side, funding paid or received). No interest on idle money. Half the account a coin, each sized down when its volatility is above 40%, as in round 10.
**Timing:** Kalshi's daily quotes close at midnight New York time. A signal uses middle prices from that quote and trades at Bitcoin's and Ether's price one full hour
later. Positions are checked once a day.

## A. Prediction market prices as the signal
Each signal is long (+1), short (-1) or nothing (0) for both coins.
| | What | Long when | Nothing when | Days looked back |
|---|---|---|---|---|
| F | Rate Kalshi expects after the next Fed meeting (at least a day away), same meeting then and now | it fell | it moved less than 1, 3, 5 hundredths of a point | 1, 5, 20 |
| R | Kalshi's chance of a US recession, the contract ending next that has 60 days or more left | it fell | it moved less than 2, 3, 5 cents | 1, 5, 20 |
| W | Average change of Kalshi's crypto law and policy contracts where yes is good for crypto (stablecoin law, market structure, Clarity Act, Bitcoin reserve, crypto reserve, crypto tax break) | it rose | it moved less than 1 cent | 5, 20 |
| T | Polymarket's chance of Trump winning in 2024 (read only), until election day | it rose | it moved less than 1 cent | 5, 20 |
| D | How much dearer Kalshi's upside contracts are than options, less the same for downside contracts (options say 5% to 40%) | below its own median of the last 60 days (the crowd is too gloomy) | fewer than 30 days of history | level |
| D' | The same, the other way round | above it | | level |
| B | One-day change of D's number | it rose | it moved less than 1 cent | 1 |
| V | Vote: F5 + R5 + W5 + T5 + D | the sum is above zero | the sum is zero | |

Each one three ways: **alone** (full size long or short), **half** (round 10's trend, half size when the signal disagrees), **flat** (the trend, no position when it disagrees).

## B. Kalshi contracts joined to the Bitcoin and Ether position
On top of the trend position, in dollars. Contracts pay $1. Fee 7% of price times (1 - price). Sold at the bid, bought at the ask, held to the end.
- **C1 paid cover:** on the first day a month's contracts have quotes, for each coin with a position of at least a tenth of its half: sell the contract on the side the position gains from, the one options put nearest 20% (8% to 40%).
  As many as the position would gain on the way to that price, but at most 10% of the account at risk.
- **C2:** C1 only where the bid after the fee is 3 cents or more above options.
- **C3 crash cover:** the same day, buy the contract on the side the position loses from, the one options put nearest 10% (3% to 20%), half as many as the position would lose on the way there, for at most 2% of the account.
- **C4:** C3 only where the ask is at or below what options say.
- **C5 one book:** sell any month or year contract the first time its bid after the fee is 3 cents or more above options. 4% of the account at risk each, 40% in all. What Bitcoin and Ether each contract leans on is added to the trend's
  position, so one daily trade in funds and small futures serves both.
- **C6:** C5 with 5 cents. **C7:** C6 without the trend.

## C. Kalshi against options on contracts not used before
Friday's "Bitcoin (Ether) above X at 5 PM" contracts, three days and one day before they end. Options' chance comes from Deribit trades in the six hours before.
- **E1, E2:** sell where the bid after the fee is 3 cents or more above options, three days and one day before. **E3, E4:** buy where the ask with the fee is 3 cents or more below. The direction is cancelled once a day.

## D. Who moves first
Does the last hour's change in F, R, the 2024 election price, or D's contracts (less what Bitcoin's own move explains) say anything about Bitcoin's next hour? One t-value each, and the other way round for comparison.

## What counts as a pass
20% a year or more after costs in every period (2022 to 2024 where there is data, 2025, 2026), and fewer than 0.05 lucky versions expected among all versions tried in all rounds (13,720 before this round, about 60 here).
A signal has to beat the trend alone by more than luck to earn a place next to it.
