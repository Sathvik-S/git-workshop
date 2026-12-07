#!/bin/bash
# Weekly review: refresh 2y daily data, re-run the research grid and the portfolio sim of the current settings.
cd "$(dirname "$0")/.." || exit 1
python3 -I bin/fetch.py daily | tail -2
python3 -I bin/research_daily.py | head -12
echo "--- current B2 portfolio sim (regular hours only)"
python3 -I bin/portsim.py '{"rank":"mom","tp":0.015,"H":5,"slots":6}' 2>/dev/null
echo "--- extended-hours take-profit research (60d 5m, conservative)"
python3 -I bin/fetch.py ext | tail -1
CONS=1 python3 -I bin/research_ext.py
echo "--- C1 core check (10y, QLD/T-bills switch + blend with B2 curve)"
python3 -I bin/fetch.py daily10 | tail -1
DAILY=daily10 DUMP=data/b2eq.json python3 -I bin/portsim.py '{"rank":"mom","tp":0.015,"H":5,"slots":6}' >/dev/null 2>&1
python3 -I bin/c1_check.py
echo "--- live journal"
[ -f trader/journal.csv ] && python3 -I - <<'P'
import csv
r=list(csv.DictReader(open('trader/journal.csv')))
if r:
    p=[float(x['pnl_usd']) for x in r]; print('trades',len(r),'wins',sum(x>0 for x in p),'total $%.2f'%sum(p),'avg ret %.2f%%'%(sum(float(x['ret_pct']) for x in r)/len(r)))
P
