"""Full-history daily OHLC + dividend-adjusted close for the core/ETF research -> data/max/SYM.json"""
import sys, os, json, time
sys.path.insert(0, '/home/user/jakeschincariol/day-trader-skill/trader-scanner')
import scan
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'max'); os.makedirs(OUT, exist_ok=True)
for s in ('QQQ', 'QLD', 'SPY', 'GLD', 'TLT', 'IEF', '^IRX', '^VIX', '^VXN', 'XLK', 'XLU', 'XLP', 'XLV', 'XLE', 'XLF', 'XLI', 'XLB', 'XLY', 'IWM', 'EFA', 'DBC', 'UUP', 'PSQ'):
    try:
        r = json.loads(scan.yahoo_get('/v8/finance/chart/%s?period1=800000000&period2=%d&interval=1d&events=div' % (s.replace('^', '%5E'), int(time.time()))))['chart']['result'][0]
        q = r['indicators']['quote'][0]; adj = r['indicators'].get('adjclose', [{}])[0].get('adjclose') or q['close']
        rows = [x for x in zip(r['timestamp'], q['open'], q['high'], q['low'], q['close'], adj) if None not in x]
        json.dump(rows, open(os.path.join(OUT, s.strip('^') + '.json'), 'w'))
        print(s, len(rows), time.strftime('%Y-%m-%d', time.gmtime(rows[0][0])), time.strftime('%Y-%m-%d', time.gmtime(rows[-1][0])))
    except Exception as e: print('fail', s, repr(e)[:100])
