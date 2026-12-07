"""Weekly C1 check: 10y backtest of the core (QLD when QQQ > SMA175 +/-2% band, else T-bills)
blended 80/20 with the B2 satellite curve (data/b2eq.json, from DUMP=... portsim on daily10), vs SPY / QQQ."""
import sys, os, json, numpy as np
sys.path.insert(0, '/home/user/jakeschincariol/day-trader-skill/trader-scanner')
import scan
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def closes(s):
    r = json.loads(scan.yahoo_get('/v8/finance/chart/%s?range=10y&interval=1d' % s))['chart']['result'][0]
    return {t // 86400: c for t, c in zip(r['timestamp'], r['indicators']['quote'][0]['close']) if c}
Q, L, S = closes('QQQ'), closes('QLD'), closes('SPY')
days = sorted(set(Q) & set(L) & set(S)); q = np.array([Q[d] for d in days])
def rep(n, eq):
    eq = np.array(eq); yrs = (len(eq) - 1) / 252
    dd = (eq / np.maximum.accumulate(eq) - 1).min()
    print('%-34s %+6.1f%%/yr  maxDD %6.1f%%' % (n, 100 * ((eq[-1] / eq[0]) ** (1 / yrs) - 1), 100 * dd))
    return eq
st = 175; on = False; core = [1.0]
for i in range(st, len(days) - 1):
    m = q[i - 174:i + 1].mean()
    if q[i] > m * 1.02: on = True
    elif q[i] < m * 0.98: on = False
    vol = np.std(q[i - 9:i + 1] / q[i - 10:i] - 1) * np.sqrt(252)  # crash guard (C2): 10-day vol < 40%
    core.append(core[-1] * ((1 + L[days[i + 1]] / L[days[i]] - 1) if on and vol < 0.40 else 1 + 0.03 / 252))
print('trend now:', 'IN' if on else 'OUT', 'QQQ %.2f SMA175 %.2f' % (q[-1], q[-175:].mean()))
d0 = days[st:]
rep('SPY buy&hold', [S[d] for d in d0]); rep('QQQ buy&hold', [Q[d] for d in d0])
c = rep('Core: QLD/T-bills switch + vol guard', core)
p = os.path.join(ROOT, 'data', 'b2eq.json')
if os.path.exists(p):
    b = {t // 86400: v for t, v in json.load(open(p))}
    idx = [k for k, d in enumerate(d0) if d in b]
    cr = np.diff(c[idx]) / c[idx][:-1]; br = np.diff([b[d0[k]] for k in idx]) / np.array([b[d0[k]] for k in idx][:-1])
    for w in (0.8, 0.7, 0.5):
        rep('C1 blend %d/%d (daily rebal)' % (100 * w, 100 - 100 * w), np.cumprod(np.r_[1, 1 + w * cr + (1 - w) * br]))
