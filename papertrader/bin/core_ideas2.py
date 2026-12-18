"""Week of Dec 18: asymmetric entry/exit bands and partial entry for the C3 core (vol10<40% guard kept).
Idea: QQQ rallied +5% since Dec 7 while still below the +2% entry band; would an earlier re-entry pay over 10y?"""
import sys, json, numpy as np
sys.path.insert(0, '/home/user/jakeschincariol/day-trader-skill/trader-scanner')
import scan
def closes(s):
    r = json.loads(scan.yahoo_get('/v8/finance/chart/%s?range=10y&interval=1d' % s))['chart']['result'][0]
    return {t // 86400: c for t, c in zip(r['timestamp'], r['indicators']['quote'][0]['close']) if c}
X = {s: closes(s) for s in ('QQQ', 'QLD')}
days = sorted(set(X['QQQ']) & set(X['QLD']))
q = np.array([X['QQQ'][d] for d in days]); l = np.array([X['QLD'][d] for d in days]); n = len(q); st = 200
rq = np.r_[0, q[1:] / q[:-1] - 1]; rl = np.r_[0, l[1:] / l[:-1] - 1]
m = np.array([q[max(0, i - 174):i + 1].mean() for i in range(n)])
vol = np.array([np.std(rq[max(1, i - 9):i + 1]) * np.sqrt(252) if i > 2 else 0 for i in range(n)])
def weights(ein, eout, half=None):
    on = False; w = np.zeros(n)
    for i in range(n):
        if q[i] > m[i] * (1 + ein): on = True
        elif q[i] < m[i] * (1 - eout): on = False
        if vol[i] >= 0.40: w[i] = 0
        elif on: w[i] = 1
        elif half is not None and q[i] > m[i] * (1 + half): w[i] = 0.5
    return w
def rep(name, w):
    r = np.zeros(n); c = 0.03 / 252
    for i in range(st, n - 1): r[i + 1] = w[i] * rl[i + 1] + (1 - w[i]) * c
    r = r[st:]; out = []
    for seg in (r, r[:len(r) // 2], r[len(r) // 2:]):
        eq = np.cumprod(1 + seg); yrs = len(seg) / 252
        out.append('%+6.1f%% %6.1f%%' % (100 * (eq[-1] ** (1 / yrs) - 1), 100 * (eq / np.maximum.accumulate(eq) - 1).min()))
    print('%-38s %s  switches %d' % (name, ' | '.join(out), int(np.abs(np.diff(w[st:])).sum() * 2) // 2))
print('%-38s %s' % ('variant', 'full CAGR DD | half1 | half2'))
rep('C3 current: in +2% / out -2%', weights(0.02, 0.02))
for a, b in ((0.0, 0.02), (0.01, 0.02), (0.02, 0.03), (0.01, 0.03), (0.03, 0.02), (0.02, 0.01)):
    rep('in %+d%% / out -%d%%' % (100 * a, 100 * b), weights(a, b))
for h in (-0.02, 0.0):
    rep('C3 + half QLD when above avg %+d%%' % (100 * h), weights(0.02, 0.02, half=h))
