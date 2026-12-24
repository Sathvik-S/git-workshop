#!/bin/bash
# Weekly review of the live strategy (C4). About a minute. Older stock-trade research (B2, retired) is still in bin/ if needed.
cd "$(dirname "$0")/.." || exit 1
rm -rf data/max; python3 -I bin/fetch_max.py | head -2
echo "--- C4 vs C3 vs QQQ vs SPY"; python3 -W ignore bin/c4_check.py
echo "--- live signal equals backtest?"; python3 -W ignore bin/c4_parity.py
echo "--- stress test"; python3 -W ignore bin/sideways6.py
