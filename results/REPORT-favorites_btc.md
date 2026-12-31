# Backtest report

Data window 2020-01 to 2025-12 (development run, 2026 holdout excluded). Every number below is net of fees and slippage.

## C. Kalshi favorites (buy the side priced in a favorite band, at the ask, paying the taker fee)

- KXBTCD (2h before close): 200 events, 1400 market snapshots
- KXETHD (2h before close): 200 events, 1307 market snapshots
- KXINXU (2h before close): 197 events, 1163 market snapshots
- KXNASDAQ100U (2h before close): 197 events, 1096 market snapshots
- KXHIGHNY (14h before close): 200 events, 1200 market snapshots
- KXHIGHCHI (14h before close): 200 events, 1200 market snapshots
- KXHIGHMIA (14h before close): 200 events, 1200 market snapshots
- KXHIGHAUS (14h before close): 200 events, 1200 market snapshots

Train/test split at 2025-09-17. Band chosen on train: 90-97c.

- **Test half (out-of-sample)**: {"events": 366, "mean_ret_per_bet": -0.01754623173999292, "win_rate": 0.9234972677595629, "t_stat": -1.3779276403940466, "worst_bet": -1.0, "start": "2025-09-17", "end": "2025-12-31"}

All bands, whole sample (reference):

- 70-85c: {"events": 646, "mean_ret_per_bet": -0.1333480345979281, "win_rate": 0.5959752321981424, "t_stat": -6.44648979399875, "worst_bet": -1.0, "start": "2025-03-14", "end": "2025-12-31"}
- 80-92c: {"events": 721, "mean_ret_per_bet": -0.030712693176181725, "win_rate": 0.8210818307905686, "t_stat": -2.1668306802304786, "worst_bet": -1.0, "start": "2025-03-14", "end": "2025-12-31"}
- 85-95c: {"events": 753, "mean_ret_per_bet": -0.008534277929679177, "win_rate": 0.8924302788844621, "t_stat": -0.7824602890591995, "worst_bet": -1.0, "start": "2025-03-14", "end": "2025-12-31"}
- 90-97c: {"events": 732, "mean_ret_per_bet": -0.013653430103304082, "win_rate": 0.9289617486338798, "t_stat": -1.5245000131808342, "worst_bet": -1.0, "start": "2025-03-14", "end": "2025-12-31"}
- 93-98c: {"events": 747, "mean_ret_per_bet": -0.015876207424719877, "win_rate": 0.9477911646586346, "t_stat": -2.119424805991241, "worst_bet": -1.0, "start": "2025-03-14", "end": "2025-12-31"}

## D. Kalshi daily Bitcoin contracts vs a spot + volatility model (2h before close)

Options-implied version (Deribit DVOL): Brier score 0.0918 on 1332 contracts.

- **Options-implied model, test half**: margin 0.0c, {"events": 79, "mean_ret_per_bet": -0.2723750795426666, "win_rate": 0.3291139240506329, "t_stat": -3.1966608335001965, "worst_bet": -1.0, "start": "2025-09-23", "end": "2025-12-31"}
  - margin 0.0c, whole sample: {"events": 163, "mean_ret_per_bet": -0.4138301963405802, "win_rate": 0.26993865030674846, "t_stat": -6.908584671943349, "worst_bet": -1.0, "start": "2025-06-15", "end": "2025-12-31"}
  - margin 2.0c, whole sample: {"events": 115, "mean_ret_per_bet": -0.455987210862096, "win_rate": 0.26956521739130435, "t_stat": -4.715618061230343, "worst_bet": -1.0, "start": "2025-06-21", "end": "2025-12-31"}
  - margin 4.0c, whole sample: {"events": 75, "mean_ret_per_bet": -0.722789311277951, "win_rate": 0.17333333333333334, "t_stat": -11.071791798869617, "worst_bet": -1.0, "start": "2025-06-21", "end": "2025-12-31"}
  - margin 6.0c, whole sample: {"events": 54, "mean_ret_per_bet": -0.6353597747240487, "win_rate": 0.18518518518518517, "t_stat": -4.455203609816847, "worst_bet": -1.0, "start": "2025-06-21", "end": "2025-12-31"}
  - margin 10.0c, whole sample: {"events": 20, "mean_ret_per_bet": -1.0, "win_rate": 0.0, "t_stat": NaN, "worst_bet": -1.0, "start": "2025-06-29", "end": "2025-12-27"}

Calibration on 1332 contracts (lower is better): Brier score model 0.0903 vs Kalshi mid price 0.0909.

Train/test split at 2025-10-03. Edge margin chosen on train: 0.0c.

- **Test half (out-of-sample)**: {"events": 75, "mean_ret_per_bet": -0.24009523084885753, "win_rate": 0.36, "t_stat": -2.590556397098504, "worst_bet": -1.0, "start": "2025-10-03", "end": "2025-12-31"}

All margins, whole sample (reference):

- margin 0.0c: {"events": 154, "mean_ret_per_bet": -0.24971065400651613, "win_rate": 0.4155844155844156, "t_stat": -3.860325798156785, "worst_bet": -1.0, "start": "2025-06-15", "end": "2025-12-31"}
- margin 2.0c: {"events": 105, "mean_ret_per_bet": -0.3579352046264911, "win_rate": 0.3523809523809524, "t_stat": -4.48417898518013, "worst_bet": -1.0, "start": "2025-06-15", "end": "2025-12-31"}
- margin 4.0c: {"events": 71, "mean_ret_per_bet": -0.4750418376533464, "win_rate": 0.29577464788732394, "t_stat": -5.120173579820193, "worst_bet": -1.0, "start": "2025-06-21", "end": "2025-12-31"}
- margin 6.0c: {"events": 35, "mean_ret_per_bet": -0.5097983740136751, "win_rate": 0.2857142857142857, "t_stat": -3.778716773999746, "worst_bet": -1.0, "start": "2025-06-25", "end": "2025-12-31"}
- margin 10.0c: {"events": 15, "mean_ret_per_bet": -0.8431155407899593, "win_rate": 0.13333333333333333, "t_stat": -7.886418743392034, "worst_bet": -1.0, "start": "2025-06-28", "end": "2025-12-27"}
