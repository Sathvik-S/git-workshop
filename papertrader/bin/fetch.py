"""Download Yahoo bars for the universe.
usage: fetch.py daily|intra [outdir]
daily: 2y of 1d bars -> data/daily/SYM.json ; intra: 60d of 5m bars -> data/intra/SYM.json
"""
import sys, os, json, time
sys.path.insert(0, '/home/user/jakeschincariol/day-trader-skill/trader-scanner')
import scan

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
kind = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, 'data', kind)
os.makedirs(out, exist_ok=True)
rng, iv = {'daily10': ('10y', '1d'), 'daily': ('2y', '1d'), 'intra': ('60d', '5m'), 'ext': ('60d', '5m')}[kind]
syms = open(os.path.join(ROOT, 'trader', 'universe.txt')).read().split()
ok = bad = 0
for s in syms:
    try:
        t = scan.yahoo_get('/v8/finance/chart/%s?range=%s&interval=%s%s' % (s, rng, iv, '&includePrePost=true' if kind == 'ext' else ''))
        r = json.loads(t)['chart']['result'][0]
        q = r['indicators']['quote'][0]
        rows = [(ts, o, h, l, c, v) for ts, o, h, l, c, v in
                zip(r['timestamp'], q['open'], q['high'], q['low'], q['close'], q['volume'])
                if None not in (o, h, l, c)]
        json.dump(rows, open(os.path.join(out, s + '.json'), 'w'))
        ok += 1
    except Exception as e:
        bad += 1
        print('fail', s, str(e)[:80])
    time.sleep(0.15)
print('done', kind, 'ok', ok, 'bad', bad)
