"""Can we raise the odds of beating QQQ and SPY in months that begin in a downtrend? A short, pre-chosen list of ways to be invested in a downtrend.
Scored on (a) starts like today: trend down, gap -6..-1%, no dip on, next 19 days, (b) all calendar months, (c) crash damage, (d) 16 other markets."""
from monthly2 import *
def V(g):
    n = len(g['C']); C = g['C']; dn = ~g['T']; v = g['v10'] < .4; base = tgt(g, 1.3); m = {k: np.nan_to_num(x, nan=1e9) for k, x in (('50', g['m50']), ('20', g['m20']))}
    c50 = np.r_[np.zeros(10), m['50'][10:] > m['50'][:-10]] > 0; add = lambda c, b: np.maximum(base, b * (dn & v & c)); T = np.ones(n, bool); up50, up20 = C > m['50'], C > m['20']
    o = {'C6 now (T-bills between dips)': base}
    for b in (.5, 1., 1.3): o['always hold %.1fx in downtrend' % b] = add(T, b)
    for b in (1., 1.3): o['%.1fx if above 50-day avg' % b] = add(up50, b); o['%.1fx if above rising 50-day avg' % b] = add(up50 & c50, b); o['%.1fx if above 20 and 50-day' % b] = add(up50 & up20, b)
    return o
def score(s, r): a, q = (np.expm1(np.cumsum(np.log1p(x))[21:] - np.cumsum(np.log1p(x))[:-21]) for x in (s, r)); return 100 * (a > q).mean(), 100 * (a - q).mean(), *st(s)
def o16(k): g = feat(get(k)[1]); return [score(net(g, x)[ST:], g['r'][ST:]) for x in V(g).values()]
if __name__ == '__main__':
    gap = 100 * (f['C'] / f['m'] - 1); print('QQQ %.2f vs 20-day %+.1f%%, 50-day %+.1f%%, 175-day %+.1f%%; 50-day avg %s over 10 days' % (f['C'][-1], *[100 * (f['C'][-1] / f[k][-1] - 1) for k in ('m20', 'm50', 'm')], 'rising' if f['m50'][-1] > f['m50'][-11] else 'falling'))
    K = 19; up = f['C'] > f['m50']; c0 = ~T & (gap > -6) & (gap < -1) & (ens == 0) & (np.arange(n) < n - K); c0[:ST] = False; c1 = c0 & up; B = V(f); cs = lambda x: np.r_[0, np.cumsum(np.log1p(x))]
    print('starts like today: %d; also above the 50-day: %d (%d episodes)' % (c0.sum(), c1.sum(), 1 + (np.diff(np.where(c1)[0]) > K).sum())); LQ, LP = cs(R), cs(SPY)
    for k, x in B.items():
        s = net(f, x); L = cs(s); o = []
        for c in (c0, c1, c1 & (f['yr'] >= 2013)):
            i = np.where(c)[0]; a, q, p = (100 * np.expm1(z[i + 1 + K] - z[i + 1]) for z in (L, LQ, LP)); o.append('Q%2.0f both%2.0f avg%+.1f(QQQ%+.1f) p10%+.0f' % (100 * (a > q).mean(), 100 * (a > np.maximum(q, p)).mean(), a.mean(), q.mean(), np.percentile(a, 10)))
        print('%-32s %s' % (k, ' | '.join(o)))
    print('--- all calendar months'); [row(k, net(f, x)) for k, x in B.items()]
    with ProcessPoolExecutor(4) as ex: O = np.array(list(ex.map(o16, MK)))
    print('--- 16 other markets: ahead of holding (21 days), avg lead, yearly return, worst drop, better yearly than C6 in'); [print('  %-32s %.0f%% %+.2f %+.1f %.0f %d/16' % (k, *O[:, j].mean(0), (O[:, j, 2] > O[:, 0, 2]).sum())) for j, k in enumerate(B)]
