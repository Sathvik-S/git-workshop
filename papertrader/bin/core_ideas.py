"""Test variants of the C1 core over 10y (and both 5y halves). Prints CAGR / maxDD per variant."""
import sys, os, json, numpy as np
sys.path.insert(0, '/home/user/jakeschincariol/day-trader-skill/trader-scanner')
import scan
def closes(s):
    r = json.loads(scan.yahoo_get('/v8/finance/chart/%s?range=10y&interval=1d' % s))['chart']['result'][0]
    return {t // 86400: c for t, c in zip(r['timestamp'], r['indicators']['quote'][0]['close']) if c}
X = {s: closes(s) for s in ('QQQ', 'QLD', 'TQQQ', 'GLD', 'TLT', 'SPY')}
days = sorted(set.intersection(*[set(v) for v in X.values()]))
A = {s: np.array([X[s][d] for d in days]) for s in X}
q = A['QQQ']; n = len(days); st = 200
def sma(a, k): return np.array([a[max(0, i - k + 1):i + 1].mean() for i in range(len(a))])
s175, s50, s200 = sma(q, 175), sma(q, 50), sma(q, 200)
ret = {s: np.r_[0, A[s][1:] / A[s][:-1] - 1] for s in A}
vol20 = np.array([np.std(ret['QQQ'][max(1, i - 19):i + 1]) * np.sqrt(252) for i in range(n)])
def state(k=175, band=0.02, extra=None):
    m = sma(q, k); on = False; out = np.zeros(n, bool)
    for i in range(n):
        if q[i] > m[i] * (1 + band): on = True
        elif q[i] < m[i] * (1 - band): on = False
        out[i] = on and (extra is None or extra[i])
    return out
def run(on, inasset='QLD', outasset=None, w_in=1.0):
    r = np.zeros(n)
    for i in range(st, n - 1):
        cash = 0.03 / 252
        if on[i]: r[i + 1] = w_in * ret[inasset][i + 1] + (1 - w_in) * cash
        else: r[i + 1] = ret[outasset][i + 1] if outasset else cash
    return r[st:]
def rep(name, r):
    out = []
    for seg in (r, r[:len(r) // 2], r[len(r) // 2:]):
        eq = np.cumprod(1 + seg); yrs = len(seg) / 252
        out.append('%+6.1f%% %6.1f%%' % (100 * (eq[-1] ** (1 / yrs) - 1), 100 * (eq / np.maximum.accumulate(eq) - 1).min()))
    print('%-40s %s' % (name, ' | '.join(out)))
print('%-40s %s' % ('variant', 'full CAGR DD | half1 | half2'))
rep('QQQ buy&hold', ret['QQQ'][st:]); rep('SPY buy&hold', ret['SPY'][st:])
base = state()
rep('C1 core: QLD/T-bills SMA175 band2%', run(base))
rep('+ dual: SMA50>SMA200', run(state(extra=s50 > s200)))
for v in (0.25, 0.30, 0.35):
    rep('+ vol filter: QQQ 20d vol < %d%%' % (100 * v), run(state(extra=vol20 < v)))
rep('OUT -> GLD', run(base, outasset='GLD'))
rep('OUT -> TLT', run(base, outasset='TLT'))
rep('TQQQ 67% + T-bills 33% when IN', run(base, 'TQQQ', w_in=0.67))
rep('TQQQ 100% when IN', run(base, 'TQQQ'))
for b in (0.01, 0.03):
    rep('band %d%%' % (100 * b), run(state(band=b)))
print('--- vol filter robustness (lookback x threshold)')
for lb in (10, 20, 40):
    vv = np.array([np.std(ret['QQQ'][max(1, i - lb + 1):i + 1]) * np.sqrt(252) if i > 2 else 0 for i in range(n)])
    for v in (0.30, 0.35, 0.40, 0.45):
        on = state(extra=vv < v)
        flips = int(np.sum(on[st + 1:] != on[st:-1]))
        rep('vol%d < %d%% (%d switches)' % (lb, 100 * v, flips), run(on))
print('base switches', int(np.sum(base[st + 1:] != base[st:-1])))
