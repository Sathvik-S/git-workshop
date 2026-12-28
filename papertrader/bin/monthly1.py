"""Goal: beat the index ETFs month by month. Scores every idea on calendar months: share of months ahead of QQQ, ahead of the better of QQQ/SPY,
average lead, worst month vs QQQ, longest run of months behind. Signals at close i earn the return i -> i+1; month starts are known in advance."""
import sys, os, json, datetime, warnings; warnings.filterwarnings('ignore'); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rising1 import feat, RAW, ST, st
import numpy as np
f = feat(RAW['QQQ']); ds = f['ds']; n = len(ds); R = f['r']; T = f['T']; ens = f['ens']; calm = T & (f['v10'] < .4)
mon = np.array([(datetime.date(1970, 1, 1) + datetime.timedelta(int(d))).year * 12 + (datetime.date(1970, 1, 1) + datetime.timedelta(int(d))).month - 1 for d in ds])
rf1 = np.r_[0, f['rf'][:-1]]; cashr = rf1 - .001 / 252; r2 = 2 * R - rf1 - .0145 / 252
def al(s):
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'data', 'max', s + '.json'); d = {int(r[0]) // 86400: r[5] for r in json.load(open(p))}
    o = np.full(n, np.nan); last = np.nan
    for i, x in enumerate(ds): last = d.get(x, last); o[i] = last
    return o, np.nan_to_num(np.r_[0, o[1:] / o[:-1] - 1])
SPY = al('SPY')[1]
def legs(x): return (x, 0., 1 - x) if x <= 1 else (2 - x, x - 1, 0.)                 # QQQ, QLD, T-bills: cheapest way to hold x
def sim(target, lock=None, cost=.0005, lock_to=1.):
    """target[i] = wanted exposure after close i. lock: once ahead of QQQ by this much in the month, hold plain QQQ until month end."""
    s = np.zeros(n); w = (0., 0., 1.); me = mq = 1.; locked = False; ex = np.zeros(n)
    for i in range(ST, n):
        s[i] += w[0] * R[i] + w[1] * r2[i] + w[2] * cashr[i]; me *= 1 + s[i]; mq *= 1 + R[i]
        if i + 1 < n and mon[i + 1] != mon[i]: me = mq = 1.; locked = False
        elif lock is not None and me / mq - 1 > lock: locked = True
        x = lock_to if locked else float(np.clip(target[i], 0, 2)); v = legs(x)
        c = sum(abs(a - b) for a, b in zip(v, w)) * cost
        if i + 1 < n: s[i + 1] -= c
        w = v; ex[i] = x
    return s, ex
def months(x, a, b):
    m = (f['yr'] >= a) & (f['yr'] < b); m[:ST + 25] = False; k = mon[m]; u = np.unique(k); l = np.log1p(x[m]); return np.expm1(np.array([l[k == z].sum() for z in u]))
SP = (('00-12', 0, 2013), ('13-26', 2013, 3000), ('last3y', f['yr'][-1] - 3, 3000))
def row(name, s):
    o = []
    for nm, a, b in SP:
        x, q, p = months(s, a, b), months(R, a, b), months(SPY, a, b); d = x - q; run = best = 0
        for z in d: run = run + 1 if z < 0 else 0; best = max(best, run)
        m = (f['yr'] >= a) & (f['yr'] < b); m[:ST] = False
        o.append('>Q %2.0f%% >both %2.0f%% lead%+5.2f worst%+4.0f run%2d up %2.0f%% |%+5.1f %4.0f' % (100 * (d > 0).mean(), 100 * (x > np.maximum(q, p)).mean(), 100 * d.mean(), 100 * d.min(), best, 100 * (x > 0).mean(), *st(s[m])))
    print('%-34s' % name, ' || '.join(o), flush=True)
def fl(base, dip): return np.maximum(base, dip)
one = np.ones(n); dip = ens * np.where(T, 2, 1.5)
if __name__ == '__main__':
    print('per span: months ahead of QQQ, ahead of the better of QQQ/SPY, avg monthly lead, worst month vs QQQ, longest run behind, months with a gain | yearly return, worst drop')
    row('QQQ', R); row('SPY', SPY); row('C5 live', sim(fl(.6 * calm, dip))[0])
    V = {'QQQ always, 2x*dips': fl(one, ens * 2), 'QQQ always + dips on top': 1 + ens, 'QQQ in uptrend, dips': fl(1. * calm, dip), 'QQQ up + dips on top (down: dips)': np.where(calm, 1 + ens, ens * 1.5),
         'QQQ up +dips, 0.5 down +dips': np.where(calm, 1 + ens, .5 + ens), '1.3x up, dips': fl(1.3 * calm, dip), '1.5x up, dips': fl(1.5 * calm, dip), '2x up, dips': fl(2. * calm, dip)}
    for k, t in V.items(): row(k, sim(t)[0])
    print('--- lock in the lead')
    for k in ('QQQ always + dips on top', 'QQQ up + dips on top (down: dips)', '1.5x up, dips', '2x up, dips'):
        for L in (.0025, .005, .01, .02): row('%s lock %.2f%%' % (k[:20], 100 * L), sim(V[k], L)[0])
    for L in (.005, .01, .02): row('C5 lock %.2f%%' % (100 * L), sim(fl(.6 * calm, dip), L)[0])
    print('--- rotate monthly into the strongest ETF')
    U = ['QQQ', 'SPY', 'SMH', 'IWM', 'XLK', 'XLE', 'XLF', 'XLV', 'XLI', 'XLB', 'XLY', 'XLP', 'XLU', 'EEM', 'EFA', 'GLD', 'TLT', 'MDY', 'DIA', 'IBB']; Z = {u: al(u) for u in U}
    P = np.array([Z[u][0] for u in U]); Q = np.array([Z[u][1] for u in U])
    for lb in (21, 63, 126, 252):
        for top in (1, 3):
            s = np.zeros(n); h = None
            for i in range(ST, n):
                if h is not None: s[i] += Q[h, i].mean()
                if i + 1 < n and mon[i + 1] != mon[i]:
                    g = P[:, i] / P[:, i - lb] - 1; g[np.isnan(g)] = -9; h2 = list(np.argsort(-g)[:top]); s[i + 1] -= .001 * (1 if h is None else len(set(h2) - set(h)) / top); h = h2
            row('top %d ETF by %d-day gain' % (top, lb), s)
    b = np.array([months(np.nan_to_num(Q[j]), 2013, 3000) for j in range(len(U))]); q = months(R, 2013, 3000)
    print('best of %d ETFs each month (hindsight), 2013-now: average %+.1f%% a month vs QQQ %+.1f%%; QQQ was the best in %.0f%% of months' % (len(U), 100 * b.max(0).mean(), 100 * q.mean(), 100 * (b.argmax(0) == 0).mean()))
