#!/bin/bash
# Weekly review: refresh 2y daily data, re-run the research grid and the portfolio sim of the current settings.
cd "$(dirname "$0")/.." || exit 1
python3 -I bin/fetch.py daily | tail -2
python3 -I bin/research_daily.py | head -12
echo "--- current B1 portfolio sim"
python3 -I bin/portsim.py '{"rank":"mom"}' 2>/dev/null
echo "--- live B1 journal"
[ -f trader/journal.csv ] && python3 -I - <<'P'
import csv
r=list(csv.DictReader(open('trader/journal.csv')))
if r:
    p=[float(x['pnl_usd']) for x in r]; print('trades',len(r),'wins',sum(x>0 for x in p),'total $%.2f'%sum(p),'avg ret %.2f%%'%(sum(float(x['ret_pct']) for x in r)/len(r)))
P
