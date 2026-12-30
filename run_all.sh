#!/usr/bin/env bash
# One command for the whole study: offline tests, then every backtest.
# Downloads only free, public, read-only market data (Binance bulk archive, Kalshi public API).
# Usage: ./run_all.sh [--quick] [--only trend,carry,favorites,btc]
set -euo pipefail
cd "$(dirname "$0")"
python3 -m pip install -q -r requirements.txt
python3 -m pytest -q tests
python3 -m tradelab.run_all "$@"
echo "Report written to results/REPORT.md"
