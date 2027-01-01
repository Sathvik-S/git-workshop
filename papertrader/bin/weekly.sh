#!/bin/bash
# Weekly review of the live strategy (C7). Fetches once, then runs the independent checks side by side (under a minute).
cd "$(dirname "$0")/.." || exit 1
rm -rf data/max; python3 -I bin/fetch_max.py | head -2
(cd bin && python3 -W ignore -c 'from rising1 import MK, get; [get(k) for k in MK]') || echo 'WARN other markets not fetched'   # shared cache first, so parallel checks never write the same file
O=$(mktemp -d); i=0
chk() { local f="$O/$i"; i=$((i+1)); { echo "--- $1"; shift; python3 -W ignore "$@"; } >"$f" 2>&1 & }
chk "C7 vs C6 vs C5 vs C4 vs C3 vs QQQ vs SPY" bin/live_check.py
chk "live signal equals backtest?" bin/live_parity.py
chk "month by month, live holding method (0.6x = C5, 1.3x = C6)" bin/monthly3.py
chk "early re-entry (C7) vs C6" bin/monthly4.py
chk "stress test" bin/rising2.py
chk "does acting at 15:30-15:45 keep the edge?" bin/fill_time_check.py
wait; cat "$O"/*; rm -r "$O"
