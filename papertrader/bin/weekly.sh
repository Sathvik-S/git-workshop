#!/bin/bash
# Weekly review of the live strategy (C7). About a minute. Older stock-trade research (B2, retired) is still in bin/ if needed.
cd "$(dirname "$0")/.." || exit 1
rm -rf data/max; python3 -I bin/fetch_max.py | head -2
echo "--- C7 vs C6 vs C5 vs C4 vs C3 vs QQQ vs SPY"; python3 -W ignore bin/live_check.py
echo "--- live signal equals backtest?"; python3 -W ignore bin/live_parity.py
echo "--- stress test"; python3 -W ignore bin/rising2.py
echo "--- does acting at 15:30-15:45 keep the edge?"; python3 -W ignore bin/fill_time_check.py
echo "--- month by month, live holding method (0.6x = C5, 1.3x = C6)"; python3 -W ignore bin/monthly3.py
echo "--- early re-entry (C7) vs C6"; python3 -W ignore bin/monthly4.py
