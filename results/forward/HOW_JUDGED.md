# The forward set: what it is and how it will be judged

Written on January 1, 2027, before the first paper day. Nothing below changes afterwards.

## What runs
- 369 different strategies, 315 of them in crypto, plus 57 comparisons: 50 coin flips and 7 accounts that only hold something. The full list is in [strategies.csv](strategies.csv), the rules in [forward_rules.py](../../tradelab/forward_rules.py).
- They were chosen for variety, with usual textbook settings, and not for past returns. Past returns were not looked at, and none was dropped for them.
- Everything can be traded from a US account: coins on Coinbase, Coinbase's US futures, US stocks and funds.
- Each starts with a pretend $100. The first decision uses the closes of January 1, 2027. Every order fills one close later, so the first ones fill at the close of January 2, or January 4 for stocks.
- Costs each way are in [costs.csv](costs.csv): 0.08% for Bitcoin and Ether futures, 0.12% or 0.25% for other futures, 0.50% for coins bought outright, 0.05% or 0.10% for funds and stocks. Buyers of futures pay Coinbase's published funding and sellers receive it. Selling stocks or funds short costs 1% a year. Taxes are not counted.
- Positions drift with prices between trades. A position that grows past one and a half times the account is cut back. Nobody borrows.

## Why 20% alone proves nothing
With no skill at all, about 90 of the 369 would still make 20% in a year, and 19 times in 20 the number is between 41 and 174. That comes from replaying made-up years with each strategy's real swings from 2022 to 2026 and any past edge taken out. Many of them move together, so the set behaves like about 19 unrelated strategies.

## To pass the first look, all four must hold
The first look is on **January 1, 2028**, over January 2 to December 31, 2027.
1. It made 20% a year or more after costs.
2. What it made beyond riding Bitcoin and the US stock market has a t-value above 4.00. If none of them had any edge, the best of all would reach that only 1 time in 40.
3. It was up in both halves of the year.
4. Its worst drop stayed under 35%.

## The second look
The 10 with the highest t-values that meet 1, 3 and 4 but not 2 form a shortlist. They run on unchanged and are judged on 2028 alone, on **January 1, 2029**, with a limit of 2.86 for ten strategies. That again allows luck 1 time in 40. The others keep running but are not judged again.

## What this can and can't find
One year is short, so even a real edge can miss. An edge that earns twice its yearly swings passes the first look about 2 times in 100 and the second, once on the shortlist, about 19 in 100. At three times its swings that is 15 and 56. Nothing passing would not prove that nothing works.

## Keeping it honest
- [FROZEN.json](FROZEN.json) holds a fingerprint of the rules, the engine, the judging code, the list and the luck figures. The daily run stops if any of them differs.
- Days are added and never rewritten: [accounts.csv](accounts.csv) has every value, with the date it was recorded.
- If a fault has to be fixed, the change, its date and the strategies it touches are written here, and those strategies can no longer pass.
- Until the first look, the dashboard shows counts only and names no winner.
