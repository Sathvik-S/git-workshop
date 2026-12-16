import sys, os, json, numpy as np
sys.path.insert(0, '/home/user/jakeschincariol/day-trader-skill/trader-scanner'); import scan
def closes(s):
    r = json.loads(scan.yahoo_get('/v8/finance/chart/%s?range=10y&interval=1d' % s))['chart']['result'][0]
    return {t // 86400: c for t, c in zip(r['timestamp'], r['indicators']['quote'][0]['close']) if c}
Q, L = closes('QQQ'), closes('QLD')
b = {t // 86400: v for t, v in json.load(open('data/b2eq.json'))}
days = sorted(set(Q) & set(L) & set(b)); q = np.array([Q[d] for d in days])
on = False; st = 200; R = []
for i in range(st, len(days) - 1):
    m = q[i-174:i+1].mean()
    if q[i] > m*1.02: on = True
    elif q[i] < m*0.98: on = False
    vol = np.std(q[i-9:i+1]/q[i-10:i]-1)*np.sqrt(252); inn = on and vol < 0.40
    cr = L[days[i+1]]/L[days[i]]-1 if inn else 0.03/252
    br = b[days[i+1]]/b[days[i]]-1
    R.append((inn, cr, br))
def rep(name, f):
    r = np.array([f(*x) for x in R]); h = len(r)//2
    out = []
    for seg in (r, r[:h], r[h:]):
        eq = np.cumprod(1+seg); out.append('%+5.1f%%/yr DD %5.1f%%' % (100*(eq[-1]**(252/len(seg))-1), 100*(eq/np.maximum.accumulate(eq)-1).min()))
    print('%-42s %s' % (name, ' | '.join(out)))
print('full 10y | first 5y | last 5y')
rep('B2 stock trades alone', lambda i,c,b: b)
rep('C2 now: 80% core / 20% B2 always', lambda i,c,b: .8*c+.2*b)
for w in (0.0, 0.1, 0.4, 0.6, 0.8, 1.0):
    rep('20%% B2 in uptrend, %d%% B2 when in T-bills' % (100*w), lambda i,c,b,w=w: .8*c+.2*b if i else (1-w)*c+w*b)
