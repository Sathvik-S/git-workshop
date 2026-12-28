"""Stress the best monthly idea from monthly1: how much to hold between dips in a calm uptrend (ride), and what to hold in a downtrend (floor)."""
import monthly1 as M, numpy as np, sys
from monthly1 import *
from rising1 import MK, get, net
from concurrent.futures import ProcessPoolExecutor
def tgt(g, b, d=0., ld=1.5): c = g['T'] & (g['v10'] < .4); return np.maximum(np.where(c, b, d), g['ens'] * np.where(g['T'], 2, ld))
def roll(s, r, k=21):
    a, q = (np.expm1(np.cumsum(np.log1p(x))[k:] - np.cumsum(np.log1p(x))[:-k]) for x in (s, r)); return 100 * (a > q).mean(), 100 * (a - q).mean()
def oth(k): g = feat(get(k)[1]); return [roll(net(g, tgt(g, b))[ST:], g['r'][ST:]) for b in (.6, 1., 1.3, 1.5)]
if __name__ == '__main__':
    print('--- ride size in uptrends'); [row('ride %.1fx' % b, sim(tgt(f, b))[0]) for b in (.6, .8, 1, 1.1, 1.2, 1.3, 1.4, 1.5, 1.7, 2)]
    print('--- ride 1.3x plus something held in downtrends'); [row('down floor %.2fx' % d, sim(tgt(f, 1.3, d))[0]) for d in (.25, .5, 1)]
    print('--- stress 1.3x'); t = tgt(f, 1.3); row('signal 1 day late', sim(np.r_[0, t[:-1]])[0]); row('cost 0.10%/side', sim(t, cost=.001)[0]); row('cost 0.20%/side', sim(t, cost=.002)[0])
    print('--- any 21-day stretch (not only calendar months): share ahead of QQQ, average lead')
    for b in (.6, 1., 1.3, 1.5):
        s = sim(tgt(f, b))[0]; print('  %.1fx ' % b, ' | '.join('%s %.0f%% %+.2f' % (nm, *roll(s[m], R[m])) for nm, a, e in SP for m in [(f['yr'] >= a) & (f['yr'] < e) & (np.arange(n) >= ST)]))
    with ProcessPoolExecutor(4) as ex: O = np.array(list(ex.map(oth, MK)))
    print('--- 16 other markets, 21-day stretches'); [print('  %.1fx: ahead of holding %.0f%% of the time, average lead %+.2f, average lead positive in %d/16' % (b, O[:, j, 0].mean(), O[:, j, 1].mean(), (O[:, j, 1] > 0).sum())) for j, b in enumerate((.6, 1., 1.3, 1.5))]
    print('--- months by the trend at their start, 2013-now')
    m = (f['yr'] >= 2013); k = mon[m]; u, i0 = np.unique(k, return_index=True); up = calm[m][np.maximum(i0 - 1, 0)]; q = months(R, 2013, 3000)
    for b in (.6, 1.3, 1.5):
        d = months(sim(tgt(f, b))[0], 2013, 3000) - q; print('  %.1fx: start in uptrend (%d months) ahead %.0f%%, lead %+.2f | start in downtrend (%d) ahead %.0f%%, lead %+.2f | QQQ up months ahead %.0f%%, QQQ down months ahead %.0f%%' % (b, up.sum(), 100 * (d[up] > 0).mean(), 100 * d[up].mean(), (~up).sum(), 100 * (d[~up] > 0).mean(), 100 * d[~up].mean(), 100 * (d[q > 0] > 0).mean(), 100 * (d[q <= 0] > 0).mean()))
    e = f['ens'] > 0; e[:ST] = 0; st0 = np.where(e & ~np.r_[False, e[:-1]])[0]; tr = []
    for i in st0:
        j = i
        while j < n - 1 and e[j]: j += 1
        if e[j]: continue
        tr.append((i, j - i, f['C'][j] / f['C'][i] - 1))
    tr = np.array([x for x in tr if f['yr'][int(x[0])] >= 2013]); print('--- dip trades 2013-now: %d (%.1f a month), %.0f%% won, average %+.2f%% on QQQ, held %.1f days' % (len(tr), len(tr) / (len(u)), 100 * (tr[:, 2] > 0).mean(), 100 * tr[:, 2].mean(), tr[:, 1].mean()))
    for b in (.6, 1.3): x, q2, p = (months(z, f['yr'][-1] - 1.0, 3000) for z in (sim(tgt(f, b))[0], R, SPY)); print('last 12-13 months %.1fx strategy/QQQ/SPY:' % b, ' '.join('%+.1f/%+.1f/%+.1f' % (100 * i, 100 * j, 100 * l) for i, j, l in zip(x, q2, p)))
