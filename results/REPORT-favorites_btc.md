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

**favorites failed:**
```
ab/run_all.py", line 264, in main
    job()
  File "/home/runner/work/trading-lab/trading-lab/tradelab/run_all.py", line 257, in <lambda>
    ("favorites", lambda: run_favorites(lines, results, max_events, a.final)),
                          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/runner/work/trading-lab/trading-lab/tradelab/run_all.py", line 187, in run_favorites
    ev_by = _dev_only({b: kalshi.event_level(kalshi.favorites_trades(snap, *b)) for b in bands}, final)
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/home/runner/work/trading-lab/trading-lab/tradelab/run_all.py", line 157, in _dev_only
    return ev_by if final else {k: v[v.index < HOLDOUT] for k, v in ev_by.items()}
                                     ^^^^^^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.12.16/x64/lib/python3.12/site-packages/pandas/core/ops/common.py", line 140, in new_method
    return method(self, other)
           ^^^^^^^^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.12.16/x64/lib/python3.12/site-packages/pandas/core/arraylike.py", line 53, in __lt__
    return self._cmp_method(other, operator.lt)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.12.16/x64/lib/python3.12/site-packages/pandas/core/indexes/range.py", line 1468, in _cmp_method
    return super()._cmp_method(other, op)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.12.16/x64/lib/python3.12/site-packages/pandas/core/indexes/base.py", line 7782, in _cmp_method
    result = ops.comparison_op(self._values, other, op)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "/opt/hostedtoolcache/Python/3.12.16/x64/lib/python3.12/site-packages/pandas/core/ops/array_ops.py", line 344, in comparison_op
    res_values = op(lvalues, rvalues)
                 ^^^^^^^^^^^^^^^^^^^^
TypeError: '<' not supported between instances of 'numpy.ndarray' and 'Timestamp'

```

## D. Kalshi daily Bitcoin contracts vs a spot + volatility model (2h before close)

Calibration on 1600 contracts (lower is better): Brier score model 0.0772 vs Kalshi mid price 0.4981.

Train/test split at 2025-09-22. Edge margin chosen on train: 10.0c.

- **Test half (out-of-sample)**: {"events": 100, "mean_ret_per_bet": 37.291099437628674, "win_rate": 0.97, "t_stat": 25.444225514983884, "worst_bet": -1.0, "start": "2025-09-22", "end": "2025-12-31"}

All margins, whole sample (reference):

- margin 0.0c: {"events": 199, "mean_ret_per_bet": 32.41692819987197, "win_rate": 0.9748743718592965, "t_stat": 36.19741485730242, "worst_bet": -1.0, "start": "2025-06-15", "end": "2025-12-31"}
- margin 2.0c: {"events": 199, "mean_ret_per_bet": 34.61808486254407, "win_rate": 0.9748743718592965, "t_stat": 38.04225497382721, "worst_bet": -1.0, "start": "2025-06-15", "end": "2025-12-31"}
- margin 4.0c: {"events": 199, "mean_ret_per_bet": 36.201876374727746, "win_rate": 0.9748743718592965, "t_stat": 38.96112314271415, "worst_bet": -1.0, "start": "2025-06-15", "end": "2025-12-31"}
- margin 6.0c: {"events": 199, "mean_ret_per_bet": 37.128623952610525, "win_rate": 0.9748743718592965, "t_stat": 39.49068360237723, "worst_bet": -1.0, "start": "2025-06-15", "end": "2025-12-31"}
- margin 10.0c: {"events": 199, "mean_ret_per_bet": 39.09638518849424, "win_rate": 0.9748743718592965, "t_stat": 41.4379578774841, "worst_bet": -1.0, "start": "2025-06-15", "end": "2025-12-31"}
